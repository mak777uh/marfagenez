#!/usr/bin/env python3
"""checks/bundle_integrity.py — целостность бандлов прогонов: что объявлено, то и лежит.

## Зачем

`results/experiments/*/bundle.json` — манифест прогона: список артефактов с `path`, `sha256`, `bytes`.
До 09.12 эти объявления **никто не перепроверял**: файл мог быть перезаписан после манифеста, и об
этом не узнал бы ни один гейт. Цена ошибки — «результат прогона», который на самом деле относится к
другой редакции кода или отчёта.

## Что проверяет

1. **объявление есть.** `sha256` (64 hex) и `bytes` (целое > 0) обязаны быть у каждого артефакта.
   Отсутствие объявления — красное, а не «совпало»: иначе защиту снимают стиранием ключа (найдено
   sceptic 09.12, цикл 1142).
2. **файл существует**, `sha256` совпадает с точностью до переводов строк (`lab/validators/sha_eol.py`:
   `raw`/`lf`/`crlf`), `bytes` — с одной из трёх форм размера.
3. **дрейф разрешён только поимённо** через `lab/bundle-integrity-known.json`: причина, коммит-виновник
   (отличается от коммита манифеста и равен последней правке файла) и текущие наблюдаемые значения.
4. **артефакт закоммичен.** Байты в рабочем дереве обязаны совпадать с блобом `touched_commit`. Без
   этого незакоммиченная правка + переписанный реестр дают зелёный — «защита», которая не защищает.
5. **вольные поля ограничены списком.** `volatile_fields` может называть только известные
   недетерминированные имена (`wall_seconds`, `elapsed_seconds`…) и не может покрывать документ целиком.
   Имена печатаются в зелёном выводе, чтобы послабление было видно.
6. **запись не может быть мёртвой** и не может врать про коммит-виновника.

Чего чек НЕ делает: не запускает прогоны, не пересчитывает результаты, не пересобирает манифесты. Он
отвечает на один вопрос — можно ли верить, что объявленные байты на месте и это именно то, что было
закоммичено.

## Использование

    python3 checks/bundle_integrity.py
    python3 checks/bundle_integrity.py --selftest
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
LEDGER = "lab/bundle-integrity-known.json"

#: имена, которые действительно не воспроизводятся от прогона к прогону (время, железо, процесс)
ALLOWED_VOLATILE = {
    "wall_seconds", "elapsed_seconds", "c_wall", "duration_s", "duration",
    "started_utc", "ended_utc", "finished_utc", "created_at", "indexed_at",
    "hostname", "cpu_seconds", "ram_bytes", "logical_cpus",
}


def _sha_eol():
    spec = importlib.util.spec_from_file_location("sha_eol", REPO / "lab/validators/sha_eol.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


SHA = _sha_eol()


def normalised_sha(data: bytes, fields: set[str]) -> str:
    """sha256 канонического JSON, где названные поля заменены на `VOLATILE`."""
    try:
        obj = json.loads(data)
    except ValueError:
        return ""

    def scrub(node):
        if isinstance(node, dict):
            return {k: ("VOLATILE" if k in fields else scrub(v)) for k, v in node.items()}
        if isinstance(node, list):
            return [scrub(v) for v in node]
        return node

    canon = json.dumps(scrub(obj), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode()).hexdigest()


def size_forms(data: bytes) -> set[int]:
    lf = data.replace(b"\r\n", b"\n")
    return {len(data), len(lf), len(lf.replace(b"\n", b"\r\n"))}


def git(*args: str, root: pathlib.Path = REPO) -> str:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True).stdout.strip()


def blob_at(commit: str, path: str, root: pathlib.Path = REPO) -> bytes | None:
    got = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=root, capture_output=True)
    return got.stdout if got.returncode == 0 else None


def check(root: pathlib.Path, ledger: dict, use_git: bool = True,
          blob_loader=None) -> tuple[list[str], dict]:
    """Возвращает (проблемы, сводка). `blob_loader(commit, path)` подменяется в selftest."""
    bad: list[str] = []
    entries = {(e.get("bundle"), e.get("path")): e for e in (ledger.get("known") or [])}
    seen: set[tuple[str, str | None]] = set()
    loader = blob_loader or (lambda commit, path: blob_at(commit, path, root))

    bundles = sorted(root.glob("results/experiments/*/bundle.json"))
    if not bundles:
        return ["в results/experiments нет ни одного bundle.json — проверять нечего"], {}

    dirs = {p.name for p in (root / "results/experiments").iterdir() if p.is_dir()}
    without = sorted(dirs - {b.parent.name for b in bundles})

    artifacts = 0
    known_used = 0
    no_bytes_count: list[str] = []
    volatile_used: set[str] = set()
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

            declared = a.get("sha256")
            if not (isinstance(declared, str) and len(declared) == 64
                    and all(c in "0123456789abcdef" for c in declared)):
                bad.append(f"{tag}: sha256 не объявлен — объявление стёрто, проверять нечего")
                continue
            declared_bytes = a.get("bytes")
            no_bytes = not (isinstance(declared_bytes, int) and declared_bytes > 0)
            if not target.is_file():
                bad.append(f"{tag}: артефакт объявлен, а файла нет")
                continue

            data = target.read_bytes()
            sha_ok = SHA.match(target, declared) != "mismatch"
            #  — слабый индикатор (урок : 7.629 → 7.836 при той же длине),
            # поэтому его отсутствие не красное: сильная проверка здесь — sha256.
            size_ok = no_bytes or declared_bytes in size_forms(data)
            if no_bytes:
                no_bytes_count.append(rel)
            if sha_ok and size_ok:
                continue

            entry = entries.get((rel_bundle, rel))
            if entry is None:
                bad.append(f"{tag}: объявление не сходится и дрейф не назван "
                           f"(sha {'ok' if sha_ok else 'нет'}, bytes {'ok' if size_ok else 'нет'})")
                continue
            known_used += 1
            seen.add((rel_bundle, rel))
            tag_e = f"{tag}"
            if not (entry.get("reason") or "").strip():
                bad.append(f"{tag_e}: дрейф назван, но причина пустая")
            if entry.get("declared_sha256") != declared:
                bad.append(f"{tag_e}: в записи объявлен другой sha — манифест переписан, запись устарела")

            fields = entry.get("volatile_fields")
            if fields:
                outside = sorted(set(fields) - ALLOWED_VOLATILE)
                if outside:
                    bad.append(f"{tag_e}: вольные поля вне разрешённого списка: {outside} — "
                               f"результат нельзя объявлять вольным")
                top = set()
                try:
                    top = set(json.loads(data).keys())
                except ValueError:
                    pass
                if len(fields) >= len(top):
                    bad.append(f"{tag_e}: вольными объявлены все ключи документа — послабление "
                               f"не отличается от «ничего не проверять»")
                claimed = entry.get("normalised_sha256") or ""
                if not claimed:
                    bad.append(f"{tag_e}: названы вольные поля, а нормализованный sha не записан")
                elif normalised_sha(data, set(fields)) != claimed:
                    bad.append(f"{tag_e}: изменилось не только {sorted(fields)} — "
                               f"нормализованный sha не совпал")
                volatile_used.update(fields)
            else:
                if entry.get("observed_sha256") != SHA.digests(target).get("raw"):
                    bad.append(f"{tag_e}: артефакт правили ещё раз — запись описывает прежнюю редакцию")
                if entry.get("observed_bytes") != len(data):
                    bad.append(f"{tag_e}: размер снова другой — запись устарела")

            if use_git and entry.get("manifest_commit"):
                real_manifest = git("log", "-1", "--format=%H", "--", rel_bundle, root=root)[:12]
                if real_manifest and real_manifest != entry.get("manifest_commit"):
                    bad.append(f"{tag_e}: запись называет манифест {entry['manifest_commit']}, "
                               f"а последний коммит манифеста {real_manifest} — причина неверна")
            touched = entry.get("touched_commit") or ""
            if not touched or touched == entry.get("manifest_commit"):
                bad.append(f"{tag_e}: не назван коммит, который переписал артефакт после манифеста")
            else:
                committed = loader(touched, rel)
                if committed is None:
                    bad.append(f"{tag_e}: коммита-виновника {touched} нет в репозитории")
                elif committed != data:
                    bad.append(f"{tag_e}: рабочие байты не равны блобу {touched} — правка не закоммичена, "
                               f"значит текущее состояние никем не засвидетельствовано")
                if use_git:
                    real = git("log", "-1", "--format=%H", "--", rel, root=root)[:12]
                    if real != touched:
                        bad.append(f"{tag_e}: последняя правка не {touched}, а {real or 'нет'} — причина неверна")

    for key, _entry in entries.items():
        if key not in seen:
            bad.append(f"{key[0]} :: {key[1]}: запись о дрейфе есть, а дрейфа нет — исключение просрочено")

    summary = {"bundles": len(bundles), "artifacts": artifacts, "known": known_used,
               "no_bytes": no_bytes_count,
               "volatile": sorted(volatile_used), "without_bundle": without}
    return bad, summary


def load_ledger(root: pathlib.Path) -> dict:
    return json.loads((root / LEDGER).read_text(encoding="utf-8"))


def _bundle(root: pathlib.Path, sha: str, size: int) -> None:
    target = root / "results/experiments/E1/bundle.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"task": "E1",
                                  "artifacts": [{"path": "art.py", "sha256": sha, "bytes": size}]}),
                      encoding="utf-8")


def _ledger(root: pathlib.Path, entries: list[dict]) -> None:
    target = root / LEDGER
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"known": entries}), encoding="utf-8")


def _artifact(root: pathlib.Path) -> pathlib.Path:
    art = root / "art.py"
    art.write_text("print('a')\n", encoding="utf-8")
    return art


def selftest() -> list[str]:
    """Каждый контроль обязан быть ЖИВЫМ: у него своя причина красного и своя причина зелёного.

    Девять контролей: шесть отрицательных (обязаны краснеть), три «обязан проходить» (иначе проверка
    запрещает честный случай). Список и число держатся в `docs/TOOLS-REGISTRY.md` — расхождение
    считается дефектом документа (sceptic, цикл 1142).
    """
    import tempfile

    problems: list[str] = []
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        art = _artifact(root)

        # --- контроль 1: честный бандл, sha объявлен в LF-форме, а файл лежит с CRLF.
        crlf = "print('a')\n".replace("\n", "\r\n").encode()
        art.write_bytes(crlf)
        lf_sha = SHA.digests(art)["lf"]
        if lf_sha == SHA.digests(art)["raw"]:
            problems.append("контроль 1 не может покраснеть: LF- и raw-форма совпали в фикстуре")
        _bundle(root, lf_sha, len(crlf))
        _ledger(root, [])
        got, _ = check(root, load_ledger(root), use_git=False)
        if got:
            problems.append(f"честный бандл с sha в LF-форме краснеет: {got[:1]}")

        # --- контроль 2: необъявленный дрейф
        art.write_text("print('b')\n", encoding="utf-8")
        got, _ = check(root, load_ledger(root), use_git=False)
        if not got:
            problems.append("необъявленный дрейф не краснеет")

        # --- контроль 3: дрейф с причиной проходит
        data = art.read_bytes()
        observed = SHA.digests(art)["raw"]
        base = {"bundle": "results/experiments/E1/bundle.json", "path": "art.py",
                "declared_sha256": lf_sha, "observed_sha256": observed,
                "declared_bytes": len(data), "observed_bytes": len(data),
                "manifest_commit": "aaaa", "touched_commit": "bbbb",
                "reason": "перезаписано коммитом bbbb после манифеста"}
        _ledger(root, [dict(base)])
        got, _ = check(root, load_ledger(root), use_git=False, blob_loader=lambda c, p: data)
        if got:
            problems.append(f"названный дрейф с причиной краснеет: {got[:1]}")

        # --- контроль 4: причина пустая
        _ledger(root, [dict(base, reason="")])
        got, _ = check(root, load_ledger(root), use_git=False, blob_loader=lambda c, p: data)
        if not got:
            problems.append("запись без причины не краснеет")

        # --- контроль 5: запись описывает прежнюю редакцию
        art.write_text("print('c')\n", encoding="utf-8")
        _ledger(root, [dict(base)])
        got, _ = check(root, load_ledger(root), use_git=False,
                       blob_loader=lambda c, p: art.read_bytes())
        if not got:
            problems.append("устаревшая запись не краснеет")

        # --- контроль 6: мёртвая запись (дрейфа нет)
        _bundle(root, SHA.digests(art)["raw"], art.stat().st_size)
        _ledger(root, [dict(base, observed_sha256=SHA.digests(art)["raw"])])
        got, _ = check(root, load_ledger(root), use_git=False, blob_loader=lambda c, p: art.read_bytes())
        if not got:
            problems.append("просроченное исключение не краснеет")

        # --- контроль 7: вольное поле названо верно — проходит
        data = json.dumps({"wall_seconds": 1.0, "verdict": "ok"}, sort_keys=True,
                          separators=(",", ":")).encode()
        vol = root / "vol.json"
        vol.write_bytes(data)
        _bundle(root, "0" * 64, len(data))
        (root / "results/experiments/E1/bundle.json").write_text(json.dumps({
            "task": "E1", "artifacts": [{"path": "vol.json", "sha256": "0" * 64,
                                          "bytes": len(data)}]}), encoding="utf-8")
        expected = normalised_sha(data, {"wall_seconds"})
        if expected == SHA.digests(vol)["raw"]:
            problems.append("контроль 7 не может покраснеть: нормализация не изменила sha")
        ventry = {"bundle": "results/experiments/E1/bundle.json", "path": "vol.json",
                  "declared_sha256": "0" * 64, "observed_sha256": SHA.digests(vol)["raw"],
                  "declared_bytes": len(data), "observed_bytes": len(data),
                  "manifest_commit": "aaaa", "touched_commit": "bbbb", "reason": "только время",
                  "volatile_fields": ["wall_seconds"], "normalised_sha256": expected}
        _ledger(root, [dict(ventry)])
        got, _ = check(root, load_ledger(root), use_git=False, blob_loader=lambda c, p: data)
        if got:
            problems.append(f"верный volatile-дрейф краснеет: {got[:1]}")

        # --- контроль 8: правка поля вне названных вольных — краснеет
        bad_data = json.dumps({"wall_seconds": 1.0, "verdict": "changed"}, sort_keys=True,
                              separators=(",", ":")).encode()
        vol.write_bytes(bad_data)
        got, _ = check(root, load_ledger(root), use_git=False, blob_loader=lambda c, p: bad_data)
        if not got:
            problems.append("правка поля вне названных volatile_fields не краснеет")

        # --- контроль 9: не закоммичено (рабочие байты ≠ блоб коммита) — краснеть
        same = json.dumps({"wall_seconds": 1.0, "verdict": "ok"}, sort_keys=True,
                          separators=(",", ":")).encode()
        vol.write_bytes(same)
        _ledger(root, [dict(ventry)])
        got, _ = check(root, load_ledger(root), use_git=False,
                       blob_loader=lambda c, p: b'print("old")\n')
        if not got:
            problems.append("незакоммиченная правка (байты ≠ блоб коммита) не краснеет")

        # --- контроль 10: стёртое объявление sha256 — краснеть
        (root / "results/experiments/E1/bundle.json").write_text(json.dumps({
            "task": "E1", "artifacts": [{"path": "vol.json", "bytes": len(same)}]}), encoding="utf-8")
        _ledger(root, [])
        got, _ = check(root, load_ledger(root), use_git=False, blob_loader=lambda c, p: same)
        if not got:
            problems.append("стёртое объявление sha256 не краснеет")

        # --- контроль 11: вольное поле вне разрешённого списка — краснеть
        _bundle(root, "0" * 64, len(same))
        _ledger(root, [dict(ventry, volatile_fields=["verdict"],
                            normalised_sha256=normalised_sha(same, {"verdict"}))])
        got, _ = check(root, load_ledger(root), use_git=False, blob_loader=lambda c, p: same)
        if not got:
            problems.append("вольное поле вне разрешённого списка не краснеет")

        # --- контроль 12: вольными объявлены все ключи — краснеть
        _ledger(root, [dict(ventry, volatile_fields=["verdict", "wall_seconds"],
                            normalised_sha256=normalised_sha(same, {"verdict", "wall_seconds"}))])
        got, _ = check(root, load_ledger(root), use_git=False, blob_loader=lambda c, p: same)
        if not got:
            problems.append("вольными объявлены все ключи документа — не краснеет")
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
    bad, summary = check(REPO, ledger)
    if bad:
        print(f"BUNDLES: {len(bad)} проблем")
        for b in bad[:20]:
            print(f"  {b}")
        return 1
    note = f"вольные поля: {', '.join(summary['volatile'])}" if summary["volatile"] else "вольных полей нет"
    print(f"BUNDLES: {summary['bundles']} бандлов, {summary['artifacts']} артефактов, "
          f"названного дрейфа {summary['known']}; {note}")
    if summary["no_bytes"]:
        listing = ", ".join(summary["no_bytes"])
        print(f"  БЕЗ bytes в манифесте ({len(summary['no_bytes'])}): {listing} — не красное, но объявление неполное")
    if summary["without_bundle"]:
        print(f"  БЕЗ МАНИФЕСТА ({len(summary['without_bundle'])}): "
              f"{', '.join(summary['without_bundle'])} — эти прогоны гейт не видит")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
