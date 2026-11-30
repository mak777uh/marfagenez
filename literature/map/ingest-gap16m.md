# Приём партий в карту

Входных ячеек: 8; принято: **8**; отклонено: **0**; рёбер добавлено: 18.

DOI проверено через OpenAlex: **8 из 8**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| evolution.ecology | 8 |

По видам: claim=4, mechanism=4


Пост-проверка 2026-11-30: все 8 DOI проверены при `ingest_safe` (`DOI проверено 8 из 8`) после запуска с `LITSEARCH_CURL=/usr/bin/curl`; отдельный DOI-repair не потребовался, `locator_status` остался `verified`. Атомы/рёбра GAP16-13 приняты `ingest_safe --agent lit`, `map_contract` зелёный (1534 ячеек, 1410 рёбер), kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0.
