# TOOLS-REGISTRY — все инструменты лабы

Реестр: что есть, откуда взято, чем проверяется, что НЕ внедрено и почему.
Обновлять при добавлении инструмента. Запись без строки в этом файле считается
несуществующей (как правило «инструмент без вызова» — P-009).

Дата ревизии: **2026-12-04** (main_board в preflight). Предыдущая — 2026-12-01 (T-P2-2: review/v1 + resolve-manual-review). Источник статусов — `run.sh`, `watcher.sh`, `docs/PROBLEMS.md`.

---

## 1. Как понять, что инструмент живой

Три уровня, все три обязательны:

| уровень | что значит | как проверить |
|---|---|---|
| **есть** | файл существует | `ls tools/foo.py` |
| **вызывается** | встроен в `run.sh` или `watcher.sh` | `grep -rn foo run.sh /mnt/c/111/wsl-bridge/watcher.sh` |
| **проверен** | есть тест, который краснеет при поломке | `bash tools/tests/test_foo.sh` |

**Правило дня 01.12:** инструмент без вызова равен отсутствию. За день так
пропали: `inbox.py` (19 непрочитанных), `policy_check`, `map_coverage_fresh`,
`sorry_code`, `finding_lint`. Все — написаны и не подключены.

---

## 2. Проверки (checks/) — в гейте

