# Verification Report — skills-enxutas

**Date**: 2026-12-02
**Status**: FAIL fechado como dívida aceita — o único gap, a AC-005 na `verify-against-spec` (−34,9% contra o alvo de −35%), foi aceito pelo usuário em 2026-12-02 ("Sim, pode mandar"), com o ramo liberado para publicação
**Spec**: docs/specs/skills-enxutas-spec-light.md
**Plan**: plano aprovado na sessão de 2026-12-02 (não versionado); medição em docs/specs/skills-enxutas-medicao.md

**Não observados: 1.** AC-004 (`mh pronto --repo hc`) roda sobre o commit que contém este
relatório, então não pode estar escrito nele. O resultado sai no registro do pronto
para esse SHA (`~/.master-harness/pronto/harness4claude-*/<sha>.json`) e na mensagem de
entrega.

## REQs Coverage

| REQ | Descrição | Evidência | Status |
|---|---|---|---|
| REQ-001 | Núcleo no SKILL.md, o resto em `references/` | `skills/harness-workflow/SKILL.md`, `skills/verify-against-spec/SKILL.md`; tabelas "Para onde foi cada seção" em `skills-enxutas-medicao.md` | COBERTO |
| REQ-002 | Nenhuma frase some | conferência frase a frase: HW 306 frases (299 literais, 7 reescritas declaradas, 0 faltando); VAS 210 (209, 1, 0) | COBERTO |
| REQ-003 | Ponteiros dizem quando ler e existem; toda referência é citada | `tests/test_skill_referencias.py` (2 testes) | COBERTO |
| REQ-004 | Texto vencido vai inteiro para `historico.md`, marcado | `skills/harness-workflow/references/historico.md` § "Substituído — State management (v2)"; `skills/verify-against-spec/references/historico.md` § "Substituído — Integração com pipeline" | COBERTO |
| REQ-005 | Medição antes/depois e decisão para as 15 | `docs/specs/skills-enxutas-medicao.md` | COBERTO |

## Suposições

| ASSUMPTION | Condição | Justifica | Evidência | Estado |
|---|---|---|---|---|
| A-001 | o host recoloca só o corpo do SKILL.md; `references/` só entra quando mandado | REQ-001, AC-005 | as duas cargas da `harness-workflow` nesta sessão, pelo Skill tool, trouxeram só o SKILL.md (cabeçalho "Base directory for this skill:" + corpo); `scripts/harvest_classify_labels.py:97-100`; a recarga depois do compact foi medida pelo usuário na WPC, em 02/12 | VALE |
| A-002 | os 5 arquivos v1 não tinham leitor | REQ-003, AC-002 | nenhuma citação em SKILL.md, teste, hook ou script; só em `docs/self-reform/claude/INVENTORY.md` e no `applies_to` do `native-tracing-plan.md` | VALE |
| A-003 | o texto vencido já tinha regra mais nova no mesmo SKILL.md | REQ-004 | HW: "Harness4Contract v1" e Protocolo, passo 4 (`state_cli.py`); VAS: tabela "Pipelines" da HW, sem `prd-to-plan` | VALE |

## ACs Coverage

| AC | Given/When/Then (resumo) | Teste / evidência | Status |
|---|---|---|---|
| AC-001 | conferência → toda frase antiga presente ou reescrita declarada | script de conferência saiu 0; falsificado (2 frases tiradas, uma do SKILL.md e outra de uma referência → acusou as 2, saiu 1) | PASS |
| AC-002 | ponteiro quebrado ou referência órfã → reprova | `tests/test_skill_referencias.py`: vermelho antes do corte, pelos 5 órfãos v1; verde depois; metade 1 falsificada (tirar `relatorio.md` → reprova); metade 2 falsificada (criar `orfao.md` → reprova); restaurado → verde | PASS (red-green verificado) |
| AC-003 | testes que leem o texto passam | `test_skill_referencias`, `test_pipeline_phases_are_real`, `test_harness`, `test_harness_paths`, `test_checar_triagem`, `test_contract_adapter`, `test_sondas_de_producao`, `test_receita_do_manual`, `test_plugin_root_resolver`, `test_orfaos`: 275 passed, 6 subtests passed | PASS |
| AC-004 | `mh pronto --repo hc` verde, com o pré-voo da B-dcr-regra | ver "Não observados", acima | NAO_OBSERVADO |
| AC-005 | cada skill cai ≥35% em tokens de produção | HW 15 244 → 9 617 (−36,9%); VAS 8 812 → 5 738 (**−34,9%**; delta bruto do Read −35,0%) | FAIL (VAS, por 0,1 ponto) |

