# REALDATA-001 design review — provenance addendum

**Дата:** 2026-12-20
**Цикл:** 1431
**Статус:** FINAL ADDENDUM к `PREREG-REALDATA-001-design-review-2026-12-20.md`; старый документ не переписан
**Решение:** REALDATA-001 остаётся **PARKED / DESIGN-BLOCKED**, herd/S2F прогонов по-прежнему нет

power-contract: exempt — provenance-разбор сохранённого design evidence, не новый confirmatory-протокол и не прогон

## 1. Новая информация после cycle 1429

Follow-up независимого агента `power-sim` обнаружил durable местоположение отчёта и уточнил provenance:

- отчёт находится в Windows scratch `rev2work/full10000.json` и доступен из WSL через `/mnt/c/.../rev2work/full10000.json`;
- `full10000.json` создан **на один edit раньше** финальных байтов `stress_model.py`;
- последний edit, по отчёту автора, сделал sham-target arms всегда H0-equivalent под `--alternative` и поправил docstring.

Следовательно, пара `(model sha256, report sha256)`, приведённая в cycle-1429 review, является **result-consistent, но не byte-identical-code → report**. Предыдущий FINAL-документ не редактируется задним числом; эта оговорка действует как отдельный addendum.

## 2. Хэши и сохранность

Main самостоятельно сверил фактические байты:

| Артефакт | SHA-256 | Результат |
|---|---|---|
| `full10000.json` | `34897108922103c9cbf2ad73b89938e2208c1d44fbbae7ea009e25f03a4e91eb` | совпадает с цитированным |
| `stress_model.py` | `e921dbc57ed9a8fa81beb1225eca478e035200e6e5db39003a76eb6dbc746a34` | совпадает с цитированным |

Отчёт сохранён в `/tmp/stress-independent/full10000.json`; durable оригинал остаётся в Windows scratch. Полный evidence bundle: `/tmp/marfagenez-rev2-scratch-evidence-38c312f8-v2.tar.gz`, SHA-256 `86f705188450941fc16cfa35b2d62896ef23352a804753494a3641be8ed150fc`.

## 3. Независимая проверка main после оговорки

1. В сохранённом отчёте `alternative=false`, `trials=10000`, `master_seed=20261220`.
2. В финальном `gen_scenario` (`stress_model.py:250-315`) при H0 `ssq=1.0`, поэтому `b=sqrt(1−a²)` и `b_arm=sqrt(1−a²)` численно совпадают; sham-target arms используют тот же declared RNG path. Это согласуется с описанным автором характером последнего edit для default-H0 отчёта.
3. Main заново рекурсивно пересчитал **80** сохранённых `count/trials → rate/Wilson lower/upper` ячеек и все **20** acceptance checks напрямую из `/tmp/stress-independent/full10000.json`. Результат: **DISCREPANCIES=0**, `RECALCULATED_ACCEPTED_LAG=None == REPORTED_ACCEPTED_LAG=None`. Лог: `/tmp/verify-realdata-provenance-cycle1431.log`; скрипт сохранён в evidence bundle.
4. Решающие нарушения прежние:
   - lag 10 `ar05_shuffle_subset:primary`: upper `0.062068707770 > 0.06`;
   - lag 4 `ar09_tie:dm_only`: upper `0.086216840637 > 0.06`;
   - lag 4 `ar09_tie:primary`: upper `0.085704390066 > 0.06`.

Автор также сообщил о post-edit `full2000` rerun с теми же числами, но before/after пару байтов main самостоятельно не восстановил. Поэтому этот rerun здесь **не выдаётся за независимое доказательство** инвариантности.

## 4. Влияние на решение

**Арифметика NO-GO не изменилась; парк и запрет herd run сохраняются.** Оговорка ограничивает provenance, а не пересчитанные rates/Wilson bounds. Она не является новым научным результатом и не даёт права менять thresholds, lag, scenarios или seed blocks post hoc.

Однако будущие ссылки обязаны говорить **result-consistent**, а не byte-identical-code. Перед любым будущим REALDATA confirmatory нужен новый frozen model rerun, в одном evidence bundle сохраняющий точные байты кода, отчёта, параметров, seed rule и environment. Текущие `+13000/+13100` этим addendum не активируются.

## 5. NOT-CLAIMED

- Нет нового herd/S2F прогона и нет подтверждения размера/мощности на реальных данных.
- Нет доказательства, что все возможные правки модели безвредны; проверен только описанный default-H0 path и сохранённый отчёт.
- Нет основания разморозить REALDATA-001 или считать стилизованный MC доказательством о реальном стаде.
