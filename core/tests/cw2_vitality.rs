//! S1-VITALITY: второй вердикт живости по потоку (PREREG-CW2-VITALITY,
//! заморожен до прогона, sha256 1e9d68de8cf49bd1798384453673a881a678d0f506ca69510ad0e237ba281426;
//! артефакт C + обязательная правка §2 вердикта REVIEW-2026-12-08-VERDICT).
//!
//! Плечи V1–V8 на мире CW2 (closure_boundary-арифметика: wear 0.005, доход 2.0,
//! rate 0.02). Носитель (правка §2, обязательная): internal_restored_this_step =
//! dq-починка границы из внутреннего бюджета; supplied_external и платёж внешнего
//! плательщика исключены; сравнивается с worn фактическим (с клампом).

use medium_core::closure_dyn::{BoundaryRepair, Setup, World};

const WEAR: f64 = 0.005;
const INCOME: f64 = 2.0;
const RATE: f64 = 0.02;

fn base_setup() -> Setup {
    let mut s = Setup::empty(1, 2);
    s.env_substrate = vec![200.0];
    s.env_inflow = vec![2.0];
    s.env_energy = 200.0;
    s.energy_inflow = 2.0;
    s.uptake = vec![2.0];
    s.leak = vec![0.02];
    s.energy_uptake = INCOME;
    s.integrity_wear = WEAR;
    s.part_wear = vec![0.0, 0.0];
    s.parts = vec![4.0, 4.0];
    s.capacity = vec![4.0, 4.0];
    s.critical = vec![true, true];
    s
}

fn world_closed(price: f64) -> World {
    let mut s = base_setup();
    s.boundary_repair = Some(BoundaryRepair::new(RATE, price, 0, 1.0).expect("valid"));
    World::new(s).expect("consistent setup")
}

fn world_baseline() -> World {
    let mut s = base_setup();
    s.boundary_repair = None;
    World::new(s).expect("consistent setup")
}

fn world_no_overpay(price: f64, stock: f64) -> World {
    let mut s = base_setup();
    s.initial_energy = stock;
    let mut rep = BoundaryRepair::new(RATE, price, 0, 1.0).expect("valid");
    rep.pays_from_flow = true;
    s.boundary_repair = Some(rep);
    World::new(s).expect("consistent setup")
}

fn world_external_payer(price: f64) -> World {
    let mut s = base_setup();
    let mut rep = BoundaryRepair::new(RATE, price, 0, 1.0).expect("valid");
    rep.pays_externally = true;
    s.boundary_repair = Some(rep);
    World::new(s).expect("consistent setup")
}

fn world_open_chain(price: f64) -> World {
    let mut s = base_setup();
    let mut rep = BoundaryRepair::new(RATE, price, 0, 1.0).expect("valid");
    rep.pays_from_flow = true;
    rep.restores = false;
    s.boundary_repair = Some(rep);
    World::new(s).expect("consistent setup")
}

struct VTrack {
    functional_death: usize,
    alive_death: usize,
    functional: Vec<bool>,
    alive: Vec<bool>,
    spent: f64,
}

fn run_v(w: &mut World, limit: usize) -> VTrack {
    let mut t = VTrack {
        functional_death: 0,
        alive_death: 0,
        functional: Vec::new(),
        alive: Vec::new(),
        spent: 0.0,
    };
    for _ in 0..limit {
        let r = w.step();
        t.spent += r.energy_spent;
        t.functional.push(r.functional);
        t.alive.push(w.alive());
        if t.functional_death == 0 && !r.functional {
            t.functional_death = r.step;
        }
        if !w.alive() {
            t.alive_death = r.step;
            break;
        }
    }
    t
}

/// V1 — замкнутый ниже порога (price 300): жив и функционально жив на всём горизонте.
#[test]
fn v1_closed_below_threshold_is_alive_and_functional() {
    let mut w = world_closed(300.0);
    let t = run_v(&mut w, 500);
    assert!(t.functional_death == 0, "V1: functional died at {}", t.functional_death);
    assert!(t.alive_death == 0, "V1: alive died at {}", t.alive_death);
    assert!(t.functional.iter().all(|&f| f), "V1: functional must hold every step");
    assert!(w.energy.get() >= 240.0, "pool must accumulate, it is {}", w.energy.get());
    assert!(w.verify(1e-9).is_ok());
}

/// V2 — baseline без починки: функционально мёртв с шага 1, жив по alive() до 200.
#[test]
fn v2_baseline_is_functionally_dead_from_step_1_alive_to_200() {
    let mut w = world_baseline();
    let t = run_v(&mut w, 400);
    assert_eq!(t.functional_death, 1, "V2: functional death at step 1, got {}", t.functional_death);
    assert!(t.functional.iter().all(|&f| !f), "V2: functional must be false every step");
    assert_eq!(t.alive_death, 200, "V2: alive death at 200 (wear arithmetic), got {}", t.alive_death);
    assert!(w.integrity.get() <= 1e-12, "V2: death by the boundary");
}

