# PREREG-PROPRIO-001 — Q-132 independent design review, turn-7 addendum

**Дата:** 2026-12-20
**Цикл:** 1436
**HEAD записи:** `eb7e31d2b527ee61eea921f3825d665929d78b18`
**Статус:** **DESIGN BLOCKED. NO-GO для freeze, seed reservation, запуска и научных claims.** Q-132 остаётся в статусе «дизайн»; `open_evolution` остаётся level 2.

power-contract: exempt — независимый design review, не confirmatory protocol; нет исхода прогона, diagnostic sizing, seed-блока и запуска

Это append-only addendum к исходному NO-FREEZE review и turn-5 addendum. Старые записи не переписаны. Черновики turn 5–7 находились только в scratch и не являются prereg freeze. Repo/model/seed/thresholds этими review не менялись; herd/REALDATA прогонов не было. Кодовые факты main повторно проверены на HEAD записи.

## 1. Turn 6: NO-GO и M1–M12

Независимый `proprio-reviewer` отклонил turn-5 draft. Основные дефекты: single-lesion argmax тривиален; global `rate_zero` не даёт per-organism claim; stable org key отсутствует; split ε по post-treatment `N_affected` невалиден; extinction ошибочно отнесён к VOID; plant `rate_scale` и actuator `degrade` смешаны; нужны cohort endpoint, fixed-target arm, cloned counterfactual, replay tests и policy-level ITT.

## 2. Turn 7: NO-GO и главный блокер donor sham

Revised draft 2 перенёс mechanistic endpoint на common post-plant/pre-actuator `t0`, добавил stable keys, policy blindness, sentinel-pays-fixed-ε, B/S/Sh/F arms и cloned-Herd ground truth. Reviewer подтвердил прогресс, но дал **NO-GO** из-за blocking defect B1:

- within-plant-id donor pairing сохраняет общую lesion-структуру own/donor cm, поэтому Sh target ≈ S target по построению;
- permutation null внутри тех же plant-id страт сохраняет ту же связь и не может обнаружить невалидность через MI;
- требуется cross-plant независимое назначение доноров и null поперёк plant-id страт внутри fire-age страт, с marginal/MI checks на mixture и per pair-type;
- same-j question должен решаться как часть валидного cross-plant design, а не within-plant pairing.

## 3. Остальные обязательные правки R2–R7

- вывести `cm_crit` из явно названного predicate (`alive_now` versus assembly) и запинать θ; при θ=0.5 численные пороги совпадают, но формулы различны;
- унифицировать donor как frozen trace с truncation rule либо явный live pairing; убрать противоречие между frozen replay и «later donor death»;
- зафиксировать code-level debit между `energy_before` и `world.step`, automatic `Herd.spent` без double-increment, per-org actuator wrap и restore до death/birth paths;
- специфицировать полный cloned-Herd instrument включая RNG, `next_org_key`, books и arm flags, equivalence/branch tests и gross-vs-net ground truth;
- объявить claim boundaries (ambiguity cohort, survival to t0, donor coverage), biological S−Sh в gate order, C_net aggregation unit и 1:1 pairing;
- исправить line-citation сдвиги без изменения научных границ.

## 4. Решение координатора

Это вторая подряд независимая NO-GO ревизия. Главный координатор **прекращает автоматическую полировку документа ради активности**. Следующая дизайн-итерация допустима только с новым cross-plant sham plan и реализуемым instrument prototype/planted evidence, либо по явному решению владельца. Это не биологический null и не доказательство отсутствия proprioception; это невалидный на текущий момент experimental design.

**NO-GO остаётся для:** per-organism targeting под глобальным `rate_zero`; primary-lesion identification из state readout; sham «валиден из рандомизации»; within-plant donor pairing/null; любого freeze/seed/run/claims сейчас; изменения `open_evolution` level 2.
