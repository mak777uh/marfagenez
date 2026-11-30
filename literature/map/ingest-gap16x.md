# Приём партий в карту

Входных ячеек: 8; принято: **8**; отклонено: **0**; рёбер добавлено: 23.

DOI проверено через OpenAlex: **8 из 8**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| bio.information_error | 8 |

По видам: claim=4, measurement=2, mechanism=2


Пост-проверка 2026-11-30: все 8 DOI проверены при `ingest_safe` (`DOI проверено 8 из 8`) после запуска с `LITSEARCH_CURL=/usr/bin/curl`; отдельный DOI-repair не потребовался. Все источники `full_text_examined`. Цитаты проверены verbatim по `scratch/PMC*.txt` (0 missing после исправления одной цитаты в `gap16x_atoms.py`). Атомы/рёбра GAP16-24 приняты `ingest_safe --agent lit`, `map_contract` зелёный (1639 ячеек, 1672 рёбер), kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0. `kg/nodes.jsonl` не менялся (1206 узлов == корпус); в коммит входят `kg/meta.json`, `kg/graph.json`, `kg/embeddings.meta.json`.
