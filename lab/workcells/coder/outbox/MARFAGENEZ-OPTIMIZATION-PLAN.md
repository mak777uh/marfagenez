# MARFAGENEZ — ПЛАН ОПТИМИЗАЦИИ БЕЗ ПРОПУСКОВ

**База измерений:** `origin/master 14749850` (2026-12-01, «policy: главный использует своих субагентов автоматически»). **База ветки:** `6ffaa14b` — master ушёл на 3 коммита за час (2 lit + PROBLEMS); `TASK_ID_RE` и схема не менялись, CODE-дефект на `6ffaa14b` сохраняется.
**Источник:** аудит владельца (P0 0.1–0.9, P1 1.1–1.10, P2 2.1–2.7, три системных паттерна, «что не менять», решения владельца) + сверка с `docs/audit/2026-12-01-PLAN.md` и `docs/audit/2026-12-01-consolidated-audit.md`.
**Режим:** read-only проверка по worktree `/tmp/audit-wt`; живые ветки и `control.db` не трогались.
**Граница честности:** всё, что нельзя проверить по этому репозиторию (другие репозитории, GitHub API, литература без полного текста, состояние машины), помечено `🌐 external-unverified`. Такие пункты не используются как обоснование изменений.

---

## 0. Вердикт (десять строк)

1. Методологическое ядро сильно и **не подлежит переписыванию**: пять исходов, три контроля, хэши плеч, арифметика/предсказания до прогона, `N/A ≠ PASS`, append-only, lease/fencing, DOI-гейт, честные отрицательные результаты.
2. Главный дефицит — **не число агентов, формул и тестов, а проверенное понимание на единицу цены**. Поэтому план режет дубли правил, делает сводки генератами и связывает каждую задачу с частью «слона».
3. Наука упёрлась в носитель: кожи/границы как состояния нет, ремонт второго порядка невозможен по построению, `income` — не драйв. Это подтверждено `README.md:48,105–108,175–177`, `GOAL.md:43`, `POSITIVE.md:1092–1131,1198–1218`.
4. Контур доверия описан, но не исполняется машиной: `lab/CHARTER.md:102` прямо перечисляет отсутствие runner, sandbox, `git apply`, trusted gates, криптоаутентификации и ancestry.
5. Инструкции дублируются и ведут по длинному пути: `docs/INDEX.md:28–46` (≈1 385 строк до первого действия) при готовом коротком `docs/000–008` (288 строк); `AUTONOMY.md` 25 КБ, `PROTOCOL.md` 61 КБ.
6. Сводки отстают от источников: `docs/agent/METRICS.md` пиннится к `fdbe85fc`, а master — `14749850`; `README.md:106` ссылается на `organism.rs:297–301`, а `sustains` — на строке 513; `INDEX` обещает AGENT_STATE 344 строки, реально 144.
7. Гейт красный на текущем master: `log_check` (2 коммита без записи), `doc_numbers` (73 против 78), `protocol_checks` (5 проверок без строки в PROTOCOL). Плюс новый дефект: 19 вызовов `preflight_check`, а баннер печатает 18.
8. **Новое, чего не было в аудите:** департамент `code` влит (`68116ef4`), но `TASK_ID_RE` и `new_task_id` не содержат `CODE`. Живая проба: `CODE-2026-0011` + `department=code` → `BadRequest`; `KG-2026-0101` + `department=code` → опубликована; `EXP-2026-0901` + `department=knowledge` → опубликована. Это остаток X-05/C-34 и ложная приёмка K-3.
9. Внешние числа (C-39 Kim et al., портфельные 0.9837/ICC 0.955, GitHub-гигиена) **не проверены** и не могут быть обоснованием; их место — отдельный реестр с DOI/датой или удаление.
10. Порядок исполнения: **правда приборов и идентичность → координатор и роли → носитель и наука → интегрированная модель → MAS-бенчмарк и sandbox → автоматизация**. Ни один пункт аудита не выброшен; матрица §2 перечисляет все.

---

## 1. Что измерено на 14749850 (воспроизводимые команды)

| проверка | команда | результат |
|---|---|---|
| preflight | `bash run.sh preflight; echo rc=$?` | `rc=1`; `PREFLIGHT_RED: провалились: log_check doc_numbers protocol_checks` |
| журнал | `python3 checks/log_check.py --no-test-count` | 2 коммита после последней записи: `14749850`, `09aea4ed`; frozen 394 |
| числа | `python3 checks/doc_numbers.py` | `BRIEF-for-models.md` и `LAWS.md`: 73 против 78 |
| протокол | `python3 checks/protocol_checks.py` | 5 без строки: `audit_append_only.py`, `finding_lint.py`, `map_coverage_fresh.py`, `sorry_code.py`, `statement_lint.py` |
| баннер preflight | `grep -cE '^\s*preflight_check ' run.sh; grep -n 'PREFLIGHT_GREEN' run.sh` | 19 вызовов; `639: echo "PREFLIGHT_GREEN: 18 проверок"` |
| CI checkout | `grep -n 'actions/checkout' -A3 .github/workflows/gate.yml` | `actions/checkout@v4` без `fetch-depth: 0` |
| тесты | `python3 -m unittest discover -s lab/tests -t .` | `Ran 124 tests ... OK (skipped=1)` |
| метрики | `docs/agent/METRICS.md` | HEAD `fdbe85fc` (старее master), integrated 184, cancelled 46, ready 5, claimed 1, oldest ready 822 мин, trust manual 13, формулы с Lean 3/32, AGENT_STATE 144 |
| KG | `kg/reachability-report.json` | 163 вывода: 6 reachable, 133 no-link, 11 no-source, 13 isolated; граф 1206 узлов/915 рёбер, 114 изолированных узлов, 4 новых (L-109…L-112) |
| литература | `literature/coverage.json` | 112 записей: full_text_examined 18 (16,1%), fragment_read 78, abstract_read 11, secondary_only 5; locator 99, без locator 13; `papers/` 85 файлов |
| CODE-идентичность | проба `ControlPlane2.publish_task` (ниже) | `CODE-2026-0011/code` → `BadRequest`; `KG-2026-0101/code` → опубликована; `EXP-2026-0901/knowledge` → опубликована |

