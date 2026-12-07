//! AUD-T8 (PLAN-MASTER §3): projection-runner — life golden-hash как
//! параметрический срез closure-world.
//!
//! Closure-world сейчас считается Python-чекерами (checks/cw2/cw3/cw4), а
//! жизнь — здесь, в Rust. Побитовость гарантирована только при одном
//! исполняемом ядре, поэтому срез живёт ЗДЕСЬ: тот же `World`, то же
//! `Field::alternating`, тот же `Trace::compute_hash`, что и в
//! `core/tests/hash_golden.rs` — единственный источник эталона теперь этот
//! модуль, тест его импортирует.
//!
//! Честный исход по шести исходам (пять из AGENTS.md §4 плюс `inconclusive`,
//! как в O4 предсказаний CWCUT): расхождение с эталоном НЕ подгоняется —
//! называется `failed` с параметрами среза.

use crate::field::Field;
use crate::life::{Life, Policy};
use crate::organism::{LookOrder, ShareProtocol, TieBreak, World};
use crate::trace::{record, Trace};

/// Шесть исходов: пять из AGENTS.md §4 + `inconclusive` (O4 CWCUT).
pub const SIX_OUTCOMES: [&str; 6] = [
    "passed",
    "failed",
    "void",
    "insensitive by construction",
    "not applicable",
    "inconclusive",
];

/// Эталон life: хэш золотого сценария (единственный источник; ранее
/// дублировался константой в core/tests/hash_golden.rs).
pub const GOLDEN_HASH: u64 = 0xdd4794034c2148e2;

/// Параметрический срез: то, чем сценарий варьируется. Константы мира
/// (income, maintenance, стены политики и т.д.) — не срез, они фиксированы.
#[derive(Clone, Debug, PartialEq)]
pub struct Slice {
    pub steps: usize,
    pub cells: usize,
    pub rich: f64,
    pub poor: f64,
    pub regrow: f64,
    pub pop: usize,
    pub energy: f64,
    pub move_cost: f64,
    pub seed: u64,
    pub memory_life: usize,
}

impl Slice {
    /// Золотой срез — побитово те же параметры, что в `hash_golden.rs`.
    pub fn golden() -> Self {
        Slice {
            steps: 120,
            cells: 12,
            rich: 2.4,
            poor: 1.6,
            regrow: 0.8,
            pop: 24,
            energy: 5.0,
            move_cost: 0.1,
            seed: 7,
            memory_life: 300,
        }
    }

    fn is_golden(&self) -> bool {
        *self == Slice::golden()
    }

    /// Имена параметров, которыми срез отличается от золотого (для RED-отчёта).
    pub fn diff_from_golden(&self) -> Vec<&'static str> {
        let g = Slice::golden();
        let mut out = Vec::new();
        if self.steps != g.steps {
            out.push("steps");
        }
        if self.cells != g.cells {
            out.push("cells");
        }
        if self.rich != g.rich {
            out.push("rich");
        }
        if self.poor != g.poor {
            out.push("poor");
        }
        if self.regrow != g.regrow {
            out.push("regrow");
        }
        if self.pop != g.pop {
            out.push("pop");
        }
        if self.energy != g.energy {
            out.push("energy");
        }
        if self.move_cost != g.move_cost {
            out.push("move_cost");
        }
        if self.seed != g.seed {
            out.push("seed");
        }
        if self.memory_life != g.memory_life {
            out.push("memory_life");
        }
        out
    }
}

/// Мир золотого сценария — константы, НЕ входящие в срез.
fn golden_world() -> World {
    World {
        income: 1.0,
        maintenance_cost: 0.6,
        energy_leak: 0.0,
        repair_cost: 1.5,
        damage_rate: 0.02,
        capacity: 10.0,
        read_budget: 1,
        share: ShareProtocol::Sequential,
        tiebreak: TieBreak::Left,
        look_order: LookOrder::LookThenEat,
        birth_threshold: 4.0,
        birth_cost: 2.0,
        max_population: 60,
        read_cost: 0.0,
        read_period: 1,
        look_on_shortfall: false,
    }
}

/// Прогон среза в единственном ядре (Rust): тот же путь, что у golden-теста.
pub fn run_slice(slice: &Slice) -> Option<Trace> {
    let field = Field::alternating(slice.cells, slice.rich, slice.poor, slice.regrow)?;
    let mut life = Life::spawn_even(
        golden_world(),
        field,
        slice.pop,
        slice.energy,
        slice.move_cost,
        Policy::Memory,
        slice.seed,
        slice.memory_life,
    )?;
    Some(record(&mut life, slice.steps, 1))
}

/// Вердикт среза по шести исходам. Никакой подгонки: расхождение — `failed`
/// с именами изменившихся параметров; совпадение — `passed`; сравнение не
/// запрошено — `not applicable`; изменившийся срез с НЕизменившимся хэшем —
/// `insensitive by construction` (параметр не входит в хэш); срез не
/// построился — `inconclusive`; пустой экспорт — `void`.
pub fn verdict(slice: &Slice, expect: Option<u64>) -> (&'static str, u64, String) {
    let trace = match run_slice(slice) {
        Some(t) => t,
        None => {
            return (
                "inconclusive",
                0,
                "срез не построился (Field/Life отвергли параметры)".to_string(),
            )
        }
    };
    if trace.frames.is_empty() {
        return ("void", trace.hash, "экспорт пуст: ни одного кадра".to_string());
    }
    if let Some(g) = expect {
        if g == trace.hash {
            return ("passed", trace.hash, "побитовое совпадение с ожиданием".to_string());
        }
        let diff = slice.diff_from_golden().join(",");
        return (
            "failed",
            trace.hash,
            format!(
                "хэш не сошёлся побитово: ожидалось 0x{g:016x}, получено 0x{:016x}; отклонения среза от золотого: {diff}",
                trace.hash
            ),
        );
    }
    if slice.is_golden() {
        return (
            "not applicable",
            trace.hash,
            "сравнение не запрошено (--expect не задан)".to_string(),
        );
    }
    if trace.hash == GOLDEN_HASH {
        return (
            "insensitive by construction",
            trace.hash,
            format!(
                "изменённые параметры ({}) не входят в хэш: хэш совпал с эталоном",
                slice.diff_from_golden().join(",")
            ),
        );
    }
    (
        "not applicable",
        trace.hash,
        "сравнение не запрошено (--expect не задан)".to_string(),
    )
}
