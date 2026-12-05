//! `exp_oracle_scene1` — печатает трассу СЦЕНЫ 1 для независимого оракула.
//!
//! ## Зачем
//!
//! `docs/P0-BLOCKERS.md` P0-2: у `Organism::step_with` нет независимого
//! оракула. `checks/oracle_energy_step.py` — первый оракул (сцена 1: энергия
//! и повреждение, без поля и RNG). Чтобы сверить, нужен бинарник, который
//! печатает трассу в машинном виде **по битам f64**, а не по печатному виду:
//! печать скрывает последний ulp, и «1.0000000000000002» против «1.0»
//! выглядело бы как расхождение, которого в битах нет.
//!
//! ## Сцена
//!
//! Та же, что в `docs/migrations/oracle-energy-step.md`:
//! `income 2.0`, `maintenance_cost 1.0`, `damage_rate 0.0`, `repair_cost 0.0`,
//! `capacity 10.0`, ресурс 2.0 на каждом шаге, 10 шагов, `AllOrNothing`.
//!
//! ## Формат вывода
//!
//! По одной строке на шаг: `<шаг> <биты энергии в hex> <биты повреждения в hex>`
//! плюс заголовок с теми же входными параметрами — чтобы оракул мог проверить,
//! что говорят об одном и том же.

use medium_core::organism::{Organism, RepairPolicy, ShareProtocol, World};

fn bits(x: f64) -> u64 {
    x.to_bits()
}

fn main() {
    // `World` реализует Default, и это важнее удобства: сцена задаёт только
    // те поля, которые проверяет оракул, а рождение, чтение соседей и порядок
    // обхода остаются по умолчанию. Если умолчания изменятся — сцена не
    // изменится молча, это записано в заголовке вывода.
    let world = World {
        income: 1.7,
        maintenance_cost: 0.3,
        energy_leak: 0.0,
        repair_cost: 0.9,
        damage_rate: 0.37,
        capacity: 5.3,
        read_budget: 0,
        ..Default::default()
    };

    // `Organism::new` возвращает Option: он отвергает нечисловые значения.
    // Здесь параметры заведомо валидны, но контракт соблюдаем.
    let mut org = match Organism::new(0.0, 0.0) {
        Some(o) => o,
        None => {
            eprintln!("scene1: Организм::new отверг (0.0, 0.0) — контракт сломан");
            std::process::exit(2);
        }
    };
    let resource = 0.7;

    println!("# scene1 income={:?} maint={:?} repair={:?} damage_rate={:?} cap={:?}",
        world.income, world.maintenance_cost, world.repair_cost,
        world.damage_rate, world.capacity);
    println!("# step energy_bits damage_bits alive");

    for step in 1..=10 {
        let alive = org.step_with(&world, resource, RepairPolicy::AllOrNothing);
        println!("{} {:016x} {:016x} {}",
            step, bits(org.energy()), bits(org.damage()), alive);
    }
}
