import io

p = "core/tests/policy_select.rs"
s = io.open(p, encoding="utf-8").read()

anchor = """    for k in 0..5 {
        let (m, lo, hi, se) = final_share(runs, k);
        let (bm, _, _, bse) = breeder_share(runs, k);
"""
assert s.count(anchor) == 1, s.count(anchor)

traj = """    // The drift the naryad asks for: the mean share of each policy at every checkpoint,
    // in the order {NAMES:?}. A composition that never moves and one that saturates look the
    // same at the last step only, so the trajectory is printed, not just the end.
    for (c, step) in CHECKPOINTS.iter().enumerate() {
        let mut row = [0.0f64; 5];
        let mut n = 0.0;
        for r in runs.iter() {
            if let Some(s) = r.shares.get(c) {
                for (k, v) in s.iter().enumerate() {
                    row[k] += v;
                }
                n += 1.0;
            }
        }
        if n > 0.0 {
            let cells: Vec<String> = row.iter().map(|v| format!("{:.3}", v / n)).collect();
            println!("[{label}] step {step:<3} {}", cells.join(" "));
        }
    }
"""
s = s.replace(anchor, traj + anchor)
s = s.replace('// in the order {NAMES:?}.', '// in `NAMES` order (Stay, Random, Remember, Memory, Sighted).')
io.open(p, "w", encoding="utf-8").write(s)
print("trajectory print added")
