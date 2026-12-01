# AUDIT-VERIFY-2026-11-30 — отчёт верификации несверенных утверждений (V1)

**Pinned:** HEAD `7e8bafab9dce6465b8e41c15fd593dd1912d783b` (цикл 861di), 2026-11-30 ~09:00Z.
**Источник:** PLAN-AUDIT-MERGE-2026-11-30 §0.3. Ничего не чинится — только факты и обновление статусов.
Все числа — из живых источников (git, GitHub API, файлы репо, логи гейтов c985/c988/c989) на момент отчёта.

## Результаты по §0.3

1. **112 заголовков L-NNN vs 108 записей — ПОДТВЕРЖДЕНО.** Уникальных `L-NNN` в docs/ELEPHANT-LITERATURE.md = 112; literature/coverage.json records=108, sections=108. Расхождение 4 — починку (генератор или заголовки, НЕ числа) делать в B5; здесь только фиксация.
2. **KG: 1206/915/121/6 — ПОДТВЕРЖДЕНО.** kg/nodes.jsonl по kind: claim=121, formula=32, experiment=421, definition=10, gap=3, correspondence=2, evidence=617 (всего 1206); reachability-report (пересчёт 861dh): 163 узла-вывода, 6 достижимых, 133 no-link, 11 no-source, 13 legacy isolated, изолированные L-109..L-112 без фиктивных связей; checks/test_kg_reach 6/6 OK.
3. **CI PASS — ПОДТВЕРЖДЕНО** (hosted success: 46353523899 @712acf48, 46371267505 @a5d81f55, 46379819001 @7f9cba15). **заявленное аудитами число теорем (338) НЕ ПОДТВЕРЖДЕНО: фактически 317 теорем** (290 Medium + 27 Legacy; строка гейта «теорем: 290 Medium + 27 Legacy»). **0 sorry — ПОДТВЕРЖДЕНО** гейтом в lean-секции; сырой grep «sorry» по laws/ даёт 2 вхождения в комментариях, не в proof-ах. **124 lab-теста — ПОДТВЕРЖДЕНО (числа на ту дату)** (Ran 124 tests, OK, skipped=1 в c988/c989).
4. **15 draft PR — ПОДТВЕРЖДЕНО** (open PR = 15, все draft). **Веток — 45** (первая страница API; аудит говорил 39 — устарело). **Branch protection master: HTTP 404** — защита отсутствует, O1 остаётся оператору.
5. **compute_hash хэширует кадры и зависит от every — ПОДТВЕРЖДЕНО.** core/src/trace.rs: Run = frames + hash динамики; `compute_hash(frames)` = FNV-1a по битовым паттернам каждого записанного числа в кадрах; параметр `every` (шаги между сэмплами Memory-организма) записан и меняет кадры — «a run that looks every fourth step and a run that looks every step are different experiments»; `hash_with_protocol` дополнительно подмешивает имя протокола. Следствие для B4: экспорт ≠ идентичность динамики; тест every-инвариантности обоснован; в манифесте нужны версии rustc/lean/verus.
6. **Третий потолок — текст подтверждён.** docs/MODEL-CEILINGS.md: «с двумя независимыми величинами **впервые появится обмен** между ними, и «цена» перестанет быть…» = открытый третий потолок Q-018 «две независимые величины + обмен» (два других сняты).
7. **Дрейф «ребёнок» — НЕ НАЙДЕН.** Упоминания только в docs/VISION.md (метафора книги «о том, как быть с ребёнком»); laws/README.md, GOAL.md, docs/WHERE-WE-ARE.md чисты.
8. **Trust-gates P2–P6 — статус:** P3–P6 реализованы как one-shot review-gated прототипы на ветке work/continuous-formalization-p3-p6-2026-11-30 (не регистрируют validator profiles, не публикуют задачи, не пишут канонический KG, не трогают laws/); **P2 sandbox НЕ реализован** («The export is not the P2 sandbox, not a registered validator»); P6 CLI fail-closed (schema ≥ v7, audit chain, idle-условия). Запрет регистрации P2 Lean runner до закрытия trust gates сохраняется.
9. **Toolchain гейта:** .github/workflows/gate.yml — dtolnay/rust-toolchain@stable (точная версия НЕ запинена), rustup 1.100.0-x86_64-unknown-linux-gnu для Verus, elan устанавливается с --default-toolchain none + laws/lean-toolchain (leanprover/lean4:v4.36.0-rc2); rust-toolchain.toml в корне отсутствует. **D1 подтверждён как незакрытый.** VM rustc = 1.100.0-nightly (8925ea358 2026-08-20); в hosted — stable (дрейф сред подтверждён).
10. **«1750 коммитов / 172 integrated» — УСТАРЕЛО:** git rev-list --count HEAD = 1916; lab status: integrated=176 (submitted 31, cancelled 9, claimed 1, ready 2, cancellation_requested 1, rejected 1, leases_active 1, audit_chain_ok=true).
11. **coverage.json (§0.1#10) — ПОДТВЕРЖДЕНО:** records=108, full_text_examined=12, abstract_read=60, fragment_read=1, secondary_only=35, without_locator=34 (список ID в файле), with_locator=74, with_artifact=13, with_abstract_sha256=17, legacy=88, downgraded — список в файле.

## Обновление статусов (разблокировки)

- **B3** — разблокирован: остаточная дыра World (прямой Organism::step без validate, мутация pub-полей) подтверждена чтением life.rs/organism.rs (§0.1#14); узкий фикс можно делать.
- **B4** — разблокирован: зависимость хэша от кадров/every подтверждена (п.5); тест every-инвариантности и toolchain-поля манифеста обоснованы.
- **B5** — разблокирован: расхождение 112/108 реально (п.1); чинить генератор/заголовки, числа не трогать; фантомные DOI-классы Q-004/Q-020 остаются входом self-test.
- **D1** — подтверждён незакрытым (п.9); канал stable не запинен — до пина каждая инсталляция CI может дрейфовать.
- **D4** — счётчики доступны (п.10); генерация THROUGHPUT.md возможна после решения по мораторию.

## Отклонения от плана (регистрация, не чинить здесь)

- Порядок очереди нарушен исторически: фаза A влита (861dh) ДО V0/V1; причина — внешний агент доставил готовую rebased-ветку, а V0/V1 отсутствовали в репо. На будущие фазы (B/C/D) контракт «V1 прежде B3/B4/B5/D1/D4» теперь исполнен.
- Число теорем (в аудите — 338) и «1750 коммитов/172 integrated» из аудитов — устаревшие числа, в репо соответствующих строк не найдено (живые числа: 317 теорем; 1916 коммитов; 176 integrated).

**Слону:** V1 закрывает последнюю небуквенность между аудитами и деревом: прибор знает свои факты (317 теорем на эту дату, 1916 коммитов, 176 integrated, 112/108 расхождение зафиксировано), и фазы B/D больше не строятся на непроверенных числах.
