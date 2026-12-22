//! Две независимые величины и обмен: целость и запас (цикл 1312).
//!
//! Потолок назван в `docs/EXCHANGE-LINE-CLOSED.md` §1: у формы одна целость и один запас, поэтому всё,
//! что она может, — распределить полученное. Это бюджет, а не торговля. Здесь реализован проект
//! `docs/DESIGN-two-quantities.md` (19.11, цикл 283, «кода нет»): у формы две величины, и каждая
//! защищает от своей смерти — `q` от распада, `w` от голода.
//!
//! Модель заморожена в `docs/prereg/PREREG-two-quantities.md` до прогона: доход `I` делится долей
//! `beta` в целость и `1 − beta` в запас; обе величины имеют свои темпы потерь и свои опасности.
//! Смерть шага — `1 − exp(−(mu_q + mu_w))`, и она минимальна **внутри** по `beta` ровно тогда, когда
//! величины не сводятся к одной.

/// Параметры мира двух величин. Все имена — из проекта `DESIGN-two-quantities.md` §1.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct TwoQuantities {
    /// Доход за шаг, который делится между целостью и запасом.
    pub income: f64,
    /// Темп распада целости: `d`.
    pub decay: f64,
    /// Частота засух: `dr`. Засуха тратит запас.
    pub drought: f64,
    /// Постоянная часть опасности распада: `floor`.
    pub floor: f64,
    /// Темп роста опасности распада при падении целости: `rate`.
    pub rate: f64,
    /// Показатель опасности распада: `p`.
    pub p: f64,
    /// Опасность голода при пустом запасе: `starve`.
    pub starve: f64,
    /// Нужный запас, ниже которого начинается голод: `w_need`.
    pub w_need: f64,
}

impl Default for TwoQuantities {
    fn default() -> Self {
        Self {
            income: 1.0,
            decay: 0.5,
            drought: 1.0,
            floor: 0.001,
            rate: 1.0,
            p: 2.0,
            starve: 1.0,
            w_need: 0.5,
        }
    }
}

impl TwoQuantities {
    /// Устойчивая точка при данной доле: `q* = beta·I/d`, `w* = (1−beta)·I/dr`.
    ///
    /// Целость ограничена сверху единицей: рост упирается в потолок, и это часть модели, а не
    /// поправка к ней.
    pub fn stationary(&self, beta: f64) -> (f64, f64) {
        let b = beta.clamp(0.0, 1.0);
        let q = (b * self.income / self.decay).min(1.0);
        let w = ((1.0 - b) * self.income / self.drought).max(0.0);
        (q, w)
    }

    /// Опасность распада при целости `q`.
    pub fn hazard_decay(&self, q: f64) -> f64 {
        self.floor + self.rate * (1.0 - q.clamp(0.0, 1.0)).powf(self.p)
    }

    /// Опасность голода при запасе `w`.
    pub fn hazard_starve(&self, w: f64) -> f64 {
        self.starve * (1.0 - w / self.w_need).max(0.0)
    }

    /// Суммарная опасность шага в устойчивой точке.
    pub fn mean_hazard(&self, beta: f64) -> f64 {
        let (q, w) = self.stationary(beta);
        self.hazard_decay(q) + self.hazard_starve(w)
    }

    /// Доля запаса в оптимуме: `w/(w+q)`.
    pub fn reserve_share(&self, beta: f64) -> f64 {
        let (q, w) = self.stationary(beta);
        if q + w > 0.0 {
            w / (q + w)
        } else {
            0.0
        }
    }

    /// Лучшая доля на сетке с шагом `step`: возвращает `(beta*, mu*)`.
    pub fn best_beta(&self, step: f64) -> (f64, f64) {
        let mut best = (0.0_f64, f64::INFINITY);
        let mut b = 0.0_f64;
        while b <= 1.0 + 1e-12 {
            let mu = self.mean_hazard(b);
            if mu < best.1 {
                best = (b, mu);
            }
            b += step;
        }
        best
    }
}

/// Форма с двумя величинами.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Form {
    /// Целость: защищает от распада.
    pub q: f64,
    /// Запас: защищает от голода.
    pub w: f64,
}

impl Form {
    /// Новая форма в заданном состоянии.
    pub fn new(q: f64, w: f64) -> Self {
        Self { q, w }
    }

    /// Один шаг: доход делится, обе величины теряют своё.
    pub fn step(&mut self, beta: f64, rules: &TwoQuantities) {
        let b = beta.clamp(0.0, 1.0);
        self.q = (self.q + b * rules.income - rules.decay * self.q).clamp(0.0, 1.0);
        self.w = (self.w + (1.0 - b) * rules.income - rules.drought * self.w).max(0.0);
    }

    /// Суммарная опасность в текущем состоянии.
    pub fn hazard(&self, rules: &TwoQuantities) -> f64 {
        rules.hazard_decay(self.q) + rules.hazard_starve(self.w)
    }

    /// Сумма опасностей за `steps` шагов при постоянной доле.
    pub fn cumulative_hazard(&self, beta: f64, rules: &TwoQuantities, steps: usize) -> f64 {
        let mut f = *self;
        let mut acc = 0.0;
        for _ in 0..steps {
            f.step(beta, rules);
            acc += f.hazard(rules);
        }
        acc
    }
}
