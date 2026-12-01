# ВЕТКИ: замер и решения (P-14)

База: `origin/master` @ `006fabbc`, 2026-12-01. Всего 31 remote-ветка (кроме master).
Полностью влитых — 0. Старше 7 дней по дате коммита — 0 (все 27.11–01.12).
`ahead` — коммиты ветки, которых нет в master; `behind` — коммиты master, которых нет в ветке.

## Таблица

| ветка | ahead | behind | дата | возраст, дн | автор | решение |
|---|---:|---:|---|---:|---|---|
| origin/agent/life-hot-loop-allocation-2026-11-28 | 27 | 589 | 2026-11-28 | 3 | Gaduka Tatarstana | review |
| origin/agent/trace-config-provenance-2026-11-28 | 24 | 589 | 2026-11-28 | 3 | Gaduka Tatarstana | review |
| origin/agent/experiment-result-identity-2026-11-28 | 19 | 589 | 2026-11-28 | 3 | Gaduka Tatarstana | review |
| origin/audit/audit-merge-2026-11-30 | 17 | 175 | 2026-11-30 | 1 | Gaduka Tatarstana | review |
| origin/agent/lab-queue-expiry-2026-11-28 | 15 | 589 | 2026-11-28 | 3 | Gaduka Tatarstana | review |
| origin/agent/lab-projections-crash-safe-2026-11-28 | 10 | 589 | 2026-11-28 | 3 | Gaduka Tatarstana | review |
| origin/agent/trace-config-identity-2026-11-28 | 9 | 579 | 2026-11-28 | 3 | Gaduka Tatarstana | review |
| origin/agent/lab-intake-safety-2026-11-28 | 8 | 589 | 2026-11-28 | 3 | Gaduka Tatarstana | review |
| origin/coder/CODE-2026-0001 | 7 | 67 | 2026-12-01 | 0 | coder | review |
| origin/agent/trace-hotloop-port-2026-11-28 | 6 | 567 | 2026-11-28 | 3 | Gaduka Tatarstana | review |
| origin/coder/plan-docs-code | 3 | 0 | 2026-12-01 | 0 | coder | review |
| origin/coder/repo-analysis-proposals | 3 | 30 | 2026-12-01 | 0 | coder | review |
| origin/coder/CODE-2026-0002 | 2 | 45 | 2026-12-01 | 0 | coder | review |
| origin/coder/CODE-2026-0003 | 2 | 39 | 2026-12-01 | 0 | coder | review |
| origin/coder/CODE-2026-0004 | 2 | 39 | 2026-12-01 | 0 | coder | review |
| origin/coder/CODE-2026-0005 | 2 | 39 | 2026-12-01 | 0 | coder | review |
| origin/coder/CODE-2026-0006 | 2 | 39 | 2026-12-01 | 0 | coder | review |
| origin/coder/CODE-2026-0007 | 2 | 31 | 2026-12-01 | 0 | coder | review |
| origin/coder/CODE-2026-0008 | 2 | 27 | 2026-12-01 | 0 | coder | review |
| origin/coder/CODE-2026-0010 | 2 | 20 | 2026-12-01 | 0 | coder | review |
| origin/coder/worker-setup | 2 | 67 | 2026-12-01 | 0 | coder | review |
| origin/audit/lean-ffi-feature-2026-11-27b | 1 | 782 | 2026-11-27 | 4 | Gaduka Tatarstana | review |
| origin/audit/result-role-phase-2026-11-27b | 1 | 782 | 2026-11-27 | 4 | Gaduka Tatarstana | review |
| origin/audit/rng-battery-2026-11-27b | 1 | 782 | 2026-11-27 | 4 | Gaduka Tatarstana | review |
| origin/coder/bos-audit-message | 1 | 16 | 2026-12-01 | 0 | coder | review |
| origin/coder/bos-code-audit | 1 | 16 | 2026-12-01 | 0 | coder | review |
| origin/coder/full-audit-2026-12-01 | 1 | 16 | 2026-12-01 | 0 | coder | review |
| origin/coder/full-review | 1 | 3 | 2026-12-01 | 0 | coder | review |
| origin/coder/full-review-2 | 1 | 2 | 2026-12-01 | 0 | coder | review |
| origin/coder/hourly-proposal-7 | 1 | 12 | 2026-12-01 | 0 | coder | review |
| origin/coder/plan-from-docs | 1 | 8 | 2026-12-01 | 0 | coder | review |

## Правила решений (не автоматические)

| признак | решение | команда |
|---|---|---|
| ahead=0 | merged: закрыть | `git merge-base --is-ancestor <ref> origin/master && echo merged` |
| behind > 300, ahead <= 10 | проверить, не решено ли уже иначе; скорее archive | `git diff --stat origin/master...<ref>` |
| ahead > 0, diff затрагивает checks/lab/core | review + прогон гейта на ветке | `git worktree add /tmp/r <ref> && cd /tmp/r && bash run.sh preflight` |
| ценный один коммит | cherry-pick, не merge | `git cherry-pick -x <sha>` |
| отклонено | тег-архив, затем удаление | `git tag archive/<name> <ref> && git push origin archive/<name>` |

Приоритет review (по ahead):

1. `agent/life-hot-loop-allocation-2026-11-28` (+27)
2. `agent/trace-config-provenance-2026-11-28` (+24)
3. `agent/experiment-result-identity-2026-11-28` (+19)
4. `audit/audit-merge-2026-11-30` (+17)
5. `agent/lab-queue-expiry-2026-11-28` (+15)

Coder-ветки: `coder/plan-docs-code` (+3) — предшественник этого пакета; мержить не нужно,
содержимое плана уже в `coder/impl-pack-2026-12-01` (outbox). Остальные `coder/CODE-*` —
по одной задаче, решать по diff.

## Что записать по каждой ветке

```
ref | ahead | behind | решение (merge/cherry-pick/archive/reject) | причина | кто | дата
```

Критерий: 31 строка, у каждой причина; master после решений зелёный (124 OK, gate rc=0).
