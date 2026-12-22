//! # Lineage v1 — эволюция как рост, а не как сохранение (`CCN-005`, цикл 1321)
//!
//! Спецификация: `docs/plans/PREREG-CCN-005.md`. Вопрос один: **становится ли поколение N+1 лучше
//! поколения N в той же среде, и восстанавливается ли преимущество после смены среды.**
//!
//! Предыдущие миры на этот вопрос ответить не могли, и причина названа измерением, а не догадкой:
//! в `FINDING-POLICY-SELECT` (цикл 1093) отбор политики по энергии есть и силён, но преимущество
//! упирается в потолок `0.4` и в частоту не накапливается — оно тратится на конкуренцию с собственным
//! потомством. В `FINDING-202` (цикл 107) отбор с мутацией тоже виден, а адаптации нет: репертуар из
//! пяти политик фиксирован, «сходиться не к чему».
//!
//! Здесь устроено иначе ровно в двух местах, и оба названы заранее:
//!
//! 1. **Признак непрерывный и наследуемый** (`g` — доля притока в починку против роста), а не выбор из
//!    пяти написанных политик. Пространство поиска — интервал, а не список.
//! 2. **Приспособленность не входит в динамику.** Внутри мира выживают те, у кого не разошлась целость
//!    и не кончилась энергия; «насколько особь хороша» мир не знает. Фитнес измеряется **вне** динамики,
//!    одинаковым испытанием (`assay`) на контрольных точках и обратно в мир не возвращается — иначе это
//!    была бы экзогенная функция приспособленности, запрещённая `GOAL.md` §3.2.
//!
//! Чего здесь нет и почему: скученности и дележа клетки (это `organism.rs`), пола, рекомбинации,
//! нейтральной генетики, дрейфа признака под потоком (см. `run_drift` — это отдельный контроль без
//! отбора).

/// Параметры среды. Меняются только в плече смены среды (`P3`).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Env {
    /// Приток вещества на особь за шаг (`I`).
    pub intake: f64,
    /// Износ целости за шаг (`w`).
    pub wear: f64,
    /// Поддержание: энергия, которую особь тратит за шаг независимо от починки (`m`).
    pub maint: f64,
    /// Эффективность починки: сколько целости возвращает единица энергии, отданная в починку (`ρ`).
    pub repair_rate: f64,
    /// Разброс износа за шаг: `wear + U(−shock, +shock)`. Ноль — детерминированный износ.
    pub wear_shock: f64,
}

impl Default for Env {
    fn default() -> Self {
        Self { intake: 0.30, wear: 0.050, maint: 0.050, repair_rate: 1.00, wear_shock: 0.030 }
    }
}

/// Правила мира: порог рождения и цена ребёнка — часть динамики, а не оценки.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Rules {
    pub birth_threshold: f64,
    pub birth_cost: f64,
    pub max_population: usize,
    /// Сила мутации: `g_child = clamp(g_parent + U(−m, +m), 0, 1)`. `0.0` — точное наследование.
    pub mutation: f64,
}

impl Default for Rules {
    fn default() -> Self {
        Self { birth_threshold: 1.20, birth_cost: 0.40, max_population: 400, mutation: 0.020 }
    }
}

/// Одна особь. Всё, что наследуется, — это `g`; организация не наследуется (`FINDING-153`).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Org {
    /// Доля притока, отданная в починку: `g = 0` — весь приток в рост, `g = 1` — весь в починку.
    pub g: f64,
    pub e: f64,
    pub d: f64,
}

/// Генератор: детерминированный (LCG), чтобы прогон был воспроизводим без внешних крейтов.
#[derive(Debug, Clone, Copy)]
pub struct Rng(u64);

impl Rng {
    pub fn new(seed: u64) -> Self {
        Self(seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) | 1)
    }

    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        self.0
    }

    /// Равномерное на `[0, 1)`.
    pub fn unit(&mut self) -> f64 {
        (self.next() >> 11) as f64 / (1u64 << 53) as f64
    }

    /// Равномерное на `[−a, a]`.
    pub fn sym(&mut self, a: f64) -> f64 {
        (self.unit() * 2.0 - 1.0) * a
    }
}

