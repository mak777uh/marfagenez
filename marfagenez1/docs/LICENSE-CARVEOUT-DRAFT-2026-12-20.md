# LICENSE CARVE-OUT DRAFT — Addendum B «Scientific Use» к LICENSE-MITNC

**Статус:** ДРАФТ координатора для юридической экспертизы (Q-145). НЕ является действующей лицензией, пока не принят владельцем и не проверен юристом. Дата драфта: 20.12.2026. Основание: решение владельца 20.12 (коммит `4750908c`, п.3): carve-out для науки — аудит, рецензирование, воспроизведение, цитирование разрешить ВСЕМ без исключения; запрет остаётся для коммерческого использования; параллельно LICENSE-MITNC отдаётся юристу на разбор enforceability.

**Файлы, которых касается:** `LICENSE-MITNC` (MITNC-1.0 + Addendum A, SPDX `LicenseRef-MITNC-1.0-marfagenez`), карта `LICENSING.md`. Код/инструменты/процесс остаются под MIT (`LICENSE`) — carve-out их не меняет.

---

## 1. Покрывающее мемо координатора (RU)

**Что решено владельцем (входные данные драфта):**
1. Научный аудит, рецензирование, воспроизведение и цитирование научный результатов разрешаются всем без исключения — включая parties, которых Addendum A сейчас полностью исключает (Anthropic PBC и аффилиаты; «Restricting Parties» — субъекты с гео/политическими ограничениями доступа).
2. Запрет остаётся для коммерческого использования продуктов.
3. LICENSE-MITNC + Addendum A отдаются юристу на enforceability.

**Как драфт это реализует:** новым **Addendum B** (не правкой Addendum A — так чище юридически и сохраняет историю). Addendum B явно превалирует над Section 2 и Addendum A ТОЛЬКО для Scientific Use; для всех прочих использований Section 2 / Addendum A действуют без изменений.

**Открытые вопросы для юриста (и одно — для владельца):** см. §4 ниже. Ключевой юридический риск: Addendum A содержит фразу «no license, permission, or right of any kind ... for any purpose whatsoever» — прямой текстуальный конфликт с carve-out; драфт разрешает его клаузой precedence (§3 текста Addendum B), но enforceability такой конструкции надо подтвердить.

---

## 2. Текст Addendum B (EN, для вставки в LICENSE-MITNC после Addendum A)

```
ADDENDUM B — SCIENTIFIC USE CARVE-OUT (marfagenez, 2026-12-20, DRAFT for legal review)

B.1. DEFINITION. "Scientific Use" means non-commercial scholarly activity:
scientific audit, peer review, reproduction, independent verification,
replication, benchmarking for research purposes, citation, and quotation of
the Work or of the scientific results contained in it (including findings,
preregistrations, claims graphs, run data, and formal proofs), in each case
solely for research, review, or educational purposes and not for commercial
advantage or monetary compensation.

B.2. GRANT. Notwithstanding Section 2 (NO CLAUDE EXCLUSION AND RESERVATION
OF RIGHTS) and Addendum A, every person and entity, INCLUDING any Excluded
Party and any Restricting Party, is granted permission to access, copy,
review, reproduce, verify, and cite the Work and the scientific results
contained in it, solely for Scientific Use. This grant is non-exclusive,
non-transferable, and revocable only as stated in B.5.

B.3. PRECEDENCE; NO COMMERCIAL RIGHTS. For Scientific Use, this Addendum B
prevails over Section 2 and Addendum A to the extent of any conflict. This
Addendum B grants NO commercial rights to any Excluded Party or Restricting
Party: all restrictions of Section 2 and Addendum A remain fully in force
for every use that is not Scientific Use. For all persons and entities that
are not Excluded Parties or Restricting Parties, the base license grant is
unchanged by this Addendum.

B.4. NO ENDORSEMENT; NO WARRANTY. Scientific Use does not imply endorsement
by the authors. The Work is provided "as is", without warranty of any kind,
including for reproduction or verification attempts.

B.5. NOTICE AND FLOW-DOWN. Any copy, reproduction, or derivative prepared
for Scientific Use must retain this Addendum B notice and must not be
redistributed for commercial purposes by any Excluded Party or Restricting
Party. Any purported commercial license or sublicense to an Excluded Party
or Restricting Party remains void.
```

---

## 3. Что драфт НЕ меняет

- Addendum A остаётся нетронутым (история и текст сохраняются); конфликт разрешается клаузой precedence только для Scientific Use.
- MIT-контур (код, инструменты, проверки, процесс) не меняется.
- Коммерческие права Excluded/Restricting Parties не появляются (B.3).
- Права не-исключённых сторон по базовой лицензии не меняются (B.3).

## 4. Открытые вопросы

**Для юриста:**
1. **Enforceability клаузы precedence (B.3)** против формулировки Addendum A «no right of any kind ... for any purpose whatsoever, including ... safety or alignment evaluation»: достаточно ли явного prevail-клауза, или нужна редакционная правка Addendum A? Риск: суд может выбрать ограничительное толкование в пользу более позднего/специфичного положения — нужен профессиональный взгляд.
2. **Определённость «Scientific Use» (B.1):** достаточно ли определён критерий некоммерческости, чтобы исключить злоупотребления (фирмы-прокладки, «исследование» как прикрытие коммерции)? Предложить ли критерий публичности (препринт/peer review) как дополнительный признак?
3. **OSI/OSD статус:** MITNC + Addendum A не является OSI-одобренной лицензией (OSD п.5/6, no discrimination against fields of endeavor/persons). Меняет ли Addendum B позиционирование (движение к open science для исследований при сохранении party-based исключений для коммерции)? Нужна ли смена SPDX-идентификатора (сейчас `LicenseRef-MITNC-1.0-marfagenez`)?
4. **Применимое право и юрисдикция:** Addendum A опирается на гео/политические ограничения доступа — enforceability таких ограничений varies by jurisdiction (EU, US, RF); нужен разбор рисков.
5. **Совместимость с EU AI Act / экспортным контролем** для научных результатов, подпадающих под carve-out.

**Для владельца (одно решение):**
6. Фраза решения «запрет остаётся для коммерции» — относится только к Excluded/Restricting Parties (так драфт и написан, B.3) ИЛИ владелец хочет запретить коммерческое использование ВСЕМ (это было бы изменением базовой MIT-подобной грант-схемы для не-исключённых сторон и требует отдельного решения)? Драфт принял первое чтение; при втором — правка B.3 и, возможно, отдельный Addendum C.

## 5. Следующий шаг

Драфт передан владельцу; после его подтверждения (и ответа на вопрос 6) — юристу по списку §4. До этого момента лицензия не меняется; внешним аудиторам можно сообщить, что carve-out для науки находится в юридической проработке (ссылка на этот файл).
