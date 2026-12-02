# Turno operacional pagando custo de pipeline — diagnóstico

Ramo `fix/portao-mede-a-arvore`, base `origin/main` em `4766cf5`. Sessão de
investigação aberta a partir da sessão WPC em 2026-12-02.

## Resumo

| Item | Causa medida | Destino |
|---|---|---|
| 20 min do turno "abra a pasta" | ~17 min: hook PostToolUse do plugin `remember` relendo o transcript de 296 MB (348 s por chamada fora do cooldown) | D4 decidida: plugin desligado no notebook em 02/12, nada a extrair; desktop pendente |
| 1a. Stop bloqueando turno operacional | `code_revision` mede atividade: 74% das revisões da task eram `shell-placeholder`; os 2 bloqueios do dia vieram de `Get-ChildItem` e `pytest` sem mudança de arquivo | **consertado** neste ramo: digesto da árvore, duas metades falsificadas |
| 1b. Task viva 26 h | task do regex nunca adotada (0 transições, classificação não confirmada) + continuação de toda task não entregue + TTL de 72 h; 42% das tasks L1/L2 desde 01/11 | **consertado** em `fix/task-nao-adotada` (D1) |
| 2. Classificação espúria | o custo é o portão armado desde a fase 1 em `review` | **consertado** em `fix/task-nao-adotada` (D2) |
| 3. Contexto pós-compactação | host reinjeta 10 skills inteiras (102 KB); `harness-workflow` sozinha tem 36 KB | D3 escolhida: enxugar as skills, task própria |
| 4. Hooks lentos | SessionStart do harness 9,0 s (mediana) em paralelo com o do `remember` 8,3 s; classify 2,3 s por prompt | registrado; D4 cobre o pior |

## O incidente

Sessão `6905266c` (projeto `SLB - Project Services Digital`), 2026-12-02. O
usuário pediu às 16:16:24Z "abra a pasta de fluxos para atualizar"; às 16:43Z
reclamou de 20 min para abrir uma pasta e de trabalho não pedido. A task
`t-20261201-145840984665` (`L1-review`) estava viva desde 2026-12-01 14:58Z e foi
encerrada à mão com `record_signal.py --abandoned`.

Fontes, todas lidas só para leitura: o transcript
`~/.claude/projects/C--...-SLB---Project-Services-Digital/6905266c-....jsonl`
(296 MB, 91 606 linhas), o `harness.db` do balde
`SLB---Project-Services-Digital-5b68f55b/sessions/6905266c-...-f6c58044`, os logs
do plugin `remember` em `<projeto>/.remember/logs/` e, para o censo, todos os
`harness.db` de `~/.claude/harness/projects`. Os scripts de medição ficaram no
scratchpad da sessão; os números abaixo são a saída deles.

## Onde foram os 20 minutos

Linha do tempo do turno, do transcript (anexos `hook_success` dão o fim de cada
hook; `tool_result` dá quando o host devolveu o resultado ao modelo):

| Chamada | Pedida | PostToolUse do harness terminou | Resultado entregue | Espera depois dos hooks do harness |
|---|---|---|---|---|
| `Get-ChildItem … \| Format-Table` | 16:16:32 | 16:16:38 | 16:22:23 | 344 s |
| `Grep` | (mesma mensagem) | 16:22:24 | 16:27:06 | 282 s |
| `cd … && unzip -p … \| python -c …` | 16:27:12 | 16:27:16 | cancelado 16:29:33 pelo prompt seguinte | ≥ 137 s |
| `ToolSearch` (já no turno seguinte) | 16:29:42 | 16:29:43 | 16:35:40 | 357 s |

O Stop **não** bloqueou nesse turno. O custo dominante foi a espera entre o fim
dos hooks do harness e a entrega do resultado: na sessão inteira (desde
2026-12-01 14:00Z), **88 de 319 chamadas** esperaram de 215 s a 437 s nesse
ponto.

