#!/usr/bin/env python3
# dq7L_submit.py — сборка и сдача SUB-EXP-2026-4114-2 (task v2, attempt a4, exper-3).
# Паттерн — results/experiments/EXP-2026-4117/raw/dq7v_submit.py: canon-bundle,
# bundle_sha256 = sha256(canon({task,batch,artifacts})), блобы через ControlPlane2
# (create_upload/put_blob), submit через lab.cli.main (CLI поверх cp.submit).
# Dry-run по умолчанию: --execute для реальной сдачи.
import json, hashlib, sys, datetime as dt
from pathlib import Path, PurePosixPath

ROOT = Path("/root/marfagenez")
TASK_ID = "EXP-2026-4114"
SUB_ID = "SUB-EXP-2026-4114-2"
PARENT = None
TASK_SHA = "6b173411856eaeb801b7ef3cf2bf363dfbcb43e52cdace9319c3e9676958a9f1"
ATTEMPT = "EXP-2026-4114-a4"
LEASE = "LEASE-bcf07c83fba8"
EPOCH = 4
AGENT_ID = "exper-3"
INSTANCE = "exper-3@wsl-01"
IDEM = "exper3-4114-v2-1"
BASE = "feb145dc74f7efb1b501ec03eee7998f441a1d16"
MEDIA = {".json": "application/json", ".md": "text/markdown", ".py": "text/x-python",
         ".txt": "text/plain", ".jsonl": "application/jsonl", ".csv": "text/csv",
         ".log": "text/plain"}

P = "lab/workcells/experiments/results/DQ7L"
R = "results/experiments/EXP-2026-4114"
ARTIFACT_PATHS = [
 f"{P}/pipe/verdicts_dq7L_pipe.json",
 f"{P}/pipe/verdicts_dq7L_pipe.py",
 f"{P}/pipe/dq7L_pipe_points.jsonl",
 f"{P}/pipe/predictions_dq7L_pipe.json",
 f"{P}/pipe/controls.json",
 f"{P}/pipe/review.json",
 f"{P}/pipe/review_r2.json",
 f"{P}/pipe/run_dq7L_pipe_ck.py",
 f"{P}/pipe/run_dq7L_diag_pad2.py",
 f"{P}/pipe/theory_dq7j.py",
 f"{P}/pipe/driver_equivalence_diag_pad2.json",
 f"{P}/pipe/dq7L_2L_h15625.log",
 f"{P}/pipe/dq7L_2L_h3125.log",
 f"{P}/pipe/dq7L_2L_h625.log",
 f"{P}/pipe/dq7L_2L_h625_r2.log",
 f"{P}/pipe/dq7L_Lhalf_h15625.log",
 f"{P}/pipe/dq7L_Lhalf_h3125.log",
 f"{P}/pipe/dq7L_Lhalf_h625.log",
 f"{P}/pipe/dq7L_silent_l1.log",
 f"{P}/pipe/diag_pad2_r1.log",
 f"{P}/review.json",
 "docs/FINDING-EXP-2026-4114.md",
 "docs/designs/EXP-DQ7L-F1.json",
 f"{R}/claim.json",
 f"{R}/task-version.json",
 f"{R}/design.json",
 f"{R}/environment.json",
 f"{R}/environment.txt",
 f"{R}/toolchain.json",
 f"{R}/prior-work-search.md",
 f"{R}/raw/verdicts_dq7L_pipe.json",
 f"{R}/raw/verdicts_dq7L_pipe.py",
 f"{R}/raw/dq7L_pipe_points.jsonl",
 f"{R}/raw/predictions_dq7L_pipe.json",
 f"{R}/raw/controls.json",
 f"{R}/raw/review.json",
 f"{R}/raw/review_r2.json",
 f"{R}/raw/run_dq7L_pipe_ck.py",
 f"{R}/raw/run_dq7L_diag_pad2.py",
 f"{R}/raw/theory_dq7j.py",
 f"{R}/raw/driver_equivalence_diag_pad2.json",
 f"{R}/raw/diag_pad2_r1.log",
]