Проба идентичности (точный воспроизводимый скрипт; временная БД, живую не трогает):

```python
import pathlib, tempfile, sys
sys.path.insert(0, '.')
from lab.service.v2_ops import ControlPlane2
LEASE = {"ttl_seconds":120,"heartbeat_seconds":30,"max_attempts":3,"max_lease_seconds":200}
def task(tid, dept):
    return {"id":tid,"department":dept,"title":tid,"write_scope":["results/"],
      "spec":{"mode":"verify_value","required_evidence":["quote"]},
      "validators":[{"profile":"knowledge-map-v1","version":"1.0.0"}],
      "dependencies":[],"lease":dict(LEASE),"priority":5,"base_commit":"6a9fa461",
      "network_profile":"none","budget":{"cpu_seconds":600,"ram_bytes":1,
      "disk_bytes":1048576,"network_allowlist":[]},"tags":[]}
d=pathlib.Path(tempfile.mkdtemp(prefix="idprobe-")); cp=ControlPlane2(d/"c.sqlite3",
  artifacts=d/"art", wall=lambda:1e6, mono=lambda:1e6); cp.init()
for tid,dept in [("KG-2026-0101","code"),("CODE-2026-0011","code"),("EXP-2026-0901","knowledge")]:
    try: cp.publish_task(task(tid,dept)); print("PUBLISHED",tid,dept)
    except Exception as e: print("REJECTED",tid,dept,type(e).__name__,e)
```

Фактический вывод: `PUBLISHED KG-2026-0101 code`, `REJECTED CODE-2026-0011 code BadRequest: task id не по контракту`, `PUBLISHED EXP-2026-0901 knowledge`.

---

## 2. Матрица трассировки: каждый пункт аудита → свидетельство → вердикт → изменение → приёмка

Обозначения вердикта: ✅ подтверждено; ◐ частично/с уточнением; ✳ уже реализовано (аудит устарел); 🌐 external-unverified (по этому репо не проверяется).

### 2.1. P0 аудита (0.1–0.9) + остаток X-05

