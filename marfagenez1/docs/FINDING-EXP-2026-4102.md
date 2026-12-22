# FINDING-EXP-2026-4102. Показатель скорости на градуированном исходе

**Дата:** 2026-11-27. **Задача:** `EXP-2026-4102` v2. **Научная классификация анализатора:** `insensitive_by_construction`.
**Submission outcome:** `void`. **Task version SHA256:** `9710036eae0919fba2e9a5780a85127f2027339b808859739b43a994187c6a70`.
**Base commit:** `466ae934496888a0479eae5ddc4e50c780f71204`. **Driver source SHA256:** `ff3075dfc6fe64454b0564b8b8292385f1fc799fea575c212b3d1996fd6172a9`.

## Зачем и что это даёт для слона

Проверено, можно ли отдельно измерить скорость нарастания нагрузки после фиксации её конечной величины. Для слона это проверка допустимости отдельной оси «темп»: если исход объясняется только накопленным интегралом повреждения, модель не вправе приписывать самоорганизации независимую скорость. Это проверка идентифицируемости standalone-генератора, а не доказательство биологического закона или изменения live core.

## Предсказание и правило до прогона

Ожидалось, что dose-only не уступит лучшей полной модели: `DeltaAICc_dose <= -4`, либо полные модели будут нестабильны. Устойчивая m=2 требует запаса не менее 4 AICc над m1, m3 и dose-only и не менее 9 побед из 12 leave-one-seed-out folds. Устойчивая m1/m3 опровергает квадратичную гипотезу. Сетка, link, seeds и horizon не выбирались по confirmatory-данным.

## Результат

`insensitive_by_construction`: Инструментальный исход void: fires и/или silent не прошли, поэтому научная классификация первичного анализа не используется как evidence.

| показатель | значение |
|---|---:|
| DeltaAICc_dose | -2.78513 |
| лучшая полная модель | m1 |
| лучшая модель overall | dose |
| held-out weighted log loss: m1 | 45.0017 |
| held-out weighted log loss: m2 | 45.0019 |
| held-out weighted log loss: m3 | 45.002 |
| held-out weighted log loss: dose | 45.0004 |
| подтверждающих seeds | 12 |
| сырых cell×seed строк на режим | 300 |
| detail organism строк на режим | 60000 |
| ячеек с L > v*H | 0 из 25 |

Все 25 ячеек L×v включены в likelihood независимо от достижения L за H. В этой сетке ячеек, где L не достигнут за H=1000: 25; никакие ячейки не исключались.

### AICc и сходимость первичного ramp-анализа

| модель | k | loglik | AICc | max |gradient| | converged |
|---|---:|---:|---:|---:|---|
| m1 | 3 | -13481.2 | 26968.5 | 1.17893e-11 | True |
| m2 | 3 | -13481.3 | 26968.7 | 1.93673e-12 | True |
| m3 | 3 | -13481.3 | 26968.8 | 1.56032e-11 | True |
| dose | 2 | -13480.9 | 26965.8 | 2.04472e-11 | True |

### Held-out seed folds

| seed | winner | logloss m1 | logloss m2 | logloss m3 | logloss dose |
|---:|---|---:|---:|---:|---:|
| 4209 | dose | 54.2481 | 54.2483 | 54.2485 | 54.2472 |
| 4210 | dose | 48.0354 | 48.0357 | 48.0359 | 48.0352 |
| 4211 | dose | 37.3201 | 37.3203 | 37.3203 | 37.319 |
| 4212 | dose | 37.2649 | 37.2649 | 37.2649 | 37.2662 |
| 4213 | dose | 48.7733 | 48.7732 | 48.7731 | 48.7748 |
| 4214 | dose | 42.6367 | 42.6364 | 42.6363 | 42.6381 |
| 4215 | dose | 37.1597 | 37.1595 | 37.1594 | 37.1608 |
| 4216 | dose | 43.9057 | 43.9063 | 43.9066 | 43.9045 |
| 4217 | dose | 51.5085 | 51.5084 | 51.5084 | 51.5068 |
| 4218 | dose | 31.6312 | 31.6317 | 31.6319 | 31.6281 |
| 4219 | dose | 53.4094 | 53.4102 | 53.4105 | 53.4045 |
| 4220 | dose | 54.1272 | 54.1282 | 54.1286 | 54.1202 |

Fold wins: m1=0, m2=0, m3=0, dose=12.

### Контроли

| контроль | passed | подробности |
|---|---|---|
| fires | да | best=m2; wins={'m2': 12} |
| silent | нет | stable_winner=True; wins={'dose': 12} |
| specific | нет | constant DeltaAICc_dose=-2.73187; dose-minus-dose_mode AICc=-1.99187 |
| sham | да | sham outcome=insensitive_by_construction; DeltaAICc_dose=-2.4852 |

Fires/silent — инструментальные gates: их провал даёт void. Specific/sham — научные контроли; их отрицательный результат не превращает корректный отрицательный научный результат автоматически в void.

## Связь классификации с submission/v1

Анализатор сохранил `insensitive_by_construction`; сервисная схема допускает только passed/failed/void/not_applicable/insensitive_by_construction, поэтому submission outcome=`void`. Это отображение не меняет предпрогонные gates и не скрывает подробную классификацию: она присутствует в summary.json, FINDING и тексте submission.

## Операционная корректировка анализатора

