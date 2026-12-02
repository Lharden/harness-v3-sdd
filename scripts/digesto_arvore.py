"""A arvore de trabalho mudou desde a ultima vez que o portao olhou?

## O defeito que isto conserta

`code_revision` subia por ATIVIDADE, nao por MUDANCA. Todo comando de shell que
o hook nao sabe classificar vira toque `shell-placeholder` — "houve comando e eu
nao sei que arquivo ele tocou" — e cada toque invalida a evidencia de teste.
O fail-closed esta certo (um `python - <<PY ... write_text(...)` escreve de
verdade e a linha de comando nao mostra), mas a pergunta estava errada: o portao
quer saber *o codigo sob teste mudou?*, e perguntava *houve comando?*.

Medido em 2026-12-02 na sessao WPC (`6905266c`, task `t-20261201-145840984665`):
84 dos 114 incrementos de `code_revision` eram placeholder (74%). Depois da
ultima edicao real (rev 105, `scripts/wpc/xl.py`) e da evidencia que a cobria
(rev 108), as revisoes 109 a 114 vieram todas de `Get-ChildItem | Select-Object`,
`pytest` e `unzip -p | python -c` — nenhuma mudou arquivo do repositorio — e o
Stop bloqueou duas respostas operacionais (11:57Z e 15:28Z), cada uma pagando
uma rodada de pytest. No censo de 142 tasks L1/L2 desde 2026-11-01, 46% a 64%
do `code_revision` somado e placeholder.

## A regua

O desenho e o de `docs/specs/portao-mede-atividade-verification.md` §3, com uma
correcao: aquele digesto (`HEAD` + `git status --porcelain`) erra nas duas
direcoes.

- `git status` lista o arquivo sujo, nao o conteudo dele: um segundo
  `write_text` num arquivo ja modificado deixa a saida identica, e evidencia
  velha passaria por fresca.
- `HEAD` e indice entram no digesto: o `git add` + `git commit` que o workflow
  manda fazer depois da suite (isentos em `nao_muda_a_arvore`) mudariam o
  digesto, e o primeiro comando opaco seguinte invalidaria a evidencia — o mesmo
  padrao do incidente (commit da nota, depois listagem de pasta).

Aqui o digesto e so da ARVORE: a lista de arquivos versionados e nao ignorados
(`git ls-files -z --cached --others --exclude-standard`, um processo) e, de cada
um, tamanho e `mtime_ns` (`os.lstat`, sem processo). Escrever num arquivo muda o
`mtime`; criar, apagar ou renomear muda a lista. Commit e `git add` nao tocam a
arvore.

## Fail-closed, intacto

Sem repositorio, sem `git`, prazo estourado, saida ilegivel: `digesto` devolve
`None` e o chamador conta o toque como antes. O digesto guardado so vale para a
mesma task, a mesma raiz e a MESMA `code_revision`: uma edicao por `Edit`/`Write`
(que sobe a revisao por outro hook) faz o comando opaco seguinte contar uma vez,
e e ele que regrava a base.

## O que continua descoberto, declarado

- Arquivo IGNORADO pelo git nao entra (`--exclude-standard`). Teste que le dado
  ignorado (`data/` fora do versionamento) nao tem a mudanca dele vista aqui.
- Escrita que preserva tamanho e `mtime` (relogio voltando, `touch -d`, escrita
  dentro do mesmo tique de 100 ns do NTFS com o mesmo tamanho) nao muda o
  digesto.
- Job em segundo plano que escreve DEPOIS do PostToolUse do comando que o lancou
  ja era lacuna anterior (`docs/CONTEXT.md`, Deferred); o digesto o pega no
  proximo comando opaco, nao antes.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

ARQUIVO = "digesto-arvore.json"
#: O hook de PostToolUse tem 15 s no hooks.json; `git ls-files` mede ~0,3-0,5 s nesta maquina.
PRAZO_GIT_S = 5.0


def raiz(cwd: str) -> str | None:
    """O `.git` mais proximo acima do `cwd`, SEM colapsar worktree no dono. `None` fora de repositorio.

    Uma definicao so: o PostToolUse (`_arvore_de_trabalho` do hook) mede a arvore
    por ela, e o classify grava a base da task nova por ela. Raizes diferentes
    nos dois lados fariam a base nunca valer (`intacta` compara a raiz).
    """
    try:
        atual = os.path.abspath(cwd)
    except (OSError, ValueError):
        return None
    while True:
        if os.path.exists(os.path.join(atual, ".git")):
            return atual
        pai = os.path.dirname(atual)
        if pai == atual:
            return None
        atual = pai


def _env_git() -> dict[str, str]:
    """Ambiente do git sem `GIT_DIR`/`GIT_INDEX_FILE` herdados e sem trava opcional do indice."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_") or k.upper() == "GIT_EXEC_PATH"}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return env


def digesto(raiz: str | os.PathLike[str]) -> str | None:
    """sha256 da arvore de trabalho de `raiz` (lista + tamanho + mtime). `None` se nao deu para medir."""
    try:
        r = subprocess.run(
            ["git", "-C", str(raiz), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=_env_git(), timeout=PRAZO_GIT_S, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    caminhos = sorted({p for p in r.stdout.split(b"\0") if p})
    h = hashlib.sha256()
    for bruto in caminhos:
        try:
            info = os.lstat(os.path.join(os.fsdecode(raiz), bruto.decode("utf-8", "surrogateescape")))
            marca = f"{info.st_size}:{info.st_mtime_ns}"
        except OSError:
            marca = "-"  # versionado e apagado da arvore: e mudanca, e entra como tal
        h.update(bruto)
        h.update(b"\0")
        h.update(marca.encode("ascii"))
        h.update(b"\n")
    return h.hexdigest()


def _ler(balde: Path) -> dict[str, Any]:
    try:
        dados = json.loads((Path(balde) / ARQUIVO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


def intacta(balde: str | Path, raiz: str, task_id: str, code_revision: int, atual: str | None) -> bool:
    """A arvore esta como estava quando a task chegou a esta `code_revision`?

    So `True` com prova: digesto medido agora, base gravada para a mesma task, a
    mesma raiz e a mesma revisao, e os dois iguais. Qualquer outra coisa e `False`.
    """
    if atual is None:
        return False
    base = _ler(Path(balde))
    return (
        base.get("task_id") == task_id
        and base.get("raiz") == os.path.normcase(os.path.abspath(raiz))
        and base.get("code_revision") == code_revision
        and base.get("digesto") == atual
    )


def gravar_base(balde: str | Path, raiz: str, task_id: str, code_revision: int, atual: str | None) -> None:
    """Guarda o digesto que corresponde a `code_revision`. Sem digesto, apaga a base. Nunca levanta."""
    try:
        from projecao import gravar_json_atomico  # type: ignore[import-not-found]

        caminho = Path(balde) / ARQUIVO
        if atual is None:
            caminho.unlink(missing_ok=True)
            return
        gravar_json_atomico(caminho, {
            "versao": 1,
            "task_id": task_id,
            "raiz": os.path.normcase(os.path.abspath(raiz)),
            "code_revision": code_revision,
            "digesto": atual,
            "ts": time.time(),
        })
    except Exception:  # base que nao grava e so um toque a mais no proximo comando
        pass
