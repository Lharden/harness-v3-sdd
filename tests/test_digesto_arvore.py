"""O portao mede a arvore, nao a atividade (`scripts/digesto_arvore.py`).

Incidente de 2026-12-02 (sessao WPC `6905266c`, task `t-20261201-145840984665`):
depois da ultima edicao real (rev 105) e da evidencia que a cobria (rev 108), as
revisoes 109 a 114 vieram todas de comandos opacos que nao mudaram arquivo
nenhum — `Get-ChildItem | Select-Object`, `pytest`, `unzip -p | python -c` — e o
Stop bloqueou duas respostas operacionais, cada uma pagando uma rodada de pytest.

As duas metades, porque um conserto de portao sem a segunda e indistinguivel de
afrouxamento:

- METADE 1 — o conserto: comando opaco com a arvore intacta nao sobe
  `code_revision` e a evidencia continua de pe. Inclui a sequencia exata do
  incidente: suite verde, `git add` + `git commit`, listagem de pasta.
- METADE 2 — o guarda continua pegando: escrita em arquivo versionado limpo, em
  arquivo ja sujo (o buraco do desenho antigo com `git status`), arquivo novo,
  arquivo apagado, edicao por outro caminho que muda a revisao, fora de
  repositorio, e digesto que nao se consegue medir. Cada um sobe a revisao e
  derruba `verified`.
"""

import importlib.util
import json
import os
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(os.environ["HARNESS_PLUGIN_ROOT"])


def _load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


state = _load("digesto_state", "scripts/transactional_state.py")
paths = _load("digesto_paths", "scripts/harness_paths.py")
hook = _load("digesto_hook", "hooks/harness-transactional.py")
digesto_arvore = _load("digesto_modulo", "scripts/digesto_arvore.py")

#: Os comandos opacos do incidente, copiados do transcript (abreviados so no caminho).
COMANDOS_DO_INCIDENTE = [
    ("PowerShell", ('Get-ChildItem -Recurse "WPC test/release-2026-12-01" | Select-Object FullName, Length, '
                    "LastWriteTime | Format-Table -AutoSize -Wrap")),
    ("PowerShell", 'Get-ChildItem -Recurse -File "WPC test/fixtures-2026-12-02" | Select-Object Name, Length'),
    ("Bash", ('cd "WPC test/release-2026-12-01/import" && for z in *.zip; do echo "== $z"; unzip -p "$z" '
              "manifest.json | python -c \"import json,sys; print(json.load(sys.stdin))\"; done")),
    ("PowerShell", "python -m pytest -q tests/test_xl_replace.py"),
]


