# M-05: EXP-2026-4121 и EXP-2026-4122 проверены. Строка доски устарела, сдачи полные

**Дата:** 05.12.2026
**Задача:** `docs/agent/MAIN-BOARD.md`, строка M-05 («не взяты две сдачи»).
**Роль:** experiments, исполнитель.
**Ветка / worktree:** `vibe/cw-take` → `/root/wt/cw-take`, база `c49faf2e`.
**Что изменено в дереве:** ничего в двух бандлах. Все посадки дефектов — в копиях
(`/root/rr/...`). Рабочее дерево после работы чистое.

---

## 0. Итог

Строка M-05 **устарела**. На базе `c49faf2e`:

| Задача | Статус в `control.db` | Сдача | Вердикт `validate_submission.py` |
|---|---|---|---|
| `EXP-2026-4121` | `integrated` | `SUB-EXP-2026-4121-5` | `accepted`, 5/5 проверок `rc=0` |
| `EXP-2026-4122` | `integrated` | `SUB-EXP-2026-4122-5` | `accepted`, 5/5 проверок `rc=0` |

Доделывать сдачи нечего: они приняты и интегрированы. Работа, которую они просили, —
это **проверка**, и она нашла один настоящий дефект (в приборе, не в сдачах) и одну
слепую зону (в самопроверке прибора). Оба названы ниже с командами.

---

## 1. Фактическое состояние

```
$ python3 -c 'SELECT id,status,current_version,claimed_by FROM tasks ...'
{'id': 'EXP-2026-4121', 'status': 'integrated', 'current_version': 2, 'claimed_by': None}
{'id': 'EXP-2026-4122', 'status': 'integrated', 'current_version': 2, 'claimed_by': None}
```

```
$ LAB_DB=/root/marfagenez/lab/state/control.db \
  python3 lab/workcells/main/validate_submission.py SUB-EXP-2026-4121-5
   blobs_sha256           rc=0 26/26 artifacts verified against the tree
   bundle_manifest        rc=0 манифест сходится с деревом: 26 записей, дайджест 0965326088e6
   version_pinned         rc=0 submission pins task v2, current_version=2
   write_scope_contract   rc=0 все артефакты внутри write_scope
   finding_final          rc=0 находка сдана с финальным статусом
   recommendation: accepted

$ ... SUB-EXP-2026-4122-5
   blobs_sha256           rc=0 18/18 artifacts verified against the tree
   bundle_manifest        rc=0 18 записей, дайджест 432da60c7830
   recommendation: accepted
```

Прибору нужна `lab/state/control.db`, а она вне git (`LAB_DB` — штатный override).
Без override в чистом worktree прибор падает `no such table: submissions`; это не
дефект сдачи, но объясняет, почему проверку нельзя гонять из произвольного клона.

---

## 2. «Чего не хватает до контракта `checks/result.py`»: ничего — контракт к этим бандлам не применяется

Это главный ответ на вопрос задачи, и его стоит прочитать буквально.
`checks/result.py` требует пять исходов, `controls` из `fires/silent/specific`,
`hashes`, `limitations`. Но `checks/contract.py` — тот прибор, который этот контракт
применяет — **сам исключает** такие бандлы:

```
$ python3 checks/contract.py
Проверено: 407, нарушений: 0
Пропущено (results/_archive/ до контракта + бандлы experiments/ lab): 28
RC=0
```

То есть бандлы `results/experiments/EXP-*` живут по другому контракту —
`validate_submission.py` (5 проверок: блобы, манифест, версия, write_scope, финальность
находки). Оба бандла его проходят. Требовать от них `verdict.kind` из пяти было бы
изобретением требования, которого в проекте нет.

**Но для протокола — что в них есть и чего в них нет в терминах v3.** Это не долг,
это карта:

