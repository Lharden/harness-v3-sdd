# harness-workflow — opcionais

> Peças que o pipeline não exige: acelerador `autoresearch`, modelos secundários e a
> Advisor Strategy da API. Leia quando for usar uma delas ou propor incorporá-la.
> As regras que valem sempre (secundário nunca trava o pipeline; advisor não vira
> fase nem skill) estão no `SKILL.md`.

## autoresearch

> **autoresearch (acelerador opcional, não obrigatório):** em bugs, `tdd`/`verify` podem usar `autoresearch:debug`/`autoresearch:fix` (loops com guard pytest); em L2 com auth/dados/API, rodar `autoresearch:security`; em L2-architecture, `autoresearch:predict` para pré-análise. Se o plugin estiver indisponível, seguir sem ele (degradação graceful).

### Configurações padrão do autoresearch por etapa

| Etapa | Iterations | Guard | Flags | Quando ajustar |
|---|---|---|---|---|
| `autoresearch:debug` L1 | 10 | — | `--scope <arquivos afetados>` | Aumentar se bug complexo |
| `autoresearch:debug` L2 | 15 | — | `--scope <módulo>` | Aumentar se multi-módulo |
| `autoresearch:fix` L1 | 20 | `pytest` | `--from-debug` se veio de debug | Aumentar se muitos findings |
| `autoresearch:fix` L2 | 30 | `pytest` | `--from-debug` | Aumentar se regressões |
| `autoresearch:security` | 15 | `pytest` | `--fail-on high` | `--fix` para auto-corrigir |
| `autoresearch:predict` | — | — | `--depth standard`, `--chain` se encadear | `--depth deep` para decisões críticas |
| `autoresearch:ship` | — | — | `--dry-run` primeiro | `--auto` se CI/CD confiável |

**Princípio:** Iterations são defaults — o agente ou o usuário podem ajustar conforme a complexidade real da tarefa. Guard é sempre `pytest` para projetos Python (detectado automaticamente).

## Modelos secundários (Codex/Gemini)

### Princípio

Claude é sempre o primário (via `wf-verify-multimodel`). Codex/Gemini agregam diversidade de modelo quando disponíveis; nunca bloqueiam o pipeline.

### Como incluir um secundário (quando agregar valor)

- **Codex** (plugin `codex@openai-codex`, habilitado): `Skill(skill="codex:rescue")` ou um agent `codex-rescue` pedindo review do diff.
- **Gemini:** se houver agent/MCP de Gemini conectado, lançá-lo via Agent tool em background com o contexto do stage.
- **Dentro de um Workflow:** dar a um reviewer um `agentType` custom (ex.: `agent(prompt, { agentType: 'codex-rescue', schema })`) para diversificar o fan-out do `wf-verify-multimodel`.

## Related patterns — Advisor Strategy (Anthropic 2026-04-09)

A Anthropic lançou a **Advisor Strategy** um dia antes do Harness v3 ser implementado. É uma **primitiva da Claude Platform API** (`advisor_20260301` tool type) que permite Sonnet/Haiku consultar Opus mid-generation dentro de uma única request `/v1/messages`. Opera em camada diferente do Harness v3.

### Distinção clara
| Camada | Tecnologia | Granularidade |
|--------|-----------|---------------|
| **Advisor Strategy** | API Messages, intra-turn | Modelo executor consulta Opus via tool call, mid-generation |
| **Harness v3** | Claude Code CLI, inter-turn | Pipeline de skills sequenciais com humano no loop |
| **Multi-model review (v3 verify)** | Subagents paralelos | Codex+Gemini revisam pós-execução |

### Por que são complementares, não concorrentes
- Advisor Strategy é **pre-decisão mid-generation** (Opus opina ANTES do executor gerar resposta)
- Multi-model review v3 é **pós-decisão** (revisa diff depois do Claude escrever)
- `grill-me` é **humano-no-loop adversarial** (questiona para humano decidir)
- Advisor Strategy é **modelo-no-loop colaborativo** (consulta outro modelo automaticamente)

### O que o Harness v3 já cobre do espírito advisor (sem o nome):
1. `grill-me` — adversarial pré-execução (humano decide)
2. Multi-model review — Codex+Gemini como advisors pós-execução
3. `validate-plan` — gate antes de tdd
4. `autoresearch:predict` — multi-persona pré-análise

### Quando considerar incorporar Advisor Strategy
**SIM** quando/se o Harness v3 migrar etapas para execução não-interativa via Agent SDK (scope futuro F6 do plano harness4claude). Nesse caso, habilitar `advisor_20260301` na chamada API faz sentido para que o executor Sonnet possa escalonar para Opus dentro da etapa sem round-trips extras. Benchmarks: Sonnet +2.7pp SWE-bench com -11.9% custo.

**Referência completa:** `~/.claude/projects/C--Windows-System32/memory/reference_advisor_strategy.md`
