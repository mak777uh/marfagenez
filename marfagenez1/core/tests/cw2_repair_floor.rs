//! S3-COUPLING: выведенный пол ремонта в CW-архитектуре (P-121).
//!
//! Прereg: `docs/PREREG-CW2-REPAIRFLOOR.md` (заморожен до реализации,
//! sha256 c4a4b53da9b4364939da0c5bc614bba06442d4d65b555b6e7dbbb39e1116b47c).
//!
//! Суть: пол ремонта — ВЫВЕДЕННАЯ величина `C_min = decay·q_min/repair_scale`
//! (теорема `repair_capacity_floor_iff`, `laws/Medium/CompartmentDiscrete.lean:86`),
//! а не назначенный литерал. Исторический литерал `0.0002` (exp-приборы, `organ.rs`)
//! остаётся только как дефолт — и обязан быть равен формуле при дефолтных параметрах
//! (тест это проверяет бит-в-бит). При `capacity_rules: None` мир прежний бит-в-бит.

use medium_core::closure_dyn::{BoundaryRepair, CapacityRules, Setup, World, repair_capacity_floor};

/// Дефолтные параметры, при которых выведенный пол равен историческому литералу.
const DEFAULT_DECAY: f64 = 0.01;
const DEFAULT_Q_MIN: f64 = 0.02;
const DEFAULT_SCALE: f64 = 1.0;

/// CW2-мир без переплаты (pays_from_flow, запас S) с опциональной ёмкостью.
fn world_no_overpay(price: f64, stock: f64, caps: Option<CapacityRules>) -> World {
    let mut s = Setup::empty(1, 2);
    s.env_substrate = vec![200.0];
    s.env_inflow = vec![2.0];
    s.env_energy = 200.0;
    s.energy_inflow = 2.0;
    s.uptake = vec![2.0];
    s.leak = vec![0.02];
    s.energy_uptake = 2.0;
    s.integrity_wear = 0.005;
    s.part_wear = vec![0.0, 0.0];
    s.parts = vec![4.0, 4.0];
    s.capacity = vec![4.0, 4.0];
    s.critical = vec![true, true];
    s.initial_energy = stock;
    let mut rep = BoundaryRepair::new(0.02, price, 0, 1.0).expect("valid");
    rep.pays_from_flow = true;
    s.boundary_repair = Some(rep);
    s.capacity_rules = caps;
    World::new(s).expect("consistent setup")
}

/// S3.1 — выведенность дефолта: формула при дефолтных параметрах даёт исторический
/// литерал бит-в-бит (IEEE754: 0.01*0.02/1.0 и литерал 0.0002 — одно и то же число).
#[test]
fn s31_derived_floor_is_the_literal() {
    let got = repair_capacity_floor(0.01, 0.02, 1.0);
    assert_eq!(got.to_bits(), 0.0002_f64.to_bits(), "S3.1: floor must be the literal, bit-for-bit");
}

/// S3.2 — выведенность, а не число: сдвиг параметра сдвигает пол ровно так,
/// как предсказывает формула (направление + величина, бит-в-бит).
#[test]
fn s32_floor_follows_parameters_bitwise() {
    let base = repair_capacity_floor(0.01, 0.02, 1.0);
    assert_eq!(repair_capacity_floor(0.02, 0.02, 1.0).to_bits(), (2.0 * base).to_bits(),
        "S3.2: decay x2 must double the floor");
    assert_eq!(repair_capacity_floor(0.01, 0.02, 2.0).to_bits(), (0.5 * base).to_bits(),
        "S3.2: repair_scale x2 must halve the floor");
    assert_eq!(repair_capacity_floor(0.01, 0.2, 1.0).to_bits(), (10.0 * base).to_bits(),
        "S3.2: q_min x10 must scale the floor x10");
}

