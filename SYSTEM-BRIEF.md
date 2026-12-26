# SYSTEM-BRIEF — состояние контура

- **Статус:** динамический; см. `mzf health` (JSON; не входит в drift-проекцию)
- **База:** `C:\MarfagenezData\workbench.db` (schema v20)
- **События:** 63, seq=63, chain valid=True
- **Work:** `{}`
- **Сообщения без ack:** 0
- **Audit blocks без disposition:** 0; follow-up missing: 0
- **Object links:** 0; dangling: 0
- **Artifacts:** 0; missing in CAS: 0
- **CAS orphan files:** 0; **last backup at:** 2026-12-26T08:02:54.5905031+00:00
- **Freshness:** `{}`
- **V1 наука:** admitted current=0, candidate/unadmitted=0, stale proofs=0, stale stances=0, revoked rights=0, active conflicts=0, objects needing review=0 (admission is organizational; truth_claimed=false)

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
