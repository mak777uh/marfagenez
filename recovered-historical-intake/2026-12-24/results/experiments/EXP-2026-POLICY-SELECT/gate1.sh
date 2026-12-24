#!/bin/bash
# Run the named gate instruments one by one and report each exit code verbatim.
cd /root/wt/policy || exit 9
run() {
  local name="$1"; shift
  local out rc
  out=$("$@" 2>&1); rc=$?
  echo "=== $name rc=$rc"
  echo "$out" | tail -6
  echo
}
run cycle_contract      python3 checks/cycle_contract.py --last 1
run doc_links           python3 checks/doc_links.py
run eliminated_feed     python3 checks/eliminated_feed.py
run payload_charset     python3 checks/payload_charset.py
run live_numbers_check  python3 tools/live_numbers.py --check
run strategic_review    python3 checks/strategic_review.py
run disk_guard          python3 tools/disk_guard.py --check
