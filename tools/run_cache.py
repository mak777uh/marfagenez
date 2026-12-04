#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/run_cache.py — кэш прогонов сетки, который промахивается при любом сомнении.

## Задача, а не скорость

Сетка `checks/exp99_protocol_capacity.py` пересчитывает десятки клеток на
каждом прогоне гейта, хотя между прогонами не меняется ни двоичный файл, ни
параметры. Пересчёт стоит времени, но **неверный кэш стоит дороже**: он вернёт
результат для параметров или бинаря, которого никто не запускал, и никто этого
не заметит. Поэтому здесь всё построено вокруг одного правила:

    сомнение — это промах. Промах стоит времени, ложное попадание стоит
    результата.

Отсюда: любая нечитаемая, обрезанная, испорченная, чужая по схеме или версии
запись — это промах с названной причиной, а не исключение и не частичное
попадание. Прогон продолжается.

## Что ВХОДИТ в ключ

Ключ — это sha256 по канонической JSON-форме (ключи отсортированы, без
пробелов) документа из шести частей:

1. `cache_format` — версия формата самого этого файла (константа
   `CACHE_FORMAT`). Её изменение обнуляет весь кэш — так и задумано.
2. `schema` — версия схемы результата, её называет вызывающий
   (`Case.schema`). Меняется формат результата — меняется ключ.
3. `engine` — версия движка/инструмента, её называет вызывающий
   (`Case.engine_version`), например версия крейта из `core/Cargo.toml`.
4. `executable` — двоичный файл: путь относительно корня репозитория,
   **sha256 содержимого**, размер и `mtime_ns`.
5. `inputs` — каждый входной файл прогона: путь относительно корня и
   **sha256 содержимого**. Отсортированы по пути, поэтому порядок аргументов
   не меняет ключ.
6. `params` — полный набор параметров прогона, dict. Пишется с
   `sort_keys=True` на всех уровнях вложенности: **порядок ключей не может
   изменить ключ**. Значения нормализуются JSON: `1` и `1.0` — разные
   значения и дают разные ключи (это промах, то есть безопасная сторона).

### Почему у бинаря есть mtime, а у входных файлов — нет

Требование к кэшу: `touch` бинаря (или настоящая пересборка) обязан дать
промах. `touch` не меняет содержимое, поэтому одного sha256 для бинаря не
хватает. Поэтому у бинаря в ключе есть и содержимое, и `mtime_ns`, и размер:
`touch` — это сигнал «инструмент меняли», и промах здесь безопасная сторона.
Для входных файлов верно обратное: правка документации или `touch` входа не
должны стоить пересчёта, поэтому там **только содержимое**. Это записано как
решение, а не как недосмотр.

## Чего в ключе НЕТ (и почему это не ложное попадание)

- `mtime`/`ctime` входных файлов, права, владелец, inode.
- Абсолютные пути: в ключ идут пути относительно корня репозитория, поэтому
  кэш переживает перенос дерева.
- Имя хоста, число ядер, переменные окружения, локаль, часовой пояс,
  время запуска, длительность.
- Вывод прогона (stdout), его форматирование и порядок строк.
- Содержимое каталога `docs/`: **правка документации бесплатна по
  построению** — ни один файл из `docs/` не является входом, если вызывающий
  не передал его в `Case.inputs`.
- `git`-состояние (HEAD, ветка, грязное дерево). Это названная граница:
  коммит не меняет ни одного байта входов и бинаря, поэтому ключ от него не
  зависит. Если прогон действительно зависит от исходников (а не от
  собранного бинаря), эти файлы обязан перечислить вызывающий в
  `Case.inputs`; иначе кэш об этом не знает и знать не может.
- Метка `Case.label` — она для журнала, не для ключа.

## Хранение

`lab/state/run-cache/` (вне git: `lab/.gitignore` уже игнорирует `state/`):

    entries/<kk>/<key>.json     запись, формат:
                                строка 1 — MAGIC "RUN-CACHE/2"
                                строка 2 — sha256 тела (строка 3)
                                строка 3 — конверт (одна строка JSON)
    events.jsonl                журнал hit/miss/put с причинами

Запись пишется атомарно (временный файл + `os.replace`), поэтому читатель
видит либо старую запись, либо новую, но не половину. Кап по умолчанию —
64 МиБ; вытеснение — «сначала самые старые по mtime файла записи», попадание
файл не трогает (иначе чтение меняло бы состояние, которого не просили).
Запись больше капа не принимается вовсе (`entry-over-cap`).

## API для цикла прогона

    from tools.run_cache import Case, open_cache

    cache = open_cache("exp99")
    case = Case(executable=TRACE, params={...}, inputs=[...],
                engine_version=ENGINE, schema="exp99.arm.v1")
    got = cache.get(case)          # dict | None, никогда не бросает
    if got is None:
        got = run_it()
        cache.put(case, got)       # False + причина, если запись не легла

`get` не бросает никогда: на любом сомнении — `None` и событие в журнале с
причиной. `put` тоже не бросает: кэш, сломавший прогон, — это регрессия, а не
оптимизация.

    python3 tools/run_cache.py --stats      # попадания, промахи, байты, старейшая
    python3 tools/run_cache.py --gc         # вытеснение по капу, уборка tmp
    python3 tools/run_cache.py --selftest   # адверсариальная самопроверка
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

#: Версия формата ключа и конверта. Меняется — весь кэш обнуляется.
CACHE_FORMAT = 2

MAGIC = "RUN-CACHE/%d" % CACHE_FORMAT

#: Кап по умолчанию. Не гигабайт: кэш — производное, его можно потерять.
DEFAULT_CAP_BYTES = 64 * 1024 * 1024

#: Каталог состояния. `lab/.gitignore` содержит `state/`, поэтому это вне git.
STATE_SUBDIR = pathlib.Path("lab") / "state" / "run-cache"

#: Корень репозитория: два уровня вверх от tools/run_cache.py.
ROOT = pathlib.Path(__file__).resolve().parent.parent

#: Журнал не должен расти без предела; при превышении --gc его сворачивает.
EVENTS_COMPACT_BYTES = 4 * 1024 * 1024


class KeyUnavailable(Exception):
    """Ключ не вычислим: нет бинаря, нет входа, файл не читается.

    Это НЕ ошибка прогона: это промах с причиной. Промах безопасен, поэтому
    исключение ловится в `RunCache.lookup` и превращается в промах.
    """

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --------------------------------------------------------------------------
# канонизация и хеши
# --------------------------------------------------------------------------


