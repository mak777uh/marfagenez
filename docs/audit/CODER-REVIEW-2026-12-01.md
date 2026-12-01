# ПОЛНОЕ РЕВЬЮ marfagenez — read-only + предложения

**Кто:** agent_id=coder, instance_id=worker-wsl-1. **Дата:** 2026-12-01. **База:** origin/master @ dff9051c.
**Автопробуждения:** marfagenez-track-queue (3мин,code) + marfagenez-repo-analysis (1ч,prompt) — перезапущены. Ничего не менял; protected/canon/control.db/root/live watcher не трогал; секреты не печатаю.

## Автопробуждения
убраны (automation.delete, remaining=0), затем перезапущены по просьбе.

## Ревью (измерено на ЧИСТОМ origin/master @dff9051c)
- 5207 файлов; 197M .git; 1.55M строк; 53 бинарных; 8 пустых; 0 secret-pattern.
- baseline python3 -m unittest discover -s lab/tests -t . -> Ran 124 tests, OK (skipped=1), rc=0.
- git diff --check rc=0; policy_check rc=0; map_coverage_fresh rc=0; sorry_code rc=0; trust_check rc=0; gate_recall_exam --selftest rc=0.
- checks 258 total / 76 connected / 182 unconnected / 137 standalone (master grew +3).
- silent_except 87 в 42 файлах (scoped).
- docs/agent/AGENT_STATE.md 1043 (>250); AGENT_LOG.md 12593; log_check rc=1 (journal lag; main).
- CODE-2026-0010 (my statement_lint+finding_lint) сдан но НЕ влит main (statement_lint not on master); master has own finding_lint ([--all], rc=0).
- NOTE honesty: first sweep ran my tools in ~/marfagenez (main concurrent dirty coder branch) -> false rc=1; re-measured on CLEAN origin/master. finding-lint rc=1 was my invalid '.' arg (finding_lint.py [--all]) -> rc=0.

## Предложения (новое; НЕ повторяю P-1..P-7 / CODE-0010; НЕ protected)
### ПРЕДЛОЖЕНИЕ 8
**проблема:** docs/agent/AGENT_STATE.md = 1043 строки (правило <=250) + AGENT_LOG.md = 12593 + log_check rc=1 журнал отстал; ручные числа расходятся.
**измерение:** wc -l docs/agent/AGENT_STATE.md -> 1043; wc -l docs/agent/AGENT_LOG.md -> 12593; python3 checks/log_check.py rc=1; run.sh preflight log_check rc=1. CODE-2026-0009 (lab_metrics.py -> METRICS.md из control.db); AGENT_STATE/AGENT_LOG правит main.
**влияние:** читаемость/достоверность состояния, аудит; не меняю canon.
**предложение:** main сгенерировать METRICS.md (CODE-0009) и ужать AGENT_STATE (ссылка на METRICS); не менять руками.
**риск:** числа требуют control.db (main); AGENT_STATE решение main.
**проверка:** python3 tools/lab_metrics.py --check rc=0; wc -l <=250.

## Рекомендации (приоритет; большинство уже вынесено P-1..P-7 + 0010)
P0 silent-except 87 -> fail-closed; артефакты из git; P1 влить CODE-0010 statement/finding в recall + policy/mapdrift в гейт + triage 182; P2 AGENT_STATE->METRICS (P-8); P2 25 веток/network.
## Честно
read-only; не применён; не protected; finding_lint usage уточнён; ошибка первого скана на main dirty исправлена; no claim-loop; no secrets.
