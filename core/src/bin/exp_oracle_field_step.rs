//! `exp_oracle_field_step` — трасса СЦЕНЫ 3: поле и организм ВМЕСТЕ.
//!
//! ## Зачем
//!
//! Сцены 1 и 2 проверяют энергию и поле по отдельности. Здесь они переплетены:
//! сколько организм взял — зависит от того, сколько в клетке, а сколько в
//! клетке — от того, сколько взял и как выросло поле. Порядок
//! (`Life::advance_with`: СНАЧАЛА `regrow_all`, ПОТОМ шаг организма) — место,
//! где ошибка не видна ни в одной из частей.
//!
//! ## Сцена
//!
//! 4 клетки, потолок 5.0, старт 2.0, `regrow 0.3`, `feed = true`,
//! 1 организм на клетке 1, 15 шагов, `AllOrNothing`, урон 0.
//!
//! ## Почему через `trace::record`
//!
//! `Life` не отдаёт организмы наружу (`organisms` — приватное поле). Трасса —
//! официальный канал: она несёт и поле, и образцы (энергия, повреждение),
//! то есть ровно то, что нужно сверить.
//!
//! ## Вывод
//!
//! `<шаг> <energy_hex> <damage_hex> <cell0..3_hex>`

use medium_core::field::Field;
use medium_core::life::{Life, Policy};
use medium_core::memory::Remembering;
use medium_core::organism::{Organism, World};
use medium_core::trace;

const CELLS: usize = 4;
const TOP: f64 = 5.0;
const START: f64 = 2.0;
const REGROW: f64 = 0.3;
const STEPS: usize = 15;
const ORG_CELL: usize = 1;

fn main() {
    let world = World {
        income: 1.5,
        maintenance_cost: 0.2,
        energy_leak: 0.0,
        repair_cost: 0.0,
        damage_rate: 0.0,
        capacity: 10.0,
        read_budget: 0,
        ..Default::default()
    };

    let mut field = match Field::new(CELLS, TOP, REGROW) {
        Some(f) => f,
        None => {
            eprintln!("scene3: Field::new отверг сцену");
            std::process::exit(2);
        }
    };
    for i in 0..CELLS {
        field.take(i, TOP - START);
    }

    let org = match Organism::new(1.0, 0.0) {
        Some(o) => o,
        None => {
            eprintln!("scene3: Organism::new отверг организм");
            std::process::exit(2);
        }
    };
    let rem = match Remembering::new(org, ORG_CELL, START, 0.0, 0) {
        Some(r) => r,
        None => {
            eprintln!("scene3: Remembering::new отверг");
            std::process::exit(2);
        }
    };

    let mut life = match Life::new(world, field, vec![rem], Policy::Stay, 42, 0) {
        Some(l) => l,
        None => {
            eprintln!("scene3: Life::new отверг сцену");
            std::process::exit(2);
        }
    };

    // every = 1: кадр на каждый шаг, иначе переплетение не видно.
    let tr = trace::record(&mut life, STEPS, 1);

    println!("# scene3 cells={CELLS} top={TOP} start={START} regrow={REGROW} steps={STEPS}");
    for (k, f) in tr.frames.iter().enumerate() {
        let cells: Vec<String> = f.field.iter().map(|v| format!("{:016x}", v.to_bits())).collect();
        // Первый образец — наш единственный организм.
        let (e, d) = match f.samples.first() {
            Some(s) => (s.energy, s.damage),
            None => (0.0, 0.0),
        };
        println!("{} {:016x} {:016x} {}",
            k + 1, e.to_bits(), d.to_bits(), cells.join(" "));
    }
}
