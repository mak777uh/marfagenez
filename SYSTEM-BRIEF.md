# SYSTEM-BRIEF — состояние контура

- **Статус:** динамический; см. `mzf health` (JSON; не входит в drift-проекцию)
- **База:** `C:\MarfagenezData\workbench.db` (schema v20)
- **События:** 74, seq=74, chain valid=True
- **Work:** `{}`
- **Сообщения без ack:** 0
- **Audit blocks без disposition:** 0; follow-up missing: 0
- **Object links:** 0; dangling: 0
- **Artifacts:** 0; missing in CAS: 0
- **CAS orphan files:** 0; **last backup at:** 2026-12-26T09:58:13.6124615+00:00
- **Freshness:** `{}`
- **V1 наука:** admitted current=0, candidate/unadmitted=0, stale proofs=0, stale stances=0, revoked rights=0, active conflicts=0, objects needing review=0 (admission is organizational; truth_claimed=false)

## Открытые цели
- `g-sci-p0-canary-blockers` — Close P0 canary blockers (open, priority 10)
- `g-sci-canary-cycle-1` — Run official Cycle-1 staging canary evidence pack (open, priority 12)
- `g-sci-independent-review` — Obtain independent semantic review of Cycle-1 formalization and evidence chain (open, priority 13)
- `g-sci-main-launch` — Owner-approved production Cycle-1 canary and DoD sign-off in main DB (open, priority 14)
- `g-sci-graph-dod` — Freeze minimal Graph V1 scientific DoD (open, priority 15)
- `g-sci-p1-hardening` — Close remaining pre-canary P1 scientific hardening (open, priority 16)
- `g-sci-mathgraph-migrate` — MathGraph V1 migration pilot: 20 archived claims with provenance (open, priority 20)
- `g-sci-stance-rights` — Publication-Evidence Graph rights-verified stance pilot (open, priority 30)
- `g-eval-coding-continuity` — Run scored coding-continuity benchmark per preregistration (open, priority 40)

## Work, ожидающий принятия
- нет

## Warnings
- 6 open goals have unmet dependencies

## Ограничения
- backup_state records the last backup command; health derives backup age from it
- freshness_state is a manual check/list contract; automatic proof/provider invalidation is deferred and not implemented
- system brief is derived from the current SQLite DB
