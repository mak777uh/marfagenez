# Приём партий в карту

Входных ячеек: 8; принято: **8**; отклонено: **0**; рёбер добавлено: 26.

DOI проверено через OpenAlex: **8 из 8**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| evolution.ecology | 8 |

По видам: claim=1, measurement=6, mechanism=1


Пост-проверка 2026-11-30: DOI проверены при `ingest_safe` с `LITSEARCH_CURL=/usr/bin/curl` — `DOI проверено 8 из 8`; отдельный DOI-repair не потребовался. Все источники `full_text_examined`. Цитаты проверены verbatim по `scratch/PMC*.txt` (`verify_lit199.py`: atoms 8, quotes 40, missing 0, dup 0 после исправления регистра DOI `10.7554/eLife.107306` в verify-маппинге). `ingest_safe --agent lit` принял 8/8 атомов и +26 рёбер; `map_contract` зелёный (1711 ячеек, 1890 рёбер). kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0. `kg/nodes.jsonl` не менялся (1206 узлов == корпус); в коммит входят `kg/meta.json`, `kg/graph.json`, `kg/embeddings.meta.json` и отчёт `literature/map/ingest-gap16ae.md`.
