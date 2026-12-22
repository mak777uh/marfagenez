"""Двусторонняя проверка check_anchors.py: зелёный прогон и подложенные дефекты.

Правило проекта: проверка, которая не краснеет на подложенном дефекте, ничего
не проверяет. Здесь каждый инвариант ломается по одному, и чекер обязан
вернуть код 1. Мутации делаются над КОПИЕЙ артефакта в /tmp — замороженные
design.json не трогаются вообще (для C8 подменяется записанный sha256, а не
сам файл: код проверки тот же, риск нулевой).

Usage:
    python3 literature/anchors/two_sided_test.py
"""

from __future__ import annotations

import copy
import json
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
CHECK = HERE / "check_anchors.py"
ART = HERE / "CW-anchors.json"


def run(path: pathlib.Path) -> int:
    return subprocess.run([sys.executable, str(CHECK), str(path)], capture_output=True).returncode


def anchor(art: dict, aid: str) -> dict:
    for a in art["anchors"]:
        if a["anchor_id"] == aid:
            return a
    raise KeyError(aid)


def mutations(art: dict):
    yield "C3/C4: verified без цитаты", lambda a: anchor(a, "A-CWLIN-01").__setitem__("quote_status", "verified")
    yield "C5: high при identifier_resolved=false", lambda a: anchor(a, "A-CWLIN-03").__setitem__("confidence", "high")
    yield "C8: чужой sha256 дизайна", lambda a: a["scope"]["design_sha256"].__setitem__("docs/designs/EXP-CWLIN-F1.json", "0" * 64)
    yield "C9: счётчик verified подкручен", lambda a: a["counters"].__setitem__("entries_quote_verified", 3)
    yield "C10: текст ссылки пересказан", lambda a: anchor(a, "A-CWLIN-02").__setitem__("design_ref_text", "Фаркас, 1902, про неравенства")
    yield "C7: not_a_reference с resolved_work", lambda a: anchor(a, "A-CWREP-02").__setitem__("resolved_work", {"title": "x"})
    yield "C6: misattributed без подстановки", lambda a: anchor(a, "A-CWLIN-03").__setitem__("claim_supported_by", None)
    yield "C2: статус без обоснования", lambda a: anchor(a, "A-CWLIN-01")["statuses"]["quote_verified"].__setitem__("how", "  ")


def main() -> int:
    art = json.loads(ART.read_text(encoding="utf-8"))

    green = run(ART)
    print("зелёный прогон: exit=" + str(green) + (" (ожидалось 0)" if green == 0 else " — НЕ 0, тест бесполезен"))

    bad = 0
    with tempfile.TemporaryDirectory() as td:
        for name, mutate in mutations(art):
            broken = copy.deepcopy(art)
            mutate(broken)
            path = pathlib.Path(td) / "broken.json"
            path.write_text(json.dumps(broken, ensure_ascii=False), encoding="utf-8")
            code = run(path)
            ok = code != 0
            bad += 0 if ok else 1
            print(("КРАСНО как надо  " if ok else "ПРОПУЩЕНО (дефект не поймали)  ") + name + "  exit=" + str(code))

    if green != 0 or bad:
        print("ИТОГ: двусторонняя проверка НЕ пройдена")
        return 1
    print("ИТОГ: зелёный зелёный, все дефекты покраснели")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
