# D-Q9 — граф процессов из кода (инженерный артефакт)

**Дата:** 2026-12-06. **Источник:** `core/src/compartment.rs` (head 1c39c313).
**Назначение:** зафиксировать рёбра графа процессов ДО стохастического пилота,
чтобы knockout-плечи D-Q9 били по доказанным звеньям, а не по догадкам.

## Узлы (переменные состояния)

| узел | код | смысл |
|---|---|---|
| C | `self.c` | ремонтная capacity |
| q | `self.q` | целостность границы |
| E | `self.energy` | бюджет |
| D | `r.gamma * damage_load` | нагрузка повреждения (параметр) |

## Рёбра (из `Compartment::step`)

| ребро | код | семантика |
|---|---|---|
| D → C | `capacity_step_raw`: `c += (c0−c)/τ − γ·D·c` | нагрузка подавляет capacity |
| C → done | `cap = repair_scale * c` | capacity ограничивает ремонт сверху |
| E → done | `affordable = energy / repair_cost` | энергия ограничивает ремонт |
| (1−q) → done | `missing = (1−decayed_q).max(0)` | что чинить |
| done → q | `boundary_step_raw(q, q_decay, done)` | завершённый ремонт восстанавливает границу |
| income − maintenance → E | `energy += income − maintenance` | бюджет шага |
| C, q, E → death | Collapse / Starved / FellApart | порядок механизмов смерти |

## Счётчики связывания (для knockout-диагностики)

- `cap_bound` — сколько шагов лимитировала capacity (`cap < missing && cap <= affordable`)
- `energy_bound` — сколько шагов лимитировала энергия (`affordable < missing && affordable < cap`)
- `done = min(missing, cap, affordable).max(0)` — закрытое пересечение трёх ограничений

## Прогноз для knockout-фазы (регистрируется до кода эксперимента)

- **KO(C-канал)** (`γ → ∞`): смерть `Collapse`, `cap_bound` растёт —
  отличает «capacity убита» от «энергия кончилась».
- **KO(E-канал)** (`income → 0`, E стартовый фиксирован): смерть `Starved`,
  `energy_bound > cap_bound` — отличает голод от коллапса.
- **KO(ремонт)** (`repair_scale → 0` при живой C): смерть `FellApart` —
  граница разваливается при формально полной capacity.

Каждый прогноз проверяется одним прогоном N=1 на детерминированной фазе;
расхождение порядка смерти = красный флаг построенного графа.
