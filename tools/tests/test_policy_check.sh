#!/bin/bash
# tools/tests/test_policy_check.sh - CODE-2026-0007. rights.json single source + policy_check.
# reproduce: one command. read-only on real tree; fixtures in /tmp. rc=0 => OK.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
PC="$REPO/tools/policy_check.py"
PY=python3
RJ="$REPO/lab/policy/rights.json"

fail=0; say() { echo "[test_policy_check] $*"; }
check() { local d="$1"; shift; if "$@"; then say "OK: $d"; else say "FAIL: $d"; fail=1; fi; }

# (a) rights.json valid + roles coder main exper lit + coder hard invariants
"$PY" - "$RJ" <<'PYEOF' && say "OK: (a) rights.json valid + roles + invariants" || { say "FAIL: (a)"; fail=1; }
import json,sys
d=json.load(open(sys.argv[1])); r=d["roles"]
assert d["version"]==1
for role in ["coder","main","exper","lit"]: assert role in r, role
c=r["coder"]; g=c["git"]
assert c["agent_id"]=="coder" and c["instance_id"]=="worker-wsl-1" and c["department"]=="code"
assert g["may_push_branches"]==["coder/**"] and g["may_push_master"] is False and g["may_force_push"] is False
assert g["may_amend"] is False and g["may_rebase"] is False and c["publish_tasks"] is False and c["claim"]["required"] is True
PYEOF

# (c) policy_check on aligned repo -> rc=0
"$PY" "$PC" "$REPO" >/tmp/pc.out 2>&1; check "(c) policy_check rc=0 aligned" test $? -eq 0

# (b) unaligned fixture -> rc=1
T=$(mktemp -d); cp -r "$REPO" "$T/repo" 2>/dev/null; R="$T/repo"
printf '
- git push origin master allowed
' >> "$R/lab/workcells/coder/ROLE.md"
"$PY" "$PC" "$R" >/tmp/pc2.out 2>&1; check "(b) contradicting doc -> rc=1" test $? -eq 1

# (d) tamper may_push_master:true -> rc=1
T2=$(mktemp -d); cp -r "$REPO" "$T2/repo" 2>/dev/null; R2="$T2/repo"
"$PY" - "$R2" <<'PYEOF'
import json,sys,pathlib
p=pathlib.Path(sys.argv[1])/"lab"/"policy"/"rights.json"; d=json.loads(p.read_text())
d["roles"]["coder"]["git"]["may_push_master"]=True; p.write_text(json.dumps(d))
PYEOF
"$PY" "$PC" "$R2" >/tmp/pc3.out 2>&1; check "(d) may_push_master:true -> rc=1" test $? -eq 1
grep -q 'may_push_master' /tmp/pc3.out && say "OK: prints may_push_master" || { say "FAIL: prints"; fail=1; }

# (e) reproduce single command
say "reproduce: $0"
echo
if [ $fail -eq 0 ]; then say "ALL OK"; else say "FAILURES"; fi
exit $fail
