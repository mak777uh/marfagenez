# Verification Plane — architecture and migration receipts (2026-12-22)

This sidecar records engineering/research work in PR #26. It is not evidence for a scientific claim about the simulated organisms and does not authorize merging the PR.

### Цикл 1444 [architecture] — 22.12, research synthesis and target execution-plane design

- **Вопрос:** Как объединить агентную работу, инкрементальную проверку, воспроизводимые эксперименты и научную доказательность так, чтобы система ускорялась без ложного PASS и без второго Control Plane?
- **Арифметика:** Инвентаризация `run.sh` даёт `302 + 53 + 66 = 421` вызов в 52 именованных секциях. Это число call sites, не 421 уникальный ActionSpec: один исполняемый файл вызывается с разными аргументами, секциями, входами и обработкой rc. Перенос без анализа caller semantics не доказывает полноту. Изменение модели не стирает старый научный результат: оно сохраняет его lineage и может породить новую obligation на репликацию.
- **Что сделано:** Сопоставлены Build Systems à la Carte, Bazel/Skyframe, Pants/Buck2, Adapton, Snakemake/Nextflow/DVC, W3C PROV/RO-Crate, SWE-agent, Aider, mini-SWE-agent и OpenHands. Добавлен `docs/VERIFICATION-ARCHITECTURE.md`: разделены граф происхождения, граф обязательств проверки, существующий epistemic KG и существующий Control Plane; описаны версия ActionSpec, immutable execution receipt, раздельные execution/evidence/scientific/integration verdicts, кеш-политика, планирование и поэтапный shadow rollout. Новый документ подключён в registry как human-review artifact; `docs/VERIFICATION-PLANE.md` связан с целевой архитектурой. Полный `run.sh all` и селективный контур пока не объединяются и не заменяют друг друга.
- **Числа:** 421 call sites = 302 preflight + 53 run_timed + 66 direct; 52 секции. Fast Verification Plane workflow: 38/38 synthetic tests; smoke workflow на head `723994ec994f`: success. В отдельном полном gate на раннем head Rust: 313 passed, 0 failed; Lean build и FFI tests завершились. Этой записью покрываются авторские коммиты PR #26: `8e49a12db1f4`, `94a0197e04c4`, `ae79f69747b6`, `eedd28c9cb85`, `99c31ac8e7d0`, `bc431f8b73c2`, `92da4b8f8e73`, `d5b449018873`, `b36823044643`, `644c70006087`, `946e7425a0c9`, `723994ec994f`.
- **Состояние на конец цикла:** Архитектура и план миграции находятся в PR #26, ветка `ext/VERIFY-001`. `master` остаётся на `6836b5ef79d956aa30fdf11bee0f744f7fcf6e3d`; PR остаётся draft, merge не выполнялся. `run.sh all` остаётся каноническим гейтом. Следующий технический инкремент — группировка legacy call sites в candidate ActionSpec с сохранением контекста каждого вызова; после этого ручной разбор малой безопасной когорты.
- **Что не сработало:** Hosted full gate `50949768790` завершился RED на `log_check`: девять авторских коммитов после последней записи журнала не были названы. Это journal backlog, а не доказательство дефекта Rust/Lean или нового планировщика; проверку не ослабляли. Full gate `50951442231` для head `723994ec994f` был ещё `in_progress` при создании этой записи, поэтому итог не заявляется. Научный закон, эмпирическое подтверждение и green full-gate результат не заявляются.

## Design decisions that guide the next increment

1. Keep one task/lease source of truth: the existing Control Plane.
2. Keep one scientific/epistemic graph: extend its typed relations rather than creating a second KG.
3. Separate provenance, verification obligations, and scientific support/contradiction semantics.
4. Represent executable actions with declared inputs, outputs, toolchain, environment, effects, resource constraints, determinism and exit semantics.
5. Keep Cargo and Lake as native dependency/build engines; Python orchestrates the outer plan.
6. Treat every execution receipt as immutable provenance, not scientific acceptance.
7. Enable result caching only for deterministic actions with fully declared effective inputs/outputs and trusted namespaces. Uncertainty means cache miss.
8. Keep the canonical full gate mandatory until shadow comparisons show no missed obligations for a reviewed artifact class.
