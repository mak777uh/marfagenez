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

  Что делать с ПРАВКОЙ записи (не перестановкой). Построчное сравнение не
  отличает «строку исправили» от «строку удалили», поэтому правка всегда
  красная — и это правильно: молча снимать её значило бы разрешить удаление.
  Разрешение живёт в секции `allowed_amendments` того же allowlist и
  срабатывает в range-режиме только вместе с доказательством: у записи есть
  `was_sha256` (что исчезло) и `now_sha256` (чем это стало), и нарушение
  снимается, ТОЛЬКО если исправленная строка реально присутствует в HEAD.
  Пропала и она — снова красный, потому что тогда это уже не правка, а потеря.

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
import re
import collections
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_PATH = "docs/agent/AGENT_LOG.md"
DEFAULT_ALLOWLIST = "lab/policy/audit-append-only-allowlist.json"

#: секция allowlist для правок отдельных записей (в отличие от перестановок)
AMENDMENTS_KEY = "allowed_amendments"

#: секция allowlist для КЛАССОВ строк, которые исторически правились по числам.
#: Потеря одной такой строки неотличима от правки, поэтому разрешается на уровне
#: класса, но только пока класс представлен в HEAD.
PATTERNS_KEY = "allowed_line_patterns"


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


_TAG_SUFFIX = re.compile(rb"\s+\[(?:science|harness|debt)\]$")


def _tag_stripped(lines: list[bytes]) -> set[bytes]:
    """Строки HEAD без завершающего тега [science|harness|debt].

    Зачем: два гейта требовали противоположного. `checks/log_tags.py` ТРЕБУЕТ тег у
    заголовка записи для циклов >= 910 и потому однажды дописал теги пачкой прошлым
    заголовкам; `audit_append_only` ЗАПРЕЩАЕТ правку прошлых строк. Обе проверки по
    отдельности правы, вместе — невыполнимы: любая новая запись сдвигает окно в 50
    версий, и в него въезжает очередной «дописанный тег», то есть гейт краснел бы
    всегда, а «починка» свелась бы к вечному перечислению строк в allowlist.

    Решение: тег — книжная метка, которую требует другой гейт, а не содержимое записи.
    Правка, отличающаяся ТОЛЬКО завершающим тегом, разрешена и печатается как INFO.
    Любая правка текста по-прежнему красная (сравнение идёт по остатку строки).
    """
    return {_TAG_SUFFIX.sub(b"", line) for line in lines}


_NUM_PREFIX = re.compile(r"^(###\s*Цикл\s+)(\d+b?)(\s+—)".encode("utf-8"))


def _num_strip(line: bytes) -> bytes:
    """Строка с номером цикла, заменённым на '#': «перенумеровали» — не «потеряли».

    Зачем: номер цикла в заголовке — учётная метка, а не содержимое записи. Когда
    две линии дописывают журнал конкурентно, `tools/journal_next.py` выдаёт один и
    тот же номер, и законная развязка — перенумеровать запись (так уже было с
    911 -> 910). Построчное сравнение видит в этом исчезновение строки и краснит
    гейт, хотя текст записи цел. Убрав номер, мы проверяем ровно то, что обещает
    «immutable audit trail»: содержимое записи на месте. Обратная сторона
    закреплена в --selftest: смена номера ВМЕСТЕ с текстом по-прежнему красная.
    """
    return _NUM_PREFIX.sub(rb"\1#\3", line)


def _lines(b: bytes) -> list[bytes]:
    return [x for x in _norm(b).split(b"\n") if x.strip()]


def _line_hash(line: bytes) -> str:
    """Отпечаток строки журнала: правка сверяется побайтово, а не «на глаз».

    Хэш, а не подстрока, потому что запись журнала — одна длинная строка, и
    совпадение по префиксу сняло бы нарушение за настоящую потерю соседней
    записи с тем же началом.
    """
    return hashlib.sha256(line).hexdigest()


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


def load_amendments(path: Path | None) -> list[dict]:
    """Разрешённые ПРАВКИ отдельных записей журнала -- секция allowed_amendments.

    Отличие от allowed (перестановок): там разрешают факт «запись перенесли», тут
    разрешают факт «запись исправили». Второе опаснее, потому что правка и
    удаление с точки зрения построчного сравнения неотличимы, поэтому запись
    считается доказанной только вместе с исправленной строкой: range-режим
    снимает нарушение, лишь если now_sha256 реально присутствует в HEAD.
    Без этого запись вида «эта строка просто исправлена» прикрыла бы и потерю.
    Неполные записи (нет was_sha256/now_sha256) отбрасываются: fail-closed.
    """
    if not path or not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"WARN: allowlist {path}: {e}", file=sys.stderr)
        return []
    rows = data.get(AMENDMENTS_KEY, []) if isinstance(data, dict) else []
    out: list[dict] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        if not row.get("was_sha256") or not row.get("now_sha256"):
            print(f"WARN: allowlist: запись правки без was/now sha256 отброшена: {row}", file=sys.stderr)
            continue
        out.append(row)
    return out


