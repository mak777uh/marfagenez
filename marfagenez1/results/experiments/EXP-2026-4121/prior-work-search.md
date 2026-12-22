# prior-work-search EXP-2026-4121 (CWLIN)

## Поставлено задачей
- EXP-2026-4121 v1: рациональный сертификат смерти — LP самоподдержания и пара Фаркаша; отличает ли (замкнутость, самоподдержание) то, что SCC (F-022) не различает._axes: scc_counterexample, bow_tie, organ_rs_extracted.

## Сделано experiments-worker-2 (попытки a1/a2, SUB-...-1/-2 needs_work по byte-drift)
- Дизайн docs/designs/EXP-CWLIN-F1.json + prereg + движок cwlin.py + verdicts + networks/organ_extract/selftest; exact rational arithmetic.
- Independent review: 4 круга -> approved 5f908463 по текущим байтам (review_matches_current_design=true, provisional=false).
- needs_work причина обеих сдач: байты артефактов изменились после approved-ревью (FINDING/summary/run переписаны) — нужна пере-сдача v3 с текущими байтами.

## Действие exper-2 (attempt a3)
- Верифицировано: все 19 артефактов v2 существуют, 4 изменённых байта = post-review approved state; review.json verdict=approved на текущем design_sha 463598d4; summary.json provisional=false, open_findings=[m1,m2] MINOR (задокументированы, не блокируют — правятся со следующим изменением байтов по P-141).
- Пере-сдача v3: те же 19 артефактов с пересчитанными sha + scaffolding; parent=SUB-EXP-2026-4121-2.
