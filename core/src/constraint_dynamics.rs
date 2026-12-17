//! # ConstraintClosureNet v1 — Фаза 3: динамика по замороженному prereg
//!
//! Спецификация: `docs/plans/SPEC-CCN-001.md`; prereg: `docs/plans/PREREG-CCN-001.md`.
//! Статический слой — `core/src/constraint_closure.rs` (описание сети, замыкания, поток).
//!
//! Здесь добавлен шаг времени, и только по формулам спеки §3–§4:
//!
//! ```text
//! x(t+1)    = x(t) + S·v(t)·dt + u_in − d(t)                    (вещество)
//! E(t+1)    = E(t) + E_in − Σ e_i·v_i − Σ maint_j·cᵐ_j          (энергия)
//! cᵐ_j(t+1) = cᵐ_j(t) + Σ B[j,i]·v_i − δ_j·cᵐ_j                 (основа ограничения)
//! cᶠ_j      = clamp((cᵐ_j − θ)/(1 − θ), 0, 1),  cᶠ_C = cᶠ_BD·cᶠ_T   (функция ≠ масса)
//! v_i       = vmax_i·min(1, substrate_i)·min(1, E/10)·Π_{needs(i)} cᶠ_j
//! ```
//!
//! Что специально НЕ сделано: никакой подгонки параметров под «жизнь». Числа взяты из prereg §1 дословно,
//! а расхождение с критерием — результат, а не повод подкрутить.

use crate::constraint_closure::Net;

/// Вещества в порядке prereg §1: `FOOD`, `A`, `B`, `P`, `BD`, `WASTE`.
pub const FOOD: usize = 0;
pub const MOL_A: usize = 1;
pub const MOL_B: usize = 2;
pub const MOL_P: usize = 3;
pub const MOL_BD: usize = 4;
pub const WASTE: usize = 5;

/// Ограничения: `T`, `K`, `R`, `BD`, `C`.
pub const C_T: usize = 0;
pub const C_K: usize = 1;
pub const C_R: usize = 2;
pub const C_BD: usize = 3;
pub const C_C: usize = 4;

/// Числа окружения и прогона (prereg §1, §6).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Env {
    pub food_in: f64,
    pub energy_in: f64,
    /// Цена единицы процесса, энергия за оборот (`e_i`).
    pub cost: [f64; 8],
    /// Порог функциональности `θ` (общий для всех ограничений).
    pub theta: f64,
    /// Pay the constraint base out of the material pool (`Q-43`, `PREREG-MASS-BALANCE`).
    ///
    /// `false` (default) keeps the accounting every published run used: the base grows out of
    /// nothing and wear disappears into nothing, so `sum x + sum cm` looks conserved in a steady
    /// state only because creation and destruction happen to be equal. `true` books both flows:
    /// base growth is capped by `x[FOOD]` and charged to it, wear `d*cm` is returned to `x[WASTE]`,
    /// and then `sum x + sum cm` changes per step by exactly `food_in`.
    pub pay_base_from_food: bool,
}

impl Default for Env {
    fn default() -> Self {
        Self {
            food_in: 1.0,
            energy_in: 2.0,
            cost: [0.10, 0.20, 0.20, 0.15, 0.30, 0.30, 0.25, 0.05],
            theta: 0.5,
            pay_base_from_food: false,
        }
    }
}

/// Одна запись временного ряда: то, что требуется §5 prereg для `t_loss` и следов.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Row {
    pub step: usize,
    pub cf: [f64; 5],
    pub rates: [f64; 8],
    pub energy: f64,
    pub alive: bool,
}

