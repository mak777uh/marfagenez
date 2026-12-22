# Verification Frontier integration repair — append-only receipt (2026-12-22)

This sidecar records a CI-detected implementation repair. It is engineering evidence only; it does not establish any scientific result or authorize a selective-gate cutover.

### Цикл 1447 [architecture] — 22.12, repair of frontier wiring and receipt regression imports

- **Вопрос:** Почему hosted fast suite на head `925f1b524a19878f1315b612bc2ab93612095dfd` не прошёл после добавления verification frontier и receipt provenance?
- **Арифметика:** Hosted regression suite запустил 39 тестов и завершился с двумя errors: `test_selective_runner_executes_registered_argv` — `NameError: sys is not defined`; `test_action_contracts` — import error, потому что GitHub blob `lab/agent_environment.py` не содержал `_verification_frontier`, хотя тест и ожидаемый контекст уже ссылались на него. Остальные 37 тестов прошли. Это дефект сборки интеграционного коммита, не результат проверки научной модели.
- **Что сделано:** В `lab/tests/test_verification_plane.py` добавлен явный импорт `sys`. Для `lab/agent_environment.py` пересобран blob из проверенной версии `bc96ac0b4c12eb49c80fb3f1337342991ebbf30b`, содержащей полный helper/frontier wiring, затем удалён plan SHA из компактного context payload, добавлены refresh conditions для registry/routes/obligations. Перед записью blob проверены наличие `def _verification_frontier` и обоих вызовов из worker/coordinator context.
- **Числа:** Ошибочный hosted run: 39 тестов, 2 errors, остальные 37 прошли; fast workflow на предыдущем head был success, но последняя связанная интеграция — failure. Исправленные blobs: `lab/agent_environment.py` — `001a89887c59c7c10ac812e71fa1b2da0fa15ef5`; `lab/tests/test_verification_plane.py` — `9732103cf7114c1848f2dd3db4a883f3c1cbc0c1`.
- **Состояние на конец цикла:** Исправления подготовлены для следующего commit в PR #26 / `ext/VERIFY-001`. Новая hosted fast и полная CI-проверка на исправленном HEAD ещё не завершились; зелёный результат не заявляется.
- **Что не сработало:** Предыдущая сборка blob для `agent_environment.py` была основана на веточной версии до добавления helper и тем самым потеряла frontier implementation. Дополнительно тест receipt provenance пропустил импорт `sys`. Оба дефекта названы и исправлены; никакие проверки или утверждения не ослаблялись.
