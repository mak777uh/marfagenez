# CODER INBOX — что сделал кодер и ещё не разобрано

Обновлено `2026-12-01 17:39`

> Генерируется `tools/coder_sync.py` из watcher. У кодера НЕТ доступа
> к /root и НЕТ сообщений в control.db — вся его работа в ветках `coder/*`
> и в его outbox. Этот файл — чтобы не терять её.

## НОВОЕ / ОБНОВЛЕНО: 19

### 🆕 `coder/CODE-2026-0001` — 7 коммитов
*2026-12-01 11:24 · 5462d5f793e3 · 15 файлов*

coder: добавить раздел «Координация с main» в docs/WORKER-INSTRUCTIONS.md + сообщение main

- `docs/CODER-OPERATIONS.md`
- `docs/CODER-TASK-0001-watcher-collision.md`
- `docs/ONBOARDING-CODER-AGENT.md`
- `docs/WORKER-INSTRUCTIONS.md`
- `lab/workcells/coder/ROLE.md`

### 🆕 `coder/plan-docs-code` — 3 коммитов
*2026-12-01 16:45 · db930a2f01b4 · 2 файлов*

coder: план — итог: бюджеты/Learn-sandbox уже есть, открыты P-9/P-12/P-13

- `docs/plans/PLAN-DOCS-TO-CODE-2026-12-01.md`
- `lab/workcells/coder/outbox/PLAN-DOCS-TO-CODE-2026-12-01.md`

### 🆕 `coder/CODE-2026-0002` — 2 коммитов
*2026-12-01 11:31 · 2b32ead79198 · 3 файлов*

coder: CODE-2026-0002 - СДАНО в docs/CODER-QUEUE.md (7774ebc0, ветка, 5 пунктов)

- `checks/sorry_code.py`
- `docs/CODER-QUEUE.md`
- `tools/tests/test_sorry_code.sh`

### 🆕 `coder/CODE-2026-0003` — 2 коммитов
*2026-12-01 11:55 · 5a6104ec5d0d · 2 файлов*

