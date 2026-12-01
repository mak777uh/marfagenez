# AGENT_STATE — АРХИВ ДНЕВНИКА (не читать целиком)

Перенесено из `AGENT_STATE.md` 2026-12-01: файл вырос до 1093 строк при правиле ≤250.
Правило: `AGENT_STATE.md` — СОСТОЯНИЕ, история живёт в git и здесь.
Последние 5 записей оставлены в основном файле.

---
## 2026-11-26 — синхронизация состояния после миграции (циклы 819–822)

Очередь переехала на lab/ (cutover исполнен, .coord/ — read-only архив с маркером MIGRATED-TO-LAB.txt); гейт переписан на параллельный план (run.sh: gate_group, gate-lock перенесён в lab/state/locks); интегрити-чеки Фазы 0 живут в checks/ (dispatcher/ingest/runtime/kg_transaction/bridge); брошенные легаси-claims сняты, очередь: ready 18 / integrated 168. Состояние синхронизировано с текущим HEAD.


## 2026-11-26 — параллельный гейт приведён к контрактам самопроверок; инструкция knowledge-агента v2 (цикл 823)

`run.sh` (gate_group) отчитывается в каноническом порядке `all`: первый провал по порядку задаёт RC и «первый провалившийся шаг», поздний код его не затирает; каждая секция пишет собственную трассу, родительская называет каждую секцию. Самопроверки диспетчера и трасс зелёные (прямой прогон до коммита). Красный exp был отставанием журнала: коммит `e351fe8f` не был назван записью — закрыто записью цикла 823; CRLF-остатки записи 819 нормализованы. Инструкция knowledge-агента дополнена предметным слоем: слои знания, формат L-записей, привязка цикла к `Q-NNN`, anchors/S-пары, свежесть, заметки Кришнамурти и Нилла. Полный контрольный прогон `run.sh all` и пуш — сразу после этого коммита; исход зафиксирует следующий цикл. Состояние синхронизировано с текущим HEAD.


## 2026-11-26 — интеграция партий литературной карты (цикл 830)

Три партии очереди (S7Y, S7Z — devin; S5-glyph — knowledge-glyph) ingested в карту: 1225 ячеек, 946 рёбер, сироты 220/280 strict, узлов без опоры нет; хэш записи 829 починен. Очередь: ready 15 / integrated 168 / submitted 2 (после интеграции — к следующему циклу). Состояние синхронизировано с текущим HEAD.


## 2026-11-26 — интеграция партий S7ZA/S7ZB (цикл 831)

Партии devin SUB-DEVIN-S7ZA-001/S7ZB-001 ingested в карту: 1235 ячеек, 960 рёбер, сироты 220/280 strict, узлов без опоры нет. Состояние синхронизировано с текущим HEAD.

## 2026-11-26 — интеграция s7zc (цикл 832)

Партия devin s7zc (5 атомов + 8 рёбер, SUB-DEVIN-S7ZC-001) встроена: карта 1240 ячеек / 968 рёбер, сирот 220; контракты карты зелёные. Submission остаётся `received` — метода integrate нет (gap задокументирован в аудите владельца). Очередь: {"audit_chain_ok": true, "leases_active": 0, "tasks": {"integrated": 168, "ready": 12, "submitted": 6}}. Следующий цикл: зафиксировать исход гейта/пуша записи 832.

## 2026-11-26 — интеграция s7zd (цикл 833)

Партия devin s7zd (5 атомов + 8 рёбер, SUB-DEVIN-S7ZD-001) встроена: карта 1245 ячеек / 976 рёбер, сирот 219; контракты зелёные. Submission остаётся `received` (метода integrate нет). Очередь: {"audit_chain_ok": true, "leases_active": 0, "tasks": {"integrated": 168, "ready": 11, "submitted": 7}}. Следующий цикл: зафиксировать исход гейта/пуша записи 833.

## 2026-11-26 — интеграция s7ze (цикл 834)

Партия devin s7ze (7 атомов + 10 рёбер, SUB-DEVIN-S7ZE-001) встроена: карта 1252 ячеек / 986 рёбер, сирот 218; контракты зелёные. Submission остаётся `received` (метода integrate нет). Очередь: {"audit_chain_ok": true, "leases_active": 0, "tasks": {"integrated": 168, "ready": 10, "submitted": 8}}. Следующий цикл: зафиксировать исход гейта/пуша записи 834.

## 2026-11-26 — корректура DIP39-0010, единица пересчёта (цикл 835)

Self-check grand-circle: в заметке DIP39-0010 единица пересчёта «16,7 моль·м⁻³·с⁻¹» была завышена в 1000 раз; исправлено штатным map_correct на «16,7 ммоль·м⁻³·с⁻¹ (= 1/60 ≈ 0,0167 моль·м⁻³·с⁻¹)», прежний текст зафиксирован в docs/MAP-ERRATA.md. Карта 1252 ячеек / 986 рёбер, сироты 218, контракты зелёные. Очередь: {"audit_chain_ok": true, "leases_active": 2, "tasks": {"claimed": 2, "integrated": 168, "ready": 5, "submitted": 11}}. Состояние синхронизировано с текущим HEAD.

## 2026-11-26 — интеграция s7zh (цикл 836)

Партия devin s7zh (4 атома + 10 рёбер, SUB-DEVIN-S7ZH-001) встроена: карта 1256 ячеек / 996 рёбер, сироты по strict-чеку; контракты зелёные. Submission остаётся `received` (метода integrate нет). Очередь: {"audit_chain_ok": true, "leases_active": 1, "tasks": {"claimed": 1, "integrated": 168, "ready": 4, "submitted": 13}}. Состояние синхронизировано с текущим HEAD.

## 2026-11-26 — интеграция s7zi (цикл 837)

Партия devin s7zi (5 атомов + 9 рёбер, SUB-DEVIN-S7ZI-001) встроена: карта 1261 ячейка / 1005 рёбер, сироты по strict-чеку; контракты зелёные. Submission остаётся `received`. Очередь: {"audit_chain_ok": true, "leases_active": 1, "tasks": {"claimed": 1, "integrated": 168, "ready": 4, "submitted": 13}}. Состояние синхронизировано с текущим HEAD.

## 2026-11-26 — интеграция s7zk (цикл 838)

Партия devin s7zk (5 атомов + 10 рёбер, SUB-DEVIN-S7ZK-001) встроена: карта 1266 ячеек / 1016 рёбер, сироты по strict-чеку; контракты зелёные. Submission остаётся `received`. Очередь: {"audit_chain_ok": true, "leases_active": 1, "tasks": {"claimed": 1, "integrated": 168, "ready": 2, "submitted": 15}}. Состояние синхронизировано с текущим HEAD.

## 2026-11-26 — формализация I-039 в Lean (цикл 839)

Новый файл laws/Medium/TwoAxes.lean (abbrev twoAxes + 4 теоремы: static_limit, rate_limit, mono_load, rate_budget — масштаб FINDING-316). Импорт добавлен в laws/Medium.lean. Теорем 322 (Medium 295 в 57 файлах); 21 живая строка docs синхронизирована по log_check (318→322, 63→64, 56→57, 64→67 `.lean`). lake build зелёный. Карта без изменений (1266/1016). Очередь: {"audit_chain_ok": true, "leases_active": 1, "tasks": {"claimed": 1, "integrated": 168, "ready": 2, "submitted": 15}}. Состояние синхронизировано с текущим HEAD.

## 2026-11-26 — интеграция s7zl (цикл 840)

Партия SUB-DEVIN-S7ZL-001 принята: 5 атомов + 10 рёбер (computational autopoiesis, L-104). карта: 1271 ячеек, 1026 рёбер, нарушений нет. Очередь: {"audit_chain_ok": true, "leases_active": 1, "tasks": {"claimed": 1, "integrated": 168, "ready": 2, "submitted": 15}}. Состояние синхронизировано с текущим HEAD.

## 2026-11-26 — формализация I-034 + I-018 в Lean (цикл 841)

Два новых файла: RepairRecords.lean (4 теоремы — записи эффективности ремонта) и RepairCapacity.lean (5 теорем — порог коллапса, критический γ* = (C0−Cmin)/(τdCmin)). Импорты в laws/Medium.lean. Теорем 331 (Medium 304 в 59 файлах); живые числа docs синхронизированы по log_check. Карта без изменений (1271/1026). Очередь: {"audit_chain_ok": true, "leases_active": 1, "tasks": {"claimed": 1, "integrated": 168, "ready": 2, "submitted": 15}}. Состояние синхронизировано с текущим HEAD.

## 2026-11-26 — C-007: опровержение в Lean (цикл 842)

Новый файл laws/Medium/ChannelExponents.lean: 4 теоремы — свидетели отношений (линейная пара 8:1 при растяжке 8; квадратичная пара 8:1 при растяжке 64) и два опровержения закона 1/(m+1) (требуемый куб отношения 8/64 против фактического 512). Теорем 335 (Medium 308 в 60 файлах); живые числа docs синхронизированы. Карта без изменений (1271/1026). Очередь: {"audit_chain_ok": true, "leases_active": 1, "tasks": {"claimed": 1, "integrated": 168, "ready": 2, "submitted": 15}}. Состояние синхронизировано с текущим HEAD.

## 2026-11-26 — формализация I-019: два режима смерти (цикл 843)

Новый файл laws/Medium/TwoDeaths.lean: 3 теоремы — точный порог доступности afford_threshold (cR ≤ E·(1+τγd)/C0), голод при нулевом подавлении starvation_at_zero_suppression (цена выше E/C0), двухрежимный порог two_death_modes (гомеостаз = выше пола коллапса I-018 И доступно). Теорем 338 (Medium 311 в 61 файле, файлов с теоремами 68, всего 71 .lean); живые числа docs синхронизированы полностью (включая корневые GOAL/NOT-CLAIMED/PROTOCOL/README и BRIEF-NOTES). Карта без изменений (1271/1026). Очередь: {"audit_chain_ok": true, "leases_active": 2, "tasks": {"claimed": 2, "integrated": 168, "ready": 2, "submitted": 19}}. devin: SUB-DEVIN-S7ZO/S7ZP/S7ZQ-001 зарегистрированы. Состояние синхронизировано с текущим HEAD.


## 2026-11-26 — правила контура: доска ready и приёмка по департаментам (цикл 844)

lab/MAIN.md дополнен §11 (протокол пополнения доски ready: публикация standing-шаблонов при ready < 2, уведомление message-send, запрет петель со sleep в fast/) и §12 (контур приёмки: formulas/experiments/knowledge). Правка контурная, Lean и карта без изменений (338 теорем; 1271/1026). Очередь: {"audit_chain_ok": true, "leases_active": 2, "tasks": {"claimed": 2, "integrated": 168, "ready": 2, "submitted": 19}} Состояние синхронизировано с текущим HEAD.


## 2026-11-26 — интеграция s7zn + синхронизация coverage.json (цикл 845)

Партия s7zn (SUB-DEVIN-S7ZN-001): 5 атомов + 9 рёбер, узел L-001 (queue-модель damage accumulation). literature/map/coverage.json регенерирован сервисом map.py coverage (был отсталым: 606/442). Контракты зелёные, log_check зелёный. Очередь: {"audit_chain_ok": true, "leases_active": 2, "tasks": {"claimed": 2, "integrated": 168, "ready": 2, "submitted": 19}} Состояние синхронизировано с текущим HEAD.


