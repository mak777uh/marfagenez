//! Связи между двумя величинами: делит, покупает, обслуживает (цикл 1314).
//!
//! `FINDING-2127` показал: пока целость и запас только **делят** один доход, оптимум доли — не точка,
//! а плато безразличия `[d/I, 1 − w_need·dr/I]`, а за полосой он садится на край и перескакивает с
//! одного края на другой. Проект `DESIGN-two-quantities` §3 назвал выход: нужен механизм, где одна
//! величина **производит** другую.
//!
//! Здесь реализованы две такие связи, и они разные по силе:
//!
//! * `Purchase` — целость **покупается** из запаса: поток покупки `min(beta·I, w)` ограничен остатком,
//!   поэтому связь действует только тогда, когда запас мал;
//! * `Maintenance` — запас **обслуживает** целость: распад замедляется как `d_eff = d/(1 + w/w_half)`,
//!   и эта связь действует при любом запасе.
//!
//! Различающий вопрос один: убирает ли связь плато безразличия, то есть появляется ли у доли
//! **единственный** оптимум. Ответ заморожен в `docs/prereg/PREREG-production-coupling.md`.

use crate::exchange::TwoQuantities;

/// Как именно целость связана с запасом.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Coupling {
    /// Величины делят доход независимо (модель `FINDING-2127`).
    Split,
    /// Целость покупается из запаса, поток ограничен остатком.
    Purchase,
    /// Запас замедляет распад: `d_eff = d / (1 + w/w_half)`.
    Maintenance,
    /// Потери растут с самой целостью: `loss = d·q·(1 + q/kappa)`, поэтому `q = 1` не бесплатен.
    Costly,
}

/// Мир с выбранной связью.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Coupled {
    /// Базовые параметры двух величин (`income`, `decay`, `drought`, опасности).
    pub base: TwoQuantities,
    /// Как связаны величины.
    pub coupling: Coupling,
    /// Полунасыщение обслуживания: при `w = w_half` распад вдвое медленнее.
    pub w_half: f64,
}

impl Coupled {
    /// Мир с данной связью.
    pub fn new(base: TwoQuantities, coupling: Coupling, w_half: f64) -> Self {
        Self { base, coupling, w_half }
    }

    /// Устойчивый запас при доле `beta`.
    ///
    /// В `Purchase` доход целиком приходит в запас, и покупка целости идёт из него, поэтому при
    /// `beta > 1/(1+dr)` запас связывает: `w* = I/(1+dr)`. В остальных связях доход делится сразу.
    pub fn w_star(&self, beta: f64) -> f64 {
        let b = beta.clamp(0.0, 1.0);
        let i = self.base.income;
        let dr = self.base.drought;
        match self.coupling {
            Coupling::Split | Coupling::Maintenance | Coupling::Costly => ((1.0 - b) * i / dr).max(0.0),
            Coupling::Purchase => {
                let free = (1.0 - b) * i / dr;
                if free >= b * i {
                    free
                } else {
                    i / (1.0 + dr)
                }
            }
        }
    }

    /// Поток, который идёт в целость за шаг.
    fn inflow_q(&self, beta: f64) -> f64 {
        let b = beta.clamp(0.0, 1.0);
        let i = self.base.income;
        match self.coupling {
            Coupling::Split | Coupling::Maintenance | Coupling::Costly => b * i,
            Coupling::Purchase => (b * i).min(self.w_star(b)),
        }
    }

    /// Устойчивая целость при доле `beta`.
    pub fn q_star(&self, beta: f64) -> f64 {
        let w = self.w_star(beta);
        let d_eff = match self.coupling {
            Coupling::Maintenance => self.base.decay / (1.0 + w / self.w_half.max(f64::MIN_POSITIVE)),
            _ => self.base.decay,
        };
        if self.coupling == Coupling::Costly {
            // Потери `d·q·(1 + q/kappa)` растут с самой целостью, поэтому насыщение не бесплатно:
            // `d·(q + q²/kappa) = inflow` даёт `q = kappa/2·(√(1 + 4·inflow/(d·kappa)) − 1)`.
            let inflow = self.inflow_q(beta);
            let kappa = self.w_half.max(f64::MIN_POSITIVE);
            let under = 4.0 * inflow / (self.base.decay * kappa);
            return (kappa / 2.0 * ((1.0 + under).sqrt() - 1.0)).min(1.0);
        }
        (self.inflow_q(beta) / d_eff).min(1.0)
    }

    /// Устойчивая точка `(q*, w*)`.
    pub fn stationary(&self, beta: f64) -> (f64, f64) {
        (self.q_star(beta), self.w_star(beta))
    }

    /// Суммарная опасность в устойчивой точке.
    pub fn mean_hazard(&self, beta: f64) -> f64 {
        let (q, w) = self.stationary(beta);
        self.base.hazard_decay(q) + self.base.hazard_starve(w)
    }

    /// Доля запаса в устойчивой точке.
    pub fn reserve_share(&self, beta: f64) -> f64 {
        let (q, w) = self.stationary(beta);
        if q + w > 0.0 { w / (q + w) } else { 0.0 }
    }

    /// Шаги динамики: те же связи, но как рекуррентности, а не как устойчивые формулы.
    pub fn dynamics(&self, beta: f64, q0: f64, w0: f64, steps: usize) -> (f64, f64) {
        let b = beta.clamp(0.0, 1.0);
        let base = self.base;
        let mut q = q0.clamp(0.0, 1.0);
        let mut w = w0.max(0.0);
        for _ in 0..steps {
            let d_eff = match self.coupling {
                Coupling::Maintenance => base.decay / (1.0 + w / self.w_half.max(f64::MIN_POSITIVE)),
                _ => base.decay,
            };
            let spend = match self.coupling {
                Coupling::Purchase => (b * base.income).min(w),
                _ => b * base.income,
            };
            w = (w + base.income - base.drought * w - spend).max(0.0);
            let loss = if self.coupling == Coupling::Costly {
                base.decay * q * (1.0 + q / self.w_half.max(f64::MIN_POSITIVE))
            } else {
                d_eff * q
            };
            q = (q + spend - loss).clamp(0.0, 1.0);
        }
        (q, w)
    }

    /// Плато безразличия: отрезок долей, где опасность равна минимуму `floor`. `None` — плато нет.
    pub fn plateau(&self, step: f64) -> Option<(f64, f64)> {
        let floor = self.base.floor;
        let mut lo = f64::NAN;
        let mut hi = f64::NAN;
        let mut b = 0.0_f64;
        while b <= 1.0 + 1e-12 {
            if (self.mean_hazard(b) - floor).abs() < 1e-12 {
                if lo.is_nan() {
                    lo = b;
                }
                hi = b;
            }
            b += step;
        }
        if lo.is_nan() { None } else { Some((lo, hi)) }
    }

    /// Лучшая доля на сетке: `(beta*, mu*)`.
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
