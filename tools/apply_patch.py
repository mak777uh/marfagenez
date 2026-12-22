#!/usr/bin/env python3
"""apply_patch.py -- единственная разрешённая замена текста в кодовых файлах.

Вход (stdin или --file): JSON {"file": "...", "old": "...", "new": "...",
"expect_count": 1, "actor": "..."}.
Отказ rc=1 с именованной причиной: old встречается != expect_count раз;
некорректный UTF-8, NUL или CR; файл не существует. Запись атомарная (tmp + os.replace),
квитанция в lab/state/mutations.jsonl (append-only).

`--adopt FILE --reason "..."`: квитанция на правку, которая уже сделана (RU-текст и
любая не-ASCII полезная нагрузка через этот прибор не проходят по устройству).
sha256_before берётся из `git show HEAD:FILE`, sha256_after — из рабочего файла,
`adopted: true` и причина пишутся в квитанцию. Прибор не прячет разницу: квитанция
adopt честно называет, что правка пришла не через apply_patch, а причина обязательна.
"""
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
RECEIPT = ROOT / "lab" / "state" / "mutations.jsonl"
# Файл-квитанция по каждому изменённому файлу (P-202): чекер
# checks/patch_receipts.py читает её, не разбирая append-only журнал.
PATCHES = ROOT / "lab" / "state" / "patches"


