//! Build script: compile the Lean bridge to C and link it.
//!
//! The bridge (`core/src/bridge.rs`) calls functions exported from `laws/FFI.lean`.
//! This script:
//!
//! 1. finds the Lean toolchain (via `lean` on PATH, or `~/.elan/bin/lean`);
//! 2. runs `lean -c FFI.c FFI.lean` in `laws/`;
//! 3. compiles `FFI.c` with `gcc`, linking `libleanshared`;
//! 4. tells Cargo to link the result.
//!
//! If Lean or `gcc` is missing, it compiles a **stub** that returns zeros, so the
//! crate still builds. `bridge::available()` then reports `false`, and the bridge
//! tests are skipped rather than failed.
//!
//! This is deliberate: a missing toolchain is a **skip**, not a failure. A test that
//! fails because a tool is absent teaches nothing about the code.

use std::env;
use std::path::{Path, PathBuf};
use std::process::Command;

fn main() {
    println!("cargo:rerun-if-changed=../laws/Legacy/FFI.lean");
    println!("cargo:rerun-if-changed=build.rs");
    // These values decide whether we compile the real Lean bridge or the dev stub.
    // Cargo must rerun build.rs when a caller switches between stub and strict mode.
    println!("cargo:rerun-if-env-changed=MARFA_LEAN_STRICT");
    println!("cargo:rerun-if-env-changed=PATH");
    println!("cargo:rerun-if-env-changed=HOME");

    let out_dir = PathBuf::from(env::var("OUT_DIR").expect("OUT_DIR"));
    let laws_dir = Path::new("../laws/Legacy");

    let lean = match find_lean() {
        Some(p) => p,
        None => {
            println!("cargo:warning=Lean not found — building the bridge stub");
            write_stub(&out_dir);
            return;
        }
    };

    // Find the toolchain root. `lean` may be a bare name on PATH, so resolve it
    // through `which` first.
    let lean_path = if lean.is_absolute() {
        lean.clone()
    } else {
        match Command::new("which").arg("lean").output() {
            Ok(o) if o.status.success() => {
                PathBuf::from(String::from_utf8_lossy(&o.stdout).trim().to_string())
            }
            _ => {
                println!("cargo:warning=cannot resolve lean on PATH — building the stub");
                write_stub(&out_dir);
                return;
            }
        }
    };
    // `lean` in `.elan/bin` is a hard link into a toolchain, not a symlink, so its
    // path says nothing about the toolchain. Find the toolchain that actually has
    // `include/lean/lean.h` and `lib/lean/libleanshared.so`.
    let toolchain = match find_toolchain(&lean_path) {
        Some(p) => p,
        None => {
            println!(
                "cargo:warning=cannot locate a Lean toolchain with headers — building the stub"
            );
            write_stub(&out_dir);
            return;
        }
    };
    let lib_dir = toolchain.join("lib").join("lean");
    let inc_dir = toolchain.join("include");

    // 1. Lean -> C
    let c_file = out_dir.join("FFI.c");
    let lean_out = Command::new(&lean)
        .args(["-c"])
        .arg(&c_file)
        .arg("FFI.lean")
        .current_dir(laws_dir)
        .output();

    match lean_out {
        Ok(o) if o.status.success() => {}
        Ok(o) => {
            println!(
                "cargo:warning=lean -c failed — building the stub: {}",
                String::from_utf8_lossy(&o.stderr)
            );
            write_stub(&out_dir);
            return;
        }
        Err(e) => {
            println!("cargo:warning=cannot run lean ({}) — building the stub", e);
            write_stub(&out_dir);
            return;
        }
    }

    // 2. C -> object
    let obj = out_dir.join("FFI.o");
    let gcc_out = Command::new("gcc")
        .args(["-c", "-O2", "-fPIC"])
        .arg(&c_file)
        .arg("-o")
        .arg(&obj)
        .arg(format!("-I{}", inc_dir.display()))
        .output();

    match gcc_out {
        Ok(o) if o.status.success() => {}
        Ok(o) => {
            println!(
                "cargo:warning=gcc failed — building the stub: {}",
                String::from_utf8_lossy(&o.stderr)
            );
            write_stub(&out_dir);
            return;
        }
        Err(e) => {
            println!("cargo:warning=cannot run gcc ({}) — building the stub", e);
            write_stub(&out_dir);
            return;
        }
    }

    // 2b. Append a constructor that initialises the Lean runtime before `main`.
    //
    // The C experiments showed that `lean_initialize` must run in the main thread
    // before any other thread calls into Lean. Rust's test harness runs every test in
    // its own thread, so initialising lazily inside the first call is too late: the
    // runtime aborts with "failed to initiate panic".
    //
    // A constructor runs before `main`, in the main thread, which is exactly right.
    let mut generated_c = std::fs::read_to_string(&c_file)
        .unwrap_or_else(|e| panic!("cannot read generated Lean C file {}: {e}", c_file.display()));
    if generated_c.contains("marfa_lean_boot") {
        panic!("generated Lean C file unexpectedly already contains marfa_lean_boot");
    }
    generated_c.push_str(
        "\n/* Initialise the Lean runtime before main, in the main thread. */\n\
         #include <lean/lean.h>\n\
         extern void lean_initialize(void);\n\
         extern void lean_io_mark_end_initialization(void);\n\
         extern void lean_init_task_manager(void);\n\
         extern lean_object* initialize_Std(uint8_t builtin);\n\
         __attribute__((constructor))\n\
         static void marfa_lean_boot(void) {\n\
             lean_initialize();\n\
             lean_io_mark_end_initialization();\n\
             lean_init_task_manager();\n\
             /* Initialise the module's global constants. Without this the\n\
                runtime is up but marfa_reaction_time and friends are null. */\n\
             lean_object* res = initialize_Std(1);\n\
             if (!lean_io_result_is_ok(res)) {\n\
                 lean_io_result_show_error(res);\n\
             }\n\
             lean_dec_ref(res);\n\
         }\n",
    );
    std::fs::write(&c_file, generated_c)
        .unwrap_or_else(|e| panic!("cannot write Lean runtime constructor to {}: {e}", c_file.display()));

    // Recompile C with the constructor appended.
    let gcc_out2 = Command::new("gcc")
        .args(["-c", "-O2", "-fPIC"])
        .arg(&c_file)
        .arg("-o")
        .arg(&obj)
        .arg(format!("-I{}", inc_dir.display()))
        .output();
    match gcc_out2 {
        Ok(o) if o.status.success() => {}
        Ok(o) => panic!(
            "gcc (with constructor) failed (exit {}): {}",
            o.status,
            String::from_utf8_lossy(&o.stderr)
        ),
        Err(e) => panic!("cannot run gcc (with constructor): {e}"),
    }

    // 3. Link
    println!("cargo:rustc-link-search=native={}", out_dir.display());
    println!("cargo:rustc-link-search=native={}", lib_dir.display());
    println!("cargo:rustc-link-lib=dylib=leanshared");
    println!("cargo:rustc-link-arg=-Wl,-rpath,{}", lib_dir.display());

    // Link the object **directly**, not through an archive.
    //
    // `ar` drops the `.init_array` section, which is where the Lean runtime
    // constructor lives. Without it the runtime is never initialised and the first
    // call from a test thread aborts. Passing the object path as a link argument
    // keeps the section.
    println!("cargo:rustc-link-arg={}", obj.display());
    // Cargo 1.85 (gate pins, hosted CI) does not forward `rustc-link-lib` from a
    // build script to the package's own targets, while the nightly toolchain does
    // (that asymmetry made fresh pins fail to link `marfa_lean_boot`). `link-arg`
    // reaches the final link command in every cargo checked. It must come AFTER
    // the FFI object: with `-Wl,--as-needed` a shared library listed before the
    // object that needs it would be dropped as unused.
    println!("cargo:rustc-link-arg=-lleanshared");
}

