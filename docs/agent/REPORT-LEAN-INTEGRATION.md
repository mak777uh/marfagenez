# Отчёт main: Lean Research Integration (TZ v1) + F-001/F-004

**От:** formalizer (Lean)
**Дата:** 02.12.2026
**База:** `8929fb90` (ветка `insurance/F-016`)
**Статус:** инфраструктура реализована отдельными модулями; добавлены два Lean-модуля
(F-001, F-004). В `run.sh`, `kg/` и контрольную плоскость ничего не
подключено. Связи в реестр **не внесены** — ждут коммита (причина в §6).

---

## 1. Что требовалось

Реализовать TZ «Lean Research Integration» **не сразу в лабе, а отдельными
модулями с инструкциями и описанием**, и только потом сказать main, как это
интегрировать. Ничего не ломать в существующих гейтах.

Сделано так: 7 исполняемых модулей, 6 документов ролей, 2 JSON-схемы,
2 шаблона, 2 Lean-модуля. Все инструменты имеют `--selftest` и работают
автономно.

---

## 2. Что добавлено

### 2.1 Инструменты

| файл | строк | назначение |
|---|---:|---|
| `tools/lean_baseline.py` | 356 | снимок состояния + сверка аудита с реестром |
| `tools/lean_impact.py` | 211 | обратное транзитивное замыкание импортов; fast/medium/full |
| `tools/lean_kg_bridge.py` | 291 | `lean_declaration`-узлы и рёбра как **proposal** |
| `tools/lean_research_queue.py` | 236 | очередь из формул без формализации |
| `tools/lean_lab_handoff.py` | 154 | принятые связи → проверяемые предсказания |
| `tools/lean_contract.py` | 296 | контракт task/result без внешних зависимостей |
| `checks/lean_graph.py` | 259 | семантический валидатор реестра, fail-closed |

### 2.2 Документы и схемы

| файл | строк |
|---|---:|
| `docs/agent/LEAN-MODULES.md` | 102 |
| `docs/agent/LEAN-RESEARCH-WORKFLOW.md` | 189 |
| `docs/agent/LEAN-SCOUT.md` | 81 |
| `docs/agent/LEAN-PROVER.md` | 91 |
| `docs/agent/LEAN-AUDITOR.md` | 89 |
| `docs/agent/LEAN-INTEGRATOR.md` | 68 |
| `docs/agent/schemas/lean-task-v2.schema.json` | 241 |
| `docs/agent/schemas/lean-result-v2.schema.json` | 251 |
| `docs/agent/templates/LEAN-TASK.example.json` | 74 |
| `docs/agent/templates/LEAN-RESULT.example.json` | 45 |
| `docs/agent/PROPOSED-LINKS-F001-F004.json` | 12 записей |

### 2.3 Lean-модули

| файл | деклараций | что доказывает |
|---|---:|---|
| `laws/Medium/CumulativeHazard.lean` | 14 | F-001: H(t), S=exp(−H), монотонность, H=1 ⇒ 63.2 %, медиана, среднее |
| `laws/Medium/FormEconomy.lean` | 10 | F-004: порог p*, эквивалентность alive ↔ p ≥ p*, множество живых |

Оба импортированы в `laws/Medium.lean` (строки 24 и 44) и собираются
`lake build Medium`.

---

## 3. Измеренные результаты

### 3.1 Baseline и сверка реестра

    commit 8929fb90 (insurance/F-016)

База сдвинулась с `cfe44600` на `8929fb90` во время работы (чужой
коммит lit-аудита). Индекс и baseline пересчитаны на новом HEAD; числа ниже —
для `8929fb90`.
    source: 107 → 109 Lean files
    declarations (regex): 814 → 836
      (плюс 2 @[simp] theorem, которые regex не ловит: фактически +24 декларации)
    theorem/lemma: 641 → 657 (+18 с @[simp])
    sorry = 0, admit = 0, axiom declarations = 0
    KG: 1218 nodes
    links: 83 + 188 + 41 = 312 (не изменялись)
    review: 8 main_accepted, 304 unreviewed
    reconciliation: 308 audit + 4 added = 312; missing 0, duplicates 0, mismatches 0

Расхождение «308 против 312» **объяснено поштучно**: 4 связи F-016 добавлены
после аудита.

