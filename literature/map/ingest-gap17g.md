# Приём партий в карту

Входных ячеек: 8; принято: **8**; отклонено: **0**; рёбер добавлено: 26.

DOI проверено через OpenAlex: **8 из 8**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| bio.membrane | 5 |
| bio.morphogenesis | 1 |
| bio.protocell | 2 |

По видам: claim=4, measurement=3, mechanism=1


Пост-проверка 2026-11-30: DOI проверены при `ingest_safe` с `LITSEARCH_CURL=/usr/bin/curl` — `DOI проверено 8 из 8`; отдельный DOI-repair не потребовался. Все источники `full_text_examined`. Цитаты проверены verbatim по `scratch/PMC*.txt` (`verify_lit203.py`: atoms 8, quotes 40, missing 0, dup 0). `ingest_safe --agent lit` принял 8/8 атомов и +26 рёбер; `map_contract` зелёный (1743 ячеек, 1994 рёбер). kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0; `kg/nodes.jsonl` без изменений (1212 узлов), в коммит входят `kg/meta.json`, `kg/graph.json`, `kg/embeddings.meta.json` и отчёт `literature/map/ingest-gap17g.md`.
