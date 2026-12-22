"""Двусторонняя проверка артефакта D-Q7: и правило цитат, и сама метрика.

Правило проекта: проверка, которая не краснеет на подложенном дефекте, ничего не
проверяет. Здесь две стороны на двух уровнях.

Уровень A — check_anchors.py. Каждый инвариант ломается по одному на КОПИИ
артефакта в /tmp; чекер обязан вернуть код 1. Мутации взяты из списка
adversarial-тестов docs/LIT-CANON.md §4: удалённое отрицание, цитата из другой
статьи при верном DOI, неверный локатор/подпись, подкрученный счётчик.

Уровень B — сама метрика tools/experiment_metrics.py. Здесь проверяется, что
нога не тавтологична: она растёт от артефакта и падает обратно, когда артефакта
нет или в нём не verified. Файл артефакта на время подменяется и всегда
восстанавливается в finally.

Отдельный результат уровня B, который надо знать: b2 показывает, что метрика
САМА заявку не проверяет — подложенный артефакт с verified без цитат даёт ей
8 бандлов. Ловит это только чекер. Это и есть причина, по которой чекер обязан
стоять в воротах, а не запускаться вручную.

Usage:
    python3 literature/anchors/two_sided_legs.py
"""

from __future__ import annotations

import copy
import json
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CHECK = HERE / "check_anchors.py"
ART = HERE / "DQ7-anchors.json"
METRIC = ROOT / "tools" / "experiment_metrics.py"
KEYS = ("legs_literature_anchor", "legs_literature_anchor_unverified", "legs_literature_anchor_unchecked")


def run_check(path: pathlib.Path) -> int:
    return subprocess.run([sys.executable, str(CHECK), str(path)], capture_output=True).returncode


