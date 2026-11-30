# Приём партий в карту

Входных ячеек: 8; принято: **8**; отклонено: **0**; рёбер добавлено: 18.

DOI проверено через OpenAlex: **7 из 7**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| bio.protocell | 8 |

По видам: claim=3, measurement=4, mechanism=1


Пост-проверка 2026-11-30: все 7 DOI проверены при `ingest_safe` (`DOI проверено 7 из 7`) после запуска с `LITSEARCH_CURL=/usr/bin/curl`; отдельный DOI-repair не потребовался. Все источники `full_text_examined`. Цитаты проверены verbatim по `scratch/PMC*.txt` (0 missing; один quote для `10.1021/acs.accounts.6c00206` заменён на точный substring без private-use dash). Атомы/рёбра GAP17-01 приняты `ingest_safe --agent lit`, `map_contract` зелёный (1599 ячеек, 1562 ребра), kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0. `kg/nodes.jsonl` не менялся (1206 узлов == корпус); в коммит входят `kg/meta.json`, `kg/graph.json`, `kg/embeddings.meta.json`.
