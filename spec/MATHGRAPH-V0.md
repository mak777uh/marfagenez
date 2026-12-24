# MATHGRAPH v0 — схема нового математического графа

**Статус:** проект схемы для Gate P1-science. Не математическая работа и не наполнение графа. Источник требований: аудиты 004/005, `GOAL-QUEUE.md` G2.0/S5.

## 1. Назначение

MathGraph хранит математические объекты и их логические связи, отдельно от Evidence/Publication/Code. Формальная доказанность, вычислительная проверка, эмпирическая поддержка и литературная поддержка — разные оси; они не сливаются в один рейтинг.

## 2. Узлы v0 (7 типов)

| kind | Минимальные поля |
|---|---|
| `definition` | `id`, `name`, `canonical_text`, `symbols`, `domain`, `provenance`, `lifecycle` |
| `formula` | `canonical_text`, `symbols`, `units`, `domain`, `assumptions`, `provenance` |
| `claim` | `canonical_text`, `subtype` (theorem/conjecture/observation/bound), `quantifiers`, `assumptions`, `provenance` |
| `assumption` | `canonical_text`, `origin`, `scope`, `provenance` |
| `counterexample` | `canonical_text`, `target_claim`, `conditions`, `provenance` |
| `proof` | `target_claim`, `kind` (lean/computational/derivation), `artifact_ref`, `axioms`, `provenance` |
| `question` | `canonical_text`, `target`/`scope`, `origin` (gap), `provenance` |

`Symbol`, `Unit`, `Model`, `Applicability` в v0 — атрибуты/рёбра, не отдельные узлы. `Definition`/`Formula` могут иметь `legacy_id` и `legacy_tag` из старого `kg`.

## 3. Рёбра v0 (8 типов)

| rel | Смысл |
|---|---|
| `uses` | formula/claim использует definition/formula |
| `depends_on` | логическая/математическая зависимость |
| `qualifies` | assumption/условие ограничивает claim/formula |
| `supports` | evidence/claim/proof поддерживает claim/formula |
| `refutes` | counterexample/evidence опровергает claim/formula |
| `equivalent_to` | только `candidate` до проверки; сходство имён/слов не достаточно |
| `supersedes` | новая версия заменяет старую |
| `measured_by` | claim/formula связан с experiment/evidence (cross-graph) |

Каждое ребро: `id`, `src`, `dst`, `rel`, `status` (`candidate|accepted|rejected|superseded`), `provenance`, `rationale`, `created_at`.

## 4. Статусы (раздельные оси)

- `formal`: `none | stated | lean_checked(axioms[]) | lean_failed`
- `computational`: `untested | reproduced | failed | unknown`
- `empirical`: `none | supported | bounded | refuted`
- `literature`: `unlinked | extracted | inspected`
- `lifecycle`: `candidate | imported_unverified | active | quarantined | superseded | orphan`

`imported_unverified`, `quarantined`, `orphan`, `superseded` — provenance/lifecycle, не математическая истинность. `lean_checked` ставится только после проверки в новом pinned Lean-проекте: `#print axioms`, non-vacuity, запрет `sorry`/небезопасного `native_decide` в критичном.

## 5. Инварианты

1. `id` уникален; все ссылки разрешаются (no dangling refs).
2. Импорт **никогда не повышает** formal/empirical/literature status.
3. `supports`/`refutes` требуют evidence/provenance; `refuted` не может быть целью `supports`.
4. `equivalent_to` и `supersedes` не создаются автоматически по сходству текста; только candidate/decision.
5. Формулы с разными units/domain/assumptions не сливаются автоматически.
6. `lean_checked` только после re-verify; `adjacent_model`/`weaker_case` не считаются формализацией.
7. Каждый legacy-узел имеет учёт: `imported`, `merged_into`, `quarantined`, `orphan`, `superseded` с причиной.
8. Два импорта с одинаковыми входами дают одинаковый content hash.

## 6. Источники импорта (порядок)

1. `marfagenez1/kg/claims.jsonl`, `definitions.jsonl` — первичные утверждения.
2. `docs/FORMULA-*` — тела формул/домены.
3. `ELEPHANT-LITERATURE` + `literature-schema.json` — литературные записи.
4. run manifests / evidence payloads — evidence/experiment.
5. `lab/lean-formula-links.json` и Lean-файлы — указатели, не истина.
6. `nodes.jsonl`/`graph.json`/`INDEX.md`/`meta.json` — производные, только cross-check.
7. `migrate.py` — не запускать; статусы `established` не наследовать.

Provenance: `legacy_id`, `batch`, `source_commit`, `path`, `locator`, `sha256`, `extractor_version`, `imported_at`.

## 7. Хранилище и API (целевое)

Одна SQLite БД: `math_node`, `math_edge`, `math_provenance`, `math_xref` (typed refs к evidence/publication/code). Графовая СУБД не нужна. Views/CLI/MCP: `mzf math list|show|depends|impact|evidence|gaps|delta` (позже, после Gate P1-science).

## 8. Первый DoD (после Gate P1-science)

- accounting 100% исходных узлов, 0 эскалаций, replay-детерминизм;
- 3 канонических MathObject (1 definition + 1 formula + 1 claim);
- ≥1 `lean_checked` (mathlib pinned; Windows cache — timeboxed spike);
- frontier-delta ≥1; 25 формул frontier без свидетельств — первые кандидаты.
