//! # PROD-NET arms: organisation is present, and the world dies
//!
//! These are the runs `docs/PREREG-PROD-NET.md` froze before `core/src/production.rs`
//! existed, plus the two arms its ДОПОЛНЕНИЕ 2 froze after the first run (E and F) and
//! the mechanism they name. The science verdicts — which frozen prediction held and
//! which missed — live in `docs/FINDING-PROD-NET.md` with the numbers; **the tests
//! assert what the world does**, so the suite cannot go green by forgetting a miss.
//! Where a frozen prediction was missed, the test says so in its name and in an
//! assertion on the miss itself.
//!
//! | arm | what differs from `ProductionRules::live()` | frozen prediction | measured |
//! |---|---|---|---|
//! | A — alive network | nothing | dead at 110 ± 3 | **81** (missed) |
//! | B — no part production | `part_production: false` | dead at 81 ± 3 | 81 (held) |
//! | D — wide throughput | `part_rate: 0.01` | alive at 400 | **82** (missed) |
//! | C — skin from outside | `part_production: false`, `repair_from_parts: false` | alive at 400 | 400+ (held) |
//! | E — production at demand | `part_rate: 0.02` | alive at 400, skin ≥ 0.999 | held |
//! | F — just below demand | `part_rate: 0.019` | dead in [90, 110] | held |
//!
//! Every step of every arm goes through `verify(1e-9)`: a death measured in a world
//! whose books do not close would be a measurement of the bookkeeping error.

use medium_core::closure_dyn::{Reaction, Setup, World};
use medium_core::production::{Net, NetStep, ProductionRules, COMP2, FOOD, MASS, PART, SKIN_FULL};

/// The closed form of `PREREG-PROD-NET` §3, computed here and **not** read from the
/// implementation: `Skin_{t+1} = (1−d)·Skin_t + p`.
///
/// Returns the step at which `Skin` first falls to `q_min`, or `None` when the
/// stationary value `p/d` is above `q_min` (never dies, in the continuous reading).
fn predicted_death_step(p: f64, d: f64, q_min: f64, skin0: f64) -> Option<f64> {
    let stationary = p / d;
    if stationary >= q_min {
        return None;
    }
    let ratio = (q_min - stationary) / (skin0 - stationary);
    if ratio <= 0.0 {
        return Some(0.0);
    }
    Some(ratio.ln() / (1.0 - d).ln())
}

/// The **decay timer** with no repair at all: how many steps from an intact boundary
/// down to `q_min`. This is what the knockout arm should show, and what an arm that
/// loses its catalyst ends up showing.
fn decay_timer(d: f64, q_min: f64, skin0: f64) -> f64 {
    (q_min / skin0).ln() / (1.0 - d).ln()
}

/// Run a world to `horizon` steps, checking the books on every step.
/// Returns the world, the step at which the boundary fell below `q_min`, and the last
/// report.
fn run(mut net: Net, horizon: usize) -> (Net, Option<usize>, NetStep) {
    assert!(horizon > 0, "a run needs at least one step");
    let mut last: Option<NetStep> = None;
    for _ in 0..horizon {
        let rep = net.step();
        let closed = net
            .verify(1e-9)
            .unwrap_or_else(|v| panic!("books do not close at step {}: {:?}", rep.step, v));
        assert!(
            closed.residual() <= 1e-9,
            "residual {} at step {}",
            closed.residual(),
            rep.step
        );
        if net.dead() {
            return (net, Some(rep.step), rep);
        }
        last = Some(rep);
    }
    (net, None, last.expect("the loop ran at least once"))
}

/// Arm A: the frozen world, feature on, nothing changed.
fn arm_a() -> Net {
    Net::new(ProductionRules::live()).expect("the frozen world builds")
}

/// Arm B: the part reaction knocked out — no repair part is produced.
fn arm_b() -> Net {
    let mut r = ProductionRules::live();
    r.part_production = false;
    Net::new(r).expect("the knockout world builds")
}