| инструмент | что проверяет | секция гейта | откуда |
|---|---|---|---|
| `checks/sorry_code.py` | `sorry`/`admit` **только в коде** Lean (не в комментариях) | `sorrycode` | кодер CODE-2026-0002 |
| `checks/organization.py` | **S3-мост (RAF-DET)**: структурный детектор COT/RAF на JSON-сети, чистый Python без зависимостей; `Closed`/`SelfMaintaining`/`Organization` — дословно Definition 2/4/5 (`docs/audit/COT-2026-12-08.md` §2), RAF по Hordijk–Steel (L-095/FAST-S7ZG-01, JTB 227(4):451–461, доступ partial — названо); `--selftest`: сверка с Lean-вердиктами 6/6 (`laws/Medium/Organization.lean`), негативные поимённо (rafNoCatalyst — снятый катализатор обязан отвергнуть, unionNet [a,b], rafNet [a,b]); сети — `results/cot-bridge/nets/*.json` (`tools/net_export.py`); проба детектора, вердикт о мире — только через `checks/net_diff.py` | `cot_organization_selftest` | exper-3, S3-COUPLING, FINDING-COT-BRIDGE |
| `tools/net_export.py` | экспорт миров/сетей в JSON: `cot-world` (мир FINDING-CW2-BOUNDARY-THRESHOLD) + контрактные `rafNet`/`rafNoCatalyst`/`unionNet`; СТРОКА НОСИТЕЛЯ обязательна в шапке и в самом JSON (виды, не пулы; притоки/стоки; repair со стехиометрией; катализаторов нет; кинетика/цена/живость не переносятся — объявление, не вывод) | `net_diff_preflight` (генерация во временный каталог); цена в структуре: `cot_world_price_multiplicity` / `cot_world_price_tokens` (`docs/FINDING-COT-PRICE-EXPORT.md`) | exper-3, S3-COUPLING |
| `checks/net_diff.py` | мост «структура ↔ динамика» на одной сети: (а) Python-детектор, (б) явная таблица Lean-вердиктов (выбор назван: кодогенерация Lean = `lake build` в preflight — дорого; теоремы уже decide-закреплены), (в) 4 ручных случая; + мост: детектор «организация» при P=300/500/600 (сеть одна при любой цене — цена в экспорт не входит), движок 300 жива@500 / 500,600 смерть@1 (заморожено FINDING-CW2-BOUNDARY-THRESHOLD, прогон `core/tests/cot_bridge.rs`); расхождение — RED по имени случая; `--preflight` сам генерирует сети во временный каталог | `net_diff_preflight`, `net_diff_selftest` | exper-3, S3-COUPLING, FINDING-COT-BRIDGE |
| `checks/perf_ledger_tests.py` | M0: запись длительности в леджер не меняет rc проверки; битая строка названа; пустой леджер печатает «НЕ ПОСЧИТАНО», а не ноль | `models` | insurance/F-016, M0 |
| `tools/perf_ledger.py` | M0: JSONL-леджер длительностей `lab/perf-ledger.jsonl` (`--add`, `--top`, `--last`, `--selftest`); агрегация и пустой леджер названы словами | вызывается из `perf_ledger_add` в `run.sh` | insurance/F-016, M0 |
| `tools/perf_baseline.py` | M0: генерирует `docs/performance/BASELINE.md` из леджера (`--write`, `--check`, `--selftest`); `--check` краснеет, когда отчёт отстал от леджера | `models` (`--selftest`) | insurance/F-016, M0 |
| `checks/commutator_map.py` | PR-01/M-92: карта коммутаторов шага — какие пары операций шага несут порядок; переставляет их в копии `core/`, мерит Δ на замороженном probe-наборе, `--write` пишет `lab/commutator-map.json`, `--selftest` подкладывает необъявленный порядок и требует красного поимённо | `exp` (лана 3) + лан `commutator` | insurance/F-016, PR-01 |
| `checks/cw2_arithmetic_replica.py` | **VERDICT §6 п.14, второй класс прибора**: независимая реплика арифметики CW2 без импорта движка — замороженная формула t(P) = ln(1+k/(w−k))/ln(1+k) + fp-симуляция шага мира (семантика `closure_dyn.rs` бит-в-бит) против 26 опубликованных чисел: смерти 406/537/403, 333/460/330, 280/401/277; транзиент плеча A 0.3145505858, q_eq = 0.25, q* = 2/602, опустошения 134/67, пул = S, независимость от запаса, q(200) ×3. Таблица `docs/FINDING-CW2-ARMS.md` и строка фактов VERDICT сверяются с теми же константами (док-дрейф — красный поимённо). Область: арифметика CW2-линии, не прогон Rust-тестов. Негативный контроль: `--plant functional-500=407` (или по значению `--plant 406=407`) → rc=1 по имени случая; `--selftest` — 8 проб обе стороны. rc-соглашение: 0 зелено, 1 расхождение, 2 судить нельзя (док не читается) | `preflight` (прогон и `--selftest`) | S0-PAPER-AND-REPLICA, lit |
| `tools/goal_vector.py` | контур движения к цели (REVIEW-2026-12-08, цикл 1): расстояние до цели считается из свидетельств (`lab/goal-map.json` — только адреса; уровни 0-3 вычисляются, не назначаются руками); храповик `lab/goal-vector-baseline.json` запрещает тихий регресс; артефакты `lab/goal-vector.json` + `lab/goal-vector-history.jsonl` | `goal_vector` (`--check`); негативный контроль: фиктивное ребро к утверждению — RED по имени (`fake_claim_named`), уровень без прогона — тоже |
| `checks/goal_axes_generated.py` | ось импакта в `lab/research-priority.json` обязана равняться вычисленному вектору цели; ручная правка значения — RED по имени (`handset_red_named`); нет поля/оси — SKIP с командой сверки, никогда не тихая зелень (`no_field_skip`); валидатор `tools/research_priority.py:74-78` требует `{value 0..1, quote>=20}` | `goal_axes` (rc=3 = PREFLIGHT_SKIP по P-091) |
| `checks/question_dedup.py` | анти-круг (REVIEW-2026-12-08, цикл 2): сигнатура (world | mechanisms | observable | intervention | cell) уже answered/eliminated — отказ с адресом прежнего ответа; override = reason+link+decision; сид валидирует адреса ответов: несуществующий адрес — RED по имени (`SEED_ADDRESS_RED`) | `question_dedup` (`--selftest`) |
| `checks/cycle_contract.py` | контракт цикла (REVIEW-2026-12-08, цикл 3): target/signature/read/predicted_delta/artifact/outcome обязательны; тег `science` выводится из артефакта, не ставится рукой (`tag_inflation_red`); записи до `adoption_cycle` из `lab/controller.json` — информационно, ретроактивность запрещена (P-200) | `cycle_contract` (`--last 1`) |
| `checks/finding_lint.py` | запрещённые формулировки FINDING (класс A6 «подмена контраста») | `findinglint` | main, T-P1-1 |
| `checks/statement_lint.py` | подпись теоремы: `≤`→`<`, число гипотез, кванторы. **Не требует реестра связей** | `statementlint` | кодер CODE-2026-0010 |
| `checks/audit_append_only.py` | `AGENT_LOG.md` нельзя переписать задним числом (range/per-commit) | `auditappend` | кодер impl-pack, P-12 |
| `checks/units_typed.py` | размерность формулы по экспонентам (M·L·T·N) | `units` | **по образцу `Physlib`** |
| `checks/theorem_count.py` | **единственный** счётчик теорем и файлов Lean (определение — PROTOCOL §12): `^theorem`/`^lemma` с первого столбца, комментарии вырезаны, Medium+Legacy, PortProbe отдельно; у файлов два числа — на диске и «несут теоремы» | `preflight` | main, T2 |
| `checks/cycle_close.py` | **T1.4 PLAN-MAIN-LOOP**: последняя запись `### Цикл N` журнала обязана нести `брифинг:` (снапшот `main_briefing`, `--check` зелёный — все ACTION закрыты) и `digest: …#цикл-N` (якорь существует, запись проходит линтер `owner_digest --check`); только последняя запись — ретроактивного красного нет (P-091); парсер — импорт из `checks/log_check.py` | **не подключён** — подключение в `run.sh` зона main, после первого цикла, закрытого по протоколу (P-051); тест `lab/tests/test_cycle_close.py` (10) | кодер CODE-2026-0017 (worker) |
| `checks/instruction_structure.py` | **T2 PLAN-MAIN-LOOP**: структура карточки `lab/MAIN.md` — S1 повторяющиеся номера `## N.` (прецедент двух §18), S2 висячие ссылки `§K` (внешние именованные «§5 аудита», «§2 Целей устава» и диапазоны `§10–§12` MAIN-REFERENCE — вне области), S3 в §1 обязательные шаги брифинг/раздача/дайджест, S4 WARN-храповик `wc -l` против потолка 220 (печатает число, гейт не роняет) | **не подключён** — подключение в `run.sh` зона main (P-051); тест `lab/tests/test_instruction_structure.py` (11) | кодер CODE-2026-0018 (worker) |
| `checks/payload_charset.py` | **P-202 CODE-2026-0019**: скан tracked-кодовых файлов (*.py *.sh *.patch *.json *.jsonl) на сигнатуры порчи полезной нагрузки: CJK U+4E00..9FFF, zero-width U+200B..200D/FEFF, U+FFFD, CRLF, невалидный UTF-8 — RED с файлом/строкой/кодпоинтом/именем; docs/, literature/, .coord не сканируются; selftest + unittest (5) | **подключён** в run.sh preflight (main) | main (интеграция наряда CODE-2026-0019) |
| `tools/apply_patch.py` | **P-203 CODE-2026-0019**: единственная разрешённая замена текста: JSON {file, old, new, expect_count}; отказ при count != expect, не-ASCII/CRLF в old/new; запись атомарная, квитанция lab/state/mutations.jsonl (sha256 before/after, actor); тест lab/tests/test_apply_patch.py (4); режим `--adopt FILE --reason …` — квитанция на уже сделанную не-ASCII правку (цикл 1092) | подключение по мере внедрения правил правок (main) | main (интеграция наряда CODE-2026-0019) |
| `tools/agent_canary.py` | **P-201 CODE-2026-0020**: канарейка целостности хода: `--write` пишет 809-байтную ASCII-нагрузку, которую набирает код из seed (10 строк по 80 символов + 9 переводов строки), `--verify` сверяет sha256 и при расхождении называет **первый** отличающийся символ — смещение, строку/колонку, кодпоинт, имя и число байт (подложенный `开` виден как U+5F00, а не как байт 0xE5); метрика `canary_failures` в `lab/perf-ledger.jsonl`; тест `lab/tests/test_agent_canary.py` (9, обе стороны + глиф + обрезка) | **вне гейта осознанно** (`docs/WIRING-EXEMPTIONS.json`): прибор относится к конкретному ходу, а не к коммиту, и задание запрещает подключение в `run.sh` | main (интеграция наряда CODE-2026-0020) |
| `tools/readme_regen.py` | перегенерирует блок `<!-- README:auto:start/end -->`; `--check` в гейте, `--write` для приведения | `readme` | main, T2 |
| `tools/fix_prose_numbers.py` | прозаические числа Lean рядом с маркерами: `--check` по умолчанию (ничего не пишет), `--write` приводит к дереву | — | main, T2 |
| `tools/reg_artifact_audit.py` | **T10**: чем перепроверить каждую строку `lab/workcells/experiments/results/REGISTRY.md` — сверяет таблицу-легенду «артефакт» с деревом (бандл в git / вне git, `controls.json`, `GATE 4` в FINDING, ссылки `MSG-*` в `control.db`, `summary.json` прогона) и краснеет на расхождении. `--report` / `--check` / `--selftest` (12/12, planted defect); `--write` нет намеренно — правку легенды делает человек | вне гейта: секцию `run.sh` заводит main (`run.sh` — точка слияния T1/T2) |
| `checks/review_integrity.py` | ревью ссылается на тот же бандл; независимость ревьюера проверяется, а не заявляется; долг `accepted без ревью` — числом | `preflight` | main, П5 |
| `checks/reproduction_hashes.py` | `P-173`: ступень `independently_reproduced` держится на трёх полях `reproduction.json`, и `hashes_match` среди них — слово, а не число: в дереве не было ни одной проверки, пересчитывающей `deposited_sha256` (замер 05.12: `grep -rln deposited_sha256 checks/ tools/` пусто). Пересчитывает каждый файл из `artifacts[]`, печатает оба хеша при расхождении, требует непустой `reproduced_by`, названный `clone` при `independent_build` и ISO-дату; `--selftest` — 6 случаев (обе стороны) | `preflight` | main, `P-173` |
| `checks/kg_claim_coverage.py` | `P-177`+`P-206`: опора утверждений со стороны КЛЕЙМОВ. Классы опоры: прогон (ребро в узел-эксперимент), доказательство (формула с принятой записью), литература (узел со своим свидетельством), **восстановлено** (K1', конвенция P-206: ребро в узел `archived_run` с полным провенансом — source_finding+sha256+era=pre-convention+trace=none+вердикт-числа транскрибированы дословно с quote_line; битый провенанс или транскрипция, не сходящаяся со строкой FINDING, — опорой не считается, красное поимённо). Неопёртые — с потолком `CLAIM_DEBT_LIMIT`; установленные на «восстановлено» — в отдельном списке с храповиком `ARCHIVED_RUN_LIMIT` (только вниз; закрытие — настоящая run-запись в results/, не поднятие допуска). Витрина с лишним ребром краснеет отдельно | `preflight` (прогон и `--selftest`) | main, P-177; конвенция P-206, lit |
| `checks/plan_status.py` | `P-178`: состояние плана внешнего разбора перестало быть устным. Предикаты по дереву на каждый пункт T1–T11 (модуль в библиотеке и названная связь или её отсутствие; проверка подключена в гейте; у находки артефакт или объявленное его отсутствие), блок в самом плане и сверка блока с деревом. Замер 05.12: закрыто 7 из 11 (`T1`, `T2`, `T3`, `T4`, `T9`, `T10`, `T11`), открыты `T5` (нужен прогон всех неподключённых проверок), `T6`/`T7` (нужна `derived`-запись с непустыми `assumptions`) | preflight | main, `P-178` |
| `checks/finding_artifacts.py` | FINDING, заявляющий прогон, обязан иметь машинный след в `results/` или `artifact: none — причина`; режим warn (долг 18, воспроизводится из коммита; `--strict` краснеет) | `findingartifacts` | main, T11 (аналог A2) |
| `checks/design_queue.py` | **T9**: каждая спека `docs/designs/` в индексе git, каждая ссылка `*.json` в `docs/designs/README.md` и `docs/DESIGN-QUEUE.md` разрешается; `--json`, `--selftest` (23/23: потеря спеки опубликованной задачи краснеет, черновик непубликованной учтён числом) | `preflight` | main, T9 |
| `checks/lean_copies_match.py` | копия `.integration.lean` против модуля: имена теорем (с порядком) и тело доказательств; `#print` не в счёт; probe-исключения только с причиной | `preflight` | main, T4 |
| `checks/main_board.py` | доска main: форма (колонки, статусы, не более пяти `сейчас`, нет `|` в колонке проверки) и срок — строка `сейчас`/`ждёт-*` не старше 10 дней; `--selftest` краснеет на каждой из девяти поломок | `preflight` (`main_board`, `main_board_selftest`) | main, цикл 484 |
| `checks/instruction_consistency.py` | инструкции не противоречат политике: `.coord/` не пишется, «только по приказу» не при `self_service`, `git add -A` не разрешён при запрете в `rights.json` (X-1..X-4, A1) | `preflight` | main, A1 |
| `checks/lean_refs.py` | ссылки `I-NNN`/`C-NNN` в законах существуют | `lean` | было |
| `checks/lean_link_review.py` | связь реестра «формула ↔ Lean»: декларация существует в `laws/**`, поле `file` на месте, дубликата пары `(formula_id, declaration)` нет, `broken` без причины — красное; печатает `reviewed/total` | `preflight` | LINK-REVIEW, B2–B6/B9 (триаж 08.12) |
| `checks/raf_threshold.py` | **Порог катализа** — первый «кусочек» литературы об абиогенезе (модель и maxRAF — из `L-095`, порог измерен у нас):
переведённый в наш прибор (`docs/audit/2026-12-09-ABIOGENESIS-PIECES.md`): генератор случайных
каталитических сетей из seed, `maxRAF` фиксированной точкой удаления, доля сетей с RAF против
вероятности катализа. Порог сдвигается с плотностью (p=0.50 при 4 реакциях на молекулу, p=0.80 при 2),
`--selftest` держит обе стороны: внешняя подача катализатора снимает порог, детектор без проверки
катализа краснеет. Два независимых генератора (вход 1 молекула / вход 2 молекулы, катализатор только из продуктов); порог сдвигается у обоих (0.50 против 0.80). Миров CW не прогоняет: структурная замкнутость не есть динамическое самоподдержание
(`FINDING-COT-BRIDGE`) | `raf_threshold`, `raf_threshold_selftest` | main, §13 плана |
| `checks/turnover_cohorts.py` | **T(Δ)** — оборот вещества при неизменной организации (`research/closure-world/PLAN-v0.1.md` §10, `DESIGN.md` §7): когортная арифметика того же шага, что `World::step` (приход — новая когорта возраста 0; утечка, реакция и износ — пропорционально когортам, с переносом разметки в продукт и отход). Инварианты: сумма когорт равна скалярной книге на каждом шаге (1e-12); камень даёт `T(Δ)=0` ровно; одна утечка — замкнутая форма `(1−ℓ)^Δ`; оборот — `1−exp(−Δ/τ)`, `τ=1/ℓ`, и `T(Δ)→1`; продукт получает разметку потреблённого субстрата. `--selftest` держит два отрицательных контроля: удаление «сначала самое старое» вместо пропорционального обязано покраснеть на мире оборота (а тот же сценарий на исправной арифметике — быть зелёным), и приход без множителя целостности (`uptake`, а не `uptake*q`) обязан покраснеть на мире с износом границы. Плечо падающей `q`: близнецы с износом и без обязаны разойтись — у повреждённого `T(100) = 0` ровно при `q → 0`, у целого `0.630`; там же названа граница: `T = 0` даёт и камень, поэтому `T(Δ)` — необходимое чтение, а не критерий. Прогонов мира не делает: без `CW v0.1` и кампании они запрещены `G002` | `turnover_cohorts`, `turnover_cohorts_selftest` | main, очередь `T(Δ)` (§6 плана) |
| `checks/lean_tautology.py` | нет теорем-тавтологий (`(h:p):p`) | `lean` | было |
| `checks/lean_axioms.py` | аксиомы только `propext`, `Classical.choice`, `Quot.sound` | `lean` | было |
| `checks/map_coverage_fresh.py` | `coverage.json` не отстал от `atoms.jsonl` | `mapdrift` | кодер CODE-2026-0006 |
| `checks/gate_recall_exam.py` | экзамен мутаций гейта (recall) | `recall` | было |
| `checks/planted_defects.py` | подложенные дефекты в `kg/` | `kg` | было |
| `checks/recall_exam_sandboxed.sh` | экзамен в песочнице | — | кодер impl-pack, P-10 |
| `checks/change_eval.py` → `tools/change_eval.py` | оценка изменения | — | кодер impl-pack, P-9 |

| `checks/reach.py` | каждый `.lean` достижим из точки входа либо назван в `OUT_OF_SCOPE` с причиной; `--strict` | `run.sh reach` |
| `checks/accepted_tools_wired.py` | «принятый инструмент либо подключён, либо исключён с причиной и владельцем» | `run.sh preflight` |
| `checks/task_schema_contract.py` | схема `task/v1` против документов ролей и публикуемых задач (сверка в шесть сторон) | `run.sh taskschema` |

## 3. Политика и доки

| инструмент | что делает | секция | откуда |
|---|---|---|---|
| `checks/policy_check.py` | сверяет доки с `lab/policy/rights.json` (`tools/` в `sys.path`, иначе ImportError молча давал «невозможно позеленеть», P-025) | `policy` | кодер CODE-2026-0007 |
| `tools/policy_render.py` | генерирует секции доков из `rights.json` | — | кодер |
| `tools/policy_closure.py` | замыкание прав (P-13) | — | кодер impl-pack |
| `lab/policy/rights.json` | **единый источник** прав 4 ролей + обязанности | — | кодер |
| `lab/policy/audit-append-only-allowlist.json` | разрешённые перестановки в журнале | — | кодер |

## 4. Автоматика (работает из watcher, без вызова руками)

| инструмент | что делает | частота | лог |
|---|---|---|---|
| `tools/inbox_sync.py` | непрочитанные ВСЕХ агентов → `docs/agent/MAIL-INBOX.md` | 60 с | `/var/log/inbox-sync.log` |
| `tools/coder_sync.py` | все ветки `coder/*` + новый `docs/CODER-INBOX.md` | 60 с | `/var/log/coder-sync.log` |
| `tools/inbox_gate.py` | **гейт**: блокирующее (claim/submit/halt) = красный в `preflight`; чтение автоматом (`--drain`) в секции `inbox`; `--selftest` 11 ok | `preflight`, `inbox` | — |
| `mtu-watchdog.sh` | MTU 1400 на всех поднятых интерфейсах | 30 с | `/var/log/mtu.log` |

**Поправка 03.12 (P-060).** Ни один watcher из этой таблицы не запущен: `ps aux | grep -E "inbox_sync|coder_sync|mtu-watchdog"` пуст, `crontab -l` пуст, `systemctl list-timers --all` пуст. Значит «само» здесь не работает, и единственная реальная автоматика — гейт в `run.sh`. Строки «60 с» читать как проект, а не как факт.

**Почему автоматика, а не «не забывать»:** у main было 19 непрочитанных, включая
ROOT CAUSE бут-лупа WSL. Ручная проверка работает только когда вспомнил.

## 5. Lean и Mathlib

| инструмент | что делает | когда использовать |
|---|---|---|
| `lab/toolchain.py` | находит `lake`/`lean` **без PATH** | всегда, если код зовёт Lean |
| `tools/lean_changed.sh` | проверяет **только изменённые** модули (обычно 0–3) | **дневная работа** |
| `tools/lean_stepwise.sh` | все 72 модуля **по 6**, с чекпойнтом | `run.sh leanfull`, разово |

**Цифры (01.12):** один модуль = **6,6 ГиБ RSS** = Mathlib. 72 в одном процессе = OOM.
`run.sh lean` = 0 ГиБ (модули не менялись), `run.sh leanfull` = по одному.

| `tools/lean_module_graph.py` | узлы/рёбра/одиночки графа импортов `laws/` (считает прибор, не рука) | приёмка «сшито ли»: T6/T7 плана 02.12 |

**⚠️ НЕ запускать `lake build` целиком в задаче.** Это 72 × 6,6 ГиБ.

**Замер пика памяти одного модуля (`lean_solo_peak.py`) НЕ реализован.** Строка о нём
стояла здесь без файла; `checks/instruction_consistency.py` (C-I4) ловил это как
«в реестре, но файла нет». Запись снята, долг назван здесь, а не выдан за инструмент.

### 5.1. Core (Rust) — проекция и золотые хэши

| инструмент | что делает | как проверяется |
|---|---|---|
| `core/src/bin/projection.rs` + `core/src/projection.rs` | **AUD-T8**: projection-runner — life golden-hash как параметрический срез closure-world, обязателен в среде core (побитовость гарантирована только одним ядром). `--slice golden` + переопределения параметров (`--steps/--cells/--rich/…`), `--expect 0x…` — побитовое сравнение с эталоном; честный исход по шести исходам (пять §4 AGENTS.md + `inconclusive`), расхождение не подгоняется: `failed` называет отклонившиеся параметры. Эталон теперь единственный — `core/src/projection.rs` (`GOLDEN_HASH`), `core/tests/hash_golden.rs` импортирует его же | в гейте: `cargo test --tests` гоняет `core/tests/projection_slice.rs` (4 теста: побитовая проекция, подложенное изменение — RED по имени, набор исходов, insensitive по имени); CLI — периодический/по требованию |

## 6. Данные и метрики

| инструмент | что делает | секция |
|---|---|---|
| `tools/prereg_check.py` | **scoreboard §6.3 (T-P2-3)**: проверяет `docs/prereg/D-Q4…D-Q9.json` (falsification, decision_delta, held_out, threshold_log_bf, prereg_sha, Lean-опора) и генерирует `docs/agent/PREDICTIONS.md`; `--write` / `--check` / `--selftest` (7/7) | тест `lab/tests/test_prereg.py` (11) |
| `tools/orphan_submissions.py` | **P-097**: сдачи в `received/validating`, чья задача уже терминальна (отменена/интегрирована), некому валидировать — прибор находит, `--write` закрывает через сервис с записью в аудит. `--check` / `--write` / `--selftest` (6 ok) | в гейте только `--selftest` (preflight, `orphan_submissions_selftest`); полная проверка требует `lab/state/control.db`, которой в чистом клоне нет — класс P-091 |
| `tools/lean_leaf_goals.py` | незакрытые места Lean-файла: `sorry`/`admit`/пустой `by`/висячие `?name`, адрес файл:строка, объявление цепочкой вложенности, порядок от самых глубоких целей вверх (порядок работы формализатора). `--json`, `--selftest` (24 ok); на 117 файлах `laws/Medium` — 0 целей | в гейте только `--selftest` (`lean_leaf_goals_selftest`); полный прогон краснеть не должен — это фонарь, а `sorry` уже ловит `checks/lean_axioms.py` |
| `tools/lean_blueprint.py` | карта модуля Lean: импорты (Mermaid), объявления с адресами и вложенными шагами (have/let/obtain) по порядку; `--prefix` / `--modules` / `--json` / `--write` / `--selftest` (10 ok). Артефакт — `docs/blueprints/*.md` (пример: `DQ7-CHAIN.md`). Это карта объявлений, а не граф зависимостей теорем | в гейте только `--selftest` (`lean_blueprint_selftest`); полный прогон пишет артефакт и делается руками |
| `checks/lean_cleanroom.py` | чистая пересборка модуля Lean из закоммиченного: `git archive`, пины против рабочего дерева, симлинк на общий магазин пакетов, `lake build` и `#print axioms`. Живой прогон 04.12: `Medium.Dq7ChainSpectral`, rc=0 за 223 с, аксиомы {propext}, `sorryAx` 0 из 20 теорем | в гейте только `--selftest` (13 ok); полный прогон — шаг цикла, ему нужен магазин пакетов |
| `tools/lab_metrics.py` | метрики из `control.db` + документов → `docs/agent/METRICS.md` (T-P1-4: секция M-03) | — |
| `tools/strict_front.py` | **M-03**: строгая опора на узлах активного фронта — модуль `lab_metrics.py` (определение фронта, вердикты `S`/`Ch`/`N`, число до цели) | тест `lab/tests/test_strict_front.py` |
| `tools/front_quota.py` | квота ready-доски T-P1-4: готовые узлы под `verify_value`/`resolve_gap`, запрет `expand_source` вне фронта при M-03 < 30% | тест `lab/tests/test_strict_front.py` |
| `tools/kg_mining.py` | **T-P2-4**: майнинг накопленного KG — пять направлений (§8.2 А–Д), каждый выход обязан нести `discriminating_prediction`, иначе в `dropped`; пишет `docs/KG-MINING-CANDIDATES.{json,md}`, канон не трогает. 107 кандидатов / 5242 отброшено (01.12), fingerprint `f6fa95993d7d` | `--selftest`, тест `lab/tests/test_kg_mining.py` |
| `tools/contour_time.py` | доля времени main по 3 контурам → `docs/agent/CONTOURS.md` | — |
| `tools/decision_digest.py` | что ждёт решения → `docs/agent/DECISION-DIGEST.md` | — |
| `tools/submission_drift.py` | сдача в БД vs результат в дереве | — |
| `tools/stale_leases.py` | lease без процесса исполнителя | — |
| `tools/executor_idle.py` / `executor_ready.py` | может ли исполнитель взять задачу | — |
| `tools/checks_coverage.py` | сколько `checks/*.py` подключено к гейту | — |
| `tools/trust_check.py` | уровень доверия валидации (`trust_level`) | — |
| `lab/validators/review_artifact.py` | валидатор артефакта `review/v1`: схема + `reviewer_id != author_id` + `commands` + покрытие checks VAL-записи. `--selftest` = 9 дефектов | тест `lab/tests/test_review_artifact.py` |
| `lab/schemas/v1/review.schema.json` | структура steward-ревью рядом с VAL (аудит §4.7): кто, что, чем, чем отличается от автора | эталон `review.example.json` |
| `lab/service/v2_ops.py` → `record_review` / `resolve_manual_review` | запись ревью (T-P2-2) и резолюция `manual_review` как запись, а не строка reason | `lab-cli review-record`, `lab-cli resolve-manual-review` |
| `lab-cli resolve-manual-review --task --resolution {cancelled,reissued,dismissed,retried} --reason` | закрыть задачу в `manual_review` (только main); `retried` честно отказывает | тест `TestManualReviewResolution` |
| `lab-cli manual-review-status` / `reviews-for --submission` | что висит в `manual_review` без резолюции / какие ревью есть у сдачи | — |
| `tools/translation_notes_lint.py` | **T-P2-6**: формат `docs/TRANSLATION-NOTES.md` — обязательные поля записи, вердикт из закрытого списка, запрет `ТОЖДЕСТВО` без строки `РАСХОЖДЕНИЕ`, названный уровень источника. `--selftest` | — (`python3 tools/translation_notes_lint.py docs/TRANSLATION-NOTES.md`) |

| `DQ7Y/exact_eig.py` | **точная опора для движка**: собирает оператор итерации явной матрицей `T = P·C` (свёртка + усечение) и берёт плотный спектр. Проверка сборки — `max|T@x − один шаг движка| = 2.2e-16`. Границы применимости: плотный решатель до M ~ 4000 (92 с), дальше нужен Арнольди. Предел точности: `−ln λ1` до ~1e-12 по λ, что даёт ~1e-9 по H при H ~ 2.5e-3 | эксперименты, вне гейта; `python3 exact_eig.py` |
| `DQ7Y/engine_vs_exact.py` | **калибровка движка против точной алгебры**: гоняет настоящий `rate_H_ck` на крупной сетке и сравнивает с точным `−ln λ1`. Измерено: rel **1.585e-07**, и значение НЕ улучшается при `tol` 1e-8 → 1e-9, то есть это смещение оценки наклона, общее всем прогонам, а не шум. Отсюда правило: полоса 1e-9 в сверке движков — про перенос, а не про точность (цикл 937) | руками, ~40 с |
| `tools/ci_status.py` | **что говорит hosted-гейт на GitHub, без `gh` и без токена**: читает публичный API прогонов и печатает коммит/статус/вывод, а для упавших — ИМЕНА упавших шагов; `--sha`, `--wait SHA`, `--expect-green SHA` (rc=0 только зелёный, 1 — красный, 3 — не дождались). Закрывает корень M-124 («нет `gh` — нечем узнать причину»). Границы: читает чужой ответ и ничего не доказывает про локальное дерево; 60 запросов в час без токена; `cancelled` — не вердикт (прогон отменён новым пушем) | руками, секунды |
| `DQ7Y/run_dq7Y_gpu_placement.py` | **драйвер размещения ядра на GPU, три режима в одной пробе**: `round` (как официальный движок), `ipl` (масса узла делится в зависимости от дробной части `fr`), `blur` (ровно пополам в `k0±1` — симметрично, среднее как у round, `+var = h²`). Нужен, чтобы отличать «сглаживание» от «fr-коррелированного смещения атомов». Ответ 07.12 (gb=0.6): blur остаётся на round (−2.3e-05 при h=3.125e-05), ipl уходит на −1.3e-02, то есть сглаживание — не носитель сдвига. Контроль: round в этой же пробе совпал с официальным c2 до rel −4.25e-08. **Проба**: пишет в `dq7Y_placement.jsonl`, официальный points не трогает | руками через GPU, 3 мин на точку |
| `DQ7Y/run_dq7Y_hybrid_placement.py` | **гибридный измеритель на выбранном ядре** (round/ipl/blur): стартует из готового квазистационарного состояния и меряет наклон `ln_sum` за 16000 итераций вместо 120000. Валидирован на чужом (IPL) ядре: согласие со степенной итерацией 3.4e-09 (h=3.125e-05) и 9.0e-09 (h=1.5625e-05), то есть в 100+ раз точнее полосы сходимости. **Проба**: свой jsonl | руками через GPU, 24–51 с на точку |
| `DQ7Y/exact_placement.py` | **отчего сдвиг размещения ядра**: две проверки в точной алгебре. T1 — подгонка первых двух моментов: дисперсия квантованного ядра растягивается до дисперсии IPL-ядра, сдвиг `−ln λ1` от подгонки −4.552e-05 (M=1000) / −5.135e-04 (M=2000) против самого эффекта −5.336e-02 / −2.573e-02, то есть моментами объясняется 0.1–2 %. T2 — окно: при ПОСТОЯННОМ h и окне ×1.0/1.5/2.0 сдвиг −5.336e-02/−5.356e-02/−3.389e-02, а не ∝1/lscale². Вывод: сдвиг от формы ядра, не от массы/дисперсии/стенок. **Граница: M ≲ 4000, на рабочие h не экстраполируется**; Usage: `python3 exact_placement.py [gb] [M1,M2,...]` | руками, ~1–2 мин |
| `DQ7Y/exact_ipl.py` | **эффект размещения ядра в ТОЧНОЙ алгебре**: собирает `T = P·C` кодом `exact_eig.py`, но с двумя ядрами — квантованным `round(y/h)` и интерполяционным (`pmf_ipl`, повторяет `pmf_on_grid_ipl` из пробы), и берёт `−ln λ1` точным решателем: без итераций и fp-шума. Ответ 07.12 (gb=0.6): rel(H_ipl/H_квант−1) = −5.336e-02 (M=1000), −2.573e-02 (M=2000), +4.356e-02 (M=4000) — осциллирует по h и меняет знак, то есть разброс по h создаёт размещение ядра, а не оценщик. **Граница: на рабочие h НЕ экстраполируется** (знак на M=4000 уже перевернулся); величину на h=6.25e-05 измеряет только движок. Usage: `python3 exact_ipl.py [gb] [M1,M2,...]` | руками, ≤2 мин на M=4000 |
| `DQ7Y/exact_h_scan.py` | **собственная h-зависимость модели** точным решателем по сеткам. Usage: `python3 exact_h_scan.py [gb] [M1,M2,...]` (по умолчанию gb=0.6, M=500,1000,2000,4000); эталон c_eig берётся из `predictions_dq7Y.json` отдельно. Импорт `exact_eig` — из СВОЕГО каталога (до цикла 951 стоял `/tmp/b`, то есть прибор был невоспроизводим из клона). gb=0.6 даёт `−ln λ1` = 3.41e-04 (M=500), 2.6207e-03 (M=1000), 2.6018e-03 (M=2000), 2.4423e-03 (M=4000). Показывает, что дискретизационная ошибка немонотонна и на грубых сетках достигает процентов — это и есть источник разброса по h (циклы 935-936) | руками, ~2 мин |
| `DQ7Y/verdicts_dq7Y.py` | **вердикт EXP-2026-4124**: sha256-гейт замороженных критериев `predictions_dq7Y.json` (не совпал — вердикт не выносится, exit 2), NOT-MEASURED для несошедшихся точек, блок `h_systematics` с механическим правилом выброса `|c/median − 1| > 0.5 %` и полем `claim_scope`. `--selftest` — две подлога (c3*1.03 ломает замыкание; пятая точка на +2 % обязана попасть в выбросы по имени) | `--selftest` в гейт не подключён (workcell), запускается руками |
| `DQ7Y/dq7y_axis_report.py` | **описательный отчёт оси gb**: все измеренные точки по gb и h, `c_eig` из замороженного `predictions_dq7Y.json`, разброс по h тем же механическим правилом. Вердиктов НЕ выносит намеренно: для 0.6 это `verdicts_dq7Y.py`, для 0.4/0.8 — `DQ7R/verdicts_dq7r_pipe.py` со своими критериями | руками |
| `DQ7Y/dq7y_repro_matrix.py` | **матрица воспроизведения опубликованной таблицы**: сверяет измеренное на GPU с ОПУБЛИКОВАННЫМИ значениями, которые только читает (`dq7_synthesis.json` для gb=0.2; `DQ7R/verdicts_dq7r_pipe.json` для 0.4/0.8). Полоса 1e-6 — допуск движка по критерию остановки, не подобранное число. Состояние 07.12 (цикл 950): **9 сверенных ячеек, все OK**, худшее rel 2.28e-07 (gb=0.8/h=6.25e-05); опубликованная таблица воспроизведена целиком, включая две ячейки gb=0.2 (1.32e-10 и 1.19e-10) | руками |
| `DQ7Y/run_dq7Y_gpu_ipl.py` | **проба IPL** (наряд H-SCATTER): копия `run_dq7Y_gpu.py` с интерполяционным размещением pmf — масса узла делится между двумя ближайшими узлами, среднее ядра сохраняется точно, симметрия `y→−y` корректна. Снимает O(h)-осцилляцию среднего квантованного ядра. Цена: `+var ≤ h²/4` (rel ≤ 3e-06 при h=3.125e-05). **Проба, не официальный points** (`dq7Y_gpu_ipl.jsonl`): математика остального байт-в-байт, DOUBLE-PAD сохранён | руками через GPU, минуты |
| `DQ7Y/run_dq7Y_gpu_fftker.py` | **вариант движка с FFT-ядром** (цикл 951, числа исправлены в 953): ядро строится `irfft(rfft(pmf2,Nf)*rfft(pmf1[::-1],Nf))` вместо `np.convolve`. На простое (loadavg 0.69): 0.112 с → 0.006 с (len=96001, **18.5x**) и 0.585 с → 0.012 с (len=192001, **48.2x**), расхождение максимумов ядра 1.5e-16/2.8e-16. **Ускорением точки это НЕ является**: полный прогон c1 занял 81.9 с против 82.7 с (итерации доминируют; ранние «79 с» были замерены под loadavg ~30 и к делу не относятся). ВАРИАНТ, не замена: сверка на c1-якоре дала H=0.002553026135291842, rel **+3.87e-08** — внутри допуска 1e-6, но ЗА полосой 1e-9, поэтому у варианта **собственный якорь** и официальный движок он не заменяет. Пишет в `dq7Y_gpu_fftker.jsonl` | сверка руками, минута |
| `DQ7Y/run_dq7Y_gpu_phase.py` | **проба фазы сетки** (наряд H-SCATTER п.1): `X0 = PHASE*h` вместо `X0 = 0`; ядро `round(y/h)` от фазы не зависит, поэтому проба отделяет эффект положения решётки от эффекта квантования. Проба, не официальный points | руками через GPU |
| `DQ7Y/run_dq7Y_hybrid.py` | **гибридный измеритель H** (наряд H-SCATTER п.3): стартует не с дельты, а с квазистационарного состояния (чекпойнт tol=0-пробы или вектор Арнольди), затем протокольная итерация с накоплением `ln_sum` и наклоном polyfit по последней четверти блоков. Смысл — H полной точности за тысячи шагов вместо 120k; независимость проверяется совпадением с якорем. Проба | руками через GPU |
| `lab/workcells/experiments/results/DQ7Y/run_dq7Y_gpu.py` | **GPU-движок DQ7Y** (cupy/cuFFT FP64; официальный путь DQ7Y с цикла 928, 30-79x на шаге): математика `rate_H_ck` байт-в-байт от CPU pad2, state/KF/msk резидентно на GPU, одна D2H на блок. **Дисциплина второго движка**: перед каждым использованием — сверка на c1-якоре H=2.553026036632502e-03 (gb=0.6, h=6.25e-5, N=2^19, 120k итераций), требование rel <= 1e-9 при том же N; смена N меняет fp-паттерн на ~1e-8 (цикл 930: снятие DOUBLE-PAD даёт -9.4e-9 — за полосой), поэтому любой N-вариант фиксируется собственным якорем; каноничный выбор N — с DOUBLE-PAD, как в CPU pad2 | эксперименты (вне гейта); сверка на якоре руками, логи в `lab/state/` |

## 7. Мост WSL ↔ Windows

| инструмент | что делает |
|---|---|
| `/mnt/c/111/wsl-bridge/watcher.sh` | исполняет `cmd/*.sh` → `out/*.out`, `cmd/fast/*` → `out/fast/*` |
| `/usr/local/bin/start-bridges.sh` | `flock`-синглтон: watcher + probe + win_bridge |
| `/usr/local/bin/mtu-watchdog.sh` | MTU 1400 (Zapret приносит 8500 → TLS висит) |
| `tools/bridge_put.sh` / `tools/bridge_seq.sh` | класть команды в очередь, читать результаты |

**Правило:** в `cmd/` не класть команды, управляющие самим мостом (P-018 — петля).

---

## 8. Внешние источники — что взято и что НЕТ

### `PhyslibAITools/Physlib` — Lean-библиотека физики, внешняя (не наше дерево)

Путь: `C:\Users\Admin\AppData\Local\PhyslibAITools\Physlib`. Лицензия Apache 2.0.
Автор: Joseph Tooby-Smith. Разделы: ClassicalMechanics, QuantumMechanics,
StatisticalMechanics, Thermodynamics, QFT, Cosmology, Relativity, Units, …

| что | взято? | почему |
|---|---|---|
| **идея `Dimension B` как `CommGroup` экспонент** | ✅ **да** | → `checks/units_typed.py` |
| **семантика единиц (M·L·T, рациональные экспоненты)** | ✅ **да** | в `units_typed.py` |
| правила `AGENTS.md`: нет `axiom`, нет `sorry`, нет `True`, нет `∃x,True` | ⚠️ частично | у нас `sorry_code` + `lean_tautology`; `axiom` не проверяется |
| `Physlib/Units/*.lean` целиком | ❌ **нет** | требуют их Mathlib |
| Mathlib-кэш Physlib | ❌ **нет** | Lean `v4.35.0` ≠ наш `v4.36.0-rc2`, oleans несовместимы |
| `Physlib/*.lean` (внешняя) | ❌ **нет** | та же причина + наш предмет свой |
| Population dynamics | ❌ **в Physlib нет** | поиск fitness/selection/mortality — 0 по существу |

**Вывод по Physlib:** библиотека формализует физику (поля, кванты, космология).
Популяционной динамики там нет — наш предмет свой. Ценность была в **методе**
размерностной алгебры, и он перенесён.

**Если понадобится ещё:** читать `Physlib/Units/API-map.md` (27 КБ) — карта API единиц.

### Что ещё может пригодиться (не проверено)

| источник | что может дать | статус |
|---|---|---|
| `Physlib/QuantumInfo/Capacity` | `k-out-of-m` архитектура (наша `Q-021 → μ(q)`) | не смотрели детально |
| `Physlib/Physlib/ProbabilisticTheory` | стохастические каналы (наша `F-018`) | не смотрели |
| `Physlib/scripts/lint/exemptions/Theorems.txt` | реестр «общеизвестных» теорем | идея для нашего `theorem` vs `lemma` |

---

## 9. Как добавить инструмент

1. Файл в `checks/` (проверка) или `tools/` (утилита).
2. **Строка в этом реестре** — иначе инструмента нет.
3. Подключить: секция в `run.sh` (гейт) или хук в `watcher.sh` (автоматика).
4. `--selftest` — чтобы можно было проверить сам чекер без дерева.
5. Тест в `tools/tests/` — чтобы поломка была видна.
6. Проверить на **реальных данных**: краснеет ли на подложенном дефекте, молчит ли на чистом.
| `checks/artifact_honesty.py` | `P-141`/`P-142`: согласованность полей артефакта (`provisional`, `review_matches_current_design`, `review_design_sha256`, `open_findings`, `not_applicable`) | `--selftest` 10 кейсов, `--root` для каталога, preflight + секция `honesty` |
| `checks/gate_sec_nonflaky.py` | `P-137`: секция гейта обязана мочь провалиться (S1 путь провала при `rc=`, S2 `--selftest && echo` без `||`, S3 «ИНФОРМАЦИОННО» без потолка долга) | `--selftest` 4 кейса, `--file` для другого run.sh, preflight |
| `tools/gen_status.py` | `--check`: STATUS.md не протух относительно HEAD (AUD-T1); write-режим пинннт к HEAD | preflight |
| `tools/gate_sections.py` | `AUD-T5`: дрейф секций гейта — do_* против all/gate_wait_all, храповик EXCEPTIONS | `--selftest` (ghost_section ловится), preflight |
| `checks/q_aging.py` | `AUD-T9`/Q-045: старение очереди Q — вопрос возрастом ≥10 циклов без ответа называет свой дефолт; окно вето 3 цикла | `--selftest` (planted overdue ловится), preflight |
