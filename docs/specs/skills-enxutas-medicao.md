# Skills enxutas — medição antes/depois e decisão por skill

Spec: `docs/specs/skills-enxutas-spec-light.md`. Ramo `chore/skills-enxutas`, base `c0caff2`.
Medido em 2026-12-02, no notebook.

## Por que medir em tokens de produção

O host recoloca no contexto, depois de cada compact, o corpo inteiro de toda skill já
invocada (D3 do diagnóstico de 02/12, sessão WPC). O custo que importa é o do modelo
que recebe o texto, e a aproximação do repositório não serve para ele: o
`tools/arsenal.py:170` usa `CHARS_POR_TOKEN = 4`, mas, para estas skills em
português com Markdown e código, a razão medida é de 2,3 a 2,6 bytes por token.
Por isso a conta chars÷4 subestima cerca de 1,7×.

**Instrumento.** Um subagente `claude-opus-5-5`, o mesmo modelo da sessão, lê cada
arquivo com a ferramenta Read, uma chamada por mensagem e sem texto entre elas. O
custo de cada arquivo é o delta de `usage` (`input` + `cache_creation` + `cache_read`)
entre a chamada que o lê e a seguinte.

Dois arquivos de calibração tiram o que não é a skill:
- 1 linha → `a = 144` tokens por chamada;
- 500 linhas vazias → `b = 2,994` tokens por linha numerada pelo Read.

**tokens líquidos** = delta − a − b × linhas. É o custo do texto como o Skill tool o
injeta (sem numeração de linha). A primeira chamada de cada rodada sai fora: o delta
dela inclui o arranque do subagente.

**Repetibilidade.** A segunda rodada, independente, releu os quatro arquivos de
controle e reproduziu os mesmos deltas exatos: 144, 1 641, 16 984 e 10 100.

## Antes (main `c0caff2`, as 17 skills)

| Skill | bytes | caracteres | linhas | delta Read | tokens (líquido) | bytes/token | chars÷4 (arsenal.py) |
|---|---:|---:|---:|---:|---:|---:|---:|
| harness-workflow | 35888 | 35071 | 533 | 16984 | 15244 | 2.35 | 8768 |
| verify-against-spec | 21941 | 21307 | 382 | 10100 | 8812 | 2.49 | 5327 |
| branch-out | 10309 | 10032 | 226 | 5181 | 4360 | 2.36 | 2508 |
| write-spec | 10040 | 9770 | 185 | 4767 | 4069 | 2.47 | 2442 |
| assimilar | 9682 | 9378 | 217 | 4744 | 3950 | 2.45 | 2344 |
| design-doc | 8772 | 8583 | 130 | 3973 | 3440 | 2.55 | 2146 |
| documentation | 6928 | 6691 | 144 | 3266 | 2691 | 2.57 | 1673 |
| write-spec-light | 6313 | 6150 | 87 | 2970 | 2566 | 2.46 | 1538 |
| source-selection | 6262 | 6084 | 133 | 3120 | 2578 | 2.43 | 1521 |
| grill-me | 6144 | 5977 | 151 | 3121 | 2525 | 2.43 | 1494 |
| discuss | 5316 | 5286 | 139 | 2809 | 2249 | 2.36 | 1322 |
| session-recall | 4594 | 4467 | 107 | 2367 | 1903 | 2.41 | 1117 |
| wiki-query | 4059 | 4039 | 91 | 2187 | 1771 | 2.29 | 1010 |
| graph-context | 3774 | 3695 | 42 | 1881 | 1611 | 2.34 | 924 |
| security-scan-python | 3573 | 3502 | 76 | 1923 | 1551 | 2.30 | 876 |
| validate-plan | 2743 | 2732 | 84 | 1578 | 1183 | 2.32 | 683 |
| science-evidence | 715 | 715 | 14 | 417 | 231 | 3.09 | 179 |
| **total** | 147053 | | | | 60734 | 2.42 | 35872 |

## Depois (as duas enxutas)

