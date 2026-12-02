#!/usr/bin/env python3
"""checks/audit_append_only.py - P-12: журнал аудита неизменяем, а не «на честном слове».

Проблема (docs/plans/PLAN-DOCS-TO-CODE-2026-12-01.md, P-12): AGENT_LOG.md
12 619 строк, но ни один чек не проверяет, что прошлые записи не переписаны.
checks/log_check.py проверяет только свежесть (журнал не отстал от HEAD).

Два режима, потому что это разные вопросы:

  range (по умолчанию, для гейта) -- «ничего не потеряно навсегда»:
    берём версию файла N коммитов назад и требуем, чтобы каждая её непустая
    строка встречалась в HEAD не меньшее число раз. Перестановка и перенос
    строки не краснят (merge двух агентов), а правка/удаление -- краснят.
    Именно это значит «immutable audit trail»: содержимое не исчезает.

  per-commit (аудит, не гейт) -- «каждый коммит только дописывает»:
    для каждого коммита новая версия обязана начинаться с байтов старой.
    Merge-коммиты по умолчанию пропускаются: конкурентная вставка двух
    агентов даёт законную перестановку. --merges check включает и их.

Замер на master 006fabbc: range --commits 50 -> 0 потерь (12 478 строк базы
целиком есть в HEAD); per-commit -> 1 перестановка (8d10b365, lit-218
перенесён, содержимое сохранено) -- она в allowlist.

Запуск:
    python3 checks/audit_append_only.py                    # range, 50 версий
    python3 checks/audit_append_only.py --mode per-commit  # аудит по коммитам
    python3 checks/audit_append_only.py --commits 200
    python3 checks/audit_append_only.py --allowlist lab/policy/audit-append-only-allowlist.json
    python3 checks/audit_append_only.py --selftest

rc=0 ок; rc=1 потеря/перезапись; rc=2 ошибка окружения. Только чтение.
"""
from __future__ import annotations

import argparse
import collections
import json
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_PATH = "docs/agent/AGENT_LOG.md"
DEFAULT_ALLOWLIST = "lab/policy/audit-append-only-allowlist.json"


def _git(root: Path, *args: str) -> bytes:
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("git " + " ".join(args) + ": " + r.stderr.decode("utf-8", "replace").strip())
    return r.stdout


