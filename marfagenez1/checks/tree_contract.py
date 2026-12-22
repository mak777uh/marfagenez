"""`checks/` is the gate's directory; everything else is a record and says so.

245 files accumulated in `checks/`, 178 of them neither run by the gate nor imported by anything: they are
historical experiments, kept because history is a record, not a draft. Deleting or moving them would break
the findings that name them (`checks/exp61_two_equilibria.py` and 73 other paths are written into
`docs/FINDING-*.md`), so they stay — but they stop being anonymous:

  * every file in `checks/` is either invoked by `run.sh`, imported by another check, or listed in
    `checks/LEGACY.txt` with a reason;
  * a new file that is none of those fails the gate, which is the point: the directory may not grow by
    accident;
  * a `LEGACY` entry that is actually invoked, or that no longer exists, fails too;
  * `probes/` holds new ad-hoc work and must not be invoked by the gate; its `INDEX.md` lists its files.

Usage:
    python3 checks/tree_contract.py
    python3 checks/tree_contract.py --selftest
    python3 checks/tree_contract.py --write-legacy   # regenerate LEGACY.txt from the current tree
"""

from __future__ import annotations

import contextlib
import datetime
import hashlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKS = ROOT / "checks"
PROBES = ROOT / "probes"
LEGACY = CHECKS / "LEGACY.txt"

CACHE = ROOT / "results" / "tree-contract" / "cache.json"
CACHE_PIN = "tree-contract-verdict-cache/v1"
CACHE_AUDIT_K = 0.05
_STATUS_HOLDER: dict = {}

CALL_RE = re.compile(r"(?:python3|python|bash|node)\s+(\S*checks/[a-z_0-9]+\.(?:py|sh|js))")


def invoked(run_text: str) -> set[str]:
    out = set()
    for line in run_text.splitlines():
        code = line.split("#", 1)[0]
        for m in CALL_RE.finditer(code):
            out.add(pathlib.PurePosixPath(m.group(1)).name)
    return out


def imported(names: set[str], checks: pathlib.Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    texts = {p.name: p.read_text(encoding="utf-8", errors="ignore") for p in checks.glob("*.py")}
    for name, text in texts.items():
        for other in names:
            if other == name or not other.endswith(".py"):
                continue
            stem = other[:-3]
            if re.search(rf"\b(import\s+{stem}\b|from\s+{stem}\s+import)", text):
                out.setdefault(other, []).append(name)
    return out


def referenced(names: set[str], checks: pathlib.Path) -> dict[str, list[str]]:
    """Non-`.py` files named literally by a check's code are that check's data.

    `imported()` covers modules; a baseline manifest is not importable -- it is
    read by name (`checks/lean_axioms_baseline.json` in `lean_axioms.py`), and
    T1 flagged it as an orphan while the gate depended on it (c1007/c1008,
    LANE3_FAIL). A data file named by a check is registered; one named by
    nothing still fails.
    """
    out: dict[str, list[str]] = {}
    texts = {p.name: p.read_text(encoding="utf-8", errors="ignore")
             for p in checks.glob("*.py")}
    for name, text in texts.items():
        for other in names:
            if other == name:
                continue
            if re.search(r"(?<![\w.-])" + re.escape(other) + r"(?![\w-])", text):
                out.setdefault(other, []).append(name)
    return out


def read_legacy(path: pathlib.Path) -> dict[str, str]:
    if not path.exists():
        return {}
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, reason = line.partition(" — ")
        out[name.strip()] = reason.strip()
    return out


def write_legacy(invoked_set: set[str], imports: dict[str, list[str]],
                 data: dict[str, list[str]]) -> int:
    files = sorted(p.name for p in CHECKS.iterdir() if p.is_file() and p.name != LEGACY.name)
    lines = [
        "# checks/LEGACY.txt — исторические проверки, которые гейт не запускает.",
        "# Каждая строка: имя — причина. Новый файл сюда добавлять нельзя автоматически:",
        "# либо он вызывается из run.sh, либо импортируется другой проверкой, либо это запись прошлого.",
        "#",
    ]
    count = 0
    for name in files:
        if (name in invoked_set or name in imports or name in data
                or name in ("LEGACY.txt",) or name.endswith(".txt")):
            continue
        if name.startswith("_"):
            continue
        lines.append(f"{name} — исторический зонд, оставлен как запись; гейт его не запускает")
        count += 1
    LEGACY.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"LEGACY.txt: {count} записей")
    return 0