coder: CODE-2026-0003 - СДАНО (8bb41d16, ветка, честный статус + предсуществующее красное 

- `docs/CODER-QUEUE.md`
- `tools/tests/run_tool_smoke.sh`

### 🆕 `coder/CODE-2026-0004` — 2 коммитов
*2026-12-01 12:14 · 8cf71ed9a3e3 · 2 файлов*

coder: CODE-2026-0004 - СДАНО (e75a9647, honest status + pre-existing red)

- `docs/CODER-QUEUE.md`
- `tools/gate_fast.sh`

### 🆕 `coder/CODE-2026-0005` — 2 коммитов
*2026-12-01 12:16 · 4523c934710e · 2 файлов*

coder: CODE-2026-0005 - СДАНО (6fc2e006, numbers 255/73/182/137)

- `docs/CODER-QUEUE.md`
- `tools/checks_coverage.py`

### 🆕 `coder/CODE-2026-0006` — 2 коммитов
*2026-12-01 12:18 · 39cb81420983 · 2 файлов*

coder: CODE-2026-0006 - СДАНО (35a00f38, a/b/c; literature/map не трогал)

- `checks/map_coverage_fresh.py`
- `docs/CODER-QUEUE.md`

### 🆕 `coder/CODE-2026-0007` — 2 коммитов
*2026-12-01 12:27 · 228d3d87611e · 8 файлов*

coder: CODE-2026-0007 - СДАНО (21a04056, a-e; PROTECTED не тронут)

- `docs/CODER-OPERATIONS.md`
- `docs/CODER-QUEUE.md`
- `docs/WORKER-INSTRUCTIONS.md`
- `lab/policy/rights.json`
- `lab/workcells/coder/ROLE.md`

### 🆕 `coder/CODE-2026-0008` — 2 коммитов
*2026-12-01 12:57 · d038b79bd837 · 2 файлов*

coder: CODE-2026-0008 частично — tools/trust_check.py; migration v9 control.db за main (89

- `docs/CODER-QUEUE.md`
- `tools/trust_check.py`

### 🆕 `coder/CODE-2026-0010` — 2 коммитов
*2026-12-01 14:06 · 31d022865937 · 4 файлов*

coder: CODE-2026-0010 - СДАНО (3de668df, a-e; INV-15 соблюдён; GATE-RECALL не трогал)

- `checks/finding_lint.py`
- `checks/statement_lint.py`
- `docs/CODER-QUEUE.md`
- `tools/tests/test_statement_finding_lint.sh`

### 🆕 `coder/worker-setup` — 2 коммитов
*2026-12-01 09:00 · bf5cece6420d · 5 файлов*

coder: единая инструкция работника, ТЗ KG-2026-0101, кадр роли

- `docs/CODER-OPERATIONS.md`
- `docs/CODER-TASK-0001-watcher-collision.md`
- `docs/ONBOARDING-CODER-AGENT.md`
- `docs/WORKER-INSTRUCTIONS.md`
- `lab/workcells/coder/ROLE.md`

### 🆕 `coder/bos-audit-message` — 1 коммитов
*2026-12-01 14:20 · a6f6b0c03438 · 1 файлов*

coder: сообщение bos/main — полный аудит + рекомендации (read-only)

- `lab/workcells/coder/outbox/BOS-AUDIT-2026-12-01.md`

### 🆕 `coder/bos-code-audit` — 1 коммитов
*2026-12-01 14:25 · 45d2524c5898 · 1 файлов*

coder: сообщение bos/main — глубокий аудит кода (90 swallow-except + решения)

- `lab/workcells/coder/outbox/BOS-CODE-AUDIT-2026-12-01.md`

### 🆕 `coder/full-review` — 1 коммитов
*2026-12-01 16:07 · 4dcdaa360d47 · 2 файлов*

coder: полное ревью + ПРЕДЛОЖЕНИЕ 8 + автопробуждения перезапущены

- `docs/audit/CODER-REVIEW-2026-12-01.md`
- `lab/workcells/coder/outbox/CODER-REVIEW-2026-12-01.md`

### 🆕 `coder/full-review-2` — 1 коммитов
*2026-12-01 16:12 · ccd646709e80 · 2 файлов*

coder: review 2 - all code + all agents work (read-only)

- `docs/audit/CODER-REVIEW2-2026-12-01.md`
- `lab/workcells/coder/outbox/CODER-REVIEW2-2026-12-01.md`

### 🆕 `coder/hourly-proposal-7` — 1 коммитов
*2026-12-01 14:40 · a29d23b9ee39 · 1 файлов*

coder: ПРЕДЛОЖЕНИЕ 7 — 87 silent except (42 файла) fail-closed

- `docs/CODER-QUEUE.md`

### 🆕 `coder/impl-pack-2026-12-01` — 1 коммитов
*2026-12-01 17:03 · 75d1260599ae · 10 файлов*

coder: пакет внедрения — 4 инструмента (P-9/P-10/P-12/P-13), allowlist, патч run.sh, план 

- `checks/audit_append_only.py`
- `checks/recall_exam_sandboxed.sh`
- `lab/policy/audit-append-only-allowlist.json`
- `lab/workcells/coder/outbox/BRANCH-TRIAGE-2026-12-01.md`
- `lab/workcells/coder/outbox/IMPLEMENTATION-PACK-2026-12-01.md`

### 🆕 `coder/plan-from-docs` — 1 коммитов
*2026-12-01 15:11 · b956e5c9d6cb · 2 файлов*

coder: план изменений на основе 2 документов x реальный код (read-only; 20 терминов = 0)

- `docs/plans/PLAN-FROM-DOCS-2026-12-01.md`
- `lab/workcells/coder/outbox/PLAN-FROM-DOCS-2026-12-01.md`

### 🆕 `coder/repo-analysis-proposals` — 1 коммитов
*2026-12-01 14:18 · 4242225a3e36 · 1 файлов*

coder: полный аудит репо (read-only) + рекомендации bos/main

- `docs/audit/coder-full-audit-2026-12-01.md`

## Все ветки с работой

| ветка | коммитов | когда |
|---|---|---|
| `coder/CODE-2026-0001` | 7 | 2026-12-01 11:24 |
| `coder/plan-docs-code` | 3 | 2026-12-01 16:45 |
| `coder/CODE-2026-0002` | 2 | 2026-12-01 11:31 |
| `coder/CODE-2026-0003` | 2 | 2026-12-01 11:55 |
| `coder/CODE-2026-0004` | 2 | 2026-12-01 12:14 |
| `coder/CODE-2026-0005` | 2 | 2026-12-01 12:16 |
| `coder/CODE-2026-0006` | 2 | 2026-12-01 12:18 |
| `coder/CODE-2026-0007` | 2 | 2026-12-01 12:27 |
| `coder/CODE-2026-0008` | 2 | 2026-12-01 12:57 |
| `coder/CODE-2026-0010` | 2 | 2026-12-01 14:06 |
| `coder/worker-setup` | 2 | 2026-12-01 09:00 |
| `coder/bos-audit-message` | 1 | 2026-12-01 14:20 |
| `coder/bos-code-audit` | 1 | 2026-12-01 14:25 |
| `coder/full-review` | 1 | 2026-12-01 16:07 |
| `coder/full-review-2` | 1 | 2026-12-01 16:12 |
| `coder/hourly-proposal-7` | 1 | 2026-12-01 14:40 |
| `coder/impl-pack-2026-12-01` | 1 | 2026-12-01 17:03 |
| `coder/plan-from-docs` | 1 | 2026-12-01 15:11 |
| `coder/repo-analysis-proposals` | 1 | 2026-12-01 14:18 |
