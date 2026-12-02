---
name: harness-workflow
description: "Orquestrador de pipeline v2. Lê classificação do hook (L0/L1/L2), roteia para pipeline correto (brainstorming, write-a-prd, grill-me, prd-to-plan, tdd, etc.), mantém state.json, registra métricas. Usar quando <harness-classification> aparece com L1+ no contexto."
category: workflow
risk: low
source: custom
date_added: "2026-03-24"
metadata:
  version: 3
  triggers: harness-classification, L1, L2, pipeline, feature, bug, refactor, architecture
---

# Harness Workflow v3 — Roteador de Pipeline

> **Precedência:** CLAUDE.md SEMPRE tem prioridade sobre esta skill.

## Harness4Contract v1

`contract/` é a superfície canônica compartilhada com Harness4Codex. O
`state.json` é uma projeção legível; `harness.db`, no bucket da sessão, é a
autoridade para revisão CAS, gates, artefatos e evidência fresca. Resolva o bucket
com `python "$PR/scripts/harness_paths.py" --cwd "$PWD" --session-id "<session_id>"`.

Toda transição usa `scripts/state_cli.py`: `artifact`, `transition`, `touch`, `evidence` e
`complete`. Teste com exit 0 e zero casos coletados não verifica. Mudança posterior
de código invalida evidência anterior. Gates `approve-spec`, `approve-plan`,
`answer-clarifications`, `branch-open` e `escalation` exigem decisão humana explícita.

Antes de propagar qualquer artefato, aplique uma vez `DROP / CONSTRAIN / RETAIN`:
DROP retira direção editorial rejeitada do trabalho e da memória temática; auditoria
indispensável guarda apenas id, localização e destino DROP. CONSTRAIN mantém
predicados persistentes de segurança, conformidade, privacidade e formato na
fronteira. RETAIN mantém limite científico local à alegação e à evidência.

## Quando ativar

Ative quando o contexto contiver `<harness-classification>` com `level: L1` ou `level: L2`.
Para L0, NÃO ative — execute direto sem pipeline.

## Protocolo

1. **Ler classificação** — extraia level, type, pipeline do bloco injetado pelo hook. O `state.json` traz `classification_meta.suggested` (vindo do **regex**, rápido/offline) com `final: null` para L1+.
2. **Confirmar classificação (camada semântica)** — ANTES de anunciar, avalie a intenção REAL do prompt do usuário e compare com o `suggested`. Execute **sempre**, concordando ou não:

   ```bash
   # UMA CHAMADA POR LINHA, CAMINHO LITERAL. Sem `;`, sem `&&`, sem `$( )`, sem
   # continuacao com barra invertida — nova linha tambem e composicao.
   # `2>&1` PODE. Redirecionar para ARQUIVO (`> saida.txt`, `&> saida.txt`) continua sendo
   # escrita e continua contando.
   # A isencao do contador de escrita (hooks/harness-transactional.py:152-173)
   # so vale para comando SEM composicao de shell.
   # Origem de cada regra deste bloco: references/historico.md.
   #
   # Passo 1 — leia `~/.claude/harness/plugin-root` com a ferramenta Read, nao
   #           com shell.
   # Passo 2 — resolva o balde UMA vez por sessao e anote o valor impresso.
   #           Esta linha SOBE o contador: e `python`, e o hook nao pode saber
   #           se um interpretador escreve. Custo conhecido, pago uma vez.
   #           Excecao: o pin da sessao repina quando fica parado alem de
   #           HARNESS_PIN_TTL_H e o projeto e outro, e o caminho anotado passa
   #           a ser de um balde que os hooks largaram. `state_cli.py` e
   #           `record_signal.py` recusam esse balde com exit 2 e imprimem o
   #           atual: re-resolva e siga com ele, nunca recrie a task a mao.
   # --session-id NAO e opcional: sem ele o CLI devolve o bucket do PROJETO,
   # e o hook escreve no bucket da SESSAO. Mesma forma do preambulo
   # "Harness4Contract v1", acima.
   python "<PLUGIN_ROOT>/scripts/harness_paths.py" --cwd "<cwd>" --session-id "<session_id>"
   # Passo 3 — substitua <PLUGIN_ROOT> e <STATE_DIR> pelos valores literais.
   #           Esta linha e isenta porque nao tem composicao nenhuma.
   python "<PLUGIN_ROOT>/scripts/confirm_classification.py" --final "<L1-feature|L2-bug|...>" --confidence "<0.0-1.0>" --expect-task "<task_id>" --harness-dir "<STATE_DIR>"
   ```

   - **`--confidence`** é a sua confiança na classificação final, de 0 a 1 — não a do regex. Sem ele o banco grava `NULL` (não declarada).

   - **Concorda** → passe `--final` igual ao `suggested`; o script grava `agreed = true`.
   - **Discorda** (ex.: regex marcou L2 por conter "feature", mas é uma adição L1 pequena; ou o oposto) → passe o `--final` correto: o script grava `agreed = false`, corrige `classification` e **troca `pipeline`** sozinho, lendo a arvore de contrato que estiver valendo (`contract/pipelines.json`, ou a canonica do master-harness quando ela estiver alcancavel).
   - Se o usuário corrigir explicitamente depois → rode de novo com `--source human_override`.
   - **Não edite `classification_meta` à mão.** O porquê das regras deste passo está em `references/historico.md`.