### 3.2 Семантический валидатор

    errors:   0
    warnings: 72
    --strict: 71 ошибка (ровно столько formalizes ещё unreviewed)

Это граница приёмки, а не регресс. Включать `--strict` сразу нельзя.

### 3.3 KG proposal

    783 узла lean:<full_name>
    312 рёбер: formalizes 73, proves_under_assumptions 10,
               adjacent_model 188, weaker_case 41
    problems: 0 errors, 0 warnings
    canonical KG written: False

### 3.4 Очередь и лаборатория

    13 формул без формализующей связи, 1 blocked (F-011: R не определена)
    79 unreviewed formalizes по 17 формулам
    8 принятых связей, 0 готовых предсказаний (нет lab_implication)

### 3.5 Self-tests

    lean_baseline OK · lean_impact OK · lean_kg_bridge OK
    lean_graph OK (13 негативных кодов) · lean_research_queue OK
    lean_lab_handoff OK · lean_contract OK

### 3.6 Сборка и гейты новых Lean-модулей

    lake build Medium: Build completed successfully (18410 jobs), ~29 s
      Medium.CumulativeHazard 6.7 s
      Medium.FormEconomy    7.2 s
    проверка зависимостей: lean_impact → затронуты Medium, CumulativeHazard, FormEconomy
    checks/lean_axioms.py:  633 теоремы, только propext, Classical.choice, Quot.sound
    checks/sorry_code.py:   чисто
    checks/lean_tautology.py: единственная находка — ПРЕДСУЩЕСТВУЮЩАЯ,
      Medium/Dissolution.lean:recovery_cost_positive возвращает гипотезу;
      к новым модулям отношения не имеет

---

## 4. Содержательные находки

### 4.1 F-004 — формализована

Ядро: `B + C/p ≤ I₀·p ⇔ p* ≤ p` при `p > 0`, `I₀ > 0`,
`C ≥ 0`. Гипотеза `B ≥ 0` оказалась **лишней** — теорема верна для
любого `B`, и я её убрал (это сильнее формулы, а не слабее). `p*`
доказан как корень и как положительное число.

Граница: `c_y, σ, f̄` не моделируются по отдельности, `I₀` — их
произведение. Это указано в `assumptions` связи. Организм (`netPerStep`)
— другая модель, как и зафиксировано в аудите.

### 4.2 F-001 — формализована

`H(t) = μ₀t + λδt²/2`, `S = exp(−H)`, `S` не возрастает,
`H = 1 ⇒ S = exp(−1) ≈ 0.3679` (63.2-й процентиль), медиана `ln2/μ₀`,
среднее `1/μ₀`, и отдельная теорема о том, что совпадение `H=1` со
средним — свойство постоянного риска, а не общий факт.

### 4.3 F-021 — НЕ формализована, документ содержит ошибку

`docs/FORMULA-ROUND2-F-021.md` утверждает `Δ = J_M − κJ_A` и баланс
`κJ_A + (1−κ)J_A + Δ = J_M`. После перенаправления всей ветви `(1−κ)J_A`
остаток равен `J_M − J_A`; при `0<κ<1` заявленное равенство не
выполняется. Числовой пример (`J_A=100, J_M=40, κ=0.2`) противоречит
механизму: резерв не расходуется.

Нужны два порога: `κ* = J_M/J_A` (рост останавливается) и `J_A < J_M`
(резерв истощается, `τ_R = R₀/(J_M − J_A)`). Формализовать до исправления
документа нельзя — теорема повторит ошибку.

### 4.4 F-028 — число 0.386 не следует из правила

`s_d = a·s_b + b` не даёт `CV² = ln4 − 1`: при `σ=0` получается
`CV=0`. 0.386 принадлежит модели шума (`σ≈0.5`). Формализовывать надо
моменты AR(1) + опровержение универсальности.

---

## 5. Что НЕ сделано намеренно

- `run.sh` не изменён (в нём есть чужая незакоммиченная правка
  `do_mapedges` — я её не трогал).
- `kg/nodes.jsonl`, `kg/kg.py`, `kg/migrate.py` не изменены.
- `lab/lean-formula-links.json` **не изменён**: 12 готовых записей лежат в
  `docs/agent/PROPOSED-LINKS-F001-F004.json` (причина — §6).