/// Arm D: throughput above the continuous threshold `d·q_min`.
fn arm_d() -> Net {
    let mut r = ProductionRules::live();
    r.part_rate = 0.01;
    Net::new(r).expect("the wide world builds")
}

/// Arm C: control — skin supplied from outside, so no part is needed to repair.
fn arm_c() -> Net {
    let mut r = ProductionRules::live();
    r.part_production = false;
    r.repair_from_parts = false;
    Net::new(r).expect("the supplied world builds")
}

/// Arm E (ДОПОЛНЕНИЕ 2): production exactly at the demand of an intact boundary.
fn arm_e() -> Net {
    let mut r = ProductionRules::live();
    r.part_rate = 0.02;
    Net::new(r).expect("arm E builds")
}

/// Arm F (ДОПОЛНЕНИЕ 2): production a hair below that demand.
fn arm_f() -> Net {
    let mut r = ProductionRules::live();
    r.part_rate = 0.019;
    Net::new(r).expect("arm F builds")
}

// ---------------------------------------------------------------------------
// The instrument: books that close, and a part that is both made and spent
// ---------------------------------------------------------------------------

/// The matter and energy books close on **every** step, not only at the end, in
/// every arm — including the arms that die and the arms that never do.
#[test]
fn books_close_on_every_step_of_every_arm() {
    for (name, net) in [
        ("A", arm_a()),
        ("B", arm_b()),
        ("C", arm_c()),
        ("D", arm_d()),
        ("E", arm_e()),
        ("F", arm_f()),
    ] {
        let mut net = net;
        let mut worst = 0.0_f64;
        for _ in 0..400 {
            net.step();
            let closed = net
                .verify(1e-9)
                .unwrap_or_else(|v| panic!("arm {}: books do not close: {:?}", name, v));
            if closed.residual() > worst {
                worst = closed.residual();
            }
        }
        println!("arm {name}: worst residual over 400 steps = {worst:.3e}");
        assert!(worst <= 1e-9, "arm {name}: worst residual {worst}");
    }
}

/// The repair part is **produced by the network and spent by repair**, and the two
/// numbers close against the stock: `initial + produced = spent + stock`.
///
/// This is the test the point of the whole module rests on. A world where repair does
/// not spend a produced part is not producing what it is made of.
#[test]
fn the_part_is_made_and_spent_by_repair() {
    let mut net = arm_a();
    let initial_part = net.held[PART].get();
    for _ in 0..20 {
        net.step();
    }
    let produced = net.produced_part;
    let spent = net.repair_consumed_part;
    let stock = net.held[PART].get();
    println!(
        "part book after 20 steps: initial={initial_part:.6} produced={produced:.6} \
         spent_by_repair={spent:.6} stock={stock:.6} restored_skin={:.6}",
        net.restored_total
    );
    assert!(produced > 0.0, "the network produced no part at all");
    assert!(spent > 0.0, "repair spent no produced part");
    assert!(net.restored_total > 0.0, "no boundary was ever restored");
    let lhs = initial_part + produced;
    let rhs = spent + stock;
    assert!(
        (lhs - rhs).abs() <= 1e-9,
        "part book does not close: initial+produced={lhs} spent+stock={rhs}"
    );
}

/// A reaction that would make matter out of nothing is not constructible, so the
/// network's stoichiometry is a type-level fact rather than a comment.
#[test]
fn matter_cannot_be_made_by_a_reaction() {
    assert!(Reaction::new(
        "two_food_to_comp2",
        vec![(FOOD, 2.0)],
        vec![(COMP2, 1.0)],
        Vec::new(),
        0.0,
        1.0,
        true
    )
    .is_none());
    // And the network as built balances: one unit of every process moves equal mass.
    let net = arm_a();
    for r in net.processes() {
        let mut input = 0.0;
        for &(k, c) in &r.consumes {
            input += c * MASS[k];
        }
        let mut output = 0.0;
        for &(k, c) in &r.produces {
            output += c * MASS[k];
        }
        assert!((input - output).abs() <= 1e-12, "{} does not balance", r.id);
    }
}

