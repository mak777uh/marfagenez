//! `AUDIT-ORG-EVO` §3.2 / `T1`: общий пул — субстрат, энергия и ёмкость основы делятся между
//! процессами **в одном шаге**.
//!
//! Аудит назвал дефект по коду: «все скорости сначала рассчитываются по одному и тому же исходному
//! состоянию, затем реакции исполняются последовательно; каждый может получить доступ ко всему
//! исходному запасу» (`docs/AUDIT-ORG-EVO.md` §3.2). Здесь дефект **измерен**, причина уточнена
//! (порядок ни при чём — причина в снимке скоростей и срезе `max(0)`), и закрыт режимом
//! `Rationing::Shared` в `core/src/constraint_dynamics.rs`.
//!
//! Что мерится:
//! * P1 `greedy_competition_creates_matter` — прежний режим: два процесса просят больше, чем есть
//!   в пуле, оба получают полный оборот, и в мире появляется вещество, за которое никто не платил;
//! * P2 `shared_pool_closes_the_books` — книги сходятся: прирост массы за шаг равен притоку;
//! * P3 `order_is_not_the_cause` — перестановка процессов местами не меняет исхода **ни в одном**
//!   режиме: механизм дефекта назван аудитом неверно, и это тоже результат;
//! * P4 `shared_pool_pays_energy_by_the_same_rule` — энергия не уходит в минус, недоплата считается;
//! * P5 `closure_world_under_shared_pool` — первое скрещение T0 × T1: живой мир замыкания из цикла
//!   1346 прогнан под честными книгами, и дыра его книги названа поимённо (`p_R`).
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{
    Env, Rationing, World, C_K, C_R, C_T, FOOD, MOL_A, MOL_B, MOL_BD,
};

fn dummy_constraints() -> Vec<Constraint> {
    (0..5)
        .map(|_| Constraint {
            id: "c",
            kind: "KIND",
            producers: Vec::new(),
            degrade: 0.0,
            maint: 0.0,
            requires: Vec::new(),
            theta: 0.5,
        })
        .collect()
}

fn proc(id: &str, inp: Vec<(usize, i64)>, out: Vec<(usize, i64)>, vmax: f64) -> Process {
    Process {
        id: id.to_string(),
        inputs: inp,
        outputs: out,
        needs: Vec::new(),
        loss: 0,
        vmax,
        enabled: true,
    }
}

/// Два процесса, оба пьют из одного вещества `FOOD`: вместе просят три единицы за оборот.
fn competition_net(reversed: bool) -> Net {
    let mut processes = vec![
        proc("p_A", vec![(FOOD, 1)], vec![(MOL_A, 1)], 1.0),
        proc("p_B", vec![(FOOD, 2)], vec![(MOL_B, 2)], 1.0),
    ];
    if reversed {
        processes.reverse();
    }
    Net { mols: 6, processes, constraints: dummy_constraints() }
}

/// Мир без цены и без износа: чистая проверка дележа пула.
fn plain_world(net: Net, rationing: Rationing, food_in: f64) -> World {
    let mut env = Env::default();
    env.food_in = food_in;
    env.energy_in = 0.0;
    env.theta = 0.5;
    env.pay_base_from_food = false;
    env.rationing = rationing;
    for c in env.cost.iter_mut() {
        *c = 0.0;
    }
    let mut w = World::new(net, env);
    // энергия заведомо не ограничивает (ene = clamp(E/10) = 1): проверяется дележ вещества
    w.energy = 100.0;
    w
}

fn run_steps(w: &mut World, n: usize) -> Vec<f64> {
    let mut deltas = Vec::new();
    for _ in 0..n {
        let before = w.total_mass();
        w.step();
        deltas.push(w.total_mass() - before);
    }
    deltas
}

#[test]
fn greedy_competition_creates_matter() {
    // Приток одна единица за шаг, а спрос — три. Прежний режим считает скорости по снимку,
    // поэтому оба процесса получают полный оборот, а недостача срезается нулём.
    let mut w = plain_world(competition_net(false), Rationing::Greedy, 1.0);
    let deltas = run_steps(&mut w, 20);
    let total_in = 20.0;
    let sum: f64 = deltas.iter().sum::<f64>();
    let made = sum - total_in;
    println!(
        "Greedy: прирост массы за 20 шагов = {:.6}, приток = {:.6}, лишнее = {:.6}",
        sum, total_in, made
    );
    println!(
        "Greedy: масса мира = {:.6}, x[A] = {:.6}, x[B] = {:.6}",
        w.total_mass(), w.x[MOL_A], w.x[MOL_B]
    );
    assert!(
        made > 15.0,
        "прежний режим обязан терять счёт при конкуренции: лишняя масса {:.6}",
        made
    );
}

