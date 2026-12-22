# Приём партий в карту

Входных ячеек: 6; принято: **6**; отклонено: **0**; рёбер добавлено: 30.

DOI проверено через OpenAlex: **6 из 6**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| bio.membrane | 5 |
| evolution.ecology | 1 |

По видам: claim=5, measurement=1

Пост-проверка 2026-11-30: DOI проверены при `ingest_safe` с `LITSEARCH_CURL=/usr/bin/curl` — `DOI проверено 6 из 6`; отдельный DOI-repair не потребовался. Все источники `full_text_examined`. Цитаты проверены verbatim по `scratch/PMC*.txt` (`verify_lit213.py`: atoms 6, edges 30, quotes 30, missing 0, dup 0, bad_edge_refs 0). `ingest_safe --agent lit` принял 6/6 атомов и +30 рёбер; `map_contract` зелёный (1819 ячеек, 2326 рёбер). kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0; `kg/nodes.jsonl` без изменений (1212 узлов), в коммит входят `kg/meta.json`, `kg/graph.json`, `kg/embeddings.meta.json` и отчёт `literature/map/ingest-gap16am.md`.