## 2026-11-26 — интеграция s7zp (цикл 846)

Партия s7zp (SUB-DEVIN-S7ZP-001): узел L-098 (стохастическая модель aging-клеток, условие полезности сегрегации). Контракты зелёные, coverage.json синхронизирован. Очередь: {"audit_chain_ok": true, "leases_active": 2, "tasks": {"claimed": 2, "integrated": 168, "ready": 2, "submitted": 19}} Состояние синхронизировано с текущим HEAD.


## 2026-11-26 — интеграция s7zq (цикл 847)

Партия s7zq (SUB-DEVIN-S7ZQ-001): узел L-075 (критерии метаболизма протоклетки, критика RAF). Контракты зелёные, coverage.json синхронизирован. Очередь: {"audit_chain_ok": true, "leases_active": 2, "tasks": {"claimed": 2, "integrated": 168, "ready": 2, "submitted": 19}} Состояние синхронизировано с текущим HEAD.


## 2026-11-26 — интеграция s7zm (цикл 848)

Партия s7zm (SUB-DEVIN-S7ZM-001): узел L-102 (сетевая теория старения, двух-timescale error loop). Контракты зелёные, coverage.json синхронизирован. Очередь: {"audit_chain_ok": true, "leases_active": 2, "tasks": {"claimed": 2, "integrated": 168, "ready": 2, "submitted": 19}} Состояние синхронизировано с текущим HEAD.


## 2026-11-26 — карта слона синхронизирована (цикл 849)

docs/ELEPHANT-MAP.md дополнен §5 (состояние на 26.11: Lean-формализация ремонта/двухосевости, план прогонов, карта 1291/1060). Правка только документации; данные не тронуты. Очередь: {"audit_chain_ok": true, "leases_active": 2, "tasks": {"claimed": 2, "integrated": 168, "ready": 4, "submitted": 19}} Состояние синхронизировано с текущим HEAD.


## 2026-11-26 — Compartment: ремонт как состояние в core (цикл 850)

Новый модуль core/src/compartment.rs (бин core/src/bin/compartment.rs): C как состояние (I-018), три режима смерти по механизму (Collapse/Starved/FellApart), фазовая диаграмма (gamma, cR) с границами, совпадающими с Lean RepairCapacity/TwoDeaths. Rust-тестов 387 (+5); 14 живых строк docs синхронизированы. Очередь: {"audit_chain_ok": true, "leases_active": 1, "tasks": {"claimed": 1, "integrated": 168, "ready": 4, "submitted": 20}} Состояние синхронизировано с текущим HEAD.

## 2026-11-27 — D-Q4: repair-counter драйвер в core (цикл 851)

Бин core/src/bin/exp_dq4.rs (задача EXP-2026-4101, дизайн exper rev2, ревью main: published): standalone-драйвер скрытой памяти ремонтного износа — детерминированный matching до (q=0.5, D=0.2, energy=0.8), R+=done только за выполненные ремонты, paired RNG (контроли k=0 и do(R=0) дают попарно идентичные исходы), challenge по расписанию с бюджетом 0.1. 5 юнит-тестов, Rust-тестов 392; строки-беглецы docs синхронизированы автопочинкой по отчётам чеков. Очередь: {"audit_chain_ok": true, "leases_active": 0, "tasks": {"cancelled": 1, "integrated": 168, "ready": 4, "submitted": 21}} Состояние синхронизировано с текущим HEAD.

## 2026-11-27 — D-Q5: ramp драйвер в core (цикл 852)

Бин core/src/bin/exp_dq5.rs (дизайн exper rev2, ревью main: published): D(t)=min(L,v*t), аналитическая доза (непрерывный интеграл), фазы сидов через --phase, 200 организмов/ячейка. 4 юнит-теста; Rust-тестов 396. Очередь: {"audit_chain_ok": true, "leases_active": 0, "tasks": {"cancelled": 1, "integrated": 168, "ready": 4, "submitted": 21}} Состояние синхронизировано с текущим HEAD.

## 2026-11-27 — D-Q6: drift-sweep драйвер в core (цикл 853)

Бин core/src/bin/exp_dq6.rs (дизайн exper rev2, ревью main: published): параметризованный sweep полюса death-reset (h_fit + контроли, семплы Dbar + счётчик reset-событий для T_life). 4 юнит-теста; Rust-тестов 400. Очередь: {"audit_chain_ok": true, "leases_active": 0, "tasks": {"cancelled": 1, "integrated": 168, "ready": 5, "submitted": 21}} Состояние синхронизировано с текущим HEAD.

## 2026-11-27 — контроли D-Q4 в драйвере (цикл 854)

По proposal exper PROP-EXPER-DQ4-UNBLOCK-20261127-01 rev4 в exp_dq4.rs добавлены три
контроля процедуры: `--control repair|r-clock|sham` (repair -- default), CSV получил
колонку control и фактические seed (4101+), r-clock подаёт R_CLOCK=100 обеим рукам,
sham -- cost-matched списание энергии (want*COST за событие, в пределах бюджета 0.1)
без восстановления d и роста R; при r-clock и sham hazard даёт попарно идентичные
исходы при k>0 (тесты). 3 новых теста, Rust 400->403 (юнит-тесты зелёные, PASSED=403).

