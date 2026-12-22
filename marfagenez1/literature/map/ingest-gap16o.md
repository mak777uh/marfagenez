# Приём партий в карту

Входных ячеек: 6; принято: **6**; отклонено: **0**; рёбер добавлено: 15.

DOI проверено через OpenAlex: **6 из 6**; непроверенные помечены `locator_status: unverified`.

## Принято по областям

| область | ячеек |
|---|---|
| evolution.ecology | 6 |

По видам: claim=1, measurement=4, mechanism=1


Пост-проверка 2026-11-30: все 6 DOI проверены при `ingest_safe` (`DOI проверено 6 из 6`) после запуска с `LITSEARCH_CURL=/usr/bin/curl`; отдельный DOI-repair не потребовался. Пять источников `full_text_examined`, один (`10.1100/tsw.2007.159`, Spea multiplicata) — `abstract`. Цитаты проверены verbatim по `scratch/PMC*.txt` (0 missing). Атомы/рёбра GAP16-15 приняты `ingest_safe --agent lit`, `map_contract` зелёный (1547 ячеек, 1442 рёбер), kg-цепочка `migrate -> build -> build_embeddings` и проверки `kg/regress.py`, `checks/embeddings_fresh.py`, `kg/kg.py check --refs` прошли с rc=0.
