#!/usr/bin/env python3
"""Статус утверждения против его же свидетельства: снятая заявка не может числиться знанием.

Зачем прибор. У `C-005` в свидетельстве стоит `strength: "заявка снята"`, а статус — `established`.
Читатель не может понять, живо утверждение или отозвано: пометка о снятии и статус знания стоят
рядом и не различают, ЧТО именно сняли. `FINDING-316` снимает ПРЕЖНЮЮ формулировку новизны, а
текущий текст `C-005` — уже исправленная версия. Значит запись обязана это сказать, а прибор
обязан требовать сказанного.

Правила:

  E1  у утверждения со статусом `established`/`bounded` свидетельство не может нести пометку о
      снятии/опровержении без поля `note`, которое говорит, ЧТО снято и что стоит на месте
  E2  у утверждения со статусом `refuted` хотя бы одно свидетельство обязано это опровержение
      называть (иначе статус взят ниоткуда)
  E3  пометка о снятии не может стоять у свидетельства со `strength`, которое одновременно
      утверждает «подтверждено/passed/strong»

    python3 checks/claim_status_vs_evidence.py
    python3 checks/claim_status_vs_evidence.py --json
    python3 checks/claim_status_vs_evidence.py --selftest

Коды возврата: 0 — противоречий нет, 1 — КРАСНОЕ (перечислено поимённо).
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLAIMS = pathlib.Path("kg/claims.jsonl")
RETRACT = re.compile(r"заявк[аи]\s+снят|снят[аоы]\b|опровергнут|отозван", re.IGNORECASE)
SUPPORT = re.compile(r"подтвержд|passed|passed_|strong|доказан", re.IGNORECASE)


def check(path: pathlib.Path) -> tuple[list[str], int]:
    if not path.is_file():
        return ["нет " + str(path)], 0
    problems: list[str] = []
    total = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        total += 1
        rec = json.loads(line)
        cid = rec.get("id", "?")
        status = rec.get("epistemic")
        evidence = rec.get("evidence") or []
        marks = [(e, e.get("strength") or "") for e in evidence if isinstance(e, dict)]
        retracted = [(e, s) for e, s in marks if RETRACT.search(s) or RETRACT.search(str(e.get("note") or ""))]
        if status in ("established", "bounded") and retracted:
            for entry, strength in retracted:
                note = str(entry.get("note") or "").strip()
                if not note:
                    problems.append(
                        f"{cid}: статус {status}, а свидетельство {entry.get('ref')} помечено "
                        f"«{strength}» без пояснения, ЧТО снято — читатель не может отличить "
                        f"живое утверждение от отозванного")
                elif SUPPORT.search(strength) and not note.lower().startswith("снят"):
                    problems.append(
                        f"{cid}: свидетельство {entry.get('ref')} одновременно «{strength}» "
                        f"и с пометкой снятия")
        if status == "refuted" and not retracted:
            problems.append(
                f"{cid}: статус refuted, но ни одно свидетельство опровержения не называет")
    return problems, total


def selftest() -> int:
    failures: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "claims.jsonl"

        def write(records: list[dict]) -> None:
            path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
                            encoding="utf-8")

        base = {"id": "C-901", "epistemic": "established"}
        # E1: пометка снятия без пояснения — красное
        write([{**base, "evidence": [{"kind": "result", "ref": "F-1", "strength": "заявка снята"}]}])
        problems, _ = check(path)
        if not any("C-901" in p for p in problems):
            failures.append("снятие без пояснения должно краснеть: " + str(problems))
        # то же с пояснением — зелено
        write([{**base, "evidence": [{"kind": "result", "ref": "F-1", "strength": "заявка снята",
                                      "note": "снята прежняя формулировка, текущая стоит"}]}])
        problems, _ = check(path)
        if problems:
            failures.append("снятие С пояснением должно быть зелено: " + str(problems))
        # E2: refuted без опровержения — красное
        write([{"id": "C-902", "epistemic": "refuted",
                "evidence": [{"kind": "formula", "ref": "F-2", "strength": "strong"}]}])
        problems, _ = check(path)
        if not any("refuted" in p for p in problems):
            failures.append("refuted без опровержения должен краснеть: " + str(problems))
        # E3: подтверждение и снятие в одном strength
        write([{**base, "evidence": [{"kind": "result", "ref": "F-3", "strength": "подтверждено, заявка снята",
                                      "note": "всё вместе"}]}])
        problems, _ = check(path)
        if not any("одновременно" in p for p in problems):
            failures.append("E3 должен краснеть: " + str(problems))
    if failures:
        print("claim_status_vs_evidence --selftest: КРАСНОЕ")
        for f in failures:
            print("  -", f)
        return 1
    print("claim_status_vs_evidence --selftest: зелено (4 случая, обе стороны)")
    return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    root = ROOT
    for i, arg in enumerate(argv):
        if arg == "--root" and i + 1 < len(argv):
            root = pathlib.Path(argv[i + 1])
    problems, total = check(root / CLAIMS)
    if "--json" in argv:
        print(json.dumps({"claims": total, "problems": problems}, ensure_ascii=False, indent=2))
    else:
        print(f"утверждений: {total}, противоречий статуса и свидетельства: {len(problems)}")
        for p in problems:
            print("  RED ", p)
    if problems:
        print("claim_status_vs_evidence: КРАСНОЕ — статус утверждения расходится с его свидетельством")
        return 1
    print("claim_status_vs_evidence: зелено — у каждого статуса свидетельство говорит то же")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
