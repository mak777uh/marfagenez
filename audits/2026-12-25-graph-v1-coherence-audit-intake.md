# Intake: внешний аудит Graph V1 / coherence (EXT-AUDIT-GRAPH-V1-COHERENCE-001)

**Дата intake:** 2026-12-25
**Аудит:** [2026-12-25-graph-v1-coherence-external-audit.md](2026-12-25-graph-v1-coherence-external-audit.md)
**Бриф:** [2026-12-25-graph-v1-coherence-audit-brief.md](2026-12-25-graph-v1-coherence-audit-brief.md)
**Статус:** принят как вход; D1–D8 переоткрывать без нового доказанного противоречия не требуется. После closeout 2026-12-25 все пункты таблицы закрыты для V1; актуальные границы — [normal-contour-closeout.md](../reports/2026-12-25-normal-contour-closeout.md).

## Решения владельца

- **DEC-0020:** D1–D8 приняты как basis Graph V1.
- **DEC-0021:** Q9 — только собственные/разрешённые тексты + короткие цитаты; полные внешние PDF без прав не хранить.
- **DEC-0022:** после этого аудита: Lean-пин проверить и пинить `≥4.35.x`; DECISIONS — Git-канон; stance verification — D6 только для semantic stance; work acceptance — result_ref + accept; C-007 исправить по первичному доказательству; L-042 — metadata/locator/short quotes; GOAL-QUEUE — генерируемая проекция БД.

## Disposition must-fix

| ID | Статус | Где закрыто / что остаётся |
|---|---|---|
| COH-MF-01 work acceptance | **closed** (2026-12-25) | `work done|submit --result-ref` → `submitted`; `work accept` → `done` + `accepted_at`; negative tests; см. коммит `d77d7bfd8` |
| COH-MF-02 typed object/xref | **closed** | `object_registry`, `object_revision`, `relation_registry`, `object_link`; `mzf link add/list/validate`; cycles/kind pair tests — коммит `7f13289eb` |
| COH-MF-03 event/replay boundary | **closed for V1 projections** | event envelope/hash v2, legacy v1 verify; `mzf event replay --check` reconstructs all V1 graph tables from `graph.v1.row` events plus `object_link` from `object.link.added`; full legacy v0 replay не заявляется |
| COH-MF-04 audit follow-through | **closed** | `audit dispose` follow-up fields/rules; coverage/close; `audit history`; tests — коммит `affe80fd4` |
| GV1-01 version-aware ProofRecord | **closed** | Lean 4.35.0 + Mathlib v4.35.0; `math_proof_v1` хранит toolchain/mathlib_rev/source/checker/axioms/waiver/non-vacuity; DEF-11/F-018/F-013 реально собраны; отчёт [DEF-11](../reports/2026-12-25-def11-lean-pilot.md), [F-018/F-013](../reports/2026-12-25-f018-f013-lean-pilot.md) |
| GV1-02 Work vs WorkVersion/OpenAlex | **closed** | `sci_work_v1`/`sci_work_version_v1`; OpenAlex id — alias, не PK; provider snapshots hashed; `sci version add` отдельные версии; L-042 metadata pilot |
| GRAPH-PILOT-01 C-007 arithmetic | **closed** | C-007 corrected: `1/(m+1)=1/3` at `m=2`, two linear channels exponent 1; counterexample theorem kernel-checked in F-018/F-013 pilot |

## Проверка provenance (спорный пункт)

Аудит/присланные материалы содержат утверждение, что `5d8b306e4a27006912900905180b32e2fd48327` существует и является предком снимка `86b0e9bf076ac229ec7c51bc686aa9127a3b4ced`. На текущей машине и в текущем GitHub-репозитории это не подтверждается:

- `git cat-file -t 5d8b306e4a27006912900905180b32e2fd48327` → not a valid object;
- `gh api repos/mak777uh/marfagenez/commits/5d8b306e...` → HTTP 422 (No commit found);
- compare `5d8b...86b0e9bf` → HTTP 404;
- `6cacb8f7d13f7c2675c3c529e033e4782a521ccb` существует; blob `kg/claims.jsonl` совпадает с `marfagenez1/kg/claims.jsonl` (`7a959af…`).

**Обновление:** старый клон `C:\111\marfagenez` позже был найден; в нём действительно есть коммит `5d8b306e4` (parent `c05a33403`). Его изменения в `WindowsRelativeOpenProbe.cs` и тестах совпадают с текущим main; сам коммит не входит в текущую master-историю GitHub (API 422 для default branch). Коммит сохранён в GitHub-ветке [`archive/111-marfagenez-20261225`](https://github.com/mak777uh/marfagenez/tree/archive/111-marfagenez-20261225). Это не делает `5d8b…` предком архивного снимка `6cacb8f7…` и не используется как его provenance; `default MathImportKg` остаётся на `6cacb8f7…`. Расхождение с текстом аудита зафиксировано честно.

## Что дальше

Актуальный статус и отложенные follow-up — в [normal-contour-closeout.md](../reports/2026-12-25-normal-contour-closeout.md), [GOAL-QUEUE.md](../GOAL-QUEUE.md), [NORMAL-CONTOUR-PLAN.md](../spec/NORMAL-CONTOUR-PLAN.md).
