# SYSTEM-BRIEF — состояние контура

- **Статус:** динамический; см. `mzf health` (JSON; не входит в drift-проекцию)
- **База:** `C:\MarfagenezData\workbench.db` (schema v14)
- **События:** 45, seq=45, chain valid=True
- **Work:** `{}`
- **Сообщения без ack:** 0
- **Audit blocks без disposition:** 0; follow-up missing: 0
- **Object links:** 0; dangling: 0
- **Artifacts:** 0; missing in CAS: 0
- **CAS orphan files:** 1; **last backup at:** none
- **Freshness:** `{}`

## Открытые цели

## Work, ожидающий принятия
- нет

## Warnings
- 1 orphan CAS files
- no backup recorded

## Ограничения
- backup_state records the last backup command; health derives backup age from it
- freshness_state is a manual check/list contract; automatic proof/provider invalidation is deferred and not implemented
- system brief is derived from the current SQLite DB