/// **The mechanism ДОПОЛНЕНИЕ 2 names, measured directly.** The part reaction is
/// catalysed by its own product, and repair spends the whole stock up to the deficit;
/// so a stock below one step's demand is flushed to zero within two steps, the
/// catalyst disappears, and production stops **for good** — not slowly, permanently.
#[test]
fn the_catalyst_is_flushed_out_and_production_stops_for_good() {
    let mut net = arm_a();
    for _ in 0..5 {
        net.step();
    }
    let produced_at_5 = net.produced_part;
    let stock_at_5 = net.held[PART].get();
    println!(
        "arm A flush-out: produced_by_step_5={produced_at_5:.6} (2 steps × 0.002 = 0.004) \
         part_stock={stock_at_5:.6}"
    );
    for _ in 0..95 {
        net.step();
    }
    println!(
        "arm A flush-out: produced_by_step_100={:.6} part_stock={:.6}",
        net.produced_part,
        net.held[PART].get()
    );
    assert!(
        (produced_at_5 - 0.004).abs() <= 1e-6,
        "expected exactly two steps of part production, got {produced_at_5}"
    );
    assert!(
        stock_at_5 <= 1e-12,
        "the part stock should be empty by step 5, got {stock_at_5}"
    );
    assert!(
        (net.produced_part - produced_at_5).abs() <= 1e-12,
        "production restarted: {} after step 100",
        net.produced_part
    );
}

// ---------------------------------------------------------------------------
// The gate: off by default, and off moves nothing
// ---------------------------------------------------------------------------

/// The feature is off by default: `base()` is disabled, a disabled step moves no pool
/// and no counter, and the hash does not move.
#[test]
fn the_feature_is_off_by_default_and_off_moves_nothing() {
    let rules = ProductionRules::base();
    assert!(!rules.enabled, "the frozen base rules must be disabled");
    let mut net = Net::new(rules).expect("the disabled world builds");
    let before = net.state_hash();
    let snapshot_before = net.snapshot();
    for _ in 0..10 {
        let rep = net.step();
        assert!(!rep.applied, "a disabled step claims it applied");
    }
    assert_eq!(net.state_hash(), before, "a disabled step moved the hash");
    assert_eq!(
        net.snapshot(),
        snapshot_before,
        "a disabled step moved a pool"
    );
    assert_eq!(net.step, 0, "a disabled step counted itself");
}

/// The old golden vector is still the golden vector: the same scenario
/// `core/tests/hash_golden.rs` pins reproduces `projection::GOLDEN_HASH`.
#[test]
fn the_life_golden_hash_is_unmoved_by_a_new_module() {
    use medium_core::field::Field;
    use medium_core::life::{Life, Policy};
    use medium_core::organism::{LookOrder, ShareProtocol, TieBreak, World as LifeWorld};
    use medium_core::projection::GOLDEN_HASH;
    use medium_core::trace::record;

    let world = LifeWorld {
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
    };
    let field = Field::alternating(12, 2.4, 1.6, 0.8).unwrap();
    let mut life = Life::spawn_even(world, field, 24, 5.0, 0.1, Policy::Memory, 7, 300).unwrap();
    let trace = record(&mut life, 120, 1);
    println!(
        "life golden: frames={} hash=0x{:016x} (pinned 0x{:016x})",
        trace.frames.len(),
        trace.hash,
        GOLDEN_HASH
    );
    assert_eq!(trace.frames.len(), 120);
    assert_eq!(trace.hash, GOLDEN_HASH, "the dynamics hash moved");
}