/// V3 — замкнутый на пороге (price 400, пул 0, cliff): мёртв на шаге 1 обоими вердиктами.
#[test]
fn v3_at_threshold_cliff_kills_both_verdicts_at_step_1() {
    let mut w = world_closed(400.0);
    let t = run_v(&mut w, 10);
    assert_eq!(t.alive_death, 1, "V3: cliff death at step 1, got {}", t.alive_death);
    assert_eq!(t.functional_death, 1, "V3: functional death at step 1, got {}", t.functional_death);
}

/// V4 — замкнутый выше порога (price 600, cliff): мёртв на шаге 1 обоими вердиктами.
#[test]
fn v4_above_threshold_cliff_kills_both_verdicts_at_step_1() {
    let mut w = world_closed(600.0);
    let t = run_v(&mut w, 10);
    assert_eq!(t.alive_death, 1, "V4: cliff death at step 1, got {}", t.alive_death);
    assert_eq!(t.functional_death, 1, "V4: functional death at step 1, got {}", t.functional_death);
}

/// V5 — мир без переплаты (S=1, price 500, зомби): функционально мёртв с шага 1,
/// жив по alive() в зомби-хвосте. ГЛАВНЫЙ различитель S1.
#[test]
fn v5_zombie_is_alive_and_functionally_dead() {
    let mut w = world_no_overpay(500.0, 1.0);
    let t = run_v(&mut w, 500);
    assert_eq!(t.functional_death, 1, "V5: functional death at step 1, got {}", t.functional_death);
    assert!(t.functional.iter().all(|&f| !f), "V5: functional must be false every step");
    assert!(t.alive_death == 0, "V5: alive must hold past 500 in the zombie state, died at {}", t.alive_death);
    // Главный различитель: живой зомби пойман вторым вердиктом.
    let zombies = t.functional.iter().zip(t.alive.iter())
        .filter(|(f, a)| !**f && **a).count();
    assert!(zombies >= 400, "V5: zombie window (alive && !functional) must be wide, got {}", zombies);
    assert!(w.alive(), "V5: alive at 500 (zombie)");
    assert!(w.verify(1e-9).is_ok());
}

/// V6 — внешний плательщик (env 200, price 300): жив за чужой счёт —
/// alive=true на горизонте, functional=false с шага 1.
#[test]
fn v6_external_payer_is_alive_and_never_functional() {
    let mut w = world_external_payer(300.0);
    let t = run_v(&mut w, 500);
    assert_eq!(t.functional_death, 1, "V6: functional death at step 1, got {}", t.functional_death);
    assert!(t.functional.iter().all(|&f| !f), "V6: external payment is not self-repair");
    assert!(t.alive_death == 0, "V6: the external payer lives past the horizon, died at {}", t.alive_death);
    assert!(w.alive(), "V6: alive at 500 (living on someone else's payment)");
    assert!(w.verify(1e-9).is_ok());
}

/// V7 — проекция Q-048: additive-правка не двигает state_hash и не меняет alive();
/// golden снят с до-additive кода (closure_dyn без vitality-правки, stash-прогон
/// v7_golden, 2026-12-08) и заморожен здесь.
#[test]
fn v7_additive_edit_keeps_state_hash_and_alive_bitwise() {
    let golden: Vec<u64> = vec![
        0x03e248249d8df705,
        0x741b58de0410e1f8,
        0x508632edfa49ac50,
        0x741e06a5e9484507,
        0x5d20f24c27e0becc,
        0x27a82000f557cebc,
        0x4ba67e87a177175b,
        0xd342c2b1e8396b94,
        0x74878bca16b56733,
        0x6783bfc01f6b3dae,
        0xac2582045b02b117,
        0x118cc4d6789471d3,
        0x07c2e647376e40b8,
        0x3a9e1a87d56546a4,
        0xebcf82ff611156bb,
        0xa0eb3a7e44290294,
        0xf2984a04dddf44e3,
        0xa2e755b9db628bf0,
        0xe199f7a7dc83752c,
        0x13c7b983ae585043,
    ];
    let mut w = world_closed(300.0);
    for want in &golden {
        let r = w.step();
        assert!(r.functional, "V1 stays functional while V7 pins the hash");
        assert_eq!(w.state_hash(), *want, "V7: state_hash moved at step {}", w.step);
    }
    assert!(w.alive(), "V7: alive() semantics unchanged");
}

/// V8 — плечо C (открытая цепь, price 300): платит, функционально мёртв с шага 1,
/// умирает по износу на 200.
#[test]
fn v8_open_chain_pays_and_is_never_functional() {
    let mut w = world_open_chain(300.0);
    let t = run_v(&mut w, 400);
    assert_eq!(t.functional_death, 1, "V8: functional death at step 1, got {}", t.functional_death);
    assert!(t.functional.iter().all(|&f| !f), "V8: paying without the closing link is not self-repair");
    assert_eq!(t.alive_death, 200, "V8: alive death at 200 (same as baseline), got {}", t.alive_death);
    assert!((150.0..=260.0).contains(&t.spent), "V8: the payment was real: {}", t.spent);
}