def metric() -> dict:
    out = subprocess.run([sys.executable, str(METRIC)], cwd=str(ROOT), capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError("метрика упала: " + out.stderr[-400:])
    doc = json.loads(out.stdout)
    return {k: doc[k] for k in KEYS}


def anchor(art: dict, aid: str) -> dict:
    for a in art["anchors"]:
        if a["anchor_id"] == aid:
            return a
    raise KeyError(aid)


def mutations(art: dict):
    def drop_quotes(a):
        anchor(a, "A-DQ7L-01")["quotes"] = []

    def drop_negation(a):
        quotes = anchor(a, "A-DQ7L-01")["quotes"]
        quotes[1] = quotes[1].replace("never attains", "attains")

    def other_paper(a):
        anchor(a, "A-DQ7L-01")["quotes"][0] = anchor(a, "A-DQ7L-02")["quotes"][0]

    def bad_sha(a):
        anchor(a, "A-DQ7L-01")["source_artifact_sha256"] = "0" * 64

    def no_source(a):
        anchor(a, "A-DQ7L-01")["source_artifact"] = "papers/no-such-file.xml"

    def no_artifact_field(a):
        anchor(a, "A-DQ7L-01").pop("source_artifact")

    def absent_term_present(a):
        anchor(a, "A-DQ7L-02")["source_absent_terms"].append("autopoiesis")

    def counted_lie(a):
        a["counters"]["entries_quote_verified"] = 20

    def paraphrased_ref(a):
        anchor(a, "A-DQ7R-01")["design_ref_text"] = "Chao 2010, порог"

    def high_without_id(a):
        anchor(a, "A-DQ7S-01")["statuses"]["identifier_resolved"]["ok"] = False

    def frozen_design(a):
        key = a["scope"]["design_sha256"].popitem()[0]
        a["scope"]["design_sha256"][key] = "0" * 64

    yield "C3/C4: verified без цитат", drop_quotes
    yield "C11: из цитаты удалено отрицание (never attains -> attains)", drop_negation
    yield "C11: цитата из другой статьи при верном DOI", other_paper
    yield "C11: чужой sha256 источника", bad_sha
    yield "C11: источник не существует", no_source
    yield "C12: verified без source_artifact", no_artifact_field
    yield "C13: термин объявлен отсутствующим, но найден", absent_term_present
    yield "C9: счётчик verified подкручен", counted_lie
    yield "C10: текст ссылки пересказан", paraphrased_ref
    yield "C5: high при identifier_resolved=false", high_without_id
    def second_copy(a):
        anchor(a, "A-DQ7L-01")["other_artifacts"][0]["sha256"] = "0" * 64

    yield "C11: чужой sha256 второго (издательского) артефакта", second_copy
    yield "C8: чужой sha256 дизайна", frozen_design


def main() -> int:
    art = json.loads(ART.read_text(encoding="utf-8"))
    bad = 0

    print("=== Уровень A: правило цитат (check_anchors.py) ===")
    green = run_check(ART)
    print("зелёный прогон: exit=" + str(green) + ("" if green == 0 else " — НЕ 0, тест бесполезен"))
    bad += 0 if green == 0 else 1

    with tempfile.TemporaryDirectory() as td:
        path = pathlib.Path(td) / "broken.json"
        for name, mutate in mutations(art):
            broken = copy.deepcopy(art)
            mutate(broken)
            path.write_text(json.dumps(broken, ensure_ascii=False), encoding="utf-8")
            code = run_check(path)
            ok = code != 0
            bad += 0 if ok else 1
            print(("КРАСНО как надо  " if ok else "ПРОПУЩЕНО (дефект не поймали)  ") + name + "  exit=" + str(code))

    print("")
    print("=== Уровень B: нога в метрике ===")
    keep = ART.read_bytes()
    try:
        now = metric()
        print("b0 артефакт на месте:      " + str(now))
        expect = {"legs_literature_anchor": 8, "legs_literature_anchor_unverified": 1, "legs_literature_anchor_unchecked": 0}
        ok = now == expect
        bad += 0 if ok else 1
        print(("СОШЛОСЬ  " if ok else "РАСХОЖДЕНИЕ с ожиданием " + str(expect)))

        ART.unlink()
        gone = metric()
        print("b1 артефакта нет:          " + str(gone))
        ok = gone == {"legs_literature_anchor": 1, "legs_literature_anchor_unverified": 1, "legs_literature_anchor_unchecked": 7}
        bad += 0 if ok else 1
        print(("СОШЛОСЬ: без артефакта нога возвращается к 1/1/7  " if ok else "РАСХОЖДЕНИЕ: нога не падает без артефакта"))

        lying = copy.deepcopy(art)
        for a in lying["anchors"]:
            a["quotes"] = []
        ART.write_text(json.dumps(lying, ensure_ascii=False), encoding="utf-8")
        lie_metric = metric()
        lie_check = run_check(ART)
        print("b2 verified без цитат:     " + str(lie_metric) + ", чекер exit=" + str(lie_check))
        ok = lie_metric["legs_literature_anchor"] == 8 and lie_check == 1
        bad += 0 if ok else 1
        print(("СОШЛОСЬ: метрику заявка обманывает, чекер ловит  " if ok else "РАСХОЖДЕНИЕ: чекер не поймал заявку без цитат"))

        part = copy.deepcopy(art)
        for a in part["anchors"]:
            if a["design"] == "docs/designs/EXP-DQ7L-F1.json":
                a["quote_status"] = "unresolved"
        ART.write_text(json.dumps(part, ensure_ascii=False), encoding="utf-8")
        half = metric()
        print("b3 один дизайн unresolved: " + str(half))
        ok = half == {"legs_literature_anchor": 7, "legs_literature_anchor_unverified": 2, "legs_literature_anchor_unchecked": 0}
        bad += 0 if ok else 1
        print(("СОШЛОСЬ: нога считается по дизайнам, а не одним рубильником  " if ok else "РАСХОЖДЕНИЕ: состояние не позаписное"))
    finally:
        ART.write_bytes(keep)
        print("артефакт восстановлен: " + str(json.loads(ART.read_text(encoding="utf-8"))["artifact"]))

    if bad:
        print("ИТОГ: двусторонняя проверка НЕ пройдена, провалов " + str(bad))
        return 1
    print("ИТОГ: зелёное зелено, все дефекты покраснели на обоих уровнях")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
