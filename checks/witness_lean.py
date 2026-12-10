#!/usr/bin/env python3
"""checks/witness_lean.py — Lean-файл свидетеля из §3 не отстал от замера и не вырожден.

## Зачем

`laws/Medium/WitnessFlux.lean` доказан (`decide`) и воспроизводим: его печатает
`tools/gen_witness_lean.py` из того же замера, что и прибор
`checks/closed_raf_organization.py` (`explicit_flux`). Но между «печатает» и «лежит в дереве» нет
ничего: файл можно поправить руками, а замер — уехать, и Lean продолжит собирать `decide` над
СТАРЫМИ числами. Тогда «свидетель сверен» превращается в «когда-то был сверен».

Первая версия этого чека (цикл 1185) держала файл ↔ генератор и была на этом поймана: аудит
`sceptic` подкрутил САМ генератор (он и есть источник ожидания) и получил зелено, включая
`--build`; отдельно прошли закомментированная теорема (проверка была подстрокой), `allPos := true`
и строки матрицы длиной 1 при векторе из 8. Отсюда четыре вещи, каждая со своей пробой:

1. **дрейф**: текст файла совпадает с тем, что печатает генератор СЕЙЧАС;
2. **форма и состав**: объявления ищутся с начала строки (`^theorem …`), поэтому закомментированное
   не считается; `allPos` обязан быть рекурсивным, а не константой; у каждой строки `S` длина равна
   длине `v` — иначе `decide` доказывает пустоту, и файл соберётся;
3. **связь с ЗАМЕРОМ, а не с генератором**: вектор `v` сверяется с `explicit_flux` напрямую, поэтому
   подкрученный генератор краснеет даже после перегенерации файла;
4. **сборка** (`--build`): `lake build Medium.WitnessFlux` в `laws/` даёт rc=0. Без `lake` — `SKIP`
   (rc=3), а не зелёное: «не проверяли» и «проверили» — разные вещи.

## Использование

    python3 checks/witness_lean.py            # дрейф + форма + замер (дешёво, для preflight)
    python3 checks/witness_lean.py --build    # плюс сборка модуля (минуты на холодном кэше)
    python3 checks/witness_lean.py --selftest # без Lean

## Границы

Формализована арифметика свидетеля, а не построение (`docs/FINDING-2036.md` §6): порядок `r_1 … r_k`,
сборка `S` и общая лемма о первом ненулевом элементе остаются в питоне. Здесь сверяются ЛИТЕРАЛЫ и
форма, а не доказательство леммы. Испорченный замер этот чек не ловит, если файл перегенерирован
вместе с ним: за это отвечает храповик `lab/closed-raf-baseline.json` у
`checks/closed_raf_organization.py`. Сборка в дневной preflight не стоит — её делает шаг
`run.sh lean` (`tools/lean_changed.sh` собирает изменённые модули).
"""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
LEAN_FILE = ROOT / "laws/Medium/WitnessFlux.lean"
MEDIUM_ROOT = ROOT / "laws/Medium.lean"
GENERATOR = ROOT / "tools/gen_witness_lean.py"

#: Объявления ищутся С НАЧАЛА СТРОКИ: подстрока считала бы за теорему `-- theorem …`.
REQUIRED_RE = {
    "namespace Medium": r"(?m)^namespace Medium\s*$",
    "def dot": r"(?m)^def dot\b",
    "def geoVec": r"(?m)^def geoVec\b",
    "def allPos": r"(?m)^def allPos\b",
    "theorem paperS3_witness_pos": (
        r"(?m)^theorem paperS3_witness_pos : allPos paperS3V paperS3Rows = true := by (?:decide|native_decide)\s*$"
    ),
    "theorem unionNet_witness_pos": (
        r"(?m)^theorem unionNet_witness_pos : allPos unionNetV unionNetRows = true := by (?:decide|native_decide)\s*$"
    ),
    "theorem paperS3V_is_geoVec": (
        r"(?m)^theorem paperS3V_is_geoVec : geoVec \d+ \d+ = paperS3V := by (?:decide|native_decide)\s*$"
    ),
    "theorem unionNetV_is_geoVec": (
        r"(?m)^theorem unionNetV_is_geoVec : geoVec \d+ \d+ = unionNetV := by (?:decide|native_decide)\s*$"
    ),
}

