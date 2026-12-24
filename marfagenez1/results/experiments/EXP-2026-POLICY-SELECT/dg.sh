#!/bin/bash
cd /root/wt/policy || exit 9
python3 tools/disk_guard.py --check > /tmp/dg_last.log 2>&1
echo "DISK_GUARD_RC=$?"
grep -E "свободно|МАЛО|кандидат" /tmp/dg_last.log
