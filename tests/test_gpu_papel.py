"""O leitor do `gpu.json` (`hooks/gpu_papel.py`) e a ligacao dele no `skill_router`.

Spec de GPU por maquina (master-harness): REQ-F9, AC-7.1 a AC-7.4, G1-02, G1-08, G1-18, ASSUMPTION-010. Precedencia do
endpoint: `HARNESS_OLLAMA_URL` > `gpu.json` > o padrao do consumidor. Nada aqui le a casa real: `MASTER_HARNESS_HOME`
aponta para uma pasta de teste.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(os.environ["HARNESS_PLUGIN_ROOT"])
sys.path.insert(0, str(ROOT / "hooks"))

import gpu_papel

# O literal de hoje em `skill_router.py` (oraculo de AC-7.1): o valor que o consumidor tinha antes do `gpu.json`.
CONSTANTE_ATUAL = "http://127.0.0.1:11434"
KEEP_ALIVE_ATUAL = "30m"
MODELO_ATUAL = "nomic-embed-text-v2-moe"
PAPEL = "embed-interativo"


@pytest.fixture
def casa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    pasta = tmp_path / "casa"
    pasta.mkdir()
    monkeypatch.setenv("MASTER_HARNESS_HOME", str(pasta))
    monkeypatch.delenv("HARNESS_OLLAMA_URL", raising=False)
    identidade = {"esquema": 1, "id": "desktop", "machine_guid": "g"}
    (pasta / "maquina-id").write_text(json.dumps(identidade), encoding="utf-8")
    return pasta


def _gpu_json(casa: Path, *, maquina: str = "desktop", esquema: int = 1, **papel: object) -> None:
    corpo = {"endpoint": "http://127.0.0.1:11500", "keep_alive": "2h", **papel}
    (casa / "gpu.json").write_text(json.dumps({
        "esquema": esquema, "maquina": maquina, "gerado_em": "2026-12-01T00:00:00Z", "fonte_sha256": "x",
        "papeis": {PAPEL: corpo},
    }), encoding="utf-8")


def _skill_router():
    spec = importlib.util.spec_from_file_location("skill_router_gpu", ROOT / "hooks" / "skill_router.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_sem_json_constante_atual(casa: Path) -> None:
    """AC-7.1: sem `gpu.json`, o valor e exatamente o de hoje; o `skill_router` carregado enxerga o mesmo."""
    assert gpu_papel.endpoint(PAPEL, CONSTANTE_ATUAL) == CONSTANTE_ATUAL
    assert gpu_papel.keep_alive(PAPEL, KEEP_ALIVE_ATUAL) == KEEP_ALIVE_ATUAL
    assert gpu_papel.keep_alive(PAPEL, None) is None
    assert _skill_router().OLLAMA_URL == CONSTANTE_ATUAL


def test_json_vale(casa: Path) -> None:
    """AC-7.2: endpoint e keep_alive do papel, sem variavel de ambiente."""
    _gpu_json(casa)

    assert gpu_papel.endpoint(PAPEL, CONSTANTE_ATUAL) == "http://127.0.0.1:11500"
    assert gpu_papel.keep_alive(PAPEL, KEEP_ALIVE_ATUAL) == "2h"
    assert _skill_router().OLLAMA_URL == "http://127.0.0.1:11500"


def test_env_vence(casa: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """AC-7.3: `HARNESS_OLLAMA_URL` vence o JSON."""
    _gpu_json(casa)
    monkeypatch.setenv("HARNESS_OLLAMA_URL", "http://127.0.0.1:9")

    assert gpu_papel.endpoint(PAPEL, CONSTANTE_ATUAL) == "http://127.0.0.1:9"
    assert _skill_router().OLLAMA_URL == "http://127.0.0.1:9"


def test_modelo_do_json_ignorado(casa: Path) -> None:
    """AC-7.4: um campo `modelo` no JSON nao muda o modelo do consumidor (ASSUMPTION-010)."""
    _gpu_json(casa, modelo="outro-modelo:9b")

    assert gpu_papel.endpoint(PAPEL, CONSTANTE_ATUAL) == "http://127.0.0.1:11500"
    assert not hasattr(gpu_papel, "modelo")
    assert _skill_router().EMBED_MODEL == MODELO_ATUAL


def test_json_de_outra_maquina_vale_como_ausente(casa: Path) -> None:
    _gpu_json(casa, maquina="notebook")

    assert gpu_papel.endpoint(PAPEL, CONSTANTE_ATUAL) == CONSTANTE_ATUAL
    assert gpu_papel.keep_alive(PAPEL, KEEP_ALIVE_ATUAL) == KEEP_ALIVE_ATUAL


def test_esquema_desconhecido_vale_como_ausente(casa: Path) -> None:
    _gpu_json(casa, esquema=2)

    assert gpu_papel.endpoint(PAPEL, CONSTANTE_ATUAL) == CONSTANTE_ATUAL


def test_sem_identidade_vale_como_ausente(casa: Path) -> None:
    """Sem `maquina-id` nao ha como saber de quem e o arquivo: ele nao vale."""
    _gpu_json(casa)
    (casa / "maquina-id").unlink()

    assert gpu_papel.endpoint(PAPEL, CONSTANTE_ATUAL) == CONSTANTE_ATUAL


@pytest.mark.parametrize("identidade", [{"id": "desktop"}, {"esquema": 2, "id": "desktop"}, ["desktop"]])
def test_identidade_fora_do_esquema_1_vale_como_ausente(casa: Path, identidade: object) -> None:
    """M6: o `id` so vale numa identidade do esquema 1, como no `mh` (`perfil.identidade`); senao o gpu.json cai."""
    _gpu_json(casa)
    (casa / "maquina-id").write_text(json.dumps(identidade), encoding="utf-8")

    assert gpu_papel.endpoint(PAPEL, CONSTANTE_ATUAL) == CONSTANTE_ATUAL


def test_endpoint_fora_do_loopback_e_ignorado(casa: Path, caplog: pytest.LogCaptureFixture) -> None:
    """G1-18: so loopback; o outro e ignorado com log, e o keep_alive do mesmo papel segue valendo."""
    _gpu_json(casa, endpoint="http://10.1.2.3:11434")

    with caplog.at_level("WARNING", logger="harness.gpu_papel"):
        assert gpu_papel.endpoint(PAPEL, CONSTANTE_ATUAL) == CONSTANTE_ATUAL
    assert "loopback" in caplog.text
    assert gpu_papel.keep_alive(PAPEL, KEEP_ALIVE_ATUAL) == "2h"


@pytest.mark.parametrize("conteudo", ["{nao e json", "[]", '{"esquema": 1, "maquina": "desktop", "papeis": []}'])
def test_json_ilegivel_ou_torto_nunca_levanta(casa: Path, conteudo: str) -> None:
    (casa / "gpu.json").write_text(conteudo, encoding="utf-8")

    assert gpu_papel.endpoint(PAPEL, CONSTANTE_ATUAL) == CONSTANTE_ATUAL
    assert gpu_papel.keep_alive(PAPEL, KEEP_ALIVE_ATUAL) == KEEP_ALIVE_ATUAL


def test_papel_ausente_no_json_cai_no_padrao(casa: Path) -> None:
    _gpu_json(casa)

    assert gpu_papel.endpoint("ocr", CONSTANTE_ATUAL) == CONSTANTE_ATUAL
    assert gpu_papel.keep_alive("ocr", None) is None


def test_o_embed_vai_ao_endpoint_e_ao_keep_alive_do_json(casa: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """De ponta a ponta no consumidor: o pedido de embedding sai para o endpoint do JSON, com o keep_alive do JSON e
    com o modelo do consumidor."""
    recebidos: list[dict] = []

    class Falso(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            recebidos.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            corpo = json.dumps({"embeddings": [[3.0, 4.0]]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def log_message(self, *args: object) -> None:
            pass

    srv = HTTPServer(("127.0.0.1", 0), Falso)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        _gpu_json(casa, endpoint=f"http://127.0.0.1:{srv.server_port}", modelo="outro-modelo:9b")
        sr = _skill_router()

        vetor = sr.embed_query("uma pergunta qualquer")
    finally:
        srv.shutdown()
        srv.server_close()

    assert vetor == pytest.approx([0.6, 0.8])
    assert recebidos[0]["keep_alive"] == "2h"
    assert recebidos[0]["model"] == MODELO_ATUAL
