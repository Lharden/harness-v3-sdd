# harness-workflow — histórico

> Por que cada regra da skill existe: incidente, medida e data. A regra em vigor é a
> do `SKILL.md`; este arquivo guarda a origem. Leia quando for questionar, mudar ou
> remover uma regra — e antes de reintroduzir algo que já foi tirado.

## Protocolo, passo 2 — uma chamada por linha

`2>&1` PODE, desde 2026-09-21. Ele nao era composicao e o codigo achava que
era: `_OPERADORES` olhava o `&` sem olhar o `>` colado antes. Foi a maior
classe de dano do harness — 1 062 recusas em 649 comandos distintos, 46,3%
de todas as recusas da maquina, e as quatro isencoes do hook caindo juntas
porque as quatro passam pela mesma varredura. Ver `_duplicacao_de_fd`.

Ate 2026-09-17 a receita
daqui era composta e derrotava a propria isencao que existe para ela: as
tres sessoes que copiaram o bloco travaram no laco em que registrar
evidencia invalidava a evidencia registrada. Medido no mapa
`revisao-que-invalida` §6.4 (receita literal -> nao isenta; forma atomica
-> isenta) e §5.1 (sete chamadas atomicas seguidas, `code_revision` parado
em 24 nas sete, `complete` devolveu `done`).

Passo 1, ler o `plugin-root` com Read: Le-lo por shell nao custa nada; abrir um shell so para
isso custa uma linha de comando a mais para errar.

Passo 2, resolver o balde uma vez por sessão:
Re-resolver por task custaria uma escrita no contador em TODA
task (medido 2026-10-02: 735 tasks, 1 repin em 195 pins).

## Protocolo, passo 2 — `--confidence` e `classification_meta`

Até 2026-09-23 a falta virava `1.0`, e 113 de 141 linhas afirmavam uma certeza que ninguém tinha declarado.

Não editar `classification_meta` à mão: Esse era o protocolo anterior e ele não era cumprido: a auditoria de 2026-07-28 encontrou `agreed = null` em 100% das tasks e `avg_classify_accuracy = null` desde sempre, porque `recompute_aggregates` só conta tasks com `agreed is not None`. Sem este passo a métrica de accuracy é matematicamente incapaz de sair de zero.

Só que não era só desobediência. Entre a mudança para bucket por sessão e
2026-09-09, os três blocos deste arquivo resolviam `harness_paths.py` **sem
`--session-id`** — e o CLI, sem ele, devolve o bucket do PROJETO enquanto os
hooks escrevem no da SESSÃO. Quem seguia o protocolo ao pé da letra apontava
`confirm_classification.py` e `record_signal.py` para um `state.json` órfão,
de `task_id: null`, e recebia exit 2 com uma mensagem que acusava outra
sessão de ter sobrescrito o estado. A obediência falhava igual à omissão, e
por isso a métrica não distinguia as duas.

## Protocolo, passo 7 — `--expect-task` e exit 2

Desde 2026-09-28 o `state_cli` não aponta a projeção para uma task substituída enquanto outra está viva no escopo — avisa em stderr e grava só no banco. Restaurar a projeção à mão tiraria a projeção da viva: o PostToolUse passaria a gravar toque e evidência na task errada.

Por que `--abandoned` exige o id: O abandono vem de troca de assunto, e nesse momento a projeção já é da task nova: sem o id, o script encerraria a task que o usuário acabou de pedir.

## Pipelines — as skills fantasma

Essa afirmação foi **falsa entre 2026-08-28 e 2026-09-02**. As pipelines de `review` e `docs` entraram em `d7fa6d8` por paridade de contrato com o harness4codex, declarando `source-selection`, `documentation` e `code-review` sem que nenhum existisse — e o mapa abaixo pulava justamente esses três. Pior, eram inalcançáveis: `classify_prompt.py` só emitia `{bug, refactor, architecture, feature}`, então nenhum prompt jamais chegava lá. As duas skills foram escritas, `code-review` foi mapeado ao comando built-in, e o classificador ganhou `DOCS_PATTERNS` e `REVIEW_PATTERNS`. Fica registrado porque uma linha que declara ausência de fantasma três linhas abaixo de três fantasmas é o tipo de erro que se repete.

## verify (com gap-closure) — de onde veio o protocolo de rodadas

Até 2026-09-30 o DONE saía de `pass: true`, e o
`pass` contava só crítico/alto confirmado: três rodadas seguidas foram a DONE com
25 defeitos reais entre 49 achados abertos, dois deles caminhos de evidência
verde forjada (`docs/specs/verify-adjudica-tudo-medicao.md`).

## Substituído — "State management" (v2)

> **Substituído por** "Harness4Contract v1" e Protocolo, passo 4, no `SKILL.md`:
> toda transição usa `scripts/state_cli.py`, o `state.json` é projeção do
> `harness.db`, e ele não se edita à mão (DONE, "Não edite o `state.json` à mão
> para encerrar"). Os nomes de fase do exemplo são os da v2, antes de
> `write-a-prd` e `prd-to-plan` saírem. Não siga o texto abaixo; ele fica como
> registro. Movido para cá em 2026-12-02 (decisão do usuário,
> `docs/specs/skills-enxutas-spec-light.md`, REQ-004).

A cada transição de etapa, atualizar `~/.claude/harness/state.json`:

```json
{
  "task_id": "t-YYYYMMDD-HHMMSS",
  "classification": "L2-feature",
  "status": "active",
  "pipeline": ["brainstorming", "write-a-prd", "grill-me", "prd-to-plan", "tdd"],
  "current_step": "grill-me",
  "artifacts_so_far": ["docs/prd/feature-name.md"],
  "started_at": "ISO timestamp"
}
```

Use o Edit tool para atualizar state.json. Custo: ~20 tokens por transição.
