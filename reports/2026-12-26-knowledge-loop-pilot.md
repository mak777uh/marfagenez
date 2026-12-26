# Knowledge-loop pilot and schema v22 — 2026-12-26

**Implemented in code (commit `d23f609dc`):** first-class knowledge notes, revisions, typed cross-graph links and automatic task triggers (`Knowledge.cs`, schema v22; CLI `mzf knowledge note|link|task|search`). Event sourcing covers all four new tables (`graph digest`, `event replay --check` with 23 tables, `event rebuild`).

**Pilot data in main DB (commit after this report):**

- 7 meaningful knowledge notes linked to accepted formulas/core:
  - `note-def11-organization` (score 65, L1) — also linked to `def11_organization` definition and `work-L-042` literature work (`uses` created a pending `math_feedback` task);
  - `note-def11-support-invariance` (45, L1);
  - `note-def11-closed-antitone` (55, L1);
  - `note-def11-closed-union` (55, L1);
  - `note-def11-nonmonotone` (75, L1);
  - `note-f018-linear-channels` (68, L2);
  - `note-f013-birth-death-median` (53, L2).
- 11 typed knowledge links, including formula backlinks, notes-to-literature/definition links, note↔run and run→formula links.
- 17 knowledge tasks generated: 2 default tasks per note (`literature_search`, `lab_decision`), `math_feedback` on literature/lab evidence links, and `note_followup` on revisions. 16 remain pending/open; the F-018 lab decision is done with `run:r-d21e70ac`.
- `formulas_without_knowledge_note = 0`; health `status=ok`, 9 artifacts, 0 missing artifacts, 0 orphan CAS.

## First closed mini-loop (formula → note → lab → feedback)

`f018_linear_channel_ratio` → `note-f018-linear-channels` (score 68, derived_from) → short deterministic laboratory check:
- experiment `exp-f018-short`; plan `p-fdf7220f`; run `r-d21e70ac` (status success, exit 0, 105 ms);
- command `cmd.exe /c scripts/f018-linear-channel-check.cmd` in repo root;
- stdout: `F018 a=1 b=2 x=1 epsilon=3 x8=8 ratio=8`;
- stdout artifact SHA-256 `925286ecb4077d35730c012a0c8f35c6d94b19070964449f041c0740932d4469`;
- note `tested_by` run link automatically triggered pending `math_feedback` task; run `tests` formula link retained; note revised to revision 2 with lab result and explicit limit “arithmetic consistency only, not biology”; revision automatically enqueued `note_followup`;
- `lit` search remains pending for F-018/F-013 notes (no new source was fabricated); note-def11 organization already references L-042 abstract literature work and produced a `math_feedback` task.

## Backup and integrity

- Pre-pilot backup: `C:\MarfagenezData\backups\20261226-pre-knowledge-pilot`.
- Durable post-pilot backup: `C:\MarfagenezData\backups\20261226-post-knowledge-pilot`; DB SHA-256 `ea8a826d3095231e9ab35dd835e190606a2936675d9e3e44227a053168ca5464`; manifest copied to `reports/evidence/post-knowledge-pilot-backup-20261226/manifest.json`.
- `event replay --check`: ok, 0 mismatches, 23 graph tables.
- `event rebuild` on disposable target: ok, integrity true, object_link_mismatch false, source_digest=target_digest=`5c2b78b732381e0f3501daebae58cb2dd3b9f19c671c31dc5848d66ebe9374dc`.
- Current graph digest after backup-state event: `2f774b4cee40247e0428202fbe7c2c74bcf19570b08bc8830928fb7d77f94666`.

## Honest limits

- This restores the mechanism and proves one closed formula→note→lab→feedback path. It does **not** claim new scientific discovery yet; one lab check is an arithmetic consistency test, not a biological/empirical validation.
- Literature search tasks for F-018/F-013 remain pending; no new literature records were invented. Significance scores are transparent heuristics, not truth.
- Main still has open follow-up tasks and goals; the next scientific step is to work the highest-priority note tasks (literature search + math feedback) rather than add more formulas.
