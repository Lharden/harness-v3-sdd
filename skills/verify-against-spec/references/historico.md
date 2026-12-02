# verify-against-spec — histórico

> De onde veio cada regra, e o texto que foi substituído. A regra em vigor é a do
> `SKILL.md`. Leia quando for questionar, mudar ou remover uma regra.

## Passo 4 — três estados

*Absorvido de QoderAI/better-harness (2026-08-13), cujo modelo de evidência declara: comportamento não observado NUNCA é pontuado.*

## Passos 4b e 4c — auditoria de suposição

*Absorvido de @0xWast3 (2026-08-26): o nó de auditoria checa a saída contra a
suposição que a justificou, não contra o objetivo. Irmão do buraco
`human_approvals` em `wiki/decisions/estado-duravel-do-pipeline.md`.*

## Passo 7b — conferir o diff do subagente

O princípio já valia ("não tome relatório de agente pelo valor de face"); o que faltava era a ação que o torna conferível.

## Substituído — "Integração com pipeline"

> **Substituído por** `harness-workflow`, seção "Pipelines" (quais pipelines
> terminam nesta skill: L1-feature, L1-refactor e L2-docs) e seção
> "verify (com gap-closure)" (o que acontece com `PARTIAL` e `FAIL`: gaps no
> `docs/closure-plan.md`). O fluxo abaixo cita `prd-to-plan`, que saiu do Harness, e
> trata `closure-plan` como skill, quando ele é um documento. Não siga o texto
> abaixo; ele fica como registro. Movido para cá em 2026-12-02 (decisão do
> usuário, `docs/specs/skills-enxutas-spec-light.md`, REQ-004).

Fluxo típico em pipelines L1 e L2 do Harness v3:

```
L1: classify → write-spec-light → prd-to-plan → tdd → verify-against-spec → [DONE ou closure-plan + iteração]
L2: classify → discuss → write-spec → validate-plan → tdd → verify-against-spec → [DONE ou closure-plan + iteração]
```

Em ambos os casos, `verify-against-spec` é o penúltimo step. Se `VERIFY_STATUS=PASS`, o pipeline chega a `DONE`. Se `PARTIAL` ou `FAIL`, o `harness-workflow` invoca `closure-plan` para decidir o próximo movimento (iterar mais uma rodada, abrir follow-up, ou aceitar débito técnico).

Esta skill é o garantidor final da rastreabilidade spec-driven: sem ela, o Harness v3 degenera para o v2 tradicional, onde "testes verdes" é confundido com "spec cumprida".