| Skill | bytes antes → depois | tokens líquidos antes → depois | ganho por recarga | delta Read bruto |
|---|---|---|---|---|
| harness-workflow | 35 888 → 22 760 (−36,6%) | 15 244 → 9 617 | **−5 627 tokens (−36,9%)** | 16 984 → 10 851 (−36,1%) |
| verify-against-spec | 21 941 → 14 107 (−35,7%) | 8 812 → 5 738 | **−3 074 tokens (−34,9%)** | 10 100 → 6 562 (−35,0%) |
| **as duas** | 57 829 → 36 867 | 24 056 → 15 355 | **−8 701 tokens (−36,2%)** | |

Numa sessão longa que já invocou as duas, toda chamada depois do compact carrega
cerca de 8,7 mil tokens a menos. A sessão WPC de 02/12 tinha dezenas de idas e
voltas com ferramenta depois do compact, e cada uma pagava esse custo de novo.

As referências (`references/*.md`, 32 627 bytes nas duas skills) só entram no
contexto quando um passo manda abrir uma delas.

O alvo de −35% da AC-005 ficou 0,1 ponto acima do resultado na
`verify-against-spec`. O que restou nela é regra, receita e justificativa curta,
dentro do que a spec manda manter. Detalhe no relatório de verificação.

## Conferência item a item — nenhuma regra some

**Método.** Toda frase do SKILL.md antigo, normalizada (espaços colapsados; marcas de
lista, de citação e de comentário retiradas; títulos como unidade própria), precisa
aparecer no SKILL.md novo ∪ `references/*.md` da mesma skill, ou numa reescrita
declarada.

**Resultado.**

| Skill | frases antigas | literais | reescritas declaradas | faltando |
|---|---:|---:|---:|---:|
| harness-workflow | 306 | 299 | 7 | 0 |
| verify-against-spec | 210 | 209 | 1 | 0 |

**Falsificação.** Tirei "Nunca edite a cópia." do SKILL.md e "Re-execução automática
sobre suposição…" de uma referência. O script acusou as duas frases e saiu 1.

**Reescritas declaradas** (antes → depois):

| Skill | Antes | Depois |
|---|---|---|
| harness-workflow | `Artefato: docs/specs/{feature-slug}-spec.md` (e `-spec-light`, `-design`, `-verification`), 4 linhas nas seções "Steps novos" | tabela "Artefatos por fase" do SKILL.md, um fato por linha |
| harness-workflow | títulos "Steps novos (v2.1)" e "Steps novos (v3.0 — SDD)" | título "O que cada fase faz (v2.1 e v3.0 — SDD)" em `references/detalhes.md` |
| harness-workflow | "Resumo: no máximo 3 rodadas; bloqueio … vai ao gap-closure; …; DONE só com `checar_triagem.py` saindo 0." | removido: repetia os passos 1, 3, 4 e 8 da seção "verify (com gap-closure)", que ficam |
| verify-against-spec | "Usar regex para capturar cada REQ, AC, user story, boundary e success criterion." | a mesma frase, estendida com `[NEEDS CLARIFICATION]` e `ASSUMPTION-nnn` (que o exemplo já extraía); o exemplo foi para `references/detalhes.md` |

**Âncoras de pé.** As 15 que os testes e a sabotagem `B-dcr-regra` leem no SKILL.md continuam lá:
- o parágrafo `DROP / CONSTRAIN / RETAIN` byte a byte, com 1 ocorrência, e a string em nenhum outro lugar;
- `### Mapa fase → mecanismo` e `**L2-feature**`;
- os 7 literais da seção verify que o `test_checar_triagem` exige;
- o "passo 2" do Protocolo;
- `## Quando ativar` e `## Workflow` da VAS;
- zero CRLF.

### Para onde foi cada seção

**harness-workflow**

