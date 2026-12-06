# PLAN-MASTER-2026-12 — консолидированный план (мост + аудит + хост)

Дата: 2026-12-06. Владелец политики: main. Источники: внешний аудит программы
(docs/audit/2026-12-06-EXTERNAL-AUDIT-VERIFIED.md — все кейсы верифицированы локально),
аудит моста и его v3.1 (фиксы №1-10 приняты), план PLAN-MAIN-LOOP (закрыт), TASK-BS-7.
Правила приёмки каждого пункта: (а) замер до/после, (б) негативный контроль,
(в) строка в docs/TOOLS-REGISTRY.md. Интеграция — main из канон-чекаута (canon-guard);
пуш автоматический после каждого зелёного цикла (решение владельца 06.12, lab/MAIN.md §1).

## §1. Очередь кодовых нарядов (worker, по порядку)

1. **CODE-2026-0019 — приборы целостности, часть 1 (P-202, P-203).** ПУБЛИКУЕТСЯ СЕГОДНЯ.
   - `checks/payload_charset.py` (P-202): скан tracked *.py *.sh *.patch *.json *.jsonl —
     вне ASCII в идентификаторах/ключах, CJK U+4E00..9FFF, zero-width U+200B..200D/FEFF,
     U+FFFD, CRLF → RED с файлом/строкой/кодпоинтом/именем. Кириллица в комментариях/
     docstring — allowlist. docs/ и literature/ не сканируются. Метрика в lab/perf-ledger.jsonl.
   - `tools/apply_patch.py` (P-203): вход JSON {file, old, new, expect_count:1}; отказ rc=1
     с именованной причиной при count != expect_count, не-ASCII/CRLF в коде, изменении файла
     с момента чтения. Запись атомарная (.tmp+mv), квитанция lab/state/mutations.jsonl
     {file, sha256_before, sha256_after, count, ts, actor}.
   - Selftest обе стороны: подложенный дефект → RED по имени; чистое дерево → GREEN;
     old с опечаткой → отказ и файл побайтно неизменен.
   - Подключение в run.sh — зона main (как в 0018). write_scope: checks/payload_charset.py,
     tools/apply_patch.py, lab/tests/test_payload_charset.py, lab/tests/test_apply_patch.py,
     docs/TOOLS-REGISTRY.md.
2. **CODE-2026-0020 — приборы целостности, часть 2 (P-201).** `tools/agent_canary.py
   --write|--verify`: 809-байтный ASCII-payload из seed (модель его не набирает), write/read/
   sha256-сверка. Правило: канарейка в начале длинного хода; красная → ход дробится.
   Метрика canary_failures. Пункт «inline ≤120 символов» ОТКЛОНЁН main (см. цикл 892).
