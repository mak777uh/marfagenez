# Черновик журнальной записи (номер выдаёт main) — CODE-2026-0001

- Кто: agent_id=coder, instance_id=worker-wsl-1, ветка coder/CODE-2026-0001.
- Что: патч watcher.sh (громкий SKIP-COLLISION вместо молчаливого rm -f; .rejected; non-zero;
  подсчёт пропусков за тик; next_seq из состояния; тестовые хуки WATCHER_ONCE/WATCHER_BASE;
  sourceable), tools/bridge_put.sh (атомарная публикация .tmp->mv, tr -d '\r', автонумерация,
  отказ при занятом номере), tools/bridge_seq.sh; тесты + reproduce.
- Проверено: bash -n rc=0; reproduce rc=0; unittest 124 OK (skipped=1); compileall rc=0;
  git diff --check rc=0; тесты падают на исходном коде; живой мост не изменён.
- Не проверено: Git Bash отдельно; применение патча на мосту; реальный перезапуск watcher;
  claim в control.db (нет доступа); push (сеть WSL->GitHub timeout).
- Риски: поведение при коллизии меняет контракт run_one (non-zero + .rejected + лог); перезапуск
  = окно без исполнения команд (только main); next_seq сканирует cmd/*.sh + cmd/fast/*.sh (как в ТЗ),
  per-lane изоляция номеров — только по out-каталогу; .rejected остаётся в cmd/ (чистит main).
- Решения main: merge ветки; применить watcher.sh.patch к C:\111\wsl-bridge\watcher.sh; bash -n;
  решение о перезапуске; версионировать watcher.sh?; имя задачи; maxima 1465 vs 1460.