| Seção antiga | Destino |
|---|---|
| Harness4Contract v1, Quando ativar | SKILL.md, intactas |
| Protocolo — comandos e regras | SKILL.md |
| Protocolo — comentários de incidente (1 062 recusas, receita composta até 17/09, repin de 02/10) e histórico de `classification_meta`, `--confidence`, exit 2 e `--abandoned` | `references/historico.md` |
| Protocolo, passo 7 — o que o `record_signal.py` lê com `--expect-task` | `references/detalhes.md` |
| Pipelines (tabela, "zero fantasma") | SKILL.md; o período em que a frase foi falsa → `historico.md`; nota do autoresearch → `opcionais.md` |
| Mapa fase → mecanismo, Gates | SKILL.md, intactos |
| Invocando um Workflow | SKILL.md; retornos de `wf-context-scan`/`wf-grill` → `detalhes.md` |
| Regras de fan-out | as 4 regras no SKILL.md; explicação, exemplo JS e âncora de teste → `detalhes.md` |
| Steps novos v2.1/v3.0, Backward compatibility | tabela "Artefatos por fase" no SKILL.md; descrições → `detalhes.md` |
| Advisor Strategy | os dois **NÃO** no SKILL.md; o resto → `opcionais.md` |
| verify (com gap-closure) | SKILL.md, menos o parágrafo de 30/09 → `historico.md` |
| Modelos secundários | Status e degradação graciosa no SKILL.md; princípio e como incluir → `opcionais.md` |
| Configurações do autoresearch | `opcionais.md` |
| State management (vencido) | `historico.md`, marcado "substituído" (decisão 2 do usuário) |
| DONE — registrar métricas | os 3 caminhos e as duas proibições no SKILL.md; exemplo com valores, escopo do estado e passos 1–6 do script → `detalhes.md` |
| Artefatos, Princípios | SKILL.md, intactos |
| `references/` v1 (5 arquivos de abril, órfãos) | apagados (decisão 1 do usuário) |

**verify-against-spec**

| Seção antiga | Destino |
|---|---|
| Quando ativar, Objetivo (pontos 0–5) | SKILL.md; a explicação do ponto 0 → `references/detalhes.md` |
| Passos 1–8 | SKILL.md; exemplo de parse, explicações (órfão × não observado, suposição × objetivo, `impact.py`, `health-check`, subagente) → `detalhes.md`; "Absorvido de…" e "o princípio já valia" → `historico.md` |
| Fail-fast | SKILL.md; mensagem de exemplo → `relatorio.md` |
| Report Format | ordem das seções, raio de `FALSA`, Nível de garantia e `EXCEDE` no SKILL.md; modelo com tabelas → `relatorio.md` |
| Princípios, Saída | SKILL.md, intactos |
| Passo final (compêndio) | condição, comando e as duas invariantes no SKILL.md; o que propor e os três campos → `compendio.md` |
| Integração com pipeline (vencida) | `historico.md`, marcado "substituído" (decisão 2); 1 linha atual no SKILL.md, em Saída |

## Decisão para as outras 15

Critério: o ganho por recarga contra o custo de um corte com conferência. Pesa mais
quem entra nas sessões longas de L2.

| Skill | tokens hoje | Decisão | Por quê |
|---|---:|---|---|
| harness-workflow | 15 244 | **agora** (feito) | prioritária |
| verify-against-spec | 8 812 | **agora** (feito) | prioritária |
| write-spec | 4 069 | **depois** | entra nos L2 de feature, refactor e architecture; "Princípios" tem 4,2 KB de justificativa |
| design-doc | 3 440 | **depois** | mesmos L2; "Workflow" e "Princípios" somam 4,8 KB |
| branch-out | 4 360 | **depois** | sob demanda (BRANCH SIGNAL), mas é a 3ª maior |
| assimilar | 3 950 | **depois** | sob demanda; a seção "Pendente" (1,3 KB) é nota de backlog |
| documentation | 2 691 | não | abaixo de 7 KB; texto quase todo de procedimento |
| write-spec-light | 2 566 | não | idem |
| source-selection | 2 578 | não | idem |
| grill-me | 2 525 | não | idem; reinjetada na WPC, mas o ganho possível fica em ~0,5 mil |
| discuss | 2 249 | não | idem |
| session-recall | 1 903 | não | idem |
| wiki-query | 1 771 | não | idem |
| graph-context | 1 611 | não | idem |
| security-scan-python | 1 551 | não | idem |
| validate-plan | 1 183 | não | idem |
| science-evidence | 231 | não | já é mínima |

