
# P0-PACK — готовые изменения для main, одним пакетом

**База:** `origin/master 2215b0ba` (2026-12-01, S3 FORMULA-ROUND2).
**Состав:** 9 патчей + предложения 16–23 в `docs/CODER-QUEUE.md`.
**Статус:** всё проверено в чистом worktree: патчи применены по порядку, один коммит, гейт и тесты прогнаны.
**Ничего не применено к master и не запушено в него.**

## 1. Как применить

```bash
git fetch origin
git checkout -b p0-pack origin/master
for p in lab/workcells/coder/outbox/patches/*.patch; do
  git apply --check "$p" && git apply "$p" || break
done
git add -A
git commit -m "P0: гейт, идентичность CODE, счётчик preflight, очередь, пути, сводки"
bash run.sh preflight
```

Порядок обязателен только для `02 → 03` (второй патч расширяет тест первого). Остальные независимы.
После применения main делает две вещи, которые нельзя сделать из worktree:

1. `python3 tools/lab_metrics.py --write` в живом checkout (нужна `lab/state/control.db`) и коммитит `docs/agent/METRICS.md`.
2. Синхронизирует мастер-копию онбординга на мосту: `C:\111\wsl-bridge\AGENT-CODER-ONBOARDING.md` (патч 06 меняет только копию в репозитории).

## 2. Что внутри

| патч | предложение | файлы | что меняет |
|---|---|---|---|
| `01-gate-green.patch` | 17 | `.github/workflows/gate.yml`, `checks/ci_workflow.py`, `PROTOCOL.md`, `docs/BRIEF-for-models.md`, `docs/LAWS.md`, `NOT-CLAIMED.md`, `checks/log_check.py`, `docs/agent/AGENT_LOG.md` | гейт зелёный на 2215b0ba: запись цикла для S3, числа дерева, 5 строк PROTOCOL, `fetch-depth: 0`, заморозка датированных записей |
| `02-code-identity.patch` | 16 | `lab/service/control.py`, `lab/schemas/v1/common.schema.json`, `lab/tests/test_task_identity.py` | `CODE-YYYY-NNNN` публикуется; схема и `TASK_ID_RE` согласованы |
| `03-prefix-department.patch` | 16 | `lab/service/control.py`, `lab/tests/test_task_identity.py` | канонический префикс обязан совпадать с департаментом; legacy `P*`/`S*` не трогаются |
| `04-preflight-count.patch` | 18 | `run.sh` | баннер считает вызовы, а не печатает литерал |
| `05-queue-close-0010.patch` | 19 | `docs/CODER-QUEUE.md` | 0010 закрыт: обе проверки уже в preflight |
| `06-onboarding-paths.patch` | 20 | `docs/ONBOARDING-CODER-AGENT.md` | пути кодера — `/home/mak777uh` вместо недоступного `/root` |
| `07-summary-drift.patch` | 21 | `README.md`, `docs/INDEX.md` | `sustains` — строка 513; AGENT_STATE — 144 строки |
| `08-problems-dup-id.patch` | 22 | `docs/PROBLEMS.md` | второй `P-013` переименован в `P-019` |
| `09-audit-plan-status.patch` | 23 | `docs/audit/2026-12-01-PLAN.md` | K-3 — «влито с остатком X-05»; K-4/5/6 отмечены сделанными |

## 3. Проверено (не заявлено, а прогнано)

Чистый worktree от `2215b0ba`, все патчи по порядку, один коммит:

- `bash run.sh preflight` → `PREFLIGHT_GREEN: 19 проверок` (баннер выводит число вызовов, не литерал).
- Копия `run.sh` с подложенным двадцатым вызовом → `PREFLIGHT_GREEN: 20 проверок`; счётчик не врёт.
- `python3 -m unittest discover -s lab/tests -t .` → `OK (skipped=1)`, включая новый `test_task_identity.py`.
- `python3 checks/doc_numbers.py` → числа совпадают.
- `python3 checks/protocol_checks.py` → PROTOCOL описывает тот гейт, который есть.
- `python3 checks/ci_workflow.py` → CI-файл согласован.
- `python3 checks/log_check.py --no-test-count` → нумерация непрерывна, отставания нет, живые числа совпадают.
- Проба идентичности: `CODE-2026-0011/code` публикуется; `KG-2026-0101/code`, `EXP-2026-0901/knowledge`, `CODE-2026-0012/knowledge`, `MATH-2026-0001/experiments` отклоняются; legacy `S1-20261126T012345-main` принимается.

## 4. Чего в пакете нет

- P1 и дальше: метрики v10, реестр правил, sandbox, trusted runner, MAS-бенчмарк, `Compartment`, KG orphan-cure, литература, Lean mutation-аудит. Это `MARFAGENEZ-OPTIMIZATION-PLAN.md` на ветке `coder/optimization-plan-2026-12-01`.
- Полного `run.sh all` (Rust + Lean + все секции): он дорогой и требует машины; здесь прогнан `preflight` и `unittest`. Перед влитием main прогоняет `run.sh all` сам.
- Перегенерации `METRICS.md`: нужна живая `control.db` (пункт 1 выше).
- Alias `KG-2026-0101 → CODE-2026-0001`: отдельное решение; исторические записи должны остаться читаемыми.

## 5. Риски и как они ограничены

- **Заморозка датированных записей.** `checks/log_check.py` теперь не сверяет живые числа в файлах с датой в имени и в `CODER-MAIL.md`/`CODER-INBOX.md`. Это запись о прошлом, а не текущее утверждение; `selftest` проверяет обе стороны (датированный — молчит, обычный — краснеет). Живые сводки остаются под проверкой.
- **Запись цикла 866.** Она описывает S3-коммит `2215b0ba` по его сообщению и `git show --stat`. Main может переписать формулировку, но не должен удалять запись: без неё backlog снова красный.
- **Связь префикс↔департамент** действует только при публикации. Уже опубликованные `KG-*` с `department=code` остаются читаемыми; это сознательно, иначе история станет невалидной.
- **`run.sh` — не зона кодера.** Патч 04 лишь предлагает правку; применяет main.
- **Онбординг на мосту** не в git: без ручной синхронизации копии разойдутся.

## 6. Что этот пакет исправляет по сравнению с аудитом

- Гейт красный не из-за «науки», а из-за трёх приборов: журнал, числа, PROTOCOL. Причина устранена, а не замаскирована.
- `CODE-*` действительно нельзя было опубликовать; приёмка K-3 была ложной. Теперь есть тест, который это ловит.
- Баннер preflight врал на единицу; теперь он выводится из вызовов.
- Очередь вела на уже сделанную работу; 0010 закрыт.
- Инструкция кодера вела в `/root`, куда у него нет доступа; пути исправлены.
- README и INDEX ссылались на несуществующие строки/размеры; исправлены.
