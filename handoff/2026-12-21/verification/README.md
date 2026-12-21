# Проверочные материалы предыдущего аудита

Здесь сохранены точные копии источников и фактические логи воспроизведения, сделанные до локального WSL-снимка.

## Воспроизведено на committed копиях

- `resource_margin.py --selftest`: 7 случаев, 0 ошибок.
- `resource_margin.py --check`: 5308416 точных случаев, 0 расхождений, код возврата 0.
- `closure_separation.py --selftest`: 0 ошибок.
- `closure_separation.py --check`: 22002 сети, 176016 `carrier_cases`, `dual_mm=176016`, `solver_mismatches=0`, `derived_implication_violations=0`, код возврата 0.

Это reproduction скриптов на committed копиях. Оно не является независимым доказательством предпосылок, новой Lean/Rust-компиляцией, проверкой dirty WSL-состояния или зелёным полным gate.

## Состав

- `checks/` - копии Python-источников, включая два запускавшихся скрипта и вспомогательные модули.
- `q193/` - копии четырёх Lean-источников для семантического разбора Q-193.
- `resource-selftest.log`, `resource-check.log`, `closure-selftest.log`, `closure-check.log` - сохранённые выводы.
- `copy-verification.json` и `source-receipt.json` - сведения о точности копий и источниках.

Для нового кода автоматизации нужны отдельные planted tests и fail-closed проверки. В этом пакете scanner ещё не реализован.