#[test]
fn shared_pool_closes_the_books() {
    let mut w = plain_world(competition_net(false), Rationing::Shared, 1.0);
    let deltas = run_steps(&mut w, 200);
    let total_in = 200.0;
    let sum: f64 = deltas.iter().sum::<f64>();
    let made = sum - total_in;
    println!(
        "Shared: прирост массы за 200 шагов = {:.12}, приток = {:.12}, расхождение = {:.3e}",
        sum, total_in, made
    );
    println!(
        "Shared: x[A] = {:.6}, x[B] = {:.6}, x[FOOD] = {:.6}",
        w.x[MOL_A], w.x[MOL_B], w.x[FOOD]
    );
    assert!(made.abs() < 1e-9, "книги при дележе пула обязаны сходиться: {:.3e}", made);
    for d in deltas.iter() {
        assert!((*d - 1.0).abs() < 1e-12, "прирост за шаг {:.12} ≠ приток 1.0", d);
    }
    // оба процесса работают, и ни один не съел больше своей доли спроса
    assert!(w.x[MOL_A] > 1.0, "процессы обязаны работать, а не стоять: x[A] = {:.6}", w.x[MOL_A]);
    assert!(w.x[MOL_B] > 2.0, "процессы обязаны работать, а не стоять: x[B] = {:.6}", w.x[MOL_B]);
    // дележ пропорционален спросу: B просил вдвое — получил вдвое (или упёрся в пул целиком)
    // доля спроса, а не сырое отношение: стартовый запас 0.5 на вещество прибавляется к обоим
    let ratio = (w.x[MOL_B] - 0.5) / (w.x[MOL_A] - 0.5);
    println!("Shared: отношение приростов B/A = {:.9} (спрос 2:1, пул 1 на шаг)", ratio);
    assert!((ratio - 2.0).abs() < 1e-9, "дележ не пропорционален спросу: {:.9}", ratio);
}

#[test]
fn order_is_not_the_cause() {
    // Аудит назвал механизмом дефекта порядок процессов. Здесь это проверяется и опровергается:
    // срез `max(0.0)` идемпотентен, поэтому перестановка не меняет ни массу, ни пулы.
    let measure = |rev: bool, r: Rationing| {
        let mut w = plain_world(competition_net(rev), r, 1.0);
        run_steps(&mut w, 50);
        (w.total_mass(), w.x[MOL_A], w.x[MOL_B], w.x[FOOD])
    };
    let (mg1, a1, b1, f1) = measure(false, Rationing::Greedy);
    let (mg2, a2, b2, f2) = measure(true, Rationing::Greedy);
    println!("Greedy прямой:  M = {:.9}, A = {:.9}, B = {:.9}, FOOD = {:.9}", mg1, a1, b1, f1);
    println!("Greedy обратный: M = {:.9}, A = {:.9}, B = {:.9}, FOOD = {:.9}", mg2, a2, b2, f2);
    assert!((mg1 - mg2).abs() < 1e-12, "порядок всё-таки влияет на массу: {:.3e}", (mg1 - mg2).abs());
    assert!((a1 - a2).abs() < 1e-12 && (b1 - b2).abs() < 1e-12);
    let (ms1, sa1, sb1, sf1) = measure(false, Rationing::Shared);
    let (ms2, sa2, sb2, sf2) = measure(true, Rationing::Shared);
    println!("Shared прямой:  M = {:.12}, A = {:.12}, B = {:.12}, FOOD = {:.12}", ms1, sa1, sb1, sf1);
    println!("Shared обратный: M = {:.12}, A = {:.12}, B = {:.12}, FOOD = {:.12}", ms2, sa2, sb2, sf2);
    assert!((ms1 - ms2).abs() < 1e-12, "масса зависит от порядка: {:.3e}", (ms1 - ms2).abs());
    assert!((sa1 - sa2).abs() < 1e-12, "A зависит от порядка: {:.3e}", (sa1 - sa2).abs());
    assert!((sb1 - sb2).abs() < 1e-12, "B зависит от порядка: {:.3e}", (sb1 - sb2).abs());
    assert!((sf1 - sf2).abs() < 1e-12, "FOOD зависит от порядка: {:.3e}", (sf1 - sf2).abs());
}

