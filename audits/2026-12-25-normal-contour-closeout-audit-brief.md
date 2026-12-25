# Аудит closeout нормального научного контура — бриф

**Дата:** 2026-12-25. **Снимок:** ветка `plan/agent-first-20261224`, HEAD на момент этого файла; синхронизированная ветка `master`. **Предыдущие внешние аудиты** — исторические снимки, их открытые пункты могут быть уже закрыты.

## Что проверять

1. **Соответствие closeout фактам.** [normal-contour-closeout.md](../reports/2026-12-25-normal-contour-closeout.md) утверждает P0–P4 done и 303 PASS. Проверить `run.ps1 verify`, `GOAL-QUEUE.md`, `SYSTEM-BRIEF.md`, [NORMAL-CONTOUR-PLAN.md](../spec/NORMAL-CONTOUR-PLAN.md), `DECISIONS.md`.
2. **V1 event replay.** `mzf event replay --check` должен действительно восстанавливать все V1-таблицы из `graph.v1.row` + `object_link`; проверить, нет ли таблиц/полей вне replay и не является ли это лишь сравнением текущей БД с логом (а не rebuild в чистую БД). Это важная граница: файл не должен называть legacy v0 или весь граф event-sourced.
3. **Границы прав и научных данных.** В основном DB нет V1-графа; пилотные данные создаются только тестами/временными БД. Проверить, что `import-graph-v1-pilot.ps1` не запускался для основного DB, PDF/full text не попали в CAS, EU PMC/OpenCitations отключены.
4. **Провайдеры и Lean.** Crossref live-smoke; OpenAlex/arXiv/DataCite заявлены реализованными, но не все live-проверены. Lean 4.35.0 / Mathlib v4.35.0 proof reports — проверить против кода/provenance.
5. **Незакрытые/отложенные пункты.** L-042 passage/source-text verification; автоматическая stale/retraction propagation; scored coding-agent benchmark (только prereg); Verus worker; внешние harnesses. Считать ли их честно отложенными, а не скрытыми долгами.
6. **Документальный drift.** Исторические intake/audit-файлы могут содержать старые статусы; актуальный closeout и [updated intake](2026-12-25-graph-v1-coherence-audit-intake.md) должны быть согласованы. Проверить, нет ли оставшихся `239 PASS`/open-статусов в актуальных (не исторических) документах.
7. **Проверка старого provenance.** `5d8b306e4` найден в старом клоне и сохранён в GitHub-ветке `archive/111-marfagenez-20261225`; он не является предком `6cacb8f7…` и не используется как provenance архива. Проверить эту формулировку.

## Ожидаемый формат

Разделить: (A) подтверждённые факты с командами/путями/строками; (B) реальные дефекты/противоречия; (C) рекомендации; (D) открытые вопросы. Не переписывать выводы под желаемое и не считать исторические аудиты статусом текущего HEAD.