| Поле v3 | `EXP-2026-4121` | `EXP-2026-4122` |
|---|---|---|
| `controls.fires/silent/specific` | есть, по сетям + `sham`, `cost_scale`, `controls_status` | есть, все четыре с `pass` |
| предрегистрация до прогона | `prereg_sha256`, сверяется драйвером | `predictions_cwrep.json`, sha заморожен в дизайне, драйвер сверяет и отказывается при расхождении |
| `hashes` (карта) | нет карты, но есть `design/driver/engine/family_files_sha256` | то же |
| `limitations` | нет | нет |
| `verdict` из пяти | нет на уровне эксперимента; есть вердикты по сравнениям (`true`) | нет; есть `o1..o7` + `o4_frozen_criterion` |
| `mde` | нет | нет |

Отдельно стоит отметить: `EXP-2026-4122` уже несёт дисциплину смены критерия —
`o4_frozen_criterion.criterion_changed_after_count: false`. Это ровно то поле,
которого требует §3 задачи.

---

## 3. Настоящий дефект: прибор читает рабочее дерево, и косметический перезапуск рушит годную сдачу

Проверка гоняется по рабочему дереву, а не по коммиту. В общем чекауте канона лежат
чужие незакоммиченные правки тех же файлов:

```
$ git status --porcelain results/experiments/EXP-2026-4121/
 M results/experiments/EXP-2026-4121/run-cwlin.json
 M results/experiments/EXP-2026-4121/summary.json
$ git diff results/experiments/EXP-2026-4121/summary.json
-  "wall_seconds": 7.629
+  "wall_seconds": 7.836
```

Именно это и превращает `accepted` в `needs_work`:

```
$ python3 lab/workcells/main/validate_submission.py SUB-EXP-2026-4121-5   # в общем чекауте
   blobs_sha256    rc=1  mismatch: ['.../summary.json (95c75f5a716b != 942698ecea87)',
                                    '.../run-cwlin.json (4cb4cc996bd4 != 3a745185202c)']
   bundle_manifest rc=1  ...
   recommendation: needs_work
```

Обе стороны предъявлены: те же байты из `HEAD` дают `26/26 ok`, рабочее дерево с
правкой `wall_seconds` — `mismatch`. Проверено для всех 26+18 артефактов:

```
$ python3 - <<'PY'   # sha256(git show HEAD:<path>) против submission.json
EXP-2026-4121  ok ×26
EXP-2026-4122  ok ×18
```

**Вывод.** Дефект не в сдачах и не в науке: он в приборе, который меряет рабочее
дерево, и в бандлах, которые держат в хешируемом наборе поле `wall_seconds` — время
прогона, не являющееся результатом. Любой перезапуск (в том числе мой собственный,
если бы я гонял драйвер «на месте») аннулирует уже принятую сдачу.
Правка прибора — территория main, я её не делал; воспроизведение выше.

---

## 4. Проверки в обе стороны

### 4.1 `EXP-2026-4121` (сертификат смерти): самопроверка прибора

```
$ python3 selftest_cwlin.py            # CLEAN
failures: 0 | rc: 0
method_disagreement_count: 0
alternative_violation_count: 0
bad_certificate_count: 0
controls_shape: fires_changes_verdict ok, sham_keeps_verdict ok,
                silent_identical ok, specific_scale_invariant ok
textbook: toy_autocatalytic/toy_decay/toy_fed_pair/toy_lossy_pair — все ok
```

Посаженный дефект — **сдвинутый параметр в решающем пути**: в оптимизаторе сертификата
целевая функция `t` заменена на `−t` (`lp_vertices([ZERO]*len(comps) + [-ONE], ...)`),
поэтому сертификат всегда выходит `t = 0`:

```
$ python3 selftest_cwlin.py            # DEFECT
failures: 335 | rc: 1
alternative_violation_count: 335
   ("neither flux nor certificate", rand_000 [q1], rand_001 [q0], rand_002 [q2] ...)
```

То есть ломается ровно тот инвариант, который прибор и обещает охранять —
альтернатива Фаркаса/Штиемке: «либо поток, либо сертификат, третьего нет».

**Вторая, честная находка — слепая зона.** Более мягкий дефект, ослабление строгого
неравенства в поле `margins_strictly_positive` с `all(s < 0)` на `all(s <= 0)`,
самопроверка **не ловит**:

```
$ python3 selftest_cwlin.py            # DEFECT (мягкий)
failures: 0 | rc: 0
```

