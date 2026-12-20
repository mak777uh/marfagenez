#!/usr/bin/env python3
"""checks/readout_lock.py — прибор readout_lock (PREREG-REALDATA-001-rev1 §4 шаг 4; аудит, Прил. B).

Создан на test-freeze (rev1: «прибор создаётся на test-freeze»); сам addendum создаётся после
diagnostic-блока, ДО любого confirmatory-прогона. Проверяет fail-closed, что замороженные в
addendum sha256 кода readout/nulls и фитированных весов и значение g совпадают с живым деревом.

Состояния (честно, fail-closed):
  * addendum отсутствует -> rc=0 с явным сообщением: фаза диагностики; confirmatory-блок
    (+13100) ПОКА не законен (нечего сверять — гейт не может проверить несуществующее;
    незаконность confirmatory несёт шаг создания addendum + дисциплина seed-блоков
    MARFA_S2F_BLOCK=diag|conf в замороженном тест-коде).
  * addendum присутствует -> каждый pinned sha256/значение пересчитывается по живому дереву;
    расхождение -> rc=1 ПО ИМЕНИ (класс дрейфа, как patch_receipts).
  * addendum битый (не JSON / нет обязательных полей / путь весов вне results/realdata/) -> rc=1
    (битый замок — красный замок).

Формат addendum (docs/prereg/PREREG-REALDATA-001-rev1-addendum.json):
  {"readout_code_sha256": "<sha256 tools/s2f_readout.py>",
   "grain_code_sha256":  "<sha256 tools/s2f_grain.py>",
   "weights_file": "results/realdata/<file>.json", "weights_sha256": "<sha256>",
   "g_generation_time": <float > 0>,
   "diagnostic_block": "+13000 K=3", "confirmatory_block": "+13100 K=5",
   "frozen_cycle": <int>}

Граница честности: g — величина, измеренная на диагностических прогонах; по дереву она НЕ
пересчитывается. Прибор проверяет её наличие/положительность и совпадение меток блоков с rev1 §6,
а не правильность самого измерения (это проверяет FINDING диагностики).

Запуск: python3 checks/readout_lock.py            # гейт (preflight)
        python3 checks/readout_lock.py --selftest # обе стороны на tmp-дереве
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ADDENDUM_REL = "docs/prereg/PREREG-REALDATA-001-rev1-addendum.json"
REQUIRED_FIELDS = (
    "readout_code_sha256", "grain_code_sha256", "weights_file", "weights_sha256",
    "g_generation_time", "diagnostic_block", "confirmatory_block", "frozen_cycle",
)
# rev1 §6 seed_rule (frozen): diagnostic +13000 (K=3) -> readout-lock addendum -> confirmatory
# +13100 (K=5), no refit, no formula edits.
BLOCK_DIAG = "+13000 K=3"
BLOCK_CONF = "+13100 K=5"
WEIGHTS_RE = re.compile(r"^results/realdata/[^/]+\.json$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(root: pathlib.Path) -> tuple[list[str], list[str]]:
    """(errors, info). Addendum absent -> no errors, explicit diagnostic-phase info."""
    errors: list[str] = []
    info: list[str] = []
    addendum = root / ADDENDUM_REL
    if not addendum.is_file():
        info.append(
            "readout_lock: addendum absent (%s) — diagnostic phase; confirmatory block %s "
            "is NOT lawful yet (nothing frozen to verify; the gate cannot check what does not "
            "exist). Lawful only after the addendum commit." % (ADDENDUM_REL, BLOCK_CONF)
        )
        return errors, info
    try:
        raw = json.loads(addendum.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        return ["readout_lock: addendum unreadable/broken JSON: %s" % e], info
    if not isinstance(raw, dict):
        return ["readout_lock: addendum is not a JSON object"], info
    for field in REQUIRED_FIELDS:
        if field not in raw:
            errors.append("readout_lock: addendum missing required field %r" % field)
    if errors:
        return errors, info
    for field in ("readout_code_sha256", "grain_code_sha256", "weights_sha256"):
        if not (isinstance(raw[field], str) and SHA_RE.match(raw[field])):
            errors.append("readout_lock: field %r is not a sha256 hex" % field)
    if errors:
        return errors, info
    # code hashes vs live tree
    for field, rel in (("readout_code_sha256", "tools/s2f_readout.py"),
                       ("grain_code_sha256", "tools/s2f_grain.py")):
        p = root / rel
        if not p.is_file():
            errors.append("readout_lock: %s missing (pinned by %s)" % (rel, field))
        elif sha256_file(p) != raw[field]:
            errors.append("readout_lock: DRIFT %s — live sha256 != addendum %s" % (rel, field))
    # weights file: fail-closed path (must live in the registered realdata class) + sha
    wf = raw["weights_file"]
    if not (isinstance(wf, str) and WEIGHTS_RE.match(wf)):
        errors.append("readout_lock: weights_file %r outside results/realdata/*.json (fail-closed)" % (wf,))
    else:
        wp = root / wf
        if not wp.is_file():
            errors.append("readout_lock: weights file %s missing" % wf)
        elif sha256_file(wp) != raw["weights_sha256"]:
            errors.append("readout_lock: DRIFT %s — live sha256 != addendum weights_sha256" % wf)
    # g: measured on diagnostic runs; verified for presence/positivity only (honest boundary)
    g = raw["g_generation_time"]
    if not (isinstance(g, (int, float)) and not isinstance(g, bool) and g > 0):
        errors.append("readout_lock: g_generation_time must be a positive number, got %r" % (g,))
    # block labels must match rev1 §6 exactly
    if raw["diagnostic_block"] != BLOCK_DIAG:
        errors.append("readout_lock: diagnostic_block %r != rev1 %r" % (raw["diagnostic_block"], BLOCK_DIAG))
    if raw["confirmatory_block"] != BLOCK_CONF:
        errors.append("readout_lock: confirmatory_block %r != rev1 %r" % (raw["confirmatory_block"], BLOCK_CONF))
    fc = raw["frozen_cycle"]
    if not (isinstance(fc, int) and not isinstance(fc, bool) and fc > 0):
        errors.append("readout_lock: frozen_cycle must be a positive int, got %r" % (fc,))
    if not errors:
        info.append(
            "readout_lock OK: code+weights sha256 match addendum (cycle %s), g=%s, blocks %s -> %s"
            % (fc, g, raw["diagnostic_block"], raw["confirmatory_block"])
        )
    return errors, info


def selftest() -> int:
    import tempfile
    fails: list[str] = []

    def check(name: str, cond: bool) -> None:
        if not cond:
            fails.append(name)

    with tempfile.TemporaryDirectory(prefix="readout-lock-") as td:
        root = pathlib.Path(td)
        (root / "tools").mkdir()
        (root / "docs/prereg").mkdir(parents=True)
        (root / "results/realdata").mkdir(parents=True)
        (root / "tools/s2f_readout.py").write_text("# readout v1\n", encoding="utf-8")
        (root / "tools/s2f_grain.py").write_text("# grain v1\n", encoding="utf-8")
        (root / "results/realdata/w.json").write_text("{}\n", encoding="utf-8")
        good = {
            "readout_code_sha256": sha256_file(root / "tools/s2f_readout.py"),
            "grain_code_sha256": sha256_file(root / "tools/s2f_grain.py"),
            "weights_file": "results/realdata/w.json",
            "weights_sha256": sha256_file(root / "results/realdata/w.json"),
            "g_generation_time": 12.5,
            "diagnostic_block": BLOCK_DIAG,
            "confirmatory_block": BLOCK_CONF,
            "frozen_cycle": 1428,
        }
        ap = root / ADDENDUM_REL

        # 1. addendum absent -> green with explicit diagnostic-phase message
        errs, info = verify(root)
        check("absent_not_green", errs == [] and any("NOT lawful" in m for m in info))

        # 2. matching addendum -> green
        ap.write_text(json.dumps(good), encoding="utf-8")
        errs, info = verify(root)
        check("match_not_green", errs == [] and any("OK" in m for m in info))

        # 3. readout code drift -> red by name
        bad = dict(good); bad["readout_code_sha256"] = "0" * 64
        ap.write_text(json.dumps(bad), encoding="utf-8")
        errs, _ = verify(root)
        check("code_drift_not_red", any("DRIFT tools/s2f_readout.py" in e for e in errs))

        # 4. weights drift -> red
        bad = dict(good); bad["weights_sha256"] = "0" * 64
        ap.write_text(json.dumps(bad), encoding="utf-8")
        errs, _ = verify(root)
        check("weights_drift_not_red", any("DRIFT results/realdata/w.json" in e for e in errs))

        # 5. broken JSON -> red
        ap.write_text("{not json", encoding="utf-8")
        errs, _ = verify(root)
        check("broken_json_not_red", any("broken JSON" in e for e in errs))

        # 6. wrong block labels -> red
        bad = dict(good); bad["confirmatory_block"] = "+13100 K=3"
        ap.write_text(json.dumps(bad), encoding="utf-8")
        errs, _ = verify(root)
        check("block_label_not_red", any("confirmatory_block" in e for e in errs))

        # 7. weights path outside realdata -> red (fail-closed)
        bad = dict(good); bad["weights_file"] = "results/EXP-X/w.json"
        ap.write_text(json.dumps(bad), encoding="utf-8")
        errs, _ = verify(root)
        check("path_escape_not_red", any("fail-closed" in e for e in errs))

        # 8. missing required field -> red
        bad = dict(good); del bad["g_generation_time"]
        ap.write_text(json.dumps(bad), encoding="utf-8")
        errs, _ = verify(root)
        check("missing_field_not_red", any("g_generation_time" in e for e in errs))

        # 9. g not positive -> red
        bad = dict(good); bad["g_generation_time"] = 0
        ap.write_text(json.dumps(bad), encoding="utf-8")
        errs, _ = verify(root)
        check("bad_g_not_red", any("g_generation_time" in e for e in errs))

    if fails:
        for f in fails:
            print("FAIL", f)
        print("readout_lock selftest: %d failures" % len(fails))
        return 1
    print("readout_lock selftest: green (9 cases: absent/match/code-drift/weights-drift/broken-json/block-label/path-escape/missing-field/bad-g)")
    return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    errors, info = verify(ROOT)
    for m in info:
        print(m)
    for e in errors:
        print("READLOCK_RED:", e)
    if errors:
        print("readout_lock: КРАСНОЕ — %d расхождений" % len(errors))
        return 1
    print("readout_lock: зелено")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
