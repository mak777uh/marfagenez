#!/usr/bin/env python3
"""checks/gate_sec_nonflaky.py — секция гейта не имеет права не мочь провалиться.

ЗАЧЕМ (P-137). Две секции `run.sh` считали код возврата и выбрасывали его:
`do_litstatus` заканчивался `return 0` после `rc=$?`, а `do_accepted` вызывал
`python3 tools/lean_batch.py --selftest >/dev/null 2>&1 && echo "ok"` **без** ветки
`else`, поэтому падение selftest'а не меняло вердикт. Обе выглядели проверками и
проверками не были: провалиться не могли. Тот же класс, что `insensitive_by_construction`
у `division_threshold` — прибор не различает «сно» и «сломано».

ПРАВИЛА (статический разбор `run.sh`, без исполнения):

  S1  если внутри функции `do_*` присваивается `rc=` (значит код возврата кого-то
      интересует), последний `return` этой функции не может быть голым `return 0`;
  S2  строка вызова `python3 … --selftest …` с `&& echo` обязана иметь `||` на той же
      строке — иначе провал не меняет ничего;
  S3  секция, объявленная информационной (`ИНФОРМАЦИОННО`), обязана иметь потолок долга
      (`*_CEILING` или сравнение числа) — иначе «долг» бессрочен и никогда не краснеет.

ЧЕГО НЕ ДЕЛАЕТСЯ: не проверяется смысл секции и не исполняется `run.sh` — только то,
что противоречие «считаю rc — возвращаю 0» невозможно в тексте. Исполнение проверяет
сам гейт: каждая секция обязана краснеть на подложенном дефекте (это `--selftest`
соответствующих чекеров).
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
RUN_SH = REPO / "run.sh"

FUNC_RE = re.compile(r"^(do_[A-Za-z0-9_]+)\(\) \{")
SELFTEST_AND_RE = re.compile(r"python3\s+\S+.*--selftest[^\n]*&&[^\n]*echo")
CEILING_RE = re.compile(r"CEILING|-le |<=|потолк")


def section_bodies(text: str) -> list[tuple[str, int, list[str]]]:
    """Функции run.sh: (имя, строка начала, строки тела)."""
    lines = text.split("\n")
    out = []
    i = 0
    while i < len(lines):
        m = FUNC_RE.match(lines[i])
        if m:
            body = []
            j = i + 1
            while j < len(lines) and lines[j] != "}":
                body.append(lines[j])
                j += 1
            out.append((m.group(1), i + 1, body))
            i = j
        i += 1
    return out


def check_text(text: str) -> list[str]:
    problem: list[str] = []

    for name, start, body in section_bodies(text):
        assigns_rc = any(re.search(r"\brc\w*=", line) for line in body)
        # Секция может вернуть 0 в конце, если путь провала возвращает rc/1 раньше.
        # Значит проверяем не «последний return», а «есть ли вообще путь провала».
        can_fail = any(re.search(r"return\s+\"?\$?rc\w*\"?\s*$|return\s+\"?\$?rc\w*\"?\b|return\s+1\b",
                            line) for line in body)
        if assigns_rc and not can_fail:
            problem.append(
                f"S1 {name} (строка {start}): считает rc, но заканчивается `return 0` — "
                f"секция не может провалиться")
        informational = any("ИНФОРМАЦИОННО" in line for line in body)
        if informational and not any(CEILING_RE.search(line) for line in body):
            problem.append(
                f"S3 {name} (строка {start}): объявлена информационной без потолка долга — "
                f"«не регресс» на слово")

    for idx, line in enumerate(text.split("\n"), 1):
        if SELFTEST_AND_RE.search(line) and "||" not in line:
            problem.append(
                f"S2 строка {idx}: `--selftest … && echo` без `||` — падение ничего не меняет: "
                f"{line.strip()[:90]}")
    return problem


def selftest() -> int:
    good = """do_thing() {
  local out rc=0
  python3 checks/thing.py >"$out" 2>&1 || rc=$?
  if [ "$rc" -ne 0 ]; then
    local debt
    debt=$(grep -oE "high=[0-9]+" "$out" | head -1)
    if [ -n "$debt" ] && [ "$debt" -le "${THING_CEILING:-10}" ]; then
      echo "    ИНФОРМАЦИОННО: долг $debt"
      return 0
    fi
    return $rc
  fi
  return 0
}
"""
    bad_s1 = """do_thing() {
  local out rc=0
  python3 checks/thing.py >"$out" 2>&1 || rc=$?
  grep -E "^x" "$out"
  return 0
}
"""
    bad_s2 = '  python3 tools/x.py --selftest >/dev/null 2>&1 && echo "    ok x"\n'
    bad_s3 = """do_thing() {
  echo "    ИНФОРМАЦИОННО: нарушения есть"
  rc=0
  return $rc
}
"""
    cases = [
        ("честная секция с потолком", good, 0),
        ("S1: считает rc и возвращает 0", bad_s1, 1),
        ("S2: selftest && echo без ||", bad_s2, 1),
        ("S3: информационная без потолка", bad_s3, 1),
    ]
    failed = 0
    for name, text, want in cases:
        found = check_text(text)
        red = 1 if found else 0
        ok = red == want
        failed += 0 if ok else 1
        print(f"  {'ok  ' if ok else 'FAIL'} {name}: {'красный' if red else 'молчит'}"
              + ("" if ok else f" (ждали {'красный' if want else 'молчит'})"))
        if found and want:
            print(f"        {found[0][:100]}")
    print(f"selftest: ok {len(cases) - failed}, failed {failed}")
    return 0 if failed == 0 else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", default=str(RUN_SH))
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    path = pathlib.Path(args.file)
    if not path.exists():
        print(f"нет файла {path}")
        return 2
    problems = check_text(path.read_text(encoding="utf-8"))
    if not args.quiet:
        for line in problems:
            print(f"WRONG {line}")
        print(f"секции гейта: {len(section_bodies(path.read_text(encoding='utf-8')))}; "
              f"непроваливаемых — {len(problems)}")
        print("ГЕЙТ ЧЕСТЕН: каждая секция, считающая rc, может провалиться"
              if not problems else "ГЕЙТ НЕЧЕСТЕН: есть секции, которые не могут провалиться")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
