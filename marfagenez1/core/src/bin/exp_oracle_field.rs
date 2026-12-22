//! `exp_oracle_field` — печатает трассу СЦЕНЫ 2 (поле) для независимого оракула.
//!
//! ## Зачем
//!
//! `checks/oracle_field_regrow.py` сверяет поле с АНАЛИТИКОЙ, но аналитика даёт
//! приближение, а не биты: `c + (top-c)*r` и `top + (c-top)*(1-r)` равны
//! математически и различаются в float. Эталон битов — только вторая
//! РЕАЛИЗАЦИЯ того же порядка операций.
//!
//! ## Сцена
//!
//! `Field::new(6, 5.0, 0.3)` — 6 клеток, потолок 5.0, рост 0.3. Затем поле
//! расходуется (`take`), чтобы клетки оказались НИЖЕ потолка: иначе
//! `regrow_all` стоит на месте и сцена вырождена. 12 шагов регенерации.
//!
//! ## Вывод
//!
//! `<шаг> <биты клетки 0> ... <биты клетки 5>` в hex.

use medium_core::field::Field;

const CELLS: usize = 6;
const TOP: f64 = 5.0;
const REGROW: f64 = 0.3;
const TAKE: f64 = 3.0;
const STEPS: usize = 12;

fn main() {
    let mut field = match Field::new(CELLS, TOP, REGROW) {
        Some(f) => f,
        None => {
            eprintln!("scene2: Field::new отверг сцену — контракт сломан");
            std::process::exit(2);
        }
    };

    // Опустошить каждую клетку на TAKE, чтобы регенерация была видимой.
    for i in 0..CELLS {
        field.take(i, TAKE);
    }

    println!("# scene2 cells={CELLS} top={TOP} regrow={REGROW} take={TAKE} steps={STEPS}");
    for step in 1..=STEPS {
        field.regrow_all();
        let bits: Vec<String> = (0..CELLS)
            .map(|i| format!("{:016x}", field.level(i).to_bits()))
            .collect();
        println!("{} {}", step, bits.join(" "));
    }
}