/// Мир ConstraintClosureNet: описание (`Net`) плюс состояние.
#[derive(Debug, Clone)]
pub struct World {
    pub net: Net,
    pub env: Env,
    /// Вещества `x` (индекс — константы `FOOD`…`WASTE`).
    pub x: [f64; 6],
    /// Материальная основа ограничений `cᵐ`.
    pub cm: [f64; 5],
    pub energy: f64,
    pub step: usize,
    pub rows: Vec<Row>,
    /// Включённость процессов: копия из `Net`, чтобы плечи могли её менять по шагам.
    pub on: [bool; 8],
    /// Насильно обнулённая функция ограничения (плечо F: функция, а не материал).
    pub forced_zero: [bool; 5],
    /// Внешняя подпитка основы: `(ограничение, единиц за шаг)` — контроли K3/K4.
    pub external_base: [f64; 5],
    /// Внешний подвод вещества `(вещество, единиц за шаг)` — sham и контроли.
    pub external_mol: [f64; 6],
    /// Ёмкость основы ограничения: производство выше неё невозможно (`CCN-004`, `Q-40`).
    ///
    /// `f64::INFINITY` — прежнее поведение: накопление без потолка. Конечная ёмкость делает стационар
    /// `cᵐ* = P·K/(δK + P)` (вывод в `PREREG-CCN-004`), то есть **рабочей точкой**, а не потолком функции:
    /// без неё все `cᶠ` садятся на `clamp` и петля видна только в транзиенте (`FINDING-2134` §3).
    pub cap: [f64; 5],
}

impl World {
    /// Мир из описания и стартовых запасов prereg §1.
    pub fn new(net: Net, env: Env) -> Self {
        let on = {
            let mut on = [false; 8];
            for (i, p) in net.processes.iter().enumerate().take(8) {
                on[i] = p.enabled;
            }
            on
        };
        let mut x = [0.0; 6];
        x[MOL_A] = 0.5;
        x[MOL_B] = 0.5;
        x[MOL_P] = 0.5;
        x[MOL_BD] = 1.0;
        let mut cm = [0.0; 5];
        cm[C_T] = 0.5;
        cm[C_K] = 0.5;
        cm[C_R] = 0.5;
        cm[C_BD] = 1.0;
        Self {
            net,
            env,
            x,
            cm,
            energy: 5.0,
            step: 0,
            rows: Vec::new(),
            on,
            forced_zero: [false; 5],
            external_base: [0.0; 5],
            external_mol: [0.0; 6],
            cap: [f64::INFINITY; 5],
        }
    }

    /// Функциональное состояние: `cᶠ_j = clamp((cᵐ_j − θ)/(1 − θ), 0, 1)`; для `C` — произведение.
    pub fn cf(&self) -> [f64; 5] {
        let th = self.env.theta;
        let mut out = [0.0; 5];
        for j in 0..4 {
            let v = (self.cm[j] - th) / (1.0 - th);
            out[j] = if self.forced_zero[j] { 0.0 } else { v.clamp(0.0, 1.0) };
        }
        out[C_C] = if self.forced_zero[C_C] { 0.0 } else { out[C_BD] * out[C_T] };
        out
    }

    /// Насыщенность по субстрату: сколько оборотов процесс может сделать из наличного вещества.
    fn substrate(&self, i: usize) -> f64 {
        let p = &self.net.processes[i];
        let mut sub = 1.0_f64;
        for (m, q) in &p.inputs {
            if *q > 0 {
                sub = sub.min(self.x[*m] / *q as f64);
            }
        }
        sub.clamp(0.0, 1.0)
    }

    /// Скорости процессов по §4 спеки: линейная форма `f_j(c) = c`.
    pub fn rates(&self) -> [f64; 8] {
        let cf = self.cf();
        let ene = (self.energy / 10.0).clamp(0.0, 1.0);
        let mut v = [0.0; 8];
        for i in 0..self.net.processes.len().min(8) {
            if !self.on[i] {
                continue;
            }
            let p = &self.net.processes[i];
            let mut f = 1.0_f64;
            for &j in &p.needs {
                f *= cf[j];
            }
            v[i] = p.vmax * self.substrate(i).min(1.0) * ene * f;
        }
        v
    }

