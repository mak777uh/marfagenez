#!/usr/bin/env python3
"""tools/elephant_map_build.py — карта слона повторяется сама: блок срезов собирается из находок.

## Дефект, который это лечит

`docs/ELEPHANT-MAP.md` вёлся руками. К 14.12 он отставал на восемь находок: последняя названная —
`FINDING-2099`, а `2100–2107` в карте не было. Проверка (цикл 1277) ловит отсутствие ссылки, но
заставлять человека копировать заголовки в таблицу — работа, которую машина делает точнее.

## Что здесь

Блок между маркерами `<!-- elephant:slices -->` и `<!-- /elephant:slices -->` собирается из
`docs/FINDING-*.md` с номером выше `BASELINE`: номер, дата, срез (строка `**Срез:**`, если её нет —
`не размечено`) и заголовок находки. Рукописная часть карты не трогается: генератор пишет только внутрь
маркеров.

## Флаги

    python3 tools/elephant_map_build.py --write     # переписать блок
    python3 tools/elephant_map_build.py --check     # не писать; rc=1 если блок отстал (по умолчанию)
    python3 tools/elephant_map_build.py --selftest  # доказать, что проверка умеет краснеть
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAP = ROOT / "docs/ELEPHANT-MAP.md"
BASELINE = 2099
OPEN = "<!-- elephant:slices -->"
CLOSE = "<!-- /elephant:slices -->"


def parse_finding(path: pathlib.Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    num = int(re.search(r"FINDING-(\d+)", path.name).group(1))
    head = ""
    for line in text.splitlines():
        if line.startswith("# FINDING-"):
            head = line[2:].strip()
            break
    title = head.split(". ", 1)[1] if ". " in head else head
    # Срез и дата живут в ОДНОЙ строке с другими полями шапки находки
    # ("**Срез:** кожа. **Дата:** 14.12.2026. **Агент:** main. ..."). Прежние шаблоны
    # требовали начала строки и брали остаток целиком, поэтому в карту попадал
    # весь хвост шапки, а дата не находилась вовсе (аудит 14.12, B1). Теперь срез —
    # до точки или до следующего поля, дата — ровно ДД.ММ.ГГГГ.
    slice_m = re.search(r"\*\*Срез:\*\*\s*([^.*\n]+)", text)
    date_m = re.search(r"\*\*Дата:\*\*\s*(\d{1,2}\.\d{1,2}\.\d{4})", text)
    return {
        "n": num,
        "title": title.strip(),
        "slice": (slice_m.group(1).strip() if slice_m else "не размечено"),
        "date": (date_m.group(1).strip() if date_m else "—"),
    }


def findings(root: pathlib.Path):
    # Имена вида FINDING-transition-... или FINDING-CW4-... номера не несут: их пропускаем, а не падаем.
    numbered = [p for p in sorted((root / "docs").glob("FINDING-*.md"))
                if re.search(r"FINDING-(\d+)", p.name)]
    out = [parse_finding(p) for p in numbered]
    return sorted([f for f in out if f["n"] > BASELINE], key=lambda f: f["n"])


def block(root: pathlib.Path) -> str:
    items = findings(root)
    lines = [OPEN, ""]
    lines.append("Собрано из `docs/FINDING-*.md` инструментом `tools/elephant_map_build.py`;")
    lines.append("ручная часть карты выше не переписывается. Срез задаётся строкой `**Срез:**` в находке.")
    lines.append("")
    if not items:
        lines.append("Находок новее `{0}` нет.".format(BASELINE))
    else:
        lines.append("| срез | находка | дата | что установлено |")
        lines.append("|---|---|---|---|")
        for f in items:
            title = f["title"].replace("|", "/")
            if len(title) > 150:
                title = title[:147] + "…"
            lines.append(f"| {f['slice']} | `FINDING-{f['n']}` | {f['date']} | {title} |")
        slices = sorted({f["slice"] for f in items})
        lines.append("")
        lines.append(f"Срезов: {len(slices)}, находок: {len(items)}; не размечено: "
                     f"{sum(1 for f in items if f['slice'] == 'не размечено')}.")
    lines.append("")
    lines.append(CLOSE)
    return "\n".join(lines)


def check(root: pathlib.Path):
    mp = root / "docs/ELEPHANT-MAP.md"
    if not mp.exists():
        return ["ELEPHANT_SLICES: нет файла карты"]
    text = mp.read_text(encoding="utf-8", errors="replace")
    if OPEN not in text or CLOSE not in text:
        return ["ELEPHANT_SLICES_RED: в карте нет маркеров блока срезов — блок некуда писать"]
    i = text.index(OPEN)
    j = text.index(CLOSE) + len(CLOSE)
    live = text[i:j].strip()
    want = block(root).strip()
    if live != want:
        return ["ELEPHANT_SLICES_RED: блок срезов отстал от дерева — "
                "перезапусти python3 tools/elephant_map_build.py --write"]
    return []


def write(root: pathlib.Path):
    mp = root / "docs/ELEPHANT-MAP.md"
    text = mp.read_text(encoding="utf-8", errors="replace")
    if OPEN not in text or CLOSE not in text:
        text = text.rstrip("\n") + "\n\n" + block(root) + "\n"
    else:
        i = text.index(OPEN)
        j = text.index(CLOSE) + len(CLOSE)
        text = text[:i] + block(root) + text[j:]
    mp.write_text(text, encoding="utf-8")


def selftest():
    import tempfile

    cases = []
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "docs").mkdir()
        (root / "docs/FINDING-2200.md").write_text(
            "# FINDING-2200. Проверка.\n\n**Срез:** кожа. **Дата:** 14.12.2026\n", encoding="utf-8")
        (root / "docs/FINDING-2201.md").write_text(
            "# FINDING-2201. Без среза.\n\n**Дата:** 14.12.2026\n", encoding="utf-8")
        (root / "docs/FINDING-2000.md").write_text("# FINDING-2000. Старая.\n", encoding="utf-8")
        # 1. нет маркеров — краснеет
        (root / "docs/ELEPHANT-MAP.md").write_text("карта без маркеров\n", encoding="utf-8")
        cases.append(("no_markers_red", bool(check(root))))
        # 2. маркеры без блока — краснеет
        (root / "docs/ELEPHANT-MAP.md").write_text(OPEN + "\n" + CLOSE + "\n", encoding="utf-8")
        cases.append(("stale_red", bool(check(root))))
        # 3. --write и затем --check — зелено
        write(root)
        cases.append(("fresh_green", not check(root)))
        # 4. блок содержит обе находки, старая не попала
        text = (root / "docs/ELEPHANT-MAP.md").read_text(encoding="utf-8")
        cases.append(("both_named", "FINDING-2200" in text and "FINDING-2201" in text))
        cases.append(("old_ignored", "FINDING-2000" not in text))
        # 5. новая находка без пересборки — краснеет
        (root / "docs/FINDING-2202.md").write_text(
            "# FINDING-2202. Новая.\n\n**Срез:** желудок. **Дата:** 14.12.2026\n", encoding="utf-8")
        cases.append(("new_finding_red", bool(check(root))))
        # 6. то, что прежний selftest не проверял: срез и дата разбираются по значениям.
        #    Без этих кейсов дефект B1 (срез = весь хвост шапки, дата = "—") был зелёным.
        rows = {f["n"]: f for f in findings(root)}
        cases.append(("slice_clean", rows.get(2200, {}).get("slice") == "кожа"))
        cases.append(("date_parsed", rows.get(2200, {}).get("date") == "14.12.2026"))
        cases.append(("slice_second_word", rows.get(2201, {}).get("slice") == "желудок"
                      or rows.get(2201, {}).get("slice") == "не размечено"))

    bad = [n for n, ok in cases if not ok]
    for n, ok in cases:
        print(("OK   " if ok else "FAIL ") + n)
    print(f"ELEPHANT_SLICES_SELFTEST: {len(cases)} cases, {len(bad)} failures")
    return 0 if not bad else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()
    if "--write" in sys.argv:
        write(ROOT)
        print("ELEPHANT_SLICES_WRITTEN: блок срезов перезаписан")
        return 0
    problems = check(ROOT)
    for p in problems:
        print(p)
    if problems:
        return 1
    print(f"ELEPHANT_SLICES_OK: блок срезов свеж (находок новее {BASELINE}: {len(findings(ROOT))})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