**"depois"** são cerca de 15,8 mil tokens, se as quatro forem invocadas. Elas
entram num lote seguinte, com o mesmo método: o corte, a conferência frase a frase
e o teste de ponteiros. Antes, convém ver o ganho destas duas em uso real, numa
sessão longa depois do deploy.

## Achados fora do escopo (destino escrito)

1. **`tools/arsenal.py:170`** (`CHARS_POR_TOKEN = 4`) subestima cerca de 1,7× para estas skills.
   - Destino: proposta de tarefa própria, com a razão medida aqui.
2. **Frontmatter da `harness-workflow`.** A `description`, que fica sempre no contexto pela lista de skills, ainda diz "Orquestrador de pipeline v2" e cita `write-a-prd` e `prd-to-plan`.
   - Ela não foi tocada: muda o disparo da skill.
   - Destino: o mesmo lote "depois".
3. **`references/detalhes.md` da HW, "Backward compatibility v3".** Afirma que `write-a-prd` ainda funciona, e ela foi removida.
   - Foi movida como estava, porque a decisão 2 cobria só as duas seções nomeadas.
   - Destino: o mesmo lote "depois", com o OK do usuário.
4. **Formato do template contra o parse do exemplo.** O template da `write-spec-light` escreve `**REQ-1**:`, e o exemplo de parse da VAS procura `- REQ-(\d+):`.
   - Destino: registrar; o exemplo é ilustrativo.
5. **`docs/specs/native-tracing-plan.md`** (plano não executado). O `applies_to` cita `skills/harness-workflow/references/trace-format.md`, que foi apagado.
   - O `design_scope.py` passa a mostrá-lo em `padroes_mortos`.
   - Destino: aceito (decisão 1); só aparece em relatório.

## Como medir de novo

1. Copie os SKILL.md a medir e dois arquivos de calibração (1 linha; 500 linhas vazias) para uma pasta temporária.
2. Peça a um subagente no mesmo modelo da sessão que leia, com Read, nesta ordem:
   - calibração de 1 linha, calibração de 500 linhas e calibração de 1 linha de novo;
   - depois, cada arquivo.

   Uma chamada por mensagem, sem texto entre elas.
3. Tire os deltas do transcript do subagente (`~/.claude/projects/<projeto>/<sessão>/subagents/agent-<id>.jsonl`):

```python
import json, sys
from pathlib import Path
msgs, ordem = {}, []
for linha in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    d = json.loads(linha)
    if d.get("type") != "assistant":
        continue
    m = d["message"]
    if m["id"] not in msgs:
        msgs[m["id"]] = {"usage": m.get("usage", {}), "reads": []}
        ordem.append(m["id"])
    for c in m.get("content", []):
        if isinstance(c, dict) and c.get("name") == "Read":
            msgs[m["id"]]["reads"].append(c["input"]["file_path"])
total = lambda u: u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0)
for i, mid in enumerate(ordem[:-1]):
    print(total(msgs[ordem[i + 1]]["usage"]) - total(msgs[mid]["usage"]), msgs[mid]["reads"])
```

4. `a` = delta da 2ª leitura de 1 linha. `b` = (delta de 500 linhas − a) / 500. Para cada arquivo: tokens líquidos = delta − a − b × (número de `\n`).
5. Conferência frase a frase: o algoritmo está em "Conferência item a item". O script desta rodada ficou fora do repositório, porque não tem consumidor fixo. O lote "depois" o reescreve ou o promove a ferramenta, com teste, se for usar de novo.
