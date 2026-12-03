"""Leitor do `gpu.json` do master-harness para os consumidores de embedding (programa "GPU por maquina").

`endpoint(papel, padrao)` e `keep_alive(papel, padrao)` dizem ao `skill_router` (e, por ele, ao `branch_sensor`) onde
esta o Ollama desta maquina e por quanto tempo ele segura o modelo (REQ-F9, AC-7.1 a AC-7.4).

Precedencia do endpoint: `HARNESS_OLLAMA_URL` > `~/.master-harness/gpu.json` > o padrao do consumidor. Sem `gpu.json`
(ou com um que nao vale) o resultado e exatamente o padrao: o comportamento de antes (AC-7.1).

O que o arquivo nao decide:
- o MODELO: e do consumidor, preso aos indices ja gerados (ASSUMPTION-010, AC-7.4); qualquer campo `modelo` e ignorado;
- ONDE rodar: o `gpu.json` nao grava `onde` (G1-02).

Um `gpu.json` vale como ausente quando: a `maquina` dele nao e a desta (`maquina-id` na casa), o `esquema` e
desconhecido, ele nao se le, ou o endpoint nao e loopback (G1-08, G1-18). Cada recusa fica em log e nunca levanta: o
leitor roda no caminho de todo prompt e um defeito aqui nao pode derrubar o hook.

A casa e a do `mh`: `MASTER_HARNESS_HOME` ou `~/.master-harness`. Este modulo nao importa o `mh` (custaria o import a
cada prompt); le os dois JSON direto.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any
from urllib.parse import urlparse

_log = logging.getLogger("harness.gpu_papel")

ESQUEMA = 1
LOOPBACK = frozenset({"127.0.0.1", "localhost", "::1"})


def _casa() -> str:
    return os.environ.get("MASTER_HARNESS_HOME") or os.path.join(os.path.expanduser("~"), ".master-harness")


def _ler_json(caminho: str) -> Any:
    with open(caminho, encoding="utf-8") as fh:
        return json.load(fh)


def _papeis() -> dict[str, Any]:
    """Os papeis do `gpu.json` desta maquina, ou `{}` se ele nao vale (cada motivo vira uma linha de log)."""
    casa = _casa()
    try:
        dados = _ler_json(os.path.join(casa, "gpu.json"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        _log.warning("gpu.json ilegivel (%s: %s)", type(exc).__name__, exc)
        return {}
    if not isinstance(dados, dict) or dados.get("esquema") != ESQUEMA:
        _log.warning("gpu.json com esquema desconhecido: ignorado")
        return {}
    try:
        identidade = _ler_json(os.path.join(casa, "maquina-id"))
    except (OSError, ValueError) as exc:
        _log.warning("maquina-id ilegivel (%s: %s): gpu.json ignorado", type(exc).__name__, exc)
        return {}
    # o criterio do `mh` (`perfil.identidade`): so o `id` de uma identidade do esquema 1 vale (M6)
    if not isinstance(identidade, dict) or identidade.get("esquema") != ESQUEMA:
        _log.warning("maquina-id com esquema desconhecido: gpu.json ignorado")
        return {}
    ident = identidade.get("id")
    if not isinstance(ident, str) or dados.get("maquina") != ident:
        _log.warning("gpu.json de outra maquina (%r, esta e %r): ignorado", dados.get("maquina"), ident)
        return {}
    papeis = dados.get("papeis")
    return papeis if isinstance(papeis, dict) else {}


def _papel(papel: str) -> dict[str, Any]:
    entrada = _papeis().get(papel)
    return entrada if isinstance(entrada, dict) else {}


def endpoint(papel: str, padrao: str) -> str:
    """O endpoint do Ollama para `papel`: `HARNESS_OLLAMA_URL`, senao o `gpu.json`, senao `padrao`."""
    do_ambiente = os.environ.get("HARNESS_OLLAMA_URL")
    if do_ambiente:
        return do_ambiente
    try:
        valor = _papel(papel).get("endpoint")
        if not valor:
            return padrao
        host = urlparse(str(valor)).hostname
        if host not in LOOPBACK:
            _log.warning("gpu.json: endpoint de %s nao e loopback (%r): ignorado", papel, valor)
            return padrao
        return str(valor)
    except Exception as exc:
        _log.warning("gpu.json: leitura de %s falhou (%s: %s)", papel, type(exc).__name__, exc)
        return padrao


def keep_alive(papel: str, padrao: str | None) -> str | None:
    """O `keep_alive` do `gpu.json` para `papel` (valor por pedido, G1-18), senao `padrao`."""
    try:
        valor = _papel(papel).get("keep_alive")
    except Exception as exc:
        _log.warning("gpu.json: leitura de %s falhou (%s: %s)", papel, type(exc).__name__, exc)
        return padrao
    if isinstance(valor, str) and valor.strip():
        return valor.strip()
    return padrao
