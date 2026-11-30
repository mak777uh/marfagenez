# Приём партий в карту

Входных ячеек: 8; принято: **8**; отклонено: **0**; рёбер добавлено: 20.

DOI проверено через OpenAlex: **8 из 8**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| evolution.ecology | 8 |

По видам: claim=2, measurement=2, mechanism=4


Пост-проверка 2026-11-30: все 8 DOI проверены при `ingest_safe` (`DOI проверено 8 из 8`) после запуска с `LITSEARCH_CURL=/usr/bin/curl`; отдельный DOI-repair не потребовался. Все источники `full_text_examined`. Цитаты проверены verbatim по `scratch/PMC*.txt` (0 missing). Атомы/рёбра GAP16-16 приняты `ingest_safe --agent lit`, `map_contract` зелёный (1555 ячеек, 1462 рёбер), kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0. В коммит также входит перегенерированный `kg/nodes.jsonl` (5 строк формул F-031/F-032), потому что параллельный kg-коммит `c41344f3` оставил nodes.jsonl отстающим от корпуса; `kg/regress.py` требует nodes.jsonl == корпус.
