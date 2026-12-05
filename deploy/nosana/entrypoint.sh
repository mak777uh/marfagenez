#!/usr/bin/env bash
# deploy/nosana/entrypoint.sh — запуск одного среза и «квитанция» о нём.
#
# Правило: пины потоков проверяются ДО счёта. Если они не 1 — выходим с кодом 3,
# потому что число, посчитанное без пина, нельзя сравнивать с локальным (P-147),
# а значит и платить за него незачем.
#
# Аргументы пробрасываются в драйвер: entrypoint.sh <gb> <h> [maxiter]
# Квитанция пишется в /job/receipt.json — это и есть доказательство работы:
# версии, потоки, аргументы, sha256 драйвера, длительность.
set -euo pipefail

PIN_VARS="OMP_NUM_THREADS OPENBLAS_NUM_THREADS MKL_NUM_THREADS"
for v in $PIN_VARS; do
    if [ "${!v:-}" != "1" ]; then
        echo "ОТКАЗ: $v='${!v:-<пусто>}', требуется 1 (P-147: без пина числа не сравнимы)" >&2
        exit 3
    fi
done

cd /job || exit 1

NUMPY_VERSION=$(python -c 'import numpy; print(numpy.__version__)')
SCIPY_VERSION=$(python -c 'import scipy; print(scipy.__version__)')
PY_VERSION=$(python -c 'import sys; print(sys.version.split()[0])')

echo "== receipt =="
echo "python=$PY_VERSION numpy=$NUMPY_VERSION scipy=$SCIPY_VERSION"
echo "pins: OMP=$OMP_NUM_THREADS OPENBLAS=$OPENBLAS_NUM_THREADS MKL=$MKL_NUM_THREADS"
echo "argv: $*"

START=$(date -u +%s)
set +e
python3 run_dq7s.py "$@"
RC=$?
set -e
END=$(date -u +%s)

# sha256 самого драйвера: если файл в образе не тот, что локально, это видно.
DRIVER_SHA=$(python -c "import hashlib; print(hashlib.sha256(open('run_dq7s.py','rb').read()).hexdigest())")

export JOB_ARGV="$*"
python - "$RC" "$START" "$END" "$NUMPY_VERSION" "$SCIPY_VERSION" "$PY_VERSION" "$DRIVER_SHA" <<'PYEOF'
import json, os, sys
rc, start, end, numpy_v, scipy_v, py_v, driver_sha = sys.argv[1:8]
receipt = {
    "driver": "run_dq7s.py",
    "driver_sha256": driver_sha,
    "versions": {"python": py_v, "numpy": numpy_v, "scipy": scipy_v},
    "pins": {k: os.environ.get(k) for k in
             ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
    "argv": os.environ.get("JOB_ARGV", "").split(),
    "exit_code": int(rc),
    "started_utc": int(start),
    "ended_utc": int(end),
    "elapsed_s": int(end) - int(start),
}
with open("/job/receipt.json", "w", encoding="utf-8") as f:
    json.dump(receipt, f, indent=1, sort_keys=True, ensure_ascii=False)
    f.write("\n")
print("receipt ->", json.dumps(receipt, sort_keys=True, ensure_ascii=False))
PYEOF

exit "$RC"