def _git(raiz: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    r = subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", "-C", str(raiz), *args],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       encoding="utf-8", env=env, check=True, timeout=60)
    return r.stdout.strip()


def _repo(tmp_path: Path) -> Path:
    raiz = tmp_path / "repo"
    raiz.mkdir()
    _git(raiz, "init", "-q")
    (raiz / ".gitignore").write_text("ignorado/\n", encoding="utf-8")
    (raiz / "a.py").write_text("x = 1\n", encoding="utf-8")
    (raiz / "b.py").write_text("y = 2\n", encoding="utf-8")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", "inicio")
    return raiz


def _task(tmp_path: Path, cwd: Path):
    bucket = paths.ensure_state_dir(tmp_path / "harness", cwd, session_id="session-a")
    database = state.HarnessDatabase(bucket)
    task = database.start_task(
        scope_id="session-a|repo|worktree", legacy_level="L1-bug", tier="L1", kind="bug",
        pipeline=["verify"], prompt="fix",
    )
    (bucket / "state.json").write_text(
        json.dumps({"task_id": task["task_id"], "scope_id": task["scope_id"]}), encoding="utf-8"
    )
    return bucket, database, task


def _rodar(tmp_path: Path, cwd: Path, comando: str, ferramenta: str = "Bash", saida: str = "") -> None:
    hook.handle_payload(
        {"hook_event_name": "PostToolUse", "cwd": str(cwd), "session_id": "session-a",
         "tool_name": ferramenta, "tool_input": {"command": comando},
         "tool_response": {"stdout": saida, "stderr": "", "interrupted": False, "isImage": False}},
        harness_root=tmp_path / "harness",
    )


def _verde(tmp_path: Path, cwd: Path, database, task) -> int:
    """Suite verde pelo caminho de producao; devolve a revisao em que a evidencia ficou."""
    _rodar(tmp_path, cwd, "python -m pytest -q", saida="3 passed")
    atual = database.task(task["task_id"])
    assert atual["verified"] is True, "pre-condicao: a suite verde tem de verificar a task"
    return atual["code_revision"]


def _reescrever_mais_tarde(caminho: Path, texto: str) -> None:
    """Escreve depois de o relogio do sistema de arquivos andar: e o caso real (o comando seguinte)."""
    antes = caminho.stat().st_mtime_ns if caminho.exists() else None
    for _ in range(200):
        caminho.write_text(texto, encoding="utf-8")
        if caminho.stat().st_mtime_ns != antes:
            return
        time.sleep(0.01)
    raise AssertionError("o mtime nao andou em 2 s: o teste nao consegue simular uma escrita posterior")


def _toques(database, task_id: str) -> str:
    toques = database.touches(task_id, limite=5)
    return "; ".join(f"rev={t['code_revision']} {t['path']} ({t['origem']})" for t in toques)


# ------------------------------------------------------------------------------------------------ metade 1 ----
@pytest.mark.parametrize("ferramenta,comando", COMANDOS_DO_INCIDENTE, ids=["gci-format", "gci-file", "unzip-python",
                                                                          "pytest"])
def test_comando_opaco_com_arvore_intacta_nao_invalida_a_evidencia(tmp_path: Path, ferramenta: str, comando: str):
    raiz = _repo(tmp_path)
    _, database, task = _task(tmp_path, raiz)
    rev = _verde(tmp_path, raiz, database, task)

    # saida verde para todos: o `pytest` sem contagem revoga a evidencia por outra regra, que nao e a deste teste
    _rodar(tmp_path, raiz, comando, ferramenta, saida="3 passed")

    depois = database.task(task["task_id"])
    assert depois["code_revision"] == rev, f"subiu sem mudanca na arvore: {_toques(database, task['task_id'])}"
    assert depois["verified"] is True


def test_sequencia_do_incidente_suite_commit_e_listagem(tmp_path: Path):
    """Editar, suite verde, `git add` + `git commit`, listar a pasta: a evidencia sobrevive aos dois ultimos."""
    raiz = _repo(tmp_path)
    _, database, task = _task(tmp_path, raiz)
    _reescrever_mais_tarde(raiz / "a.py", "x = 10\n")
    _rodar(tmp_path, raiz, 'python -c "open(\'a.py\',\'w\').write(\'x = 10\')"')
    rev = _verde(tmp_path, raiz, database, task)

    _git(raiz, "add", "a.py")
    _rodar(tmp_path, raiz, "git add a.py")
    _git(raiz, "commit", "-q", "-m", "a")
    _rodar(tmp_path, raiz, 'git commit -m "a"')
    _rodar(tmp_path, raiz, *reversed(COMANDOS_DO_INCIDENTE[0]))

    depois = database.task(task["task_id"])
    assert depois["code_revision"] == rev, _toques(database, task["task_id"])
    assert depois["verified"] is True


def test_a_recusa_fica_escrita_com_o_digesto(tmp_path: Path):
    """Sem isto, "o ruido caiu" e "o guarda cegou" dariam o mesmo numero."""
    raiz = _repo(tmp_path)
    bucket, database, task = _task(tmp_path, raiz)
    _verde(tmp_path, raiz, database, task)
    _rodar(tmp_path, raiz, "python gerador.py")

    linhas = [json.loads(x) for x in (bucket / hook.ARQUIVO_DE_RECUSAS).read_text(encoding="utf-8").splitlines()]
    intactas = [x for x in linhas if x["motivo"] == hook.MOTIVO_ARVORE_INTACTA]
    assert intactas and "digesto" in intactas[-1]["detalhe"]


# ------------------------------------------------------------------------------------------------ metade 2 ----
def _mudar_versionado_limpo(raiz: Path) -> None:
    _reescrever_mais_tarde(raiz / "a.py", "x = 99999\n")


def _mudar_arquivo_ja_sujo(raiz: Path) -> None:
    # o buraco do desenho antigo: `git status` lista `a.py` igual antes e depois
    _reescrever_mais_tarde(raiz / "a.py", "x = 2\n")  # mesmo tamanho que "x = 1\n"


def _criar_arquivo_novo(raiz: Path) -> None:
    (raiz / "c.py").write_text("z = 3\n", encoding="utf-8")


def _apagar_versionado(raiz: Path) -> None:
    (raiz / "b.py").unlink()


@pytest.mark.parametrize("mudar,sujar_antes", [
    (_mudar_versionado_limpo, False),
    (_mudar_arquivo_ja_sujo, True),
    (_criar_arquivo_novo, False),
    (_apagar_versionado, False),
], ids=["versionado-limpo", "arquivo-ja-sujo", "arquivo-novo", "versionado-apagado"])
def test_escrita_real_por_comando_opaco_continua_invalidando(tmp_path: Path, mudar, sujar_antes: bool):
    raiz = _repo(tmp_path)
    _, database, task = _task(tmp_path, raiz)
    if sujar_antes:
        _reescrever_mais_tarde(raiz / "a.py", "x = 3\n")
        _rodar(tmp_path, raiz, "python prepara.py")
    rev = _verde(tmp_path, raiz, database, task)

    mudar(raiz)
    _rodar(tmp_path, raiz, "python - <<'PY'\nfrom pathlib import Path\nPath('a.py').write_text('...')\nPY")

    depois = database.task(task["task_id"])
    assert depois["code_revision"] == rev + 1, _toques(database, task["task_id"])
    assert depois["verified"] is False


def test_revisao_mudada_por_outro_caminho_faz_o_opaco_contar(tmp_path: Path):
    """`Edit`/`Write` sobem a revisao por outro hook: a base deixa de valer e o opaco seguinte conta."""
    raiz = _repo(tmp_path)
    _, database, task = _task(tmp_path, raiz)
    _verde(tmp_path, raiz, database, task)
    _reescrever_mais_tarde(raiz / "a.py", "x = 5\n")
    rev = database.touch_files(task["task_id"], [str(raiz / "a.py")], origem="edit")["code_revision"]

    _rodar(tmp_path, raiz, "python gerador.py")

    assert database.task(task["task_id"])["code_revision"] == rev + 1


def test_fora_de_repositorio_conta_sempre(tmp_path: Path):
    """Sem git nao ha arvore para medir: o comportamento de antes, inteiro."""
    cwd = tmp_path / "sem_git"
    cwd.mkdir()
    _, database, task = _task(tmp_path, cwd)
    rev = database.task(task["task_id"])["code_revision"]

    _rodar(tmp_path, cwd, "python gerador.py")
    _rodar(tmp_path, cwd, "python gerador.py")

    assert database.task(task["task_id"])["code_revision"] == rev + 2


def test_digesto_que_nao_se_mede_conta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """`git` ausente, prazo, saida ilegivel: `None`, e `None` nunca prova arvore intacta."""
    raiz = _repo(tmp_path)
    _, database, task = _task(tmp_path, raiz)
    rev = _verde(tmp_path, raiz, database, task)
    monkeypatch.setattr(hook.digesto_arvore, "digesto", lambda _raiz: None)

    _rodar(tmp_path, raiz, "python gerador.py")

    assert database.task(task["task_id"])["code_revision"] == rev + 1
    assert database.task(task["task_id"])["verified"] is False


def test_base_de_outra_task_nao_vale(tmp_path: Path):
    raiz = _repo(tmp_path)
    bucket, _, task = _task(tmp_path, raiz)
    atual = digesto_arvore.digesto(raiz)
    digesto_arvore.gravar_base(bucket, str(raiz), "t-outra", task["code_revision"], atual)

    assert digesto_arvore.intacta(bucket, str(raiz), task["task_id"], task["code_revision"], atual) is False
    assert digesto_arvore.intacta(bucket, str(raiz), "t-outra", task["code_revision"], atual) is True


def test_LIMITE_arquivo_ignorado_nao_entra_no_digesto(tmp_path: Path):
    """Limite declarado em `digesto_arvore.py`: o que o git ignora, o digesto nao ve."""
    raiz = _repo(tmp_path)
    antes = digesto_arvore.digesto(raiz)
    (raiz / "ignorado").mkdir()
    (raiz / "ignorado" / "dado.csv").write_text("1,2\n", encoding="utf-8")

    assert digesto_arvore.digesto(raiz) == antes
