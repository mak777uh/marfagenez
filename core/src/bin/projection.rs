//! CLI projection-runner (AUD-T8): life golden-hash как параметрический срез.
//!
//! Запуск: cargo run --release --bin projection -- --slice golden --expect 0xdd4794034c2148e2
//! Без --expect хэш просто печатается (outcome: not applicable).
//! Коды выхода: 0 — passed / not applicable / insensitive; 1 — failed / void;
//! 3 — inconclusive; 2 — плохие аргументы.

use std::process::ExitCode;

use medium_core::projection::{verdict, Slice, GOLDEN_HASH};

fn usage() -> ! {
    eprintln!(
        "usage: projection [--slice golden] [--steps N] [--cells N] [--rich F] [--poor F] \
         [--regrow F] [--pop N] [--energy F] [--move-cost F] [--seed N] [--memory-life N] \
         [--expect 0xHASH]"
    );
    std::process::exit(2);
}

fn main() -> ExitCode {
    let mut slice = Slice::golden();
    let mut expect: Option<u64> = None;
    let mut args = std::env::args().skip(1);
    while let Some(arg) = args.next() {
        let mut val = || args.next().unwrap_or_else(|| usage());
        match arg.as_str() {
            "--slice" => {
                let name = val();
                if name != "golden" {
                    eprintln!("неизвестный срез: {name} (пока только golden)");
                    std::process::exit(2);
                }
            }
            "--steps" => slice.steps = val().parse().unwrap_or_else(|_| usage()),
            "--cells" => slice.cells = val().parse().unwrap_or_else(|_| usage()),
            "--rich" => slice.rich = val().parse().unwrap_or_else(|_| usage()),
            "--poor" => slice.poor = val().parse().unwrap_or_else(|_| usage()),
            "--regrow" => slice.regrow = val().parse().unwrap_or_else(|_| usage()),
            "--pop" => slice.pop = val().parse().unwrap_or_else(|_| usage()),
            "--energy" => slice.energy = val().parse().unwrap_or_else(|_| usage()),
            "--move-cost" => slice.move_cost = val().parse().unwrap_or_else(|_| usage()),
            "--seed" => slice.seed = val().parse().unwrap_or_else(|_| usage()),
            "--memory-life" => slice.memory_life = val().parse().unwrap_or_else(|_| usage()),
            "--expect" => {
                let raw = val();
                let digits = raw.trim_start_matches("0x").trim_start_matches("0X");
                expect = Some(u64::from_str_radix(digits, 16).unwrap_or_else(|_| usage()));
            }
            _ => usage(),
        }
    }

    let (outcome, hash, detail) = verdict(&slice, expect);
    let diff = slice.diff_from_golden().join(",");
    println!(
        "{{\"slice\":\"golden\",\"hash\":\"0x{hash:016x}\",\"golden\":\"0x{GOLDEN_HASH:016x}\",\"expect\":{},\"outcome\":\"{outcome}\",\"diff_from_golden\":\"{diff}\",\"detail\":\"{}\"}}",
        match expect {
            Some(g) => format!("\"0x{g:016x}\""),
            None => "null".to_string(),
        },
        detail.replace('\\', "\\\\").replace('"', "\\\""),
    );
    match outcome {
        "passed" | "not applicable" | "insensitive by construction" => ExitCode::SUCCESS,
        "inconclusive" => ExitCode::from(3),
        _ => ExitCode::from(1),
    }
}
