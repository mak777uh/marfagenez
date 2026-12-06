#!/usr/bin/env python3
"""apply_patch.py -- единственная разрешённая замена текста в кодовых файлах.

Вход (stdin или --file): JSON {"file": "...", "old": "...", "new": "...",
"expect_count": 1, "actor": "..."}.
Отказ rc=1 с именованной причиной: old встречается != expect_count раз;
old/new не-ASCII или CRLF; файл не существует. Запись атомарная (tmp + os.replace),
квитанция в lab/state/mutations.jsonl (append-only).
"""
import hashlib
import json
import os
import pathlib
import sys
import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
RECEIPT = ROOT / "lab" / "state" / "mutations.jsonl"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def apply_patch(file, old, new, expect_count=1, actor="main"):
    p = ROOT / file
    if not p.is_file():
        return 1, f"нет файла: {file}"
    for label, s in (("old", old), ("new", new)):
        if any(ord(ch) > 127 for ch in s):
            return 1, f"не-ASCII в {label} — отказ (порча полезной нагрузки не проходит через этот прибор)"
        if "\r" in s:
            return 1, f"CRLF в {label} — отказ"
    data = p.read_bytes()
    before = sha(data)
    n = data.decode("utf-8").count(old)
    if n != expect_count:
        return 1, f"old встречается {n} раз, ожидалось {expect_count} — файл не тронут"
    replaced = data.decode("utf-8").replace(old, new)
    after = sha(replaced.encode("utf-8"))
    tmp = p.with_suffix(p.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(replaced, encoding="utf-8")
    os.replace(tmp, p)
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    with RECEIPT.open("a", encoding="utf-8") as f:
        f.write(json.dumps({
            "file": file, "sha256_before": before, "sha256_after": after,
            "count": n, "actor": actor,
            "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        }, ensure_ascii=False) + "\n")
    return 0, f"применено: {file} (count={n}, before={before[:12]}, after={after[:12]})"


def selftest():
    """Обе стороны на tmp-дереве: применение ровно один раз; отказы не пишут файл."""
    import tempfile
    global ROOT, RECEIPT
    old_root, old_receipt = ROOT, RECEIPT
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        ROOT = root
        RECEIPT = root / 'receipts.jsonl'
        f = root / 'code.py'
        f.write_text('alpha = 1\n', encoding='utf-8')
        rc1, _ = apply_patch(str(f), 'alpha = 1', 'alpha = 2')
        same = f.read_text(encoding='utf-8') == 'alpha = 2\n'
        rc2, _ = apply_patch(str(f), 'НЕТ ТАКОЙ СТРОКИ', 'x')
        untouched = f.read_text(encoding='utf-8') == 'alpha = 2\n'
        rc3, _ = apply_patch(str(f), 'alpha', 'beta', expect_count=5)
        no_write = f.read_text(encoding='utf-8') == 'alpha = 2\n'
    ROOT, RECEIPT = old_root, old_receipt
    ok = rc1 == 0 and same and rc2 == 1 and untouched and rc3 == 1 and no_write
    print('SELFTEST', 'OK' if ok else 'FAIL')
    return 0 if ok else 1


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="JSON-задание; нет --file -> читаем stdin")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    try:
        task = json.loads(pathlib.Path(a.file).read_text(encoding="utf-8")
                          if a.file else sys.stdin.read())
    except Exception as e:
        print(f"APPLY_PATCH_RED: задание не читается: {e}")
        return 1
    rc, msg = apply_patch(task["file"], task["old"], task["new"],
                          task.get("expect_count", 1), task.get("actor", "main"))
    print(("APPLY_PATCH_OK: " if rc == 0 else "APPLY_PATCH_RED: ") + msg)
    return rc


if __name__ == "__main__":
    sys.exit(main())
