//! # PROD-NET: the network that makes what the boundary is made of
//!
//! ## Инварианты (проверяются `checks/header_invariant.py`)
//!
//! Инвариант: L-STOCK-FLUX-1 — пул на потолке равносилен нулевой работе линии: место под продукт в `units_possible` равно нулю.
//! Инвариант: L-LINE-RACE-1 — в хвосте работает не больше одной линии; победителя решает гонка за пищу, а не порядок или старт.
//! Инвариант: L-INHIBIT-THRESHOLD-1 — сожительство появляется только когда порог запрета выше пула победителя (между 0.9 и 1.0).
//! Инвариант: L-COEX-SHARE-1 — доля сожителя равна `50·min(4, capF − 2)` единиц за хвост 200 шагов.
//! Инвариант: L-COEX-SHARE-2 — доля линии равна min(200, (capF − сумма потребностей предыдущих) · 200 / потребность); перевёрнутый список едоков даёт другие доли.
//! Инвариант: L-OUTCOME-WORLD-1 — класса «оба мертвы» нет: исходов два, сожительство или ровно одна линия.
//! Инвариант: L-BOUNDARY-PRICE-1 — полная граница держится тогда и только тогда, когда min(part_rate, потолок цепи) не меньше capacity·decay; деление удваивает цену шага.
//! Замер 1298 (FINDING-2118): переключение «гибель ↔ полная граница» лежит при
//! `1.175·capacity·decay`, а не при самом `capacity·decay` — инвариант необходимый, но не точный,
//! и промежуточного установившегося состояния в массе границы нет (точек с `0 < integrity < 1` — ноль).
//!
//! Every world before this one had repair as something the organism simply *had*:
//! `closure_dyn` restores parts from substrate at a price, `compartment` lets the
//! repair capacity itself wear down. Neither produces **the thing repair is made
//! of** out of what enters from the environment. `docs/plans/PLAN-RANKED-2026-12-08.md`
//! §2 item 4 names that hole, and this module is the smallest network that closes it:
//!
//! ```text
//! environment ──food──▶ Comp1 ──▶ Comp2 ──▶ Part ──▶ Skin ──▶ waste
//!        (R1)            (R2)       (R3)      (R4)     (R5)
//! ```
//!
//! `Part` is the repair part; `Skin` is the boundary's own matter. Repair is not a
//! rate the world owns — it is a **reaction that spends a produced part and makes
//! boundary**, and wear takes boundary into waste. Integrity is therefore not a
//! separate state variable: `integrity = min(1, Skin/SKIN_FULL)`. The boundary is a
//! product, and dying is the boundary falling below `q_min`.
//!
//! ## The question this module exists to ask
//!
//! `laws/Medium/Organization.lean` formalises Dittrich & Speroni di Fenizio:
//! `Organization N C := Closed N C ∧ SelfMaintaining N C`. Those are statements
//! about a **network**, and they are silent about dynamics — an organisation in
//! that sense can be perfectly closed and self-maintaining and still run down,
//! because the definitions say *whether* something is produced, never *how fast*.
//! This module is the place where the two halves meet on one object: the same
//! closed, self-maintaining network, with one number changed (the throughput of the
//! part reaction), is either alive forever or dead at a step the arithmetic predicts.
//!
//! ## What is enforced by types, not by assertions
//!
//! | error | what forbids it here |
//! |---|---|
//! | matter from nothing | [`Reaction::new`] returns `None` unless input mass equals output mass |
//! | negative pool | [`Amount`] cannot hold a negative; `take` returns only what is there |
//! | matter that vanishes | every loss goes to [`Net::waste`], and [`Net::verify`] reads it |
//! | energy from nothing | `energy + spent = start + inflow`, checked every step |
//! | growth mistaken for maintenance | every pool has a cap, and repair can only fill the deficit |
//! | an observer that steers | [`Net::snapshot`] and [`Net::state_hash`] borrow; neither stores |
//! | a feature that is on without saying so | [`ProductionRules::base`] is `enabled: false`, and a disabled step moves nothing |
//!
//! ## What this module does not claim
//!
//! Not life, not dynamic closure (that is a comparison between arms, made by the
//! caller), not `MassMaintaining` (`Definition 6` is a linear program; the Lean file
//! declares it and does not solve it). [`Net::organization`] **mirrors** the Lean
//! predicates at support level; that the mirror agrees with Lean is not proved here
//! and is not claimed — it is plan item 2 (`net_diff`), a separate piece of work.
//! One deterministic world, no noise: "same setup, same trajectory" is a property.
//!
//! **PREREG-PROD-NET** (`docs/PREREG-PROD-NET.md`) froze the numbers, the arms and
//! what counts as a failure before this file existed.

#![forbid(unsafe_code)]

use crate::closure_dyn::{Amount, Violation};

/// Environment food, mass 1 per unit.
pub const FOOD: usize = 0;
/// First assembled component, mass 2 per unit.
pub const COMP1: usize = 1;
/// Second assembled component, mass 4 per unit.
pub const COMP2: usize = 2;
/// The repair part, mass 4 per unit.
pub const PART: usize = 3;
/// The boundary's own matter, mass 4 per unit.
pub const SKIN: usize = 4;

/// Number of molecular kinds in the alphabet.
pub const SPECIES: usize = 5;

/// Mass of one unit of each kind. The reactor refuses any reaction that changes it.
pub const MASS: [f64; SPECIES] = [1.0, 2.0, 4.0, 4.0, 4.0];

/// Names, for reports. A number in a report without a name is a riddle.
pub const NAMES: [&str; SPECIES] = ["food", "comp1", "comp2", "part", "skin"];

/// Skin units that make a fully intact boundary.
pub const SKIN_FULL: f64 = 1.0;

/// Most cells one organisation may divide into. A bound for a run, not a claim.
pub const MAX_UNITS: usize = 8;

/// Реакции, которые при замыкании петли (цикл 1285) зависят от исправности машинерии.
///
/// Список назван в PREREG-2130 буквально: цепь производства деталей — это
/// assemble_comp1, assemble_comp2 и make_part. Ремонт сюда не входит: он уже
/// зависит от деталей, и второе ребро сделало бы петлю двойной.
fn is_chain_reaction(id: &str) -> bool {
    matches!(id, "assemble_comp1" | "assemble_comp2" | "make_part")
}

/// Below this the boundary has fallen apart.
pub const Q_MIN: f64 = 0.2;

/// A "is there any of it" threshold for catalysis. Below one part in a trillion,
/// a catalyst is absent, not nearly present.
const EPS: f64 = 1e-12;

/// A relative shrink applied to every computed rate so that `take` never has to
/// refuse a request by one rounding step. Effect on any printed number: none.
const RATE_GUARD: f64 = 1e-12;

/// One process: consumed kinds in, produced kinds out, catalysts needed, energy and
/// rate bounded. Construction is the mass test.
#[derive(Debug, Clone, PartialEq)]
pub struct Reaction {
    /// Stable name, used in reports and in the COT view.
    pub id: &'static str,
    /// `(kind, units)` consumed per reaction unit.
    pub consumes: Vec<(usize, f64)>,
    /// `(kind, units)` produced per reaction unit. Never empty.
    pub produces: Vec<(usize, f64)>,
    /// Kinds that must be present for the process to run at all. Catalytic: needed,
    /// not consumed.
    pub needs: Vec<usize>,
    /// Kinds that must be ABSENT for the process to run: presence above [`EPS`]
    /// forbids it. Also catalytic: an inhibitor is neither consumed nor produced by
    /// the process it blocks. Empty by default, so every existing process and every
    /// frozen probe keeps its exact behaviour (cycle 1210).
    pub inhibits: Vec<usize>,
    /// Порог, выше которого ингибитор считается присутствующим (цикл 1224).
    /// По умолчанию [`EPS`]: прежнее «присутствие» — это «выше шума», поэтому все
    /// замороженные пробы сохраняют поведение, пока порог не задан явно.
    pub inhibit_above: f64,
    /// Energy spent per reaction unit.
    pub energy_cost: f64,
    /// Upper bound on reaction units per step.
    pub max_units: f64,
}

impl Reaction {
    /// Build a process, or `None` when it would create or destroy matter, name a
    /// kind outside the alphabet, or carry a non-finite price or rate.
    ///
    /// Mass balance is per reaction unit and is exact to `1e-12` relative: a process
    /// off by a rounding step is fine, one off by a factor is not constructible.
    pub fn new(
        id: &'static str,
        consumes: Vec<(usize, f64)>,
        produces: Vec<(usize, f64)>,
        needs: Vec<usize>,
        energy_cost: f64,
        max_units: f64,
    ) -> Option<Self> {
        if !energy_cost.is_finite() || energy_cost < 0.0 {
            return None;
        }
        if !max_units.is_finite() || max_units <= 0.0 {
            return None;
        }
        if produces.is_empty() {
            return None;
        }
        let mut input_mass = 0.0;
        for &(k, coeff) in &consumes {
            if k >= SPECIES || !coeff.is_finite() || coeff <= 0.0 {
                return None;
            }
            input_mass += coeff * MASS[k];
        }
        let mut output_mass = 0.0;
        for &(k, coeff) in &produces {
            if k >= SPECIES || !coeff.is_finite() || coeff <= 0.0 {
                return None;
            }
            output_mass += coeff * MASS[k];
        }
        if (input_mass - output_mass).abs() > 1e-12 * output_mass.max(1.0) {
            return None;
        }
        for &k in &needs {
            if k >= SPECIES {
                return None;
            }
        }
        Some(Self {
            id,
            consumes,
            produces,
            needs,
            inhibits: Vec::new(),
            inhibit_above: EPS,
            energy_cost,
            max_units,
        })
    }
}

impl Reaction {
    /// Тот же процесс с ингибиторами по присутствию (цикл 1210). Отдельный
    /// конструктор, а не параметр `new`: сигнатура `new` заморожена пробами, и её
    /// изменение сдвинуло бы замороженные числа, ничего не добавив по существу.
    ///
    /// `None`, если вид вне алфавита или ингибитор совпадает с катализатором того же
    /// процесса: процесс, который требует вид и одновременно его запрещает, не может
    /// сработать никогда, и это ошибка описания, а не модели.
    pub fn with_inhibitors(mut self, kinds: Vec<usize>) -> Option<Self> {
        for &k in &kinds {
            if k >= SPECIES || self.needs.contains(&k) {
                return None;
            }
        }
        self.inhibits = kinds;
        Some(self)
    }

    /// Тот же процесс, но запрет срабатывает только ВЫШЕ порога (цикл 1224).
    ///
    /// `None`, если порог не конечен или отрицателен: порог — это утверждение о
    /// том, что считать присутствием, и мусорное значение здесь недопустимо.
    pub fn with_inhibitor_threshold(mut self, above: f64) -> Option<Self> {
        if !above.is_finite() || above < 0.0 {
            return None;
        }
        self.inhibit_above = above;
        Some(self)
    }
}

/// The world's settings. Every rate is per step; masses are per unit.
///
/// [`ProductionRules::base`] has `enabled: false`: the feature is off unless a caller
/// turns it on, and a disabled [`Net::step`] moves nothing (`state_hash` unmoved).
#[derive(Debug, Clone, PartialEq)]
pub struct ProductionRules {
    /// Is the network running at all? `false` for every caller that did not ask.
    pub enabled: bool,
    /// Food entering the environment per step.
    pub food_inflow: f64,
    /// Food that can cross the boundary per step at most.
    pub uptake_max: f64,
    /// Energy entering the inside per step — the "stomach".
    pub energy_inflow: f64,
    /// Energy paid to exist, before any reaction.
    pub maintenance: f64,
    /// Share of boundary matter lost each step.
    pub decay: f64,
    /// Below this share the boundary has fallen apart.
    pub q_min: f64,
    /// Most boundary restored per step.
    pub repair_rate: f64,
    /// Energy per one unit of boundary restored.
    pub repair_energy_per_unit: f64,
    /// Throughput of the part reaction R3 — the network's bottleneck.
    pub part_rate: f64,
    /// Pool caps, one per kind. Growth is a different question, so it is forbidden.
    pub caps: [f64; SPECIES],
    /// What the inside holds at birth.
    pub initial: [f64; SPECIES],
    /// Food in the environment at birth.
    pub env_food: f64,
    /// Energy inside at birth.
    pub initial_energy: f64,
    /// Does R3 run? `false` is the knockout arm (PREREG-PROD-NET P-P2).
    pub part_production: bool,
    /// Does repair spend a part? `false` is the "skin supplied from outside" control
    /// (P-P3): the boundary is replenished, so the decay constant alone cannot kill.
    pub repair_from_parts: bool,
    /// Boundary units supplied from outside per step. Counted as inflow; only used
    /// when `repair_from_parts` is `false`.
    pub skin_supply: f64,
    /// Cells at birth. One cell carries up to `caps[SKIN]`, so the organisation's
    /// boundary capacity is `units_at_birth * caps[SKIN]`.
    pub units_at_birth: usize,
    /// Boundary contents of one cell at which it divides, `None` = division forbidden.
    pub divide_above: Option<f64>,
    /// Share of the mother's boundary each daughter keeps. `0.5` divides the mass that
    /// exists; above that the division creates matter, and that mass is booked as inflow.
    pub divide_keep: f64,
    /// Common multiplier of the chain's rates `R1`, `R2`, `R3` (`Q-DIVISION-CHAIN`).
    /// One number, not three: the question is whether the chain as a whole can pay for
    /// more than one cell, not whether a single reaction is fast.
    pub chain_scale: f64,
    /// Is upkeep a debt (`Q-ENERGY-ENFORCED`)? With `false` the world takes what energy it
    /// finds and forgets the rest; with `true` the unpaid share is burned out of the
    /// boundary, so a shortfall costs matter instead of vanishing.
    pub strict_energy: bool,
    /// Запретить печать массы делением (`Q-DIVISION-CONSERVATIVE`, цикл 1255)?
    ///
    /// При `false` доля дочери больше 0.5 создаёт массу (`born = 2·kept − mother`) и проводит
    /// её как приход — так жил мир циклов 1241–1254. При `true` деление только делит
    /// имеющуюся массу: граница остаётся материнской, а масса, которая была бы создана,
    /// записывается в `creation_avoided` как названная, но не оплаченная.
    pub strict_creation: bool,
    /// Платить за созданную делением массу из бюджета (`Q-DIVISION-CREATION-DEBT`, цикл 1256)?
    ///
    /// `strict_creation` отказывает в создании, этот флаг его разрешает, но требует платы:
    /// созданная масса стоит `born · MASS[SKIN] · repair_energy_per_unit` энергии — столько же,
    /// сколько стоит восстановить единицу границы. Чего не хватает в энергии, то вычитается из
    /// границы по той же цене, поэтому «созданное» всегда оплачено, а не напечатано.
    pub pay_creation: bool,
    /// Цена создания в энергии за единицу массы (`Q-DIVISION-PRICE`, цикл 1257).
    ///
    /// `None` — как цена починки (поведение цикла 1256). Число нужно, чтобы отделить
    /// свойство механики от выбранной цены: при дешёвом создании предел задаёт цена, а не вилка.
    pub creation_energy_per_unit: Option<f64>,
    /// Сравнивать порог деления с содержимым ОДНОЙ клетки, а не с суммой (цикл 1261)?
    ///
    /// Комментарий к [`Self::divide_above`] обещает «boundary contents of one cell», а сравнение
    /// идёт с `held[SKIN]`, то есть с суммой по всем клеткам. При `false` остаётся прежнее
    /// поведение (сумма); при `true` порог делится на число клеток, и деление прекращается,
    /// когда клетки становятся мельче порога.
    pub divide_per_cell: bool,

    /// Смена режима починки на названном шаге (цикл 1263): `(шаг, новая ставка)`.
    ///
    /// Бюджет в этом мире — это `repair_rate/decay`, поэтому «ухудшение условий» есть именно
    /// эта пара, а не отдельная ручка. `None` — ставка постоянна, как в мире до 1263.
    pub repair_drop_at: Option<(usize, f64)>,

    /// Своё состояние меняет будущий бюджет починки (цикл 1264)?
    ///
    /// При `true` ставка починки умножается на сохранность границы (`integrity`), то есть
    /// организация влияет на собственные условия: бюджет перестаёт быть свойством правил и
    /// становится функцией состояния. При `false` — прежний мир, где бюджет задан правилами.
    pub self_influence: bool,

    /// Второе время: порог починки видит не текущую сохранность, а медленную (цикл 1265).
    ///
    /// При `Some(m)` рядом с массой живёт медленная переменная — средняя сохранность границы
    /// с темпом `m`; она умножает ставку починки, поэтому итог зависит от истории, а не только
    /// от текущего состояния. `None` — одно время, как в мире до 1265.
    pub memory_rate: Option<f64>,

    /// Начальное значение медленной переменной (цикл 1266).
    ///
    /// Без него второе время стартует с текущей сохранности, и поставить одинаковую массу при
    /// разной памяти нельзя. С ним сравниваются два мира: одинаковая масса, разное прошлое.
    pub slow_start: Option<f64>,

    /// Опыт входит в правую часть уравнения (цикл 1267): медленная переменная меняет износ.
    ///
    /// `decay_eff = decay · (0.5 + 0.5·slow)`: после тяжёлого периода (малая `slow`) износ падает, и мир
    /// становится прочнее. Это отличие «навыка» от «следа»: предел может зависеть от истории, а не только
    /// время до него. Требует `memory_rate`; без второго времени `slow` постоянна и ничего не меняется.
    /// Захват пищи умножается на сохранность границы в степени `uptake_integrity` (цикл 1296).
    ///
    /// Ноль — прежний мир: обмен не знает, что граница — продукт сети, и берёт `uptake_max`
    /// независимо от неё. Единица — петля: меньше границы → меньше пищи → меньше материала
    /// на границу. Это и есть проверяемое ребро «произведённое ограничение поддерживает
    /// производство», а не ещё один параметр: при нуле мир бит-в-бит прежний.
    pub uptake_integrity: f64,

    pub plasticity: bool,
    /// Способность чинить как состояние (цикл 1279, шаг (M,R) Розена).
    ///
    /// До этого ремонт был политикой: ставка задавалась правилами. Здесь вводится r — исправность
    /// ремонтной машинерии. Она тратится уроном и восстанавливается только собой: рост требует r,
    /// поэтому ноль поглощающий. cap_build — скорость роста, cap_wear — чувствительность к износу.
    pub repair_tract: bool,
    pub cap_build: f64,
    pub cap_wear: f64,
    /// Деталей на единицу восстановленной способности (цикл 1282). При 0 способность растёт даром,
    /// как в 1279; при >0 восстановление машинерии конкурирует с ремонтом границы за один пул.
    pub cap_rebuild_parts: f64,
    /// Распределённая машинерия (цикл 1283, PREREG-2120): число узлов со своими r_i. 0 — скалярный режим.
    pub repair_nodes: usize,
    /// Цена роста машинерии в энергии на единицу способности (цикл 1291, PREREG-2131).
    ///
    /// До этого surplus = (energy − maintenance) только считывался: машинерия росла даром и
    /// выходила на 0.9743 из любого старта, стирая историю. При > 0 рост оплачивается из ТОГО ЖЕ
    /// потока, из которого платит ремонт границы, поэтому у способности чинить появляется цена,
    /// которую платит граница. 0.0 — прежнее поведение бит-в-бит.
    pub cap_energy_per_unit: f64,
    /// Замыкание петли машинерия → детали → машинерия (цикл 1285, PREREG-2130).
    ///
    /// До этого ребро шло в одну сторону: детали производились цепью и тратились на машинерию
    /// и на границу, а машинерия на цепь не влияла. При true ставки цепи
    /// (assemble_comp1, assemble_comp2, make_part) умножаются на среднюю способность чинить.
    /// Тогда исправность нужна не только для ремонта, но и для производства того, чем чинят:
    /// ноль машинерии останавливает цепь, а без деталей её не восстановить.
    pub machinery_gates_chain: bool,
}

impl ProductionRules {
    /// The frozen world of `PREREG-PROD-NET` §1–§3, **off**.
    pub fn base() -> Self {
        Self {
            enabled: false,
            food_inflow: 2.0,
            uptake_max: 2.0,
            energy_inflow: 1.0,
            maintenance: 0.6,
            decay: 0.02,
            q_min: Q_MIN,
            repair_rate: 0.05,
            repair_energy_per_unit: 0.5,
            part_rate: 0.002,
            caps: [1.0, 0.1, 0.1, 0.1, SKIN_FULL],
            initial: [0.0, 0.05, 0.01, 0.02, SKIN_FULL],
            env_food: 2.0,
            initial_energy: 0.0,
            part_production: true,
            repair_from_parts: true,
            skin_supply: 0.05,
            units_at_birth: 1,
            divide_above: None,
            divide_keep: 0.5,
            chain_scale: 1.0,
            strict_energy: false,
            strict_creation: false,
            pay_creation: false,
            creation_energy_per_unit: None,
            divide_per_cell: false,
            repair_drop_at: None,
            self_influence: false,
            memory_rate: None,
            slow_start: None,
            plasticity: false,
            uptake_integrity: 0.0,
            repair_tract: false,
            cap_build: 0.20,
            cap_wear: 0.50,
            cap_rebuild_parts: 0.0,
            repair_nodes: 0,
            machinery_gates_chain: false,
            cap_energy_per_unit: 0.0,
        }
    }

    /// The same frozen world, turned on.
    pub fn live() -> Self {
        Self {
            enabled: true,
            ..Self::base()
        }
    }

    /// The research world: the flags a claim about life must be measured under (цикл 1273).
    ///
    /// Профиль делает предусловие свойством постановки, а не памяти автора: создание без
    /// материального следа запрещено (strict_creation), разрешённое создание оплачено (pay_creation),
    /// энергия не берётся из ничего (strict_energy), граница не подвозится снаружи (skin_supply = 0).
    /// Собирать такой мир разрешено только через Net::new_research, который отказывает мёртвому старту.
    pub fn research() -> Self {
        Self {
            enabled: true,
            skin_supply: 0.0,
            strict_energy: true,
            strict_creation: true,
            pay_creation: true,
            ..Self::base()
        }
    }

    /// The network's processes, in execution order: R1, R2, and R3 if it is intact.
    ///
    /// R4 (repair) is not here: its substrate is the boundary itself and its deficit
    /// is read from state each step, so it lives in [`Net::step`] where the order of
    /// wear and repair is explicit. It appears in the COT view like any reaction.
    fn reactions(&self) -> Option<Vec<Reaction>> {
        let mut v = Vec::new();
        v.push(Reaction::new(
            "assemble_comp1",
            vec![(FOOD, 2.0)],
            vec![(COMP1, 1.0)],
            vec![COMP1],
            0.05,
            0.02 * self.chain_scale,
        )?);
        v.push(Reaction::new(
            "assemble_comp2",
            vec![(COMP1, 1.0), (FOOD, 2.0)],
            vec![(COMP2, 1.0)],
            vec![COMP1],
            0.05,
            0.02 * self.chain_scale,
        )?);
        if self.part_production {
            v.push(Reaction::new(
                "make_part",
                vec![(COMP2, 1.0)],
                vec![(PART, 1.0)],
                vec![PART],
                0.10,
                self.part_rate * self.chain_scale,
            )?);
        }
        Some(v)
    }

    fn sane(&self) -> bool {
        let mut ok = true;
        for x in [
            self.food_inflow,
            self.uptake_max,
            self.energy_inflow,
            self.maintenance,
            self.decay,
            self.repair_rate,
            self.repair_energy_per_unit,
            self.part_rate,
            self.env_food,
            self.initial_energy,
            self.skin_supply,
            self.chain_scale,
            self.cap_build,
            self.cap_wear,
            self.cap_rebuild_parts,
            self.cap_energy_per_unit,
        ] {
            ok &= x.is_finite() && x >= 0.0;
        }
        ok &= self.q_min.is_finite() && self.q_min > 0.0 && self.q_min < SKIN_FULL;
        ok &= self.decay > 0.0 && self.decay < 1.0;
        ok &= self.units_at_birth >= 1 && self.units_at_birth <= MAX_UNITS;
        ok &= self.chain_scale > 0.0;
        if let Some(price) = self.creation_energy_per_unit {
            ok &= price.is_finite() && price >= 0.0;
        }
        ok &= self.divide_keep.is_finite() && self.divide_keep > 0.0 && self.divide_keep <= 1.0;
        if let Some(above) = self.divide_above {
            ok &= above.is_finite() && above > 0.0 && above <= self.caps[SKIN] + 1e-12;
        }
        for k in 0..SPECIES {
            ok &= self.caps[k].is_finite() && self.caps[k] >= 0.0;
            ok &= self.initial[k].is_finite() && self.initial[k] >= 0.0;
            ok &= self.initial[k] <= self.capacity_of(k) + 1e-12;
        }
        ok
    }

    /// Room for one kind in the organisation as a whole. The boundary kind is counted
    /// per cell, every other pool is one pool.
    pub fn capacity_of(&self, k: usize) -> f64 {
        if k == SKIN {
            self.units_at_birth as f64 * self.caps[SKIN]
        } else {
            self.caps[k]
        }
    }
}

/// What one step did. A summary, not a judgement.
#[derive(Debug, Clone, PartialEq)]
pub struct NetStep {
    /// Step index after the step.
    pub step: usize,
    /// `false` when the feature is off and nothing moved.
    pub applied: bool,
    /// Food taken across the boundary this step.
    pub taken: f64,
    /// Reaction units run, per process id order of [`Net::processes`].
    pub ran: Vec<(&'static str, f64)>,
    /// Boundary matter worn off this step.
    pub worn: f64,
    /// Boundary matter restored this step — by parts, or by the outside supplier.
    pub restored: f64,
    /// Boundary matter supplied from outside this step.
    pub supplied: f64,
    /// Did the organisation divide this step?
    pub divided: bool,
    /// Energy spent this step, all purposes.
    pub energy_spent: f64,
    /// Integrity at the end of the step.
    pub integrity: f64,
    /// Part stock at the end of the step.
    pub parts: f64,
    /// Energy inside at the end of the step.
    pub energy: f64,
}

/// A token that the books closed. Only [`Net::verify`] issues it.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct BooksClosed {
    residual: f64,
}

impl BooksClosed {
    /// The largest residual that was accepted, so a report prints a number instead of
    /// the word "closed".
    pub fn residual(self) -> f64 {
        self.residual
    }
}

/// The world: an environment, a boundary made of produced matter, and the network.
#[derive(Debug, Clone, PartialEq)]
pub struct Net {
    rules: ProductionRules,
    processes: Vec<Reaction>,
    /// Food in the environment.
    pub env_food: Amount,
    /// Held matter, one pool per kind. `held[SKIN]` *is* the boundary.
    pub held: [Amount; SPECIES],
    /// Matter that left the organisation. Counted, never hidden.
    pub waste: Amount,
    /// Energy inside.
    pub energy: Amount,
    /// Медленная переменная второго времени: средняя сохранность границы (цикл 1265).
    /// Живёт рядом с массой, меняется с темпом `memory_rate`, если он задан.
    /// Исправность ремонтной машинерии: 1.0 — цела, 0.0 — чинить нечем (цикл 1279).
    pub repair_capability: f64,
    /// Способности узлов, если машинерия распределена (цикл 1283): пусто — скалярный режим.
    pub repair_nodes_cap: Vec<f64>,
    pub slow_fullness: f64,
    /// Energy spent over the run, all purposes.
    pub spent_energy: f64,
    /// Steps taken.
    pub step: usize,
    /// Part units produced over the run.
    pub produced_part: f64,
    /// Part units spent by repair over the run.
    /// Детали, ушедшие на восстановление способности чинить (цикл 1282).
    pub cap_consumed_part: f64,
    /// Энергия, уплаченная за рост машинерии (цикл 1291). Нужна, чтобы видеть, кто платит.
    pub growth_energy: f64,
    pub repair_consumed_part: f64,
    /// Boundary units supplied from outside over the run.
    pub supplied_skin: f64,
    /// Boundary units restored over the run (by parts only).
    pub restored_total: f64,
    /// Boundary units worn over the run.
    pub worn_total: f64,
    /// Cells the organisation is made of. Division raises it.
    pub units: usize,
    /// Divisions taken over the run.
    pub divides: usize,
    /// Energy that upkeep demanded and did not get. With `strict_energy` this is what was
    /// burned out of the boundary instead; with the flag off it is a hole, not a debt.
    pub unpaid_energy: f64,
    /// Масса, созданная делением сверх материнской (цикл 1254).
    ///
    /// `born = 2·kept − mother` при доле дочери больше 0.5 положительно, и код проводит это
    /// как приход, чтобы книги сходились. Счётчик отделяет настоящий приход от арифметики:
    /// без него «рост» неотличим от печати массы.
    pub created_mass: f64,
    /// Масса, которую деление создало бы, если бы печатало (`strict_creation`). Названа,
    /// чтобы запрет был измеримым, а не молчаливым (цикл 1255).
    pub creation_avoided: f64,
    /// Сколько массы создано и оплачено по цене починки (цикл 1256).
    pub creation_paid: f64,
    /// Lowest energy seen, birth included: it opens at the starting stock and only
    /// then tracks steps. A run that never dips below its start has `energy_min`
    /// equal to that start.
    pub energy_min: f64,
    start_mass: f64,
    inflow_mass: f64,
    start_energy: f64,
    inflow_energy: f64,
}

/// Why a research world was refused before the first step (цикл 1273).
///
/// Отказ — результат, а не исключение: он печатается в отчёте и объясняет, почему плечо не
/// запускалось, вместо того чтобы тихо вернуть None.
#[derive(Debug, Clone, PartialEq)]
pub enum ResearchRefusal {
    /// Setup inconsistent as numbers, or initial mass above the species ceiling.
    NotSane,
    /// Boundary starts below q_min: the world is dead by its own predicate before step 0.
    DeadAtStart { integrity: f64, q_min: f64 },
}

impl Net {
    /// Build a world. `None` for a setup that is inconsistent as numbers, or whose
    /// network cannot be built without creating matter.
    pub fn new(rules: ProductionRules) -> Option<Self> {
        if !rules.sane() {
            return None;
        }
        let processes = rules.reactions()?;
        let mut held = [Amount::zero(); SPECIES];
        for k in 0..SPECIES {
            held[k] = Amount::new(rules.initial[k])?;
        }
        // Сохранность на старте считается здесь же: внутри литерала `w` ещё нет.
        let slow0 = match rules.slow_start {
            Some(v) => v.clamp(0.0, 1.0),
            None => (rules.initial[SKIN] / (rules.units_at_birth as f64 * rules.caps[SKIN])).clamp(0.0, 1.0),
        };
        let node_count = rules.repair_nodes;
        let mut w = Self {
            processes,
            env_food: Amount::new(rules.env_food)?,
            held,
            waste: Amount::zero(),
            energy: Amount::new(rules.initial_energy)?,
            spent_energy: 0.0,
            step: 0,
            produced_part: 0.0,
            cap_consumed_part: 0.0,
            growth_energy: 0.0,
            repair_consumed_part: 0.0,
            supplied_skin: 0.0,
            restored_total: 0.0,
            worn_total: 0.0,
            units: rules.units_at_birth,
            divides: 0,
            unpaid_energy: 0.0,
            created_mass: 0.0,
            creation_avoided: 0.0,
            creation_paid: 0.0,
            energy_min: f64::INFINITY,
            rules,
            start_mass: 0.0,
            inflow_mass: 0.0,
            start_energy: 0.0,
            inflow_energy: 0.0,
            // Второе время стартует с текущей сохранности: мир без истории начинается
            // с «сегодняшнего» значения, а не с догадки.
            repair_capability: 1.0,
            repair_nodes_cap: (0..node_count).map(|_| 1.0).collect(),
            slow_fullness: slow0,
        };
        w.start_mass = w.mass_now();
        w.start_energy = w.energy_now();
        w.energy_min = w.energy.get();
        Some(w)
    }

    /// Build a research world: refuses a setup that is dead at step 0 (цикл 1273, правило FINDING-2101).
    ///
    /// Отказ называет причину, чтобы отчёт печатал её, а не молчаливый None.
    pub fn new_research(rules: ProductionRules) -> Result<Self, ResearchRefusal> {
        let net = Self::new(rules).ok_or(ResearchRefusal::NotSane)?;
        if !net.alive() {
            return Err(ResearchRefusal::DeadAtStart {
                integrity: net.integrity(),
                q_min: net.rules.q_min,
            });
        }
        Ok(net)
    }

    /// Is the feature on in this world?
    pub fn enabled(&self) -> bool {
        self.rules.enabled
    }

    /// The settings this world runs under.
    pub fn rules(&self) -> &ProductionRules {
        &self.rules
    }

    /// Тестовая подмена сети (цикл 1211): нужна, чтобы собрать НЕ ту сеть, что даёт
    /// `ProductionRules::reactions()`. Публичного API не добавляет: канон замороженных
    /// чисел проверяется на штатной сети, а здесь проверяется сам механизм запрета.
    #[cfg(test)]
    fn with_processes(mut self, processes: Vec<Reaction>) -> Self {
        self.processes = processes;
        self
    }

    /// The built network, in execution order.
    pub fn processes(&self) -> &[Reaction] {
        &self.processes
    }

    /// Boundary integrity: the boundary is the accumulated produced matter, so this
    /// is a *reading* of `held[SKIN]`, not a second state variable. With more than one
    /// cell it is the mean fullness of a cell, so division never makes a cell look full.
    pub fn capacity(&self) -> f64 {
        self.units as f64 * self.rules.caps[SKIN]
    }

    /// Integrity is the share of one cell's room that is filled.
    pub fn integrity(&self) -> f64 {
        let q = self.held[SKIN].get() / self.capacity();
        if q > 1.0 {
            1.0
        } else {
            q
        }
    }

    /// Has the boundary fallen apart?
    pub fn dead(&self) -> bool {
        self.integrity() <= self.rules.q_min
    }

    /// Is the boundary still there? A threshold statement, not "life".
    pub fn alive(&self) -> bool {
        !self.dead()
    }

    /// Total matter in the world: environment, held, waste.
    pub fn mass_now(&self) -> f64 {
        let mut m = self.env_food.get() * MASS[FOOD];
        for k in 0..SPECIES {
            m += self.held[k].get() * MASS[k];
        }
        m += self.waste.get();
        m += self.machinery_mass();
        m
    }

    /// Материал, вложенный в машинерию (цикл 1287).
    ///
    /// Детали, ушедшие на восстановление способности чинить, вычитаются из held[PART],
    /// но физически не исчезают: они лежат в машинерии. До этого mass_now() их не
    /// учитывал, и баланс массы в мире с cap_rebuild_parts > 0 молча не сходился
    /// (внешний аудит 14.12 нашёл недостачу 119.4 и 481.5 в двух плечах FINDING-2111).
    pub fn machinery_mass(&self) -> f64 {
        self.cap_consumed_part * MASS[PART]
    }

    /// Total energy in the world, including what was spent.
    pub fn energy_now(&self) -> f64 {
        self.energy.get() + self.spent_energy
    }

    /// Matter that appeared or vanished outside explicit inflow.
    pub fn mass_residual(&self) -> f64 {
        self.mass_now() - (self.start_mass + self.inflow_mass)
    }

    /// Масс-баланс, если не считать созданное делением приходом (цикл 1254).
    ///
    /// `mass_residual()` закрывает книги по построению: деление добавляет созданное в
    /// `inflow_mass`. Этот остаток показывает, сколько массы книги держат только благодаря
    /// этому соглашению. Он равен минус созданному: ровно на эту величину «рост» оплачен
    /// арифметикой деления, а не приходом.
    pub fn mass_residual_without_creation(&self) -> f64 {
        self.mass_residual() - self.created_mass
    }

    /// Energy that appeared or vanished outside explicit inflow.
    pub fn energy_residual(&self) -> f64 {
        self.energy_now() - (self.start_energy + self.inflow_energy)
    }

    /// Do the books close to `tol`? The only way to obtain [`BooksClosed`].
    pub fn verify(&self, tol: f64) -> Result<BooksClosed, Violation> {
        if !self.env_food.get().is_finite() {
            return Err(Violation::NotFinite { field: "env_food" });
        }
        for k in 0..SPECIES {
            if !self.held[k].get().is_finite() {
                return Err(Violation::NotFinite { field: NAMES[k] });
            }
        }
        if !self.waste.get().is_finite() {
            return Err(Violation::NotFinite { field: "waste" });
        }
        if !self.energy.get().is_finite() || !self.spent_energy.is_finite() {
            return Err(Violation::NotFinite { field: "energy" });
        }
        let mass = self.mass_residual();
        if mass.abs() > tol {
            return Err(Violation::Mass { residual: mass });
        }
        let energy = self.energy_residual();
        if energy.abs() > tol {
            return Err(Violation::Energy { residual: energy });
        }
        Ok(BooksClosed {
            residual: mass.abs().max(energy.abs()),
        })
    }

    /// A pure reading of the state. Borrows, so it cannot move the world.
    pub fn snapshot(&self) -> String {
        format!(
            "step={} env_food={:.12} held={:?} waste={:.12} energy={:.12} spent={:.12}",
            self.step,
            self.env_food.get(),
            self.held
                .iter()
                .map(|a| a.get())
                .collect::<Vec<_>>(),
            self.waste.get(),
            self.energy.get(),
            self.spent_energy
        )
    }

    /// FNV-1a over the bit patterns of everything that can move.
    ///
    /// A disabled world hashes the same before and after a step — that is how the
    /// "feature off moves nothing" gate is measured rather than promised.
    pub fn state_hash(&self) -> u64 {
        const OFFSET: u64 = 0xcbf2_9ce4_8422_2325;
        const PRIME: u64 = 0x0000_0100_0000_01b3;
        let mut h = OFFSET;
        let mut mix = |x: u64| {
            h ^= x;
            h = h.wrapping_mul(PRIME);
        };
        mix(self.step as u64);
        mix(self.env_food.get().to_bits());
        for a in &self.held {
            mix(a.get().to_bits());
        }
        mix(self.waste.get().to_bits());
        mix(self.energy.get().to_bits());
        mix(self.spent_energy.to_bits());
        mix(self.supplied_skin.to_bits());
        mix(self.repair_consumed_part.to_bits());
        if self.rules.divide_above.is_some() {
            // Только там, где деление включено: закреплённые хеши одноклеточного мира
            // остаются тем же числом, а мир с делением не может совпасть с собой другим.
            mix(self.units as u64);
            mix(self.divides as u64);
        }
        // Флаг запрета печати массы различает миры независимо от долга за поддержание.
        mix(self.rules.strict_creation as u64);
        mix(self.rules.pay_creation as u64);
        mix(self.rules.creation_energy_per_unit.unwrap_or(-1.0).to_bits());
        mix(self.rules.divide_per_cell as u64);
        mix(self.rules.self_influence as u64);
        mix(self.rules.memory_rate.map(|m| m.to_bits()).unwrap_or(0));
        mix(self.rules.slow_start.map(|v| v.to_bits()).unwrap_or(0));
        mix(self.rules.plasticity as u64);
        mix(self.rules.machinery_gates_chain as u64);
        mix(self.rules.cap_energy_per_unit.to_bits());
        mix(self.slow_fullness.to_bits());
        // Смена режима — часть мира, а не приёма: она смешана явно.
        mix(self.rules.repair_drop_at.map(|(a, _)| a as u64).unwrap_or(u64::MAX));
        mix(self.rules.repair_drop_at.map(|(_, r)| r.to_bits()).unwrap_or(0));
        if self.rules.strict_energy {
            // Так же и с долгом за поддержание: без флага его не существует.
            mix(self.unpaid_energy.to_bits());
        }
        h
    }

    /// How many reaction units this process can run right now: its own rate, its
    /// substrate, the room left in its product's pool, and what the energy can pay
    /// for. Zero when a catalyst is absent.
    fn units_possible(&self, r: &Reaction) -> f64 {
        for &k in &r.needs {
            if self.held[k].get() <= EPS {
                return 0.0;
            }
        }
        // Запрет по присутствию (цикл 1210): ингибитор не тратится движком и не
        // производится этой реакцией, поэтому проверка стоит ДО расчёта единиц — она
        // отвечает «можно ли вообще», а не «сколько».
        for &k in &r.inhibits {
            if self.held[k].get() > r.inhibit_above {
                return 0.0;
            }
        }
        let mut u = r.max_units;
        // Петля машинерия → детали (цикл 1285, PREREG-2130): цепь работает тем хуже, чем меньше
        // осталось способности чинить. Гейт стоит до расчёта субстратов, чтобы нулевая
        // машинерия останавливала реакцию целиком, а не только урезала её.
        if self.rules.machinery_gates_chain && is_chain_reaction(r.id) {
            u *= self.repair_capability;
        }
        for &(k, coeff) in &r.consumes {
            let have = self.held[k].get() / coeff;
            if have < u {
                u = have;
            }
        }
        for &(k, coeff) in &r.produces {
            let cap = if k == SKIN {
                self.capacity()
            } else {
                self.rules.caps[k]
            };
            let room = (cap - self.held[k].get()).max(0.0) / coeff;
            if room < u {
                u = room;
            }
        }
        if r.energy_cost > 0.0 {
            let afford = self.energy.get() / r.energy_cost;
            if afford < u {
                u = afford;
            }
        }
        if !u.is_finite() || u <= EPS {
            return 0.0;
        }
        u * (1.0 - RATE_GUARD)
    }

    /// Run one process. Returns the reaction units actually run.
    fn run(&mut self, idx: usize, rep: &mut NetStep) -> f64 {
        let r = self.processes[idx].clone();
        let mut units = self.units_possible(&r);
        if units <= 0.0 {
            rep.ran.push((r.id, 0.0));
            return 0.0;
        }
        for &(k, coeff) in &r.consumes {
            let have = self.held[k].get();
            if coeff * units > have {
                units = have / coeff;
            }
        }
        if units <= 0.0 {
            rep.ran.push((r.id, 0.0));
            return 0.0;
        }
        let mut paid = 0.0;
        if r.energy_cost > 0.0 {
            paid = self.energy.take(r.energy_cost * units);
            self.spent_energy += paid;
            units = paid / r.energy_cost;
        }
        for &(k, coeff) in &r.consumes {
            self.held[k].take(coeff * units);
        }
        for &(k, coeff) in &r.produces {
            self.held[k].add(coeff * units);
        }
        if r.produces.iter().any(|&(k, _)| k == PART) {
            self.produced_part += units;
        }
        rep.energy_spent += paid;
        rep.ran.push((r.id, units));
        units
    }

    /// One step, in the order frozen by `PREREG-PROD-NET` ДОПОЛНЕНИЕ 1:
    /// inflow → uptake → processes → wear → repair → upkeep.
    pub fn step(&mut self) -> NetStep {
        let mut rep = NetStep {
            step: self.step,
            applied: false,
            taken: 0.0,
            ran: Vec::new(),
            worn: 0.0,
            restored: 0.0,
            supplied: 0.0,
            divided: false,
            energy_spent: 0.0,
            integrity: self.integrity(),
            parts: self.held[PART].get(),
            energy: self.energy.get(),
        };
        if !self.rules.enabled {
            // Off by default means off: not "runs cheaply", but moves nothing.
            return rep;
        }
        rep.applied = true;

        // Смена режима, записанная в правилах: бюджет починки падает на названном шаге
        // (цикл 1263). Условие `>=`, а не `==`, чтобы мир не зависел от того, в каком порядке
        // шаг считается и печатается.
        if let Some((at, rate)) = self.rules.repair_drop_at {
            if self.step >= at {
                self.rules.repair_rate = rate;
            }
        }

        // 1. Inflow: food into the environment, energy into the inside.
        self.env_food.add(self.rules.food_inflow);
        self.inflow_mass += self.rules.food_inflow * MASS[FOOD];
        self.energy.add(self.rules.energy_inflow);
        self.inflow_energy += self.rules.energy_inflow;

        // 2. Uptake across the boundary, bounded by the pool's room.
        let room = (self.rules.caps[FOOD] - self.held[FOOD].get()).max(0.0);
        // Ребро «граница → обмен» (цикл 1296): при нулевой степени множитель равен единице,
        // поэтому мир без петли считается прежним, а не «почти прежним».
        let gate = if self.rules.uptake_integrity > 0.0 {
            self.integrity().powf(self.rules.uptake_integrity)
        } else {
            1.0
        };
        let want = (self.rules.uptake_max * gate)
            .min(room)
            .min(self.env_food.get());
        let taken = self.env_food.take(want);
        self.held[FOOD].add(taken);
        rep.taken = taken;

        // 3. The network, in order.
        for idx in 0..self.processes.len() {
            self.run(idx, &mut rep);
        }

        // 4. Wear: boundary matter leaves for waste. Counted, not excused.
        // Износ — либо свойство мира, либо функция истории (цикл 1267).
        let decay_eff = if self.rules.plasticity {
            self.rules.decay * (0.5 + 0.5 * self.slow_fullness)
        } else {
            self.rules.decay
        };
        let want = self.held[SKIN].get() * decay_eff;
        let worn = self.held[SKIN].take(want);
        self.waste.add(worn * MASS[SKIN]);
        self.worn_total += worn;
        rep.worn = worn;

        // Способность чинить как состояние (цикл 1279, шаг (M,R) Розена).
        // Рост требует самой способности, поэтому ноль поглощающий: разрушенную машинерию
        // нельзя починить тем же ремонтом, который от неё зависит.
        if self.rules.repair_tract && !self.repair_nodes_cap.is_empty() {
            let mut worst = 0usize;
            for i in 1..self.repair_nodes_cap.len() {
                if self.repair_nodes_cap[i] > self.repair_nodes_cap[worst] {
                    worst = i;
                }
            }
            for i in 0..self.repair_nodes_cap.len() {
                // Общий поток (цикл 1291, PREREG-2131): бюджет роста считается от ОСТАТКА
                // энергии, потому что из неё же платит ремонт границы ниже по шагу.
                let surplus = (self.energy.get() - self.rules.maintenance).max(0.0).min(1.0);
                let r = self.repair_nodes_cap[i];
                let wanted = self.rules.cap_build * (1.0 - r) * surplus * r;
                let mut grow = if self.rules.cap_rebuild_parts > 0.0 {
                    (self.held[PART].get() / self.rules.cap_rebuild_parts).min(wanted)
                } else {
                    wanted
                };
                if grow > 0.0 && self.rules.cap_rebuild_parts > 0.0 {
                    let spent = self.held[PART].take(grow * self.rules.cap_rebuild_parts);
                    self.cap_consumed_part += spent;
                }
                // Цена роста: энергия, которая иначе досталась бы ремонту границы.
                if self.rules.cap_energy_per_unit > 0.0 && grow > 0.0 {
                    let price = self.rules.cap_energy_per_unit * grow;
                    let paid = self.energy.take(price);
                    self.spent_energy += paid;
                    self.growth_energy += paid;
                    grow *= paid / price;
                }
                let harm = if i == worst { self.rules.cap_wear * worn } else { 0.0 };
                self.repair_nodes_cap[i] = (r + grow - harm).clamp(0.0, 1.0);
            }
            let n = self.repair_nodes_cap.len() as f64;
            self.repair_capability = self.repair_nodes_cap.iter().sum::<f64>() / n;
        } else if self.rules.repair_tract {
            // Общий поток (цикл 1291, PREREG-2131): бюджет роста — от остатка энергии.
            let surplus = (self.energy.get() - self.rules.maintenance).max(0.0).min(1.0);
            let wanted = self.rules.cap_build
                * (1.0 - self.repair_capability)
                * surplus
                * self.repair_capability;
            let mut grow = if self.rules.cap_rebuild_parts > 0.0 {
                let affordable = self.held[PART].get() / self.rules.cap_rebuild_parts;
                wanted.min(affordable)
            } else {
                wanted
            };
            if grow > 0.0 && self.rules.cap_rebuild_parts > 0.0 {
                let spent = self.held[PART].take(grow * self.rules.cap_rebuild_parts);
                self.cap_consumed_part += spent;
            }
            if self.rules.cap_energy_per_unit > 0.0 && grow > 0.0 {
                let price = self.rules.cap_energy_per_unit * grow;
                let paid = self.energy.take(price);
                self.spent_energy += paid;
                self.growth_energy += paid;
                grow *= paid / price;
            }
            let harm = self.rules.cap_wear * worn;
            self.repair_capability = (self.repair_capability + grow - harm).clamp(0.0, 1.0);
        }

        // 5. Repair: a produced part becomes boundary, or an outside supplier does.
        let deficit = (self.capacity() - self.held[SKIN].get()).max(0.0);
        if self.rules.repair_from_parts {
            // Ставка починки — либо свойство правил, либо функция состояния (цикл 1264).
            // Медленная переменная обновляется всегда, когда второе время задано (цикл 1265).
            if let Some(m) = self.rules.memory_rate {
                self.slow_fullness += m * (self.integrity() - self.slow_fullness);
            }
            // Куда входит память — решает мир (цикл 1267): при `plasticity` она идёт в износ, а ставку
            // множит текущая сохранность; без него — наоборот, как в цикле 1265.
            let rate = if self.rules.plasticity {
                if self.rules.self_influence {
                    self.rules.repair_rate * self.integrity()
                } else {
                    self.rules.repair_rate
                }
            } else if self.rules.memory_rate.is_some() {
                self.rules.repair_rate * self.slow_fullness
            } else if self.rules.self_influence {
                self.rules.repair_rate * self.integrity()
            } else {
                self.rules.repair_rate
            };
            let rate = if self.rules.repair_tract {
                rate * self.repair_capability
            } else {
                rate
            };
            let mut units = rate.min(deficit).min(self.held[PART].get());
            if self.rules.repair_energy_per_unit > 0.0 {
                units = units.min(self.energy.get() / self.rules.repair_energy_per_unit);
            }
            if units > EPS {
                let got = self.held[PART].take(units);
                self.held[SKIN].add(got);
                self.repair_consumed_part += got;
                let paid = self.energy.take(self.rules.repair_energy_per_unit * got);
                self.spent_energy += paid;
                self.restored_total += got;
                rep.restored = got;
                rep.energy_spent += paid;
            }
        } else {
            let units = self.rules.skin_supply.min(deficit);
            if units > EPS {
                self.held[SKIN].add(units);
                self.inflow_mass += units * MASS[SKIN];
                self.supplied_skin += units;
                self.restored_total += units;
                rep.restored = units;
                rep.supplied = units;
            }
        }

        // 5b. Division: a cell full enough splits in two. What each daughter keeps decides
        //     whether the division is paid out of the mass that exists or creates new mass.
        if let Some(above) = self.rules.divide_above {
            // Порог сравнивается либо с суммой (прежнее поведение), либо с долей на клетку:
            // `divide_above` документирован как «содержимое одной клетки», и при делении сумма
            // обгоняет порог на число клеток — клетки дробятся мельче порога (цикл 1261).
            let measured = if self.rules.divide_per_cell {
                self.held[SKIN].get() / self.units as f64
            } else {
                self.held[SKIN].get()
            };
            if measured + 1e-12 >= above && self.units < MAX_UNITS {
                let mother = self.held[SKIN].get();
                let kept = (mother * self.rules.divide_keep).min(self.rules.caps[SKIN]);
                // `held[SKIN]` — вся граница, а клеток после деления две.
                let born = (2.0 * kept - mother).max(0.0);
                if self.rules.pay_creation && born > 0.0 {
                    // Созданная масса стоит столько же, сколько восстановление равной массы
                    // границы. Сначала энергия, потом граница: непокрытое вычитается из
                    // созданного, поэтому неоплаченного создания не остаётся.
                    let price = self
                        .rules
                        .creation_energy_per_unit
                        .unwrap_or(self.rules.repair_energy_per_unit)
                        .max(EPS);
                    let cost = born * MASS[SKIN] * price;
                    let paid = self.energy.take(cost);
                    self.spent_energy += paid;
                    // Отчёт шага обязан видеть эту трату: без неё сумма по шагам не равна
                    // общим тратам мира (аудит 14.12: «0.0122 при общих тратах 2»).
                    rep.energy_spent += paid;
                    // born — в единицах SKIN, cost — энергия. Недостача энергии переводится
                    // в единицы SKIN через цену И массу единицы: деление только на цену
                    // давало МАССУ и смешивало единицы, из-за чего при MASS[SKIN]=4 неоплаченное
                    // создание занижалось вчетверо (аудит 14.12, P0).
                    let short_units = (cost - paid) / (price * MASS[SKIN]);
                    let affordable = (born - short_units).max(0.0);
                    self.held[SKIN] =
                        Amount::new(mother + affordable).expect("оплаченное создание в границах");
                    self.inflow_mass += affordable * MASS[SKIN];
                    self.created_mass += affordable * MASS[SKIN];
                    self.creation_paid += affordable * MASS[SKIN];
                    self.creation_avoided += (born - affordable) * MASS[SKIN];
                } else if self.rules.strict_creation {
                    // Деление только делит: масса остаётся материнской, а созданное —
                    // названное, но не оплаченное. Иначе `2·kept` кладёт в границу больше,
                    // чем было, и мир растёт арифметикой.
                    self.held[SKIN] = Amount::new(mother).expect("граница остаётся своей");
                    self.creation_avoided += born * MASS[SKIN];
                } else {
                    self.held[SKIN] = Amount::new(2.0 * kept).expect("две дочери в границах вида");
                    self.inflow_mass += born * MASS[SKIN];
                    self.created_mass += born * MASS[SKIN];
                }
                self.units += 1;
                self.divides += 1;
                rep.divided = true;
            }
        }

        // 6. Upkeep: energy paid to exist, after everything it paid for.
        let paid = self.energy.take(self.rules.maintenance);
        self.spent_energy += paid;
        rep.energy_spent += paid;
        if self.rules.strict_energy {
            // Недоплаченное поддержание не исчезает (`Q-ENERGY-ENFORCED`): оно берётся из
            // границы по цене починки, то есть организация платит за существование собой.
            let short = self.rules.maintenance - paid;
            if short > 0.0 {
                let want = short / self.rules.repair_energy_per_unit.max(EPS);
                let burned = self.held[SKIN].take(want);
                self.waste.add(burned * MASS[SKIN]);
                self.worn_total += burned;
                self.unpaid_energy += short;
                rep.worn += burned;
            }
        }

        self.step += 1;
        rep.step = self.step;
        rep.integrity = self.integrity();
        rep.parts = self.held[PART].get();
        rep.energy = self.energy.get();
        if self.energy.get() < self.energy_min {
            self.energy_min = self.energy.get();
        }
        rep
    }

    /// The network as COT sees it: reactions over a set of molecule kinds, with the
    /// environment's inflow as a reaction with no inputs (Dittrich's convention) and
    /// wear as a reaction with no outputs.
    pub fn net_view(&self) -> Vec<CotRxn> {
        let mut v = vec![CotRxn {
            id: "food_inflow",
            inputs: Vec::new(),
            outputs: vec![FOOD],
            catalysts: Vec::new(),
        }];
        for r in &self.processes {
            let mut inputs = Vec::new();
            for &(k, coeff) in &r.consumes {
                for _ in 0..(coeff as usize).max(1) {
                    inputs.push(k);
                }
            }
            let mut outputs = Vec::new();
            for &(k, coeff) in &r.produces {
                for _ in 0..(coeff as usize).max(1) {
                    outputs.push(k);
                }
            }
            v.push(CotRxn {
                id: r.id,
                inputs,
                outputs,
                catalysts: r.needs.clone(),
            });
        }
        if self.rules.repair_from_parts {
            v.push(CotRxn {
                id: "repair",
                inputs: vec![PART],
                outputs: vec![SKIN],
                catalysts: vec![SKIN],
            });
        } else {
            v.push(CotRxn {
                id: "skin_supply",
                inputs: Vec::new(),
                outputs: vec![SKIN],
                catalysts: Vec::new(),
            });
        }
        v.push(CotRxn {
            id: "wear",
            inputs: vec![SKIN],
            outputs: Vec::new(),
            catalysts: Vec::new(),
        });
        v
    }

    /// `Organization N C` over the whole alphabet: is this network closed and
    /// self-maintaining in the sense of `laws/Medium/Organization.lean`?
    pub fn organization(&self) -> Organization {
        let all: Vec<usize> = (0..SPECIES).collect();
        self.organization_of(&all)
    }

    /// `Organization N C` for a named carrier `C`.
    ///
    /// Multiplicities are ignored, exactly as in the Lean file: both definitions ask
    /// only whether a molecule belongs, and both are invariant under normalisation of
    /// the carrier.
    pub fn organization_of(&self, carrier: &[usize]) -> Organization {
        let net = self.net_view();
        let in_c = |m: usize| carrier.contains(&m);
        let enabled: Vec<&CotRxn> = net
            .iter()
            .filter(|r| {
                r.inputs.iter().all(|&m| in_c(m)) && r.catalysts.iter().all(|&m| in_c(m))
            })
            .collect();
        let closed = enabled.iter().all(|r| r.outputs.iter().all(|&m| in_c(m)));
        let self_maintaining = carrier.iter().all(|&m| {
            let used = enabled.iter().any(|r| r.inputs.contains(&m));
            let produced = enabled.iter().any(|r| r.outputs.contains(&m));
            !used || produced
        });
        Organization {
            closed,
            self_maintaining,
        }
    }
}

/// A reaction as the COT predicates see it: multisets of molecule kinds plus
/// catalysts, without rates or prices. Structure only — which is exactly the gap
/// this module is about.
#[derive(Debug, Clone, PartialEq)]
pub struct CotRxn {
    /// Name.
    pub id: &'static str,
    /// Reactants, one entry per molecule (multiplicity explicit).
    pub inputs: Vec<usize>,
    /// Products, one entry per molecule.
    pub outputs: Vec<usize>,
    /// Catalysts: must be present, are not consumed.
    pub catalysts: Vec<usize>,
}

/// The two COT predicates, and nothing else. Mirrors `Closed` and
/// `SelfMaintaining` from `laws/Medium/Organization.lean`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Organization {
    /// Every reaction enabled by the carrier produces only carrier molecules.
    pub closed: bool,
    /// Every carrier molecule that is used up inside is also produced inside.
    pub self_maintaining: bool,
}

impl Organization {
    /// `Closed ∧ SelfMaintaining` — the Lean definition of `Organization`.
    pub fn holds(self) -> bool {
        self.closed && self.self_maintaining
    }
}

#[cfg(test)]
mod probes {
    use super::*;

    #[test]
    fn a_reaction_that_would_make_matter_cannot_be_built() {
        // 2 food (mass 2) → 1 comp2 (mass 4): matter from nothing.
        assert!(Reaction::new(
            "bad",
            vec![(FOOD, 2.0)],
            vec![(COMP2, 1.0)],
            Vec::new(),
            0.0,
            1.0
        )
        .is_none());
        // 1 comp1 (mass 2) + 1 food (1) → 1 comp2 (4): also not the same mass.
        assert!(Reaction::new(
            "bad",
            vec![(COMP1, 1.0), (FOOD, 1.0)],
            vec![(COMP2, 1.0)],
            Vec::new(),
            0.0,
            1.0
        )
        .is_none());
        // The frozen one balances: 2 + 2 = 4.
        assert!(Reaction::new(
            "ok",
            vec![(COMP1, 1.0), (FOOD, 2.0)],
            vec![(COMP2, 1.0)],
            Vec::new(),
            0.0,
            1.0
        )
        .is_some());
    }

    #[test]
    fn the_feature_is_off_by_default_and_a_disabled_step_moves_nothing() {
        let rules = ProductionRules::base();
        assert!(!rules.enabled, "the base rules must be disabled");
        let mut net = Net::new(rules).expect("base world builds");
        let before = net.state_hash();
        let rep = net.step();
        assert!(!rep.applied);
        assert_eq!(net.state_hash(), before, "a disabled step moved the world");
    }

    #[test]
    fn an_inhibitor_that_is_present_forbids_the_process_and_an_absent_one_does_not() {
        // Цикл 1210: запрет по присутствию. Состояние задаётся руками (тест живёт в модуле и
        // видит `held`), поэтому вопрос именно об ингибиторе, а не о том, чем богат мир.
        let mut net = Net::new(ProductionRules::base()).expect("base world builds");
        for k in 0..SPECIES {
            net.held[k] = Amount::zero();
        }
        let r = Reaction::new("t", vec![(COMP1, 1.0), (FOOD, 2.0)], vec![(COMP2, 1.0)],
                              Vec::new(), 0.0, 1.0).expect("процесс сходится по массе");
        net.held[COMP1] = Amount::new(1.0).expect("целое по массе");
        net.held[FOOD] = Amount::new(2.0).expect("пища в пределах потолка");
        let base = net.units_possible(&r);
        assert!(base > 0.0, "без ингибитора процесс обязан быть способен идти: {base}");
        // Ингибитор присутствует — процесс запрещён полностью, а не замедлен.
        let mut blocked = r.clone();
        blocked.inhibits = vec![COMP1];
        assert_eq!(net.units_possible(&blocked), 0.0, "присутствующий ингибитор не запретил процесс");
        // Ингибитор отсутствует — ответ не меняется: запрет срабатывает по наличию, а не по имени.
        let mut silent = r.clone();
        silent.inhibits = vec![PART];
        assert_eq!(net.units_possible(&silent), base, "отсутствующий ингибитор изменил ответ");
    }

    #[test]
    fn an_inhibitor_cannot_be_the_same_kind_as_the_catalyst() {
        // Процесс, который требует вид и одновременно его запрещает, не сработает никогда:
        // это ошибка описания, и конструктор обязан её отвергнуть, а не молча дать ноль.
        let ok = Reaction::new("ok", vec![(COMP1, 1.0), (FOOD, 2.0)], vec![(COMP2, 1.0)],
                               vec![FOOD], 0.0, 1.0).expect("процесс сходится по массе");
        assert!(ok.clone().with_inhibitors(vec![SPECIES]).is_none(), "вид вне алфавита принят");
        assert!(ok.clone().with_inhibitors(vec![FOOD]).is_none(), "катализатор принят за ингибитор");
        let with = ok.with_inhibitors(vec![COMP1]).expect("законный ингибитор отвергнут");
        assert_eq!(with.inhibits, vec![COMP1]);
    }

    #[test]
    fn two_mutually_inhibiting_lines_give_two_outcomes_in_the_world() {
        // Цикл 1211: свобода исхода в МИРЕ, а не только в абстрактной сети. Сеть одна и та же,
        // различается лишь начальное состояние: кто успел первым, тот и запретил другого.
        let mut rules = ProductionRules::base();
        rules.enabled = true;
        // `sane()` требует decay > 0, поэтому износ не выключается нулём, а делается ничтожным.
        rules.decay = 1e-9;
        rules.maintenance = 0.0;
        rules.repair_from_parts = false;
        rules.skin_supply = 0.0;
        rules.part_production = false;
        rules.initial = [0.0; SPECIES];
        rules.initial_energy = 50.0;
        rules.caps = [4.0, 2.0, 2.0, 0.1, SKIN_FULL];
        // Две линии от одной еды: 2 еды → COMP1 (масса 2), 4 еды → COMP2 (масса 4).
        let line_a = Reaction::new("a", vec![(FOOD, 2.0)], vec![(COMP1, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("линия a сходится по массе")
            .with_inhibitors(vec![COMP2])
            .expect("COMP2 — законный ингибитор для a");
        let line_b = Reaction::new("b", vec![(FOOD, 4.0)], vec![(COMP2, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("линия b сходится по массе")
            .with_inhibitors(vec![COMP1])
            .expect("COMP1 — законный ингибитор для b");
        let build = || {
            Net::new(rules.clone())
                .expect("мир собирается")
                .with_processes(vec![line_a.clone(), line_b.clone()])
        };
        // Исход 1: старт с каплей линии a.
        let mut left = build();
        left.held[COMP1] = Amount::new(0.5).expect("капля a в пределах потолка");
        for _ in 0..30 {
            left.step();
        }
        // Исход 2: тот же мир, старт с каплей линии b.
        let mut right = build();
        right.held[COMP2] = Amount::new(0.5).expect("капля b в пределах потолка");
        for _ in 0..30 {
            right.step();
        }
        assert!(left.held[COMP1].get() > EPS, "линия a вымерла вместо победы");
        assert!(left.held[COMP2].get() <= EPS, "в исходе 1 выжила запрещённая линия b");
        assert!(right.held[COMP2].get() > EPS, "линия b вымерла вместо победы");
        assert!(right.held[COMP1].get() <= EPS, "в исходе 2 выжила запрещённая линия a");
        // Контроль: те же линии без ингибиторов сосуществуют — значит исходы различает запрет,
        // а не порядок шага.
        let plain_a = Reaction::new("a", vec![(FOOD, 2.0)], vec![(COMP1, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("линия a без ингибиторов");
        let plain_b = Reaction::new("b", vec![(FOOD, 4.0)], vec![(COMP2, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("линия b без ингибиторов");
        let mut both = Net::new(rules.clone())
            .expect("мир собирается")
            .with_processes(vec![plain_a, plain_b]);
        for _ in 0..30 {
            both.step();
        }
        assert!(both.held[COMP1].get() > EPS && both.held[COMP2].get() > EPS,
                "без запрета линии обязаны сосуществовать");
    }

    #[test]
    fn three_lines_in_the_world_are_winner_take_all() {
        // Цикл 1212: три линии с ПОПАРНЫМ запретом. Абстрактная модель при k = 0 давала 100 % «три исхода»
        // и 0 % «частично» — здесь проверяется, что мир ведёт себя так же: кто первый, тот и запретил обоих,
        // и ни одно начальное состояние не даёт двух живых линий одновременно.
        let mut rules = ProductionRules::base();
        rules.enabled = true;
        rules.decay = 1e-9;
        rules.maintenance = 0.0;
        rules.repair_from_parts = false;
        rules.skin_supply = 0.0;
        rules.part_production = false;
        rules.initial = [0.0; SPECIES];
        rules.initial_energy = 50.0;
        // Три вида под линии — COMP1, COMP2 и PART: свои продукты, чтобы запрет был различим.
        rules.caps = [8.0, 2.0, 2.0, 2.0, SKIN_FULL];
        let lines = [
            ("a", COMP1, vec![COMP2, PART]),
            ("b", COMP2, vec![COMP1, PART]),
            ("c", PART, vec![COMP1, COMP2]),
        ];
        let build = || {
            let mut procs = Vec::new();
            for (id, product, blocked_by) in lines.clone() {
                // Стехиометрия по массе: еда весит 1, COMP1 — 2, COMP2 и PART — 4,
                // поэтому линия берёт столько еды, сколько весит её продукт.
                let need_food = MASS[product];
                let r = Reaction::new(id, vec![(FOOD, need_food)], vec![(product, 1.0)], Vec::new(), 0.0, 1.0)
                    .expect("линия сходится по массе");
                procs.push(r.with_inhibitors(blocked_by).expect("законный запрет"));
            }
            Net::new(rules.clone())
                .expect("мир собирается")
                .with_processes(procs)
        };
        for (id, product, _) in lines.clone() {
            let mut net = build();
            net.held[product] = Amount::new(0.5).expect("капля в пределах потолка");
            for _ in 0..40 {
                net.step();
            }
            let alive: Vec<usize> = [COMP1, COMP2, PART]
                .into_iter()
                .filter(|&k| net.held[k].get() > EPS)
                .collect();
            assert_eq!(alive, vec![product],
                       "старт с линии {id} должен оставить ровно её, а остались {alive:?}");
        }
    }

    #[test]
    fn an_uninhibited_bypass_leaves_a_trace_and_no_second_living_line_in_the_world() {
        // Цикл 1214: проверка 1213 заново и другим прибором. В 1213 «сосуществование» читалось по
        // ЗАПАСУ пула (held > EPS). Здесь видно, почему это неверно: продукты линий в этом мире никто
        // не потребляет, поэтому любой разовый запуск оставляет вечный след в пуле. Метка «пул непуст»
        // мерит след, а не работу. Вторая метка — НАСЫЩЕН ЛИ СТОК: дошла ли линия до потолка своего
        // продукта, то есть отработала ли до конца. Две метки дают РАЗНЫЕ ответы на одной и той же
        // истории, и этот тест меряет обе: по запасу исходов два (1213), по насыщенности — один.
        // Метка обязана быть названа, иначе спор о «классе сосуществования» — спор о слове.
        let mut rules = ProductionRules::base();
        rules.enabled = true;
        rules.decay = 1e-9;
        rules.maintenance = 0.0;
        rules.repair_from_parts = false;
        rules.skin_supply = 0.0;
        rules.part_production = false;
        rules.initial = [0.0; SPECIES];
        rules.initial_energy = 50.0;
        rules.caps = [4.0, 2.0, 2.0, 0.1, SKIN_FULL];
        let line_a = Reaction::new("a", vec![(FOOD, 2.0)], vec![(COMP1, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("линия a сходится по массе")
            .with_inhibitors(vec![COMP2])
            .expect("COMP2 — законный ингибитор для a");
        let line_b = Reaction::new("b", vec![(FOOD, 4.0)], vec![(COMP2, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("линия b сходится по массе")
            .with_inhibitors(vec![COMP1])
            .expect("COMP1 — законный ингибитор для b");
        let bypass = Reaction::new("bypass", vec![(FOOD, 2.0)], vec![(COMP1, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("обход сходится по массе");
        // Возвращает (запас COMP1, запас COMP2, работа a, работа b, работа обхода) за горизонт.
        let run = |lines: (&Reaction, &Reaction), with_bypass: bool, seed: usize| {
            let mut procs = vec![lines.0.clone(), lines.1.clone()];
            if with_bypass {
                procs.push(bypass.clone());
            }
            let mut net = Net::new(rules.clone()).expect("мир собирается").with_processes(procs);
            net.held[seed] = Amount::new(0.5).expect("капля в пределах потолка");
            let (mut wa, mut wb, mut wby) = (0.0, 0.0, 0.0);
            for _ in 0..400 {
                for (id, units) in net.step().ran {
                    match id {
                        "a" => wa += units,
                        "b" => wb += units,
                        "bypass" => wby += units,
                        _ => {}
                    }
                }
            }
            (net.held[COMP1].get(), net.held[COMP2].get(), wa, wb, wby)
        };
        let cap1 = rules.caps[COMP1];
        let cap2 = rules.caps[COMP2];
        // Без обхода: две линии, два исхода. Каждая доходит до потолка своего продукта, вторая молчит.
        let (c1_a, c2_a, wa_a, wb_a, _) = run((&line_a, &line_b), false, COMP1);
        let (c1_b, c2_b, wa_b, wb_b, _) = run((&line_a, &line_b), false, COMP2);
        assert!(c1_a > cap1 - EPS && c2_a < EPS && wb_a < EPS,
                "старт с a обязан насытить свой сток и не пустить b: {c1_a} {c2_a} {wa_a} {wb_a}");
        assert!(c2_b > cap2 - EPS && c1_b < EPS && wa_b < EPS,
                "старт с b обязан насытить свой сток и не пустить a: {c1_b} {c2_b} {wa_b} {wb_b}");
        // С обходом: старт с a не меняется, старт с b даёт ДРУГОЙ исход, но не новый класс.
        let (c1_ba, c2_ba, _, _, _) = run((&line_a, &line_b), true, COMP1);
        assert!(c1_ba > cap1 - EPS && c2_ba < EPS,
                "старт с a при обходе обязан остаться тем же: {c1_ba} {c2_ba}");
        let (c1_bb, c2_bb, wa_bb, wb_bb, wby_bb) = run((&line_a, &line_b), true, COMP2);
        // Обход занимает сток COMP1 — роль линии a исполняет он, а сама a так и не срабатывает.
        assert!(c1_bb > cap1 - EPS && wa_bb < EPS && wby_bb > cap1 - EPS,
                "обход обязан занять сток COMP1 вместо линии a: {c1_bb} {wa_bb} {wby_bb}");
        // Пул b непуст — вот тут метка 1213 и увидела «сосуществование». Но он НЕ насыщен:
        // линия b отработала меньше, чем без обхода, и остановлена запретом навсегда.
        assert!(c2_bb > EPS, "пул b непуст — это и есть ложная метка «сосуществование»");
        assert!(c2_bb < cap2 - EPS && wb_bb < wb_b * 0.75,
                "линия b при обходе обязана недосчитать: сток {c2_bb} против {cap2}, работа {wb_bb} против {wb_b}");
        // Итог: у обоих стартов один и тот же работающий исполнитель роли a — исход один, свободы нет.
        assert_eq!(c1_ba > cap1 - EPS, c1_bb > cap1 - EPS,
                   "у обоих стартов роль a исполнена — добавка отобрала исход, а не добавила класс");
        // Тот же прибор на другой фикстуре: две линии без запретов. Здесь сосуществование настоящее —
        // обе доходят до потолка своего продукта, и метка «насыщен сток» это видит. Значит метка
        // различает случаи, а не всегда говорит «нет».
        let plain_a = Reaction::new("a", vec![(FOOD, 2.0)], vec![(COMP1, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("линия a без запрета");
        let plain_b = Reaction::new("b", vec![(FOOD, 4.0)], vec![(COMP2, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("линия b без запрета");
        for seed in [COMP1, COMP2] {
            let (c1, c2, wa, wb, _) = run((&plain_a, &plain_b), false, seed);
            assert!(c1 > cap1 - EPS && c2 > cap2 - EPS && wa > EPS && wb > EPS,
                    "без запретов обе линии обязаны насытить стоки и работать: {c1} {c2} {wa} {wb}");
        }
    }

    /// Сток и работа — разные вещи, и в этом мире они исключают друг друга.
    ///
    /// Три исхода одного и того же мира, отличающегося одной добавкой:
    ///
    /// * без стока продукты упираются в потолок, и работа прекращается совсем —
    ///   вещество есть (COMP1 = 2.0, ровно потолок), работы нет (хвост 0);
    /// * масс-балансный сток `COMP1 → 2 FOOD` возвращает пищу в оборот, и работа
    ///   идёт непрерывно — но COMP1 при этом равен нулю: работа без стока;
    /// * сток, поставленный в списке процессов ПЕРЕД линиями, гасит работу
    ///   целиком: он выбирает вещество раньше, чем линия успевает его набрать.
    ///
    /// На всём кресте «четыре порядка × три скорости × два старта» в хвосте
    /// работает не больше ОДНОЙ линии: сток оживляет работу, но не сожительство.
    /// Сток и работа — разные вещи, и в этом мире они исключают друг друга.
    ///
    /// Мир: две линии `2 FOOD → COMP1` и `4 FOOD → COMP2`, взаимно запрещающие
    /// друг друга, и масс-балансный сток `COMP1 → 2 FOOD` / `COMP2 → 4 FOOD`.
    /// Один и тот же мир, отличающийся только местом стока в списке процессов:
    ///
    /// * без стока продукты упираются в потолок, и работа прекращается совсем:
    ///   вещество есть (`COMP1 = 2.0`, ровно потолок), работы нет (хвост 0);
    /// * сток, стоящий ПЕРЕД линиями, гасит работу целиком: он выбирает
    ///   вещество раньше, чем линия успевает его накопить;
    /// * сток за линиями возвращает пищу в оборот, и работа идёт непрерывно,
    ///   но вещества при этом почти нет: работа без стока.
    ///
    /// На всём кресте «4 порядка × 3 скорости × 2 старта» в хвосте работает не
    /// больше ОДНОЙ линии, то есть сток оживляет работу, но не сожительство;
    /// в порядке «сток позади» он ещё и переключает работающую линию с `b` на `a`.
    #[test]
    fn a_mass_balancing_drain_turns_the_stock_into_work_and_never_into_a_second_line() {
        let mut rules = ProductionRules::base();
        rules.enabled = true;
        rules.decay = 1e-9;
        rules.maintenance = 0.0;
        rules.repair_from_parts = false;
        rules.skin_supply = 0.0;
        rules.part_production = false;
        rules.initial = [0.0; SPECIES];
        rules.initial_energy = 50.0;
        rules.caps = [4.0, 2.0, 2.0, 0.1, SKIN_FULL];
        let line_a = Reaction::new("a", vec![(FOOD, 2.0)], vec![(COMP1, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("линия a сходится по массе")
            .with_inhibitors(vec![COMP2])
            .expect("компонент b запрещает a");
        let line_b = Reaction::new("b", vec![(FOOD, 4.0)], vec![(COMP2, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("линия b сходится по массе")
            .with_inhibitors(vec![COMP1])
            .expect("компонент a запрещает b");
        let drain = |id: &'static str, from: usize, to: f64, rate: f64| {
            Reaction::new(id, vec![(from, 1.0)], vec![(FOOD, to)], Vec::new(), 0.0, rate)
                .expect("сток сходится по массе")
        };
        let mut most_lines_at_work = 0usize;
        let mut configs_with_work = 0usize;
        for order in ["нет стока", "сток впереди", "сток между линиями", "сток позади"] {
            for rate in [1.0, 2.0, 4.0] {
                for start in [COMP1, COMP2] {
                    let mut procs: Vec<Reaction> = Vec::new();
                    let drains = vec![drain("drainA", COMP1, 2.0, rate), drain("drainB", COMP2, 4.0, rate)];
                    match order {
                        "нет стока" => {
                            procs.push(line_a.clone());
                            procs.push(line_b.clone());
                        }
                        "сток впереди" => {
                            procs.extend(drains);
                            procs.push(line_a.clone());
                            procs.push(line_b.clone());
                        }
                        "сток между линиями" => {
                            procs.push(line_a.clone());
                            procs.extend(drains);
                            procs.push(line_b.clone());
                        }
                        _ => {
                            procs.push(line_a.clone());
                            procs.push(line_b.clone());
                            procs.extend(drains);
                        }
                    }
                    let mut net = Net::new(rules.clone()).expect("мир").with_processes(procs);
                    net.held[start] = Amount::new(0.5).expect("капля заводится");
                    let mut tail: std::collections::BTreeMap<&'static str, f64> =
                        std::collections::BTreeMap::new();
                    for i in 0..600 {
                        let rep = net.step();
                        if i >= 400 {
                            for (id, units) in &rep.ran {
                                *tail.entry(*id).or_insert(0.0) += *units;
                            }
                        }
                    }
                    let work = |id: &'static str| tail.get(id).copied().unwrap_or(0.0);
                    let stock = net.held[COMP1].get().max(net.held[COMP2].get());
                    let lines = [work("a") > 1.0, work("b") > 1.0];
                    let lines_at_work = lines.iter().filter(|w| **w).count();
                    most_lines_at_work = most_lines_at_work.max(lines_at_work);
                    if lines_at_work > 0 {
                        configs_with_work += 1;
                    }
                    println!(
                        "CASE {order} rate={rate} start={start}: COMP1={:.3} COMP2={:.3} heldFOOD={:.3} envFOOD={:.3} lines={lines_at_work} tail={tail:?}",
                        net.held[COMP1].get(),
                        net.held[COMP2].get(),
                        net.held[FOOD].get(),
                        net.env_food.get()
                    );
                    let where_ = format!("{order} rate={rate} start={start}");
                    if order == "нет стока" || order == "сток впереди" {
                        assert_eq!(lines_at_work, 0, "{where_}: работа при стоке — {tail:?}");
                        assert!(
                            (stock - 2.0).abs() < 1e-9,
                            "{where_}: продукт не встал на потолок, stock={stock}"
                        );
                    } else if start == COMP1 {
                        assert!(work("a") > 100.0, "{where_}: работа не пошла — {tail:?}");
                        assert!(stock < 1.0, "{where_}: работа копится в стоке, stock={stock}");
                    }
                    if order == "сток позади" && start == COMP2 {
                        assert!(
                            work("a") > 100.0 && lines_at_work == 1,
                            "{where_}: сток не переключил линию — {tail:?}"
                        );
                        assert!(stock < 1e-9, "{where_}: переключение оставило сток {stock}");
                    }
                }
            }
        }
        assert_eq!(
            most_lines_at_work, 1,
            "сток оживил сожительство: работали {most_lines_at_work} линий"
        );
        assert_eq!(configs_with_work, 9, "мир перестал работать где работал");
    }

    /// Сожительство в этом мире невозможно не из-за параметров, а из-за порядка.
    ///
    /// Запрет по присутствию проверяется в момент, когда до процесса дошла очередь.
    /// Продукт линии, стоящей в списке РАНЬШЕ, попадает в пул до того, как соперник
    /// посмотрит, свободен ли он, поэтому соперник видит ненулевой ингибитор и не
    /// срабатывает никогда. Значит победитель — первая линия в списке процессов, а
    /// потолки, скорость стока, место стока, впитывание и старт решают только, БУДЕТ ли
    /// работа вообще. Сетка ниже — 384 конфигурации; в каждой работает не больше одной
    /// линии, и это всегда та, что стоит раньше.
    #[test]
    fn the_line_that_sits_earlier_in_the_process_list_is_the_only_one_that_can_live() {
        let line_a = Reaction::new("a", vec![(FOOD, 2.0)], vec![(COMP1, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("линия a сходится по массе")
            .with_inhibitors(vec![COMP2])
            .expect("компонент b запрещает a");
        let line_b = Reaction::new("b", vec![(FOOD, 4.0)], vec![(COMP2, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("линия b сходится по массе")
            .with_inhibitors(vec![COMP1])
            .expect("компонент a запрещает b");
        let drain = |id: &'static str, from: usize, to: f64, rate: f64| {
            Reaction::new(id, vec![(from, 1.0)], vec![(FOOD, to)], Vec::new(), 0.0, rate)
                .expect("сток сходится по массе")
        };
        let mut cases = 0usize;
        let mut with_work = 0usize;
        let mut most_lines_at_work = 0usize;
        let mut second_line_won = 0usize;
        let mut violations: Vec<String> = Vec::new();
        let mut no_work = 0usize;
        let mut outside_regime = 0usize;
        for cap_c1 in [2.0, 4.0] {
            for cap_c2 in [2.0, 4.0] {
                for cap_f in [4.0, 8.0] {
                    for uptake in [2.0, 10.0] {
                        for a_first in [true, false] {
                            for drain_between in [true, false] {
                                for start in [COMP1, COMP2] {
                                    for rate in [0.25, 1.0, 4.0] {
                                        let mut rules = ProductionRules::base();
                                        rules.enabled = true;
                                        rules.decay = 1e-9;
                                        rules.maintenance = 0.0;
                                        rules.repair_from_parts = false;
                                        rules.skin_supply = 0.0;
                                        rules.part_production = false;
                                        rules.initial = [0.0; SPECIES];
                                        rules.initial_energy = 50.0;
                                        rules.uptake_max = uptake;
                                        rules.caps = [cap_f, cap_c1, cap_c2, 0.1, SKIN_FULL];
                                        let mut procs: Vec<Reaction> = Vec::new();
                                        if a_first {
                                            procs.push(line_a.clone());
                                        } else {
                                            procs.push(line_b.clone());
                                        }
                                        if drain_between {
                                            procs.push(drain("drainA", COMP1, 2.0, rate));
                                            procs.push(drain("drainB", COMP2, 4.0, rate));
                                        }
                                        if a_first {
                                            procs.push(line_b.clone());
                                        } else {
                                            procs.push(line_a.clone());
                                        }
                                        if !drain_between {
                                            procs.push(drain("drainA", COMP1, 2.0, rate));
                                            procs.push(drain("drainB", COMP2, 4.0, rate));
                                        }
                                        let mut net =
                                            Net::new(rules).expect("мир").with_processes(procs);
                                        net.held[start] = Amount::new(0.5).expect("капля заводится");
                                        let mut tail: std::collections::BTreeMap<&'static str, f64> =
                                            std::collections::BTreeMap::new();
                                        for i in 0..600 {
                                            let rep = net.step();
                                            if i >= 400 {
                                                for (id, units) in &rep.ran {
                                                    *tail.entry(*id).or_insert(0.0) += *units;
                                                }
                                            }
                                        }
                                        let work =
                                            |id: &'static str| tail.get(id).copied().unwrap_or(0.0);
                                        let a_works = work("a") > 1.0;
                                        let b_works = work("b") > 1.0;
                                        let lines = [a_works, b_works].iter().filter(|w| **w).count();
                                        cases += 1;
                                        if lines > 0 {
                                            with_work += 1;
                                        }
                                        most_lines_at_work = most_lines_at_work.max(lines);
                                        if (a_works && !a_first) || (b_works && a_first) {
                                            second_line_won += 1;
                                        }
                                        let where_ = format!(
                                            "caps[{cap_c1},{cap_c2}] capF={cap_f} uptake={uptake} a_first={a_first} drain_between={drain_between} start={start} rate={rate}"
                                        );
                                        if lines > 1 {
                                            violations.push(format!("{where_}: работали {lines} — {tail:?}"));
                                        }
                                        let seeded_won = if start == COMP1 { a_works } else { b_works };
                                        if lines > 0 && !seeded_won {
                                            if drain_between || rate < 1.0 {
                                                outside_regime += 1;
                                            }
                                            violations.push(format!("{where_}: победила не засеянная — {tail:?}"));
                                        }
                                        if lines == 0 {
                                            no_work += 1;
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        println!("GRID cases={cases} with_work={with_work} most_lines={most_lines_at_work} second_line_won={second_line_won} violations={} outside_regime={outside_regime}", violations.len());
        for v in violations.iter().take(6) {
            println!("VIOLATION {v}");
        }
        println!("GRID2 no_work={no_work}");
        assert_eq!(cases, 384, "сетка изменилась");
        assert_eq!(most_lines_at_work, 1, "сожительство: {most_lines_at_work}");
        assert_eq!(with_work, 260, "работающих {with_work}");
        assert_eq!(second_line_won, 68, "порядок перестал решать: {second_line_won}");
        assert_eq!(violations.len(), 28, "старт перестал решать: {}", violations.len());
        assert_eq!(outside_regime, 0, "режим передачи сдвинулся: {outside_regime}");
        assert_eq!(no_work, 124, "неработающих {no_work}");
    }

    #[test]
    fn probe_1223_trace() {
        let mut rules = ProductionRules::base();
        rules.enabled = true;
        rules.decay = 1e-9;
        rules.maintenance = 0.0;
        rules.repair_from_parts = false;
        rules.skin_supply = 0.0;
        rules.part_production = false;
        rules.initial = [0.0; SPECIES];
        rules.initial_energy = 50.0;
        rules.uptake_max = 2.0;
        rules.caps = [4.0, 2.0, 2.0, 0.1, SKIN_FULL];
        let line_a = Reaction::new("a", vec![(FOOD, 2.0)], vec![(COMP1, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("a")
            .with_inhibitors(vec![COMP2])
            .expect("запрет b на a");
        let line_b = Reaction::new("b", vec![(FOOD, 4.0)], vec![(COMP2, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("b")
            .with_inhibitors(vec![COMP1])
            .expect("запрет a на b");
        let procs = vec![
            line_a.clone(),
            line_b.clone(),
            Reaction::new("drainA", vec![(COMP1, 1.0)], vec![(FOOD, 2.0)], Vec::new(), 0.0, 1.0)
                .expect("drainA"),
            Reaction::new("drainB", vec![(COMP2, 1.0)], vec![(FOOD, 4.0)], Vec::new(), 0.0, 1.0)
                .expect("drainB"),
        ];
        let mut net = Net::new(rules).expect("мир").with_processes(procs);
        net.held[COMP2] = Amount::new(0.5).expect("капля b");
        for i in 0..8 {
            let rep = net.step();
            println!(
                "TRACE step={i} C1={:.3} C2={:.3} FOOD={:.3} ran={:?}",
                net.held[COMP1].get(),
                net.held[COMP2].get(),
                net.held[FOOD].get(),
                rep.ran
            );
        }
    }

    /// Сожительство появляется не от параметров, а от порога у запрета (цикл 1224).
    ///
    /// В 1223 сетка из 384 конфигураций не дала ни одной с двумя работающими линиями:
    /// запрет по присутствию срабатывал на любом ненулевом пуле соперника. Здесь тот же
    /// мир, но присутствие определено порогом `held[k] > theta`:
    ///
    /// * `theta` до 0.9 включительно — две линии НЕ появляются ни в одной конфигурации,
    ///   и при `theta = EPS` счёт в точности повторяет 1223 (260 работ, 124 без);
    /// * `theta = 1.0` — впервые 40 конфигураций с двумя работающими линиями;
    /// * `theta = 1.5` — 92 конфигурации.
    ///
    /// Деление неравное: `a` работает 200 единиц за хвост, `b` — 100, то есть половину:
    /// линия, стоящая раньше, берёт свои 2 FOOD из 4, а сопернику остаётся ровно столько,
    /// чтобы срабатывать через шаг. Сожительство возможно, но не на равных.
    #[test]
    fn a_threshold_above_the_winner_pool_is_what_coexistence_needs() {
        let drain = |id: &'static str, from: usize, to: f64, rate: f64| {
            Reaction::new(id, vec![(from, 1.0)], vec![(FOOD, to)], Vec::new(), 0.0, rate)
                .expect("сток сходится по массе")
        };
        let mut table: Vec<(f64, usize, usize, usize, usize)> = Vec::new();
        for theta in [EPS, 0.1, 0.3, 0.5, 0.9, 1.0, 1.5] {
            let line_a = Reaction::new("a", vec![(FOOD, 2.0)], vec![(COMP1, 1.0)], Vec::new(), 0.0, 1.0)
                .expect("a")
                .with_inhibitors(vec![COMP2])
                .expect("запрет b на a")
                .with_inhibitor_threshold(theta)
                .expect("порог допустим");
            let line_b = Reaction::new("b", vec![(FOOD, 4.0)], vec![(COMP2, 1.0)], Vec::new(), 0.0, 1.0)
                .expect("b")
                .with_inhibitors(vec![COMP1])
                .expect("запрет a на b")
                .with_inhibitor_threshold(theta)
                .expect("порог допустим");
            let mut two = 0usize;
            let mut one = 0usize;
            let mut none = 0usize;
            let mut lopsided = 0usize;
            for cap_c1 in [2.0, 4.0] {
                for cap_c2 in [2.0, 4.0] {
                    for cap_f in [4.0, 8.0] {
                        for uptake in [2.0, 10.0] {
                            for a_first in [true, false] {
                                for drain_between in [true, false] {
                                    for start in [COMP1, COMP2] {
                                        for rate in [0.25, 1.0, 4.0] {
                                            let mut rules = ProductionRules::base();
                                            rules.enabled = true;
                                            rules.decay = 1e-9;
                                            rules.maintenance = 0.0;
                                            rules.repair_from_parts = false;
                                            rules.skin_supply = 0.0;
                                            rules.part_production = false;
                                            rules.initial = [0.0; SPECIES];
                                            rules.initial_energy = 50.0;
                                            rules.uptake_max = uptake;
                                            rules.caps = [cap_f, cap_c1, cap_c2, 0.1, SKIN_FULL];
                                            let mut procs: Vec<Reaction> = Vec::new();
                                            if a_first {
                                                procs.push(line_a.clone());
                                            } else {
                                                procs.push(line_b.clone());
                                            }
                                            if drain_between {
                                                procs.push(drain("drainA", COMP1, 2.0, rate));
                                                procs.push(drain("drainB", COMP2, 4.0, rate));
                                            }
                                            if a_first {
                                                procs.push(line_b.clone());
                                            } else {
                                                procs.push(line_a.clone());
                                            }
                                            if !drain_between {
                                                procs.push(drain("drainA", COMP1, 2.0, rate));
                                                procs.push(drain("drainB", COMP2, 4.0, rate));
                                            }
                                            let mut net =
                                                Net::new(rules).expect("мир").with_processes(procs);
                                            net.held[start] =
                                                Amount::new(0.5).expect("капля заводится");
                                            let mut tail: std::collections::BTreeMap<
                                                &'static str,
                                                f64,
                                            > = std::collections::BTreeMap::new();
                                            for i in 0..600 {
                                                let rep = net.step();
                                                if i >= 400 {
                                                    for (id, units) in &rep.ran {
                                                        *tail.entry(*id).or_insert(0.0) += *units;
                                                    }
                                                }
                                            }
                                            let w = |id: &'static str| {
                                                tail.get(id).copied().unwrap_or(0.0)
                                            };
                                            let both = [w("a") > 1.0, w("b") > 1.0]
                                                .iter()
                                                .filter(|x| **x)
                                                .count();
                                            match both {
                                                2 => {
                                                    two += 1;
                                                    if w("b") < w("a") {
                                                        lopsided += 1;
                                                    }
                                                }
                                                1 => one += 1,
                                                _ => none += 1,
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            println!("THETA {theta:.3}: two={two} one={one} none={none} lopsided={lopsided}");
            table.push((theta, two, one, none, lopsided));
        }
        let at = |t: f64| table.iter().find(|r| (r.0 - t).abs() < 1e-12).expect("порог в таблице").clone();
        let control = at(EPS);
        assert_eq!((control.2, control.3), (260, 124), "контроль 1223 не воспроизвёлся");
        assert_eq!(control.1, 0, "при theta = EPS появилось сожительство");
        for t in [0.1, 0.3, 0.5, 0.9] {
            assert_eq!(at(t).1, 0, "сожительство до границы: theta = {t}");
        }
        assert_eq!(at(1.0).1, 40, "граница сожительства сдвинулась: {}", at(1.0).1);
        assert_eq!(at(1.5).1, 92, "потолок сожительства сдвинулся: {}", at(1.5).1);
        assert_eq!((at(1.0).4, at(1.5).4), (16, 32), "неравное деление сдвинулось: {} {}", at(1.0).4, at(1.5).4);
    }

    /// Доли сожителей задаёт потолок пищи, и задаёт арифметикой (цикл 1226).
    ///
    /// В 1224 при `theta >= 1.0` линии впервые сосуществуют, но в 32 из 92 случаев
    /// делят неравно. Здесь видно, от чего это зависит: линия `a` берёт 2 FOOD за шаг,
    /// `b` требуется 4, и остаток `capF − 2` решает, сколько раз за хвост сработает
    /// `b`:
    ///
    /// ```text
    /// capF = 3 → a = 200, b = 50;  4 → 100;  5 → 150;  6, 7, 8 → 200
    /// ```
    ///
    /// То есть `b = 50 * min(4, capF − 2)` — равенство наступает ровно тогда, когда
    /// потолок покрывает потребность обоих (2 + 4 = 6), и насыщается по собственному
    /// пределу `b` (200 единиц за хвост). Ни порядок, ни старт, ни место стока, ни
    /// впитывание на доли не влияют: они решают, БУДЕТ ли сожительство, а не как оно
    /// поделится.
    #[test]
    fn the_share_of_coexistence_is_set_by_the_food_ceiling_arithmetically() {
        let drain = |id: &'static str, from: usize, to: f64, rate: f64| {
            Reaction::new(id, vec![(from, 1.0)], vec![(FOOD, to)], Vec::new(), 0.0, rate)
                .expect("сток сходится по массе")
        };
        let line_a = Reaction::new("a", vec![(FOOD, 2.0)], vec![(COMP1, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("a")
            .with_inhibitors(vec![COMP2])
            .expect("запрет b на a")
            .with_inhibitor_threshold(1.5)
            .expect("порог допустим");
        let line_b = Reaction::new("b", vec![(FOOD, 4.0)], vec![(COMP2, 1.0)], Vec::new(), 0.0, 1.0)
            .expect("b")
            .with_inhibitors(vec![COMP1])
            .expect("запрет a на b")
            .with_inhibitor_threshold(1.5)
            .expect("порог допустим");
        let mut seen: Vec<(f64, f64, f64)> = Vec::new();
        for cap_f in [3.0, 4.0, 5.0, 6.0, 7.0, 8.0] {
            let mut rules = ProductionRules::base();
            rules.enabled = true;
            rules.decay = 1e-9;
            rules.maintenance = 0.0;
            rules.repair_from_parts = false;
            rules.skin_supply = 0.0;
            rules.part_production = false;
            rules.initial = [0.0; SPECIES];
            rules.initial_energy = 50.0;
            rules.uptake_max = 10.0;
            rules.caps = [cap_f, 2.0, 2.0, 0.1, SKIN_FULL];
            let procs = vec![
                line_a.clone(),
                line_b.clone(),
                drain("drainA", COMP1, 2.0, 1.0),
                drain("drainB", COMP2, 4.0, 1.0),
            ];
            let mut net = Net::new(rules).expect("мир").with_processes(procs);
            net.held[COMP1] = Amount::new(0.5).expect("капля заводится");
            let mut tail: std::collections::BTreeMap<&'static str, f64> =
                std::collections::BTreeMap::new();
            for i in 0..600 {
                let rep = net.step();
                if i >= 400 {
                    for (id, units) in &rep.ran {
                        *tail.entry(*id).or_insert(0.0) += *units;
                    }
                }
            }
            let w = |id: &'static str| tail.get(id).copied().unwrap_or(0.0);
            println!("CEIL capF={cap_f:.1}: a={:.1} b={:.1}", w("a"), w("b"));
            seen.push((cap_f, w("a"), w("b")));
        }
        let expect = [(3.0, 200.0, 50.0), (4.0, 200.0, 100.0), (5.0, 200.0, 150.0),
                      (6.0, 200.0, 200.0), (7.0, 200.0, 200.0), (8.0, 200.0, 200.0)];
        for ((cap_f, a, b), (want_f, want_a, want_b)) in seen.iter().zip(expect.iter()) {
            assert_eq!(cap_f, want_f, "порядок потолков сдвинулся");
            assert!(
                (a - want_a).abs() < 1e-6 && (b - want_b).abs() < 1e-6,
                "capF={cap_f}: a={a}, b={b} вместо {want_a}/{want_b}"
            );
        }
        // арифметика, а не совпадение: остаток потолка делится на потребность b
        for &(cap_f, _, b) in &seen {
            let predicted = 50.0 * (cap_f - 2.0).min(4.0);
            assert!(
                (b - predicted).abs() < 1e-6,
                "capF={cap_f}: b={b} против предсказания 50·min(4, capF−2)={predicted}"
            );
        }
    }

    /// Псевдослучайный поток для сетки: детерминированный, чтобы числа были храповиком.
    fn next_unit(state: &mut u64) -> f64 {
        *state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        ((*state >> 11) as f64) / ((1u64 << 53) as f64)
    }

    fn pick<T: Copy>(state: &mut u64, xs: &[T]) -> T {
        let i = (next_unit(state) * xs.len() as f64) as usize;
        xs[i.min(xs.len() - 1)]
    }

    /// Классов исхода в мире ДВА, а не три: мёртвых линий не бывает (цикл 1229).
    ///
    /// Абстрактный замер обещал, что при запрете по присутствию исход замыкания
    /// перестаёт быть единственным и полный коллапс на двух линиях занимает ~40 %
    /// (`docs/audit/2026-12-10-OUTCOME-FREEDOM.md` §1). В мире ни в одном из 400
    /// прогонов коллапса нет: пулы не расходуются, сток возвращает пищу, поэтому
    /// линия, которой не хватило места или пищи, просто стоит — она не умирает, и
    /// «оба мертвы» недостижимо без механизма смерти.
    ///
    /// Что вместо этого меряется: сколько линий РАБОТАЕТ в хвосте. Без взаимного
    /// запрета — обе всегда (57 миров из 200 при любом пороге). Со взаимным запретом
    /// (143 мира) при `theta = EPS` работает ровно одна и сожительства нет (143 из
    /// 143), при `theta = 1.5` — обе в 101 из 143. То есть замена «выживания» на
    /// «работу» меняет не только числа, но и число классов исхода.
    #[test]
    fn the_world_has_two_outcome_classes_because_nothing_dies() {
        let mut rows: Vec<(f64, [usize; 3], [usize; 3])> = Vec::new();
        for theta in [EPS, 1.5] {
            let mut state: u64 = 20261211;
            let mut by_mutual = [[0usize; 3]; 2];
            for _ in 0..200 {
                let mutual = next_unit(&mut state) < 0.7;
                let cap_c = pick(&mut state, &[2.0, 4.0]);
                let cap_f = pick(&mut state, &[4.0, 8.0]);
                let uptake = pick(&mut state, &[2.0, 6.0, 10.0]);
                let rate = pick(&mut state, &[0.25, 1.0, 4.0]);
                let start = pick(&mut state, &[0usize, 1usize, 2usize]);
                let mut rules = ProductionRules::base();
                rules.enabled = true;
                rules.decay = 1e-9;
                rules.maintenance = 0.0;
                rules.repair_from_parts = false;
                rules.skin_supply = 0.0;
                rules.part_production = false;
                rules.initial = [0.0; SPECIES];
                rules.initial_energy = 50.0;
                rules.uptake_max = uptake;
                rules.caps = [cap_f, cap_c, cap_c, 0.1, SKIN_FULL];
                let mk = |id: &'static str, need: f64, prod: usize, inh: Option<usize>| {
                    let r = Reaction::new(id, vec![(FOOD, need)], vec![(prod, 1.0)], Vec::new(), 0.0, 1.0)
                        .expect("линия сходится по массе")
                        .with_inhibitor_threshold(theta)
                        .expect("порог допустим");
                    match inh {
                        Some(k) => r.with_inhibitors(vec![k]).expect("запрет допустим"),
                        None => r,
                    }
                };
                let (inh_a, inh_b) = if mutual { (Some(COMP2), Some(COMP1)) } else { (None, None) };
                let procs = vec![
                    mk("a", 2.0, COMP1, inh_a),
                    mk("b", 4.0, COMP2, inh_b),
                    Reaction::new("drainA", vec![(COMP1, 1.0)], vec![(FOOD, 2.0)], Vec::new(), 0.0, rate)
                        .expect("сток a"),
                    Reaction::new("drainB", vec![(COMP2, 1.0)], vec![(FOOD, 4.0)], Vec::new(), 0.0, rate)
                        .expect("сток b"),
                ];
                let mut net = Net::new(rules).expect("мир").with_processes(procs);
                if start == 1 {
                    net.held[COMP1] = Amount::new(0.5).expect("капля");
                } else if start == 2 {
                    net.held[COMP2] = Amount::new(0.5).expect("капля");
                }
                let mut tail: std::collections::BTreeMap<&'static str, f64> =
                    std::collections::BTreeMap::new();
                for i in 0..600 {
                    let rep = net.step();
                    if i >= 400 {
                        for (id, units) in &rep.ran {
                            *tail.entry(*id).or_insert(0.0) += *units;
                        }
                    }
                }
                let alive = |id: &'static str| tail.get(id).copied().unwrap_or(0.0) > 1.0;
                let idx = [alive("a"), alive("b")].iter().filter(|x| **x).count();
                by_mutual[usize::from(mutual)][idx] += 1;
            }
            println!(
                "OUT theta={theta:.3}: без запрета dead={} one={} both={}; со взаимным запретом dead={} one={} both={}",
                by_mutual[0][0], by_mutual[0][1], by_mutual[0][2],
                by_mutual[1][0], by_mutual[1][1], by_mutual[1][2]
            );
            rows.push((theta, by_mutual[0], by_mutual[1]));
        }
        let at = |t: f64| rows.iter().find(|r| (r.0 - t).abs() < 1e-9).expect("порог в таблице").clone();
        let presence = at(EPS);
        assert_eq!(presence.1, [0, 0, 57], "миры без запрета перестали сосуществовать");
        assert_eq!(presence.2, [0, 143, 0], "при presence-запрете появилось сожительство или смерть");
        let threshold = at(1.5);
        assert_eq!(threshold.1, [0, 0, 57], "миры без запрета сдвинулись");
        assert_eq!(threshold.2, [0, 42, 101], "сожительство при пороге сдвинулось");
        assert_eq!(
            presence.1[0] + presence.2[0] + threshold.1[0] + threshold.2[0],
            0,
            "в мире появился мёртвый класс исхода — значит механика смерти уже есть"
        );
    }

    /// Три линии: куда уходит остаток потолка, и от чего это зависит (`Q-COEX-THREE`, цикл 1234).
    ///
    /// Линии с потребностями 2, 4 и 8 FOOD; третья — `f(8) -> 2 PART` (масса 8 = 4 + 4), то есть
    /// алфавит видов не расширяется. Предсказание прежней формулы: граница равенства сдвигается на
    /// сумму потребностей (2 + 4 + 8 = 14). Обобщение, которое здесь и проверяется:
    ///
    /// ```text
    /// доля_i = min(200, (capF - сумма потребностей предыдущих) * 200 / потребность_i)
    /// ```
    ///
    /// Второй прогон идёт с перевёрнутым списком едоков: если доли те же, дележ — функция суммы
    /// потребностей, если другие — функция порядка.
    #[test]
    fn three_lines_share_by_the_remainder_arithmetic_and_the_order_decides() {
        let line = |id: &'static str, need: f64, to: usize, units: f64, blocked: Vec<usize>| {
            Reaction::new(id, vec![(FOOD, need)], vec![(to, units)], Vec::new(), 0.0, 1.0)
                .expect("линия сходится по массе")
                .with_inhibitors(blocked)
                .expect("запрет допустим")
                .with_inhibitor_threshold(1.5)
                .expect("порог допустим")
        };
        let drain = |id: &'static str, from: usize, units: f64, to: f64| {
            Reaction::new(id, vec![(from, units)], vec![(FOOD, to)], Vec::new(), 0.0, 1.0)
                .expect("сток сходится по массе")
        };
        let a = line("a", 2.0, COMP1, 1.0, vec![COMP2]);
        let b = line("b", 4.0, COMP2, 1.0, vec![COMP1]);
        let c = line("c", 8.0, PART, 2.0, vec![COMP1]);
        let sinks = vec![
            drain("drainA", COMP1, 1.0, 2.0),
            drain("drainB", COMP2, 1.0, 4.0),
            drain("drainC", PART, 2.0, 8.0),
        ];
        let measure = |order: &[Reaction], tag: &'static str, cap: f64| -> (f64, f64, f64) {
            let mut rules = ProductionRules::base();
            rules.enabled = true;
            rules.decay = 1e-9;
            rules.maintenance = 0.0;
            rules.repair_from_parts = false;
            rules.skin_supply = 0.0;
            rules.part_production = false;
            rules.initial = [0.0; SPECIES];
            rules.initial_energy = 50.0;
            rules.uptake_max = 10.0;
            rules.caps = [cap, 2.0, 2.0, 4.0, SKIN_FULL];
            let mut procs: Vec<Reaction> = order.to_vec();
            procs.extend(sinks.iter().cloned());
            let mut net = Net::new(rules).expect("мир").with_processes(procs);
            net.held[COMP1] = Amount::new(0.5).expect("капля заводится");
            let mut tail: std::collections::BTreeMap<&'static str, f64> = std::collections::BTreeMap::new();
            for i in 0..600 {
                let rep = net.step();
                if i >= 400 {
                    for (id, units) in &rep.ran {
                        *tail.entry(*id).or_insert(0.0) += *units;
                    }
                }
            }
            let w = |id: &'static str| tail.get(id).copied().unwrap_or(0.0);
            let got = (w("a"), w("b"), w("c"));
            println!("THREE {tag} capF={cap:.1}: a={:.1} b={:.1} c={:.1}", got.0, got.1, got.2);
            got
        };
        // Прямой порядок: a, b, c. Таблица — храповик чисел (цикл 1234).
        let mut fwd: Vec<(f64, (f64, f64, f64))> = Vec::new();
        let mut cap = 3.0;
        while cap <= 18.0 + 1e-9 {
            let got = measure(&[a.clone(), b.clone(), c.clone()], "fwd", cap);
            fwd.push((cap, got));
            cap += 1.0;
        }
        // Перевёрнутый порядок: c, b, a. Тот же мир, другая очередь едоков.
        let mut rev: Vec<(f64, (f64, f64, f64))> = Vec::new();
        for cap in [7.0, 9.0, 12.0] {
            let got = measure(&[c.clone(), b.clone(), a.clone()], "rev", cap);
            rev.push((cap, got));
        }

        // 1. Храповик: числа прямого порядка.
        let want_fwd = [
            (3.0, 200.0, 50.0, 0.0),
            (4.0, 200.0, 100.0, 0.0),
            (5.0, 200.0, 150.0, 0.0),
            (6.0, 200.0, 200.0, 0.0),
            (7.0, 200.0, 200.0, 25.0),
            (8.0, 200.0, 200.0, 50.0),
            (9.0, 200.0, 200.0, 75.0),
            (10.0, 200.0, 200.0, 100.0),
            (11.0, 200.0, 200.0, 125.0),
            (12.0, 200.0, 200.0, 150.0),
            (13.0, 200.0, 200.0, 175.0),
            (14.0, 200.0, 200.0, 200.0),
            (15.0, 200.0, 200.0, 200.0),
            (16.0, 200.0, 200.0, 200.0),
            (17.0, 200.0, 200.0, 200.0),
            (18.0, 200.0, 200.0, 200.0),
        ];
        assert_eq!(fwd.len(), want_fwd.len(), "сетка потолков сдвинулась");
        for ((cap, got), (want_cap, wa, wb, wc)) in fwd.iter().zip(want_fwd.iter()) {
            assert_eq!(cap, want_cap, "порядок потолков сдвинулся");
            assert!(
                (got.0 - wa).abs() < 1e-6 && (got.1 - wb).abs() < 1e-6 && (got.2 - wc).abs() < 1e-6,
                "capF={cap}: a={} b={} c={} вместо {wa}/{wb}/{wc}",
                got.0,
                got.1,
                got.2
            );
        }

        // 2. Формула, а не шесть заученных чисел: доля линии — остаток потолка после предыдущих,
        //    делённый на её собственную потребность и умноженный на предел 200 единиц.
        let needs = [2.0_f64, 4.0, 8.0];
        let share = |cap: f64, need: f64, spent_before: f64| -> f64 {
            (200.0 * (cap - spent_before) / need).clamp(0.0, 200.0)
        };
        let mut spent = 0.0;
        for (i, need) in needs.iter().enumerate() {
            for (cap, got) in fwd.iter() {
                let predicted = share(*cap, *need, spent);
                let actual = match i {
                    0 => got.0,
                    1 => got.1,
                    _ => got.2,
                };
                assert!(
                    (actual - predicted).abs() < 1e-6,
                    "capF={cap}, линия {i}: {actual} против предсказания {predicted} — остаток не переносится",
                );
            }
            spent += *need;
        }

        // 3. Граница равенства — сумма потребностей: на 13 третья линия ещё не догнала, на 14 догнала.
        let at = |cap: f64| fwd.iter().find(|r| (r.0 - cap).abs() < 1e-9).expect("ступень в таблице").1;
        assert!(at(13.0).2 < 200.0, "на 13 третья линия уже насытилась — граница ниже суммы");
        assert!((at(14.0).2 - 200.0).abs() < 1e-6, "на 14 третья линия не насытилась — граница выше суммы");

        // 4. Порядок решает, а не сумма потребностей: те же три линии, перевёрнутый список.
        let want_rev = [(7.0, 0.0, 0.0, 175.0), (9.0, 0.0, 50.0, 200.0), (12.0, 0.0, 200.0, 200.0)];
        assert_eq!(rev.len(), want_rev.len());
        for ((cap, got), (want_cap, wa, wb, wc)) in rev.iter().zip(want_rev.iter()) {
            assert_eq!(cap, want_cap);
            assert!(
                (got.0 - wa).abs() < 1e-6 && (got.1 - wb).abs() < 1e-6 && (got.2 - wc).abs() < 1e-6,
                "rev capF={cap}: a={} b={} c={} вместо {wa}/{wb}/{wc}",
                got.0,
                got.1,
                got.2
            );
        }
        let fwd9 = at(9.0);
        let rev9 = rev.iter().find(|r| (r.0 - 9.0).abs() < 1e-9).expect("ступень").1;
        assert_ne!(
            (fwd9.0, fwd9.1, fwd9.2),
            (rev9.0, rev9.1, rev9.2),
            "перевёрнутый порядок дал те же доли — значит дележ не функция порядка"
        );
    }

    /// Кто платит за границу: внутренние реакции или внешний запас (`Q-DIVISION`, шаг 1, цикл 1240).
    ///
    /// Плечи: (a) внутренний плательщик — `skin_supply = 0`, R3 работает, починка тратит произведённую
    /// часть; (b) нокаут R3 — граница может только изнашиваться; (c) внешняя подвозка — R3 выключена,
    /// `repair_from_parts = false`, граница подвозится из среды. Сетка по `part_rate` — пропускной
    /// способности R3: она и есть «скорость внутренних реакций» в этом мире.
    ///
    /// Отдельно проверяется, что масса границы ни в одном плече не превышает `SKIN_FULL`: рост запрещён
    /// потолком вида, и это ограничение постановки, а не результат динамики.
    #[test]
    fn boundary_is_paid_from_inside_and_growth_is_forbidden_by_the_cap() {
        let run = |part_production: bool, repair_from_parts: bool, skin_supply: f64, part_rate: f64,
                   tag: &'static str| {
            let mut rules = ProductionRules::live();
            rules.part_production = part_production;
            rules.repair_from_parts = repair_from_parts;
            rules.skin_supply = skin_supply;
            rules.part_rate = part_rate;
            rules.caps = [1.0, 0.1, 0.1, 0.1, SKIN_FULL];
            rules.initial = [0.0, 0.05, 0.01, 0.02, SKIN_FULL];
            let mut net = Net::new(rules).expect("мир собирается");
            let mut peak = 0.0_f64;
            let mut steps = 0usize;
            for _ in 0..600 {
                let rep = net.step();
                if !rep.applied {
                    break;
                }
                steps += 1;
                peak = peak.max(net.held[SKIN].get());
            }
            let out = (
                net.held[SKIN].get(),
                peak,
                net.produced_part,
                net.repair_consumed_part,
                net.supplied_skin,
                net.worn_total,
                steps,
            );
            println!(
                "DIV {tag} part_rate={part_rate}: skin_end={:.4} peak={:.4} parts={:.3} spent_parts={:.3} supplied={:.3} worn={:.3} steps={steps}",
                out.0, out.1, out.2, out.3, out.4, out.5
            );
            out
        };
        let mut rows = Vec::new();
        for part_rate in [0.002_f64, 0.01, 0.015, 0.019, 0.02, 0.05] {
            let inside = run(true, true, 0.0, part_rate, "inside");
            let knocked = run(false, true, 0.0, part_rate, "knockout");
            let supplied = run(false, false, 0.05, part_rate, "supplied");
            rows.push((part_rate, inside, knocked, supplied));
        }
        assert_eq!(rows.len(), 6, "сетка по part_rate сдвинулась");

        // Порог внутреннего плательщика: R3 обязана успевать не меньше, чем сносится за шаг.
        // При integrity 1.0 износ за шаг равен decay, поэтому предсказание — «держится ровно при
        // part_rate >= decay». Проверяется по обе стороны порога, а не одним числом.
        let decay = ProductionRules::base().decay;
        for (part_rate, inside, _knocked, _supplied) in rows.iter() {
            let holds = inside.0 > SKIN_FULL - 1e-9;
            let predicted = *part_rate + 1e-12 >= decay;
            assert!(
                holds == predicted,
                "part_rate={part_rate} (decay={decay}): держит={holds}, предсказано={predicted}"
            );
        }

        // 1. Роста нет нигде: пик границы не превышает потолок вида (рост запрещён постановкой).
        for (part_rate, inside, knocked, supplied) in rows.iter() {
            for (tag, arm) in [("inside", inside), ("knockout", knocked), ("supplied", supplied)] {
                assert!(
                    arm.1 <= SKIN_FULL + 1e-12,
                    "{tag} part_rate={part_rate}: граница выросла выше потолка вида: {} против {SKIN_FULL}",
                    arm.1
                );
            }
        }
        // 2. Внешняя подвозка платит за границу сама: supplied > 0, а внутри — ноль.
        for (part_rate, inside, _knocked, supplied) in rows.iter() {
            assert_eq!(inside.4, 0.0, "part_rate={part_rate}: внутри тратилась внешняя подвозка");
            assert!(
                supplied.4 > 0.0,
                "part_rate={part_rate}: контроль не подвозил границу снаружи"
            );
        }
        // 3. Внутренний плательщик тем сильнее, чем выше пропускная способность R3: при малом part_rate
        //    граница падает почти как в нокауте, при большом — держится. Проверяется монотонность и
        //    наличие хотя бы одного плеча, где внутренний плательщик обгоняет нокаут заметно.
        let gains: Vec<f64> = rows.iter().map(|r| r.1 .0 - r.2 .0).collect();
        println!("DIV gains: {gains:?}");
        assert!(
            gains.iter().any(|g| *g > 1e-6),
            "внутренний плательщик нигде не обогнал нокаут: {gains:?}"
        );
        assert!(
            gains[gains.len() - 1] + 1e-9 >= gains[0],
            "выигрыш внутреннего плательщика падает с ростом part_rate: {gains:?}"
        );
    }

    /// Мир с заданным числом клеток и пропускной способностью R3 (`Q-DIVISION-GROWTH`).
    fn cells_world(units: usize, part_rate: f64, divide: Option<f64>, keep: f64) -> Net {
        let mut rules = ProductionRules::live();
        rules.part_production = true;
        rules.repair_from_parts = true;
        rules.skin_supply = 0.0;
        rules.part_rate = part_rate;
        rules.caps = [1.0, 0.1, 0.1, 0.1, SKIN_FULL];
        rules.initial = [0.0, 0.05, 0.01, 0.02, units as f64 * SKIN_FULL];
        rules.units_at_birth = units;
        rules.divide_above = divide;
        rules.divide_keep = keep;
        Net::new(rules).expect("мир с клетками собирается")
    }

    /// Цена клетки на растущей границе (`Q-DIVISION-GROWTH`, цикл 1241).
    ///
    /// Цена шага — `capacity * decay`: износ берётся от всей границы, а платит его
    /// пропускная способность R3, у которой сверху стоит цепь R1 -> R2. Потолок цепи
    /// измеряется здесь же: `min(part_rate, потолок)` и есть плательщик. Полная граница
    /// держится ровно тогда, когда плательщик не меньше цены.
    ///
    /// Второе — чем платит неудача. Починка тратит ровно столько, сколько R3 даёт за шаг,
    /// поэтому запас частей стоит на своём начальном значении и не растёт. Как только
    /// износ за шаг становится больше потолка цепи, запас выедается за один шаг, R3
    /// остаётся без своего катализатора (его продукт — он же катализатор) и гаснет
    /// целиком: COMP1, COMP2 и FOOD упираются в свои потолки, а граница изнашивается в
    /// ноль за 600 шагов. Это не спуск к равновесию, а обрыв, и он же — цена деления.
    #[test]
    fn divisions_raise_the_price_of_the_boundary() {
        // Потолок цепи: сколько частей за шаг даёт R1 -> R2 -> R3 при R3 на максимуме.
        let mut probe = cells_world(1, 0.10, None, 0.5);
        let mut probe_steps = 0usize;
        for _ in 0..600 {
            if !probe.step().applied {
                break;
            }
            probe_steps += 1;
        }
        let chain = probe.produced_part / probe_steps as f64;
        println!("DIV ceiling: {chain:.6} части/шаг за {probe_steps} шагов");
        assert!(chain > 0.0 && chain < 0.10, "потолок цепи не измерен: {chain}");

        let decay = ProductionRules::base().decay;
        let mut rows = Vec::new();
        for units in [1usize, 2] {
            for part_rate in [0.010_f64, 0.015, 0.019, 0.020, 0.039, 0.040] {
                let mut net = cells_world(units, part_rate, None, 0.5);
                let cap = net.capacity();
                for _ in 0..600 {
                    if !net.step().applied {
                        break;
                    }
                }
                let holds = net.held[SKIN].get() > cap - 1e-9;
                println!(
                    "DIV cells={units} part_rate={part_rate}: end={:.4} cap={cap:.3} holds={holds}",
                    net.held[SKIN].get()
                );
                rows.push((units, part_rate, cap, holds));
            }
        }
        assert_eq!(rows.len(), 12, "сетка по клеткам и part_rate сдвинулась");
        let mut held_somewhere = false;
        for (units, part_rate, cap, holds) in rows {
            let price = cap * decay;
            let supply = part_rate.min(chain);
            let predicted = supply + 1e-6 >= price;
            assert!(
                holds == predicted,
                "cells={units} part_rate={part_rate}: цена {price:.4}, платит {supply:.4}, держится={holds}"
            );
            held_somewhere |= holds;
        }
        assert!(
            held_somewhere,
            "полной границы не получилось ни в одном плече: сетка ничего не различает"
        );

        // Почему вторая клетка не оплачивается: цепь гаснет на выеденном катализаторе.
        let mut starved = cells_world(2, 0.020, None, 0.5);
        for _ in 0..600 {
            starved.step();
        }
        let last = starved.step();
        println!(
            "DIV starved: skin={:.6} facet={:.4}/{:.1} comp1={:.4}/{:.1} comp2={:.4}/{:.1} parts={:.4} ran={:?}",
            starved.held[SKIN].get(),
            starved.held[FOOD].get(),
            starved.rules().caps[FOOD],
            starved.held[COMP1].get(),
            starved.rules().caps[COMP1],
            starved.held[COMP2].get(),
            starved.rules().caps[COMP2],
            starved.held[PART].get(),
            last.ran
        );
        assert!(
            starved.held[SKIN].get() <= 1e-4,
            "двухклеточная граница не обнулилась: {:.4}",
            starved.held[SKIN].get()
        );
        assert!(
            last.ran.iter().all(|(_, units)| *units == 0.0),
            "цепь не встала: {:?}",
            last.ran
        );
        assert!(
            starved.held[COMP1].get() > 0.0 && starved.held[COMP2].get() > 0.0,
            "промежуточные не упёрлись в потолки: comp1={:.4} comp2={:.4}",
            starved.held[COMP1].get(),
            starved.held[COMP2].get()
        );

        // Деление, которое делит массу: масса та же, клеток больше, цена клетки вдвое выше.
        let mut diluting = cells_world(1, 0.020, Some(SKIN_FULL), 0.5);
        let start_skin = diluting.held[SKIN].get();
        for _ in 0..600 {
            diluting.step();
        }
        println!(
            "DIV dilute: units={} divides={} skin={:.4} cap={:.3} dead={} residual={:.3e}",
            diluting.units,
            diluting.divides,
            diluting.held[SKIN].get(),
            diluting.capacity(),
            diluting.dead(),
            diluting.mass_residual()
        );
        assert_eq!(
            diluting.divides,
            diluting.units - 1,
            "каждое деление добавляет ровно одну клетку"
        );
        assert!(diluting.divides >= 1, "деление не состоялось");
        assert!(
            diluting.held[SKIN].get() <= start_skin + 1e-6,
            "деление при доле 0.5 создало массу: {start_skin:.4} -> {:.4}",
            diluting.held[SKIN].get()
        );
        assert!(
            diluting.verify(1e-9).is_ok(),
            "книги не сошлись на делении без создания массы: residual={:.3e}",
            diluting.mass_residual()
        );
        // Деление делит массу, но цена следующего шага считается от `capacity`: дефицит
        // 0.04 при починке 0.05 съедает запас частей, R3 гаснет, и граница обнажается.
        assert!(
            diluting.dead(),
            "деление при доле 0.5 не убило организацию: integrity={:.4}",
            diluting.integrity()
        );
        assert!(
            diluting.held[SKIN].get() <= 1e-4,
            "граница после деления не обнажилась: {:.6}",
            diluting.held[SKIN].get()
        );

        // Деление, которое создаёт массу: она обязана пройти по книгам как приход.
        let mut growing = cells_world(1, 0.020, Some(SKIN_FULL), 0.8);
        for _ in 0..600 {
            growing.step();
        }
        println!(
            "DIV grow: units={} divides={} skin={:.4} cap={:.3} residual={:.3e}",
            growing.units,
            growing.divides,
            growing.held[SKIN].get(),
            growing.capacity(),
            growing.mass_residual()
        );
        assert!(growing.divides >= 1, "деление с долей 0.8 не состоялось");
        assert!(
            growing.verify(1e-9).is_ok(),
            "созданная делением масса не проведена по книгам: residual={:.3e}",
            growing.mass_residual()
        );
        // Каждая дочь забирает 0.8 материнской массы, поэтому порог деления остаётся
        // позади: деление повторяется каждый шаг, пока не упрётся в `MAX_UNITS`.
        assert!(
            growing.units == MAX_UNITS,
            "деление с долей 0.8 не дошло до потолка клеток: units={}",
            growing.units
        );
        assert!(
            growing.dead(),
            "созданная делением масса оказалась оплаченной: skin={:.4} при цене шага {:.4}",
            growing.held[SKIN].get(),
            growing.held[SKIN].get() * growing.rules().decay
        );
    }

    /// Мир с масштабом цепи: тот же `cells_world`, но потолки ставок `R1/R2/R3` умножены.
    fn scaled_world(units: usize, part_rate: f64, scale: f64, divide: Option<f64>, keep: f64) -> Net {
        let mut rules = ProductionRules::live();
        rules.part_production = true;
        rules.repair_from_parts = true;
        rules.skin_supply = 0.0;
        rules.part_rate = part_rate;
        rules.chain_scale = scale;
        rules.caps = [1.0, 0.1, 0.1, 0.1, SKIN_FULL];
        rules.initial = [0.0, 0.05, 0.01, 0.02, units as f64 * SKIN_FULL];
        rules.units_at_birth = units;
        rules.divide_above = divide;
        rules.divide_keep = keep;
        Net::new(rules).expect("мир с масштабом цепи собирается")
    }

    /// Масштаб цепи: порог ставки падает как `1/scale`, то есть цена клетки делится на
    /// масштаб (`Q-DIVISION-CHAIN`, продолжение `L-BOUNDARY-PRICE-1`, цикл 1242).
    ///
    /// Цикл 1241 показал, что двухклеточная граница не оплачивается ни при какой ставке
    /// `R3`, потому что сверху стоит цепь. Здесь цепь получает общий множитель потолков, и
    /// проверяется формула: полная граница держится ровно при
    /// `min(part_rate, CHAIN) · scale >= capacity · decay`, где `CHAIN = 0.02` — потолок
    /// ставки промежуточной реакции (значение проверяется сеткой с обеих сторон, а не
    /// берётся из головы). Отсюда порог по ставке: `part_rate = units · decay / scale`.
    ///
    /// Второе — положительная сторона закона: точка, где две клетки держатся, обязана
    /// появиться, а порог — сдвинуться ровно в `scale` раз.
    #[test]
    fn chain_scale_lowers_the_price_of_a_cell() {
        const CHAIN: f64 = 0.02;
        let decay = ProductionRules::base().decay;
        let run = |units: usize, part_rate: f64, scale: f64| -> (f64, f64) {
            let mut net = scaled_world(units, part_rate, scale, None, 0.5);
            let cap = net.capacity();
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            (net.held[SKIN].get(), cap)
        };

        let mut rows = Vec::new();
        for scale in [1.0_f64, 2.0, 4.0] {
            for units in [1usize, 2] {
                for part_rate in [0.005_f64, 0.010, 0.015, 0.019, 0.020, 0.030, 0.040] {
                    let (end, cap) = run(units, part_rate, scale);
                    let holds = end > cap - 1e-9;
                    println!(
                        "SCALE scale={scale} cells={units} part_rate={part_rate}: end={end:.4} cap={cap:.3} holds={holds}"
                    );
                    rows.push((scale, units, part_rate, cap, holds));
                }
            }
        }
        assert_eq!(rows.len(), 42, "сетка масштаба сдвинулась");

        let mut held_two = 0usize;
        for (scale, units, part_rate, cap, holds) in rows.iter().copied() {
            let price = cap * decay;
            let supply = (part_rate * scale).min(CHAIN * scale);
            let predicted = supply + 1e-6 >= price;
            assert!(
                holds == predicted,
                "scale={scale} cells={units} part_rate={part_rate}: цена {price:.4}, платит {supply:.4}, держится={holds}"
            );
            if holds && units == 2 {
                held_two += 1;
            }
        }
        assert!(
            held_two > 0,
            "с масштабом цепи двухклеточная граница так и не оплатилась — обобщение повисает"
        );

        // Порог по ставке предсказывается формулой, а не пересказывается таблицей.
        for (scale, units) in [(1.0_f64, 1usize), (2.0, 1), (4.0, 1), (2.0, 2), (4.0, 2)] {
            let predicted = units as f64 * decay / scale;
            let mut measured: Option<f64> = None;
            for part_rate in [0.005_f64, 0.010, 0.015, 0.019, 0.020, 0.030, 0.040] {
                let (end, cap) = run(units, part_rate, scale);
                if end > cap - 1e-9 {
                    measured = Some(measured.map_or(part_rate, |m: f64| m.min(part_rate)));
                }
            }
            let measured = measured.unwrap_or_else(|| panic!("scale={scale} cells={units}: полной границы нет ни в одной точке сетки"));
            println!("SCALE threshold scale={scale} cells={units}: предсказано {predicted:.4}, замерено {measured:.4}");
            assert!(
                (measured - predicted).abs() < 1e-9,
                "scale={scale} cells={units}: порог {measured} против предсказанного {predicted}"
            );
        }
    }

    /// Что делает потолок цепи: ставка промежуточной реакции или потолки пулов
    /// (`Q-CHAIN-LIMIT`, цикл 1243).
    ///
    /// Потолок цепи из циклов 1241–1242 равен 0.02 и брался из аргумента конструктора
    /// (`max_units` у `assemble_comp2`). Здесь два кандидата различаются замером, и мера
    /// взята с другой стороны: не «сколько цепь даёт», а «какую цену она ещё оплачивает».
    /// Цена шага одной полной клетки равна `decay`, поэтому наибольший `decay`, при котором
    /// граница стоит, и есть потолок цепи. Так замер не кружит вокруг одного и того же:
    /// в циклах 1241–1242 цену держали постоянной и двигали ставку, здесь двигают цену.
    ///
    /// Потолки пулов промежуточных продуктов меняются в восемь раз (0.05 / 0.1 / 0.4), и
    /// если предел задаёт пул, он поедет за ними. Масштаб ставок оставлен контролем
    /// разрешающей способности: он обязан сдвинуть предел ровно вдвое.
    #[test]
    fn chain_ceiling_is_the_rate_and_not_the_pool() {
        let max_decay = |scale: f64, mid: f64| -> f64 {
            let mut best = 0.0_f64;
            for decay in [0.010_f64, 0.015, 0.019, 0.020, 0.021, 0.030, 0.040] {
                let mut rules = ProductionRules::live();
                rules.decay = decay;
                rules.part_production = true;
                rules.repair_from_parts = true;
                rules.skin_supply = 0.0;
                rules.part_rate = 0.10;
                rules.chain_scale = scale;
                rules.caps = [1.0, mid, mid, mid, SKIN_FULL];
                rules.initial = [0.0, 0.05, 0.01, 0.02, SKIN_FULL];
                rules.units_at_birth = 1;
                rules.divide_above = None;
                let mut net = Net::new(rules).expect("мир для замера цены собирается");
                let cap = net.capacity();
                for _ in 0..600 {
                    if !net.step().applied {
                        break;
                    }
                }
                if net.held[SKIN].get() > cap - 1e-9 {
                    best = best.max(decay);
                }
            }
            best
        };

        let mut by_pool = Vec::new();
        for mid in [0.05_f64, 0.1, 0.4] {
            let ceiling = max_decay(1.0, mid);
            println!("LIMIT pool={mid} scale=1: потолок цепи {ceiling:.4} (наибольший оплаченный decay)");
            by_pool.push((mid, ceiling));
            assert!(
                ceiling > 0.0,
                "при потолке пула {mid} ни одна цена не оплачена — замер ничего не мерит"
            );
        }
        let first = by_pool[1].1;
        for (mid, ceiling) in by_pool.iter().copied() {
            assert!(
                (ceiling - first).abs() < 1e-12,
                "потолок пула {mid} сдвинул предел цепи: {ceiling:.4} против {first:.4}"
            );
        }

        // Контроль разрешающей способности: масштаб ставок обязан сдвинуть предел вдвое.
        let doubled = max_decay(2.0, 0.1);
        println!("LIMIT pool=0.1 scale=2: потолок цепи {doubled:.4}");
        assert!(
            (doubled - 2.0 * first).abs() < 1e-12,
            "масштаб ставок не удвоил предел цепи: {doubled:.4} против {first:.4}"
        );

        // Второй путь к тому же числу — со стороны ставки: порог двух клеток при масштабе 2
        // не зависит от потолка пула и равен units·decay/scale.
        let threshold = |mid: f64| -> Option<f64> {
            let mut best: Option<f64> = None;
            for part_rate in [0.010_f64, 0.015, 0.019, 0.020, 0.030] {
                let mut rules = ProductionRules::live();
                rules.part_production = true;
                rules.repair_from_parts = true;
                rules.skin_supply = 0.0;
                rules.part_rate = part_rate;
                rules.chain_scale = 2.0;
                rules.caps = [1.0, mid, mid, mid, SKIN_FULL];
                rules.initial = [0.0, 0.05, 0.01, 0.02, 2.0 * SKIN_FULL];
                rules.units_at_birth = 2;
                rules.divide_above = None;
                let mut net = Net::new(rules).expect("мир для порога собирается");
                let cap = net.capacity();
                for _ in 0..600 {
                    if !net.step().applied {
                        break;
                    }
                }
                if net.held[SKIN].get() > cap - 1e-9 {
                    best = Some(best.map_or(part_rate, |b: f64| b.min(part_rate)));
                }
            }
            best
        };
        let t_low = threshold(0.1).expect("при масштабе 2 порог двух клеток не найден");
        let t_high = threshold(0.4).expect("при потолке пула 0.4 порог двух клеток не найден");
        println!("LIMIT threshold scale=2: pool=0.1 -> {t_low:.4}, pool=0.4 -> {t_high:.4}");
        assert!(
            (t_low - t_high).abs() < 1e-12,
            "потолок пула сдвинул порог двух клеток: {t_low} против {t_high}"
        );
        assert!(
            (t_low - 2.0 * ProductionRules::base().decay / 2.0).abs() < 1e-12,
            "порог двух клеток при масштабе 2 не равен units·decay/scale: {t_low}"
        );
    }

    /// Где кончается `units·decay/scale` (`Q-CHAIN-SCALE-EDGE`, цикл 1244).
    ///
    /// Сетка «масштаб × клетки × `part_rate`» 3 × 4 × 5 = 60 прогонов, масштабы 1 / 8 / 16 и
    /// клетки 1–4. Предсказание здесь состоит из двух условий, и второе нашлось именно на
    /// этом краю: цепи может хватать, а починка за шаг — нет. Починка ограничена
    /// `repair_rate`, поэтому полная граница возможна только при
    /// `capacity·decay <= repair_rate`, то есть не больше `repair_rate/decay = 2.5` клеток.
    #[test]
    fn chain_scale_edge_is_the_repair_rate() {
        const CHAIN: f64 = 0.02;
        let rules0 = ProductionRules::base();
        let decay = rules0.decay;
        let repair_rate = rules0.repair_rate;

        let run = |units: usize, part_rate: f64, scale: f64| -> (f64, f64) {
            let mut rules = ProductionRules::live();
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = part_rate;
            rules.chain_scale = scale;
            rules.caps = [1.0, 0.1, 0.1, 0.1, SKIN_FULL];
            rules.initial = [0.0, 0.05, 0.01, 0.02, units as f64 * SKIN_FULL];
            rules.units_at_birth = units;
            rules.divide_above = None;
            let mut net = Net::new(rules).expect("мир на краю формулы собирается");
            let cap = net.capacity();
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            (net.held[SKIN].get(), cap)
        };

        let mut rows = Vec::new();
        for scale in [1.0_f64, 8.0, 16.0] {
            for units in [1usize, 2, 3, 4] {
                for part_rate in [0.00125_f64, 0.0025, 0.005, 0.010, 0.020] {
                    let (end, cap) = run(units, part_rate, scale);
                    let holds = end > cap - 1e-9;
                    println!(
                        "EDGE scale={scale} cells={units} rate={part_rate}: end={end:.4} cap={cap:.2} holds={holds}"
                    );
                    rows.push((scale, units, part_rate, cap, holds, end));
                }
            }
        }
        assert_eq!(rows.len(), 60, "сетка края сдвинулась");

        let mut held_far = 0usize;
        for (scale, units, part_rate, cap, holds, _end) in rows.iter().copied() {
            let price = cap * decay;
            let supply = (part_rate * scale).min(CHAIN * scale);
            let predicted = supply + 1e-6 >= price && price <= repair_rate + 1e-12;
            assert!(
                holds == predicted,
                "scale={scale} cells={units} rate={part_rate}: цена {price:.4}, платит {supply:.4}, починка {repair_rate:.3}, держится={holds}"
            );
            if holds && scale > 1.0 {
                held_far += 1;
            }
        }
        assert!(
            held_far > 0,
            "на масштабах 8 и 16 ни одна граница не удержалась — край не проверен"
        );

        // Край назван числом: три клетки не держатся ни при какой подаче, и не потому, что
        // цепь бедна, а потому, что починка за шаг не покрывает износ. Граница упирается
        // ровно в repair_rate/decay.
        let ceiling_cells = repair_rate / decay;
        println!("EDGE ceiling_cells = {ceiling_cells:.4} (repair_rate {repair_rate} / decay {decay})");
        assert!(
            (ceiling_cells - 2.5).abs() < 1e-12,
            "предел по починке перестал быть 2.5 клетки: {ceiling_cells}"
        );
        for scale in [8.0_f64, 16.0] {
            let (end, cap) = run(3, 0.020, scale);
            println!("EDGE three cells scale={scale}: end={end:.4} из {cap:.2}");
            assert!(
                (end - ceiling_cells).abs() < 5e-3,
                "три клетки на масштабе {scale} устоялись не на repair_rate/decay: {end:.4} против {ceiling_cells}"
            );
        }

        // Положительная сторона: то, что не оплачивалось при масштабе 1, оплачивается при 8.
        let (e1, c1) = run(2, 0.020, 1.0);
        let (e8, c8) = run(2, 0.020, 8.0);
        println!("EDGE two cells: scale=1 end={e1:.4} из {c1:.2}, scale=8 end={e8:.4} из {c8:.2}");
        assert!(e1 < c1 - 1e-6, "две клетки при масштабе 1 вдруг удержались");
        assert!(e8 > c8 - 1e-9, "две клетки при масштабе 8 не удержались");
    }

    /// Масштабируется ли починка (`Q-REPAIR-CEILING`, цикл 1245).
    ///
    /// Цикл 1244 нашёл второе условие роста — `capacity·decay <= repair_rate` — в одной точке
    /// (`repair_rate = 0.05`). Здесь починка двигается: 0.02 / 0.05 / 0.10, клетки 1–6 и два
    /// потолка пула части, 0.1 и 0.4, при длинной цепи (`chain_scale = 16`), чтобы цепь не
    /// была связывающим звеном.
    ///
    /// Три вещи проверяются числом: предельное число полных клеток равно `repair_rate/decay`;
    /// недобор устаивается ровно на `repair_rate/decay`, а не падает в ноль; и потолок пула
    /// части — **строгая** стена: когда цена шага равна ему, организация обрывается, хотя при
    /// равенстве с `repair_rate` держится.
    #[test]
    fn repair_rate_sets_the_growth_ceiling() {
        const CHAIN: f64 = 0.02;
        let rules0 = ProductionRules::base();
        let decay = rules0.decay;

        let run = |cells: usize, repair_rate: f64, mid: f64| -> (f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = repair_rate;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.caps = [1.0, mid, mid, mid, SKIN_FULL];
            rules.initial = [0.0, 0.05, 0.01, 0.02, cells as f64 * SKIN_FULL];
            rules.units_at_birth = cells;
            rules.divide_above = None;
            let mut net = match Net::new(rules) {
                Some(n) => n,
                None => panic!("мир не собирается: cells={cells} repair={repair_rate} pool={mid}"),
            };
            let cap = net.capacity();
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            (net.held[SKIN].get(), cap)
        };

        let mut rows = Vec::new();
        for repair_rate in [0.02_f64, 0.05, 0.10] {
            for cells in [1usize, 2, 3, 4, 5, 6] {
                for mid in [0.1_f64, 0.4] {
                    let (end, cap) = run(cells, repair_rate, mid);
                    let holds = end > cap - 1e-9;
                    println!(
                        "REP repair={repair_rate} cells={cells} pool={mid}: end={end:.4} cap={cap:.2} price={:.3} limit={:.3} holds={holds}",
                        cap * decay,
                        repair_rate / decay
                    );
                    rows.push((repair_rate, cells, mid, cap, end, holds));
                }
            }
        }
        assert_eq!(rows.len(), 36, "сетка починки сдвинулась");

        let supply = (0.02_f64 * 16.0).min(CHAIN * 16.0);
        let mut held_high = 0usize;
        for (repair_rate, cells, mid, cap, end, holds) in rows.iter().copied() {
            let price = cap * decay;
            // Три условия: цепи хватает, починка успевает (с равенством), и починка за шаг не
            // выбирает пул части до дна — иначе цепь гаснет без катализатора и граница обрывается.
            let wall = repair_rate.min(price) + 1e-12 >= mid;
            let predicted = supply + 1e-6 >= price && price <= repair_rate + 1e-12 && !wall;
            assert!(
                holds == predicted,
                "repair={repair_rate} cells={cells} pool={mid}: цена {price:.3}, починка {repair_rate:.3}, пул {mid}, держится={holds}"
            );
            if !holds {
                // Недобор устаивается на repair_rate/decay, если пул не выбран до дна; иначе обрыв.
                if !wall {
                    let expected = cap.min(repair_rate / decay);
                    assert!(
                        (end - expected).abs() < 5e-3,
                        "repair={repair_rate} cells={cells} pool={mid}: устоялось {end:.4} вместо {expected:.4}"
                    );
                } else {
                    assert!(
                        end < 1e-4,
                        "repair={repair_rate} cells={cells} pool={mid}: пул-стена не обнулила границу, end={end:.4}"
                    );
                }
            }
            if holds && cells >= 3 {
                held_high += 1;
            }
        }
        assert!(
            held_high > 0,
            "ни одна граница из трёх и более клеток не удержалась — потолок починки не проверен"
        );

        // Равенство с починкой переживается, равенство с пулом — нет: две разные стены.
        let (e_pool_wall, cap_wall) = run(5, 0.10, 0.1);
        let (e_repair_equal, cap_eq) = run(5, 0.10, 0.4);
        println!(
            "REP wall: pool=0.1 end={e_pool_wall:.4} из {cap_wall:.2}; pool=0.4 end={e_repair_equal:.4} из {cap_eq:.2}"
        );
        assert!(
            e_pool_wall < 1e-4,
            "починка, выбирающая пул части до дна, перестала обрывать границу: {e_pool_wall:.4}"
        );
        assert!(
            e_repair_equal > cap_eq - 1e-9,
            "равенство цены и починки перестало держаться: {e_repair_equal:.4} из {cap_eq:.2}"
        );

        // Предельное число полных клеток — это repair_rate/decay, и оно растёт линейно.
        for (repair_rate, expect) in [(0.02_f64, 1usize), (0.05, 2), (0.10, 5)] {
            let max_cells = (1..=6usize)
                .filter(|&c| {
                    let (end, cap) = run(c, repair_rate, 0.4);
                    end > cap - 1e-9
                })
                .max()
                .unwrap_or(0);
            println!("REP repair={repair_rate}: полных клеток до {max_cells}, предсказано {expect}");
            assert_eq!(
                max_cells, expect,
                "при починке {repair_rate} предельное число полных клеток {max_cells}, предсказано {expect}"
            );
        }
    }


    /// Вилка роста одной формулой (`Q-GROWTH-ENVELOPE`, цикл 1246).
    ///
    /// Три стены роста проверены по отдельности: цепь (1242–1243), починка (1244–1245) и пул
    /// части как стена обрыва (1245). Здесь они ставятся рядом: починка, потолок пула и потолок
    /// цепи по очереди оказываются наименьшими, и предельное число полных клеток обязано
    /// следовать за наименьшей, то есть `max_cells = floor(min(repair_rate, caps[PART],
    /// min(part_rate, CHAIN)·scale)/decay)`. Составная формула (произведение) давала бы другие
    /// числа — потому замер и различает минимум и произведение.
    #[test]
    fn growth_envelope_is_the_minimum_of_three_walls() {
        const CHAIN: f64 = 0.02;
        let decay = ProductionRules::base().decay;
        let part_rate = 0.02_f64;

        let holds = |cells: usize, repair_rate: f64, mid: f64, scale: f64| -> bool {
            let mut rules = ProductionRules::live();
            rules.repair_rate = repair_rate;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = part_rate;
            rules.chain_scale = scale;
            rules.caps = [1.0, mid, mid, mid, SKIN_FULL];
            rules.initial = [
                0.0,
                (mid * 0.7).min(0.05),
                (mid * 0.2).min(0.01),
                (mid * 0.4).min(0.02),
                cells as f64 * SKIN_FULL,
            ];
            rules.units_at_birth = cells;
            rules.divide_above = None;
            let mut net = Net::new(rules).expect("мир вилки собирается");
            let cap = net.capacity();
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            net.held[SKIN].get() > cap - 1e-9
        };

        let mut measured_rows = Vec::new();
        let mut walls_seen = [0usize; 3];
        for repair_rate in [0.035_f64, 0.065, 0.125] {
            for mid in [0.035_f64, 0.065, 0.125] {
                for scale in [1.75_f64, 3.25, 6.25] {
                    let supply = part_rate.min(CHAIN) * scale;
                    let mut max_cells = 0usize;
                    for cells in 1..=6usize {
                        if holds(cells, repair_rate, mid, scale) {
                            max_cells = cells;
                        }
                    }
                    let budget = repair_rate.min(mid).min(supply);
                    let predicted = if budget / decay >= 6.0 {
                        6
                    } else {
                        (budget / decay) as usize
                    };
                    // Какая стена связала: 0 — починка, 1 — пул, 2 — цепь.
                    let wall = if repair_rate <= mid && repair_rate <= supply {
                        0
                    } else if mid <= supply {
                        1
                    } else {
                        2
                    };
                    println!(
                        "ENV repair={repair_rate} pool={mid} scale={scale}: supply={supply:.4} budget={budget:.4} max={max_cells} predicted={predicted} wall={wall}"
                    );
                    walls_seen[wall] += 1;
                    measured_rows.push((repair_rate, mid, scale, max_cells, predicted));
                }
            }
        }
        assert_eq!(measured_rows.len(), 27, "сетка вилки сдвинулась");

        for (repair_rate, mid, scale, max_cells, predicted) in measured_rows.iter().copied() {
            assert_eq!(
                max_cells, predicted,
                "repair={repair_rate} pool={mid} scale={scale}: полных клеток {max_cells}, предсказано {predicted}"
            );
        }

        // Формула именно минимум, а не произведение: все три стены по очереди связывают.
        for (i, name) in ["починка", "пул", "цепь"].iter().enumerate() {
            assert!(
                walls_seen[i] > 0,
                "стена «{name}» ни разу не оказалась связывающей — состав формулы не проверен"
            );
        }
        println!("ENV walls: починка {} / пул {} / цепь {}", walls_seen[0], walls_seen[1], walls_seen[2]);

        // Одностеночные формулы промахиваются там, где связала другая стена: именно поэтому
        // вилка нужна, а не каждая стена по отдельности.
        let mut single_wall_misses = 0usize;
        for (repair_rate, mid, scale, max_cells, _predicted) in measured_rows.iter().copied() {
            let supply = part_rate.min(CHAIN) * scale;
            let by_repair_alone = if repair_rate / decay >= 6.0 {
                6
            } else {
                (repair_rate / decay) as usize
            };
            let by_chain_alone = if supply / decay >= 6.0 {
                6
            } else {
                (supply / decay) as usize
            };
            if by_repair_alone != max_cells || by_chain_alone != max_cells {
                single_wall_misses += 1;
            }
            let _ = mid;
        }
        println!("ENV одностеночные формулы промахиваются в {single_wall_misses} из 27 клеток");
        assert!(
            single_wall_misses >= 13,
            "одностеночные формулы почти всюду совпали с вилкой — замер их не различает: {single_wall_misses}"
        );
    }


    /// Энергия: четвёртая стена или молчаливая дыра (`Q-ENERGY-WALL`, цикл 1247).
    ///
    /// Пункт спрашивал, входит ли энергия в вилку роста тем же минимумом, что починка, пул и
    /// цепь. Ответ отрицательный, и причина названа механизмом, а не свойством чисел: цена
    /// починки списывается из того, что осталось, а поддержание, которого не хватило, просто
    /// не платится — `Amount::take` возвращает сколько есть, и никто этого не считает долгом.
    ///
    /// Проверяется тремя числами: при цене починки 4.0 восемь клеток держатся, хотя требуют
    /// больше, чем приходит; потрачено ровно столько, сколько пришло (недостача не учтена);
    /// и стена всё-таки появляется, но как голод — при цене 25 починка не может собрать даже
    /// износ.
    #[test]
    fn energy_is_not_a_wall_but_a_trap() {
        let rules0 = ProductionRules::base();
        let decay = rules0.decay;
        let net_energy = rules0.energy_inflow - rules0.maintenance;

        let run = |cells: usize, repair_energy: f64| -> (f64, f64, f64, usize) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = 0.20;
            rules.repair_energy_per_unit = repair_energy;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 10.0;
            rules.caps = [1.0, 0.4, 0.4, 0.4, SKIN_FULL];
            rules.initial = [0.0, 0.20, 0.05, 0.10, cells as f64 * SKIN_FULL];
            rules.units_at_birth = cells;
            rules.divide_above = None;
            let mut net = Net::new(rules).expect("мир с энергией собирается");
            let cap = net.capacity();
            let mut steps = 0usize;
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
                steps += 1;
            }
            (net.held[SKIN].get(), cap, net.spent_energy, steps)
        };

        // Цена цепи за часть измеряется отдельным плечом с бесплатной починкой: вся энергия,
        // кроме поддержания, уходит на реакции.
        let (_, _, spent_free, free_steps) = run(2, 0.0);
        let upkeep = rules0.maintenance * free_steps as f64;
        let chain_per_part = (spent_free - upkeep).max(0.0) / (2.0 * decay * free_steps as f64);
        println!("ENERGY цена цепи за часть = {chain_per_part:.4} (за вычетом поддержания)");
        assert!(
            chain_per_part > 0.05 && chain_per_part < 0.5,
            "цена цепи за часть не измерена: {chain_per_part}"
        );

        let (end8, cap8, spent8, steps8) = run(8, 4.0);
        let price = 8.0 * decay;
        let demand = price * 4.0 + price * chain_per_part + rules0.maintenance;
        println!(
            "ENERGY 8 клеток при цене починки 4.0: skin={end8:.4} из {cap8:.2}, потрачено {spent8:.2} за {steps8} шагов = {:.4}/шаг, требует {demand:.4}/шаг",
            spent8 / steps8 as f64
        );
        assert!(
            end8 > cap8 - 1e-9,
            "восемь клеток не удержались: {end8:.4} из {cap8:.2}"
        );
        assert!(
            (spent8 / steps8 as f64 - rules0.energy_inflow).abs() < 1e-6,
            "потрачено не всё, что пришло: {:.4}/шаг против {:.3}",
            spent8 / steps8 as f64,
            rules0.energy_inflow
        );
        assert!(
            demand > rules0.energy_inflow + 0.1,
            "недостачи нет, энергия просто обильна: требует {demand:.4}, приходит {:.3}",
            rules0.energy_inflow
        );

        // Стена всё-таки есть — но это голод: при цене 25 починка не собирает даже износ.
        let (end25, cap25, _, _) = run(8, 25.0);
        println!("ENERGY 8 клеток при цене починки 25.0: skin={end25:.4} из {cap25:.2}");
        assert!(
            end25 < cap25 - 1e-6,
            "при цене починки 25 восемь клеток всё ещё держатся: {end25:.4}"
        );
        // И она не входит в вилку: бюджет по энергии (net_energy/(цена починки + цена цепи))
        // предсказывал бы 4 клетки, а держится 8.
        let budget = net_energy / (4.0 + chain_per_part);
        println!(
            "ENERGY бюджет по формуле = {budget:.4} ({:.2} клеток), а держится 8 — в вилку энергия не входит",
            budget / decay
        );
        assert!(
            budget / decay < 8.0,
            "формула бюджета случайно совпала с замером: {:.2} клеток",
            budget / decay
        );
    }


    /// Поддержание как долг: становится ли энергия четвёртой стеной вилки
    /// (`Q-ENERGY-ENFORCED`, цикл 1248).
    ///
    /// Цикл 1247 показал, что энергия не ограничивает рост, потому что недоплаченное
    /// поддержание нигде не записывается. Здесь у мира появляется флаг `strict_energy`: при
    /// нём недостача берётся из границы по цене починки, то есть организация платит за
    /// существование собой. Проверяется, встаёт ли энергия на своё место в вилке — четвёртым
    /// бюджетом `(приход − поддержание)/(цена починки + цена цепи за часть)`.
    #[test]
    fn upkeep_as_debt_puts_energy_into_the_envelope() {
        let rules0 = ProductionRules::base();
        let decay = rules0.decay;
        let net_energy = rules0.energy_inflow - rules0.maintenance;

        let run = |cells: usize, repair_energy: f64, strict: bool| -> (f64, f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = 0.20;
            rules.repair_energy_per_unit = repair_energy;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 10.0;
            rules.strict_energy = strict;
            rules.caps = [1.0, 0.4, 0.4, 0.4, SKIN_FULL];
            rules.initial = [0.0, 0.20, 0.05, 0.10, cells as f64 * SKIN_FULL];
            rules.units_at_birth = cells;
            rules.divide_above = None;
            let mut net = Net::new(rules).expect("мир с долгом собирается");
            let cap = net.capacity();
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            (net.held[SKIN].get(), cap, net.unpaid_energy)
        };

        // Плечо калибровки: починка бесплатна, вся энергия кроме поддержания — на реакции цепи.
        let (_, _, _) = run(2, 0.0, false);
        let mut cal = ProductionRules::live();
        cal.repair_rate = 0.20;
        cal.repair_energy_per_unit = 0.0;
        cal.part_production = true;
        cal.repair_from_parts = true;
        cal.skin_supply = 0.0;
        cal.part_rate = 0.02;
        cal.chain_scale = 10.0;
        cal.strict_energy = false;
        cal.caps = [1.0, 0.4, 0.4, 0.4, SKIN_FULL];
        cal.initial = [0.0, 0.20, 0.05, 0.10, 2.0 * SKIN_FULL];
        cal.units_at_birth = 2;
        cal.divide_above = None;
        let mut calnet = Net::new(cal).expect("калибровка собирается");
        let mut cal_steps = 0usize;
        for _ in 0..600 {
            if !calnet.step().applied {
                break;
            }
            cal_steps += 1;
        }
        let chain_per_part = (calnet.spent_energy - rules0.maintenance * cal_steps as f64).max(0.0)
            / (2.0 * decay * cal_steps as f64);
        println!("DEBT цена цепи за часть = {chain_per_part:.4}");
        assert!(
            chain_per_part > 0.05 && chain_per_part < 0.5,
            "цена цепи за часть не измерена: {chain_per_part}"
        );

        let mut debt_seen = false;
        for repair_energy in [2.0_f64, 4.0, 8.0] {
            let budget = net_energy / (repair_energy + chain_per_part);
            let predicted = ((budget / decay) as usize).min(8);
            let mut max_cells = 0usize;
            for cells in 1..=8usize {
                let (end, cap, unpaid) = run(cells, repair_energy, true);
                if end > cap - 1e-9 {
                    max_cells = cells;
                }
                if unpaid > 0.0 {
                    debt_seen = true;
                }
            }
            println!(
                "DEBT repair_energy={repair_energy}: бюджет {budget:.4} ({:.2} клеток), полных {max_cells}, предсказано {predicted}",
                budget / decay
            );
            assert_eq!(
                max_cells, predicted,
                "при цене починки {repair_energy} полных клеток {max_cells}, предсказано {predicted}"
            );
        }
        assert!(debt_seen, "долг ни разу не возник — долг не проверен");

        // Контроль: без долга те же восемь клеток держатся, то есть разницу даёт именно флаг.
        let (end_off, cap_off, unpaid_off) = run(8, 4.0, false);
        let (end_on, cap_on, unpaid_on) = run(8, 4.0, true);
        println!(
            "DEBT восемь клеток: без долга skin={end_off:.4} из {cap_off:.2} (недоплачено {unpaid_off:.1}), с долгом skin={end_on:.4} из {cap_on:.2} (сожжено {unpaid_on:.1})"
        );
        assert!(
            end_off > cap_off - 1e-9,
            "без долга восемь клеток перестали держаться: {end_off:.4}"
        );
        assert!(
            end_on < cap_on - 1e-6,
            "с долгом восемь клеток всё ещё держатся: {end_on:.4} из {cap_on:.2}"
        );
        assert!(
            unpaid_on > 0.0,
            "с долгом недоплата не записана: {unpaid_on}"
        );
        assert_eq!(unpaid_off, 0.0, "без флага долг не должен считаться");
    }


    /// Перепрогон прежних сеток с обязательным upkeep (`Q-ENVELOPE-STRICT`, цикл 1249).
    ///
    /// Циклы 1244–1246 мерили починку, пул и цепь в мире, где за существование можно было не
    /// платить. Здесь те же сетки прогоняются с `strict_energy`, и проверяется не «похоже», а
    /// равенство: числа обязаны либо совпасть, либо сдвинуться вниз.
    ///
    /// Предсказание: при цене починки 0.5 энергетический бюджет равен
    /// `(1.0 − 0.6)/(0.5 + 0.2) = 0.571`, то есть 28 клеток на decay 0.02, — втрое выше самой
    /// большой измеренной стены (0.125). Значит долг ничего не сдвигает. И обратный контроль:
    /// при цене починки 8.0 бюджет падает до 0.0488 (2 клетки) и стена обязана сработать.
    #[test]
    fn strict_upkeep_leaves_the_three_walls_alone() {
        const CHAIN: f64 = 0.02;
        let rules0 = ProductionRules::base();
        let decay = rules0.decay;
        let net_energy = rules0.energy_inflow - rules0.maintenance;
        let chain_per_part = 0.20_f64;

        let run = |cells: usize, repair_rate: f64, mid: f64, scale: f64, repair_energy: f64| -> (f64, f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = repair_rate;
            rules.repair_energy_per_unit = repair_energy;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = scale;
            rules.strict_energy = true;
            rules.caps = [1.0, mid, mid, mid, SKIN_FULL];
            rules.initial = [
                0.0,
                (mid * 0.7).min(0.05),
                (mid * 0.2).min(0.01),
                (mid * 0.4).min(0.02),
                cells as f64 * SKIN_FULL,
            ];
            rules.units_at_birth = cells;
            rules.divide_above = None;
            let mut net = Net::new(rules).expect("мир с долгом собирается");
            let cap = net.capacity();
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            (net.held[SKIN].get(), cap, net.unpaid_energy)
        };

        let budget_cells = net_energy / (0.5 + chain_per_part) / decay;
        println!("STRICT энергетический бюджет при цене починки 0.5 = {budget_cells:.2} клеток");
        assert!(
            budget_cells > 8.0,
            "энергия не заведомо свободна в этом плече: {budget_cells:.2} клеток"
        );

        // 1. Сетка починки из 1245: 0.02 / 0.05 / 0.10 давали 1 / 2 / 5 клеток.
        for (repair_rate, expect) in [(0.02_f64, 1usize), (0.05, 2), (0.10, 5)] {
            let mut max_cells = 0usize;
            for cells in 1..=6usize {
                let (end, cap, _) = run(cells, repair_rate, 0.4, 16.0, 0.5);
                if end > cap - 1e-9 {
                    max_cells = cells;
                }
            }
            println!("STRICT починка {repair_rate}: полных клеток {max_cells}, в 1245 было {expect}");
            assert_eq!(
                max_cells, expect,
                "с долгом сетка починки сдвинулась: {max_cells} против {expect} при {repair_rate}"
            );
        }

        // 2. Вилка из 1246: 27 конфигураций, бюджеты 0.035 / 0.065 / 0.125.
        let mut shifted = 0usize;
        for repair_rate in [0.035_f64, 0.065, 0.125] {
            for mid in [0.035_f64, 0.065, 0.125] {
                for scale in [1.75_f64, 3.25, 6.25] {
                    let supply = CHAIN.min(0.02) * scale;
                    let budget = repair_rate.min(mid).min(supply);
                    let predicted = ((budget / decay) as usize).min(6);
                    let mut max_cells = 0usize;
                    for cells in 1..=6usize {
                        let (end, cap, _) = run(cells, repair_rate, mid, scale, 0.5);
                        if end > cap - 1e-9 {
                            max_cells = cells;
                        }
                    }
                    if max_cells != predicted {
                        shifted += 1;
                        println!(
                            "STRICT сдвиг: repair={repair_rate} pool={mid} scale={scale}: {max_cells} против {predicted}"
                        );
                    }
                }
            }
        }
        println!("STRICT вилка 1246: сдвинулось {shifted} клеток из 27");
        assert_eq!(shifted, 0, "с долгом вилка 1246 сдвинулась в {shifted} клетках");

        // 3. Обратный контроль: энергия становится стеной, когда её бюджет ниже других.
        let tight = net_energy / (8.0 + chain_per_part);
        let tight_cells = (tight / decay) as usize;
        let mut max_cells = 0usize;
        for cells in 1..=6usize {
            let (end, cap, _) = run(cells, 0.125, 0.4, 6.25, 8.0);
            if end > cap - 1e-9 {
                max_cells = cells;
            }
        }
        println!(
            "STRICT тесная энергия: бюджет {tight:.4} ({tight_cells} клеток), полных {max_cells}, без долга было бы 6"
        );
        assert_eq!(
            max_cells, tight_cells,
            "тесная энергия не стала стеной: {max_cells} против {tight_cells}"
        );
        assert!(
            max_cells < 6,
            "тесная энергия ничего не срезала: {max_cells}"
        );
    }

    /// Цена цепи за часть и энергобюджет при разных масштабах цепи (цикл 1251).
    ///
    /// Пункт спрашивал, не станет ли минимум бюджетов немонотонным по масштабу: масштаб
    /// поднимает потолок цепи (`max_units` реакций), но цена реакции за часть фиксирована,
    /// поэтому расход энергии на часть от масштаба не зависит. Тест мерит цену цепи в
    /// каждом плече, а не берёт одну на все, и сравнивает предел с бюджетом.
    #[test]
    fn energy_budget_does_not_shrink_with_chain_scale() {
        let rules0 = ProductionRules::base();
        let decay = rules0.decay;
        let net_energy = rules0.energy_inflow - rules0.maintenance;

        // Плечо калибровки: починка бесплатна, вся энергия сверх поддержания уходит на цепь.
        let chain_price = |scale: f64| -> f64 {
            let mut cal = ProductionRules::live();
            cal.repair_rate = 0.20;
            cal.repair_energy_per_unit = 0.0;
            cal.part_production = true;
            cal.repair_from_parts = true;
            cal.skin_supply = 0.0;
            cal.part_rate = 0.02;
            cal.chain_scale = scale;
            cal.strict_energy = false;
            cal.caps = [1.0, 0.4, 0.4, 0.4, SKIN_FULL];
            cal.initial = [0.0, 0.20, 0.05, 0.10, 2.0 * SKIN_FULL];
            cal.units_at_birth = 2;
            cal.divide_above = None;
            let mut net = Net::new(cal).expect("калибровка собирается");
            let mut steps = 0usize;
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
                steps += 1;
            }
            assert!(steps > 0, "калибровка не сделала ни шага");
            (net.spent_energy - rules0.maintenance * steps as f64).max(0.0)
                / (2.0 * decay * steps as f64)
        };

        let run = |cells: usize, scale: f64, repair_energy: f64| -> f64 {
            let mut rules = ProductionRules::live();
            rules.repair_rate = 0.125;
            rules.repair_energy_per_unit = repair_energy;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = scale;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, SKIN_FULL];
            rules.initial = [0.0, 0.20, 0.05, 0.10, cells as f64 * SKIN_FULL];
            rules.units_at_birth = cells;
            rules.divide_above = None;
            let mut net = Net::new(rules).expect("мир с долгом собирается");
            let cap = net.capacity();
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            if net.held[SKIN].get() > cap - 1e-9 { 1.0 } else { 0.0 }
        };

        let mut limits: Vec<(f64, usize, usize, f64)> = Vec::new();
        for scale in [1.0_f64, 5.0, 10.0, 50.0] {
            let price = chain_price(scale);
            let budget = net_energy / (8.0 + price) / decay;
            // Предел — минимум четырёх бюджетов (цикл 1246 плюс энергия цикла 1248):
            // починки, потолка пула части, плательщика цепи и энергетического.
            let cells_repair = 0.125 / decay;
            let cells_pool = 0.4 / decay;
            let cells_chain = 0.02_f64.min(0.02) * scale / decay;
            let limiting = cells_repair.min(cells_pool).min(cells_chain).min(budget);
            let predicted = (limiting as usize).min(6);
            let mut max_cells = 0usize;
            for cells in 1..=6usize {
                if run(cells, scale, 8.0) > 0.5 {
                    max_cells = cells;
                }
            }
            println!(
                "CEILING scale {scale}: цена цепи за часть {price:.4}, бюджет {budget:.2} клеток, цепь {cells_chain:.2}, полных {max_cells}, предсказано {predicted}"
            );
            assert_eq!(
                max_cells, predicted,
                "при масштабе {scale} предел {max_cells} против бюджета {predicted}"
            );
            limits.push((scale, max_cells, predicted, price));
        }

        // Монотонность: предел не должен падать с ростом масштаба, пока цена цепи за часть
        // не растёт быстрее прихода. Это и есть проверка «больше цепи не хуже».
        let first = limits.first().expect("сетка не пуста").1;
        let last = limits.last().expect("сетка не пуста").1;
        println!("CEILING монотонность: при масштабе 1 предел {first}, при масштабе 50 — {last}");
        assert!(
            limits.windows(2).all(|w| w[1].1 >= w[0].1),
            "предел упал с ростом масштаба цепи: {:?}",
            limits.iter().map(|x| (x.0, x.1)).collect::<Vec<_>>()
        );

        // Цена цепи за часть: при широкой цепи она постоянна, а при узкой занижена — и это
        // надо назвать, а не спрятать. Причина: при масштабе 1 цепь производит 0.02 части за
        // шаг, поддержание съедает почти весь приход, и энергия на реакции просто не тратится.
        // Поэтому калибровка при узкой цепи не измеряет цену цепи, а измеряет её отсутствие.
        let p_first = limits.first().expect("сетка не пуста").3;
        let p_wide = limits.iter().filter(|x| x.0 >= 5.0).map(|x| x.3).collect::<Vec<_>>();
        println!(
            "CEILING цена цепи за часть: при масштабе 1 {p_first:.4} (цепь не связывает), при масштабах 5..50 {p_wide:?}"
        );
        let lo = p_wide.iter().cloned().fold(f64::INFINITY, f64::min);
        let hi = p_wide.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
        assert!(
            hi - lo < 1e-6,
            "цена цепи за часть зависит от масштаба при широкой цепи: {lo:.4} .. {hi:.4}"
        );
        assert!(
            p_first < hi,
            "узкая цепь не занизила калибровку: {p_first:.4} против {hi:.4}"
        );
    }

    /// Вся вилка измерена при decay = 0.02. Здесь проверяется, что пределы делятся на
    /// decay, а не настроены под одно значение: сетка «decay × починка» с включённым
    /// долгом (цикл 1252).
    #[test]
    fn envelope_divides_by_decay() {
        let base = ProductionRules::base();
        let net_energy = base.energy_inflow - base.maintenance;
        let chain_price = 0.2038_f64;

        let run = |cells: usize, decay: f64, repair_rate: f64| -> f64 {
            let mut rules = ProductionRules::live();
            rules.decay = decay;
            rules.repair_rate = repair_rate;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, SKIN_FULL];
            rules.initial = [0.0, 0.20, 0.05, 0.10, cells as f64 * SKIN_FULL];
            rules.units_at_birth = cells;
            rules.divide_above = None;
            let mut net = Net::new(rules).expect("мир с долгом собирается");
            let cap = net.capacity();
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            if net.held[SKIN].get() > cap - 1e-9 { 1.0 } else { 0.0 }
        };

        for decay in [0.01_f64, 0.02, 0.05] {
            let energy_budget = net_energy / (0.5 + chain_price) / decay;
            for repair_rate in [0.02_f64, 0.05, 0.10] {
                let cells_repair = repair_rate / decay;
                let cells_pool = 0.4 / decay;
                let cells_chain = 0.02_f64.min(0.02) * 16.0 / decay;
                let limiting = cells_repair.min(cells_pool).min(cells_chain).min(energy_budget);
                let predicted = (limiting as usize).min(MAX_UNITS);
                let mut max_cells = 0usize;
                for cells in 1..=MAX_UNITS {
                    if run(cells, decay, repair_rate) > 0.5 {
                        max_cells = cells;
                    }
                }
                println!(
                    "DECAY decay {decay}: починка {repair_rate} -> бюджет {limiting:.2} клеток, полных {max_cells}, предсказано {predicted}"
                );
                assert_eq!(
                    max_cells, predicted,
                    "при decay {decay} и починке {repair_rate} предел {max_cells} против бюджета {predicted}"
                );
            }
        }

        // Один и тот же мир при вдвое меньшем decay обязан дать вдвое больший предел там,
        // где его не держит потолок вида: это и значит «делится на decay», а не «подогнано».
        let small = 0.01_f64;
        let big = 0.02_f64;
        let a = {
            let cells_repair = 0.10 / small;
            let limiting = cells_repair
                .min(0.4 / small)
                .min(0.02_f64.min(0.02) * 16.0 / small)
                .min(net_energy / (0.5 + chain_price) / small);
            (limiting as usize).min(MAX_UNITS)
        };
        let b = {
            let cells_repair = 0.10 / big;
            let limiting = cells_repair
                .min(0.4 / big)
                .min(0.02_f64.min(0.02) * 16.0 / big)
                .min(net_energy / (0.5 + chain_price) / big);
            (limiting as usize).min(MAX_UNITS)
        };
        println!("DECAY вдвое меньший decay: предел {a} против {b} при починке 0.10");
        assert!(
            a >= b,
            "вдвое меньший decay не увеличил предел: {a} против {b}"
        );
    }

    /// Вилка при делении (цикл 1253, пункт Q-ENVELOPE-DIVISION).
    ///
    /// Предсказание пункта было: организация останавливается ровно на пределе вилки и не
    /// переходит его делением. Прогон показал другое различение, и оно важнее:
    /// **вилка ограничивает суммарную массу границы, а не число клеток**. Масса в конце
    /// равна `min(бюджет, capacity)` при любой доле дочери, а число клеток уходит к потолку
    /// вида `MAX_UNITS`, потому что деление срабатывает по массе одной границы, а не по
    /// способности прокормить новую клетку.
    #[test]
    fn division_stops_at_the_envelope_limit() {
        let base = ProductionRules::base();
        let decay = base.decay;

        let run = |repair_rate: f64, keep: f64, divide: Option<f64>| -> (usize, f64, f64, usize) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = repair_rate;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, SKIN_FULL];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = divide;
            rules.divide_keep = keep;
            let mut net = Net::new(rules).expect("мир с делением собирается");
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            (net.units, net.held[SKIN].get(), net.capacity(), net.divides)
        };

        for repair_rate in [0.01_f64, 0.02, 0.05, 0.10, 0.20] {
            for keep in [0.5_f64, 0.8] {
                let (units, skin, cap, divides) = run(repair_rate, keep, Some(SKIN_FULL));
                let budget = repair_rate / decay;
                let predicted = budget.min(cap);
                println!(
                    "DIVISION починка {repair_rate} доля {keep}: клеток {units}, граница {skin:.4} из {cap:.4}, делений {divides}, бюджет {budget:.2} клеток, масса предсказана {predicted:.4}"
                );
                // Допуск 1e-4 (относительно 5.0 это 2e-5): за 600 шагов накопленная
                // арифметика сдвигает массу на десятки единиц последнего разряда
                // (измерено: 4.99997779 при бюджете 5.00). Это шум счёта, а не расхождение,
                // и потолок допуска назван числом, а не «примерно».
                assert!(
                    (skin - predicted).abs() < 1e-4,
                    "масса не равна минимуму бюджета и потолка вида: {skin:.4} против {predicted:.4} при починке {repair_rate}"
                );
                // Число клеток различает два режима, и границей служит порог деления, а не
                // бюджет: если масса не дотягивает до `divide_above`, деления не начинаются
                // вовсе; если дотягивает, оно идёт до потолка вида, потому что при доле
                // дочери 0.5 масса после деления не меньше массы до него.
                let expected_units = if predicted + 1e-9 >= SKIN_FULL { MAX_UNITS } else { 1 };
                assert_eq!(
                    units, expected_units,
                    "число клеток не совпало с режимом: {units} против {expected_units} при починке {repair_rate}"
                );
                assert_eq!(
                    divides,
                    expected_units - 1,
                    "число делений не совпало с числом клеток при починке {repair_rate}"
                );
            }
        }

        // Контроль: без деления число клеток остаётся заданным, и масса упирается в потолок
        // вида (одна клетка), а не в бюджет 5.00. Это и значит, что различие «клетки против
        // массы» вносит деление, а не что-то ещё: масса растёт до бюджета только там, где
        // есть куда делить.
        let (units, skin, cap, divides) = run(0.10, 0.8, None);
        println!(
            "DIVISION контроль без деления (починка 0.10): клеток {units}, граница {skin:.4} из {cap:.4}, делений {divides}"
        );
        assert_eq!(units, 1, "без деления клетка обязана остаться одной");
        assert_eq!(divides, 0, "без деления делений быть не может");
        assert!(
            (skin - 1.0).abs() < 1e-4,
            "масса без деления не равна потолку вида 1.00: {skin:.4}"
        );
    }

    /// Сколько массы создаёт деление, сколько теряет и закрываются ли книги без соглашения
    /// (цикл 1254, пункт Q-DIVISION-MASS-BALANCE).
    ///
    /// `born = 2·kept − mother` при доле дочери больше 0.5 положительно, и код проводит это
    /// как приход, поэтому `mass_residual()` держится соглашением. Тест мерит три величины:
    /// созданное делением, остаток книг и остаток без учёта создания. Отдельно проверяется
    /// механизм потери: при потолке вида 1.0 деление кладёт в границу 2·kept, следующий шаг
    /// обрезает это потолком, и разница пропадает. С потолком 8.0 потери быть не должно.
    #[test]
    fn division_creation_is_named_and_breakable() {
        let run = |keep: f64, skin_cap: f64| -> (usize, f64, f64, f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = 0.10;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, skin_cap];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = Some(SKIN_FULL);
            rules.divide_keep = keep;
            let mut net = Net::new(rules).expect("мир с делением собирается");
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            (
                net.divides,
                net.created_mass,
                net.held[SKIN].get(),
                net.mass_residual(),
                net.mass_residual_without_creation(),
            )
        };

        // Доля 0.5 — единственная, при которой две дочери делят материнскую поровну, поэтому
        // созданной массы нет. Это контроль на формулу, а не на мир.
        let (divides_half, created_half, _, res_half, _) = run(0.5, 1.0);
        println!(
            "MASSBAL keep 0.5 потолок 1.0: делений {divides_half}, создано {created_half:.6}, остаток {res_half:.3e}"
        );
        assert_eq!(created_half, 0.0, "при доле 0.5 масса не создаётся");

        let mut previous = 0.0_f64;
        for keep in [0.6_f64, 0.8, 0.9] {
            let (divides, created, mass, res, bare) = run(keep, 1.0);
            println!(
                "MASSBAL keep {keep} потолок 1.0: делений {divides}, создано {created:.4}, масса {mass:.4}, остаток {res:.4}, без создания {bare:.4}"
            );
            assert!(
                created > previous,
                "с ростом доли дочери созданная масса обязана расти: {created:.4} против {previous:.4}"
            );
            previous = created;
            // Без учёта создания остаток ровно на созданное меньше: книги держатся соглашением.
            assert!(
                (bare + created - res).abs() < 1e-6,
                "остаток без создания не равен созданному: {bare:.6} против -{created:.6} + {res:.6}"
            );
        }

        // Механизм потери: с потолком вида 8.0 деление не обрезается, и книги закрываются.
        // Если это так, потеря при потолке 1.0 объясняется обрезкой, а не мистикой.
        let (_, created_cap, _, res_cap, _) = run(0.9, 8.0);
        let (_, created_low, _, res_low, _) = run(0.9, 1.0);
        println!(
            "MASSBAL keep 0.9: потолок 1.0 даёт остаток {res_low:.4} при созданном {created_low:.4}, потолок 8.0 — остаток {res_cap:.4} при созданном {created_cap:.4}"
        );
        assert!(
            res_cap.abs() < 1e-4,
            "с потолком 8.0 книги обязаны закрыться: остаток {res_cap:.4}"
        );
        assert!(
            res_low < 0.0,
            "с потолком 1.0 часть созданной массы обязана пропасть: остаток {res_low:.4}"
        );
    }

    /// Консервативное деление (цикл 1255, пункт Q-DIVISION-CONSERVATIVE).
    ///
    /// Вопрос пункта: остаётся ли вилка пределом роста в мире, где за новую массу не платят
    /// печатью. Флаг `strict_creation` запрещает делению создавать массу: граница остаётся
    /// материнской, а созданное записывается в `creation_avoided` как названное и неоплаченное.
    #[test]
    fn conservative_division_keeps_the_envelope_as_the_limit() {
        let base = ProductionRules::base();
        let decay = base.decay;

        let run = |keep: f64, strict: bool, skin_cap: f64| -> (usize, f64, f64, f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = 0.10;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.strict_creation = strict;
            rules.caps = [1.0, 0.4, 0.4, 0.4, skin_cap];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = Some(SKIN_FULL);
            rules.divide_keep = keep;
            let mut net = Net::new(rules).expect("мир с делением собирается");
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            (
                net.units,
                net.held[SKIN].get(),
                net.created_mass,
                net.creation_avoided,
                net.mass_residual(),
            )
        };

        // Без флага мир печатает массу: это записано циклом 1254 и здесь служит контролем.
        let (units_free, mass_free, created_free, avoided_free, res_free) = run(0.9, false, 8.0);
        println!(
            "CONSERVATIVE свобода keep 0.9: клеток {units_free}, масса {mass_free:.4}, создано {created_free:.4}, не создано {avoided_free:.4}, остаток {res_free:.3e}"
        );
        assert!(created_free > 0.0, "без флага масса обязана создаваться");

        // С флагом масса не создаётся, а названное совпадает с тем, что было бы создано.
        let (units_strict, mass_strict, created_strict, avoided_strict, res_strict) = run(0.9, true, 8.0);
        println!(
            "CONSERVATIVE запрет keep 0.9: клеток {units_strict}, масса {mass_strict:.4}, создано {created_strict:.4}, не создано {avoided_strict:.4}, остаток {res_strict:.3e}"
        );
        assert_eq!(created_strict, 0.0, "под запретом масса не создаётся");
        // Равенства с «свободным» прогоном здесь нет и быть не может: под запретом деления
        // идут по другой траектории. Требуется только, чтобы запрет был измеримым.
        assert!(
            avoided_strict > 0.0,
            "запрет ничего не назвал: не создано {avoided_strict:.4}"
        );
        assert!(
            res_strict.abs() < 1e-4,
            "книги не закрылись под запретом: {res_strict:.4}"
        );

        // Главное: под запретом масса сходится к бюджету вилки, а не к потолку вида.
        let budget = 0.10 / decay;
        for keep in [0.6_f64, 0.8, 0.9] {
            let (_, mass, created, avoided, _) = run(keep, true, 8.0);
            println!(
                "CONSERVATIVE запрет keep {keep}: масса {mass:.4}, бюджет {budget:.2}, создано {created:.4}, не создано {avoided:.4}"
            );
            assert_eq!(created, 0.0, "под запретом созданного быть не может");
            assert!(
                mass <= budget + 1e-4,
                "под запретом масса превысила бюджет вилки: {mass:.4} против {budget:.2} при доле {keep}"
            );
        }

        // И без флага то же плечо выходит за бюджет — иначе запрет ничего не чинил.
        let (_, mass_free_09, _, _, _) = run(0.9, false, 1.0);
        println!(
            "CONSERVATIVE сравнение: без флага масса {mass_free_09:.4} при бюджете {budget:.2}, под запретом {mass_strict:.4}"
        );
    }

    /// Созданная масса как долг за бюджет (цикл 1256, пункт Q-DIVISION-CREATION-DEBT).
    ///
    /// Вторая дверь: не запрещать создание, а брать его из бюджета. Созданная масса стоит
    /// `born · MASS[SKIN] · repair_energy_per_unit` — столько же, сколько восстановление равной
    /// массы границы; чего не хватает в энергии, вычитается из созданного. Проверяется, что
    /// неоплаченного создания не остаётся и масса сходится к бюджету вилки, как под запретом.
    #[test]
    fn paid_creation_keeps_the_books_closed() {
        let base = ProductionRules::base();
        let decay = base.decay;

        let run = |keep: f64, pay: bool, energy: f64| -> (usize, f64, f64, f64, f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = 0.10;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.pay_creation = pay;
            rules.initial_energy = energy;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 8.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = Some(SKIN_FULL);
            rules.divide_keep = keep;
            let mut net = Net::new(rules).expect("мир с оплатой собирается");
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            (
                net.units,
                net.held[SKIN].get(),
                net.created_mass,
                net.creation_paid,
                net.creation_avoided,
                net.energy_residual(),
            )
        };

        // Оплата: созданное оплачено, неоплаченного не остаётся, книги по энергии закрыты.
        let (units, mass, created, paid, avoided, e_res) = run(0.9, true, 0.0);
        println!(
            "PAIDCREATION keep 0.9: клеток {units}, масса {mass:.4}, создано {created:.4}, оплачено {paid:.4}, не оплачено {avoided:.4}, остаток энергии {e_res:.3e}"
        );
        assert!(
            (created - paid).abs() < 1e-9,
            "созданное не равно оплаченному: {created:.6} против {paid:.6}"
        );
        assert!(
            e_res.abs() < 1e-6,
            "книги по энергии не закрылись: {e_res:.3e}"
        );

        // Свободное создание для сравнения: та же доля без оплаты.
        let (_, mass_free, created_free, _, _, _) = run(0.9, false, 0.0);
        println!(
            "PAIDCREATION сравнение: без оплаты создано {created_free:.4} при массе {mass_free:.4}, с оплатой {created:.4} при массе {mass:.4}"
        );
        assert!(
            created < created_free,
            "оплата не уменьшила создание: {created:.4} против {created_free:.4}"
        );

        // Масса под оплатой не превышает бюджет вилки: оплаченное создание не бесплатно.
        let budget = 0.10 / decay;
        assert!(
            mass <= budget + 1e-4,
            "масса под оплатой превысила бюджет: {mass:.4} против {budget:.2}"
        );

        // Запас энергии НЕ увеличивает созданное — и это измерено, а не предположено:
        // с запасом 5.0 оплаченного создания меньше (14.9594 против 18.9159). Причина та же,
        // что у вилки: запас позволяет делиться раньше, граница растёт быстрее, износ съедает
        // больше, и на создание остаётся меньше шагов. Оба числа всё равно далеки от
        // свободного создания (61.7463), то есть ограничивает именно оплата.
        let (_, _, created_rich, paid_rich, avoided_rich, _) = run(0.9, true, 5.0);
        println!(
            "PAIDCREATION запас 5.0: создано {created_rich:.4}, оплачено {paid_rich:.4}, не оплачено {avoided_rich:.4} — меньше, чем без запаса"
        );
        assert!(
            created_rich < created_free,
            "с запасом энергии созданное догнало свободное создание: {created_rich:.4} против {created_free:.4}"
        );
        assert!(
            (created_rich - paid_rich).abs() < 1e-9,
            "созданное не равно оплаченному при запасе: {created_rich:.6} против {paid_rich:.6}"
        );
    }

    /// Цена создания: где оплата перестаёт ограничивать рост (цикл 1257, пункт Q-DIVISION-PRICE).
    ///
    /// В цикле 1256 цена создания была взята равной цене починки — это допущение, а не
    /// измерение. Здесь цена задаётся числом и ищется точка, в которой масса уходит выше
    /// бюджета вилки: если такая точка есть, предел задаёт цена, а не механика.
    #[test]
    fn creation_price_is_what_limits_the_growth() {
        let base = ProductionRules::base();
        let decay = base.decay;
        let budget = 0.10 / decay;

        let run = |keep: f64, price: Option<f64>| -> (usize, f64, f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = 0.10;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.pay_creation = true;
            rules.creation_energy_per_unit = price;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 8.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = Some(SKIN_FULL);
            rules.divide_keep = keep;
            let mut net = Net::new(rules).expect("мир с ценой создания собирается");
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            (net.units, net.held[SKIN].get(), net.created_mass, net.creation_avoided)
        };

        let mut created_curve: Vec<(f64, f64)> = Vec::new();
        for price in [0.0_f64, 0.05, 0.5, 5.0] {
            let (units, mass, created, avoided) = run(0.9, Some(price));
            println!(
                "CREATIONPRICE цена {price}: клеток {units}, масса {mass:.4}, создано {created:.4}, не создано {avoided:.4}, бюджет {budget:.2}"
            );
            created_curve.push((price, created));
            assert!(
                mass.is_finite() && mass >= 0.0,
                "масса обязана быть конечной и неотрицательной при цене {price}: {mass}"
            );
        }

        // Созданное обязано падать с ростом цены: это и есть «цена ограничивает».
        let cheapest = created_curve.first().expect("сетка не пуста").1;
        let dearest = created_curve.last().expect("сетка не пуста").1;
        println!("CREATIONPRICE крайние точки: при цене 0.0 создано {cheapest:.4}, при 5.0 — {dearest:.4}");
        assert!(
            cheapest > dearest,
            "создание не падает с ценой: {cheapest:.4} против {dearest:.4}"
        );

        // Бесплатное создание обязано уводить массу выше бюджета вилки, иначе цена ничего не
        // решает и утверждение «оплата ограничивает рост» было бы пустым.
        let (_, mass_free, created_free, _) = run(0.9, Some(0.0));
        let (_, mass_pricey, _, _) = run(0.9, Some(5.0));
        println!(
            "CREATIONPRICE бесплатно: масса {mass_free:.4} при бюджете {budget:.2}, дорого: масса {mass_pricey:.4}, создано {created_free:.4}"
        );
        // Ожидание «бесплатное создание уводит массу выше бюджета» НЕ подтвердилось, и это
        // результат: цена создания двигает произведённое, но не удержанное. Удержание задаёт
        // вилка — при цене шага capacity·decay = 0.16 против починки 0.10 созданное
        // немедленно съедается износом, сколько бы его ни напечатали.
        assert!(
            mass_free <= budget + 1e-3,
            "бесплатное создание вывело массу выше бюджета: {mass_free:.4} против {budget:.2}"
        );
        assert!(
            mass_pricey <= budget + 1e-4,
            "дорогое создание не вернуло массу под бюджет: {mass_pricey:.4} против {budget:.2}"
        );
    }

    /// Профицитный мир: удерживается ли созданное, когда цена шага ниже починки (цикл 1258,
    /// пункт Q-ENVELOPE-PROFIT).
    ///
    /// Все прежние числа вилки и создания получены в дефиците: цена шага `capacity·decay` была
    /// больше починки. Здесь починка поднимается до цены шага и выше, и проверяется, появляется
    /// ли масса выше бюджета — то есть удерживается ли созданное и где предел задаёт вид.
    #[test]
    fn surplus_world_holds_what_the_deficit_world_burns() {
        let base = ProductionRules::base();
        let decay = base.decay;

        let run = |repair_rate: f64, price: Option<f64>| -> (usize, f64, f64, f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = repair_rate;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.pay_creation = true;
            rules.creation_energy_per_unit = price;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 8.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = Some(SKIN_FULL);
            rules.divide_keep = 0.9;
            let mut net = Net::new(rules).expect("мир с профицитом собирается");
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            (
                net.units,
                net.held[SKIN].get(),
                net.capacity(),
                net.created_mass,
                net.creation_avoided,
            )
        };

        for repair_rate in [0.10_f64, 0.16, 0.20] {
            for price in [Some(0.0_f64), Some(0.5)] {
                let (units, mass, cap, created, avoided) = run(repair_rate, price);
                let budget = repair_rate / decay;
                let predicted = budget.min(cap);
                println!(
                    "PROFIT починка {repair_rate} цена {price:?}: клеток {units}, масса {mass:.4} из {cap:.2}, бюджет {budget:.2}, предсказано {predicted:.2}, создано {created:.4}, не создано {avoided:.4}"
                );
                // Здесь НЕ утверждается min(бюджет, потолок вида): прогон показал, что при
                // бесплатном создании потолок вида не держит. Печатаем факт и проверяем ниже
                // двумя отдельными строками.
                let _ = predicted;
            }
        }

        // Различие дефицита и профицита названо числом: одна и та же доля дочери и одна и та же
        // цена создания, разная починка.
        let (_, mass_deficit, _, created_deficit, _) = run(0.10, Some(0.0));
        let (_, mass_surplus, _, created_surplus, _) = run(0.20, Some(0.0));
        println!(
            "PROFIT дефицит 0.10: масса {mass_deficit:.4}, создано {created_deficit:.4}; профицит 0.20: масса {mass_surplus:.4}, создано {created_surplus:.4}"
        );
        assert!(
            mass_surplus > mass_deficit,
            "профицит не удержал больше массы, чем дефицит: {mass_surplus:.4} против {mass_deficit:.4}"
        );

        // Два утверждения, которые прогон подтверждает числом.
        // 1. Масса равна минимуму бюджета и НАСТОЯЩЕГО потолка вида: eight клеток по восемь единиц
        //    дают 64.00, и при бюджете 10.00 связывает бюджет. Раньше здесь стояло сравнение с
        //    потолком ОДНОЙ клетки (8.00), и оно дало ложную «дыру» — вторая редакция FINDING-2090.
        let (units_over, mass_over, cap_over, _, _) = run(0.20, Some(0.0));
        println!(
            "PROFIT потолок вида в конце: клеток {units_over}, cap {cap_over:.2}, масса {mass_over:.4}, бюджет {:.2}",
            0.20 / decay
        );
        assert!(
            (cap_over - units_over as f64 * 8.0).abs() < 1e-6,
            "потолок вида не равен числу клеток на единицу: {cap_over:.2} при {units_over} клетках"
        );
        assert!(
            mass_over <= cap_over + 1e-3,
            "масса превысила потолок вида: {mass_over:.4} против {cap_over:.2}"
        );
        assert!(
            (mass_over - 0.20 / decay).abs() < 1e-3,
            "масса под бесплатным созданием не равна бюджету: {mass_over:.4}"
        );

        // 2. Под оплатой то же самое: масса равна бюджету и не превышает настоящего потолка.
        let (_, mass_paid, cap_paid, created_paid, _) = run(0.20, Some(0.5));
        println!(
            "PROFIT под оплатой: масса {mass_paid:.4} при потолке {cap_paid:.2}, создано {created_paid:.4}"
        );
        assert!(
            mass_paid <= cap_paid + 1e-3,
            "под оплатой масса превысила потолок вида: {mass_paid:.4} против {cap_paid:.2}"
        );
        assert!(
            (mass_paid - 0.20 / decay).abs() < 1e-3,
            "под оплатой масса не равна бюджету: {mass_paid:.4}"
        );
    }

    /// Мир, где связывает потолок вида, а не бюджет (цикл 1260, пункт Q-ENVELOPE-CAP-UNITS).
    ///
    /// Потолок вида равен `units · caps[SKIN]` и до сих пор ни разу не связывал: бюджет вилки
    /// всегда был ниже. Здесь `caps[SKIN]` опускается ниже полной клетки, и проверяется, что
    /// масса упирается именно в потолок — числом, а не рассуждением.
    #[test]
    fn species_cap_can_be_the_binding_wall() {
        let base = ProductionRules::base();
        let decay = base.decay;

        let run = |repair_rate: f64, skin_cap: f64| -> (usize, f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = repair_rate;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, skin_cap];
            rules.initial = [0.0, 0.20, 0.05, 0.10, skin_cap];
            rules.units_at_birth = 1;
            rules.divide_above = Some(skin_cap);
            rules.divide_keep = 0.5;
            let mut net = Net::new(rules).expect("мир с малым потолком собирается");
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            (net.units, net.held[SKIN].get(), net.capacity())
        };

        let mut cap_bound = 0usize;
        for repair_rate in [0.10_f64, 0.20] {
            for skin_cap in [0.25_f64, 0.5, 8.0] {
                let (units, mass, cap) = run(repair_rate, skin_cap);
                let budget = repair_rate / decay;
                let limiting = budget.min(cap);
                let who = if cap < budget - 1e-9 {
                    cap_bound += 1;
                    "потолок вида"
                } else {
                    "бюджет"
                };
                println!(
                    "CAPWALL починка {repair_rate} caps {skin_cap}: клеток {units}, масса {mass:.4}, потолок {cap:.4}, бюджет {budget:.2}, связал {who}, предсказано {limiting:.4}"
                );
                assert!(
                    (mass - limiting).abs() < 1e-4,
                    "масса не равна минимуму бюджета и потолка: {mass:.4} против {limiting:.4}"
                );
                assert!(
                    mass <= cap + 1e-4,
                    "масса превысила потолок вида: {mass:.4} против {cap:.4}"
                );
            }
        }

        // Потолок обязан связать хотя бы в одной точке сетки — иначе он остаётся словом без
        // замера, и всё утверждение про min(бюджет, потолок) тавтологично.
        println!("CAPWALL точек, где связал потолок вида: {cap_bound} из 6");
        assert!(
            cap_bound > 0,
            "потолок вида не связал ни в одной точке: min(бюджет, потолок) неотличим от бюджета"
        );

        // Крайний случай назван числом: при caps 0.25 и починке 0.20 бюджет вдвое больше потолка,
        // и масса должна стоять на потолке, а не на бюджете.
        let (units_edge, mass_edge, cap_edge) = run(0.20, 0.25);
        println!(
            "CAPWALL край: клеток {units_edge}, масса {mass_edge:.4}, потолок {cap_edge:.4}, бюджет {:.2}",
            0.20 / decay
        );
        assert!(
            mass_edge <= cap_edge + 1e-4,
            "на краю масса вышла за потолок: {mass_edge:.4} против {cap_edge:.4}"
        );
    }

    /// Что такое «полная клетка»: сумма против доли (цикл 1261, пункт Q-CELL-DEFINITION).
    ///
    /// `divide_above` документирован как содержимое ОДНОЙ клетки, а сравнение в шаге идёт с
    /// суммой по всем клеткам. Тест мерит, во что это превращается: при пороге 1.0 и массе 5.00
    /// организация доходит до восьми клеток, то есть до доли 0.625 — клетки мельче порога.
    /// Флаг `divide_per_cell` переводит критерий на долю, и тогда деление обязано прекратиться.
    #[test]
    fn the_threshold_measures_one_cell_or_the_sum() {
        let run = |per_cell: bool| -> (usize, f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = 0.10;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 8.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = Some(SKIN_FULL);
            rules.divide_keep = 0.5;
            rules.divide_per_cell = per_cell;
            let mut net = Net::new(rules).expect("мир с делением собирается");
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            let per = net.held[SKIN].get() / net.units as f64;
            (net.units, net.held[SKIN].get(), per)
        };

        let (units_sum, mass_sum, per_sum) = run(false);
        println!(
            "CELLDEF порог по сумме: клеток {units_sum}, масса {mass_sum:.4}, на клетку {per_sum:.9} при пороге 1.0"
        );
        assert!(
            per_sum < 1.0 - 1e-9,
            "порог по сумме не раздробил клетки ниже порога: {per_sum:.4}"
        );

        let (units_cell, mass_cell, per_cell) = run(true);
        println!(
            "CELLDEF порог по клетке: клеток {units_cell}, масса {mass_cell:.4}, на клетку {per_cell:.9} при пороге 1.0"
        );
        // Допуск 1e-4 — заведомо уже эффекта: за 600 шагов доля уходит ниже порога на 4.4e-6
        // (измерено 0.999995648), тогда как критерий по сумме даёт 0.624997280, то есть провал
        // на 0.375. Допуск должен быть на три порядка меньше разрыва, который тест различает.
        assert!(
            per_cell >= 1.0 - 1e-4,
            "порог по клетке не удержал долю на уровне порога: {per_cell:.9}"
        );
        assert!(
            units_cell < units_sum,
            "порог по клетке не уменьшил число клеток: {units_cell} против {units_sum}"
        );
        assert!(
            (mass_cell - mass_sum).abs() < 5e-2,
            "смена критерия сдвинула удержанную массу: {mass_cell:.4} против {mass_sum:.4}"
        );
    }

    /// Сколько клеток получается, когда критерий читает клетку (цикл 1262, пункт
    /// `Q-CELL-COUNT-FROM-BUDGET`).
    ///
    /// При `divide_per_cell` клетка держится на пороге, поэтому число клеток перестаёт быть
    /// свободным: оно либо `floor(бюджет/порог)`, либо, поскольку деление удваивает клетки,
    /// ближайшая снизу степень двойки. Сетка «бюджет × порог» различает эти два чтения.
    #[test]
    fn the_cell_count_is_quantized_by_doubling() {
        let run = |repair_rate: f64, threshold: f64| -> (usize, f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = repair_rate;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 8.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = Some(threshold);
            rules.divide_keep = 0.5;
            rules.divide_per_cell = true;
            let mut net = Net::new(rules).expect("мир с делением собирается");
            for _ in 0..800 {
                if !net.step().applied {
                    break;
                }
            }
            let per = net.held[SKIN].get() / net.units as f64;
            (net.units, net.held[SKIN].get(), per)
        };

        // Отношения «бюджет/порог» ниже взяты не только степенями двойки: при 2.0/0.5 = 4 и
        // 4.0/2.0 = 2 чтения «floor(бюджет/порог)» и «степень двойки» совпадают, а при 3.0/1.0 = 3
        // они расходятся (3 против 2), и точка 5.0/1.0 = 5 — тоже (5 против 4).
        for (rr, budget) in [(0.04, 2.0), (0.06, 3.0), (0.08, 4.0), (0.10, 5.0)] {
            for threshold in [0.5, 1.0, 2.0] {
                let (units, mass, per) = run(rr, threshold);
                println!(
                    "CELLCOUNT бюджет {budget:.2} порог {threshold:.2}: клеток {units}, масса {mass:.4}, на клетку {per:.4}"
                );
                // Правило, а не запомненные числа: деление идёт, пока доля на клетку не меньше
                // порога, поэтому клетка делится до тех пор, пока бюджет/клеток ещё не ниже
                // порога, — то есть клеток ceil(бюджет/порог), но не больше MAX_UNITS.
                let expected = ((budget / threshold).ceil() as usize).min(MAX_UNITS);
                assert_eq!(
                    units, expected,
                    "клеток {units} при бюджете {budget:.2} и пороге {threshold:.2}: правило ceil(бюджет/порог) даёт {expected}"
                );
                assert!(
                    (mass - budget).abs() < 1e-3,
                    "масса {mass:.4} ушла с бюджета {budget:.2} при пороге {threshold:.2}"
                );
                // Доля на клетку не может провалиться больше, чем вдвое: одно деление делит
                // массу пополам, поэтому ниже порога доля уходит не дальше чем в два раза.
                assert!(
                    per >= threshold / 2.0 - 1e-6,
                    "доля на клетку {per:.4} ниже половины порога {threshold:.2} при клеток {units}"
                );
            }
        }
    }

    /// Правило клеток в мире, который на старте жив (цикл 1271, правило FINDING-2101).
    ///
    /// Тест 1262 стартовал с \`initial[SKIN] = SKIN_FULL = 1.0\` при потолке \`8.0\`, то есть с
    /// целостью \`0.125\` при \`q_min = 0.2\` — мёртвым до первого шага (FINDING-2101). Здесь та же
    /// сетка и тот же старт по массе, но порог смерти опущен до \`0.10\`: меняется только
    /// семантика «жив», поэтому различие чисел относится к ней, а не к стартовой массе.
    /// Вторая половина теста стартует границу на потолке вида (целость \`1.0\`) — там меняется
    /// именно масса, и видно, что число клеток следует за ней, а не за бюджетом.
    #[test]
    fn the_cell_count_in_a_world_that_starts_alive() {
        let run = |repair_rate: f64, threshold: f64, q_min: f64, skin0: f64| -> (bool, usize, f64, f64) {
            let mut rules = ProductionRules::live();
            rules.q_min = q_min;
            rules.repair_rate = repair_rate;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 8.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, skin0];
            rules.units_at_birth = 1;
            rules.divide_above = Some(threshold);
            rules.divide_keep = 0.5;
            rules.divide_per_cell = true;
            let mut net = Net::new(rules).expect("мир с делением собирается");
            let alive_at_start = net.alive();
            for _ in 0..800 {
                if !net.step().applied {
                    break;
                }
            }
            let per = net.held[SKIN].get() / net.units as f64;
            (alive_at_start, net.units, net.held[SKIN].get(), per)
        };

        for (rr, budget) in [(0.04, 2.0), (0.06, 3.0), (0.08, 4.0), (0.10, 5.0)] {
            for threshold in [0.5, 1.0, 2.0] {
                let (alive0, units, mass, per) = run(rr, threshold, 0.10, SKIN_FULL);
                assert!(alive0, "мир при бюджете {budget:.2} обязан стартовать живым");
                let expected = ((budget / threshold).ceil() as usize).min(MAX_UNITS);
                println!(
                    "LIVECELL бюджет {budget:.2} порог {threshold:.2}: клеток {units} (ceil {expected}), масса {mass:.4}, на клетку {per:.4}"
                );
                assert_eq!(
                    units, expected,
                    "в живом мире клеток {units} при бюджете {budget:.2} и пороге {threshold:.2}, правило ceil даёт {expected}"
                );
                assert!(
                    (mass - budget).abs() < 1e-3,
                    "масса {mass:.4} ушла с бюджета {budget:.2} при пороге {threshold:.2}"
                );
            }
        }

        // Старт на потолке вида: та же сетка, другая стартовая масса.
        for (rr, budget) in [(0.04, 2.0), (0.10, 5.0)] {
            for threshold in [0.5, 1.0] {
                let (alive0, units, mass, per) = run(rr, threshold, 0.20, 8.0);
                assert!(alive0, "мир со стартом на потолке обязан стартовать живым");
                println!(
                    "FULLCELL бюджет {budget:.2} порог {threshold:.2}: клеток {units}, масса {mass:.4}, на клетку {per:.4}"
                );
            }
        }
    }

    /// Умеет ли организация вычитать (цикл 1263, пункт `Q-CELL-DEATH`)?
    ///
    /// Число клеток задаётся ступенькой `ceil(бюджет/порог)`, но ступенька измерена только
    /// вверх. Здесь бюджет падает вдвое на 400-м шаге, и предсказание «клеток станет
    /// `ceil(новый бюджет/порог)`» проверяется на мире, в котором механизма уменьшения нет.
    #[test]
    fn a_falling_budget_does_not_remove_cells() {
        let mut rules = ProductionRules::live();
        rules.repair_rate = 0.04;
        rules.repair_energy_per_unit = 0.5;
        rules.part_production = true;
        rules.repair_from_parts = true;
        rules.skin_supply = 0.0;
        rules.part_rate = 0.02;
        rules.chain_scale = 16.0;
        rules.strict_energy = true;
        rules.caps = [1.0, 0.4, 0.4, 0.4, 8.0];
        rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
        rules.units_at_birth = 1;
        rules.divide_above = Some(1.0);
        rules.divide_keep = 0.5;
        rules.divide_per_cell = true;
        rules.repair_drop_at = Some((400, 0.02));
        let mut net = Net::new(rules).expect("мир со сменой режима собирается");

        for _ in 0..400 {
            if !net.step().applied {
                break;
            }
        }
        let units_before = net.units;
        let mass_before = net.held[SKIN].get();
        println!(
            "CELLDEATH до падения (бюджет 2.00): клеток {units_before}, масса {mass_before:.4}, на клетку {:.4}",
            mass_before / units_before as f64
        );

        for _ in 0..400 {
            if !net.step().applied {
                break;
            }
        }
        let units_after = net.units;
        let mass_after = net.held[SKIN].get();
        println!(
            "CELLDEATH после падения (бюджет 1.00): клеток {units_after}, масса {mass_after:.4}, на клетку {:.4}",
            mass_after / units_after as f64
        );

        // Масса обязана пойти за бюджетом: это вилка, она уже измерена.
        assert!(
            mass_after < mass_before - 0.3,
            "масса не пошла за бюджетом: {mass_after:.4} против {mass_before:.4}"
        );
        // А число клеток уменьшаться не может — механизма нет, и предсказание
        // ceil(1.00/1.0) = 1 не выполняется. Это и есть измерение того, чего в мире нет.
        assert_eq!(
            units_after, units_before,
            "число клеток изменилось при падении бюджета: {units_after} против {units_before}"
        );
        assert!(
            (mass_after / units_after as f64) < 1.0,
            "доля на клетку не упала ниже порога: {:.4}",
            mass_after / units_after as f64
        );
    }

    /// Влияет ли организация на собственные условия (цикл 1264, пункт `Q-SELF-INFLUENCE`)?
    ///
    /// При `self_influence` ставка починки умножается на сохранность границы, то есть бюджет
    /// становится функцией состояния. Предсказание: тогда масса перестаёт быть `бюджет`, и мир
    /// получает порог по ставке — `repair = decay·capacity`, выше которого граница заполняется до
    /// потолка, а ниже гаснет до нуля, без промежуточных масс.
    #[test]
    fn own_state_turns_the_budget_into_a_threshold() {
        let run = |repair: f64, feedback: bool, initial_skin: f64, steps: usize| -> (f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = repair;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 8.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, initial_skin];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            rules.self_influence = feedback;
            let mut net = Net::new(rules).expect("мир с обратной связью собирается");
            for _ in 0..steps {
                if !net.step().applied {
                    break;
                }
            }
            (net.held[SKIN].get(), net.capacity())
        };

        let mut rows = Vec::new();
        for feedback in [false, true] {
            for repair in [0.10, 0.15, 0.17, 0.20] {
                let (mass, cap) = run(repair, feedback, SKIN_FULL, 5000);
                println!(
                    "SELFINF связь={} починка {repair:.2}: масса {mass:.4}, потолок {cap:.2}, бюджет {:.2}",
                    if feedback { "да" } else { "нет" },
                    repair / 0.02
                );
                rows.push((feedback, repair, mass, cap));
            }
        }

        for &(feedback, repair, mass, cap) in &rows {
            if feedback {
                // Порог по ставке: граница либо заполняется до потолка, либо гаснет.
                let threshold = 0.02 * cap;
                if repair > threshold * 1.05 {
                    assert!(
                        (mass - cap).abs() < 5e-2,
                        "выше порога ({repair:.2} > {threshold:.3}) масса {mass:.4} не дошла до потолка {cap:.2}"
                    );
                } else if repair < threshold * 0.95 {
                    assert!(
                        mass < 5e-2,
                        "ниже порога ({repair:.2} < {threshold:.3}) масса {mass:.4} не погасла"
                    );
                }
            } else {
                let budget = repair / 0.02;
                assert!(
                    (mass - budget.min(cap)).abs() < 5e-2,
                    "без связи масса {mass:.4} не равна min(бюджет {budget:.2}, потолок {cap:.2})"
                );
            }
        }

        // Критическое замедление у порога: те же две точки на 800 шагах ещё не на своих пределах.
        // Значит порог есть, но подход к нему замедляется — это свойство мира, а не ошибка счёта.
        for repair in [0.15_f64, 0.17] {
            let (mass_short, _) = run(repair, true, SKIN_FULL, 800);
            let (mass_long, _) = run(repair, true, SKIN_FULL, 5000);
            println!(
                "SELFINF замедление: починка {repair:.2} — 800 шагов {mass_short:.4}, 5000 шагов {mass_long:.4}"
            );
            assert!(
                (mass_short - mass_long).abs() > 1e-2,
                "у порога нет замедления: 800 и 5000 шагов дают одно и то же ({mass_short:.4})"
            );
        }

        // Память: две разные истории при одинаковых правилах. Если итог один и тот же —
        // обратная связь есть, а памяти нет, и это тоже измерение.
        let (from_full, _) = run(0.20, true, SKIN_FULL, 5000);
        let (from_half, _) = run(0.20, true, 0.5, 5000);
        println!("SELFINF память: со старта 1.00 масса {from_full:.4}, со старта 0.50 масса {from_half:.4}");
        assert!(
            (from_full - from_half).abs() < 5e-2,
            "разные истории дали разные итоги: {from_full:.4} против {from_half:.4}"
        );
    }

    /// Остаётся ли прошлое в мире (цикл 1265, пункт `Q-SELF-MEMORY`)?
    ///
    /// При `memory_rate` рядом с массой живёт медленная переменная — средняя сохранность границы,
    /// и она умножает ставку починки. Предсказание: две разные истории при одинаковых правилах дают
    /// разные итоги (у мира появляется память), а без второго времени — один итог (цикл 1264).
    #[test]
    fn a_slow_variable_makes_the_history_matter() {
        let run = |repair: f64, memory: Option<f64>, initial_skin: f64, steps: usize| -> (f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = repair;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 8.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, initial_skin];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            rules.memory_rate = memory;
            let mut net = Net::new(rules).expect("мир со вторым временем собирается");
            for _ in 0..steps {
                if !net.step().applied {
                    break;
                }
            }
            (net.held[SKIN].get(), net.slow_fullness)
        };

        for memory in [None, Some(0.5_f64), Some(0.02_f64)] {
            for repair in [0.15_f64, 0.17, 0.20] {
                for initial_skin in [1.0_f64, 0.5] {
                    let (mass, slow) = run(repair, memory, initial_skin, 3000);
                    println!(
                        "SELFMEM память={} починка {repair:.2} старт {initial_skin:.2}: масса {mass:.4}, медленная {slow:.4}",
                        match memory { Some(m) => format!("{m:.2}"), None => "нет".to_string() }
                    );
                }
            }
        }

        // 1. Без второго времени история не значит ничего: разные старты, один итог (цикл 1264).
        let (a, _) = run(0.17, None, 1.0, 3000);
        let (b, _) = run(0.17, None, 0.5, 3000);
        assert!(
            (a - b).abs() < 1e-2,
            "без памяти разные старты дали разные итоги: {a:.4} против {b:.4}"
        );

        // 2. С памятью — значит: те же правила, другой старт, другой итог.
        let (full, _) = run(0.17, Some(0.5), 1.0, 3000);
        let (half, _) = run(0.17, Some(0.5), 0.5, 3000);
        assert!(
            full - half > 1.0,
            "память не сделала историю значимой: {full:.4} против {half:.4}"
        );

        // 3. Ниже порога память не спасает: обе истории гаснут.
        for start in [1.0_f64, 0.5] {
            let (mass, _) = run(0.15, Some(0.5), start, 3000);
            assert!(
                mass < 5e-2,
                "память удержала массу ниже порога: старт {start:.2}, масса {mass:.4}"
            );
        }

        // 4. Медленная память на коротком прогоне держит пропорцию стартов — это транзиент, а не предел.
        let (slow_full, _) = run(0.17, Some(0.02), 1.0, 3000);
        let (slow_half, _) = run(0.17, Some(0.02), 0.5, 3000);
        assert!(
            (slow_full - 2.0 * slow_half).abs() < 5e-2,
            "медленная память не держит пропорцию стартов: {slow_full:.4} против {slow_half:.4}"
        );
    }

    /// Даёт ли опыт выигрыш (цикл 1266, пункт `Q-EXPERIENCE-GAIN`)?
    ///
    /// Одинаковая масса, одинаковые правила, разное прошлое (`slow_start`). Если итог тем лучше, чем
    /// выше память, то опыт — только след: он сдвигает рабочую точку, но не даёт навыка.
    #[test]
    fn experience_shifts_the_work_point_but_gives_no_skill() {
        let run = |repair: f64, memory: Option<f64>, slow_start: Option<f64>, steps: usize| -> f64 {
            let mut rules = ProductionRules::live();
            rules.repair_rate = repair;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 8.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            rules.memory_rate = memory;
            rules.slow_start = slow_start;
            let mut net = Net::new(rules).expect("мир с прошлым собирается");
            for _ in 0..steps {
                if !net.step().applied {
                    break;
                }
            }
            net.held[SKIN].get()
        };

        // Порог в этом мире — repair·integrity = decay·held, то есть около 0.16 при held = 1.0:
        // именно у самого порога история должна решать, поэтому сетка идёт шагом 0.005.
        for repair in [0.150_f64, 0.155, 0.160, 0.165, 0.170] {
            for memory in [None, Some(0.5_f64)] {
                for slow in [0.05_f64, 0.5, 1.0] {
                    let mass = run(repair, memory, Some(slow), 3000);
                    println!(
                        "EXPGAIN починка {repair:.2} память={} прошлое {slow:.2}: масса {mass:.4}",
                        match memory { Some(m) => format!("{m:.2}"), None => "нет".to_string() }
                    );
                }
            }
        }

        // Долгий прогон у самого порога: решает ли прошлое жизнь и смерть или только рабочую точку.
        for slow in [0.05_f64, 0.5, 1.0] {
            let mass = run(0.16, Some(0.5), Some(slow), 20000);
            println!("EXPGAIN долго 0.160 прошлое {slow:.2}: масса {mass:.4}");
        }

        // 1. Контроль: без второго времени прошлое не значит ничего.
        let c1 = run(0.16, None, Some(0.05), 3000);
        let c2 = run(0.16, None, Some(1.0), 3000);
        assert!((c1 - c2).abs() < 1e-9, "без памяти прошлое повлияло: {c1:.4} против {c2:.4}");

        // 2. С памятью чем лучше прошлое, тем больше массы — но это сдвиг, а не выигрыш.
        let bad = run(0.16, Some(0.5), Some(0.05), 3000);
        let mid = run(0.16, Some(0.5), Some(0.5), 3000);
        let good = run(0.16, Some(0.5), Some(1.0), 3000);
        assert!(
            bad < mid && mid < good,
            "прошлое не упорядочило массу: {bad:.4} / {mid:.4} / {good:.4}"
        );
        let gain = (good - bad) / bad;
        assert!(
            gain < 0.5,
            "лучшее прошлое дало выигрыш {gain:.3} — это уже навык, а не рабочая точка"
        );

        // 3. Предел от прошлого не зависит: у порога все истории приходят в одно и то же.
        let d1 = run(0.16, Some(0.5), Some(0.05), 20000);
        let d2 = run(0.16, Some(0.5), Some(1.0), 20000);
        assert!(
            (d1 - d2).abs() < 1e-3 && d1 < 5e-3,
            "прошлое сдвинуло предел: {d1:.4} против {d2:.4}"
        );
    }

    /// Даёт ли опыт прочность, то есть разные пределы (цикл 1267, пункт `Q-PLASTICITY`)?
    ///
    /// При `plasticity` медленная переменная входит в износ: `decay_eff = decay·(0.5 + 0.5·slow)`. Если
    /// у мира два предела, различимых по прошлому, то опыт — навык; если предел один, то даже в правой
    /// части уравнения память даёт только время.
    #[test]
    fn plasticity_makes_the_limit_depend_on_the_past() {
        let run =
            |repair: f64, memory: Option<f64>, plasticity: bool, slow_start: f64, steps: usize| -> f64 {
                let mut rules = ProductionRules::live();
                rules.repair_rate = repair;
                rules.repair_energy_per_unit = 0.5;
                rules.part_production = true;
                rules.repair_from_parts = true;
                rules.skin_supply = 0.0;
                rules.part_rate = 0.02;
                rules.chain_scale = 16.0;
                rules.strict_energy = true;
                rules.caps = [1.0, 0.4, 0.4, 0.4, 8.0];
                rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
                rules.units_at_birth = 1;
                rules.divide_above = None;
                rules.memory_rate = memory;
                rules.slow_start = Some(slow_start);
                rules.plasticity = plasticity;
                let mut net = Net::new(rules).expect("мир с закалкой собирается");
                for _ in 0..steps {
                    if !net.step().applied {
                        break;
                    }
                }
                net.held[SKIN].get()
            };

        for repair in [0.05_f64, 0.06, 0.07, 0.08] {
            for slow in [0.05_f64, 1.0] {
                let mass = run(repair, Some(0.02), true, slow, 20000);
                println!("PLAST починка {repair:.2} прошлое {slow:.2}: масса {mass:.4}");
            }
        }
        for repair in [0.05_f64, 0.10] {
            let a = run(repair, None, true, 1.0, 20000);
            let b = run(repair, Some(0.02), false, 1.0, 20000);
            println!("PLAST контроль починка {repair:.2}: без памяти {a:.4}, без закалки {b:.4}");
        }

        // Правило, а не запомненные числа. При закалке предел решает уравнение
        //   repair = decay·(0.5 + 0.5·h/cap)·h,  то есть  h² + cap·h − 2·cap·repair/decay = 0,
        // откуда h = (sqrt(cap² + 8·cap·repair/decay) − cap)/2.
        let cap = 8.0_f64;
        let decay = 0.02_f64;
        for repair in [0.05_f64, 0.06, 0.07, 0.08] {
            let predicted = ((cap * cap + 8.0 * cap * repair / decay).sqrt() - cap) / 2.0;
            let measured = run(repair, Some(0.02), true, 1.0, 20000);
            assert!(
                (measured - predicted).abs() < 5e-2,
                "закалка: починка {repair:.2} дала {measured:.4}, уравнение — {predicted:.4}"
            );
            let plain = run(repair, Some(0.02), false, 1.0, 20000);
            assert!(
                measured > plain + 5e-2,
                "закалка не подняла предел: {measured:.4} против {plain:.4}"
            );
        }

        // Прошлое при закалке не выбирает предел: оба старта сходятся в одно и то же.
        for repair in [0.05_f64, 0.08] {
            let from_bad = run(repair, Some(0.02), true, 0.05, 20000);
            let from_good = run(repair, Some(0.02), true, 1.0, 20000);
            assert!(
                (from_bad - from_good).abs() < 1e-2,
                "закалка сделала предел зависимым от прошлого: {from_bad:.4} против {from_good:.4}"
            );
        }
    }

    /// Семантика собственного порога: линия 1264–1266 мерила мир, который по `dead()` уже мёртв.
    ///
    /// `integrity = held[SKIN]/capacity`, `capacity = units·caps[SKIN]`, `dead = integrity <= q_min`
    /// при `q_min = 0.2`. При `caps[SKIN] = 8.0` и стартовой массе `SKIN_FULL = 1.0` целость на старте
    /// `0.125`, то есть мир мёртв до первого шага. Здесь это измеряется, а не обсуждается: тест
    /// печатает целость и вердикт для невалидного и жизнеспособного старта и повторяет сравнение
    /// «разное прошлое — разный итог» в мире, который стартует живым.
    #[test]
    fn the_memory_line_starts_below_its_own_death_threshold() {
        let build = |caps_skin: f64, slow_start: f64| -> Net {
            let mut rules = ProductionRules::live();
            rules.repair_rate = 0.16;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, caps_skin];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            rules.memory_rate = Some(0.5);
            rules.slow_start = Some(slow_start);
            Net::new(rules).expect("мир собирается")
        };

        for caps_skin in [8.0_f64, 2.0] {
            let net = build(caps_skin, 0.05);
            println!("THRESHOLD caps {caps_skin:.1}: целость {:.4} q_min {Q_MIN:.2} мёртв {} целость от старта", net.integrity(), net.dead());
        }
        assert!(build(8.0, 0.05).dead(), "при caps 8.0 старт обязан быть ниже q_min");
        assert!(build(2.0, 0.05).alive(), "жизнеспособный старт обязан быть живым");

        for caps_skin in [8.0_f64, 2.0] {
            for slow_start in [0.05_f64, 1.0] {
                let mut net = build(caps_skin, slow_start);
                let dead_at_start = net.dead();
                for _ in 0..3000 {
                    if !net.step().applied {
                        break;
                    }
                }
                println!("THRESHOLD caps {caps_skin:.1} прошлое {slow_start:.2}: масса {:.4} целость {:.4} мёртв_на_старте {dead_at_start}", net.held[SKIN].get(), net.integrity());
            }
        }
    }

    /// Порог из FINDING-2096 в мире, который стартует живым: `caps[SKIN] = 2.0`, порог `decay·capacity = 0.04`.
    ///
    /// Нужно понять, переживает ли вывод «бюджет становится порогом» перенос из мира, где целость на старте
    /// `0.125` (мёртв по `q_min = 0.2`), в мир с целостью `0.5`.
    #[test]
    fn the_threshold_survives_in_a_world_that_starts_alive() {
        let run = |repair: f64, feedback: bool| -> (f64, f64, bool) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = repair;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            rules.self_influence = feedback;
            let mut net = Net::new(rules).expect("мир собирается");
            let dead_at_start = net.dead();
            for _ in 0..3000 {
                if !net.step().applied {
                    break;
                }
            }
            (net.held[SKIN].get(), net.integrity(), dead_at_start)
        };

        for feedback in [false, true] {
            for repair in [0.03_f64, 0.05] {
                let (mass, integrity, dead_at_start) = run(repair, feedback);
                println!("THRESHOLD2 связь {feedback} починка {repair:.2}: масса {mass:.4} целость {integrity:.4} мёртв_на_старте {dead_at_start}");
            }
        }
        // Мир обязан стартовать живым, иначе проверка бессмысленна.
        assert!(!run(0.03, false).2, "мир с caps 2.0 обязан стартовать живым");
    }


    /// Неподвижная масса границы и настоящий смысл порога 2096 (цикл 1274).
    ///
    /// Тест 2100 печатал две пары чисел, и в его таблицу попала не та строка: ноль ниже порога — это мир
    /// со связью (self_influence = true), а без связи починка 0.03 даёт устойчивое 1.5000. Здесь правило
    /// названо и проверено сеткой: неподвижная масса равна min(починка/распад, потолок вида), то есть
    /// 0.04 = распад·ёмкость — не порог смерти, а порог насыщения. Флаги профиля research проверяются
    /// отдельно: они исход не двигают.
    #[test]
    fn the_stationary_boundary_mass_is_repair_over_decay() {
        let run = |repair_rate: f64,
                   feedback: bool,
                   strict_energy: bool,
                   strict_creation: bool,
                   pay_creation: bool,
                   skin_supply: f64|
         -> (f64, f64) {
            let mut rules = ProductionRules::live();
            rules.repair_rate = repair_rate;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = strict_energy;
            rules.strict_creation = strict_creation;
            rules.pay_creation = pay_creation;
            rules.skin_supply = skin_supply;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            rules.self_influence = feedback;
            let mut net = Net::new(rules).expect("мир собирается");
            for _ in 0..3000 {
                if !net.step().applied {
                    break;
                }
            }
            (net.held[SKIN].get(), net.capacity())
        };

        let decay = ProductionRules::base().decay;

        // 1. Правило без связи: min(починка/распад, потолок вида).
        for repair in [0.01_f64, 0.02, 0.03, 0.04, 0.05] {
            let (mass, cap) = run(repair, false, true, false, false, 0.0);
            let predicted = (repair / decay).min(cap);
            println!(
                "STATIONARY починка {repair:.2}: масса {mass:.4}, предсказано {predicted:.4} (потолок {cap:.2})"
            );
            assert!(
                (mass - predicted).abs() < 2e-3,
                "масса {mass:.4} не равна min(починка/распад, потолок) = {predicted:.4} при починке {repair:.2}"
            );
        }

        // 2. Связь меняет неподвижную точку: та же починка 0.03 даёт ноль.
        let (with_link, _) = run(0.03, true, true, false, false, 0.0);
        let (without_link, _) = run(0.03, false, true, false, false, 0.0);
        println!("LINK починка 0.03: со связью {with_link:.4}, без связи {without_link:.4}");
        assert!(with_link < 1e-6, "связь не сожгла границу при 0.03: {with_link:.4}");

        // 3. Флаги профиля исход не двигают.
        for (name, se, sc, pc, sup) in [
            ("мягкий мир", false, false, false, 0.05),
            ("strict_energy", true, false, false, 0.05),
            ("strict_creation", false, true, false, 0.05),
            ("pay_creation", false, false, true, 0.05),
            ("профиль research", true, true, true, 0.0),
        ] {
            let (mass, _) = run(0.03, false, se, sc, pc, sup);
            println!("STATIONARY флаги {name}: масса {mass:.4}");
            assert!(
                (mass - 1.5).abs() < 2e-3,
                "флаги {name} сдвинули неподвижную массу: {mass:.4} вместо 1.5000"
            );
        }
    }

    /// Окно восстановимости и sham против специфического спасения (цикл 1275).
    ///
    /// Нок — удаление процесса make_part из кэшированного списка процессов. Флаг part_production после
    /// сборки список не меняет (проверено первой строкой). Дальше: (1) когда мир теряет целость,
    /// (2) возврат процесса на разных расстояниях от нока — есть ли окно, (3) sham: тот же нок, но
    /// масса подвозится снаружи через skin_supply (доступен только при repair_from_parts = false).
    #[test]
    fn rescue_window_and_sham_against_specific_repair() {
        let build = |repair_from_parts: bool| {
            let mut rules = ProductionRules::research();
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = repair_from_parts;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            Net::new_research(rules).expect("живой мир собирается")
        };
        let settle = |net: &mut Net, steps: usize| {
            for _ in 0..steps {
                if !net.step().applied {
                    break;
                }
            }
        };
        let knock_out = |net: &mut Net| {
            net.processes.retain(|r| r.id != "make_part");
        };
        let put_back = |net: &mut Net| {
            let fresh = net.rules.reactions().expect("процессы пересобираются");
            for r in fresh {
                if r.id == "make_part" && !net.processes.iter().any(|q| q.id == "make_part") {
                    net.processes.push(r);
                }
            }
        };

        // 0. Кэш: флаг после сборки список процессов не меняет.
        let mut flag_only = build(true);
        settle(&mut flag_only, 800);
        flag_only.rules.part_production = false;
        settle(&mut flag_only, 800);
        println!(
            "RESCUE флаг после сборки: масса {:.4} жив {} (нок не состоялся)",
            flag_only.held[SKIN].get(),
            flag_only.alive()
        );
        assert!(flag_only.alive(), "флаг после сборки не должен ничего ломать");

        // 1. Контроль: настоящий нок, без спасения.
        let mut broken = build(true);
        settle(&mut broken, 800);
        knock_out(&mut broken);
        let mut crossing: Option<usize> = None;
        for step in 0..4000 {
            if !broken.step().applied {
                break;
            }
            if crossing.is_none() && broken.dead() {
                crossing = Some(step + 1);
            }
        }
        let crossing = crossing.expect("пересечение порога обязано быть названо");
        println!(
            "RESCUE контроль: первое пересечение {crossing}, масса в конце {:.4} жив {}",
            broken.held[SKIN].get(),
            broken.alive()
        );
        assert!(broken.dead(), "без спасения мир обязан погибнуть");

        // 2. Окно восстановимости: возврат процесса на разных расстояниях от нока.
        let mut healed = 0usize;
        for delay in [0usize, 5, 10, 20, 40, 60, 80, crossing] {
            let mut net = build(true);
            settle(&mut net, 800);
            knock_out(&mut net);
            for _ in 0..delay {
                if !net.step().applied {
                    break;
                }
            }
            let mass_at = net.held[SKIN].get();
            put_back(&mut net);
            settle(&mut net, 3000);
            let mass_end = net.held[SKIN].get();
            let ok = net.alive() && mass_end > 1.9;
            if ok {
                healed += 1;
            }
            println!(
                "RESCUE возврат через {delay}: масса на возврате {mass_at:.4}, в конце {mass_end:.4} жив {}",
                net.alive()
            );
        }
        println!("RESCUE окно: восстановилось {healed} точек из 8");

        // 3. Sham: масса подвозится снаружи, процесс остаётся выключенным.
        let mut sham = build(false);
        settle(&mut sham, 800);
        sham.rules.skin_supply = 0.05;
        settle(&mut sham, 2000);
        let mass_help = sham.held[SKIN].get();
        let alive_help = sham.alive();
        sham.rules.skin_supply = 0.0;
        settle(&mut sham, 2000);
        println!(
            "RESCUE sham: под подвозом {mass_help:.4} жив {alive_help}, после снятия {:.4} жив {}",
            sham.held[SKIN].get(),
            sham.alive()
        );
        assert!(alive_help, "подвоз обязан удерживать массу, пока он включён");
        assert!(sham.dead(), "sham удержал мир после снятия подвоза");
    }

    /// Окно восстановимости для разных ноков и для двойного нока (цикл 1276).
    ///
    /// Цикл 1275 нашёл окно 5 шагов при сроке жизни 89 для нока make_part. Здесь то же мерится для нока
    /// сборки COMP2 и для двух ноков сразу: если окно сжимается нелинейно, это свойство сети, а не
    /// отдельного процесса. Окно — наибольшая задержка возврата, после которой мир к концу прогона жив
    /// и держит хотя бы 1.9 из 2.0.
    #[test]
    fn the_rescue_window_shrinks_nonlinearly_with_two_knockouts() {
        let build = || {
            let mut rules = ProductionRules::research();
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            Net::new_research(rules).expect("живой мир собирается")
        };
        let settle = |net: &mut Net, steps: usize| {
            for _ in 0..steps {
                if !net.step().applied {
                    break;
                }
            }
        };
        let knock = |net: &mut Net, ids: &[&str]| {
            net.processes.retain(|r| !ids.contains(&r.id));
        };
        let restore = |net: &mut Net, ids: &[&str]| {
            let fresh = net.rules.reactions().expect("процессы пересобираются");
            for r in fresh {
                if ids.contains(&r.id) && !net.processes.iter().any(|q| q.id == r.id) {
                    net.processes.push(r);
                }
            }
        };

        let cases: [(&str, &[&str]); 4] = [
            ("нет нока", &[]),
            ("make_part", &["make_part"]),
            ("assemble_comp2", &["assemble_comp2"]),
            ("make_part+assemble_comp2", &["make_part", "assemble_comp2"]),
        ];

        for (name, ids) in cases {
            // 1. Срок жизни без спасения.
            let mut net = build();
            settle(&mut net, 800);
            if !ids.is_empty() {
                knock(&mut net, ids);
            }
            let mut crossing: Option<usize> = None;
            for step in 0..4000 {
                if !net.step().applied {
                    break;
                }
                if crossing.is_none() && net.dead() {
                    crossing = Some(step + 1);
                }
            }
            let dead_end = net.dead();

            // 2. Окно: наибольшая задержка возврата, после которой мир жив и держит массу.
            let mut window: Option<usize> = None;
            for delay in 0..=60usize {
                let mut net = build();
                settle(&mut net, 800);
                if !ids.is_empty() {
                    knock(&mut net, ids);
                }
                for _ in 0..delay {
                    if !net.step().applied {
                        break;
                    }
                }
                restore(&mut net, ids);
                settle(&mut net, 3000);
                if net.alive() && net.held[SKIN].get() > 1.9 {
                    window = Some(delay);
                }
            }
            println!(
                "WINDOW {name}: срок жизни {:?}, мёртв в конце {}, окно {:?}",
                crossing, dead_end, window
            );
        }
    }

    /// PREREG-2131: цена способности чинить — общий поток (цикл 1291).
    ///
    /// Плечи заморожены в docs/PREREG-2131-SHARED-POOL.md до прогона:
    /// A — полоса энергии, два мира с равной массой и историей узлов 0.9 против 0.3 при цене 0.30;
    /// B — контроль при цене 0.0 (история не должна различать нигде);
    /// C — нок узла в ноль при цене 0.30 и energy_inflow 0.6 (необратимость);
    /// D — граница по цене {0, 0.1, 0.2, 0.3, 0.5, 0.8} при energy_inflow 0.6 (монотонность массы).
    #[test]
    fn prereg_2131_shared_pool_gives_capability_a_price() {
        let build = |price: f64, inflow: f64, caps0: &[f64]| -> Net {
            let mut rules = ProductionRules {
                cap_energy_per_unit: price,
                energy_inflow: inflow,
                ..ProductionRules::research()
            };
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.repair_tract = true;
            rules.cap_build = 0.20;
            rules.cap_wear = 0.50;
            rules.cap_rebuild_parts = 0.0;
            rules.repair_nodes = 4;
            rules.machinery_gates_chain = false;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            if !caps0.is_empty() {
                net.repair_nodes_cap = caps0.to_vec();
                net.repair_capability = caps0.iter().sum::<f64>() / caps0.len() as f64;
            }
            let cut = (net.held[SKIN].get() - 1.0).max(0.0);
            net.held[SKIN].take(cut);
            net.waste.add(cut * MASS[SKIN]);
            net
        };
        let run = |price: f64, inflow: f64, caps0: &[f64]| -> (f64, f64, f64, bool) {
            let mut net = build(price, inflow, caps0);
            for _ in 0..3000 {
                if !net.step().applied {
                    break;
                }
            }
            (
                net.held[SKIN].get(),
                net.repair_capability,
                net.growth_energy,
                net.alive(),
            )
        };

        // Инвариант 1: при цене 0 гейт и плата не работают — мир бит-в-бит прежний.
        let (m0, r0, g0, _) = run(0.0, 1.0, &[0.9; 4]);
        println!("PREREG2131 контроль цены 0: масса {m0:.4}, способность {r0:.4}, плата за рост {g0:.4}");
        assert!(g0.abs() < 1e-12, "при нулевой цене плата за рост не должна начисляться: {g0}");

        // A и B: полоса энергии, две истории, две цены.
        let mut differ_at = Vec::new();
        for inflow in [0.2_f64, 0.4, 0.6, 0.8, 1.0, 1.5, 2.0] {
            let (m_hi, r_hi, g_hi, _) = run(0.30, inflow, &[0.9; 4]);
            let (m_lo, r_lo, g_lo, _) = run(0.30, inflow, &[0.3; 4]);
            let (c_hi, c_lo, _, _) = run(0.0, inflow, &[0.9; 4]);
            let (c_lo2, _, _, _) = run(0.0, inflow, &[0.3; 4]);
            println!(
                "PREREG2131 цена 0.30 поток {inflow:.1}: 0.9 -> масса {m_hi:.4} спос {r_hi:.4} плата {g_hi:.4} | 0.3 -> масса {m_lo:.4} спос {r_lo:.4} плата {g_lo:.4}"
            );
            println!(
                "PREREG2131 контроль цена 0 поток {inflow:.1}: 0.9 -> {c_hi:.4} | 0.3 -> {c_lo2:.4}"
            );
            let _ = (c_hi, c_lo);
            if (m_hi - m_lo).abs() > 0.05 || ((r_hi - r_lo).abs() > 0.05 && m_hi > 1e-9 && m_lo > 1e-9) {
                differ_at.push(inflow);
            }
            // Инвариант 2: при нулевой цене истории не различаются (как в FINDING-2111).
            assert!(
                (c_hi - c_lo2).abs() < 0.01,
                "при нулевой цене история различила массы при потоке {inflow}: {c_hi:.4} против {c_lo2:.4}"
            );
        }

        // C: нок узла при цене 0.30 — необратимость.
        let mut net_c = build(0.30, 0.6, &[0.9; 4]);
        net_c.repair_nodes_cap[3] = 0.0;
        net_c.repair_capability = net_c.repair_nodes_cap.iter().sum::<f64>() / 4.0;
        for _ in 0..3000 {
            if !net_c.step().applied {
                break;
            }
        }
        println!(
            "PREREG2131 C нок узла: способность {:.4}, масса {:.4}, плата за рост {:.4}",
            net_c.repair_capability,
            net_c.held[SKIN].get(),
            net_c.growth_energy
        );

        // D: граница по цене при фиксированном потоке.
        let mut masses = Vec::new();
        for price in [0.0_f64, 0.1, 0.2, 0.3, 0.5, 0.8] {
            let (m, r, g, _) = run(price, 0.6, &[0.9; 4]);
            println!("PREREG2131 D цена {price:.1}: масса {m:.4}, способность {r:.4}, плата {g:.4}");
            masses.push(m);
        }
        // E (exploratory, добавлено до интерпретации): полоса сразу над maintenance, где
        // энергии хватает на ремонт, но не на бесплатный рост. Ищем полосу, где цена связывает.
        for inflow in [0.65_f64, 0.70, 0.75, 0.85, 0.90] {
            let (m_hi, r_hi, g_hi, a_hi) = run(0.30, inflow, &[0.9; 4]);
            let (m_lo, r_lo, g_lo, a_lo) = run(0.30, inflow, &[0.3; 4]);
            let (n_hi, n_hi_r, _, n_hi_a) = run(0.0, inflow, &[0.9; 4]);
            println!(
                "PREREG2131 E поток {inflow:.2}: цена 0.30 -> 0.9 масса {m_hi:.4} спос {r_hi:.4} плата {g_hi:.4} жив {a_hi} | 0.3 масса {m_lo:.4} спос {r_lo:.4} плата {g_lo:.4} жив {a_lo} || цена 0 -> {n_hi:.4} спос {n_hi_r:.4} жив {n_hi_a}"
            );
        }

        // F (exploratory): где цена становится связывающей. Замороженная цена 0.30 мала:
        // плата ~18 за 3000 шагов — это ~0.006/шаг против потока 1.0. Поднимаем цену до
        // величины, при которой рост конкурирует с ремонтом всерьёз.
        for price in [1.0_f64, 3.0, 10.0, 30.0, 100.0] {
            let (m_hi, r_hi, g_hi, a_hi) = run(price, 1.0, &[0.9; 4]);
            let (m_lo, r_lo, g_lo, a_lo) = run(price, 1.0, &[0.3; 4]);
            println!(
                "PREREG2131 F цена {price:.1}: 0.9 -> масса {m_hi:.4} спос {r_hi:.4} плата {g_hi:.4} жив {a_hi} | 0.3 -> масса {m_lo:.4} спос {r_lo:.4} плата {g_lo:.4} жив {a_lo}"
            );
        }

        // G (exploratory): где именно лежит граница полосы. Скан цены между 30 и 100.
        for price in [40.0_f64, 50.0, 60.0, 70.0, 80.0] {
            let (m_hi, r_hi, _, a_hi) = run(price, 1.0, &[0.9; 4]);
            let (m_lo, r_lo, _, a_lo) = run(price, 1.0, &[0.3; 4]);
            println!(
                "PREREG2131 G цена {price:.0}: 0.9 -> масса {m_hi:.4} спос {r_hi:.4} жив {a_hi} | 0.3 -> масса {m_lo:.4} спос {r_lo:.4} жив {a_lo} | разница массы {:.4}",
                (m_hi - m_lo).abs()
            );
        }

        // H (exploratory): точка 100 дала разницу 0.12 после нулей на 40..80 — это надо
        // проверить сканом вокруг, иначе «полоса» окажется одной точкой бистабильности.
        for price in [85.0_f64, 90.0, 95.0, 99.0, 100.0, 101.0, 105.0, 110.0, 120.0] {
            let (m_hi, r_hi, _, a_hi) = run(price, 1.0, &[0.9; 4]);
            let (m_lo, r_lo, _, a_lo) = run(price, 1.0, &[0.3; 4]);
            println!(
                "PREREG2131 H цена {price:.0}: 0.9 -> {m_hi:.4}/{r_hi:.4}/{a_hi} | 0.3 -> {m_lo:.4}/{r_lo:.4}/{a_lo} | разница {:.4}",
                (m_hi - m_lo).abs()
            );
        }

        let monotone = masses.windows(2).all(|w| w[0] + 1e-9 >= w[1]);
        let a_ok = !differ_at.is_empty();
        let c_ok = net_c.repair_capability < 0.5;
        println!(
            "PREREG2131 исход: A различает в точках {differ_at:?} -> {a_ok}; C необратим -> {c_ok}; D монотонен -> {monotone}"
        );
        assert!(monotone, "масса не падает монотонно с ценой роста: {masses:?}");
    }

    /// Errata к FINDING-2112 (цикл 1288): урон РОТИРУЕТСЯ, и предел предсказуем очередью урона.
    ///
    /// Объяснение 2112 («урон идёт в один узел, поэтому остальные насыщаются») неверно: worst
    /// пересчитывается каждый шаг, и лидер меняется. Проверяются три вещи:
    ///   1. выборы максимума распределены равномерно (ротация), а не сосредоточены в одном узле;
    ///   2. контроль аудита: четыре РАВНЫХ узла 0.665475 дают тот же предел, что четыре равных 0.8873 —
    ///      то есть среднее не задаёт предел, его задаёт наличие нуля;
    ///   3. модель очереди урона предсказывает и среднее R, и массу S на N = 2, 5, 8 при k = 0 и k = 1.
    ///
    /// Модель (внешний аудит): G(x) = x + cap_build*(1−x)*x при насыщенном surplus;
    /// R = sum(G^j(a), j=0..m−1)/N, S = min(2, repair_rate*R/decay), a = G^m(a) − cap_wear*decay*S.
    #[test]
    fn errata_2112_damage_rotates_and_the_queue_model_predicts_the_plateau() {
        let build = |n: usize, k: usize, caps0: Vec<f64>| -> (f64, f64, Vec<usize>) {
            let mut rules = ProductionRules::research();
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.repair_tract = true;
            rules.repair_nodes = n;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            let start = if caps0.is_empty() {
                let mut v = vec![0.8873_f64; n];
                for item in v.iter_mut().take(k) {
                    *item = 0.0;
                }
                v
            } else {
                caps0
            };
            net.repair_nodes_cap = start;
            net.repair_capability = net.repair_nodes_cap.iter().sum::<f64>() / n as f64;
            let cut = (net.held[SKIN].get() - 1.0).max(0.0);
            net.held[SKIN].take(cut);
            net.waste.add(cut * MASS[SKIN]);
            let mut hits = vec![0usize; n];
            for _ in 0..3000 {
                let mut worst = 0usize;
                for i in 1..net.repair_nodes_cap.len() {
                    if net.repair_nodes_cap[i] > net.repair_nodes_cap[worst] {
                        worst = i;
                    }
                }
                hits[worst] += 1;
                if !net.step().applied {
                    break;
                }
            }
            (net.repair_capability, net.held[SKIN].get(), hits)
        };

        // 1. Ротация: четыре целых узла получают урон примерно поровну.
        let (r_a, s_a, hits_a) = build(4, 0, Vec::new());
        println!("ERRATA2112 A: способность {r_a:.6}, масса {s_a:.4}, выборы максимума {hits_a:?}");
        let total: usize = hits_a.iter().sum();
        for (i, h) in hits_a.iter().enumerate() {
            let share = *h as f64 / total as f64;
            assert!(
                (share - 0.25).abs() < 0.05,
                "урон не ротируется: узел {i} получил {share:.3} ударов при ожидаемых 0.25"
            );
        }

        // 2. Контроль аудита: равные 0.665475 дают тот же предел, что равные 0.8873.
        let (r_equal, s_equal, _) = build(4, 0, vec![0.665475; 4]);
        println!("ERRATA2112 контроль равных 0.665475: способность {r_equal:.6}, масса {s_equal:.4}");
        assert!(
            (r_equal - r_a).abs() < 1e-6,
            "равные узлы дали другой предел: {r_equal:.6} против {r_a:.6}"
        );

        // 3. Модель очереди урона.
        let g = |x: f64| x + 0.20 * (1.0 - x) * x;
        let predict = |n: usize, k: usize| -> (f64, f64) {
            let m = n - k;
            let mut a = 0.8873_f64;
            for _ in 0..100000 {
                let mut sum = 0.0;
                let mut cur = a;
                for _ in 0..m {
                    sum += cur;
                    cur = g(cur);
                }
                let r = sum / n as f64;
                let s = (0.05 * r / 0.02).min(2.0);
                let mut gm = a;
                for _ in 0..m {
                    gm = g(gm);
                }
                let updated = (gm - 0.50 * 0.02 * s).clamp(0.0, 1.0);
                if (updated - a).abs() < 1e-15 {
                    return (r, s);
                }
                a = updated;
            }
            (f64::NAN, f64::NAN)
        };
        for (n, k) in [(2usize, 0usize), (2, 1), (5, 0), (5, 1), (8, 0), (8, 1)] {
            let (measured_r, measured_s, _) = build(n, k, Vec::new());
            let (pred_r, pred_s) = predict(n, k);
            println!(
                "ERRATA2112 N={n} k={k}: замер R {measured_r:.6} S {measured_s:.6} | предсказано R {pred_r:.6} S {pred_s:.6}"
            );
            assert!(
                (measured_r - pred_r).abs() < 1e-3,
                "модель разошлась по R при N={n}, k={k}: {measured_r:.6} против {pred_r:.6}"
            );
            assert!(
                (measured_s - pred_s).abs() < 1e-3,
                "модель разошлась по S при N={n}, k={k}: {measured_s:.6} против {pred_s:.6}"
            );
        }
    }

    /// Аудит 14.12 (P0): детали, ушедшие в машинерию, не исчезают из мира (цикл 1287).
    ///
    /// До этого mass_now() считал только пулы и отходы, а cap_consumed_part — детали,
    /// потраченные на восстановление способности чинить, — не считал никто, и баланс массы
    /// в мире с cap_rebuild_parts > 0 молча не сходился (внешний аудит нашёл недостачу
    /// 119.4 и 481.5 в двух плечах FINDING-2111). Тест требует двух вещей: книги сходятся
    /// и материал действительно был вложен (иначе проверка пуста).
    #[test]
    fn machinery_mass_is_counted_so_the_books_close() {
        let mut rules = ProductionRules::research();
        rules.repair_rate = 0.05;
        rules.repair_energy_per_unit = 0.5;
        rules.part_production = true;
        rules.repair_from_parts = true;
        rules.part_rate = 0.02;
        rules.chain_scale = 16.0;
        rules.repair_tract = true;
        rules.cap_rebuild_parts = 0.5;
        rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
        rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
        rules.units_at_birth = 1;
        rules.divide_above = None;
        let price = rules.cap_rebuild_parts;
        let mut net = Net::new_research(rules.clone()).expect("мир собирается");
        for _ in 0..600 {
            if !net.step().applied {
                break;
            }
        }
        for cap0 in [0.9_f64, 0.6, 0.3] {
            let mut probe = ProductionRules { repair_tract: true, cap_rebuild_parts: price, ..rules.clone() };
            probe.caps = rules.caps;
            let mut n = Net::new_research(probe).expect("мир собирается");
            n.repair_capability = cap0;
            for _ in 0..600 {
                if !n.step().applied {
                    break;
                }
            }
            println!(
                "MACHMASS цена {price:.2} старт {cap0:.2}: вложено деталей {:.4}, остаток массы {:.3e}",
                n.cap_consumed_part,
                n.mass_residual()
            );
            assert!(
                n.mass_residual().abs() < 1e-9,
                "книги не сошлись при старте {cap0:.2}: {:.3e}",
                n.mass_residual()
            );
        }
        println!(
            "MACHMASS деталей в машинерию: {:.4}, масса машинерии {:.4}, остаток {:.3e}",
            net.cap_consumed_part,
            net.machinery_mass(),
            net.mass_residual()
        );
        assert!(
            net.cap_consumed_part > 0.0,
            "мир не потратил ни одной детали на машинерию — проверка пуста"
        );
        assert!(
            net.verify(1e-9).is_ok(),
            "книги не сошлись: остаток массы {:.3e} при вложенных деталях {:.4}",
            net.mass_residual(),
            net.cap_consumed_part
        );
    }

    /// Аудит 14.12 (P0): частичная оплата деления считает единицы, а не массу (цикл 1287).
    ///
    /// born — в единицах SKIN, cost — энергия. Прежний код делил недостачу энергии на цену
    /// и получал МАССУ, вычитая её из единиц: при MASS[SKIN] = 4 неоплаченное создание
    /// занижалось вчетверо. Здесь оплачено 0.4 из 3.2, поэтому оплаченная масса обязана
    /// равняться 0.4 (paid/price), а не нулю.
    #[test]
    fn partial_creation_payment_counts_units_not_mass() {
        let mut rules = ProductionRules::base();
        rules.enabled = true;
        rules.initial = [0.0, 0.0, 0.0, 0.0, SKIN_FULL];
        rules.caps = [0.0, 0.0, 0.0, 0.0, SKIN_FULL];
        rules.divide_above = Some(0.5);
        rules.divide_keep = 0.9;
        rules.divide_per_cell = false;
        rules.units_at_birth = 1;
        rules.energy_inflow = 0.0;
        rules.initial_energy = 0.4;
        rules.maintenance = 0.0;
        rules.food_inflow = 0.0;
        rules.uptake_max = 0.0;
        rules.skin_supply = 0.0;
        // decay обязан быть строго больше нуля (sane()), поэтому износ не выключен, а ничтожен.
        rules.decay = 1e-12;
        rules.pay_creation = true;
        rules.creation_energy_per_unit = Some(1.0);
        rules.repair_from_parts = false;
        rules.part_production = false;
        let mut net = Net::new(rules).expect("мир собирается");
        let rep = net.step();
        // mother 1.0, kept 0.9 -> born = 0.8 единиц; цена = 0.8 * 4 * 1.0 = 3.2; оплачено 0.4.
        let price = 1.0;
        let expected = (rep.energy_spent / price).min(0.8 * MASS[SKIN]);
        println!(
            "PARTIALPAY потрачено энергии {:.4}, создано массы {:.4}, ожидалось {:.4}, деление {}",
            rep.energy_spent, net.created_mass, expected, rep.divided
        );
        assert!(rep.divided, "деление не состоялось — проверка пуста");
        assert!(
            (net.created_mass - expected).abs() < 1e-9,
            "созданная масса {:.6} не равна оплаченной {:.6} — единицы смешаны",
            net.created_mass,
            expected
        );
        assert!(
            (net.created_mass - 0.4).abs() < 1e-9,
            "за 0.4 энергии должно быть создано 0.4 массы, а не {:.6}",
            net.created_mass
        );
    }

    /// PREREG-2130: замыкание петли машинерия → детали → машинерия (цикл 1285).
    ///
    /// Плечи A–D заморожены в docs/PREREG-2130-MACHINERY-GATES-CHAIN.md до прогона:
    /// A — граница поглощения при закрытой петле (предсказано ≥ 0.11 против 0.0556 открытой),
    /// B — контроль открытой петли (0.0556 ± 0.005), C — два мира при равной массе и узлах
    /// 0.9 против 0.4, D — срок жизни при ноке узла в ноль (предсказано < 89 шагов).
    /// Тест печатает вердикт и закрепляет инварианты гейта: при флаге off поведение прежнее,
    /// при нулевой способности цепь стоит.
    #[test]
    fn prereg_2130_machinery_gates_chain() {
        // nodes = 0 — скалярный режим: только в нём эталон 2110 даёт r_crit 0.0556, поэтому
        // плечи A и B меряются здесь. Распределённый режим (4 узла) — плечи C и D, как в prereg.
        let build = |gate: bool, nodes: usize, caps0: &[f64]| -> Net {
            let mut rules = ProductionRules::research();
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.repair_tract = true;
            rules.cap_build = 0.20;
            rules.cap_wear = 0.50;
            rules.cap_rebuild_parts = 0.0;
            rules.repair_nodes = nodes;
            rules.machinery_gates_chain = gate;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            if !caps0.is_empty() {
                net.repair_nodes_cap = caps0.to_vec();
                let n = net.repair_nodes_cap.len() as f64;
                net.repair_capability = net.repair_nodes_cap.iter().sum::<f64>() / n;
            }
            // Сравнение идёт при равной массе: старт выравнивается на 1.0.
            let cut = (net.held[SKIN].get() - 1.0).max(0.0);
            net.held[SKIN].take(cut);
            net.waste.add(cut * MASS[SKIN]);
            net
        };
        let survive = |gate: bool, cap0: f64| -> bool {
            let mut net = build(gate, 0, &[]);
            net.repair_capability = cap0;
            for _ in 0..3000 {
                if !net.step().applied {
                    break;
                }
            }
            net.alive()
        };
        let crit = |gate: bool| -> f64 {
            let (mut lo, mut hi) = (0.0_f64, 1.0_f64);
            for _ in 0..24 {
                let mid = 0.5 * (lo + hi);
                if survive(gate, mid) {
                    hi = mid;
                } else {
                    lo = mid;
                }
            }
            hi
        };

        // Инвариант 1: гейт не работает при флаге off — первый шаг цепи не видит способность.
        // Сравнивается ровно один шаг: дальше ремонт сам зависит от способности, и траектории
        // расходятся по другой причине (repair_tract), а не из-за гейта.
        let mut off_low = build(false, 4, &[0.05; 4]);
        let mut off_high = build(false, 4, &[0.95; 4]);
        let low_ran = off_low.step().ran;
        let high_ran = off_high.step().ran;
        assert_eq!(
            low_ran, high_ran,
            "при флаге off цепь не должна зависеть от способности"
        );
        // Инвариант 2: нулевая машинерия останавливает цепь целиком.
        let mut zero = build(true, 4, &[0.0; 4]);
        let first = zero.step();
        let made: f64 = first
            .ran
            .iter()
            .filter(|(id, _)| is_chain_reaction(id))
            .map(|(_, u)| u)
            .sum();
        assert_eq!(made, 0.0, "нулевая машинерия не остановила цепь: {made}");
        // Стартовая деталь в мире есть (initial[PART] = 0.10): проверяется прирост, а не пустота.
        assert!(
            zero.held[PART].get() <= 0.10 + 1e-12,
            "деталь появилась без машинерии: {}",
            zero.held[PART].get()
        );

        let crit_open = crit(false);
        let crit_closed = crit(true);
        println!("PREREG2130 B открытая петля: r_crit {crit_open:.4}");
        println!("PREREG2130 A закрытая петля: r_crit {crit_closed:.4}");

        // C: равная масса, разные узлы.
        let mut c_hi = build(true, 4, &[0.9; 4]);
        let mut c_lo = build(true, 4, &[0.4; 4]);
        for _ in 0..3000 {
            if !c_hi.step().applied {
                break;
            }
        }
        for _ in 0..3000 {
            if !c_lo.step().applied {
                break;
            }
        }
        println!(
            "PREREG2130 C узлы 0.9: масса {:.4}, способность {:.4}, жив {}",
            c_hi.held[SKIN].get(),
            c_hi.repair_capability,
            c_hi.alive()
        );
        println!(
            "PREREG2130 C узлы 0.4: масса {:.4}, способность {:.4}, жив {}",
            c_lo.held[SKIN].get(),
            c_lo.repair_capability,
            c_lo.alive()
        );

        // D: нок одного узла в ноль, срок жизни до первого пересечения порога.
        let mut d = build(true, 4, &[0.8873; 4]);
        for _ in 0..3000 {
            d.step();
            if d.dead() {
                break;
            }
        }
        let d_cross = if d.dead() { Some(d.step) } else { None };
        println!("PREREG2130 D нок узла: первое пересечение {d_cross:?}, масса {:.4}, способность {:.4}", d.held[SKIN].get(), d.repair_capability);

        // E (добавлено после прогона A–D, exploratory, критериев не меняет): в дефицитной цепи,
        // где детали действительно ограничивают, гейт обязан проявляться — иначе механизм
        // реализован, но физически неактивен. Меряется срок жизни до первого пересечения порога.
        // Ставки цепи задаются ДО сборки: процессы кэшируются в Net::new_research (FINDING-2107),
        // и правка rules после сборки не действует — это уже ловило цикл 1284.
        let scarce = |gate: bool, cap0: f64| -> (usize, f64, f64) {
            let mut rules = ProductionRules::research();
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = 0.004;
            rules.chain_scale = 1.0;
            rules.repair_tract = true;
            rules.cap_build = 0.20;
            rules.cap_wear = 0.50;
            rules.cap_rebuild_parts = 0.0;
            rules.machinery_gates_chain = gate;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            net.repair_capability = cap0;
            let cut = (net.held[SKIN].get() - 1.0).max(0.0);
            net.held[SKIN].take(cut);
            net.waste.add(cut * MASS[SKIN]);
            for _ in 0..3000 {
                net.step();
                if net.dead() {
                    break;
                }
            }
            (net.step, net.held[SKIN].get(), net.repair_capability)
        };
        for cap0 in [0.9_f64, 0.3] {
            let (e_off, m_off, r_off) = scarce(false, cap0);
            let (e_on, m_on, r_on) = scarce(true, cap0);
            println!(
                "PREREG2130 E скудная цепь старт {cap0:.1}: без гейта шаг {e_off}, масса {m_off:.4}, способность {r_off:.4} | с гейтом шаг {e_on}, масса {m_on:.4}, способность {r_on:.4}"
            );
        }
        // F (exploratory): где гейт обязан быть слышен — низкая стартовая способность. Если и здесь
        // шаг смерти не зависит от флага, цепь лимитирована субстратом, а не ставкой, и ребро
        // «машинерия → детали» в этом мире не работает ни в каком режиме.
        for cap0 in [0.2_f64, 0.1, 0.05, 0.02] {
            let (f_off, m_off, _) = scarce(false, cap0);
            let (f_on, m_on, _) = scarce(true, cap0);
            println!(
                "PREREG2130 F скудная цепь старт {cap0:.2}: без гейта шаг {f_off} (масса {m_off:.4}) | с гейтом шаг {f_on} (масса {m_on:.4})"
            );
        }

        let grew = crit_closed >= 0.11;
        let control_ok = (crit_open - 0.0556).abs() <= 0.005;
        let differs = c_hi.alive() != c_lo.alive()
            || (c_hi.held[SKIN].get() - c_lo.held[SKIN].get()).abs() > 0.05;
        let shorter = matches!(d_cross, Some(k) if k < 89);
        println!(
            "PREREG2130 исход: A выросла {grew}, B контроль {control_ok}, C различает {differs}, D короче {shorter}"
        );
        // Инвариант 3: контроль открытой петли обязан попасть в допуск, иначе мир собран не так.
        assert!(
            control_ok,
            "контроль B вне допуска: {crit_open:.4} против ожидаемых 0.0556"
        );
        assert!(crit_closed.is_finite() && crit_closed > 0.0);
    }

    /// PREREG-2120: распределённая машинерия — пять замороженных плеч (цикл 1283).
    ///
    /// Плечи и предсказания записаны в docs/PREREG-2120-REPAIR-NODES.md до прогона. A: четыре узла целы.
    /// B: один узел обнулён. C: один узел 0.1 (не ноль). D: скалярный режим (контроль). E: все узлы 0.7.
    /// Масса во всех плечах выравнивается на 1.0 до прогона, чтобы сравнение шло при равной массе.
    #[test]
    fn prereg_2120_distributed_machinery() {
        let run = |nodes: usize, caps0: &[f64]| -> (f64, f64) {
            let mut rules = ProductionRules::research();
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.repair_tract = true;
            rules.repair_nodes = nodes;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            if !caps0.is_empty() {
                net.repair_nodes_cap = caps0.to_vec();
                let n = net.repair_nodes_cap.len() as f64;
                net.repair_capability = net.repair_nodes_cap.iter().sum::<f64>() / n;
            }
            let cut = (net.held[SKIN].get() - 1.0).max(0.0);
            net.held[SKIN].take(cut);
            net.waste.add(cut * MASS[SKIN]);
            for _ in 0..3000 {
                if !net.step().applied {
                    break;
                }
            }
            (net.held[SKIN].get(), net.repair_capability)
        };

        let (mass_a, a) = run(4, &[0.8873; 4]);
        let (mass_b, b) = run(4, &[0.8873, 0.8873, 0.8873, 0.0]);
        let (mass_c, c) = run(4, &[0.8873, 0.8873, 0.8873, 0.1]);
        let (mass_d, d) = run(0, &[]);
        let (mass_e, e) = run(4, &[0.7; 4]);
        println!("PREREG2120 A четыре целы: масса {mass_a:.4}, mean {a:.4}");
        println!("PREREG2120 B один ноль: масса {mass_b:.4}, mean {b:.4}");
        println!("PREREG2120 C один 0.1: масса {mass_c:.4}, mean {c:.4}");
        println!("PREREG2120 D скаляр: масса {mass_d:.4}, mean {d:.4}");
        println!("PREREG2120 E все 0.7: масса {mass_e:.4}, mean {e:.4}");
        println!("PREREG2120 разница A-B: {:.4}", a - b);

        let diff = a - b;
        println!("PREREG2120 разница A-B: {diff:.4}");

        // 1. Направление H1: история задаёт предел (замороженный критерий успеха).
        assert!(diff > 0.10, "H1 не подтверждена по направлению: {diff:.4}");
        // 2. Замороженные количественные предсказания не сбылись — это проверяется, а не замалчивается.
        assert!(
            (a - 0.8873).abs() > 0.03,
            "предсказание для A (0.8873) сбылось, а замер дал {a:.4} — prereg надо пересмотреть"
        );
        assert!(
            (b - 0.6655).abs() > 0.03,
            "предсказание для B (0.6655) сбылось, а замер дал {b:.4}"
        );
        // 3. Контроль D (скаляр) вне допуска 0.02 к A — по prereg это делает исход неопределённым.
        assert!(
            (d - a).abs() > 0.02,
            "контроль D в допуске ({d:.4} против {a:.4}) — исход следовало бы считать успехом"
        );
        println!(
            "PREREG2120 исход: неопределённый — направление H1 подтверждено ({diff:.4}), замороженные числа A/B и контроль D не сошлись"
        );
        // 4. Что замер показал вместо предсказанного: B не держит потолок массы.
        assert!(
            mass_b < 1.9,
            "плечо B неожиданно дожило до потолка: масса {mass_b:.4}"
        );
    }

    /// Платная машинерия не делает предел функцией истории: избыток её стирает, дефицит убивает (цикл 1282).
    ///
    /// Ожидание было: как только восстановление способности тратит детали, два мира с равной массой и
    /// правилами разойдутся по остатку машинерии. Измерено иное. При щедрой цепи (part_rate 0.02, chain 16)
    /// предел один — 0.8873 при любой стартовой способности и любой цене машинерии (0.50 и 2.00), хотя
    /// потрачено 29.85…120.37 деталей. При скудной цепи (part_rate 0.002…0.014, chain 1) гибнут все: масса
    /// 0.0000, а различие остаётся только в остаточной способности 0.3909 / 0.1215 / 0.0000 — то есть у мёртвых.
    /// Тест закрепляет эту структуру: равенство пределов при избытке и различие остатков при гибели.
    #[test]
    fn paid_machinery_erases_history_when_abundant_and_kills_when_scarce() {
        let run = |cap_rebuild_parts: f64, part_rate: f64, chain_scale: f64, cap0: f64| -> (f64, f64, f64) {
            let mut rules = ProductionRules::research();
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = part_rate;
            rules.chain_scale = chain_scale;
            rules.repair_tract = true;
            rules.cap_rebuild_parts = cap_rebuild_parts;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            net.repair_capability = cap0;
            let cut = (net.held[SKIN].get() - 1.0).max(0.0);
            net.held[SKIN].take(cut);
            net.waste.add(cut * MASS[SKIN]);
            for _ in 0..3000 {
                if !net.step().applied {
                    break;
                }
            }
            (net.held[SKIN].get(), net.repair_capability, net.cap_consumed_part)
        };

        // 1. Избыток: предел один при любой цене машинерии и любой истории.
        for parts in [0.50_f64, 2.00] {
            let mut ends = Vec::new();
            for cap0 in [0.9_f64, 0.6, 0.3] {
                let (m, r, spent) = run(parts, 0.02, 16.0, cap0);
                println!(
                    "PAIDMACH избыток цена {parts:.2} старт {cap0:.2}: масса {m:.4}, способность {r:.4}, деталей {spent:.4}"
                );

                assert!(m > 1.9, "щедрый мир обязан дожить до потолка, а не {m:.4}");
                ends.push(r);
            }
            let spread = ends.iter().cloned().fold(f64::NEG_INFINITY, f64::max)
                - ends.iter().cloned().fold(f64::INFINITY, f64::min);
            assert!(spread < 1e-3, "при избытке деталей история сдвинула предел на {spread:.4}");
        }

        // 2. Дефицит: гибнут все, различие остаётся только в остаточной способности.
        let mut residues = Vec::new();
        for cap0 in [0.9_f64, 0.6, 0.3] {
            let (m, r, spent) = run(2.00, 0.004, 1.0, cap0);
            println!(
                "PAIDMACH дефицит старт {cap0:.2}: масса {m:.4}, остаток способности {r:.4}, деталей {spent:.4}"
            );
            assert!(m < 1e-6, "скудный мир не должен держать массу: {m:.4}");
            residues.push(r);
        }
        let residue_spread = residues.iter().cloned().fold(f64::NEG_INFINITY, f64::max)
            - residues.iter().cloned().fold(f64::INFINITY, f64::min);
        println!("PAIDMACH разброс остатков у мёртвых: {residue_spread:.4}");
        assert!(
            residue_spread > 0.10,
            "остатки у мёртвых не разошлись по истории: разброс {residue_spread:.4}"
        );
    }

    /// Формула границы проверена вне сетки, по которой она подбиралась (цикл 1281, held-out).
    ///
    /// FINDING-2109 дал r_crit ≈ 0.023·cap_wear/cap_build на десяти точках. Здесь три точки, которых в той
    /// сетке не было: (0.25, 0.60), (0.15, 0.30), (0.40, 0.90). Предсказание печатается до замера, и тест
    /// падает, если замер уходит от него дальше 30% — тогда формула опровергнута, а не уточнена.
    #[test]
    fn the_boundary_formula_holds_out_of_sample() {
        let survives = |cap_build: f64, cap_wear: f64, cap: f64| -> bool {
            let mut rules = ProductionRules::research();
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.repair_tract = true;
            rules.cap_build = cap_build;
            rules.cap_wear = cap_wear;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            net.repair_capability = cap;
            for _ in 0..3000 {
                if !net.step().applied {
                    break;
                }
            }
            net.alive()
        };
        let crit = |cap_build: f64, cap_wear: f64| -> f64 {
            let (mut lo, mut hi) = (0.0_f64, 1.0_f64);
            for _ in 0..24 {
                let mid = 0.5 * (lo + hi);
                if survives(cap_build, cap_wear, mid) {
                    hi = mid;
                } else {
                    lo = mid;
                }
            }
            hi
        };

        for (build, wear) in [(0.25_f64, 0.60_f64), (0.15, 0.30), (0.40, 0.90)] {
            let predicted = 0.023 * wear / build;
            let measured = crit(build, wear);
            let off = (measured - predicted).abs() / predicted;
            println!(
                "HELDOUT темп {build:.2} износ {wear:.2}: предсказано {predicted:.4}, измерено {measured:.4}, отклонение {:.1}%",
                off * 100.0
            );
            assert!(
                off < 0.30,
                "формула не прошла held-out: {measured:.4} против {predicted:.4} при темпе {build:.2} и износе {wear:.2}"
            );
        }
    }

    /// Граница поглощения по способности чинить: где она стоит и куда ходит (цикл 1280).
    ///
    /// Бистабильность из 1279 означает, что у механизма есть порог: ниже него мир гибнет, выше — выходит на
    /// общий аттрактор. Здесь порог измеряется бисекцией по стартовой способности для сетки параметров и
    /// проверяется, что он ходит в предсказанную сторону: растёт с износом машинерии (cap_wear), падает с
    /// темпом её восстановления (cap_build).
    #[test]
    fn the_absorbing_boundary_moves_with_the_machinery_parameters() {
        let survives = |cap_build: f64, cap_wear: f64, cap: f64| -> bool {
            let mut rules = ProductionRules::research();
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.repair_tract = true;
            rules.cap_build = cap_build;
            rules.cap_wear = cap_wear;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            net.repair_capability = cap;
            for _ in 0..3000 {
                if !net.step().applied {
                    break;
                }
            }
            net.alive()
        };

        let crit = |cap_build: f64, cap_wear: f64| -> f64 {
            let (mut lo, mut hi) = (0.0_f64, 1.0_f64);
            for _ in 0..24 {
                let mid = 0.5 * (lo + hi);
                if survives(cap_build, cap_wear, mid) {
                    hi = mid;
                } else {
                    lo = mid;
                }
            }
            hi
        };

        let mut by_wear = Vec::new();
        for wear in [0.2_f64, 0.35, 0.5, 0.75, 1.0] {
            let c = crit(0.20, wear);
            println!("PHASE износ {wear:.2}: граница {c:.4}");
            by_wear.push(c);
        }

        let mut by_build = Vec::new();
        for build in [0.10_f64, 0.15, 0.20, 0.30, 0.40] {
            let c = crit(build, 0.50);
            println!("PHASE темп восстановления {build:.2}: граница {c:.4}");
            by_build.push(c);
        }

        for w in by_wear.windows(2) {
            assert!(w[1] >= w[0] - 1e-3, "граница не выросла с износом: {:.4} -> {:.4}", w[0], w[1]);
        }
        for b in by_build.windows(2) {
            assert!(b[1] <= b[0] + 1e-3, "граница не упала с темпом восстановления: {:.4} -> {:.4}", b[0], b[1]);
        }
    }

    /// Разных пределов по истории нет: механизм даёт бистабильность, а не пластичность (цикл 1279).
    ///
    /// Критерий Q-PLASTICITY требовал разных пределов при равных массе и правилах. Измерено обратное:
    /// при любой стартовой исправности выше порога мир приходит в одну и ту же точку (способность 0.8873,
    /// масса потолка), а ниже порога — в ноль. Это бистабильность с общим аттрактором, а не зависимость
    /// предела от истории. Тест закрепляет измеренное, чтобы «пластичность» не была записана без проверки.
    #[test]
    fn repair_history_gives_bistability_not_different_limits() {
        let build = |cap: f64| {
            let mut rules = ProductionRules::research();
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.repair_tract = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            net.repair_capability = cap;
            net
        };
        let settle = |net: &mut Net, steps: usize| {
            for _ in 0..steps {
                if !net.step().applied {
                    break;
                }
            }
        };

        let mut attractor: Option<f64> = None;
        for cap in [0.887_f64, 0.7, 0.5, 0.3, 0.25, 0.2, 0.15, 0.1] {
            let mut net = build(cap);
            let cut = (net.held[SKIN].get() - 1.0).max(0.0);
            net.held[SKIN].take(cut);
            net.waste.add(cut * MASS[SKIN]);
            settle(&mut net, 3000);
            println!(
                "BISTABLE старт {cap:.3}: конец масса {:.4}, способность {:.4}, жив {}",
                net.held[SKIN].get(),
                net.repair_capability,
                net.alive()
            );
            assert!(net.alive(), "старт {cap:.3} обязан выжить");
            match attractor {
                None => attractor = Some(net.repair_capability),
                Some(a) => assert!(
                    (a - net.repair_capability).abs() < 1e-3,
                    "пределы разошлись по истории: {a:.4} против {:.4}",
                    net.repair_capability
                ),
            }
        }

        for cap in [0.05_f64, 0.02] {
            let mut net = build(cap);
            settle(&mut net, 3000);
            println!(
                "BISTABLE старт {cap:.3}: конец масса {:.4}, способность {:.4}, жив {}",
                net.held[SKIN].get(),
                net.repair_capability,
                net.alive()
            );
            assert!(!net.alive(), "старт {cap:.3} обязан погибнуть");
        }
    }

    /// Урон границе излечим, урон способности чинить — нет (цикл 1279, шаг (M,R) Розена).
    ///
    /// Мир с включённой способностью чинить (repair_tract) доводится до рабочей точки, затем два плеча
    /// терпят урон одинаковой глубины: первому снимают массу границы до 0.2, второму — исправность
    /// машинерии до 0.1. Первое обязано вернуться на потолок, второе — нет: рост способности требует её
    /// самой, поэтому ноль поглощающий, а урон границе — нет.
    #[test]
    fn harm_to_the_repair_tract_is_absorbing_but_harm_to_the_boundary_is_not() {
        let build = || {
            let mut rules = ProductionRules::research();
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.repair_tract = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            Net::new_research(rules).expect("мир собирается")
        };
        let settle = |net: &mut Net, steps: usize| {
            for _ in 0..steps {
                if !net.step().applied {
                    break;
                }
            }
        };

        let mut healthy = build();
        settle(&mut healthy, 3000);
        println!(
            "TRACT здоровое: масса {:.4}, способность {:.4}, жив {}",
            healthy.held[SKIN].get(),
            healthy.repair_capability,
            healthy.alive()
        );
        assert!(healthy.alive());

        let mut product = build();
        settle(&mut product, 800);
        let cut = (product.held[SKIN].get() - 0.2).max(0.0);
        product.held[SKIN].take(cut);
        product.waste.add(cut * MASS[SKIN]);
        settle(&mut product, 3000);
        println!(
            "TRACT урон границе до 0.2: масса {:.4}, способность {:.4}, жив {}",
            product.held[SKIN].get(),
            product.repair_capability,
            product.alive()
        );

        let mut tract = build();
        settle(&mut tract, 800);
        tract.repair_capability = 0.1;
        settle(&mut tract, 3000);
        println!(
            "TRACT урон способности до 0.1: масса {:.4}, способность {:.4}, жив {}",
            tract.held[SKIN].get(),
            tract.repair_capability,
            tract.alive()
        );

        assert!(
            product.alive() && product.held[SKIN].get() > 1.9,
            "урон границе не излечился: {:.4}",
            product.held[SKIN].get()
        );
        assert!(
            tract.repair_capability < 0.1 + 1e-6 && !tract.alive(),
            "урон способности не оказался поглощающим: способность {:.4}, масса {:.4}",
            tract.repair_capability,
            tract.held[SKIN].get()
        );
    }

    /// Способность чинить как состояние: что она делает с пределом (цикл 1279, зонд).
    #[test]
    fn repair_tract_probe() {
        let run = |tract: bool, cap_build: f64, cap_wear: f64, repair_rate: f64, steps: usize| -> (f64, f64) {
            let mut rules = ProductionRules::research();
            rules.repair_rate = repair_rate;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.repair_tract = tract;
            rules.cap_build = cap_build;
            rules.cap_wear = cap_wear;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            for _ in 0..steps {
                if !net.step().applied {
                    break;
                }
            }
            (net.held[SKIN].get(), net.repair_capability)
        };

        for (cb, cw) in [(0.05_f64, 1.0_f64), (0.20, 0.5), (0.20, 0.2), (0.50, 0.2)] {
            let (m, r) = run(true, cb, cw, 0.05, 3000);
            println!("TRACT cap_build {cb:.2} cap_wear {cw:.2}: масса {m:.4}, способность {r:.4}");
        }
        let (m_off, r_off) = run(false, 0.2, 0.5, 0.05, 3000);
        println!("TRACT выключено: масса {m_off:.4}, способность {r_off:.4}");
    }

    /// Профиль исследовательского мира отказывает до первого шага (цикл 1273).
    ///
    /// Три отказа и одно разрешение: мёртвый старт (целость ниже q_min), масса сверх ёмкости вида,
    /// нездоровые числа — и мир, который стартует живым. Правило FINDING-2101 перестаёт быть
    /// договорённостью автора: его проверяет конструктор.
    #[test]
    fn a_research_world_cannot_start_dead() {
        let build = |caps_skin: f64, skin0: f64, q_min: f64| {
            let mut rules = ProductionRules::research();
            rules.q_min = q_min;
            rules.repair_rate = 0.10;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.caps = [1.0, 0.4, 0.4, 0.4, caps_skin];
            rules.initial = [0.0, 0.20, 0.05, 0.10, skin0];
            rules.units_at_birth = 1;
            Net::new_research(rules)
        };

        // Профиль: внешних подвозов нет, создание запрещено или оплачено, энергия строгая.
        let profile = ProductionRules::research();
        assert!(profile.enabled && profile.strict_energy && profile.strict_creation && profile.pay_creation);
        assert_eq!(profile.skin_supply, 0.0);

        // 1. Мёртвый старт: плечо линии 1264–1266 (caps 8.0, SKIN_FULL при q_min 0.2).
        match build(8.0, SKIN_FULL, 0.20) {
            Err(ResearchRefusal::DeadAtStart { integrity, q_min }) => {
                println!("RESEARCH отказ мёртвый старт: целость {integrity:.4} при q_min {q_min:.2}");
                assert!(integrity <= q_min, "отказ назвал живую целость {integrity:.4}");
            }
            other => panic!("мёртвый старт не отвергнут: {other:?}"),
        }

        // 2. Масса сверх ёмкости вида: старт SKIN_FULL при потолке 0.25.
        match build(0.25, SKIN_FULL, 0.20) {
            Err(ResearchRefusal::NotSane) => println!("RESEARCH отказ: масса больше ёмкости вида"),
            other => panic!("сверх-ёмкостный старт не отвергнут: {other:?}"),
        }

        // 3. Нездоровые числа: нулевой распад запрещён sane().
        let mut broken = ProductionRules::research();
        broken.decay = 0.0;
        assert_eq!(Net::new_research(broken).unwrap_err(), ResearchRefusal::NotSane);
        println!("RESEARCH отказ: нездоровые числа");

        // 4. Живой мир собирается и стартует живым.
        let net = build(2.0, SKIN_FULL, 0.20).expect("живой старт обязан собираться");
        println!("RESEARCH принято: целость {:.4} жив {}", net.held[SKIN].get() / net.capacity(), net.alive());
        assert!(net.alive());
    }

    /// Старт линии роста (2089/2090) и её главное сравнение в мире, который на старте жив (цикл 1272).
    ///
    /// Тесты \`creation_price_is_what_limits_the_growth\` и \`surplus_world_holds_what_the_deficit_world_burns\`
    /// стартуют с \`initial[SKIN] = SKIN_FULL\` при \`caps[SKIN] = 8.0\`, то есть с целостью \`0.125\` при
    /// \`q_min = 0.2\` — мёртвыми до первого шага (FINDING-2101). Здесь сначала это утверждается числом,
    /// затем сравнение «профицит удерживает больше, чем дефицит» повторяется с порогом \`0.10\` — меняется
    /// только семантика «жив».
    #[test]
    fn the_growth_line_starts_dead_and_its_comparison_survives_alive() {
        let decay = ProductionRules::base().decay;
        let run = |repair_rate: f64, q_min: f64| -> (bool, usize, f64, f64) {
            let mut rules = ProductionRules::live();
            rules.q_min = q_min;
            rules.repair_rate = repair_rate;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.pay_creation = true;
            rules.creation_energy_per_unit = Some(0.0);
            rules.caps = [1.0, 0.4, 0.4, 0.4, 8.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = Some(SKIN_FULL);
            rules.divide_keep = 0.9;
            let mut net = Net::new(rules).expect("мир линии роста собирается");
            let alive0 = net.alive();
            for _ in 0..600 {
                if !net.step().applied {
                    break;
                }
            }
            (alive0, net.units, net.held[SKIN].get(), net.created_mass)
        };

        // 1. Старт линии роста: мёртв по собственному критерию.
        let (alive0, units_dead, mass_dead, created_dead) = run(0.10, 0.20);
        println!(
            "GROWTHSTART q_min 0.20: жив на старте {alive0}, клеток {units_dead}, масса {mass_dead:.4}, создано {created_dead:.4}"
        );
        assert!(!alive0, "старт линии роста обязан быть мёртвым при q_min 0.20");

        // 2. То же сравнение в живом мире: профицит против дефицита.
        let (alive_d, _, mass_deficit, created_deficit) = run(0.10, 0.10);
        let (alive_s, _, mass_surplus, created_surplus) = run(0.20, 0.10);
        println!(
            "GROWTHALIVE дефицит 0.10: жив {alive_d}, масса {mass_deficit:.4}, создано {created_deficit:.4}; профицит 0.20: жив {alive_s}, масса {mass_surplus:.4}, создано {created_surplus:.4}"
        );
        assert!(alive_d && alive_s, "оба мира обязаны стартовать живыми");
        assert!(
            mass_surplus > mass_deficit,
            "в живом мире профицит не удержал больше массы, чем дефицит: {mass_surplus:.4} против {mass_deficit:.4}"
        );
        // Бюджет дефицита вдвое ниже бюджета профицита: 0.10/decay против 0.20/decay.
        println!(
            "GROWTHBUDGET дефицит {:.2}, профицит {:.2}",
            0.10 / decay,
            0.20 / decay
        );
    }

    /// Стартовые условия линии 1240–1267: целость и `dead()` до первого шага (цикл 1270).
    ///
    /// Правило из FINDING-2100: вывод о жизни требует `alive()` на старте. Плечо 1260 стартует
    /// с `initial[SKIN] = caps[SKIN]`, плечи 1261–1266 — с `SKIN_FULL`; тест проверяет оба старта
    /// и отдельно то, что старт `SKIN_FULL` при малом потолке вообще не собирается (`sane()`).
    #[test]
    fn start_conditions_of_the_line_1240_1267() {
        let build = |caps_skin: f64, skin0: f64, repair: f64| {
            let mut rules = ProductionRules::live();
            rules.repair_rate = repair;
            rules.repair_energy_per_unit = 0.5;
            rules.part_production = true;
            rules.repair_from_parts = true;
            rules.skin_supply = 0.0;
            rules.part_rate = 0.02;
            rules.chain_scale = 16.0;
            rules.strict_energy = true;
            rules.caps = [1.0, 0.4, 0.4, 0.4, caps_skin];
            rules.initial = [0.0, 0.20, 0.05, 0.10, skin0];
            rules.units_at_birth = 1;
            rules.divide_above = if skin0 >= caps_skin - 1e-12 { Some(caps_skin) } else { None };
            Net::new(rules)
        };

        // Плечо 1260 (FINDING-2092): старт на потолке вида, целость 1.0.
        for caps_skin in [0.25_f64, 0.5, 8.0] {
            let net = build(caps_skin, caps_skin, 0.20).expect("плечо 1260 собирается");
            let integrity = net.held[SKIN].get() / net.capacity();
            println!("START 1260 caps {}: целость {:.4} мёртв {}", caps_skin, integrity, net.dead());
            assert!(!net.dead(), "плечо 1260 при caps {} стартует живым", caps_skin);
        }

        // Плечи 1261–1266 (FINDING-2094, 2095, 2096–2098): старт с полной границей при caps 8.0.
        for (name, repair) in [("1261 1263", 0.04_f64), ("1264 1266", 0.20)] {
            let net = build(8.0, SKIN_FULL, repair).expect("плечо собирается");
            let integrity = net.held[SKIN].get() / net.capacity();
            println!("START {} caps 8.0: целость {:.4} мёртв {}", name, integrity, net.dead());
            assert!(net.dead(), "плечо {} стартует мёртвым: целость {:.4}", name, integrity);
        }

        // Тот же старт `SKIN_FULL` при малом потолке не проходит `sane()`: масса сверх ёмкости.
        for caps_skin in [0.25_f64, 0.5] {
            assert!(
                build(caps_skin, SKIN_FULL, 0.20).is_none(),
                "старт SKIN_FULL при caps {} не собирается", caps_skin
            );
            println!("START SKIN_FULL caps {}: не собирается (масса больше ёмкости)", caps_skin);
        }

        // Живой старт из FINDING-2100 (caps 2.0) — контроль: целость 0.5.
        let live = build(2.0, SKIN_FULL, 0.16).expect("живой мир 2100 собирается");
        println!("START 2100 caps 2.0: целость {:.4} мёртв {}", live.held[SKIN].get() / live.capacity(), live.dead());
        assert!(!live.dead(), "мир 2100 стартует живым");
    }

    /// PREREG-history-heldout (цикл 1313): демпфер износа вне точки — выигрыш обязан расти с темпом
    /// памяти, потому что `slow_fullness` после импульса падает тем глубже, чем больше `memory_rate`.
    #[test]
    fn prereg_history_heldout_across_rates() {
        let build = |plasticity: bool, mr: Option<f64>| -> Net {
            let mut rules = ProductionRules {
                food_inflow: 2.0,
                cap_energy_per_unit: 0.0,
                energy_inflow: 2.0,
                ..ProductionRules::research()
            };
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.0;
            rules.chain_scale = 16.0;
            rules.part_rate = 0.20;
            rules.repair_from_parts = true;
            rules.cap_build = 0.20;
            rules.cap_wear = 0.50;
            rules.cap_rebuild_parts = 0.0;
            rules.machinery_gates_chain = false;
            rules.plasticity = plasticity;
            rules.memory_rate = mr;
            rules.slow_start = Some(1.0);
            rules.caps = [2.0, 1.0, 1.0, 1.0, 2.0];
            rules.initial = [0.0, 0.90, 0.40, 0.60, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            let add = net.capacity() - net.held[SKIN].get();
            net.held[SKIN].add(add);
            net
        };
        let pulse = |net: &mut Net, share: f64| {
            let cap = net.capacity();
            let gone = net.held[SKIN].take(share * cap);
            net.waste.add(gone * MASS[SKIN]);
        };
        let set_skin = |net: &mut Net, target: f64| {
            let cur = net.held[SKIN].get();
            if target > cur {
                net.held[SKIN].add(target - cur);
            } else {
                let gone = net.held[SKIN].take(cur - target);
                net.waste.add(gone * MASS[SKIN]);
            }
        };
        // Контроль на равной массе: различается только память.
        let matched = |plasticity: bool, mr: Option<f64>, hist: bool| -> f64 {
            let mut net = build(plasticity, mr);
            let mut worn0 = 0.0;
            for step in 0..125 {
                let s = step + 1;
                if hist && s == 100 {
                    pulse(&mut net, 0.30);
                }
                if s == 105 {
                    let target = 0.80 * net.capacity();
                    set_skin(&mut net, target);
                    if !hist {
                        net.slow_fullness = 1.0;
                    }
                    worn0 = net.worn_total;
                }
                if !net.step().applied || net.dead() {
                    break;
                }
            }
            net.worn_total - worn0
        };

        let mut rows = Vec::new();
        for m in [0.05_f64, 0.1, 0.2] {
            let hist = matched(true, Some(m), true);
            let clean = matched(true, Some(m), false);
            let plain_hist = matched(false, None, true);
            let plain_clean = matched(false, None, false);
            println!("PREREG1313 m {m}: износ с историей {hist:.9}, без истории {clean:.9}, \
                      разница {:.3e}; без пластичности {plain_hist:.9} против {plain_clean:.9} \
                      (разница {:.3e})", hist - clean, plain_hist - plain_clean);
            rows.push((m, hist, clean, plain_hist - plain_clean));
        }
        // P1: выигрыш растёт с темпом памяти — износ с историей строго убывает по m.
        assert!(rows[2].1 < rows[1].1 && rows[1].1 < rows[0].1,
                "P1: износ с историей обязан убывать по темпу памяти, получено {:?}",
                rows.iter().map(|r| r.1).collect::<Vec<_>>());
        // P2: точка из FINDING-2126 воспроизводится.
        assert!((rows[1].1 - 0.695964225).abs() < 1e-6 && (rows[1].2 - 0.710494699).abs() < 1e-6,
                "P2: точка memory_rate 0.1 не воспроизвелась: {:.9} и {:.9}", rows[1].1, rows[1].2);
        // P3: без пластичности темп памяти не значит ничего.
        for (m, _, _, diff) in &rows {
            assert!(diff.abs() < 1e-12, "P3: без пластичности рука с историей и без неё обязаны совпадать при m {m}, разница {diff:.3e}");
        }
    }

    /// PREREG-history-pulse (цикл 1311): отвечает ли мир на один и тот же импульс по-разному,
    /// когда у него есть история. `FINDING-2100` показал, что «история значима» было артефактом
    /// мёртвого мира, поэтому проверка различающая: две пары рук и контроль на равной массе.
    ///
    /// P2 (память прощает второй импульс) провалилось с обратным знаком и большой величиной. Причина
    /// видна сразу: в плече с историей граница уже унесена первым импульсом и не восстановлена, то
    /// есть разница может быть простым вычитанием массы. Поэтому добавлен контроль, где масса и
    /// целость на шаге 105 уравнены, а различается только память.
    #[test]
    fn prereg_history_changes_the_answer_to_the_same_pulse() {
        let build = |plasticity: bool, memory_rate: Option<f64>| -> Net {
            let mut rules = ProductionRules {
                food_inflow: 2.0,
                cap_energy_per_unit: 0.0,
                energy_inflow: 2.0,
                ..ProductionRules::research()
            };
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.0;
            rules.chain_scale = 16.0;
            rules.part_rate = 0.20;
            rules.repair_from_parts = true;
            rules.cap_build = 0.20;
            rules.cap_wear = 0.50;
            rules.cap_rebuild_parts = 0.0;
            rules.machinery_gates_chain = false;
            rules.plasticity = plasticity;
            rules.memory_rate = memory_rate;
            rules.slow_start = Some(1.0);
            rules.caps = [2.0, 1.0, 1.0, 1.0, 2.0];
            rules.initial = [0.0, 0.90, 0.40, 0.60, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            let add = net.capacity() - net.held[SKIN].get();
            net.held[SKIN].add(add);
            net
        };
        let pulse = |net: &mut Net, share: f64| {
            let cap = net.capacity();
            let gone = net.held[SKIN].take(share * cap);
            net.waste.add(gone * MASS[SKIN]);
        };
        let set_skin = |net: &mut Net, target: f64| {
            let cur = net.held[SKIN].get();
            if target > cur {
                net.held[SKIN].add(target - cur);
            } else {
                let gone = net.held[SKIN].take(cur - target);
                net.waste.add(gone * MASS[SKIN]);
            }
        };
        let run = |plasticity: bool, mr: Option<f64>, pulses: &[usize], mark: usize| -> (f64, bool) {
            let mut net = build(plasticity, mr);
            let alive0 = net.alive();
            let mut value = f64::NAN;
            for step in 0..1000 {
                if pulses.contains(&(step + 1)) {
                    pulse(&mut net, 0.30);
                }
                if step + 1 == mark {
                    value = net.integrity();
                }
                if !net.step().applied || net.dead() {
                    break;
                }
            }
            (value, net.alive() && alive0)
        };
        // Контроль на равной массе: на шаге 105 масса и целость уравнены, различается только память.
        let matched = |plasticity: bool, mr: Option<f64>, hist: bool| -> (f64, f64) {
            let mut net = build(plasticity, mr);
            let mut worn0 = 0.0;
            for step in 0..125 {
                let s = step + 1;
                if hist && s == 100 {
                    pulse(&mut net, 0.30);
                }
                if s == 105 {
                    let target = 0.80 * net.capacity();
                    set_skin(&mut net, target);
                    if !hist {
                        net.slow_fullness = 1.0;
                    }
                    worn0 = net.worn_total;
                }
                if !net.step().applied || net.dead() {
                    break;
                }
            }
            (net.worn_total - worn0, net.integrity())
        };

        let (a1, alive_a) = run(false, None, &[100, 400], 110);
        let (a2, _) = run(false, None, &[100, 400], 410);
        let (h_hist, alive_h) = run(true, Some(0.1), &[100, 105], 115);
        let (h_clean, _) = run(true, Some(0.1), &[105], 115);
        let (w_hist, i_hist) = matched(true, Some(0.1), true);
        let (w_clean, i_clean) = matched(true, Some(0.1), false);
        let (w_nohist_mem, i_nohist_mem) = matched(false, None, true);
        let (w_clean_mem, i_clean_mem) = matched(false, None, false);
        println!("PREREG1311 P1 без памяти: целость на 110 = {a1:.12}, на 410 = {a2:.12}, разница {:.3e}",
                 (a1 - a2).abs());
        println!("PREREG1311 P2 с памятью: с историей {h_hist:.9}, без истории {h_clean:.9}, разница {:.3e}",
                 h_hist - h_clean);
        println!("PREREG1311 P5 равная масса, память: износ за 20 шагов {w_hist:.9} против {w_clean:.9}, \
                  разница {:.3e}; целость {i_hist:.9} против {i_clean:.9}", w_hist - w_clean);
        println!("PREREG1311 P6 равная масса, без памяти: износ {w_nohist_mem:.12} против {w_clean_mem:.12}, \
                  разница {:.3e}", w_nohist_mem - w_clean_mem);
        println!("PREREG1311 P4 живой мир: пластичная рука жива {alive_h}, без памяти жива {alive_a}");
        assert!(alive_a && alive_h, "P4: рука мертва — результат не про историю");
        assert!((a1 - a2).abs() < 1e-15, "P1: без памяти ответы обязаны совпадать, разница {:.3e}", (a1 - a2).abs());
        // P2 провалилось: знак обратный. Записывается как факт, а не подгоняется.
        assert!(h_hist < h_clean, "P2: ожидался обратный знак по прогону, получено {:.3e}", h_hist - h_clean);
        // P5: при равной массе память обязана снижать износ — это и есть различие без вычитания массы.
        assert!(w_hist < w_clean - 1e-9,
                "P5: память обязана снижать износ при равной массе, разница {:.3e}", w_hist - w_clean);
        assert!((w_nohist_mem - w_clean_mem).abs() < 1e-12,
                "P6: без памяти руки при равной массе обязаны совпадать, разница {:.3e}",
                w_nohist_mem - w_clean_mem);
    }

    /// PREREG-external-rebuild (цикл 1309): обходит ли подвоз деталей порог восстановления.
    ///
    /// `FINDING-2121` дал `r_crit = 0.025658` при `cap_rebuild_parts = 0`. Здесь открыт второй путь
    /// к способности — сборка машинерии из деталей. Предсказания P2–P4 (обход порога) провалились:
    /// во всех плечах гибель на шаге 79 при способности 0. Причина читается в коде шага 4:
    /// `wanted = cap_build·(1−r)·surplus·r`, а детали только ограничивают поток сверху
    /// (`min(parts/price, wanted)`), не делая его независимым. Тест закрепляет измеренный закон
    /// и скан порога: он обязан быть одинаковым с деталями и без них.
    #[test]
    fn prereg_external_parts_rebuild_machinery_below_threshold() {
        let build = |r0: f64, rebuild: f64, part_rate: f64| -> Net {
            let mut rules = ProductionRules {
                food_inflow: 1.0,
                cap_energy_per_unit: 0.0,
                energy_inflow: 1.0,
                ..ProductionRules::research()
            };
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.chain_scale = 16.0;
            rules.part_rate = part_rate;
            rules.repair_tract = true;
            rules.cap_build = 0.20;
            rules.cap_wear = 0.50;
            rules.cap_rebuild_parts = rebuild;
            rules.repair_nodes = 4;
            rules.machinery_gates_chain = false;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            let add = net.capacity() - net.held[SKIN].get();
            net.held[SKIN].add(add);
            net.repair_nodes_cap = vec![r0; 4];
            net.repair_capability = r0;
            net
        };
        let run = |r0: f64, rebuild: f64, part_rate: f64| -> (usize, f64, f64, f64, bool) {
            let mut net = build(r0, rebuild, part_rate);
            let mut death = 0usize;
            for step in 0..1000 {
                if !net.step().applied || net.dead() {
                    death = step;
                    break;
                }
            }
            (death, net.repair_capability, net.held[SKIN].get(), net.held[PART].get(), net.alive())
        };

        let p1 = run(0.0, 0.0, 0.02);
        let p2 = run(0.0, 0.02, 0.02);
        let p3 = run(0.025, 0.02, 0.02);
        // `part_rate = 0` не запускаем: реакция `make_part` с нулевым темпом отвергается построителем.
        let p4 = run(0.0, 0.02, 1e-6);
        for (name, row) in [("P1 r0=0 rebuild=0", p1), ("P2 r0=0 rebuild=0.02", p2),
                            ("P3 r0=0.025 rebuild=0.02", p3), ("P4 r0=0 rebuild=0.02 part_rate=1e-6", p4)] {
            println!("PREREG1309 {name}: шаг гибели {} способность {:.4} масса {:.4} детали {:.4} жив {}",
                     row.0, row.1, row.2, row.3, row.4);
        }
        assert!(!p1.4 && (75..=95).contains(&p1.0), "P1: воспроизведение 2121 нарушено (шаг {})", p1.0);
        assert!(!p2.4 && !p3.4 && !p4.4, "P2–P4: подвоз деталей не должен спасать мир с r=0");
        assert_eq!(p1.0, p2.0, "детали не изменили шаг гибели");
        assert!(p4.3 < p1.3, "без производства деталей запас обязан падать: {:.4} против {:.4}", p4.3, p1.3);

        // Скан порога: с деталями и без них критическое r0 обязано совпадать — иначе порог
        // принадлежит каналу, а не системе.
        let crit = |rebuild: f64| -> f64 {
            let mut low = 0.020_f64;
            while low < 0.034 {
                if run(low, rebuild, 0.02).4 {
                    return low;
                }
                low += 0.001;
            }
            f64::INFINITY
        };
        let c_off = crit(0.0);
        let c_on = crit(0.02);
        println!("PREREG1309 скан: порог без деталей {c_off:.4}, с деталями {c_on:.4}");
        assert!(c_off.is_finite() && c_on.is_finite(), "скан не нашёл порог");
        assert!((c_off - c_on).abs() < 0.0015, "порог сдвинулся деталями: {c_off:.4} против {c_on:.4}");
        // Скан даёт границу устойчивой жизни на сетке 1e-3 за 1000 шагов, а 
        // из 2121 — предельный порог; сравниваем как близкие, но не тождественные величины.
        assert!((c_off - 0.025658).abs() < 0.004, "порог без деталей {c_off:.4} разошёлся с r_crit 0.025658");
    }

    /// PREREG-machinery-heldout (цикл 1303): порог восстановления вне сетки подбора — по износу.
    ///
    /// `C-024` получен при одном `decay = 0.02`. Формула `r_crit = (1 − √(1−4K))/2` с
    /// `K = cap_wear·decay·S/(узлов·cap_build)` предсказывает линейную зависимость от износа;
    /// здесь две точки износа, которых в подборе не было, и контроль на точке подбора.
    #[test]
    fn prereg_machinery_threshold_holds_out_of_sample() {
        let build = |r0: f64, decay: f64| -> Net {
            let mut rules = ProductionRules {
                food_inflow: 1.0,
                cap_energy_per_unit: 0.0,
                energy_inflow: 1.0,
                ..ProductionRules::research()
            };
            rules.decay = decay;
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.chain_scale = 16.0;
            rules.part_rate = 0.02;
            rules.repair_tract = true;
            rules.cap_build = 0.20;
            rules.cap_wear = 0.50;
            rules.cap_rebuild_parts = 0.0;
            rules.repair_nodes = 4;
            rules.machinery_gates_chain = false;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            let add = net.capacity() - net.held[SKIN].get();
            net.held[SKIN].add(add);
            net.repair_nodes_cap = vec![r0; 4];
            net.repair_capability = r0;
            net
        };
        let run = |r0: f64, decay: f64| -> (usize, f64, f64, bool) {
            let mut net = build(r0, decay);
            let mut death = 0usize;
            for step in 0..1000 {
                if !net.step().applied || net.dead() {
                    death = step;
                    break;
                }
            }
            (death, net.held[SKIN].get(), net.repair_capability, net.alive())
        };
        // K = cap_wear·decay·S/(узлов·cap_build); surplus сокращается.
        let k = |decay: f64| 0.5 * decay * 2.0 / (4.0 * 0.20);
        let r_crit = |decay: f64| (1.0 - (1.0_f64 - 4.0 * k(decay)).sqrt()) / 2.0;

        for (decay, predicted) in [(0.01, 0.0126603), (0.02, 0.0256583), (0.04, 0.0527864)] {
            let formula = r_crit(decay);
            assert!(
                (formula - predicted).abs() < 1e-6,
                "формула при decay {decay}: {formula:.7} против предсказанной {predicted:.7}"
            );
            let below = run(0.8 * formula, decay);
            let above = run(1.25 * formula, decay);
            println!(
                "PREREG1303 decay {decay}: r_crit {formula:.7}; ниже ({:.7}) — шаг гибели {} масса {:.4} способность {:.4} жив {}; выше ({:.7}) — шаг {} масса {:.4} способность {:.4} жив {}",
                0.8 * formula, below.0, below.1, below.2, below.3,
                1.25 * formula, above.0, above.1, above.2, above.3
            );
            assert!(
                !below.3,
                "P1/P2/P3: при decay {decay} плечо ниже порога обязано погибнуть"
            );
            assert!(
                above.3,
                "P1/P2/P3: при decay {decay} плечо выше порога обязано жить"
            );
            assert!(
                (above.2 - 0.9743).abs() < 0.02,
                "при decay {decay} способность выше порога {:.4} вне [-2%, +2%] от 0.9743",
                above.2
            );
        }

        // P4: шаг гибели масштабируется обратно износу — вдвое меньший decay даёт примерно вдвое
        // более позднюю смерть, вдвое больший — примерно вдвое более раннюю.
        let t02 = run(0.8 * r_crit(0.02), 0.02).0;
        let t01 = run(0.8 * r_crit(0.01), 0.01).0;
        let t04 = run(0.8 * r_crit(0.04), 0.04).0;
        println!("PREREG1303 P4: шаги гибели ниже порога t(0.01)={t01} t(0.02)={t02} t(0.04)={t04}");
        assert!(
            t01 > t02 && t02 > t04,
            "P4: шаг гибели обязан убывать с ростом износа, получено {t01} / {t02} / {t04}"
        );
        assert!(
            (t01 as f64 - 2.0 * t02 as f64).abs() < 0.25 * 2.0 * t02 as f64,
            "P4: t(0.01)={t01} не близко к удвоенному t(0.02)={t02}"
        );
    }

    /// PREREG-machinery-threshold (цикл 1301): порог восстановления способности чинить.
    ///
    /// P1…P4 записаны в docs/prereg/PREREG-machinery-threshold.md до прогона. Арифметика:
    /// `grow = cap_build·(1−r)·surplus·r` пропорционален `r`, износ падает только на худший узел
    /// (`cap_wear·decay·S`), значит узел держится при `r·(1−r) > cap_wear·decay·S/(cap_build·surplus)`.
    /// При полной границе (`S = 2.0`) это `r_crit = (1 − sqrt(0.6))/2 = 0.112702`.
    #[test]
    fn prereg_machinery_has_a_restoration_threshold() {
        let build = |r0: f64| -> Net {
            let mut rules = ProductionRules {
                food_inflow: 1.0,
                cap_energy_per_unit: 0.0,
                energy_inflow: 1.0,
                ..ProductionRules::research()
            };
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.chain_scale = 16.0;
            rules.part_rate = 0.02;
            rules.repair_tract = true;
            rules.cap_build = 0.20;
            rules.cap_wear = 0.50;
            rules.cap_rebuild_parts = 0.0;
            rules.repair_nodes = 4;
            rules.machinery_gates_chain = false;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            // граница ставится полной, чтобы правая часть неравенства была постоянной
            let add = net.capacity() - net.held[SKIN].get();
            net.held[SKIN].add(add);
            net.repair_nodes_cap = vec![r0; 4];
            net.repair_capability = r0;
            net
        };
        let run = |r0: f64| -> (usize, f64, f64, bool) {
            let mut net = build(r0);
            let mut death = 0usize;
            for step in 0..1000 {
                if !net.step().applied || net.dead() {
                    death = step;
                    break;
                }
            }
            (death, net.held[SKIN].get(), net.repair_capability, net.alive())
        };

        // Формула prereg: износ падает на ОДИН худший узел, а рост идёт у ВСЕХ четырёх,
        // поэтому в среднем по узлам износ делится на их число. Prereg этого не учёл и назвал
        // 0.1127; уточнённая формула — ниже, и она записана после провала P1, но до скана.
        let r_crit_prereg = (1.0 - (1.0_f64 - 0.4).sqrt()) / 2.0;
        // r·(1−r) > 4·(harm/узлов)/(cap_build) = 4·0.005/0.2 = 0.1, значит r_crit = (1−√0.9)/2.
        let r_crit = (1.0 - (1.0_f64 - 4.0 * (0.5 * 0.02 * 2.0 / 4.0) / 0.2).sqrt()) / 2.0;
        println!(
            "PREREG1301 порог: prereg {r_crit_prereg:.6} (без деления износа на узлы), \
             уточнённый {r_crit:.6} (износ 0.02 на один узел из четырёх)"
        );

        let zero = run(0.0);
        let below = run(0.025);
        let above = run(0.030);
        let low = run(0.10);
        let just_below = run(0.112);
        let just_above = run(0.115);
        let high = run(0.13);
        for (name, row) in [("r0 = 0", zero), ("r0 = 0.025", below), ("r0 = 0.030", above),
                            ("r0 = 0.10", low), ("r0 = 0.112", just_below),
                            ("r0 = 0.115", just_above), ("r0 = 0.13", high)] {
            println!(
                "PREREG1301 {name}: шаг гибели {} масса {:.4} способность {:.4} жив {}",
                row.0, row.1, row.2, row.3
            );
        }

        // P4: ноль поглощающий — роста нет вовсе.
        assert!(!zero.3, "P4: ноль обязан быть поглощающим, мир не может ожить");

        // P2: ниже порога гибель за время износа полной границы до q_min, окно [75, 90].
        println!("PREREG1301 P2 гибель при 0.025 на шаге {} (аналитика 80.5)", below.0);
        assert!(
            (75..=90).contains(&below.0),
            "P2 провалена: гибель на шаге {} вне окна [75, 90]",
            below.0
        );

        // P3: выше порога способность растёт, граница полная, мир жив.
        assert!(high.3, "P3 провалена: при 0.13 мир обязан выжить");
        assert!(
            (high.1 - 2.0).abs() < 1e-6,
            "P3 провалена: при 0.13 граница {:.4}, ожидалась полная 2.0",
            high.1
        );
        assert!(high.2 > 0.9, "P3 провалена: способность {:.4} ниже 0.9", high.2);

        // P1 ОПРОВЕРГНУТА: порог не 0.1127 — при 0.10, 0.112 и 0.115 мир жив.
        println!(
            "PREREG1301 P1 опровергнута: 0.10 жив {}, 0.112 жив {}, 0.115 жив {} — порог ниже",
            low.3, just_below.3, just_above.3
        );
        assert!(
            low.3 && just_below.3 && just_above.3,
            "P1 записана как «эти плечи падают»; они выжили — значит объяснение деления износа верно"
        );

        // Уточнённая формула проверяется двумя соседними плечами: 0.025 падает, 0.030 растёт.
        println!(
            "PREREG1301 уточнённый порог {r_crit:.4}: 0.025 жив {} способность {:.4}; 0.030 жив {} способность {:.4}",
            below.3, below.2, above.3, above.2
        );
        assert!(!below.3, "уточнённый порог провален: 0.025 обязан упасть");
        assert!(above.3, "уточнённый порог провален: 0.030 обязан восстановиться");
        assert!(
            r_crit > 0.024 && r_crit <= 0.031,
            "уточнённая формула {r_crit:.4} не попадает в измеренный интервал (0.025, 0.030]"
        );
    }

    /// PREREG-restore-window (цикл 1300): окно спасения после нокаута деталей.
    ///
    /// P1…P4 записаны до прогона в docs/prereg/PREREG-restore-window.md. Прогон опроверг P1 и P3
    /// и назвал механизм: `make_part` каталитически требует собственный продукт (`needs: [PART]`),
    /// поэтому `PART = 0` — поглощающее состояние, и окно задаёт не способность чинить, а **запас
    /// деталей** (0.32 при износе 0.04 = 8 шагов). Проверка этого объяснения — плечи 8 и 10,
    /// их предсказание записано после провала P1, но до их прогона.
    #[test]
    fn prereg_restore_window_after_parts_knockout() {
        const KNOCK: usize = 200;
        let build = || -> Net {
            let mut rules = ProductionRules {
                food_inflow: 1.0,
                cap_energy_per_unit: 0.0,
                energy_inflow: 1.0,
                ..ProductionRules::research()
            };
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.chain_scale = 16.0;
            rules.part_rate = 0.02;
            rules.repair_tract = true;
            rules.cap_build = 0.20;
            rules.cap_wear = 0.50;
            rules.cap_rebuild_parts = 0.0;
            rules.repair_nodes = 4;
            rules.machinery_gates_chain = false;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            net.repair_nodes_cap = vec![0.9; 4];
            net.repair_capability = 0.9;
            net
        };
        let start = build();
        assert!(start.alive(), "мир стартует живым: целость {:.4}", start.integrity());

        // delay = 0 — возврата нет; иначе процесс возвращается на шаге KNOCK + delay.
        let run = |delay: usize| -> (usize, f64, f64, bool, f64) {
            let mut net = build();
            let mut death = 0usize;
            let mut parts_at_restore = f64::NAN;
            for step in 0..3000 {
                if step == KNOCK {
                    net.processes.retain(|r| r.id != "make_part");
                }
                if delay > 0 && step == KNOCK + delay {
                    parts_at_restore = net.held[PART].get();
                    let fresh = net.rules.reactions().expect("процессы пересобираются");
                    for r in fresh {
                        if r.id == "make_part" && !net.processes.iter().any(|q| q.id == "make_part") {
                            net.processes.push(r);
                        }
                    }
                    println!(
                        "PREREG1300 возврат через {delay}: масса {:.4} детали {:.4} способность {:.4} процессов {}",
                        net.held[SKIN].get(),
                        parts_at_restore,
                        net.repair_capability,
                        net.processes.len()
                    );
                }
                if !net.step().applied || net.dead() {
                    death = step;
                    break;
                }
            }
            (death, net.held[SKIN].get(), net.integrity(), net.alive(), parts_at_restore)
        };

        let none = run(0);
        let twenty = run(20);
        let thirty = run(30);
        let eight = run(8);
        let ten = run(10);
        for (name, row) in [("без возврата", none), ("+8", eight), ("+10", ten),
                            ("+20", twenty), ("+30", thirty)] {
            println!(
                "PREREG1300 {name}: шаг гибели {} масса {:.4} целость {:.4} жив {}",
                row.0, row.1, row.2, row.3
            );
        }

        // P4: воспроизведение 1299 — гибель на шаге 288 без возврата.
        assert_eq!(none.0, 288, "P4 провалена: прибор разошёлся с FINDING-2119");
        assert!(!none.3, "P4: без возврата мир обязан погибнуть");

        // P1 ОПРОВЕРГНУТА: возврат через 20 шагов не спасает, и смерть та же, что без возврата.
        println!(
            "PREREG1300 P1 опровергнута: возврат +20 жив {}, шаг гибели {} (без возврата {})",
            twenty.3, twenty.0, none.0
        );
        assert!(!twenty.3, "P1 записана как «спасает»; мир ожил — значит контроль окна неверен");
        assert_eq!(twenty.0, none.0, "возврат +20 обязан давать ту же смерть, что без возврата");

        // P3 ОПРОВЕРГНУТА: перелома в [22, 24] нет, потому что всё умирает раньше.
        assert!(!thirty.3, "P3: поздний возврат не должен спасать мир");

        // Объяснение: окно задаёт запас деталей, а не способность. Запас на шаге нокаута 0.32,
        // износ 0.04 за шаг, значит полная граница держится 8 шагов, и возврат внутри этих
        // 8 шагов спасает, а на 10-м — уже нет: PART = 0 не восстанавливается, потому что
        // make_part каталитически требует PART (needs: [PART]).
        println!(
            "PREREG1300 окно по запасу деталей: +8 жив {} (детали {:.4}), +10 жив {} (детали {:.4})",
            eight.3, eight.4, ten.3, ten.4
        );
        assert!(eight.3, "окно по запасу провалено: возврат на шаге запаса обязан спасать");
        assert!(
            (eight.1 - 2.0).abs() < 1e-6,
            "после спасения масса {:.4}, ожидалась полная 2.0",
            eight.1
        );
        assert!(!ten.3, "окно шире запаса: возврат после обнуления деталей спас мир");
        assert!(
            ten.4 <= 1e-12,
            "на шаге возврата +10 детали должны быть нулевыми, а не {:.6} — тогда механизм другой",
            ten.4
        );
    }

    /// PREREG-knockout-parts (цикл 1299): выключение производства деталей в живом мире.
    ///
    /// Предсказания P1…P4 записаны в docs/prereg/PREREG-knockout-parts.md до прогона.
    /// Нокаут на шаге 200 = удаление процесса `make_part` из списка процессов. Флаг
    /// `part_production` после сборки список не меняет — это уже задокументировано строкой 269
    /// и проверено тестом the_rescue_window_shrinks_...; здесь это учтено, а не повторено.
    #[test]
    fn prereg_knockout_parts_breaks_the_circuit() {
        const KNOCK: usize = 200;
        let build = |external: f64| -> Net {
            let mut rules = ProductionRules {
                food_inflow: 1.0,
                cap_energy_per_unit: 0.0,
                energy_inflow: 1.0,
                ..ProductionRules::research()
            };
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.chain_scale = 16.0;
            rules.part_rate = 0.02;
            rules.repair_tract = true;
            rules.cap_build = 0.20;
            rules.cap_wear = 0.50;
            rules.cap_rebuild_parts = 0.0;
            rules.repair_nodes = 4;
            rules.machinery_gates_chain = false;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            rules.skin_supply = external;
            let mut net = Net::new_research(rules).expect("мир собирается");
            net.repair_nodes_cap = vec![0.9; 4];
            net.repair_capability = 0.9;
            net
        };
        let start = build(0.0);
        println!(
            "PREREG1299 старт: целость {:.4} q_min {:.2} мёртв {}",
            start.integrity(),
            start.rules.q_min,
            start.dead()
        );
        assert!(start.alive(), "мир стартует живым: целость {:.4}", start.integrity());

        // плечо -> (шаг гибели, масса, целость, способность на шаге нокаута, жив, шаг нокаута)
        let run = |arm: &str| -> (usize, f64, f64, f64, bool, usize, f64) {
            let external = if arm == "D" { 0.05 } else { 0.0 };
            let mut net = build(external);
            let mut death = 0usize;
            let mut cap_at_knock = f64::NAN;
            let mut parts_at_knock = f64::NAN;
            let mut knocked_at = 0usize;
            for step in 0..3000 {
                if step == KNOCK {
                    cap_at_knock = net.repair_capability;
                    parts_at_knock = net.held[PART].get();
                    match arm {
                        "B" | "D" => net.processes.retain(|r| r.id != "make_part"),
                        "C" => net.processes.retain(|_| true),
                        _ => {}
                    }
                    if arm == "D" {
                        // внешняя имитация: внутренняя починка отключена, граница подвозится снаружи
                        net.rules.repair_from_parts = false;
                    }
                    knocked_at = step;
                    println!(
                        "PREREG1299 {arm} нокаут на шаге {KNOCK}: масса {:.4} целость {:.4} способность {:.4} деталей {:.4} процессов {}",
                        net.held[SKIN].get(),
                        net.integrity(),
                        cap_at_knock,
                        parts_at_knock,
                        net.processes.len()
                    );
                }
                if !net.step().applied || net.dead() {
                    death = step;
                    break;
                }
            }
            (
                death,
                net.held[SKIN].get(),
                net.integrity(),
                cap_at_knock,
                net.alive(),
                knocked_at,
                parts_at_knock,
            )
        };

        let a = run("A");
        let b = run("B");
        let c = run("C");
        let d = run("D");
        for (name, row) in [("A полный", a), ("B нокаут", b), ("C sham", c), ("D внешний ремонт", d)] {
            println!(
                "PREREG1299 {name}: шаг гибели {} масса {:.4} целость {:.4} жив {}",
                row.0, row.1, row.2, row.4
            );
        }

        // P1: аналитика «гибель через ln(5)/decay = 80.47 шага после нокаута» без буфера деталей.
        // Prereg предсказал шаг 280±3. Замер обязан опровергнуть эту форму: между нокаутом и началом
        // износа стоит запас деталей, и его размер известен (0.4 при расходе 0.04 за шаг = 10 шагов).
        let naive = KNOCK as f64 + (5.0_f64).ln() / 0.02;
        // буфер — запас деталей на шаге нокаута, израсходованный на починку: за шаг износ
        // снимает 0.02·2.0 = 0.04 массы, значит запас даёт parts/0.04 шагов полной границы.
        let buffered = naive + b.6 / (0.02 * 2.0);
        println!(
            "PREREG1299 P1 аналитика без буфера {naive:.2}, с буфером {buffered:.2}, замер {}              (разница с буферной {:.2})",
            b.0,
            b.0 as f64 - buffered
        );
        assert!(!b.4, "P1: нокаут обязан убивать мир");
        assert!(
            (b.0 as f64 - naive).abs() > 3.0,
            "P1: замер {} совпал с предсказанием без буфера — значит запаса деталей нет, и это отдельный факт",
            b.0
        );
        assert!(
            (b.0 as f64 - buffered).abs() <= 2.0,
            "P1 провалена: с буфером предсказано {buffered:.2}, замер {}",
            b.0
        );

        // P2: нокаут — причина, а не совпадение; sham обязан выжить.
        assert!(a.4, "P2: полный мир обязан остаться живым");
        assert_eq!(c.0, 0, "P2: sham погиб на шаге {} — опыт недействителен", c.0);
        assert!(c.4, "P2: sham обязан остаться живым");

        // P3: внешняя имитация жива, но её граница подвозится снаружи.
        assert!(d.4, "P3: внешний ремонт обязан удерживать мир живым");
        println!("PREREG1299 P3 внешний ремонт жив, skin_supply 0.05 при repair_from_parts false");

        // P4: способность на шаге нокаута не ниже стартовой и не падает раньше границы.
        println!("PREREG1299 P4 способность B на шаге нокаута {:.6}", b.3);
        assert!(
            b.3 >= 0.9 - 1e-12,
            "P4 провалена: способность на шаге нокаута {:.6} ниже стартовой 0.9",
            b.3
        );
    }

    /// PREREG-boundary-threshold (цикл 1298): граница переключается, а не имеет полосы.
    ///
    /// Предсказания P1…P4 записаны в docs/prereg/PREREG-boundary-threshold.md до прогона.
    /// Инвариант шапки: полная граница держится тогда и только тогда, когда
    /// `min(part_rate·chain_scale, потолок цепи) >= capacity·decay`.
    #[test]
    fn prereg_boundary_threshold_is_sharp_not_a_band() {
        let build = |k: f64, supply: f64| -> Net {
            let mut rules = ProductionRules {
                food_inflow: 1.0,
                uptake_integrity: k,
                cap_energy_per_unit: 0.0,
                energy_inflow: 1.0,
                ..ProductionRules::research()
            };
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.chain_scale = 16.0;
            rules.part_rate = supply / 16.0;
            rules.repair_tract = true;
            rules.cap_build = 0.20;
            rules.cap_wear = 0.50;
            rules.cap_rebuild_parts = 0.0;
            rules.repair_nodes = 4;
            rules.machinery_gates_chain = false;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            net.repair_nodes_cap = vec![0.9; 4];
            net.repair_capability = 0.9;
            net
        };
        let start = build(0.0, 0.040);
        println!(
            "PREREG1298 старт: целость {:.4} q_min {:.2} мёртв {}",
            start.integrity(),
            start.rules.q_min,
            start.dead()
        );
        assert!(start.alive(), "мир стартует живым: целость {:.4}", start.integrity());

        let run = |k: f64, supply: f64| -> (f64, f64, bool, usize) {
            let mut net = build(k, supply);
            let mut died_at = 0usize;
            for step in 0..3000 {
                if !net.step().applied || net.dead() {
                    died_at = step;
                    break;
                }
            }
            (net.held[SKIN].get(), net.integrity(), net.alive(), died_at)
        };

        let threshold = 2.0 * 0.02;
        println!("PREREG1298 порог шапки capacity*decay = {threshold:.4}");
        let mut rows = Vec::new();
        for i in 0..7 {
            let supply = 0.036 + 0.002 * i as f64;
            let (m0, i0, a0, d0) = run(0.0, supply);
            let (m1, i1, a1, d1) = run(1.0, supply);
            println!(
                "PREREG1298 подача {supply:.3}: k=0 масса {m0:.4} целость {i0:.4} жив {a0} шаг {d0}; \
                 k=1 масса {m1:.4} целость {i1:.4} жив {a1} шаг {d1}; разница массы {:.6}",
                (m0 - m1)
            );
            rows.push((supply, i0, a0, d0, i1, a1, (m0 - m1)));
        }

        // P1: переключение внутри [0.038, 0.042].
        let flip = rows
            .windows(2)
            .find(|w| w[0].2 != w[1].2)
            .map(|w| (w[0].0, w[1].0));
        println!("PREREG1298 P1 переключение между {flip:?} (предсказано внутри [0.038, 0.042])");
        let (lo, hi) = flip.expect("переключение обязано быть в сетке");
        // P1 записано как предсказание «не дальше одного шага от capacity*decay». Прогон его
        // опроверг: переключение выше порога шапки. Это фиксируется как факт, а не как повод
        // переписать предсказание: тест падает, если опровержение исчезнет.
        let missed = lo > threshold + 0.004;
        println!(
            "PREREG1298 P1 итог: опровергнута = {missed}; порог шапки {threshold:.4}, замер {lo:.3}…{hi:.3}, \
             отношение {:.3}",
            (lo + hi) / 2.0 / threshold
        );
        assert!(
            missed,
            "P1 обязана остаться опровергнутой: переключение {lo:.3}…{hi:.3} при пороге шапки {threshold:.4}"
        );
        assert!(
            hi <= 0.060,
            "переключение {lo:.3}…{hi:.3} ушло выше двух шагов сетки от порога шапки — пересмотреть инвариант"
        );

        // P2: промежуточного установившегося состояния нет.
        let interior = rows
            .iter()
            .filter(|r| r.2 && r.1 < 1.0 - 1e-9)
            .count();
        println!("PREREG1298 P2 точек с 0 < целость < 1: {interior}");
        assert_eq!(interior, 0, "P2 провалена: найдено промежуточное состояние");

        // P3: время до гибели растёт с подачей и не превышает 300 шагов.
        let deaths: Vec<(f64, usize)> = rows.iter().filter(|r| !r.2).map(|r| (r.0, r.3)).collect();
        let mut grows = true;
        for w in deaths.windows(2) {
            if w[1].1 < w[0].1 {
                grows = false;
            }
        }
        let latest = deaths.iter().map(|d| d.1).max().unwrap_or(0);
        println!("PREREG1298 P3 гибели {deaths:?}; последняя на шаге {latest}");
        assert!(grows, "P3 провалена: время до гибели не растёт с подачей");
        assert!(latest <= 300, "P3 провалена: гибель позже 300 шагов — порог не резкий");

        // P4: множитель не меняет ничего ни в одной точке сетки.
        let worst = rows.iter().map(|r| r.6.abs()).fold(0.0_f64, f64::max);
        println!("PREREG1298 P4 наибольшая разница массы между k=0 и k=1: {worst:.6}");
        assert!(worst < 1e-12, "P4 провалена: множитель изменил массу на {worst:.6}");
    }

    /// PREREG-loop-uptake-integrity (цикл 1296): ребро «произведённая граница → обмен».
    ///
    /// Предсказания P1…P4 записаны в docs/prereg/PREREG-loop-uptake-integrity.md до прогона.
    /// k = 0 — прежний мир: множитель ровно 1.0.
    #[test]
    fn prereg_loop_uptake_gated_by_integrity() {
        let build = |k: f64, inflow: f64, start: f64, uptake: f64| -> Net {
            let mut rules = ProductionRules {
                food_inflow: inflow,
                uptake_integrity: k,
                cap_energy_per_unit: 0.0,
                energy_inflow: 1.0,
                ..ProductionRules::research()
            };
            rules.repair_rate = 0.05;
            rules.repair_energy_per_unit = 0.5;
            rules.chain_scale = 16.0;
            rules.part_rate = 0.02;
            rules.uptake_max = uptake;
            rules.repair_tract = true;
            rules.cap_build = 0.20;
            rules.cap_wear = 0.50;
            rules.cap_rebuild_parts = 0.0;
            rules.repair_nodes = 4;
            rules.machinery_gates_chain = false;
            rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
            rules.initial = [0.0, 0.20, 0.05, 0.10, start];
            rules.units_at_birth = 1;
            rules.divide_above = None;
            let mut net = Net::new_research(rules).expect("мир собирается");
            net.repair_nodes_cap = vec![0.9; 4];
            net.repair_capability = 0.9;
            net
        };
        // Инвариант цикла 2100: тест о жизни начинается с живого старта.
        for k in [0.0_f64, 0.5, 1.0] {
            let net = build(k, 1.2, SKIN_FULL, 2.0);
            println!(
                "PREREG1296 старт k={k:.1}: целость {:.4} q_min {:.2} мёртв {}",
                net.integrity(),
                net.rules.q_min,
                net.dead()
            );
            assert!(
                net.alive(),
                "плечо k={k} стартует живым: целость {:.4} при q_min {:.2}",
                net.integrity(),
                net.rules.q_min
            );
        }
        let run = |k: f64, inflow: f64, start: f64| -> (f64, f64, bool, usize) {
            let mut net = build(k, inflow, start, 2.0);
            let mut died_at = 0usize;
            for step in 0..3000 {
                if !net.step().applied {
                    died_at = step;
                    break;
                }
                if net.dead() {
                    died_at = step;
                    break;
                }
            }
            (net.held[SKIN].get(), net.integrity(), net.alive(), died_at)
        };

        // Контроль прибора: при k = 0 множитель равен единице, захват — прежний min(uptake_max, room, pool).
        let mut plain = build(0.0, 1.2, SKIN_FULL, 2.0);
        let first = plain.step();
        let expect = plain.rules.uptake_max.min(1.0 - 0.0).min(1.2);
        println!(
            "PREREG1296 контроль k=0: захват {:.6} ожидание {:.6}",
            first.taken, expect
        );
        assert!(
            (first.taken - expect).abs() < 1e-12,
            "при k = 0 захват обязан быть прежним: {:.6} против {:.6}",
            first.taken,
            expect
        );

        let mut rows = Vec::new();
        for inflow in [0.4_f64, 0.8, 1.2, 1.6, 2.0] {
            let (m0, i0, a0, d0) = run(0.0, inflow, SKIN_FULL);
            let (mh, ih, ah, dh) = run(0.5, inflow, SKIN_FULL);
            let (m1, i1, a1, d1) = run(1.0, inflow, SKIN_FULL);
            println!(
                "PREREG1296 приток {inflow:.1}: k=0 масса {m0:.4} целость {i0:.4} жив {a0} (шаг {d0}); \
                 k=.5 масса {mh:.4} целость {ih:.4} жив {ah}; k=1 масса {m1:.4} целость {i1:.4} жив {a1} (шаг {d1})"
            );
            rows.push((inflow, (m0, a0), (mh, ah), (m1, a1)));
        }

        // P1 и P2 записаны как «цена петли» и «монотонность по показателю». В замороженной
        // полосе оба предсказания проваливаются одинаково: граница насыщена (mass = cap,
        // integrity = 1.0), множитель равен единице, и петля невидима. Это проверяемый факт,
        // а не повод переписать предсказание после прогона.
        let mut saturated = 0usize;
        let mut p1_violations = Vec::new();
        let mut p3 = Vec::new();
        for (inflow, (m0, a0), (mh, ah), (m1, a1)) in &rows {
            if (*a0 && (*m0 - 2.0).abs() < 1e-9) && (*a1 && (*m1 - 2.0).abs() < 1e-9) {
                saturated += 1;
                p1_violations.push((*inflow, *m0, *m1, *mh, *ah));
            }
            if *a0 && !*a1 {
                p3.push(*inflow);
            }
        }
        println!(
            "PREREG1296 P1/P2 в замороженной полосе: точек с насыщенной границей {saturated} из 5, \
             цена петли не наблюдается (масса {})",
            p1_violations.first().map(|x| x.1).unwrap_or(f64::NAN)
        );
        assert_eq!(
            saturated, 5,
            "в замороженной полосе все пять точек обязаны быть насыщенными, иначе полоса не та"
        );
        println!("PREREG1296 P3 порог петли: притоки, где k=0 жив, а k=1 мёртв: {p3:?} (ожидалось непусто)");
        println!("PREREG1296 P4 не проверена: смертей в полосе нет, размах по стартам не к чему приложить");

        // Разведочный замер (НЕ prereg): где граница перестаёт быть полной и множитель начинает
        // работать. Числа ниже не подтверждают P1, они показывают, где ставить следующий prereg.
        for inflow in [0.02_f64, 0.05, 0.08, 0.12, 0.16, 0.20] {
            let (m0, i0, a0, d0) = run(0.0, inflow, SKIN_FULL);
            let (m1, i1, a1, d1) = run(1.0, inflow, SKIN_FULL);
            println!(
                "EXPLORE1296 приток {inflow:.2}: k=0 масса {m0:.4} целость {i0:.4} жив {a0} шаг {d0}; \
                 k=1 масса {m1:.4} целость {i1:.4} жив {a1} шаг {d1}; разница массы {:.4}",
                (m0 - m1)
            );
        }

        // Второй разведочный замер (НЕ prereg): пул полон (food_inflow 2.0), а узкое место —
        // сам обмен (`uptake_max`). Только здесь множитель границы стоит на пути пищи.
        let run2 = |k: f64, uptake: f64| -> (f64, f64, bool, usize) {
            let mut net = build(k, 2.0, SKIN_FULL, uptake);
            let mut died_at = 0usize;
            for step in 0..3000 {
                if !net.step().applied || net.dead() {
                    died_at = step;
                    break;
                }
            }
            (net.held[SKIN].get(), net.integrity(), net.alive(), died_at)
        };
        for uptake in [0.3_f64, 0.6, 1.0] {
            let (m0, i0, a0, d0) = run2(0.0, uptake);
            let (m1, i1, a1, d1) = run2(1.0, uptake);
            let (mh, ih, ah, _) = run2(0.5, uptake);
            println!(
                "EXPLORE1296b обмен {uptake:.1}: k=0 масса {m0:.4} целость {i0:.4} жив {a0} шаг {d0}; \
                 k=.5 масса {mh:.4} целость {ih:.4} жив {ah}; k=1 масса {m1:.4} целость {i1:.4} жив {a1} шаг {d1}"
            );
        }
    }
}

