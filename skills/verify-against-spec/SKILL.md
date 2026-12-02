---
name: verify-against-spec
description: "Verifica cobertura item-por-item entre spec e implementação. Cada REQ, AC, user story, boundary e success criterion é checado com evidência concreta (teste, arquivo, log). Gera report de gaps em Markdown e estende o verify tradicional com rastreabilidade completa spec→teste→código. Usado no fim dos pipelines L1 e L2 do Harness v3 para garantir que nenhum requisito fica órfão."
category: workflow
risk: low
source: custom
date_added: "2026-04-10"
metadata:
  version: 1
  triggers: verify-against-spec, verify spec, spec coverage, spec verification, coverage report
---

# Verify Against Spec — Verificação de Cobertura de Spec

Skill de fechamento que transforma o verify tradicional (testes passando, lint limpo) em uma auditoria de rastreabilidade completa: cada item da spec precisa ter evidência observável na implementação. O porquê de cada regra: `references/detalhes.md`; a origem e o texto substituído: `references/historico.md`.

## Quando ativar

Ativar esta skill quando:

- O pipeline do Harness v3 atinge o step `verify` ou `verify-against-spec`.
- Existe uma spec formal em `docs/specs/{feature-slug}.md` (gerada por `write-spec` ou `write-spec-light`).
- A implementação está concluída, com testes passando (output de `pytest` limpo) e lint OK (`ruff check`).
- O pipeline é L1 (verify-against-spec light, só REQs e ACs P1) ou L2 (verify-against-spec full, todos os tiers).

**NÃO ativar** quando:

- Não há spec em `docs/specs/` — nesse caso caímos no `verify` tradicional (apenas testes + lint).
- O pipeline é L0 — verificação completa é overkill para mudanças triviais.
- Testes ainda falham — ordem correta é: `tdd` → fix até verde → `verify-against-spec`.

**Pipeline de docs (L2-docs).** Esta skill é a fase final, mas o produto é
texto, não código: não há teste nem REQ implementado a rastrear. O que se
confere é a tabela de fontes contra a doc, e a evidência que fecha a task é
`--type docs`, não pytest — ver `skills/documentation/SKILL.md`, "Registrar a
verificação". O relatório desta skill é o arquivo que essa evidência cita.

## Objetivo

Ao final desta skill, cada um destes 6 pontos deve estar verificado com evidência:

0. **Suposições que ainda valem** — cada `ASSUMPTION-nnn` da spec é conferida contra a realidade de hoje.
1. **REQs com implementação observável** — todo REQ-### referenciado na spec aponta para arquivos e funções reais.
2. **ACs com testes correspondentes** — cada acceptance criterion (Given/When/Then) tem pelo menos um teste que o exercita.
3. **User stories implementadas** — P1 é obrigatório (100% coverage); P2/P3 geram warnings se incompletas mas não bloqueiam.
4. **Boundaries respeitadas** — ALWAYS/NEVER/ASK rules passam via hookify ou inspeção manual do código.
5. **Success criteria atingidos** — métricas mensuráveis declaradas na spec (latência, cobertura, precisão) são checadas contra a implementação.

## Workflow

**Passo 1 — Carregar spec e artefatos**

Ler `docs/specs/{feature-slug}.md`, `docs/specs/{feature-slug}-plan.md` e listar testes em `tests/`. Registrar paths dos artefatos para o report.

**Passo 2 — Extrair items da spec via parse**

Usar regex para capturar cada REQ, AC, user story, boundary e success criterion, além dos `[NEEDS CLARIFICATION]` e das `ASSUMPTION-nnn` com o campo `justifica:`. Exemplo de parse: `references/detalhes.md`.

**Passo 3 — Fail-fast em `[NEEDS CLARIFICATION]`**

Se `clarifications` for não-vazia, ABORTAR com status `FAIL` e mensagem orientando voltar ao `write-spec` para resolver ambiguidades antes de verificar coverage.

**Passo 4 — Verificar cada REQ com evidência**

Para cada REQ-### extraído, procurar nos arquivos de código (via `grep -r "REQ-###"` ou análise semântica de docstrings) referências explícitas. Registrar **um de três** estados — nunca dois:

| estado | significa |
|---|---|
| `COBERTO` | achei a evidência: `arquivo:linha` |
| `ORFAO` | procurei e **não existe** |
| `NAO_OBSERVADO` | **não consegui verificar** — ferramenta faltando, ambiente indisponível, saída ilegível |

**`NAO_OBSERVADO` não é `ORFAO`, e tratá-los como um só faz o report mentir nos dois sentidos**: reprova o que funciona mas não deu para conferir, e esconde que a própria verificação ficou incompleta.

Todo `NAO_OBSERVADO` carrega **por que** não deu para observar.

**Passo 4b — Auditar cada `ASSUMPTION-nnn` contra a realidade atual**

Os passos 4 e 5 checam a implementação contra o **objetivo**: o REQ foi cumprido?
Este passo checa contra a **suposição**: o REQ ainda está correto?