| # | пункт аудита | вердикт | свидетельство в репо | изменение | приёмка | owner | зависит от |
|---|---|---|---|---|---|---|---|
| 0.1 | Кожи нет, ремонт 2-го порядка невозможен, `income` — не драйв; нужны KLD-тест, `t_break`, псевдогеометрия | ✅ | `README.md:48,105–108,175–177`; `GOAL.md:43`; `POSITIVE.md:1092–1131,1198–1218`; `core/src/compartment.rs`, `core/src/skin.rs` существуют отдельно, в `Life/World` не включены | (а) KLD-тест на существующих трассах — без правок ядра; (б) после `Compartment` — `t_break = ln(B0/Bmin)/k_deg` и `σ=B/X^(2/3)` с контролем «запрет деления → смерть от разрыва»; каждый — через контракт §1–6, предсказание до прогона | (а) число KLD в `docs/FINDING-*`, ноль = драйв декоративен; (б) три контроля fires/silent/specific; вердикт из пяти исходов | exper + main | Compartment (2.2), приказ владельца на прогоны |
| 0.2 | KG: 163 вывода, достижимы 6; 133 no-link, 11 no-source, 114 изолированных; база на 96% не связана | ◐ уточнение | `kg/reachability-report.json`: 163 вывода, `counts={reachable:6,no-link:133,no-source:11,isolated:13}`; 114 — это **узлы графа**, а не выводы; 4 новых изолированных: L-109…L-112 | поднять `S5-orphan-cure`; при ingest новый claim без support-ребра → явный `orphan` + авто-задача; reachability — в METRICS как тренд | `python3 tools/kg_reach.py --write` + `checks/kg_edges.py`; доля reachable растёт неделю; 28 вопросов `kg/eval` прогнаны | main + knowledge | 1.8 (генерация METRICS) |
| 0.3 | Кодер стоял: «задача в базе ≠ задача у исполнителя»; письма без ack; 790 файлов в inbox; CODER-QUEUE пишется руками | ◐ | `tools/inbox_sync.py` и `tools/coder_sync.py` есть (watcher, 60 с); `docs/CODER-QUEUE.md:5` всё ещё ведёт задачу 0010, хотя `statement_lint.py`/`finding_lint.py` уже в `run.sh`; METRICS: unacked 0, ready 5, claimed 1 | генерировать проекцию очереди из `control.db` (расширить `coder_sync.py`), ack — событие БД, просроченный `requires_ack` → эскалация; ротация `inbox/` | CODER-QUEUE обновляется генератором, не рукой; возраст старейшего не-ack < SLA; 0010 закрыт | main | 0.4, 1.6 |
| 0.4 | AGENT_STATE рассинхронизируется; ручная сводка — источник дрейфа; генерировать из БД+журнала+METRICS | ✅ | `docs/agent/AGENT_STATE.md` начинается с §1, без шапки «сгенерировано»; 144 строки; `INDEX.md:44` обещает 344; история — `AGENT_STATE-ARCHIVE.md` | генерировать `AGENT_STATE.md`; человек пишет только `DECISION-DIGEST`; `log_check` проверяет свежесть генерата | 5 циклов без ручных «синхронизаций»; `checks/log_check.py` краснеет на устаревший генерат | main | 1.8 |
| 0.5 | Вход ≈1 300+ строк; 000–008 есть, но INDEX §1 ведёт по длинному; бюджет ≤400 строк + счётчик | ✅ | `docs/INDEX.md:28–46`: README ~520, GOAL ~220, AGENTS ~155, WORK-LOOPS ~200, WHERE-WE-ARE ~290, AGENT_STATE ~344; затем AUTONOMY/PROTOCOL; `docs/000–008` = 288 строк | сделать 000–008 единственным обязательным входом; INDEX §1 переписать на него; PROTOCOL/AUTONOMY/LESSONS — справочники; `checks/onboarding_cost.py` | новый агент по 000–008 оформляет пробный прогон без PROTOCOL; счётчик ≤400 | main | — |
| 0.6 | herness: CI-workflow не включён; residual net.py; CI-PASS не заявлен | 🌐 | это другой репозиторий; в marfagenez `.github/workflows/gate.yml` есть, но без `fetch-depth: 0` | действие владельца по herness; в marfagenez — `fetch-depth: 0` + `checks/ci_workflow.py` проверяет глубину | hosted run на HEAD зелёный либо known-red с датой; `ci_workflow` ловит shallow | owner + main | — |
| 0.7 | GitHub-гигиена: description/topics/license, репозиторий `-`, pinned | 🌐 | GitHub API/внешние репозитории; по дереву не проверяется | действие владельца; в репо — только `PORTFOLIO-RULES.md` (2.4) | API: description/topics/license у трёх репо; `git clone` по новому имени | owner | 2.4 |
| 0.8 | Q-029: семантика смерти при отрицательной энергии в Chain/Division не решена | ✅ | `docs/QUESTIONS.md:542–551`: статус «открыт», «не меняем семантику» | решение владельца + параметрическая теорема с явными условиями, затем EXP | Q-029 закрыт записью; тест канонической смерти в обеих моделях | owner + main | — |
| 0.9 | Миграции v8/v9 применены без прогона тестов | ◐ | suite есть: `test_v2_ops.py:111,125` (v3/v5), `test_control.py:427,561`; специфичных v8/v9 фикстур нет; 124 теста OK | pre-commit/CI: diff `lab/schema.py` → обязательный `unittest` на копии БД со старых версий; без этого commit блокируется | «забыть» test → красно; v10 проходит по процедуре §21 | main | — |
| **X-05** | **Остаток:** департамент `code` влит, но `CODE-*` нельзя опубликовать; `KG-*` с `department=code` проходит; префикс не связан с департаментом | ✅ новое | `lab/service/control.py:694`: `TASK_ID_RE = ^(?:(?:EXP|MATH|KG)-\d{4}-\d{4}|[PS][A-Za-z0-9._-]+)$`; `common.schema.json:72–76`: `new_task_id` без `CODE` и **0** `$ref`; `lab/tests`: 0 упоминаний `CODE-`; `docs/audit/2026-12-01-PLAN.md:55–58` K-3 «✅ ВЫПОЛНЕНО», приёмка «CODE-2026-0101 проходит полный цикл» | (1) добавить `CODE` в `TASK_ID_RE`; (2) добавить `CODE` в `new_task_id` и обновить описание; (3) тесты: `CODE/code` публикуется, `KG/code` и `EXP/knowledge` отклоняются; (4) alias `KG-2026-0101 → CODE-2026-0001` — отдельным решением, не в этом патче | проба из §1: `CODE` PUBLISHED, `KG/code` REJECTED, `EXP/knowledge` REJECTED; `unittest` зелёный; K-3 переоткрыт/дописан | main (schema/service) + coder (тест/чек) | — |

### 2.2. P1 аудита (1.1–1.10)

