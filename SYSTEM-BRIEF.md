# SYSTEM-BRIEF — состояние контура

- **Статус:** динамический; см. `mzf health` (JSON; не входит в drift-проекцию)
- **База:** `C:\MarfagenezData\workbench.db` (schema v22)
- **События:** 1559, seq=1559, chain valid=True
- **Work:** `{"done":4}`
- **Сообщения без ack:** 0
- **Внешние lab handoff-сообщения (cab-lab):** 4
- **Audit blocks без disposition:** 0; follow-up missing: 0
- **Object links:** 0; dangling: 0
- **Artifacts:** 27; missing in CAS: 0
- **CAS orphan files:** 0; **last backup at:** 2026-12-26T20:14:30.7089537+00:00
- **Freshness:** `{}`
- **V1 наука:** admitted current=26, candidate/unadmitted=10, stale proofs=0, stale stances=0, revoked rights=0, active conflicts=0, objects needing review=0 (admission is organizational; truth_claimed=false)

## Открытые цели
- `g-sci-p1-hardening` — P1 scientific hardening backlog (non-blocking) (open, priority 16)
- `g-sci-body-assembly` — Assemble compact body of important laws from accumulated experiments, graph and human science (open, priority 17)
- `g-sci-mathgraph-migrate` — MathGraph V1 migration pilot: 20 archived claims with provenance (open, priority 20)
- `g-sci-stance-rights` — Publication-Evidence Graph rights-verified stance pilot (open, priority 30)
- `g-eval-coding-continuity` — Run scored coding-continuity benchmark as separate evaluation (open, priority 40)

## Work, ожидающий принятия
- нет

## Warnings
- нет

## Ограничения
- backup_state records the last backup command; health derives backup age from it
- freshness_state is a manual check/list contract; automatic proof/provider invalidation is deferred and not implemented
- system brief is derived from the current SQLite DB
