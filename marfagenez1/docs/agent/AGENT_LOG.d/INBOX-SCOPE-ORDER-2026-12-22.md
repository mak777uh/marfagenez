# Main inbox projection ordering — cycle 1453 (2026-12-22)

- **Наблюдение:** Fast CI на HEAD `a91e1d1910f4` завершил 108 тестов с одним failure. Контекст main возвращает разрешённые inbox departments в детерминированном алфавитном порядке, тогда как тест сравнивал его с порядком исходного списка.
- **Решение:** порядок не является частью семантики прав. Тест main-context теперь проверяет равенство множества разрешённых каналов `{research, experiments, formulas, knowledge, code}`, а не форматирующий порядок массива. Production behavior и rights scope не меняются.
- **Проверяемый контракт:** сортировка остаётся детерминированной для сериализации; access semantics проверяются как набор. Worker principal tests всё ещё проверяют конкретный разрешённый subset, а не расширение полномочий.
- **CI:** предыдущий run `50966790692` на `a91e1d1910f4` — 108 tests, единственный failure по порядку inbox departments. Новый HEAD получит свежие Fast CI и full gate; до результата успех не заявляется.
- **Commit receipt:** `a91e1d1910f4` — operating-frame / queue-conservation correction and journal; этот sidecar закрывает цикл 1452 и служит последним journal anchor перед текущим test-only исправлением.
