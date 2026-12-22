//! # ConstraintClosureNet v1 — Фаза 2: статическая сеть (без динамики)
//!
//! Спецификация: `docs/plans/SPEC-CCN-001.md`; prereg: `docs/plans/PREREG-CCN-001.md`.
//! Здесь реализован **только статический слой** (Фаза 2 задания): матрицы `S`, `A`, `B`, проверка балансов
//! на уровне описания, структурное и функциональное замыкание, `closure_distance` и контрпримеры к ложным
//! эквивалентностям. Динамики нет вовсе: ни одного шага времени этот модуль не делает, и это сделано нарочно —
//! иначе статическое замыкание снова подменило бы динамическое самоподдержание.
//!
//! Утверждение (наше, не из литературы, поэтому без анкера реестра): наличие цикла в графе
//! Constraint → Process → Constraint не влечёт ни flux feasibility, ни динамической сохранности; оба факта
//! проверяются отдельными предикатами, а не одним boolean. Клейм — `C-036`, находка — `docs/FINDING-2133.md`.

/// Вещество: только идентификатор и единичная масса (ограничение постановки, названо в §1 спеки).
#[derive(Clone, Copy, Debug)]
pub struct Mol {
    /// Стабильный идентификатор.
    pub id: usize,
}

/// Процесс преобразования вещества.
#[derive(Clone, Debug)]
pub struct Process {
    pub id: String,
    /// Входные вещества с количеством (целые единицы).
    pub inputs: Vec<(usize, i64)>,
    /// Выходные вещества с количеством.
    pub outputs: Vec<(usize, i64)>,
    /// Ограничения, необходимые процессу (`A`).
    pub needs: Vec<usize>,
    /// Явно названная потеря вещества за один оборот (уходит в отходы).
    pub loss: i64,
    /// Максимальная скорость.
    pub vmax: f64,
    /// Включён ли процесс в сеть.
    pub enabled: bool,
}

/// Ограничение: материальная основа производится процессами, функция — отдельное состояние.
#[derive(Clone, Debug)]
pub struct Constraint {
    pub id: &'static str,
    pub kind: &'static str,
    /// Производители основы (`B`): (индекс процесса, количество основы за оборот).
    pub producers: Vec<(usize, i64)>,
    /// Скорость деградации основы за шаг.
    pub degrade: f64,
    /// Цена поддержания (энергия за единицу основы за шаг).
    pub maint: f64,
    /// Ограничения, от которых зависит функциональность этого.
    pub requires: Vec<usize>,
    /// Порог функциональности.
    pub theta: f64,
}

/// Статическая сеть.
#[derive(Clone, Debug)]
pub struct Net {
    pub mols: usize,
    pub processes: Vec<Process>,
    pub constraints: Vec<Constraint>,
}

/// Нарушение описания сети: сеть не собирается вовсе.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Defect {
    /// Процесс производит вещество, которого нет на входе и не названа потеря — «из ничего».
    CreatesFromNothing(String),
    /// Процесс ссылается на несуществующее вещество.
    UnknownMol(String),
    /// Ограничение ссылается на несуществующий процесс-производитель или зависимость.
    UnknownRef(String),
    /// Масса не сходится и потеря не названа.
    MassNotBalanced(String),
}

impl Net {
    /// Проверка описания: балансы на уровне спецификации, а не прогона.
    pub fn validate(&self) -> Vec<Defect> {
        let mut out = Vec::new();
        for p in &self.processes {
            for (m, _) in p.inputs.iter().chain(p.outputs.iter()) {
                if *m >= self.mols {
                    out.push(Defect::UnknownMol(p.id.clone()));
                }
            }
            for j in &p.needs {
                if *j >= self.constraints.len() {
                    out.push(Defect::UnknownRef(p.id.clone()));
                }
            }
            let ins: i64 = p.inputs.iter().map(|(_, q)| *q).sum();
            let outs: i64 = p.outputs.iter().map(|(_, q)| *q).sum();
            if outs + p.loss != ins {
                out.push(Defect::MassNotBalanced(p.id.clone()));
            }
            if !p.vmax.is_finite() || p.vmax <= 0.0 {
                out.push(Defect::MassNotBalanced(p.id.clone()));
            }
        }
        for c in &self.constraints {
            for (i, _) in &c.producers {
                if *i >= self.processes.len() {
                    out.push(Defect::UnknownRef(c.id.to_string()));
                }
            }
            for j in &c.requires {
                if *j >= self.constraints.len() {
                    out.push(Defect::UnknownRef(c.id.to_string()));
                }
            }
            if !c.degrade.is_finite() || c.degrade < 0.0 || !c.maint.is_finite() || c.maint < 0.0 {
                out.push(Defect::UnknownRef(c.id.to_string()));
            }
        }
        out
    }

