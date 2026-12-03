# verify-against-spec — modelo do relatório

> Abra ao escrever `docs/specs/{feature-slug}-verification.md` (Passo 8) ou a mensagem
> de abort do fail-fast. As regras de conteúdo (ordem das seções, raio de suposição
> `FALSA`, `EXCEDE`) estão no `SKILL.md`; aqui fica o layout com tabelas de exemplo.

## Mensagem de abort recomendada

```
FAIL: Spec contém N markers [NEEDS CLARIFICATION] não resolvidos.
Resolva as ambiguidades antes de verificar coverage:
  - linha 42: [NEEDS CLARIFICATION: timeout em ms ou s?]
  - linha 78: [NEEDS CLARIFICATION: quem recebe o erro?]
Ação: reentrar em write-spec ou discuss para alinhar, depois reexecutar verify-against-spec.
```

## Report Format

O arquivo `docs/specs/{feature-slug}-verification.md` deve seguir este layout com tabelas Markdown:

```markdown
# Verification Report — {feature-slug}

**Date**: 2026-04-10
**Status**: PASS | PARTIAL | FAIL
**Spec**: docs/specs/{feature-slug}.md
**Plan**: docs/specs/{feature-slug}-plan.md

## REQs Coverage

| REQ    | Descrição                    | Evidência                       | Status |
|--------|------------------------------|---------------------------------|--------|
| REQ-01 | Validar input do usuário     | src/validator.py:42             | PASS   |
| REQ-02 | Persistir em SQLite          | src/db.py:18                    | PASS   |
| REQ-03 | Log estruturado              | —                               | FAIL   |

## Suposições

| ASSUMPTION | Condição                          | Justifica       | Evidência                    | Estado         |
|------------|-----------------------------------|-----------------|------------------------------|----------------|
| A-001      | payload nunca passa de 1 MB       | REQ-04, AC-02   | src/upload.py:31 (cap 1 MB)  | VALE           |
| A-002      | auth v2 já migrado em produção    | REQ-07          | —                            | NAO_OBSERVADO  |

Estado `FALSA` obriga o bloco abaixo; sem ele o report não é conclusivo.

### Raio de ASSUMPTION-002 (FALSA)

Saída de `python tools/impact.py --files src/auth.py --report`:

| Afetado          | Tipo    | Como chegou                       |
|------------------|---------|-----------------------------------|
| REQ-07           | direto  | campo `justifica:` da suposição   |
| tests/test_auth.py | grafo | importa src/auth.py               |

Decisão de refazer é do usuário — este report não re-executa nada.

## ACs Coverage

| AC    | Given/When/Then (resumo)       | Teste                              | Status |
|-------|--------------------------------|------------------------------------|--------|
| AC-01 | input vazio → erro 400         | tests/test_api.py::test_empty      | PASS   |
| AC-02 | input válido → 201 + body      | tests/test_api.py::test_valid      | PASS   |

## User Stories Coverage

| Story     | Prioridade | Implementada | Notas                   |
|-----------|-----------|--------------|-------------------------|
| Story A   | P1        | SIM          | —                       |
| Story B   | P2        | PARCIAL      | Falta edge case de null |

## Boundaries Coverage

| Rule                              | Tipo    | Verificação          | Status |
|-----------------------------------|---------|----------------------|--------|
| NEVER: commitar secrets           | NEVER   | hookify warn-secrets | PASS   |
| ALWAYS: logar erros via logging   | ALWAYS  | hookify warn-print   | PASS   |

## Success Criteria

| Critério             | Target    | Medido    | Status |
|----------------------|-----------|-----------|--------|
| Latência por request | < 100 ms  | 73 ms     | PASS   |
| Test coverage        | > 80%     | 87%       | PASS   |

## Nível de garantia

| Afirmação da spec | O que sustenta | Status |
|---|---|---|
| Registro de auditoria e rastreabilidade | hash por versão + evidência ausente marcada como indisponível | SUSTENTA |
| — | README diz "reprodução garantida"; nada recria ambiente | EXCEDE |

## Gaps Encontrados

- **REQ-03** (log estruturado): nenhum `logger.info` encontrado em `src/`. Ação: implementar ou mover para próxima iteração.
- **Story B** (edge case null): cobrir em test_b_null_input. Ação: adicionar teste ou documentar como known limitation.

## Próximos Passos

Se Status=PARTIAL ou FAIL, invocar `closure-plan` para registrar gaps e decidir entre iterar, fazer follow-up task, ou aceitar dívida explícita.
```
