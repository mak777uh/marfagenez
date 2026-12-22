//! S3-мост (RAF-DET): движок в трёх точках цены — жизнь/смерть на ОДНОЙ сети.
//!
//! Экспорт сети (`tools/net_export.py`, `results/cot-bridge/nets/cot-world.json`)
//! выносит из мира ТОЛЬКО структуру: носитель объявлен в самом JSON (виды, а не
//! пулы; притоки/стоки; repair со стехиометрией; катализаторов нет; кинетика,
//! цена и правило живости не переносятся). Следствие носителя: сеть при любой
//! цене P одна и та же — структурный детектор (`checks/organization.py`,
//! COT Definition 2/4/5) обязан отвечать «организация» при P = 300, 500, 600.
//!
//! Динамика — не структура: порог цены границы P* = 400 заморожен в
//! `docs/FINDING-CW2-BOUNDARY-THRESHOLD.md` (0.005·P < 2.0 ⇔ P < 400; мир
//! `pays_from_flow`, `initial_energy = 0`). Здесь он прогоняется в тех же
//! точках: P = 300 — жива весь горизонт; P = 500, 600 — смерть на шаге 1
//! (обрыв, а не спад: пул пуст в конце шага; целость 1 − w + 2/P:
//! только при P = 400 восстановлена полностью — «умирает целым»
//! относилось к порогу, не к любой цене выше).
//!
//! Заморожено до прогона (из FINDING, тест `closure_boundary` 6/6 — прогон
//! ниже повторяет его в точках моста). Тест ПЕЧАТАЕТ JSON-вердикты — запись
//! прогона (PROTOCOL: артефакты не пишутся молча); `checks/net_diff.py`
//! сверяет эти числа с детектором и выводит фразу моста.

use medium_core::closure_dyn::{BoundaryRepair, Setup, World};

const WEAR: f64 = 0.005;
const INCOME: f64 = 2.0;
const HORIZON: usize = 500;

fn world(price: f64) -> World {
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
    let mut rep = BoundaryRepair::new(0.02, price, 0, 1.0).expect("valid");
    rep.pays_from_flow = true;
    s.boundary_repair = Some(rep);
    World::new(s).expect("consistent setup")
}

/// Вердикт движка в одной точке цены: жив или мёртв (и когда).
/// Печатается строкой — запись прогона (PROTOCOL: печатная запись).
fn verdict(w: &mut World) -> String {
    for _ in 0..HORIZON {
        w.step();
        if !w.alive() {
            return format!("{{\"alive\": false, \"death_step\": {}}}", w.step);
        }
    }
    "{\"alive\": true, \"death_step\": null}".to_string()
}

#[test]
fn cot_bridge_engine_verdicts_on_one_net() {
    let mut w = world(300.0);
    let v = verdict(&mut w);
    assert_eq!(v, "{\"alive\": true, \"death_step\": null}",
        "P=300 must live the whole horizon (P* = 400)");
    assert!(w.integrity.get() >= 0.999, "integrity must hold at P=300");

    for price in [500.0_f64, 600.0] {
        let mut w = world(price);
        let v = verdict(&mut w);
        assert_eq!(v, format!("{{\"alive\": false, \"death_step\": 1}}"),
            "P={price}: the death is a cliff at step 1, not a slope");
        // Integrity after the cliff: 1 − wear + dq with dq = flow/price
        // (2.0/price): 500 → 0.999, 600 → 0.9983̄. The world dies ALIVE-but-empty
        // (the viability rule), NOT "whole": only at P = 400 is the boundary
        // fully restored (dq = 0.005 = wear).
        let want_q = 1.0 - WEAR + INCOME / price;
        assert!((w.integrity.get() - want_q).abs() <= 1e-12,
            "P={price}: integrity {} vs frozen {}", w.integrity.get(), want_q);
    }

    // Запись прогона: печатная, не файл (PROTOCOL: артефакт не пишется молча).
    println!("cot-bridge engine verdicts: \"300\": alive@500, \"500\": dead@1, \"600\": dead@1; \
              net (results/cot-bridge/nets/cot-world.json) is identical at all three prices — \
              structure says organization at any price, dynamics says P* = 400");
}