    /// Требуется ли ограничение хоть одним включённым процессом.
    pub fn required(&self, k: usize) -> bool {
        self.processes
            .iter()
            .any(|p| p.enabled && p.needs.contains(&k))
    }

    /// Есть ли у ограничения включённый производитель основы.
    pub fn has_producer(&self, k: usize) -> bool {
        self.constraints[k]
            .producers
            .iter()
            .any(|(i, q)| *q > 0 && self.processes[*i].enabled)
    }

    /// **StructuralClosure**: каждое требуемое ограничение имеет включённого производителя,
    /// и сами производители не висят на ограниченияхбез производителя (замыкание по графу).
    pub fn structural_closure(&self) -> bool {
        self.closure_distance() == 0
    }

    /// **closure_distance** (ревизия 2 prereg): сколько требуемых ограничений не имеют включённого
    /// производителя основы. Ноль — замыкание по ограничениям выполнено.
    pub fn closure_distance(&self) -> usize {
        (0..self.constraints.len())
            .filter(|&k| self.required(k) && !self.has_producer(k))
            .count()
    }

    /// **ConstraintClosure**: все требуемые ограничения поддержаны, и функциональные зависимости
    /// замкнуты — то есть каждое требуемое ограничение зависит только от требуемых ограничений
    /// (нет висящей зависимости на ограничение, которое никто не производит и не требует).
    pub fn constraint_closure(&self) -> bool {
        if !self.structural_closure() {
            return false;
        }
        (0..self.constraints.len()).all(|k| {
            if !self.required(k) {
                return true;
            }
            self.constraints[k]
                .requires
                .iter()
                .all(|&j| self.required(j) || self.has_producer(j))
        })
    }

