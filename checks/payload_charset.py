import pathlib
import subprocess
import sys
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXTS = {".py", ".sh", ".patch", ".json", ".jsonl"}
SKIP = {"node_modules", ".git", ".lake", "target", "results", "scratch",
        "workcells", "briefings", ".coord", "docs", "literature"}

RANGES = ((0x4E00, 0x9FFF), (0x200B, 0x200D), (0xFEFF, 0xFEFF), (0xFFFD, 0xFFFD))


def _tracked(root):
    """Tracked-файлы по git; вне репо (тесты) — rglob по диску."""
    try:
        out = subprocess.run(["git", "ls-files"], cwd=str(root),
                             capture_output=True, text=True, timeout=30)
        if out.returncode == 0:
            return [root / line for line in out.stdout.splitlines() if line.strip()]
    except (OSError, subprocess.TimeoutExpired):
        pass
    return [p for p in root.rglob("*") if p.is_file()]


def signature(ch):
    cp = ord(ch)
    for lo, hi in RANGES:
        if lo <= cp <= hi:
            return f"U+{cp:04X} ({unicodedata.name(ch, '?')})"
    return None


def scan(root):
    problems = []
    for p in _tracked(root):
        if not p.is_file() or p.suffix not in EXTS:
            continue
        if any(part in SKIP for part in p.parts):
            continue
        try:
            raw = p.read_bytes()
            text = raw.decode("utf-8")
        except UnicodeDecodeError as e:
            problems.append(f"{p.relative_to(root)}: невалидный UTF-8 (байт {e.start})")
            continue
        except OSError as e:
            problems.append(f"{p.relative_to(root)}: не читается: {e}")
            continue
        if "\r\n" in text or "\r" in text.replace("\r\n", ""):
            problems.append(f"{p.relative_to(root)}: CRLF в кодовом файле")
        for i, line in enumerate(text.splitlines(), 1):
            hit = None
            for ch in line:
                name = signature(ch)
                if name:
                    hit = (i, name)
                    break
            if hit:
                problems.append(f"{p.relative_to(root)}:{hit[0]}: сигнатура порчи {hit[1]}")
    return problems


def main():
    problems = scan(ROOT)
    if problems:
        print(f"PAYLOAD_CHARSET_RED: {len(problems)}")
        for s in problems[:20]:
            print("  " + s)
        return 1
    print("PAYLOAD_CHARSET_GREEN: сигнатур порчи нет")
    return 0


if __name__ == "__main__":
    sys.exit(main())
