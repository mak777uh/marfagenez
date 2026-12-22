# Реестр рисков — Windows-native контур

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