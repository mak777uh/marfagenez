//! Растущее пространство признаков: сколько подсистем удерживает один бюджет починки.
//!
//! Вопрос `Q-45`. В мире линии (`lineage`) признак один — доля притока, отданная в починку.
//! Здесь признак становится **вектором**: у особи есть доля на каждый канал износа, а мир задаёт,
//! сколько каналов существует и какой у каждого износ. Организм платит за сумму долей
//! (энергия `intake·(1 − Σg)`), а урон растёт в каждом канале отдельно, поэтому смерть наступает,
//! когда **любой** канал добрался до `d ≥ 1`.
//!
//! Отсюда выведенная граница: канал `i` держится, только если `g_i ≥ w_i/(ρ·I)`, а сумма долей
//! ограничена единицей, поэтому мир удерживает столько каналов, сколько позволяет **суммарный износ**:
//!
//! ```text
//! Σ w_i ≤ ρ·I        — условие удержания любого числа каналов
//! k_crit = ρ·I / w   — сколько каналов удерживает бюджет при равномерном износе w
//! ```
//!
//! Это второй потолок сложности в дереве: `HeredityCeiling` ограничивает длину описания
//! (`μ·L ≤ r`), а здесь ограничено **число подсистем** (`Σw ≤ ρI`). Ни один из них не является
//! потолком «формы» — оба говорят, что новое можно добавить, только если оно влезает в бюджет.
//!
//! Модуль намеренно повторяет динамику `lineage` шаг в шаг (энергия, урон, починка, поддержание,
//! смерть, рождение по порогу энергии) и отличается только векторностью признака и мира. Это
//! позволяет сверять числа: при одном канале мир обязан воспроизводить скалярные числа линии.

use crate::lineage::Rng;

/// Среда: те же величины, что у линии, но без единого `g` — признак теперь вектор.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Env {
    pub intake: f64,
    pub maint: f64,
    pub repair_rate: f64,
    pub wear_shock: f64,
}

impl Default for Env {
    fn default() -> Self {
        Self { intake: 0.50, maint: 0.35, repair_rate: 1.00, wear_shock: 0.0 }
    }
}

/// Правила мира: порог рождения, цена ребёнка, потолок числа особей, сила мутации.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Rules {
    pub birth_threshold: f64,
    pub birth_cost: f64,
    pub max_population: usize,
    pub mutation: f64,
}

impl Default for Rules {
    fn default() -> Self {
        Self { birth_threshold: 1.20, birth_cost: 0.40, max_population: 400, mutation: 0.020 }
    }
}

/// Особь: доля на каждый канал, энергия, урон по каналам.
#[derive(Debug, Clone, PartialEq)]
pub struct Org {
    pub g: Vec<f64>,
    pub e: f64,
    pub d: Vec<f64>,
}

impl Org {
    /// Сумма долей — то, чем организм платит за все свои умения сразу.
    pub fn total_g(&self) -> f64 {
        self.g.iter().sum()
    }
}

/// Мир с растущим числом каналов износа.
#[derive(Debug, Clone)]
pub struct Multi {
    pub env: Env,
    pub rules: Rules,
    /// Износ каждого канала за шаг. Длина вектора — число каналов мира.
    pub wear: Vec<f64>,
    pub orgs: Vec<Org>,
    pub rng: Rng,
    pub step: usize,
    pub deaths: usize,
    pub births: usize,
    /// Сколько каналов мир добавил за прогон (события роста пространства).
    pub grown: usize,
}

impl Multi {
    /// Мир из `wear.len()` каналов, `population` особей с равномерным стартом `g0` на канал.
    pub fn new(
        env: Env,
        rules: Rules,
        seed: u64,
        wear: Vec<f64>,
        population: usize,
        g0: f64,
        spread: f64,
    ) -> Self {
        assert!(!wear.is_empty(), "мир без каналов не является миром");
        let mut rng = Rng::new(seed);
        let k = wear.len();
        let mut orgs = Vec::with_capacity(population);
        for _ in 0..population {
            let g: Vec<f64> = (0..k)
                .map(|_| (g0 + rng.sym(spread)).clamp(0.0, 1.0))
                .collect();
            let d = vec![0.0; k];
            orgs.push(Org { g, e: 0.60, d });
        }
        Self {
            env,
            rules,
            wear,
            orgs,
            rng,
            step: 0,
            deaths: 0,
            births: 0,
            grown: 0,
        }
    }

    /// Число каналов (размерность пространства признаков).
    pub fn channels(&self) -> usize {
        self.wear.len()
    }

    /// Суммарный износ мира — то, что должно влезать в `ρ·I`.
    pub fn total_wear(&self) -> f64 {
        self.wear.iter().sum()
    }

    /// Нижний край канала: `w_i/(ρ·I)`. Ниже него урон в канале растёт.
    pub fn edge(&self, i: usize) -> f64 {
        let denom = self.env.repair_rate * self.env.intake;
        if denom <= 0.0 {
            return f64::INFINITY;
        }
        self.wear[i] / denom
    }

    /// Предельное число каналов при равномерном износе `w`: `k_crit = ρ·I/w`.
    pub fn k_crit(&self, w: f64) -> f64 {
        if w <= 0.0 {
            return f64::INFINITY;
        }
        self.env.repair_rate * self.env.intake / w
    }

    /// Годен ли организм: в каждом канале урон не растёт (`g_i ≥ w_i/(ρ·I)`).
    pub fn survives(&self, o: &Org) -> bool {
        (0..self.channels()).all(|i| o.g[i] + 1e-12 >= self.edge(i))
    }