#: `allPos` считается проверенным, только если он рекурсивен: `def allPos := true` собирается и
#: «доказывает» что угодно.
ALLPOS_CASES = (
    r"(?m)^\s*\|\s*_, \[\]\s*=>\s*true\s*$",
    r"(?m)^\s*\|\s*v, row :: rows\s*=>\s*\(0 < dot row v\)\s*&&\s*allPos v rows\s*$",
)

#: Наборы, на которых стоит свидетель: (метка, атрибут сети, порядок `R'`).
WITNESS_SETS = (
    ("paperS3", "PAPER_S3", ["r1", "r2"]),
    ("unionNet", "UNIONNET", ["uni1", "uni2"]),
)

_MEASURED: dict[str, list[int]] | None = None


def _load(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"не открывается: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def render() -> str:
    """Текст, который печатает генератор прямо сейчас (импортом, а не копией логики)."""
    return _load("gen_witness_lean", GENERATOR).render()


def measured_vectors() -> dict[str, list[int]]:
    """Векторы `v` из живого ЗАМЕРА (`explicit_flux`), не из генератора.

    Это и есть ответ на дыру «гейт держит файл ↔ генератор»: если генератор подкручен и файл
    перегенерирован, литералы в Lean разойдутся с замером, и проверка покраснеет.
    """
    global _MEASURED
    if _MEASURED is not None:
        return _MEASURED
    sys.path.insert(0, str(ROOT / "checks"))
    cro = _load("closed_raf_organization", ROOT / "checks/closed_raf_organization.py")
    org = _load("organization", ROOT / "checks/organization.py")
    out: dict[str, list[int]] = {}
    for label, attr, names in WITNESS_SETS:
        net = getattr(org, attr) if attr == "UNIONNET" else getattr(cro, attr)
        got = cro.explicit_flux(net, names)
        if got is None or not got.get("ok"):
            raise RuntimeError(f"свидетель не строится для {label}/{names}: {got}")
        out[label] = list(got["v"])
    _MEASURED = out
    return out


def _span(text: str, marker: str) -> str | None:
    at = text.find(marker)
    if at < 0:
        return None
    end = text.find("\n\n", at)
    return text[at:] if end < 0 else text[at:end]


def parse_vector(text: str, label: str) -> list[int] | None:
    span = _span(text, f"def {label}V")
    if span is None:
        return None
    m = re.search(r"\[([^\[\]]*)\]", span)
    if m is None:
        return None
    return [int(x) for x in re.findall(r"-?\d+", m.group(1))]


def parse_rows(text: str, label: str) -> list[list[int]] | None:
    span = _span(text, f"def {label}Rows")
    if span is None:
        return None
    rows = [[int(x) for x in re.findall(r"-?\d+", m.group(1))]
            for m in re.finditer(r"\[([^\[\]]*)\]", span)]
    return rows or None


def lake_path() -> str | None:
    found = shutil.which("lake")
    if found:
        return found
    for cand in ("/root/.elan/bin/lake", pathlib.Path.home() / ".elan/bin/lake"):
        if pathlib.Path(cand).exists():
            return str(cand)
    return None


def build() -> tuple[int, str]:
    lake = lake_path()
    if lake is None:
        return 3, "N/A: lake не найден (elan toolchain) — сборка не проверена"
    res = subprocess.run([lake, "build", "Medium.WitnessFlux"], cwd=ROOT / "laws",
                         capture_output=True, text=True, timeout=1800)
    tail = (res.stdout + res.stderr).strip().splitlines()[-3:]
    return (0 if res.returncode == 0 else 1), " | ".join(tail)


def check(text: str, do_build: bool) -> list[str]:
    problems: list[str] = []
    if not LEAN_FILE.exists():
        problems.append(f"нет файла {LEAN_FILE.relative_to(ROOT)} — свидетель в Lean не перенесён")
        return problems

    # 1. дрейф против генератора
    if text != render():
        problems.append("файл разошёлся с замером: запусти python3 tools/gen_witness_lean.py "
                        "(иначе decide доказывает старые числа)")

    # 2. форма и состав
    for label, pattern in REQUIRED_RE.items():
        if not re.search(pattern, text):
            problems.append(f"в Lean-файле нет объявления «{label}» — состав доказательства изменился")
    for bad in ("sorry", "admit"):
        if re.search(rf"\b{bad}\b", text):
            problems.append(f"в Lean-файле есть «{bad}» — доказательство не закрыто")
    for i, case in enumerate(ALLPOS_CASES, start=1):
        if not re.search(case, text):
            problems.append(f"`allPos` вырожден: нет ветки {i} — `decide` доказывает пустоту")

    # 3. связь с замером: литералы против explicit_flux, а не против генератора
    try:
        measured = measured_vectors()
    except Exception as err:  # noqa: BLE001 — замер не собрался, это красное, а не зелёное
        problems.append(f"замер не собрался, сверять не с чем: {err}")
        measured = {}
    for label, _attr, _names in WITNESS_SETS:
        vec = parse_vector(text, label)
        rows = parse_rows(text, label)
        if vec is None or rows is None:
            problems.append(f"{label}: не разобрать `{label}Rows`/`{label}V` — сверка с замером невозможна")
            continue
        near = measured.get(label)
        if near is not None and vec != near:
            problems.append(f"{label}: вектор {vec} не совпадает с замером {near} — "
                            f"файл держит не замер, а перепечатку")
        bad_rows = [i for i, r in enumerate(rows) if len(r) != len(vec)]
        if bad_rows:
            problems.append(f"{label}: строки {bad_rows} длиной не {len(vec)} при векторе из {len(vec)} — "
                            f"`dot` обрывается на коротком списке, и `decide` доказывает пустоту")

    # 4. импорт: без него модуль вне сборки
    try:
        medium = MEDIUM_ROOT.read_text(encoding="utf-8")
    except OSError as err:
        problems.append(f"не читается laws/Medium.lean ({err}) — импорт не проверен, значит не доказан")
        medium = ""
    if "import Medium.WitnessFlux" not in medium:
        problems.append("модуль не импортирован из laws/Medium.lean — он вне сборки (reach_scope)")

    # 5. сборка — только по требованию
    if do_build:
        rc, note = build()
        if rc == 3:
            problems.append(note)
        elif rc != 0:
            problems.append(f"сборка Medium.WitnessFlux не прошла: {note}")
    return problems


def selftest() -> int:
    bad = 0
    text = LEAN_FILE.read_text(encoding="utf-8")

    def expect(name: str, mutated: str, needle: str) -> None:
        nonlocal bad
        got = check(mutated, do_build=False)
        if not any(needle in p for p in got):
            print(f"{name} FAIL: не покраснело ожидаемым ({needle}); получено: {got}")
            bad += 1
        else:
            print(f"{name} ok")

    if check(text, do_build=False):
        print("S1 FAIL: чистый файл дал замечания:", check(text, do_build=False))
        bad += 1
    else:
        print("S1 ok: чистый файл зелёный")

    expect("S2 дрейф", text + "\n-- правка\n", "разошёлся")
    expect("S3 пропавшая теорема",
           text.replace("theorem paperS3_witness_pos", "theorem paperS3_witness_renamed"),
           "paperS3_witness_pos")
    expect("S4 sorry", text.replace(":= by decide", ":= by sorry", 1), "sorry")
    expect("S5 закомментированная теорема",
           text.replace("theorem paperS3_witness_pos",
                        "-- theorem paperS3_witness_pos", 1),
           "paperS3_witness_pos")
    expect("S6 allPos-константа",
           text.replace("  | v, row :: rows => (0 < dot row v) && allPos v rows",
                        "  | _, _ => true", 1),
           "allPos")
    truncated = re.sub(r"(def paperS3Rows : List \(List Int\) :=\n  \[)([^\]]*)",
                       r"\1 1", text, count=1)
    expect("S7 усечённая строка", truncated, "длиной не")
    expect("S8 подменённое число",
           text.replace("[256, 128", "[255, 128", 1),
           "не совпадает с замером")

    print("WITNESS_LEAN_SELFTEST:", "OK" if bad == 0 else f"{bad} FAIL")
    return 0 if bad == 0 else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Lean-файл свидетеля: дрейф, форма, замер и сборка")
    ap.add_argument("--build", action="store_true", help="плюс lake build Medium.WitnessFlux")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    text = LEAN_FILE.read_text(encoding="utf-8") if LEAN_FILE.exists() else ""
    problems = check(text, do_build=args.build)
    for p in problems:
        print(f"WITNESS_LEAN_RED: {p}")
    if problems:
        return 1
    print("WITNESS_LEAN_GREEN: файл совпадает с замером, форма и состав на месте"
          f"{', сборка прошла' if args.build else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
