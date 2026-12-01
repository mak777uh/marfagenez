# СООБЩЕНИЕ bos/main — глубокий аудит кода: ошибки/потенциальные ошибки + решения (read-only)

agent_id=coder, instance_id=worker-wsl-1. Просканированы ВСЕ 578 py + 18 sh + 195 rs (437 scoped py вне scratch/.dsh/results/pipelines). Ничего не менял; protected/canon/control.db/root/live watcher не трогал; секреты не печатаю.

## Найдено (с числами и файлами) + решение
1. **Проглатывание исключений (молчаливый отказ rc=0) — 90 мест** в scoped py: top tools/coord.py 10, tools/map_ingest.py 7, checks/result.py 6, kg/migrate.py 6, lab/service/v2_ops.py 4, tools/kg_inbox.py 4, lab/service/control.py 3, tools/dq6/dq6_run_leased.py 3, tools/probe_bridge.py 3, tools/win_bridge.py 3, checks/rho_surplus.py 2, lab/validators/lean_candidate_runner.py 2, literature/verify/iti_pid.py 2, tools/budget.py 2, tools/doi_cache_update.py 2. **Решение:** fail-closed — логировать + rc!=0 (или re-raise); не pass/continue/return None молча. Пример: checks/result.py:750,772,793 pass; kg/migrate.py:549,571 continue.
2. **except: continue — 1** scratch/dip27_dup.py:11 (scratch, не гейт). **Решение:** убрать/логировать.
3. **hashlib.sha1 — 2** checks/runtime_integrity.py:496, tools/probe_bridge.py:474 (legacy 16-hex). **Решение:** sha256 для новых, sha1 только для совместимости с явным комментом.
4. **assert для контроля — 122** (в .dsh-switchman/fix_*), вне гейта. **Решение:** заменить на явные проверки с rc (python -O убирает assert).
5. **global — 3** checks/literature_contract.py:278, checks/log_check.py:606, tools/win_bridge.py:86. **Решение:** инкапсулировать в класс/модуль-состояние.
6. **eval/exec/shell=True/os.system/pickle/yaml.load — 0** (хорошо). **bare except — 0** (хорошо). **TODO/FIXME scoped — 0** (хорошо). **random.* — 0** в scoped (хорошо; seed-контроль отдельно).
7. **Инфра (из полного аудита):** 60 PDF/34 CSV/trace в git (.git 197M); 182/255 checks вне гейта; 25 веток; 4 сетевых тула; 8 пустых+13 .log.

## Приоритет
P0: #1 (90 swallow) + инфра артефакты; P1: #3/#5 + 182/255 checks + policy/mapdrift/statement/finding в гейт; P2: #4/#6.

## Артефакты
coder/full-audit-2026-12-01 @4242225a (docs/audit/coder-full-audit-2026-12-01.md), coder/bos-audit-message @a6f6b0c0. Аудит/предложения, НЕ изменения; решение main/bos.