def check(root: pathlib.Path | None = None) -> list[str]:
    errs, _ = check_full(root)
    return errs


def check_full(root: pathlib.Path | None = None) -> tuple[list[str], dict]:
    """Вердикт check() плюс status: имя файла → категория регистрации (аудит кэша Q-120)."""
    root = root or ROOT
    checks = root / "checks"
    probes = root / "probes"
    run = (root / "run.sh").read_text(encoding="utf-8")
    invoked_set = invoked(run)
    files = {p.name for p in checks.iterdir() if p.is_file()}
    py_files = {n for n in files if n.endswith(".py")}
    imports = imported(py_files, checks)
    data_files = {n for n in files
                  if not n.endswith(".py") and not n.endswith(".txt")}
    data = referenced(data_files, checks)
    legacy = read_legacy(checks / "LEGACY.txt")
    errs: list[str] = []

    # A data file named by a check's code is registered as that check's data;
    # LEGACY stays a list of historical probes, not of json payloads.
    registered = invoked_set | set(imports) | set(data) | set(legacy)
    for name in sorted(files):
        if name in ("LEGACY.txt",) or name.endswith(".txt"):
            continue
        if name not in registered:
            errs.append(f"T1 `checks/{name}` не вызывается гейтом, не импортируется и не внесён в LEGACY.txt")

    for name in sorted(legacy):
        if name not in files:
            errs.append(f"T3 `checks/LEGACY.txt` называет отсутствующий файл: {name}")
        if name in invoked_set:
            errs.append(f"T2 `{name}` внесён в LEGACY.txt, но гейт его запускает")

    if probes.exists():
        index = probes / "INDEX.md"
        index_text = index.read_text(encoding="utf-8") if index.exists() else ""
        for path in sorted(probes.iterdir()):
            if not path.is_file() or path.name in ("INDEX.md", "README.md"):
                continue
            if path.name not in index_text:
                errs.append(f"T4 `probes/{path.name}` не назван в probes/INDEX.md")
            if path.name in invoked_set:
                errs.append(f"T5 `probes/{path.name}` запускается гейтом: probes/ — не гейт")
    status = {name: categorize(name, invoked_set, imports, data, legacy)
              for name in sorted(files)}
    if probes.exists():
        for path in sorted(probes.iterdir()):
            if path.is_file() and path.name not in ("INDEX.md", "README.md"):
                status["probes/" + path.name] = "probes"
    return errs, status


def selftest() -> int:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="tree-contract-"))
    checks = tmp / "checks"
    checks.mkdir()
    (tmp / "run.sh").write_text("python3 checks/gate.py\n# python3 checks/commented.py\n", encoding="utf-8")
    for name in ("gate.py", "lib.py", "legacy_probe.py", "orphan.py", "commented.py"):
        (checks / name).write_text("", encoding="utf-8")
    (checks / "lib.py").write_text("x = 1\n", encoding="utf-8")
    (checks / "gate.py").write_text("import lib\nBASELINE = \"baseline.json\"\n",
                                   encoding="utf-8")
    (checks / "baseline.json").write_text("{}\n", encoding="utf-8")
    (checks / "orphan.json").write_text("{}\n", encoding="utf-8")
    (checks / "LEGACY.txt").write_text("legacy_probe.py — старый зонд\n", encoding="utf-8")

    errs = check(tmp)
    orphan = any("orphan.py" in e for e in errs)
    commented = any("commented.py" in e for e in errs)
    data_named = not any("baseline.json" in e for e in errs)
    data_orphan = any("orphan.json" in e for e in errs)
    print(f"  {'ok  ' if orphan else 'FAIL'} неучтённый файл ловится")
    print(f"  {'ok  ' if commented else 'FAIL'} упоминание в комментарии не считается вызовом")
    print(f"  {'ok  ' if data_named else 'FAIL'} данные чека по имени зарегистрированы")
    print(f"  {'ok  ' if data_orphan else 'FAIL'} данные-сирота ловятся")
    cache_ok = cache_selftest() == 0
    print(f"  {'ok  ' if cache_ok else 'FAIL'} кэш вердикта (Q-120): хит, аудит порчи, planted-дефект через кэш")
    return 0 if (orphan and commented and data_named and data_orphan and cache_ok) else 1


