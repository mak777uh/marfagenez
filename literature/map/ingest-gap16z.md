# Приём партий в карту

Входных ячеек: 8; принято: **8**; отклонено: **0**; рёбер добавлено: 22.

DOI проверено через OpenAlex: **8 из 8**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| evolution.ecology | 8 |

По видам: claim=1, measurement=3, mechanism=4


Пост-проверка 2026-11-30: все 8 DOI проверены при `ingest_safe` (`DOI проверено 8 из 8`) после запуска с `LITSEARCH_CURL=/usr/bin/curl`; отдельный DOI-repair не потребовался. Все источники `full_text_examined`. Цитаты проверены verbatim по `scratch/PMC*.txt` (`verify_lit193.py`: atoms 8, quotes 40, missing 0, dup_doi 0 после исправления одной цитаты в `gap16z_atoms.py`). Атомы/рёбра GAP16-26 приняты `ingest_safe --agent lit`, `map_contract` зелёный (1663 ячеек, 1741 ребро), kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0. `kg/nodes.jsonl` не менялся (1206 узлов == корпус); в коммит входят `kg/meta.json`, `kg/graph.json`, `kg/embeddings.meta.json`.