    /// Один шаг времени. Возвращает `true`, если мир ещё «жив» по критерию `cᶠ_j ≥ θ`.
    pub fn step(&mut self) -> bool {
        let v = self.rates();
        // вещество: S·v, потери уходят в WASTE
        for i in 0..self.net.processes.len().min(8) {
            if v[i] <= 0.0 {
                continue;
            }
            let p = &self.net.processes[i];
            for (m, q) in &p.inputs {
                self.x[*m] = (self.x[*m] - *q as f64 * v[i]).max(0.0);
            }
            for (m, q) in &p.outputs {
                if *q > 0 {
                    self.x[*m] += *q as f64 * v[i];
                }
            }
            if p.loss > 0 {
                self.x[WASTE] += p.loss as f64 * v[i];
            }
        }
        // основа ограничений: производство B[j,i]·v − δ·cᵐ, ограниченное ёмкостью `cap[j]`
        for j in 0..4 {
            let mut made = 0.0;
            for (i, q) in &self.net.constraints[j].producers {
                if self.on[*i] {
                    made += *q as f64 * v[*i];
                }
            }
            let k = self.cap[j];
            let room = if k.is_finite() { (1.0 - self.cm[j] / k).clamp(0.0, 1.0) } else { 1.0 };
            let d = self.net.constraints[j].degrade;
            let mut gain = made * room;
            if self.env.pay_base_from_food {
                // Q-43: the base is made of material, so growth is charged to the pool and capped by it.
                let paid = gain.min(self.x[FOOD].max(0.0));
                self.x[FOOD] = (self.x[FOOD] - paid).max(0.0);
                self.x[WASTE] += d * self.cm[j];
                gain = paid;
            }
            self.cm[j] = (self.cm[j] + gain - d * self.cm[j] + self.external_base[j]).max(0.0);
            if k.is_finite() {
                self.cm[j] = self.cm[j].min(k);
            }
        }
        self.cm[C_C] = self.x[MOL_BD];
        // энергия
        let mut spend = 0.0;
        for i in 0..self.net.processes.len().min(8) {
            spend += self.env.cost[i] * v[i];
        }
        for j in 0..4 {
            spend += self.net.constraints[j].maint * self.cm[j];
        }
        self.energy = self.energy + self.env.energy_in - spend;
        if self.energy < 0.0 {
            self.energy = 0.0;
        }
        // окружение
        self.x[FOOD] += self.env.food_in;
        for m in 0..6 {
            if self.external_mol[m] != 0.0 {
                self.x[m] = (self.x[m] + self.external_mol[m]).max(0.0);
            }
        }
        self.step += 1;
        let cf = self.cf();
        let alive = cf.iter().all(|c| *c >= self.env.theta);
        self.rows.push(Row { step: self.step, cf, rates: v, energy: self.energy, alive });
        alive
    }

    /// Жив ли мир по критерию §3: все `cᶠ ≥ θ` **и** поток не нулевой.
    ///
    /// Второе условие — не украшение. Без него мир с `δ = 0` «живёт» весь горизонт при нулевых
    /// скоростях всех процессов и `E = 0` (FINDING-2133 §5): основа ограничений заморожена, и функция
    /// остаётся единицей без всякой деятельности. Жизнь — это поддержание против распада, а не
    /// неподвижность выше порога.
    pub fn alive_now(&self) -> bool {
        let last = match self.rows.last() {
            Some(r) => r,
            None => return false,
        };
        last.cf.iter().all(|c| *c >= self.env.theta) && last.rates.iter().any(|v| *v > 0.0)
    }

    /// Первый шаг, на котором ограничение `j` потеряно (`cᶠ_j < θ`), либо `None`.
    pub fn t_loss(&self, j: usize) -> Option<usize> {
        self.rows.iter().find(|r| r.cf[j] < self.env.theta).map(|r| r.step)
    }

    /// Последний шаг, на котором все `cᶠ ≥ θ`; `None` — теряли с самого начала.
    pub fn alive_until(&self) -> Option<usize> {
        self.rows.iter().filter(|r| r.alive).map(|r| r.step).max()
    }
}