/// Finds a Lean toolchain directory that has both the headers and the shared library.
///
/// Looks in `<lean_dir>/../toolchains/*`, then in `~/.elan/toolchains/*`, and returns
/// the first that has `include/lean/lean.h` and `lib/lean/libleanshared.so`.
fn find_toolchain(lean_path: &Path) -> Option<PathBuf> {
    // Prefer the prefix reported by the exact Lean executable selected above.
    // This avoids accidentally pairing Lean with headers from another elan toolchain.
    if let Ok(output) = Command::new(lean_path).arg("--print-prefix").output() {
        if output.status.success() {
            let prefix = String::from_utf8_lossy(&output.stdout).trim().to_owned();
            if !prefix.is_empty() {
                let candidate = PathBuf::from(prefix);
                if has_lean_runtime(&candidate) {
                    return Some(candidate);
                }
            }
        }
    }

    // Older Lean executables may not support --print-prefix. Keep the scan
    // fallback, but sort both roots and entries so selection is reproducible.
    let mut roots: Vec<PathBuf> = Vec::new();
    if let Some(bin) = lean_path.parent() {
        if let Some(elan) = bin.parent() {
            roots.push(elan.join("toolchains"));
        }
    }
    if let Ok(home) = env::var("HOME") {
        roots.push(PathBuf::from(home).join(".elan/toolchains"));
    }
    roots.sort();
    roots.dedup();

    for root in roots {
        let mut entries: Vec<PathBuf> = match std::fs::read_dir(&root) {
            Ok(entries) => entries.flatten().map(|entry| entry.path()).collect(),
            Err(_) => continue,
        };
        entries.sort();
        if let Some(candidate) = entries.into_iter().find(|path| has_lean_runtime(path)) {
            return Some(candidate);
        }
    }
    None
}

