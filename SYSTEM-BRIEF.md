# SYSTEM-BRIEF — состояние контура

- **Статус:** `warn`
- **База:** `C:\MarfagenezData\workbench.db` (schema v13)
- **События:** 45, seq=45, chain valid=True
- **Work:** `{}`
- **Сообщения без ack:** 0
- **Audit blocks без disposition:** 0; follow-up missing: 0
- **Object links:** 0; dangling: 0
- **Artifacts:** 0; missing in CAS: 0
- **CAS orphan files:** 1; **backup age (h):** unknown
- **Freshness:** `{}`

## Открытые цели

## Work, ожидающий принятия
- нет

## Warnings
- 1 orphan CAS files
- no backup recorded

## Ограничения
- backup age is not tracked yet
- freshness_state is a generic contract; automatic proof/provider invalidation is added with Graph V1
- system brief is derived from the current SQLite DB
