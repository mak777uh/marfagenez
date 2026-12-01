#!/bin/bash
# tools/tests/run_tool_smoke.sh - CODE-2026-0003. fast smoke for ALL tools/*.py.
# per file: syntax (ast.parse); if help supported, timeout 5s run expect rc in {0,1,2} no traceback.
# report counts; rc=1 iff any file fails to parse. usage: run_tool_smoke.sh [TOOLS_DIR]
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
TOOLS_DIR="${1:-$REPO/tools}"
PY="${PYTHON:-python3}"
TIMEOUT="${SMOKE_TIMEOUT:-5}"
JOBS="${SMOKE_JOBS:-8}"

TMP=$(mktemp -d /tmp/tool-smoke.XXXXXX)
trap 'rm -rf "$TMP"' EXIT

LIST="$TMP/list"
find "$TOOLS_DIR" -maxdepth 1 -type f -name '*.py' | sort > "$LIST"
total=$(wc -l < "$LIST")

worker() {
  local f="$1" base tag out err rc
  base=$(basename "$f")
  tag=$(printf '%s' "$base" | tr ' .' '__')

  # (1) syntax
  if ! "$PY" -c 'import ast,sys; ast.parse(open(sys.argv[1],"rb").read().decode("utf-8","replace"), sys.argv[1])' "$f" 2>"$TMP/$tag.synerr"; then
    printf '%s
' "$f" > "$TMP/$tag.syntax_bad"
    echo "SYNTAX-BAD $base: $(head -1 "$TMP/$tag.synerr" 2>/dev/null)" >&2
    return 0
  fi

  # (2) --help smoke if source declares help
  if grep -qE -- 'ArgumentParser|add_argument|--help|-h' "$f"; then
    out="$TMP/$tag.out"; err="$TMP/$tag.err"
    timeout "$TIMEOUT" "$PY" "$f" --help >"$out" 2>"$err"; rc=$?
    if [ "$rc" -eq 124 ]; then
      printf '%s
' "$f" > "$TMP/$tag.nohelp"; echo "NO-HELP(timeout) $base" >&2; return 0
    fi
    if grep -q 'Traceback (most recent call last)' "$err" "$out" 2>/dev/null; then
      printf '%s
' "$f" > "$TMP/$tag.nohelp"; echo "NO-HELP(traceback) $base" >&2; return 0
    fi
    if [ "$rc" -eq 0 ] || [ "$rc" -eq 1 ] || [ "$rc" -eq 2 ]; then
      printf '%s
' "$f" > "$TMP/$tag.ok"; return 0
    fi
    printf '%s
' "$f" > "$TMP/$tag.nohelp"; echo "NO-HELP(rc=$rc) $base" >&2; return 0
  fi
  printf '%s
' "$f" > "$TMP/$tag.nohelp"
  return 0
}

export -f worker
export PY TIMEOUT TMP

if command -v xargs >/dev/null; then
  xargs -a "$LIST" -P "$JOBS" -I {} bash -c 'worker "$1"' _ {} >/dev/null 2>&1 || true
else
  while IFS= read -r f; do worker "$f"; done < "$LIST" || true
fi

syntax_bad=$(find "$TMP" -name '*.syntax_bad' -type f | wc -l)
ok=$(find "$TMP" -name '*.ok' -type f | wc -l)
nohelp=$(find "$TMP" -name '*.nohelp' -type f | wc -l)

echo "== run_tool_smoke: $TOOLS_DIR =="
echo "total tools/*.py:        $total"
echo "syntax OK:               $((total - syntax_bad))"
echo "BROKEN (not parsing):    $syntax_bad"
echo "responds to --help:      $ok"
echo "not responding --help:   $nohelp"
if [ "$syntax_bad" -gt 0 ]; then
  echo "== BROKEN FILES =="
  while IFS= read -r b; do cat "$b"; done < <(find "$TMP" -name '*.syntax_bad' -type f | sort)
fi

[ "$syntax_bad" -eq 0 ]
