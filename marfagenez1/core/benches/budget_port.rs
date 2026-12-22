// core/benches/budget_port.rs — Criterion baseline (M-TOOL-11, PLAN-MASTER §9).
// Seed независимый от дифференциального прибора (требование плана: только
// независимые прогоны/seed). Итерация trait_spread ~15с (500M ops), поэтому
// sample_size(10) и measurement_time(20s): ~1 итерация на сэмпл.
use criterion::{black_box, criterion_group, criterion_main, Criterion};
use medium_core::budget_port::{trait_spread, total, Xs};

fn bench_trait_spread(c: &mut Criterion) {
    let mut group = c.benchmark_group("budget_port");
    // 15с/итерация — режем сэмплы, иначе 100 × 15с на точку
    group.sample_size(10);
    group.measurement_time(std::time::Duration::from_secs(20));
    for (name, alloc) in [
        ("equal", 3.0f64),
        ("skewed", 6.0f64),
        ("very_skewed", 9.0f64),
        ("one_only", 12.0f64),
    ] {
        group.bench_function(name, |b| {
            b.iter_batched(
                || Xs(5001 + alloc as u64),
                |mut rng| trait_spread(black_box(alloc), black_box(0.05), &mut rng),
                criterion::BatchSize::LargeInput,
            )
        });
    }
    group.bench_function("total_4cells", |b| {
        b.iter(|| total(black_box(&[0.9, 1.0, 1.3, 1.7])))
    });
    group.finish();
}

criterion_group!(benches, bench_trait_spread);
criterion_main!(benches);
