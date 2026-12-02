"""Decisoes D1 e D2 de 2026-12-02 (`docs/specs/turno-operacional-diagnostico.md`).

D1 — task nunca adotada nao atravessa o prompt seguinte. Medido: 60 de 142
tasks L1/L2 desde 2026-11-01 nunca tiveram uma linha em `transitions` (nem a
classificacao confirmada, nem uma fase andada) e viveram mediana de 74 h, ate o
TTL de 72 h, absorvendo como CONTINUING os prompts seguintes — inclusive L1/L2
novos — com o portao de Stop armado. A task do incidente WPC
(`t-20261201-145840984665`, `L1-review` de "revise o foi feito ate entao") viveu
26 h assim.

D2 — o Stop nao cobra task sem mudanca de codigo (`code_revision == 0`). A task
`review` nasce `verified = False` e cobra desde a fase 1: a resposta so de texto
a "revise o que foi feito" era bloqueada pedindo pytest. Para a revisao 0 querer
dizer "nada mudou", o classify grava a base da arvore no nascimento da task.

As duas metades de cada uma:

- D1 conserto: task sem transicao cede ao prompt (L0, L1 ou L2).
- D1 guarda: task confirmada ou que andou de fase continua para qualquer prompt
  (a protecao do HC-00h), e o session-start (sem prompt) continua qualquer uma.
- D2 conserto: review sem mudanca nao bloqueia, nem depois de comando opaco com
  a arvore intacta desde a base do nascimento.
- D2 guarda: Edit dentro da raiz, ou comando opaco que muda a arvore, voltam a
  cobrar.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(os.environ["HARNESS_PLUGIN_ROOT"])


def _load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # `@dataclass` procura o proprio modulo em sys.modules
    spec.loader.exec_module(module)
    return module


state = _load("nao_adotada_state", "scripts/transactional_state.py")
paths = _load("nao_adotada_paths", "scripts/harness_paths.py")
politica = _load("nao_adotada_politica", "scripts/continuation_policy.py")
hook = _load("nao_adotada_hook", "hooks/harness-transactional.py")
digesto_arvore = _load("nao_adotada_digesto", "scripts/digesto_arvore.py")

REVIEW = ["code-review", "verify"]


def _git(raiz: Path, *args: str) -> None:
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", "-C", str(raiz), *args],
                   stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", env=env,
                   check=True, timeout=60)


def _repo(tmp_path: Path) -> Path:
    raiz = tmp_path / "repo"
    raiz.mkdir()
    _git(raiz, "init", "-q")
    (raiz / "a.py").write_text("x = 1\n", encoding="utf-8")
    _git(raiz, "add", "-A")
    _git(raiz, "commit", "-q", "-m", "inicio")
    return raiz


def _review(tmp_path: Path, cwd: Path):
    """Task `L1-review` como o classify a abre: start_task e, para L1/L2, a base da arvore."""
    cwd.mkdir(exist_ok=True)
    bucket = paths.ensure_state_dir(tmp_path / "harness", cwd, session_id="session-a")
    database = state.HarnessDatabase(bucket)
    task = database.start_task(
        scope_id=str(bucket), legacy_level="L1-review", tier="L1", kind="review", pipeline=REVIEW,
        prompt="revise o foi feito ate entao",
    )
    (bucket / "state.json").write_text(
        json.dumps({"task_id": task["task_id"], "scope_id": task["scope_id"]}), encoding="utf-8"
    )
    raiz = digesto_arvore.raiz(str(cwd))
    if raiz:
        digesto_arvore.gravar_base(bucket, raiz, task["task_id"], task["code_revision"],
                                   digesto_arvore.digesto(raiz))
    return bucket, database, task


def _confirmar(database, task) -> None:
    database.confirm_classification(task["task_id"], tier="L1", kind="review", pipeline=REVIEW,
                                    source="semantic", confidence=0.9)


def _payload(evento: str, cwd: Path, **extra) -> dict:
    return {"hook_event_name": evento, "cwd": str(cwd), "session_id": "session-a", **extra}


def _stop(tmp_path: Path, cwd: Path) -> str:
    return hook.handle_payload(_payload("Stop", cwd), harness_root=tmp_path / "harness")


def _shell(tmp_path: Path, cwd: Path, comando: str, ferramenta: str = "PowerShell") -> None:
    hook.handle_payload(
        _payload("PostToolUse", cwd, tool_name=ferramenta, tool_input={"command": comando},
                 tool_response={"stdout": "", "stderr": "", "interrupted": False, "isImage": False}),
        harness_root=tmp_path / "harness",
    )


# ------------------------------------------------------------------------------------------------------- D1 ----
@pytest.mark.parametrize("nivel", ["L0", "L1", "L2"])
def test_task_nunca_adotada_cede_ao_prompt_seguinte(tmp_path: Path, nivel: str):
    bucket, _, task = _review(tmp_path, tmp_path / "sem_git")

    pergunta = politica.task_viva(bucket, nivel_do_prompt=nivel)

    assert pergunta.resposta == politica.NENHUMA, f"a task {task['task_id']} sem transicao continuou"


def test_sem_prompt_a_task_nao_adotada_continua(tmp_path: Path):
    """O session-start (resume, compact) nao e prompt: nao ha a quem ceder a vez."""
    bucket, _, _ = _review(tmp_path, tmp_path / "sem_git")

    assert politica.task_viva(bucket, nivel_do_prompt=None).resposta == politica.VIVA


@pytest.mark.parametrize("nivel", ["L0", "L1", "L2"])
def test_task_confirmada_continua_para_qualquer_prompt(tmp_path: Path, nivel: str):
    """A protecao do HC-00h: pipeline adotado nao morre pelo prompt seguinte."""
    bucket, database, task = _review(tmp_path, tmp_path / "sem_git")
    _confirmar(database, task)

    assert politica.task_viva(bucket, nivel_do_prompt=nivel).resposta == politica.VIVA


def test_task_que_andou_de_fase_continua(tmp_path: Path):
    bucket, database, task = _review(tmp_path, tmp_path / "sem_git")
    database.transition(task["task_id"], "verify", expected_revision=task["revision"])

    assert politica.task_viva(bucket, nivel_do_prompt="L0").resposta == politica.VIVA


def test_task_sem_a_chave_adotada_conta_como_adotada():
    """Dicionario de outra origem (projecao, teste antigo) nao perde a task por falta de campo."""
    task = {"status": "active", "pipeline": REVIEW, "phase": "code-review", "verified": False}

    assert politica.continua(task, nivel_do_prompt="L0") is True


def test_o_banco_diz_se_a_task_foi_adotada(tmp_path: Path):
    _, database, task = _review(tmp_path, tmp_path / "sem_git")
    assert database.task(task["task_id"])["adotada"] is False
    _confirmar(database, task)
    assert database.task(task["task_id"])["adotada"] is True


# ------------------------------------------------------------------------------------------------------- D2 ----
def test_review_sem_mudanca_nao_bloqueia_o_stop(tmp_path: Path):
    cwd = _repo(tmp_path)
    _, database, task = _review(tmp_path, cwd)
    assert database.task(task["task_id"])["verified"] is False

    assert _stop(tmp_path, cwd) == ""


def test_listagem_com_arvore_intacta_desde_o_nascimento_nao_bloqueia(tmp_path: Path):
    """O caso do incidente: task de review aberta pelo regex, e o turno so lista a pasta."""
    cwd = _repo(tmp_path)
    _, database, task = _review(tmp_path, cwd)

    _shell(tmp_path, cwd, 'Get-ChildItem -Recurse "WPC test" | Select-Object FullName | Format-Table')

    assert database.task(task["task_id"])["code_revision"] == 0
    assert _stop(tmp_path, cwd) == ""


def test_edit_dentro_da_raiz_volta_a_cobrar(tmp_path: Path):
    cwd = _repo(tmp_path)
    _, database, task = _review(tmp_path, cwd)
    database.touch_files(task["task_id"], [str(cwd / "a.py")], origem="edit")

    saida = _stop(tmp_path, cwd)

    assert saida and json.loads(saida)["decision"] == "block"


def test_opaco_que_muda_a_arvore_volta_a_cobrar(tmp_path: Path):
    cwd = _repo(tmp_path)
    _, database, task = _review(tmp_path, cwd)
    (cwd / "novo.py").write_text("y = 2\n", encoding="utf-8")

    _shell(tmp_path, cwd, "python gera.py", ferramenta="Bash")

    assert database.task(task["task_id"])["code_revision"] == 1
    saida = _stop(tmp_path, cwd)
    assert saida and json.loads(saida)["decision"] == "block"


# -------------------------------------------------------------------------------------- classify ponta a ponta ----
def _bash() -> str:
    for c in (shutil.which("bash"), r"C:\Program Files\Git\bin\bash.exe",
              str(Path.home() / "AppData" / "Local" / "Programs" / "Git" / "usr" / "bin" / "bash.exe")):
        if c and Path(c).exists():
            return c
    return "bash"


def _classificar(cwd: Path, sessao: str, prompt: str) -> subprocess.CompletedProcess:
    payload = {"session_id": sessao, "cwd": str(cwd), "prompt": prompt}
    return subprocess.run([_bash(), str(ROOT / "hooks" / "harness-classify.sh")], input=json.dumps(payload),
                          capture_output=True, text=True, timeout=120, env={**os.environ, "PYTHONUTF8": "1"})


class TestClassifyComTaskNaoAdotada:
    PROMPT_L1 = "revise o foi feito ate entao"

    def _balde(self, cwd: Path, sessao: str) -> Path:
        return paths.ensure_state_dir(Path(os.environ["HARNESS_DIR"]), cwd, session_id=sessao)

    def test_o_prompt_seguinte_classifica_do_zero(self, tmp_path: Path):
        cwd = _repo(tmp_path)
        primeiro = _classificar(cwd, "s-nao-adotada", self.PROMPT_L1)
        assert "HARNESS v3 CLASSIFIED" in primeiro.stdout, primeiro.stdout + primeiro.stderr

        segundo = _classificar(cwd, "s-nao-adotada", "abra a pasta de fluxos")

        assert "CONTINUING" not in segundo.stdout, segundo.stdout
        balde = self._balde(cwd, "s-nao-adotada")
        banco = state.HarnessDatabase(balde)
        assert banco.current_task(str(balde)) is None or banco.current_task(str(balde))["tier"] == "L0"

    def test_confirmada_continua_no_prompt_seguinte(self, tmp_path: Path):
        cwd = _repo(tmp_path)
        _classificar(cwd, "s-adotada", self.PROMPT_L1)
        balde = self._balde(cwd, "s-adotada")
        banco = state.HarnessDatabase(balde)
        _confirmar(banco, banco.current_task(str(balde)))

        segundo = _classificar(cwd, "s-adotada", "abra a pasta de fluxos")

        assert "CONTINUING" in segundo.stdout, segundo.stdout

    def test_o_nascimento_grava_a_base_da_arvore(self, tmp_path: Path):
        cwd = _repo(tmp_path)
        _classificar(cwd, "s-base", self.PROMPT_L1)
        balde = self._balde(cwd, "s-base")
        task = state.HarnessDatabase(balde).current_task(str(balde))

        base = json.loads((balde / digesto_arvore.ARQUIVO).read_text(encoding="utf-8"))
        assert base["task_id"] == task["task_id"] and base["code_revision"] == 0
        assert base["digesto"] == digesto_arvore.digesto(digesto_arvore.raiz(str(cwd)))
