# Приём партий в карту

Входных ячеек: 8; принято: **7**; отклонено: **1**; рёбер добавлено: 21.

DOI проверено через OpenAlex: **8 из 8**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| evolution.ecology | 7 |

По видам: claim=4, mechanism=3

## Отклонено

| id | причина |
|---|---|
| GAP17-04-0008 | вид `experiment` |

Пост-проверка 2026-11-30: DOI проверены при `ingest_safe` с `LITSEARCH_CURL=/usr/bin/curl` — первый прогон `DOI проверено 8 из 8`, fix-прогон `DOI проверено 1 из 1`; отдельный DOI-repair не потребовался. Все источники `full_text_examined`. Цитаты проверены verbatim по `scratch/PMC*.txt` (`verify_lit197.py`: atoms 8, quotes 40, missing 0, dup 0 после замены дубля DOI `10.1038/s41467-026-77921-2` на `10.3390/life15111745`). Первый `ingest_safe --agent lit` принял 7/8 атомов и +21 ребро, отклонив `GAP17-04-0008` из-за kind `experiment`; fix изменил kind на `mechanism` и принял 1/1 атом +3 ребра. Итого 8 атомов / +24 ребра, `map_contract` зелёный (1695 ячеек, 1838 ребра). kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0. `kg/nodes.jsonl` не менялся (1206 узлов == корпус); в коммит входят `kg/meta.json`, `kg/graph.json`, `kg/embeddings.meta.json` и оба отчёта `ingest-gap17d.md` / `ingest-gap17d-fix.md`.
