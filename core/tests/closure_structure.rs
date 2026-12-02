//! # CW1: a closed candidate, and the shapes that only look closed
//!
//! Seven topologies, each answering one question from
//! `research/closure-world/DESIGN.md` `§5.1`:
//!
//! 1. a cycle of internal processes **is** a closed candidate;
//! 2. a chain that starts outside the system is **not** — even though every
//!    component has a producer (this is the planted defect: it must fail the
//!    moment the self-sustaining check is switched off);
//! 3. removing one process from a cycle leaves nothing sustained — a cycle has no
//!    seed of its own once a step is gone;
//! 4. a process that consumes something nobody sustains is reported, not hidden;
//! 5. an out-of-range index makes its process unrunnable instead of panicking;
//! 6. two independent loops are two cycles, and the SCC fraction says so while the
//!    verdict does not (which is why the fraction is a descriptor, not a test);
//! 7. optional components need no producer; an empty network is vacuous.
//!
//! Nothing here runs. These are shapes, not dynamics: `CW2`/`CW3` are where flows
//! and wear appear, and `DESIGN.md` forbids calling any of this alive.

use medium_core::closure::{Break, ClosureNetwork, Component, Process, Verdict};

/// A cycle of three components and three processes, all internal.
fn closed_loop() -> ClosureNetwork {
    let components = vec![
        Component::critical("membrane"),
        Component::critical("transporter"),
        Component::critical("core"),
    ];
    let processes = vec![
        // membrane feeds the transporter's production
        Process::internal("build_transporter", vec![0], vec![1]),
        // transporter brings material for the core
        Process::internal("feed_core", vec![1], vec![2]),
        // core restores the membrane
        Process::internal("repair_membrane", vec![2], vec![0]),
    ];
    ClosureNetwork::new(components, processes)
}

#[test]
fn a_cycle_of_internal_processes_is_a_closed_candidate() {
    let net = closed_loop();
    assert_eq!(net.verdict(), Verdict::ClosedCandidate);
    assert!(net.breaks().is_empty());
    assert_eq!(net.self_sustaining(), vec![true, true, true]);
    // all six nodes lie on one cycle: the descriptor should say so
    assert_eq!(net.scc_sizes(), vec![6]);
    assert!((net.scc_fraction() - 1.0).abs() < 1e-12);
}

/// The planted defect. A chain `external -> Y -> Z` gives every component a
/// producer, so a naive "no component is unproduced" test passes — and that is
/// exactly what `DESIGN.md` warns about. The self-sustaining check must reject it:
/// the uptake process draws on the environment, so it cannot seed the set.
#[test]
fn a_chain_from_an_external_source_is_not_closed() {
    let components = vec![
        Component::critical("carrier"), // produced, but only by an external intake
        Component::critical("enzyme"), // produced from the carrier
    ];
    let processes = vec![
        Process::with_external("uptake", vec![], vec![0], vec!["substrate".to_string()]),
        Process::internal("build_enzyme", vec![0], vec![1]),
    ];
    let net = ClosureNetwork::new(components, processes);

    assert_eq!(net.verdict(), Verdict::NotClosed);
    // every component *does* have a producer: this is the reading the naive
    // test would accept, and it is wrong
    assert_eq!(net.has_any_producer(), vec![true, true]);
    // nothing is sustained, because the only source of the carrier is outside
    assert_eq!(net.self_sustaining(), vec![false, false]);
    let breaks = net.breaks();
    for name in ["carrier", "enzyme"] {
        assert!(
            breaks.contains(&Break::Unproduced { component: name.to_string() }),
            "{name} must be reported as unproduced: {breaks:?}"
        );
    }
    assert!(breaks.contains(&Break::MissingInput {
        process: "build_enzyme".to_string(),
        component: "carrier".to_string(),
    }));
    assert!(
        net.scc_sizes().iter().all(|&s| s == 1),
        "a chain has no cycle, so every SCC is a single node: {:?}",
        net.scc_sizes()
    );
}

/// A cycle holds together because each step feeds the next. Take one step away and
/// there is no seed left: the whole set leaves the fixed point, not just the one
/// component that lost its producer.
#[test]
fn removing_one_process_collapses_the_whole_cycle() {
    let mut net = closed_loop();
    assert_eq!(net.self_sustaining(), vec![true, true, true]);
    // drop "feed_core": nothing restores the core, and so nothing downstream holds
    net.processes.retain(|p| p.id != "feed_core");

    assert_eq!(net.self_sustaining(), vec![false, false, false]);
    let breaks = net.breaks();
    for name in ["membrane", "transporter", "core"] {
        assert!(
            breaks.contains(&Break::Unproduced { component: name.to_string() }),
            "{name} must be reported as unproduced: {breaks:?}"
        );
    }
    assert_eq!(net.verdict(), Verdict::NotClosed);
}