3. **Anunciar** — exiba: "Harness v3: {level}-{type} → {pipeline}" (sinalize se houve correção semântica).
4. **Atualizar estado** — registre artefato e avance com `state_cli.py`, sempre passando a revisão esperada; o helper sincroniza `state.json`.
5. **Invocar skills** — na sequência do pipeline, usando Skill tool.
6. **Obrigações** — uma fase existente pode reutilizar artefato válido, mas a transição e sua evidência continuam registradas.
7. **DONE** — grave evidência fresca, execute `state_cli.py ... complete`, então registre a task:
   ```bash
   # Mesma regra do passo 2: uma chamada por linha, caminho literal.
   # <PLUGIN_ROOT> e <STATE_DIR> ja foram resolvidos no inicio do pipeline.
   python "<PLUGIN_ROOT>/scripts/record_signal.py" --completed --steps "step1,step2,..." --expect-task "<task_id>" --harness-dir "<STATE_DIR>" --signals-dir "<HARNESS_ROOT>"
   ```
   (grava em `signals.json` com `classification_meta` e recalcula `avg_classify_accuracy`; idempotente por `task_id`). Para troca de tarefa antes do fim: `--abandoned --reason "<motivo>" --expect-task "<task_id>"` — o `--expect-task` é obrigatório com `--abandoned`.
   **Sempre passe `--expect-task` com o task_id anotado no INÍCIO do pipeline.** O que o script lê com ele: `references/detalhes.md`.
   **Exit 2 não se conserta editando o `state.json`.** Exit 2 com banco no balde quer dizer que o `--harness-dir` não é o balde da sessão da task.
   **`--abandoned` sem `--expect-task` sai 2 sem encerrar nada.** A mensagem traz a linha para copiar e lista as tasks recentes do balde, para quem perdeu o id (`docs/specs/sinal-da-task-substituida-diagnostico.md`).

## Pipelines

Os nomes abaixo são **fases** (espelham `PIPELINES` em `harness-classify.sh`). O hook grava a fase-lista em `state.json.pipeline`; a seção **Motor de Execução** mapeia cada fase ao mecanismo real (skill direta, Workflow de fan-out, ou gate humano).

| Classificação | Fases |
|---|---|
| **L1-feature** | write-spec-light → tdd → verify-against-spec |
| **L1-bug** | systematic-debugging → tdd → verify |
| **L1-refactor** | write-spec-light → tdd → verify-against-spec |
| **L1-review** | code-review → verify |
| **L1-docs** | source-selection → documentation → verify |
| **L2-feature** | discuss → brainstorming → graph-context → write-spec → grill-me → approve-spec → design-doc → validate-plan → approve-plan → tdd → verify-multimodel |
| **L2-bug** | systematic-debugging → graph-context → grill-me → tdd → verify |
| **L2-refactor** | discuss → graph-context → write-spec → grill-me → approve-spec → design-doc → validate-plan → approve-plan → tdd → verify-multimodel |
| **L2-architecture** | discuss → brainstorming → graph-context → write-spec → grill-me → approve-spec → design-doc → validate-plan → approve-plan → tdd → verify-multimodel |
| **L2-review** | graph-context → code-review → verify-multimodel |
| **L2-docs** | source-selection → graph-context → documentation → verify-against-spec |

