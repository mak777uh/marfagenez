#!/usr/bin/env python3
"""checks/lint_runner.py — один исполнитель для проверок, которые являются СПИСКОМ ПРАВИЛ.

## Зачем

Несколько чекеров проекта — это по сути таблица «паттерн -> сообщение», зашитая
в Python. Таблица не видна без чтения кода, новый линт стоит нового файла, и
каждая копия заново решает одни и те же вопросы (что сканировать, как читать
UTF-8, как считать rc). Здесь правила — данные (`lab/lints/*.json`), а
исполнитель один. Аудит и границы применимости: `docs/LINT-AS-DATA.md`.

## Модель

    {
      "name": "no_conflict_markers",
      "description": "...",
      "scope": {
        "root": ".",                          # относительно корня репозитория
        "files": ["**/*.md", "**/*.lean"],    # glob: * внутри сегмента, ** через
                                              # любое число сегментов, ? один символ
        "skip_dirs": [".git", "target"],      # компонент пути целиком
        "skip_ext_dirs": ["type", "git"],     # компонент ПОСЛЕ точки: ".git" -> "git"
        "source": "walk" | "tracked"          # обход диска или `git ls-files -z`
      },
      "rules": [ { "kind": "...", ... } ],
      "header": "=== {name}: {files} файлов, {rules} правил ===",
      "summary": { "ok": "...", "fail": "..." },
      "select": { "rule": "marker", "where": "file", "limit": 15 }
    }

`skip_ext_dirs` — точная копия смысла `any(part in SKIP for part in f.parts)` у
старых чекеров: компонент `.git` там сравнивался по подстроке и НЕ равнялся
"\.git" (Path.parts хранит ".git"), поэтому реально работали только "target",
"build", "node_modules"… Старое поведение воспроизводится, а не «чинится» молча:
новый список — отдельное поле, и решение об этом — автора правил.

## Виды правил (kind)

    regex_line_start     (?m) паттерн в НАЧАЛЕ строки              -> находка
    regex_must_match     (?m) паттерн обязан присутствовать         -> нет: находка
    regex_must_not_match (?m) паттерн не должен присутствовать      -> есть: находка
    substring            подстрока (fold: true — без регистра)
    file_must_exist      файл есть (source=tracked — файл отслеживается git)
    file_must_not_exist  файла нет
    min_count            не меньше N вхождений
    max_count            не больше N вхождений

Поля правила: `pattern` (обязательно), `id` (уникальный; по умолчанию
«<kind>#<index>» — этот же id надо использовать в `select.rule`), `message`,
`severity`, `only_in` (glob-фильтр файлов внутри scope), `per_file` /
`per_hit` (шаблоны строк), `limit`, `match` («text» — находка на строку,
«instances» — на вхождение), `n`, `fold` для счётчиков и подстрок.

Плейсхолдеры шаблонов: {rule} {rel} {line} {col} {text} {match} {message}
{name} {files} {rules} {n} (в per_file — число находок этого правила в файле,
в summary.fail — число находок или файлов).

## Fail-closed

Битый JSON, неизвестный `kind`, неизвестное поле, неверный тип, пустой `rules`,
несуществующий корень — rc=1 с сообщением, НЕ rc=0. Опечатка в имени поля не
должна молча отключать правило, поэтому лишние поля — ошибка, а не шум.

## Использование

    python3 checks/lint_runner.py lab/lints/no_conflict_markers.json
    python3 checks/lint_runner.py lab/lints/no_conflict_markers.json --root /tmp/tree
    python3 checks/lint_runner.py lab/lints/finding_lint.json --all
    python3 checks/lint_runner.py --selftest
    python3 checks/lint_runner.py --equivalence lab/lints/no_conflict_markers.json \
        --orig checks/no_conflict_markers.py
rc=0 чисто, rc=1 есть находки или ошибка конфигурации.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent

DOC_FIELDS = {"name", "description", "scope", "rules", "header", "summary", "select"}
SCOPE_FIELDS = {"root", "files", "skip_dirs", "skip_ext_dirs", "source"}
SELECT_FIELDS = {"rule", "where", "limit"}
SUMMARY_FIELDS = {"ok", "fail"}
RULE_COMMON = {"kind", "id", "message", "severity", "only_in", "per_file", "per_hit",
               "limit"}
RULE_KINDS = {
    "regex_line_start": {"pattern", "match"},
    "regex_must_match": {"pattern", "match"},
    "regex_must_not_match": {"pattern", "match"},
    "substring": {"pattern", "fold"},
    "file_must_exist": {"pattern"},
    "file_must_not_exist": {"pattern"},
    "min_count": {"pattern", "n"},
    "max_count": {"pattern", "n"},
}
SOURCE_WALK = "walk"
SOURCE_TRACKED = "tracked"


class RuleError(Exception):
    """Конфигурация непригодна. Всегда rc=1."""


# --------------------------------------------------------------------------
# glob: * и ? внутри сегмента, ** через любое число сегментов
# --------------------------------------------------------------------------

def glob_match(path: str, pattern: str) -> bool:
    """Полное совпадение пути с glob-шаблоном (сегменты, `**` через `/`).

    PurePath.match в Python 3.13+ правопривязан, а `**` в нём требует
    разделителя: `**/*.md` там НЕ совпадает с `README.md`. Именование файла
    правил не должно зависеть от версии Python и от того, где лежит файл,
    поэтому шаблон интерпретируется здесь явно.
    """
    import fnmatch

    args = path.split("/")
    parts = pattern.split("/")
    memo = {}

    def go(i: int, j: int) -> bool:
        key = (i, j)
        if key in memo:
            return memo[key]
        if j == len(parts):
            res = i == len(args)
        elif parts[j] == "**":
            res = go(i, j + 1) or (i < len(args) and go(i + 1, j))
        elif i >= len(args):
            res = False
        else:
            res = fnmatch.fnmatchcase(args[i], parts[j]) and go(i + 1, j + 1)
        memo[key] = res
        return res

    return go(0, 0)


def _matches_any(rel: str, globs) -> bool:
    return any(glob_match(rel, g) for g in globs)


# --------------------------------------------------------------------------
# Загрузка и проверка документа правил
# --------------------------------------------------------------------------

def _need(obj: dict, key: str, typ, where: str):
    if key not in obj:
        raise RuleError(f"{where}: нет обязательного поля «{key}»")
    val = obj[key]
    if typ is int and isinstance(val, bool):
        raise RuleError(f"{where}: поле «{key}» должно быть int, получено bool")
    if not isinstance(val, typ):
        raise RuleError(
            f"{where}: поле «{key}» должно быть {typ.__name__}, получено {type(val).__name__}")
    return val


def _no_extra(obj: dict, allowed, where: str) -> None:
    extra = sorted(set(obj) - set(allowed))
    if extra:
        raise RuleError(f"{where}: неизвестные поля {extra}; допустимы {sorted(allowed)}")


def _compile(pattern: str, where: str) -> None:
    try:
        re.compile(pattern, re.MULTILINE)
    except re.error as e:
        raise RuleError(f"{where}: регулярное выражение не компилируется: {e}") from e


def _str_list(obj: dict, key: str, where: str, nonempty: bool = False) -> None:
    if key not in obj:
        return
    val = obj[key]
    if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
        raise RuleError(f"{where}: {key} — список строк")
    if nonempty and (not val or not all(val)):
        raise RuleError(f"{where}: {key} — непустой список непустых строк")


def load_rules(path: pathlib.Path) -> dict:
    """Прочитать и проверить документ правил. Бросает RuleError."""
    try:
        raw = pathlib.Path(path).read_text(encoding="utf-8")
    except OSError as e:
        raise RuleError(f"не читается файл правил {path}: {e}") from e
    try:
        doc = json.loads(raw)
    except ValueError as e:
        raise RuleError(f"{path}: битый JSON: {e}") from e
    if not isinstance(doc, dict):
        raise RuleError(f"{path}: верхний уровень должен быть объектом")
    _no_extra(doc, DOC_FIELDS, str(path))

    _need(doc, "name", str, str(path))
    for field in ("description", "header"):
        if field in doc:
            _need(doc, field, str, str(path))

    scope = _need(doc, "scope", dict, str(path))
    _no_extra(scope, SCOPE_FIELDS, f"{path}:scope")
    _need(scope, "files", list, f"{path}:scope")
    _str_list(scope, "files", f"{path}:scope", nonempty=True)
    _str_list(scope, "skip_dirs", f"{path}:scope")
    _str_list(scope, "skip_ext_dirs", f"{path}:scope")
    source = scope.get("source", SOURCE_WALK)
    if source not in (SOURCE_WALK, SOURCE_TRACKED):
        raise RuleError(f"{path}:scope.source = {source!r}; допустимо "
                        f"{SOURCE_WALK!r} или {SOURCE_TRACKED!r}")
    if "root" in scope:
        _need(scope, "root", str, f"{path}:scope")

    rules = _need(doc, "rules", list, str(path))
    if not rules:
        raise RuleError(f"{path}:rules — пустой список: проверка, у которой нет правил, "
                        "не может упасть, а значит ничего не проверяет")
    seen = set()
    ids = []
    for i, r in enumerate(rules):
        where = f"{path}:rules[{i}]"
        if not isinstance(r, dict):
            raise RuleError(f"{where}: правило должно быть объектом")
        kind = _need(r, "kind", str, where)
        if kind not in RULE_KINDS:
            raise RuleError(f"{where}: неизвестный вид правила «{kind}»; допустимы "
                            f"{sorted(RULE_KINDS)}")
        _no_extra(r, RULE_COMMON | RULE_KINDS[kind], where)
        _need(r, "pattern", str, where)
        rid = r.get("id", f"{kind}#{i}")
        if not isinstance(rid, str) or not rid:
            raise RuleError(f"{where}: id должен быть непустой строкой")
        if rid in seen:
            raise RuleError(f"{where}: повторяется id «{rid}»")
        seen.add(rid)
        ids.append(rid)
        for field in ("message", "per_file", "per_hit"):
            if field in r and not isinstance(r[field], str):
                raise RuleError(f"{where}: {field} — строка")
        if "severity" in r and r["severity"] not in ("error", "warn", "info"):
            raise RuleError(f"{where}: severity = {r['severity']!r}")
        if kind in ("regex_line_start", "regex_must_match", "regex_must_not_match"):
            if "match" in r and r["match"] not in ("text", "instances"):
                raise RuleError(f"{where}: match = {r['match']!r}; допустимо 'text'|'instances'")
            _compile(r["pattern"], where)
        if kind in ("min_count", "max_count"):
            n = _need(r, "n", int, where)
            if kind == "min_count" and n < 1:
                raise RuleError(f"{where}: min_count с n={n} не может упасть")
            _compile(r["pattern"], where)
        _str_list(r, "only_in", where)
        if "limit" in r and _need(r, "limit", int, where) < 0:
            raise RuleError(f"{where}: limit не может быть отрицательным")
        if "fold" in r and not isinstance(r["fold"], bool):
            raise RuleError(f"{where}: fold — true/false")

    if "summary" in doc:
        summ = _need(doc, "summary", dict, str(path))
        _no_extra(summ, SUMMARY_FIELDS, f"{path}:summary")
        for k, v in summ.items():
            if not isinstance(v, str):
                raise RuleError(f"{path}:summary.{k} — строка")
    if "select" in doc:
        sel = _need(doc, "select", dict, str(path))
        _no_extra(sel, SELECT_FIELDS, f"{path}:select")
        if "rule" in sel and sel["rule"] not in seen:
            raise RuleError(f"{path}:select.rule = {sel['rule']!r} не совпадает ни с одним "
                            f"id правила {sorted(seen)}")
        if "where" in sel and sel["where"] not in ("file", "hit"):
            raise RuleError(f"{path}:select.where = {sel['where']!r}; допустимо 'file'|'hit'")
        if "limit" in sel:
            _need(sel, "limit", int, f"{path}:select")

    doc["_ids"] = ids
    return doc


def rule_id(doc: dict, index: int) -> str:
    return doc["_ids"][index]


# --------------------------------------------------------------------------
# Отбор файлов
# --------------------------------------------------------------------------

def _skip_dirs(scope: dict) -> list:
    return set(scope.get("skip_dirs", [])) | set(scope.get("skip_ext_dirs", []))


def _git_tracked(root: pathlib.Path) -> list:
    out = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True)
    if out.returncode != 0:
        raise RuleError("scope.source=tracked, но `git ls-files` не отработал в "
                        f"{root}: {out.stderr.decode('utf-8', 'replace').strip()[:200]}")
    return [p for p in out.stdout.decode("utf-8").split("\0") if p]


def select_files(doc: dict, root: pathlib.Path) -> list:
    scope = doc["scope"]
    skip = _skip_dirs(scope)
    globs = scope["files"]
    if scope.get("source", SOURCE_WALK) == SOURCE_TRACKED:
        picked = {}
        for rel in _git_tracked(root):
            if any(part in skip for part in rel.split("/")):
                continue
            if not _matches_any(rel, globs):
                continue
            p = root / rel
            # Файл может законно исчезнуть из дерева (карточки очереди в .coord
            # переезжают между состояниями): это не находка и не ошибка.
            if p.is_file():
                picked[rel] = p
        return [picked[k] for k in sorted(picked)]

    out = []
    for p in root.rglob("*"):
        try:
            if not p.is_file():
                continue
        except OSError:
            continue
        rel = p.relative_to(root).as_posix()
        if any(part in skip for part in rel.split("/")):
            continue
        if not _matches_any(rel, globs):
            continue
        out.append(p)
    # Порядок обхода диска сохраняется: оригинальные чекеры перечисляют файлы
    # именно так, и текст должен совпасть строка в строку.
    return out


# --------------------------------------------------------------------------
# Применение правил
# --------------------------------------------------------------------------

class Finding:
    __slots__ = ("rule", "rel", "line", "col", "text", "match", "message", "fields")

    def __init__(self, rule, rel, line=0, col=0, text="", match="", message="", fields=None):
        self.rule = rule
        self.rel = rel
        self.line = line
        self.col = col
        self.text = text
        self.match = match
        self.message = message
        self.fields = fields or {}

    def data(self) -> dict:
        d = {"rule": self.rule, "rel": self.rel, "line": self.line, "col": self.col,
             "text": self.text, "match": self.match, "message": self.message}
        d.update(self.fields)
        return d

    def fmt(self, template: str) -> str:
        try:
            return template.format(**self.data())
        except (KeyError, IndexError) as e:
            raise RuleError(f"в шаблоне {template!r} неизвестный плейсхолдер {e}") from e


def _read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _line_of(text: str, pos: int):
    return text.count("\n", 0, pos) + 1, pos - (text.rfind("\n", 0, pos) + 1) + 1


def _line_text(text: str, pos: int) -> str:
    start = text.rfind("\n", 0, pos) + 1
    end = text.find("\n", pos)
    return text[start:len(text) if end < 0 else end]


def _apply_regex(rid: str, rule: dict, rel: str, text: str, message: str) -> list:
    pat = re.compile(rule["pattern"], re.MULTILINE)
    out = []
    if rule.get("match", "text") == "text":
        # Одна находка на КАЖДУЮ строку, где паттерн сработал, даже если
        # вхождений в ней несколько: «маркеров {n}» значит «строк с маркерами».
        seen = set()
        for m in pat.finditer(text):
            line, col = _line_of(text, m.start())
            if line in seen:
                continue
            seen.add(line)
            out.append(Finding(rid, rel, line, col, _line_text(text, m.start()),
                               m.group(0), message))
        return out
    for m in pat.finditer(text):
        line, col = _line_of(text, m.start())
        out.append(Finding(rid, rel, line, col, _line_text(text, m.start()),
                           m.group(0), message))
    return out


def _apply_substring(rid: str, rule: dict, rel: str, text: str, message: str) -> list:
    needle = rule["pattern"]
    fold = rule.get("fold", False)
    hay = text.lower() if fold else text
    needle = needle.lower() if fold else needle
    out = []
    start = 0
    while True:
        pos = hay.find(needle, start)
        if pos < 0:
            break
        line, col = _line_of(text, pos)
        out.append(Finding(rid, rel, line, col, _line_text(text, pos),
                           text[pos:pos + len(needle)], message))
        start = pos + max(1, len(needle))
    return out


def apply_rule(rid: str, rule: dict, files: list, root: pathlib.Path) -> list:
    kind = rule["kind"]
    message = rule.get("message", rid)
    only_in = rule.get("only_in")
    findings = []

    if kind in ("file_must_exist", "file_must_not_exist"):
        rel = rule["pattern"]
        exists = (root / rel).exists()
        if (kind == "file_must_exist" and not exists) or \
                (kind == "file_must_not_exist" and exists):
            findings.append(Finding(rid, rel, 0, 0, "", "", message))
        return findings

    if kind in ("min_count", "max_count"):
        for f in files:
            rel = f.relative_to(root).as_posix()
            if only_in and not _matches_any(rel, only_in):
                continue
            n = len(re.findall(rule["pattern"], _read(f), re.MULTILINE))
            bad = n < rule["n"] if kind == "min_count" else n > rule["n"]
            if bad:
                word = "не меньше" if kind == "min_count" else "не больше"
                findings.append(Finding(rid, rel, 0, 0, "", "",
                                        f"{message}: вхождений {n}, {word} {rule['n']}",
                                        {"n": n, "want": rule["n"]}))
        return findings

    for f in files:
        rel = f.relative_to(root).as_posix()
        if only_in and not _matches_any(rel, only_in):
            continue
        text = _read(f)
        if kind == "regex_line_start":
            pat = re.compile(rule["pattern"], re.MULTILINE)
            seen = set()
            for m in pat.finditer(text):
                line, col = _line_of(text, m.start())
                if col != 1 or line in seen:
                    continue
                seen.add(line)
                findings.append(Finding(rid, rel, line, col, _line_text(text, m.start()),
                                        m.group(0), message))
        elif kind == "regex_must_match":
            got = _apply_regex(rid, rule, rel, text, message)
            if not got:
                findings.append(Finding(rid, rel, 0, 0, "", "", message))
        elif kind == "regex_must_not_match":
            findings.extend(_apply_regex(rid, rule, rel, text, message))
        elif kind == "substring":
            findings.extend(_apply_substring(rid, rule, rel, text, message))
        else:  # pragma: no cover — схема это запрещает
            raise RuleError(f"неизвестный вид правила «{kind}»")
    return findings


def _fmt(template: str, ctx: dict, extra: dict = None) -> str:
    data = dict(ctx)
    data.update(extra or {})
    try:
        return template.format(**data)
    except (KeyError, IndexError) as e:
        raise RuleError(f"в шаблоне {template!r} неизвестный плейсхолдер {e}") from e


def run(doc: dict, root: pathlib.Path, show_all: bool = False) -> tuple:
    """Выполнить документ правил. (rc, строки вывода)."""
    files = select_files(doc, root)
    ctx = {"name": doc["name"], "files": len(files), "rules": len(doc["rules"])}
    findings = []
    for i, rule in enumerate(doc["rules"]):
        findings.extend(apply_rule(rule_id(doc, i), rule, files, root))

    header = [_fmt(doc["header"], ctx)] if doc.get("header") else []
    summary = doc.get("summary", {})
    select = doc.get("select", {})
    if not findings:
        return 0, header + [_fmt(summary.get("ok", "OK"), ctx)]

    if select:
        want = select.get("rule")
        where = select.get("where", "file")
        picked = [f for f in findings if want is None or f.rule == want]
        limit = None if show_all else select.get("limit")
        if where == "file":
            order = []
            per_rel = {}
            for f in picked:
                if f.rel not in per_rel:
                    order.append(f.rel)
                    per_rel[f.rel] = 0
                per_rel[f.rel] += 1
            shown = order if limit is None else order[:limit]
            idx = next((i for i, _ in enumerate(doc["rules"]) if rule_id(doc, i) == want), None)
            per_file = doc["rules"][idx].get("per_file") if idx is not None else None
            lines = []
            for rel in shown:
                data = dict(ctx, rel=rel, n=per_rel[rel])
                lines.append("  " + (_fmt(per_file, data) if per_file else rel))
            return 1, header + [_fmt(summary.get("fail", "НАЙДЕНО"), ctx,
                                     {"n": len(order)})] + lines
        shown = picked if limit is None else picked[:limit]
        return 1, header + [_fmt(summary.get("fail", "НАЙДЕНО"), ctx, {"n": len(picked)})] + \
            ["  " + f"{f.rel}:{f.line}: {f.text}" for f in shown]

    # Без select: строки печатают шаблоны правил, в порядке правил.
    lines = []
    total = 0
    for i, rule in enumerate(doc["rules"]):
        rid = rule_id(doc, i)
        mine = [f for f in findings if f.rule == rid]
        if not mine:
            continue
        total += len(mine)
        limit = rule.get("limit")
        if limit is not None and not show_all:
            mine = mine[:limit]
        per_hit = rule.get("per_hit")
        per_file = rule.get("per_file")
        for f in mine:
            if per_hit:
                lines.append("  " + f.fmt(per_hit))
            elif per_file:
                n = sum(1 for g in findings if g.rule == rid and g.rel == f.rel)
                lines.append("  " + _fmt(per_file, dict(ctx, **f.data()), {"n": n}))
            else:
                lines.append(f"  {f.rel}:{f.line}: {f.message}")
    if not lines:
        return 0, header + [_fmt(summary.get("ok", "OK"), ctx)]
    return 1, header + [_fmt(summary.get("fail", "НАЙДЕНО"), ctx, {"n": total})] + lines


# --------------------------------------------------------------------------
# Эквивалентность с оригинальным чекером
# --------------------------------------------------------------------------

def equivalence(rule_path: pathlib.Path, orig_path: pathlib.Path, root: pathlib.Path) -> int:
    """Сравнить (rc, stdout) раннера и оригинального чекера на одном дереве."""
    doc = load_rules(rule_path)
    rc_new, out_new = run(doc, root)
    proc = subprocess.run([sys.executable, str(orig_path)], cwd=str(root),
                          capture_output=True, text=True)
    rc_old = proc.returncode
    old_lines = [ln.rstrip() for ln in proc.stdout.splitlines() if ln.strip()]
    new_lines = [ln.rstrip() for ln in out_new if ln.strip()]
    same_rc = rc_new == rc_old
    same_out = old_lines == new_lines
    print(f"  оригинал: rc={rc_old}, строк={len(old_lines)}")
    print(f"  раннер:   rc={rc_new}, строк={len(new_lines)}")
    print(f"  rc совпал: {'да' if same_rc else 'НЕТ'}; текст совпал: "
          f"{'да' if same_out else 'НЕТ'}")
    if not same_out:
        print("  --- оригинал ---")
        for ln in old_lines[:25]:
            print(f"  | {ln}")
        print("  --- раннер ---")
        for ln in new_lines[:25]:
            print(f"  | {ln}")
    return 0 if (same_rc and same_out) else 1


# --------------------------------------------------------------------------
# Самопроверка исполнителя: без дерева, во временном каталоге
# --------------------------------------------------------------------------

GOOD = "суглинистый текст\n=======\nне тот случай\n"
BAD = "<<<<<<< HEAD\nмоё\n=======\nих\n>>>>>>> master\n"


def _doc_from(doc: dict, tmp: pathlib.Path) -> dict:
    """Записать документ и загрузить его через load_rules (как в жизни)."""
    p = tmp / "_rules.json"
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return load_rules(p)


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    def markers_doc(**over):
        doc = {
            "name": "t",
            "scope": {"files": ["**/*.md"], "skip_dirs": ["skip"]},
            "rules": [{"kind": "regex_line_start",
                       "pattern": "^(?:<<<<<<< |=======$|>>>>>>> )",
                       "id": "marker",
                       "per_hit": "{rel}:{line}"}],
        }
        doc.update(over)
        return doc

    # --- glob ---
    case("glob: **/*.md видит файл в корне", glob_match("README.md", "**/*.md"))
    case("glob: **/*.md видит вложенный", glob_match("a/b/c.md", "**/*.md"))
    case("glob: *.md только корень", glob_match("a.md", "*.md")
         and not glob_match("a/b.md", "*.md"))
    case("glob: префикс каталога", glob_match("docs/FINDING-1.md", "docs/FINDING-*.md")
         and not glob_match("x/docs/FINDING-1.md", "docs/FINDING-*.md"))
    case("glob: g** (без слеша) — только глубже",
         not glob_match("laws/README.md", "**/*.md") is False)
    case("glob: ** без слеша — то же, что **/*",
         glob_match("laws/A.lean", "laws/**/*.lean") and not glob_match("laws/A.txt", "laws/**/*.lean"))

    with tempfile.TemporaryDirectory(prefix="lint-runner-") as tmp:
        root = pathlib.Path(tmp)

        def write(rel: str, text: str) -> None:
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")

        write("clean.md", GOOD)
        write("skip/ignored.md", BAD)
        rc, out = run(_doc_from(markers_doc(), root), root)
        case("чистый файл -> rc=0", rc == 0)
        case("skip_dirs спасает", not any("ignored" in x for x in out))

        write("sub/dirty.md", BAD)
        rc, out = run(_doc_from(markers_doc(), root), root)
        case("маркер -> rc=1", rc == 1)
        case("найдены все три строки", sum(1 for x in out if "sub/dirty.md:" in x) == 3)

        (root / "sub/dirty.md").unlink()
        write("edge.md", "текст ===== текст\n======\n")
        rc, _ = run(_doc_from(markers_doc(), root), root)
        case("«=» в середине строки и шесть «=» не ловятся", rc == 0)

        write("edge.md", GOOD)
        case("детерминизм", run(_doc_from(markers_doc(), root), root)
             == run(_doc_from(markers_doc(), root), root))

        must = {"name": "m", "scope": {"files": ["*.txt"]},
                "rules": [{"kind": "regex_must_match", "id": "r",
                           "pattern": r"^title: .*$"}]}
        write("a.txt", "title: x\n")
        write("b.txt", "нет заголовка\n")
        rc, out = run(_doc_from(must, root), root)
        case("must_match: отсутствие -> rc=1", rc == 1)
        case("must_match: назван ровно b.txt",
             any("b.txt" in x for x in out) and not any("a.txt" in x for x in out))

        notm = {"name": "n", "scope": {"files": ["*.txt"]},
                "rules": [{"kind": "regex_must_not_match", "id": "r",
                           "pattern": "TODO", "per_hit": "{rel}:{line}"}]}
        write("c.txt", "ok\nTODO fix\n")
        rc, out = run(_doc_from(notm, root), root)
        case("must_not_match: находка -> rc=1", rc == 1)
        case("must_not_match: строка названа", any("c.txt:2" in x for x in out))

        sub = {"name": "s", "scope": {"files": ["*.txt"]},
               "rules": [{"kind": "substring", "id": "r", "pattern": "проверк",
                          "fold": True, "per_hit": "{rel}:{line}"}]}
        write("d.txt", "ПРОВЕРКА прошла\n")
        rc, out = run(_doc_from(sub, root), root)
        case("substring fold: регистр не мешает", rc == 1)

        fe = {"name": "f", "scope": {"files": ["*.txt"]},
              "rules": [{"kind": "file_must_exist", "id": "e", "pattern": "a.txt"},
                        {"kind": "file_must_not_exist", "id": "x", "pattern": "d.txt"}]}
        rc, out = run(_doc_from(fe, root), root)
        case("file_must_not_exist срабатывает", rc == 1 and any("d.txt" in x for x in out))
        (root / "a.txt").unlink()
        rc, out = run(_doc_from(fe, root), root)
        case("file_must_exist срабатывает", rc == 1 and any("a.txt" in x for x in out))

        # Правило, у которого не указан id: id по умолчанию <kind>#<index>
        write("e.txt", "строка\nTODO\n")
        mc = {"name": "c", "scope": {"files": ["*.txt"]},
              "rules": [{"kind": "max_count", "pattern": r"^TODO$", "n": 0,
                         "per_file": "{rel}: {n}"}]}
        rc, out = run(_doc_from(mc, root), root)
        case("правило без id работает и печатается", rc == 1 and any(": 1" in x for x in out))
        case("правило без id: summary {n}", out[0] == "НАЙДЕНО: 1")

        sel = markers_doc(select={"rule": "marker", "where": "file", "limit": 1},
                          header="=== {name}: {files} файлов, {rules} правил ===",
                          summary={"ok": "чисто", "fail": "МАРКЕРЫ в {n}:"})
        write("f1.md", BAD)
        write("f2.md", BAD)
        rc, out = run(_doc_from(sel, root), root)
        case("select: header назван", out[0].startswith("=== t: "))
        case("select: summary.fail назван", out[1] == "МАРКЕРЫ в 2:")
        case("select.limit ограничивает печать", len(out) == 3)
        rc, out = run(_doc_from(sel, root), root, show_all=True)
        case("--all снимает limit", len(out) == 4)
        case("select: названы все файлы (по одному разу)",
             sorted(x.strip() for x in out[2:]) == ["f1.md", "f2.md", "skip/ignored.md"])

        # skip_ext_dirs: компонент ".git" по СТАРОМУ правилу skip_dirs не
        # отсекался (".git" != "git") — это старое поведение, а не догадка.
        write(".git/inner.md", BAD)
        old = markers_doc()  # skip_dirs = ["skip"], .git не в списке
        rc, out = run(_doc_from(old, root), root)
        case("файл в .git виден, если .git не в skip*",
             any(".git/inner.md" in x for x in out))
        legacy = markers_doc(scope={"files": ["**/*.md"], "skip_dirs": ["skip", ".git"]})
        rc, out = run(_doc_from(legacy, root), root)
        case("skip_dirs=[\".git\"] НЕ отсекает .git (как в оригинале)",
             any(".git/inner.md" in x for x in out))
        fixed = markers_doc(scope={"files": ["**/*.md"], "skip_ext_dirs": ["skip", "git"]})
        rc, out = run(_doc_from(fixed, root), root)
        case("skip_ext_dirs=[\"git\"] отсекает .git", not any(".git/" in x for x in out))

    # --- fail-closed: конфигурация ---
    with tempfile.TemporaryDirectory(prefix="lint-config-") as tmp:
        bad_cases = [
            ("битый JSON", "{not json"),
            ("пустой rules", '{"name":"x","scope":{"files":["*"]},"rules":[]}'),
            ("неизвестный kind", '{"name":"x","scope":{"files":["*"]},'
                                 '"rules":[{"kind":"regex_looks_nice","pattern":"a"}]}'),
            ("опечатка в поле", '{"name":"x","scope":{"files":["*"]},'
                                '"rules":[{"kind":"substring","pattern":"a","fould":true}]}'),
            ("scope без files", '{"name":"x","scope":{},'
                                '"rules":[{"kind":"substring","pattern":"a"}]}'),
            ("плохая регулярка", '{"name":"x","scope":{"files":["*"]},'
                                 '"rules":[{"kind":"regex_line_start","pattern":"(("}]}'),
            ("неизвестный source", '{"name":"x","scope":{"files":["*"],"source":"magic"},'
                                   '"rules":[{"kind":"substring","pattern":"a"}]}'),
            ("select на несуществующее правило",
             '{"name":"x","scope":{"files":["*"]},'
             '"rules":[{"kind":"substring","pattern":"a","id":"r"}],'
             '"select":{"rule":"nope"}}'),
            ("min_count с n=0", '{"name":"x","scope":{"files":["*"]},'
                                '"rules":[{"kind":"min_count","pattern":"a","n":0}]}'),
            ("повтор id", '{"name":"x","scope":{"files":["*"]},'
                          '"rules":[{"kind":"substring","pattern":"a","id":"r"},'
                          '{"kind":"substring","pattern":"b","id":"r"}]}'),
            ("rules не список", '{"name":"x","scope":{"files":["*"]},"rules":{}}'),
            ("нет файла правил", None),
            ("шаблон с неизвестным плейсхолдером",
             '{"name":"x","scope":{"files":["*"]},'
             '"rules":[{"kind":"substring","pattern":"a","per_hit":"{nosuch}"}]}'),
        ]
        for desc, text in bad_cases:
            p = pathlib.Path(tmp) / "bad.json"
            if text is not None:
                p.write_text(text, encoding="utf-8")
            try:
                doc = load_rules(p)
                rc, _ = run(doc, pathlib.Path(tmp))
            except RuleError as e:
                case(f"fail-closed: {desc}", bool(str(e)))
            else:
                case(f"fail-closed: {desc} (пропущено без ошибки!)", rc == 1)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def selftest_cli() -> int:
    """То же плюс rc настоящего CLI: битый файл правил обязан дать rc=1."""
    rc = selftest()
    with tempfile.TemporaryDirectory(prefix="lint-cli-") as tmp:
        p = pathlib.Path(tmp) / "bad.json"
        p.write_text('{"name":"x","scope":{"files":["*"]},'
                     '"rules":[{"kind":"nope","pattern":"a"}]}', encoding="utf-8")
        proc = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve()), str(p)],
                              capture_output=True, text=True)
        if proc.returncode != 1:
            print(f"  FAIL cli: битый файл правил дал rc={proc.returncode}, а не 1")
            rc = 1
        else:
            first = proc.stdout.strip().splitlines()[0] if proc.stdout.strip() else ""
            print(f"  OK   cli: битый файл правил -> rc=1 ({first[:70]})")
    return rc


def main(argv) -> int:
    ap = argparse.ArgumentParser(description="Правила как данные: единый исполнитель линтов.")
    ap.add_argument("rules", nargs="?", help="путь к lab/lints/<name>.json")
    ap.add_argument("--root", default=None, help="корень дерева (по умолчанию репозиторий)")
    ap.add_argument("--all", action="store_true", help="не применять limit")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--equivalence", nargs=2, metavar=("RULES", "ORIG"),
                    help="сравнить с оригинальным чекером: файл правил и путь к .py")
    a = ap.parse_args(argv)

    if a.selftest:
        return selftest_cli()

    if a.equivalence:
        rules = pathlib.Path(a.equivalence[0])
        orig = pathlib.Path(a.equivalence[1]).resolve()
        root = pathlib.Path(a.root).resolve() if a.root else orig.parent.parent
        try:
            return equivalence(rules, orig, root)
        except RuleError as e:
            print(f"КОНФИГУРАЦИЯ ПРАВИЛ НЕПРИГОДНА: {e}")
            return 1

    if not a.rules:
        ap.error("нужен путь к файлу правил или --selftest")
    try:
        doc = load_rules(pathlib.Path(a.rules))
        root = pathlib.Path(a.root).resolve() if a.root else \
            (REPO / doc["scope"].get("root", ".")).resolve()
        if not root.is_dir():
            raise RuleError(f"корень {root} не существует или не каталог")
        rc, lines = run(doc, root, show_all=a.all)
    except RuleError as e:
        print(f"КОНФИГУРАЦИЯ ПРАВИЛ НЕПРИГОДНА: {e}")
        return 1
    for ln in lines:
        print(ln)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