| # | пункт аудита | вердикт | свидетельство в репо | изменение | приёмка | owner | зависит от |
|---|---|---|---|---|---|---|---|
| 1.1 | Контур доверия на бумаге: нет trusted runner, sandbox, `git apply`, trusted gates, криптоаутентификации, ancestry | ✅ | `lab/CHARTER.md:102` дословно; Integration API журналирует, но не делает Git; P2 `formulas-lean-v1` не зарегистрирован | минимальный trusted runner: отдельный worktree + pinned profiles + отдельный UID, сначала `code-v1` и `experiments-v1`; в METRICS строка `enforcement: manual, N validations` | подложенный патч в PROTECTED → `escalate_to_main`; `record_validation` только runner; red-team фикстура | main + owner (sandbox §14) | 2.3 |
| 1.2 | Правила продублированы в 4–5 местах; дрейф уже был (P-4) | ✅ структурно | `AGENTS.md` §1–6, `PROTOCOL.md` §1–8, `AUTONOMY.md` §1.2/§10, `docs/WORK-LOOPS.md` §2, `lab/MAIN.md` §12/14/15; `tools/policy_check.py` сверяет только rights.json | реестр правил как данные (id, формулировка, how, check); AGENTS/PROTOCOL/MAIN-выжимки генерируются; распространить policy_check на эксперимент | `checks/rules_sync.py`: документ ≠ реестр → FAIL; проба «правка MD без реестра» краснеет | coder + main | 0.5 |
| 1.3 | Литература: 112 записей, 18 полных текстов (16%), 78 fragment; фантомные ссылки; корневая расходимость снята по аннотациям | ✅ | `literature/coverage.json`: 112, 18/78/11/5, locator 99, без locator 13, `papers/` 85 | дочитать 5 первичек (Chao 2010; Kirkwood/disposable soma; Haaland 2019; Kolchinsky–Wolpert 2018; Egbert 2013) до `LIT-reproduced` или честного «не воспроизвели» | full_text_examined ≥23; по каждому из 5 — вердикт с цитатой; DOI/title/year-гейт | main + lit | — |
| 1.4 | Lean: 317 теорем, 11 тавтологий удалено, 306 не проверены; recall 6/8; 3/32 формул связаны; f64 не доказан | ✅ | `docs/agent/METRICS.md`: 3/32; `checks/lean_mutation.py` отсутствует; `docs/agent/GATE-RECALL.md` 6/8 | mutation-аудит выборки; расширить `lean-formula-links.json` до всех формул со статусом; property-based сверка Rust↔ℝ для f64 | `checks/lean_mutation.py --selftest`; доля связанных растёт; recall ≥7/8 | coder + formulas | — |
| 1.5 | Три стенда пересекаются; D-Q12 уже измерен в morphogenesis (0.9837); нет портфельного refs search | 🌐 | в marfagenez `D-Q12` есть, но статья/ledger morphogenesis — другой репозиторий; `grep -ri 'refs search'` в marfagenez пуст | портфельный `refs search` + правило 0 в AGENTS; секция «что уже измерено в соседях»; разделить вопросы стендов | дизайн D-Q12 без ссылки на article 028 → changes_requested; поиск находит «копирование» | owner + main | 2.4 |
| 1.6 | main делает объёмную работу сам; метрики латентности/first-pass/возвратов lease не собираются | ✅ | `tools/lab_metrics.py:102–117`: board, by_dept, oldest_ready, trust, agents, leases, unacked, chain, formula_links; нет latency/first-pass/lease-return/cost/impact | `lab_metrics v10`: латентность Decision, idle, first-pass, доля lease-возвратов, accepted с полной цепочкой, сбывшиеся предсказания, KG reachability, recall; доля коммитов main в checks/tools против coder | METRICS содержит все поля §7; алерт «main пишет код при живом coder» | coder + main | 0.3 |
| 1.7 | MAIN растёт патчами; .dsh-switchman в .gitignore, коммитится -f; заметки вне репо | ◐ | `.gitignore:39: .dsh-switchman/`; MAIN §19–22; внешние пути заметок по дереву не проверяются | инциденты → PROBLEMS + правило в реестр; брифы → `docs/briefs/` с INDEX; тупик: SYNTHESIS-readings + «перепиши вопрос одной строкой» | `git add .` берёт все брифы; чистый клон не теряет артефакты; вход в тупик ≤10 мин | main | 1.2 |
| 1.8 | Сводки отстают системно: coverage, AGENT_STATE, README-числа | ✅ | METRICS HEAD `fdbe85fc` vs master `14749850`; README:106 «297–301» vs `organism.rs:513`; INDEX:44 «344» vs 144 | авто-реген при записи источника (ingest-hook); гейт свежести — страховка; распространить `map_coverage --check` на METRICS/MAIL-INBOX/AGENT_STATE/reachability/coverage | проба: lit-ингест без регена → гейт красный **и** hook уже отработал; ноль fix-forward за неделю | main | 0.4, 1.6 |
| 1.9 | Машина — узкое место: WSL-дампы, C: <1.5G, MTU 8500, lake вне PATH, .lake 13G | 🌐 | состояние машины по репо не проверяется; в `run.sh` нет секции `doctor` (grep пуст); P9 sparse-pin уже сделан | `run.sh doctor`: PATH lake/lean, MTU, C: free ≥10G, висячие процессы, /dev/shm, WSL-дампы; большие бандлы — в blob-store, в git манифест+sha | doctor ловит 4 оплаченных инцидента на подложенных дефектах; git-репо не растёт от бандлов | main + owner | — |
| 1.10 | Нет `lab/workcells/graph/ROLE.md`; 46 cancelled из 238 (19%); ready 822 мин; 1 claimed при 7 агентах; standing-шаблоны плодят занятость | ✅ | `ls lab/workcells`: coder/experiments/formulas/knowledge, graph отсутствует; METRICS: 46/238, 822 мин, 1 claimed, 7 агентов; `WORK-LOOPS.md:135` «импакт = новизна × дешевизна» — не число | дописать ROLE.md graph (из rights.json); ввести impact-rate (integrated → FINDING/узел KG/связь); standing-шаблон без научного вопроса не публиковать | METRICS: impact-rate; cancelled-доля ↓; ready-возраст < SLA; graph ROLE.md сверен policy_check | main + knowledge | 1.6 |

### 2.3. P2 аудита (2.1–2.7)

