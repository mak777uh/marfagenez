# Research-cycle receipt design — cycle 1451 (2026-12-22)

### Цикл 1451 — 2026-12-22 — define verifiable research-cycle receipt

- **Задача:** инфраструктурно закрыть разрыв между обязательным before/during/after циклом и отсутствием машинно-проверяемого подтверждения его выполнения.
- **Аудит:** `lab/research_cycle.py` возвращает `cycle_complete=false` и явно указывает, что submission validator пока не проверяет завершение цикла. `submission/v1` имеет `additionalProperties:false`, поэтому добавлять туда поле без новой версии контракта нельзя.
- **Решение:** подготовлен отдельный дизайн артефакта `research-cycle-receipt/v1`, который включается в существующий bundle и связывается с immutable TaskVersion, authenticated submission, base commit и уже существующими Control Plane messages.
- **Защита доказательности:** три поверхности имеют отдельные статусы; `unavailable` нельзя подменять `checked_no_match`; receipt не повышает epistemic/scientific status и не заменяет review/Decision/Integration.
- **Совместимость:** новый versioned validator profile сначала opt-in для новых TaskVersion; старые submissions остаются валидными без retroactive mutation.
- **Ограничение:** это design-only commit; runtime validator, schema, profile registration и tests не заявляются реализованными. Научные поиски, claims, experiments и результаты не создавались.

## Commit receipts

- `4152cce9e62a22815fb5bcada7e9e785383a7359` — add research-cycle receipt design document
