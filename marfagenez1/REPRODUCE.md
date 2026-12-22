# REPRODUCE — одна команда, один пин

**Пин:** `d807778c306ecf6524da0e7882e2404f0bbca41b` (ветка `insurance/F-016`).
Всё ниже проверено на этом коммите; числа в документе — вывод команд, а не пересказ.

## Что нужно

| | версия | проверка |
|---|---|---|
| Python | 3.14.4 | `python3 -V` |
| numpy / scipy | 2.5.5 / 1.16.3 | `python3 -c "import numpy,scipy;print(numpy.__version__,scipy.__version__)"` |
| Rust | cargo 1.85.0 / rustc 1.85.0 | `cargo -V; rustc -V` |
| Lean | `leanprover/lean4:v4.36.0-rc2` | `cat laws/lean-toolchain` |
| git | полная история (не shallow) | `git rev-list --count HEAD` > 10 |

**История обязательна.** Гейт считает append-only журнал по коммитам (`audit_append_only`
требует минимум 10) и `accepted_tools_wired` читает `git log`. На клоне `--depth 1`
preflight красный: `PREFLIGHT_RED: провалились: accepted_tools_wired audit_append_only`.
Поэтому клонируй без `--depth`.

## Одна команда

```bash
git clone https://github.com/mak777uh/marfagenez.git && cd marfagenez
git checkout d807778c306ecf6524da0e7882e2404f0bbca41b
bash run.sh preflight
```

Ожидаемый вывод (последние строки):

```
PREFLIGHT_GREEN: 103 проверок

ВСЁ ЗЕЛЁНОЕ
```

Если красное — смотри `PREFLIGHT_FAIL <секция>`: каждая секция называет прибор, а прибор
печатает, что именно не сошлось. Полный гейт (сборки Rust/Lean/Verus) — `MARFA_NODE_CACHE_LIVE=1 bash run.sh all`,
он же то, что запускает hosted-гейт. Внешний аудит всегда выполняет Node-проверки живьём;
локальный GREEN-кэш не считается независимым доказательством.

## Что этот гейт доказывает и чего не доказывает

Доказывает: числа в документации совпадают с деревом (`doc_numbers`), у каждой проверки
гейта есть подложенный дефект и она краснеет там, где должна (`gate_probes`,
`numeric_env_pin --selftest`), ни одна секция не может провалиться молча
(`gate_sec_nonflaky`), артефакты экспериментов не противоречат сами себе
(`artifact_honesty`), сдача не разъезжается с деревом (`tools/submission_drift.py`), байты артефактов ревью не подменены (`checks/review_integrity.py`), и манифест сдачи сходится с деревом — проверка `bundle_manifest` внутри `lab/workcells/main/validate_submission.py`.

Не доказывает: научную истинность утверждений. Уровни доверия и их потолки описаны в
`PROTOCOL.md`; `trusted_reproduced` недостижим без независимого runner — см. `G009` в
`tools/experiment_prerun.py`.

## Проверить конкретные результаты

Каждый принятый результат воспроизводится командой, а свидетели (sha256 артефактов)
лежат рядом с ним.

| результат | вопрос | команда | ожидаемо |
|---|---|---|---|
| `EXP-2026-4121` (CWLIN) | различает ли сертификат смерти то, что не различает SCC | `python3 lab/workcells/experiments/results/CWLIN/verdicts_cwlin.py` | `rc=0`, вердикты совпадают с prereg (`design cf65e8b7`, `driver 419c88f2`) |
| `EXP-2026-4122` (CWREP) | полиномы ремонта: держится ли замороженный O4 | `python3 lab/workcells/experiments/results/CWREP/verdicts_cwrep.py` | `rc=2` и это ожидаемо: O4 частично опровергнут (4 нулевых плеча из 24), `criterion_changed_after_count: false` |
| `EXP-2026-4120` (CWVIA) | есть ли ядро жизнеспособности шире энергетического порога | `cd lab/workcells/experiments/results/CWVIA && python3 cwvia.py` | доля полосы `0.1634368896484375 / 0.0736236572265625 / 0.0349884033203125` для rho `0.5 / 1.0 / 2.0` |
| `EXP-2026-4117` (DQ7V) | растёт ли пол коллокации с числом Пекле | `cd lab/workcells/experiments/results/DQ7V && OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 dq7v.py` | 37 строк, совпадение с `dq7v_points.jsonl` (кроме поля `ts`). **Без пина потоков 10 строк из 37 расходятся** — это `P-147`, причина в `docs/PROBLEMS.md` |
| `EXP-2026-4119` (CWCUT) | различают ли законы сохранения и минимальные сечения три сети | `cd lab/workcells/experiments/results/CWCUT && python3 cwcut.py` | `rc=0`, базис ядра с точным остатком `0` на всех трёх сетях |

Драйверы пишут рядом с собой, поэтому прогон из чистого дерева допустим только после
`git status` — иначе он перезапишет закоммиченные артефакты. Правило проекта: артефакт
вне канона для гейта не существует.

## Ворота для новой работы

Новый эксперимент принимается только так:

```bash
python3 tools/experiment_prerun.py docs/designs/EXP-<FAM>-F1.json   # ожидается verdict: PASS
```

Гейт `G001–G010` проверяет схему, кампанию, независимое ревью по текущим байтам дизайна,
замороженную предрегистрацию, отсутствие дубля, связь с целью, sha драйвера, набор
разрешений и независимость ревьюера. Без `PASS` прогон не считается результатом.
