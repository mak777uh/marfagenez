# Gate P1-science — статус (2026-12-24)

**Правило:** математическая работа/наполнение MathGraph начинаются только после закрытия всех пунктов S1–S10. Ниже — фактическое состояние по коду/тестам, не декларация.

| Пункт | Статус | Доказательство |
|---|---|---|
| S1 Workbench core | **в основном готово** | `src/Marfagenez.Workbench`: SQLite WAL, audit ledger, goals, decisions, cabinets, work items/attempts, mailbox, CAS, checkpoints, events; 66 Workbench checks + 53 role checks |
| S2 рабочие места/роли | **готово для v0** | `cabinet create`, role profiles, `bootstrap --cabinet`, права goal/work add/claim; role scenario |
| S3 универсальный адаптер harnesses | **готов для single-agent фазы (DEC-0016)** | `harness_profile` + `adapter add/list/show` + `mzf capabilities`; DSH реально вызывает `mzf` и проходит role scenario; универсальный контракт/профили для Kilo/Devin/OpenCode сохранены. Внешний conformance не блокирует Gate; после single-agent фазы — опционально |
| S4 audit/decision/goal loop | **готово для single-agent фазы** | Audit Ledger dogfood на off-target аудите 151/151 закрыт; synthetic coverage/close тесты в stress; исторические релевантные аудиты остаются в markdown-разборах (осознанно не переливаются построчно) |
| S5 MathGraph v0 schema frozen | **готово как схема** | `spec/MATHGRAPH-V0.md`, таблицы/команды `math`, importer definitions/claims, `math validate`; production-наполнение запрещено до Gate |
| S6 Publication/Evidence graph v0 | **готово как схема/минимум** | `spec/PUBLICATION-EVIDENCE-GRAPH-V0.md`, `publication_work`, `work_version`, `evidence_passage`, `stance_edge`; `lit work/stance add/list`; provider adapters ещё нет |
| S7 boundaries/permissions | **готово для v0** | goal/project-goal/work add ограничены Main; claim проверяет роль; math/lit/resource/experiment mutations проверяют actor-роль (math/lit/lab/main); negative tests в role/stress |
| S8 graph validation/tests | **готово для v0** | `math validate` (dangling, imported formal, accepted-without-provenance, invalid relations/lifecycle, self-edges), `lit validate`, `experiment validate`; stress: bad accepted edge, malformed JSONL rollback, unavailable GPU, big-run without optimization |
| S9 laboratory workspace contract | **готово для v0** | `resource`, `experiment plan/optimize/start/finish`, `run_manifest`; big-run не стартует без optimization attempt; unavailable resource rejected |
| S10 cold-start/restart/role acceptance | **для single-agent фазы готово** | role scenario reopen/DB persistence, кабинеты/роли; реальные внешние harnesses — после single-agent фазы |

**Итог:** Gate P1-science **закрыт для single-agent фазы (DEC-0016)**. Доказательства: 82 Workbench + 57 role scenario + 60 stress checks, `run.ps1 verify` exit 0 (hardened security/ACP tests вынесены в optional profile per DEC-0006). Внешние harnesses, MCP stdio, реальные эксперименты и production-наполнение MathGraph остаются за рамками этой фазы; следующий шаг — отчёт владельцу и совместное решение о математике/дальнейшей доработке.

**Обновление 2026-12-24 (после отчёта):** владелец выбрал строить **нормальный научный контур**, а не остановиться на минимальном single-agent Gate. Актуальная очищенная очередь — `GOAL-QUEUE.md` (C1–C10), новый аудит — `audits/2026-12-24-normal-contour-next-audit-brief.md`. Следующий Gate — **Gate Normal Contour** (C1–C9); математика/наполнение MathGraph после него и решения владельца.

**Errata 2026-12-25 (EXT-AUDIT-NORMAL-CONTOUR-006):** заявление «Gate P1-science закрыт» было преждевременным. Аудит нашёл открытые дефекты целостности (event вне транзакции, ACL opt-in, CAS path traversal/fsync, WorkItem FSM, свободные enum-оси MathObject, 153/1644 узлов kg, line-based Audit Ledger). Статус single-agent Gate — **закрыт условно/архивно**; активный статус Normal Contour — `in_progress_after_audit`. До старта математики обязателен **Wave 0** (см. `GOAL-QUEUE.md` и [intake](2026-12-25-external-audit-normal-contour-006-intake.md)). Gate Normal Contour теперь фазовый; не требовать все C1–C9 до первого научного цикла. После первого WIP-среза: **86 Workbench + 57 role + 61 stress = 204 PASS**; Wave 0 ещё не закрыт (нужны kill/backup, schema migrations, полный actor/system, 1644 accounting и др.).

**Решение владельца 2026-12-25 (DEC-0019):** MathGraph и научный граф проектируем **с нуля, с первых принципов**; старые графы/форматы — только справочный материал. Gate-критерий «100% учёт 1644 legacy-узлов» отменён: accounting ведётся для реально перенесённых источников. Первый практический benchmark — coding-agent continuity/recovery. `MARFAGENEZ_HOME = C:\MarfagenezData`; Lean 4.33.1 уже установлен, версию зафиксировать после проверки mathlib-совместимости.
