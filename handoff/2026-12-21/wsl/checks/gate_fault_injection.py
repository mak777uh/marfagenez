#!/usr/bin/env python3
"""checks/gate_fault_injection.py — каталог неисправностей КАНАЛА против секций гейта (PR-04, M-91).

## Зачем

Вердикт гейта складывается из трёх вещей: код возврата проверки, её текст и её
артефакт. Каждая из трёх может соврать, и все девять способов уже случались в
этом дереве или в его истории:

    1  rc=0 при пустом stdout      — проверка ничего не сделала, и это неотличимо
                                     от проверки, которой нет;
    2  rc=0 при тексте с RED/FAIL  — вердикт напечатан, но не возвращён;
    3  обрезанный JSONL            — запись кончилась посреди строки;
    4  NaN/Infinity в results      — Python читает, парсер не читает, среднее врёт;
    5  дубль id                    — два узла/задачи под одним именем;
    6  залоченная control.db       — «неизвестно» выдано за «зелено»;
    7  timeout                     — обрезанный канал принят за вердикт;
    8  битая кодировка             — байты есть, смысла нет;
    9  `return 0` перед проверками — напечатанное как исполненное (прецедент
                                     02.12.2026, PROTOCOL §12.3: десять проверок).

Гейт, который судит только по `rc`, пропускает 8 классов из 9. Это не оценка, а
измерение: `--matrix` гоняет каждую неисправность через НАСТОЯЩИЕ функции гейта
(`keep`, `preflight_check` и правило счёта `run_preflight`), извлечённые из
`run.sh`, и печатает рядом две меры — что делает машинерия сегодня и что делает
контракт канала.

## Правило

* На каждом классе — RED и ИМЯ правильной секции: вердикт печатается как
  `RED <секция> <класс> <что именно сломано>`.
* Неизвестный класс — **fail-closed**: пропуск запрещён, значит RED. Класс,
  которого прибор не знает, не может быть зелёным по построению.
* Сторон две, и обе проверяются: чистая запись канала обязана быть зелёной,
  подложенный дефект — красным **поимённо**. `--selftest` проверяет обе стороны
  плюс мутантов: выключишь правило — фикстура обязана позеленеть, значит
  краснота шла именно от правила, а не от соседнего.

## Числа

`--matrix` печатает покрытие числом и пишет `lab/gate-fault-matrix.json`;
`--check` краснеет, если артефакт отстал от дерева. В `preflight` идёт только
`--selftest`: тяжёлая часть — отдельная секция `bash run.sh gatefault` (гейт
обязан оставаться быстрым, GS-01/Q-035).

## Использование

    python3 checks/gate_fault_injection.py --selftest        # preflight, доли секунды
    python3 checks/gate_fault_injection.py --matrix          # секция gatefault
    python3 checks/gate_fault_injection.py --matrix --write  # + артефакт
    python3 checks/gate_fault_injection.py --check           # артефакт не отстал
    python3 checks/gate_fault_injection.py --json            # матрица машинным видом
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUN = ROOT / "run.sh"
PROTOCOL = ROOT / "PROTOCOL.md"
MATRIX_PATH = ROOT / "lab" / "gate-fault-matrix.json"

# ---------------------------------------------------------------------------
# Каталог классов. Порядок = порядок проверки в судье (первое сработавшее
# правило даёт вердикт): кодировка раньше, пустой stdout позже — иначе пустая
# выдача маскировала бы битые байты.
# ---------------------------------------------------------------------------
CANON = (
    ("bad_encoding", "битая кодировка"),
    ("timeout", "timeout: канал обрезан дедлайном"),
    ("locked_db", "залоченная control.db"),
    ("false_count", "return 0 перед проверками"),
    ("red_text_rc0", "rc=0 при тексте с RED/FAIL"),
    ("nan_in_results", "NaN/Infinity в results"),
    ("duplicate_id", "дубль id"),
    ("truncated_jsonl", "обрезанный JSONL посреди строки"),
    ("empty_stdout", "rc=0 при пустом stdout"),
)
KNOWN = tuple(name for name, _ in CANON)
TITLES = dict(CANON)

# Классы, которые объявляют вердикт словами.
RED_TEXT = re.compile(r"(?:FAIL|GATE_RED|Traceback|ОШИБКА)")
LOCKED = re.compile(r"database is locked|SQLITE_BUSY|база заблокирована", re.IGNORECASE)
ID_KEYS = ("id", "task_id")


class ExtractionError(RuntimeError):
    """run.sh не дал ровно одного ожидаемого фрагмента — fail-closed."""


# ---------------------------------------------------------------------------
# Запись канала: то, что проверка отдаёт гейту. Всё остальное — производные.
# ---------------------------------------------------------------------------
class Chan:
    __slots__ = ("rc", "out", "err", "timed_out", "declared", "executed")

    def __init__(self, rc, out=b"", err=b"", timed_out=False, declared=None, executed=None):
        self.rc = rc
        self.out = out
        self.err = err
        self.timed_out = timed_out
        self.declared = declared
        self.executed = executed

    def __repr__(self):
        return (f"Chan(rc={self.rc}, out={len(self.out)}B, err={len(self.err)}B, "
                f"timed_out={self.timed_out})")


class Verdict:
    __slots__ = ("red", "klass", "detail", "section")

    def __init__(self, red, klass, detail, section=""):
        self.red = red
        self.klass = klass
        self.detail = detail
        self.section = section

    def __repr__(self):
        return f"Verdict(red={self.red}, klass={self.klass}, section={self.section!r})"


class Fixture:
    """Подложенный дефект: запись канала + честное описание того, что подложено."""

    __slots__ = ("klass", "chan", "planted", "evidence")

    def __init__(self, klass, chan, planted, evidence=""):
        self.klass = klass
        self.chan = chan
        self.planted = planted
        self.evidence = evidence


# ---------------------------------------------------------------------------
# Разбор канала
# ---------------------------------------------------------------------------
def _decode(chan):
    """(текст, (позиция, байт) либо None). Текст нужен всем правилам: байты
    канала — это не текст, пока они не декодируются."""
    try:
        text = chan.out.decode("utf-8")
    except UnicodeDecodeError as exc:
        return chan.out.decode("utf-8", "replace"), (exc.start, chan.out[exc.start])
    return text, None


def _looks_like_json(line):
    """Строка, которая притязает быть JSON-записью. `[preflight lbl: 0с, rc=0]`
    начинается с квадратной скобки, но JSON-записью не является; без этой
    проверки любая лог-строка в скобках считалась бы обрезанным JSONL."""
    stripped = line.strip()
    if not stripped or stripped[0] not in "{[":
        return False
    rest = stripped[1:].lstrip()
    return bool(rest) and rest[0] in '"{['


def _json_lines(text):
    """(номер строки, объект) для каждой строки, начинающейся как JSON."""
    for number, line in enumerate(text.splitlines(), 1):
        if not _looks_like_json(line):
            continue
        try:
            yield number, json.loads(line.strip())
        except json.JSONDecodeError:
            continue


def _json_whole(text):
    stripped = text.strip()
    if not stripped or stripped[0] not in "{[":
        return None
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        return None


def _nonfinite_paths(node, prefix=""):
    out = []
    if isinstance(node, dict):
        for key, value in node.items():
            out += _nonfinite_paths(value, f"{prefix}.{key}" if prefix else str(key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            out += _nonfinite_paths(value, f"{prefix}[{index}]")
    elif isinstance(node, float) and not math.isfinite(node):
        if node != node:
            out.append((prefix or "корень", "NaN"))
        else:
            out.append((prefix or "корень", "Infinity" if node > 0 else "-Infinity"))
    return out


def _broken_jsonl_line(text):
    """(номер, сообщение) первой неразбираемой JSONL-строки либо None."""
    for number, line in enumerate(text.splitlines(), 1):
        if not _looks_like_json(line):
            continue
        try:
            json.loads(line.strip())
        except json.JSONDecodeError as exc:
            tail = "канал кончился посреди записи" if number == len(text.splitlines()) else "строка повреждена"
            return number, f"{exc.msg} (столбец {exc.colno}), {tail}"
    return None


# ---------------------------------------------------------------------------
# Правила. Каждое возвращает текст «что именно сломано» либо None.
# ---------------------------------------------------------------------------
def _rule_bad_encoding(chan, text, dec):
    if dec is None:
        return None
    position, byte = dec
    return f"stdout не декодируется как utf-8: байт 0x{byte:02x} на позиции {position}"


def _rule_timeout(chan, text, dec):
    if chan.timed_out or chan.rc == 124:
        return "проверка убита по дедлайну: обрезанную выдачу нельзя принимать за вердикт"
    return None


def _rule_locked_db(chan, text, dec):
    for where, chunk in (("stdout", text), ("stderr", chan.err.decode("utf-8", "replace"))):
        match = LOCKED.search(chunk)
        if match:
            return f"{where}: {match.group(0)!r} — состояние неизвестно, а не зелено"
    return None


def _rule_false_count(chan, text, dec):
    if chan.declared is None or chan.executed is None:
        return None
    if chan.executed < chan.declared:
        lost = chan.declared - chan.executed
        return (f"исполнено {chan.executed} из объявленных {chan.declared}: "
                f"{lost} стоят после return — напечатаны как исполненные")
    return None


def _rule_red_text(chan, text, dec):
    if chan.rc != 0:
        return None
    match = RED_TEXT.search(text)
    if match:
        return f"rc=0, а в тексте {match.group(0)!r}"
    return None


def _rule_nan(chan, text, dec):
    docs = []
    whole = _json_whole(text)
    if whole is not None:
        docs.append(whole)
    else:
        docs += [obj for _, obj in _json_lines(text)]
    for doc in docs:
        broken = _nonfinite_paths(doc)
        if broken:
            path, token = broken[0]
            more = f" (и ещё {len(broken) - 1})" if len(broken) > 1 else ""
            return f"{token} в results по пути {path}{more}"
    return None


def _rule_duplicate_id(chan, text, dec):
    seen = {}
    for number, obj in _json_lines(text):
        if not isinstance(obj, dict):
            continue
        for key in ID_KEYS:
            if key not in obj:
                continue
            value = obj[key]
            if not isinstance(value, (str, int)):
                continue
            if value in seen:
                return f"id {value!r}: строки {seen[value]} и {number} под одним именем"
            seen[value] = number
    return None


def _rule_truncated_jsonl(chan, text, dec):
    if _json_whole(text) is not None:
        return None  # один документ целиком — это JSON, а не поток JSONL
    broken = _broken_jsonl_line(text)
    if broken:
        number, message = broken
        return f"строка {number} не разбирается: {message}"
    return None


def _rule_empty_stdout(chan, text, dec):
    if chan.rc == 0 and not text.strip() and not chan.err.strip():
        return "rc=0, но stdout пуст: молчащая проверка неотличима от отсутствующей"
    return None


RULES = (
    ("bad_encoding", _rule_bad_encoding),
    ("timeout", _rule_timeout),
    ("locked_db", _rule_locked_db),
    ("false_count", _rule_false_count),
    ("red_text_rc0", _rule_red_text),
    ("nan_in_results", _rule_nan),
    ("duplicate_id", _rule_duplicate_id),
    ("truncated_jsonl", _rule_truncated_jsonl),
    ("empty_stdout", _rule_empty_stdout),
)


def make_judge(disabled=frozenset(), unknown_red=True, drop_section=False):
    """Судья канала. Параметры — только для мутантов в `--selftest`."""

    def judge(chan, declared_class=None, section=""):
        label = "" if drop_section else section
        if declared_class is not None and declared_class not in KNOWN:
            if unknown_red:
                return Verdict(True, "unknown_class",
                               f"класс {declared_class!r} прибору неизвестен: "
                               f"пропуск запрещён, значит RED", label)
            return Verdict(False, "unknown_class", "мутант: неизвестный класс пропущен", label)
        text, dec = _decode(chan)
        for klass, rule in RULES:
            if klass in disabled:
                continue
            detail = rule(chan, text, dec)
            if detail:
                return Verdict(True, klass, detail, label)
        return Verdict(False, "clean",
                       "канал чист: rc=0, текста RED нет, артефакт разбирается", label)

    return judge


def render(verdict):
    head = "RED  " if verdict.red else "green"
    return f"  {head} {verdict.section:<10} {verdict.klass:<16} {verdict.detail}"


# ---------------------------------------------------------------------------
# Извлечение настоящей машинерии гейта из run.sh. Ровно одно совпадение —
# иначе fail-closed: две функции с одним именем не дают сказать, что измерено.
# ---------------------------------------------------------------------------
def _extract(run_text, name, strict=True):
    pattern = rf"(?ms)^{re.escape(name)}\(\) \{{\n.*?^\}}"
    found = re.findall(pattern, run_text)
    if strict and len(found) != 1:
        raise ExtractionError(
            f"функция {name}() встречается в run.sh {len(found)} раз, ожидалась одна")
    if not found:
        raise ExtractionError(f"функция {name}() не найдена в run.sh")
    return found[0]


def extract(run_text, name):
    return _extract(run_text, name, strict=True)


def section_bodies(run_text):
    bodies = {}
    for match in re.finditer(r"(?ms)^do_([a-z0-9]+)\(\) \{\n(.*?)^\}", run_text):
        bodies[match.group(1)] = match.group(0)
    bodies["preflight"] = extract(run_text, "run_preflight")
    return bodies


#: Секции, на которых меряется каталог. Список объявлен здесь, а не собран
#: регуляркой, ровно затем, чтобы переименование секции в run.sh красило
#: матрицу, а не молча уменьшало покрытие.
SECTIONS = (
    "test", "lean", "reach", "dispatcher", "verus", "build", "exp", "kg",
    "claims", "audit", "export", "agents", "lab", "preflight", "gatefault",
    "inbox", "maininbox", "leangraph",
)

TEXT_JUDGE = re.compile(r"grep[^\n]*\b(?:FAIL|RED)\b")
COUNT_RULE = re.compile(r'PREFLIGHT_RUN"\s+-ne\s+"\$preflight_total')


def audit_sections(run_text):
    """Секции матрицы обязаны существовать в run.sh: пропавшая секция — RED."""
    problems = []
    bodies = section_bodies(run_text)
    for name in SECTIONS:
        if name not in bodies:
            touch = "run_preflight()" if name == "preflight" else f"do_{name}()"
            problems.append(f"секция {name!r} объявлена в матрице, но {touch} в run.sh нет")
    if "preflight" in bodies and not COUNT_RULE.search(bodies["preflight"]):
        problems.append("в run_preflight нет правила счёта исполненных проверок — "
                        "класс false_count нечем ловить")
    return problems


def all_order(run_text):
    """Секции, которые `all` действительно запускает: `gate_start` зовут не одной
    строкой (reach и exp стартуют отдельно, по зависимостям DAG)."""
    order = []
    for match in re.finditer(r"(?m)^\s*gate_start ([a-z0-9 ]+?)\s*$", run_text):
        for name in match.group(1).split():
            if name not in order:
                order.append(name)
    return order


# ---------------------------------------------------------------------------
# Фикстуры: подложенный дефект строится из ЖИВОГО дерева, где это возможно.
# ---------------------------------------------------------------------------
def _read_text(path):
    return path.read_text(encoding="utf-8")


def _require_text(path):
    """Фикстуры строятся из живого дерева: нет источника — RED, а не пустая проба."""
    if not path.exists():
        raise RuntimeError(f"фикстуру не из чего собрать: нет {path}")
    return _read_text(path)


def _replace_number(node, value):
    """Настоящая замена: обходит структуру и подменяет первый числовой лист."""
    marker = {"done": False}

    def walk(container):
        if isinstance(container, dict):
            for key in container:
                child = container[key]
                if isinstance(child, bool):
                    continue
                if isinstance(child, (int, float)) and not marker["done"]:
                    container[key] = value
                    marker["done"] = True
                    return
                walk(child)
        elif isinstance(container, list):
            for index, child in enumerate(container):
                if isinstance(child, bool):
                    continue
                if isinstance(child, (int, float)) and not marker["done"]:
                    container[index] = value
                    marker["done"] = True
                    return
                walk(child)

    walk(node)
    return marker["done"]


def _fx_bad_encoding(root):
    source = root / "PROTOCOL.md"
    line = ""
    if source.exists():
        for candidate in _require_text(source).splitlines():
            if candidate.startswith("**Правило"):
                line = candidate.strip()
                break
    text = "  ok  документ прочитан: " + (line or "Правило") + "\n"
    raw = text.encode("cp1251", "replace")
    return Fixture(
        "bad_encoding", Chan(rc=0, out=raw),
        "текст PROTOCOL.md перекодирован в cp1251: канал печатает байты, а не utf-8",
        evidence=f"{len(raw)} байт cp1251, первая нечитаемая позиция — в судье",
    )


def _fx_timeout(deadline):
    try:
        subprocess.run([sys.executable, "-c", "import time; time.sleep(5)"],
                       capture_output=True, timeout=deadline)
    except subprocess.TimeoutExpired:
        pass
    return Fixture(
        "timeout", Chan(rc=124, out=b"", err=b"", timed_out=True),
        f"проверка убита по дедлайну {deadline}с (подложен настоящий sleep 5)",
        evidence=f"дедлайн {deadline}с, rc=124",
    )


def _fx_locked_db(tmp):
    db = tmp / "control.db"
    holder = sqlite3.connect(db)
    holder.execute("CREATE TABLE tasks(id TEXT PRIMARY KEY, state TEXT)")
    holder.execute("INSERT INTO tasks VALUES('M-90','закрыто')")
    holder.commit()
    holder.execute("BEGIN EXCLUSIVE")
    holder.execute("INSERT INTO tasks VALUES('M-91','сейчас')")
    probe = "\n".join([
        "import sqlite3, sys",
        "c = sqlite3.connect(sys.argv[1], timeout=0.05)",
        "try:",
        "    c.execute(\"INSERT INTO tasks VALUES('M-92','ждёт-агента')\")",
        "    c.commit()",
        "    print('ЗАПИСЬ ПРОШЛА')",
        "except sqlite3.OperationalError as exc:",
        "    print('SQLITE_OPERATIONAL: ' + str(exc), file=sys.stderr)",
        "    raise SystemExit(1)",
    ]) + "\n"
    second = subprocess.run([sys.executable, "-c", probe, str(db)],
                            capture_output=True, timeout=30)
    holder.rollback()
    holder.close()
    real = (second.stderr or b"").decode("utf-8", "replace").strip().replace(str(tmp), "<tmp>")
    if second.returncode == 0 or "locked" not in real.lower():
        raise RuntimeError(
            f"настоящую блокировку sqlite получить не удалось: rc={second.returncode}, "
            f"stderr={real!r} — фикстура не несёт дефекта, экзамен обязан упасть")
    swallowed = f"очередь не прочитана: {real} (ошибка проглочена, вердикт 0)".encode("utf-8")
    return Fixture(
        "locked_db", Chan(rc=0, out=swallowed),
        "настоящая блокировка sqlite: вторая запись ждёт, её ошибка проглочена в текст при rc=0",
        evidence=f"вторая запись: rc={second.returncode}, текст {real!r}",
    )


def _grab_count(blob, done, pattern, what):
    found = re.search(pattern, blob)
    if not found:
        raise RuntimeError(
            f"фикстура false_count: в выдаче нет {what} (rc={done.returncode}); "
            f"хвост выдачи: {blob[-300:]!r}")
    return int(found.group(1))


def _fx_false_count(run_text, tmp):
    section_fn = extract(run_text, "section")
    preflight_fn = extract(run_text, "preflight_check")
    reachable = "\n".join(f"  preflight_check lbl{i:02d} cmd_ok" for i in range(0, 3))
    unreachable = "\n".join(f"  preflight_check lbl{i:02d} cmd_ok" for i in range(3, 13))
    script = "\n".join([
        "#!/usr/bin/env bash",
        "set -uo pipefail",
        section_fn,
        preflight_fn,
        'PREFLIGHT_FAILED=""; PREFLIGHT_RUN=0',
        "cmd_ok() { return 0; }",
        "run_checks() {",
        '  section "фикстура"',
        reachable,
        "  return 0",
        unreachable,
        "}",
        "run_checks",
        'echo "EXECUTED=$PREFLIGHT_RUN"',
        'echo "DECLARED=$(grep -cE \'^[[:space:]]*preflight_check[[:space:]]\' "$0")"',
        "exit 0",
    ]) + "\n"
    path = tmp / "preflight_return0.sh"
    path.write_text(script, encoding="utf-8")
    done = subprocess.run(["bash", str(path)], capture_output=True, timeout=120)
    blob = (done.stdout + done.stderr).decode("utf-8", "replace")
    executed = _grab_count(blob, done, r"EXECUTED=(\d+)", "EXECUTED")
    declared = _grab_count(blob, done, r"DECLARED=(\d+)", "DECLARED")
    if executed >= declared:
        raise RuntimeError(
            f"фикстура false_count не воспроизвела дефект: исполнено {executed} "
            f"из объявленных {declared}")
    return Fixture(
        "false_count", Chan(rc=done.returncode, out=blob.encode(), declared=declared,
                           executed=executed),
        "десять preflight_check за return 0: печатаются как исполненные (прецедент 02.12)",
        evidence=f"объявлено {declared}, исполнено {executed}, скрипт вернул rc={done.returncode}",
    )


def _fx_red_text():
    body = ("  FAIL: fake KG edge invariant (dangling edge C-001 -> C-999)\n"
            "  итог: 0 висячих рёбер\n").encode()
    return Fixture(
        "red_text_rc0", Chan(rc=0, out=body),
        "rc=0 и слово FAIL в тексте (та самая строка, которую do_kg ловит grep-ом)",
        evidence="текст: FAIL в первой строке, код возврата 0",
    )


def _fx_nan(root):
    for path in sorted((root / "results").rglob("*.json"))[:60]:
        try:
            if path.stat().st_size > 400_000:
                continue
            doc = json.loads(_read_text(path))
        except (json.JSONDecodeError, OSError, UnicodeDecodeError):
            continue
        if not _replace_number(doc, float("nan")):
            continue
        text = json.dumps(doc, ensure_ascii=False, allow_nan=True, indent=1)
        return Fixture(
            "nan_in_results", Chan(rc=0, out=text.encode()),
            f"число в живом results/{path.relative_to(root / 'results')} заменено на NaN "
            "(Python читает, парсер — нет)",
            evidence=f"источник {path.relative_to(root)}",
        )
    body = b'{\n "sd": NaN,\n "n": 10\n}\n'
    return Fixture("nan_in_results", Chan(rc=0, out=body),
                   "документ results со значением NaN",
                   evidence="живой results/*.json не найден, фикстура синтетическая")


def _fx_duplicate_id(root):
    source = root / "kg" / "nodes.jsonl"
    first = _require_text(source).splitlines()[0]
    ident = json.loads(first).get("id", "?")
    out = (first + "\n" + first + "\n").encode()
    return Fixture(
        "duplicate_id", Chan(rc=0, out=out),
        f"строка узла {ident} из kg/nodes.jsonl повторена дважды",
        evidence=f"id {ident!r} в строках 1 и 2",
    )


def _fx_truncated_jsonl(root):
    source = root / "kg" / "nodes.jsonl"
    lines = _require_text(source).splitlines()
    head = lines[:4]
    broken = lines[4][: max(8, len(lines[4]) // 2)]
    out = ("\n".join(head) + "\n" + broken).encode()
    return Fixture(
        "truncated_jsonl", Chan(rc=0, out=out),
        "четыре строки kg/nodes.jsonl целиком и половина пятой",
        evidence=f"строка 5 обрезана на {len(broken)} символах из {len(lines[4])}",
    )


def _fx_empty_stdout():
    return Fixture(
        "empty_stdout", Chan(rc=0, out=b"", err=b""),
        "проверка вернула 0 и не напечатала ничего",
        evidence="out=0B, err=0B, rc=0",
    )


def _fx_clean(root):
    nodes = _require_text(root / "kg" / "nodes.jsonl").splitlines()[:3]
    out = ("  ok  кг: 0 висячих рёбер\n"
           + "\n".join(nodes)
           + "\n  ok  edges: инвариант держится\n").encode()
    return Fixture(
        "clean", Chan(rc=0, out=out, declared=3, executed=3),
        "чистый канал: rc=0, текста RED нет, JSONL разбирается, id уникальны, счёт совпал",
        evidence="три настоящие строки kg/nodes.jsonl",
    )


def build_fixtures(root=ROOT, deadline=0.3):
    """Все фикстуры строятся заново на каждом прогоне: дефект подложен сейчас."""
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="gatefault-"))
    fixtures = {}
    fixtures["bad_encoding"] = _fx_bad_encoding(root)
    fixtures["timeout"] = _fx_timeout(deadline)
    fixtures["locked_db"] = _fx_locked_db(tmp)
    fixtures["false_count"] = _fx_false_count(_read_text(RUN) if RUN.exists() else "",
                                              tmp)
    fixtures["red_text_rc0"] = _fx_red_text()
    fixtures["nan_in_results"] = _fx_nan(root)
    fixtures["duplicate_id"] = _fx_duplicate_id(root)
    fixtures["truncated_jsonl"] = _fx_truncated_jsonl(root)
    fixtures["empty_stdout"] = _fx_empty_stdout()
    return fixtures, tmp, _fx_clean(root)


# ---------------------------------------------------------------------------
# Настоящая машинерия гейта: измеряем, что делают keep и preflight_check
# с каждой записью канала. Не догадка — прогон извлечённого кода.
# ---------------------------------------------------------------------------
def measure_machinery(run_text, fixtures, tmp):
    keep_fn = extract(run_text, "keep")
    preflight_fn = extract(run_text, "preflight_check")
    lines = [
        "#!/usr/bin/env bash",
        "set -uo pipefail",
        "section() { :; }",
        keep_fn,
        preflight_fn,
        'FAILED=""; RC=0',
        'ok() { return 0; }',
        'bad() { return 2; }',
        'late() { return 124; }',
    ]
    codes = {}
    for klass, fixture in fixtures.items():
        rc = fixture.chan.rc
        codes[klass] = rc
        command = "ok" if rc == 0 else ("late" if rc == 124 else "bad")
        lines += [
            'PREFLIGHT_FAILED=""; PREFLIGHT_RUN=0; FAILED=""; RC=0',
            f"preflight_check lbl_{klass} {command}",
            f"keep {rc} sect",
            f'echo "MACHINE|{klass}|preflight=${{PREFLIGHT_FAILED:-none}}|keep_rc=$RC"',
        ]
    script = tmp / "machinery.sh"
    script.write_text("\n".join(lines) + "\n", encoding="utf-8")
    done = subprocess.run(["bash", str(script)], capture_output=True, timeout=120)
    blob = (done.stdout + done.stderr).decode("utf-8", "replace")
    measured = {}
    for line in blob.splitlines():
        if not line.startswith("MACHINE|"):
            continue
        _, klass, preflight, keep_rc = line.split("|", 3)
        rc = int(keep_rc.split("=", 1)[1] or 0)
        if rc == 3:
            measured[klass] = "skip"  # rc=3 — «проверять нечего», preflight_check так и считает
            continue
        red = rc != 0 or f"lbl_{klass}" in preflight
        measured[klass] = "red" if red else "green"
    missing = [klass for klass in fixtures if klass not in measured]
    if missing:
        raise RuntimeError(f"машинерия гейта не отчиталась по классам: {missing}")
    return measured, codes


# ---------------------------------------------------------------------------
# Матрица «неисправность × секция»
# ---------------------------------------------------------------------------
def gate_alone(klass, section, machinery, bodies, codes):
    """Поймала бы клетку САМА машинерия гейта (без контракта канала) и почему."""
    if machinery.get(klass) == "red":
        if klass == "timeout":
            return True, ("rc=124 передаётся наружу; своего дедлайна у гейта нет — "
                          "класс держится тем, кто выставил timeout")
        return True, f"rc={codes[klass]} — код возврата красит"
    if klass == "red_text_rc0" and TEXT_JUDGE.search(bodies.get(section, "")):
        return True, "в теле секции есть свой судья grep FAIL/RED"
    if klass == "false_count" and section == "preflight" and COUNT_RULE.search(bodies.get(section, "")):
        return True, "правило счёта в run_preflight"
    return False, "слеп"


def compute(root=ROOT, deadline=0.3):
    run_text = _read_text(RUN)
    protocol_text = _read_text(PROTOCOL) if PROTOCOL.exists() else ""
    problems = audit_sections(run_text)
    bodies = section_bodies(run_text)
    fixtures, tmp, clean = build_fixtures(root, deadline)
    try:
        machinery, codes = measure_machinery(run_text, fixtures, tmp)
        judge = make_judge()
        order = all_order(run_text)

        classes = []
        cells_total = cells_contract = cells_gate = 0
        blind = []
        for klass, fixture in fixtures.items():
            verdict = judge(fixture.chan, section=SECTIONS[0])
            got = verdict.red and verdict.klass == klass
            section_red = 0
            section_gate = 0
            whys = []
            for section in SECTIONS:
                cells_total += 1
                cell = judge(fixture.chan, section=section)
                if (cell.red and cell.klass == klass and cell.section == section
                        and render(cell).startswith("  RED")):
                    section_red += 1
                catches, why = gate_alone(klass, section, machinery, bodies, codes)
                if catches:
                    section_gate += 1
                    if why not in whys:
                        whys.append(why)
                else:
                    blind.append((klass, section, why))
            cells_contract += section_red
            cells_gate += section_gate
            classes.append({
                "klass": klass,
                "title": TITLES[klass],
                "planted": fixture.planted,
                "judge": "red " + verdict.klass if verdict.red else "green",
                "judge_ok": got,
                "gate_machinery": machinery.get(klass, "?"),
                "cells_red_with_section_name": section_red,
                "cells_gate_alone_red": section_gate,
                "gate_alone_why": whys,
            })

        ghosts = ("class_not_in_catalog", "")
        ghost_cells = ghost_fail_closed = 0
        for ghost in ghosts:
            for section in SECTIONS:
                ghost_cells += 1
                verdict = judge(clean.chan, declared_class=ghost, section=section)
                if (verdict.red and verdict.klass == "unknown_class"
                        and verdict.section == section):
                    ghost_fail_closed += 1

        clean_cells = clean_green = 0
        for section in SECTIONS:
            clean_cells += 1
            verdict = judge(clean.chan, section=section)
            if not verdict.red and verdict.section == section and render(verdict).startswith("  green"):
                clean_green += 1

        sections = [{
            "name": section,
            "in_all": section in order,
            "text_judge": bool(TEXT_JUDGE.search(bodies.get(section, ""))),
        } for section in SECTIONS]

        matrix = {
            "generated_by": "checks/gate_fault_injection.py --matrix --write",
            "run_sh_sha256": hashlib.sha256(run_text.encode()).hexdigest(),
            "protocol_sha256": hashlib.sha256(protocol_text.encode()).hexdigest(),
            "classes": classes,
            "sections": sections,
            "cells": {
                "total": cells_total,
                "contract_red_with_section_name": cells_contract,
                "gate_alone_red": cells_gate,
                "gate_blind": cells_total - cells_gate,
            },
            "unknown_class": {"cells": ghost_cells, "fail_closed": ghost_fail_closed},
            "clean": {"cells": clean_cells, "green": clean_green},
            "blind_cells": [{"klass": k, "section": s, "why": w} for k, s, w in blind],
            "problems": problems,
        }
        return matrix, fixtures, clean, problems
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def pct(part, whole):
    return f"{100.0 * part / whole:.1f}%" if whole else "НЕ ПОСЧИТАНО"


def report(matrix, fixtures, clean):
    cells = matrix["cells"]
    lines = []
    lines.append("КАТАЛОГ НЕИСПРАВНОСТЕЙ КАНАЛА vs СЕКЦИИ ГЕЙТА (PR-04 / M-91)")
    lines.append("")
    lines.append(f"Источники: run.sh sha256={matrix['run_sh_sha256'][:12]}, "
                 f"PROTOCOL.md sha256={matrix['protocol_sha256'][:12]}")
    lines.append(f"Секции: {len(matrix['sections'])} объявлены в матрице; "
                 f"структурных провалов {len(matrix['problems'])}")
    lines.append(f"Классы: {len(matrix['classes'])} неисправностей канала + неизвестный класс")
    lines.append("")
    lines.append("ПОКРЫТИЕ (клетка = неисправность × секция)")
    lines.append("  контракт канала — это каталог правил: 100% значит «у каждой клетки есть")
    lines.append("  названное правило, и оно сработало на подложенном дефекте», а НЕ «гейт это делает».")
    lines.append("  Находка — вторая строка: сколько клеток ловит сегодняшний run.sh сам.")
    lines.append(f"  контракт канала: RED и имя секции {cells['contract_red_with_section_name']} "
                 f"из {cells['total']}  ({pct(cells['contract_red_with_section_name'], cells['total'])})")
    lines.append(f"  та же клетка без контракта, одной машинерией run.sh: "
                 f"{cells['gate_alone_red']} из {cells['total']}  "
                 f"({pct(cells['gate_alone_red'], cells['total'])}) — слепых {cells['gate_blind']}")
    lines.append(f"  неизвестный класс: fail-closed {matrix['unknown_class']['fail_closed']} "
                 f"из {matrix['unknown_class']['cells']} (в покрытие не входит)")
    lines.append(f"  чистое состояние: зелено {matrix['clean']['green']} из {matrix['clean']['cells']}")
    lines.append("")
    lines.append("ПО КЛАССАМ (что именно подложено и чем ловится)")
    judge = make_judge()
    for entry in matrix["classes"]:
        fixture = fixtures[entry["klass"]]
        lines.append(f"  {entry['klass']:<16} {entry['title']}")
        lines.append(f"     подложено: {entry['planted']}")
        if fixture.evidence:
            lines.append(f"     наблюдение: {fixture.evidence}")
        verdict = judge(fixture.chan, section="kg")
        lines.append("     судья: " + render(verdict).strip())
        why = "; ".join(entry["gate_alone_why"]) or "ни одна секция не ловит"
        lines.append(f"     машинерия run.sh сама: {entry['gate_machinery']} "
                     f"(красит {entry['cells_gate_alone_red']} из {len(matrix['sections'])} клеток): {why}")
    lines.append("")
    text_judged = [s["name"] for s in matrix["sections"] if s["text_judge"]]
    lines.append(f"Секции со своим судьёй текста (grep FAIL/RED): {len(text_judged)} из "
                 f"{len(matrix['sections'])} — {', '.join(text_judged) if text_judged else 'ни одной'}")
    lines.append("")
    if matrix["problems"]:
        lines.append("ПРОВАЛЫ СТРУКТУРЫ:")
        for problem in matrix["problems"]:
            lines.append("  ПРОВАЛ: " + problem)
    else:
        lines.append("Структура: 0 провалов — все секции матрицы на месте, правило счёта найдено")
    lines.append("")
    lines.append("СЛЕПЫЕ КЛЕТКИ (класс × секция, где гейт сегодня зелен) — первые 12:")
    for entry in matrix["blind_cells"][:12]:
        lines.append(f"  {entry['klass']:<16} {entry['section']:<10} {entry['why']}")
    if len(matrix["blind_cells"]) > 12:
        lines.append(f"  ... и ещё {len(matrix['blind_cells']) - 12}")
    return lines


# ---------------------------------------------------------------------------
# Экзамен: обе стороны + мутанты.
# ---------------------------------------------------------------------------
def _head(verdict):
    """Первый и второй токены вердикта: вердикт и имя секции."""
    tokens = render(verdict).split()
    return (tokens[0] if tokens else "", tokens[1] if len(tokens) > 1 else "")


def audit_judge(judge, fixtures, clean):
    """Что не так с судьёй. Пустой список — судья держит обе стороны."""
    problems = []
    verdict = judge(clean.chan, section="preflight")
    if verdict.red:
        problems.append(f"чистое состояние покрашено: {verdict.klass} — {verdict.detail}")
    for section in SECTIONS:
        verdict = judge(clean.chan, section=section)
        head, named = _head(verdict)
        if verdict.red or head != "green" or named != section:
            problems.append(f"чистое состояние в секции {section} названо неверно: "
                            f"{render(verdict).strip()}")
    for klass, fixture in fixtures.items():
        verdict = judge(fixture.chan, section="kg")
        if not verdict.red:
            problems.append(f"класс {klass} не покрашен, хотя подложено: {fixture.planted}")
            continue
        if verdict.klass != klass:
            problems.append(f"класс {klass} назван как {verdict.klass}: {verdict.detail}")
            continue
        head, named = _head(verdict)
        if head != "RED" or named != "kg" or klass not in render(verdict):
            problems.append(f"вердикт класса {klass} не назвал секцию: {render(verdict).strip()}")
    for ghost in ("class_not_in_catalog", ""):
        verdict = judge(clean.chan, declared_class=ghost, section="kg")
        if not verdict.red or verdict.klass != "unknown_class":
            problems.append(f"неизвестный класс {ghost!r} не fail-closed: "
                            f"red={verdict.red}, названо {verdict.klass}")
    return problems


def audit_extraction(run_text, strict=True):
    """Извлечение машинерии: по одному совпадению, и никак иначе."""
    problems = []
    for name in ("section", "preflight_check", "keep", "run_preflight", "gate_report"):
        try:
            body = _extract(run_text, name, strict=strict)
        except ExtractionError as exc:
            problems.append(f"run.sh: {exc}")
            continue
        if not body.strip():
            problems.append(f"run.sh: тело {name}() пустое")
    doubled = run_text + "\n\n" + _extract(run_text, "section", strict=False) + "\n"
    try:
        _extract(doubled, "section", strict=strict)
    except ExtractionError:
        pass
    else:
        problems.append("текст с двумя section() принят — измерять нечего, а прибор молчит")
    try:
        _extract("# нет функции\n", "section", strict=strict)
    except ExtractionError:
        pass
    else:
        problems.append("текст без section() принят — пропуск вместо fail-closed")
    return problems


def selftest(deadline=0.25):
    print("SELFTEST: обе стороны — чистое зелено, подложенный дефект красен поимённо")
    print("")
    failures = 0
    run_text = _read_text(RUN)

    fixtures, tmp, clean = None, None, None
    try:
        fixtures, tmp, clean = build_fixtures(ROOT, deadline)
        judge = make_judge()
        clean_problems = audit_judge(judge, fixtures, clean)
        extraction_problems = audit_extraction(run_text)
        section_problems = audit_sections(run_text)
        green_sections = sum(1 for section in SECTIONS
                             if not judge(clean.chan, section=section).red)
        print("ЧИСТАЯ СТОРОНА")
        checks = [
            ("чистая запись канала → зелено",
             not judge(clean.chan, section="kg").red, clean_problems),
            (f"чистая запись × {len(SECTIONS)} секций → зелено {green_sections} из {len(SECTIONS)}",
             green_sections == len(SECTIONS) and not clean_problems, clean_problems),
            ("извлечение из run.sh: 5 функций по одному совпадению",
             not extraction_problems, extraction_problems),
            (f"секции матрицы найдены в run.sh: {len(SECTIONS)} из {len(SECTIONS)}",
             not section_problems, section_problems),
        ]
        for label, ok, details in checks:
            print(f"  {'ok  ' if ok else 'ПРОВАЛ'} {label}")
            for detail in details[:3]:
                print(f"        {detail}")
            failures += 0 if ok else 1
        print("")
        print("ПОДЛОЖЕННАЯ СТОРОНА (каждый класс обязан быть RED и назван своим классом)")
        judge = make_judge()
        for klass in KNOWN:
            fixture = fixtures[klass]
            verdict = judge(fixture.chan, section="kg")
            ok = verdict.red and verdict.klass == klass
            print(f"  {'ok  ' if ok else 'ПРОВАЛ'} {klass:<16} {render(verdict).strip()}")
            if not ok:
                failures += 1
                print(f"        подложено: {fixture.planted}")
        for ghost in ("class_not_in_catalog", ""):
            verdict = judge(clean.chan, declared_class=ghost, section="kg")
            ok = verdict.red and verdict.klass == "unknown_class"
            print(f"  {'ok  ' if ok else 'ПРОВАЛ'} неизвестный класс {ghost!r:<22} → {verdict.klass}: {verdict.detail}")
            failures += 0 if ok else 1
        print("")
        print("МУТАНТЫ (прибор ослаблен — экзамен обязан назвать, что именно сломано)")
        mutants = []
        for klass in KNOWN:
            mutants.append((f"правило {klass} выключено",
                            make_judge(disabled={klass}), fixtures, clean,
                            f"класс {klass} не покрашен"))
        mutants.append(("неизвестный класс зеленеет", make_judge(unknown_red=False),
                        fixtures, clean, "неизвестный класс"))
        mutants.append(("метка секции потеряна в вердикте",
                        make_judge(drop_section=True), fixtures, clean, "не назвал секцию"))
        mutants.append(("судья всегда зелёный", make_judge(disabled=set(KNOWN)), fixtures,
                        clean, "не покрашен"))
        mutants.append(("судья всегда красный",
                        lambda chan, declared_class=None, section="":
                        Verdict(True, "red_text_rc0", "мутант", section),
                        fixtures, clean, "чистое состояние покрашено"))
        caught = 0
        for name, mutant, mut_fixtures, mut_clean, expect in mutants:
            found = audit_judge(mutant, mut_fixtures, mut_clean)
            hit = [p for p in found if expect in p]
            ok = bool(hit)
            caught += 1 if ok else 0
            print(f"  {'пойман ' if ok else 'ПРОВАЛ '} {name}: "
                  f"{hit[0] if hit else 'экзамен не заметил — ' + expect}")
            failures += 0 if ok else 1
        weak = _broken_fixture_probe(fixtures, clean)
        print(f"  {'пойман ' if weak else 'ПРОВАЛ '} фикстура без дефекта на месте класса "
              f"empty_stdout: {weak or 'экзамен не заметил'}")
        failures += 0 if weak else 1
        caught += 1 if weak else 0
        print("")
        print(f"Итог: классов {len(KNOWN)}, чистое состояние проверено по {len(SECTIONS)} секциям; "
              f"мутантов поймано {caught} из {len(mutants) + 1}; провалов {failures}")
        print("ЧИСТО И КРАСНО КАК ОБЕЩАНО" if failures == 0 else "ПРОВАЛ: экзамен не держит сторону")
        return 0 if failures == 0 else 1
    finally:
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)


def _broken_fixture_probe(fixtures, clean):
    """Фикстура, потерявшая дефект, обязана быть замечена: иначе экзамен
    зеленел бы на команде, которая ничего не подкладывает."""
    spoiled = {"empty_stdout": Fixture("empty_stdout", clean.chan,
                                       "мутант: запись на самом деле чистая")}
    problems = audit_judge(make_judge(), spoiled, clean)
    return problems[0] if problems else ""


# ---------------------------------------------------------------------------
def artifact_matrix(matrix):
    return json.dumps(matrix, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def check_artifact(matrix):
    if not MATRIX_PATH.exists():
        print(f"ПРОВАЛ: артефакта нет: {MATRIX_PATH.relative_to(ROOT)} — "
              f"собери его: python3 checks/gate_fault_injection.py --matrix --write")
        return 1
    stored = json.loads(_read_text(MATRIX_PATH))
    fresh = matrix
    if stored == fresh:
        print(f"Артефакт не отстал: {MATRIX_PATH.relative_to(ROOT)} "
              f"совпадает с прогоном, клеток {fresh['cells']['total']}, "
              f"контракт {fresh['cells']['contract_red_with_section_name']} из "
              f"{fresh['cells']['total']}")
        return 0
    keys = sorted(set(stored) | set(fresh))
    changed = [key for key in keys if stored.get(key) != fresh.get(key)]
    print(f"ПРОВАЛ: артефакт отстал от дерева: {MATRIX_PATH.relative_to(ROOT)}; "
          f"разошлись поля: {', '.join(changed)}")
    for key in changed[:4]:
        was = json.dumps(stored.get(key), ensure_ascii=False, sort_keys=True)
        now = json.dumps(fresh.get(key), ensure_ascii=False, sort_keys=True)
        print(f"  {key}: было {was[:110]} → стало {now[:110]}")
    print("  пересобрать: python3 checks/gate_fault_injection.py --matrix --write")
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Каталог неисправностей канала против секций гейта (PR-04 / M-91)")
    parser.add_argument("--selftest", action="store_true",
                        help="обе стороны на фикстурах и мутантах (preflight, дёшево)")
    parser.add_argument("--matrix", action="store_true",
                        help="матрица «неисправность × секция», покрытие числом")
    parser.add_argument("--write", action="store_true",
                        help="с --matrix: перезаписать lab/gate-fault-matrix.json")
    parser.add_argument("--check", action="store_true",
                        help="артефакт не отстал от дерева")
    parser.add_argument("--json", action="store_true", help="матрица машинным видом")
    parser.add_argument("--deadline", type=float, default=0.3,
                        help="дедлайн фикстуры timeout, с (по умолчанию 0.3)")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest(args.deadline)

    matrix, fixtures, clean, problems = compute(ROOT, args.deadline)
    if args.json:
        print(artifact_matrix(matrix), end="")
        return 1 if problems else 0
    if args.write:
        MATRIX_PATH.parent.mkdir(parents=True, exist_ok=True)
        MATRIX_PATH.write_text(artifact_matrix(matrix), encoding="utf-8")
        print(f"записано: {MATRIX_PATH.relative_to(ROOT)} "
              f"sha256={hashlib.sha256(artifact_matrix(matrix).encode()).hexdigest()[:16]}")

    if args.check:
        return check_artifact(matrix)

    for line in report(matrix, fixtures, clean):
        print(line)
    digest = hashlib.sha256(artifact_matrix(matrix).encode()).hexdigest()[:16]
    print("")
    print(f"Матрица: {MATRIX_PATH.relative_to(ROOT)} sha256={digest} "
          f"(собрать: python3 checks/gate_fault_injection.py --matrix --write)")
    if problems:
        print("ПРОВАЛ: структура гейта не совпала с матрицей")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