- `review_status` нигде не повышен.
- Новых аксиом, `sorry`, `admit` нет.
- `lake exe cache get`, полная сборка Mathlib и `lake env lean` не
  запускались.
- F-021 и F-028 не формализованы (§4.3, §4.4).

---

## 6. Почему связи не внесены сразу

`lab/lean_formula_index.py` строит индекс по **git-дереву коммита**, а не по
рабочему дереву. Пока новые файлы не закоммичены, их деклараций в индексе нет, и
`checks/lean_graph.py` справедливо выдал бы `E003` на каждую новую
связь. Вносить связи, которые ломают гейт, — неправильно.

Поэтому связи подготовлены как proposal и применяются после коммита:

    git add laws/Medium/CumulativeHazard.lean laws/Medium/FormEconomy.lean laws/Medium.lean
    git commit -m 'lean: F-001 cumulative hazard and F-004 form threshold'
    python3 lab/lean_formula_index.py --commit "$(git rev-parse HEAD)"
    python3 checks/lean_graph.py          # 0 errors
    # влить 12 записей из docs/agent/PROPOSED-LINKS-F001-F004.json в links
    python3 checks/lean_graph.py          # 0 errors, 73 warnings

Ожидаемые числа: links `83 → 95`, strict `71 → 72`,
index declarations `783 → 807` (проверить после коммита).

---

## 7. Как интегрировать инфраструктуру (по шагам)

### Шаг 0. Закоммитить Lean-модули

См. §6. Без этого шага индекс не видит новые декларации.

### Шаг 1. Baseline только на чтение

    python3 tools/lean_baseline.py

Пишет `lab/state/lean-baseline/baseline-<sha>.json`. Условие:
`reconciliation.ok == true`.

### Шаг 2. Замена одиночной проверки изменённых файлов

`tools/lean_changed.sh` проверяет только файлы из `git diff`. Если A
изменился, а B импортирует A, B остаётся со старым `.olean`.

    python3 tools/lean_impact.py --base origin/master --run none
    python3 tools/lean_impact.py --base origin/master --run medium

Условие: `unresolved_imports == []`. Откат: вернуть `lean_changed.sh`.

### Шаг 3. Семантический валидатор, нестрогий

    python3 checks/lean_graph.py          # 0 errors, 72 warnings

`--strict` включать только после аудита 71 `formalizes`.

### Шаг 4. `lean_declaration` в KG

1. `"lean_declaration"` в `KINDS`.
2. Отношения `formalizes`, `proves_under_assumptions`,
   `implements`, `adjacent_model`, `weaker_case`,
   `stronger_than`, `refutes`, `depends_on` в `RELATIONS`.
3. Отдельная миграция в `kg/migrate.py`.
4. `python3 tools/lean_kg_bridge.py --strict` → 0 ошибок.

`EPISTEMIC_RELATIONS` не расширять: `formalizes` механическое
отношение, вес даёт аудит.

### Шаг 5. Очередь как view

    python3 tools/lean_research_queue.py

`target_statement: null` у всех кандидатов — защита от придуманных
утверждений.

### Шаг 6. Лаборатория — последней

    python3 tools/lean_lab_handoff.py
    python3 tools/lean_lab_handoff.py --require-candidates   # упадёт, и это верно

`--require-candidates` включать после первой связи с `lab_implication`.

---

## 8. Риски

| риск | вероятность | смягчение |
|---|---|---|
| `--strict` краснеет на 71 старом `formalizes` | высокая | только после аудита |
| `lean_impact.py` не видит `open`/метапрограммы | средняя | периодический `lake build Medium Legacy` |
| `signature_hash` — хэш текста, не kernel-выражения | высокая | `kernel_statement_hash` = null, помечено в provenance |
| `axioms`/`dependencies` в индексе `null` | высокая | заполняет `lean_index_export.py`, статус untrusted |
| 783 узла раздувают KG | средняя | отдельный `kind`, фильтр по принятым |
| `adjacent_model` примут за `formalizes` | средняя | E006/E009 + аудит |
| документ F-021 останется с ошибкой | высокая | не формализовать F-021 до исправления |
| `formAlive_iff_threshold` сочтут формализацией всей F-004 | средняя | в связи указано: `I₀ = c_y·σ·f̄` — составной параметр |

