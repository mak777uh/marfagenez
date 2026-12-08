# F-035 — Что значит «организация»: `Closed ∧ SelfMaintaining` (chemical organization theory)

**Дата:** 08.12.2026. **Наряд:** ORG-KG (находка B8 триажа
`docs/audit/AUDIT-TRIAGE-2026-12-08-LEAN-ELEPHANT.md`).
**Статус:** `definition / proved in core Lean` — это **определение и его свойства**, не закон о мире.
Ни одно измерение этим не заявляется: запись говорит, что значит слово «организация» у нас, и что из
этого определения выводится машиной.
**Формальная сторона:** `laws/Medium/Organization.lean` — core Lean без Mathlib; объявлений `theorem` в файле — 43, `sorry` — 0,
sha256 файла `e03fcb6622da2fc2236e16f503460bfd94aba5f5e0dbd59e767cbffff7356021`.
**Литературная родословная:** `L-042` (Dittrich & Speroni di Fenizio, Bull. Math. Biol.
69(4):1199–1231, 2007, DOI `10.1007/s11538-006-9130-8`); дословные определения — в
`docs/audit/COT-2026-12-08.md` §2.

## 1. Зачем запись

Предикат существовал в `laws/` с 08.12, но в графе знаний его не было: `Organization` в
`kg/nodes.jsonl`, `kg/claims.jsonl` и `lab/lean-formula-links.json` — ноль вхождений. По нашему
правилу «артефакт важнее прозы» доказанное, но невидимое в графе для проекта почти не существует.
Запись заводит мишень для слова «организация», чтобы §1 статьи ссылался не на прозу, а на декларацию,
которую считает машина.

## 2. Запись

```text
Enabled(C, r)         := (∀ m ∈ r.inputs, m ∈ C) ∧ (∀ m ∈ r.catalysts, m ∈ C)
Closed(N, C)          := ∀ r ∈ N.rxn, r.Enabled C → ∀ m ∈ r.outputs, m ∈ C
UsedUp(N, C, m)       := ∃ r ∈ N.rxn, r.Enabled C ∧ m ∈ r.inputs
Produced(N, C, m)     := ∃ r ∈ N.rxn, r.Enabled C ∧ m ∈ r.outputs
SelfMaintaining(N, C) := ∀ m, m ∈ C → UsedUp N C m → Produced N C m
Organization(N, C)    := Closed N C ∧ SelfMaintaining N C
```

Словарь взят у первоисточника, а не переизобретён: `Definition 2` («a set C ⊆ M is closed…»),
`Definition 4` («self-maintaining…»), `Definition 5` («a set of molecules that is closed and
self-maintaining»). Катализатор входит в `Enabled` потому, что в определении Dittrich он входит в
`A ∈ PM(C)` — присутствием, но не расходом: в `inputs` он не стоит и потому не «используется» в
смысле `Definition 4`.

## 3. Адреса объявления (Lean)

| декларация | адрес | что говорит |
|---|---|---|
| `Medium.COT.Organization` | `laws/Medium/Organization.lean:196` | определение `Closed ∧ SelfMaintaining` |
| `Medium.COT.raf_organization` | `laws/Medium/Organization.lean:585` | **позитив:** в RAF-сети `[food, a, b]` — организация |
| `Medium.COT.closed_not_selfmaintaining` | `laws/Medium/Organization.lean:617` | **негатив:** та же сеть без притока замкнута, но не самоподдерживается |
| `Medium.COT.union_not_organization` | `laws/Medium/Organization.lean:636` | **негатив:** объединение двух организаций организацией не обязано быть |
| `Medium.COT.raf_catalyst_dropped_rejects` | `laws/Medium/Organization.lean:603` | **негативный контроль:** сняли катализатор — организация рассыпалась |
| `Medium.COT.organization_iff_organizationB` | `laws/Medium/Organization.lean:286` | `Prop` и `Bool` — одно определение: через него зарегистрирован `Decidable`, поэтому `decide` решает **то же** `Organization`, а не его дубликат |

Связь «формула ↔ объявление» записана в `lab/lean-formula-links.json` (`formalizes`, `main_accepted`).
Узел определения в графе — `DEF-11` (`kg/definitions.jsonl`).

## 4. Что из определения выводится (и что этим опровергается)

`Organization` — не замыкание, и это доказано, а не заявлено: `closed_not_selfmaintaining` даёт
множество, замкнутое и **не** самоподдерживающееся (сеть без притока: пища расходуется и внутри не
производится). Это тот же отказ, что измерен на движке («замкнутость ≠ жизнеспособность»), но теперь
он — теорема о предикате, а не число прогона.

Свойство организации не замкнуто относительно объединения: `union_not_organization` (реакция
`a + b → c` включается только в объединении и выносит `c` наружу), поэтому решётка организаций
строится через **замыкание** объединения (`union_join_is_closure`), а не через него самого.
Катализатор в определении не украшение: `raf_catalyst_dropped_rejects` показывает сеть, которую
предикат отвергает ровно из-за снятого катализатора.

## 5. Чего эта запись НЕ утверждает

- **Не утверждает, что наш мир — организация.** Это отдельный вопрос, и он решается не здесь:
  детектор COT и экспорт носителя — `docs/FINDING-COT-BRIDGE.md`. Запись говорит только, что значит
  предикат и что из него следует.
- **Не утверждает `MassMaintaining` (`Definition 6`).** Определение записано целиком (потоки, баланс,
  носитель), но разрешимость — линейная программа, а LP в core Lean нет; их `Theorem 1`
  («semi-organization ⇒ organization в каталитической сети») здесь отсутствует. Это отложено
  (A2/A5 триажа, триггер — Mathlib-лейн).
- **Не вводит решётку организаций** (`Definition 12`) как прибор: аудит §5 отклонил её — числа она не
  даёт.
- **Не является утверждением о мире** и не имеет прогона. Именно поэтому в `kg/claims.jsonl` ей
  ничего не соответствует: схема опоры `checks/kg_claim_coverage.py` считает опорой ребро к
  `experiment`/`archived_run`, а определение опирается на теорему. Дефект схемы назван записью
  `P-207` в `docs/PROBLEMS.md`.