/// A process that consumes a component nobody sustains cannot run, and the
/// component it was supposed to produce is reported against its own name.
#[test]
fn a_process_whose_input_nothing_sustains_is_a_break() {
    let components = vec![
        Component::critical("membrane"),
        Component::critical("pump"),
        Component::critical("carrier"),
    ];
    let processes = vec![
        Process::internal("build_membrane", vec![], vec![0]),
        // nothing produces the carrier, so the pump is never produced either
        Process::internal("build_pump", vec![0, 2], vec![1]),
    ];
    let net = ClosureNetwork::new(components, processes);

    assert_eq!(net.self_sustaining(), vec![true, false, false]);
    assert_eq!(net.has_any_producer(), vec![true, true, false]);
    let breaks = net.breaks();
    assert!(breaks.contains(&Break::Unproduced { component: "pump".to_string() }));
    assert!(breaks.contains(&Break::Unproduced { component: "carrier".to_string() }));
    assert!(breaks.contains(&Break::MissingInput {
        process: "build_pump".to_string(),
        component: "carrier".to_string(),
    }));
    assert_eq!(net.verdict(), Verdict::NotClosed);
}

/// A malformed input index is refused, not trusted and not fatal: the process
/// becomes unrunnable, which shows up as a break.
#[test]
fn an_out_of_range_index_makes_its_process_unrunnable() {
    let components = vec![Component::critical("membrane"), Component::critical("pump")];
    let processes = vec![
        Process::internal("build_membrane", vec![], vec![0]),
        Process::internal("build_pump", vec![0, 99], vec![1]),
    ];
    let net = ClosureNetwork::new(components, processes);
    assert_eq!(net.self_sustaining(), vec![true, false]);
    assert!(net.breaks().contains(&Break::Unproduced { component: "pump".to_string() }));
    assert_eq!(net.verdict(), Verdict::NotClosed);
}

/// Two independent loops: locally every node has an in-edge and an out-edge, but
/// there is no single organisation. `DESIGN.md` `§5.1` says this is why a fraction
/// of SCC is a descriptor and not a criterion — the verdict reads production, and
/// here both loops are closed on their own while the union is two disjoint cycles.
#[test]
fn two_independent_loops_are_two_cycles_not_one() {
    let components = vec![
        Component::critical("a1"),
        Component::critical("a2"),
        Component::critical("b1"),
        Component::critical("b2"),
    ];
    let processes = vec![
        Process::internal("pa1", vec![1], vec![0]),
        Process::internal("pa2", vec![0], vec![1]),
        Process::internal("pb1", vec![3], vec![2]),
        Process::internal("pb2", vec![2], vec![3]),
    ];
    let net = ClosureNetwork::new(components, processes);
    // every critical component is sustained, so the verdict alone does not
    // distinguish this from one organisation...
    assert_eq!(net.verdict(), Verdict::ClosedCandidate);
    assert_eq!(net.self_sustaining(), vec![true, true, true, true]);
    // ...which is exactly why the shape must be reported too: two 4-node cycles,
    // each component turning into its consumer and back through its producer
    assert_eq!(net.scc_sizes(), vec![4, 4]);
    assert!((net.scc_fraction() - 0.5).abs() < 1e-12);
}

/// An empty network has no structure: fraction 0, and no critical component to
/// miss, so it is vacuously a candidate. Stated as a test so the case is a
/// decision rather than an accident.
#[test]
fn an_empty_network_is_vacuously_a_candidate() {
    let net = ClosureNetwork::new(vec![], vec![]);
    assert_eq!(net.verdict(), Verdict::ClosedCandidate);
    assert_eq!(net.scc_fraction(), 0.0);
    assert!(net.scc_sizes().is_empty());
}

/// Optional components are not required to be produced internally.
#[test]
fn optional_components_need_no_producer() {
    let components = vec![Component::critical("core"), Component::optional("pigment")];
    let processes = vec![Process::internal("repair_core", vec![0], vec![0])];
    let net = ClosureNetwork::new(components, processes);
    assert_eq!(net.self_sustaining(), vec![true, false]);
    assert_eq!(net.verdict(), Verdict::ClosedCandidate);
}
