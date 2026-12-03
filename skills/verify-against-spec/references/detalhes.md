# verify-against-spec — detalhes

> O exemplo de parse e o porquê de cada regra do Workflow. A regra em vigor é a do
> `SKILL.md`. Leia quando precisar extrair os itens da spec, ou quando uma regra
> parecer dispensável.

## Objetivo, ponto 0 — por que conferir a suposição

Os pontos 1–5 perguntam *o requisito foi cumprido?*; este pergunta *o requisito ainda está correto?*. Requisito bem implementado sobre premissa caída passa nos outros cinco e continua errado.

## Passo 2 — exemplo de parse

Exemplo de parse em Python:

```python
import re
from pathlib import Path

def parse_spec(spec_path: Path) -> dict:
    text = spec_path.read_text(encoding="utf-8")
    return {
        "reqs": re.findall(r"^- REQ-(\d+):\s*(.+)$", text, re.M),
        "acs": re.findall(r"^\s*AC-(\d+):\s*Given\s+(.+?)\s+When\s+(.+?)\s+Then\s+(.+)$", text, re.M),
        "stories": re.findall(r"^###\s*(P[123])\s*User Story:\s*(.+)$", text, re.M),
        "boundaries": re.findall(r"^- (ALWAYS|NEVER|ASK):\s*(.+)$", text, re.M),
        "success": re.findall(r"^- Success:\s*(.+)$", text, re.M),
        "clarifications": re.findall(r"\[NEEDS CLARIFICATION\]", text),
        "assumptions": re.findall(
            r"\*\*ASSUMPTION-(\d+)\*\*:\s*(.+?)\s*·.*?justifica:\s*(.+)$", text, re.M
        ),
    }
```

## Passo 4 — `NAO_OBSERVADO` contra `ORFAO`

Quem lê "1 REQ órfão" vai atrás do código; quem lê "1 REQ não observado" vai atrás do ambiente. São trabalhos diferentes.

Por que todo `NAO_OBSERVADO` carrega o porquê: Sem isso ele vira um jeito educado de dizer "pulei".

## Passo 4b — suposição contra objetivo

São perguntas diferentes e falham em momentos diferentes. Código que cumpre um
requisito construído sobre uma premissa que deixou de valer passa nos passos 4 e
5 sem um arranhão — e está errado.

Suposição `por inferência` que fica `NAO_OBSERVADO` é o pior
caso — ninguém confirmou quando foi escrita e ninguém confirmou agora.

## Passo 4c — raio de impacto

`impact.py` já faz blast radius — a única novidade é a **entrada ser uma
suposição em vez de um diff**.

Re-execução automática sobre suposição
quebrada é como se perde um dia de trabalho em silêncio.

A suposição riscada fica no arquivo porque: É o que impede alguém de reintroduzir
a mesma premissa daqui a três meses.

## Passo 5 — teste que sabe falhar

Um teste que passaria de qualquer jeito é indistinguível de um teste correto enquanto o código estiver certo, e some no dia em que o código quebrar.

É a mesma ideia que o `health-check.sh` já aplica a hooks — o meta-teste troca o hook por `INERT_HOOK` e exige que o health-check reprove. Aqui ela vale para o teste em vez do detector: em ambos, o que se prova é que a coisa **detecta ausência**, não que ela roda.

## Passo 7b — relatório de subagente

Um agente que diz "implementei X e os testes passam" pode ter tocado outro arquivo, tocado nenhum, ou passado por um caminho diferente do que descreve — e nada disso aparece no texto que ele devolve.