| # | пункт аудита | вердикт | свидетельство в репо | изменение | приёмка | owner | зависит от |
|---|---|---|---|---|---|---|---|
| 2.1 | Позиционирование: все 4 результата — известные рамки; нет ставки «точные константы/критерии»; очередь не привязана к GOAL §8 | ◐ | `GOAL.md:192–210` — критерий «получилось» есть; явной ставки и поля «Слону» в задачах нет | в GOAL — ставка «точные константы и вычислимые критерии там, где литература качественна» + L-037; каждая задача называет часть слона и что изменится в понимании | 100% задач имеют строку «Слону»; доля «ещё одно значение параметра» → 0 | owner + main | 0.2, 1.3 |
| 2.2 | Индивид vs популяция: COT∧RAF слаб (Beer 2015 статичный блок проходит); shared-core нет; индивидуация/прекарность не внедрены | ◐ | `core/src/compartment.rs` и `skin.rs` — отдельные миры, не в `Life/World`; интегрированной модели нет | интервенционное замыкание (§9.11): нокаут реакции → ΔV; семантическая информация Kolchinsky–Wolpert на трассах; после 1.3 | блок Beer **не** проходит; формозная реакция в CSTR — не проходит; живая модель — проходит; три контроля | main + exper | 0.1, 1.3 |
| 2.3 | Sandbox/изоляция — открытый параметр CHARTER §14; доверие организационное, не машинное | ✅ | `lab/CHARTER.md` §14 (runtime, образы, UID, quotas, токены, retention) | минимальный sandbox: отдельный worktree + UID + rlimits; QEMU-комната herness — прототип, не строить заново | red-team: запись вне write_scope / чтение секрета / подмена agent_id — все три ловятся; отчёт в METRICS | owner + main | 1.1 |
| 2.4 | Три AGENTS.md, три философии; язык RU/EN рассинхронизирован; единица репликации | 🌐 + ◐ | в marfagenez `AGENTS.md` есть; портфельного `PORTFOLIO-RULES.md` нет; другие репо не проверяются | портфельный реестр: push/публикация, секреты, negative results, язык (документы RU, коммиты EN — решить один раз), единица репликации (мир, не seed); линтер | policy_check сверяет все AGENTS с реестром; проба RU-коммит → предупреждение | owner + main | — |
| 2.5 | Планы вне git (`C:\Users\Admin\.qoder\plans\...`; мастер-копия на мосту) | 🌐 | внешние пути; в репо `docs/plans/` нет | все планы/очереди → `docs/plans/`; мост — транспорт; внешние пути — через environment-card | grep: ноль абсолютных внешних путей как источников истины; план в дереве | main | 1.7 |
| 2.6 | Статдисциплина разная; confirmatory введён 30.11, легаси не переписан; топ-10 POSITIVE не ретро-аудирован | ✅ | `AGENT_STATE-ARCHIVE.md:539–541`: v3, environment_id/regime, held_out, log_bf, optimal_set, MDE, Q-018; `docs/MDE-POWER.md`; `docs/PREDICTIONS.md` есть, scoreboard нет; топ-10 не аудирован | ретро-аудит топ-10 POSITIVE по контракту; scoreboard предсказаний; портфельный стат-контракт (единица — мир, ICC, MDE, occupancy-контроль, stopping rule) | топ-10 имеют confirmatory-запись или «legacy, не использовать»; scoreboard генерируется; постдикция не считается | main + exper | 1.6 |
| 2.7 | Журнал 1.7 МБ / 12.6k строк; append-only на 50 коммитов; читать хвост — ок, но рост линейный | ✅ | `docs/agent/AGENT_LOG.md`: 12 623 строки, 1 705 830 байт; `log_check.py` проверяет 50 коммитов | ротация по месяцам с hash-chain через границы файлов (prev_event_hash последнего → первый нового); audit_append_only проверяет цепочку целиком | правка события в закрытом месяце → FAIL; активный журнал ≤~200 КБ | main | — |

### 2.4. Три системных паттерна аудита → машинные контроли

| паттерн | подтверждение | контроль | приёмка |
|---|---|---|---|
| «Прибор льстит себе» | `PREFLIGHT_GREEN: 18` при 19 вызовах; METRICS HEAD старее master; README 297–301 vs 513 | каждый генератор метрики обязан иметь planted-defect пробу; каждая метрика — единица измерения + confound-контроль | `checks/preflight_manifest.py` + инъекция 20-го вызова → красный; METRICS pin = HEAD; README-числа из генерата |
| «Сводка отстаёт от источника» | AGENT_STATE 144 vs INDEX 344; coverage регенерируется вручную; METRICS пин fdbe85fc | реген в момент записи источника (ingest-hook), гейт — страховка | проба: ингест без регена → hook отработал и гейт красный; ноль fix-forward за неделю |
| «Единица репликации» | marfagenez: environment_id/regime, MDE по межсредовой дисперсии; morphogenesis: ICC 0.955 — 🌐 | портфельный стат-контракт: единица — мир, не seed; MDE; occupancy/density-контроль | третий стенд не платит снова: контракт в `PORTFOLIO-RULES.md` и проверяется в дизайне |

---

## 3. Последовательность P0–P5 (что делать, в каком порядке, что не делать)

### P0 — правда приборов и идентичность (0–7 дней; без науки, но разблокирует всё)

1. **G-01. Гейт-зелёный (proposal 15, main):** закрыть 3 красных preflight; добавить 5 строк в PROTOCOL; `fetch-depth: 0`; журнал — только новые коммиты, историю не переписывать.
2. **G-02. CODE-идентичность (proposal 16, main + coder):** `CODE` в `TASK_ID_RE` и `new_task_id`; тесты `CODE/code`, `KG/code`, `EXP/knowledge`; K-3 переоткрыть до зелёной пробы.
3. **G-03. Баннер preflight:** считать динамически (19 → 20 после нового чека), не печатать литерал; `checks/preflight_manifest.py --selftest`.
4. **G-04. Очередь и статус:** `CODER-QUEUE.md` — 0010 закрыт (`statement_lint`/`finding_lint` уже в `run.sh`); проекция из БД, не рука.
5. **G-05. Пути и дубли:** `ONBOARDING-CODER-AGENT.md` и `AUTONOMY.md` — убрать `/root/marfagenez` для кодера; `PROBLEMS.md` — переименовать второй P-013; `METRICS.md` перегенерировать; README 297–301 → 513; INDEX 344 → 144.
6. **G-06. K-3 residual note:** в `docs/audit/2026-12-01-PLAN.md` — «влито, но CODE-публикация не работала; остаток X-05».

**Не делать в P0:** не трогать `literature/map/`, `kg/`, `laws/`, `docs/FORMULA-*`, `lab/MAIN.md`, `lab/CHARTER.md`, `.coord/`, `control.db`; не переписывать журнал; не пушить в master.

### P1 — координатор, роли, метрики (1–2 недели)

