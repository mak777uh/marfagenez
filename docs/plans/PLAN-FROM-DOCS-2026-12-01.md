# ПЛАН ИЗМЕНЕНИЙ marfagenez — на основе 2 документов (deep-research-report + PDF) x РЕАЛЬНЫЙ код

**Составил:** agent_id=coder, instance_id=worker-wsl-1 (read-only аудит). **Дата:** 2026-12-01.
**Метод:** прочитаны оба документа; каждый пункт сверен с git ls-files (5207 файлов) и кодом. Ничего не менял; protected/canon/control.db/root/live watcher не трогал.

## 0. КРИТИЧНО: документы описывают НЕ тот репозиторий
Оба документа описывают проект с morphogenesis/, manuscript/, library/, scripts/lab.py, lab/queue.json, registry.json, state.json, ci_canary_pond.py, run_tests.py, nightly.yml, ATTENTION.md, requires_owner, item-claim.
**Проверка (git ls-files):** 0 совпадений по каждому из 20 терминов. Реальные top-каталоги: .coord 1601, literature 1116, docs 708, results 587, checks 266, scratch 237, core 191, tools 135, papers 85, laws 78, lab 66, .dsh-switchman 41, kg 35, pipelines 16, probes 11, viz 9, .github 1 (gate.yml), run.sh, AGENTS.md.
**Вывод:** это ДРУГОЙ проект (или устаревший снимок). План переносит ЦЕЛИ документов на реальную архитектуру, НЕ переписывает под выдуманные файлы.

## 1. Сверка каждого пункта документов -> реальный код
| пункт документа | есть в репо? | реальный аналог | действие |
|---|---|---|---|
| морфогенез/эксперименты | нет | results/ (587), pipelines/ (16) | сохранить как external memory |
| manuscript/articles | нет | docs/ (708), papers/ (85) | сохранить |
| library/ реестр литературы | нет | literature/ (1116), kg/ (35) | сохранить (PROTECTED) |
| lab.py очередь/claims | нет | lab/service/control.py 1620, v2_ops.py 1580, control.db (main) | НЕ заменять; main владеет |
| queue.json/registry/state | нет | control.db + docs/agent/AGENT_STATE.md | сохранить |
| ci_canary/run_tests/nightly | нет | .github/workflows/gate.yml + run.sh (13 секций) | сохранить |
| AGENTS.md роли (4) | да (AGENTS.md 1-6) | + lab/MAIN.md, lab/CHARTER.md, lab/policy/rights.json | сохранить; rights.json единый источник |
| reviewer/critic | частично | checks/ (255), gate_recall_exam, policy_check | усилить (P-1) |
| память/RAG | частично | kg/embeddings.bin, literature/map | сохранить |
| инструменты/ACI | да | tools/ (114), core/ (Rust), laws/ (Lean) | сохранить |
| self-improvement | частично | automation (не в git), P-1..P-7 | формализовать |

## 2. План изменений (порядок, критерии, риски)
**Этап 1 — сохранить (0 изменений):** results/, docs/, papers/, literature/map, kg/, laws/, .coord, control.db, gate.yml, run.sh (память/данные/CI документов).
**Этап 2 — усилить критика (P-1):** 87 silent-except (42 файла) -> fail-closed; включить policy_check/map_coverage_fresh/statement_lint/finding_lint в гейт. Критерий: silent_except -> 0; гейт rc=0. Риск: best-effort except.
**Этап 3 — метрики/наблюдаемость (P-2):** METRICS.md из control.db (main, CODE-0009); логи запросов/токенов. Критерий: воспроизводимые числа.
**Этап 4 — безопасность (P-3):** 4 сетевых тула -> allowlist; sandbox (Docker) для Executor; права по rights.json. Критерий: network_profile=none.
**Этап 5 — реверсивность (P-4):** keep gate.yml + pytest; откат к master при регрессе.
**Этап 6 — НЕ делать:** переписывать AGENTS.md под выдуманные роли; заменять control.db очередью сообщений; трогать protected. Решение main/bos.

## 3. Что НЕ подтверждено (из документов)
Маркетинговые прорывы без метрик; полная автономия без критика/бюджета -> падение качества. Сохранить жёсткий контроль (критик, бюджет, rollback).

## 4. Артефакт
План read-only; не применён; решение main/bos. Канал: docs/CODER-QUEUE.md + ветка + outbox.