3. **CODE-2026-0021 — мост v3 (BS-0+BS-1+BS-2+BS-3).** После 0019/0020.
   - `tools/bridge/watcher.sh` v3.1 (код зафиксирован во внешнем аудите, фиксы №1-10
     включены): hot loop off-9p (пульс/лог/спул на /run/marf-bridge, зеркало пульса на 9p
     раз в 30 с), воркеры long/fast под flock (9>&- у детей, подъём по /proc/stat, $BASHPID),
     sha256 от спула после tr -d '\r', timeout --kill-after (rc=124 → outcome=timeout,
     unknown != failed), квитанция JSON, отказ при неудачном cd (не `|| cd /`), .tmp+.ready,
     legacy-окно стабильности + WATCHER_STRICT_READY после миграции.
   - `tools/bridge_put.sh` v3 с ФИКСОМ MAIN: `tmp="$cdir/.$slug.tmp.$$"` (PID в имени! —
     в присланном v3 `tmp=".$slug.tmp.$"` без PID: два публикатора одного slug пишут в один
     tmp → порча контента). mv -n + проверка исчезновения tmp; отказ при занятом номере.
   - `tools/bridge_seq.sh` v3: счётчик из файла, O(1).
   - **ПЕРЕНОС ХУКОВ в репо-копию ДО деплоя** (блокер): живой watcher, строки 75 и 85 —
     `inbox_sync` (timeout 20) и `main_inbox --write` (timeout 60) в /var/log/*.log.
     Без этого deploy тихо убивает координацию.
   - `tools/bridge/deploy.sh` + `checks/bridge_copies_match.py` (CRLF-нормализованно,
     квитанция lab/state/bridge-deploy.json, selftest 4 стороны: green/live-drift/missing/repo-drift).
   - `checks/bridge_contract.py --selftest` (BS-1/BS-2): обе стороны; мутант без flock краснеет.
   - Приёмка на /tmp-базе WATCHER_ONCE=1; **деплой только main**, из канон-чекаута, после
     зелёного preflight, в окне без идущего гейта. В окне деплоя: чистка мусора очереди
     (cmd/*.cmd 1057/1058, cmd/*.sh.tmp 1351-1416 — сироты неатомарных публикаций).
   - BS-0.2 бесплатно: квитанции несут started/ended/sha256 → p50/p95 publish→start из JSON.
   - BS-0.3 после деплоя: idle-цена 9p — /proc/<pid>/io syscr-дельта за 60 с (strace в системе
     НЕТ; опционально apt-get install strace с прокси off).
4. **CODE-2026-0022 — preflight пул, шаг 1 БЕЗ кэша (BS-5.1) + BS-0.1.** После 0021.
   - `tools/preflight_pool.py` (код из аудита проверен: selftest 5/5, парсер run.sh → 191/89):
     пул read-only, писатели последовательно, порядок отчёта = serial.
   - BS-0.1: 5 строк в preflight_check() run.sh — секунды каждой проверки в
     lab/perf-ledger.jsonl (section=preflight); топ-10 по леджеру, не по прозе.
   - Приёмка: jobs=1 и jobs=6 на одном HEAD — идентичные множества rc и имён.
   - **Кэш selftest'ов (BS-5.2) — ОТДЕЛЬНО и последним**, только по явному списку чистых
     (prove-purity необходима, не достаточна). CI/коммит — всегда полный прогон.

## §2. W0 аудит-наряды (после 0019/0020, параллельно с мостом по импакту)

- **AUD-T1 (A-01):** `tools/gen_status.py --check` в preflight (STATUS протух относительно
  core/docs/models/kg → RED); factual-секции README через live-маркеры; STATUS править
  ИСТОЧНИКОМ (gen_status), не руками. 1 цикл.
- **AUD-T2 (A-02):** `doc_links` — backtick и plain-text пути (docs/…md, checks/…py),
  redirect-семантика для известных мёртвых (обязан называть новый путь). Кейс WHERE-WE-ARE
  СНЯТ (файл существует). 0.5 цикла.
- **AUD-T3 (A-03):** триаж L-088 (downgrade или правка метаданных; перезаякорить
  survival/viability на первичку: Aubin, Montévil–Mossio, Beer/Agmon L-086/087);
  правило R13 sanity: first_author не подстрока заглавия, год в диапазоне, URL-only —
  обязательные publisher_class + vetting + retrieved_at; счётчик unvetted URL-only
  с baseline-храповиком. 1 цикл.
- **AUD-T4 (A-04):** `research_state_fresh` — код до контракта: R2 для всех 7 типов ID
  (не только FINDING), скан docs/ И research/ (убрать break), docstring по факту (7 секций
  или 8-я добавляется — решить по импакту). 0.5 цикла.
- **AUD-T5 (A-05):** верифицировать «59 проверок» (факт: 197) и «501 тестов Rust»
  (cargo test); закрыть дыру класса live-маркерами; список разделов `all` генерировать
  из фактических секций run.sh. 0.5-1 цикл.
- **AUD-T6 (A-08):** тег `science|harness|debt` обязателен в каждой записи AGENT_LOG;
  доля генерируется в owner_digest. Пол НЕ вводить (Q-044). 0.5 цикла.

## §3. W1/W2 — после решений владельца

- **AUD-T7 (A-06):** инвентаризация Verus↔core; для каждого закона без двойника — двойник
  в core + parity-тест ИЛИ пометка в claims «закон об абстрактной модели»; exec/proof split
  в Verus-источнике; seeded differential parity через FFI (0 ulp целочисленные); негативный
  контроль off-by-one краснеет. 2-3 цикла.
- **AUD-T8 (A-07 skeleton):** projection-runner — life golden-hash как параметрический срез
  CW. ОБЯЗАТЕЛЬНО в среде core (closure-world сейчас Python-чекер, life — Rust; побитовость
  гарантирована только при одном ядре). Не сходится побитово → честный исход по шести исходам,
  не подгонка. Правило нового мира — Q-048. 1-2 цикла.
- **AUD-T9 (A-09):** aging очереди Q (Q-045): N=10 циклов → дефолт с записанным допущением
  + окно вето; batch-сессия по Q-002/003/007/008/009. 0.5 цикла.
- **T9-прereg (A-10/Q-047):** «размытие перехода/ширина гистерезиса vs амплитуда шума» в CW3,
  held-out + нокаут, предрег + MDE ДО прогонов, дисциплина «полюс != складка». 4-6 циклов.
- **Бумага v2 (A-10/Q-046):** «цена замыкания»: closure/repair polynomials + CW4 нокаут/rescue
  + CW2 консервация; v1 заморозить как запись первых линий. 2-3 цикла.

## §4. Решения владельца (тексты вопросов; ответ → запись в docs/QUESTIONS.md)

- **Q-044.** Пол science-доли циклов: (а) без пола; (б) >=40% за скользящие 20; (в) иной.
  Рекомендация: сначала 20 циклов измерения (AUD-T6), потом (б).
- **Q-045.** Aging очереди Q: (а) N=10 → default+вето; (б) N=20; (в) без политики.
  Рекомендация: (а).
- **Q-046.** Бумага: (а) v1 freeze + v2 «цена замыкания»; (б) одна расширяемая; (в) внутренняя
  связность. Рекомендация: (а).
- **Q-047.** Критерий успеха Q-018: (а) «предсказала не заложенное + held-out + пережило
  нокаут»; (б) потолки; (в) сводка. Рекомендация: (а), первый кандидат — гистерезис vs шум.
- **Q-048.** Правило нового мира: (а) паспорт только с projection-планом или явным
  «не сводится» + причина; (б) без правила. Рекомендация: (а).

## §5. Хост и диск — за владельцем (требует wsl --shutdown)

1. Компактация vhdx: ожидание ~21 ГБ (vhdx 67.5, занято 46). Порядок: внутри WSL —
   удалить лишние worktrees (/root/wt = 7.1 ГБ), дубли core/target, старые gatepin-tmp;
   `apt clean`; `journalctl --vacuum-size=100M`; **`fstrim -av` ОБЯЗАТЕЛЬНО**; затем
   `wsl --shutdown` → compact/diskpart (Optimize-VHD при наличии модуля).
2. Sparse НЕ включать (Microsoft отключил из-за порчи данных; блокирует compact).
3. После shutdown, поведением (урок P-078): `maxCrashDumpCount=1` (ключ документирован),
   `crashDumpFolder` и `swapFile` на D:\WSL\ — но только после `wsl --manage Ubuntu --move
   D:\WSL\Ubuntu`. `swap=0` сейчас осознан (C: 96.7%); 8 ГБ swap на D: дешевле OOM-kill Lean.
4. Замер до: vhdx размер, свободно C:, %TEMP%\wsl-crashes (03.12: 2.1 ГБ вычищено) — сверить
   после.

## §6. Цикл main (сделано/в работе)

- Сделано 06.12: пуш автоматизирован (правило владельца, lab/MAIN.md §1); PLAN-MAIN-LOOP
  закрыт (T0-T2); cycle_close + instruction_structure в гейте; SSH-канал WSL поднят и
  верифицирован (sshd 127.0.0.1:2222 по ключу, алиас `ssh wsl`, roundtrip 7200 байт байт-в-байт,
  постоянство через wsl-boot.sh; записано в AGENTS.md).
- Этот цикл (893): артефакт аудита + PLAN-MASTER + AGENTS.md SSH + публикация CODE-2026-0019.
- Дальше: T3 lab_metrics digest_coverage (после стабильного cycle_close); T4 Telegram;
  lab/MAIN.md 234 → 220 (потом S4 жёстким).
- Мониторинг: exper-3 EXP-2026-4123 (DQ7L4 решающий прогон) — submission через lab.cli.main
  submit, приёмка main по замороженным полосам.

## §7. Anti-goals (не делать)

Не плодить приборы без wiring в run.sh (иначе не существует, P-009); не править производные
руками (STATUS, nodes.jsonl, генерируемый markdown); ретроактивность запрещена (P-200);
не закрывать чужие долги молча (P-167, GC, P-104); не подкручивать числа под порог;
кэш preflight только по явному списку доказанно чистых; force-push и чужие ветки — только
явно; топологию «агент не имеет доступа к atoms.jsonl, история из одной руки» не трогать.