---

## 9. Открытые вопросы к main

1. **Коммит.** Кто коммитит два Lean-модуля и в какой ветке? После коммита
   применить 12 связей из proposal.
2. **F-021.** Исправлять `docs/FORMULA-ROUND2-F-021.md` (`Δ = J_M − J_A`,
   два порога) или формализовать только `κ* = J_M/J_A` как `weaker_case`?
3. **F-028.** Принять `not_formalizable` для `CV² = ln4 − 1` и
   формализовать моменты AR(1) отдельно?
4. **`--strict`.** Кто проводит независимый аудит 71 `formalizes` и по
   какому графику?
5. **Task id.** У формализатора нет id в `coord_hint.py --list` (есть только
   `0011`, `0012`, `0013`, `_general`), поэтому обязательный
   `--comment <id>` не подан. Нужен id.

---

## 10. Проверка без доверия к отчёту

    cd /root/marfagenez
    for t in tools/lean_baseline.py tools/lean_impact.py tools/lean_kg_bridge.py \
             checks/lean_graph.py tools/lean_research_queue.py \
             tools/lean_lab_handoff.py tools/lean_contract.py; do
      python3 "$t" --selftest
    done

    # Lean
    /root/.elan/bin/lake build Medium
    python3 checks/lean_axioms.py
    python3 checks/sorry_code.py
    python3 checks/lean_tautology.py

    # инфраструктура
    python3 tools/lean_baseline.py
    python3 checks/lean_graph.py                  # 0 errors, 72 warnings
    python3 tools/lean_kg_bridge.py               # 783 nodes, 312 edges, 0 errors
    python3 tools/lean_research_queue.py          # 13 unlinked, 1 blocked
    python3 tools/lean_lab_handoff.py             # 8 accepted, 0 ready

Артефакты — в `lab/state/lean-*/`; это proposal, не источник истины.

---

## 11. Самопроверка полноты (после сдачи, 02.12)

Проверено по факту, а не по памяти:

| проверка | результат |
|---|---|
| `cd laws && lake build` (полный гейт, без `cache get`) | Build completed successfully, 18410 jobs, ~17 s |
| `checks/lean_axioms.py` | 633 теоремы, только propext / Classical.choice / Quot.sound |
| `checks/sorry_code.py` | чисто |
| `checks/lean_tautology.py` | 1 предсуществующая находка: Dissolution.lean:recovery_cost_positive |
| `checks/lean_refs.py` | 117 файлов, все ссылки I-/C- существуют |
| `checks/statement_lint.py` | rc=0 |
| `checks/lean_quote.py` | rc=0 |
| `tools/live_numbers.py --check` | маркеры README совпадают с деревом (96 модулей) |
| `checks/log_check.py` | 1 предсуществующее: журнал отстал на коммит `bc73f55c` |
| `git status -- laws/Legacy` | пусто: SaddleNode.lean и InsuranceBounds.lean не тронуты |

### Что осталось не сделанным и почему

- **12 связей** не внесены: индекс строится по git-дереву, до коммита связи дают
  `E003` (§6). Записи готовы в `PROPOSED-LINKS-F001-F004.json`.
- **AGENT_LOG**: запись цикла пишется при коммите; все шесть полей (вопрос,
  арифметика, что сделано, числа, состояние, что не сработало) есть в этом отчёте.
- **MAIL-INBOX.md** не редактировался: он генерируется `tools/inbox_sync.py`
  каждые 60 с и перезапишет ручную правку.
- **F-021, F-028** — §4.3 и §4.4; формализация до исправления документов
  повторила бы ошибку.
- **Task id** для `coord_hint.py --comment` отсутствует; обязательный отчёт
  в координацию не подан.

### Одна поправка к прошлой версии отчёта

В `LEAN-PROVER.md` правило звучало как «`nlinarith`, а не
`linarith`». Практика точнее: `nlinarith` нужен для нелинейных целей,
а `linarith` законен там, где цель действительно линейна (например,
`0 ≤ (a+b)/2` из `0 ≤ a`, `0 ≤ b`). В новых модулях
`linarith` используется только в таких местах; все нелинейные шаги —
`nlinarith`.
