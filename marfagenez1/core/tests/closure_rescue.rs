//! Шаг B аудита владельца: **причинное замыкание через абляцию и спасение (rescue)**.
//!
//! Аудит 17.12 (шаг B) сказал точнее, чем прежние плечи: мало показать, что снятие ребра ломает мир.
//! Надо показать обратное движение — что возвращение ребра возвращает работу, — и различить,
//! какие части организации **спасаемы извне**, а какие образуют ядро, которое извне не собирается.
//!
//! Плечи (сеть с нулевым дефектом книги, `Q-62`):
//! * P1 `baseline_alive` — без абляции жив весь горизонт;
//! * P2 `ablation_without_rescue_dies` — снят `p_R` на 100-м шаге, спасения нет: мир не живой в конце;
//! * P3 `process_rescue_restores` — снят `p_R`, на 200-м возвращён: работа возвращается, назван шаг;
//! * P4 `cycle_rescue_fails` — снят `p_T`, на 200-м возвращён: работа **не** возвращается, и это
//!   названо: цикл `T ↔ K` нельзя завести с одной стороны, потому что `p_T` требует работающего `K`,
//!   а `K` к этому времени погас. Это и есть различение «часть ядра» против «часть, производимая миром»;
//! * P5 `external_base_is_a_crutch` — вместо возврата процесса подаём основу извне: работа
//!   возвращается, пока идёт подача, и снова гаснет, когда подача снята. Спасение без восстановления
//!   производящего ребра — костыль, а не ремонт; это измерено, а не заявлено.
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{Env, Rationing, World, C_K, C_R, C_T, FOOD, MOL_A, MOL_BD};

const THETA: f64 = 0.5;
const DELTA: f64 = 0.10;
const CAP: f64 = 4.0;
const VMAX: f64 = 0.40;
const P_T: usize = 1;
const P_R: usize = 3;

fn con(producers: &[(usize, i64)]) -> Constraint {
    Constraint {
        id: "c",
        kind: "KIND",
        producers: producers.to_vec(),
        degrade: DELTA,
        maint: 0.0,
        requires: Vec::new(),
        theta: THETA,
    }
}

fn closed_net() -> Net {
    Net {
        mols: 6,
        processes: vec![
            Process { id: "p_food".to_string(), inputs: vec![(FOOD, 1)], outputs: vec![(MOL_A, 1)],
                      needs: Vec::new(), loss: 0, vmax: 1.0, enabled: true },
            Process { id: "p_T".to_string(), inputs: vec![(MOL_A, 1)], outputs: Vec::new(),
                      needs: vec![C_K], loss: 0, vmax: VMAX, enabled: true },
            Process { id: "p_K".to_string(), inputs: vec![(MOL_A, 1)], outputs: Vec::new(),
                      needs: vec![C_T], loss: 0, vmax: VMAX, enabled: true },
            Process { id: "p_R".to_string(), inputs: vec![(MOL_A, 1), (MOL_BD, 1)], outputs: Vec::new(),
                      needs: vec![C_T, C_K], loss: 1, vmax: VMAX, enabled: true },
            Process { id: "p_BD".to_string(), inputs: vec![(MOL_A, 2)], outputs: vec![(MOL_BD, 1)],
                      needs: vec![C_R], loss: 0, vmax: VMAX, enabled: true },
        ],
        constraints: vec![
            con(&[(1, 1)]),
            con(&[(2, 1)]),
            con(&[(3, 1)]),
            con(&[(4, 1)]),
            con(&[]),
        ],
    }
}

fn world() -> World {
    let mut env = Env::default();
    env.food_in = 2.0;
    env.energy_in = 0.15;
    env.theta = THETA;
    env.pay_base_from_food = false;
    env.rationing = Rationing::Shared;
    for c in env.cost.iter_mut() {
        *c = 0.05;
    }
    let mut w = World::new(closed_net(), env);
    w.cm = [2.0; 5];
    w.x[MOL_A] = 2.0;
    w.x[MOL_BD] = 1.0;
    for j in 0..5 {
        w.cap[j] = CAP;
    }
    w
}

/// Возвращает (живых шагов всего, первый шаг после спасения, на котором мир снова жив).
fn run_with_rescue(mut w: World, off: usize, on_at: usize, horizon: usize) -> (usize, Option<usize>) {
    let mut alive = 0usize;
    let mut recovered_at = None;
    for step in 1..=horizon {
        if step == 100 {
            w.on[off] = false;
        }
        if step == on_at {
            w.on[off] = true;
        }
        let a = w.step();
        if a {
            alive += 1;
            if step >= on_at && recovered_at.is_none() {
                recovered_at = Some(step);
            }
        }
    }
    (alive, recovered_at)
}

