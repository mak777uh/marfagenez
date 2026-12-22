//! Пилот аудита `CICADA-TRANSFER` (направление 4 «самовосстановление способности восстанавливать»)
//! и одновременно протокол `plant-and-recover` (направление 1: прибор обязан доказать, что видит
//! собственную гипотезу).
//!
//! Вопрос пилота: **может ли система восстановить собственные условия восстановления?** В сети 1349 это
//! проверяется прямо: `p_R` производит основу починки `R` и требует работающих `T` и `K`; `T` и `K`
//! производят друг друга. Значит «способность чинить» — не скаляр, а две части, и вопрос становится
//! измеримым: какие повреждения машинерии система восстанавливает сама, а какие нет.
//!
//! Плечи:
//! * P1 `single_part_recovery` — повреждение одной части на глубинах {0, 0.2, 0.4, 0.6, 0.8} от
//!   равновесия: восстанавливается ли и за сколько шагов (глубина → время);
//! * P2 `downstream_recovery` — повреждение `R` (починка), при живых `T` и `K`: восстанавливается;
//! * P3 `core_collapse_is_absorbing` — совместное повреждение `T` **и** `K` ниже порога `θ`: не
//!   восстанавливается ни на одной глубине, то есть бассейн притяжения — дополнение к поглощающему
//!   множеству `{cᶠ_T < θ ∧ cᶠ_K < θ}`;
//! * P4 `plant_and_recover` — прибор обязан **увидеть** внедрённое повреждение и увидеть восстановление:
//!   внедряем известное повреждение, проверяем, что `cᶠ` его показывает, а sham-повреждение (запись того
//!   же значения) не показывает ничего;
//! * P5 `external_help_is_not_repair` — внешняя подача основы возвращает работу, но не восстанавливает
//!   способность: после снятия подачи мир снова гаснет.
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{Env, Rationing, World, C_K, C_R, C_T, FOOD, MOL_A, MOL_BD};

const THETA: f64 = 0.5;
const DELTA: f64 = 0.10;
const CAP: f64 = 4.0;
const EQ: f64 = 2.0; // равновесная основа при этих параметрах (измерена в цикле 1349)
const VMAX: f64 = 0.40;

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

fn net() -> Net {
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
    let mut w = World::new(net(), env);
    w.cm = [EQ; 5];
    w.x[MOL_A] = 2.0;
    w.x[MOL_BD] = 1.0;
    for j in 0..5 {
        w.cap[j] = CAP;
    }
    w
}

/// Сколько шагов до возврата живости после повреждения на шаге `at`; `None` — не вернулось.
fn recovery_time(mut w: World, at: usize, damage: impl Fn(&mut World), horizon: usize) -> Option<usize> {
    for _ in 0..at {
        w.step();
    }
    damage(&mut w);
    for step in at + 1..=horizon {
        if w.step() {
            return Some(step - at);
        }
    }
    None
}

/// Жив ли мир в конце горизонта после повреждения на шаге `at`.
fn survives(mut w: World, at: usize, damage: impl Fn(&mut World), horizon: usize) -> bool {
    for _ in 0..at {
        w.step();
    }
    damage(&mut w);
    for _ in at + 1..=horizon {
        w.step();
    }
    w.alive_now()
}

#[test]
fn single_part_recovery() {
    println!("P1 повреждение одной части (основа {:.2}, порог {}):", EQ, THETA);
    let mut times = Vec::new();
    for depth in [0.0, 0.2, 0.4, 0.6, 0.8] {
        let level = EQ * (1.0 - depth);
        let t = recovery_time(world(), 100, |w| w.cm[C_T] = level, 600);
        println!("  глубина {:.1}: cm_T = {:.3} → возврат {:?} шагов", depth, level, t);
        assert!(t.is_some(), "одна часть обязана восстанавливаться сама: глубина {:.1}", depth);
        times.push(t.unwrap());
    }
    // Восстановление обязано быть монотонным по глубине: глубже повреждение — дольше возврат.
    let mono = times.windows(2).all(|p| p[0] <= p[1] + 2);
    println!("  времена возврата {:?}, монотонность (допуск 2 шага): {}", times, mono);
    assert!(mono, "время возврата не монотонно по глубине: {:?}", times);
}

#[test]
fn downstream_recovery() {
    // R — основа починки; её производитель p_R требует T и K, а они живы.
    for depth in [0.0, 0.4, 0.8] {
        let level = EQ * (1.0 - depth);
        let t = recovery_time(world(), 100, |w| w.cm[C_R] = level, 600);
        println!("P2 глубина {:.1}: cm_R = {:.3} → возврат {:?} шагов", depth, level, t);
        assert!(t.is_some(), "починка обязана восстанавливаться при живых T и K: {:.1}", depth);
    }
}