# ---------------------------------------------------------- verdict cache (Q-120)
# Q-120 (docs/QUEUE.md): при неизменных входах дерево проверок даёт один и тот же
# вердикт, поэтому ЗЕЛЁНЫЙ вердикт кэшируется артефактом results/tree-contract/cache.json
# с ключом sha256 по всем входам (run.sh, листинг и байты checks/, probes/, пин).
# Полный прогон — только при смене ключа или отсутствии артефакта; на хите
# пересчитывается детерминированная выборка k=5% файлов (аудит), расхождение — красное.
# Красные прогоны не кэшируются. Правка любого байта входа (включая текст прибора
# и probes/INDEX.md) инвалидирует артефакт целиком: planted-дефект в checks/
# меняет ключ и потому пересчитывается полным прогоном.


def categorize(name, invoked_set, imports, data, legacy):
    """Категория регистрации файла; единый источник для полного прогона и аудита."""
    if name in invoked_set:
        return "invoked"
    if name in imports:
        return "imported"
    if name in data:
        return "data"
    if name in legacy:
        return "legacy"
    if name == "LEGACY.txt" or name.endswith(".txt"):
        return "exempt"
    return "orphan"


def _tracked(root):
    """Множество tracked-путей (git ls-files) или None, если git недоступен.

    F11 (цикл 1403): ключ обязан совпадать с git-worktree пином гейта — в пине
    только tracked-файлы, а локально rglob видит ещё и игнорируемые
    (core/results/, __pycache__), из-за чего кэш вечно промахивался в гейте.
    """
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=str(root),
                             capture_output=True, timeout=60)
        if out.returncode == 0:
            return {p for p in out.stdout.decode("utf-8", "replace").split("\0") if p}
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _top_level(rel, dir_name):
    if not rel.startswith(dir_name + "/"):
        return False
    rest = rel[len(dir_name) + 1:]
    return rest != "" and "/" not in rest


def cache_key(root=None):
    """sha256 по всем входам вердикта; root переопределяется только в тестах.

    Набор файлов — tracked (git ls-files), чтобы ключ совпадал с пином гейта;
    в tmp-фикстурах selftest'а git нет — fallback на обход дерева (прежний вид).
    """
    root = root or ROOT
    h = hashlib.sha256()
    tracked = _tracked(root)

    def add(rel):
        h.update(rel.encode())
        h.update(b"\0")
        h.update((root / rel).read_bytes())
        h.update(b"\0")

    add("run.sh")
    if tracked is not None:
        rels = sorted(r for r in tracked
                      if _top_level(r, "checks") or _top_level(r, "probes"))
    else:
        rels = []
        for d in ("checks", "probes"):
            dp = root / d
            if dp.exists():
                rels += [d + "/" + p.name for p in sorted(dp.iterdir(), key=lambda q: q.name)
                         if p.is_file()]
    for rel in rels:
        add(rel)
    h.update(CACHE_PIN.encode())
    return h.hexdigest()


def _cache_sample(names, key):
    """Выборка k=5% имён (минимум одно) для аудита хита; ротация по дате."""
    seed = key + ":" + datetime.date.today().isoformat()
    ordered = sorted(names, key=lambda n: hashlib.sha256((seed + ":" + n).encode()).hexdigest())
    k = max(1, int(round(CACHE_AUDIT_K * len(ordered))))
    return ordered[:k]


def load_cache(key):
    """Артефакт хита или None: битый, чужой или незелёный артефакт — просто miss."""
    try:
        art = json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if (art.get("schema") != 1 or art.get("pin") != CACHE_PIN or art.get("key") != key
            or art.get("rc") != 0 or not isinstance(art.get("stdout"), str)
            or not isinstance(art.get("status"), dict)):
        return None
    return art