Atribuição, por eliminação: `ToolSearch`, `mcp__ccd_turn__update_plan` e `Read`
também esperaram. Para essas ferramentas os únicos hooks de PostToolUse
cadastrados são o do `hookify` (prazo de 10 s no `hooks.json`) e o do
`remember` (`scripts/post-tool-hook.sh`, sem prazo, matcher vazio = toda
ferramenta). O harness não tem hook de PostToolUse para elas. O anexo
`hook_cancelled` de PostToolUse às 16:29:33 confirma um hook ainda rodando 137 s
depois de o do harness terminar. Ver a seção "Item 4" para a medição do custo do
hook do `remember`.

## Item 1 — portão de Stop com tarefa velha

### 1a. Por que `code_revision` subia sem mudança de código (medido)

Na task do incidente, **84 dos 114** incrementos de `code_revision` são toques
`shell-placeholder` (74%). Depois da última edição real (rev 105,
`scripts/wpc/xl.py`, 06:50Z) e da evidência verde que a cobria (rev 108,
07:05Z), as revisões 109 a 114 vieram todas de comando opaco que não mudou
arquivo do repositório:

| Rev | Hora | Comando | Mudou a árvore? |
|---|---|---|---|
| 109 | 11:52 | `Get-ChildItem -Recurse … \| Select-Object … \| Format-Table` | não |
| 110 | 11:59 | `python -m pytest -q tests/test_xl_replace.py tests/test_fixtures_parte_b.py` | não (fixtures geradas caem em pasta ignorada: `.gitignore:11 /*`) |
| 111 | 12:04 | `Get-ChildItem -Recurse -File … \| Select-Object Name, Length` | não |
| 112 | 15:28 | `python -m pytest -q tests/test_xl_replace.py` | não |
| 113 | 16:16 | `Get-ChildItem -Recurse … \| Format-Table` | não |
| 114 | 16:27 | `cd … && for z in *.zip; do unzip -p … \| python -c …; done` | não |

Os dois bloqueios de Stop do dia (11:57Z e 15:28Z) vieram dessas revisões: a
evidência de 108 tinha ficado "velha" sem nenhuma linha de código mudar, e cada
bloqueio custou uma rodada de pytest para liberar uma resposta operacional.

O `git add` + `git commit` da nota do vault (15:27:55Z) **não** subiu a revisão
(`_GIT_NAO_MUDA_ARVORE` já os isenta) — a suposição do enunciado não se
confirmou. O que subiu foi a listagem do PowerShell: `_SOMENTE_LEITURA` só
conhece binários de shell POSIX, e todo cmdlet vira placeholder.

No censo de 142 tasks L1/L2 desde 2026-11-01, o placeholder é 46% do
`code_revision` somado nas tasks que andaram de fase e 64% nas que não andaram.

