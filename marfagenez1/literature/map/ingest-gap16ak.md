# Приём партий в карту

Входных ячеек: 8; принято: **8**; отклонено: **0**; рёбер добавлено: 40.

DOI проверено через OpenAlex: **8 из 8**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| bio.information_error | 8 |

По видам: claim=6, measurement=2


Пост-проверка 2026-11-30: DOI проверены при `ingest_safe` с `LITSEARCH_CURL=/usr/bin/curl` — `DOI проверено 8 из 8`; отдельный DOI-repair не потребовался. Все источники `full_text_examined`. Цитаты проверены verbatim по `scratch/PMC*.txt` (`verify_lit210.py`: atoms 8, edges 40, quotes 40, missing 0, dup 0, bad_edge_refs 0; один quote для `GAP16-37-0003` исправлен на verbatim `HSF1 activation by mitochondrial stress in mammalian cells is mediated by ...`). `ingest_safe --agent lit` принял 8/8 атомов и +40 рёбер; `map_contract` зелёный (1797 ячеек, 2216 рёбер). kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0; `kg/nodes.jsonl` без изменений по числу узлов (1212), в коммит входят `kg/meta.json`, `kg/graph.json`, `kg/embeddings.meta.json` и отчёт `literature/map/ingest-gap16ak.md`.
