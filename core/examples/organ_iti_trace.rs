//! Organ-level ITI trace (L-017 / docs/LIT-P5-CANDIDATES.md B.2):
//! M gated Organisms (skin->core, organ.rs semantics) under noisy income.
//! Each organism is one "cell"; its income_t is its local environment E.
//! Writes results/organ-iti/trace-organ-<seed>-<tag>.json in the same
//! frame/sample schema as the cell traces so ITI tooling can be reused.
//!
//! cargo run --release --example organ_iti_trace -- --seed 1 --steps 2000 --orgs 40

use medium_core::organ::{Organism, Part};
use medium_core::Rng;
use std::env;
use std::fs;

fn arg<T: std::str::FromStr>(args: &[String], flag: &str, default: T) -> T {
    let mut i = 0;
    while i < args.len() {
        if args[i] == flag {
            if let Some(v) = args.get(i + 1).and_then(|s| s.parse().ok()) {
                return v;
            }
        }
        i += 1;
    }
    default
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let seed: u64 = arg(&args, "--seed", 1);
    let steps: usize = arg(&args, "--steps", 2000);
    let orgs: usize = arg(&args, "--orgs", 40);
    let noise: f64 = arg(&args, "--noise", 0.30);
    let u_noise: f64 = arg(&args, "--u-noise", 0.0);
    let inc_base: f64 = arg(&args, "--inc-base", 1.0);
    let maint: f64 = arg(&args, "--maint", 0.3);
    let energy0: f64 = arg(&args, "--energy0", 5.0);
    let u_skin: f64 = arg(&args, "--u-skin", 0.010);
    let u_core: f64 = arg(&args, "--u-core", 0.080);
    // --pool shared: one income shock per step for ALL organisms
    // (common food source, lit-115 L-026 condition); independent:
    // per-organism income (default, reproduces lit-109..111 traces).
    let pool_shared: bool = args.iter().any(|a| a == "--pool" && args.get(args.iter().position(|x| x==a).unwrap()+1).map(|s| s=="shared").unwrap_or(false));
    // --couple k: energy diffusion coupling e_i += k*(mean(e)-e_i)
    // after each step (conserving; models a shared energy budget,
    // lit-117 caveat). 0 = independent buffers (default).
    let couple: f64 = arg(&args, "--couple", 0.0);
    let tag = if noise == 0.0 && u_noise == 0.0 { "driven0" } else { "noisy" };
    let mut tag = if pool_shared { format!("{}-sharedpool", tag) } else { tag.to_string() };
    if couple > 0.0 { tag = format!("{}-c{}", tag, couple); }

    // params with margin above q_min=0.2: skin eq ~ u/d = 0.5, gate~0.5,
    // core repair ~0.04 vs decay -> q_core ~0.8. Income 1.0 - maint 0.3.
    let q_min = 0.2;
    let mut organisms: Vec<Organism> = (0..orgs)
        .map(|_| {
            Organism::new(Part::new(1.0, 0.02, 1.0), Part::new(1.0, 0.05, 2.0), q_min, energy0)
        })
        .collect();
    let mut rngs: Vec<Rng> = (0..orgs).map(|i| Rng::indexed(seed, i, medium_core::RngVersion::Xoshiro256PlusPlusV1)).collect();
    let mut pool_rng = Rng::indexed(seed, 9999, medium_core::RngVersion::Xoshiro256PlusPlusV1);

    fs::create_dir_all("../results/organ-iti").ok();
    let path = format!("../results/organ-iti/trace-organ-{}-{}.json", seed, tag);
    let mut out = String::new();
    out.push_str("{\"policy\":\"organ-iti\",\"seed\":");
    out.push_str(&seed.to_string());
    out.push_str(",\"steps\":");
    out.push_str(&steps.to_string());
    out.push_str(",\"frames\":[");

    for step in 0..steps {
        if step > 0 {
            out.push_str(",");
        }
        out.push_str("{\"step\":");
        out.push_str(&step.to_string());
        out.push_str(",\"samples\":[");
        let shared_income = if pool_shared {
            (inc_base + noise * pool_rng.normal()).max(0.0)
        } else {
            f64::NAN
        };
        for (i, o) in organisms.iter_mut().enumerate() {
            if i > 0 {
                out.push_str(",");
            }
            let income = if pool_shared { shared_income } else { (inc_base + noise * rngs[i].normal()).max(0.0) };
            let us = (u_skin * (1.0 + u_noise * rngs[i].normal())).max(0.0);
            let uc = (u_core * (1.0 + u_noise * rngs[i].normal())).max(0.0);
            let gate = o.skin.q.powf(o.link_power.max(0.0)).min(1.0);
            let alive = o.step(us, uc, income, maint);
            out.push_str(&format!(
                "{{\"org\":{},\"q_skin\":{:.6},\"q_core\":{:.6},\"energy\":{:.6},\"gate\":{:.6},\"income\":{:.6},\"alive\":{}}}",
                i, o.skin.q, o.core.q, o.energy, gate, income, alive
            ));
        }
        if couple > 0.0 {
            // conserving energy diffusion: pull each buffer toward the mean
            let alive_e: Vec<f64> = organisms.iter().filter(|o| o.energy.is_finite()).map(|o| o.energy).collect();
            if !alive_e.is_empty() {
                let mean_e = alive_e.iter().sum::<f64>() / alive_e.len() as f64;
                for o in organisms.iter_mut() {
                    o.energy += couple * (mean_e - o.energy);
                }
            }
        }
        out.push_str("]}");
    }
    out.push_str("]}");
    fs::write(&path, out).expect("write trace");
    println!("wrote {}", path);
}
