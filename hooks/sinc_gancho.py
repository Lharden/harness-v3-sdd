"""Gancho da sincronia automatica entre as maquinas: SessionEnd, Stop e SessionStart chamam `mh.maquina.sinc.talvez`.

Spec de GPU por maquina: REQ-F12, AC-5.7, G1-29, G1-31 e R24 (o SessionStart relanca o `sair --auto` interrompido). Quem
decide se lanca, para qual repo e com que intervalo e `sinc.talvez`; este modulo so o chama, pelo mesmo caminho dos
avisos de maquina: a casa do `mh` (`MASTER_HARNESS_HOME` ou `~/.master-harness`), o marcador `mh-root` com a raiz, e o
`python` e o proprio interpretador do hook (o nomeado em `interpretador`, escolhido por `py.sh`).

Regras:
- NUNCA bloqueia nem falha (AC-5.7): `mh` ausente, import que levanta, `talvez` que levanta ou demora, tudo vira uma
  linha em `$HARNESS_DIR/sinc-gancho.log` e o retorno e 0. `talvez` roda numa thread com prazo; passado o prazo o hook
  segue sem ela.
- So lanca se o `mh` desta maquina conhece `maquina sair --auto` (G1-29). A deteccao e `python -m mh.cli maquina sair
  --help` conter `--auto`, e o resultado fica em `$HARNESS_DIR/sinc-capacidade.json` com a "versao" do `mh` como chave
  (o tamanho e a data de `mh/maquina/cli_maquina.py` da raiz, que mudam quando o `mh` muda): o subprocesso so roda de
  novo quando o `mh` muda. Detectou que nao tem, ou nao conseguiu detectar: nao lanca.
- Sem git e sem rede (G1-31): o hook so le arquivos. O unico subprocesso e a deteccao, uma vez por versao.
- `MH_SINC_AUTO=0` desliga tudo, antes de qualquer custo.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

GATILHOS = ("stop", "session-end", "session-start")
# Pior caso do hook: sonda + `talvez` = 7 s, folgado sob o `timeout: 10` do `hooks.json` (o host mata sem log).
PRAZO_TALVEZ_S = 4.0
PRAZO_DETECCAO_S = 3.0
VALIDADE_SEM_RESPOSTA_S = 600.0
CAPACIDADE = "sinc-capacidade.json"
LOG = "sinc-gancho.log"


def _dir_harness() -> Path:
    return Path(os.environ.get("HARNESS_DIR") or Path.home() / ".claude" / "harness")


def _registrar(texto: str, *args: object) -> None:
    """Uma linha em `sinc-gancho.log`. Nunca levanta (o log tambem nao pode derrubar o hook)."""
    try:
        pasta = _dir_harness()
        pasta.mkdir(parents=True, exist_ok=True)
        from datetime import datetime, timezone

        with open(pasta / LOG, "a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now(timezone.utc).isoformat()} {texto % args}\n")
    except Exception:
        pass


def _versao_do_mh(raiz: str) -> str | None:
    """A chave de cache: tamanho e data do `cli_maquina.py` do `mh` (sem git e sem subprocesso)."""
    try:
        st = os.stat(os.path.join(raiz, "mh", "maquina", "cli_maquina.py"))
    except OSError:
        return None
    return f"{st.st_size}:{st.st_mtime_ns}"


def _sondar_auto(python: str, raiz: str) -> bool | None:
    """`--auto` aparece no `--help` do `sair`? `None` quando nao deu para saber (prazo, sem `mh` nesse python).
    Roda com `cwd` na raiz do `mh` (`mh-root`): o `-m` importa primeiro do cwd, e a sonda tem de ver o mesmo `mh` que o
    `talvez` importa e lanca (I3 da revisao de GPU)."""
    try:
        r = subprocess.run(
            [python, "-m", "mh.cli", "maquina", "sair", "--help"], capture_output=True, text=True, encoding="utf-8",
            errors="replace", stdin=subprocess.DEVNULL, cwd=raiz, timeout=PRAZO_DETECCAO_S, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        _registrar("deteccao de --auto falhou: %s: %s", type(exc).__name__, exc)
        return None
    if r.returncode != 0:
        _registrar("deteccao de --auto: o `sair --help` saiu com %s", r.returncode)
        return None
    return "--auto" in (r.stdout or "")


def tem_auto(python: str, raiz: str, *, sondar: Callable[[str, str], bool | None] = _sondar_auto) -> bool:
    """O `mh` desta maquina sabe `sair --auto`? Cache por versao do `mh` em `$HARNESS_DIR/sinc-capacidade.json`."""
    versao = _versao_do_mh(raiz)
    arquivo = _dir_harness() / CAPACIDADE
    if versao is not None:
        try:
            salvo = json.loads(arquivo.read_text(encoding="utf-8"))
            if salvo.get("versao") == versao and salvo.get("python") == python:
                if isinstance(salvo.get("auto"), bool):
                    return salvo["auto"]
                # sonda sem resposta (G1-29): vale 10 min, sem repetir o subprocesso a cada Stop
                if salvo.get("auto") is None and time.time() < float(salvo.get("ate") or 0):
                    return False
        except (OSError, ValueError, AttributeError, TypeError):  # T11: `ate` torto (lista, objeto) e cache ilegivel
            pass
    achou = sondar(python, raiz)
    if versao is not None:
        registro = {"versao": versao, "python": python, "auto": achou}
        if achou is None:
            registro["ate"] = time.time() + VALIDADE_SEM_RESPOSTA_S
        try:
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            arquivo.write_text(json.dumps(registro), encoding="utf-8")
        except OSError as exc:
            _registrar("nao gravou %s: %s", CAPACIDADE, exc)
    return bool(achou)


def _com_prazo(fn: Callable[[], object], prazo_s: float) -> bool:
    """Roda `fn` numa thread de fundo; `False` se passou do prazo ou se levantou (a excecao vai ao log)."""
    erro: list[BaseException] = []

    def alvo() -> None:
        try:
            fn()
        except BaseException as exc:
            erro.append(exc)

    t = threading.Thread(target=alvo, daemon=True)
    t.start()
    t.join(prazo_s)
    if t.is_alive():
        _registrar("sinc.talvez passou de %.1f s: o hook segue sem ela", prazo_s)
        return False
    if erro:
        _registrar("sinc.talvez levantou %s: %s", type(erro[0]).__name__, erro[0])
        return False
    return True


def disparar(gatilho: str, payload: dict | None = None) -> bool:
    """Chama `sinc.talvez` para `gatilho`. `True` se a chamada ocorreu (lancar ou nao e do `talvez`); nunca levanta."""
    try:
        if os.environ.get("MH_SINC_AUTO") == "0":
            return False
        payload = payload if isinstance(payload, dict) else {}
        casa = os.environ.get("MASTER_HARNESS_HOME") or os.path.join(os.path.expanduser("~"), ".master-harness")
        try:
            with open(os.path.join(casa, "mh-root"), encoding="utf-8") as fh:
                raiz = fh.readline(4096).strip()
        except OSError:
            return False
        if not raiz or not os.path.isdir(raiz):
            return False
        if raiz not in sys.path:
            sys.path.insert(0, raiz)
        try:
            from mh.maquina import sinc
        except ModuleNotFoundError as exc:
            if exc.name in ("mh", "mh.maquina", "mh.maquina.sinc"):
                return False  # mh antigo ou ausente: silencio, como nos avisos
            _registrar("import do mh.maquina.sinc falhou: %s: %s", type(exc).__name__, exc)
            return False
        except Exception as exc:
            _registrar("import do mh.maquina.sinc falhou: %s: %s", type(exc).__name__, exc)
            return False
        if not tem_auto(sys.executable, raiz):
            _registrar("%s: o mh desta maquina nao tem `maquina sair --auto`: nao lanca", gatilho)
            return False
        cwd = Path(str(payload.get("cwd") or os.getcwd()))
        return _com_prazo(
            lambda: sinc.talvez(casa, python=sys.executable, cwd=cwd, gatilho=gatilho), PRAZO_TALVEZ_S)
    except BaseException as exc:
        _registrar("gancho %s falhou: %s: %s", gatilho, type(exc).__name__, exc)
        return False


def main(argv: list[str] | None = None) -> int:
    """Ponto de entrada dos hooks Stop e SessionStart do `hooks.json`: le o payload do stdin e retorna sempre 0."""
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--gatilho", choices=GATILHOS, required=True)
        args, _ = ap.parse_known_args(argv)
        try:
            payload = json.load(sys.stdin)
        except (ValueError, OSError):
            payload = {}
        disparar(args.gatilho, payload)
    except BaseException as exc:
        _registrar("main falhou: %s: %s", type(exc).__name__, exc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