def canon(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    execute = "--execute" in sys.argv
    entries, pending = [], []
    for rel in ARTIFACT_PATHS:
        p = PurePosixPath(rel)
        assert not p.is_absolute() and ".." not in p.parts
        f = ROOT / rel
        if not f.exists():
            print("MISSING ARTIFACT:", rel)
            return 1
        data = f.read_bytes()
        mt = MEDIA.get(f.suffix, "application/octet-stream")
        entries.append({"path": rel, "sha256": sha(data), "media_type": mt, "bytes": len(data)})
        pending.append((rel, data, mt))
    bundle = {"task": TASK_ID, "batch": TASK_ID, "artifacts": entries}
    bundle_sha = sha(canon(bundle))
    total = sum(e["bytes"] for e in entries)
    if total > 16 * 1024 * 1024:
        print("BUNDLE TOO BIG:", total)
        return 1

    verd = json.load(open(ROOT / f"{P}/pipe/verdicts_dq7L_pipe.json"))
    outcome = verd.get("scientific_outcome")
    diag_h = 0.0
    for line in open(ROOT / f"{P}/pipe/dq7L_pipe_points.jsonl"):
        row = json.loads(line)
        if row.get("engine") == "run_dq7L_diag_pad2" and row.get("elapsed"):
            diag_h = round(row["elapsed"] / 3600.0, 2)
    summary = (
        "DQ7L (EXP-2026-4114 v2, attempt a4): схем-инвариантность замыкания eps_res "
        "при смене ящика L (L/2, L, 2L; gb=0.4; h=6.25e-5/3.125e-5/1.5625e-5). "
        "Серия L/2 COMPLETE (c_R=2.75853887598419e-07, dev vs c_eig 0.859%); "
        "недостающая точка 2L h=6.25e-5 досчитана diag-драйвером run_dq7L_diag_pad2 "
        "(N=524288 double-pad; governed N=262144 трижды умирал на it=126000 — "
        "N-зависимый FFT-артефакт, P-102-класс); verdicts пересчитаны замороженным "
        "verdicts_dq7L_pipe.py на 9 строках. Итог и вердикты — в "
        "docs/FINDING-EXP-2026-4114.md. Смета превышена (executed >3600 CPU-s "
        "задачи): прогон наследует ~33 CPU-ч серии exper-2 + ~" + str(diag_h) + " CPU-ч diag — "
        "disclosed, наука от бюджета не зависит."
    )
    limitations = (
        "1) Точка 2L h=6.25e-5 измерена diag-вариантом движка (двойной паддинг N) — "
        "единственное числовое отличие от замороженного драйвера, math-нейтрально в "
        "точной арифметике; значение совпадает с утерянным diag-прогоном exper-2 "
        "(MSG-EXPER2-DIAG-DONE-20261204-02). 2) Aitken c_R на gb=0.4 "
        "мал обусловлен (c1~c2 на базовом L) — унаследовано. 3) prereg/design "
        "заморожены до P-136: текущий spec_check даёт 1 SCHEMA-дрейф "
        "(passed_with_comparator_drift), те же байты у принятых DQ7T/DQ7R — P-200. "
        "4) Один детерминированный seed; без trusted runner потолок доверия "
        "mechanically_checked."
    )
    submission = {
        "schema": "submission/v1", "id": SUB_ID, "parent_submission_id": PARENT,
        "task_id": TASK_ID, "task_version": 2, "task_version_sha256": TASK_SHA,
        "attempt_id": ATTEMPT, "lease_id": LEASE, "lease_epoch": EPOCH,
        "agent_id": AGENT_ID, "instance_id": INSTANCE,
        "base_commit": BASE, "bundle_sha256": bundle_sha, "artifacts": entries,
        "summary": summary,
        "scientific_outcome": outcome,
        "limitations": limitations,
        "environment": json.load(open(ROOT / f"{R}/environment.json")),
        "toolchain": json.load(open(ROOT / f"{R}/toolchain.json")),
        "reproduce": [
            "cd /root/marfagenez/lab/workcells/experiments/results/DQ7L/pipe",
            "OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 run_dq7L_diag_pad2.py 0.4 6.25e-05 2.0",
            "python3 verdicts_dq7L_pipe.py /root/exper-work/dq7L-pipe",
            "python3 lab/validators/experiment_spec_check.py docs/designs/EXP-DQ7L-F1.json",
            "python3 tools/experiment_prerun.py docs/designs/EXP-DQ7L-F1.json --review lab/workcells/experiments/results/DQ7L/review.json"],
        "links": {"task": TASK_ID, "design": "docs/designs/EXP-DQ7L-F1.json",
                  "campaign": "CAMP-DQ7-2026-12",
                  "prereg": f"{P}/pipe/predictions_dq7L_pipe.json",
                  "review": f"{P}/review.json",
                  "line": "dq7",
                  "prior": [f"{P}/pipe/", "docs/FINDING-EXP-2026-4112.md",
                            "docs/FINDING-EXP-2026-4113.md", "docs/FINDING-DQ7-SYNTHESIS.md"]},
        "complied_messages": [],
        "submitted_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    out = ROOT / R
    (out / "submission.json").write_text(
        json.dumps(submission, ensure_ascii=False, indent=2) + "\n")
    (out / "bundle.json").write_text(
        json.dumps({"task": TASK_ID, "batch": TASK_ID, "artifacts": entries},
                   ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"dry": not execute, "bundle_sha256": bundle_sha,
                      "artifacts": len(entries), "bytes": total,
                      "outcome": outcome}))
    if not execute:
        return 0
    # Шаг 1 (--execute): загрузить блобы от имени exper-3 (у CLI нет upload-команды).
    # Шаг 2 — реальный submit строго через CLI:
    #   python3 -m lab.cli.main submit results/experiments/EXP-2026-4114/submission.json \
    #     --idem-key exper3-4114-v2-1
    sys.path.insert(0, str(ROOT))
    from lab.service.v2_ops import ControlPlane2
    cp = ControlPlane2(ROOT / "lab/state/control.db")
    up = cp.create_upload(AGENT_ID)
    for rel, data, mt in pending:
        b = cp.put_blob(up, AGENT_ID, data, mt)
        exp = next(e for e in entries if e["path"] == rel)
        assert b == {"sha256": exp["sha256"], "bytes": exp["bytes"]}, (rel, b)
    print(json.dumps({"uploaded": len(pending), "upload_id": up,
                      "next": "python3 -m lab.cli.main submit "
                              "results/experiments/EXP-2026-4114/submission.json "
                              "--idem-key " + IDEM}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