> **Zero skills fantasma:** removidos `triage-issue`, `request-refactor-plan`, `improve-codebase-architecture`, `prd-to-plan`, `write-a-prd`, `execucao`. Cada fase mapeia a um mecanismo real — ver "Mapa fase → mecanismo" abaixo, que agora cobre as 18. A vez em que isso foi falso: `references/historico.md`.
>
> **autoresearch** é acelerador opcional; uso e defaults por etapa em `references/opcionais.md`.

## Motor de Execução: Workflows + Gates

> **Princípio:** fases SEM humano podem virar **Workflow** (fan-out determinístico em background); fronteiras COM humano são **gates** (`AskUserQuestion`) ENTRE as fases. O `state.json` é a máquina de estados que sobrevive entre turnos — `status: "awaiting_gate"` é retomado pelo hook no próximo prompt.

### Mapa fase → mecanismo

| Fase | Mecanismo | Como |
|---|---|---|
| (classificação) | inline | confirmar via `scripts/confirm_classification.py` (Protocolo, passo 2) |
| `discuss` | skill | `Skill(skill="discuss")` → `docs/CONTEXT.md` |
| `brainstorming` | skill | `Skill(skill="superpowers:brainstorming")` |
| `graph-context` | skill | `Skill(skill="graph-context")` — knowledge graph (graphify) primeiro; fallback `wf-context-scan` |
| `write-spec` / `write-spec-light` | skill | `Skill(skill="write-spec[-light]")` |
| `grill-me` | skill + **Workflow** | `Skill(skill="grill-me")` — o passo 0 dela chama `wf-grill` para gerar o conjunto adversarial em contexto limpo; o loop com o humano segue na skill, sem limite |
| `design-doc` | skill | `Skill(skill="design-doc")` |
| `validate-plan` | skill | `Skill(skill="validate-plan")` |
| `systematic-debugging` | skill | `Skill(skill="superpowers:systematic-debugging")` — primeira fase dos pipelines de bug |
| `tdd` | skill | `Skill(skill="superpowers:test-driven-development")` |
| `approve-spec` / `approve-plan` | gate humano | gravar gate, obter decisão explícita e resolver antes de avançar |
| `verify-multimodel` | **Workflow** | `wf-verify-multimodel` (review multi-perspectiva + adversarial) |
| `verify-against-spec` (L1) | skill | `Skill(skill="verify-against-spec")` (Workflow opcional) |
| `verify` (bug) | skill | `Skill(skill="superpowers:verification-before-completion")` |
| `source-selection` | skill | `Skill(skill="source-selection")` — decide qual fonte manda antes de escrever doc |
| `documentation` | skill | `Skill(skill="documentation")` — escreve a partir da tabela de fontes |
| `code-review` | comando | `/code-review` (built-in do Claude Code). Sem argumento revisa o diff atual; aceita PR, branch ou path |

### Invocando um Workflow

Na fase mapeada para Workflow, chame a tool **Workflow** com o script e os `args`:

Primeiro resolva o caminho do plugin — ele varia por máquina e por versão instalada:

```bash
cat "${HARNESS_DIR:-$HOME/.claude/harness}/plugin-root"
```

Depois use o valor retornado como prefixo. `scriptPath` vai para a tool, **não para um shell** — substitua `<PLUGIN_ROOT>` pelo caminho literal que o comando acima imprimiu:

```
Workflow({
  scriptPath: "<PLUGIN_ROOT>/scripts/workflows/wf-verify-multimodel.js",
  args: { task_id, changed_files: [...], spec_path: "docs/specs/<slug>-spec.md", base_ref: "HEAD",
          repo_root: "<raiz do worktree da task>" }
})
```

`repo_root` diz a revisores e adjudicador onde está o código: sem ele, eles leem
caminho relativo no diretório da sessão, que pode ser outro worktree.