/// A `closure_dyn` world's `state_hash` is the same before and after a disabled
/// network is built and stepped next to it: the new module is not wired into the old
/// worlds, and this is what "not wired" is measured as.
#[test]
fn a_disabled_network_does_not_move_a_closure_world_hash() {
    const NUTRIENT: usize = 0;
    const SKINP: usize = 0;
    const CORE: usize = 1;

    let reactions = vec![
        Reaction::new(
            "restore_core",
            vec![(NUTRIENT, 1.0)],
            vec![(CORE, 1.0)],
            vec![SKINP],
            0.1,
            1.0,
            true,
        )
        .unwrap(),
        Reaction::new(
            "restore_skin",
            vec![(NUTRIENT, 1.0)],
            vec![(SKINP, 1.0)],
            vec![CORE],
            0.1,
            1.0,
            true,
        )
        .unwrap(),
    ];
    let mut setup = Setup::empty(1, 2);
    setup.env_substrate = vec![10.0];
    setup.env_inflow = vec![1.0];
    setup.uptake = vec![1.0];
    setup.leak = vec![0.0];
    setup.energy_uptake = 1.0;
    setup.energy_inflow = 1.0;
    setup.env_energy = 5.0;
    setup.integrity_wear = 0.005;
    setup.part_wear = vec![0.01, 0.01];
    setup.parts = vec![1.0, 1.0];
    setup.capacity = vec![5.0, 5.0];
    setup.critical = vec![true, true];
    setup.reactions = reactions;
    setup.boundary_repair = None;
    setup.initial_energy = 0.0;
    setup.capacity_rules = None;

    let mut world = World::new(setup).expect("the closure world builds");
    for _ in 0..10 {
        world.step();
    }
    let before = world.state_hash();

    let mut net = Net::new(ProductionRules::base()).expect("disabled world builds");
    for _ in 0..10 {
        net.step();
    }

    assert_eq!(
        world.state_hash(),
        before,
        "the closure world moved while a disabled network was stepped"
    );
    assert_eq!(net.step, 0, "the disabled network counted steps");
}

// ---------------------------------------------------------------------------
// The science: organisation present, world dying — and the frozen step missing
// ---------------------------------------------------------------------------

/// **P-P1, and the miss.** The network is a COT organisation (`Closed ∧
/// SelfMaintaining`) and the world dies with energy in surplus — the qualitative claim
/// of P-P1 holds. The frozen **step** (110 ± 3) does not: the world dies at 81, the
/// pure decay timer, because the part catalyst is flushed out.
#[test]
fn p_p1_organization_present_but_death_is_the_decay_timer_not_the_frozen_step() {
    let net = arm_a();
    let org = net.organization();
    println!(
        "arm A organization: closed={} self_maintaining={} holds={}",
        org.closed,
        org.self_maintaining,
        org.holds()
    );
    assert!(org.closed, "the intact network must be closed");
    assert!(
        org.self_maintaining,
        "the intact network must self-maintain"
    );
    assert!(org.holds(), "the intact network is a COT organisation");

    let rules = net.rules().clone();
    let (net, death, at_death) = run(net, 400);
    let predicted = predicted_death_step(rules.part_rate, rules.decay, rules.q_min, SKIN_FULL)
        .expect("the frozen arm A must have a finite death step");
    let timer = decay_timer(rules.decay, rules.q_min, SKIN_FULL);
    println!(
        "arm A: frozen prediction={predicted:.2} (110 ± 3) decay timer={timer:.2} \
         measured={:?} integrity_at_death={:.6} energy_at_death={:.4} produced_part={:.6}",
        death, at_death.integrity, at_death.energy, net.produced_part
    );

    let death = death.expect("arm A must die inside 400 steps");
    // The measured fact, as a regression guard.
    assert_eq!(death, 81, "the measured death step moved");
    assert!(
        at_death.energy >= 30.0,
        "P-P1 needs a full stomach: energy at death {}",
        at_death.energy
    );
    // The miss, asserted so it cannot be forgotten: the frozen step is not reached,
    // and the death coincides with the no-repair timer instead.
    assert!(
        (death as f64 - 110.0).abs() > 3.0,
        "P-P1 was recorded as MISSED (frozen 110 ± 3); if it now holds, the record is wrong"
    );
    assert!(
        (death as f64 - timer - 1.0).abs() <= 1.0,
        "arm A no longer dies at the decay timer ({timer:.2} + the seed step): {death}"
    );
    assert!(
        (death as f64 - predicted).abs() > 3.0,
        "P-P3: the closed form {predicted:.2} unexpectedly matches the measurement {death}"
    );
}

