"""Ponteiros entre o SKILL.md e a pasta `references/` da mesma skill.

O host recoloca no contexto, depois de cada compact, o corpo inteiro de toda skill
ja invocada; `references/` so entra quando o SKILL.md manda ler. Por isso o
SKILL.md guarda o nucleo e a referencia guarda o porque (spec
`docs/specs/skills-enxutas-spec-light.md`). Esse corte cria um modo de falha que
nada mais pega: ponteiro para arquivo renomeado ou apagado, e a regra some em
silencio; ou arquivo que nenhum SKILL.md cita, e ninguem o le (foi o destino dos
cinco arquivos v1 de `harness-workflow/references/`, orfaos de abril a dezembro
de 2026).

Receita de comando fica no SKILL.md: `test_receita_do_manual.py` so varre o
SKILL.md, e receita movida para `references/` perde a checagem sem aviso.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

ROOT = Path(os.environ["HARNESS_PLUGIN_ROOT"])
SKILLS = ROOT / "skills"
PONTEIRO = re.compile(r"references/([A-Za-z0-9_.-]+\.md)")


def _ponteiros(skill_md: Path) -> set[str]:
    return set(PONTEIRO.findall(skill_md.read_text(encoding="utf-8")))


def test_todo_ponteiro_do_skill_md_aponta_para_arquivo_que_existe() -> None:
    quebrados: list[str] = []
    for skill_md in sorted(SKILLS.glob("*/SKILL.md")):
        for nome in sorted(_ponteiros(skill_md)):
            if not (skill_md.parent / "references" / nome).is_file():
                quebrados.append(f"{skill_md.relative_to(ROOT).as_posix()} -> references/{nome}")
    assert not quebrados, "ponteiro para referencia que nao existe:\n  " + "\n  ".join(quebrados)


def test_todo_arquivo_de_references_e_citado_pelo_proprio_skill_md() -> None:
    orfaos: list[str] = []
    for pasta in sorted(SKILLS.glob("*/references")):
        skill_md = pasta.parent / "SKILL.md"
        citados = _ponteiros(skill_md) if skill_md.is_file() else set()
        for arquivo in sorted(pasta.glob("*.md")):
            if arquivo.name not in citados:
                orfaos.append(arquivo.relative_to(ROOT).as_posix())
    assert not orfaos, "referencia que nenhum SKILL.md manda ler:\n  " + "\n  ".join(orfaos)