fn has_lean_runtime(root: &Path) -> bool {
    root.join("include/lean/lean.h").is_file()
        && root.join("lib/lean/libleanshared.so").is_file()
}

/// Finds `lean`, either on PATH or in the elan home.
fn find_lean() -> Option<PathBuf> {
    if let Ok(out) = Command::new("lean").arg("--version").output() {
        if out.status.success() {
            return Some(PathBuf::from("lean"));
        }
    }
    let home = env::var("HOME").ok()?;
    let candidate = PathBuf::from(home).join(".elan/bin/lean");
    if candidate.exists() {
        return Some(candidate);
    }
    None
}

/// Writes a stub C file whose functions return zeros.
///
/// The crate then builds, and `bridge::available()` reports `false`.
fn write_stub(out_dir: &Path) {
    // The fallback remains useful for ordinary development builds, but a gate
    // must never pass while silently replacing the real Lean bridge with zeros.
    if env::var("MARFA_LEAN_STRICT").map(|value| value == "1").unwrap_or(false) {
        panic!("MARFA_LEAN_STRICT=1: Lean FFI stub fallback is forbidden");
    }

    // Every symbol that `bridge.rs` declares must be defined here, or the crate
    // fails to link when Lean is absent. That failure is not a skip: it is a
    // broken build on any machine without a Lean toolchain, which is exactly the
    // machine the stub exists for. `checks/stub_covers_bridge.py` guards the list.
    let stub = r#"
#include <stdint.h>

/* The five laws that `FFI.lean` exports. */
uint64_t marfa_saturation(uint64_t a, uint64_t b) { (void)a; (void)b; return 0; }
uint64_t marfa_fraction_pct(uint64_t a, uint64_t b) { (void)a; (void)b; return 0; }
uint64_t marfa_fill_time(uint64_t a, uint64_t b) { (void)a; (void)b; return 0; }
uint8_t  marfa_race_lost(uint64_t a, uint64_t b) { (void)a; (void)b; return 0; }
uint64_t marfa_fold_shifted(uint64_t a, uint64_t b) { (void)a; (void)b; return 0; }

/* Reaction law. */
uint8_t  marfa_reaction_changes(uint64_t gain, uint64_t reaction) { (void)gain; (void)reaction; return 0; }
uint8_t  marfa_zero_gain_keeps(uint64_t gain) { (void)gain; return 0; }

/* Time law. */
uint64_t marfa_distance_to_wall(uint64_t b, uint64_t spread) { (void)b; (void)spread; return 0; }
uint64_t marfa_time_to_narrow(uint64_t b, uint64_t spread, uint64_t mu) { (void)b; (void)spread; (void)mu; return 0; }
uint64_t marfa_naive_time(uint64_t b, uint64_t mu) { (void)b; (void)mu; return 0; }
uint8_t  marfa_sooner_than_naive(uint64_t b, uint64_t spread, uint64_t mu) { (void)b; (void)spread; (void)mu; return 0; }

/* Tilt law. */
uint64_t marfa_tilt_num(uint64_t mu) { (void)mu; return 0; }
uint64_t marfa_tilt_den(uint64_t sigma) { (void)sigma; return 0; }
uint64_t marfa_tilt_sign(uint64_t mu) { (void)mu; return 0; }
uint8_t  marfa_tilt_zero_iff(uint64_t mu) { (void)mu; return 0; }

/* The Lean runtime. The stub never calls into Lean, so these do nothing. */
void lean_initialize(void) {}
void lean_init_task_manager(void) {}
void lean_io_mark_end_initialization(void) {}
void lean_initialize_thread(void) {}
void lean_finalize_thread(void) {}
"#;
    let c_file = out_dir.join("stub.c");
    std::fs::write(&c_file, stub).expect("write stub");

    // A build script that ignores the exit codes of `gcc` and `ar` writes no
    // archive, prints the link directives anyway, and the failure surfaces later
    // as `could not find native static library ffi` -- which names the symptom
    // and not the cause. `checks/stub_links.sh` covers the linking itself; this
    // covers the reason.
    let obj = out_dir.join("stub.o");
    let gcc_out = Command::new("gcc")
        .args(["-c", "-O2", "-fPIC"])
        .arg(&c_file)
        .arg("-o")
        .arg(&obj)
        .output()
        .expect("run gcc for the stub");
    assert!(
        gcc_out.status.success(),
        "gcc failed to compile the stub:\n{}",
        String::from_utf8_lossy(&gcc_out.stderr)
    );

    let ar_out = Command::new("ar")
        .arg("crs")
        .arg(out_dir.join("libffi.a"))
        .arg(&obj)
        .output()
        .expect("run ar for the stub");
    assert!(
        ar_out.status.success(),
        "ar failed to archive the stub:\n{}",
        String::from_utf8_lossy(&ar_out.stderr)
    );

    println!("cargo:rustc-link-search=native={}", out_dir.display());
    println!("cargo:rustc-link-lib=static=ffi");
}
