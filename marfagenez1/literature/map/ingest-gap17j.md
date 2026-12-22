# Приём партий в карту

Входных ячеек: 8; принято: **8**; отклонено: **0**; рёбер добавлено: 40.

DOI проверено через OpenAlex: **8 из 8**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| bio.membrane | 8 |

По видам: claim=6, measurement=2

Пост-проверка 2026-11-30: DOI проверены при `ingest_safe` с `LITSEARCH_CURL=/usr/bin/curl` — `DOI проверено 8 из 8`; отдельный DOI-repair не потребовался. Все источники `full_text_examined`. Цитаты проверены verbatim по `scratch/PMC*.txt` (`verify_lit212.py`: atoms 8, edges 40, quotes 40, missing 0, dup 0, bad_edge_refs 0 после замены двух цитат в `gap17j.py`). `ingest_safe --agent lit` принял 8/8 атомов и +40 рёбер; `map_contract` зелёный (1813 ячеек, 2296 рёбер). kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0; `kg/nodes.jsonl` без изменений (1212 узлов), в коммит входят `kg/meta.json`, `kg/graph.json`, `kg/embeddings.meta.json` и отчёт `literature/map/ingest-gap17j.md`.
