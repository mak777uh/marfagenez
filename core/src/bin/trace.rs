//! # `trace` binary
//!
//! Runs the cycle with each policy and writes a JSON trace to `results/`.
//!
//! ```bash
//! cargo run --release --bin trace -- --policy remember --steps 500 --every 10
//! ```
//!
//! The output goes to `results/<policy>/trace-<timestamp>.json`.
//!
//! ## Why a binary and not a test
//!
//! A test asserts something. This **records** — it has no expectation, only a
//! description. That is Krishnamurti's P204: watch without judging.

use std::fs;
use std::path::PathBuf;

use medium_core::field::Field;
use medium_core::life::{Life, Policy};
use medium_core::organism::{LookOrder, ShareProtocol, TieBreak, World};
use medium_core::trace::record;

/// Parses the value that follows `--flag`, refusing to fall back to a default.
///
/// `args.get(i).and_then(|s| s.parse().ok()).unwrap_or(default)` turns a typo
/// into a silently different experiment: `--steps 50O` (letter O) runs the
/// default 500 steps and the trace says nothing about it. The default is only
/// for a flag that was not given at all; a flag that was given and cannot be
/// parsed is an error.
fn number<T: std::str::FromStr>(args: &[String], i: usize, flag: &str) -> T {
    match args.get(i) {
        None => {
            eprintln!("refusing to run: {} needs a value", flag);
            std::process::exit(2);
        }
        Some(raw) => match raw.parse::<T>() {
            Ok(v) => v,
            Err(_) => {
                eprintln!(
                    "refusing to run: {} {:?} is not a number.\n             Leave the flag out to get the default.",
                    flag, raw
                );
                std::process::exit(2);
            }
        },
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mut policy = Policy::Remember;
    let mut steps = 500usize;
    let mut every = 10usize;
    let mut seed = 20250101u64;
    let mut n = 40usize;
    let mut cells = 40usize;
    let mut capacity = 10.0f64;
    let mut energy_leak = 0.0f64;
    let mut damage_rate = 0.02f64;
    let mut income = 0.8f64;
    let mut maintenance = 0.6f64;
    let mut repair_cost = 1.5f64;
    let mut move_cost = 0.1f64;
    let mut energy = 5.0f64;
    let mut field_kind = "alternating".to_string();
    let mut memory_life = 300usize;
    let mut shift = 0.0f64;
    let mut rich = 2.0f64;
    let mut poor = 0.2f64;
    // Whether the level was chosen or left at the default. A uniform
    // field built from defaults is a field nobody asked for.
    let mut rich_set = false;
    let mut poor_set = false;
    let mut regrow = 0.8f64;
    let mut read_budget: usize = 0;
    // What one neighbour read costs. `0.0` is free reading and is the default
    // for the same reason the birth switch is: a recorded run was free, so a
    // zero has to reproduce it bit for bit. See `World::read_cost`.
    let mut read_cost = 0.0f64;
    // Steps between two samples for `--policy memory`; `1` is every step and
    // is the default, so every recorded run keeps its dynamics.
    let mut read_period = 1usize;
    // The exit rule declared in `docs/FINDING-161.md`. Off by default: the
    // historical schedule is what every recorded run used.
    let mut look_on_shortfall = false;
    let mut feed = false;
    let mut share = "sequential".to_string();
    // The tie-break is a parameter of the world, not a detail of the code:
    // on a uniform field every comparison ties, so this alone decides which
    // way the population walks. Default `left` reproduces every run recorded
    // before the parameter existed.
    let mut tiebreak = "left".to_string();
    // Whether a `Memory` organism reads its cell before or after it eats. Two
    // different models of perception, and the default is the historical one so
    // that no committed number moves. See `LookOrder` in `organism.rs`.
    let mut look_order = "look-then-eat".to_string();
    // Births, off by default. `max_population = 0` is the switch; the
    // threshold is `INFINITY` as a second, independent "never". The pair keeps
    // every recorded hash where it is, which is why the defaults are stated
    // here and not left to a `..Default::default()`.
    let mut birth_threshold = f64::INFINITY;
    let mut birth_cost = 0.0f64;
    let mut max_population = 0usize;
    // Even is the default. A random layout is a variable nobody wrote down:
    // EXP-87 read a random placement as an even one and spent three runs on
    // it (docs/FINDING-087). A question about cells needs to know which cell
    // each organism is on, so the default must be the one the docstring says.
    let mut even = true;
    let mut start_cells: Option<Vec<usize>> = None;
    // Where the trace goes. The default used to be `results/<policy>/` with a
    // millisecond stamp, which made every run a new file and never removed
    // one: 30 GB of traces accumulated under `core/results/` by 2026-11-13.
    // A trace is an artifact, not a record (PROTOCOL.md). The record of a run
    // is its printed hash. So the default is now to print and not write;
    // `--out PATH` writes one file where you ask, `--out -` writes to stdout.
    let mut out: Option<String> = None;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--policy" => {
                i += 1;
                policy = match args.get(i).map(|s| s.as_str()) {
                    Some("stay") => Policy::Stay,
                    Some("random") => Policy::Random,
                    Some("remember") => Policy::Remember,
                    Some("memory") => Policy::Memory,
                    Some("sighted") => Policy::Sighted,
                    other => {
                        eprintln!("unknown policy: {:?}", other);
                        std::process::exit(2);
                    }
                };
            }
            "--steps" => {
                i += 1;
                steps = number::<usize>(&args, i, "--steps");
            }
            "--every" => {
                i += 1;
                every = number::<usize>(&args, i, "--every");
            }
            "--seed" => {
                i += 1;
                seed = number::<u64>(&args, i, "--seed");
            }
            "--n" => {
                i += 1;
                n = number::<usize>(&args, i, "--n");
            }
            "--cells" => {
                i += 1;
                cells = number::<usize>(&args, i, "--cells");
            }
            "--energy-leak" => {
                i += 1;
                energy_leak = number::<f64>(&args, i, "--energy-leak");
            }
            "--capacity" => {
                i += 1;
                capacity = number::<f64>(&args, i, "--capacity");
            }
            "--damage-rate" => {
                i += 1;
                damage_rate = number::<f64>(&args, i, "--damage-rate");
            }
            "--income" => {
                i += 1;
                income = number::<f64>(&args, i, "--income");
            }
            "--maintenance" => {
                i += 1;
                maintenance = number::<f64>(&args, i, "--maintenance");
            }
            "--repair-cost" => {
                i += 1;
                repair_cost = number::<f64>(&args, i, "--repair-cost");
            }
            "--move-cost" => {
                i += 1;
                move_cost = number::<f64>(&args, i, "--move-cost");
            }
            "--energy" => {
                i += 1;
                energy = number::<f64>(&args, i, "--energy");
            }
            "--field" => {
                i += 1;
                field_kind = args.get(i).cloned().unwrap_or(field_kind);
            }
            "--memory-life" => {
                i += 1;
                memory_life = number::<usize>(&args, i, "--memory-life");
            }
            "--tiebreak" => {
                i += 1;
                match args.get(i).map(|s| s.as_str()) {
                    Some("left") | Some("right") | Some("random") => {
                        tiebreak = args[i].clone();
                    }
                    other => {
                        eprintln!(
                            "refusing to run: --tiebreak {:?} is not a tie-break.\n             Use --tiebreak left (ties go left, the default),\n             --tiebreak right (the mirror, kept to check `left` against a drift\n             the other way) or --tiebreak random (drawn from the stream).",
                            other.unwrap_or("")
                        );
                        std::process::exit(2);
                    }
                }
            }
            "--look-order" => {
                i += 1;
                match args.get(i).map(|s| s.as_str()) {
                    Some("look-then-eat") | Some("eat-then-look") => {
                        look_order = args[i].clone();
                    }
                    other => {
                        eprintln!(
                            "refusing to run: --look-order {:?} is not a look order.\n             Use --look-order look-then-eat (read the cell, then eat from it;\n             the default and the historical behaviour) or --look-order eat-then-look\n             (eat, then read what is left).",
                            other.unwrap_or("")
                        );
                        std::process::exit(2);
                    }
                }
            }
            "--birth-threshold" => {
                i += 1;
                birth_threshold = number::<f64>(&args, i, "--birth-threshold");
            }
            "--birth-cost" => {
                i += 1;
                birth_cost = number::<f64>(&args, i, "--birth-cost");
            }
            "--max-population" => {
                i += 1;
                max_population = number::<usize>(&args, i, "--max-population");
            }
            "--shift" => {
                i += 1;
                shift = number::<f64>(&args, i, "--shift");
            }
            "--rich" => {
                i += 1;
                rich = number::<f64>(&args, i, "--rich");
                rich_set = true;
            }
            "--poor" => {
                i += 1;
                poor = number::<f64>(&args, i, "--poor");
                poor_set = true;
            }
            "--feed" => {
                feed = true;
            }
            "--layout" => {
                i += 1;
                match args.get(i).map(|s| s.as_str()) {
                    Some("even") => even = true,
                    Some("random") => even = false,
                    other => {
                        eprintln!(
                            "refusing to run: --layout {:?} is not a layout.\n             Use --layout even (organism i on cell i % cells, the default)\n             or --layout random (each organism on a cell drawn from the seed).",
                            other.unwrap_or("")
                        );
                        std::process::exit(2);
                    }
                }
            }
            "--start-cell" => {
                i += 1;
                let raw = args.get(i).map(|s| s.as_str()).unwrap_or("");
                let mut v = Vec::new();
                for part in raw.split(',') {
                    let part = part.trim();
                    if part.is_empty() {
                        continue;
                    }
                    match part.parse::<usize>() {
                        Ok(c) => v.push(c),
                        Err(_) => {
                            eprintln!(
                                "refusing to run: --start-cell {} is not a list of cell indices.\n             Pass e.g. --start-cell 0,2 to put organism 0 on cell 0 and\n             organism 1 on cell 2. The list must have exactly --n entries.",
                                raw
                            );
                            std::process::exit(2);
                        }
                    }
                }
                start_cells = Some(v);
            }
            "--share" => {
                i += 1;
                share = args.get(i).cloned().unwrap_or(share);
            }
            "--out" => {
                i += 1;
                match args.get(i) {
                    Some(p) => out = Some(p.clone()),
                    None => {
                        eprintln!("refusing to run: --out needs a path (or - for stdout)");
                        std::process::exit(2);
                    }
                }
            }
            "--no-write" => {
                out = None;
            }
            "--read-budget" => {
                i += 1;
                read_budget = number::<usize>(&args, i, "--read-budget");
            }
            "--read-cost" => {
                i += 1;
                read_cost = number::<f64>(&args, i, "--read-cost");
            }
            "--read-period" => {
                i += 1;
                read_period = number::<usize>(&args, i, "--read-period");
            }
            "--look-on-shortfall" => {
                look_on_shortfall = true;
            }
            "--regrow" => {
                i += 1;
                regrow = number::<f64>(&args, i, "--regrow");
            }
            "--help" | "-h" => {
                println!("usage: trace [--policy stay|random|remember|memory|sighted] [--steps N] [--every K] [--seed S] [--n N] [--cells C]");
                println!("             [--capacity X] [--damage-rate X] [--income X] [--maintenance X] [--energy-leak X]");
                println!("             [--repair-cost X] [--move-cost X] [--energy X]");
                println!("             [--field alternating|gradient|uniform|moving] [--memory-life N] [--shift X]");
                println!("             [--rich X] [--poor X] [--regrow X] [--layout even] [--start-cell 0,2]");
                println!("             [--read-budget N]  cells the organism may read per step without eating");
        println!("             [--read-cost X]    energy paid per neighbour read (default 0 = free)");
        println!("             [--read-period N]  for --policy memory: look every N steps (default 1)");
        println!("             [--look-on-shortfall]  memory looks out of turn when the cell underfoot cannot pay");
                println!("             [--birth-threshold X] [--birth-cost X] [--max-population N]  births (off unless --max-population > 0)");
                println!("             [--out PATH]  write the trace here (- for stdout). Default: do not write.");
                return;
            }
            other => {
                eprintln!("unknown argument: {}", other);
                std::process::exit(2);
            }
        }
        i += 1;
    }

    let world = World {
        income,
        maintenance_cost: maintenance,
        energy_leak,
        repair_cost,
        damage_rate,
        capacity,
        read_budget,
        read_cost,
        read_period,
        look_on_shortfall,
        share: match share.as_str() {
            "sequential" => ShareProtocol::Sequential,
            "proportional" => ShareProtocol::Proportional,
            other => {
                eprintln!("unknown --share {other}: use sequential or proportional");
                std::process::exit(2);
            }
        },
        tiebreak: match tiebreak.as_str() {
            "left" => TieBreak::Left,
            "right" => TieBreak::Right,
            _ => TieBreak::Random,
        },
        look_order: match look_order.as_str() {
            "eat-then-look" => LookOrder::EatThenLook,
            _ => LookOrder::LookThenEat,
        },
        birth_threshold,
        birth_cost,
        max_population,
    };
    let field = match field_kind.as_str() {
        "alternating" => Field::alternating(cells, rich, poor, regrow),
        "gradient" => Field::gradient(cells, poor, rich, regrow),
        "uniform" => Field::new(cells, (rich + poor) / 2.0, regrow),
        "moving" => Field::moving(cells, rich, poor, regrow, if shift > 0.0 { shift } else { 1.0 }),
        other => {
            eprintln!("unknown field: {} (expected alternating, gradient, uniform)", other);
            std::process::exit(2);
        }
    };
    let field = match field {
        Some(f) => f,
        None => {
            eprintln!("cannot build the field");
            std::process::exit(1);
        }
    };
    // A field that is asked to be uneven but is built from equal levels is not
    // uneven. `uniform` is `(rich + poor) / 2`, so `--rich 2 --poor 2` makes
    // `alternating`, `gradient` and `uniform` the same constant field, with the
    // same dynamics hash. EXP-31 measured a gradient arm that was a flat field
    // for exactly this reason.
    if rich == poor && (field_kind == "alternating" || field_kind == "gradient") {
        eprintln!(
            "refusing to run: --field {} with --rich {} == --poor {} is a flat field.\n             uniform is built as (rich + poor) / 2, so all three kinds coincide\n             and the uneven arm measures nothing. Give the two levels different\n             values, e.g. --rich 2.4 --poor 1.6, or pass --field uniform if a\n             flat field is what you mean.",
            field_kind, rich, poor
        );
        std::process::exit(2);
    }
    // A uniform field is `(rich + poor) / 2`, so leaving both at their defaults
    // builds a field at a level nobody chose -- and it does so silently. The
    // defaults are `rich 2.0`, `poor 0.2`, so the level is 1.1, not the 2.0 a
    // reader of the command line would assume. A run at `M = 1.1` with
    // `income 1.2` saturates at `M*r = 0.88` and reports a capacity of 40 with
    // a surplus of 2 that looks like a rotation and is really a different
    // world. See `docs/FINDING-the-surplus-was-a-field-built-at-the-wrong-level.md`.
    if field_kind == "uniform" && !(rich_set && poor_set) {
        eprintln!(
            "refusing to run: --field uniform without both --rich and --poor.\n             uniform is built as (rich + poor) / 2, so an unset one falls\n             back to its default and the level becomes one nobody chose.\n             The defaults are\n             rich 2.0, poor 0.2, so this would build a field at M = 1.10 --\n             a level nobody chose. Pass the level you mean, e.g.\n             --rich 2.4 --poor 1.6 for M = 2.0."
        );
        std::process::exit(2);
    }
    // A sighted policy with a read budget of zero cannot see. It does not error
    // and it does not warn: `best > here` is never true, so it silently becomes
    // `Stay`. EXP-26 measured that default for months and called it a law.
    if matches!(policy, Policy::Sighted) && read_budget == 0 {
        eprintln!(
            "refusing to run: --policy sighted with --read-budget 0 is not sighted.\n             A budget of zero reads neither neighbour, so the policy degenerates to
             stay without any error. Pass --read-budget 3 (underfoot + both
             neighbours) or choose --policy stay if standing still is what you mean."
        );
        std::process::exit(2);
    }

    // `--start-cell` is the only way to ask a question about a particular
    // cell: `spawn` places organisms at random and `spawn_even` puts organism
    // `i` on cell `i % cells`, so without it a placement arm silently becomes
    // the even arm (EXP-83 D, EXP-84).
    if let Some(ref sc) = start_cells {
        if sc.len() != n {
            eprintln!(
                "refusing to run: --start-cell has {} entries but --n is {}.\n             One index per organism, e.g. --n 2 --start-cell 0,2.",
                sc.len(),
                n
            );
            std::process::exit(2);
        }
        let cells_now = field.cells();
        for (i, c) in sc.iter().enumerate() {
            if *c >= cells_now {
                eprintln!(
                    "refusing to run: --start-cell puts organism {} on cell {} but the field has {} cells (0..{}).",
                    i,
                    c,
                    cells_now,
                    cells_now - 1
                );
                std::process::exit(2);
            }
        }
    }

    let spawned = if let Some(ref sc) = start_cells {
        Life::spawn_at(world, field, sc, energy, move_cost, policy, seed, memory_life)
    } else if even {
        Life::spawn_even(world, field, n, energy, move_cost, policy, seed, memory_life)
    } else {
        Life::spawn(world, field, n, energy, move_cost, policy, seed, memory_life)
    };
    let mut life = match spawned {
        Some(l) => l,
        None => {
            eprintln!("cannot build the cycle");
            std::process::exit(1);
        }
    };

    if feed {
        life.feed = true;
    }
    let trace = record(&mut life, steps, every);

    let name = match policy {
        Policy::Stay => "stay",
        Policy::Random => "random",
        Policy::Remember => "remember",
        Policy::Memory => "memory",
        Policy::Sighted => "sighted",
    };
    // Write only where asked. The old behaviour chose a path itself, under
    // `results/<policy>/trace-<policy>-<ms>.json`, and nothing ever removed
    // one of those files: by 2026-11-13 there were 1792 of them and 30 GB
    // under `core/results/`. Every `ls`, `grep` and `git status` over the
    // tree then walked 30 GB, which is what made the machine crawl.
    //
    // A trace is reproducible from the printed hash and the arguments, so it
    // is an artifact, not a record (PROTOCOL.md). The default is to print and
    // not write. `--out PATH` writes exactly one file where you say.
    if let Some(dest) = out.as_deref() {
        let json = trace.to_json();
        if dest == "-" {
            println!("{}", json);
        } else {
            let path = PathBuf::from(dest);
            if let Some(parent) = path.parent() {
                if !parent.as_os_str().is_empty() {
                    if let Err(e) = fs::create_dir_all(parent) {
                        eprintln!("cannot create {}: {}", parent.display(), e);
                        std::process::exit(1);
                    }
                }
            }
            if let Err(e) = fs::write(&path, json) {
                eprintln!("cannot write {}: {}", path.display(), e);
                std::process::exit(1);
            }
            eprintln!("wrote {}", path.display());
        }
    }

    println!("policy:   {}", name);
    println!("capacity: {}", capacity);
    println!("leak:     {}", energy_leak);
    println!("damage:   {}", damage_rate);
    println!("field:    {}", field_kind);
    println!("memlife:  {}", memory_life);
    println!("shift:    {}", shift);
    println!("rich:     {}", rich);
    println!("poor:     {}", poor);
    println!("regrow:   {}", regrow);
    // What the organisms could see. Two runs with the same policy and seed
    // but different budgets are different experiments, and the header used
    // to say nothing about it.
    println!("reads:    {}", read_budget);
    // The price of a read. Zero means free, which is what every run recorded
    // before the parameter existed paid; a priced run is a different world and
    // the header has to say so.
    println!("readcost: {}", read_cost);
    // How often a `Memory` organism looks. One is every step, which is what
    // every run recorded before the parameter existed did.
    println!("readperiod: {}", read_period);
    println!("shortfall: {}", look_on_shortfall);
    println!("feed:     {}", feed);
    println!("share:    {}", share);
    println!("steps:    {}", steps);
    println!("frames:   {}", trace.frames.len());
    println!("hash:     {:016x}", trace.hash);
    match out.as_deref() {
        Some("-") => println!("written:  stdout"),
        Some(dest) => println!("written:  {}", dest),
        None => println!("written:  nothing (pass --out PATH to save the trace)"),
    }
}