Причина: это поле — отчётный флаг, а не путь решения (`t > 0` решает). На настоящих
данных `toy_lossy_pair` честно печатает `margins_strictly_positive: false` при
`p_dot_N = ["0", "-1/2"]`, и с ослаблением флаг стал бы `true`, а вердикт — нет.
То есть вердикты защищены, а производная величина `margins` — нет. Записано как есть,
а не выдано за «проверено».

### 4.2 `EXP-2026-4122` (полиномы ремонта): воспроизведение и три слоя защиты

Чистый прогон повторяет заявленные числа **дословно** (сверено с `summary.json`):

```
$ python3 verdicts_cwrep.py --dry-run
{"arms": 30, "competing_range": [-0.55836, 0.0],
 "o1": true, "o2": true, "o3": true, "o4": false, "o5": true, "o6": true, "o7": true,
 "residuals_nonzero": 0}
```

`--dry-run` ничего не пишет (`git status` после прогона пуст) — это важно, потому что
обычный прогон переписал бы `wall_seconds` и породил бы дефект из §3.

Посаженный дефект — **формула полинома**: в `repair_polynomial` отношение факториалов
`(n-1)!/j!` заменено на `n!/j!`. Ловится тремя независимыми слоями:

1. **манифест движка** — отказ считать:
   ```
   engine manifest does not match the tree:
     prereg.engine {'cwrep.py': 'f485251e8d76...'} (а в дереве уже не он)
   ```
2. **замороженный sha предрегистрации** — после подмены манифеста:
   ```
   prereg sha256 c35930240480... != frozen 9e689367bd31...: refusing to run
   ```
3. **сама наука** — когда дефект сделан полностью самосогласованным (движок +
   манифест + замороженный sha + все 5 копий хеша обновлены), хеши молчат, но
   проверка не сходится:
   ```
   {"o1": false, "residuals_nonzero": 30,
    "competing_range": [-0.841026, -0.583333], ...}
   ```
   было `o1: true, residuals_nonzero: 0, competing_range: [-0.55836, 0.0]`.

Это и есть ответ на вопрос «не театр ли хеши»: нет — замкнутое выражение обязано
воспроизвести точное решение марковской цепи, и именно это ловит подлог, когда все
хеши согласованы. Все посадки сделаны в одноразовом клоне `/root/rr/cwr`; в дереве
`cwrep.py` восстановлен байт в байт (`f485251e8d76f19830402f33f8dfb23652acfd797575cb4e0ea8c6ea54a4c1ef`),
`git status` чист.

---

## 5. Что осталось непроверенным

* **Губернский (governed) прогон `EXP-2026-4121` не перезапускался.** `verdicts_cwlin.py`
  без `--dry-run` пишет артефакты и переписал бы `wall_seconds`, то есть сломал бы
  принятую сдачу (§3). Проверены: самопроверка прибора (обе стороны), манифест,
  все 26 хешей и закоммиченный `summary.json`. Вердикты четырёх сравнений
  (`bow_tie`, `bow_tie_unfed`, `organ_rs_extracted`, `scc_counterexample` — все `true`)
  я **не пересчитывал**, читал из артефакта.
* **Сертификаты не перевыведены из определений сетей независимо.** Инструмент
  проверялся своей же самопроверкой; внешней проверки сертификата смертности
  (третьим методом) не делал.
* **Контракт v3 к этим бандлам не применён и не применялся** — по §2 он на них не
  распространяется. Если main решит, что должен, это отдельное решение и отдельная
  правка `checks/contract.py`, а не «недоделка сдачи».
* **Дефект прибора (§3) не исправлен** — территория main. Предъявлено воспроизведение,
  а не правка.
* Слепая зона `margins_strictly_positive` (§4.1) **не исправлена**: это правка
  прибора `CWLIN`, а не сдачи.

---

## 6. Файлы

| Файл | Что |
|---|---|
| этот файл | проверка M-05, обе стороны, состояние |
| `docs/agent/MAIN-BOARD.md` | **не трогал**: доска main, строку закрывает он |
| бандлы `EXP-2026-4121`, `EXP-2026-4122` | **не трогал**: байты и хеши на месте |