/// Мир линии: особи, среда, правила, счётчики.
#[derive(Debug, Clone)]
pub struct Lineage {
    pub env: Env,
    pub rules: Rules,
    pub orgs: Vec<Org>,
    pub rng: Rng,
    pub step: usize,
    /// Сколько особей погибло за прогон (от распада и от голода).
    pub deaths: usize,
    /// Сколько родилось за прогон.
    pub births: usize,
    /// Запрет смерти: контроль дрейфа (`P4`), где отбора нет.
    pub immortal: bool,
}

impl Lineage {
    pub fn new(env: Env, rules: Rules, seed: u64, population: usize, g0: f64, spread: f64) -> Self {
        let mut rng = Rng::new(seed);
        let orgs = (0..population)
            .map(|_| Org { g: g0, e: 0.60, d: 0.0 })
            .collect::<Vec<_>>();
        // Разброс стартового признака, чтобы вариация была с первого шага, а не только из мутации.
        let mut orgs: Vec<Org> = orgs;
        for o in orgs.iter_mut() {
            o.g = (o.g + rng.sym(spread)).clamp(0.0, 1.0);
        }
        Self { env, rules, orgs, rng, step: 0, deaths: 0, births: 0, immortal: false }
    }

    /// Один шаг: приток, рост, износ, починка, поддержание, смерть, рождение.
    pub fn step(&mut self) {
        let Env { intake, wear, maint, repair_rate, wear_shock } = self.env;
        let mut alive: Vec<Org> = Vec::with_capacity(self.orgs.len());
        let mut rng = self.rng;
        for mut o in self.orgs.drain(..) {
            o.e += intake * (1.0 - o.g);
            o.d += (wear + rng.sym(wear_shock)).max(0.0);
            o.d -= repair_rate * o.g * intake;
            o.d = o.d.clamp(0.0, 1.0);
            o.e -= maint;
            let dead = !self.immortal && (o.d >= 1.0 || o.e <= 0.0);
            if dead {
                self.deaths += 1;
                continue;
            }
            // Голод без смерти (контроль дрейфа): энергия прижата к нулю, но особь живёт.
            if o.e < 0.0 {
                o.e = 0.0;
            }
            alive.push(o);
        }
        self.rng = rng;
        // Рождение: эндогенно, по порогу энергии; ребёнок наследует `g` с мутацией.
        let mut newborns: Vec<Org> = Vec::new();
        let cap = self.rules.max_population;
        let live_n = alive.len();
        for o in alive.iter_mut() {
            while o.e >= self.rules.birth_threshold && live_n + newborns.len() < cap {
                o.e -= self.rules.birth_cost;
                self.births += 1;
                let g = (o.g + self.rng.sym(self.rules.mutation)).clamp(0.0, 1.0);
                newborns.push(Org { g, e: self.rules.birth_cost, d: 0.0 });
            }
        }
        alive.extend(newborns);
        self.orgs = alive;
        self.step += 1;
    }

    /// Испытание приспособленности — **вне** динамики: одинаковый стресс для всех, обратно в мир не идёт.
    ///
    /// Особь клонируется с чистой целостью и единицей энергии, затем живёт в фиксированном жёстком
    /// режиме; результат — сколько шагов она продержалась (`≤ horizon`). Это аналог измерения
    /// выносливости в эволюционных экспериментах, а не «оценка наблюдателя»: число не участвует в отборе.
    pub fn assay_steps(g: f64, horizon: usize) -> usize {
        let env = Env { intake: 0.20, wear: 0.110, maint: 0.020, repair_rate: 1.00, wear_shock: 0.0 };
        let mut rng = Rng::new(1234_5678);
        let mut o = Org { g, e: 1.0, d: 0.0 };
        for t in 0..horizon {
            o.e += env.intake * (1.0 - o.g);
            o.d += (env.wear + rng.sym(env.wear_shock)).max(0.0);
            o.d -= env.repair_rate * o.g * env.intake;
            o.d = o.d.clamp(0.0, 1.0);
            o.e -= env.maint;
            if o.d >= 1.0 || o.e <= 0.0 {
                return t + 1;
            }
        }
        horizon
    }

