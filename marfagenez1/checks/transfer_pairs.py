#!/usr/bin/env python3
"""checks/transfer_pairs.py — парность переносов: один член с двумя знаками обязан иметь равную величину.

Правило (CODE-2026-0016, часть 1)
=================================
Разбор: docs/audit/2026-12-04-PAYMENT-ORDER-REVIEW.md §7. Глобальный леджер для этого не
нужен: расхождение локально и точное — это НЕСОВПАДЕНИЕ ПАРЫ ПЕРЕНОСОВ, а не «дисбаланс мира».

    член входит МИНУСОМ в одно уравнение и ПЛЮСОМ в другое  =>  величины обязаны совпадать.

Множитель != 1 допустим только как ОБЪЯВЛЕННЫЙ ИСТОЧНИК С ИМЕНЕМ: запись в
checks/transfer_pairs_declared.json с полями name, where, sources (имя на каждый
множительный член). Записи нет — красное, с именем файла и строкой ОБЕИХ сторон.

Обязательный первый случай — наш Flow
=====================================
    core/src/organ.rs:63   Part::step   self.q *= 1.0 - self.decay            -> q теряет q·d
    core/src/organ.rs:451  Flow::step   let shed = self.yield_rate * lift * self.a.q * self.a.decay
    core/src/organ.rs:452               self.stock = (self.stock + shed)...  -> stock получает Y·L·q·d

Прибор обязан назвать коэффициент Y·L и потребовать объявления источника. Исчезновение этой
пары (файл переехал, код переписан) — тоже красное («обязательный случай не найден»): иначе
прибор зеленел бы по отсутствию кода.

Что прибор считает переносом в коде
===================================
Из простых операторов Rust берутся ОБНОВЛЕНИЯ ВЕЛИЧИНЫ:

    S *= 1.0 - E       -> убыль S·E        S += E   /  S = (S + E)...   -> приход E
    S *= 1.0 + E       -> приход S·E       S -= E   /  S = (S - E)...   -> убыль E
    S = S * (1.0 - E)  -> убыль S·E

Члены let x = <чистое произведение>; раскрываются (иначе shed остался бы именем и пара не
нашлась бы). Величина с min/max/clamp/powf остаётся ИМЕНЕМ: ограниченное значение — не то же
самое, что его выражение.

Что объявление обязано доказать (P-161, `--algebra`)
====================================================
Объявление множителя — утверждение о модели, а не справка. Поэтому у записи есть поле
`algebra`: `factors` перечисляет РОВНО имена из `multiplier.take`, а каждая проверка
объявляет `y`, `l`, `qd` и ожидаемые `draw`, `shed`, `created`. Прибор пересчитывает
точными дробями (`Fraction`, без допусков)

    draw = q·d,        shed = Y·L·q·d,        created = shed - draw = (Y·L - 1)·q·d

Наш случай: при `Y·L <= 1` создано ровно 0 (чистое сохранение), при `Y·L = 5/3` и
`q·d = 3/200` создано ровно `1/100` за шаг. То есть `Y·L` перестаёт быть числом на месте
доказательства, а `Flow` назван тем, что он и есть: незамкнутой системой с названным
потоком извне. Строку `created` на живых числах измеряет `checks/flow_mass_ledger.py` —
два прибора обязаны совпасть, иначе один из них врёт.

Что НЕ покрыто (честно)
=======================
* объявление сверяется по ИМЕНАМ и АДРЕСАМ, а не по тексту кода на этих адресах: если
  `yield_rate`/`lift` перепишут, объявление останется формально верным (класс P-159).
* S = f(...) без S в правой части (self.stock = energy.max(0.0), self.last_draw = self.stock -
  energy) — это определение, а не обновление; перенос stock -> energy прибор не видит.
* член распознаётся по ЛИСТУ имени: self.q и self.a.q — один член, a.q и b.q прибор не различит.
* индексные и вызовные формы, match, кортежи — формы вне разбора, печатаются по --verbose.

Использование
=============
    python3 checks/transfer_pairs.py                  # по дереву: core/src/organ.rs
    python3 checks/transfer_pairs.py --algebra          # точная алгебра объявленных источников
    python3 checks/transfer_pairs.py --selftest
    python3 checks/transfer_pairs.py core/src/organ.rs --verbose
    python3 checks/transfer_pairs.py --declarations checks/transfer_pairs_declared.json

Код возврата: 0 — каждая пара либо равна, либо объявлена; 1 — есть нарушение.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import tempfile
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Dict, Iterable, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_FILES = ("core/src/organ.rs",)
DEFAULT_DECLARATIONS = "checks/transfer_pairs_declared.json"

# Обязательный случай: убыль q (Part::step) против прихода в stock (Flow::step).
ANCHOR = {"file": "core/src/organ.rs", "from": "q", "to": "stock"}

# Отображаемые имена членов: в разборе §7 коэффициент записан как Y·L, величины — как q_a·d_a.
DISPLAY = {
    "yield_rate": "Y",
    "lift": "L",
    "decay": "d",
    "cost": "c",
}

EPS = 1e-12
FACT = Dict[str, int]


# --------------------------------------------------------------------------- имена и числа


def show(name: str) -> str:
    return DISPLAY.get(name, name)


def fmt_num(x: float) -> str:
    if abs(x - round(x)) < EPS:
        return "%d" % int(round(x))
    return ("%.6g" % x).replace("e-0", "e-").replace("e+0", "e+")


def fact_str(factors: FACT, const: float = 1.0, use_display: bool = True) -> str:
    """Запись произведения в порядке появления в коде: Y·L, а не L·Y (порядок — часть записи)."""
    parts: List[str] = []
    if abs(const - 1.0) > EPS:
        parts.append(fmt_num(const))
    for name in factors:
        e = factors[name]
        if e == 0:
            continue
        s = show(name) if use_display else name
        if e != 1:
            s = s + ("^" + str(e) if e > 0 else "^(" + str(e) + ")")
        parts.append(s)
    if not parts:
        return "1"
    return "·".join(parts)


def merge(a: FACT, b: FACT, ka: int = 1, kb: int = 1) -> FACT:
    out: FACT = {}
    for k, v in a.items():
        out[k] = out.get(k, 0) + ka * v
    for k, v in b.items():
        out[k] = out.get(k, 0) + kb * v
    for k in [k for k, v in out.items() if v == 0]:
        del out[k]
    return out


def intersect(a: FACT, b: FACT) -> FACT:
    return {k: min(v, b[k]) for k, v in a.items() if k in b and min(v, b[k]) > 0}


def remain(a: FACT, b: FACT) -> FACT:
    return merge(a, b, 1, -1)


def fact_sig(factors: FACT) -> str:
    return ",".join("%s^%d" % (k, factors[k]) for k in sorted(factors))


# --------------------------------------------------------------------------- разбор текста


def clean_source(text: str) -> str:
    """Убрать комментарии, сохранив переводы строк (номера строк обязаны совпадать)."""
    out = list(text)
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                out[i] = " "
                i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                if text[i] != "\n":
                    out[i] = " "
                i += 1
            for k in (i, i + 1):
                if k < n:
                    out[k] = " "
            i += 2
        elif c == '"':
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\":
                    i += 1
                i += 1
            i += 1
        else:
            i += 1
    return "".join(out)


def statements(clean: str) -> List[Tuple[int, str]]:
    """Простые операторы: текст до ; на нулевой глубине (). Заголовки блоков отбрасываются."""
    res: List[Tuple[int, str]] = []
    buf: List[str] = []
    line = 1
    start = 1
    depth = 0

    def flush() -> None:
        nonlocal buf
        text = "".join(buf).strip()
        if text:
            res.append((start, text))
        buf = []

    for ch in clean:
        if ch == "\n":
            line += 1
            if buf:
                buf.append(ch)
            continue
        if depth == 0 and ch in "{}":
            flush()
            continue
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch == ";" and depth == 0:
            flush()
            continue
        if not buf and ch.isspace():
            continue
        if not buf:
            start = line
        buf.append(ch)
    flush()
    return res


def matching_outer(t: str) -> bool:
    depth = 0
    for i, ch in enumerate(t):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i == len(t) - 1
    return False


def strip_outer_parens(text: str) -> str:
    t = text.strip()
    while t.startswith("(") and t.endswith(")") and matching_outer(t):
        t = t[1:-1].strip()
    return t


def split_top(text: str, ops: str) -> List[Tuple[str, str]]:
    parts: List[Tuple[str, str]] = []
    cur: List[str] = []
    depth = 0
    sep = ""
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if depth == 0 and ch in ops:
            if ch in "+-" and cur and cur[-1] in "eE":
                cur.append(ch)
                continue
            parts.append((sep, "".join(cur)))
            sep = ch
            cur = []
            continue
        cur.append(ch)
    parts.append((sep, "".join(cur)))
    return parts


def split_mul(text: str) -> List[Tuple[int, str]]:
    parts: List[Tuple[int, str]] = []
    cur: List[str] = []
    exp = 1
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if depth == 0 and ch in "*/":
            head = "".join(cur).strip()
            if not head and ch == "*":
                cur.append(ch)  # разыменование, не умножение
                continue
            if not head:
                return []
            parts.append((exp, head))
            cur = []
            exp = 1 if ch == "*" else -1
            continue
        cur.append(ch)
    tail = "".join(cur).strip()
    if not tail:
        return []
    parts.append((exp, tail))
    return parts


NUM_RE = re.compile(r"^[0-9][0-9_]*(?:\.[0-9_]+)?(?:[eE][+-]?[0-9]+)?(?:[A-Za-z][A-Za-z0-9_]*)?$")
IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$")
LET_RE = re.compile(r"^let\s+(?:mut\s+)?(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*(?::[^=]*)?=\s*(?P<rhs>.+)$")
ASSIGN_RE = re.compile(
    r"^(?P<lhs>[*&]*\s*[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\s*"
    r"(?P<op>\+=|-=|\*=|/=|=)\s*(?P<rhs>[^=].*)$"
)
CAST_RE = re.compile(r"\s+as\s+[A-Za-z_][A-Za-z0-9_]*\s*$")


def is_number(text: str) -> bool:
    return bool(NUM_RE.match(text)) and re.match(r"^[0-9]", text) is not None


def to_float(text: str) -> float:
    t = text.replace("_", "")
    t = re.sub(r"(?<=[0-9])[A-Za-z][A-Za-z0-9]*$", "", t)
    return float(t)


def leaf(name: str) -> str:
    return name.split(".")[-1]


def unwrap_wrappers(text: str) -> Tuple[str, List[str], bool]:
    """Снять хвостовые ограничители (min/max/clamp/...). Возвращает (тело, снятые, масштаб)."""
    t = text.strip()
    dropped: List[str] = []
    scaled = False
    while True:
        t = CAST_RE.sub("", t).strip()
        if not t.endswith(")"):
            break
        depth = 0
        start = None
        for i in range(len(t) - 1, -1, -1):
            if t[i] == ")":
                depth += 1
            elif t[i] == "(":
                depth -= 1
                if depth == 0:
                    start = i
                    break
        if start is None or start == 0:
            break
        head = t[:start].rstrip()
        m = re.search(r"\.(?P<meth>[A-Za-z_][A-Za-z0-9_]*)$", head)
        if not m:
            break
        meth = m.group("meth")
        args = t[start + 1:-1].strip()
        body = head[:m.start()].strip()
        if meth in ("min", "max", "clamp", "abs", "floor", "ceil", "round", "trunc"):
            dropped.append(meth)
            t = body
            continue
        if meth == "powf":
            if args.replace(" ", "") in ("1.0", "1", "1.0_f64"):
                dropped.append("powf(1)")
                t = body
                continue
            dropped.append("powf(" + args + ")")
            scaled = True
            t = body
            continue
        break
    return t, dropped, scaled


def as_decay(text: str) -> Optional[Tuple[int, str]]:
    """1.0 - E / 1.0 + E -> (-1|+1, E)."""
    parts = split_top(strip_outer_parens(text), "+-")
    if len(parts) != 2:
        return None
    (s0, p0), (s1, p1) = parts
    if s0.strip():
        return None
    if p0.strip().replace(" ", "") not in ("1.0", "1", "1.0_f64"):
        return None
    if s1 not in "+-":
        return None
    return (-1 if s1 == "-" else 1, p1.strip())


@dataclass
class Fact:
    factors: FACT = field(default_factory=dict)
    const: float = 1.0
    decay: Optional[Tuple[int, FACT]] = None


class Ctx:
    def __init__(self) -> None:
        self.lets: Dict[str, str] = {}
        self.conflicts: set = set()
        self.memo: Dict[str, Fact] = {}

    def add_let(self, name: str, rhs: str) -> None:
        prev = self.lets.get(name)
        if prev is None:
            self.lets[name] = rhs
        elif prev.strip() != rhs.strip():
            self.conflicts.add(name)


def resolve(name: str, ctx: Ctx, depth: int) -> Fact:
    """Раскрыть let-имя, если его правая часть — чистое произведение без ограничителей.

    Имя, за которым стоит min/max/clamp (ограниченное значение), остаётся ИМЕНЕМ: подставить
    выражение значило бы выдать обрезанную величину за полную.
    """
    if depth > 4 or name in ctx.conflicts or name not in ctx.lets:
        return Fact({name: 1})
    if name in ctx.memo:
        return ctx.memo[name]
    sub = parse_product(ctx.lets[name], ctx, depth + 1, strict=True)
    if sub is None or sub.decay is not None:
        sub = Fact({name: 1})
    ctx.memo[name] = sub
    return sub


def parse_product(text: str, ctx: Ctx, depth: int = 0, strict: bool = False) -> Optional[Fact]:
    t = strip_outer_parens(text)
    if not t:
        return None
    body, dropped, scaled = unwrap_wrappers(t)
    if scaled:
        return None
    if strict and dropped:
        return None
    body = strip_outer_parens(body)
    parts = split_mul(body)
    if not parts:
        return None
    factors: FACT = {}
    const = 1.0
    decay: Optional[Tuple[int, FACT]] = None
    for exp, part in parts:
        part = part.strip()
        part = re.sub(r"^[*&]+\s*", "", part).strip()
        part = re.sub(r"^mut\s+", "", part).strip()
        if not part:
            return None
        if is_number(part):
            const *= to_float(part) ** exp
            continue
        if part.startswith("(") and matching_outer(part):
            inner = part[1:-1].strip()
            dec = as_decay(inner)
            if dec is not None and exp == 1 and decay is None:
                sgn, etext = dec
                sub = parse_product(etext, ctx, depth + 1)
                if sub is None or sub.decay is not None or abs(sub.const - 1.0) > EPS:
                    return None
                decay = (sgn, dict(sub.factors))
                continue
            sub = parse_product(inner, ctx, depth + 1)
            if sub is None or sub.decay is not None or exp not in (1, -1):
                return None
            factors = merge(factors, sub.factors, 1, exp)
            const *= sub.const ** exp
            continue
        if IDENT_RE.match(part):
            sub = resolve(leaf(part), ctx, depth)
            if sub.decay is not None:
                return None
            factors = merge(factors, sub.factors, 1, exp)
            const *= sub.const ** exp
            continue
        return None
    return Fact(factors, const, decay)


# --------------------------------------------------------------------------- члены и пары


@dataclass
class Term:
    file: str
    line: int
    owner: str
    sign: int
    factors: FACT
    const: float
    source: str
    clamped: bool = False


@dataclass
class Pair:
    file: str
    give: Term
    take: Term
    core: FACT

    @property
    def give_res(self) -> FACT:
        return remain(self.give.factors, self.core)

    @property
    def take_res(self) -> FACT:
        return remain(self.take.factors, self.core)

    @property
    def const(self) -> float:
        return self.take.const / self.give.const

    @property
    def equal(self) -> bool:
        return not self.give_res and not self.take_res and abs(self.const - 1.0) < EPS

    @property
    def sig(self) -> str:
        return "give=%s;take=%s;const=%s" % (
            fact_sig(self.give_res),
            fact_sig(self.take_res),
            fmt_num(self.const),
        )


def sign_of(sep: str) -> int:
    return -1 if sep == "-" else 1


def expand_decay(sign: int, fact: Fact) -> List[Tuple[int, FACT, float]]:
    out = [(sign, dict(fact.factors), fact.const)]
    if fact.decay is not None:
        sgn, dfac = fact.decay
        out.append((sign * sgn, merge(fact.factors, dfac), fact.const))
    return out


def add_term(terms: List[Term], file: str, line: int, owner: str, sign: int, factors: FACT,
             const: float, source: str, clamped: bool) -> None:
    if sign == 0:
        return
    if not factors:
        return
    terms.append(Term(file=file, line=line, owner=owner, sign=sign, factors=dict(factors),
                      const=const, source=source, clamped=clamped))


def extract_file(path: pathlib.Path, name: str):
    text = path.read_text(encoding="utf-8", errors="replace")
    clean = clean_source(text)
    stmts = statements(clean)
    ctx = Ctx()
    for line, stmt in stmts:
        m = LET_RE.match(stmt)
        if m:
            ctx.add_let(m.group("name"), m.group("rhs").strip())
    terms: List[Term] = []
    skipped: List[Tuple[int, str, str]] = []
    numeric = 0
    for line, stmt in stmts:
        if LET_RE.match(stmt):
            continue
        m = ASSIGN_RE.match(stmt)
        if not m:
            continue
        owner = leaf(m.group("lhs").strip())
        op = m.group("op")
        rhs = m.group("rhs").strip()
        if op in ("+=", "-="):
            body, dropped, scaled = unwrap_wrappers(rhs)
            if scaled:
                skipped.append((line, "масштаб (powf) в правой части", stmt))
                continue
            for sep, part in split_top(strip_outer_parens(body), "+-"):
                if not part.strip():
                    continue
                fact = parse_product(part, ctx)
                if fact is None:
                    skipped.append((line, "слагаемое не разбирается: " + part.strip(), stmt))
                    continue
                if not fact.factors:
                    numeric += 1
                    continue
                for ds, dfrac, dconst in expand_decay(sign_of(sep) * (1 if op == "+=" else -1), fact):
                    add_term(terms, name, line, owner, ds, dfrac, dconst, stmt, bool(dropped))
        elif op == "*=":
            body, dropped, scaled = unwrap_wrappers(rhs)
            dec = as_decay(body)
            if dec is not None and not scaled:
                sgn, etext = dec
                fact = parse_product(etext, ctx)
                if fact is None or fact.decay is not None:
                    skipped.append((line, "*= 1 - E: E не разбирается: " + etext, stmt))
                    continue
                add_term(terms, name, line, owner, sgn, merge({owner: 1}, fact.factors),
                         fact.const, stmt, bool(dropped))
                continue
            fact = parse_product(body, ctx)
            if scaled or fact is None:
                skipped.append((line, "*= без разбора: " + body, stmt))
                continue
            if fact.decay is None:
                skipped.append((line, "мультипликативное обновление (*= m): не перенос", stmt))
                continue
            sgn, dfac = fact.decay
            add_term(terms, name, line, owner, sgn, merge({owner: 1}, dfac), 1.0, stmt, bool(dropped))
        elif op == "/=":
            skipped.append((line, "деление величины: не перенос", stmt))
        else:
            body, dropped, scaled = unwrap_wrappers(rhs)
            if scaled:
                skipped.append((line, "масштаб (powf) в правой части", stmt))
                continue
            parsed: List[Tuple[str, str, Optional[Fact]]] = []
            for sep, part in split_top(strip_outer_parens(body), "+-"):
                if not part.strip():
                    continue
                parsed.append((sep, part.strip(), parse_product(part, ctx)))
            decay_self = [i for i, (_s, _p, f) in enumerate(parsed)
                          if f is not None and f.decay is not None and f.factors == {owner: 1}
                          and abs(f.const - 1.0) < EPS]
            plain_self = [i for i, (_s, _p, f) in enumerate(parsed)
                          if f is not None and f.decay is None and f.factors == {owner: 1}
                          and abs(f.const - 1.0) < EPS]
            if decay_self:
                i = decay_self[0]
                sgn, dfac = parsed[i][2].decay
                add_term(terms, name, line, owner, sign_of(parsed[i][0]) * sgn,
                         merge({owner: 1}, dfac), 1.0, stmt, bool(dropped))
            elif not plain_self:
                mult = [i for i, (_s, _p, f) in enumerate(parsed)
                        if f is not None and f.decay is None and f.factors.get(owner, 0) >= 1
                        and abs(f.const - 1.0) < EPS]
                if mult:
                    skipped.append((line, "мультипликативное обновление (S = S * m): не перенос", stmt))
                continue
            for i, (sep, part, fact) in enumerate(parsed):
                if i in plain_self or i in decay_self:
                    continue
                if fact is None:
                    skipped.append((line, "слагаемое не разбирается: " + part, stmt))
                    continue
                if not fact.factors:
                    numeric += 1
                    continue
                for ds, dfrac, dconst in expand_decay(sign_of(sep), fact):
                    add_term(terms, name, line, owner, ds, dfrac, dconst, stmt, bool(dropped))
    return terms, len(stmts), skipped, numeric


def build_pairs(terms: List[Term]) -> List[Pair]:
    decreases = [t for t in terms if t.sign < 0]
    increases = [t for t in terms if t.sign > 0]
    pairs: List[Pair] = []
    seen = set()

    def add(d: Term, i: Term, core: FACT) -> None:
        key = (d.file, d.line, i.file, i.line)
        if key in seen:
            return
        seen.add(key)
        pairs.append(Pair(file=d.file, give=d, take=i, core=core))

    for d in decreases:
        for i in increases:
            if d.owner == i.owner:
                continue
            if d.owner not in i.factors:
                continue
            core = intersect(d.factors, i.factors)
            if not core:
                continue
            add(d, i, core)
    for d in decreases:
        for i in increases:
            if d.owner == i.owner or d.owner in d.factors:
                continue
            if d.factors != i.factors:
                continue
            add(d, i, dict(d.factors))
    pairs.sort(key=lambda p: (p.file, p.give.line, p.take.line))
    return pairs


# --------------------------------------------------------------------------- объявления


def load_declarations(path: pathlib.Path) -> Tuple[List[dict], Optional[str]]:
    if not path.is_file():
        return [], "файл объявлений не найден: %s" % path
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [], "файл объявлений не читается: %s (%s)" % (path, exc)
    decls = data.get("declarations")
    if not isinstance(decls, list):
        return [], "файл объявлений без списка declarations: %s" % path
    return decls, None


def decl_signature(decl: dict) -> str:
    m = decl.get("multiplier") or {}
    give = {k: int(v) for k, v in (m.get("give") or {}).items()}
    take = {k: int(v) for k, v in (m.get("take") or {}).items()}
    const = float(m.get("const", 1.0))
    return "give=%s;take=%s;const=%s" % (fact_sig(give), fact_sig(take), fmt_num(const))


def decl_problems(decl: dict, pair: Pair) -> List[str]:
    """Объявление обязано дать ИМЯ, адрес, где источник объявлен, и имя на каждый множитель."""
    problems: List[str] = []
    if not str(decl.get("name") or "").strip():
        problems.append("у объявления нет имени источника")
    if not str(decl.get("where") or "").strip():
        problems.append("не указано, где источник объявлен (поле where)")
    sources = decl.get("sources") or {}
    if not isinstance(sources, dict):
        problems.append("поле sources не словарь")
        sources = {}
    names = merge(pair.take_res, pair.give_res)
    for factor in sorted(names):
        src = sources.get(factor)
        if isinstance(src, str):
            ok = bool(src.strip())
        elif isinstance(src, dict):
            ok = bool(str(src.get("name") or "").strip())
        else:
            ok = False
        if not ok:
            problems.append("у множителя %s нет объявленного источника" % factor)
    return problems


# --------------------------------------------------------------------------- прогон и отчёт


@dataclass
class Report:
    rc: int
    text: str


def ratio_str(p: Pair) -> str:
    num = fact_str(p.take_res, p.take.const)
    den = fact_str(p.give_res, p.give.const)
    if den == "1":
        return num
    return num + " / " + den


def ratio_raw(p: Pair) -> str:
    num = fact_str(p.take_res, p.take.const, use_display=False)
    den = fact_str(p.give_res, p.give.const, use_display=False)
    if den == "1":
        return num
    return num + " / " + den


def run(files: Iterable[str], root: pathlib.Path, decl_path: pathlib.Path,
        require_anchor: bool, verbose: bool = False) -> Report:
    files = list(files)
    out: List[str] = []
    terms: List[Term] = []
    skipped: List[Tuple[str, int, str, str]] = []
    missing: List[str] = []
    n_statements = 0
    n_numeric = 0
    for rel in files:
        p = pathlib.Path(rel)
        if not p.is_absolute():
            p = root / rel
        if not p.is_file():
            missing.append(rel)
            continue
        t, n, sk, nn = extract_file(p, rel)
        terms.extend(t)
        n_statements += n
        n_numeric += nn
        skipped.extend([(rel, line, reason, stmt) for line, reason, stmt in sk])

    decls, decl_err = load_declarations(decl_path)

    out.append("=== transfer_pairs: парность переносов (CODE-2026-0016, часть 1) ===")
    out.append("  правило: член с двумя знаками обязан иметь равную величину;")
    out.append("           множитель != 1 — только объявленный источник с именем")
    out.append("  файлы: " + ", ".join(files))
    out.append("  объявления: %s (записей: %d)" % (decl_path, len(decls)))
    out.append("")

    violations: List[str] = []
    for rel in missing:
        violations.append("файл не найден: %s (проверять нечего — это не зелёный результат)" % rel)
    if decl_err:
        violations.append(decl_err)

    pairs = build_pairs(terms)
    with_mult = [p for p in pairs if not p.equal]

    out.append("  операторов просмотрено: %d; членов переноса: %d (убыль %d, приход %d);"
               " обновлений-чисел: %d; форм вне разбора: %d"
               % (n_statements, len(terms), len([t for t in terms if t.sign < 0]),
                  len([t for t in terms if t.sign > 0]), n_numeric, len(skipped)))
    out.append("  проверено пар: %d; из них с множителем: %d; без множителя (равные величины): %d"
               % (len(pairs), len(with_mult), len(pairs) - len(with_mult)))
    out.append("")

    if verbose:
        for file, line, reason, stmt in skipped:
            out.append("  ВНЕ РАЗБОРА %s:%d — %s" % (file, line, reason))
            out.append("      " + stmt.replace("\n", " ")[:160])
        if skipped:
            out.append("")

    by_key: Dict[tuple, dict] = {}
    for d in decls:
        key = (str(d.get("file") or ""), str(d.get("from") or ""), str(d.get("to") or ""),
               decl_signature(d))
        by_key[key] = d

    used: set = set()
    for n, p in enumerate(pairs, 1):
        out.append("  ПАРА %d: %s:%d <-> %s:%d" % (n, p.give.file, p.give.line, p.take.file, p.take.line))
        out.append("    убыль:   %s <- %s%s   [%s]"
                   % (p.give.owner, fact_str(p.give.factors, p.give.const),
                      "  (обрезано ограничителем)" if p.give.clamped else "", p.give.source))
        out.append("    приход:  %s <- %s%s   [%s]"
                   % (p.take.owner, fact_str(p.take.factors, p.take.const),
                      "  (обрезано ограничителем)" if p.take.clamped else "", p.take.source))
        out.append("    общий член: %s" % fact_str(p.core))
        if p.equal:
            out.append("    величины равны, множителя нет — объявления не требуется")
            out.append("    GREEN")
            out.append("")
            continue
        shown, raw = ratio_str(p), ratio_raw(p)
        out.append("    множитель: %s" % shown + ("" if raw == shown else "  (= %s по именам членов)" % raw))
        key = (p.give.file, p.give.owner, p.take.owner, p.sig)
        decl = by_key.get(key)
        if decl is None:
            out.append("    источник множителя: НЕ ОБЪЯВЛЕН")
            out.append("    RED: перенос с множителем без объявленного источника —"
                       " %s:%d <-> %s:%d" % (p.give.file, p.give.line, p.take.file, p.take.line))
            violations.append("перенос %s:%d <-> %s:%d, множитель %s без объявленного источника"
                              % (p.give.file, p.give.line, p.take.file, p.take.line, ratio_str(p)))
        else:
            used.add(key)
            problems = decl_problems(decl, p)
            if problems:
                out.append("    источник множителя: объявление неполное — " + "; ".join(problems))
                out.append("    RED: объявление без имени/адреса источника — %s:%d <-> %s:%d"
                           % (p.give.file, p.give.line, p.take.file, p.take.line))
                violations.append("объявление неполное (%s) для %s:%d <-> %s:%d"
                                  % ("; ".join(problems), p.give.file, p.give.line,
                                     p.take.file, p.take.line))
            else:
                out.append("    источник множителя: ОБЪЯВЛЕН — %s (%s)"
                           % (decl.get("name"), decl.get("where")))
                out.append("    GREEN")
        out.append("")

    stale = [k for k in by_key if k not in used]
    for key in stale:
        d = by_key[key]
        out.append("  ВИСЯЧЕЕ ОБЪЯВЛЕНИЕ: %s (%s -> %s, %s) — такой пары в коде нет"
                   % (d.get("name") or "?", d.get("from") or "?", d.get("to") or "?", key[3]))
        violations.append("висячее объявление %s (%s -> %s): пары нет"
                          % (d.get("name") or "?", d.get("from") or "?", d.get("to") or "?"))
    if stale:
        out.append("")

    if require_anchor:
        hit = [p for p in pairs
               if p.give.file == ANCHOR["file"] and p.give.owner == ANCHOR["from"]
               and p.take.owner == ANCHOR["to"]]
        if not hit:
            violations.append("не найден обязательный случай: %s: %s -> %s (убыль Part::step против"
                              " прихода в stock Flow::step)" % (ANCHOR["file"], ANCHOR["from"],
                                                                ANCHOR["to"]))
            out.append("  RED: не найден обязательный первый случай %s: %s -> %s —"
                       " прибор обязан его видеть, иначе он зеленеет по отсутствию кода"
                       % (ANCHOR["file"], ANCHOR["from"], ANCHOR["to"]))
            out.append("")

    rc = 1 if violations else 0
    if rc == 0:
        out.append("TRANSFER_PAIRS_GREEN: пар %d, с множителем %d (все либо равны, либо объявлены)"
                   % (len(pairs), len(with_mult)))
    else:
        out.append("TRANSFER_PAIRS_RED: пар %d, с множителем %d, нарушений %d"
                   % (len(pairs), len(with_mult), len(violations)))
        for v in violations:
            out.append("  - " + v)
    return Report(rc=rc, text="\n".join(out))


# --------------------------------------------------------------------------- selftest


PROBE_RUST = """\
pub struct Part { pub q: f64, pub decay: f64 }
pub struct Flow {
    pub stock: f64,
    pub stock_max: f64,
    pub yield_rate: f64,
    pub support: f64,
    pub q_min: f64,
    pub a: Part,
}
impl Part {
    pub fn step(&mut self) {
        self.q *= 1.0 - self.decay;
    }
}
impl Flow {
    pub fn step(&mut self) {
        let lift = 1.0 + self.support * ((self.a.q - self.q_min) / (1.0 - self.q_min)).clamp(0.0, 1.0);
        let shed = self.yield_rate * lift * self.a.q * self.a.decay;
        self.stock = (self.stock + shed).min(self.stock_max);
    }
}
"""

PROBE_EQUAL = """\
impl Part {
    pub fn step(&mut self) {
        self.q *= 1.0 - self.decay;
    }
}
impl Flow {
    pub fn step(&mut self) {
        self.stock = (self.stock + self.a.q * self.a.decay).min(self.stock_max);
    }
}
"""

PROBE_DECLARED = {
    "declarations": [{
        "file": "probe_multiplier.rs",
        "from": "q",
        "to": "stock",
        "multiplier": {"give": {}, "take": {"yield_rate": 1, "lift": 1}, "const": 1.0},
        "name": "Y·L",
        "sources": {"yield_rate": {"name": "Y", "where": "selftest: yield"},
                    "lift": {"name": "L", "where": "selftest: lift"}},
        "where": "selftest: объявленный источник",
        "reason": "проба: объявленный источник обязан давать зелёный",
    }]
}


def _line_of(text: str, needle: str) -> int:
    for i, line in enumerate(text.splitlines(), 1):
        if needle in line:
            return i
    raise AssertionError("в пробе нет строки с " + needle)


def selftest() -> int:
    ok = 0
    bad = 0
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="transfer_pairs_"))

    def probe(title: str, files: Dict[str, str], decls: Optional[dict], want_rc: int,
              want: List[str], must_not: Optional[List[str]] = None,
              require_anchor: bool = False, extra_paths: Optional[List[str]] = None) -> None:
        nonlocal ok, bad
        root = tmp / ("p%d" % len(list(tmp.iterdir())))
        root.mkdir(parents=True, exist_ok=True)
        names: List[str] = []
        for name, body in files.items():
            p = root / name
            p.write_text(body, encoding="utf-8")
            names.append(name)
        names.extend(extra_paths or [])
        decl_path = root / "declared.json"
        decl_path.write_text(json.dumps(decls or {"declarations": []}), encoding="utf-8")
        rep = run(names, root, decl_path, require_anchor=require_anchor)
        problems = []
        if rep.rc != want_rc:
            problems.append("код возврата %d, ждали %d" % (rep.rc, want_rc))
        for needle in want:
            if needle not in rep.text:
                problems.append("в выводе нет %r" % needle)
        for needle in must_not or []:
            if needle in rep.text:
                problems.append("в выводе лишнее %r" % needle)
        if problems:
            bad += 1
            print("  ПРОБА FAIL — %s" % title)
            for pr in problems:
                print("      " + pr)
            print("      --- вывод ---")
            for line in rep.text.splitlines():
                print("      " + line)
        else:
            ok += 1
            print("  проба ok — %s (rc=%d)" % (title, rep.rc))

    # 1. подложенный дефект: множитель без объявленного источника -> красное с файлом и строкой
    lq = _line_of(PROBE_RUST, "self.q *=")
    ls = _line_of(PROBE_RUST, "self.stock = ")
    probe("перенос с множителем без объявленного источника — краснеет",
          {"probe_multiplier.rs": PROBE_RUST}, None, 1,
          ["probe_multiplier.rs:%d" % lq, "probe_multiplier.rs:%d" % ls,
           "Y·L", "НЕ ОБЪЯВЛЕН", "RED", "проверено пар: 1", "с множителем: 1"])

    # 2. тот же код с объявленным источником -> зелено
    probe("перенос с объявленным источником — зелено",
          {"probe_multiplier.rs": PROBE_RUST}, PROBE_DECLARED, 0,
          ["ОБЪЯВЛЕН — Y·L", "GREEN", "с множителем: 1"], ["RED", "НЕ ОБЪЯВЛЕН"])

    # 3. равные величины -> зелено, множителей нет
    probe("равные величины — зелено",
          {"probe_equal.rs": PROBE_EQUAL}, None, 0,
          ["величины равны", "GREEN", "проверено пар: 1", "с множителем: 0"], ["RED"])

    # 4. объявление на другой множитель не покрывает пару -> красное
    wrong = {"declarations": [dict(PROBE_DECLARED["declarations"][0],
                                  multiplier={"give": {}, "take": {"yield_rate": 1}, "const": 1.0})]}
    probe("объявление на другой множитель — краснеет",
          {"probe_multiplier.rs": PROBE_RUST}, wrong, 1,
          ["НЕ ОБЪЯВЛЕН", "ВИСЯЧЕЕ ОБЪЯВЛЕНИЕ", "RED"])

    # 5. объявление без имени источника -> красное
    noname = {"declarations": [dict(PROBE_DECLARED["declarations"][0], name="", where="")]}
    probe("объявление без имени/адреса источника — краснеет",
          {"probe_multiplier.rs": PROBE_RUST}, noname, 1,
          ["объявление неполное", "RED"])

    # 6. файл не найден — не зелёный результат
    probe("отсутствующий файл — краснеет",
          {}, None, 1, ["файл не найден", "RED"], extra_paths=["probe_missing.rs"])

    # 7. обязательный случай: пара другого вида не закрывает якорь
    probe("нет обязательного случая — краснеет",
          {"probe_equal.rs": PROBE_EQUAL}, None, 1,
          ["не найден обязательный первый случай", "RED"], require_anchor=True)

    # 8. реальное дерево со снятым множителем -> зелено (двусторонность на живом файле)
    live = pathlib.Path(__file__).resolve().parents[1] / "core/src/organ.rs"
    if not live.is_file():
        bad += 1
        print("  ПРОБА FAIL — живого core/src/organ.rs нет, двусторонность не проверена")
    else:
        text = live.read_text(encoding="utf-8")
        needle = "self.yield_rate * lift * self.a.q * self.a.decay"
        if needle not in text:
            bad += 1
            print("  ПРОБА FAIL — в core/src/organ.rs нет ожидаемого члена: " + needle)
        else:
            patched = text.replace(needle, "self.a.q * self.a.decay")
            probe("живой organ.rs со снятым множителем Y·L — зелено",
                  {"organ.rs": patched}, None, 0,
                  ["величины равны", "GREEN", "с множителем: 0"], ["RED"])

    # 9-10. алгебра объявления: точные дроби не декорация
    def alg_probe(title: str, checks_list: list, factors, want_rc: int,
                  want: List[str]) -> None:
        nonlocal ok, bad
        decl = dict(PROBE_DECLARED["declarations"][0])
        decl["algebra"] = {"checks": checks_list}
        if factors is not None:
            decl["algebra"]["factors"] = factors
        path = tmp / ("algebra_%d.json" % len(list(tmp.iterdir())))
        path.write_text(json.dumps({"declarations": [decl]}), encoding="utf-8")
        rep = algebra_check(tmp, path)
        missing = [w for w in want if w not in rep.text]
        if rep.rc == want_rc and not missing:
            ok += 1
            print("  проба ok — " + title)
        else:
            bad += 1
            print("  ПРОБА FAIL — " + title + " (rc=%d, ждали %d, нет: %s)"
                  % (rep.rc, want_rc, missing))

    good_checks = [{"why": "порог фонтана", "y": "5/3", "l": "1", "qd": "3/200",
                    "expect_shed": "1/40", "expect_created": "1/100"}]
    alg_probe("алгебра объявления сходится — зелено", good_checks,
              {"yield_rate": "y", "lift": "l"}, 0, ["ALGEBRA_OK", "created 1/100"])

    wrong_checks = [dict(good_checks[0], expect_created="1/150")]
    alg_probe("неверное число в алгебре объявления — краснеет", wrong_checks,
              {"yield_rate": "y", "lift": "l"}, 1, ["ALGEBRA_RED", "created = 1/100"])

    alg_probe("алгебра без перечисления факторов — краснеет", good_checks, None, 1,
              ["ALGEBRA_RED", "factors"])

    # 11. объявление вовсе без algebra: имя есть, проверки нет
    bare = dict(PROBE_DECLARED["declarations"][0])
    bare_path = tmp / "algebra_bare.json"
    bare_path.write_text(json.dumps({"declarations": [bare]}), encoding="utf-8")
    rep = algebra_check(tmp, bare_path)
    if rep.rc == 1 and "нет поля algebra" in rep.text:
        ok += 1
        print("  проба ok — объявление без поля algebra — краснеет")
    else:
        bad += 1
        print("  ПРОБА FAIL — объявление без поля algebra (rc=%d)" % rep.rc)

    print("  SELFTEST: %d ok, %d bad" % (ok, bad))
    return 0 if bad == 0 else 1


# --------------------------------------------------------------------------- main



# --------------------------------------------------------------------------- алгебра объявления


def algebra_check(root: pathlib.Path, decl_path: pathlib.Path) -> Report:
    """Точная алгебра объявленных источников: `--algebra`.

    Объявление множителя — это утверждение о модели, а не справка. Здесь оно
    проверяется **точными дробями**:

      * у объявления есть поле `algebra` (иначе множитель объявлен без алгебры —
        это тот же класс, что «число на месте доказательства»: имя есть, а
        проверки нет);
      * `algebra.factors` перечисляет РОВНО те имена, которые стоят в
        `multiplier.take`: необъявленный множитель не проскочит;
      * каждая проверка `algebra.checks[]` объявляет `y`, `l`, `qd` и ожидаемые
        `expect_draw`, `expect_shed`, `expect_created`; прибор пересчитывает

            draw    = qd
            shed    = y * l * qd
            created = shed - draw

        и требует ТОЧНОГО равенства (Fraction, никаких допусков).

    Этим `Y·L` перестаёт быть числом на месте доказательства: `created` из
    объявления обязан совпадать с тем, что измеряет `checks/flow_mass_ledger.py`.
    """
    decls, err = load_declarations(decl_path)
    out: List[str] = []
    out.append("=== transfer_pairs --algebra: точная алгебра объявленных источников ===")
    out.append("  объявления: %s" % decl_path)
    out.append("")
    violations: List[str] = []
    if err:
        violations.append(err)
    checked = 0
    for decl in decls:
        name = str(decl.get("name") or "?")
        take = ((decl.get("multiplier") or {}).get("take") or {})
        alg = decl.get("algebra")
        if not isinstance(alg, dict):
            violations.append("%s: нет поля algebra — множитель объявлен без точной алгебры" % name)
            out.append("  %s: RED — нет поля algebra" % name)
            continue
        factors = alg.get("factors") or {}
        if set(factors) != set(take):
            violations.append("%s: factors %s не совпадают с множителями объявления %s"
                              % (name, sorted(factors), sorted(take)))
            out.append("  %s: RED — factors %s != take %s"
                       % (name, sorted(factors), sorted(take)))
        out.append("  %s: множитель %s, факторы %s, где %s"
                   % (name, fact_str(take), sorted(factors), decl.get("where")))
        for chk in alg.get("checks") or []:
            why = str(chk.get("why") or "")
            try:
                y = Fraction(str(chk["y"]))
                l = Fraction(str(chk["l"]))
                qd = Fraction(str(chk["qd"]))
            except (KeyError, ValueError) as exc:
                violations.append("%s: в проверке «%s» нет точных полей: %s" % (name, why, exc))
                out.append("    RED «%s»: поля y/l/qd не разбираются (%s)" % (why, exc))
                continue
            draw = qd
            shed = y * l * qd
            created = shed - draw
            bad_row = False
            for field, value in (("draw", draw), ("shed", shed), ("created", created)):
                expect = chk.get("expect_" + field)
                if expect is None:
                    continue
                want = Fraction(str(expect))
                if value != want:
                    bad_row = True
                    violations.append("%s «%s»: %s = %s, объявлено %s"
                                      % (name, why, field, value, want))
            checked += 1
            mark = "RED" if bad_row else "ok"
            out.append("    %s «%s»: y·l = %s, q·d = %s -> draw %s, shed %s, created %s"
                       % (mark, why, y * l, qd, draw, shed, created))
    out.append("")
    if violations:
        out.append("TRANSFER_PAIRS_ALGEBRA_RED: нарушений %d" % len(violations))
        for v in violations:
            out.append("  - " + v)
    else:
        out.append("TRANSFER_PAIRS_ALGEBRA_OK: объявлений %d, точных проверок %d — "
                   "множитель = произведение объявленных источников, created = (Y·L − 1)·q·d"
                   % (len(decls), checked))
    return Report(rc=1 if violations else 0, text="\n".join(out))


def main() -> int:
    ap = argparse.ArgumentParser(description="парность переносов: член с двумя знаками обязан"
                                             " иметь равную величину")
    ap.add_argument("paths", nargs="*", help="Rust-файлы (по умолчанию %s)" % ", ".join(DEFAULT_FILES))
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--algebra", action="store_true",
                    help="проверить точную алгебру объявленных источников")
    ap.add_argument("--declarations", default=None, help="файл объявленных источников")
    ap.add_argument("--root", default=None)
    ap.add_argument("--verbose", action="store_true", help="печатать формы вне разбора")
    ap.add_argument("--no-anchor", action="store_true",
                    help="не требовать обязательный случай (для проб и чужих файлов)")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    root = pathlib.Path(a.root) if a.root else ROOT
    files = a.paths or list(DEFAULT_FILES)
    decl_path = pathlib.Path(a.declarations) if a.declarations else root / DEFAULT_DECLARATIONS
    if a.algebra:
        rep = algebra_check(root, decl_path)
        print(rep.text)
        return rep.rc
    rep = run(files, root, decl_path,
              require_anchor=not a.no_anchor and not a.paths, verbose=a.verbose)
    print(rep.text)
    return rep.rc


if __name__ == "__main__":
    sys.exit(main())
