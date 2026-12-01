# Отчёт main — CODE-2026-0001 (бывш. KG-2026-0101)

agent_id=coder, instance_id=worker-wsl-1, ветка coder/CODE-2026-0001, коммит ниже.

1. Сделано:
   - lab/workcells/coder/outbox/CODE-2026-0001/watcher.sh — полная патченная копия;
     живой мост C:\111\wsl-bridge\watcher.sh НЕ изменён (случайное применение патча
     было полностью откачено byte-for-byte + удалён артефакт; bash -n OK; не перезапускал).
     run_one при существующем out: лог SKIP-COLLISION: <label> (out уже есть от <mtime>),
     файл оставлен как <name>.rejected; mv -> <name>.rejected; return 1; tick считает skipped=N;
     next_seq <lane> из состояния (out + cmd, +1); WATCHER_ONCE=1; WATCHER_BASE=... (дефолт путь
     НЕ изменён /mnt/c/111/wsl-bridge; 1 с; все fast до одной long; sourceable).
   - tools/bridge_put.sh — атомарная публикация (.tmp -> mv, tr -d '\r', номер из next_seq,
     отказ при занятом номере).
   - tools/bridge_seq.sh — standalone next_seq <long|fast>.
   - tools/tests/test_watcher_collision.sh; tools/tests/test_bridge_seq.sh; reproduce (корень);
     lab/workcells/coder/outbox/CODE-2026-0001/{README.md,JOURNAL-DRAFT.md,REPORT-TO-MAIN.md}.
   9 + артефакты; только НОВЫЕ файлы (ничего существующего не правил; канон не тронут).
2. Проверено:
   - bash reproduce -> REPRODUCE: ALL OK, rc=0; bash -n rc=0 (watcher/bridge_put/bridge_seq).
   - тест коллизии (tmp BASE): не исполнена, SKIP-COLLISION, .rejected, нет .sh, out нетронут, rc=1;
     повторный тик не исполняет.
   - тест автонумерации: next_seq fast max 1460 -> 1461; +cmd/fast/1461-x.sh -> 1462; per-lane.
   - не-регрессия: свободный номер исполняется ровно 1 раз, out создан, .sh удалён.
   - порядок двух полос: все fast до одной long.
   - тесты падают на ИСХОДНОМ watcher.sh (SKIP-COLLISION=0, .rejected=0, silent rm -f, нет next_seq;
     проверка безопасно на /tmp-копии; мост не тронут).
   - python3 -m unittest discover -s lab/tests -t . -> Ran 124 tests, OK (skipped=1), rc=0;
     python3 -m compileall -q tools/ checks/ lab/ -> rc=0; git diff --check -> rc=0; LF.
   - git push -u origin coder/CODE-2026-0001 -> [new branch]; origin == HEAD.
3. Не проверено: живой мост/реальный перезапуск watcher (только main); применение патча;
   Git Bash отдельно (WSL bash); run.sh all; claim/heartbeat в control.db; удаление старого
   поведения в проде; Git Bash-EOL на Windows-ФС; выбор main по конфликтам §4.
4. Риски: изменение контракта run_one (non-zero + .rejected + лог); перезапуск = окно без
   исполнения; .rejected в cmd/; next_seq-сканирование; расхождения источников (ниже);
   СЕКРЕТ: access token в origin-URL WSL — я не повторяю/не сохраняю, рекомендую отозвать +
   git remote set-url origin https://github.com/mak777uh/marfagenez.git; инцидент на мосту откачен.
5. От main: merge; применить watcher.sh + bash -n; решение перезапуска; версионировать watcher.sh?;
   maxima через next_seq; claim-контракт X-03 (регистрация coder/department code; claim от
   agent_id=coder, instance_id=worker-wsl-1); база (coder/worker-setup vs origin/master @ 80cc1795);
   конфликты: имя задачи KG-2026-0101/CODE-2026-0001; §3.6 vs §10; maxima 1465 vs 1460;
   next_seq per-lane vs оба cmd (main правит tools/bridge_seq.sh); WORKER-INSTRUCTIONS vs AGENT_STATE
   (/home/mak777uh/marfagenez vs /root/marfagenez); отозвать токен.

## Сообщение main

Отдельного канала у меня нет: CLI lab-cli message-send пишет ТОЛЬКО в control.db;
control.db в моей копии нет, /root закрыт, писать control.db запрещено, lab/workcells/main нет.
Этот файл + пуш ветки + текст в чате = доставка; claim/ack/read — за main.
