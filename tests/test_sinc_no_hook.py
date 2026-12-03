"""Os hooks de SessionEnd, Stop e SessionStart chamam `mh.maquina.sinc.talvez` sem nunca bloquear.

Spec de GPU por maquina (master-harness): REQ-F12, AC-5.7, G1-29, G1-31, R24. Molde: `test_maquina_no_hook.py`: um `mh`
falso numa pasta de teste, achado pelo marcador `mh-root` da casa. O `talvez` falso so grava o que recebeu; nada aqui
lanca um `sair` de verdade nem le a casa real.

O contrato:
1. cada hook chama `talvez` com o gatilho dele, a casa, o proprio python e o cwd do payload;
2. so chama se o `mh` desta maquina tem `maquina sair --auto` (detectado por `--help`, cacheado por versao do `mh`);
3. `mh` ausente, import que levanta, `talvez` que levanta ou demora, ou lixo no stdin: retorno 0, uma linha de log.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(os.environ["HARNESS_PLUGIN_ROOT"])
PY_SH = ROOT / "hooks" / "py.sh"
HOOKS_JSON = ROOT / "hooks" / "hooks.json"

pytestmark = pytest.mark.skipif(not PY_SH.is_file(), reason="hook ausente")

TALVEZ_GRAVA = '''
import json, pathlib
def talvez(casa, *, python, cwd, gatilho, agora=None, lancar=None, env=None, raiz=None):
    pathlib.Path(casa, "talvez-" + gatilho + ".json").write_text(json.dumps(
        {"casa": str(casa), "python": python, "cwd": str(cwd), "gatilho": gatilho}))
'''

CLI_AJUDA = '''
import pathlib, sys
pathlib.Path(__file__).parent.joinpath("sondas").open("a").write("x\\n")
print("usage: mh maquina sair [--repo R]{auto}")
'''


def _mh_falso(raiz: Path, *, talvez: str | None = TALVEZ_GRAVA, auto: bool = True, init_sinc: str = "") -> Path:
    """Um `mh` com `mh.maquina.sinc.talvez`, o `cli_maquina.py` (chave de versao) e um `mh.cli` cujo `sair --help`
    cita (ou nao) `--auto` e conta as sondas num arquivo ao lado."""
    pacote = raiz / "mh"
    (pacote / "maquina").mkdir(parents=True)
    (pacote / "__init__.py").write_text("", encoding="utf-8")
    (pacote / "maquina" / "__init__.py").write_text("", encoding="utf-8")
    (pacote / "maquina" / "cli_maquina.py").write_text("# versao 1\n", encoding="utf-8")
    if talvez is not None:
        (pacote / "maquina" / "sinc.py").write_text(init_sinc + talvez, encoding="utf-8")
    (pacote / "cli.py").write_text(CLI_AJUDA.replace("{auto}", " [--auto]" if auto else ""), encoding="utf-8")
    return raiz


def _casa(tmp_path: Path, raiz_mh: Path | None) -> Path:
    casa = tmp_path / "casa"
    casa.mkdir(exist_ok=True)
    if raiz_mh is not None:
        (casa / "mh-root").write_text(str(raiz_mh) + "\n", encoding="utf-8")
    (casa / "interpretador").write_text(sys.executable + "\n", encoding="utf-8")
    return casa


def _env(tmp_path: Path, casa: Path, raiz_mh: Path | None, **extra: str) -> dict[str, str]:
    env = {
        **os.environ,
        "HOME": str(tmp_path / "home"),
        "USERPROFILE": str(tmp_path / "home"),
        "HARNESS_DIR": str(tmp_path / "harness"),
        "AI_BRAIN_PATH": str(tmp_path / "vault"),
        "VAULT_PATH": str(tmp_path / "vault"),
        "MASTER_HARNESS_HOME": str(casa),
        "PYTHONUTF8": "1",
    }
    env.pop("MH_SINC_AUTO", None)
    env.pop("PYTHONPATH", None)
    env.update(extra)
    if raiz_mh is not None and "PYTHONPATH" not in extra:
        env["PYTHONPATH"] = str(raiz_mh)  # o python que sonda o `--help` importa o `mh` falso, como o do ambiente real
    if not env.get("PYTHONPATH"):
        env.pop("PYTHONPATH", None)  # `PYTHONPATH=""` no `extra`: sem PYTHONPATH nenhum
    return env


def _repo(tmp_path: Path) -> Path:
    cwd = tmp_path / "repo"
    cwd.mkdir(exist_ok=True)
    return cwd


def _rodar(tmp_path: Path, casa: Path, raiz_mh: Path | None, script: str, args: list[str], evento: str,
           entrada: str | None = None, **extra: str) -> subprocess.CompletedProcess:
    """Roda o hook como o `hooks.json` o roda: `bash py.sh <script> <args>`, com o payload no stdin. O cwd do processo
    e outra pasta que a do payload, para provar de onde o gancho le o cwd."""
    outro = tmp_path / "cwd-do-processo"
    outro.mkdir(exist_ok=True)
    payload = entrada if entrada is not None else json.dumps(
        {"cwd": str(_repo(tmp_path)), "hook_event_name": evento})
    return subprocess.run(
        ["bash", str(PY_SH), script, *args], input=payload, capture_output=True, text=True, encoding="utf-8",
        errors="replace", check=False, env=_env(tmp_path, casa, raiz_mh, **extra), cwd=str(outro), timeout=120)


def _stop(tmp_path: Path, casa: Path, raiz: Path | None, **kw: str) -> subprocess.CompletedProcess:
    return _rodar(tmp_path, casa, raiz, "sinc_gancho.py", ["--gatilho", "stop"], "Stop", **kw)


def _log(tmp_path: Path) -> str:
    arquivo = tmp_path / "harness" / "sinc-gancho.log"
    return arquivo.read_text(encoding="utf-8") if arquivo.is_file() else ""


def _sondas(raiz: Path) -> int:
    arquivo = raiz / "mh" / "sondas"
    return len(arquivo.read_text(encoding="utf-8").splitlines()) if arquivo.is_file() else 0


# ------------------------------------------------------------------------------------ chama com o gatilho ----
def test_stop_chama_talvez_com_o_gatilho_a_casa_o_python_e_o_cwd_do_payload(tmp_path: Path) -> None:
    raiz = _mh_falso(tmp_path / "mh-falso")
    casa = _casa(tmp_path, raiz)

    r = _stop(tmp_path, casa, raiz)

    assert r.returncode == 0, r.stderr
    chamado = json.loads((casa / "talvez-stop.json").read_text(encoding="utf-8"))
    assert Path(chamado["casa"]) == casa
    assert Path(chamado["python"]).name.lower().startswith("python")
    assert Path(chamado["cwd"]) == _repo(tmp_path)


def test_session_start_chama_talvez_com_o_gatilho_session_start(tmp_path: Path) -> None:
    """R24: o inicio de sessao chama o `talvez`, que decide se ha lancamento interrompido para relancar."""
    raiz = _mh_falso(tmp_path / "mh-falso")
    casa = _casa(tmp_path, raiz)

    r = _rodar(tmp_path, casa, raiz, "sinc_gancho.py", ["--gatilho", "session-start"], "SessionStart")

    assert r.returncode == 0, r.stderr
    assert json.loads((casa / "talvez-session-start.json").read_text(encoding="utf-8"))["gatilho"] == "session-start"


def test_session_end_do_lifecycle_chama_talvez_com_o_gatilho_session_end(tmp_path: Path) -> None:
    raiz = _mh_falso(tmp_path / "mh-falso")
    casa = _casa(tmp_path, raiz)

    r = _rodar(tmp_path, casa, raiz, "harness-lifecycle.py", ["--event", "SessionEnd"], "SessionEnd")

    assert r.returncode == 0, r.stderr
    chamado = json.loads((casa / "talvez-session-end.json").read_text(encoding="utf-8"))
    assert Path(chamado["cwd"]) == _repo(tmp_path)


def test_o_hooks_json_liga_os_tres_eventos() -> None:
    """Stop e SessionStart rodam `sinc_gancho.py` com o gatilho deles; o SessionEnd e do `harness-lifecycle.py`
    (testado acima, que chama o gancho). Um evento sem a entrada seria o gancho sem chamador."""
    hooks = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))["hooks"]

    def comandos(evento: str) -> list[str]:
        return [h["command"] for grupo in hooks[evento] for h in grupo["hooks"]]

    assert any("sinc_gancho.py --gatilho stop" in c for c in comandos("Stop"))
    assert any("sinc_gancho.py --gatilho session-start" in c for c in comandos("SessionStart"))
    assert any("harness-lifecycle.py --event SessionEnd" in c for c in comandos("SessionEnd"))


# -------------------------------------------------------------------------------------------- nunca falha ----
def test_hook_mh_ausente_silencio(tmp_path: Path) -> None:
    """AC-5.7: sem `mh-root`, ou com a raiz que nao existe, retorno 0 e nada na saida."""
    for casa in (_casa(tmp_path, None), _casa(tmp_path, tmp_path / "nao-existe")):
        r = _stop(tmp_path, casa, None)

        assert r.returncode == 0, r.stderr
        assert r.stdout == ""


def test_hook_mh_sem_o_modulo_sinc_silencio(tmp_path: Path) -> None:
    """Um `mh` anterior a sincronia automatica: sem `mh.maquina.sinc`, silencio e retorno 0."""
    raiz = _mh_falso(tmp_path / "mh-falso", talvez=None)

    r = _stop(tmp_path, _casa(tmp_path, raiz), raiz)

    assert r.returncode == 0, r.stderr
    assert r.stdout == ""


def test_hook_mh_levanta_retorna_0(tmp_path: Path) -> None:
    """Import do `sinc` que levanta: retorno 0, e o motivo fica no log."""
    raiz = _mh_falso(tmp_path / "mh-falso", init_sinc="raise RuntimeError('import quebrado')\n")

    r = _stop(tmp_path, _casa(tmp_path, raiz), raiz)

    assert r.returncode == 0, r.stderr
    assert "RuntimeError: import quebrado" in _log(tmp_path)


def test_hook_talvez_levanta_retorna_0(tmp_path: Path) -> None:
    corpo = "def talvez(*a, **k):\n    raise ValueError('manifesto podre')\n"
    raiz = _mh_falso(tmp_path / "mh-falso", talvez=corpo)

    r = _stop(tmp_path, _casa(tmp_path, raiz), raiz)

    assert r.returncode == 0, r.stderr
    assert "ValueError: manifesto podre" in _log(tmp_path)


def test_session_end_com_talvez_que_levanta_ainda_fecha_com_0(tmp_path: Path) -> None:
    corpo = "def talvez(*a, **k):\n    raise ValueError('manifesto podre')\n"
    raiz = _mh_falso(tmp_path / "mh-falso", talvez=corpo)

    r = _rodar(tmp_path, _casa(tmp_path, raiz), raiz, "harness-lifecycle.py", ["--event", "SessionEnd"], "SessionEnd")

    assert r.returncode == 0, r.stderr
    assert "ValueError: manifesto podre" in _log(tmp_path)


@pytest.mark.parametrize("entrada", ["", "isto nao e json", "[1, 2]", "null"])
def test_hook_stdin_torto_retorna_0(tmp_path: Path, entrada: str) -> None:
    raiz = _mh_falso(tmp_path / "mh-falso")

    r = _rodar(tmp_path, _casa(tmp_path, raiz), raiz, "sinc_gancho.py", ["--gatilho", "stop"], "Stop", entrada=entrada)

    assert r.returncode == 0, r.stderr


def test_talvez_que_demora_nao_prende_o_hook() -> None:
    """O prazo: `_com_prazo` devolve False e o hook segue, sem esperar a funcao lenta."""
    spec = importlib.util.spec_from_file_location("sinc_gancho_prazo", ROOT / "hooks" / "sinc_gancho.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    inicio = time.monotonic()

    assert mod._com_prazo(lambda: time.sleep(30), 0.3) is False

    assert time.monotonic() - inicio < 5
    assert mod._com_prazo(lambda: None, 5) is True


# ------------------------------------------------------------------------ capacidade `--auto` (G1-29) ----
def test_hook_sem_auto_nao_lanca(tmp_path: Path) -> None:
    """G1-29: o `sair --help` do `mh` desta maquina nao cita `--auto`: o `talvez` nao e chamado, e o log diz por que."""
    raiz = _mh_falso(tmp_path / "mh-falso", auto=False)
    casa = _casa(tmp_path, raiz)

    r = _stop(tmp_path, casa, raiz)

    assert r.returncode == 0, r.stderr
    assert not (casa / "talvez-stop.json").exists()
    assert "--auto" in _log(tmp_path)


def test_deteccao_que_nao_conclui_nao_lanca(tmp_path: Path) -> None:
    """Sem como saber (o `mh.cli` nao existe para esse python), nao lanca."""
    raiz = _mh_falso(tmp_path / "mh-falso")
    (raiz / "mh" / "cli.py").unlink()
    casa = _casa(tmp_path, raiz)

    r = _stop(tmp_path, casa, raiz)

    assert r.returncode == 0, r.stderr
    assert not (casa / "talvez-stop.json").exists()


def test_a_deteccao_e_cacheada_por_versao_do_mh(tmp_path: Path) -> None:
    """A sonda e um subprocesso: roda uma vez por versao do `mh`, nao a cada Stop."""
    raiz = _mh_falso(tmp_path / "mh-falso")
    casa = _casa(tmp_path, raiz)

    _stop(tmp_path, casa, raiz)
    _stop(tmp_path, casa, raiz)
    _stop(tmp_path, casa, raiz)

    assert _sondas(raiz) == 1
    assert (casa / "talvez-stop.json").is_file()

    # o `mh` muda (outro tamanho em `cli_maquina.py`): a versao muda e a sonda roda de novo
    (raiz / "mh" / "maquina" / "cli_maquina.py").write_text("# versao 2, maior\n", encoding="utf-8")
    _stop(tmp_path, casa, raiz)

    assert _sondas(raiz) == 2


def test_mh_sinc_auto_zero_desliga_tudo_sem_sonda(tmp_path: Path) -> None:
    raiz = _mh_falso(tmp_path / "mh-falso")
    casa = _casa(tmp_path, raiz)

    r = _stop(tmp_path, casa, raiz, MH_SINC_AUTO="0")

    assert r.returncode == 0, r.stderr
    assert not (casa / "talvez-stop.json").exists()
    assert _sondas(raiz) == 0


# ------------------------------------------------------------------------------------------- rodada 1 ----
def _gancho():
    spec = importlib.util.spec_from_file_location("sinc_gancho_r1", ROOT / "hooks" / "sinc_gancho.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_sonda_que_nao_conclui_tambem_e_cacheada_por_10_min(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """G1-29: se o `mh` nao e importavel pelo python da sonda, cada Stop nao pode pagar um subprocesso de ate 5 s.
    O `None` fica no cache (mesma chave) por 10 min: dentro dele nao sonda e nao lanca; depois sonda de novo."""
    raiz = _mh_falso(tmp_path / "mh-falso")
    monkeypatch.setenv("HARNESS_DIR", str(tmp_path / "harness"))
    mod = _gancho()
    chamadas: list[int] = []

    def sonda_muda(python: str, raiz: str) -> None:
        chamadas.append(1)

    agora = [1000.0]
    monkeypatch.setattr(mod.time, "time", lambda: agora[0])

    assert mod.tem_auto("py", str(raiz), sondar=sonda_muda) is False
    agora[0] += 599
    assert mod.tem_auto("py", str(raiz), sondar=sonda_muda) is False
    assert len(chamadas) == 1

    agora[0] += 2  # passou de 10 min
    assert mod.tem_auto("py", str(raiz), sondar=sonda_muda) is False
    assert len(chamadas) == 2


def test_sonda_que_falha_nao_repete_a_cada_stop(tmp_path: Path) -> None:
    """De ponta a ponta: o `sair --help` sai com erro; tres Stops seguidos, uma sonda so, e nada lancado."""
    raiz = _mh_falso(tmp_path / "mh-falso")
    (raiz / "mh" / "cli.py").write_text(
        "import pathlib, sys\npathlib.Path(__file__).parent.joinpath('sondas').open('a').write('x\\n')\n"
        "sys.exit(2)\n", encoding="utf-8")
    casa = _casa(tmp_path, raiz)

    for _ in range(3):
        assert _stop(tmp_path, casa, raiz).returncode == 0

    assert _sondas(raiz) == 1
    assert not (casa / "talvez-stop.json").exists()


def test_a_soma_dos_prazos_cabe_no_timeout_do_hooks_json() -> None:
    """Sonda + `talvez` no pior caso tem de terminar antes do timeout do host, que mata o processo sem log."""
    mod = _gancho()
    hooks = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))["hooks"]
    timeouts = [h["timeout"] for evento in ("Stop", "SessionStart") for g in hooks[evento] for h in g["hooks"]
                if "sinc_gancho.py" in h["command"]]

    assert len(timeouts) == 2
    assert min(timeouts) > mod.PRAZO_DETECCAO_S + mod.PRAZO_TALVEZ_S


# --------------------------------------------------------------------------------- revisao final (I3, T11) ----
def test_a_sonda_roda_na_raiz_do_mh_sem_pythonpath(tmp_path: Path) -> None:
    """I3: o `-m` da sonda importa do cwd. Sem PYTHONPATH (o hook real nao tem), a sonda so acha o `mh` do `mh-root`
    se roda com `cwd` nele; rodando na casa, nao acha, e o `talvez` nunca e chamado."""
    raiz = _mh_falso(tmp_path / "mh-falso")
    casa = _casa(tmp_path, raiz)

    r = _stop(tmp_path, casa, raiz, PYTHONPATH="")

    assert r.returncode == 0, r.stderr
    assert _sondas(raiz) == 1
    assert (casa / "talvez-stop.json").is_file(), _log(tmp_path)


@pytest.mark.parametrize("ate", [["1"], {"x": 1}])
def test_cache_com_ate_torto_sonda_de_novo_e_lanca(tmp_path: Path, ate: object) -> None:
    """T11: um `sinc-capacidade.json` com `ate` torto (TypeError no `float`) nao desliga a sincronizacao ate o `mh`
    mudar de versao: o cache e ignorado, a sonda roda de novo e o `talvez` e chamado."""
    raiz = _mh_falso(tmp_path / "mh-falso")
    casa = _casa(tmp_path, raiz)
    harness = tmp_path / "harness"
    harness.mkdir()
    versao = _gancho()._versao_do_mh(str(raiz))
    (harness / "sinc-capacidade.json").write_text(
        json.dumps({"versao": versao, "python": sys.executable, "auto": None, "ate": ate}), encoding="utf-8")

    r = _stop(tmp_path, casa, raiz)

    assert r.returncode == 0, r.stderr
    assert (casa / "talvez-stop.json").is_file(), _log(tmp_path)