def canonical(obj: Any) -> str:
    """Каноническая JSON-форма: ключи отсортированы, пробелов нет.

    Сортировка рекурсивна (`sort_keys=True`), поэтому порядок ключей во
    вложенных dict тоже не влияет на ключ кэша.
    """
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=True
    )


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def display_path(path: pathlib.Path) -> str:
    """Путь относительно корня репозитория, с прямыми слэшами."""
    p = pathlib.Path(path)
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except (ValueError, OSError):
        try:
            return p.resolve().as_posix()
        except OSError:  # pragma: no cover - exotика файловой системы
            return str(p).replace("\\", "/")


# --------------------------------------------------------------------------
# дело (case): что именно кэшируется
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Case:
    """Один прогон: бинарь, параметры, входы, версии.

    `label` в ключ не входит — только в журнал, чтобы человеку было читаемо.
    """

    executable: pathlib.Path | None = None
    params: Mapping[str, Any] = field(default_factory=dict)
    inputs: Sequence[pathlib.Path] = ()
    engine_version: str = ""
    schema: str = "v1"
    label: str = ""


def _executable_fingerprint(path: pathlib.Path) -> dict:
    p = pathlib.Path(path)
    try:
        st = p.stat()
    except OSError as e:
        raise KeyUnavailable(
            "executable-unreadable: %s: %s" % (display_path(p), e.strerror or e)
        ) from e
    if not p.is_file():
        raise KeyUnavailable("executable-not-a-file: %s" % display_path(p))
    try:
        digest = sha256_file(p)
    except OSError as e:
        raise KeyUnavailable(
            "executable-unreadable: %s: %s" % (display_path(p), e.strerror or e)
        ) from e
    return {
        "path": display_path(p),
        "sha256": digest,
        "size": st.st_size,
        "mtime_ns": st.st_mtime_ns,
    }


def _input_fingerprint(path: pathlib.Path) -> dict:
    p = pathlib.Path(path)
    if not p.is_file():
        raise KeyUnavailable("input-not-a-file: %s" % display_path(p))
    try:
        digest = sha256_file(p)
    except OSError as e:
        raise KeyUnavailable(
            "input-unreadable: %s: %s" % (display_path(p), e.strerror or e)
        ) from e
    return {"path": display_path(p), "sha256": digest}


def key_document(case: Case) -> dict:
    """Документ, из которого считается ключ. Он же пишется в запись.

    Пишется нарочно: когда ключ разошёлся, единственный способ понять почему
    — сравнить документы, а не гадать по хешу.
    """
    inputs = sorted(
        (_input_fingerprint(p) for p in case.inputs), key=lambda d: d["path"]
    )
    return {
        "cache_format": CACHE_FORMAT,
        "schema": str(case.schema),
        "engine": str(case.engine_version),
        "executable": (
            _executable_fingerprint(case.executable)
            if case.executable is not None
            else None
        ),
        "inputs": inputs,
        "params": dict(case.params),
    }


def key_of(case: Case) -> str:
    """sha256 канонического документа. Бросает `KeyUnavailable`, если вход не читается."""
    return sha256_text(canonical(key_document(case)))


# --------------------------------------------------------------------------
# формат записи
# --------------------------------------------------------------------------


def entry_blob(envelope: Mapping[str, Any]) -> bytes:
    """Три строки: MAGIC, sha256 тела, тело. Обрыв файла виден по строкам и хешу."""
    body = canonical(envelope)
    digest = sha256_text(body)
    return ("%s\n%s\n%s\n" % (MAGIC, digest, body)).encode("utf-8")


def parse_entry(raw: bytes) -> tuple[dict | None, str]:
    """Разбирает запись. Возвращает (конверт, "") или (None, причина промаха).

    Порядок проверок выбран так, чтобы обрезанный файл получал именно
    «truncated», а не «непонятный JSON»: обрыв почти всегда снимает последний
    перевод строки.
    """
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return None, "truncated: not UTF-8 (%s)" % e
    if not text:
        return None, "truncated: empty entry"
    if not text.endswith("\n"):
        return None, "truncated: no trailing newline"
    lines = text.split("\n")
    if len(lines) != 4:  # MAGIC, sha, body, ""
        return None, "truncated: expected 3 lines, got %d" % (len(lines) - 1)
    magic, digest, body, _ = lines
    if magic != MAGIC:
        return None, "format-mismatch: header %r" % magic[:24]
    if sha256_text(body) != digest:
        return None, "checksum-mismatch: body sha256 does not match line 2"
    try:
        env = json.loads(body)
    except ValueError as e:
        return None, "corrupt-envelope: %s" % e
    if not isinstance(env, dict):
        return None, "corrupt-envelope: not a JSON object"
    fmt = env.get("cache_format")
    if fmt != CACHE_FORMAT:
        return None, "format-mismatch: entry %r, tool %d" % (fmt, CACHE_FORMAT)
    return env, ""


# --------------------------------------------------------------------------
# сам кэш
# --------------------------------------------------------------------------


class Lookup(collections.namedtuple("Lookup", "hit key result reason")):
    """Результат `lookup`: попадание ли, ключ, результат, причина промаха."""

    __slots__ = ()