Para cada `ASSUMPTION-nnn` extraída no passo 2, um de três estados:

| estado | significa |
|---|---|
| `VALE` | conferi e a condição continua verdadeira — com a evidência: `arquivo:linha`, saída de comando, versão |
| `FALSA` | conferi e a condição **não** vale mais |
| `NAO_OBSERVADO` | não consegui conferir, e **por quê** |

Mesma disciplina de três estados do passo 4: "não deu para conferir" nunca é
"está tudo bem".

**Passo 4c — Raio de impacto de suposição falsa**

Toda `ASSUMPTION-nnn` marcada `FALSA` dispara o cálculo do que estava em cima
dela. O campo `justifica:` já dá a primeira camada (os REQ/AC diretos); o grafo
dá o resto:

```bash
# 1. arquivos que implementam os REQ justificados pela suposição
grep -rn "REQ-004\|REQ-011" --include='*.py' --include='*.js' .

# 2. raio real desses arquivos, via grafo
python tools/impact.py --files <arquivos do passo 1> --report
```

O report lista os REQ, AC, testes e arquivos que dependiam da premissa
derrubada, e o veredito é `FAIL` com esse raio anexado.

**Não re-execute nada automaticamente.** O relatório diz o que está em risco;
quem decide o que refazer é o usuário.

Suposição já riscada (`~~ASSUMPTION-nnn~~ FALSA em …`) é histórico: não entra na
auditoria de novo, e não some do arquivo.

Se a spec não tem seção `## Suposições` (spec antiga, anterior a 2026-08-26),
registre `NAO_OBSERVADO` para o passo inteiro com o motivo "spec sem ledger de
suposições" — não invente as suposições retroativamente.

**Passo 5 — Verificar cada AC com teste correspondente**

Para cada AC-### procurar em `tests/` por um `test_*` cujo nome, docstring ou comentário referencie o AC. Rodar o teste isoladamente para confirmar que passa. Registrar mapeamento AC→test_file:test_function.

**Teste que passa não prova nada sozinho — prove que ele sabe falhar.** Para todo teste novo de AC ou de regressão, o ciclo completo:

```
escrever → rodar (passa) → REVERTER a correção → rodar (TEM que falhar) → restaurar → rodar (passa)
```

Se ele passa com a correção revertida, ele não testa a correção. Registre no report que o red-green foi verificado, não só que o teste passa.

**Passo 6 — Verificar boundaries via hookify**

Rodar `hookify list` e conferir que as regras ALWAYS/NEVER declaradas na spec estão configuradas como hooks ativos. Para regras ASK, inspecionar se o código contém branches condicionais que delegam ao usuário. Casos não cobertos por hookify viram warnings inspecionáveis manualmente.

**Passo 7 — Verificar success criteria**

Para cada métrica declarada (ex: "latência < 100ms", "coverage > 80%"), executar o comando de medição correspondente e comparar com o threshold. Registrar valor real e delta vs. spec.

**Passo 7b — Se algum artefato veio de subagente, conferir o diff**

Relatório de subagente é afirmação, não evidência.

Antes de contar qualquer entrega de subagente como verificada:

```bash
git status --short          # o que realmente mudou no disco
git diff                    # e o que exatamente foi escrito
```

Confira que os arquivos alterados são os que o relatório diz, e que a mudança faz o que ele afirma. Divergência entre relatório e diff é gap, e entra no report como tal.

**Passo 7c — Conferir o escopo declarado contra o que o diff tocou**

Os passos anteriores correm no sentido spec → código: cada REQ e cada AC procura sua evidência. Falta o sentido inverso — **cada arquivo alterado tinha uma norma que ninguém leu?**

```bash
python tools/design_scope.py --changed --explain
```

Três leituras da saída, e só uma é achado:

- **Doc aplicável listado** — o design que governa esse código existe e foi considerado. Registrar no report.
- **`sem_applies_to` não vazio** — design doc que não declara escopo governa caminho nenhum. Vai para o report como gap de rastreabilidade, não como falha de implementação: o requisito pode estar perfeitamente implementado e ainda assim ninguém conseguir chegar nele a partir do código.
- **`sem_doc` não vazio** — arquivo alterado que nenhum design governa. **Não é gap.** Teste, config, script e tooling legitimamente não têm design doc, e tratar isso como achado enche o report de ruído até ninguém ler o resto.
- **`padroes_mortos` não vazio** — `applies_to` declarado que não casa com arquivo nenhum do repositório. Gap de rastreabilidade, e o mais fácil de não ver: o doc aparece na lista de governantes e mesmo assim não roteia ninguém. Resolver é decidir entre duas coisas diferentes — spec escrita antes do código (correto, deixa como está) e caminho renomeado ou apagado desde que a spec foi escrita (declaração podre, corrige o padrão).

Se o diff toca código governado por um design que **contradiz** a implementação, isso é gap e entra no report — resolver significa decidir qual dos dois está defeituoso, nunca editar o doc para descrever o que o código passou a fazer.