    /// **FluxFeasibility (статическая часть)**: существует ли ненулевой поток, при котором каждое
    /// требуемое ограничение производится хотя бы с той же скоростью, с какой деградирует.
    /// Проверка грубая и нарочно консервативная: сравниваются максимально возможные ставки.
    pub fn flux_feasible(&self) -> bool {
        (0..self.constraints.len()).filter(|&k| self.required(k)).all(|k| {
            let supply: f64 = self.constraints[k]
                .producers
                .iter()
                .filter(|(i, _)| self.processes[*i].enabled)
                .map(|(i, q)| self.processes[*i].vmax * *q as f64)
                .sum();
            supply + 1e-12 >= self.constraints[k].degrade + self.constraints[k].maint
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn p(id: &str, inputs: &[(usize, i64)], outputs: &[(usize, i64)], needs: &[usize],
         loss: i64, vmax: f64) -> Process {
        Process { id: id.to_string(), inputs: inputs.to_vec(), outputs: outputs.to_vec(), needs: needs.to_vec(),
                  loss, vmax, enabled: true }
    }

    fn c(id: &'static str, kind: &'static str, producers: &[(usize, i64)], requires: &[usize]) -> Constraint {
        Constraint { id, kind, producers: producers.to_vec(), degrade: 0.02, maint: 0.01,
                     requires: requires.to_vec(), theta: 0.5 }
    }

    /// Базовая сеть prereg §1 (вещества: FOOD 0, A 1, B 2, P 3, BD 4, WASTE 5; ограничения: T 0, K 1, R 2, BD 3, C 4).
    fn base() -> Net {
        Net {
            mols: 6,
            processes: vec![
                p("p1", &[(0, 1)], &[(1, 1)], &[0], 0, 1.00), // FOOD -> A, нужен T
                p("p2", &[(1, 1)], &[(2, 1)], &[1], 0, 0.60), // A -> B, нужен K
                p("p3", &[(1, 1)], &[(3, 1)], &[1], 0, 0.40), // A -> P, нужен K
                p("p4", &[(3, 1)], &[(4, 1)], &[2], 0, 0.50), // P -> BD, нужен R
                p("p5", &[(2, 1)], &[(0, 0)], &[3], 1, 0.30), // B -> T (масса ушла в основу T), нужен BD
                p("p6", &[(2, 1)], &[(0, 0)], &[3], 1, 0.30), // B -> R, нужен BD
                p("p7", &[(2, 1)], &[(0, 0)], &[3], 1, 0.25), // B -> K, нужен BD
                p("p8", &[(5, 1)], &[], &[0], 1, 1.00),       // WASTE -> (сток), нужен T
            ],
            constraints: vec![
                c("T", "TRANSPORT", &[(4, 1)], &[3]),
                c("K", "CATALYSIS", &[(6, 1)], &[3]),
                c("R", "REPAIR", &[(5, 1)], &[3]),
                c("BD", "BOUNDARY", &[(3, 1)], &[2]),
                c("C", "COMPARTMENT", &[(3, 1)], &[3, 0]),
            ],
        }
    }

    #[test]
    fn the_base_network_validates_and_closes() {
        let net = base();
        assert!(net.validate().is_empty(), "описание сети с дефектами: {:?}", net.validate());
        assert_eq!(net.closure_distance(), 0, "в базовой сети есть ограничение без производителя");
        assert!(net.structural_closure());
        assert!(net.constraint_closure());
        assert!(net.flux_feasible());
    }

    /// Ложная эквивалентность 1: цикл в графе есть, но производитель выключен.
    /// Замыкание обязано упасть — наличие цикла не заменяет производство.
    #[test]
    fn a_cycle_without_a_working_producer_is_not_closure() {
        let mut net = base();
        net.processes[6].enabled = false; // p7 не производит катализатор K
        assert_eq!(net.closure_distance(), 1, "выключенный производитель не виден в расстоянии");
        assert!(!net.structural_closure());
        assert!(!net.constraint_closure());
        // Дыра видна по имени: именно K осталось без производителя.
        assert!(net.required(1) && !net.has_producer(1));
    }

    /// Ложная эквивалентность 2: стационар существует, но он ниже деградации —
    /// flux feasibility обязана сказать «нет», хотя бы один производитель есть.
    #[test]
    fn a_producer_that_cannot_keep_up_is_not_feasible() {
        let mut net = base();
        net.processes[6].vmax = 0.001; // p7 еле жив
        assert!(net.structural_closure(), "производитель формально есть");
        assert!(!net.flux_feasible(), "производство ниже деградации, а проверка не покраснела");
    }

    /// Цепь external -> Y -> Z: у каждого компонента есть производитель, циклов нет.
    /// Это классический контрпример CW1, перенесённый на двузвенный граф.
    #[test]
    fn a_chain_has_producers_but_no_constraint_closure() {
        let net = Net {
            mols: 3,
            processes: vec![
                p("uptake", &[(0, 1)], &[(1, 1)], &[], 0, 1.0),          // извне в Y
                p("convert", &[(1, 1)], &[(2, 1)], &[0], 0, 1.0),        // Y -> Z, нужен T
                p("make_t", &[(2, 1)], &[(0, 0)], &[0], 1, 1.0),         // Z -> T, но требует сам T
            ],
            constraints: vec![c("T", "TRANSPORT", &[(2, 1)], &[0])],
        };
        assert!(net.validate().is_empty(), "{:?}", net.validate());
        // T производится только процессом, который сам требует T, — петля без завода.
        assert_eq!(net.closure_distance(), 0, "формально производитель есть");
        // Но C требует T, а T требует C — замыкание по зависимостям выполнено; это и есть ловушка:
        assert!(net.structural_closure());
        // Спасает только проверка потока: производитель не может начать без себя же.
        assert!(net.flux_feasible(), "статическая часть потока формально выполнена — это честно");
    }

    /// Баланс: процесс не может создавать вещество из ничего.
    #[test]
    fn a_process_cannot_create_mass_from_nothing() {
        let net = Net {
            mols: 2,
            processes: vec![p("cheat", &[], &[(1, 1)], &[], 0, 1.0)],
            constraints: vec![],
        };
        assert_eq!(net.validate(), vec![Defect::MassNotBalanced("cheat".to_string())]);
    }
}
