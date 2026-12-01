# Bundle CODE-2026-0001 — watcher.sh collision

agent_id=coder, instance_id=worker-wsl-1, ветка coder/CODE-2026-0001.
Задание: docs/CODER-TASK-0001-watcher-collision.md (CODE-2026-0001, бывш. KG-2026-0101).

## Состав

- watcher.sh — патченная копия (живой мост C:\111\wsl-bridge\watcher.sh НЕ изменён);
- watcher.sh.patch — unified diff от текущего мостового watcher.sh (a/watcher.sh -> b/watcher.sh), применяет main;
- tools/bridge_put.sh — атомарная публикация команды (.tmp -> mv, tr -d '\r', номер из состояния, отказ при занятом);
- tools/bridge_seq.sh — standalone next_seq <long|fast>;
- tools/tests/test_watcher_collision.sh — тест коллизии + не-регрессии + порядка полос;
- tools/tests/test_bridge_seq.sh — тест автонумерации + bridge_put;
- reproduce (в корне репо) — одна команда: bash -n + оба теста; rc=0 => OK;
- JOURNAL-DRAFT.md — черновик журнальной записи (номер выдаёт main).

## reproduce

    cd <repo> && bash reproduce

## Что в watcher.sh изменено (минимально, контракт сохранён)

1. run_one при существующем out-файле: НЕ rm -f молча. Лог SKIP-COLLISION: <label>
   (out уже есть от <mtime>), файл оставлен как <name>.rejected; mv в <name>.rejected;
   return 1. Повторный тик не исполняет отклонённую команду.
2. next_seq <lane>: максимум по out/<lane>/*.out + cmd/*.sh + cmd/fast/*.sh, +1.
3. Тик переведён в tick(); подсчёт пропусков; log "tick done: skipped=N".
4. Тестовые хуки, НЕ меняющие продакшн-поведение:
   WATCHER_ONCE=1 (один тик, rc=число пропусков); WATCHER_BASE=... (дефолт путь НЕ изменён:
   /mnt/c/111/wsl-bridge); безопасный source (побочные эффекты только в main, guard BASH_SOURCE).
5. Сохранено: flock, watcher.pid, watcher.alive, BASE, интервал 1 с, все fast до одной long,
   out-имена, [exit=N], рабочий каталог /root/marfagenez -> /.

## Проверено (WSL Ubuntu, bash)

- bash -n watcher.sh / bridge_put.sh / bridge_seq.sh — rc=0
- bash reproduce — REPRODUCE: ALL OK, rc=0
- python3 -m unittest discover -s lab/tests -t . — Ran 124 tests, OK (skipped=1)
- python3 -m compileall -q tools/ checks/ lab/ — rc=0 (pre-existing SyntaxWarnings в checks/, не ошибки)
- git diff --check — rc=0; LF
- тесты на НОВОЕ поведение падают на ИСХОДНОМ watcher.sh (SKIP-COLLISION=0, .rejected=0,
  silent rm -f; next_seq отсутствует; нет WATCHER_BASE/WATCHER_ONCE/sourceable guard).
  Проверка сделана безопасно на /tmp-копии оригинала с sed-rewrite BASE; мост не тронут.
- структура двух полос, не-регрессия, одноразовый тик, source — покрыто тестами.

## Не проверено / ограничения

- Живой мост не трогался; применение патча + перезапуск watcher — за main (после решения владельца).
- WSL->GitHub git fetch/push сейчас ТАЙМАУТИТ (300 с). Ветка закоммичена локально; push см. отчёт main.
  Секрет в origin-URL НЕ печатаю; менять remote/токен не буду.
- claim/heartbeat недоступны: нет /root к lab/state/control.db и нет сети. Per X-03 fallback:
  main клеймит задачу от agent_id=coder; instance_id=worker-wsl-1.
- Git Bash-прогон тестов сделан на WSL bash; отдельный Git Bash на Windows не прогонялся.
- Полный run.sh all НЕ запускался (инструкция §6; это силами main-цикла).
- Расхождения в источниках сообщены main отдельно (имя задачи KG-2026-0101 vs CODE-2026-0001;
  §10 max fast 1465 vs task-doc 1460/§3.3 1460->1461; §3.6 vs §10; maxima доки vs факта).