/// S3.5 — cap режет ставку: ёмкость C0=0.005 при γ=0 держится на c0, эффективная
/// ставка min(0.02, scale·C) = 0.005 — мир восстанавливает вдвое меньше износа,
/// функциональный вердикт падает; мир без ёмкости держит границу целиком.
#[test]
fn s35_capacity_caps_the_repair_rate() {
    let base = || {
        let mut s = Setup::empty(1, 1);
        s.env_substrate = vec![200.0];
        s.env_inflow = vec![2.0];
        s.env_energy = 200.0;
        s.energy_inflow = 2.0;
        s.uptake = vec![2.0];
        s.energy_uptake = 2.0;
        s.integrity_wear = 0.01;
        s.boundary_repair = Some(BoundaryRepair::new(0.02, 1.0, 0, 0.0).expect("valid"));
        s
    };
    // Без ёмкости: rate 0.02 покрывает износ 0.01, граница держится на 1.0.
    let mut w = World::new(base()).expect("ok");
    let r = w.step();
    assert_eq!(r.integrity.to_bits(), 1.0_f64.to_bits(), "S3.5: without capacity the rate covers the wear");
    assert!(r.functional, "S3.5: functional without the cap");

    // С ёмкостью C0=0.005: eff_rate = min(0.02, 1.0*0.005) = 0.005.
    let mut s = base();
    s.capacity_rules = Some(CapacityRules { c0: 0.005, tau: 20.0, gamma: 0.0, repair_scale: 1.0, q_min: 0.02 });
    let mut w = World::new(s).expect("ok");
    let r = w.step();
    assert_eq!(r.repair_capacity.to_bits(), 0.005_f64.to_bits(), "S3.5: gamma=0 keeps c == c0 bitwise");
    assert_eq!(r.capacity_floor.to_bits(), 0.0002_f64.to_bits(), "S3.5: the floor is the derived value");
    assert_eq!(r.integrity.to_bits(), 0.995_f64.to_bits(), "S3.5: the cap halves the restoration");
    assert!(!r.functional, "S3.5: restored 0.005 < worn 0.01 — functionally down");
    assert!(r.repair_capacity > r.capacity_floor, "S3.5: it is the rate ceiling that fell, not the capacity");
}

/// S3.6 — выведенный порог коллапса (readout, не новая смерть): без починки D -> 1,
/// C* = C0/(1+tau*gamma*D); порог gamma* = (C0-C_min)/(tau*D*C_min) = 0.2
/// (C0=0.001, tau=20, decay=0.01, q_min=0.02, scale=1).
#[test]
fn s36_collapse_threshold_matches_the_lean_theorem() {
    let build = |gamma: f64| {
        let mut s = Setup::empty(1, 1);
        s.env_energy = 200.0;
        s.energy_inflow = 2.0;
        s.energy_uptake = 2.0;
        s.integrity_wear = 0.01;
        s.capacity_rules = Some(CapacityRules { c0: 0.001, tau: 20.0, gamma, repair_scale: 1.0, q_min: 0.02 });
        World::new(s).expect("ok")
    };
    // gamma = 0.15 < 0.2: C* = 0.001/4 = 2.5e-4 > C_min — ёмкость жива.
    let mut w = build(0.15);
    let mut rep = w.step();
    for _ in 1..400 { rep = w.step(); }
    let want = 0.001 / (1.0 + 20.0 * 0.15);
    assert!((w.repair_capacity - want).abs() <= 1e-12, "S3.6: C* = {}, got {}", want, w.repair_capacity);
    assert!(rep.repair_capacity > rep.capacity_floor, "S3.6: gamma=0.15 must hold the capacity (floor {})", rep.capacity_floor);
    // gamma = 0.3 > 0.2: C* = 0.001/7 = 1.42857e-4 < C_min — коллапс (readout).
    let mut w = build(0.3);
    let mut rep = w.step();
    for _ in 1..400 { rep = w.step(); }
    let want = 0.001 / (1.0 + 20.0 * 0.3);
    assert!((w.repair_capacity - want).abs() <= 1e-12, "S3.6: C* = {}, got {}", want, w.repair_capacity);
    assert!(rep.repair_capacity < rep.capacity_floor, "S3.6: gamma=0.3 must cross the derived floor (floor {})", rep.capacity_floor);
}

/// K5-проекция (движок): дефолт None — старые миры не тронуты. Golden-хеши
/// cw2_vitality::v7 покрывают бит-в-бит траекторию; здесь — дефолт_SETUP.
#[test]
fn k5_capacity_rules_default_to_none() {
    let s = Setup::empty(1, 1);
    assert!(s.capacity_rules.is_none(), "K5: default worlds carry no capacity dynamics");
}
