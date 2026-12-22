#!/usr/bin/env bash
# Production D-Q5 runner. Запускать только после claim исправленной задачи
# EXP-2026-4102 v3 и проверки final main-owned driver.
# v3 adapter: base driver emits actual discrete dose plus continuous_dose.
# Frozen analysis keeps the preregistered analytic continuous integral in `dose`;
# actual delivered discrete exposure is preserved separately and in combined raw.
set -euo pipefail
export LC_ALL=C
export PYTHONDONTWRITEBYTECODE=1
umask 077

if [[ $# -lt 1 || $# -gt 2 ]]; then
  echo "usage: $0 <results-dir> [exp_dq5-binary]" >&2
  exit 2
fi
OUT="$1"
DRIVER="${2:-/root/marfagenez/core/target/release/exp_dq5}"
HERE="$(cd "$(dirname "$0")" && pwd)"
ANALYZER="$HERE/dq5_analyze.py"
[[ -x "$DRIVER" ]] || { echo "driver is not executable: $DRIVER" >&2; exit 2; }
[[ -f "$ANALYZER" ]] || { echo "analyzer is absent: $ANALYZER" >&2; exit 2; }
for existing in ramp.csv constant.csv sham.csv ramp-details.csv constant-details.csv sham-details.csv ramp-combined.csv constant-combined.csv sham-combined.csv manifest.json; do
  if [[ -e "$OUT/raw/$existing" ]]; then
    echo "refusing to overwrite $OUT/raw/$existing" >&2
    exit 2
  fi
done
for existing in analysis/summary.json environment.txt environment.json toolchain.json; do
  if [[ -e "$OUT/$existing" ]]; then
    echo "refusing to overwrite $OUT/$existing" >&2
    exit 2
  fi
done

mkdir -p "$OUT/raw" "$OUT/analysis"
"$DRIVER" --phase confirmatory --mode ramp --details > "$OUT/raw/ramp-combined.csv"
"$DRIVER" --phase confirmatory --mode constant --details > "$OUT/raw/constant-combined.csv"
"$DRIVER" --phase confirmatory --mode ramp --sham --details > "$OUT/raw/sham-combined.csv"
python3 - "$OUT/raw" <<'PY'
import csv,pathlib,sys
root=pathlib.Path(sys.argv[1])
summary_header=['L','v','seed','mode','sham','n','survivors','dose','actual_discrete_dose']
driver_summary_header=['L','v','seed','mode','sham','n','survivors','dose','continuous_dose']
detail_header=['L','v','seed','mode','sham','organism','q0','death_step','censored']
for name in ('ramp','constant','sham'):
    summary=[]; details=[]
    with (root/f'{name}-combined.csv').open(newline='',encoding='utf-8') as handle:
        for row in csv.reader(handle):
            if row and row[0]=='detail':
                details.append(row[1:])
            elif row==driver_summary_header:
                summary.append(summary_header)
            else:
                assert len(row)==len(driver_summary_header),(name,row)
                # driver: dose=actual discrete sum, continuous_dose=frozen analytic offset.
                # summary: dose=analytic offset, actual_discrete_dose=driver dose.
                summary.append(row[:7]+[row[8],row[7]])
    assert summary and summary[0]==summary_header,(name,summary[:1])
    assert all(len(row)==len(summary_header) for row in summary),name
    assert all(len(row)==len(detail_header) for row in details),name
    with (root/f'{name}.csv').open('w',newline='',encoding='utf-8') as handle:
        csv.writer(handle,lineterminator='\n').writerows(summary)
    with (root/f'{name}-details.csv').open('w',newline='',encoding='utf-8') as handle:
        writer=csv.writer(handle,lineterminator='\n'); writer.writerow(detail_header); writer.writerows(details)
PY

PYTHONDONTWRITEBYTECODE=1 python3 - "$OUT" "$DRIVER" <<'PY'
import csv, hashlib, json, sys
from pathlib import Path
out=Path(sys.argv[1]); driver=Path(sys.argv[2])
expected_seeds={str(x) for x in range(4209,4221)}
manifest={"driver":{"path":str(driver),"sha256":hashlib.sha256(driver.read_bytes()).hexdigest()},"files":{},"commands":[
 ["--phase","confirmatory","--mode","ramp","--details"],
 ["--phase","confirmatory","--mode","constant","--details"],
 ["--phase","confirmatory","--mode","ramp","--sham","--details"],
]}
for name,mode,sham in (("ramp","ramp",False),("constant","constant",False),("sham","ramp",True)):
 p=out/"raw"/f"{name}.csv"
 with p.open(newline="") as f: rows=list(csv.DictReader(f))
 assert len(rows)==300,(name,len(rows))
 assert {r["seed"] for r in rows}==expected_seeds,name
 assert {r["mode"] for r in rows}=={mode},name
 assert {r["sham"].lower() for r in rows}=={str(sham).lower()},name
 assert {r["n"] for r in rows}=={"200"},name
 d=out/"raw"/f"{name}-details.csv"
 with d.open(newline="") as f: details=list(csv.DictReader(f))
 assert len(details)==60000,(name,len(details))
 assert {r["seed"] for r in details}==expected_seeds,name
 if sham: assert all(float(r["q0"])==0.5 for r in details),name
 else: assert all(0.45<=float(r["q0"])<=0.55 for r in details),name
 for file in (p,d,out/"raw"/f"{name}-combined.csv"):
  manifest["files"][str(file.relative_to(out))]={"bytes":file.stat().st_size,"sha256":hashlib.sha256(file.read_bytes()).hexdigest()}
actual={(name):{(r["L"],r["v"],r["seed"]):float(r["actual_discrete_dose"]) for r in csv.DictReader((out/"raw"/f"{name}.csv").open(newline=""))} for name in ("ramp","constant","sham")}
assert actual["ramp"]==actual["constant"]==actual["sham"],"actual discrete dose differs across modes"
assert all(x>0 for block in actual.values() for x in block.values()),"invalid actual dose"
manifest["dose_semantics"]={
 "analysis_dose":"preregistered continuous analytic integral from driver continuous_dose",
 "actual_discrete_dose":"driver sum over t=1..H; retained for audit and equal-dose mode control",
 "adapter_reason":"v3 base driver emits actual discrete dose in dose and analytic reference in continuous_dose; frozen analyzer 1.0.3 requires analytic dose",
}
total_bytes=sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
assert total_bytes <= 134217728,("disk budget exceeded",total_bytes)
manifest["raw_total_bytes"]=total_bytes
manifest["disk_budget_bytes"]=134217728
(out/"raw/manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2,sort_keys=True)+"\n")
print(json.dumps({"raw_validation":"ok","raw_total_bytes":total_bytes}))
PY

{
  uname -a
  rustc --version
  cargo --version
  python3 --version
  sha256sum "$DRIVER" "$ANALYZER"
} > "$OUT/environment.txt"

PYTHONDONTWRITEBYTECODE=1 python3 - "$OUT" "$DRIVER" <<'PY'
import datetime as dt, hashlib, json, pathlib, platform, subprocess, sys
out=pathlib.Path(sys.argv[1]); driver=pathlib.Path(sys.argv[2])
def version(argv):
    try:
        return subprocess.run(argv,check=True,capture_output=True,text=True).stdout.strip()
    except (OSError,subprocess.CalledProcessError):
        return "unavailable"
environment={
    "os":platform.platform(),"kernel":platform.release(),"architecture":platform.machine(),
    "cpu":platform.processor() or "unknown","driver_path":str(driver),
    "driver_sha256":hashlib.sha256(driver.read_bytes()).hexdigest(),
    "started_utc":dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "confirmatory_seeds":list(range(4209,4221)),"no_unseeded_random":True,
}
toolchain={"rust":version(["rustc","--version"]),"cargo":version(["cargo","--version"]),"python":version(["python3","--version"]),"lean":version(["lean","--version"])}
for name,value in (("environment.json",environment),("toolchain.json",toolchain)):
    (out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
PY

PYTHONDONTWRITEBYTECODE=1 python3 "$ANALYZER" \
  --ramp "$OUT/raw/ramp.csv" \
  --constant "$OUT/raw/constant.csv" \
  --sham "$OUT/raw/sham.csv" \
  --out "$OUT/analysis"

python3 - "$OUT" <<'PY'
import json,os,pathlib,sys
out=pathlib.Path(sys.argv[1]); total=sum(p.stat().st_size for p in out.rglob('*') if p.is_file())
assert total<=134217728,('disk budget exceeded',total)
print(json.dumps({'final_total_bytes':total,'disk_budget_bytes':134217728}))
PY

python3 - "$OUT/analysis/summary.json" <<'PY'
import json,sys
s=json.load(open(sys.argv[1],encoding="utf-8"))
assert s["instrument_controls"]["fires"] and s["instrument_controls"]["silent"],s["instrument_controls"]
print(json.dumps({"scientific_outcome":s["scientific_outcome"],"reported_scientific_classification":s["reported_scientific_classification"],"DeltaAICc_dose":s["primary_value"],"controls":s["controls"]},ensure_ascii=False))
PY
