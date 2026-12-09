#!/usr/bin/env python3
"""checks/bundle_integrity.py — целостность бандлов прогонов: что записано, то и лежит.

## Зачем

`results/experiments/*/bundle.json` — манифест прогона: список артефактов с `path`, `sha256`, `bytes`.
До 09.12 эти объявления **никто не перепроверял**: файлы могли быть перезаписаны после манифеста, и об
этом не узнал бы ни один гейт. Цена ошибки — «результат прогона», который на самом деле относится к другой
редакции кода или отчёта.

## Что проверяет

1. каждый артефакт из манифеста существует;
2. `sha256` совпадает с файлом — с точностью до переводов строк (`lab/validators/sha_eol.py`: `raw`/`lf`/`crlf`).
   Иначе нормализация корпуса (цикл 895) краснила бы законные заморозки;
3. `bytes` совпадает с одной из трёх форм размера (сырой / LF / CRLF);
4. **дрейф разрешён только поимённо.** Если объявление не сходится, пара `(bundle, path)` обязана быть в
   `lab/bundle-integrity-known.json` — с причиной, коммитом, который переписал артефакт, и **текущими**
   наблюдаемыми значениями. Не совпало наблюдаемое — красный: значит артефакт правили ещё раз, и запись
   устарела;
5. **запись не может быть мёртвой.** Если пара уже сходится (дрейф устранён), запись красная — иначе
   список превращается в свалку исключений;
6. причина у записи непустая, а `touched_commit` — реальный коммит, который отличается от коммита
   манифеста. Это делает причину проверяемой, а не «честным словом».

Чего чек НЕ делает: не запускает прогоны, не пересчитывает результаты, не правит манифесты. Он отвечает
на один вопрос — можно ли верить, что объявленные байты на месте.

## Использование

    python3 checks/bundle_integrity.py
    python3 checks/bundle_integrity.py --selftest
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
LEDGER = "lab/bundle-integrity-known.json"


def _sha_eol():
    spec = importlib.util.spec_from_file_location("sha_eol", REPO / "lab/validators/sha_eol.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


SHA = _sha_eol()


def normalised_sha(path: pathlib.Path, fields: set[str]) -> str:
    """sha256 канонического JSON, в котором названные поля заменены на `VOLATILE`.

    Это проверяемое утверждение, а не проза: запись о дрейфе говорит «отличается только
    `wall_seconds`», и чек может это подтвердить. Иначе причина в реестре была бы честным словом.
    """
    import hashlib

    try:
        obj = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return ""

    def scrub(node):
        if isinstance(node, dict):
            return {k: ("VOLATILE" if k in fields else scrub(v)) for k, v in node.items()}
        if isinstance(node, list):
            return [scrub(v) for v in node]
        return node

    canon = json.dumps(scrub(obj), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode()).hexdigest()


def git(*args: str, root: pathlib.Path = REPO) -> str:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True).stdout.strip()


def size_forms(path: pathlib.Path) -> set[int]:
    try:
        data = path.read_bytes()
    except OSError:
        return set()
    lf = data.replace(b"\r\n", b"\n")
    return {len(data), len(lf), len(lf.replace(b"\n", b"\r\n"))}


def check(root: pathlib.Path, ledger: dict, use_git: bool = True) -> list[str]:
    bad: list[str] = []
    entries = {(e.get("bundle"), e.get("path")): e for e in (ledger.get("known") or [])}
    seen: set[tuple[str, str | None]] = set()

    bundles = sorted(root.glob("results/experiments/*/bundle.json"))
    if not bundles:
        return ["в results/experiments нет ни одного bundle.json — проверять нечего"]

    artifacts = 0
    known_used = 0
    for bundle in bundles:
        rel_bundle = str(bundle.relative_to(root))
        try:
            doc = json.loads(bundle.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            bad.append(f"{rel_bundle}: не читается ({exc})")
            continue
        manifest_commit = git("log", "-1", "--format=%H", "--", rel_bundle, root=root) if use_git else ""
        for a in doc.get("artifacts") or []:
            artifacts += 1
            rel = str(a.get("path") or "")
            target = root / rel
            tag = f"{rel_bundle} :: {rel}"
            if not target.is_file():
                bad.append(f"{tag}: артефакт объявлен, а файла нет")
                continue
            sha_ok = SHA.match(target, a.get("sha256")) != "mismatch"
            size_ok = a.get("bytes") in size_forms(target)
            if sha_ok and size_ok:
                continue

            entry = entries.get((rel_bundle, rel))
            if entry is None:
                bad.append(f"{tag}: объявление не сходится и дрейф не назван "
                           f"(sha {'ok' if sha_ok else 'нет'}, bytes {'ok' if size_ok else 'нет'})")
                continue
            known_used += 1
            seen.add((rel_bundle, rel))
            if not (entry.get("reason") or "").strip():
                bad.append(f"{tag}: дрейф назван, но причина пустая")
            if entry.get("declared_sha256") != a.get("sha256"):
                bad.append(f"{tag}: в записи объявлен другой sha — манифест переписан, запись устарела")
            fields = entry.get("volatile_fields")
            if fields:
                # названное вольное поле (например, `wall_seconds`) — единственное, что может
                # меняться; всё остальное обязано совпасть в нормализованном виде
                claimed = entry.get("normalised_sha256") or ""
                if not claimed:
                    bad.append(f"{tag}: названы вольные поля, а нормализованный sha не записан")
                elif normalised_sha(target, set(fields)) != claimed:
                    bad.append(f"{tag}: изменилось не только {sorted(fields)} — "
                               f"нормализованный sha не совпал")
            else:
                observed = SHA.digests(target).get("raw")
                if entry.get("observed_sha256") != observed:
                    bad.append(f"{tag}: артефакт правили ещё раз — запись описывает прежнюю редакцию")
                if entry.get("observed_bytes") != target.stat().st_size:
                    bad.append(f"{tag}: размер снова другой — запись устарела")
            touched = entry.get("touched_commit") or ""
            if not touched or touched == entry.get("manifest_commit"):
                bad.append(f"{tag}: не назван коммит, который переписал артефакт после манифеста")
            elif use_git:
                real = git("log", "-1", "--format=%H", "--", rel, root=root)[:12]
                if real != touched:
                    bad.append(f"{tag}: последняя правка не {touched}, а {real or 'нет'} — причина неверна")
                if manifest_commit and touched == manifest_commit[:12]:
                    bad.append(f"{tag}: артефакт и манифест правлены одним коммитом — это не дрейф")

    for key, entry in entries.items():
        if key not in seen:
            bad.append(f"{key[0]} :: {key[1]}: запись о дрейфе есть, а дрейфа нет — исключение просрочено")
    if not bad:
        print(f"BUNDLES: {len(bundles)} бандлов, {artifacts} артефактов, "
              f"названного дрейфа {known_used}")
    return bad


def load_ledger(root: pathlib.Path) -> dict:
    return json.loads((root / LEDGER).read_text(encoding="utf-8"))


def selftest() -> list[str]:
    import tempfile

    problems: list[str] = []
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "results/experiments/E1").mkdir(parents=True)
        art = root / "art.py"
        art.write_text("print('a')\n", encoding="utf-8")
        lf_sha = SHA.digests(art)["lf"]

        def bundle(declared_sha: str, declared_bytes: int) -> None:
            (root / "results/experiments/E1/bundle.json").write_text(json.dumps({
                "task": "E1",
                "artifacts": [{"path": "art.py", "sha256": declared_sha, "bytes": declared_bytes}],
            }), encoding="utf-8")

        def ledger(entries: list[dict]) -> None:
            target = root / LEDGER
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps({"known": entries}), encoding="utf-8")

        # 1. всё сходится (sha в LF-форме, размер сырой)
        bundle(lf_sha, art.stat().st_size)
        ledger([])
        if check(root, load_ledger(root), use_git=False):
            problems.append("честный бандл (sha в LF-форме) не проходит")

        # 2. настоящий дрейф без записи — красный
        art.write_text("print('b')\n", encoding="utf-8")
        if not check(root, load_ledger(root), use_git=False):
            problems.append("необъявленный дрейф не краснеет")

        # 3. дрейф с записью и причиной — проходит
        observed = SHA.digests(art)["raw"]
        entry = {"bundle": "results/experiments/E1/bundle.json", "path": "art.py",
                 "declared_sha256": lf_sha, "observed_sha256": observed,
                 "declared_bytes": art.stat().st_size, "observed_bytes": art.stat().st_size,
                 "manifest_commit": "aaaa", "touched_commit": "bbbb",
                 "reason": "перезаписано коммитом bbbb после манифеста"}
        ledger([dict(entry)])
        if check(root, load_ledger(root), use_git=False):
            problems.append("названный дрейф с причиной не проходит")

        # 4. запись без причины — красный
        ledger([dict(entry, reason="")])
        if not check(root, load_ledger(root), use_git=False):
            problems.append("запись без причины не краснеет")

        # 5. запись описывает прежнюю редакцию — красный
        art.write_text("print('c')\n", encoding="utf-8")
        ledger([dict(entry)])
        if not check(root, load_ledger(root), use_git=False):
            problems.append("устаревшая запись (артефакт правили ещё раз) не краснеет")

        # 6. мёртвая запись (дрейфа нет) — красный
        bundle(SHA.digests(art)["raw"], art.stat().st_size)
        ledger([dict(entry, observed_sha256=SHA.digests(art)["raw"])])
        if not check(root, load_ledger(root), use_git=False):
            problems.append("просроченное исключение не краснеет")

        # 7a. запись с нормализацией: поле названо верно — проходит
        data = root / "data.json"
        data.write_text(json.dumps({"wall_seconds": 1.0, "verdict": "ok"}), encoding="utf-8")
        (root / "results/experiments/E1/bundle.json").write_text(json.dumps({
            "task": "E1", "artifacts": [{"path": "data.json", "sha256": "0" * 64,
                                          "bytes": data.stat().st_size}]}), encoding="utf-8")
        norm = normalised_sha(data, {"wall_seconds"})
        ledger([{"bundle": "results/experiments/E1/bundle.json", "path": "data.json",
                 "declared_sha256": "0" * 64, "observed_sha256": SHA.digests(data)["raw"],
                 "declared_bytes": data.stat().st_size, "observed_bytes": data.stat().st_size,
                 "manifest_commit": "aaaa", "touched_commit": "bbbb", "reason": "только время",
                 "volatile_fields": ["wall_seconds"], "normalised_sha256": norm}])
        if check(root, load_ledger(root), use_git=False):
            problems.append("названный volatile-дрейф с верным нормализованным sha не проходит")
        # 7b. поле вне названных изменилось — красный
        data.write_text(json.dumps({"wall_seconds": 1.0, "verdict": "changed"}), encoding="utf-8")
        ledger([{"bundle": "results/experiments/E1/bundle.json", "path": "data.json",
                 "declared_sha256": "0" * 64, "observed_sha256": SHA.digests(data)["raw"],
                 "declared_bytes": data.stat().st_size, "observed_bytes": data.stat().st_size,
                 "manifest_commit": "aaaa", "touched_commit": "bbbb", "reason": "только время",
                 "volatile_fields": ["wall_seconds"], "normalised_sha256": norm}])
        if not check(root, load_ledger(root), use_git=False):
            problems.append("правка поля вне названных volatile_fields не краснеет")

        # 8. нет коммита, который переписал артефакт — красный
        bundle("0" * 64, art.stat().st_size)
        ledger([dict(entry, observed_sha256=SHA.digests(art)["raw"],
                     observed_bytes=art.stat().st_size,
                     touched_commit=entry["manifest_commit"])])
        if not check(root, load_ledger(root), use_git=False):
            problems.append("запись без отдельного коммита не краснеет")
    return problems


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Целостность бандлов прогонов")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print(f"РАСХОЖДЕНИЕ: {p}")
        print("bundle_integrity selftest %s"
              % ("passed" if not problems else "FAILED (%d)" % len(problems)))
        return 0 if not problems else 1

    try:
        ledger = load_ledger(REPO)
    except (OSError, ValueError) as exc:
        print(f"BUNDLES: не читается {LEDGER}: {exc}")
        return 1
    bad = check(REPO, ledger)
    if not bad:
        return 0
    print(f"BUNDLES: {len(bad)} проблем")
    for b in bad[:20]:
        print(f"  {b}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
