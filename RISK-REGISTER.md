# Реестр рисков — Windows-native контур

> **Актуальный фокус 2026-12-25:** риски целостности `mzf` (event вне транзакции, opt-in actor/ACL, CAS orphan/race, schema drift, 153/1644 legacy kg, line-based Audit Ledger) вынесены в Wave 0 (`GOAL-QUEUE.md`) и [audit intake](audits/2026-12-25-external-audit-normal-contour-006-intake.md). Исторические H4/AppContainer-риски ниже — optional hardened, не активный Gate.

| Риск | Последствие | Контроль / доказательство |
|---|---|---|
| Ошибочная запись в архив | Потеря исторической целостности | Зафиксированный subtree SHA и gate на каждый commit |
| Сетевой или cloud-synced data root | Неожиданные lock/latency/consistency эффекты | Preflight разрешает только локальный NTFS для authoritative DB/CAS |
| SQLite multiple writers | Busy/lock contention и некорректный порядок state transitions | Один writer queue; readers параллельны; contention tests |
| WAL неверно размещён | Повреждение/невозможность корректной совместной работы | WAL только на той же локальной машине; restore и crash tests |
| Завершение родителя оставляет worker children | Утечка CPU/RAM и незакрытые задачи | Windows Job Objects; тесты kill/restart/process-tree cleanup |
| ACL не соответствует policy | Агент обходит разрешённую границу записи | Отдельная worker identity; negative ACL tests; capability broker |
| Path/case/long-path различия | Не воспроизводимые locators и ошибки восстановления | Windows-specific path canonicalization tests |
| Диск заполняется CAS/artifacts | Потеря возможности восстановить runtime | Quotas, disk-growth metrics, dry-run GC, backup/restore |
| Defender/backup вмешивается в latency | Неверные benchmark выводы | Измерять реальную среду; не отключать защиту глобально |
| Теория устарела при планировании опыта | Пустые или неверно интерпретированные эксперименты | Frontier-freshness probe + theory-void gate + import T1–T7 |
| Harness/tool plugin обходит заявленные permissions | Запись/сеть/секреты за пределами task | Pin plugin/profile; OS boundary; H4 adversarial tests; no authoritative mounts |
| Native session/event log неполон | Невозможно доказать tool provenance или восстановить run | Observability completeness; preserve native session ref; lower trust tier; never fabricate events |
| Cross-harness review contaminated | Ложная независимость evaluator | Typed artifact-only handoff; log shared model/provider/context/data; distinct rubric and sealed tests |
| Harness memory leaks across tasks | Контекстная контаминация/утечка целей | Fresh session by default; resume only same task lineage; explicit memory-import record |
| Code graph stale/incomplete or semantically wrong | Missed dependency, false impact assessment or incorrect negative claim | Bind every result to source snapshot/provider/index generation; coverage check; UNKNOWN on stale/ambiguous/unindexed; exact source + tests/compiler verification |
| Third-party MCP provider has mutation/admin tools | Provider can delete indexes, change metadata or exceed task scope | Raw provider endpoint never exposed; broker allowlist; deny indexing/deletion/ADR mutation/trace ingestion/raw query tools; negative tool/path tests |
| Provider project enumeration is not scoped | Harness can discover unrelated repository names or project metadata in the shared provider cache | Per-assigned-repo cache or broker-injected project; explicitly deny list_projects because it has no project filter; never trust upstream scout as a security boundary; negative tool test |
| Provider binary or update channel compromises Windows boundary | Codebase read/execution or unexpected egress | Verify exact artifact hash/signature/provenance/license; record Defender result; deny egress by default and test documented update check; no broad Defender exclusions |
| Provider index grows or conflicts with authoritative storage | Disk exhaustion, lock contention, source-of-truth confusion | Separate rebuildable index root/quota on local NTFS; never share authoritative SQLite/CAS; measure growth/cleanup/backup independently |
| LSP/graph navigation mistaken for Lean proof evidence | Invalid theorem/assumption treated as validated | Lean compiler/kernel replay with pinned toolchain is authoritative; LSP/graph only provide source navigation; require assumptions and non-vacuity review |
