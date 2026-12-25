# SYSTEM-BRIEF — состояние контура

- **Статус:** динамический; см. `mzf health` (JSON; не входит в drift-проекцию)
- **База:** `C:\MarfagenezData\workbench.db` (schema v17)
- **События:** 52, seq=52, chain valid=True
- **Work:** `{}`
- **Сообщения без ack:** 0
- **Audit blocks без disposition:** 0; follow-up missing: 0
- **Object links:** 0; dangling: 0
- **Artifacts:** 0; missing in CAS: 0
- **CAS orphan files:** 0; **last backup at:** 2026-12-25T08:24:57.8439113+00:00
- **Freshness:** `{}`

## Открытые цели
- `g-task-continuity` — Task Continuity: Main -> Broker -> native DeepSeek Harness -> artifact -> recovery (open, priority 15)
- `g-g2` — G2: migration fixtures, canonical event envelope, and clean-DB rebuild (open, priority 20)
- `g-g1-mathlib` — G1 follow-up: Mathlib/multi-module verification and artifact replay CI (open, priority 25)
- `g-g3` — G3: provider fixtures, identity cross-check, rights record, and passage verification (open, priority 30)

## Work, ожидающий принятия
- нет

## Warnings
- нет

## Ограничения
- backup_state records the last backup command; health derives backup age from it
- freshness_state is a manual check/list contract; automatic proof/provider invalidation is deferred and not implemented
- system brief is derived from the current SQLite DB