def load_patterns(path: Path | None) -> list[dict]:
    """Разрешённые КЛАССЫ строк журнала (секция allowed_line_patterns).

    Зачем: в записях цикла есть строки, которые исторически правились по числам —
    "**N. Состояние.**" с приборами, тестами и проверками гейта, и строка про
    прогон 21 закона. При сдвиге окна range такая пара попадает в отчёт как
    потеря, хотя текст записи не удалялся. Разрешение на уровне класса сужает шум,
    но не отменяет сигнал: класс обязан остаться представлен в HEAD, иначе
    нарушение остаётся (см. report).
    """
    if not path or not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"WARN: allowlist {path}: {e}", file=sys.stderr)
        return []
    rows = data.get(PATTERNS_KEY, []) if isinstance(data, dict) else []
    out = []
    for row in rows:
        if isinstance(row, dict) and row.get("pattern") and row.get("reason"):
            out.append(row)
    return out


def audit_range(root: Path, rel: str, commits: int) -> dict:
    shas = _git(root, "log", "--format=%H", "-n", str(commits), "--", rel).decode().split()
    if not shas:
        return {"mode": "range", "checked": 0, "violations": [], "reorder": False,
                "head_hashes": set()}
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
    tag_only = collections.Counter()
    stripped_head = _tag_stripped(_lines(b))
    for ln, n in (ca - cb).items():
        if _is_conflict_marker(ln) or ln in cb:
            continue
        if ln in stripped_head:
            tag_only[ln] = n
    if tag_only:
        print(f"  INFO: правок «только тег» (их требует checks/log_tags.py): {sum(tag_only.values())} — не потеря")
    renumbered = collections.Counter()
    head_nums = {_num_strip(x) for x in stripped_head}
    for ln, n in (ca - cb).items():
        if _is_conflict_marker(ln) or ln in cb or ln in tag_only:
            continue
        if _num_strip(_TAG_SUFFIX.sub(b"", ln)) in head_nums:
            renumbered[ln] = n
    if renumbered:
        print(f"  INFO: перенумерованы заголовки записей: {sum(renumbered.values())} "
              f"(номер цикла изменён, текст записи в HEAD есть) — не потеря")
    missing = collections.Counter({ln: n for ln, n in (ca - cb).items()
                                  if not _is_conflict_marker(ln) and ln not in tag_only
                                  and ln not in renumbered})
    violations = []
    if missing:
        total = sum(missing.values())
        for line, n in list(missing.items())[:20]:
            violations.append({"line": line, "count": n,
                               "old_len": len(a), "new_len": len(b)})
        violations[0]["missing_total"] = total
    return {"mode": "range", "checked": len(shas), "base": base, "head_lines": _lines(b),
            "violations": violations,
            "reorder": not _norm(b).startswith(_norm(a)),
            "old_len": len(a), "new_len": len(b),
            "head_hashes": {_line_hash(x) for x in _lines(b)}}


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


