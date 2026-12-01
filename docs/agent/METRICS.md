# МЕТРИКИ ЛАБЫ — сгенерировано, не редактировать руками

`HEAD`: `fdbe85fc` · сгенерировано: `2026-12-01T11:59:21Z` · схема: `v9`

> Генерируется `python3 tools/lab_metrics.py --write` из `lab/state/control.db`.
> Проверка свежести: `python3 tools/lab_metrics.py --check` (rc=1 если устарело).
> Т-П0-6: числа считаются из базы, а не руками.

## Доска

| статус | задач |
|---|---|
| `integrated` | 184 |
| `cancelled` | 46 |
| `ready` | 5 |
| `claimed` | 1 |
| `rejected` | 1 |
| `submitted` | 1 |
| **всего** | **238** |

## Ready / claimed по департаментам

| департамент | статус | задач |
|---|---|---|
| `code` | `ready` | 2 |
| `formulas` | `claimed` | 1 |
| `knowledge` | `ready` | 3 |

## Простой и занятость

- возраст старейшей задачи `ready`: **822 мин**
- активных lease: **1**
- обязательных сообщений без ack: **0**

## Валидации по уровню доверия (T-P0-4)

| trust_level | записей |
|---|---|
| `manual` | 13 |
| **всего** | **13** |

## Агенты

| agent_id | статус |
|---|---|
| `coder` | active |
| `exper` | active |
| `fast` | active |
| `lit` | active |
| `main` | active |
| `probe` | active |
| `ver` | active |

## Здоровье

- `audit_chain_ok`: **True**
- `integrated` за 24 ч: **8**
- формулы с Lean-декларацией: **3 из 32** (`lab/lean-formula-links.json`)
- `AGENT_STATE.md`: **144 строк** (правило ≤250 — ok)
