# Intake: внешний аудит Graph V1 / coherence (EXT-AUDIT-GRAPH-V1-COHERENCE-001)

**Дата intake:** 2026-12-25
**Аудит:** [2026-12-25-graph-v1-coherence-external-audit.md](2026-12-25-graph-v1-coherence-external-audit.md)
**Бриф:** [2026-12-25-graph-v1-coherence-audit-brief.md](2026-12-25-graph-v1-coherence-audit-brief.md)
**Статус:** принят как вход; D1–D8 переоткрывать без нового доказанного противоречия не требуется.

## Решения владельца

- **DEC-0020:** D1–D8 приняты как basis Graph V1.
- **DEC-0021:** Q9 — только собственные/разрешённые тексты + короткие цитаты; полные внешние PDF без прав не хранить.
- **DEC-0022:** после этого аудита: Lean-пин проверить и пинить `≥4.35.x`; DECISIONS — Git-канон; stance verification — D6 только для semantic stance; work acceptance — result_ref + accept; C-007 исправить по первичному доказательству; L-042 — metadata/locator/short quotes; GOAL-QUEUE — генерируемая проекция БД.

## Disposition must-fix

| ID | Статус | Где закрыто / что остаётся |
|---|---|---|
| COH-MF-01 work acceptance | **closed** (2026-12-25) | `work done|submit --result-ref` → `submitted`; `work accept` → `done` + `accepted_at`; negative tests; см. коммит `d77d7bfd8` |
| COH-MF-02 typed object/xref | **closed** | `object_registry`, `object_revision`, `relation_registry`, `object_link`; `mzf link add/list/validate`; cycles/kind pair tests — коммит `7f13289eb` |
| COH-MF-03 event/replay boundary | **closed for object_link projection; full graph projection later** | event envelope/hash v2, legacy v1 verify, `mzf event replay --check` for `object_link`; full Graph V1 projections — P2/M3; docs не называют event-sourcing весь graph |
| COH-MF-04 audit follow-through | **closed** | `audit dispose` follow-up fields/rules; coverage/close; `audit history`; tests — коммит `affe80fd4` |
| GV1-01 version-aware ProofRecord | **open** | M2.2/M3: проверить mathlib-cache/pin, поля toolchain/manifest/axioms/replay/checker, version-aware аксиомы |
| GV1-02 Work vs WorkVersion/OpenAlex | **open** | M2.3/M3: OpenAlex work_id — alias, не PK версии; provider-version identity |
| GRAPH-PILOT-01 C-007 arithmetic | **open** | M2.3: вернуться к первичному определению; `1/(m+1)=1/3` при `m=2`; не переносить legacy-пояснение как факт |

## Проверка provenance (спорный пункт)

Аудит/присланные материалы содержат утверждение, что `5d8b306e4a27006912900905180b32e2fd48327` существует и является предком снимка `86b0e9bf076ac229ec7c51bc686aa9127a3b4ced`. На текущей машине и в текущем GitHub-репозитории это не подтверждается:

- `git cat-file -t 5d8b306e4a27006912900905180b32e2fd48327` → not a valid object;
- `gh api repos/mak777uh/marfagenez/commits/5d8b306e...` → HTTP 422 (No commit found);
- compare `5d8b...86b0e9bf` → HTTP 404;
- `6cacb8f7d13f7c2675c3c529e033e4782a521ccb` существует; blob `kg/claims.jsonl` совпадает с `marfagenez1/kg/claims.jsonl` (`7a959af…`).

**Вывод:** `5d8b…` не использовать как provenance; default `MathImportKg` оставлен на `6cacb8f7…`. Расхождение с текстом аудита зафиксировано как **UNVERIFIED/contradicted by live check**, а не переписано под желаемое. При появлении remote-клона/полной истории с `5d8b…` перепроверить отдельно.

## Что дальше

Открытые GV1-01/GV1-02/GRAPH-PILOT-01 и полный Graph V1 replay — в M2/M3 по [GOAL-QUEUE.md](../GOAL-QUEUE.md) и [NORMAL-CONTOUR-PLAN.md](../spec/NORMAL-CONTOUR-PLAN.md).