def _show(root: Path, rev: str, rel: str) -> bytes | None:
    r = subprocess.run(["git", "-C", str(root), "show", rev + ":" + rel], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def _norm(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n")


#: Маркеры конфликта слияния — это МУСОР, а не записи журнала.
#: Их появление означает, что кто-то влил конфликт в файл; их удаление — УБОРКА.
#: Считать уборку «переписыванием истории» неверно: чекер тогда защищает мусор
#: и даёт ложный красный. Найдено на живом дереве 02.12:
#:   FAIL потеряна строка (x1): '======='
#:   FAIL потеряна строка (x1): '>>>>>>> parent of 9e480de (...)'
#: при том, что это ровно строки, удалённые `checks/no_conflict_markers.py`.
MIN_CHECKED = 10

_CONFLICT_MARKERS = (
    b"<<<<<<<", b"=======", b">>>>>>>", b"|||||||",
)


def _is_conflict_marker(line: bytes) -> bool:
    """Строка является маркером слияния (целиком или с префиксом)?."""
    t = line.strip()
    return any(t == m or t.startswith(m) for m in _CONFLICT_MARKERS)


def _lines(b: bytes) -> list[bytes]:
    return [x for x in _norm(b).split(b"\n") if x.strip()]


def _first_diff(old: bytes, new: bytes) -> tuple[int, bytes, bytes]:
    old_l, new_l = old.split(b"\n"), new.split(b"\n")
    for i, (a, b) in enumerate(zip(old_l, new_l), 1):
        if a != b:
            return i, a, b
    return min(len(old_l), len(new_l)) + 1, b"", b""


def load_allowlist(path: Path | None) -> dict[str, str]:
    if not path or not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"WARN: allowlist {path}: {e}", file=sys.stderr)
        return {}
    rows = data.get("allowed", data) if isinstance(data, dict) else data
    out: dict[str, str] = {}
    for row in rows:
        if isinstance(row, str):
            out[row] = "без причины"
        elif isinstance(row, dict) and row.get("commit"):
            out[str(row["commit"])] = str(row.get("reason", "без причины"))
    return out


def audit_range(root: Path, rel: str, commits: int) -> dict:
    shas = _git(root, "log", "--format=%H", "-n", str(commits), "--", rel).decode().split()
    if not shas:
        return {"mode": "range", "checked": 0, "violations": [], "reorder": False}
    base = shas[-1]
    a = _show(root, base, rel) or b""
    b = _show(root, "HEAD", rel) or b""
    ca, cb = collections.Counter(_lines(a)), collections.Counter(_lines(b))
    # Маркеры конфликта не считаем потерянными записями: их удаление — уборка,
    # а не переписывание истории. Без этой фильтрации чекер даёт ЛОЖНЫЙ КРАСНЫЙ.
    dropped = collections.Counter({ln: n for ln, n in (ca - cb).items() if _is_conflict_marker(ln)})
    if dropped:
        print(f"  INFO: маркеров слияния убрано: {sum(dropped.values())} "
              f"(уборка, не потеря записи)")
    missing = collections.Counter({ln: n for ln, n in (ca - cb).items()
                                  if not _is_conflict_marker(ln)})
    violations = []
    if missing:
        total = sum(missing.values())
        for line, n in list(missing.items())[:20]:
            violations.append({"line": line, "count": n,
                               "old_len": len(a), "new_len": len(b)})
        violations[0]["missing_total"] = total
    return {"mode": "range", "checked": len(shas), "base": base,
            "violations": violations,
            "reorder": not _norm(b).startswith(_norm(a)),
            "old_len": len(a), "new_len": len(b)}


def audit_per_commit(root: Path, rel: str, commits: int, merges: str) -> dict:
    shas = _git(root, "log", "--format=%H", "-n", str(commits), "--", rel).decode().split()
    checked = skipped_merges = 0
    violations: list[dict] = []
    for sha in shas:
        new = _show(root, sha, rel)
        if new is None:
            continue
        parents = _git(root, "rev-list", "--parents", "-n", "1", sha).decode().split()[1:]
        if len(parents) > 1 and merges == "skip":
            skipped_merges += 1
            continue
        olds = [(p, _show(root, p, rel)) for p in parents]
        olds = [(p, o) for p, o in olds if o is not None]
        if not olds:
            continue
        checked += 1
        nn = _norm(new)
        if any(nn.startswith(_norm(o)) for _, o in olds):
            continue
        parent, old = olds[0]
        line, x, y = _first_diff(_norm(old), nn)
        violations.append({"commit": sha, "parent": parent, "line": line,
                           "old": x.decode("utf-8", "replace")[:160],
                           "new": y.decode("utf-8", "replace")[:160],
                           "old_len": len(old), "new_len": len(new)})
    return {"mode": "per-commit", "checked": checked, "commits": len(shas),
            "skipped_merges": skipped_merges, "violations": violations}


def report(result: dict, rel: str, allowed: dict[str, str], limit: int = 10) -> int:
    mode = result["mode"]
    v = result["violations"]
    print(f"audit_append_only[{mode}]: {rel}: проверено {result.get('checked', 0)}")
    if mode == "range":
        if result.get("reorder"):
            print("  INFO: версия-база не является префиксом HEAD (перестановка при merge) — не провал")
        for row in v:
            print(f"  FAIL потеряна строка (x{row['count']}): {row['line'].decode('utf-8','replace')[:200]!r}")
        if v:
            print(f"  размер: {result['old_len']} -> {result['new_len']} байт; "
                  f"потеряно строк: {v[0].get('missing_total', len(v))}")
    else:
        if result.get("skipped_merges"):
            print(f"  INFO: merge-коммитов пропущено: {result['skipped_merges']}")
        for row in v:
            c = row["commit"]
            reason = allowed.get(c) or allowed.get(c[:8])
            if reason:
                print(f"  ALLOW {c[:8]} (строка {row['line']}): {reason}")
                continue
            print(f"  FAIL {c[:8]} (родитель {row['parent'][:8]}), строка {row['line']}")
            print(f"       было: {row['old']!r}")
            print(f"       стало: {row['new']!r}")
    bad = [r for r in v if not (mode == "per-commit" and
           (allowed.get(r["commit"]) or allowed.get(r["commit"][:8])))]
    if mode == "range":
        bad = v
    if bad:
        print("APPEND_ONLY_RED: прошлые записи переписаны/удалены")
        return 1
    # Fail-closed на НЕДОСТАТОЧНОЙ ист��рии.
    # shallow clone (CI: actions/checkout default fetch-depth=1) даёт checked=1,
    # и старый код печатал GREEN — гейт зеленел от того, что НЕ ВИДИТ данных.
    # Это хуже красного: красный замечают, ложный зелёный — нет.
    checked = int(result.get("checked", 0))
    if checked < MIN_CHECKED:
        print(f"APPEND_ONLY_NOT_VERIFIABLE: проверено {checked} из нужных {MIN_CHECKED}"
              f" — история недоступна (shallow clone?)")
        print("  это НЕ зелёный: запусти `git fetch --unshallow` или fetch-depth: 50")
        return 2
    print("APPEND_ONLY_GREEN")
    return 0


def _commit(repo: Path, msg: str) -> str:
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t",
                    "commit", "-q", "-m", msg], check=True, capture_output=True)
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                          capture_output=True, text=True, check=True).stdout.strip()