1. **C-01. main как координатор:** доля коммитов main в `checks/tools` против coder — в METRICS; fallback 60 мин — числом; алерт «main пишет код при живом coder».
2. **C-02. Реестр правил:** `checks/rules_sync.py` + генерация выжимок AGENTS/PROTOCOL/MAIN; policy_check расширить.
3. **C-03. Роль graph:** `lab/workcells/graph/ROLE.md` из rights.json; role-cards генерируются.
4. **C-04. Метрики v10:** латентность Decision, idle, first-pass, lease-return, cost/accepted, impact-rate, KG reachability, recall, predictions scoreboard.
5. **C-05. AGENT_STATE — генерат;** DECISION-DIGEST — рука.
6. **C-06. Очередь/ack:** проекция из БД, ack-событие, эскалация; ротация inbox.
7. **C-07. Миграции:** тест на копии БД со старых версий при diff `lab/schema.py`.

### P2 — носитель и наука (2–4 недели)

1. **S-01. Compartment в core:** E, q, A, D, C, R; платная кожа; ремонт 2-го порядка; калибровка I-011/014/015/017; фазовая диаграмма (γ, cR).
2. **S-02. KLD-тест драйва** на существующих трассах — можно начинать сразу, без правок ядра.
3. **S-03. `t_break` и псевдогеометрия** после Compartment; контроль «запрет деления → смерть от разрыва».
4. **S-04. KG orphan-cure:** ingest-контракт, reachability-тренд, `kg/eval` 28 вопросов.
5. **S-05. Литература:** 5 первичек до `LIT-reproduced`/честного отказа; full_text ≥23.
6. **S-06. Lean:** mutation-аудит, link-манифест, f64 property-based.
7. **S-07. D-Q4…D-Q9** — только по приказу владельца, в порядке `AGENT_STATE.md:71–80`.

### P3 — интегрированная модель, индивид, статистика (1–2 месяца)

1. **I-01. IntegratedWorld:** Compartment + Skin + Life + World; граница как состояние; отходы/круговорот; наследование организации.
2. **I-02. Интервенционное замыкание** вместо RAF-подсчёта; семантическая информация на трассах.
3. **I-03. Confirmatory scoreboard:** `docs/agent/PREDICTIONS.md` + генератор; ретро-аудит топ-10 POSITIVE.
4. **I-04. Портфельный стат-контракт:** мир как единица, ICC, MDE, occupancy, stopping rule.
5. **I-05. Портфельный реестр правил** + refs search.

### P4 — MAS-бенчмарк, sandbox, автоматизация (2–3 месяца)

1. **M-01. MAS benchmark (дизайн §5):** A0 main-only, A1 main+specialists, A2 decentralized; 12 задач × 2 класса; метрики accepted/hour, first-pass, error amplification, cost, latency; 3 прогона; C-39 — только после DOI.
2. **M-02. Sandbox:** отдельный worktree + UID + rlimits; red-team экзамен.
3. **M-03. Trusted runner:** code-v1 и experiments-v1; formulas — после trust roots.
4. **M-04. Динамический параллелизм:** по типу задачи, не «больше агентов».

### P5 — долгосрочно (не начинать до P1)

1. Ротация журнала с hash-chain через файлы.
2. Авто-реген всех сводок; ноль ручных «синхронизаций».
3. Портфельные планы в git; environment-card вместо абсолютных путей.
4. Machine-check делегирования и стоимости на accepted результат.

---

## 4. Пофайловые изменения (кто, что, чем принимается)

