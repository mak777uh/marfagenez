# prior-work search — EXP-2026-4123 (ячейка D3 из REVISION-DQ9)

**Вопрос:** чем мерить `P(возврат | порог пересёкнут)` при внутреннем восстановлении против
внешнего rescue, на 8 парных seed, с контролем `t_cross`.

**Что искал и что нашёл (grep по дереву, 05.12.2026):**

1. `laws/Medium/RepairAbsorbing.lean` — формализация `k`-из-`m`: `stepInternal`, `stepRescue`,
   теоремы `internal_never_returns` и `rescue_breaks_invariance`. Это **модель**, а не прибор:
   файл сам пишет, что вероятностная часть (пространство исходов, распределение) здесь не
   вводится, и что `n`, seed и шаги он не производит.
2. `core/src/bin/exp_b_unit.rs` (`EXP-2026-4107`) — единственный исполняемый прибор с внешним
   rescue: `ArmSpec { ko1, ko2, rescue }`, `external_rescue_stock`, событие `rescue` на
   `T_RESCUE = 15`, расписание `SCHEDULE_FINGERPRINT = "t*=5;t**=10;t***=15;m=3;k=2;r0=R0/2"`,
   `M_MODULES = 3`, `K_MIN = 2`. Принимает `--seeds`, `--seed-base`, `--steps-out`, то есть
   даёт и восемь парных seed, и пошаговую трассу. Руки `B3-ko2` (внутренняя) и `rescue`.
3. `core/src/organism.rs` / `core/src/organ.rs` — `Organism`/`Flow`: внешнего rescue нет;
   `Organism::step` детерминирован, случайность есть только в `sample_life` (организмическая
   смерть), которая к порогу ремонта отношения не имеет.
4. `docs/FINDING-EXP-2026-4122.md` §3 — уже измеренная родственная величина: поглощение при
   `n < k_self` на 21 комбинации и возвратимость функциональной смерти при `r > 0`. Это другая
   пара порогов (`k_func` против `k_self`), не восемь seed и не `t_cross`.
5. `checks/grid_branch_coverage.py:179` — там же живёт число `1283` как `steps` пробы
   `cadence_counterexample` (`core/tests/sustainability.rs:334-403`). Это время жизни точки
   `FINDING-148` O3 от повреждения, а не пересечение порога ремонта.

**Вывод поиска:** механизм «внешний rescue» в дереве **есть** (`exp_b_unit.rs`), и он годится для
D3; зарегистрированное значение контроля `1283` к нему не относится — оно из другого прибора.
Отсюда исполнение D3 на `exp_b_unit` с честным `INCONCLUSIVE` по контролю.
