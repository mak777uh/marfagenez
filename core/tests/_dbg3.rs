use medium_core::closure_dyn::{BoundaryRepair, Setup, World};

#[test]
fn dbg_ext_payer() {
    let mut s = Setup::empty(1, 2);
    s.env_substrate = vec![200.0]; s.env_inflow = vec![2.0]; s.env_energy = 200.0;
    s.energy_inflow = 2.0; s.uptake = vec![2.0]; s.leak = vec![0.02];
    s.energy_uptake = 2.0; s.integrity_wear = 0.005; s.part_wear = vec![0.0, 0.0];
    s.parts = vec![4.0, 4.0]; s.capacity = vec![4.0, 4.0]; s.critical = vec![true, true];
    let mut rep = BoundaryRepair::new(0.02, 600.0, 0, 1.0).unwrap();
    rep.pays_externally = true;
    s.boundary_repair = Some(rep);
    let mut w = World::new(s).unwrap();
    for t in 0..600 {
        w.step();
        if w.step < 4 || w.step == 60 || w.step == 79 || w.step == 80 || w.step == 81 || w.step == 100 || w.step == 200 || w.step == 300 || w.step == 400 || w.step == 500 || !w.alive() {
            println!("t={} q={:.9} env={:.9} pool={:.9} held={:.6}",
                w.step, w.integrity.get(), w.env_energy.get(), w.energy.get(), w.held[0].get());
        }
        if !w.alive() { println!("DEAD {}", w.step); break; }
    }
}