| файл | изменение | owner | приёмка |
|---|---|---|---|
| `run.sh` | gate-green: `log_check`/`doc_numbers`/`protocol_checks`; 5 строк; `fetch-depth` не здесь; динамический счётчик preflight; `doctor` | main | `bash run.sh preflight` → `PREFLIGHT_GREEN: 19 проверок`, rc=0 |
| `checks/log_check.py` | не переписывать историю; новые коммиты называют себя; shallow → явный FAIL | main | `git rev-parse --is-shallow-repository` → FAIL, не «зелено» |
| `.github/workflows/gate.yml` | `actions/checkout@v4` + `with: fetch-depth: 0` | main | `checks/ci_workflow.py` проверяет глубину; hosted run |
| `checks/ci_workflow.py` | + проверка `fetch-depth: 0` (или явный shallow-FAIL) | coder/main | подложенный shallow → WRONG |
| `PROTOCOL.md` | 5 строк для `audit_append_only.py`, `finding_lint.py`, `map_coverage_fresh.py`, `sorry_code.py`, `statement_lint.py` | main | `protocol_checks.py` rc=0 |
| `docs/BRIEF-for-models.md`, `docs/LAWS.md` | 73 → 78 (или генерат) | main | `doc_numbers.py` rc=0 |
| `lab/service/control.py` | `CODE` в `TASK_ID_RE`; (P1) проверка префикс↔департамент | main | проба §1: CODE PUBLISHED, KG/code REJECTED |
| `lab/schemas/v1/common.schema.json` | `CODE` в `new_task_id`; описание; решить: `$ref` или удалить как мёртвое | main | `python3 -c`: CODE match=True; 0 мёртвых определений |
| `lab/schemas/v1/task.schema.json` | `priority`: FIFO → приоритет; (P1) связь `id` с `department` без `allOf/if` (валидатор их не поддерживает) | main | существующие задачи валидны; новые — по канону |
| `lab/validators/profiles/experiments-v1-1.0.0.json` | `predictions_controls`: «все предсказания подтверждены» → «предсказания и контроли проверены; исход может быть отрицательным» | main | формулировка не conflates confirmation/validity |
| `docs/ONBOARDING-CODER-AGENT.md` | `/root/marfagenez` → `/home/mak777uh/marfagenez`; `control.db` → очередь/сервис | main | grep: 0 `/root` в кодерском онбординге |
| `AUTONOMY.md` | убрать `/root` и `git push` как универсальный путь; ссылка на PORTFOLIO-RULES | main | grep: 0 `/root/marfagenez` |
| `docs/PROBLEMS.md` | второй `P-013` → новый id | main | `grep -c '^### P-013' = 1` |
| `docs/agent/METRICS.md` | перегенерировать; pin=HEAD; поля v10 | main | `tools/lab_metrics.py --check` rc=0 |
| `docs/agent/AGENT_STATE.md` | генерат из БД+журнала+METRICS; ≤250 строк | main | 5 циклов без ручных синхронизаций |
| `docs/CODER-QUEUE.md` | 0010 закрыт; проекция из БД; proposal 16 | coder | нет stale-задач; N+1 блок |
| `docs/INDEX.md` | §1 → 000–008; бюджет ≤400 | main | `checks/onboarding_cost.py` ≤400 |
| `docs/PREDICTIONS.md` / `docs/agent/PREDICTIONS.md` | один канон + scoreboard; `prereg_sha`, `held_out`, `log_bf`, outcome | main | генератор; постдикция не считается |
| `tools/lab_metrics.py` | v10 поля (§2.2 1.6) | coder | METRICS содержит все поля |
| `checks/lean_mutation.py` | mutation-аудит + selftest | coder | мутация ломает proof; selftest |
| `checks/rules_sync.py` | реестр правил ↔ MD | coder | правка MD без реестра → FAIL |
| `checks/onboarding_cost.py` | счётчик обязательного чтения | coder | ≤400 |
| `checks/preflight_manifest.py` | число вызовов = баннер; уникальные имена; selftest | coder | инъекция 20-го → FAIL |
| `checks/task_identity.py` | префикс↔департамент; alias; selftest | coder | CODE/OK, KG/code FAIL, EXP/knowledge FAIL |
| `lab/workcells/graph/ROLE.md` | роль графа из rights.json | main | policy_check; ROLE существует |
| `core/src/compartment.rs`, `skin.rs`, `organism.rs` | интегрировать в `Life/World`; граница как состояние; отходы; наследование | main + exper | фазовая диаграмма; три контроля; тесты |
| `literature/coverage.json` | реген после 5 первичек | main | `tools/lit_coverage.py --check` rc=0 |
| `kg/reachability-report.json` | реген; orphan-cure | main | reachable ↑; 0 новых isolated |
| `docs/audit/2026-12-01-PLAN.md` | K-3 residual; K-4/5/6 статусы (уже сделаны) | main | таблица не врёт |

---

## 5. MAS-бенчмарк (дизайн; внешние числа не использовать)

**Цель:** измерить, где мультиагентная архитектура реально лучше, а где — дороже и ошибочнее, на **наших** задачах.

- **Архитектуры:** A0 — main-only; A1 — main + специалисты (текущая); A2 — децентрализованная (swarm) как контроль.
- **Задачи:** 12 задач × 2 класса: параллелизуемые (независимые проверки/обзоры) и последовательные (зависимая цепочка дизайн→прогон→анализ).
- **Метрики:** accepted/hour; first-pass acceptance; error amplification (ошибок на accepted); cost (agent-minutes + токены); latency p50/p95; duplicate work.
- **Контроли:** один base commit, один набор моделей, 3 прогона, предрегистрация гипотезы: A1 > A0 на параллельных; A1 ≥ A2 на последовательных; A2 даёт больше error amplification.
- **Приёмка:** `tools/mas_bench.py` + `docs/agent/MAS-BENCH.md`; числа воспроизводимы; C-39 (Kim et al.) — только после DOI/arXiv и полного текста, иначе принцип помечен «эвристика».
- **Не делать:** не строить swarm «потому что модно»; не менять CHARTER/MAIN на основании непроверенной цитаты.

---

## 6. Память: слои (чего нет и что добавить)

Сейчас память плоская: `AGENT_STATE`, `AGENT_LOG`, `LESSONS`, `FINDINGS`, `METRICS`, `PROBLEMS`, `CODER-QUEUE` + `control.db` + `kg/` + `literature/map/`. Нет явных слоёв, TTL, retrieval и provenance.

| слой | что | кто пишет | что добавить | приёмка |
|---|---|---|---|---|
| working | задача/лиз | исполнитель | task-scoped файл, TTL, автоочистка | не течёт в semantic без review |
| episodic | журнал/история | все | ротация + hash-chain | правка закрытого месяца → FAIL |
| semantic | KG + литература | knowledge/lit | ingest-контракт, orphan-cure | reachable ↑; 0 фантомных ссылок |
| procedural | правила/роли | main | реестр правил, role-cards | документ ≠ реестр → FAIL |

**Не делать:** пятый файл-сводку; один источник истины + генераты.

---

## 7. Continuous Formalization P3–P6 (что уже есть и чего нельзя заявлять)

`lab/CONTINUOUS-FORMALIZATION.md:113–128`: P3–P6 реализованы как one-shot tooling на ветке; P4 не обязателен для публикации; P5 не ходит в сеть; P6 — point-in-time; **тесты не прогонялись в репозитории**, полный регресс и `run.sh all` — outstanding.

- **P3:** link-манифест начинается пустым; 32 формулы без machine-readable statements/units; не выводить связи автоматически.
- **P4:** per-arm predictions, units, falsifier, sensitivity, pairwise distinguishability — прикреплять к задаче; main проверяет до публикации.
- **P5:** только запросы; источник проходит обычную валидацию.
- **P6:** ранжированный backlog; idle snapshot — не mutex.
- **Приёмка:** `python3 -m unittest lab.tests.test_continuous_formalization_p3_p6` зелёный **в репо**; P4 прикреплён к каждой формуле-эксперименту; P3 ≥3/32 с явным статусом; P6 read-only.

