#!/bin/bash
# Чекап состояния для любого сеанса main (запускать через cmd/fast/NNN-wakeup.sh:
#   bash /mnt/c/111/wsl-bridge/tools/wakeup-check.sh)
B=/mnt/c/111/wsl-bridge
echo "=== UTC: $(date -u '+%F %T') ==="
AGE=$(( $(date +%s) - $(stat -c %Y $B/watcher.alive 2>/dev/null || date +%s) ))
echo "watcher.alive возраст: ${AGE}s $([ $AGE -gt 30 ] && echo '!!! WATCHER МОЖЕТ БЫТЬ МЁРТВ')"
echo "--- очередь cmd/ (ожидают):"; ls -t $B/cmd/*.sh 2>/dev/null | head -6
echo "--- очередь fast (ожидают):"; ls -t $B/cmd/fast/*.sh 2>/dev/null | head -4
echo "--- run без done (в полёте):"
awk '/run: /{r[$NF]=$0} /done: /{delete r[$NF]} END{for(k in r) print r[k]}' $B/log/watcher.log | tail -4
echo "--- последние события:"; tail -5 $B/log/watcher.log
cd /root/marfagenez 2>/dev/null || { echo "!!! РЕПО НЕДОСТУПНО"; exit 1; }
echo "=== GIT ==="
git status -sb | head -1
echo "--- локально, не запушено:"; git log origin/master..HEAD --oneline 2>/dev/null | head -5
echo "--- HEAD: $(git log --oneline -1 | head -c 120)"
echo "=== ОЧЕРЕДЬ LAB ==="
python3 lab/cli/main.py --db lab/state/control.db status 2>&1 | tail -2
python3 - <<'PY'
import sqlite3
c=sqlite3.connect('lab/state/control.db')
print("--- submissions received (ждут интеграции):")
for r in c.execute("select id, agent_id, submitted_at from submissions where status='received' order by rowid desc limit 8"):
    print(r)
PY
echo "=== КОНЕЦ ЧЕКАПА ==="