Frozen analyzer `dq5-analysis-1.0.1` остановился на dose-fit: градиент `2.6212271e-4` превысил неизменённый порог `1e-4`, потому что финальный прирост log-likelihood был меньше floating-point roundoff накопленной суммы. В В `dq5-analysis-1.0.2` используются `math.fsum` для likelihood/gradient/Hessian и допуск только 8 ulp в line search. Независимая реконструкция затем выявила, что общий знаменатель held-out weighted log loss увеличивался внутри цикла по моделям; в финальном `dq5-analysis-1.0.3` знаменатель суммирует n один раз на held-out cell, а self-test реконструирует loss из predictions. Лимит 100 итераций, step tolerance `1e-9`, gradient gate `1e-4`, AICc/fold-winner rules, модель, link, offset, seeds и научные gates не менялись. Максимальный градиент после корректировки на сохранённых raw: `6.8011e-11`; 25/25 fits converged. Исходный и промежуточный коды, outputs и failure logs сохранены отдельно; raw не перегенерировались.

## Ограничения

- Скорость задаёт время набора той же конечной нагрузки; перенос на другие определения темпа не проверяется.
- q0 варьируется для градуированного исхода и не является независимой биологической осью.
- Synthetic fires calibration проверяет анализатор, но не является научным доказательством.
- Cloglog GLM fitted без внешних библиотек; сходимость и градиенты сохраняются в fits.csv.
- Скорость здесь задаёт время набора одной и той же нагрузки; результат не переносится на другие определения темпа.
- q0 варьируется, чтобы получить градуированный исход; это источник шума, а не независимая биологическая ось.
- Если данные зависят только от интеграла нагрузки, двухосевая формула не поддержана — это полноценный отрицательный результат.
- Новый driver отсутствует в core; без main-owned реализации задача не готова к публикации.
- Standalone-генератор намеренно не содержит независимого от интеграла D скоростного механизма; результат не переносится на live core.
- Неустойчивая или неразличимая степень не оценивается как биологический параметр.
- Synthetic fires/silent проверки валидируют анализатор, но не являются научным evidence.
- received — терминальный статус для агента; received → integrated выполняет main и не означает автоматического принятия вывода.

## Воспроизведение и артефакты

```text
Linux DESKTOP-PE9BOJ5 6.6.114.1-microsoft-standard-WSL2 #1 SMP PREEMPT_DYNAMIC Mon Dec  1 20:46:23 UTC 2025 x86_64 GNU/Linux
rustc 1.100.0-nightly (8925ea358 2026-08-20)
cargo 1.100.0-nightly (514c56dd7 2026-08-19)
Python 3.14.4
driver_sha256=84241706f696d832d1b147f27dc1e7bacda2592dd083762349de463991c5f031
analyzer_sha256=c41efa19158db4e0f4705da451ed75dfac42d3e9c4427893f3125215ea680824
runner_sha256=b6fccfc0efe1688ab0b6805c6bbe3d66bfeba98d6d2a7aac07a4f641d54c7249
hardware_pool=CPU WSL
network_profile=none
```

| файл | SHA256 |
|---|---|
| `raw/ramp.csv` | `13485338b9b5c43774d0a25150dabad7a834970a29703b401deb7e185c304357` |
| `raw/constant.csv` | `facbdca55a896e88e90856094dabc91873e3172afc1b4b1bd97cd63da8d1b34a` |
| `raw/sham.csv` | `1c51b5706db1ac04085bc8be7501038a0ba283bdb9cd8a41ccb81acc09a0d430` |
| `raw/manifest.json` | `973a94af41b6f397c6030d489034a5d877b5cf68eef51e56c820ce8e8f469e2d` |
| `analysis/summary.json` | `d79de40b8ebc74f73a619b6f529c5b9ee1e48f03affd3406d2baac2692f22bb8` |
| `analysis/fits.csv` | `8d2f20724fb5d73cad39838e3b50fcedcfa33afaf0b76197430070a85a0f04ac` |
| `analysis/folds.csv` | `56a6ca391dc03e74a912425a12794ba0d9c504395dc70001f5209e608f4c5ded` |
| `analysis/heldout_predictions.csv` | `ab2d636e251429957f02c79eda24365130fc0195c135595d6d8039521fd36e32` |
| `driver-provenance.json` | `3f06ed9e6062f2ad101238fe34bed9a0b89f7e9ed65f32a9a0a272d320c496d9` |
| `design.md` | `1ce8875494e3db511b81417ed4ad7c750b2ac00f8bd0065ee038d88fee575ac6` |

**Submission status:** `ready_for_submission`. Процедуры experiments-v1 и candidate-sandbox для текущих задач main подтвердил как необязательные.


## Интеграция (main, 29.11)

**Операционный статус:** `needs_work` (DEC-40b513bc3cc045a9). Сабмит SUB-EXP-2026-4102-1 (v2, 91 артефакт, bundle d1ecc0e7b809...) валидирован VAL-SUB-EXP-2026-4102-1-01: 91/91 блобов побайтово совпадают с манифестом; анализ dq5-analysis-1.0.3 (c41efa19) воспроизведён побайтово из blob-store (fits/folds/heldout_predictions идентичны; контроли fires=true, sham=true, silent=false, specific=false). Version-fence: сабмит на v2, задача переведена на v3 — accepted/integrated сервисом невозможны; задача EXP-2026-4102 возвращена в ready для v3-closeout сабмита. Содержательно честный void (insensitive_by_construction) принят; первичный ramp-анализ научным evidence НЕ является (провал silent).

Исправленные runner (dq5_run.sh b6fccfc0) и analyzer 1.0.3 (c41efa19) сохранены в tools/dq5; frozen/intermediate provenance (analyzer 1.0.1 7bfdeeab, 1.0.2 962beeb9 + correction records) сохранена в бандле (blob-store, артефакты SUB-EXP-2026-4102-1).

**Слону:** идёт только граница: standalone-ось темпа не идентифицирована валидированным инструментом (silent-контроль провален), вывод о механизме не делается; отдельная ось темпа не добавляется без нового идентифицирующего дизайна.
