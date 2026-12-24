# Gate P1-science — статус (2026-12-24)

**Правило:** математическая работа/наполнение MathGraph начинаются только после закрытия всех пунктов S1–S10. Ниже — фактическое состояние по коду/тестам, не декларация.

| Пункт | Статус | Доказательство |
|---|---|---|
| S1 Workbench core | **в основном готово** | `src/Marfagenez.Workbench`: SQLite WAL, audit ledger, goals, decisions, cabinets, work items/attempts, mailbox, CAS, checkpoints, events; 65 Workbench checks + 53 role checks |
| S2 рабочие места/роли | **готово для v0** | `cabinet create`, role profiles, `bootstrap --cabinet`, права goal/work add/claim; role scenario |
| S3 универсальный адаптер harnesses | **частично** | `harness_profile` + `adapter add/list/show`; локальные профили DSH/Kilo/Devin/OpenCode зарегистрированы через `scripts/register-local-adapters.ps1`; реальный conformance **ещё не подтверждён**: DSH используется как Main, Kilo CLI 7.8.40 получил 403 от провайдера, Devin/OpenCode не проверены |
| S4 audit/decision/goal loop | **частично** | Audit Ledger dogfood на off-target аудите 151/151 закрыт; решения/цели есть; реальные релевантные аудиты в ledger ещё не перенесены полностью |
| S5 MathGraph v0 schema frozen | **готово как схема** | `spec/MATHGRAPH-V0.md`, таблицы/команды `math`, importer definitions/claims, `math validate`; production-наполнение запрещено до Gate |
| S6 Publication/Evidence graph v0 | **готово как схема/минимум** | `spec/PUBLICATION-EVIDENCE-GRAPH-V0.md`, `publication_work`, `work_version`, `evidence_passage`, `stance_edge`; `lit work/stance add/list`; provider adapters ещё нет |
| S7 boundaries/permissions | **частично** | goal/project-goal/work add ограничены Main; claim проверяет роль; per-graph ACL ещё не формализованы в коде |
| S8 graph validation/tests | **частично** | `math validate` (dangling/imported formal), import sample tests; полный набор инвариантов/planted false-PASS — позже |
| S9 laboratory workspace contract | **готово для v0** | `resource`, `experiment plan/optimize/start/finish`, `run_manifest`; big-run не стартует без optimization attempt; unavailable resource rejected |
| S10 cold-start/restart/harness acceptance | **частично** | role scenario reopen/DB persistence; реальные harness bootstrap/recovery — после S3 |

**Итог:** Gate P1-science **не закрыт**. Основные незакрытые пункты: S3 (реальный harness conformance), S4 (полный ledger-перенос релевантных аудитов), S7/S8 (graph ACL/полные инварианты), S10 (реальный harness cold-start/recovery). Математика/наполнение MathGraph не начинаются.
