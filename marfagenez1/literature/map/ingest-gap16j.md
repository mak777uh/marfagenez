# Приём партий в карту

Входных ячеек: 7; принято: **7**; отклонено: **0**; рёбер добавлено: 14.

DOI проверено через OpenAlex: **0 из 7**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| evolution.ecology | 7 |

По видам: claim=2, measurement=3, mechanism=2


Пост-проверка 2026-11-30: все 7 DOI разрешены OpenAlex повторным прогоном `map_ingest.resolve` с `LITSEARCH_CURL=/usr/bin/curl` (7/7); `locator_status` новых атомов исправлен на `verified`, `resolved_title`/`resolved_year` заполнены. Причина флака: дефолтный `LITSEARCH_CURL=/mnt/c/Windows/System32/curl.exe` возвращал `Invalid argument` под WSL; Linux curl работает. Атомы/рёбра GAP16-10 приняты `ingest_safe --agent lit`, kg-цепочка и проверки (`kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs`) прошли с rc=0.
