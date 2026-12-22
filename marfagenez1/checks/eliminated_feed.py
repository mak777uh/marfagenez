#!/usr/bin/env python3
"""checks/eliminated_feed.py — каждый отрицательный результат обязан попасть в docs/ELIMINATED.md.

Дефект (M-47, разбор docs/audit/2026-12-04-REPLACEMENT-METRIC-REVIEW.md §4):
docs/ELIMINATED.md существует, но ничто не требовало, чтобы новый отрицательный
результат туда попадал, — закрытая запись PROBLEMS со статусом ``fixed`` и
FINDING с вердиктом ``failed`` жили без якоря в «Отброшенном», связывала их
только дисциплина автора.

Правило (закрытый список, обе стороны):

    R1  запись-источник — файл FINDING-*.md, у которого ПЕРВЫЙ вердикт в тексте
        (поле «Статус»/«Вердикт»/«outcome») — ``failed``. Такой файл обязан иметь
        якорь в docs/ELIMINATED.md: упоминание своего id (``FINDING-NNN``) или
        полного имени файла без .md в тексте «Отброшенного», ЛИБО непустую
        причину в списке исключений EXCEPTIONS ниже.

        Почему правило узкое (замер 08.12.2026, 412 файлов FINDING). Подсчёт по
        любому слову ``failed`` давал 87 источников, из них с вердиктом failed —
        23, а остальные: цитаты чужой ошибки («… — failed, and each failed with a
        different error message»), находки с вердиктом ``passed`` и частичным
        ``failed`` (это ответ, а не отброшенная линия) и просто слово в прозе.
        Узкое правило даёт 51 источник — отброшенные линии, а не совпадения слов.

        Записи docs/PROBLEMS.md со статусом ``fixed`` в источники НЕ входят.
        Исправленный дефект — не отброшенная линия: «91 ``except → pass`` глушат
        ошибки» в «Отброшенном» значило бы, что мы отказались от этого как от
        линии исследования. Замер: таких записей 99, заякорено 10 — требование
        якоря для остальных 89 производило долг из ничего (176 «без якоря» было
        89 + 87, честных из них 33).
    R2  число записей без якоря заморожено константой MISSING_LIMIT:
        больше потолка — красное «стало хуже»; меньше — красное «потолок
        обязан опуститься» (потолок только вниз, как DEBT_LIMIT в
        gate_probes.py и STALE_LIMIT в problems_closure.py).
    R3  --selftest держит обе стороны: подложенный дефект красный, чистое
        состояние зелёное.

Коды возврата: 0 — зелено; 1 — красное; 3 — проверять нечего (нет
docs/PROBLEMS.md или docs/ELIMINATED.md).

Usage:
    python3 checks/eliminated_feed.py
    python3 checks/eliminated_feed.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
ELIMINATED = ROOT / "docs" / "ELIMINATED.md"
PROBLEMS = ROOT / "docs" / "PROBLEMS.md"

#: Заморожено при внедрении прибора: столько записей-источников живут без
#: якоря в docs/ELIMINATED.md. Потолок только вниз: накормил записи —
#: опусти и число, иначе прибор краснеет «потолок обязан опуститься».
#: 08.12.2026: правило сужено до вердикта файла (см. R1 в шапке) — потолок опущен
#: 176 -> 33 по замеру, а не по желанию. Дальше только вниз.
#: 08.12.2026: долг закрыт нарядом ANCHOR-33 — все 33 отброшенные линии заведены
#: в «Отброшенное» разделами 31–63, потолок опущен 33 -> 0. Новая отброшенная
#: линия без якоря теперь красная сразу, а не по достижении потолка.
MISSING_LIMIT = 0

#: Исключения: id записи -> непустая причина (запись сознательно не кормится
#: в «Отброшенное»). Пустая причина — красное.
EXCEPTIONS: dict[str, str] = {}

P_HEADER_RE = re.compile(r"^###\s+(P-\d+)\.", re.MULTILINE)
STATUS_FIXED_RE = re.compile(r"^- \*\*Статус:\*\*\s*fixed\b", re.MULTILINE)
FAILED_RE = re.compile(r"(?i)\bfailed\b")
ANCHOR_TOKEN_RE = re.compile(r"\b(P|FINDING)-(\d+)\b")


def parse_problems_fixed(text: str) -> dict[str, str]:
    """`P-NNN` -> заголовок, для записей docs/PROBLEMS.md со статусом fixed.

    Прeамбула (легенда формата до первой записи `### P-….`) не попадает:
    блоки режутся по заголовкам записей.
    """
    out: dict[str, str] = {}
    matches = list(P_HEADER_RE.finditer(text))
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block = text[match.start():end]
        if STATUS_FIXED_RE.search(block):
            out[match.group(1)] = block.splitlines()[0][:90]
    return out


#: Поля, где находка объявляет вердикт; берётся ПЕРВОЕ встреченное.
VERDICT_LABEL_RE = re.compile(r"(?i)\b(статус|вердикт|outcome)\b")
VERDICT_WORDS = ("failed", "passed", "void", "partial")


def first_verdict(text: str) -> str | None:
    """Первый вердикт находки (слово сразу после метки вердикта) или None.

    Именно первый: вердикт файла — одно слово. `failed` в цитате чужой ошибки или
    в разборе частного случая не делает находку отброшенной линией, иначе долг
    «Отброшенного» считался бы по совпадению слов (64 файла из 87 — ровно это).
    """
    for match in VERDICT_LABEL_RE.finditer(text):
        window = text[match.end():match.end() + 120].lower()
        hits = [(window.find(word), word) for word in VERDICT_WORDS if word in window]
        if hits:
            return min(hits)[1]
    return None


def collect_finding_failed(root: pathlib.Path) -> dict[str, str]:
    """`FINDING-*` (stem) -> путь, для файлов с первым вердиктом `failed`."""
    out: dict[str, str] = {}
    for path in sorted(root.rglob("FINDING-*.md")):
        if ".git" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if first_verdict(text) == "failed":
            out[path.stem] = str(path.relative_to(root))
    return out


def collect_anchors(elim_text: str) -> tuple[set[int], set[int]]:
    """Номера P- и FINDING-записей, упомянутые в docs/ELIMINATED.md."""
    p_nums: set[int] = set()
    f_nums: set[int] = set()
    for prefix, num in ANCHOR_TOKEN_RE.findall(elim_text):
        (p_nums if prefix == "P" else f_nums).add(int(num))
    return p_nums, f_nums


def is_fed(rid: str, p_nums: set[int], f_nums: set[int], elim_text: str) -> bool:
    if rid.startswith("P-"):
        return int(rid[2:]) in p_nums
    num = re.match(r"^FINDING-(\d+)", rid)
    if num:
        return int(num.group(1)) in f_nums
    return rid in elim_text


def judge(required: dict[str, str], p_nums: set[int], f_nums: set[int],
          elim_text: str, limit: int) -> tuple[list[str], list[str]]:
    """Возвращает (ошибки, список записей без якоря). Равенство потолку — зелено."""
    missing = [f"{rid}: {title}" for rid, title in sorted(required.items())
               if not is_fed(rid, p_nums, f_nums, elim_text)]
    errors: list[str] = []
    if len(missing) > limit:
        errors.append(f"записей без якоря {len(missing)} > потолка {limit} — "
                      f"стало хуже; накорми «Отброшенное» (упомяни id записи) "
                      f"или объяви исключение с непустой причиной")
    elif len(missing) < limit:
        errors.append(f"записей без якоря {len(missing)} < потолка {limit} — "
                      f"потолок обязан опуститься до {len(missing)}")
    return errors, missing


def collect_required(root: pathlib.Path) -> dict[str, str]:
    """Источники «Отброшенного»: находки с вердиктом failed (см. R1 в шапке).

    `parse_problems_fixed` остаётся в файле как чтение для справки и селфтеста, но
    в источники не входит: исправленный дефект — не отброшенная линия (R1).
    """
    return collect_finding_failed(root)


def validate_exceptions() -> list[str]:
    return [f"исключение {rid} без причины — исключение обязано объяснять, "
            f"почему запись не кормится в «Отброшенное»"
            for rid, reason in EXCEPTIONS.items() if not str(reason).strip()]


def run() -> tuple[int, str]:
    if not PROBLEMS.is_file() or not ELIMINATED.is_file():
        return 3, "eliminated_feed: проверять нечего — нет docs/PROBLEMS.md или docs/ELIMINATED.md"
    elim_text = ELIMINATED.read_text(encoding="utf-8")
    p_nums, f_nums = collect_anchors(elim_text)
    required = collect_required(ROOT)
    errors, missing = judge(required, p_nums, f_nums, elim_text, MISSING_LIMIT)
    errors.extend(validate_exceptions())
    lines = [f"eliminated_feed: источников {len(required)}, без якоря {len(missing)} "
             f"(потолок {MISSING_LIMIT}), накормлено {len(required) - len(missing)}"]
    lines.extend("  без якоря: " + rid for rid in missing[:8])
    if len(missing) > 8:
        lines.append(f"  … и ещё {len(missing) - 8} записей без якоря")
    if errors:
        lines.append("КРАСНОЕ: нарушений " + str(len(errors)))
        lines.extend("  " + message for message in errors)
        return 1, "\n".join(lines)
    lines.append("eliminated_feed: зелено — число записей без якоря держится потолка, "
                 "и потолок опускается по мере кормления «Отброшенного»")
    return 0, "\n".join(lines)


def selftest() -> int:
    failures = []
    checks = 0

    def check(title: str, ok: bool, detail: str = "") -> None:
        nonlocal checks
        checks += 1
        print(f"  {'ok' if ok else 'ПРОВАЛ':12s} {title}")
        if not ok:
            failures.append(f"{title}: {detail}")

    # --- парсер PROBLEMS: легенда формата и открытые записи не попадают ---
    problems_text = (
        "# Проблемы\n\n"
        "- **Статус:** fixed `<sha>` / open / wontfix (причина)\n\n"
        "### P-001. закрытая запись\n\n"
        "- **Статус:** fixed `deadbeef` — исправлено.\n"
        "### P-002. открытая запись\n\n"
        "- **Статус:** open.\n"
        "### P-003. wontfix без причины\n\n"
        "- **Статус:** wontfix — причина.\n"
    )
    parsed = parse_problems_fixed(problems_text)
    check("парсер: легенда и open/wontfix не считаются, fixed считается",
          list(parsed) == ["P-001"], f"получено {list(parsed)}")

    # --- чистое состояние: запись накормлена — зелено ---
    errors, missing = judge({"P-001": "накормленная"}, {1}, set(), "", 0)
    check("чистое: якорь P-001 в «Отброшенном» — зелено", not errors and not missing,
          f"errors={errors}, missing={missing}")

    # --- подложенный дефект: закрытая запись без якоря — красное ---
    errors, missing = judge({"P-001": "дефект"}, set(), set(), "", 0)
    check("дефект: fixed-запись без якоря сверх потолка — красное",
          len(errors) == 1 and len(missing) == 1 and "стало хуже" in errors[0],
          f"errors={errors}")

    # --- FINDING: якорь по номеру и по полному имени файла ---
    errors, _ = judge({"FINDING-327-order-protocol": "f"}, set(), {327}, "", 0)
    check("FINDING-327: якорь номером — зелено", not errors, f"errors={errors}")
    errors, _ = judge({"FINDING-327-order-protocol": "f"}, set(), set(), "", 0)
    check("FINDING-327 без якоря сверх потолка — красное", len(errors) == 1, f"errors={errors}")
    slug = "FINDING-the-surplus-is-gated-by-the-tank"
    errors, _ = judge({slug: "f"}, set(), set(), f"см. {slug} — отброшено", 0)
    check("FINDING-слаг: якорь именем файла — зелено", not errors, f"errors={errors}")
    errors, _ = judge({"FINDING-085-a-fed": "f"}, set(), {85}, "", 0)
    check("FINDING-085: якорь FINDING-85 (без ведущего нуля) — зелено", not errors, f"errors={errors}")

    # --- R1 узкое правило: вердикт файла, а не слово в тексте --------------
    quoted = "## Итог\n\n`rw; norm_num; linarith` — failed, and each failed with a different error.\n"
    check("узкое правило: цитата чужой ошибки — не источник", first_verdict(quoted) is None,
          str(first_verdict(quoted)))
    partial = "**Статус:** `passed` (механизм), `failed` (структура не выжила)."
    check("узкое правило: passed с частным failed — не источник (первый вердикт passed)",
          first_verdict(partial) == "passed", str(first_verdict(partial)))
    real = "**Дата:** 2026-11-17. **Статус:** `failed` (предсказание не подтвердилось)."
    check("узкое правило: первый вердикт failed — источник", first_verdict(real) == "failed",
          str(first_verdict(real)))
    errs, miss = judge({"FINDING-900-x": "f"}, set(), set(), "", 0)
    check("узкое правило: источник без якоря при потолке 0 — красное",
          len(errs) == 1 and len(miss) == 1, f"errors={errs}")

    # --- R2: потолок только вниз ---
    errors, _ = judge({"P-001": "a", "P-002": "b"}, set(), set(), "", 1)
    check("две записи без якоря при потолке 1 — красное «стало хуже»",
          len(errors) == 1 and "стало хуже" in errors[0], f"errors={errors}")
    errors, _ = judge({}, set(), set(), "", 0)
    check("пустой реестр при потолке 0 — зелено", not errors, f"errors={errors}")
    errors, _ = judge({}, set(), set(), "", 1)
    check("меньше потолка — красное «потолок обязан опуститься»",
          len(errors) == 1 and "потолок обязан опуститься" in errors[0], f"errors={errors}")

    # --- исключения: непустая причина обязательна ---
    saved = dict(EXCEPTIONS)
    try:
        globals()["EXCEPTIONS"] = {"P-001": "причина: дублирует FINDING-1"}
        check("исключение с непустой причиной — зелено", not validate_exceptions())
        globals()["EXCEPTIONS"] = {"P-001": ""}
        check("исключение с пустой причиной — красное", len(validate_exceptions()) == 1)
    finally:
        globals()["EXCEPTIONS"] = saved

    if failures:
        print(f"selftest: ПРОВАЛ {len(failures)} из {checks}: {failures}")
        return 1
    print(f"selftest: OK ({checks} случаев)")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    code, report = run()
    print(report)
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
