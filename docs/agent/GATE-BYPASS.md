# GATE-BYPASS — объявленные обходы гейта

Обход допустим только как запись: флаг, дата, причина, SHA дерева.
Незаявленный флаг краснит `checks/bypass_flags.py`.

| флаг | дата | причина | base_commit |
|---|---|---|---|
| `MARFAGENEZ_SKIP_PREFLIGHT` | 2026-12-01 | dispatcher fixture: `run.sh preflight` не должен требовать живой БД | `2215b0ba` |
| `KG_GATE_SELFTEST` | 2026-12-01 | fixture-режим KG-selftest на синтетическом графе | `2215b0ba` |