Retorna JSON. Workflows disponíveis (validar com `node scripts/workflows/validate_workflows.cjs`):
- `wf-verify-multimodel.js` → `{ pass, critical_count, nao_adjudicados, findings[], nos_mortos[], summary }` (5 dimensões em paralelo + adjudicação adversarial de crítico/alto). `pass` só é `true` com zero crítico/alto confirmado, zero nó morto **e zero achado não adjudicado**: finding não julgado não é finding liberado. Cada finding traz `n` (posição) e `adjudicado`; os não adjudicados vão para a triagem da seção "verify (com gap-closure)".
- `wf-context-scan.js` e `wf-grill.js` (chamados pelas skills `graph-context` e `grill-me`): formato de retorno em `references/detalhes.md`.

> Workflows exigem opt-in do usuário; **esta skill instruir a chamada já é o opt-in válido**. Não bloqueiam interação — toda decisão humana ocorre em gate ENTRE Workflows.

### Regras de fan-out

Quatro regras antes de abrir qualquer Workflow (o porquê de cada uma e o exemplo
de fan-in: `references/detalhes.md`).

**1. Teste da aresta falsa — decide se há grafo.** Percorra o trabalho passo a
passo e pergunte em cada um: *este passo precisa do resultado do anterior?* Se
sim, a aresta é real, mantenha a ordem. Se não, não há aresta — a espera é
desperdício e os dois jobs rodam juntos. **Se você não encontrar dois jobs sem
aresta entre eles, não abra Workflow.** O mesmo vale quando o usuário quer aprovar cada
passo, quando o trabalho é exploratório, ou quando a tarefa é pequena e isolada.

**2. Censo de nós — conte antes de filtrar.** Compare o
número de retornos com o número esperado, nomeie quem morreu, e **não deixe
`pass: true` sair de cobertura incompleta** — "nada encontrado" e "ninguém
procurou" são resultados diferentes.

**3. Fan-in em camadas — antes que a síntese estoure.** Quebre em lotes, resuma cada lote, sintetize os resumos: o nó final lê 25
resumos, não mil saídas brutas.

**4. Descontaminar a aresta — decida o que NÃO viaja.** Regra: para um nó que julga, a aresta carrega **alegação + localização +
critério**. Nunca a justificativa, nunca a conversa que gerou o artefato, nunca o
`CONTEXT.md` de quem escreveu. O raciocínio segue no *retorno*, para o humano ler
— não no *prompt*, para a máquina imitar.

Vale para toda fase de julgamento, não só código: `wf-verify-multimodel` (o
adjudicador recebe a alegação, não o `rationale`) e `wf-grill` (as cinco lentes
recebem o caminho da spec, não o brainstorming que a produziu).

> A pergunta que fecha as quatro regras: *que contexto viaja nesta aresta, e por
> quê?* Regra 1 decide se a aresta existe; a 4 decide o que ela carrega.

### Gates (decisões humanas via AskUserQuestion)

Ao atingir uma fronteira de decisão: grave `pending_gate` no state, marque `status: "awaiting_gate"`, use `AskUserQuestion`. Após resolver: limpe `pending_gate`, volte `status: "active"`, prossiga.

| Gate | Quando | Pergunta |
|---|---|---|
| `answer_clarifications` | spec tem `[NEEDS CLARIFICATION]` | uma pergunta por ambiguidade (com opções sugeridas) |
| `approve_spec` | após `grill-me` | Aprovar spec / Revisar / Cancelar |
| `approve_plan` | após `design-doc`/`validate-plan` | Aprovar plano / Revisar / Cancelar |
| `escalation` | `verify` falha após 2 gap-closures | mostrar gaps e pedir direção |

"Revisar" re-invoca a fase anterior; clarifications respondidas são gravadas na spec.

### Verify + gap-closure

O protocolo inteiro (rodadas, bloqueio, triagem, checador, ordem até o
`complete`) está na seção **"verify (com gap-closure)"**, mais abaixo.

## Artefatos por fase

Todas as etapas downstream DEVEM ler e respeitar CONTEXT.md. O que cada fase faz,
e a compatibilidade com a v2: `references/detalhes.md`.

