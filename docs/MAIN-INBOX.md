# MAIN-INBOX — все сообщения от всех ролей

Обновлено `2026-12-02 00:25` · `python3 tools/main_inbox.py --write` (watcher, каждые 60 с)

> **Один файл вместо трёх.** Источники: `control.db` (exper/lit/devin),
> ветки `coder/*`, `docs/CODER-QUEUE.md`. Пропустить нельзя:
> гейт секции `inbox` краснеет, пока есть непрочитанное.

## ✅ Нового нет

Все сообщения прочитаны. Всё равно проверяй историю ниже:
пропущенное вчера не становится неважным.

## История: сообщения из control.db

| от | когда | id | суть |
|---|---|---|---|

## История: ветки кодера

| ветка | дата | коммит |
|---|---|---|
| `coder/research-engine-pack-2026-12-01` | 2026-12-01 23:14 | coder: аудит A+B — полное покрытие 61 пункта + предложения 78-81 |
| `coder/proposal-72-2026-12-01` | 2026-12-01 22:20 | coder: proposal 72 — патч перебазирован на b6bccbe3 |
| `coder/proposal-48-2026-12-01` | 2026-12-01 21:09 | coder: proposal 48 — тесты падают на чистом master (lab_metrics без БД) |
| `coder/p1-pack-2026-12-01` | 2026-12-01 19:00 | coder: P1-пакет — 12 патчей + предложения 24-35 (реестр производных, trust_level, resolve-review, ROLE graph, артефакты) |
| `coder/p0-pack-2026-12-01` | 2026-12-01 18:44 | coder: P0-пакет для main — 9 патчей + предложения 16-23 (проверено в чистом worktree) |
| `coder/optimization-plan-2026-12-01` | 2026-12-01 18:20 | coder: plan — зафиксировать базу ветки 6ffaa14b (master ушёл после замера) |
| `coder/proposal-16-2026-12-01` | 2026-12-01 18:18 | coder: proposal 16 — CODE-2026-* нельзя опубликовать; K-3 приёмка ложная |
| `coder/impl-pack-2026-12-01` | 2026-12-01 17:03 | coder: пакет внедрения — 4 инструмента (P-9/P-10/P-12/P-13), allowlist, патч run.sh, план 43+30 пунктов, triage 31 ветки |
| `coder/plan-docs-code` | 2026-12-01 16:45 | coder: план — итог: бюджеты/Learn-sandbox уже есть, открыты P-9/P-12/P-13 |
| `coder/full-review-2` | 2026-12-01 16:12 | coder: review 2 - all code + all agents work (read-only) |
| `coder/full-review` | 2026-12-01 16:07 | coder: полное ревью + ПРЕДЛОЖЕНИЕ 8 + автопробуждения перезапущены |
| `coder/plan-from-docs` | 2026-12-01 15:11 | coder: план изменений на основе 2 документов x реальный код (read-only; 20 терминов = 0) |
| `coder/hourly-proposal-7` | 2026-12-01 14:40 | coder: ПРЕДЛОЖЕНИЕ 7 — 87 silent except (42 файла) fail-closed |
| `coder/bos-code-audit` | 2026-12-01 14:25 | coder: сообщение bos/main — глубокий аудит кода (90 swallow-except + решения) |
| `coder/bos-audit-message` | 2026-12-01 14:20 | coder: сообщение bos/main — полный аудит + рекомендации (read-only) |
| `coder/repo-analysis-proposals` | 2026-12-01 14:18 | coder: полный аудит репо (read-only) + рекомендации bos/main |
| `coder/CODE-2026-0010` | 2026-12-01 14:06 | coder: CODE-2026-0010 - СДАНО (3de668df, a-e; INV-15 соблюдён; GATE-RECALL не трогал) |
| `coder/CODE-2026-0008` | 2026-12-01 12:57 | coder: CODE-2026-0008 частично — tools/trust_check.py; migration v9 control.db за main (895fd60c) |
| `coder/CODE-2026-0007` | 2026-12-01 12:27 | coder: CODE-2026-0007 - СДАНО (21a04056, a-e; PROTECTED не тронут) |
| `coder/CODE-2026-0006` | 2026-12-01 12:18 | coder: CODE-2026-0006 - СДАНО (35a00f38, a/b/c; literature/map не трогал) |

## Предложения кодера (CODER-QUEUE.md)

| # | проблема |
|---|---|
| 1 | что конкретно не так (одна строка) |
