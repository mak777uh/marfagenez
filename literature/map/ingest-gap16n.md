# Приём партий в карту

Входных ячеек: 7; принято: **7**; отклонено: **0**; рёбер добавлено: 17.

DOI проверено через OpenAlex: **7 из 7**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| evolution.ecology | 7 |

По видам: measurement=5, mechanism=2


Пост-проверка 2026-11-30: все 7 DOI проверены при `ingest_safe` (`DOI проверено 7 из 7`) после запуска с `LITSEARCH_CURL=/usr/bin/curl`; отдельный DOI-repair не потребовался, `locator_status` остался `verified`. Атомы/рёбра GAP16-14 приняты `ingest_safe --agent lit`, `map_contract` зелёный (1541 ячеек, 1427 рёбер), kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0.