| Fase | Artefato |
|---|---|
| `discuss` | `docs/CONTEXT.md` (decisoes Locked/Deferred/Discretion) |
| `write-spec` | `docs/specs/{feature-slug}-spec.md` |
| `write-spec-light` | `docs/specs/{feature-slug}-spec-light.md` |
| `design-doc` | `docs/specs/{feature-slug}-design.md` |
| `verify-against-spec` | `docs/specs/{feature-slug}-verification.md` |

## Advisor Strategy

Primitiva da API (`advisor_20260301`), em outra camada que o Harness v3.
**NÃO** refatorar pipelines atuais para incluir advisor step. **NÃO** criar skill `advisor` (confunde orchestration vs API primitive).
Quando considerar incorporá-la: `references/opcionais.md`.

## verify (com gap-closure)
A fase de verificação no fim de cada pipeline:

1. **L1** → `Skill(skill="verify-against-spec")`. **Bug** → `Skill(skill="superpowers:verification-before-completion")` (testes/lint/type-check). **L2** → o Workflow `wf-verify-multimodel`, pelo protocolo de rodadas abaixo.
2. Apresentar a tabela de `findings` retornada.

**Protocolo de rodadas (L2).** Origem: `references/historico.md`. Hoje o `pass` só é
`true` sem achado aberto, e o DONE exige destino escrito para cada achado não
adjudicado, conferido por script (spec `verify-adjudica-tudo`, REQ-F8).

1. **Rodada** = uma execução do Workflow. No máximo **3 por task** (a inicial e
   mais 2), um contador só para bloqueio e triagem. Passe `repo_root` com a raiz
   do worktree da task.
2. **Copie a saída logo depois da rodada.** O `.output` do host (o
   `<output-file>` da notificação) some em horas; a cópia fica no balde da task,
   fora do repo, em `<STATE_DIR>/verify/<run id>.json` (`<run id>` = o `wf_…`
   que o tool devolveu). Nunca edite a cópia. Execução que o host abortou (saída
   sem `result`) não é rodada: não a copie — ela conta como nó morto (passo 6).
   Se já copiou, mova a cópia para fora de `<STATE_DIR>/verify/` e diga no
   closure-plan qual execução era; o checador sai 2 enquanto ela estiver lá.
   ```bash
   mkdir -p "<STATE_DIR>/verify"
   cp "<output-file da notificação>" "<STATE_DIR>/verify/<run id>.json"
   ```
   ```powershell
   New-Item -ItemType Directory -Force "<STATE_DIR>/verify"
   Copy-Item "<output-file da notificação>" "<STATE_DIR>/verify/<run id>.json"
   ```
3. **Bloqueio** (crítico/alto confirmado, ou `nos_mortos` não vazio) → gap-closure:
   delta-tasks no `docs/closure-plan.md`, conserto com teste.
4. **Triagem.** Todo achado com `adjudicado: false`, de toda rodada, com ou sem
   bloqueio, ganha uma linha na seção `## Destino dos achados não adjudicados` do
   `closure-plan.md`:
   - `consertado` — código ou teste mudou; a referência diz o teste que pega o defeito ou o commit;
   - `limite` — comportamento real aceito; a referência diz o motivo;
   - `nao-defeito` — falso positivo ou fora do diff; a referência diz por quê.

   Limite que reaparece numa rodada seguinte ganha linha nova (a referência pode
   apontar a decisão anterior). Não filtre achado já declarado limite: na medição,
   um deles era defeito e só foi consertado porque voltou.
5. **Conserto de código** (bloqueio ou triagem) → nova rodada, obrigatória se
   ainda houver rodada. Antes dela, o checador não pode apontar `PENDENTE`.
6. **Nó morto sem código mudado**: rodar de novo não conta no limite; um segundo
   nó morto seguido vai ao gate `escalation`.
7. **3ª rodada**: bloqueio → gate `escalation`. Conserto pedido pela triagem
   fecha com teste que pegue o defeito, e o relatório de verificação lista esses
   **consertos sem rodada de revisão**. Se o usuário decidir fechar com o
   bloqueio consertado e sem rodada nova, o checador seguirá saindo 1 pelo
   `BLOQUEIO` da cópia da 3ª rodada (a cópia não se edita): o fechamento vale
   com a tabela completa — nenhum `PENDENTE` nem `INVALIDA` —, e o closure-plan
   registra a decisão com data e o conserto com teste e mutante.