    /// Медиана испытания по живым: число, которым меряется «лучше со временем».
    pub fn assay_median(&self, horizon: usize) -> usize {
        let mut v: Vec<usize> = self.orgs.iter().map(|o| Self::assay_steps(o.g, horizon)).collect();
        if v.is_empty() {
            return 0;
        }
        v.sort_unstable();
        v[v.len() / 2]
    }

    /// Средний признак в популяции.
    pub fn mean_g(&self) -> f64 {
        if self.orgs.is_empty() {
            return 0.0;
        }
        self.orgs.iter().map(|o| o.g).sum::<f64>() / self.orgs.len() as f64
    }

    /// Разброс признака (стандартное отклонение) — видно, есть ли вообще вариация.
    pub fn sd_g(&self) -> f64 {
        if self.orgs.len() < 2 {
            return 0.0;
        }
        let m = self.mean_g();
        (self.orgs.iter().map(|o| (o.g - m) * (o.g - m)).sum::<f64>() / (self.orgs.len() as f64 - 1.0)).sqrt()
    }

    pub fn population(&self) -> usize {
        self.orgs.len()
    }

    /// Нижний край полосы выживания: `e(w) = w / (repair_rate * intake)`.
    /// Ниже него починка не покрывает износ, и урон растёт (`LineageBand.wear_band_lower`).
    pub fn edge(&self, wear: f64) -> f64 {
        let denom = self.env.repair_rate * self.env.intake;
        if denom <= 0.0 {
            return f64::INFINITY;
        }
        wear / denom
    }

    /// Медиана признака по всем живым — то, чем лаборатория мерила до сих пор.
    pub fn median_g(&self) -> f64 {
        if self.orgs.is_empty() {
            return f64::NAN;
        }
        let mut v: Vec<f64> = self.orgs.iter().map(|o| o.g).collect();
        v.sort_by(|a, b| a.partial_cmp(b).unwrap());
        v[v.len() / 2]
    }

    /// Доля ядра: доля живых, у которых `g >= e(wear)`. Это вопрос «сколько проживёт»,
    /// а не «как выглядит медиана»: обречённые новорождённые сюда не входят.
    pub fn viable_share(&self, wear: f64) -> f64 {
        if self.orgs.is_empty() {
            return 0.0;
        }
        let e = self.edge(wear);
        let n = self.orgs.iter().filter(|o| o.g + 1e-12 >= e).count();
        n as f64 / self.orgs.len() as f64
    }

    /// Медиана признака по ядру. Пустое ядро даёт `NaN`: статистика не выдумывает число.
    pub fn core_median(&self, wear: f64) -> f64 {
        if self.orgs.is_empty() {
            return f64::NAN;
        }
        let e = self.edge(wear);
        let mut v: Vec<f64> = self.orgs.iter().map(|o| o.g).filter(|g| *g + 1e-12 >= e).collect();
        if v.is_empty() {
            return f64::NAN;
        }
        v.sort_by(|a, b| a.partial_cmp(b).unwrap());
        v[v.len() / 2]
    }

    /// Испытание по медиане ядра: `ceil(1 / (marginal - repair_rate * intake * g_core))`,
    /// где `marginal = intake - maint`. Чем выше медиана ядра, тем длиннее испытание.
    pub fn assay_core(&self, wear: f64, horizon: usize) -> usize {
        let g = self.core_median(wear);
        if g.is_nan() {
            return 0;
        }
        Self::assay_steps(g, horizon)
    }
}
