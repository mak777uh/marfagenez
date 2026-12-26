# SYSTEM-BRIEF — состояние контура

- **Статус:** динамический; см. `mzf health` (JSON; не входит в drift-проекцию)
- **База:** `C:\MarfagenezData\workbench.db` (schema v19)
- **События:** 62, seq=62, chain valid=True
- **Work:** `{}`
- **Сообщения без ack:** 0
- **Audit blocks без disposition:** 0; follow-up missing: 0
- **Object links:** 0; dangling: 0
- **Artifacts:** 0; missing in CAS: 0
- **CAS orphan files:** 0; **last backup at:** 2026-12-26T06:49:12.3131608+00:00
- **Freshness:** `{}`

## Открытые цели
- `g-sci-graph-dod` — Freeze minimal Graph V1 scientific DoD (open, priority 10)
- `g-sci-mathgraph-migrate` — MathGraph V1 migration pilot: 20 archived claims with provenance (open, priority 20)
- `g-sci-stance-rights` — Publication-Evidence Graph rights-verified stance pilot (open, priority 30)
- `g-eval-coding-continuity` — Run scored coding-continuity benchmark per preregistration (open, priority 40)

## Work, ожидающий принятия
- нет

## Warnings
- 2 open goals have unmet dependencies

## Ограничения
- backup_state records the last backup command; health derives backup age from it
- freshness_state is a manual check/list contract; automatic proof/provider invalidation is deferred and not implemented
- system brief is derived from the current SQLite DB