    /// Доля годных среди живых — «ядро» мира в смысле `FINDING-2156`.
    pub fn viable_share(&self) -> f64 {
        if self.orgs.is_empty() {
            return 0.0;
        }
        let n = self.orgs.iter().filter(|o| self.survives(o)).count();
        n as f64 / self.orgs.len() as f64
    }

    /// Медиана суммы долей по живым.
    pub fn median_total_g(&self) -> f64 {
        if self.orgs.is_empty() {
            return f64::NAN;
        }
        let mut v: Vec<f64> = self.orgs.iter().map(|o| o.total_g()).collect();
        v.sort_by(|a, b| a.partial_cmp(b).unwrap());
        v[v.len() / 2]
    }

    /// Медиана запаса по каналу: `ρ·I·g_i − w_i` для медианной особи.
    ///
    /// Положительный запас — канал держится; отрицательный — урон в нём растёт. Это метрика
    /// ёмкости, в отличие от испытания, которое меряет выносливость одного канала.
    pub fn margin_min(&self) -> f64 {
        if self.orgs.is_empty() {
            return f64::NAN;
        }
        let mut m = f64::INFINITY;
        for i in 0..self.channels() {
            let g = self.median_g(i);
            let v = self.env.repair_rate * self.env.intake * g - self.wear[i];
            if v < m {
                m = v;
            }
        }
        m
    }

    /// Медиана по каналу `i` среди живых (то же, что скалярная медиана у линии).
    pub fn median_g(&self, i: usize) -> f64 {
        if self.orgs.is_empty() {
            return f64::NAN;
        }
        let mut v: Vec<f64> = self.orgs.iter().map(|o| o.g[i]).collect();
        v.sort_by(|a, b| a.partial_cmp(b).unwrap());
        v[v.len() / 2]
    }

    pub fn population(&self) -> usize {
        self.orgs.len()
    }

    /// Один шаг: приток, рост, урон по каналам, починка, поддержание, смерть, рождение.
    pub fn step(&mut self) {
        let Env { intake, maint, repair_rate, wear_shock } = self.env;
        let mut alive: Vec<Org> = Vec::with_capacity(self.orgs.len());
        for mut o in self.orgs.drain(..) {
            let spent = o.total_g();
            o.e += intake * (1.0 - spent);
            for i in 0..self.wear.len() {
                o.d[i] += (self.wear[i] + self.rng.sym(wear_shock)).max(0.0);
                o.d[i] -= repair_rate * o.g[i] * intake;
                o.d[i] = o.d[i].clamp(0.0, 1.0);
            }
            o.e -= maint;
            let dead = o.d.iter().any(|d| *d >= 1.0) || o.e <= 0.0;
            if dead {
                self.deaths += 1;
                continue;
            }
            if o.e < 0.0 {
                o.e = 0.0;
            }
            alive.push(o);
        }
        // Рождение: порог энергии, ребёнок наследует вектор с мутацией по каждому каналу.
        let mut newborns: Vec<Org> = Vec::new();
        let cap = self.rules.max_population;
        let k = self.wear.len();
        let live_n = alive.len();
        for o in alive.iter_mut() {
            while o.e >= self.rules.birth_threshold && live_n + newborns.len() < cap {
                o.e -= self.rules.birth_cost;
                self.births += 1;
                let g: Vec<f64> = (0..k)
                    .map(|i| (o.g[i] + self.rng.sym(self.rules.mutation)).clamp(0.0, 1.0))
                    .collect();
                newborns.push(Org { g, e: self.rules.birth_cost, d: vec![0.0; k] });
            }
        }
        alive.extend(newborns);
        self.orgs = alive;
        self.step += 1;
    }

    /// Событие роста пространства: новый канал с износом `w`.
    ///
    /// Живые получают ноль в новом канале: заводить умение они должны мутацией, а платить —
    /// из того же бюджета, поэтому событие роста всегда стоит смертей у тех, кто не успел.
    pub fn add_channel(&mut self, w: f64) {
        self.wear.push(w);
        for o in self.orgs.iter_mut() {
            o.g.push(0.0);
            o.d.push(0.0);
        }
        self.grown += 1;
    }

    /// Испытание — **вне** динамики: одинаковый стресс для всех, обратно в мир не идёт.
    ///
    /// Особь клонируется с чистой целостью и единицей энергии; урон идёт по всем каналам, смерть —
    /// когда любой канал добрался до `d ≥ 1` или кончилась энергия. Возврат — число шагов.
    pub fn assay_steps(g: &[f64], wear: &[f64], horizon: usize) -> usize {
        let intake = 0.20;
        let maint = 0.020;
        let mut e = 1.0;
        let mut d = vec![0.0; wear.len()];
        let spent: f64 = g.iter().sum();
        for t in 0..horizon {
            e += intake * (1.0 - spent);
            for i in 0..wear.len() {
                d[i] += wear[i];
                d[i] -= g[i] * intake;
                d[i] = d[i].clamp(0.0, 1.0);
            }
            e -= maint;
            if d.iter().any(|x| *x >= 1.0) || e <= 0.0 {
                return t + 1;
            }
        }
        horizon
    }

    /// Медиана испытания по живым.
    pub fn assay_median(&self, horizon: usize) -> usize {
        if self.orgs.is_empty() {
            return 0;
        }
        let mut v: Vec<usize> = self
            .orgs
            .iter()
            .map(|o| Self::assay_steps(&o.g, &self.wear, horizon))
            .collect();
        v.sort_unstable();
        v[v.len() / 2]
    }
}
