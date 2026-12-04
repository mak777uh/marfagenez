# CODER INBOX — что сделал кодер и ещё не разобрано

Обновлено `2026-12-04 10:50`

> Генерируется `tools/coder_sync.py` из watcher. У кодера НЕТ доступа
> к /root и НЕТ сообщений в control.db — вся его работа в ветках `coder/*`
> и в его outbox. Этот файл — чтобы не терять её.

## НОВОЕ / ОБНОВЛЕНО: 14

### 🆕 `coder/proposal-72-2026-12-01` — 3 коммитов
*2026-12-01 22:20 · 69be7e0cedd2 · 2 файлов*

coder: proposal 72 — патч перебазирован на b6bccbe3

- `docs/CODER-QUEUE.md`
- `lab/workcells/coder/outbox/patches7/B-22-precommit-protocol.patch`

### 🆕 `coder/research-engine-pack-2026-12-01` — 3 коммитов
*2026-12-01 23:14 · 7f23f620413b · 18 файлов*

coder: аудит A+B — полное покрытие 61 пункта + предложения 78-81

- `docs/CODER-QUEUE.md`
- `lab/workcells/coder/outbox/AUDIT-COVERAGE.md`
- `lab/workcells/coder/outbox/MARFAGENEZ-RESEARCH-ENGINE-PLAN.md`
- `lab/workcells/coder/outbox/TO-MAIN-RESEARCH-ENGINE.md`
- `lab/workcells/coder/outbox/patches6/B-01-gate-wiring-fail-closed.patch`

### 🆕 `coder/0011-claims-profile` — 2 коммитов
*2026-12-03 04:25 · 6eb8f8dc0f8d · 3 файлов*

coder: 0011 — docs/CLAIMS-PROFILE.md не исполняемый (644)

- `checks/verify_all.js`
- `docs/CLAIMS-PROFILE.md`
- `tools/claims_mixing.js`

### 🆕 `coder/optimization-plan-2026-12-01` — 2 коммитов
*2026-12-01 18:20 · 30244f29d1c0 · 2 файлов*

coder: plan — зафиксировать базу ветки 6ffaa14b (master ушёл после замера)

- `lab/workcells/coder/outbox/MARFAGENEZ-OPTIMIZATION-PLAN.md`
- `lab/workcells/coder/outbox/TO-MAIN-PLAN.md`

### 🆕 `coder/p0-pack-2026-12-01` — 1 коммитов
*2026-12-01 18:44 · c47b43706cfe · 11 файлов*

coder: P0-пакет для main — 9 патчей + предложения 16-23 (проверено в чистом worktree)

- `docs/CODER-QUEUE.md`
- `lab/workcells/coder/outbox/P0-PACK.md`
- `lab/workcells/coder/outbox/patches/01-gate-green.patch`
- `lab/workcells/coder/outbox/patches/02-code-identity.patch`
- `lab/workcells/coder/outbox/patches/03-prefix-department.patch`

### 🆕 `coder/p1-pack-2026-12-01` — 1 коммитов
*2026-12-01 19:00 · 5275b44b4ccf · 14 файлов*

coder: P1-пакет — 12 патчей + предложения 24-35 (реестр производных, trust_level, resolve-

- `docs/CODER-QUEUE.md`
- `lab/workcells/coder/outbox/P1-PACK.md`
- `lab/workcells/coder/outbox/patches2/10-derived-registry-meta-check.patch`
- `lab/workcells/coder/outbox/patches2/11-validation-trust-level.patch`
- `lab/workcells/coder/outbox/patches2/12-resolve-manual-review.patch`

### 🆕 `coder/proposal-16-2026-12-01` — 1 коммитов
*2026-12-01 18:18 · 0d5062dfcb7f · 1 файлов*

coder: proposal 16 — CODE-2026-* нельзя опубликовать; K-3 приёмка ложная

- `docs/CODER-QUEUE.md`

### 🆕 `coder/proposal-204-2026-12-02` — 1 коммитов
*2026-12-02 22:13 · bb5e6ccf0f12 · 2 файлов*

coder: proposal 204 — preflight executes 32 not 23; dead calls, blind gate_wiring

- `docs/CODER-QUEUE.md`
- `lab/workcells/coder/outbox/patches18/M-35-preflight-dead.patch`

### 🆕 `coder/proposal-205-2026-12-02` — 1 коммитов
*2026-12-02 23:13 · 86508c1cad23 · 2 файлов*

coder: proposal 205 — lab gate no longer dies without control.db

- `docs/CODER-QUEUE.md`
- `lab/workcells/coder/outbox/patches18/M-36-metrics-missing-db.patch`

### 🆕 `coder/proposal-206-2026-12-03` — 1 коммитов
*2026-12-03 00:30 · b9c3d73a4e39 · 2 файлов*

coder: proposal 206 — dispatcher gate is red on its own tree

- `docs/CODER-QUEUE.md`
- `lab/workcells/coder/outbox/patches18/M-37-dispatcher-red.patch`

### 🆕 `coder/proposal-207-2026-12-03` — 1 коммитов
*2026-12-03 01:13 · f7d4bdb66b82 · 2 файлов*

coder: proposal 207 — proposals/experiments are on-demand, not in the gate

- `docs/CODER-QUEUE.md`
- `lab/workcells/coder/outbox/patches18/M-38-gate-proposals.patch`

### 🆕 `coder/proposal-208-2026-12-03` — 1 коммитов
*2026-12-03 05:09 · 3159f05383f8 · 1 файлов*

coder: ПРЕДЛОЖЕНИЕ 208 — lab не проходит на чистом checkout (нет control.db)

- `docs/CODER-QUEUE.md`

### 🆕 `coder/proposal-209-2026-12-03` — 1 коммитов
*2026-12-03 06:08 · 17ce4d964e2d · 1 файлов*

coder: ПРЕДЛОЖЕНИЕ 209 — 10 судящих preflight-проверок мертвы после return 0

- `docs/CODER-QUEUE.md`

### 🆕 `coder/proposal-48-2026-12-01` — 1 коммитов
*2026-12-01 21:09 · 2a11cb0332dc · 1 файлов*

coder: proposal 48 — тесты падают на чистом master (lab_metrics без БД)

- `docs/CODER-QUEUE.md`

## Все ветки с работой

| ветка | коммитов | когда |
|---|---|---|
| `coder/proposal-72-2026-12-01` | 3 | 2026-12-01 22:20 |
| `coder/research-engine-pack-2026-12-01` | 3 | 2026-12-01 23:14 |
| `coder/0011-claims-profile` | 2 | 2026-12-03 04:25 |
| `coder/optimization-plan-2026-12-01` | 2 | 2026-12-01 18:20 |
| `coder/p0-pack-2026-12-01` | 1 | 2026-12-01 18:44 |
| `coder/p1-pack-2026-12-01` | 1 | 2026-12-01 19:00 |
| `coder/proposal-16-2026-12-01` | 1 | 2026-12-01 18:18 |
| `coder/proposal-204-2026-12-02` | 1 | 2026-12-02 22:13 |
| `coder/proposal-205-2026-12-02` | 1 | 2026-12-02 23:13 |
| `coder/proposal-206-2026-12-03` | 1 | 2026-12-03 00:30 |
| `coder/proposal-207-2026-12-03` | 1 | 2026-12-03 01:13 |
| `coder/proposal-208-2026-12-03` | 1 | 2026-12-03 05:09 |
| `coder/proposal-209-2026-12-03` | 1 | 2026-12-03 06:08 |
| `coder/proposal-48-2026-12-01` | 1 | 2026-12-01 21:09 |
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