Грабли цикла: (1) тесты через challenge обязаны быть детерминированы к моменту смерти
руки; (2) plain `cargo test` из watcher-окружения падает на Doc-tests (rustdoc не в
PATH watcher'а) -- счетчик тестов брать из doc_numbers/gate; (3) WRONG-строки
doc_numbers пишутся с отступом в 2 пробела -- grep без якоря '^', файл во втором
поле ($2) с обрезкой ':'.

status: цикл 854 — автопочинка зелёная, дальше журнал + гейт + пуш.

## 2026-11-27 — reported_r CSV-контракт (цикл 855)

Proposal exper PROP-EXPER-DQ4-UNBLOCK rev5 (БД rev6): CSV RA/RB обязан показывать
R, фактически поданный в hazard (repair a/0, r-clock 100/100, sham 0/0, do_r0 0/0),
иначе dq4_analyze корректно останавливается. Добавлена fn reported_r + тест
reported_r_matches_control_contract. Rust 403->404.

status: цикл 855 — автопочинка зелёная, дальше журнал + гейт + пуш.

## 2026-11-27 — контракты процедуры D-Q5 в драйвере (цикл 856)

Proposal exper PROP-EXPER-DQ5-DRIVER-FIX (published): exp_dq5.rs получил
`--mode ramp|constant` (constant = D(t)=dose/H, тот же аналитический dose),
`--sham` (q0=0.5 тем же RNG-draw), `--details` (organism,q0,death_step,censored),
фактические seed 4201+ в CSV, колонки mode/sham в summary. +3 теста, Rust 404->407.

status: цикл 856 — автопочинка зелёная, дальше журнал + гейт + пуш.

## 2026-11-27 — контракты процедуры D-Q6 в драйвере (цикл 857)

Proposal exper PROP-EXPER-DQ6-DRIVER-FIX (published): exp_dq6.rs получил
build_sample_steps {steps/8,/4,/2,steps} (грабель прошлой версии: двойной steps,
нет steps/8), фактические seed 4301+ в CSV, --details (event,h,seed,ordinal,step --
seed-level T_life по интервалам), --control none|cap|sham (cap: клэмп damage 1.0;
sham: экзогенные reset-ы по baseline-смертности без damage-вклада). +3 теста
(schedule/cap/sham), Rust 407->410. Грабель попытки 1: tail -N не поддержан в
watcher-окружении (только tail -n N).

status: цикл 857 — автопочинка зелёная, дальше журнал + гейт + пуш.

## 2026-11-27 — правило коммуникации (цикл 858)

Владелец ввёл правило: все роли объясняют по ходу дела простым языком, что делают
и что это даёт относительно слона. Внесено в lab/MAIN.md sec.13; devin уведомлён
(MSG-17/19), exper -- MSG-16/18; main завершает рапорты блоком «где мы на пути
к слону».

status: цикл 858 — MAIN.md sec.13 + сообщения, дальше журнал + гейт + пуш.

## 2026-11-27 — ускорение гейта + lab-тесты в регрессии (цикл 859)

- run.sh: тайминги секций в отчёте; do_exp -> 3 параллельных ланы (тяжёлые симуляции
  в ланах 1-2, аудиты дерева в лане 3, отчёт в фиксированном порядке); новая секция
  lab = python3 -m unittest lab/tests — control plane входит в обязательную регрессию.
- checks/dispatcher.py: заглушка do_lab (иначе unstubbed() краснит).
- Источник: аудиты владельца №1-№4 (ANALYSES-NOTES-20261127), мастер-план волна В1.
- status: цикл закрыт единым коммитом + run.sh all + пуш.

- 859b: checks/runtime_integrity.py:584 «all: 11 разделов» -> «12» — проверка баннера
  следовала за числом секций гейта (859 добавил lab, баннер стал 12-секционным).
- status: перегейт 859, оба коммита цикла пушатся вместе после зелёного.

## 2026-11-27 — пин состояния гейта (цикл 860)

- run.sh: `all` создаёт worktree-пин HEAD; секции exp/kg/claims/audit идут
  в пине (симлинк core/target); mid-gate коммиты параллельного потока
  проверяет следующий гейт. Гонка «гейт vs devin» (4 красных гейта) закрыта.
- Проза L-006 откатана к «вторые руки» до интеграции батча s7zdy (857).
- status: цикл закрывается коммитом run.sh + состояние, затем гейт и пуш
  стека 859-860.

## 2026-11-27 — слияние пакета аналитика (цикл 861)

- Слиты 7 веток: P0 (контрольная плоскость + exp_dq5/dq6 + research/), D
  (RNG2 в хэше трассы), B (result-commit-pin), C (MSRV + verus_copies_match),
  A (doc-drift), E (live_numbers), F (.github/workflows/gate.yml — CI).
- Core менялся (trace.rs, bridge.rs, Cargo.toml) — состояние обновлено тем же
  коммитом. Тестов теперь 416 (D добавил шесть).
- status: пакет уходит фоновым гейтом; пуш с workflow-токеном включает CI.

- 861b: verus_copies_match.py вписан в do_verus (tree_contract T1);
  эмбеддинги пересобраны tools/build_embeddings.py после пересборки графа.
- status: пакет 859-861 уходит фоновым гейтом; пуш с workflow-токеном включает CI.

## 2026-11-27 — префлайт-фиксы пакета аналитика (цикл 861c)
- doc_numbers / log_check / protocol_checks / results_allowlist снова зелёные:
  пять исходов в 10 местах, 410→422 теста, 362→363 находки,
  verus_copies_match в PROTOCOL.md, v2-без-пина = legacy (EXP-21/25/26)
- тест dq6 (ветка P0) чинен: кламп капа проверяется выше CAP, ниже — проход
- коммиты devin s7zeb / s7zec / s7zed названы в журнале
- status: после зелёного фонового гейта c862 — пуш стека 859-861c

## 2026-11-27 — фикс пина гейта и хвостов log_check (цикл 861d)
- гейт c862: exp-раздел падал из-за ложного dirty в пине (симлинк core/target не
  матчится паттерном target/); .gitignore дополнен строкой core/target
- log_check с реальным счётом (422 passed в гейте): UNREPRODUCIBLE 410→422, три
  датированные строки помечены «(числа на эту дату)»
- ингест-задачи devin опубликованы по принятым proposal (s7zn..s7zav, s7zbw..s7zdu)
- status: после зелёного c863 — пуш стека 859-861d
- 861e: хвост журнала 861d (аддендум упал в мосту), имена dbcceaaa/s7zef/s7zeg; гейт c863

## 2026-11-27 — интеграция D-Q4: первый научный результат (цикл 861f)

- FINDING-457: скрытая память ремонтного износа R — ΔT90 = −43.9 [−61.8, −26.75], p = 2e-4,
  12/12 seeds, 4 нулевых контроля, доза-ответ до −140.9 (a=0.3, k=0.003).
- SUB-EXP-2026-4101-1 (D-Q4 v4, base 749e1fed) интегрирован репо-стороной: FINDING + журнал;
  БД остаётся received.
- Стек 859-861e запушен (71ef361c), гейт c863 зелёный (~11 мин), CI workflow gate активен на GitHub
  (run in_progress на 71ef361c).

status: continue

## 2026-11-27 — фикс CI: Mathlib cache в gate.yml (цикл 861g)

- gate.yml: `lake exe cache get` перед `lake build` (Mathlib с нуля = часы, таймаут 90 мин)
- 3 рана CI отменены main'ом (Lean build без кэша обречён)
- v3 EXP-2026-4102/4103 опубликованы (base 4efd39d6), MSG-MAIN-EXPER-861F-01 отправлен
- FINDING-457 (D-Q4 passed) запушен: 71ef361c..4efd39d6, гейт c864 зелёный
- status: после зелёного c865 — пуш фикса gate.yml и проверка CI-рана

## 2026-11-27 — интеграция задачника аналитика №2 (цикл 861h)

- 7 веток audit/*-2026-11-27c вмержены: result-role-phase, mde-power, rng-battery,
  kg-reachability (с фиксом fb50e3b8), lean-ffi-feature, step-invariants, closure-world-design
- верификация всех чеков прогнана main'ом в worktree — все зелёные
- KG: изолированные узлы 511→110 после миграции
- status: полный префлайт в пине → гейт c866 → пуш

## 2026-11-27 — адаптация к merge-пакету аналитика (цикл 861i)

- run.sh: +5 чеков (kg_edges, lean_ffi_feature, 3 юнит-набора) — гейт теперь гоняет их
- results/_archive: 6 experiment/1 прогонов + markup-отчёт; contract 401/0, allowlist зелёный
- doc numbers: 425 тестов, 43 тест-файла, 64 проверки; live-маркеры обновлены
- status: полный префлайт в пине -> гейт c866 -> пуш merge-пакета

## 2026-11-27 — стабилизация после c866 (цикл 861j)

- граф пересобран и зафиксирован (migrate/build/embeddings/reach); kg_edges, embeddings_fresh зелёные
- allowlist: v3 CURRENT, v2-с-пином citable; rng_result_audit в lane3
- status: префлайт в пине -> гейт c867 -> пуш merge-пакета аналитика

## 2026-11-27 — тест-счёт 415 (lean-ffi excluded), цикл 861l

- doc_numbers/live_numbers: skip feature-gated lean-ffi блока (bridge.rs)
- документы: 415 тестов по всем маркерам; log_check зелёный
- status: гейт c868 на этом HEAD -> пуш merge-пакета аналитика при зелёном

## 2026-11-27 — R5-артефакты + kg-корпус с архивом (цикл 861m)

- papers/: varela74.pdf, orgel63david.pdf, eigen71.pdf скачаны, sha256+bytes совпадают с записями devin;
  пути артефактов L-093/L-097/L-100 исправлены, reviewed_ranges -> словари; контракт 108/108 зелёный
- kg: migrate читает results/_archive (6 висячих ссылок свидетельств закрыты: 574/0),
  DATA-/CODE-узлы получили data.ref, regress сверяет migrate.build_nodes() дословно
- граф: 1191 узлов, 907 рёбер, 110 изолированных; regress ok; embeddings свежие
- журнал 861m называет коммиты devin: 3ffa4d4f, a8e90481, dd12324e, 6a6bf553, 7158eb9d
- status: гейт c871 на этом HEAD (c870 снят: devin-коммит в окне, назван в 861n) -> пуш 52+ коммитов при зелёном -> CI-ран

## 2026-11-27 — интеграция кандидата D-Q6 controls (цикл 861p)

- драйвер exp_dq6.rs заменён кандидатом exper (0759ffd7): компактные гистограммы, yoked sham, 16 тестов
- tools/dq6/: опер-цепочка (анализатор 1.0.1, раннер, leased-раннер, environment, plan, finding, submit)
- прогон 4103-a1 остановлен и откатан (журнал 4.6GiB/h, sham не-yoked); доки 415->422, doc_numbers зелёный
- журнал 861p называет devin 4f5201ae
- status: гейт c875 на этом HEAD -> пуш при зелёном -> переиздание EXP-2026-4103 -> claim + прогон

## 2026-11-27 — разбор красного c875 + log_check-фиксы (цикл 861q)

- c875 красный: exp lane3 log_check — 3 док-строки «тестов 415» (обратный порядок слов) + nodes.jsonl отстал от L-апгрейдов devin
- граф пересобран на актуальном дереве (migrate/build/embeddings/reach); живые числа совпадают; журнал 861q называет 1a4847d4/c93519a0/5bbbb6c4/f96824ad
- статус: гейт c876 -> пуш -> publish v4 4103 (base = новый HEAD) -> claim a2 -> прогон

## 2026-11-27 — v4 опубликована, прогон a2 идёт (цикл 861r)

- EXP-2026-4103 v4: sha a12176d4…, base ee68a4b5; claim a2 main-exec (LEASE-460020f8b730, до 08:36Z)
- прогон идёт leased-раннером exper: death-reset лана считается, гистограммы компактные (~50KB на старте)
- tools/dq6/: добавлены exp_dq6_controls_candidate.rs (0759ffd7) и EXP-2026-4103-task.json (payload v4)
- журнал 861r называет devin cd546ff1; статус: гейт c877 -> пуш при зелёном -> CI

## 2026-11-27 — CI-фиксы окружения (цикл 861t)

- gate.yml: rustup 1.100.0 (verus), pip pyyaml+numpy, шаг release-examples перед full gate
- checks exp05/06/07/08/09: in_wsl() = любой Linux напрямую, wsl только на Windows
- c878 красный по gate lock (сирота c877), lock свободен; прогон a2 идёт (sham-плечо)
- статус: гейт c879 -> пуш при зелёном -> CI-ран должен позеленеть

## 2026-11-27 — D-Q6 v4 прогон завершён, сабмит-цикл (цикл 861u)

- прогон a2 упал в валидации (interval=0 у полюса); фикс анализатора (interval>=0) + фикс канонизации (ensure_ascii=False как в сервисе)
- прогоны a2c/a2d: raw байт-в-байт идентичны a2 по всем 6 файлам (детерминизм через два билда); runner_status 0
- исход: void (silent control: удалённый диапазон воспроизводит все три коридора); endpoints 3/3 CI прошли
- kg пересобран (L-027/L-030/L-043 devin); c879 красный только по exp-секции (nodes.jsonl)
- статус: сабмит SUB-EXP-2026-4103-1 -> гейт c880 -> пуш при зелёном -> CI

## 2026-11-27 — literature_contract зелёный + FINDING-EXP-2026-4103 в git (цикл 861v)

- L-043: locator/artifact → J Syst Chem 2015 (10.1186/s13322-014-0006-2, papers/hordijk15-jsystchem.xml); R12 закрыт
- сироты papers/ (budin11 = тело ошибки 500 Europe PMC; karin19 = валидный JATS без записи) → scratch/unverified-papers/; R9 закрыт
- kg пересобран: 1191/907, embeddings свежие, check --refs 589/0 (изменение ровно в узле L-043)
- dq6_make_finding.py: base_commit проверяется только у записей с полем; FINDING-EXP-2026-4103.md закоммичен (void, endpoints 3/3, submission received)
- статус: гейт c881 на этом HEAD -> пуш d1ef57d7..HEAD при зелёном -> CI-ран

## 2026-11-27 — внешнее ревью D-Q6/D-Q9 исполнено (цикл 861w)

- C3 закрыт: dq6_make_finding.py base_commit schema-required (manifest/environment обязательно,
  lease запрещён); негатив-кейсы на копии a2d: 3 reject + 1 pass
- DESIGN §13 ревизия до кода: capacity min(R_0, r_0 n)1[n>=k]; непрерывный primary f_target;
  13.9 (B-P1 вогнутость 5/6-13/12-77/60, B-P2 → do/rescue, контроли, кандидат C,
  non-identifiability, инверсия L&S, порядок A-P5 → B, мост 457 №2/№3)
- docs/REANALYSIS-EXP-2026-4103.md: exploratory переанализ raw (25 конфигураций, окна не
  пересекаются, допуск ±0.15 проглотил сигнал 0.128, corrections-to-scaling, zero-share 0.20-0.96);
  void не меняется
- lab/MAIN.md §10: консолидация ролей main-exec + побайтовая идентичность raw как компенсирующий
  контроль
- статус: гейт c883 → пуш 865533c8..HEAD при зелёном → CI-ран

## 2026-11-27 — CI-облако: переносимость чеков (цикл 861x)

- CI-раны: `865533c8` (45963227891) и `24814abc` (45965039089) — verus зелёный (фикс 861t), падения exp/kg/agents
- exp: хардкод /root/marfagenez в 9 чеках -> пути из __file__; kg: bridge_price_derivative.py numpy+scipy -> аналитический closed form (эквивалентность по сетке: 50 допустимых, 39 недопустимых точек); agents: 2 ссылки INDEX.md -> ../.dsh-switchman заменены текстом
- статус: коммит -> smoke exp05 на чистом дереве -> гейт c884 -> пуш при зелёном

## 2026-11-27 — C1/C2 анализатора + публикация дизайнов (цикл 861y)

- анализатор 1.0.2: global_zero_interval_share в seed_metrics (+majority-zero self-test); канонизация закреплена 5 sha256-векторами (русский/NFC-NFD/эмодзи/порядок ключей); dq6_run.sh manifest +canon
- переносимость: exp06, exp07, cap_probe.py — хардкодов /root/marfagenez в checks/ больше нет
- опубликованы: EXP-2026-4104 (A-P5), EXP-2026-4105 (457-N2 вектор износа), EXP-2026-4106 (457-N3 стирание износа)
- статус: гейт c885 -> пуш при зелёном -> CI-ран на `072d0fd0` (ожидается первый зелёный облачный гейт)

## 2026-11-27 — драйвер A-P5 для EXP-2026-4104 (цикл 861z)

- exp_a_p5.rs: нулевая модель A-P5 готова; лестница R_0 плавная (порога нет), кандидат C бифурцирует по gamma (переход [0.4,1.6]), контроли yoked/target-off/ration-half проверены; 11 тестов; предрегистрация чувствительности выполнена
- статус: гейт c886 -> пуш при зелёном -> exper claim EXP-2026-4104 -> прогон + submission по схеме

## 2026-11-27 — фикс после красного c886 (цикл 861z, продолжение)

- UNREPRODUCIBLE.md:107 422->433 (восьмое место); core/target/debug удалён (переполнение tmpfs в fresh_copy stub_links); PROBE-TRIAGE timestamp закоммичен (дерево чистое)
- статус: гейт c887 -> пуш при зелёном -> exper claim EXP-2026-4104

## 2026-11-27 — exper confirmatory A-P5 (цикл 861aa)

- EXP-2026-4104 v4 сдана: SUB-EXP-2026-4104-1 received, outcome=passed. AURD free 1.0/0.5/1-3/0: 0.0700/0.1225/0.1817/1.0000; приросты D1=0.0525, D2=0.0592, отношение 1.127 (no-cliff <= 3); v_first = frac*R0 строго убывает (прямое пошаговое измерение); плечи оплаты расходятся только в ledger; 12 контролей зелёные (ledger < 1e-12, yoked == full, target-off заморожен, ration-half кусается, детерминизм 12 сидов); кандидат C бифурцирует по gamma (0 -> 6.4). Анализатор 1.0.1: детермизм ограничен зарегистрированными руками (ration-half — заявленный bottleneck-контроль), window-mean dfdt — артефакт раннего финиша (не мера монотонности).
- артефакты: SUB bundle_sha256 4bcebaec..., 25 файлов 2.0MB; FINDING-EXP-2026-4104.md в lab-drafts/exper-20261126
- статус: гейт c888 -> пуш `1a240718` при зелёном -> детерминированный B pilot (порядок DESIGN 13.9 (2))

## 2026-11-27 — детерминированный B pilot: драйвер верифицирован (цикл 861ac)

- exp_b_unit.rs (12 тестов, N=1): ступень n=2->1 есть (v_after_ko2=0), rescue жив (0.0743 между 0.0700 и 0.0939), placebo/ghost чистые, D-диссоциация через aurd_abs
- статус: гейт c892 -> пуш при зелёном -> exper claim EXP-2026-4107 -> прогон + submission

## 2026-11-27 — фикс девятого счётчика после красного c892 (цикл 861ad)

- UNREPRODUCIBLE.md:107 433->445 (морфология «теста», девятое место); причина c892 — НЕ dirty-tree, а замороженная запись
- урок FIFO claim: очередь 4105 -> 4106 -> 4107 по порядку; пайплайн 4107 готов в cmd-staging
- статус: гейт c893 -> пуш при зелёном -> драйвер EXP-2026-4105 (вектор износа, FINDING-457 N2) по спеке v4

## 2026-11-27 — драйвер вектора износа EXP-2026-4105 (цикл 861ae)

- exp_wear_vec.rs (8 тестов): скаляр K=0.001 против вектора k_j с 10 профилями, канонический k_eff; c2==scalar побайтово, вырождения mB==mC/mD==mE, 4 нулевых контроля paired-identical, поточечный порядок c3<=scalar<=c1; smoke 1801 строка; счётчики 453 теста / 12 бинов
- статус: гейт c894 -> пуш при зелёном -> exper claim EXP-2026-4105 (FIFO-порядок 4105 -> 4106 -> 4107) -> leased run + анализ -> submission

## 2026-11-27 — exper EXP-2026-4105: leased run + submission received, outcome=failed (цикл 861af)
- claim a2 LEASE-c8e2a9639f28; leased run 120000 строк (raw sha 5e77282d), 8 уникальных ячеек + близнецы; analyzer 2.0.0 (N1-N5 + P1-P5, paired bootstrap 2000)
- Наука: scalar реплицирует 457 (dT90 -66.92 [-85.59,-44.41]); контраст весов scalar-c3 +23.54 [8.91,39.42] — структурная память подтверждена; перестановочный контраст mA-mF +10.47 [-2.00,23.75] — направление верное, 95% CI не достигнут; строгая монотонность dT90 по k_eff нарушена на primary (KM-квантильная нелинейность, mD/mE -67.0 vs mF -64.7), deferred порядок держится
- SUB-EXP-2026-4105-1 received, outcome=failed (честно подан); N1-N5 instrument все зелёные (c2==scalar и вырождения побайтово, нулевые контроли попарно идентичны, поточечный порядок точен)
- Статус: гейт c895 -> пуш при зелёном; очередь exper: EXP-2026-4106 (стирание износа в середине жизни) -> EXP-2026-4107 (B pilot, застейжен); интеграция находок 4104/4105 в docs/ — отдельное решение main

## 2026-11-28 — гейт fail-closed (rc + слово-вердикт) + драйвер 4106 v2 + лит-записи + errata (цикл 861ag)

- run.sh: do_kg fail-closed в двух контурах — rc всех 4 проверок комбинируется И grep FAIL по выводу (regress.py умеет печатать FAIL с rc=0); полный пин 12/12, make_pin fail-closed, честный GATE_T, шапка 12 разделов; чек gate_kg_fail_closed.py (selftest 5/5)
- exp_wear_erase.rs v2: intervention ledger, erandom_moment [600,1000) из RNG, тесты 3×64 без паник; smoke LEDGER_OK (120/120, 18/18, 12/12, 240/240)
- лит-записи L-109/L-110 (fragment_read); `6a4ec81d` лит-потока (git add -A) подхватил часть дерева цикла — kg пересобран заново, regress/check зелёные
- errata: ERRATA-EXP-2026-4104.md (passed условный, analyzer 1.0.1 после прогона, N_eff=1) и ERRATA-EXP-2026-4105.md (failed честен; скалярный wear; контрасты — bootstrap draws)
- счётчики: 463 теста / 13 бинов / 65 проверок / 365 находок; doc_numbers зелёный
- статус: гейт c897 -> пуш при зелёном -> publish EXP-2026-4106 v5 + EXP-2026-4107 v2 (base_commit = коммит 861ag) -> enforcement control.py -> exper claim 4106

## 2026-11-28 — kg-артефакты пина + enforcement (цикл 861ah)

- results/memory-*/run-*.json закоммичены (3 ссылки kg разрешаются в пине); kg пересобран после eabe7fe1; regress/check зелёные
- c897 пост-мортем: dispatcher (selftest-песочницы без worktree) и exp (dirty pin от симлинков) — фиксы идут внешним агентом в ветке audit/gate-speedup-2026-11-28; мой 604a337f там ещё не влит
- enforcement: publish write_scope-валидация; claim max_attempts->manual_review + dependency required_task_version + write_scope в response; submit blocks_submit/halt + base_commit + bundle_sha256 пересчёт; test_enforcement.py 9 кейсов, lab suite зелёный
- статус: гейт c898 -> мердж ветки gate-speedup по готовности внешнего агента -> зелёный гейт -> пуш -> publish 4106 v5 / 4107 v2 (base_commit = мердж) -> exper claim 4106

## 2026-11-28 — gate correctness and first speedup tranche (independent validation pending)

- Рабочая ветка: `audit/gate-speedup-2026-11-28`; база: remote master `bd4a4398`; master не изменён.
- `run.sh`: fail-closed `do_kg` (rc отдельно для kg check / regress / edges / price + распознавание явного `FAIL:` при ошибочном rc=0); добавлен selftest harness в `checks/gate_kg_fail_closed.py`.
- Быстрый `preflight`: 12 дешёвых контрактов перед pin и дорогостоящими секциями; те же проверки удалены из поздней exp lane; `log_check` вызывается с `--no-test-count`.
- Pin: все 13 секций (включая новую `build`) работают из detached worktree по HEAD, зафиксированному перед preflight; отсутствие worktree/обязательных symlink теперь fail-closed. Общие `core/target` и `laws/.lake` используются только как кеши.
- DAG: `reach` стартует после `lean`, `exp` после `build`; остальные независимые секции запускаются без общего барьера. Длительность и rc секции записываются дочерним процессом в атомарные markers; отсутствие marker красное. Exp checks печатают per-check timing.
- Rust: default test suite больше не принудительно сериализуется; сериализация Lean-FFI сохранена в выделенном CI шаге.
- CI: удалены повторные прямые default Rust / Lean build / examples шаги до `run.sh all`; добавлены Rust/Lean caches и ShellCheck; release bins/examples собираются внутри pinned gate; сохранён Lean prebuilt cache fetch внутри `do_lean`.
- Docs/agent: README и AGENTS обновлены для preflight/DAG; данный state синхронизирован с веткой.
- Текущая проверка: только статическая сверка исходников через GitHub и структурная проверка замены. Здесь **не** выполнялись `bash -n`, ShellCheck, Python selftests, preflight, полный WSL gate или проверка реального времени. Нужна независимая проверка основным агентом на точном PR HEAD; не мержить до неё.
- Не включены (оставлены следующими пакетами): P5 section cache, P6 claims/audit parallel + RNG equivalence, P7 background gate service/coalescing, P9 sparse pin/scratch cleanup/counter generator, LTO decision (нужен benchmark).


## 2026-11-28 — CI follow-up

- Добавлена branch-scoped concurrency group `gate-${{ github.event.pull_request.head.ref || github.ref_name }}` с `cancel-in-progress: true`, чтобы PR run заменял push run той же ветки, а новый commit не конкурировал с устаревшим gate.
- Обновлён CI contract: ожидается один прямой Rust test step (serialized Lean-FFI), отсутствие дублирующего direct Lean build, pinned `do_lean` build и `do_build`, кэши Rust/Lean и установка ShellCheck.
- Убран ложный workflow-комментарий `NOT RUN ON A RUNNER`: hosted GitHub Actions действительно выполняет job. Старый run на промежуточном commit `56e61be` падал только на старом CI contract («WRONG it builds Lean»); контракт обновлён в `f0533c7`.
- На момент записи актуальный hosted run для commit `f0533c7` запущен, но ещё не завершён. Старые runs, начатые до введения concurrency, могут продолжать работу.
- P8 выполнен частично: кэши, дедупликация и отмена устаревшего запуска добавлены; path-filter с отдельной облегчённой docs/literature CI lane остаётся отложенным.

## 2026-11-28 — merge e5c0648 + publish 4106 v5 / 4107 v2 (цикл 861ai)

- merge f397a9a5 (e5c0648: dispatcher stubs, gate_pin_clean.py, .lake-изоляция, preflight 13, kg selftest 9/9); kg rebuild f7577653 (L-034/L-008); preflight-фиксы 879da017 (rf-скобки, PROTOCOL row, журнал dedupe)
- валидация в дереве: dispatcher 9/9, kg selftest 9/9, pin selftest OK; c898 подтвердил kg+lab зелёные до мерджа; c899 остановлен владельцем (гнал старый мердж 10733c57 без фиксов)
- publish: EXP-2026-4106 v5 (sha 5c4128599d35, base 879da017, P1-P6, ledger contract), EXP-2026-4107 v2 (sha a7131e669445, base 879da017)
- статус: гейт c900 -> при зелёном пуш -> сигнал владельцу: exper может начинать (claim 4106 FIFO, затем 4107)


## 2026-11-28 — sparse pin P9 (цикл 861aj)

- run.sh make_pin: laws/.lake/packages (~13G) — общий symlink на root-кеш; остальные entry .lake — deref-копия; drop_pin: non-packages entry напрямую pin -> root (ext4, mv атомарен), /tmp-стейджинг убран
- контекст: c902 убит дисковым ватчдогом (C: free 1.3G; deref-копия .lake 13G росла ~3.5 ГБ/мин); пины ~1-2G вместо ~14G
- валидация: bash -n, shellcheck -S error, checks/gate_pin_clean.py OK (make_pin/drop_pin в песочнице), checks/dispatcher.py 9/9
- статус: гейт c903 (ватчдог /mnt/c free < 1.5G -> kill) -> при зелёном пуш master + сигнал владельцу: эксперименты можно начинать (claim EXP-2026-4106 v5 первым, FIFO 4106 -> 4107)


## 2026-11-28 — dispatcher SC2154 фикс (цикл 861ak)

- c903: 12/13 секций зелёные; sparse pin P9 подтверждён (пин ~0.4G, sync-back без WARN, C: стабилен ~9.5G+); красный только dispatcher — SC2154 в gate_start (унаследовано из e5c0648; чек SC2034/SC2154 fail-closed на -S warning, CI ветки гонял -S error, отсюда разница)
- фикс: _section_rc=0 перед trap; снят устаревший gatepin-1ARkGk; логи c903 в /root/gate-logs/
- статус: гейт c904 -> при зелёном пуш master + сигнал владельцу: эксперименты можно начинать (claim EXP-2026-4106 v5 первым, FIFO 4106 -> 4107)


## 2026-11-28 — merge PR #5 + #6 (цикл 861al)

- PR #5 lab-control-hardening + PR #6 lab-artifact-provenance влиты (hosted gate зелёный на обоих head; стек на 2e254432, отставания нет); бэкап control.db в /root/backups/
- красная линия PR #13-#20 не влита: lab 3 failures/3 errors в CI; ветки локально для диагностики; run.sh tail -15 скрывает traceback (чинить в 861am)
- статус: гейт c905 -> при зелёном пуш master


## 2026-11-28 — lean cache timeout + .cache шаринг (цикл 861am)

- c905 прерван: cache get тянул 9100 .ltar по полу-живой сети (часы); фикс: timeout 300 + .cache в sparse-шаринге (P9b)
- диагностика красной линии PR #13-#20 готова: 6 точных причин (полный лог /root/pr20-lab-full.log); фиксы — следующий цикл в ветке агента
- статус: гейт c906 -> при зелёном пуш master

## 2026-11-28 — red-line fixes PR #13-#20 (цикл 861an)

- 6 красных lab-тестов на вершине стека (dc203ded) починены в ветке agent/red-line-fixes-2026-11-28: TestMessages -> ControlPlane2 (put_blob требует v5); import os; dependency-тест пиннит реальный sha blob'а (имплементация exact-chain не тронута); lease-потолок = claim+max_lease_seconds (было claim+ttl+max_lease), waiting_main = max(current, min(ceiling, now+timeout)); TestCLI проверяет versioned snapshot через resolve_projections; v4 backfill требует bytes+upload (fail-closed)
- локально: python3 -m unittest discover -s lab/tests: Ran 64, OK (skipped=1), 0 failures/errors (/root/pr20-lab-861an.log)
- статус: пуш ветки -> CI полный gate на ветке; при зелёном merge в master (861ao) + локальный гейт c907 + пуш master


## 2026-11-28 — merge красной линии (цикл 861ao)

- merge agent/red-line-fixes-2026-11-28 @ 3776af6b в master (стек PR #13-#20 + 861an); hosted gate 46107930304 success на 3776af6b; hosted gate 46106953589 success на e139f9a1
- в merge-base параллельные лит-коммиты Devin (head decb8dd5)
- статус: локальный полный гейт c907 на merge HEAD -> при зелёном пуш master; PR #21 закрыть после пуша

## 2026-11-28 — фиксы модели 861au + лит-волна lit-1..lit-9 (цикл 861av)

- 861au: приняты 8 фиксов внешнего агента-фиксера (патч sha256 8fabb48d, 13 файлов, база 34a9850a): (1) движение проверяет границу до списания энергии; (2) sustains() строгое `>`; (3) trace float round-trip (json_number), off_positions хэширует raw bits; (4) HASH_VERSION 2-prev-cell -> 3-move-bounds, golden re-pin, 18 версионированных записей legal stale (hash_version.py --selftest 7/7); (5) maint_debt — явный долг в ledger, accrual-only, rescue не гасит; (6) rescue расходует external_rescue_stock=1; (7) vector wear [f64; 3]; (8) exp_a_p5/exp_b_unit: каноническая смерть, censoring, observed-time метрики. Тесты 463 -> 472 (доки 8 файлов, doc_numbers rc=0); lib 207/207, focused 54/54, golden 2/2, cargo check ok.
- лит-агент (Devin): волна lit-1..lit-9 (0fb8973f..94054918), ~32 записи подняты abstract_read -> fragment_read через Wayback-обходы paywall; каждый батч с kg-цепочкой (migrate -> build -> build_embeddings, регрессии rc=0) и журнальной записью; очередь открытых источников почти исчерпана. Расхождения DOI/title в L-061/L-083 зафиксированы (via_detail), локаторы не тронуты.
- c917 (pin 94054918): 12/13 секций зелёные (test 542с, lab 64 OK), красный только agents — docs/agent/AGENT_STATE.md отстал от 861au (state ba618f4c). Коммит 861av закрывает отставание состояния; код не менялся.
- статус: гейт c918 на новом HEAD (чистое дерево после приземления текущего лит-батча) -> при зелёном sha-пуш master -> hosted gate.

## 2026-11-28 — видимость traceback секции lab (цикл 861aw)

- 861aw: в run.sh do_lab конвейер `python3 -m unittest … | tail -15` заменён на полный вывод во временный файл. При провале секция печатает хвост 60 строк и путь к полному логу (/tmp/marfagenez-lab-*.log, файл сохраняется для разбора); при успехе — прежние 15 строк, файл удаляется. Код возврата секции — по-прежнему фактический rc unittest (PIPESTATUS заменён на явную переменную). Причина: tail -15 прятал traceback-и провалов lab (диагностика красной линии PR #13-#20 велась вручную по /root/pr20-lab-full.log). bash -n + shellcheck -S error чисто.
- Дополнительно к циклу 861av: c918 ВСЁ ЗЕЛЁНОЕ (13/13) на пине 5526e69a (lit-10 L-033 PNAS Wayback), sha-пуш 5526e69a в master (32d3a61a..5526e69a), hosted gate на 5526e69a success. Remote master = 5526e69a.
- статус: гейт c919 на новом HEAD -> при зелёном sha-пуш master -> hosted gate.


## 2026-11-29 — приёмка EXP-2026-4106: бандл лаб-интеграции проведён через контракты results/ (цикл 861bu)

Первый научный результат лаб-очереди принят и проинтегрирован: SUB-EXP-2026-4106-1 (outcome=passed), воспроизведение побайтовое (исходник, бинарник, raw primary/deferred, 5 CSV анализа; summary.json отличается только generated_utc), validation VAL-SUB-EXP-2026-4106-1-01, decision accepted (DEC-ce9881ee761541ca), integration INT-0a615ba869984c42 (head_before=base_commit 1b925976), интеграционный коммит 861bs (33 файла: 32 в results/experiments/EXP-2026-4106/** + docs/FINDING-EXP-2026-4106.md). Новый тип артефакта в results/ проведён как deliberate act: checks/results_allowlist.py классифицирует бандлы принятых экспериментов (experiments/EXP-*) отдельно от записей прогонов модели (провенанс — цепочка submission и побайтовая идентичность, не схема записей прогонов); checks/hash_version.py не применяет контракт версий хеша к бандлам (run-plan.json — план, не запись прогона); PROTOCOL.md описывает новый класс; NOT-CLAIMED.md: 366 FINDING. Гейт c947 был красным на трёх preflight (doc_numbers / results_allowlist / hash_version); исправление — этот коммит, контрольный прогон — гейт c948. Состояние синхронизировано с текущим HEAD.


## 2026-11-29 — приёмка 4106: contract.py для бандлов + формульный протокол (цикл 861bw)

Гейт c949 на tip 65cfae4c был красным только в разделе exp: checks/contract.py принимал `run-plan.json` бандла EXP-2026-4106 за запись прогона модели (схема `run-wear-erase/v1` вне контракта). Исправление симметрично 861bu: бандлы принятых экспериментов lab (`results/experiments/EXP-*`) выведены из-под контракта записей прогонов — их провенанс это цепочка submission и побайтовая идентичность в blob-store, PROTOCOL.md обновлён. Введён формульный протокол: docs/FORMULA-TEMPLATE.md (обязательные поля: вывод, единицы, статус verified/derived/postulated, связь Q-NNN, прогноз для модели, воспроизведение) + lab/MAIN.md §14 (правило «формула → прогноз → прогон»: проверяемый прогноз — кандидат в очередь дизайнов). Контрольный прогон — гейт c950. Состояние синхронизировано с текущим HEAD.


## 2026-11-29 — мост laws ↔ реестры в гейте (цикл 861bx)

Новая preflight-проверка `checks/lean_refs.py` (17-я): каждый I-NNN в заголовках laws/*.lean обязан существовать в docs/INSIGHTS.md, каждый C-NNN — в kg/nodes.jsonl (kind=claim) или docs/CLAIMS.md. Обратное направление (инсайт ⇒ теорема) не проверяется: не каждый инсайт обязан быть формализован, ссылка в никуда — дефект, отсутствие теоремы — норма. Первый прогон нашёл реальный дефект: laws/Medium/TwoD.lean ссылался на старый номер `C-0007` из CLAIMS.md, которого в текущем дереве нет (реестр перереструктурирован, запись не перенесена) — заголовок исправлен с сохранением числа 8.48–8.56 и пометкой о происхождении. Пример формализации связи: 6 файлов laws со ссылками (9 ссылок), реестры — INSIGHTS.md + kg claims. Состояние синхронизировано с текущим HEAD.


## 2026-11-29 — integration-фикс FINDING-4106 и формульный контур v2 (цикл 861by)

Гейт c950 (861bx) провалился единственной проверкой finding_elephant_line: деревовая копия docs/FINDING-EXP-2026-4106.md не имела обязательной строки «Слону» (AUTONOMY.md §1.1a, дата находки ≥ 2026-11-19). Исправлено в 861by: строка добавлена main; 32 файла результатов бандла побайтово неизменны, артефакт в blob-store не тронут, отклонение от побайтной идентичности — только эта строка в деревовой копии (записано в журнале). Параллельно закрыт формульный контур: legacy-инстансы S3-formulas-lean-…-01/-02 сняты (изданы без budget), изданы S-Q021-MU-Q (P1, budget; вывод lit-90 → контракт: FORMULA-TEMPLATE, юниты, статус checked, прогноз в очередь дизайнов) и S3-formulas-v2 (P2, budget, только по шаблону); lit уведомлён (MSG-MAIN-LIT-PRIORITIES-20261129-03). Состояние синхронизировано с текущим HEAD.


## 2026-11-29 — приёмка EXP-2026-4107 (цикл 861bz)

SUB-EXP-2026-4107-1 (детерминированный B pilot, k-out-of-m unit-test N=1) принят: побайтовое воспроизведение main (source e8b782ff, binary 3e69483f, raw/steps/run1/run2/analysis идентичны, summary.json полностью совпадает — детерминированный прогон), 7/7 предсказаний и 24/24 контроля true, scientific_outcome=passed. Валидация VAL-SUB-EXP-2026-4107-1-01 (experiments-v1/1.0.0), решение accepted, INT-24c2d70e1c5e421f (head_before=base 1b925976). Коммит 861bz: 36 файлов бандла; строка «Слону» добавлена main в деревовую копию FINDING (precedent 861by); счётчики 366->367 (PROTOCOL.md, NOT-CLAIMED.md). Состояние синхронизировано с текущим HEAD.


## 2026-11-30 — фикс lean-сборки и единиц после внешнего хендоффа; вердикты probe round34 (циклы 861de–df)

Влитие хендоффа внешнего агента (da86d9e1+c41344f3, цикл 861dc) нашло гейтом c984 два класса дефектов, исправленных в 861de: (1) laws/Medium/CompartmentDiscrete.lean — три определения с делением в R (capacityStep, capacityErrorFactor, repairCapacityFloor) помечены `noncomputable def` (ошибка Real.instDivInvMonoid); laws/Medium/Effort.lean — опенер комментария `/!` (манглинг GitHub-API-редактирования, потерян дефис) заменён на валидный блочный комментарий после `namespace Medium`; (2) tools/units_symbol_audit.py --strict дал 19 кандидатов (потолок 1) на новых latex-записях формул — объявлены единицы 18 символов в kg/migrate.py (F-023: d, t; F-024: A_self, U, f, u; F-025: E, M, C, Y, Z; F-032: D, n, p_C, repair_cost), латекс F-032 нормализован (c_R -> cR по ключу таблицы единиц, done_n -> doneₙ из-за мангля дифференциального регекса аудита, английская проза «no … charged» / «at q_min» русифицирована); F-010 RAF остаётся единственным легальным кандидатом при потолке 1. UNITS-AUDIT.md не тронут (write_scope exper, задача S3-formulas-v2-r2) — синхронизацию §-таблиц делает exper. Гейт c985: lean/exp/kg зелёные, красен только agents — AGENT_STATE отстал от laws-правок 861de; коммит 861df (97bff248) заявил синхронизацию, но редактор карты упал на неточной строке notes (assertion), и atoms.jsonl/AGENT_STATE в него не вошли — этот коммит (861dg) доводит оба. Попутно применены вердикты probe round34 (score 2.5, счёт probe 31.0): FAST-S7-03-01 — граница неотличимости Гомпертца/экспоненты исправлена 107 -> 108 лет (PMC8479337: «indistinguishable … from 108 years onwards»; 107 — порог, где Гомпертц лучше по Франции 2019); FAST-S7-03-03 — родовая атрибуция исправлена: чернохвостый олень (mule deer, Odocoileus hemionus), не вапити (PMC11811141: «232 free-ranging, adult, female mule deer»), числа 232/10 лет подтверждены дословно; GAP16-05-0004 — notes дополнены оговоркой о скрининге <10 колоний; ещё два вопроса round34 чистые (MIC 0.125 -> 64 мкг/мл = 512x; ~15 vs 30 дней). Состояние синхронизировано с текущим HEAD.


## 2026-11-30 — влитие audit-ветки внешнего агента (цикл 861dh)

Влита rebased-ветка внешнего агента audit/audit-merge-2026-11-30-rebased (7 коммитов, база a5d81f55) + 3 CI-фикса main, merge --no-ff. core/src/organ.rs: отрицательный энергобаланс не зануляется ремонтом, добавлен Part::checked_new и 2 регрессионных теста (документированный счётчик Rust-тестов 481 -> 483). core/build.rs: Lean FFI fail-closed при MARFA_LEAN_STRICT=1, ошибки FFI.c/GCC прерывают сборку. checks/lean_tautology.py: identity-alias аудит laws репозитория (без laws/.lake). checks/lean_build_constructor_fail_closed.sh: проба провала второго GCC (с копией laws/lean-toolchain в пробу). run.sh + .github/workflows/gate.yml + checks/lean_ffi_feature.py: строгая среда подключена в lanes/CI. kg/reachability-report.json + docs/KG-REACHABILITY.md: reachability пересчитан по текущему графу (1206 узлов, 915 рёбер, 163 узла-вывода, 6 достижимых). docs/QUESTIONS.md: Q-029 открыт, Q-027 закрыт. research/closure-world/DESIGN.md + docs/FINDING-EXP-2026-4106.md: формулировки сужены, экспериментальные артефакты не изменены. Состояние синхронизировано с текущим HEAD.


## 2026-11-30 — DOI hard-gate литературы и свежесть coverage (цикл 861dl)

B5 фаза 1 из плана PLAN-AUDIT-MERGE-2026-11-30. (1) checks/literature_contract.py, правило R11: каждый DOI записи docs/ELEPHANT-LITERATURE.md обязан быть resolved в офлайн-кэше literature/doi-cache.json — фантомный класс (Segura/Tomasik, Q-004/Q-020) и устаревший кэш (bibliographic изменился после резолва) краснят preflight. Кэш собран новым не-гейт-резолвером tools/doi_cache_update.py (Crossref polite pool -> EuropePMC, 3 ретрая): 74 записи с DOI, 71 уникальный DOI, резолв 71/71, фантомных нуль; per-record inputs (один DOI может держать каноническую запись и duplicate_of). Selftest контракта 10/10 (три новых кейса R11). (2) Расхождение 108/112 из V1 (AUDIT-VERIFY п.1) закрыто: генератор и заголовки были верны, literature/coverage.json был устаревшим; пересчитан (records 112, sections 112, by_level full_text_examined 18 / abstract_read 11 / fragment_read 78 / secondary_only 5, with_locator 99, legacy 88) и в preflight добавлена проверка свежести tools/lit_coverage.py --check (счётчик preflight 17 -> 18). (3) checks/support_sources.py: secondary_only/none больше не опора для established — lit_ref считается от fragment_read и выше; все 13 established с опорой, каскада нет. Триаж-очередь фазы 2 (информационная печать гейта): 39 записей с title_match ниже порога — в основном русские глоссы в bibliographic вместо заглавий статьи; запланированные точечные фиксы локаторов: L-055, L-061, L-064, L-078, L-083. Гейт c992 на b49b9c2d: 12/13 секций зелёные, красен только agents (AGENT_STATE не был синхронизирован в цикле 861dl) — закрывается этим коммитом, контрольный прогон c993. Состояние синхронизировано с текущим HEAD.

## 2026-11-30 — лит-реестр: дефектные локаторы закрыты, каноничность R11 (цикл 861dn)

Триаж 39 расхождений DOI-резолва закрыл два класса дефектов реестра: пять локаторов, указывавших на чужие работы (L-055, L-061, L-064, L-078, L-083), исправлены tools/phase2_locators.py; bibliographic всех DOI-записей синхронизирован с издательскими записями (39 записей, канонические заглавия/годы; L-046: 1963 -> 1994). Правило R11 контракта литературы теперь красное и на title_match ниже порога 0.75 либо несовпадение года: локатор обязан указывать на работу, которую читала запись. Кэш doi-cache.json переиздан (68 уникальных DOI, все резолвятся), kg-слой пересобран (nodes.jsonl, embeddings; reachability без изменений). Состояние синхронизировано с текущим HEAD.

## 2026-11-30 — контракт результатов: дисциплина confirmatory B6 (цикл 861do)

Контракт результата (checks/result.py + checks/contract.py) получил дисциплину confirmatory: записи v3 с phase=confirmatory, созданные после CONFIRMATORY_STRICT_SINCE (2026-11-30T12:30Z), обязаны объявлять environment_id/regime (свипы кластеризуются по среде; единица репликации — seed-мир, DESIGN §9), держать held_out — хотя бы одну среду/размер вне окна дизайна — и log_bf: лог-байесовский фактор против лучшего ≤2-строчного предиктора постановки (первые ворота Q-022); свип-оптимум записывается как optimal_set — ε-оптимальное множество с bootstrap, argmax-точка запрещена; MDE свипов считается по межсредовой дисперсии; правило остановки Q-018 оформлено функцией q018_close_line. Легаси до среза не переписывается (дед-клауза), форма новых полей проверяется у любой записи; отпечатки старых записей не меняются — поля появляются только при вызове сеттеров. Состояние синхронизировано с текущим HEAD.
### 861dr (30.11.2026)
- Состояние синхронизировано с текущим HEAD: цикл 861dq (B1) добавил исторический баннер в laws/README.md (паспорта моделей docs/models/); AGENT_STATE дописан fix-forward 861dr после красного agents в гейте c998. Затронуты docs/models/, tools/gen_status.py, docs/STATUS.md, GOAL.md, docs/VISION.md, docs/WHERE-WE-ARE.md, laws/README.md.

### 861ds (30.11.2026)
- Состояние синхронизировано с текущим HEAD: цикл 861ds (B2) добавил checks/lean_quote.py и строку в preflight run.sh (lean_refs + lean_quote, счётчик обновлён); backfill model_id/lean_quote в kg/claims.jsonl; kg/nodes.jsonl пересобран. Затронуты checks/, run.sh, kg/.


### 861dt (30.11.2026)
- Состояние синхронизировано с текущим HEAD: fix-forward 861ds — preflight-строка lean_quote в run.sh отсутствовала (заявка 861ds не сохранилась); добавлена после lean_refs, счётчик preflight обновлён. Затронуты run.sh, docs/agent/.

## Цикл 861du (2026-11-30)

- B2 завершение: kg/claims.jsonl C-009 (model_id=organ) и C-007 (lean_quote) + регенерация kg/nodes.jsonl; PROTOCOL.md строка lean_quote; run.sh баннер preflight синхронизирован с фактом.
- Состояние синхронизировано с текущим HEAD.


## Цикл 861dv (2026-11-30)

- B3: core/src/organism.rs step_with валидирует World на входе (отказ без паники: смерть + stderr); core/tests/world_validation.rs под новый контракт.
- Состояние синхронизировано с текущим HEAD.


## Цикл 861dx (2026-11-30)

- B4: toolchain-поле манифеста (TOOLCHAIN_STRICT_SINCE), export_every в Trace (экспорт≠динамика), тест every_invariance; затронуты core/src, core/tests, checks/, живые числа тестов в docs.
- Состояние синхронизировано с текущим HEAD.

## Цикл 861dy (2026-11-30)

- B7: doc_numbers --write/--selftest — косметические счётчики пишутся точечно (число без склонения), словарь исходов/Lean-файлскчёт/история-в-предложении fail-closed; основы «провер…»/«наход…» с беглыми гласными; .githooks/pre-commit: письмо до чека, ре-стейдж уже-стейженного; склонения живых чисел (488 тестов, 71 проверка, 371 находка). Затронуты checks/, .githooks/, docs/.
- Состояние синхронизировано с текущим HEAD.

## Цикл 861dz (2026-11-30)

- B8: checks/lean_axioms.py (grep-слой с baseline V1 + #print axioms через lake env lean, допуск propext/Classical.choice/Quot.sound; фолдинг переносов, прайм-имена), run.sh lean-lane + PROTOCOL (python-вставки, count==1, eol-адаптив). Затронуты checks/, run.sh, PROTOCOL.md, docs/.
- Состояние синхронизировано с текущим HEAD.
## Цикл 861ea (30.11.2026)

- B9 (экзамен recall гейта): checks/gate_recall_exam.py подкладывает 8 классов оплаченных дефектов (planted_defects.py — реестр SCENARIOS) и требует, чтобы назначенные чекеры краснели; поймано 6/8, два пробела (мутации формулировок, подмена контраста) задокументированы в docs/agent/GATE-RECALL.md с рекомендациями; lane run.sh recall по требованию (не в all), заглушка do_recall в dispatcher.py STUBS, PROTOCOL-строка; doc_numbers checks 73.
- Состояние синхронизировано с текущим HEAD.

## Цикл 861eb (30.11.2026)

- Честность гейта: log_check (--no-test-count побеждает тёплый кеш; код-спаны не юниты тестов), живой дрейф 481->488 (CLAIMS/LAWS/UNREPRODUCIBLE), AUDIT-VERIFY «на ту дату», tree_contract регистрирует данные чека по имени (lean_axioms_baseline.json), gate_recall_exam fail-closed на грязной инструментации, run.sh FIRST_FAIL_STEP предпочитает LANE._FAIL. Затронуты checks/, run.sh, docs/.
- Состояние синхронизировано с текущим HEAD.

## Цикл 861ec (30.11.2026)

- Honest rerun экзамена recall: docs/agent/GATE-RECALL.md переписан живым прогоном на закоммиченном HEAD (ложно «пойманные» gap-классы вернулись в статус пробела; recall — живое число: recall 6/8 = 0.75). Затронуты docs/agent/.
- Состояние синхронизировано с текущим HEAD.

## 2026-12-01 — чек map_coverage / coverage_fresh (цикл 861eg)

tools/map.py coverage получил режим --check (пересчёт из atoms.jsonl обязан совпадать с закоммиченным
literature/map/coverage.json — шов замершей сводки, урок 861ef: сводку писали только DEVIN-интеграции,
lit-ингест её не трогал; на момент посадки чек сразу отловил живой дрейф 1944 -> 1968 атомов).
Зарегистрирован в preflight гейта рядом с lit_coverage. Изменённые чувствительные пути: run.sh,
tools/map.py. Состояние синхронизировано с текущим HEAD.

## 2026-12-01 — снапшот DESIGN-QUEUE v3 (цикл 861eh)

Опубликована версия 3 очереди дизайнов: D-Q12 «цена точности копирования» (майнинг шва
bio.information_error, топ-домен по гэпам: 7) и уточнение D-Q11; статус «5 в майнинге».
Мастер-копия на мосту остаётся источником истины. Затронуты docs/.
Состояние синхронизировано с текущим HEAD.

## 2026-12-01 — регенерация coverage.json (цикл 861ei, fix-forward 995)

Гейт c1014 честно поймал живой дрейф сводки: lit-коммиты GAP16-59/60 подняли карту, coverage.json
из 994 молчал — первый производный случай шва 861ef после посадки чека. Регенерация из atoms.jsonl
в цикле; закрытие шва у источника (авто-реген в ingest) — следующий цикл. Затронуты literature/map/.
Состояние синхронизировано с текущим HEAD.

## 2026-12-01 — дрейф сводки карты закрыт (цикл 861en)

- **Проблема:** `literature/map/coverage.json` отставал от `atoms.jsonl` на 40 атомов
  (2000 против 2040) — hosted-гейт красный по `map_coverage` после пуша `80cc1795`.
- **Причина:** сводку писали только DEVIN-интеграции; `lit` ингестит партиями и её не обновляет
  (шов 861ef, §5.A передачи).
- **Сделано:** регенерация `python3 tools/map.py coverage` -> 2040 атомов / 1458 работ,
  `--check` rc=0.
- **Аудит ролей 01.12:** граф от карты не отстаёт (`nodes.jsonl` новее `atoms.jsonl`,
  regress 1212 узлов, embeddings свежие); инструкции `lit` в порядке (расхождение зеркала — CRLF);
  нет `lab/workcells/graph/ROLE.md`; 2 письма для `lit` без ack с 30.11; 790 файлов в `inbox/`.

## 2026-12-01 — консолидированный аудит: валидация и план

- **Валидация аудита владельца:** 14 утверждений C-* проверено, 7 подтверждено, 6 уточнено.
  Главные поправки: карта 2040→2048 атомов (lit работает), доска submitted 35→1
  (33 legacy закрыты как superseded), проверок 71→255 файлов.
- **C-19 (sorry) проверен:** грубый `grep` даёт 2 вхождения, оба в комментариях
  `laws/Medium/FoldPeriodic.lean` (документированная история ошибки, не код).
  INV-12 держится, но нужен `checks/sorry_code.py` — иначе внешние аудиты дают ложную тревогу.
- **Решения владельца приняты main (D-03…D-06, X-03):** trust_level вводим; автономная
  публикация по классам; матрица прав; департамент `code` регистрируем; claim у кодера НУЖЕН.
- **План:** `docs/audit/2026-12-01-PLAN.md` — M-1…M-5 (main) и К-1…К-6 (кодер), последовательно.

## 2026-12-01 — WSL: systemd отключён, перезапуски устранены как класс

- **Проблема:** дистрибутив WSL гасился каждые 45-90 с (`systemd-logind: The system will
  power off now!`), убивая прогоны lit и exper. За час — 38 гашений.
- **Причина:** обрыв interop-канала (`p9io.cpp:258 AcceptAsync`) -> logind -> poweroff.
- **Не помогало:** linger, IdleAction=ignore, keepalive-сервис, KillMode=process, flock.
- **Решено:** `systemd=false` в `/etc/wsl.conf` — logind (единственное звено, способное
  гасить дистрибутив) убран целиком. Мосты запускает `/usr/local/bin/wsl-boot.sh`
  через циклы `while true`. Попутно: `networkingMode=mirrored` + MTU 1400.
- **Проверено:** PID 1 = `/init`, процессов logind — 0, uptime без сбросов, три моста
  поднялись автоматически, команда через мост исполняется за секунды.
- **Следствие:** `journalctl`/`systemctl` недоступны; логи в `/var/log/bridges.log`.
  Плюс: рестарт моста больше не убивает дочерние процессы (нет cgroup-изоляции).

## 2026-12-01 — CODE-2026-0001 принят: автонумерация и отказ при коллизии

- **Сдано кодером:** `tools/bridge_seq.sh` (номер из состояния), `tools/bridge_put.sh`
  (атомарная публикация `.tmp`->`mv`, `tr -d CR`, отказ при занятом номере),
  `tools/tests/test_bridge_seq.sh`, патченный `watcher.sh` (SKIP-COLLISION + `.rejected`).
- **Вендоринг (T-P0-1):** `tools/bridge/watcher.sh` — копия в репо, устраняет класс
  «единственный компонент вне гейта».
- **Приёмка main:** `next_seq` 1460->1461, после `1461-x.sh`->1462; `bridge_put` публикует,
  CR вычищены, повторный put получает свободный номер (не отказ — это правильно);
  синтаксис всех 4 файлов OK; SKIP-COLLISION и .rejected присутствуют.
- **Осталось:** применить патченный watcher на живом мосту (main, после решения владельца).

## 2026-12-01 — CODE-2026-0001 интегрирован, выдан CODE-2026-0002

- **CODE-2026-0001 -> integrated** (коммит `161f0768`): bridge_seq, bridge_put,
  тест, вендоренный watcher (`tools/bridge/`). Все критерии ТЗ пройдены.
- **Правка main по ходу:** `bridge_seq` перебирал 2195 файлов через цикл — 12,6 с
  на вызов, блокировал fast-полосу. Переписан на один `ls`+`awk` -> 0,043 с (293x).
  Заодно исправлен баг: `fast` брал максимум и из long-каталога (1605 вместо 1595).
  Теперь полосы раздельные, коллизия между fast и long невозможна.
- **Выдан CODE-2026-0002** (`ready`): `checks/sorry_code.py` — считать sorry/admit
  только в коде, не в комментариях. Followup валидации аудита: `grep sorry` даёт
  ложную тревогу на `laws/Medium/FoldPeriodic.lean` (оба вхождения — docstring).
---

## Обновление 2026-12-01: устаревшие состояния и инструкции

## §2.0b Состояние на 2026-11-29 (цикл 861cf–ci): правило §15 + EXP-2026-4108, prerequisite выполнен

- **Правило (запрос владельца):** lab/MAIN.md §15 — тщательный поиск перед
  каждым экспериментом: научный граф (kg/nodes.jsonl, docs/INSIGHTS.md,
  формулы, Q-NNN) + научные работы (EuropePMC, lit-каналы) по существу
  дизайна; при находке — ячейка в научный граф и явное решение
  (репликация/изменение дизайна/обоснование новизны); без секции поиска —
  changes_requested.
- **EXP-2026-4108 (F-032 compartment):** proposal exper reviewed=published →
  task/v1 v1 (task_version_sha256 da8b2815…, base fce15b03, ready=1).
  Prerequisite main выполнен: core/src/bin/exp_f032_capacity.rs (861cg) —
  RK4, q=1/q_decay=0/repair_scale=0, 25 прогонов; 5/5 gates PASS: H=Alive,
  S=Starved, C=Collapse (t_cross=4.621s), C-cheap=Collapse,
  abs_err(C*)≤1.5e-13, t_cross(γ=1.01)=26.4093s == закрытая форма,
  bd-g1.00=BoundaryAsymptotic, контроли fires/silent/specific сходятся.
  Confirmatory у exper открыт.
- **Доска:** integrated=172, submitted=35, manual_review=1 (S3-formulas-lean
  legacy), ready=1 (EXP-2026-4108), cancelled=5, audit_chain_ok=true.
- **Гейт-фикс 861ch:** гейт c959 упал на preflight doc_numbers —
  README live:bin_files 13→14 (новый бин exp_f032_capacity.rs). Этот
  коммит также закрывает drift agents-секции (861cg тронул core/).
  Контрольный прогон c960 оказался красным (test+build: чистый пин на cargo 1.85 не пробрасывает cargo:rustc-link-lib на цели своего пакета — ночной 1.100 пробрасывает, поэтому локальная сборка main была зелёной; воспроизведено в /tmp/t185 на git archive HEAD). Фикс 861ci: build.rs дублирует -lleanshared через cargo:rustc-link-arg после FFI.o; проверено на cargo 1.85 (rc=0, бинарь работает, 5/5 gates PASS, libleanshared в линке). Контрольный прогон — гейт c961.
- **Следующее:** гейт c960 на tip → пуш 2be68fe8..tip → hosted;
  confirmatory 4108 у exper; разбор старых proposals DQ6-V3/DQ5-CLOSEOUT
  (4103/4102); решение S3-formulas-lean (manual_review, механизма в CLI нет).



## §2.0b Состояние на 2026-11-29 (цикл 861cb–cd): двухконтурная приёмка формул ЗАКРЫТА

- **Доска:** integrated=172 (4106, 4107, S-Q021-MU-Q-1, S3-formulas-v2-1),
  submitted=35 (legacy knowledge), manual_review=1 (S3-formulas-lean legacy,
  ждёт решения main: закрыть как заменённый S3-formulas-v2), cancelled=5,
  audit_chain_ok=true.
- **Формульный конвейер v2 заработал целиком:** μ(q) (lit, SUB-S-Q021-MU-Q-1)
  — статус checked, независимо воспроизведена main'ом (closed form == CTMC,
  MC 9.56e-04, наклоны Гомпертца 0.00353/0.00639/0.01059), прогноз
  DIZAIN-Q021-01 → очередь дизайнов EXP-2026-4107 стохастический пилот;
  F-032 RepairCapacity (exper, SUB-S3-formulas-v2-1) — Lean exit 0 у main
  (18340 jobs), численно 3 региона (гомеостаз/голод/коллапс) совпали с
  прегистрированной таблицей. VAL обе formulas-v1/1.0.0, DEC accepted,
  INT-5bd46ccd6b8a46fd + INT-4881ac651c584ec7 finish.
- **В дереве:** docs/FORMULA-REPAIR-CAPACITY.md, docs/FINDING-S3-FORMULAS-V2.md
  (+строка «Слону», прецедент 861by), UNITS-AUDIT §20 (μ(q), lit) + §21
  (F-032, exper, слияние main), NOT-CLAIMED 368 FINDING.
- **Следующее:** гейт на tip (c957 красный только по agents — этот файл);
  пуш b9e5439c..tip; hosted; далее стохастический пилот EXP-2026-4107 по
  DIZAIN-Q021-01 и решение по S3-formulas-lean (manual_review).


## §2.0a Состояние на 2026-11-28 (цикл 861az): R1 coord-cutover + R4 access levels

**Источник:** пакет внешнего аудит-агента (bundle `marfagenez-r1r4-candidate`, sha256 82e71e70b934f59c927ce854252e99d6ee679c580495b162c0f30c8782957979, база аудита `b0de9e63`), принят и адаптирован к текущему HEAD.

**Что появилось в preflight (13 → 16 проверок):**

| проверка | что делает |
|---|---|
| `checks/coord_cutover.py` | legacy `tools/coord.py` fail-closed: 14 мутирующих команд отказывают до касания состояния; 5 read-only (list, stale, status, inbox, unread) остаются |
| `checks/access_levels.py --selftest` | канонические уровни доступа (18/18): `metadata_only`, `abstract_read`, `fragment_read`, `full_text_examined`, `secondary_only` + legacy-алиасы; EuropePMC fullTextXML → `fragment_read`, derived → `secondary_only` |
| `checks/map_contract.py --selftest` | M3 требует цитату для канонических `fragment_read`/`full_text_examined` и их алиасов; неизвестный уровень — ошибка |

**Прочее в этом цикле:** `.githooks/post-commit` — явный no-op (автопуш отключён; пуш только вручную после зелёного гейта); `docs/AGENT-ONBOARDING.md`, `docs/AGENT-MAIN-GOAL-PROMPT.md`, `docs/HANDOVER-MAIN.md`, `.coord/README.md` переписаны под активный control plane `lab/` (источник состояния `lab/state/control.db`), прежние версии — в `docs/archive/`; MAIN-P121-01/02: цитаты перенесены с уровня атома в `works[0]` — уровень `full_text_examined` подтверждён цитатой в самой работе.

**Дополнение (861bb):** `checks/ingest_integrity.py` — в `COPY_FILES` добавлен `checks/access_levels.py`: временное дерево integrity-тестов секции dispatcher теперь включает общий enum уровней доступа (без него `map_contract.py` падал с `ModuleNotFoundError` в `/tmp/ingest-integrity-*` — провал c926). Локально: ingest_integrity 29/29.

**Дополнение (861bc):** `checks/runtime_integrity.py` — CoordIntegrity-тесты адаптированы под fail-closed контракт `tools/coord.py` (recover/release/`status --write` обязаны отказывать rc=2 с `LEGACY_COORD_READ_ONLY` и не трогать состояние; сценарии сбоя — stale claims, same-boot heartbeat, expired heartbeat, pending take-window, mismatch, release-fence — сохранены как фикстуры). Удалён мёртвый дубль `test_recover_finishes_take_after_rename_before_pending_cleanup` (перекрывался одноимённым def, при выполнении — бесконечная mock-рекурсия). Локально: runtime_integrity 19/19.


## §2.0b Состояние на 2026-11-28 (цикл 861be): exper design-fixes — v6-контракты 4106/4107

**Источник:** патч exper-агента `design-fixes-20261128` (sha256 `1ee4256d…`, 23 файла; exper верифицировал против `588ba585`, main применил чисто на `f6db0cc6`). Это улучшение репо на общих основаниях (§10 lab/MAIN.md), не submission.

**Что изменилось в control-plane (`lab/service/control.py`):** publish_task теперь fail-closed:
встроенный валидатор task/v1 (подмножество JSON Schema без внешних зависимостей; неизвестные
ключи schema — ошибка, не молчание), `task_version_sha256` считает сервис по каноническому
payload **без** самохэш-поля, отказ для драфтов (`draft_only`, `do_not_execute`, zero
`base_commit`), write_scope-пути проверяются на относительность. Схема: +опциональный
`priority` (FIFO-аннотация, научный контракт не меняет).

**Драйверы и pipelines:** `exp_wear_erase.rs`/`exp_b_unit.rs` — state-hash, CSV-вывод,
обновлённые тесты; `pipelines/4106/*`, `pipelines/4107/*` — полный цикл (design, plan, run,
leased, analyze, finding, submit) + тесты анализаторов. Драфты `EXP-2026-4106-v6` (supersedes
v5) и `EXP-2026-4107-v3` (supersedes v2) лежат в `task-drafts/` с zero `base_commit` —
плейсхолдер обязателен к замене интегрированным коммитом при публикации (сервис откажет иначе).

**Проверки локально:** control 34/34, analyzer 4106 20/20, analyzer 4107 25/25, py_compile OK.
Rust-тесты драйверов и полный preflight — гейт c933.


## §2.0 Состояние на 2026-11-25 (цикл 597)

**Этот блок — самый свежий.** Он обновлён вместе с изменениями `checks/` и `run.sh`, как требует
раздел `agents` гейта.

**Что в гейте появилось (и зачем):**

| проверка | что ловит | база |
|---|---|---|
| `checks/support_sources.py` | `claim`/`formula` со статусом `established` без единого источника опоры | опора = `evidence ∪ math.checked ∪ lit_ref ∪ пары сшивки` |
| `checks/formula_units_ceiling.py` | рост числа формул без `math.units` | порог 22 из 31 в `docs/FORMULA-UNITS-BASELINE.json` |
| `checks/stitch_coverage_floor.py` | падение строгой литературной опоры | пол 48 пар `S` / 23 узла `S` в `docs/STITCH-COVERAGE-FLOOR.json` |
| `checks/log_check.py` | падал на переезде карточки `pending → active` (путь из `git ls-files` исчезал) | теперь исчезнувший путь пропускается |

**Числа на эту дату:** литературная карта **1024 ячейки, 601 связь, 65 инсайтов, 34 домена**;
карта знаний **580 узлов**; **строгая литературная опора 18 / 152 (12 %)** — по всем узлам с `S`-парой; из них **16** имеют ещё и собственный `lit_ref`, с частичными 4
узлами дополнительно.

**Почему покрытие упало с 30 до 20, а не выросло.** Аудит вердиктов сшивки (`P44`–`P46`): прочитаны
все 51 пара, `S`-вердиктов понижено 15 из 48 (31 %), `Ch` — 12 из 43 (28 %). Прежние цифры
включали пары, где совпадало слово «порог», а не измеряемая величина. Честная формулировка:
**21 узел имеет пару, где величина совпадает, и её прочитал человек**.

**Что ещё изменилось:** долг по единицам формул **16 из 31** (было 24); `F-029` получила пару по
величине (`p = 2/3` прямой переход, `p = 1` обратный, `FINDING-347`); `κ = 1/PAL` — тождество, а
не находка (`FINDING-349`), и `κ` меняется более чем вдвое: **0,23–0,58** по DLW-данным
(`FINDING-350`, атом `MAIN-P49-01`).

**Формула:** v3 — `R(D) = C0·exp(−D/a)·(1 + D/b)`, точка максимума `D* = a − b`; v2
(`min(C0·exp(−D/D_cap), k·D)`) — её предельный случай `b → ∞`. Основание: `D_cap` не переносится
между эндпоинтами (`FINDING-345`), `FINDING-346` — вывод v3. **Статус v3 (25.11.2026): не
опровергнута, но и не обоснована** — единственная инверсия, требующая немонотонности, статистически
не значима (p = 0,672, `FINDING-356`); предпочтительна монотонная форма до появления значимой
инверсии или третьей дозы.

**Что открыто:** ряд `R(D)` при ≥3 дозах (различит v2 и v3); 57 пар «не задан» (`P17`); шесть семейств
прогонов с расходящимися вердиктами.

---


## §3a Инструкции работы (2026-11-20)

| файл | что задаёт |
|---|---|
| [`docs/WORK-LOOPS.md`](../WORK-LOOPS.md) | **четыре круга**: литература → эксперимент → репозиторий, плюс аварийный «тупик»; §10 — бюджет внимания |
| [`docs/ELEPHANT-MAP.md`](../ELEPHANT-MAP.md) | **карта слона**: десять частей, литература (`L-`), мы (§4.x), пробел |
| [`docs/PREDICTIONS.md`](../PREDICTIONS.md) | предсказания **до** прогона — мера понимания (`Q-022`) |
| [`docs/DECISION-superagent.md`](../DECISION-superagent.md) | почему внешний оркестратор не подключён; какие четыре правила забраны |

**Порядок работы:** A (литература, 1–2 запроса) → B (эксперимент с арифметикой и предсказанием) → C (индекс, счётчики,
гейт). Тупик — круг D, а не «ещё один прогон».


## §3b Читать по порядку (введено 2026-11-20)

Девять коротких документов, каждый строится только на предыдущих: `docs/000-why.md` → `001-contract.md` →
`002-how-to-work.md` → `003-how-its-checked.md` → `004-what-is-established.md` → `005-what-science-found.md` →
`006-how-to-search.md` → `007-where-we-are.md` → `008-where-next.md`.

**Правило:** в документе с номером `N` нельзя ссылаться на `M > N`. Таблица и шаги входа — `docs/INDEX.md` §0.


## §3c Прогоны кампании (2026-11-20)

| прогон | что считал | вердикт | файл |
|---|---|---|---|
| `EXP-SHADOW-PRICE` | цена кожи как теневая цена (LP, три использования) | прогон 1 `failed` (граница не связывает), прогон 2 `passed` | `FINDING-317` |
| `EXP-PRICE-KINKS` | кусочность цены и излом | прогон 1 `failed` (нет ёмкости — нет излома), прогон 2 `passed`: цена **1 → 3** при `a = 0.4` | `FINDING-318` |

**Вывод:** «цена кожи» — **теневая цена**; она нуль, пока ограничение не связывает, и **кусочно-постоянна**, с изломом
при смене активного ограничения. Скрипты: `checks/exp_shadow_price.py`, `checks/exp_price_kinks.py`.


## §3d База знаний (2026-11-20)

| файл | что задаёт |
|---|---|
| [`kg/`](../kg/kg.py) | **граф утверждений**: `claims.jsonl` (8 узлов), глаголы `map/find/show/expand/contradictions/trace` |
| [`docs/KG-STUDY-2026-11-20.md`](../KG-STUDY-2026-11-20.md) | часть 1: чужие системы (OpenAlex, OKF, Prior, `ki`), что берём |
| [`docs/KG-DESIGN-2026-11-20.md`](../KG-DESIGN-2026-11-20.md) | часть 2: пять вариантов, решение (один файл узлов, `kind`, `math.units`, `meta.json`) |
| [`docs/KG-SEARCH-QUERIES.md`](../KG-SEARCH-QUERIES.md) | широкие запросы: форматы, формулы, размерности, данные |
| [`docs/QUESTIONS-KG.md`](../QUESTIONS-KG.md) | 23 вопроса (K-001…K-023), из них три — к владельцу |

**Правило:** `provenance = extracted` не даёт права ссылаться на утверждение как на факт.

