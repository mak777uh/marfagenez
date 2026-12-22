#!/usr/bin/env python3
"""checks/front_metric_gate.py — гейт метрик M-03 и квоты: спрашивает метрику, а не «не None».

Зачем (P-170)
=============
В `run.sh` обе проверки стояли так:

    preflight_check strict_front python3 -c '...; raise SystemExit(0 if strict_front(...) is not None else 1)'
    preflight_check front_quota  python3 -c '...; raise SystemExit(0 if front_quota.ready_quota(...) is not None else 1)'

Обёртка спрашивала ФАКТ ВЫЗОВА, а не метрику. Подменный модуль с `def strict_front(root): return {}`
проходил её насквозь: `{}` — это не `None`, значит rc=0. Проверка, которая не может покраснеть,
в гейте не нужна; здесь она спрашивает содержание.

Что именно спрашивается у M-03 (`--metric strict_front`)
========================================================
* метрика — непустой словарь (пустой красный: это тот самый случай, на котором зеленела обёртка);
* есть все поля, числа — числа, списки — списки, `diag` — словарь;
* **число узлов активного фронта > 0** (`front_all`), иначе «фронт пуст» — а пустой фронт означает,
  что определение фронта перестало находить узлы (это дефект определения, а не «ноль опоры»);
* **каждый узел разрешается в `kg/graph.json`** — все `ids_strict`/`ids_partial`/`ids_no_pair`/
  `front_without_lit` поимённо; неразрешённый узел называется;
* арифметика сходится: `strict == len(ids_strict)`, `partial == len(ids_partial)`,
  `no_pair == len(ids_no_pair)`, `front_total == front_all − len(front_without_lit)`;
* `pct` равен пересчёту `100·strict/front_total` — подменённое число названо вместе с пересчётом;
* списки не пересекаются (один узел не может быть одновременно `S` и `Ch`, и узел вне счёта не
  может быть в числителе).

Что спрашивается у квоты (`--metric front_quota`)
=================================================
* порядок режимов равен `QUOTA_ORDER` из самой квоты — правило приоритета не переписано;
* `strict_pct`/`target_pct` равны метрике M-03, посчитанной в том же прогоне (квота не может
  объявить своё число);
* заготовок ровно столько, сколько их есть: `len(now) + rest == min(limit, len(partial)+len(no_pair))`;
* каждая заготовка — `{node, mode, why}`, узел разрешается в графе и БЕРЁТСЯ из `partial_ids`/
  `no_pair_ids`, режим — `verify_value`;
* `expand_source` в заготовки не попадает (правило квоты: он растит только знаменатель);
* `expand_outside_front_allowed` равен сравнению `pct >= target_pct` — флаг не отрывается от числа.

Чего гейт НЕ делает
===================
Он не судит определение фронта (`FRONT_LINES` и т.д.) и не пересчитывает вердикты `S`/`Ch` — это
одна процедура в `tools/strict_front.py`, второй быть не должно. Он проверяет, что метрика
СОСТОЯЛАСЬ и внутренне сходится.

Использование
=============
    python3 checks/front_metric_gate.py --metric strict_front
    python3 checks/front_metric_gate.py --metric front_quota
    python3 checks/front_metric_gate.py --metric strict_front --module /tmp/stub.py   # подмена
    python3 checks/front_metric_gate.py --selftest
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys
import tempfile
from typing import Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[1]
METRICS = ("strict_front", "front_quota")

SF_KEYS = ("front_total", "front_all", "strict", "partial", "no_pair", "pct", "target_pct",
           "status", "need", "ids_strict", "ids_partial", "ids_no_pair", "front_without_lit",
           "diag")
FQ_KEYS = ("rule", "order", "strict_pct", "target_pct", "status", "now", "rest",
           "expand_outside_front_allowed", "front_without_lit", "blocked", "partial_ids",
           "no_pair_ids")
REQUIRED_ORDER = ["verify_value", "resolve_gap", "propose_edge", "expand_source"]
QUOTA_LIMIT = 5


def is_int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def is_num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _resolve(nodes: Dict[str, dict], ids: object, label: str, v: List[str]) -> List[str]:
    """Каждый id обязан найтись в графе. Возвращает список разрешённых id."""
    if not isinstance(ids, list):
        v.append("%s: не список (%s)" % (label, type(ids).__name__))
        return []
    out: List[str] = []
    for i in ids:
        if not isinstance(i, str):
            v.append("%s: элемент %r не строка" % (label, i))
            continue
        if i not in nodes:
            v.append("%s: узел %s не разрешается в kg/graph.json" % (label, i))
            continue
        out.append(i)
    return out


def validate_strict_front(m: object, nodes: Dict[str, dict]) -> List[str]:
    v: List[str] = []
    if m is None:
        return ["метрика вернула None"]
    if not isinstance(m, dict):
        return ["метрика вернула %s, а не словарь" % type(m).__name__]
    if not m:
        return ["метрика пустая: {} — ровно на этом значении обёртка «is not None» зеленела"]
    for k in SF_KEYS:
        if k not in m:
            v.append("нет поля %s" % k)
    for k in ("front_total", "front_all", "strict", "partial", "no_pair", "need"):
        if k in m and not is_int(m[k]):
            v.append("поле %s не целое: %r" % (k, m[k]))
    for k in ("pct", "target_pct"):
        if k in m and not is_num(m[k]):
            v.append("поле %s не число: %r" % (k, m[k]))
    for k in ("ids_strict", "ids_partial", "ids_no_pair", "front_without_lit"):
        if k in m and not isinstance(m[k], list):
            v.append("поле %s не список: %s" % (k, type(m[k]).__name__))
    if "diag" in m and not isinstance(m["diag"], dict):
        v.append("поле diag не словарь: %s" % type(m["diag"]).__name__)
    elif isinstance(m.get("diag"), dict):
        d = m["diag"]
        for k in ("by_line", "lines", "refuted_dropped", "orphan_dropped"):
            if k not in d:
                v.append("diag: нет поля %s (определение фронта не названо)" % k)
        if is_int(d.get("by_line")) and d["by_line"] <= 0:
            v.append("diag.by_line = 0 — фронт по линиям пуст")
        if isinstance(d.get("lines"), list) and not d["lines"]:
            v.append("diag.lines пуст — по каким линиям искать фронт, не сказано")
    if "status" in m and m["status"] not in ("цель", "отставание"):
        v.append("status %r вне ['цель', 'отставание']" % (m["status"],))
    if is_num(m.get("target_pct")) and not (0 < m["target_pct"] <= 100):
        v.append("target_pct %r вне (0, 100]" % (m["target_pct"],))
    if v:
        return v  # без типов дальше арифметика бессмысленна

    if m["front_all"] <= 0:
        v.append("активный фронт пуст: front_all = 0 — определение фронта не находит ни одного узла")
    if m["front_total"] > m["front_all"]:
        v.append("front_total %d > front_all %d — знаменатель не может быть больше фронта"
                 % (m["front_total"], m["front_all"]))
    if m["front_total"] != m["front_all"] - len(m["front_without_lit"]):
        v.append("front_total %d != front_all %d − без lit_ref %d — знаменатель не сходится"
                 % (m["front_total"], m["front_all"], len(m["front_without_lit"])))
    pairs = (("strict", "ids_strict"), ("partial", "ids_partial"), ("no_pair", "ids_no_pair"))
    for count_key, ids_key in pairs:
        if m[count_key] != len(m[ids_key]):
            v.append("число %s = %d, а в %s узлов %d — число и список расходятся"
                     % (count_key, m[count_key], ids_key, len(m[ids_key])))
    counted = m["strict"] + m["partial"] + m["no_pair"]
    if counted > m["front_total"]:
        v.append("strict+partial+no_pair = %d > front_total %d — узлы считаются дважды"
                 % (counted, m["front_total"]))

    resolved = {}
    for ids_key in ("ids_strict", "ids_partial", "ids_no_pair", "front_without_lit"):
        resolved[ids_key] = _resolve(nodes, m[ids_key], ids_key, v)
    seen: Dict[str, str] = {}
    for ids_key in ("ids_strict", "ids_partial", "ids_no_pair"):
        for nid in resolved[ids_key]:
            if nid in seen:
                v.append("узел %s одновременно в %s и %s" % (nid, seen[nid], ids_key))
            else:
                seen[nid] = ids_key
    for nid in resolved["front_without_lit"]:
        if nid in seen:
            v.append("узел %s и в счёте (%s), и вне счёта (front_without_lit)" % (nid, seen[nid]))

    if m["front_total"]:
        recomputed = 100.0 * m["strict"] / m["front_total"]
        if abs(m["pct"] - recomputed) > 1e-6:
            v.append("pct объявлен %.4f, а пересчёт strict/front_total = %d/%d = %.4f"
                     % (m["pct"], m["strict"], m["front_total"], recomputed))
        need = max(0, -(-m["front_total"] * 30 // 100) - m["strict"])
        if m["need"] != need:
            v.append("need объявлен %d, а по определению ceil(total·30%%) − strict = %d"
                     % (m["need"], need))
    return v


def validate_quota(q: object, nodes: Dict[str, dict], metric: dict,
                   limit: int = QUOTA_LIMIT) -> List[str]:
    v: List[str] = []
    if q is None:
        return ["квота вернула None"]
    if not isinstance(q, dict):
        return ["квота вернула %s, а не словарь" % type(q).__name__]
    if not q:
        return ["квота пустая: {} — ровно на этом значении обёртка «is not None» зеленела"]
    for k in FQ_KEYS:
        if k not in q:
            v.append("нет поля %s" % k)
    if v:
        return v
    if not isinstance(q["rule"], str) or not q["rule"].strip():
        v.append("rule пустой — правило квоты не названо")
    if q["order"] != REQUIRED_ORDER:
        v.append("порядок режимов %r != %r — приоритет правила переписан"
                 % (q["order"], REQUIRED_ORDER))
    if not isinstance(q["now"], list):
        v.append("now не список")
        return v
    if not isinstance(q["rest"], int):
        v.append("rest не целое: %r" % (q["rest"],))
        return v

    # квота обязана называть ЧИСЛА метрики, а не свои
    if not is_num(q["strict_pct"]):
        v.append("strict_pct не число: %r" % (q["strict_pct"],))
    elif abs(float(q["strict_pct"]) - round(float(metric["pct"]), 1)) > 1e-9:
        v.append("strict_pct %.1f, а метрика M-03 даёт %.1f — квота объявила своё число"
                 % (q["strict_pct"], round(float(metric["pct"]), 1)))
    if q["target_pct"] != metric["target_pct"]:
        v.append("target_pct %r != %r из метрики" % (q["target_pct"], metric["target_pct"]))
    if q["status"] != metric["status"]:
        v.append("status %r != %r из метрики" % (q["status"], metric["status"]))

    expected = len(metric["ids_partial"]) + len(metric["ids_no_pair"])
    want_now = min(limit, expected)
    if len(q["now"]) != want_now:
        v.append("квота показывает %d заготовок, а заготовок есть min(%d, %d) = %d"
                 % (len(q["now"]), limit, expected, want_now))
    if q["rest"] != max(0, expected - limit):
        v.append("rest %d, а сверх показанных остаётся %d"
                 % (q["rest"], max(0, expected - limit)))

    pool = set(metric["ids_partial"]) | set(metric["ids_no_pair"])
    for i, t in enumerate(q["now"], 1):
        if not isinstance(t, dict):
            v.append("заготовка %d не словарь" % i)
            continue
        for k in ("node", "mode", "why"):
            if k not in t:
                v.append("заготовка %d: нет поля %s" % (i, k))
        nid = t.get("node")
        if isinstance(nid, str):
            if nid not in nodes:
                v.append("заготовка %d: узел %s не разрешается в kg/graph.json" % (i, nid))
            elif nid not in pool:
                v.append("заготовка %d: узел %s не из partial_ids/no_pair_ids — квота публикует "
                         "не то" % (i, nid))
        if t.get("mode") != "verify_value":
            v.append("заготовка %d: режим %r, а квота для этих узлов требует verify_value"
                     % (i, t.get("mode")))
        if t.get("mode") == "expand_source":
            v.append("заготовка %d: expand_source в заготовках — он растит только знаменатель"
                     % i)
        if not isinstance(t.get("why"), str) or not str(t.get("why")).strip():
            v.append("заготовка %d: why пустой" % i)

    if not isinstance(q["blocked"], list) or not q["blocked"]:
        v.append("blocked пуст — квота ничего не запрещает, значит правило не работает")
    else:
        for i, b in enumerate(q["blocked"], 1):
            if not isinstance(b, dict) or not b.get("mode") or not b.get("why"):
                v.append("blocked %d: нет режима или причины" % i)
    if bool(q["expand_outside_front_allowed"]) != (float(metric["pct"]) >= float(metric["target_pct"])):
        v.append("expand_outside_front_allowed = %r, а сравнение pct %.1f >= target %.0f даёт %r"
                 % (q["expand_outside_front_allowed"], float(metric["pct"]),
                    float(metric["target_pct"]),
                    float(metric["pct"]) >= float(metric["target_pct"])))
    return v


# --------------------------------------------------------------------------- исполнение

def load_module(path: pathlib.Path):
    spec = importlib.util.spec_from_file_location("front_metric_module_%d" % id(path), path)
    if spec is None or spec.loader is None:
        raise ImportError("не удалось загрузить модуль %s" % path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_nodes(root: pathlib.Path) -> Dict[str, dict]:
    graph = json.loads((root / "kg/graph.json").read_text(encoding="utf-8"))
    return {n["id"]: n for n in graph["nodes"]}


def main() -> int:
    ap = argparse.ArgumentParser(description="гейт метрики M-03 и квоты: спрашивает метрику")
    ap.add_argument("--metric", choices=METRICS, default=None,
                    help="какую метрику спрашивать (нужно, если не --selftest)")
    ap.add_argument("--root", default=None)
    ap.add_argument("--module", default=None,
                    help="файл модуля метрики (по умолчанию tools/<metric>.py) вместо дерева")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.metric:
        ap.error("--metric обязателен (strict_front или front_quota)")
    root = pathlib.Path(a.root).resolve() if a.root else ROOT
    tools = root / "tools"
    if str(tools) not in sys.path:
        sys.path.insert(0, str(tools))
    # Метрика M-03 грузится ВСЕГДА: квота обязана называть именно её числа, поэтому для
    # --metric front_quota подменный модуль подменяет квоту, а не метрику (иначе проверка
    # сравнивала бы квоту с её же копией).
    sf_path = (pathlib.Path(a.module) if (a.module and a.metric == "strict_front")
               else tools / "strict_front.py")
    q_path = pathlib.Path(a.module) if (a.module and a.metric == "front_quota") else tools / "front_quota.py"
    try:
        sf_mod = load_module(sf_path)
        if "strict_front" not in dir(sf_mod):
            print("FRONT_METRIC_RED: в %s нет функции strict_front" % sf_path)
            return 1
    except Exception as exc:  # noqa: BLE001
        print("FRONT_METRIC_RED: модуль метрики %s не загружается: %s: %s"
              % (sf_path, type(exc).__name__, exc))
        return 1
    try:
        nodes = load_nodes(root)
    except Exception as exc:  # noqa: BLE001
        print("FRONT_METRIC_RED: kg/graph.json не читается: %s: %s" % (type(exc).__name__, exc))
        return 1
    if a.metric == "strict_front":
        fn = sf_mod.strict_front
        try:
            m = fn(root)
        except Exception as exc:  # noqa: BLE001
            print("FRONT_METRIC_RED: strict_front упал: %s: %s" % (type(exc).__name__, exc))
            return 1
        v = validate_strict_front(m, nodes)
        if v:
            print("FRONT_METRIC_RED: strict_front не состоялась (нарушений %d)" % len(v))
            for x in v:
                print("  - " + x)
            return 1
        print("ok strict_front: строгих %d из %d = %.1f%% (цель %.0f%%, не хватает %d); "
              "узлов фронта %d, все разрешаются в графе; статус: %s"
              % (m["strict"], m["front_total"], m["pct"], m["target_pct"], m["need"],
                 m["front_all"], m["status"]))
        return 0

    try:
        q_mod = load_module(q_path)
    except Exception as exc:  # noqa: BLE001
        print("FRONT_METRIC_RED: модуль квоты %s не загружается: %s: %s"
              % (q_path, type(exc).__name__, exc))
        return 1
    fq = getattr(q_mod, "ready_quota", None)
    if fq is None:
        print("FRONT_METRIC_RED: в %s нет функции ready_quota" % q_path)
        return 1
    try:
        metric = sf_mod.strict_front(root)
        q = fq(root)
    except Exception as exc:  # noqa: BLE001
        print("FRONT_METRIC_RED: ready_quota упала: %s: %s" % (type(exc).__name__, exc))
        return 1
    mv = validate_strict_front(metric, nodes)
    if mv:
        print("FRONT_METRIC_RED: квота опирается на несостоявшуюся метрику M-03 (нарушений %d)"
              % len(mv))
        for x in mv:
            print("  - " + x)
        return 1
    v = validate_quota(q, nodes, metric)
    if v:
        print("FRONT_METRIC_RED: ready_quota не состоялась (нарушений %d)" % len(v))
        for x in v:
            print("  - " + x)
        return 1
    print("ok front_quota: заготовок %d (+%d сверх показанных), порядок режимов %s, "
          "strict_pct %.1f%% = метрике, expand_source вне фронта: %s"
          % (len(q["now"]), q["rest"], "/".join(q["order"]), q["strict_pct"],
             "разрешён" if q["expand_outside_front_allowed"] else "запрещён"))
    return 0


# --------------------------------------------------------------------------- selftest

GOOD_GRAPH = {i: {"id": i} for i in ("L-060", "F-031", "C-003", "L-086", "F-009",
                                     "L-065", "F-008", "GAP-01", "CORR-01", "L-042")}


def good_metric() -> dict:
    return {
        "front_total": 4, "front_all": 6, "strict": 1, "partial": 2, "no_pair": 1,
        "pct": 25.0, "target_pct": 30.0, "status": "отставание", "need": 1,
        "ids_strict": ["L-060"], "ids_partial": ["F-031", "C-003"],
        "ids_no_pair": ["L-086"], "front_without_lit": ["F-009", "L-065"],
        "diag": {"lines": ["granica", "smert"], "by_line": 5, "refuted_dropped": [],
                 "orphan_dropped": ["F-008"]},
    }


def good_quota(metric: dict) -> dict:
    tasks = [{"node": "F-031", "mode": "verify_value", "why": "Ch: проверить величину"},
             {"node": "C-003", "mode": "verify_value", "why": "Ch: проверить величину"},
             {"node": "L-086", "mode": "verify_value", "why": "пары нет"}]
    return {
        "rule": "verify_value важнее expand_source", "order": list(REQUIRED_ORDER),
        "strict_pct": round(metric["pct"], 1), "target_pct": metric["target_pct"],
        "status": metric["status"], "now": tasks[:QUOTA_LIMIT],
        "rest": max(0, len(tasks) - QUOTA_LIMIT),
        "expand_outside_front_allowed": metric["pct"] >= metric["target_pct"],
        "front_without_lit": metric["front_without_lit"],
        "blocked": [{"mode": "expand_source", "why": "растит только знаменатель"}],
        "partial_ids": metric["ids_partial"], "no_pair_ids": metric["ids_no_pair"],
    }


def selftest() -> int:
    ok = 0
    bad = 0

    def probe(title: str, got: List[str], want_red: bool, want: Optional[List[str]] = None,
              must_not: Optional[List[str]] = None) -> None:
        nonlocal ok, bad
        is_red = bool(got)
        missing = [w for w in (want or []) if not any(w in g for g in got)]
        extra = [w for w in (must_not or []) if any(w in g for g in got)]
        if is_red == want_red and not missing and not extra:
            ok += 1
            print("  проба ok — " + title)
        else:
            bad += 1
            print("  ПРОБА FAIL — %s (красная=%s, ждали %s, нет: %s, лишнее: %s; текст: %s)"
                  % (title, is_red, want_red, missing, extra, got))

    # --- strict_front: чистая сторона
    probe("полная метрика M-03 — зелено", validate_strict_front(good_metric(), GOOD_GRAPH), False)

    # --- strict_front: подложенные дефекты (обе стороны пункта (в) наряда)
    probe("ПУСТОЙ СЛОВАРЬ {} — краснеет (на этом зеленела обёртка)",
          validate_strict_front({}, GOOD_GRAPH), True, ["пустая"])
    probe("мусор вместо метрики (строка) — краснеет",
          validate_strict_front("12%", GOOD_GRAPH), True, ["не словарь"])
    probe("None вместо метрики — краснеет", validate_strict_front(None, GOOD_GRAPH), True,
          ["None"])
    probe("список вместо метрики — краснеет", validate_strict_front([1, 2], GOOD_GRAPH), True,
          ["не словарь"])

    m = good_metric(); m["front_all"] = 0; m["front_total"] = 0; m["front_without_lit"] = []
    m["strict"] = 0; m["partial"] = 0; m["no_pair"] = 0; m["pct"] = 0.0; m["need"] = 0
    m["ids_strict"] = []; m["ids_partial"] = []; m["ids_no_pair"] = []
    probe("фронт пуст (front_all = 0) — краснеет", validate_strict_front(m, GOOD_GRAPH), True,
          ["активный фронт пуст"])

    m = good_metric(); m["ids_partial"] = ["F-031", "L-999"]
    probe("узел не разрешается в графе — краснеет поимённо",
          validate_strict_front(m, GOOD_GRAPH), True, ["L-999 не разрешается"])

    m = good_metric(); m["pct"] = 42.0
    probe("подменённое pct — краснеет с обоими числами", validate_strict_front(m, GOOD_GRAPH),
          True, ["pct объявлен 42.0000", "1/4 = 25.0000"])

    m = good_metric(); m["strict"] = 2
    probe("число строгих расходится со списком — краснеет",
          validate_strict_front(m, GOOD_GRAPH), True, ["strict = 2", "узлов 1"])

    m = good_metric(); m["front_total"] = 5
    probe("знаменатель не сходится с front_all − без lit_ref — краснеет",
          validate_strict_front(m, GOOD_GRAPH), True, ["знаменатель не сходится"])

    m = good_metric(); del m["diag"]
    probe("нет diag (определение фронта не названо) — краснеет",
          validate_strict_front(m, GOOD_GRAPH), True, ["нет поля diag"])

    m = good_metric(); m["ids_partial"] = ["L-060", "F-031"]
    probe("узел сразу в двух списках — краснеет",
          validate_strict_front(m, GOOD_GRAPH), True, ["одновременно в ids_strict"])

    m = good_metric(); m["need"] = 7
    probe("need не по определению — краснеет", validate_strict_front(m, GOOD_GRAPH), True,
          ["need объявлен 7"])

    m = good_metric(); m["status"] = "ok"
    probe("status вне словаря — краснеет", validate_strict_front(m, GOOD_GRAPH), True,
          ["status 'ok' вне"])

    # --- front_quota
    metric = good_metric()
    probe("полная квота — зелено", validate_quota(good_quota(metric), GOOD_GRAPH, metric), False)
    probe("ПУСТАЯ КВОТА {} — краснеет", validate_quota({}, GOOD_GRAPH, metric), True, ["пустая"])
    probe("None вместо квоты — краснеет", validate_quota(None, GOOD_GRAPH, metric), True, ["None"])

    q = good_quota(metric); q["order"] = ["resolve_gap", "verify_value", "propose_edge",
                                          "expand_source"]
    probe("порядок режимов переписан — краснеет", validate_quota(q, GOOD_GRAPH, metric), True,
          ["приоритет правила переписан"])

    q = good_quota(metric); q["strict_pct"] = 31.0
    probe("квота объявила своё число вместо метрики — краснеет с обоими",
          validate_quota(q, GOOD_GRAPH, metric), True, ["strict_pct 31.0", "25.0"])

    q = good_quota(metric); q["now"] = []
    probe("квота пуста, а заготовки есть — краснеет", validate_quota(q, GOOD_GRAPH, metric),
          True, ["показывает 0 заготовок", "= 3"])

    q = good_quota(metric); q["now"][0]["node"] = "L-777"
    probe("заготовка на несуществующем узле — краснеет поимённо",
          validate_quota(q, GOOD_GRAPH, metric), True, ["L-777 не разрешается"])

    q = good_quota(metric); q["now"][0]["node"] = "L-060"
    probe("заготовка на узле вне пула — краснеет", validate_quota(q, GOOD_GRAPH, metric), True,
          ["не из partial_ids/no_pair_ids"])

    q = good_quota(metric); q["now"][0]["mode"] = "expand_source"
    probe("expand_source в заготовках — краснеет", validate_quota(q, GOOD_GRAPH, metric), True,
          ["expand_source в заготовках"])

    q = good_quota(metric); q["expand_outside_front_allowed"] = True
    probe("флаг расширения оторван от числа — краснеет", validate_quota(q, GOOD_GRAPH, metric),
          True, ["expand_outside_front_allowed"])

    q = good_quota(metric); q["blocked"] = []
    probe("квота ничего не запрещает — краснеет", validate_quota(q, GOOD_GRAPH, metric), True,
          ["blocked пуст"])

    q = good_quota(metric); q["rest"] = 2
    probe("rest врёт о остатке — краснеет", validate_quota(q, GOOD_GRAPH, metric), True,
          ["rest 2", "остаётся 0"])

    print("  SELFTEST: %d ok, %d bad" % (ok, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