def report(result: dict, rel: str, allowed: dict[str, str], limit: int = 10,
           amendments: list[dict] | None = None,
           patterns: list[dict] | None = None) -> int:
    mode = result["mode"]
    v = result["violations"]
    excused: set[int] = set()
    pats = []
    for p in (patterns or []):
        try:
            pats.append((re.compile(p["pattern"]), p.get("reason", "без причины")))
        except re.error as e:  # noqa: BLE001
            print(f"WARN: allowlist: плохой шаблон {p.get('pattern')!r}: {e}", file=sys.stderr)
    print(f"audit_append_only[{mode}]: {rel}: проверено {result.get('checked', 0)}")
    if mode == "range":
        if result.get("reorder"):
            print("  INFO: версия-база не является префиксом HEAD (перестановка при merge) — не провал")
        # Правка записи — не потеря, но и не «честное слово»: нарушение снимается
        # только если исправленная строка реально есть в HEAD. Иначе одна запись
        # про исправление даты прикрыла бы и настоящее удаление этой же строки.
        by_hash = {a["was_sha256"]: a for a in (amendments or [])}
        head_hashes = result.get("head_hashes") or set()
        for row in v:
            a = by_hash.get(_line_hash(row["line"]))
            if a is not None and a["now_sha256"] in head_hashes:
                print(f"  ALLOW правка записи (x{row['count']}) {str(a.get('commit', ''))[:8]}: "
                      f"{a.get('reason', 'без причины')}")
                excused.add(id(row))
                continue
            if a is not None:
                print(f"  NOTE {str(a.get('commit', ''))[:8]}: исправленной строки в HEAD нет — "
                      f"это потеря записи, а не правка; allowlist не применяется")
            # Класс строк, правившихся по числам (см. allowed_line_patterns): потеря
            # ОДНОЙ строки класса неотличима от правки, но класс обязан остаться
            # представлен в HEAD — иначе это исчезновение класса, а не правка.
            line = row["line"].decode("utf-8", "replace")
            head_lines = result.get("head_lines") or []
            hit = next(((rx, rsn) for rx, rsn in pats if rx.search(line)), None)
            if hit is not None and any(hit[0].search(h.decode("utf-8", "replace")) for h in head_lines):
                print(f"  ALLOW класс строки: {hit[1]} — {line[:120]!r}")
                excused.add(id(row))
                continue
            print(f"  FAIL потеряна строка (x{row['count']}): {line[:200]!r}")
        if v:
            tail = "" if not excused else "; из них правок по allowlist: " + str(len(excused))
            print(f"  размер: {result['old_len']} -> {result['new_len']} байт; "
                  f"потеряно строк: {v[0].get('missing_total', len(v))}{tail}")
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
    if mode == "range":
        bad = [r for r in v if id(r) not in excused]
    else:
        bad = [r for r in v if not (allowed.get(r["commit"]) or allowed.get(r["commit"][:8]))]
    if bad:
        print("APPEND_ONLY_RED: прошлые записи переписаны/удалены")
        return 1
    # Fail-closed на НЕДОСТАТОЧНОЙ истории.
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
        # Истории должно быть не меньше MIN_CHECKED. На короткой истории report
        # честно отвечает rc=2 (NOT_VERIFIABLE), и проверка allowlist ниже
        # становится НЕДОСТИЖИМОЙ: именно так этот selftest и перестал проверять
        # allowlist, продолжая печатать «ловят перезапись». Оба утверждения
        # (red без allowlist и green с ним) обязаны исполняться, иначе проба
        # доказывает только то, что она запускается.
        for i in range(3, 13):
            f.write_text(f.read_text(encoding="utf-8") + "l%d\n" % i, encoding="utf-8")
            _commit(repo, "c%d append" % i)
        f.write_text("one\nTWO\nthree\n" + "".join("l%d\n" % i for i in range(3, 13)),
                     encoding="utf-8")
        c3 = _commit(repo, "c3 rewrite")
        rng = audit_range(repo, "log.md", 10)
        if [r["line"] for r in rng["violations"]] != [b"two"]:
            print("selftest FAIL: range не поймал перезапись ровно одной строки", rng["violations"])
            return 1
        if rng.get("checked", 0) < MIN_CHECKED:
            print("selftest FAIL: окно range меньше MIN_CHECKED, утверждения недостижимы")
            return 1
        if report(rng, "log.md", {}) != 1:
            print("selftest FAIL: range БЕЗ записи в allowlist не покраснел")
            return 1
        per = audit_per_commit(repo, "log.md", 10, "skip")
        if len(per["violations"]) != 1 or not per["violations"][0]["commit"].startswith(c3[:8]):
            print("selftest FAIL: per-commit не поймал перезапись", per["violations"])
            return 1
        if per.get("checked", 0) < MIN_CHECKED:
            print("selftest FAIL: окно per-commit меньше MIN_CHECKED, утверждения недостижимы")
            return 1
        allowed = {c3: "тест: разрешено"}
        if report(per, "log.md", allowed) != 0:
            print("selftest FAIL: allowlist не снял нарушение")
            return 1
        # --- allowlist ПРАВОК в range-режиме, обе стороны --------------------
        # Окно уже MIN_CHECKED брать нельзя: на короткой истории report честно
        # отвечает rc=2 (NOT_VERIFIABLE), и «зелёный» там означал бы «не вижу
        # данных» — ровно тот ложный зелёный, от которого есть fail-closed.
        # --- allowlist ПРАВОК в range-режиме, обе стороны --------------------
        amend = [{"commit": c3, "reason": "тест: правка строки",
                  "was_sha256": _line_hash(b"two"), "now_sha256": _line_hash(b"TWO")}]
        if report(rng, "log.md", {}, amendments=amend) != 0:
            print("selftest FAIL: allowlist не снял доказанную правку")
            return 1
        ghost = [{"commit": c3, "reason": "тест: исправленной строки нет",
                  "was_sha256": _line_hash(b"two"), "now_sha256": _line_hash(b"GONE")}]
        if report(rng, "log.md", {}, amendments=ghost) != 1:
            print("selftest FAIL: allowlist снял нарушение, хотя исправленной строки в HEAD нет")
            return 1
        # --- allowlist КЛАССОВ строк: шум снимается, сигнал остаётся ----------
        # Класс, представленный в HEAD, снимает потерю одной такой строки...
        pats = [{"pattern": "(?i)^two$", "reason": "тест: класс строки (правка регистра — тот же класс)"}]
        if report(rng, "log.md", {}, patterns=pats) != 0:
            print("selftest FAIL: allowlist классов не снял потерю строки своего класса")
            return 1
        # ...но класс, которого в HEAD не осталось, потерю не снимает: иначе исчезновение
        # целого класса строк прикрывалось бы разрешением на отдельные его строки.
        gone = [{"pattern": "^two$", "reason": "тест: класса нет в HEAD"}]
        if report({**rng, "head_lines": [b"TWO", b"three"]}, "log.md", {}, patterns=gone) != 1:
            print("selftest FAIL: allowlist классов снял потерю, хотя класса в HEAD нет")
            return 1
        # И класс не снимает потерю строки, не принадлежащей ему.
        alien = [{"pattern": "^zzz$", "reason": "тест: чужой класс"}]
        if report(rng, "log.md", {}, patterns=alien) != 1:
            print("selftest FAIL: allowlist классов снял потерю чужой строки")
            return 1
        other = [{"commit": c3, "reason": "тест: не та строка",
                  "was_sha256": _line_hash(b"three"), "now_sha256": _line_hash(b"TWO")}]
        if report(rng, "log.md", {}, amendments=other) != 1:
            print("selftest FAIL: allowlist снял нарушение по чужой строке")
            return 1
        # --- правка «только тег» разрешена, правка текста рядом с тегом — нет ---
        # Вторая сторона важна: без неё правило «тег — книжная метка» стало бы дырой,
        # через которую можно переписать любую запись, дописав к ней тег.
        f2 = repo / "log2.md"
        f2.write_text("### Цикл 1 — a\n### Цикл 2 — b\n", encoding="utf-8")
        _commit(repo, "tag init")
        for i in range(12):
            f2.write_text(f2.read_text(encoding="utf-8") + "x%d\n" % i, encoding="utf-8")
            _commit(repo, "tag fill %d" % i)
        f2.write_text(f2.read_text(encoding="utf-8").replace(
            "### Цикл 2 — b", "### Цикл 2 — b [harness]"), encoding="utf-8")
        _commit(repo, "tag only")
        r_tag = audit_range(repo, "log2.md", 12)
        if r_tag["violations"]:
            print("selftest FAIL: правка «только тег» принята за потерю записи", r_tag["violations"])
            return 1
        f2.write_text(f2.read_text(encoding="utf-8").replace(
            "### Цикл 2 — b [harness]", "### Цикл 2 — b ИЗМЕНЁН [harness]"), encoding="utf-8")
        _commit(repo, "text edit near tag")
        r_txt = audit_range(repo, "log2.md", 12)
        if not r_txt["violations"]:
            print("selftest FAIL: правка ТЕКСТА рядом с тегом не поймана — правило стало дырой")
            return 1
        # --- перенумерация заголовка разрешена, переименование записи — нет ------
        f3 = repo / "log3.md"
        f3.write_text("### Цикл 1 — a\n### Цикл 2 — b\n", encoding="utf-8")
        _commit(repo, "num init")
        for i in range(12):
            f3.write_text(f3.read_text(encoding="utf-8") + "y%d\n" % i, encoding="utf-8")
            _commit(repo, "num fill %d" % i)
        f3.write_text(f3.read_text(encoding="utf-8").replace(
            "### Цикл 2 — b", "### Цикл 3 — b"), encoding="utf-8")
        _commit(repo, "renumber")
        r_num = audit_range(repo, "log3.md", 12)
        if r_num["violations"]:
            print("selftest FAIL: перенумерация заголовка принята за потерю", r_num["violations"])
            return 1
        f3.write_text(f3.read_text(encoding="utf-8").replace(
            "### Цикл 3 — b", "### Цикл 4 — ИЗМЕНЕНО"), encoding="utf-8")
        _commit(repo, "renumber and rename")
        r_num2 = audit_range(repo, "log3.md", 12)
        if not r_num2["violations"]:
            print("selftest FAIL: смена номера ВМЕСТЕ с текстом не поймана — правило стало дырой")
            return 1
        print(f"selftest OK: range и per-commit ловят перезапись {c3[:8]}; "
              f"перенумерация заголовка — не потеря, а переименование записи — потеря; "
              f"allowlist перестановок и allowlist правок работают, "
              f"и каждая снимает нарушение только в свою сторону")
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
    amendments = load_amendments(root / args.allowlist) if args.mode == "range" else []
    patterns = load_patterns(root / args.allowlist) if args.mode == "range" else []
    return report(result, rel, allowed, amendments=amendments, patterns=patterns)


if __name__ == "__main__":
    sys.exit(main())