/// Energy is never the binding constraint in arm A: the inside gains more than it
/// spends on every single step, and it dies with a third of the run's income unspent.
#[test]
fn p_p1_energy_is_in_surplus_while_the_world_dies() {
    let mut net = arm_a();
    let mut previous = net.energy.get();
    let mut increases = 0usize;
    for _ in 0..110 {
        net.step();
        let now = net.energy.get();
        if now > previous {
            increases += 1;
        }
        previous = now;
    }
    println!(
        "arm A energy: 110 steps, increases={increases}, energy_now={:.4},          energy_min_incl_birth={:.4}",
        net.energy.get(),
        net.energy_min
    );
    assert_eq!(increases, 110, "energy must rise on every step, not dip");
    assert!(
        net.energy.get() > 40.0,
        "the surplus is not there: {} after 110 steps",
        net.energy.get()
    );
}

/// **P-P1b, and the miss.** With `part_rate = 0.01` — above the continuous threshold
/// `d·q_min = 0.004` — the frozen prediction was "alive at 400". Measured: dead at 82,
/// because 0.01 is still below the demand of one step at intactness (0.02).
#[test]
fn p_p1b_wide_throughput_dies_anyway_below_the_demand_of_one_step() {
    let net = arm_d();
    let rules = net.rules().clone();
    let continuous_threshold = rules.decay * rules.q_min;
    let step_demand = rules.decay * SKIN_FULL;
    let (net, death, _) = run(net, 400);
    println!(
        "arm D: part_rate={:.4} d*q_min={:.4} d*SKIN_FULL={:.4} death={:?} \
         integrity@400={:.6}",
        rules.part_rate,
        continuous_threshold,
        step_demand,
        death,
        net.integrity()
    );
    assert!(
        rules.part_rate > continuous_threshold,
        "arm D must be above the continuous threshold, that was the point"
    );
    assert!(
        rules.part_rate < step_demand,
        "arm D must be below one step's demand — that is why it dies"
    );
    assert_eq!(
        death,
        Some(82),
        "the measured death step of the 0.01 arm moved"
    );
}

/// **P-P2, held as frozen.** Without the part reaction the organisation verdict itself
/// changes and the world dies at 81 with the stomach full.
#[test]
fn p_p2_no_part_production_is_not_an_organization_and_dies() {
    let net = arm_b();
    let org = net.organization();
    println!(
        "arm B organization: closed={} self_maintaining={} holds={}",
        org.closed,
        org.self_maintaining,
        org.holds()
    );
    assert!(
        org.closed,
        "knocking out a reaction does not open the network"
    );
    assert!(
        !org.self_maintaining,
        "the part is used up and not produced: self-maintenance must fail"
    );
    assert!(!org.holds(), "the knockout network is not an organisation");

    let (net, death, at_death) = run(net, 400);
    println!(
        "arm B: measured={:?} integrity_at_death={:.6} energy_at_death={:.4} \
         produced_part={:.6}",
        death, at_death.integrity, at_death.energy, net.produced_part
    );
    let death = death.expect("arm B must die inside 400 steps");
    assert!(
        (death as f64 - 81.0).abs() <= 3.0,
        "P-P2: death at {death}, frozen prediction 81 ± 3"
    );
    assert_eq!(net.produced_part, 0.0, "the knockout produced a part anyway");
    assert!(
        at_death.energy >= 30.0,
        "P-P2 is about a full stomach: energy at death {}",
        at_death.energy
    );
}

