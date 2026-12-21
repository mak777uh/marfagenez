# REVIEW-NOTES from ci-reviewer-2 turn 3 (package 2b verdict NO_BLOCKERS) — для следующих пакетов
1. **Q-146 strengthening (non-blocking, внести при исполнении):** негативный контроль — посаженный неисполняемый инструмент обязан краснить исправленный GC-1 (selftest обе стороны); приоритет Q-146 держать под ревью (126-цикловая тихая смерть 1318–1444). Обе половины нужны: membership профиля И класс-фикс GC-1 (execution, не mention).
2. **Q-148 реализация (предпочтение ревьюера):** расширять goal_axes_generated.py, НЕ отдельный lint (иначе GC-1 orphan ratchet + gate-protects + coverage-baseline cascade). Правила: (i) level-consistency — парсить «уровень (\d)»/«level (\d)» из why-prose и требовать == round(value*3) (именно это поймало бы reproduction: why «уровень 0» vs value 1.0 → level 3); (ii) witness presence — why обязан цитировать ≥1 witness id (FINDING-\d+|Q-\d+|цикл \d+). Полное правило «тот же цикл/свидетель, что value» сегодня частично автоматизируемо (у value нет machine-readable provenance) — записать ограничение в move, неверифицируемые случаи SKIP громко (rc=3), никогда тихая зелень.
3. **goal_queue last_cycle quirk (pre-existing):** last_cycle() ключится на последний заголовок «### Цикл » (AGENT_LOG.md:31555 = цикл 1443), bullet-записи 1444/1445 вне окна; проверка прошла через поле cycle-1443 «- **queue:** Q-132». Кандидат в instrument-hardening follow-up (Q-146/Q-147 scope): унифицировать формат записей или научить last_cycle bullet-формату.
4. **Стиль журнала:** упоминания sha в backticks (commits_named_in_log извлекает только backtick-хэши, checks/log_check.py:503). В будущих bullet'ах писать `ca8ffaa2` в backticks.
5. **n75 data persistence (ревьюер подтверждает риск):** решение по данным для null=f/7 гейта должно требовать ЛИБО in-repo raw per-event логи, ЛИБО frozen-seed детерминированный регенератор, чей вывод sha совпадает с пином REPRO-KIT (839796f0…468d). Записано в E0.1-CEILING-GATE-DESIGN.md (E0.1b).
6. **Ревьюер не подтверждает ceiling theorem** (нет в его контексте) — DP/Fisher/Wilson перепроверка считается заявлением координатора; моя песочничная верификация (MATH-VERIFICATION-2026-12-21.md) это и есть доказательство, при коммите теорем в граф приложить воспроизводимый код.
7. Package-2 optional selftest strengthenings остаются открытыми: quote+why-both case; len==20 boundary (20 accepted/19 refused); non-string why; value outside [0,1].
8. **Порядок push (условие ревью):** full quick gate на HEAD b86bb0c0 → затем push ca8ffaa2 + b86bb0c0 вместе (push_gate.py проверка окна/hosted runs).

## Статус на момент записи
- ca8ffaa2 (пакет 2) и b86bb0c0 (пакет 2b) ЗАКОММИЧЕНЫ. Quick gate на b86bb0c0 ЗАПУЩЕН в фоне (wsl_gate.py, process id в текущем статусе). Push после зелёного.
- Пакет 3 (Q-18 v3 re-review) ОТПРАВЛЕН ci-reviewer-2; файл v3: /mnt/c/Users/Admin/.vibe/scratch/63f4b9d9-8de2-4fe8-8012-eaafe8e73a5c/PREREG-Q18-machinery-carrier-DESIGN-v3.md (81 строка).
- Новые документы координатора (scratch, к коммиту через ревью в docs/AUDITS/ + docs/): MATH-GRAPH-SUPPLEMENT-2026-12-21.md, NEW-THEOREMS-2026-12-21.md (T1–T7), MATH-VERIFICATION-2026-12-21.md, DESIGN-NEXT-EXPERIMENTS-2026-12-21.md (v2), AUDIT-SYNTHESIS-COORDINATOR-2026-12-21.md, OWNER-DECISIONS-2026-12-21.md, LICENSE-MEMO-2026-12-21.md, E0.1-CEILING-GATE-DESIGN.md, PREREG-L3-STRUCT-001-SKELETON.md.

## Erratum C10 (запись этого docs-пакета, цикл 1445, 21.12; формулировка из review_msg turn 11 + поправка K6 вердикта turn 11)

**Erratum PREREG-Q18 (prereg заморожен коммитом `812dd49b`):** строка 51 замороженного
`docs/prereg/PREREG-Q18-machinery-carrier.md` перечисляет добавленную сетку как
«cap_build × cap_wear × part_rate», что противоречит оперативной строке 53 того же файла
(part_rate ЗАМЕНЁН на decay; part_rate фиксирован шаблонным 0.02). Харнесс
(`core/examples/q18_sweep.rs`, коммит `ece09d3d`) и исполненный sweep 36 прогонов
(бандл `results/q18-stage1/`, `docs/FINDING-2245.md`, коммит `dca1da6f`) следуют строке 53.
Замороженный файл НЕ правится — erratum записан здесь именованно (C10 вердикта turn 10).

**Примечание о книгах (поправка K6 вердикта turn 11):** top-up границы в замороженной
инициализации §2 вносит +4.0 массы вне леджера (start_mass фиксируется внутри `new()` до
top-up; probe измерил mass_residual=4.000000e0 при t0, energy_residual=0). Stage-1 книги
поэтому — delta-from-t0: fail-closed `check_books` требует mass_residual == ровно
named-инъекции top-up (book0_mass, захваченной при t0), а не абсолютного нуля; утечки
сверх названной инъекции не допускаются.