## Boundaries Coverage

| Rule | Tipo | Verificação | Status |
|---|---|---|---|
| âncoras no SKILL.md (DROP byte a byte e 1×, Mapa, L2-feature, `harness_paths` com `--session-id`, literais do verify, passo 2, frontmatter/cabeçalhos da VAS, LF) | ALWAYS | 15 âncoras conferidas pelo script; os testes que as leem passaram | PASS |
| receita de comando fica no SKILL.md | ALWAYS | as receitas da HW (passos 2 e 7, verify e checador) e da VAS (4c, 7b, 7c, compêndio) continuam no SKILL.md. Saiu só o bloco de **exemplo** com valores do `record_signal.py`, que repetia o passo 7; ele não cita `state_cli`, `branch_state` nem `confirm_classification`, então o `test_receita_do_manual` não o varria | PASS |
| o mesmo fato não fica no SKILL.md e numa referência | NEVER | as referências guardam origem e explicação; o `historico.md` narra regras que estão no SKILL.md (ex.: "`2>&1` PODE, desde 2026-09-21"). Cada referência declara no topo que a regra em vigor é a do SKILL.md | PASS (narrativa histórica aceita) |
| regra vencida além das duas da decisão 2 | ASK | 3 achados levados ao usuário, nada alterado (ver Gaps) | PASS |

## Success Criteria

| Critério | Target | Medido | Status |
|---|---|---|---|
| AC-001 a AC-005 verdes | 5/5 | 3 PASS, 1 NAO_OBSERVADO (AC-004, depende do commit), 1 FAIL (AC-005 VAS) | FAIL |
| guarda falsificada nas duas metades | sim | sim | PASS |

## Escopo contra o diff (passo 7c)

`tools/design_scope.py --changed --explain`: 5 docs aplicáveis. Nenhum contradiz o corte:
- `graphify-integration-*` pede a linha do `graph-context` no mapa, e ela fica;
- `verify-adjudica-tudo-design` pede o protocolo de rodadas no SKILL.md, e ele fica;
- `native-tracing-plan` é um plano não executado.

`padroes_mortos`: 8. Sete já existiam (`native-tracing-plan`, `skill-router-design`). Um é novo: `skills/harness-workflow/references/trace-format.md`, apagado pela decisão 1. O plano que o cita nunca foi executado, e o usuário aceitou o padrão morto ao decidir; fica como está.

Subagentes (passo 7b): só os dois medidores, que apenas leram. Nenhum arquivo do diff veio deles, e `git status` mostra só as mudanças desta task.

## Nível de garantia

| Afirmação da spec | O que sustenta | Status |
|---|---|---|
| as duas skills enxutas, com a mesma regra no mesmo comportamento | conferência frase a frase (0 faltando), 15 âncoras, 275 testes; a única mudança de comportamento é a declarada (texto vencido fora do turno) | SUSTENTA |
| as outras 15 medidas, com decisão | tabela "Decisão para as outras 15" da medição | SUSTENTA |
| — não cobre: enxugar as outras 15 nem mudar o mecanismo do host | nada no diff afirma isso | SUSTENTA |

## Gaps Encontrados

- **AC-005, `verify-against-spec`**: −34,9% em tokens líquidos (delta bruto −35,0%), contra o alvo de −35%. O alvo foi estimativa minha, escrita na spec antes de medir. O que sobrou no SKILL.md é regra, receita e justificativa curta, e a regra do usuário manda manter isso ali. Cortar mais significaria mover justificativa curta só para bater o número. **Decisão do usuário (2026-12-02): aceitar a marca como está**, a opção recomendada.
- **Achados vencidos fora da decisão 2, levados ao usuário e não tocados**:
  - a `description` do frontmatter da HW ("pipeline v2", `write-a-prd`, `prd-to-plan`);
  - "Backward compatibility v3" em `references/detalhes.md` da HW ("`write-a-prd` ainda funciona").

  Destino: lote "depois".

## Próximos Passos

O usuário aceitou a AC-005 como está, e o gap fecha como dívida explícita aceita. O lote segue para publicação pelo orquestrador (`mh integrar`). O lote "depois" (write-spec, design-doc, branch-out e assimilar, mais os dois textos vencidos da `harness-workflow`) ficou com sessão própria.