#[test]
fn baseline_alive() {
    let mut w = world();
    let alive = (0..600).filter(|_| w.step()).count();
    println!("P1 базовая линия: жил {}/600, cf = {:?}", alive, w.cf());
    assert!(alive == 600, "базовая линия обязана жить весь горизонт: {}/600", alive);
}

#[test]
fn ablation_without_rescue_dies() {
    let mut w = world();
    let alive = (0..600)
        .filter(|s| {
            if *s == 100 {
                w.on[P_R] = false;
            }
            w.step()
        })
        .count();
    println!(
        "P2 снят p_R без спасения: жил {}/600, cf = {:?}, cm = {:?}",
        alive, w.cf(), w.cm
    );
    assert!(alive >= 100, "до абляции мир обязан быть живым: {}/600", alive);
    assert!(alive < 600, "снятие производителя R обязано ломать жизнь, а жил {}/600", alive);
    assert!(!w.alive_now(), "в конце горизонта мир не должен быть живым");
}

#[test]
fn process_rescue_restores() {
    let (alive, recovered) = run_with_rescue(world(), P_R, 200, 600);
    println!(
        "P3 снят p_R, на 200-м возвращён: жил {}/600, работа вернулась на шаге {:?}",
        alive, recovered
    );
    let mut w = world();
    for step in 1..=600 {
        if step == 100 {
            w.on[P_R] = false;
        }
        if step == 200 {
            w.on[P_R] = true;
        }
        w.step();
    }
    println!("P3 конец горизонта: cf = {:?}, cm = {:?}, E = {:.6}", w.cf(), w.cm, w.energy);
    assert!(recovered.is_some(), "возвращение p_R обязано возвращать работу: {:?}", recovered);
}

#[test]
fn cycle_rescue_fails() {
    let (alive, recovered) = run_with_rescue(world(), P_T, 200, 600);
    println!(
        "P4 снят p_T, на 200-м возвращён: жил {}/600, работа вернулась на шаге {:?}",
        alive, recovered
    );
    let mut w = world();
    for step in 1..=600 {
        if step == 100 {
            w.on[P_T] = false;
        }
        if step == 200 {
            w.on[P_T] = true;
        }
        w.step();
    }
    println!("P4 конец горизонта: cf = {:?}, cm = {:?}", w.cf(), w.cm);
    assert!(
        recovered.is_none(),
        "ядро T ↔ K не собирается с одной стороны; спасение сработало на шаге {:?}, а не должно",
        recovered
    );
    let _ = alive;
}

#[test]
fn external_base_is_a_crutch() {
    // Снят p_T на 100-м; вместо возврата подаём основу T извне (0.20 за шаг) с 200-го по 400-й.
    let mut w = world();
    let mut alive_during = 0usize;
    let mut alive_after = 0usize;
    let mut recovered_at = None;
    for step in 1..=600 {
        if step == 100 {
            w.on[P_T] = false;
        }
        if step == 200 {
            w.external_base[C_T] = 0.20;
        }
        if step == 401 {
            w.external_base[C_T] = 0.0;
        }
        let a = w.step();
        if a && (200..=400).contains(&step) {
            alive_during += 1;
            if recovered_at.is_none() {
                recovered_at = Some(step);
            }
        }
        if a && step > 400 {
            alive_after += 1;
        }
    }
    println!(
        "P5 основа извне 200..400: работа вернулась на шаге {:?}, живых в окне подачи {}/201, после снятия подачи {}/199",
        recovered_at, alive_during, alive_after
    );
    println!("P5 конец горизонта: cf = {:?}, cm = {:?}", w.cf(), w.cm);
    assert!(recovered_at.is_some(), "подача основы извне обязана возвращать работу");
    assert!(alive_after < 50, "после снятия подачи мир обязан снова погаснуть, а жил {}/199", alive_after);
}

#[test]
fn sham_rescue_changes_nothing() {
    // Sham: снимаем p_R и «спасаем» процесс, который в этой сети не участвует (`p_food` уже включён,
    // поэтому тождественное спасение = переключение того же флага). Мир обязан остаться мёртвым:
    // иначе наше спасение работает не потому, что ребро возвращено, а потому, что прошло время.
    let mut w = world();
    let mut alive = 0usize;
    let mut revived = false;
    for step in 1..=600 {
        if step == 100 {
            w.on[P_R] = false;
        }
        if step == 200 {
            // sham: флаг выставляется тому же выключенному процессу ещё раз — состояние не меняется
            w.on[P_R] = w.on[P_R];
        }
        if w.step() {
            alive += 1;
            if step >= 200 {
                revived = true;
            }
        }
    }
    println!("Sham: жил {}/600, ожил после «спасения» = {}", alive, revived);
    assert!(!revived, "тождественное спасение не имеет права оживлять мир");
    let _ = C_K;
    let _ = C_R;
    let _ = CAP;
}
