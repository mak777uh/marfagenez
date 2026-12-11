"""checks/patch_receipts.py — каждое незакоммиченное изменение трекаемого файла
имеет квитанцию apply_patch (P-202).

Квитанции пишет tools/apply_patch.py: строка в append-only
lab/state/mutations.jsonl и файл-квитанция lab/state/patches/<путь>.json
(слэши пути заменены на __), внутри file/sha256_before/sha256_after/actor/ts.

Режимы (fail-closed, честно):

  * выключен (в lab/state/patches/ нет ни одной квитанции И env
    MARFA_PATCH_RECEIPTS не задан) -> rc=3 SKIP с поимённым сообщением;
  * активен: правка трекаемого файла без квитанции -> rc=1 ПО ИМЕНИ файла;
  * квитанция есть, но файл изменился после неё -> rc=1 по имени (дрейф,
    класс RECEIPT-DRIFT);
  * все незакоммиченные правки покрыты квитанциями -> rc=0.

Исключения (EXEMPT): координационные watcher-файлы, правимые владельцем без
прибора, и lab/state/ (состояние лаборатории, не в git). Новые (нетрекаемые)
файлы правилом не охватываются.

Запуск: python3 checks/patch_receipts.py            # гейт
        python3 checks/patch_receipts.py --selftest # обе стороны на tmp-git
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PATCHES = ROOT / "lab" / "state" / "patches"
EXEMPT = {
    "docs/MAIN-INBOX.md",
    "docs/PROBE-TRIAGE.md",
    "docs/agent/MAIL-INBOX.md",
    # Леджер длительностей пишет сам run.sh на каждом прогоне проверки. Квитанцию
    # на него взять невозможно по устройству: любой следующий прибор дописывает
    # строку и делает sha256_after устаревшим (цикл 1096: квитанция и файл
    # расходились через один вызов). Правило «каждая правка трекаемого файла идёт
    # через apply_patch» про ручные правки, а не про счётчик, который ведёт гейт.
    "lab/perf-ledger.jsonl",
    # Журнал доказательств пишет прибор на каждом прогоне (цикл 1231): квитанция на него
    # устаревает тем же вызовом, которым снята, — как и у леджера длительностей.
    "lab/evidence-log.jsonl",
    "lab/laws-rerun-cache.json",  # пишет сам прибор laws_registry: кэш перепрогонов (цикл 1235)
}
ENV_FLAG = "MARFA_PATCH_RECEIPTS"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def receipt_name(file: str) -> str:
    return file.replace("/", "__") + ".json"


def mode_enabled() -> tuple[bool, str]:
    if os.environ.get(ENV_FLAG) == "1":
        return True, f"env {ENV_FLAG}=1"
    if PATCHES.is_dir() and any(PATCHES.glob("*.json")):
        return True, "есть квитанции в lab/state/patches/"
    return False, "ни одной квитанции в lab/state/patches/ и env не задан"


def modified_tracked() -> list[str]:
    """Трекаемые файлы с незакоммиченными изменениями (M/D, не untracked)."""
    proc = subprocess.run(
        ["git", "status", "--porcelain", "-z", "-uno"],
        cwd=str(ROOT), capture_output=True, timeout=60,
    )
    out: list[str] = []
    tokens = proc.stdout.split(b"\0")
    index = 0
    while index < len(tokens):
        token = tokens[index]
        index += 1
        if len(token) < 4:
            continue
        xy = token[:2].decode(errors="replace")
        path = token[3:].decode(errors="replace")
        if not path or xy == "??":
            continue
        out.append(path)
        if "R" in xy or "C" in xy and index < len(tokens):
            index += 1  # rename/copy: следующий токен — новое имя
    return out


def receipted_sha(file: str) -> str | None:
    """sha256_after из последней файл-квитанции, если она есть."""
    p = PATCHES / receipt_name(file)
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("sha256_after")
    except (json.JSONDecodeError, OSError):
        return None


def check() -> tuple[int, list[str]]:
    enabled, why = mode_enabled()
    if not enabled:
        return 3, [f"прибор не включён ({why}); включение: env {ENV_FLAG}=1 "
                   f"или первая рабочая квитанция tools/apply_patch.py"]
    defects: list[str] = []
    changes = [f for f in modified_tracked() if f not in EXEMPT]
    for f in changes:
        got = receipted_sha(f)
        if got is None:
            defects.append(
                f"{f}: изменён без квитанции (правки файлов агента идут через tools/apply_patch.py)")
            continue
        p = ROOT / f
        if not p.is_file():
            continue  # правка была, удаление уйдёт в коммит
        actual = sha(p.read_bytes())
        if got != actual:
            defects.append(
                f"{f}: правка ПОСЛЕ квитанции (квитанция {got[:12]}, файл {actual[:12]}) — перепринять через tools/apply_patch.py")
    if defects:
        return 1, defects
    return 0, [f"незакоммиченных правок: {len(changes)}" if changes
               else "незакоммиченных правок трекаемых файлов нет"]


def main() -> int:
    rc, lines = check()
    tag = {0: "PATCH_RECEIPTS_OK", 1: "PATCH_RECEIPTS_RED", 3: "PATCH_RECEIPTS_SKIP"}[rc]
    for line in lines:
        print(f"{tag}: {line}")
    return rc


def selftest() -> int:
    """Обе стороны на tmp-git: SKIP; правка без квитанции красная по имени;
    с квитанцией зелёная; правка после квитанции красная; исключение не считается."""
    import tempfile
    global ROOT, PATCHES
    old_root, old_patches = ROOT, PATCHES
    results: list[tuple[bool, str]] = []

    def case(cond: bool, name: str) -> None:
        results.append((cond, name))

    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        ROOT = root
        PATCHES = root / "lab" / "state" / "patches"  # type: ignore[misc]

        def git(*args: str) -> None:
            subprocess.run(["git", "-C", str(root), *args], capture_output=True)

        git("init", "-q")
        git("config", "user.email", "fixture@example.com")
        git("config", "user.name", "fixture")
        code = root / "src" / "code.py"
        code.parent.mkdir(parents=True)
        code.write_text("alpha = 1\n", encoding="utf-8")
        watcher = root / "docs" / "MAIN-INBOX.md"
        watcher.parent.mkdir(parents=True, exist_ok=True)
        watcher.write_text("inbox\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-qm", "init")

        def run_check() -> tuple[int, str]:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = main()
            return rc, buf.getvalue()

        # 1) выключен: SKIP rc=3, сообщение поимённое
        os.environ.pop(ENV_FLAG, None)
        rc, out = run_check()
        case(rc == 3 and "PATCH_RECEIPTS_SKIP" in out, "выключенный режим = SKIP rc=3")

        # 2) включён env, правка без квитанции -> красная ПО ИМЕНИ
        os.environ[ENV_FLAG] = "1"
        code.write_text("alpha = 2\n", encoding="utf-8")
        rc, out = run_check()
        case(rc == 1 and "src/code.py" in out and "без квитанции" in out,
             "правка без квитанции красная по имени файла")

        # 3) watcher-файл без квитанции не считается (исключение)
        code.write_text("alpha = 1\n", encoding="utf-8")  # вернуть к HEAD
        watcher.write_text("inbox edited\n", encoding="utf-8")
        rc, out = run_check()
        case(rc == 0, "исключённый watcher-файл не красит")

        # 4) правка с квитанцией -> зелено; квитанцию пишет apply_patch
        watcher.write_text("inbox\n", encoding="utf-8")
        code.write_text("alpha = 3\n", encoding="utf-8")
        PATCHES.mkdir(parents=True, exist_ok=True)
        (PATCHES / receipt_name("src/code.py")).write_text(json.dumps({
            "file": "src/code.py", "sha256_before": sha(b"alpha = 1\n"),
            "sha256_after": sha(b"alpha = 3\n"), "actor": "fixture",
            "ts": "2026-12-08T00:00:00+00:00",
        }, ensure_ascii=False) + "\n", encoding="utf-8")
        rc, out = run_check()
        case(rc == 0 and "PATCH_RECEIPTS_OK" in out, "правка с квитанцией зелёная")

        # 5) правка файла ПОСЛЕ квитанции -> красная (дрейф), оба хеша названы
        code.write_text("alpha = 4\n", encoding="utf-8")
        rc, out = run_check()
        case(rc == 1 and "ПОСЛЕ квитанции" in out and "src/code.py" in out,
             "правка после квитанции красная по имени (дрейф)")

        # 6) активация по квитанциям без env: прибор активен и зелён по факту
        os.environ.pop(ENV_FLAG, None)
        code.write_text("alpha = 3\n", encoding="utf-8")  # вернуть к квитанции
        rc, out = run_check()
        case(rc == 0, "активация по наличию квитанций (без env) зелёная при покрытых правках")

        # 7) подложная правка без квитанции при активации по квитанциям — красная
        extra = root / "src" / "extra.py"
        extra.write_text("beta = 1\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-qm", "extra")
        watcher.write_text("inbox\n", encoding="utf-8")  # вернуть исключённый
        extra.unlink()  # незакоммиченное удаление трекаемого БЕЗ квитанции
        rc, out = run_check()
        case(rc == 1 and "src/extra.py" in out,
             "удаление трекаемого без квитанции красное по имени")

    ROOT, PATCHES = old_root, old_patches  # type: ignore[misc]
    os.environ.pop(ENV_FLAG, None)
    ok = all(cond for cond, _ in results)
    for cond, name in results:
        print(f"  {'ok  ' if cond else 'FAIL'} {name}")
    print("SELFTEST", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    sys.exit(main())