#[test]
fn shared_pool_pays_energy_by_the_same_rule() {
    // Энергия дорогая: два процесса вместе просят пятьдесят единиц цены, а в мире одна.
    let mut env = Env::default();
    env.food_in = 1.0;
    env.energy_in = 0.05;
    env.pay_base_from_food = false;
    env.rationing = Rationing::Shared;
    for c in env.cost.iter_mut() {
        *c = 50.0;
    }
    let mut w = World::new(competition_net(false), env);
    w.energy = 1.0;
    let mut min_energy = w.energy;
    let mut max_gap: f64 = 0.0;
    let mut throttled = false;
    for _ in 0..200 {
        let e0 = w.energy;
        let v = w.allocated();
        let d = w.demands();
        if v[0] < d[0] - 1e-12 {
            throttled = true;
        }
        let spent = 50.0 * (v[0] + v[1]);
        w.step();
        let want = (e0 + 0.05 - spent).max(0.0);
        let gap = (w.energy - want).abs();
        if gap > max_gap {
            max_gap = gap;
        }
        if w.energy < min_energy {
            min_energy = w.energy;
        }
    }
    println!(
        "Shared энергия: E = {:.9}, минимум = {:.9}, недоплата поддержания = {:.12}, макс. расхождение книг = {:.3e}",
        w.energy, min_energy, w.energy_deficit, max_gap
    );
    println!(
        "Shared энергия: скорость p_A = {:.9} при спросе {:.9}",
        w.allocated()[0], w.demands()[0]
    );
    assert!(min_energy >= 0.0, "энергия ушла в минус: {:.6}", min_energy);
    assert!(w.energy_deficit == 0.0, "при нулевом поддержании недоплаты быть не может: {:.3e}", w.energy_deficit);
    assert!(max_gap < 1e-12, "книга энергии не сходится: {:.3e}", max_gap);
    assert!(throttled, "при нехватке энергии скорость обязана быть ниже спроса");
}

// ---------------------------------------------------------------------------
// P5: скрещение T0 × T1 — живой мир замыкания (цикл 1346) под честными книгами
// ---------------------------------------------------------------------------

const THETA: f64 = 0.5;
const DELTA: f64 = 0.10;
const CAP: f64 = 4.0;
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

