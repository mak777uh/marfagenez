# Gate P1-science — статус (2026-12-24)

**Правило:** математическая работа/наполнение MathGraph начинаются только после закрытия всех пунктов S1–S10. Ниже — фактическое состояние по коду/тестам, не декларация.

| Пункт | Статус | Доказательство |
|---|---|---|
| S1 Workbench core | **в основном готово** | `src/Marfagenez.Workbench`: SQLite WAL, audit ledger, goals, decisions, cabinets, work items/attempts, mailbox, CAS, checkpoints, events; 66 Workbench checks + 53 role checks |
| S2 рабочие места/роли | **готово для v0** | `cabinet create`, role profiles, `bootstrap --cabinet`, права goal/work add/claim; role scenario |
| S3 универсальный адаптер harnesses | **готов для single-agent фазы (DEC-0016)** | `harness_profile` + `adapter add/list/show` + `mzf capabilities`; DSH реально вызывает `mzf` и проходит role scenario; универсальный контракт/профили для Kilo/Devin/OpenCode сохранены. Внешний conformance не блокирует Gate; после single-agent фазы — опционально |
| S4 audit/decision/goal loop | **частично** | Audit Ledger dogfood на off-target аудите 151/151 закрыт; решения/цели есть; реальные релевантные аудиты в ledger ещё не перенесены полностью |
| S5 MathGraph v0 schema frozen | **готово как схема** | `spec/MATHGRAPH-V0.md`, таблицы/команды `math`, importer definitions/claims, `math validate`; production-наполнение запрещено до Gate |
| S6 Publication/Evidence graph v0 | **готово как схема/минимум** | `spec/PUBLICATION-EVIDENCE-GRAPH-V0.md`, `publication_work`, `work_version`, `evidence_passage`, `stance_edge`; `lit work/stance add/list`; provider adapters ещё нет |
| S7 boundaries/permissions | **частично** | goal/project-goal/work add ограничены Main; claim проверяет роль; per-graph ACL ещё не формализованы в коде |
| S8 graph validation/tests | **частично** | `math validate` (dangling/imported formal), import sample tests; полный набор инвариантов/planted false-PASS — позже |
| S9 laboratory workspace contract | **готово для v0** | `resource`, `experiment plan/optimize/start/finish`, `run_manifest`; big-run не стартует без optimization attempt; unavailable resource rejected |
| S10 cold-start/restart/role acceptance | **для single-agent фазы готово** | role scenario reopen/DB persistence, кабинеты/роли; реальные внешние harnesses — после single-agent фазы |

**Итог:** Gate P1-science **не закрыт**. Для single-agent фазы (DEC-0016) S3 и S10 больше не блокируют: DSH + кабинеты/роли работают. Осталось: S4 (полный ledger-перенос релевантных аудитов), S7/S8 (graph ACL/полные инварианты), плюс финальная проверка role/cold-start сценариев после этих изменений. Внешние harnesses — после single-agent фазы. Математика/наполнение MathGraph не начинаются.
