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

/// Как в одном шаге делится общий запас между процессами (`AUDIT-ORG-EVO` §3.2, `T1`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Rationing {
    /// Прежнее поведение, бит-в-бит: все скорости считаются по одному снимку `rates()`,
    /// каждый процесс берёт, сколько просит, недостачу из пула срезает `max(0.0)`.
    /// Отсюда два дефекта, которые ловит `core/tests/shared_pool.rs`: **создание вещества
    /// из конкуренции** и **зависимость исхода от порядка процессов** в описании сети.
    Greedy,
    /// Один пул — одна цена: требование каждого процесса масштабируется общим для ресурса
    /// множителем `λ_m = min(1, x_m / Σ q·d)` (и `λ_E` для энергии), поэтому
    /// `Σ q_{i,m}·v_i ≤ x_m` выполняется по построению, а не по удаче порядка.
    ///
    /// Теорема (доказана в `laws/Medium/SharedPool.lean`, измерена в `core/tests/shared_pool.rs`):
    /// при `v = allocated()` запас каждого вещества и энергия не превышаются, и исход шага
    /// не зависит от порядка процессов в описании.
    Shared,
}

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
    /// Делёж общего пула в одном шаге (`T1`). `Greedy` — прежние прогоны, `Shared` — честные книги.
    pub rationing: Rationing,
    /// `Q-102`: катализ как **усиление**, а не разрешение. У процесса с непустым `needs` скорость
    /// умножается на `(1 + gain)·(leak + (1 − leak)·Π cᶠ_j)`: при выполненных предусловиях она выше
    /// некатализируемой в `(1 + gain)` раз, при невыполненных остаётся доля `leak`.
    /// `0.0` (по умолчанию) сохраняет прежнюю онтологию **точно**: `v_i = vmax_i·…·Π cᶠ_j`.
    pub catalysis_gain: f64,
    /// Утечка `ε` катализа: доля скорости, остающаяся при полностью невыполненных предусловиях.
    pub catalysis_leak: f64,
    /// `Q-102`: катализ как **снижение энергетической цены оборота** (`cost_i`).

    /// Выполненное предусловие делает оборот дешевле: `cost_i·(ε + (1 − ε)·(1 − Π cᶠ_j))`.
    /// При `Π cᶠ = 1` цена равна `ε` от прежней, при `Π cᶠ = 0` — прежней. Это единственная форма
    /// усиления, которая при `Rationing::Shared` не гасится собственным спросом: `v_i = d_i·λ_E`,
    /// и дешевле оборот — больше оборотов из того же притока. `false` по умолчанию.
    pub catalysis_cost: bool,
    /// Считать ли катализ и в **спросе** (`demands`), а не только в скорости (`rates`).
    ///
    /// `false` (по умолчанию) — усиление меняет только работу; спрос остаётся прежним, и
    /// организм получает ту же долю пула за большее число оборотов. `true` — усиление попадает
    /// и в требование, то есть дележ делит пул между «большими» спросами (плечо `D`, оно гибнет
    /// при `J = 2.4`: спрос вырастает втрое до сборки основы).
    pub catalysis_in_demand: bool,
    /// `Q-122`/E2: поконтурный множитель СКОРОСТИ. Читается только в `rates()`,
    /// поэтому не меняет ни `demands()`, ни `cf()` и не срабатывает предикат живости.
    /// Default `[1.0; 8]` сохраняет все прежние прогоны бит-в-бит.
    pub rate_scale: [f64; 8],
    /// `PREREG-DEMAND-KNOCKOUT-001` (E3): поконтурный множитель СПРОСА. Читается только
    /// в `demands()`: `d_i *= demand_scale_i`. `cf()` и `rates()` его не читают; в
    /// `allocated()` масштабированный `d` автоматически уменьшает и `v_i`, и суммы λ,
    /// то есть процесс перестаёт и производить, и размывать дележ. Default `[1.0; 8]`
    /// сохраняет все прежние прогоны бит-в-бит.
    pub demand_scale: [f64; 8],
}