/// Сеть цикла 1346 дословно. `r_loss` — потеря `p_R`: 0 в исходной сети (и тогда один оборот `R`
/// уничтожает единицу `BD`, что и есть дыра книги), 1 — потеря названа и уходит в отходы.
fn closure_net(r_loss: i64) -> Net {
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
                      needs: vec![C_T, C_K], loss: r_loss, vmax: VMAX, enabled: true },
            Process { id: "p_BD".to_string(), inputs: vec![(MOL_A, 1)], outputs: vec![(MOL_BD, 1)],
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

fn closure_world(rationing: Rationing, pay_from_food: bool, r_loss: i64) -> World {
    let mut env = Env::default();
    env.food_in = 2.0;
    env.energy_in = 0.15;
    env.theta = THETA;
    env.pay_base_from_food = pay_from_food;
    env.rationing = rationing;
    for c in env.cost.iter_mut() {
        *c = 0.05;
    }
    let mut w = World::new(closure_net(r_loss), env);
    w.cm = [2.0; 5];
    w.x[MOL_A] = 2.0;
    w.x[MOL_BD] = 1.0;
    for j in 0..5 {
        w.cap[j] = CAP;
    }
    w
}

#[test]
fn closure_world_under_shared_pool() {
    // A. Прежний свидетель цикла 1346 — под прежними и под честными книгами.
    let mut g = closure_world(Rationing::Greedy, true, 0);
    let mut s = closure_world(Rationing::Shared, true, 0);
    let alive_g = (0..600).filter(|_| g.step()).count();
    let alive_s = (0..600).filter(|_| s.step()).count();
    println!(
        "Замыкание 1346, Greedy: жил {}/600, cf = {:?}, E = {:.6}, масса = {:.6}",
        alive_g, g.cf(), g.energy, g.total_mass()
    );
    println!(
        "Замыкание 1346, Shared: жил {}/600, cf = {:?}, E = {:.6}, масса = {:.6}",
        alive_s, s.cf(), s.energy, s.total_mass()
    );
    println!(
        "Замыкание 1346, Shared: недоплата энергии = {:.3e}, недоплата основы = {:.3e}",
        s.energy_deficit, s.base_starved
    );
    assert!(alive_g > 0, "прежний мир обязан оставаться живым (иначе это не замыкание 1346)");
    assert!(
        alive_s > 0,
        "честные книги не имеют права убивать мир 1346 без названной причины: жил {}/600",
        alive_s
    );

    // B. Дефект массы назван поимённо: у исходной сети `p_R` горит в минус.
    let probe = closure_world(Rationing::Shared, true, 0);
    let defects: Vec<f64> = (0..5).map(|i| probe.mass_defect(i)).collect();
    println!("Замыкание 1346: дефекты массы по процессам = {:?}", defects);
    assert!(defects[3].abs() - 1.0 < 1e-12, "у p_R дефект обязан быть 1: {:.6}", defects[3]);

    // C. Книга под честным счётом: основа оплачена тем веществом, которое уже взято процессом
    //    (`pay_base_from_food = false`), тогда ΔM за шаг = приток − Σ дефект·v, и это проверяется
    //    до последнего знака.
    let mut w = closure_world(Rationing::Shared, false, 0);
    let mut worst = 0.0_f64;
    let mut alive_c = 0usize;
    for _ in 0..600 {
        let m0 = w.total_mass();
        let v = w.allocated();
        let mut defect_flow = 0.0;
        for i in 0..5 {
            defect_flow += w.mass_defect(i) * v[i];
        }
        w.step();
        let got = w.total_mass() - m0;
        let want = w.env.food_in - defect_flow;
        let gap = (got - want).abs();
        if gap > worst {
            worst = gap;
        }
        if w.alive_now() {
            alive_c += 1;
        }
    }
    println!(
        "Замыкание Shared (основа по веществу): жил {} /600, cf = {:?}, E = {:.6}",
        alive_c, w.cf(), w.energy
    );
    println!("Замыкание Shared: масса = {:.6}, недоплата основы = {:.3e}", w.total_mass(), w.base_starved);
    println!("Замыкание Shared: макс. расхождение книги массы = {:.3e}", worst);
    assert!(worst < 1e-9, "книга массы обязана сходиться до дефекта: {:.3e}", worst);

    // D. Если потерю `p_R` назвать (`loss = 1`), его дефект исчезает — но остаётся второй,
    //    названный тем же счётом: `p_BD` делает из одной единицы `A` и вещество `BD`, и основу
    //    `BD` сразу, то есть один вход даёт две единицы массы. Книга снова сходится с дефектом,
    //    и это значит, что счёт теперь полный: у мира 1346 не одна дыра, а две, и обе поимённые.
    let mut f = closure_world(Rationing::Shared, false, 1);
    let mut worst_f = 0.0_f64;
    let mut alive_f = 0usize;
    for _ in 0..600 {
        let m0 = f.total_mass();
        let v = f.allocated();
        let mut defect_flow = 0.0;
        for i in 0..5 {
            defect_flow += f.mass_defect(i) * v[i];
        }
        f.step();
        let got = f.total_mass() - m0;
        let want = f.env.food_in - defect_flow;
        let gap = (got - want).abs();
        if gap > worst_f {
            worst_f = gap;
        }
        if f.alive_now() {
            alive_f += 1;
        }
    }
    println!(
        "Замыкание с названной потерей p_R: жил {}/600, дефекты = {:?}, E = {:.6}, макс. расхождение = {:.3e}",
        alive_f,
        (0..5).map(|i| f.mass_defect(i)).collect::<Vec<f64>>(),
        f.energy,
        worst_f
    );
    assert!(f.mass_defect(3) == 0.0, "названная потеря обязана снять дефект p_R: {:.6}", f.mass_defect(3));
    assert!(worst_f < 1e-9, "книга массы обязана сходиться с дефектом: {:.3e}", worst_f);
    println!(
        "вердикт: T0 живой мир под T1-книгами — alive_s = {}, alive_c = {}, alive_f = {}",
        alive_s, alive_c, alive_f
    );
}