**Causa raiz:** `code_revision` mede ATIVIDADE ("houve comando que eu não sei
classificar"), e o portão quer saber de MUDANÇA ("o código sob teste mudou desde
a evidência?"). O desenho do conserto já estava em
`portao-mede-atividade-verification.md` §3, adiado pela única incógnita "o custo
de um `git status` por PostToolUse é aceitável?".

### 1b. Por que a task ficou viva 26 h (medido)

- Nasceu de regex: "revise o foi feito até então" → `L1-review`. A
  classificação nunca foi confirmada (`classifications.final = NULL`) e a task
  **nunca andou de fase** (zero linhas em `transitions`, `phase_index = 0`).
- `continuation_policy.continua` mantém viva toda task não entregue, para
  qualquer nível de prompt — é a proteção do HC-00h (task L2 no meio do pipeline
  morta pelo prompt seguinte). Os prompts `L1-bug` de 06:44Z e 11:51Z e o
  `L2-feature` de 22:26Z viraram CONTINUING da task `review`.
- O TTL que encerraria é `HARNESS_PIPELINE_TTL_H=72` (`~/.claude/settings.json`),
  contado de `started_at`. A task anterior da mesma sessão
  (`t-20261128-144352524101`, `L1-feature`, também sem nenhuma transição) morreu
  exatamente por ele, 72 h depois.
- Kind `review` cobra evidência em **toda** fase (`cobra_evidencia_nesta_fase`:
  pipeline sem fase de implementação falha fechada). Então o portão estava armado
  desde o primeiro turno.

Censo desde 2026-11-01: **60 de 142** tasks L1/L2 (42%) nunca tiveram uma
transição; vida mediana 74 h (o TTL de 72 h mais a espera do prompt seguinte),
55 delas encerradas por `pipeline-expired`. Com transição, a mediana é 0,5 h.

### Conserto entregue (1a)

`scripts/digesto_arvore.py` + `hooks/harness-transactional.py`
(`_handle_post_tool`): o comando opaco (o que hoje vira `shell-placeholder`)
mede a árvore depois do fato. Se a árvore está byte a byte como estava na
`code_revision` atual, o toque não conta, e a recusa fica escrita em
`recusas.jsonl` com o motivo `arvore-intacta` e o digesto.

O digesto corrige o desenho do §3 em dois pontos:

- **conteúdo, não estado do git**: `git status --porcelain` lista o arquivo sujo,
  não o conteúdo; uma segunda escrita num arquivo já modificado deixa a saída
  igual. Aqui entra tamanho e `mtime_ns` de cada arquivo (teste
  `arquivo-ja-sujo`);
- **árvore, não `HEAD` nem índice**: `git add` + `git commit` (isentos) mudariam
  um digesto com `HEAD`, e o comando opaco seguinte invalidaria a evidência — o
  padrão exato do incidente (teste `test_sequencia_do_incidente_suite_commit_e_listagem`).

Custo medido: 0,19–0,27 s por comando opaco (master-harness, 819 arquivos;
SLB, 258; harness4claude, 399). Só o comando opaco paga; leitura reconhecida e
git isento continuam sem processo nenhum.

Fail-closed intacto: sem repositório, `git` ausente, prazo de 5 s ou base de
outra task, raiz ou revisão → conta como antes.

**Falsificação, as duas metades medidas** (`tests/test_digesto_arvore.py`, 15
casos):

| Mutante | O que faz | Resultado |
|---|---|---|
| nenhum | — | 15 passed |
| 1 — sem o conserto (`arvore = None`) | volta ao comportamento antigo | 6 failed: os 4 comandos do incidente, a sequência suíte→commit→listagem e o registro da recusa |
| 2 — afrouxado (`intacta` devolve `True` sempre) | "portão que não cobra" | 6 failed: escrita em versionado limpo, em arquivo já sujo, arquivo novo, versionado apagado, revisão mudada por `Edit`, base de outra task |

Limites declarados (também no docstring do módulo): arquivo ignorado pelo git
não entra no digesto (`test_LIMITE_arquivo_ignorado_nao_entra_no_digesto`);
escrita que preserva tamanho e `mtime` não é vista; job em segundo plano que
escreve depois do PostToolUse continua sendo a lacuna que já estava em
`docs/CONTEXT.md` (Deferred), agora pega no comando opaco seguinte.

Efeito no incidente, por leitura da tabela de 1a: as revisões 109–114 não
teriam existido, a evidência de 108 continuaria fresca e os dois bloqueios de
Stop não teriam acontecido.

**Não implantado.** Deploy é consequência de merge: o conserto passa a valer
quando o orquestrador integrar o ramo.

### Conserto (1b) — vida da task que nunca foi adotada

Ver "Decisões para o usuário", D1.

## Item 2 — classificação espúria a cada prompt (medido)

O regex abriu `L2-review` para a reclamação das 16:43Z e `L1-review` para
"revise o foi feito até então". Reclassificando com o `classify_prompt` de
produção os 22 prompts do usuário desde 2026-12-01 14:50Z: 5 saem L1/L2 (2
review, 2 bug, 1 feature); os outros 17 são L0.

O custo da classificação espúria não é a classificação: é o portão armado. Uma
task `review` nasce com `verified = False` e cobra evidência desde a fase 1. Uma
resposta só de texto a "revise o que foi feito" é bloqueada pedindo pytest.

Uma classe "operacional" no regex não foi feita: seria mais um padrão num
classificador que se declara certo em ~30% dos casos, e a classe errada
continuaria armando o portão. Ver D2.

## Item 3 — contexto pós-compactação (medido)

Na última compactação da sessão (2026-12-02 11:04:39Z), os anexos do host que
voltaram ao contexto:

| Anexo | Bytes |
|---|---|
| `invoked_skills` (10 skills, na íntegra) | 102 427 |
| `deferred_tools_delta` | 55 907 |
| `plan_file_reference` | 50 915 |
| `skill_listing` | 45 562 |
| `prompt_snapshot` | 32 643 |
| `mcp_instructions_delta` | 23 748 |

Das 10 skills reinjetadas, as do harness somam ~84 KB, e `harness-workflow`
sozinha tem 35 888 bytes (~9 k tokens); `verify-against-spec`, 21 941. A
reinjeção é comportamento do host (toda skill invocada na sessão volta inteira):
o harness não escolhe o formato, escolhe o tamanho do `SKILL.md`.

Os avisos por prompt do harness são pequenos: `additionalContext` de
UserPromptSubmit com média de 600 bytes (n = 406, máximo 1 241); de
SessionStart, 4 259 bytes (n = 59). Ver D3.

## Item 4 — hooks lentos (medido)

`durationMs` dos anexos `hook_success` da sessão inteira:

| Hook | n | Mediana | p90 |
|---|---|---|---|
| SessionStart `Inicializando Harness v3...` (harness4claude) | 59 | 9,0 s | 15,7 s |
| SessionStart `session-start-hook.sh` (remember) | 22 | 8,3 s | 11,9 s |
| SessionStart `Router warmup...` | 3 | 15,3 s | 16,2 s |
| UserPromptSubmit `Classificando tarefa...` (harness4claude) | 137 | 2,3 s | 3,2 s |
| PostToolUse do harness (`command hook 3`) | 7 456 | 0,37 s | 0,47 s |
| Stop (`command hook 5`) | 549 | 1,1 s | 1,5 s |

O "SessionStart ≥ 8 s" do enunciado são dois hooks em paralelo, o do harness e
o do `remember` (o log dele diz `session-start took 8s`).

O custo grande não está na tabela, porque o hook que o causa não grava
`hook_success` quando sai sem texto: a espera de 215–437 s depois do
PostToolUse, atribuída ao `remember` na seção "Onde foram os 20 minutos".

**Medição do hook do `remember` 0.43.1.** `post-tool-hook.sh` conta as linhas do
transcript para decidir se salva (`_pt_scan_lines`). O incremento depende de um
arquivo `.remember/tmp/transcript-scan.<sessão>`; **não existe nenhum** nem no
projeto SLB nem no master-harness, então toda chamada fora do cooldown de 120 s
relê o transcript desde o byte 1. Reproduzindo as mesmas operações, só leitura,
sobre uma cópia do transcript da sessão:

| Transcript | `$(tail -c +1 …)` | resto (`%X`, `##*\n`, `%partial`, `wc -l`) | total |
|---|---|---|---|
| 20 MB (6 000 linhas inteiras) | 1,7 s | 1,4 s | 3,1 s |
| 296 MB (91 606 linhas, o da sessão) | 336,2 s | 11,9 s | **348,1 s** |

348 s está dentro da faixa observada (215–437 s) e explica a intermitência (88
de 319 chamadas: as que caem fora do cooldown). O custo cresce mais que
linearmente com o tamanho do transcript (×15 de tamanho, ×113 de tempo), então
ele some em sessão curta e domina em sessão longa. Não é defeito do harness; é
do plugin `remember`, e só se manifesta com transcript grande.

## Decisões para o usuário

**Em 2026-12-02 o usuário delegou a escolha ("pode escolher o que julgar mais
eficiente").** Escolhidas as opções recomendadas de D1 a D4; o destino de cada
uma está no fim da seção dela.

### D1 — task que nunca foi adotada vive até o TTL

- **Questão:** task nascida do regex, sem classificação confirmada e sem
  nenhuma transição, fica viva (e com o portão armado, se for `review`) até o
  TTL de 72 h, absorvendo os prompts seguintes como CONTINUING.
- **Relevância:** 42% das tasks L1/L2 desde 2026-11-01; mediana de 74 h de vida.
- **Impacto:** a escolha decide se a decisão D2 de 2026-09-23 ("L0 não encerra
  pipeline vivo") cobre task que nunca começou.
- **Opções:**
  1. **(recomendada)** no prompt seguinte, task sem transição nenhuma **e** sem
     classificação confirmada é encerrada como `nao_adotada`, e o prompt é
     classificado do zero. Prós: regra de uma linha em `continua`; mantém a
     proteção do HC-00h para toda task que andou. Contras: o modelo que pula a
     confirmação perde a task no turno seguinte (é o que já acontece na prática:
     ele não segue o pipeline).
  2. voltar o TTL ao padrão de 24 h (tirar `HARNESS_PIPELINE_TTL_H=72`). Prós:
     zero código. Contras: o zumbi vive 24 h em vez de 72; a task real longa
     também morre em 24 h.
  3. manter.
- Com o conserto de 1a, o zumbi deixa de cobrar evidência por atividade; ele
  continua cobrando a dívida real (mudança sem evidência) e continua injetando
  "Continue the active pipeline" a cada prompt.
- **Escolhida a opção 1, implementada no ramo `fix/task-nao-adotada`.**
  "Adotada" = existe linha em `transitions` (a confirmação semântica grava uma,
  e toda transição de fase também); o banco expõe `adotada` em `_montar`, e
  `continuation_policy.continua` devolve `False` para task não adotada quando há
  prompt. O classify então segue o caminho normal: `start_task` encerra a velha
  como `abandoned` e classifica o prompt do zero. Sem prompt (session-start),
  a task continua. Limite declarado: o modelo que faz uma pergunta antes de
  confirmar a classificação perde a task no prompt da resposta — o protocolo do
  `harness-workflow` manda confirmar antes de qualquer coisa.

### D2 — classificação espúria arma o portão

- **Questão:** task L1/L2 que ainda não mudou código nenhum deve bloquear o Stop?
- **Relevância:** é o que transforma a classificação errada em custo.
- **Impacto:** muda o veredito do portão num eixo novo.
- **Opções:**
  1. **(recomendada)** o portão não cobra task com `code_revision == 0`. Com o
     conserto de 1a, revisão 0 quer dizer "nenhuma mudança real observada nesta
     task": não há código cuja evidência possa estar velha. Prós: uma condição
     em `_handle_stop`; vale para todo kind. Contras: mudança feita antes da task
     nascer (de outra task substituída) deixa de ser cobrada por acaso — hoje ela
     só é cobrada porque a task nova nasce `verified = False`.
  2. `review` passa a cobrar só na fase final, como `docs`. Prós: localizado.
     Contras: review que edita código (como o do incidente) fica sem cobrança até
     o fim.
  3. classe "operacional" no regex. Não recomendada: mais um padrão num
     classificador de ~30% de acerto.
- **Escolhida a opção 1, implementada no ramo `fix/task-nao-adotada`.** Uma
  peça a mais que a opção previa, e necessária: sem base da árvore, o primeiro
  comando opaco da task conta (fail-closed) e a revisão 0 deixa de querer dizer
  "nada mudou". O classify grava a base (`digesto_arvore.gravar_base`) logo
  depois do `start_task` de toda task com pipeline; a raiz sai de
  `digesto_arvore.raiz`, a mesma função que o PostToolUse usa (o
  `_arvore_de_trabalho` do hook passou a delegar a ela). Custo: um `git
  ls-files` por task L1/L2 nova.

**Falsificação de D1 e D2** (`tests/test_task_nao_adotada.py`, 17 casos, 3
deles rodando o `harness-classify.sh` de verdade):

| Mutante | Resultado |
|---|---|
| D1 desligado | 4 failed: a task sem transição continua para L0, L1 e L2; o classify responde CONTINUING |
| D1 afrouxado (cede sempre) | 7 failed: sem prompt, confirmada (L0/L1/L2), que andou de fase, dicionário sem a chave, classify com task confirmada |
| D2 desligado | 2 failed: review sem mudança e listagem com árvore intacta voltam a bloquear |
| D2 afrouxado (nunca cobra) | 2 failed: Edit dentro da raiz e opaco que muda a árvore deixam de bloquear |
| base do nascimento desligada | 1 failed: o classify não grava a base |

### D3 — skills reinjetadas inteiras após compactação

- **Opções:**
  1. **(recomendada)** enxugar `harness-workflow` (36 KB) e
     `verify-against-spec` (22 KB) ao núcleo operacional, levando o histórico de
     incidentes para `docs/`. Estimativa a medir no conserto: de ~58 KB para
     ~15 KB, ~10 k tokens a menos por compactação. Task própria.
  2. manter.
- **Escolhida a opção 1, como task própria** (escrita de skill com testes que
  leem o `SKILL.md`; não cabe junto dos consertos de portão). Proposta como
  sessão separada em 2026-12-02.

### D4 — hook PostToolUse do `remember` (o custo dominante dos 20 min)

- **Questão:** o hook relê o transcript inteiro fora do cooldown; numa sessão
  de 296 MB isso custa 348 s por chamada de ferramenta.
- **Relevância:** foi ~17 dos 20 min do turno do incidente, e 88 esperas de
  215–437 s na sessão.
- **Impacto:** mudança de configuração da máquina, fora do harness — por isso é
  decisão sua.
- **Opções:**
  1. **(recomendada)** desligar o plugin `remember` nesta máquina até o
     upstream corrigir, e reportar a medição ao mantenedor. Prós: some o custo
     inteiro, em toda sessão. Contras: perde o `.remember/` (now/today/recent)
     enquanto estiver desligado; o vault AI-Brain e o MEMORY.md continuam.
  2. manter o plugin e encerrar sessões antes de o transcript ficar grande (a
     20 MB o custo é 3 s). Prós: nada muda na configuração. Contras: depende de
     disciplina; a sessão WPC tinha 37 compactações e 296 MB.
  3. manter como está.

**Decidido pelo usuário em 2026-12-02: opção 1, depois de conferir se havia
algo a extrair.** `remember@claude-plugins-official` passou a `false` no
`enabledPlugins` de `~/.claude/settings.json` do notebook (vale para sessão
nova; o arquivo não é versionado no master-harness). O desktop continua com ele
ligado até receber a mesma linha.

O que havia para extrair, peça por peça:

| O que o plugin entrega | Medido | Quem já cobre | Extrair? |
|---|---|---|---|
| "Onde parei" injetado no SessionStart (`now.md`, `recent.md`) | projeto WPC, 24/11–02/12: 53 resumos gravados, 222 linhas de erro no log; o `now.md` de 02/12 traz às 14:56 o deck de 17/11 como pendente | skill `session-recall` (busca nos transcripts indexados), handoffs em `docs/`, MEMORY.md, git | não |
| Diário `today-*.md` espelhado para `raw/inbox/` do AI-Brain pelo `vault_sync.py` | 341 dos 368 arquivos do inbox são esses diários, nenhum processado (`/vault-inbox` pendente desde a criação) | páginas `Sessions` do vault (3 531), construídas dos transcripts | não |
| Varredura incremental do transcript com deslocamento guardado | o próprio plugin não grava o deslocamento (nenhum `transcript-scan.*` existe) | o leitor de transcript do Stop do harness (`trabalho_em_voo.jobs_em_voo`) lê o mesmo transcript de 296 MB em 1,6 s (medido 02/12) | não |

Órfãos que o desligamento cria, declarados com destino (tarefa de limpeza do
`harness4claude`, dona: a orquestração):

- `scripts/vault_sync.py`, bloco `.remember` → `raw/inbox/`, e
  `tools/migrar_inbox_rotulado.py`, com os testes deles: param de receber
  entrada; a remoção tira código e testes sem consumidor;
- `skills/compress-memory`: os alvos dela (`recent.md`, `archive.md`,
  `today-*.md`) são arquivos do plugin;
- os 341 diários em `raw/inbox/` do vault: arquivar ou apagar é decisão do
  dono do vault.
