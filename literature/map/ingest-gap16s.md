# Приём партий в карту

Входных ячеек: 9; принято: **9**; отклонено: **0**; рёбер добавлено: 21.

DOI проверено через OpenAlex: **9 из 9**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| evolution.ecology | 9 |

По видам: claim=4, measurement=4, mechanism=1


Пост-проверка 2026-11-30: все 9 DOI проверены при `ingest_safe` (`DOI проверено 9 из 9`) после запуска с `LITSEARCH_CURL=/usr/bin/curl`; отдельный DOI-repair не потребовался. Все источники `full_text_examined`. Цитаты проверены verbatim по `scratch/PMC*.txt` (0 missing). Атомы/рёбра GAP16-19 приняты `ingest_safe --agent lit`, `map_contract` зелёный (1582 ячейки, 1523 ребра), kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0. `kg/nodes.jsonl` не менялся (1206 узлов == корпус); в коммит входят `kg/meta.json`, `kg/graph.json`, `kg/embeddings.meta.json`.