def audit_hit(art, root=None):
    """Пересчёт выборки: кэшированные категории обязаны совпасть с пересчётом."""
    root = root or ROOT
    status = art["status"]
    checks = root / "checks"
    invoked_set = invoked((root / "run.sh").read_text(encoding="utf-8"))
    legacy = read_legacy(checks / "LEGACY.txt")
    texts = {p.name: p.read_text(encoding="utf-8", errors="ignore")
             for p in checks.glob("*.py")}
    probes = root / "probes"
    index_text = ""
    if probes.exists():
        index = probes / "INDEX.md"
        index_text = index.read_text(encoding="utf-8") if index.exists() else ""
    for name in _cache_sample(sorted(status), art["key"]):
        if name.startswith("probes/"):
            base = name[len("probes/"):]
            if base not in index_text:
                return f"{name}: не назван в probes/INDEX.md, артефакт считает его зондом"
            if base in invoked_set:
                return f"{name}: запускается гейтом, артефакт считает его зондом"
            continue
        imports_f: dict = {}
        data_f: dict = {}
        if name.endswith(".py"):
            stem = name[:-3]
            if any(re.search(rf"\b(import\s+{stem}\b|from\s+{stem}\s+import)", t)
                   for n, t in texts.items() if n != name):
                imports_f[name] = ["audit"]
        elif not name.endswith(".txt"):
            if any(re.search(r"(?<![\w.-])" + re.escape(name) + r"(?![\w-])", t)
                   for t in texts.values()):
                data_f[name] = ["audit"]
        got = categorize(name, invoked_set, imports_f, data_f, legacy)
        if got != status[name]:
            return f"{name}: пересчёт разошёлся с артефактом ({status[name]} != {got})"
    return None


