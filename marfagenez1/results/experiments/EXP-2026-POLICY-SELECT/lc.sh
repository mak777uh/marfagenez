#!/bin/bash
cd /root/wt/policy || exit 9
timeout 285 python3 checks/log_check.py >/tmp/lc.log 2>&1
rc=$?
echo "LOG_CHECK_REAL_RC=${rc}"
tail -3 /tmp/lc.log
exit 0