---

## 8. Статистическая устойчивость (что подтверждено и что делать)

- Подтверждено: confirmatory v3 (phase, environment_id/regime, held_out, log_bf, optimal_set, MDE по межсредовой дисперсии, Q-018 stopping) — `AGENT_STATE-ARCHIVE.md:539–541`; `docs/MDE-POWER.md`.
- Не подтверждено: ретро-аудит топ-10 POSITIVE; scoreboard предсказаний; портфельный контракт.
- Действия: `docs/agent/PREDICTIONS.md` + генератор; топ-10 — confirmatory или «legacy, не использовать»; единица репликации — мир, не seed; occupancy/density-контроль; постдикция не считается.
- Приёмка: 10 строк со статусом; scoreboard обновляется; дизайн без `held_out`/`log_bf` → changes_requested.

---

## 9. KG: границы применимости (чтобы не льстить себе)

- Область: claim/formula/definition → путь к result data **и** code. Литература сама по себе — не экспериментальный путь.
- Числа: 163 вывода, 6 reachable, 133 no-link, 11 no-source, 13 isolated; граф 1206/915, 114 изолированных узлов, 4 новых (L-109…L-112), baseline 511, delta −397.
- Не смешивать: 114 — узлы графа; 13 — выводы. «No-link» и «no-source» — разные ремонты.
- Действия: orphan-cure при ingest; reachability-тренд в METRICS; `kg/eval` 28 вопросов; не считать механическую ссылку научной поддержкой.
- Приёмка: reachable ↑ неделю; 0 новых isolated; eval прогнан; число в METRICS.

---

## 10. Сверка с `docs/audit/2026-12-01-PLAN.md` (K-1…K-6): не переделывать сделанное

| K | статус в плане | факт в коде | вывод |
|---|---|---|---|
| K-1 мост `CODE-2026-0001` | ✅ integrated `161f0768` | подтверждено | не переделывать |
| K-2 `sorry_code.py` | 🔄 ветка | `checks/sorry_code.py` есть; в `run.sh` preflight; 5 без строки PROTOCOL | добить только PROTOCOL-строку |
| K-3 департамент `code` | ✅ влит `68116ef4`, приёмка «CODE проходит цикл» | `CODE` **не** проходит `TASK_ID_RE`; `KG/code` проходит | **переоткрыть остаток X-05** |
| K-4 `rights.json` + `autonomy.json` | ⏳ не начато | `lab/policy/rights.json` есть; `autonomy.json` нет | не начинать заново; добавить autonomy.json |
| K-5 `trust_level` | ⏳ не начато | миграция v9, `trust_check.py`, METRICS manual 13 | отметить сделано; остаток — runner |
| K-6 `lab_metrics` | ⏳ не начато | `tools/lab_metrics.py` влит | отметить сделано; остаток — v10 поля |

**Правило:** не re-propose K-1/K-2/K-3/K-4/K-5/K-6 целиком; только residuals. Это же — ответ на «план не должен повторять done».

---

## 11. Внешние и непроверяемые утверждения (реестр)

| утверждение | статус | что делать |
|---|---|---|
| C-39 Kim et al., «Towards a Science of Scaling Agent Systems»: 180 конфигураций, +80.9% централизация, −39…−70% мультиагент, error 17.2×/4.4×, 87% | 🌐 в `consolidated-audit.md:123` сам помечен UNVERIFIED; DOI/arXiv нет | DOI hard-gate; иначе удалить числа, оставить «эвристика» |
| Chao 2010; Kirkwood/disposable soma; Haaland 2019; Kolchinsky–Wolpert 2018; Egbert 2013 | 🌐 цитируются, но не все в `full_text_examined` | дочитать до `LIT-reproduced`; иначе «не воспроизвели» |
| morphogenesis: slope 0.9837, ICC 0.955, article 028 | 🌐 другой репозиторий | портфельный refs search; не использовать как локальный факт |
| herness CI scope, residual net.py 503 | 🌐 другой репозиторий | owner action; known-red с датой |
| GitHub description/topics/license/rename `-` | 🌐 GitHub API | owner action; проверить API |
| Машина: C: free, MTU, WSL-дампы, lake PATH | 🌐 environment | `run.sh doctor`; числа не из репо |

---

## 12. Решения владельца (одним пакетом)

1. **Sandbox §14:** runtime/UID/quotas/retention/токены — минимальный вариант (worktree + UID + rlimits).
2. **Язык коммитов:** EN по правилу vs RU по факту — решить один раз.
3. **GitHub:** переименовать `-` → `morphogenesis`; license old17/dsh-stuck-guard; включить herness CI.
4. **Ставка:** «точные константы + вычислимые критерии» vs «новый закон».
5. **Q-029:** семантика смерти при отрицательной энергии.
6. **Alias:** `KG-2026-0101 → CODE-2026-0001` — сохранить как alias с редиректом (D-06), не удалять.

---

## 13. Критерий готовности плана (не «зелёный гейт», а понимание)

- 100% пунктов аудита имеют строку в §2 (26 + 3 паттерна + внешние).
- Каждое изменение имеет команду приёмки и owner.
- Ни один внешний факт не используется как обоснование без DOI/полного текста.
- P0 закрывает три класса: ложь прибора, ложная идентичность, устаревшая инструкция.
- P2 даёт носитель (Compartment) и три дешёвых falsifiable-прогона; P3 — интегрированную модель; P4 — измеренный MAS-бенчмарк.
- «Слон» остаётся критерием: каждая задача называет часть слона и что изменится в понимании.
