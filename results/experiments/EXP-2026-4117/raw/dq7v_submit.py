import json, hashlib, sys, datetime as dt
from pathlib import Path, PurePosixPath
ROOT = Path("/root/marfagenez")
TASK_ID="EXP-2026-4117"; SUB_ID="SUB-EXP-2026-4117-1"; PARENT=None
TASK_SHA="44d8a352fa4ecc40defada74cc6f74f4a9b2bbe3fc205ce87c4307d9e75fc356"
ATTEMPT="EXP-2026-4117-a1"; LEASE="LEASE-ca8455c24255"; EPOCH=1
AGENT_ID="exper-2"; IDEM="exp2-4117-1"; BASE="a8514e587fccf431e5db33b82268e8eaeb784665"
MEDIA={".json":"application/json",".md":"text/markdown",".py":"text/x-python",".txt":"text/plain",".jsonl":"application/jsonl",".csv":"text/csv",".log":"text/plain"}
def canon(v): return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(b): return hashlib.sha256(b).hexdigest()
W="lab/workcells/experiments/results/DQ7V"
ARTIFACT_PATHS=[
 f"{W}/verdicts_dq7v.json",
 f"{W}/dq7v_points.jsonl",
 f"{W}/predictions_dq7v.json",
 f"{W}/review.json",
 f"{W}/controls.json",
 f"{W}/dq7v.py",
 f"{W}/verdicts_dq7v.py",
 f"{W}/dq7v_run.log",
 f"{W}/dq7v_points_v2_disclosed.jsonl",
 f"{W}/dq7v_run_v2.log",
 "docs/FINDING-EXP-2026-4117.md",
 "docs/designs/EXP-DQ7V-F1.json",
 "results/experiments/EXP-2026-4117/claim.json",
 "results/experiments/EXP-2026-4117/task-version.json",
 "results/experiments/EXP-2026-4117/environment.json",
 "results/experiments/EXP-2026-4117/environment.txt",
 "results/experiments/EXP-2026-4117/toolchain.json",
 "results/experiments/EXP-2026-4117/design.json",
 "results/experiments/EXP-2026-4117/prior-work-search.md",
 "results/experiments/EXP-2026-4117/raw/dq7v.py",
 "results/experiments/EXP-2026-4117/raw/dq7v_points.jsonl",
 "results/experiments/EXP-2026-4117/raw/dq7v_run.log",
 "results/experiments/EXP-2026-4117/raw/predictions_dq7v.json",
 "results/experiments/EXP-2026-4117/raw/controls.json",
 "results/experiments/EXP-2026-4117/raw/verdicts_dq7v.py",
 "results/experiments/EXP-2026-4117/raw/verdicts_dq7v.json",
 "results/experiments/EXP-2026-4117/raw/dq7v_points_v2_disclosed.jsonl",
 "results/experiments/EXP-2026-4117/raw/dq7v_run_v2.log",
 "results/experiments/EXP-2026-4117/raw/review.json",
]
def main():
    execute="--execute" in sys.argv
    entries,pending=[],[]
    for rel in ARTIFACT_PATHS:
        p=PurePosixPath(rel); assert not p.is_absolute() and ".." not in p.parts
        f=ROOT/rel; data=f.read_bytes()
        mt=MEDIA.get(f.suffix,"application/octet-stream")
        entries.append({"path":rel,"sha256":sha(data),"media_type":mt,"bytes":len(data)})
        pending.append((rel,data,mt))
    bundle={"task":TASK_ID,"batch":TASK_ID,"artifacts":entries}
    bundle_sha=sha(canon(bundle))
    now=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    submission={
     "schema":"submission/v1","id":SUB_ID,"parent_submission_id":PARENT,
     "task_id":TASK_ID,"task_version":2,"task_version_sha256":TASK_SHA,
     "attempt_id":ATTEMPT,"lease_id":LEASE,"lease_epoch":EPOCH,
     "agent_id":AGENT_ID,"instance_id":"exper-2@wsl-01",
     "base_commit":BASE,"bundle_sha256":bundle_sha,"artifacts":entries,
     "summary":("DQ7V: измеренная таблица floor(Pe,N) чебышёвской коллокации DQ7 "
      "(убитый BM, D*phi''+mu*phi'+lam*phi=0), driver v3 после independent review. "
      "Сетка Pe={10,25,50,75,100} x N={32,64,128}; principal = min Re(lam)>0 среди всех "
      "собственных значений, measured только при |Im/Re|<=1e-8 иначе NOT-MEASURED. "
      "Результат: status=inconclusive — 5/15 ячеек NM (complex principal: Pe50_N32, "
      "Pe75_N32, Pe100 все N) > порога 3; controls все PASS. Где пол измерим, он растёт "
      "с Pe: floor75/floor10 = 3.3e11 (N=64), 1.2e11 (N=128). Вывод для P-101: допуск "
      "k*floor(Pe,N) применим только в measured-области; в NM-области контролю на "
      "c_eig нужен другой решатель или N>>128. Прогоны v1/v2 disclosed."),
     "scientific_outcome":"inconclusive",
     "limitations":("Pe-ось при фиксированном D (gb=0.4). Floor определён только для "
      "measured-ячеек; NM-ячейки — отсутствие вещественного principal, не 'большой пол'. "
      "Три версии движка disclosed: v1 (complex в выборе lambda_num), v2 (real-only фильтр "
      "делал exclusion_rules недостижимыми, mode-misidentification при Pe=100,N=128), "
      "v3 (review-mandated: complex principal -> NOT-MEASURED). Prereg v3 заморожен до "
      "governed-прогона, smoke disclosed. Manufactured и eigen-ветви — разные объекты."),
     "environment":{"cpu":"x86_64 WSL2, 8 logical","os":"Linux-6.6.114.1-microsoft-standard-WSL2","sandbox_image_digest":"n/a"},
     "toolchain":{"python":"Python 3.14.4","numpy":">=2.0","scipy":">=1.16"},
     "reproduce":[
      "cd /root/marfagenez/lab/workcells/experiments/results/DQ7V",
      "python3 dq7v.py",
      "python3 verdicts_dq7v.py",
      "python3 lab/validators/experiment_spec_check.py docs/designs/EXP-DQ7V-F1.json",
      "python3 tools/experiment_prerun.py docs/designs/EXP-DQ7V-F1.json --review lab/workcells/experiments/results/DQ7V/review.json"],
     "links":{"task":TASK_ID,"design":"docs/designs/EXP-DQ7V-F1.json","campaign":"CAMP-DQ7-2026-12",
      "prereg":"lab/workcells/experiments/results/DQ7V/predictions_dq7v.json",
      "review":"lab/workcells/experiments/results/DQ7V/review.json",
      "line":"dq7","prior":["lab/workcells/experiments/results/DQ7X/cheb_dq7x.py","docs/FINDING-EXP-2026-4115.md"]},
     "complied_messages":[],
     "submitted_at":now,
    }
    out=ROOT/"results/experiments/EXP-2026-4117"
    (out/"submission.json").write_text(json.dumps(submission,ensure_ascii=False,indent=2)+"\n")
    (out/"bundle.json").write_text(json.dumps({"task":TASK_ID,"batch":TASK_ID,"artifacts":entries},ensure_ascii=False,indent=2)+"\n")
    print(json.dumps({"dry":not execute,"bundle_sha256":bundle_sha,"artifacts":len(entries),"bytes":sum(e["bytes"] for e in entries),"outcome":submission["scientific_outcome"]}))
    if not execute: return 0
    sys.path.insert(0,str(ROOT))
    from lab.service.v2_ops import ControlPlane2
    cp=ControlPlane2(ROOT/"lab/state/control.db")
    up=cp.create_upload(AGENT_ID)
    for rel,data,mt in pending:
        b=cp.put_blob(up,AGENT_ID,data,mt)
        exp=next(e for e in entries if e["path"]==rel)
        assert b=={"sha256":exp["sha256"],"bytes":exp["bytes"]},(rel,b)
    resp=cp.submit(submission,IDEM)
    print(json.dumps({"submit":resp}))
    (out/"submission-response.json").write_text(json.dumps(resp,ensure_ascii=False,indent=2)+"\n")
    return 0 if resp.get("status") in {"received","duplicate"} else 1
if __name__=="__main__": raise SystemExit(main())