impl Default for Env {
    fn default() -> Self {
        Self {
            food_in: 1.0,
            energy_in: 2.0,
            cost: [0.10, 0.20, 0.20, 0.15, 0.30, 0.30, 0.25, 0.05],
            theta: 0.5,
            pay_base_from_food: false,
            rationing: Rationing::Greedy,
            catalysis_gain: 0.0,
            catalysis_leak: 0.1,
            catalysis_cost: false,
            catalysis_in_demand: false,
            rate_scale: [1.0; 8],
            demand_scale: [1.0; 8],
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
    /// Энергия, которую мир не смог заплатить (`T1`): в `Shared` — обязанность поддержания,
    /// не покрытая притоком. `Greedy` её молча срезает нулём, поэтому в прежних прогонах поле 0.
    pub energy_deficit: f64,
    /// Вещество, которое процессы произвели в основу, но пул не смог за него заплатить (`Q-43`):
    /// раньше эта часть молча отбрасывалась через `gain = paid`.
    pub base_starved: f64,
    /// Сколько массы процессы отдали в основу ограничений за все шаги.
    ///
    /// Это не отчётная величина, а необходимый член книги: при `pay_base_from_food = false`
    /// основа собирается из входов процессов (`ΔM = 0`), а при `true` те же атомы уже ушли из
    /// входов, поэтому `ΔM = −base_made`. Без этого числа «утечка» неотличима от «так устроено».
    pub base_made: f64,
    /// Сколько массы машинерия **получила** в счёт основы (`≤ base_made`).
    ///
    /// Разница `base_made − base_paid` — ровно `base_starved`: недоплата, названная поимённо.
    pub base_paid: f64,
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
            energy_deficit: 0.0,
            base_starved: 0.0,
            base_made: 0.0,
            base_paid: 0.0,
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
    /// `Q-102`: множитель предусловий для процесса `i`.
    ///
    /// При `catalysis_gain = 0.0` это ровно `Π cᶠ_j` — прежний знак, где предусловие только
    /// ограничивает скорость. При `gain > 0` предусловие **усиливает**: выполненное даёт
    /// `(1 + gain)`, невыполненное оставляет утечку `leak`. У процесса без `needs` множитель `1`.
    pub fn needs_factor(&self, i: usize, cf: &[f64; 5]) -> f64 {
        let p = &self.net.processes[i];
        if p.needs.is_empty() {
            return 1.0;
        }
        let mut prod = 1.0_f64;
        for &j in &p.needs {
            prod *= cf[j];
        }
        if self.env.catalysis_gain > 0.0 {
            let leak = self.env.catalysis_leak.clamp(0.0, 1.0);
            (1.0 + self.env.catalysis_gain) * (leak + (1.0 - leak) * prod)
        } else {
            prod
        }
    }

    /// `Q-102`: множитель энергетической цены оборота процесса `i`.
    ///
    /// `1.0`, если катализ-цена выключена или у процесса нет предусловий. Иначе выполненное
    /// предусловие делает оборот дешевле, вплоть до `ε` при `Π cᶠ = 1`.
    pub fn needs_cost_factor(&self, i: usize, cf: &[f64; 5]) -> f64 {
        let p = &self.net.processes[i];
        if !self.env.catalysis_cost || p.needs.is_empty() {
            return 1.0;
        }
        let mut prod = 1.0_f64;
        for &j in &p.needs {
            prod *= cf[j];
        }
        let leak = self.env.catalysis_leak.clamp(0.0, 1.0);
        leak + (1.0 - leak) * (1.0 - prod)
    }

    pub fn rates(&self) -> [f64; 8] {
        let cf = self.cf();
        let ene = (self.energy / 10.0).clamp(0.0, 1.0);
        let mut v = [0.0; 8];
        for i in 0..self.net.processes.len().min(8) {
            if !self.on[i] {
                continue;
            }
            let p = &self.net.processes[i];
            // `Q-102`: знак предусловия задаётся онтологией, а не плечом эксперимента.
            let f = self.needs_factor(i, &cf);
            v[i] = p.vmax * self.env.rate_scale[i] * self.substrate(i).min(1.0) * ene * f;
        }
        v
    }

    /// Один шаг времени. Возвращает `true`, если мир ещё «жив» по критерию `cᶠ_j ≥ θ`.
    pub fn step(&mut self) -> bool {
        match self.env.rationing {
            Rationing::Greedy => self.step_greedy(),
            Rationing::Shared => self.step_shared(),
        }
    }

    /// Прежний шаг (`Rationing::Greedy`): тело цикла 12xx дословно, бит-в-бит.
    fn step_greedy(&mut self) -> bool {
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
            self.base_made += gain;
            if self.env.pay_base_from_food {
                // Q-43: the base is made of material, so growth is charged to the pool and capped by it.
                let paid = gain.min(self.x[FOOD].max(0.0));
                self.x[FOOD] = (self.x[FOOD] - paid).max(0.0);
                self.x[WASTE] += d * self.cm[j];
                self.base_paid += paid;
                gain = paid;
            }
            self.cm[j] = (self.cm[j] + gain - d * self.cm[j] + self.external_base[j]).max(0.0);
            if k.is_finite() {
                self.cm[j] = self.cm[j].min(k);
            }
        }
        self.cm[C_C] = self.x[MOL_BD];
        // энергия
        let cf_spend = self.cf();
        let mut spend = 0.0;
        for i in 0..self.net.processes.len().min(8) {
            spend += self.env.cost[i] * v[i] * self.needs_cost_factor(i, &cf_spend);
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

    /// Требование процесса до дележа: `d_i = vmax_i·min(1, E/10)·Π needs cᶠ`.
    ///
    /// Это то, что процесс хотел бы сделать, если бы был один в мире. Наличный субстрат здесь
    /// **не** учитывается — его учитывает дележ, иначе запас считался бы дважды.
    pub fn demands(&self) -> [f64; 8] {
        let cf = self.cf();
        let ene = (self.energy / 10.0).clamp(0.0, 1.0);
        let mut d = [0.0; 8];
        for i in 0..self.net.processes.len().min(8) {
            if !self.on[i] {
                continue;
            }
            let p = &self.net.processes[i];
            // `Q-102`: усиление попадает в спрос только явным флагом. По умолчанию спрос
            // считается прежним знаком `Π cᶠ_j` — иначе выгода оплачивается из того же пула,
            // который сам же и вырос, и линия погибает (`D`).
            let f = if self.env.catalysis_in_demand {
                self.needs_factor(i, &cf)
            } else {
                let mut plain = 1.0_f64;
                for &j in &p.needs {
                    plain *= cf[j];
                }
                plain
            };
            d[i] = p.vmax * ene * f;
            d[i] *= self.env.demand_scale[i];
        }
        d
    }

    /// Какой обязательный расход энергии несёт основа ограничений (`Σ maint_j·cᵐ_j`).
    pub fn maintenance_obligation(&self) -> f64 {
        let mut sum = 0.0;
        for j in 0..4 {
            sum += self.net.constraints[j].maint * self.cm[j];
        }
        sum
    }

    /// Сколько энергии организм хочет за шаг: цена полного оборота плюс обязательное содержание.
    ///
    /// Это спрос, а не расход: дележ потом даёт множитель, и расход считается уже по факту.
    /// Величина нужна общему пулу энергии, чтобы делить её так же, как вещество.
    pub fn energy_demand(&self) -> f64 {
        let cf = self.cf();
        let mut want = 0.0;
        for i in 0..self.net.processes.len().min(8) {
            if self.on[i] {
                // `Q-102`: цена оборота падает, когда предусловия выполнены.
                want += self.env.cost[i] * self.net.processes[i].vmax * self.needs_cost_factor(i, &cf);
            }
        }
        want + self.maintenance_obligation()
    }

    /// Скорости при дележе общего пула (`Rationing::Shared`): пропорциональное нормирование.
    ///
    /// ```text
    /// λ_m = min(1, x_m / Σ_i q_{i,m}·d_i)        множитель вещества m
    /// λ_E = min(1, max(0, E + E_in − maint) / Σ_i e_i·d_i)
    /// v_i = d_i · min over inputs of i (λ_m, λ_E)
    /// ```
    ///
    /// Утверждение (оно же теорема `SharedPool.feasible`): для каждого `m`
    /// `Σ_i q_{i,m}·v_i ≤ x_m`, и `Σ_i e_i·v_i ≤ max(0, E + E_in − maint)`.
    pub fn allocated(&self) -> [f64; 8] {
        let d = self.demands();
        let n = self.net.processes.len().min(8);
        let mut lam_mol = [1.0_f64; 6];
        for m in 0..6 {
            let mut need = 0.0;
            for i in 0..n {
                for (mm, q) in &self.net.processes[i].inputs {
                    if *mm == m {
                        need += *q as f64 * d[i];
                    }
                }
            }
            if need > 0.0 {
                lam_mol[m] = (self.x[m].max(0.0) / need).clamp(0.0, 1.0);
            }
        }
        let cf_alloc = self.cf();
        let mut need_e = 0.0;
        for i in 0..n {
            need_e += self.env.cost[i] * d[i] * self.needs_cost_factor(i, &cf_alloc);
        }
        let avail_e = (self.energy + self.env.energy_in - self.maintenance_obligation()).max(0.0);
        let lam_e = if need_e > 0.0 {
            (avail_e / need_e).clamp(0.0, 1.0)
        } else {
            1.0
        };
        // Ёмкость основы — четвёртый общий ресурс: сколько ещё можно произвести до `cap_j`.
        // Множитель, а не срез дохода: срез `made·room` брал с процесса полную плату за вещество,
        // а основы отдавал меньше, то есть уничтожал массу в ёмкости (см. `mass_defect`).
        let mut lam_cap = [1.0_f64; 5];
        for j in 0..4 {
            let k = self.cap[j];
            if !k.is_finite() {
                continue;
            }
            let room = (k - self.cm[j]).max(0.0);
            let mut need = 0.0;
            for (p, q) in &self.net.constraints[j].producers {
                if self.on[*p] {
                    need += *q as f64 * d[*p];
                }
            }
            if need > 0.0 {
                lam_cap[j] = (room / need).clamp(0.0, 1.0);
            }
        }
        let mut v = [0.0; 8];
        for i in 0..n {
            let mut lam = lam_e;
            for (m, _) in &self.net.processes[i].inputs {
                if lam_mol[*m] < lam {
                    lam = lam_mol[*m];
                }
            }
            for j in 0..4 {
                let mut makes = false;
                for (p, q) in &self.net.constraints[j].producers {
                    if *p == i && *q != 0 {
                        makes = true;
                    }
                }
                if makes && lam_cap[j] < lam {
                    lam = lam_cap[j];
                }
            }
            // `PREREG-RATE-KNOCKOUT-001` (E2): множитель realised rate. `d[i]` (спрос) и `lam`
            // (доля) не меняются — отделяем потерю производства от потери доли в дележе.
            v[i] = d[i] * lam * self.env.rate_scale[i];
        }
        v
    }

    /// Поимённый дефект массы процесса: `вход − выход − потери − произведённая основа`.
    ///
    /// Ноль означает, что процесс ничего не создаёт и не уничтожает. Ненулевой дефект — место,
    /// где книга мира не может сойтись, и его надо называть числом, а не списывать на округление.
    pub fn mass_defect(&self, i: usize) -> f64 {
        let p = &self.net.processes[i];
        let mut inp = 0.0;
        for (_, q) in &p.inputs {
            inp += *q as f64;
        }
        let mut out = 0.0;
        for (_, q) in &p.outputs {
            out += *q as f64;
        }
        let mut base = 0.0;
        for j in 0..4 {
            for (p_i, q) in &self.net.constraints[j].producers {
                if *p_i == i {
                    base += *q as f64;
                }
            }
        }
        inp - out - p.loss as f64 - base
    }

    /// Вся масса мира: вещества (включая отходы) плюс основа ограничений `T, K, R, BD`.
    ///
    /// `C` не входит: это функция, а не материал (`SPEC-CCN-001` §3), и складывать её с массой
    /// значило бы складывать число с веществом.
    pub fn total_mass(&self) -> f64 {
        let mut t = 0.0;
        for m in 0..6 {
            t += self.x[m];
        }
        for j in 0..4 {
            t += self.cm[j];
        }
        t
    }

    /// Шаг при `Rationing::Shared`: дележ одним множителем, затем исполнение без срезов.
    ///
    /// Отличия от `step_greedy`, названные поимённо:
    /// 1. скорости берутся из `allocated()`, а не из снимка `rates()`;
    /// 2. пул не может уйти в минус, поэтому `max(0.0)` остаётся только страховкой от
    ///    округления, а не местом, где рождается вещество;
    /// 3. недоплата основы (`made − paid`) считается в `base_starved`, а не отбрасывается;
    /// 4. недоплата поддержания (`maint`) считается в `energy_deficit`, а не прощается.
    fn step_shared(&mut self) -> bool {
        let v = self.allocated();
        // 1. вещество: точная оплата из пула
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
        // 2. основа ограничений: производство B·v, износ δ·cᵐ, ёмкость `cap`
        for j in 0..4 {
            let mut made = 0.0;
            for (i, q) in &self.net.constraints[j].producers {
                if self.on[*i] {
                    made += *q as f64 * v[*i];
                }
            }
            let k = self.cap[j];
            let d = self.net.constraints[j].degrade;
            // Ёмкость уже вошла множителем в `allocated()`, поэтому здесь доход полный:
            // срез `made·room` нужен только плечу `Greedy`, где множителя нет.
            let mut gain = made;
            self.base_made += gain;
            if self.env.pay_base_from_food {
                let paid = gain.min(self.x[FOOD].max(0.0));
                self.base_starved += gain - paid;
                self.base_paid += paid;
                self.x[FOOD] = (self.x[FOOD] - paid).max(0.0);
                gain = paid;
            }
            // Износ основы — вещество, ушедшее в отходы. Это не приписка к отчёту: пока износ
            // не записан, `ΔM = приток − Σ дефект·v` не может сойтись, и масса тает молча.
            self.x[WASTE] += d * self.cm[j];
            self.cm[j] = (self.cm[j] + gain - d * self.cm[j] + self.external_base[j]).max(0.0);
            if k.is_finite() {
                self.cm[j] = self.cm[j].min(k);
            }
        }
        self.cm[C_C] = self.x[MOL_BD];
        // 3. энергия: сначала обязанность поддержания, потом цена процессов (уже нормированная)
        let cf_spend = self.cf();
        let mut spend = 0.0;
        for i in 0..self.net.processes.len().min(8) {
            spend += self.env.cost[i] * v[i] * self.needs_cost_factor(i, &cf_spend);
        }
        let obligation = self.maintenance_obligation();
        let avail = (self.energy + self.env.energy_in).max(0.0);
        let paid_maint = obligation.min(avail);
        self.energy_deficit += (obligation - paid_maint).max(0.0);
        let left = (avail - paid_maint).max(0.0);
        let paid_proc = spend.min(left);
        self.energy_deficit += (spend - paid_proc).max(0.0);
        self.energy = (left - paid_proc).max(0.0);
        // 4. окружение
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

    /// Первый шаг, на котором ограничение `j` потеряно (`cᶠ_j < θ`), либо `None`.
    pub fn t_loss(&self, j: usize) -> Option<usize> {
        self.rows.iter().find(|r| r.cf[j] < self.env.theta).map(|r| r.step)
    }

    /// Последний шаг, на котором все `cᶠ ≥ θ`; `None` — теряли с самого начала.
    pub fn alive_until(&self) -> Option<usize> {
        self.rows.iter().filter(|r| r.alive).map(|r| r.step).max()
    }
}