**Passo 8 — Gerar report e retornar status**

Escrever `docs/specs/{feature-slug}-verification.md` no formato da seção "Report Format" abaixo. Retornar ao `harness-workflow` um dos 3 status: `VERIFY_STATUS=PASS` (tudo verde), `PARTIAL` (P1 verde, P2/P3 com warnings) ou `FAIL` (qualquer P1 órfão, clarifications pendentes, success criteria não atingido).

**`NAO_OBSERVADO` nunca vira PASS silencioso, e nunca vira FAIL por omissão.** A regra:

- Qualquer P1 em `NAO_OBSERVADO` -> **`PARTIAL`**, nunca `PASS`. Não observar um requisito crítico não é aprová-lo.
- `NAO_OBSERVADO` sozinho **não produz `FAIL`** — `FAIL` afirma que algo está errado, e aqui não se sabe.
- O report abre com a **contagem de não observados e o porquê de cada um**. Verificação que não diz o que deixou de ver entrega confiança que não mediu — que é a forma mais cara de erro deste pipeline.

## Fail-fast em [NEEDS CLARIFICATION]

Se a spec contém marcadores `[NEEDS CLARIFICATION]` não resolvidos, ABORTAR imediatamente a verificação. Motivo: não é possível medir coverage contra requisitos ambíguos. O harness deve voltar ao step `write-spec` (ou `discuss` em L2) para resolver as ambiguidades e só então reentrar em `verify-against-spec`. Mensagem de abort recomendada: `references/relatorio.md`.

## Report Format

O arquivo `docs/specs/{feature-slug}-verification.md` segue o modelo de `references/relatorio.md` (abra-o ao escrever), com tabelas Markdown nesta ordem: cabeçalho (Date, Status, Spec, Plan), REQs Coverage, Suposições (com o bloco "Raio de ASSUMPTION-nnn" para cada `FALSA`), ACs Coverage, User Stories Coverage, Boundaries Coverage, Success Criteria, Nível de garantia, Gaps Encontrados, Próximos Passos.

**Nível de garantia.** A spec declara o que a entrega poderá ser afirmada como fazendo. Aqui se confere
o outro lado: o que foi construído sustenta essa frase, e nada no README, release
note ou docstring afirma mais que ela. `EXCEDE` é gap, e o conserto quase nunca é código: é a frase.

## Princípios

1. **Evidência sobre asserção** — coverage só é reconhecida quando há arquivo:linha ou teste concreto. Claims verbais ("eu implementei isso") não contam.
2. **Traceability completa REQ→AC→Teste→Código** — todo item da spec deve formar uma cadeia rastreável até linhas de código e nomes de testes. Sem isso, o item é órfão.
3. **Non-blocking em falso positivo** — se a skill não consegue confirmar cobertura mas suspeita que existe (ex: teste parametrizado genérico), registra como warning, não FAIL. Usuário decide.
4. **Fail-fast em clarifications pendentes** — `[NEEDS CLARIFICATION]` derruba a verificação imediatamente. Não faz sentido medir coverage contra spec ambígua.
5. **Report é artefato** — o `verification.md` fica versionado no repo e serve como evidência histórica. Próximas iterações consultam reports passados para evitar regressão.

## Saída

Produz **dois outputs**:

1. **Arquivo**: `docs/specs/{feature-slug}-verification.md` com tabelas completas de REQs, ACs, User Stories, Boundaries, Success Criteria e Gaps.
2. **Retorno ao pipeline**: variável `VERIFY_STATUS` com um de três valores:
   - `PASS` — todos os REQs, ACs P1, boundaries e success criteria estão cobertos com evidência.
   - `PARTIAL` — P1 completo mas P2/P3 com warnings. Aceitável para avançar com closure-plan documentando gaps.
   - `FAIL` — qualquer REQ órfão, AC P1 sem teste, boundary violada, success criterion não atingido, ou clarifications pendentes. Bloqueia o encerramento.

Esta skill fecha os pipelines L1-feature, L1-refactor e L2-docs (tabela "Pipelines" da
`harness-workflow`); `PARTIAL` e `FAIL` seguem para o `docs/closure-plan.md` da seção
"verify (com gap-closure)" de lá.

## Passo final — propor verbetes ao compêndio

Depois de emitir `VERIFY_STATUS`, e **apenas quando o vault AI-Brain existir**, olhe a
tarefa que acabou de terminar e liste os conceitos, técnicas ou métodos que ela usou.
Confira o que já está catalogado:

```bash
python "$CLAUDE_PLUGIN_ROOT/tools/compendium.py" --root "$VAULT_PATH/AI-Brain" check
```

O que propor, o que não propor e os três campos de cada proposta: `references/compendio.md`.

**Nada entra sozinho.** A proposta vai ao usuário; quem edita `compendio/terms.toml` é
ele. Este passo nunca altera o `VERIFY_STATUS`.