8. **Checador**, antes de cada rodada nova e antes do `complete`:
   ```bash
   python "<PLUGIN_ROOT>/scripts/checar_triagem.py" --plano "docs/closure-plan.md" --saidas "<STATE_DIR>/verify"
   ```
   Sai 0 (tudo decidido, última rodada sem bloqueio), 1 (pendente, linha
   inválida ou bloqueio — imprime as linhas prontas para colar: troque destino e
   referência) ou 2 (cópia ilegível).
9. **Ordem no fim:** tabela → checador saindo 0 → evidência de teste final →
   `state_cli complete`. Escrita depois da evidência a transforma em histórico, e
   o hook conta `python` como escrita: o checador vem antes da evidência.
10. **No DONE**, mostre a tabela de destinos ao usuário — `limite` e
    `nao-defeito` são decisão de quem escreveu o código, e a medição achou quatro
    "limites" que eram defeito.

**closure-plan.md** deve conter:
```markdown
# Closure Plan — [task_id]
## Gaps encontrados
- [gap 1]: [descricao + evidencia]
## Delta tasks
- [ ] [task especifica para fechar gap 1]
## Destino dos achados não adjudicados
| Rodada | # | Achado | Destino | Referência |
|---|---|---|---|---|
| wf_… | 7 | início do título do achado (20+ caracteres) | consertado | teste, commit ou motivo |
## Origem
- Verificacao que falhou: [qual teste/check]
- Rodada: 1 de 3
```

## Modelos secundários (Codex/Gemini — opcional)

> **Status:** o review multi-perspectiva primário é o Workflow `wf-verify-multimodel` (agents Claude em paralelo, 5 dimensões + adjudicação). Codex/Gemini são **secundários opcionais**. O plugin `multi-model@local` está **desabilitado** — NÃO dependa dele nem leia `routing.json`.

Como incluir um secundário (Codex, Gemini, ou dentro de um Workflow): `references/opcionais.md`.

### Degradação graciosa

- Secundário indisponível → pular, seguir com o resultado do `wf-verify-multimodel`.
- Timeout → marcar "skipped", seguir.
- **O pipeline NUNCA trava por causa de modelo secundário.**

## DONE — registrar métricas

Ao completar (ou abandonar) o pipeline, **NÃO edite `signals.json` à mão**. Use o helper:
a receita do Protocolo, passo 7, com os três valores abaixo. Exemplo com valores, o
que o script grava e o escopo do estado: `references/detalhes.md`.

```bash
# Resolva uma vez, no INICIO do pipeline, e anote os tres valores literais:
#   <HARNESS_ROOT>  = $HARNESS_DIR, ou ~/.claude/harness (leia com Read)
#   <PLUGIN_ROOT>   = conteudo de <HARNESS_ROOT>/plugin-root (leia com Read)
#   <STATE_DIR>     = saida de harness_paths.py (passo 2 do Protocolo)
# state.json e o contador vivem no balde; signals.json e agregado na raiz.
```

**Não edite o `state.json` à mão para encerrar.** Desde 2026-09-23 (ramo
`ciclo-de-vida-da-task`) quem responde "há task viva?" é o `harness.db`, não a
projeção: `state_cli.py complete` encerra a task concluída, `record_signal.py
--abandoned` encerra a abandonada, e o `state.json` só acompanha. Uma projeção
editada para `done` com a task viva no banco é reescrita no prompt seguinte, e a
task volta como CONTINUING.

## Artefatos

- **Artefatos de projeto** → `./docs/` (PRDs, planos, issues)
- **Estado operacional** → `~/.claude/harness/` (state.json, signals.json)

## Princípios

- **CLAUDE.md é rei** — usuário pode override qualquer pipeline
- **Degradação graceful** — se uma skill não existe, pula e continua
- **Grill-me sem limite** — convergência natural, não contagem
- **Artefatos são o trace** — PRDs e planos gerados são evidência natural do trabalho