#[test]
fn core_collapse_is_absorbing() {
    println!("P3 совместное повреждение ядра T и K:");
    let mut fatal = 0;
    let mut recovered = 0;
    for level in [0.0, 0.1, 0.2, 0.3, 0.4] {
        let ok = survives(world(), 100, |w| {
            w.cm[C_T] = level;
            w.cm[C_K] = level;
        }, 600);
        println!("  cm_T = cm_K = {:.2} (cᶠ = 0 ниже порога) → жив в конце: {}", level, ok);
        assert!(!ok, "ядро ниже порога обязано быть поглощающим: уровень {:.2}", level);
        fatal += 1;
    }
    for level in [1.0, 1.2, 1.6] {
        let ok = survives(world(), 100, |w| {
            w.cm[C_T] = level;
            w.cm[C_K] = level;
        }, 600);
        println!("  cm_T = cm_K = {:.2} (cᶠ > 0) → жив в конце: {}", level, ok);
        assert!(ok, "выше порога ядро обязано восстанавливаться: уровень {:.2}", level);
        recovered += 1;
    }
    println!("  итог: поглощающих уровней {}, восстанавливающихся {}", fatal, recovered);
}

#[test]
fn plant_and_recover() {
    // Протокол Cicada: прибор обязан доказать, что видит собственную гипотезу.
    let mut w = world();
    for _ in 0..100 {
        w.step();
    }
    let before = w.cf();
    println!("P4 до повреждения: cᶠ = {:?}", before);
    assert!(before.iter().all(|c| *c >= THETA), "мир обязан быть живым до повреждения: {:?}", before);

    // внедрённое повреждение известной глубины
    w.cm[C_T] = EQ * 0.2;
    let planted = w.cf();
    println!("P4 внедрено cm_T = {:.2}: cᶠ = {:?}", EQ * 0.2, planted);
    assert!(planted[C_T] < THETA, "прибор обязан увидеть внедрённое повреждение: {:?}", planted);

    // sham: запись того же значения не меняет ничего
    let mut s = world();
    for _ in 0..100 {
        s.step();
    }
    let cf_sham_before = s.cf();
    s.cm[C_T] = s.cm[C_T];
    let cf_sham_after = s.cf();
    println!("P4 sham (запись того же значения): cᶠ до {:?} после {:?}", cf_sham_before, cf_sham_after);
    assert_eq!(cf_sham_before, cf_sham_after, "sham-повреждение не имеет права менять наблюдение");

    // восстановление обязано быть видимым: cᶠ возвращается выше порога
    let mut r = world();
    for _ in 0..100 {
        r.step();
    }
    r.cm[C_T] = EQ * 0.2;
    let mut back = None;
    for step in 1..=600 {
        if r.step() && back.is_none() {
            back = Some(step);
        }
    }
    println!("P4 восстановление видно прибором на шаге {:?}: cᶠ = {:?}", back, r.cf());
    assert!(back.is_some(), "прибор обязан увидеть восстановление, а не только повреждение");
}

#[test]
fn help_repairs_damaged_state_but_not_a_missing_part() {
    // Два разных повреждения, одно и то же внешнее вмешательство. Различение измеряется.
    //
    // A. Повреждено ТЕЛО: основы T и K обнулены, но процессы целы. Внешняя подача T на 1..200
    //    должна завести цикл, после чего организация обязана восстановиться сама (способность есть).
    let mut a = world();
    for _ in 0..100 {
        a.step();
    }
    a.cm[C_T] = 0.0;
    a.cm[C_K] = 0.0;
    let mut rev_a = None;
    let mut alive_after_a = 0usize;
    for step in 1..=600 {
        a.external_base[C_T] = if step <= 200 { 0.20 } else { 0.0 };
        let alive = a.step();
        if alive && rev_a.is_none() {
            rev_a = Some(step);
        }
        if alive && step > 200 {
            alive_after_a += 1;
        }
    }
    println!(
        "P5A повреждено тело (процессы целы): работа вернулась на {:?}, после снятия подачи живых {}/400, cm = {:?}",
        rev_a, alive_after_a, a.cm
    );

    // B. Повреждена ЧАСТЬ: процесс p_T снят совсем. Подача основы T извне держит работу,
    //    но способности не возвращает: снимаем подачу — мир гаснет.
    let mut b = world();
    for _ in 0..100 {
        b.step();
    }
    b.on[1] = false; // p_T
    let mut rev_b = None;
    let mut alive_after_b = 0usize;
    let mut alive_help_b = 0usize;
    for step in 1..=600 {
        b.external_base[C_T] = if step <= 200 { 0.20 } else { 0.0 };
        let alive = b.step();
        if alive && step <= 200 {
            alive_help_b += 1;
            if rev_b.is_none() {
                rev_b = Some(step);
            }
        }
        if alive && step > 200 {
            alive_after_b += 1;
        }
    }
    println!(
        "P5B снята часть (p_T выключен): работа вернулась на {:?}, живых в окне подачи {}/200, после снятия {}/400, cf = {:?}",
        rev_b, alive_help_b, alive_after_b, b.cf()
    );

    assert!(rev_a.is_some(), "подача обязана заводить цикл при повреждённом теле");
    assert!(
        alive_after_a > 350,
        "повреждённое тело обязано восстанавливаться само: живых после снятия {}/400",
        alive_after_a
    );
    assert!(rev_b.is_some(), "подача обязана удерживать работу при снятой части");
    assert!(
        alive_after_b < 100,
        "снятая часть внешней подачей не восстанавливается: живых после снятия {}/400",
        alive_after_b
    );
}