def selftest() -> int:
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        f = repo / "log.md"
        f.write_text("one\ntwo\n", encoding="utf-8")
        c1 = _commit(repo, "c1")
        f.write_text("one\ntwo\nthree\n", encoding="utf-8")
        _commit(repo, "c2 append")
        if audit_range(repo, "log.md", 10)["violations"]:
            print("selftest FAIL: range счёл дописывание потерей")
            return 1
        f.write_text("one\nTWO\nthree\n", encoding="utf-8")
        c3 = _commit(repo, "c3 rewrite")
        rng = audit_range(repo, "log.md", 10)
        if not rng["violations"]:
            print("selftest FAIL: range не поймал постоянную перезапись")
            return 1
        per = audit_per_commit(repo, "log.md", 10, "skip")
        if len(per["violations"]) != 1 or not per["violations"][0]["commit"].startswith(c3[:8]):
            print("selftest FAIL: per-commit не поймал перезапись", per["violations"])
            return 1
        allowed = {c3: "тест: разрешено"}
        if report(per, "log.md", allowed) != 0:
            print("selftest FAIL: allowlist не снял нарушение")
            return 1
        print(f"selftest OK: range и per-commit ловят перезапись {c3[:8]}, allowlist работает")
        return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="append-only аудит журнала")
    ap.add_argument("--path", default=DEFAULT_PATH)
    ap.add_argument("--commits", type=int, default=50)
    ap.add_argument("--mode", choices=("range", "per-commit"), default="range")
    ap.add_argument("--merges", choices=("skip", "check"), default="skip")
    ap.add_argument("--allowlist", default=DEFAULT_ALLOWLIST)
    ap.add_argument("--root", default=".")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    root = Path(args.root).resolve()
    rel = str(Path(args.path))
    try:
        if args.mode == "range":
            result = audit_range(root, rel, args.commits)
        else:
            result = audit_per_commit(root, rel, args.commits, args.merges)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    if result.get("checked", 0) == 0:
        print(f"SKIP: {rel} не менялся в последних {args.commits} версиях")
        return 0
    allowed = load_allowlist(root / args.allowlist) if args.mode == "per-commit" else {}
    return report(result, rel, allowed)


if __name__ == "__main__":
    sys.exit(main())
