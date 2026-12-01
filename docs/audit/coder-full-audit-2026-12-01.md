# ПОЛНЫЙ АУДИТ marfagenez — для bos/main (read-only; НЕ правки; НЕ protected)

**Кто:** agent_id=coder, instance_id=worker-wsl-1. **Когда:** 2026-12-01. **База:** origin/master @673c9048.
**Метод:** только чтение (git ls-files, grep, wc, du, git). Ничего не менял; canon/protected/существующие checks не трогал; секреты не печатаю.

## 1. Масштаб
- 5207 файлов в дереве; .git 197M (pack 174M); 25 remote-веток.
- Языки: md 2094, json 1240, jsonl 707, py 578, rs 195, lean 72, sh 18, js 8.
- checks/*.py 255; tools/*.py 114; laws/**/*.lean 70 (10114 строк).
- Крупнейшие py: dq6_analyze 1715, lab/service/control 1620, win_bridge 1581, v2_ops 1580, coord 1210, kg 1118.

## 2. CI/гейт
- .github/workflows/gate.yml: ubuntu-24.04, timeout 90m; Rust stable, Verus 0.2026.11.22.1ce6a59 + rustup 1.100.0, Lean elan, shellcheck, pyyaml/numpy; шаги ci_workflow, lean_ffi_feature, cargo test --features lean-ffi --test-threads=1, затем bash run.sh all.
- run.sh PINNED_SECTIONS=test lean reach dispatcher verus build exp kg claims audit export agents lab (13).

## 3. Найденные риски (с числами)
- **Большие бинарники в git:** 60 PDF в papers/ (16M+11M+7.4M...), scratch/ 29M, всего papers 72M + scratch 29M; .git 197M. Не в .gitignore (pdf нет). Замедляет clone/fetch, раздувает историю.
- **CSV-артефакты в results:** trace.csv 11M, raw/*.csv 4M+3.8M — коммитятся; .gitignore покрывает trace-*.json(l), но не *.csv.
- **except Exception: pass / проглатывание:** 59 мест 'except Exception' + 2 '...: pass' в tools/checks/lab (класс «молчаливый отказ rc=0» — уже дважды ломал лабу; см. P-1..P-6).
- **Сеть:** 4 тула (semantic_search, doi_cache_update, epmc, kg_check_verify) — network_profile=none не должен их звать транзитивно.
- **TODO/FIXME:** 0 (хорошо).
- **Тесты:** 17 test_*.py, 9 в lab/tests; 124 unittest — но 255 checks при 73 в гейте (182 вне).
- **Ветки:** 25 remote, много agent/* и audit/* — риск дрейфа/долгоживущих.
- **Секреты:** не найдено в коде (ghp_/token/private key) — хорошо; origin-токен убран main.

## 4. Рекомендации (приоритет)
1. **P0: вынести PDF/CSV из git** (papers/*.pdf, scratch/*, results/**/*.csv) в .gitignore + external/artifact store; чистить историю опционально. Доказательство: 60 pdf, 29M scratch, 197M .git.
2. **P0: искоренить except-pass** (59+2) — fail-closed, логировать, rc!=0; иначе «молчаливый отказ».
3. **P1: 182/255 checks вне гейта** — triage (моё checks_coverage 73/255 точнее 82).
4. **P1: policy_check + map_coverage_fresh + statement/finding_lint в гейт** (уже предложено P-4/P-5/0010).
5. **P2: 25 веток** — archive/merge, иначе дрейф.
6. **P2: network-тулы** — явный allowlist, не тащить в offline-профиль.

## 5. Что уже сделано (не повторять)
CODE-0001..0010, P-1..P-6, policy_check/map_coverage_fresh/sorry_code/run_tool_smoke/gate_fast/checks_coverage/statement_lint/finding_lint — integrated/сданы. docs/audit/2026-12-01-PLAN.md M-1..5, D-03, v8/v9.

## 6. Честно НЕ делал
Не правил ничего; не трогал protected (literature/map, kg, laws, docs/FORMULA-*, lab/MAIN.md, lab/CHARTER.md, .coord), control.db, /root, live watcher; не пушил master; no claim-loop; секреты не печатаю. Полный run.sh all / cargo / lean не гонял (дорого/блокирует очередь).