class RunCache:
    """Кэш одного семейства прогонов (одна сетка — одно имя)."""

    def __init__(
        self,
        name: str,
        *,
        root: pathlib.Path | None = None,
        cap_bytes: int = DEFAULT_CAP_BYTES,
    ) -> None:
        self.name = str(name)
        base = pathlib.Path(root) if root is not None else (ROOT / STATE_SUBDIR)
        self.dir = base
        self.entries = base / "entries"
        self.events = base / "events.jsonl"
        self.cap_bytes = int(cap_bytes)
        self._warned = False

    # -- пути --------------------------------------------------------------

    def entry_path(self, key: str) -> pathlib.Path:
        return self.entries / key[:2] / (key + ".json")

    # -- журнал ------------------------------------------------------------

    def _event(self, kind: str, key: str | None, reason: str, case: Case | None) -> None:
        rec = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "event": kind,
            "case": self.name,
            "key": key,
            "reason": reason,
            "label": (case.label if case is not None else ""),
        }
        try:
            self.events.parent.mkdir(parents=True, exist_ok=True)
            with open(self.events, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")
        except OSError as e:  # счётчик — не результат; но и молчать нельзя
            if not self._warned:
                self._warned = True
                print(
                    "run-cache: WARN журнал не пишется: %s: %s"
                    % (self.events, e.strerror or e),
                    file=sys.stderr,
                )

    # -- чтение ------------------------------------------------------------

    def lookup(self, case: Case) -> Lookup:
        """Попадание или промах с причиной. Не бросает никогда."""
        try:
            key = key_of(case)
        except KeyUnavailable as e:
            self._event("miss", None, e.reason, case)
            return Lookup(False, None, None, e.reason)
        except Exception as e:  # fail-closed на собственную ошибку
            reason = "key-error: %s: %s" % (type(e).__name__, e)
            self._event("miss", None, reason, case)
            return Lookup(False, None, None, reason)

        result, reason = self._load(key, case)
        if reason:
            self._event("miss", key, reason, case)
            return Lookup(False, key, None, reason)
        self._event("hit", key, "", case)
        return Lookup(True, key, result, "")

    def _load(self, key: str, case: Case) -> tuple[Any, str]:
        path = self.entry_path(key)
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            return None, "absent"
        except OSError as e:
            return None, "unreadable: %s: %s" % (path.name, e.strerror or e)

        env, reason = parse_entry(raw)
        if env is None:
            return None, reason
        if env.get("key") != key:
            return None, "key-mismatch: entry says %s" % str(env.get("key"))[:16]
        # Две двери, хотя schema и engine уже в ключе: если запись правили
        # руками, имя файла осталось прежним. Вторая дверь называет причину.
        if env.get("schema") != str(case.schema):
            return None, "schema-mismatch: entry %r, case %r" % (
                env.get("schema"),
                str(case.schema),
            )
        if env.get("engine") != str(case.engine_version):
            return None, "engine-version-mismatch: entry %r, case %r" % (
                env.get("engine"),
                str(case.engine_version),
            )
        if "payload" not in env:
            return None, "corrupt-envelope: no payload"
        return env["payload"], ""

    def get(self, case: Case) -> Any | None:
        """Результат или None. Удобная обёртка над `lookup`."""
        return self.lookup(case).result

    # -- запись ------------------------------------------------------------

    def put(self, case: Case, result: Any) -> tuple[bool, str]:
        """Кладёт результат. Возвращает (легло ли, причина). Не бросает."""
        try:
            key = key_of(case)
        except KeyUnavailable as e:
            self._event("put-refused", None, e.reason, case)
            return False, e.reason
        except Exception as e:
            reason = "key-error: %s: %s" % (type(e).__name__, e)
            self._event("put-refused", None, reason, case)
            return False, reason

        try:
            envelope = {
                "cache_format": CACHE_FORMAT,
                "key": key,
                "schema": str(case.schema),
                "engine": str(case.engine_version),
                "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "keydoc": key_document(case),
                "payload": result,
            }
            blob = entry_blob(envelope)
        except (TypeError, ValueError) as e:
            reason = "result-not-serialisable: %s: %s" % (type(e).__name__, e)
            self._event("put-refused", key, reason, case)
            return False, reason

        if len(blob) > self.cap_bytes:
            reason = "entry-over-cap: %d bytes over cap %d" % (len(blob), self.cap_bytes)
            self._event("put-refused", key, reason, case)
            return False, reason

        path = self.entry_path(key)
        tmp = path.parent / ("%s.tmp-%d" % (path.name, os.getpid()))
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "wb") as f:
                f.write(blob)
            os.replace(tmp, path)
        except OSError as e:
            reason = "write-failed: %s: %s" % (path.name, e.strerror or e)
            self._event("put-refused", key, reason, case)
            try:
                tmp.unlink()
            except OSError:
                pass
            return False, reason

        self._event("put", key, "", case)
        self.enforce_cap(keep=key)
        return True, ""

    # -- кап и уборка ------------------------------------------------------

    def _entries(self) -> list[tuple[int, int, pathlib.Path]]:
        """(mtime_ns, size, path) по всем записям. Возраст — mtime файла записи."""
        out: list[tuple[int, int, pathlib.Path]] = []
        if not self.entries.is_dir():
            return out
        for p in self.entries.rglob("*.json"):
            try:
                st = p.stat()
            except OSError:
                continue
            out.append((st.st_mtime_ns, st.st_size, p))
        return out

    def total_bytes(self) -> int:
        return sum(size for _, size, _ in self._entries())

    def enforce_cap(self, keep: str | None = None) -> dict:
        """Вытесняет старейшие, пока сумма не влезет в кап. `keep` не трогает."""
        entries = sorted(self._entries())  # старые первыми
        total = sum(size for _, size, _ in entries)
        removed, freed = 0, 0
        keep_path = self.entry_path(keep) if keep else None
        for _, size, path in entries:
            if total <= self.cap_bytes:
                break
            if keep_path is not None and path == keep_path:
                continue
            try:
                path.unlink()
            except OSError:
                continue
            total -= size
            freed += size
            removed += 1
        if removed:
            self._event("evict", None, "cap: removed %d entries, %d bytes" % (removed, freed), None)
        return {"removed": removed, "freed": freed, "bytes": total}

    def gc(self, *, compact_events: bool = True) -> dict:
        """Уборка: tmp-файлы, вытеснение по капу, сворачивание журнала."""
        dropped_tmp = 0
        if self.entries.is_dir():
            for p in self.entries.rglob("*.tmp-*"):
                try:
                    p.unlink()
                    dropped_tmp += 1
                except OSError:
                    continue
        if self.dir.is_dir():
            for p in self.dir.rglob("*.tmp-*"):
                try:
                    p.unlink()
                    dropped_tmp += 1
                except OSError:
                    continue
        cap = self.enforce_cap()
        compacted = self._compact_events() if compact_events else 0
        return {
            "tmp_removed": dropped_tmp,
            "evicted": cap["removed"],
            "freed": cap["freed"],
            "bytes": cap["bytes"],
            "events_compacted": compacted,
        }

    # -- журнал: чтение и сворачивание -------------------------------------

    def read_events(self) -> tuple[collections.Counter, int]:
        """(счётчик по (event, reason, case), число битых строк).

        Имя семейства входит в ключ счётчика: журнал один на каталог, а
        сеток в нём две, и сводка без имени складывала бы чужие попадания в
        одно число. Битые строки не бросают: их считают и идут дальше.
        """
        counts: collections.Counter = collections.Counter()
        bad = 0
        if not self.events.exists():
            return counts, bad
        try:
            with open(self.events, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except ValueError:
                        bad += 1
                        continue
                    if not isinstance(rec, dict) or "event" not in rec:
                        bad += 1
                        continue
                    n = rec.get("count", 1)
                    if not isinstance(n, int) or n < 1:
                        n = 1
                    counts[
                        (
                            str(rec["event"]),
                            str(rec.get("reason", "")),
                            str(rec.get("case", "")),
                        )
                    ] += n
        except OSError:
            return counts, bad + 1
        return counts, bad

    def _compact_events(self) -> int:
        """Сворачивает журнал, когда он вырос: одна строка на (event, reason)."""
        try:
            size = self.events.stat().st_size
        except OSError:
            return 0
        if size <= EVENTS_COMPACT_BYTES:
            return 0
        counts, bad = self.read_events()
        tmp = self.events.with_suffix(".jsonl.tmp-%d" % os.getpid())
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                for (event, reason, name), n in sorted(counts.items()):
                    f.write(
                        json.dumps(
                            {
                                "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                "event": event,
                                "reason": reason,
                                "case": name,
                                "count": n,
                                "compacted": True,
                            },
                            sort_keys=True,
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                if bad:
                    f.write(
                        json.dumps(
                            {"event": "bad-lines", "case": self.name, "count": bad},
                            sort_keys=True,
                        )
                        + "\n"
                    )
            os.replace(tmp, self.events)
        except OSError:
            try:
                tmp.unlink()
            except OSError:
                pass
            return 0
        return size

    # -- сводка ------------------------------------------------------------

    def stats(self) -> dict:
        counts, bad = self.read_events()
        entries = self._entries()
        total = sum(size for _, size, _ in entries)

        def total_of(event: str) -> int:
            return sum(n for (e, _, _), n in counts.items() if e == event)

        hits = total_of("hit")
        misses = total_of("miss")
        puts = total_of("put")
        refused = total_of("put-refused")
        reasons: dict[str, int] = {}
        by_name: dict[str, dict[str, int]] = {}
        for (event, reason, name), n in counts.items():
            if event == "miss" and reason:
                reasons[reason] = reasons.get(reason, 0) + n
            if event in ("hit", "miss"):
                bucket = by_name.setdefault(name, {"hits": 0, "misses": 0})
                bucket["hits" if event == "hit" else "misses"] += n
        oldest = None
        if entries:
            mtime_ns, size, path = min(entries)
            oldest = {
                "key": path.stem,
                "bytes": size,
                "age_s": max(0.0, time.time() - mtime_ns / 1e9),
            }
        attempts = hits + misses
        return {
            "dir": str(self.dir),
            "name": self.name,
            "entries": len(entries),
            "bytes": total,
            "cap_bytes": self.cap_bytes,
            "hits": hits,
            "misses": misses,
            "puts": puts,
            "refused": refused,
            "hit_rate": (hits / attempts) if attempts else None,
            "miss_reasons": dict(sorted(reasons.items())),
            "by_name": {k: v for k, v in sorted(by_name.items())},
            "oldest": oldest,
            "bad_event_lines": bad,
        }


def open_cache(
    name: str, *, root: pathlib.Path | None = None, cap_bytes: int = DEFAULT_CAP_BYTES
) -> RunCache:
    """Кэш для одной сетки. Ничего не создаёт на диске до первой записи."""
    return RunCache(name, root=root, cap_bytes=cap_bytes)


def argv_params(argv: Sequence[Any]) -> dict:
    """Параметры прогона, снятые с самого argv.

    Ключ обязан покрывать ровно то, что уходит в процесс. Держать `params`
    отдельным списком рядом с `argv` — это два списка, которые разойдутся:
    добавленный флаг не попадёт в ключ, и кэш отдаст результат прогона,
    которого не было. Здесь параметры получаются ИЗ argv, поэтому разойтись
    нечему.

    `--out` пропускается нарочно: это путь записи, а не параметр счёта.
    Повторный флаг собирается в список, голый флаг получает `True`,
    позиционные аргументы — в `_pos`.
    """
    args = [str(a) for a in argv]
    out: dict[str, Any] = {}
    i = 0
    while i < len(args):
        a = args[i]
        if a.startswith("--"):
            name = a[2:]
            if name == "out":
                i += 2
                continue
            value: Any = True
            if i + 1 < len(args) and not args[i + 1].startswith("--"):
                value = args[i + 1]
                i += 2
            else:
                i += 1
            if name in out:
                prev = out[name]
                out[name] = (prev if isinstance(prev, list) else [prev]) + [value]
            else:
                out[name] = value
            continue
        pos = out.setdefault("_pos", [])
        pos.append(a)
        i += 1
    return out


def crate_version(cargo_toml: Any, default: str = "unknown") -> str:
    """Версия крейта из `Cargo.toml`, строкой вида `<name> <version>`.

    Это «версия движка» для ключа. Бинарь хешируется отдельно, так что версия
    здесь — не замена содержимому, а вторая, человекочитаемая дверь: она
    ловит случай «тот же путь, другой релиз» в журнале и в сводке.
    """
    p = pathlib.Path(cargo_toml)
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return default
    import re

    name = re.search(r'^\s*name\s*=\s*"([^"]+)"', text, re.MULTILINE)
    version = re.search(r'^\s*version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not version:
        return default
    return "%s %s" % (name.group(1) if name else p.parent.name, version.group(1))



# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def _fmt_bytes(n: int) -> str:
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB":
            return "%.1f %s" % (n, unit) if unit != "B" else "%d B" % n
        n = n / 1024.0
    return "%d B" % n  # pragma: no cover


def print_stats(cache: RunCache) -> None:
    s = cache.stats()
    print("run-cache: %s" % s["dir"])
    print("  name     : %s" % s["name"])
    print(
        "  entries  : %d   bytes: %s / %s (%.1f%%)"
        % (
            s["entries"],
            _fmt_bytes(s["bytes"]),
            _fmt_bytes(s["cap_bytes"]),
            100.0 * s["bytes"] / s["cap_bytes"] if s["cap_bytes"] else 0.0,
        )
    )
    rate = "-" if s["hit_rate"] is None else "%.1f%%" % (100.0 * s["hit_rate"])
    print(
        "  events   : hits %d, misses %d, hit rate %s, puts %d, refused %d"
        % (s["hits"], s["misses"], rate, s["puts"], s["refused"])
    )
    if s["by_name"]:
        # Журнал один на каталог, а сеток в нём несколько: без этой строки
        # попадания одной сетки читались бы как попадания другой.
        print(
            "  by name  : %s"
            % "; ".join(
                "%s hits %d / misses %d" % (name or "-", v["hits"], v["misses"])
                for name, v in s["by_name"].items()
            )
        )
    if s["miss_reasons"]:
        print("  misses by reason:")
        for reason, n in s["miss_reasons"].items():
            print("    %5d  %s" % (n, reason))
    if s["oldest"]:
        o = s["oldest"]
        print(
            "  oldest   : %s, %s, age %.1f h"
            % (o["key"][:16], _fmt_bytes(o["bytes"]), o["age_s"] / 3600.0)
        )
    else:
        print("  oldest   : нет записей")
    if s["bad_event_lines"]:
        print("  journal  : %d битых строк пропущено" % s["bad_event_lines"])


def selftest() -> int:
    """Адверсариальная самопроверка. Возвращает rc: 0 — зелено, 1 — красно."""
    ok = 0
    bad = 0
    failures: list[str] = []

    def check(cond: bool, label: str) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            print("  ok    %s" % label)
        else:
            bad += 1
            failures.append(label)
            print("  FAIL  %s" % label)

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="run-cache-selftest-"))
    try:
        exe = tmp / "fake-trace"
        exe.write_bytes(b"#!/bin/sh\necho v1\n")
        inp = tmp / "input.json"
        inp.write_text('{"a": 1}\n', encoding="utf-8")
        root = tmp / "state"
        cap = 4096
        cache = RunCache("selftest", root=root, cap_bytes=cap)

        params = {"steps": 10, "cells": 4, "policy": "stay", "seed": 1}

        def case(p: Mapping[str, Any] | None = None, *, schema: str = "selftest.v1",
                 engine: str = "fake-1", exe_path: pathlib.Path | None = None,
                 inputs: Sequence[pathlib.Path] = (inp,),
                 label: str = "selftest") -> Case:
            return Case(
                executable=exe if exe_path is None else exe_path,
                params=params if p is None else p,
                inputs=inputs,
                engine_version=engine,
                schema=schema,
                label=label,
            )

        result = {"alive": 3, "hash": "abc123", "rows": [1, 2, 3], "share": 0.5}
        result_sha = sha256_text(canonical(result))

        # ---- ключ ---------------------------------------------------------
        check(key_of(case()) == key_of(case()), "1 тот же case -> тот же ключ")
        permuted = {"seed": 1, "policy": "stay", "cells": 4, "steps": 10}
        check(
            key_of(case(permuted)) == key_of(case()),
            "2 перестановка ключей params не меняет ключ",
        )
        nested_a = dict(params, nested={"b": 2, "a": 1})
        nested_b = dict(params, nested={"a": 1, "b": 2})
        check(
            key_of(case(nested_a)) == key_of(case(nested_b)),
            "3 перестановка ключей во вложенном dict не меняет ключ",
        )
        check(
            key_of(case(dict(params, steps=11))) != key_of(case()),
            "4 изменение значения параметра меняет ключ",
        )
        check(
            key_of(case(dict(params, steps=10.0))) != key_of(case()),
            "5 10 и 10.0 — разные значения, разные ключи (безопасная сторона)",
        )
        check(
            key_of(case(schema="selftest.v2")) != key_of(case()),
            "6 другая schema результата -> другой ключ",
        )
        check(
            key_of(case(engine="fake-2")) != key_of(case()),
            "7 другая версия движка -> другой ключ",
        )
        check(
            key_of(case(label="другая метка")) == key_of(case()),
            "8 метка не входит в ключ",
        )
        second = tmp / "input2.json"
        second.write_text("2\n", encoding="utf-8")
        check(
            key_of(case(inputs=(inp, second))) == key_of(case(inputs=(second, inp))),
            "9 порядок входных файлов не меняет ключ",
        )

        # ---- попадание ----------------------------------------------------
        okput, why = cache.put(case(), result)
        check(okput, "10 put принят (%s)" % (why or "ok"))
        got = cache.get(case())
        check(got == result, "11 попадание возвращает тот же результат")
        check(
            sha256_text(canonical(got)) == result_sha,
            "12 попадание байт-в-байт: sha256 канонической формы совпадает",
        )
        check(cache.lookup(case()).hit, "13 повторный lookup — попадание")
        check(cache.get(case(dict(params, steps=12))) is None, "14 другой параметр — промах")

        # ---- бинарь -------------------------------------------------------
        exe.write_bytes(b"#!/bin/sh\necho v2\n")
        lk = cache.lookup(case())
        check(not lk.hit, "15 изменённое содержимое бинаря — промах")
        cache.put(case(), result)
        st = exe.stat()
        os.utime(exe, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
        lk = cache.lookup(case())
        check(not lk.hit, "16 touch бинаря (то же содержимое, новый mtime) — промах")
        cache.put(case(), result)
        missing_exe = tmp / "no-such-trace"
        lk = cache.lookup(case(exe_path=missing_exe))
        check(
            not lk.hit and "executable-unreadable" in lk.reason,
            "17 нет бинаря — промах с причиной, не исключение (%s)" % lk.reason,
        )

        # ---- входные файлы ------------------------------------------------
        sti = inp.stat()
        os.utime(inp, ns=(sti.st_atime_ns, sti.st_mtime_ns + 1_000_000_000))
        check(cache.lookup(case()).hit, "18 touch входа не инвалидирует (только содержимое)")
        inp.write_text('{"a": 2}\n', encoding="utf-8")
        lk = cache.lookup(case())
        check(not lk.hit, "19 изменённое содержимое входа — промах")
        inp.write_text('{"a": 1}\n', encoding="utf-8")
        check(cache.lookup(case()).hit, "20 вход восстановлен — снова попадание")

        # ---- порча записи -------------------------------------------------
        key = key_of(case())
        path = cache.entry_path(key)
        original = path.read_bytes()

        path.write_bytes(original[: len(original) // 2])
        lk = cache.lookup(case())
        check(
            not lk.hit and lk.reason.startswith("truncated"),
            "21 обрезанная запись — промах с причиной truncated (%s)" % lk.reason,
        )
        check(lk.result is None, "22 обрезанная запись не даёт частичного результата")

        path.write_bytes(b"")
        lk = cache.lookup(case())
        check(
            not lk.hit and lk.reason.startswith("truncated"),
            "23 пустая запись — промах (%s)" % lk.reason,
        )

        body = original.decode("utf-8").split("\n")[2]
        mutated = body.replace('"alive":3', '"alive":4')
        path.write_bytes(
            ("%s\n%s\n%s\n" % (MAGIC, original.decode("utf-8").split("\n")[1],
                               mutated)).encode("utf-8")
        )
        lk = cache.lookup(case())
        check(
            not lk.hit and lk.reason.startswith("checksum-mismatch"),
            "24 подменённое тело без пересчёта хеша — промах (%s)" % lk.reason,
        )

        env = json.loads(original.decode("utf-8").split("\n")[2])

        def forged(**changes: Any) -> None:
            e = dict(env)
            e.update(changes)
            path.write_bytes(entry_blob(e))

        forged(schema="other.v1")
        lk = cache.lookup(case())
        check(
            not lk.hit and lk.reason.startswith("schema-mismatch"),
            "25 чужая schema при верном хеше — промах (%s)" % lk.reason,
        )
        forged(engine="fake-9")
        lk = cache.lookup(case())
        check(
            not lk.hit and lk.reason.startswith("engine-version-mismatch"),
            "26 чужая версия движка при верном хеше — промах (%s)" % lk.reason,
        )
        forged(key="0" * 64)
        lk = cache.lookup(case())
        check(
            not lk.hit and lk.reason.startswith("key-mismatch"),
            "27 чужой ключ в конверте — промах (%s)" % lk.reason,
        )
        forged(cache_format=CACHE_FORMAT + 1)
        lk = cache.lookup(case())
        check(
            not lk.hit and lk.reason.startswith("format-mismatch"),
            "28 чужая версия формата — промах (%s)" % lk.reason,
        )
        forged(payload=None)
        check(cache.lookup(case()).hit, "29 payload=null — это попадание, не промах")
        path.write_bytes(original)
        check(cache.lookup(case()).hit, "30 запись восстановлена — снова попадание")

        # каталог на месте файла: OSError, а не исключение наружу
        path.unlink()
        path.mkdir(parents=True, exist_ok=True)
        lk = cache.lookup(case())
        check(
            not lk.hit and lk.reason.startswith("unreadable"),
            "31 нечитаемая запись — промах (%s)" % lk.reason,
        )
        path.rmdir()
        cache.put(case(), result)

        # ---- кап и вытеснение --------------------------------------------
        # Кап выбран так, чтобы переживали ДВЕ записи из шести: при одной
        # тест не отличал бы вытеснение от «влезла ровно одна».
        small = RunCache("selftest-cap", root=tmp / "capstate", cap_bytes=4096)
        big = dict(result, pad="x" * 900)
        keys = []
        for i in range(6):
            c = case(dict(params, steps=100 + i))
            keys.append(key_of(c))
            small.put(c, big)
            # mtime задаётся явно: порядок вытеснения не должен зависеть от
            # разрешения часов файловой системы
            os.utime(small.entry_path(keys[-1]), ns=(1000000 + i, 1000000 + i))
        stats = small.stats()
        check(
            stats["bytes"] <= 4096,
            "32 кап соблюдён: %d <= 4096 байт" % stats["bytes"],
        )
        check(
            2 <= stats["entries"] < 6,
            "33 вытеснение сработало: записей %d из 6" % stats["entries"],
        )
        check(
            small.lookup(case(dict(params, steps=105))).hit,
            "34 свежайшая запись переживает вытеснение",
        )
        check(
            small.lookup(case(dict(params, steps=100))).reason == "absent",
            "35 вытесненная запись — промах absent",
        )
        huge = dict(result, pad="y" * 5000)
        okput, why = small.put(case(dict(params, steps=999)), huge)
        check(
            not okput and why.startswith("entry-over-cap"),
            "36 запись больше капа не принимается (%s)" % why,
        )

        # ---- уборка -------------------------------------------------------
        junk = small.entries / "aa"
        junk.mkdir(parents=True, exist_ok=True)
        (junk / "deadbeef.json.tmp-1").write_text("half", encoding="utf-8")
        gc = small.gc()
        check(gc["tmp_removed"] >= 1, "37 gc убирает недописанные tmp (%d)" % gc["tmp_removed"])
        check(not (junk / "deadbeef.json.tmp-1").exists(), "38 tmp удалён")

        # ---- журнал -------------------------------------------------------
        s = cache.stats()
        check(s["hits"] > 0 and s["misses"] > 0, "39 журнал считает попадания и промахи")
        check(
            any(k.startswith("truncated") for k in s["miss_reasons"]),
            "40 причины промахов названы в сводке",
        )
        with open(cache.events, "a", encoding="utf-8") as f:
            f.write("это не json\n")
        s2 = cache.stats()
        check(s2["bad_event_lines"] == 1, "41 битая строка журнала не роняет сводку")
        check(s2["hits"] == s["hits"], "42 битая строка не меняет счёт попаданий")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("SELFTEST: %d ok, %d bad" % (ok, bad))
    if bad:
        for label in failures:
            print("  провалилось: %s" % label)
        return 1
    return 0



# --------------------------------------------------------------------------
# приёмки на настоящем бинаре (--acceptance)
# --------------------------------------------------------------------------
#
# `--selftest` проверяет прибор на синтетических файлах. Здесь — то же самое,
# но на настоящем `core/target/release/trace`: кэш обязан быть честным на том
# прогоне, который действительно идёт в гейте. Приёмки живут в этом же файле
# нарочно: инструмент в `tools/`, не вызванный из `run.sh`, красит
# `checks/accepted_tools_wired.py` (P-009), и второй файл был бы вторым
# поводом.

#: Плечо, близкое к настоящему: те же флаги, что у exp99, только короче.
ACCEPTANCE_ARM_ARGS = [
    "--cells", "20", "--n", "40", "--policy", "stay",
    "--steps", "300", "--every", "300", "--capacity", "10",
    "--income", "0.6", "--maintenance", "0.1", "--repair-cost", "1.5",
    "--damage-rate", "0", "--move-cost", "0", "--energy", "10",
    "--field", "uniform", "--rich", "2.0", "--poor", "2.0", "--regrow", "0.8",
    "--layout", "even", "--seed", "1", "--share", "sequential",
]

#: Второй процесс читает ту же запись: попадание обязано пережить границу
#: процесса, иначе «попадание» — свойство одного interpreter-а.
ACCEPTANCE_CHILD = r"""
import json, pathlib, sys
sys.path.insert(0, sys.argv[1])
from tools.run_cache import Case, canonical, open_cache, sha256_text
spec = json.loads(pathlib.Path(sys.argv[2]).read_text())
case = Case(
    executable=pathlib.Path(spec["exe"]),
    params=spec["params"],
    inputs=(),
    engine_version=spec["engine"],
    schema=spec["schema"],
)
got = open_cache(spec["name"], root=pathlib.Path(spec["root"])).get(case)
if got is None:
    print("MISS -")
else:
    print("HIT " + sha256_text(canonical(got)))
"""

ACCEPTANCE_ENGINE = crate_version(ROOT / "core" / "Cargo.toml")
ACCEPTANCE_SCHEMA = "run_cache.acceptance.v1"
OTHER_TRACE = pathlib.Path("/root/marfagenez/core/target/release/trace")


class _Checks:
    """ok/FAIL с накоплением: одна строка на проверку, причина рядом."""

    def __init__(self) -> None:
        self.ok = 0
        self.bad = 0
        self.failed: list[str] = []

    def check(self, cond: bool, label: str, detail: str = "") -> None:
        if cond:
            self.ok += 1
            print("  ok    %s%s" % (label, ("  [%s]" % detail) if detail else ""))
        else:
            self.bad += 1
            self.failed.append(label)
            print("  FAIL  %s%s" % (label, ("  [%s]" % detail) if detail else ""))

    def note(self, text: str) -> None:
        """Названная граница: не проверка, но и не повод промолчать."""
        print("  note  %s" % text)


def _acceptance_arm(exe: pathlib.Path, params: dict) -> Case:
    return Case(
        executable=exe,
        params=params,
        inputs=(),
        engine_version=ACCEPTANCE_ENGINE,
        schema=ACCEPTANCE_SCHEMA,
        label="acceptance",
    )


def _live_run(work: pathlib.Path, args: list[str]) -> dict:
    """Настоящий прогон бинаря. Возвращает метрики, посчитанные по трассе."""
    out = work / "trace.json"
    proc = subprocess.run(
        [str(ROOT / "core" / "target" / "release" / "trace"), "--out", str(out)] + args,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise SystemExit(
            "trace упал (rc=%d):\n%s" % (proc.returncode, proc.stderr[-2000:])
        )
    data = json.loads(out.read_text())
    last = data["frames"][-1]
    alive = sum(1 for s in last["samples"] if s["alive"])
    per_cell: dict[str, int] = {}
    for s in last["samples"]:
        if s["alive"]:
            key = str(s["cell"])
            per_cell[key] = per_cell.get(key, 0) + 1
    out.unlink()
    return {
        "alive": alive,
        "total": len(last["samples"]),
        "hash": data["hash"],
        "share": data["share"],
        "per_cell_max": max(per_cell.values()) if per_cell else 0,
        "taken": sorted({round(s["taken"], 6) for s in last["samples"] if s["alive"]}),
    }


def acceptance(cost_grid: str | None = None) -> int:
    """Семь приёмок M2c на настоящем бинаре. Возвращает rc."""
    trace = ROOT / "core" / "target" / "release" / "trace"
    if not trace.exists():
        print("НЕТ БИНАРЯ: %s не собран; приёмки на настоящем прогоне невозможны" % trace)
        print("Соберите: cd core && cargo build --release")
        return 2

    c = _Checks()
    work = pathlib.Path(tempfile.mkdtemp(prefix="run-cache-acceptance-"))
    try:
        state = work / "state"
        cache = RunCache("acceptance", root=state)
        params = {
            "cells": "20",
            "n": "40",
            "policy": "stay",
            "steps": "300",
            "share": "sequential",
        }
        case = _acceptance_arm(trace, params)

        print("== 1. пересборка бинаря -> промах ==")
        result = _live_run(work, ACCEPTANCE_ARM_ARGS)
        result_sha = sha256_text(canonical(result))
        okput, why = cache.put(case, result)
        c.check(okput, "запись легла (%s)" % (why or "ok"))
        first_key = key_of(case)
        c.check(cache.lookup(case).hit, "сразу после записи — попадание")

        st = trace.stat()
        try:
            os.utime(trace, ns=(st.st_atime_ns, st.st_mtime_ns + 3600 * 10**9))
            touched = cache.lookup(case)
            c.check(
                not touched.hit,
                "touch бинаря (содержимое то же, mtime новый) — промах",
                touched.reason,
            )
            c.check(
                touched.key != first_key,
                "и ключ действительно другой",
                "%s -> %s" % (first_key[:12], (touched.key or "-")[:12]),
            )
        finally:
            os.utime(trace, ns=(st.st_atime_ns, st.st_mtime_ns))
        c.check(cache.lookup(case).hit, "mtime возвращён — снова попадание")

        if OTHER_TRACE.exists():
            other_key = key_of(_acceptance_arm(OTHER_TRACE, params))
            c.check(
                other_key != first_key,
                "другая НАСТОЯЩАЯ сборка того же коммита — другой ключ",
                "%s vs %s" % (first_key[:12], other_key[:12]),
            )
            c.check(
                cache.get(_acceptance_arm(OTHER_TRACE, params)) is None,
                "и попадания на неё нет: результат чужой сборки не выдаётся",
            )
        else:
            c.note("второй сборки нет (%s) — сильная форма приёмки 1 пропущена" % OTHER_TRACE)

        print("== 2. перестановка ключей params -> тот же ключ, попадание ==")
        permuted = {"share": "sequential", "steps": "300", "policy": "stay",
                    "n": "40", "cells": "20"}
        c.check(
            key_of(_acceptance_arm(trace, permuted)) == first_key,
            "ключ не изменился от порядка ключей",
        )
        c.check(
            cache.lookup(_acceptance_arm(trace, permuted)).hit,
            "попадание по переставленным параметрам",
        )

        print("== 3. изменение одного параметра -> другой ключ, промах ==")
        changed = dict(params, n="41")
        c.check(key_of(_acceptance_arm(trace, changed)) != first_key, "изменённый n даёт другой ключ")
        lk = cache.lookup(_acceptance_arm(trace, changed))
        c.check(not lk.hit, "и промах", lk.reason)

        print("== 4. обрезанная / испорченная запись -> промах с причиной ==")
        path = cache.entry_path(first_key)
        original = path.read_bytes()
        path.write_bytes(original[: max(1, len(original) // 2)])
        lk = cache.lookup(case)
        c.check(
            not lk.hit and lk.reason.startswith("truncated"),
            "обрезанная запись — промах с причиной truncated",
            lk.reason,
        )
        fresh = _live_run(work, ACCEPTANCE_ARM_ARGS)
        c.check(
            sha256_text(canonical(fresh)) == result_sha,
            "прогон ПРОДОЛЖИЛСЯ после испорченной записи и дал тот же результат",
        )
        path.write_bytes(original)
        body = original.decode("utf-8").split("\n")[2]
        digest = original.decode("utf-8").split("\n")[1]
        # Случайная порча: тело разошлось с хешем во второй строке.
        path.write_bytes(
            (
                "RUN-CACHE/%d\n%s\n%s\n"
                % (CACHE_FORMAT, digest, body.replace('"alive":', '"alive":1'))
            ).encode("utf-8")
        )
        lk = cache.lookup(case)
        c.check(
            not lk.hit and lk.reason.startswith("checksum-mismatch"),
            "испорченное тело без пересчёта хеша — промах",
            lk.reason,
        )
        # А запись, пересчитанная целиком, неотличима от настоящей: у кэша нет
        # ключа подписи. Это названная граница, а не обещание.
        forged = json.loads(body)
        forged["payload"]["alive"] = -1
        forged_body = canonical(forged)
        path.write_bytes(
            (
                "RUN-CACHE/%d\n%s\n%s\n"
                % (CACHE_FORMAT, sha256_text(forged_body), forged_body)
            ).encode("utf-8")
        )
        lk = cache.lookup(case)
        c.note(
            "граница: запись, пересчитанная с верным хешем, отдаётся как попадание (%s) — "
            "кэш не подпись и не защищает от того, у кого есть запись в lab/state/"
            % ("попадание" if lk.hit else lk.reason)
        )
        path.write_bytes(original)
        c.check(cache.lookup(case).hit, "запись восстановлена — снова попадание")

        print("== 5. попадание байт-в-байт ==")
        got = cache.get(case)
        c.check(
            sha256_text(canonical(got)) == result_sha,
            "попадание в том же процессе: sha256 совпал",
            result_sha[:16],
        )
        spec = work / "spec.json"
        spec.write_text(
            json.dumps(
                {
                    "exe": str(trace),
                    "params": params,
                    "engine": ACCEPTANCE_ENGINE,
                    "schema": ACCEPTANCE_SCHEMA,
                    "name": "acceptance",
                    "root": str(state),
                }
            ),
            encoding="utf-8",
        )
        proc = subprocess.run(
            [sys.executable, "-c", ACCEPTANCE_CHILD, str(ROOT), str(spec)],
            capture_output=True,
            text=True,
        )
        out = proc.stdout.strip().split()
        c.check(
            proc.returncode == 0 and out and out[0] == "HIT",
            "другой процесс тоже видит попадание",
            "%s %s" % (proc.stdout.strip(), proc.stderr.strip()[-200:]),
        )
        c.check(
            len(out) > 1 and out[1] == result_sha,
            "и отдаёт тот же sha256",
            (out[1][:16] if len(out) > 1 else "-"),
        )

        print("== 6. selftest прибора ==")
        rc = selftest()
        c.check(rc == 0, "run_cache.py --selftest зелёный")

        if cost_grid:
            print("== 7. цена на настоящей сетке: %s ==" % cost_grid)
            grid_cost(cost_grid)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print("ACCEPTANCE: %d ok, %d bad" % (c.ok, c.bad))
    for label in c.failed:
        print("  провалилось: %s" % label)
    return 0 if c.bad == 0 else 1


def grid_cost(grid: str) -> None:
    """Холодный и тёплый прогон одной сетки: стена и счёт попаданий."""
    shared = ROOT / STATE_SUBDIR
    backup = pathlib.Path(tempfile.mkdtemp(prefix="run-cache-backup-")) / "cache"
    had = shared.exists()
    if had:
        shutil.move(str(shared), str(backup))

    def once(label: str) -> None:
        t0 = time.time()
        proc = subprocess.run(
            [sys.executable, grid], cwd=str(ROOT), capture_output=True, text=True
        )
        wall = time.time() - t0
        line = ""
        for ln in proc.stdout.splitlines():
            if ln.startswith("run-cache:"):
                line = ln.strip()
        print("  %-5s wall %6.2f s  rc=%d  %s" % (label, wall, proc.returncode, line))

    try:
        once("cold")
        once("warm")
    finally:
        if shared.exists():
            shutil.rmtree(shared, ignore_errors=True)
        if had:
            shutil.move(str(backup), str(shared))
        shutil.rmtree(backup.parent, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Кэш прогонов сетки, промахивающийся при любом сомнении"
    )
    ap.add_argument("--stats", action="store_true", help="попадания, промахи, байты, старейшая запись")
    ap.add_argument("--acceptance", action="store_true",
                    help="приёмки на настоящем бинаре core/target/release/trace")
    ap.add_argument("--cost", action="store_true", help="с --acceptance: ещё и холод/тепло одной сетки")
    ap.add_argument("--grid", default="checks/exp99_protocol_capacity.py",
                    help="сетка для --cost")
    ap.add_argument("--gc", action="store_true", help="вытеснение по капу и уборка tmp")
    ap.add_argument("--selftest", action="store_true", help="адверсариальная самопроверка")
    ap.add_argument("--root", default=None, help="каталог состояния (по умолчанию lab/state/run-cache)")
    ap.add_argument("--cap-bytes", type=int, default=DEFAULT_CAP_BYTES, help="кап кэша в байтах")
    ap.add_argument("--name", default="run-cache", help="имя семейства в сводке")
    args = ap.parse_args(argv)

    if args.acceptance:
        return acceptance(cost_grid=args.grid if args.cost else None)

    if args.selftest:
        return selftest()

    root = pathlib.Path(args.root) if args.root else None
    cache = open_cache(args.name, root=root, cap_bytes=args.cap_bytes)

    rc = 0
    if args.gc:
        r = cache.gc()
        print(
            "gc: tmp удалено %d, вытеснено %d (%d байт), теперь %d байт, журнал свёрнут на %d байт"
            % (r["tmp_removed"], r["evicted"], r["freed"], r["bytes"], r["events_compacted"])
        )
    if args.stats or not args.gc:
        print_stats(cache)
    return rc


if __name__ == "__main__":
    sys.exit(main())