def receipt_name(file):
    """lab/state/patches/<путь-с-__-вместо-слэшей>.json"""
    return file.replace("/", "__") + ".json"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def apply_patch(file, old, new, expect_count=1, actor="main"):
    p = ROOT / file
    if not p.is_file():
        return 1, f"нет файла: {file}"
    for label, s in (("old", old), ("new", new)):
        try:
            s.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            return 1, f"{label} содержит некорректный Unicode — отказ"
        if "\x00" in s:
            return 1, f"NUL в {label} — отказ"
        if "\r" in s:
            return 1, f"CR в {label} — отказ"
    data = p.read_bytes()
    before = sha(data)
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return 1, f"файл не является корректным UTF-8: {file}"
    n = text.count(old)
    if n != expect_count:
        return 1, f"old встречается {n} раз, ожидалось {expect_count} — файл не тронут"
    replaced = text.replace(old, new)
    after = sha(replaced.encode("utf-8"))
    tmp = p.with_suffix(p.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(replaced, encoding="utf-8")
    os.replace(tmp, p)
    record = {
        "file": file, "sha256_before": before, "sha256_after": after,
        "count": n, "actor": actor,
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    with RECEIPT.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    # Файл-квитанция (P-202): последняя правка файла лежит отдельным файлом.
    PATCHES.mkdir(parents=True, exist_ok=True)
    (PATCHES / receipt_name(file)).write_text(
        json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0, f"применено: {file} (count={n}, before={before[:12]}, after={after[:12]})"


def head_sha(file):
    """sha256 версии файла в HEAD; для нового (staged) файла -- из индекса.

    None только если файла нет ни в HEAD, ни в индексе: тогда это untracked-файл,
    и квитанция ему не нужна (правило гейта про трекаемые правки).
    """
    for spec in (f"HEAD:{file}", f":{file}"):
        proc = subprocess.run(["git", "-C", str(ROOT), "show", spec],
                              capture_output=True)
        if proc.returncode == 0:
            return sha(proc.stdout)
    return None


def adopt(file, reason="", actor="main"):
    """Квитанция на правку, уже сделанную в рабочем файле (не-ASCII payload).

    Границы названы, а не спрятаны: до/после сверяются с git и с файлом, причина
    обязательна (>= 20 знаков), неотслеживаемый и неизменённый файл отвергаются.
    """
    p = ROOT / file
    if not p.is_file():
        return 1, f"нет файла: {file}"
    if len((reason or "").strip()) < 20:
        return 1, "причина короче 20 знаков — adopt без причины не принимается"
    before = head_sha(file)
    if before is None:
        return 1, f"{file} нет ни в HEAD, ни в индексе — неотслеживаемый файл квитанции не требует"
    after = sha(p.read_bytes())
    in_head = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"HEAD:{file}"],
                             capture_output=True).returncode == 0
    if in_head and before == after:
        return 1, f"{file} не изменён относительно HEAD — принимать нечего"
    record = {
        "file": file, "sha256_before": before, "sha256_after": after,
        "count": None, "actor": actor, "adopted": True, "new_file": not in_head,
        "reason": reason.strip(),
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    with RECEIPT.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    PATCHES.mkdir(parents=True, exist_ok=True)
    (PATCHES / receipt_name(file)).write_text(
        json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0, f"принято (adopt): {file} (before={before[:12]}, after={after[:12]})"


def selftest():
    """Обе стороны на tmp-дереве: применение ровно один раз; отказы не пишут файл;
    файл-квитанция пишется применением и не пишется отказом (P-202)."""
    import tempfile
    global ROOT, RECEIPT, PATCHES
    old_root, old_receipt, old_patches = ROOT, RECEIPT, PATCHES
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        ROOT = root
        RECEIPT = root / 'receipts.jsonl'
        PATCHES = root / 'patches'
        f = root / 'code.py'
        f.write_text('alpha = 1\n', encoding='utf-8')
        rc1, _ = apply_patch('code.py', 'alpha = 1', 'alpha = 2')
        same = f.read_text(encoding='utf-8') == 'alpha = 2\n'
        receipt = PATCHES / receipt_name('code.py')
        import json as _json
        receipt_ok = receipt.is_file() and _json.loads(
            receipt.read_text(encoding='utf-8'))['sha256_after'] == __import__('hashlib').sha256(f.read_bytes()).hexdigest()
        no_receipt_before_fail = not (PATCHES / receipt_name('absent.py')).exists()
        rc2, _ = apply_patch('code.py', 'MISSING STRING', 'x')
        untouched = f.read_text(encoding='utf-8') == 'alpha = 2\n'
        rc3, _ = apply_patch('code.py', 'alpha', 'beta', expect_count=5)
        no_write = f.read_text(encoding='utf-8') == 'alpha = 2\n'
        receipt_unchanged = _json.loads(receipt.read_text(encoding='utf-8'))['sha256_after'] == __import__('hashlib').sha256(f.read_bytes()).hexdigest()
        rc_unicode, _ = apply_patch('code.py', 'alpha = 2', 'значение = "живое"')
        unicode_applied = (rc_unicode == 0
                           and f.read_text(encoding='utf-8') == 'значение = "живое"\\n'
                           and _json.loads(receipt.read_text(encoding='utf-8'))['sha256_after']
                           == __import__('hashlib').sha256(f.read_bytes()).hexdigest())

        # adopt: правка уже в файле. Три стороны -- нет изменения, нет причины,
        # настоящая RU-правка.
        import subprocess as _sp
        _sp.run(['git', 'init', '-q'], cwd=str(root), capture_output=True)
        _sp.run(['git', 'config', 'user.email', 'fixture@example.com'], cwd=str(root), capture_output=True)
        _sp.run(['git', 'config', 'user.name', 'fixture'], cwd=str(root), capture_output=True)
        doc = root / 'doc.md'
        doc.write_text('alpha\n', encoding='utf-8')
        _sp.run(['git', 'add', 'doc.md'], cwd=str(root), capture_output=True)
        _sp.run(['git', 'commit', '-qm', 'base'], cwd=str(root), capture_output=True)
        rc4, m4 = adopt('doc.md', reason='нет изменения -- принять нечего')
        no_receipt_for_unchanged = rc4 == 1 and not (PATCHES / receipt_name('doc.md')).exists()
        doc.write_text('alpha\n\u041f\u0440\u0430\u0432\u043a\u0430\n', encoding='utf-8')
        rc5, m5 = adopt('doc.md', reason='коротко')
        short_reason_blocked = rc5 == 1 and not (PATCHES / receipt_name('doc.md')).exists()
        rc6, m6 = adopt('doc.md', reason='RU-правка вне apply_patch: не-ASCII payload, квитанция adopt')
        adopted = (rc6 == 0 and (PATCHES / receipt_name('doc.md')).is_file()
                   and _json.loads((PATCHES / receipt_name('doc.md')).read_text(encoding='utf-8'))['sha256_after']
                   == __import__('hashlib').sha256(doc.read_bytes()).hexdigest()
                   and _json.loads((PATCHES / receipt_name('doc.md')).read_text(encoding='utf-8'))['adopted'] is True)
    ROOT, RECEIPT, PATCHES = old_root, old_receipt, old_patches
    ok = (rc1 == 0 and same and receipt_ok and no_receipt_before_fail
          and rc2 == 1 and untouched and rc3 == 1 and no_write and receipt_unchanged
          and no_receipt_for_unchanged and short_reason_blocked and adopted and unicode_applied)
    print('SELFTEST', 'OK' if ok else 'FAIL')
    return 0 if ok else 1


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="JSON-задание; нет --file -> читаем stdin")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--adopt", help="файл, чья правка уже сделана: только квитанция")
    ap.add_argument("--reason", default="", help="причина adopt (>= 20 знаков)")
    ap.add_argument("--actor", default="main")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.adopt:
        rc, msg = adopt(a.adopt, a.reason, a.actor)
        print(("APPLY_PATCH_OK: " if rc == 0 else "APPLY_PATCH_RED: ") + msg)
        return rc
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