/// **P-P3, half held and half missed.** The control (skin supplied from outside, same
/// decay) never falls — so the decay constant alone is not what kills. But the closed
/// form for arm A does not match, exactly because arm A dies at that same timer once its
/// catalyst is gone. The boundary is a product; in this frozen world its production
/// cannot hold an intermediate level.
#[test]
fn p_p3_the_boundary_is_a_product_and_its_production_cannot_hold_a_middle_level() {
    let net = arm_c();
    let (net, death, last) = run(net, 400);
    println!(
        "arm C: death={:?} integrity@400={:.6} supplied_skin={:.4} \
         repair_consumed_part={:.6}",
        death,
        net.integrity(),
        net.supplied_skin,
        net.repair_consumed_part
    );
    assert!(
        death.is_none(),
        "the control died at {death:?}: decay alone can kill, so arm A's death would \
         not be attributable to production"
    );
    assert!(
        net.integrity() >= 0.99,
        "supplied control integrity {} below 0.99",
        net.integrity()
    );
    assert!(net.supplied_skin > 0.0, "the control supplied nothing");
    assert_eq!(
        net.repair_consumed_part, 0.0,
        "the control spent a part although it repairs without parts"
    );
    assert!(last.applied);

    // The middle level the frozen model promised cannot be occupied: the observed
    // outcomes are "skin held at 1.0" or "dead at 81", never 0.2 < skin < 1.0.
    let (_, death_a, _) = run(arm_a(), 400);
    let (net_e, death_e, _) = run(arm_e(), 400);
    println!(
        "middle-level check: arm A death={death_a:?}, arm E death={death_e:?} \
         integrity@400={:.6}",
        net_e.integrity()
    );
    assert_eq!(death_a, Some(81));
    assert!(death_e.is_none());
    assert!(
        net_e.integrity() >= 0.999,
        "arm E should hold the boundary at intactness, got {}",
        net_e.integrity()
    );
}

/// **ДОПОЛНЕНИЕ 2, arm E.** Production exactly at the demand of an intact boundary
/// (`part_rate = d·SKIN_FULL = 0.02`) keeps the boundary where it is, and the part is
/// made and spent in a steady state rather than flushed.
#[test]
fn addendum2_arm_e_production_at_demand_holds_the_boundary() {
    let net = arm_e();
    let (net, death, _) = run(net, 400);
    println!(
        "arm E: death={:?} integrity@400={:.6} produced_part={:.4} \
         repair_consumed_part={:.4}",
        death,
        net.integrity(),
        net.produced_part,
        net.repair_consumed_part
    );
    assert!(death.is_none(), "arm E died at {death:?}");
    assert!(
        net.integrity() >= 0.999,
        "arm E integrity {} below 0.999",
        net.integrity()
    );
    assert!(net.produced_part > 7.9, "arm E produced {}", net.produced_part);
    assert!(
        net.repair_consumed_part > 7.9,
        "arm E spent {} on repair",
        net.repair_consumed_part
    );
}

/// **ДОПОЛНЕНИЕ 2, arm F.** A hair below the demand (`0.019`) dies — later than the
/// knockout, because the stock buys time, but it dies: the difference between living
/// and dying is `0.001` units per step of produced part.
#[test]
fn addendum2_arm_f_just_below_demand_dies_later_but_dies() {
    let net = arm_f();
    let (net, death, at_death) = run(net, 400);
    println!(
        "arm F: death={:?} integrity_at_death={:.6} energy_at_death={:.4} \
         produced_part={:.4}",
        death, at_death.integrity, at_death.energy, net.produced_part
    );
    let death = death.expect("arm F must die inside 400 steps");
    assert!(
        (90..=110).contains(&death),
        "arm F died at {death}, frozen range [90, 110]"
    );
    assert!(
        death > 81,
        "arm F ({death}) must die later than the knockout (81): its stock buys steps"
    );
}

/// The same setup gives the same trajectory, and the arms are not the same world:
/// determinism is a property here, not a hope.
#[test]
fn the_same_setup_gives_the_same_trajectory() {
    let mut a = arm_a();
    let mut b = arm_a();
    for _ in 0..50 {
        a.step();
        b.step();
        assert_eq!(a.state_hash(), b.state_hash(), "two copies diverged");
        assert_eq!(a.snapshot(), b.snapshot());
    }
    let mut c = arm_b();
    for _ in 0..50 {
        c.step();
    }
    assert_ne!(
        a.state_hash(),
        c.state_hash(),
        "the knockout arm is indistinguishable from the intact one"
    );
}
