# harness-workflow — detalhes

> Como as peças funcionam por dentro: formato de retorno, exemplo, o que cada
> fase faz, o que o `record_signal.py` grava. A regra em vigor é a do `SKILL.md`.
> Leia quando precisar desse detalhe para executar ou depurar um passo.

## Retornos dos Workflows de contexto e de grill

- `wf-context-scan.js` → `{ files[], patterns[], constraints[], risks[], cobertura }` (exploração paralela do codebase). `cobertura.angulos_mortos` nomeia o que faltou no mapa.
- `wf-grill.js` → `{ perguntas[], bloqueantes, lentes_mortas[], cobertura, summary }` (5 lentes adversariais sobre a spec, em janelas novas). Recebe **só** `spec_path` e `context_path` — nunca a conversa que produziu a spec. `lentes_mortas` não-vazio significa cobertura incompleta, não ausência de achado.

## Regras de fan-out — o porquê de cada uma

Quatro regras antes de abrir qualquer Workflow. Custam uma linha cada e evitam as
falhas que não avisam.

**1. Teste da aresta falsa.** Sem dois jobs sem aresta: É um loop, e loop está certo: a
coordenação seria puro overhead.

**2. Censo de nós.** `filter(Boolean)` descarta agente
morto em silêncio. Numa cadeia, um nó morto para tudo e é óbvio; num fan-out, um
nó morto entre duzentos entra num relatório com cara de completo. Implementado como `censoNos` em
`scripts/workflows/wf-verify-multimodel.js` e `wf-context-scan.js`.

**3. Fan-in em camadas.** Fan-out largo cujo merge
lê todas as saídas de uma vez estoura o contexto antes de sintetizar qualquer
coisa.

```javascript
const lotes = chunk(resultados, 40)
const resumos = await parallel(lotes.map((l) => () => agent('resuma este lote', { input: l })))
return agent('escreva a resposta a partir dos resumos', { input: resumos })
```

**4. Descontaminar a aresta.** Um nó verificador só vale
porque a janela dele é nova: verificação adversarial funciona por **contexto
descorrelacionado**. Se a aresta que chega nele carrega o raciocínio de quem
produziu o resultado, as duas pontas voltam a correlacionar e o viés de
confirmação retorna — o refutador ancora na narrativa antes de abrir o arquivo, e
o relatório sai com carimbo de revisado. Travado em
`tests/test_workflow_returns.py::test_adjudicador_nao_recebe_rationale`.

## O que cada fase faz (v2.1 e v3.0 — SDD)

### discuss
Alinhamento upstream com usuario. Gera `docs/CONTEXT.md` com decisoes Locked/Deferred/Discretion. Invocar via `Skill(skill="discuss")`.

### validate-plan
Verificacao pre-execucao. Verifica se plano cobre todos requisitos do CONTEXT.md/PRD. Detecta gaps, auto-revisa ate 2x. Invocar via `Skill(skill="validate-plan")`.

### write-spec
Gera spec formal completa com user stories priorizadas (P1/P2/P3), acceptance criteria Given/When/Then, boundaries ALWAYS/NEVER/ASK, e `[NEEDS CLARIFICATION]` para ambiguidades. Substitui `write-a-prd` em L2. Invocar via `Skill(skill="write-spec")`.

### write-spec-light
Versão enxuta para L1 (~50 linhas: objetivo, REQs, ACs Given/When/Then, boundaries mínimas). Invocar via `Skill(skill="write-spec-light")`.

### design-doc
Gera design técnico separado (arquitetura, data model, API contracts, test strategy, risks) a partir de spec aprovada. Usado em L2 entre `grill-me` e `validate-plan`. Invocar via `Skill(skill="design-doc")`.

### verify-against-spec
Estende `verify` com verificação item-por-item da spec: cada REQ, AC, US, boundary e success criterion é checado com evidência concreta. Gera report de cobertura e lista de gaps. Invocar via `Skill(skill="verify-against-spec")`.

### Backward compatibility v3
- `write-a-prd` ainda funciona (legacy). Novos pipelines L1/L2 usam `write-spec`/`write-spec-light`.
- `verify` tradicional ainda funciona. Novos pipelines usam `verify-against-spec`.
- Pipelines L1/L2-bug e L1-refactor mantêm fluxo antigo (bug/refactor não precisa de spec formal).

## `record_signal.py` por dentro

Sobre o `--expect-task`: Com ele, e com `harness.db` no balde, o registro sai do banco pelo id — `task_id`, classificação, `classification_meta` e arquivos da SUA task —, mesmo quando a projeção já é de outra (task substituída por trabalho novo). O contador `.session-files-count` só entra se for da sua task, e o registro diz se entrou (`contador_usado`). Sem banco, ou sem a task nele, vale a projeção: se ela for de outra task (incidente 2026-06-12), o script sai 2 sem gravar.

Exemplo com valores (a receita em vigor é a do Protocolo, passo 7):

```bash
# UMA CHAMADA POR LINHA. Nada de `;`, `&&`, `$( )` ou barra de continuacao:
# comando composto perde a isencao do contador de escrita. Ver Protocolo,
# passo 2.

# Pipeline concluído com sucesso (--expect-task = task_id do INÍCIO do pipeline;
# aborta com exit 2 se o state foi trocado por outra sessão no meio)
python "<PLUGIN_ROOT>/scripts/record_signal.py" --completed --steps "discuss,write-spec,grill-me,design-doc,tdd,verify-against-spec" --expect-task "t-20260612-033900" --harness-dir "<STATE_DIR>" --signals-dir "<HARNESS_ROOT>"

# Tarefa abandonada (troca de assunto / cancelamento). --expect-task e
# obrigatorio aqui: na troca de assunto a projecao ja e da task NOVA, e o
# abandono sem o id encerraria justamente ela.
python "<PLUGIN_ROOT>/scripts/record_signal.py" --abandoned --reason "user_switch" --expect-task "t-20260612-033900" --harness-dir "<STATE_DIR>" --signals-dir "<HARNESS_ROOT>"
```

> **Escopo do estado (desde 2026-07-28).** `state.json`, `.session-files-count` e
> os traces ficam em `$ROOT/projects/<slug>/`, um bucket por repositório. Antes
> havia um único state para a máquina inteira: o contador chegou a 130 arquivos
> sob um mesmo `task_id`, misturando dois projetos, e a promoção L0→L1 de um repo
> era disparada por edições em outro. `HARNESS_SCOPE=global` restaura o
> comportamento antigo. `signals.json` continua na raiz de propósito — a
> telemetria é agregada e seus registros são chaveados por `task_id`.

O script (idempotente por `task_id`):
1. Com `--expect-task` e a task no `harness.db`: lê `task_id`, `classification`,
   `classification_meta` e arquivos do banco, pelo id. Senão, do `state.json`
2. Conta `files_modified` (banco ∪ contador, o contador só se for da task) e deriva
   `actual_level` (0-1=L0, 2-3=L1, 4+=L2)
3. Acrescenta/atualiza a task em `signals.json` → array `tasks`
4. Recalcula `aggregates`, incluindo o bloco `classify` (`avg_classify_accuracy`,
   `regex_vs_semantic_agreement`, `human_override_count`) — fechando o loop de feedback
5. Com `--abandoned` (exige `--expect-task`), encerra a task esperada como
   `abandoned` no `harness.db` — nunca a da projeção
6. Não escreve `state.json` nem o contador
