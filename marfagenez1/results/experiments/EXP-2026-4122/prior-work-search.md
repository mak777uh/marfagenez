# prior-work-search EXP-2026-4122 (CWREP)

## Поставлено задачей
- EXP-2026-4122 v1: полиномы ремонта E[T]*delta против r=rho/delta и два порога k_func/k_self; цепь k-из-m, независимое vs конкурирующее восстановление.

## Сделано experiments-worker-2 (attempts a1/a2, SUB-...-1/-2 needs_work по byte-drift)
- Дизайн EXP-CWREP-F1 + prereg + cwrep.py (точное решение цепи дробями + MC проверка сэмплера) + verdicts; сетка m{3,4,5} x k{2,3} x r{0,.5,1,2,5} x rho_mode.
- Independent review: 4 круга -> approved 83d82833 по текущим байтам (review_matches_current_design=true, provisional=false). O4 честно частично опровергнут (4/24 плеча с k=m=3 — тождество, не ослаблено задним числом).
- needs_work: byte-drift после approved-ревью — нужна пере-сдача v3 с текущими байтами.

## Действие exper-2 (attempt a3)
- Верифицировано: 11 артефактов v2 существуют, изменённые байты = post-review approved state; open_findings=[m1,m2] MINOR.
- Пере-сдача v3: те же артефакты с пересчитанными sha + scaffolding; parent=SUB-EXP-2026-4122-2.