def write_cache(key, text, status):
    """Зелёный вердикт → артефакт (атомарно); вызывается только при rc=0."""
    art = {"schema": 1, "pin": CACHE_PIN, "key": key, "rc": 0, "audit_k": CACHE_AUDIT_K,
           "created": datetime.date.today().isoformat(), "stdout": text, "status": status}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE.with_name(CACHE.name + ".tmp")
    tmp.write_text(json.dumps(art, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, CACHE)
    try:
        shown = CACHE.relative_to(ROOT)
    except ValueError:
        shown = CACHE
    print(f"TREE_CONTRACT_CACHE: miss key={key[:12]} — полный прогон зелёный, артефакт записан ({shown})")


def cli(argv, root=None):
    """Точка входа: кэш зелёного вердикта (Q-120) поверх неизменённого полного прогона."""
    root = root or ROOT
    if "--selftest" in argv or "--write-legacy" in argv:
        return main(argv, root)
    try:
        key = cache_key(root)
    except OSError as exc:
        print(f"TREE_CONTRACT_CACHE: ключ не считается ({exc}) — полный прогон без кэша")
        return main(argv, root)
    art = load_cache(key)
    if art is not None:
        err = audit_hit(art, root)
        if err is not None:
            print(f"TREE_CONTRACT_RED: артефакт кэша не прошёл аудит: {err}")
            return 1
        sys.stdout.write(art["stdout"])
        sample = _cache_sample(sorted(art["status"]), key)
        print(f"TREE_CONTRACT_CACHE: hit key={key[:12]}, аудит k={CACHE_AUDIT_K} "
              f"(ротация по дате {datetime.date.today().isoformat()}): пересчитано "
              f"{len(sample)} из {len(art['status'])} файлов — совпало с артефактом; "
              "полный прогон пропущен, входы не изменились")
        return 0
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = main(argv, root)
    text = buf.getvalue()
    sys.stdout.write(text)
    if rc == 0:
        write_cache(key, text, dict(_STATUS_HOLDER))
    else:
        print(f"TREE_CONTRACT_CACHE: miss key={key[:12]}, rc={rc} — красный прогон не кэшируется")
    return rc


def cache_selftest():
    """S23 (Q-120): кэш вердикта — miss/hit, смена ключа, planted-дефект, аудит порчи.

    Внутрипроцессный, на малой фикстуре в tmp: полный прогон на ней мгновенный.
    Planted-дефект (незарегистрированный файл в checks/) меняет ключ и потому
    краснеет ЧЕРЕЗ кэш полным прогоном; красный прогон артефакт не перезаписывает,
    после отката дефекта — снова хит на старом артефакте.
    """
    global CACHE, ROOT
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="tree-contract-cache-"))
    checks = tmp / "checks"
    checks.mkdir()
    (tmp / "run.sh").write_text("python3 checks/gate.py\n", encoding="utf-8")
    (checks / "gate.py").write_text("import lib\n", encoding="utf-8")
    (checks / "lib.py").write_text("x = 1\n", encoding="utf-8")
    (checks / "LEGACY.txt").write_text("", encoding="utf-8")
    saved = {"CACHE": CACHE, "ROOT": ROOT}
    CACHE = tmp / "cache.json"
    ROOT = tmp
    problems = []
    try:
        def run():
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli([], root=tmp)
            return rc, buf.getvalue()

        base_key = cache_key(tmp)
        rc, out = run()
        problems.append(("miss пишет артефакт",
                         rc == 0 and CACHE.exists() and "TREE_CONTRACT_CACHE: miss" in out))
        rc, out = run()
        problems.append(("повтор — хит", rc == 0 and "TREE_CONTRACT_CACHE: hit" in out))

        (tmp / "run.sh").write_text("python3 checks/gate.py\n# правка\n", encoding="utf-8")
        problems.append(("правка run.sh меняет ключ", cache_key(tmp) != base_key))
        (tmp / "run.sh").write_text("python3 checks/gate.py\n", encoding="utf-8")

        art = json.loads(CACHE.read_text(encoding="utf-8"))
        art["key"] = "f" * 64
        CACHE.write_text(json.dumps(art), encoding="utf-8")
        rc, out = run()
        problems.append(("чужой ключ — miss и полный прогон",
                         rc == 0 and "TREE_CONTRACT_CACHE: hit" not in out
                         and "TREE_CONTRACT_CACHE: miss" in out))

        (checks / "orphan_new.py").write_text("", encoding="utf-8")
        rc, out = run()
        problems.append(("planted-дефект красный через кэш",
                         rc == 1 and "T1" in out and "красный прогон не кэшируется" in out))
        art = json.loads(CACHE.read_text(encoding="utf-8"))
        problems.append(("красный прогон артефакт не перезаписал", art.get("key") == base_key))

        (checks / "orphan_new.py").unlink()
        rc, out = run()
        problems.append(("после отката — снова хит",
                         rc == 0 and "TREE_CONTRACT_CACHE: hit" in out))

        art = json.loads(CACHE.read_text(encoding="utf-8"))
        art["status"] = {k: "orphan" for k in art["status"]}
        CACHE.write_text(json.dumps(art), encoding="utf-8")
        rc, out = run()
        problems.append(("порча артефакта ловится аудитом",
                         rc == 1 and "не прошёл аудит" in out))
    finally:
        CACHE, ROOT = saved["CACHE"], saved["ROOT"]
    ok = True
    for name, good in problems:
        print(f"  {'ok  ' if good else 'FAIL'} {name}")
        ok = ok and good
    return 0 if ok else 1


def main(argv: list[str], root: pathlib.Path | None = None) -> int:
    if "--selftest" in argv:
        result = selftest()
        print(f"selftest: {'ok' if result == 0 else 'провал'}")
        return result
    root = root or ROOT
    if "--write-legacy" in argv:
        run = (root / "run.sh").read_text(encoding="utf-8")
        files = {p.name for p in (root / "checks").iterdir() if p.is_file() and p.name.endswith(".py")}
        all_files = {q.name for q in (root / "checks").iterdir() if q.is_file()}
        data_files = {n for n in all_files
                      if not n.endswith(".py") and not n.endswith(".txt")}
        return write_legacy(invoked(run), imported(files, root / "checks"),
                            referenced(data_files, root / "checks"))
    errs, status = check_full(root)
    _STATUS_HOLDER.clear()
    _STATUS_HOLDER.update(status)
    if errs:
        print(f"ДЕРЕВО ПРОВЕРОК: {len(errs)} нарушений")
        for e in errs[:20]:
            print("  " + e)
        return 1
    legacy = read_legacy(root / "checks" / "LEGACY.txt")
    print(f"дерево проверок: согласовано (записей прошлого: {len(legacy)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(cli(sys.argv[1:]))
