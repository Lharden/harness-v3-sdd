# Spec (Light): skills enxutas — o SKILL.md carrega só o núcleo

**Status**: Aprovada (plano aprovado pelo usuário em 2026-12-02)
**Created**: 2026-12-02
**Updated**: 2026-12-02

---

## Objetivo

Depois do compact, o Claude Code recoloca no contexto, inteira e em toda chamada, cada skill já invocada (D3 do diagnóstico de 02/12, sessão WPC). As duas maiores, `harness-workflow` e `verify-against-spec`, carregam histórico de incidente, justificativa e formato de relatório que só servem na consulta rara. O SKILL.md fica com o núcleo; o resto vai para `references/`, sem que nenhuma regra suma.

## Contexto

- `skills/harness-workflow/SKILL.md`, `skills/verify-against-spec/SKILL.md`: cortados.
- `skills/*/references/{historico,detalhes,opcionais,relatorio}.md`: recebem o que sai.
- `skills/harness-workflow/references/` (5 arquivos v1, órfãos): apagados (decisão 1 do usuário).
- `tests/test_skill_referencias.py`: guarda nova dos ponteiros.
- `docs/specs/skills-enxutas-medicao.md`: medida antes/depois e decisão das outras 15 skills.

---

## Requisitos

- REQ-001: Cada uma das duas skills mantém no SKILL.md quando ativar, os passos, toda frase normativa, todas as receitas de comando e as âncoras listadas em ALWAYS; histórico, justificativa longa, exemplo, formato de relatório e seção de uso raro saem para `references/`.
- REQ-002: Nenhuma frase do SKILL.md antigo some: cada uma aparece no SKILL.md novo ou numa referência da mesma skill, salvo as reescritas declaradas na medição com o antes e o depois.
- REQ-003: Todo ponteiro do SKILL.md para `references/<x>.md` diz quando ler e aponta para arquivo existente; todo arquivo de `references/` é citado pelo próprio SKILL.md. consumidor: o agente que executa a skill, pelo ponteiro.
- REQ-004: O texto vencido ("State management" da HW; "Integração com pipeline" da VAS) vai na íntegra para `references/historico.md`, marcado `substituído por` a regra atual (decisão 2 do usuário).
- REQ-005: A medição registra bytes, caracteres e tokens de produção das 17 SKILL.md antes, e das 2 enxutas depois, com o ganho por skill e a decisão escrita (agora, depois, não) para as outras 15.

## Acceptance Criteria

- AC-001: Given o SKILL.md antigo e o novo, When o script de conferência roda, Then toda frase antiga está no SKILL.md novo ∪ `references/` ou na tabela de reescritas, e ele sai 0.
- AC-002: Given um ponteiro para referência apagada, When `tests/test_skill_referencias.py` roda, Then reprova; e Given um arquivo em `references/` sem citação, When roda, Then reprova.
- AC-003: Given as duas skills enxutas, When rodam os testes que leem o texto delas (`test_pipeline_phases_are_real`, `test_harness`, `test_harness_paths`, `test_checar_triagem`, `test_contract_adapter`, `test_sondas_de_producao`, `test_receita_do_manual`, `test_plugin_root_resolver`, `test_orfaos`), Then todos passam.
- AC-004: Given o ramo commitado, When `mh pronto --repo hc` roda, Then sai verde, com o pré-voo e a prova dinâmica da `B-dcr-regra` intactos.
- AC-005: Given a medição, When comparada antes/depois, Then cada uma das duas skills cai pelo menos 35% em tokens de produção.

---

## Boundaries

- **ALWAYS**: parágrafo `DROP / CONSTRAIN / RETAIN` byte a byte e uma vez só no SKILL.md da HW; `### Mapa fase → mecanismo`; `**L2-feature**`; as linhas `harness_paths.py` com `--session-id`; a seção "verify (com gap-closure)" com os literais de `test_checar_triagem`; a numeração do Protocolo; o frontmatter e `## Quando ativar`/`## Workflow` da VAS; fim de linha LF.
- **ALWAYS**: receita de comando fica no SKILL.md — o `test_receita_do_manual` só varre o SKILL.md, e receita em `references/` perde a checagem em silêncio.
- **NEVER**: o mesmo fato no SKILL.md e numa referência (L-77): a regra fica num lugar, a referência guarda o porquê.
- **ASK**: qualquer regra que pareça vencida além das duas da decisão 2.
- **ENTREGA**: as duas skills enxutas, com a mesma regra no mesmo comportamento, e as outras 15 medidas com decisão — **não cobre**: enxugar as outras 15, nem mudar o mecanismo do Claude Code que recoloca a skill depois do compact.

---

## Suposições

- **ASSUMPTION-001**: o host recoloca depois do compact só o corpo do SKILL.md, e `references/` só entra quando o SKILL.md manda ler · 2026-12-02 · inferência (`scripts/harvest_classify_labels.py:97-100` e a medida desta sessão) · justifica: REQ-001, AC-005
- **ASSUMPTION-002**: os 5 arquivos v1 de `harness-workflow/references/` não têm leitor · 2026-12-02 · usuário (decisão 1) · justifica: REQ-003, AC-002
- **ASSUMPTION-003**: o texto vencido já está substituído por regra mais nova no mesmo SKILL.md · 2026-12-02 · usuário (decisão 2) · justifica: REQ-004

---

## Success Criteria

- [ ] AC-001 a AC-005 verdes, com evidência no relatório de verificação
- [ ] guarda falsificada nas duas metades
