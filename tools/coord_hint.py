#!/usr/bin/env python3
"""tools/coord_hint.py — ЧТО искать и КАК, с комментарием результата.

## Зачем рядом с `coord.py`

`coord.py` даёт задачи, области, взятие, верификацию. Но агент, взяв задачу
«почему claims стоит 810 с», не знает **с чего начать**. Он либо придумывает
своё (и уходит в `List.all`), либо простаивает.

Этот инструмент даёт **гипотезу + команду + что считать ответом**. И оставляет
КОММЕНТАРИЙ: что проверено, что найдено, что осталось.

## Формат подсказки

```
HYPOTHESIS  одно предложение: что, по мнению, происходит
COMMAND     точная команда, которую надо запустить
EXPECT      что увидеть, если гипотеза верна
IF_NOT      что делать, если не верна (следующая гипотеза)
```

Это не «рекомендация». Это проверяемое утверждение: запустил → сверил → или
подтвердил, или перешёл к IF_NOT.

## Почему гипотезы, а не задачи

Задача «ускорить claims» — инвентарь (правило `kg_mining`). Задача с гипотезой
«claims пересчитывает одно и то же N раз» — проверяема за 10 минут. Разница
между ними и есть разница между `List.all` и `D-Q7p`.

## Использование

    --list                       все подсказки
    --show 0011                  подсказка для задачи 0011 с командами
    --comment 0011 --agent coder --text "..."   оставить КОММЕНТАРИЙ
    --comments 0011              прочитать комментарии
    --selftest
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
#: Файл подсказок и комментариев: ОДИН JSON, чтобы комментарий агента был виден
#: и main, и другим агентам на этой машине.
#: ПУТЬ ВНЕ `.coord/`: он объявлен ARCHIVED / READ ONLY (.coord/README.md), и запись
#: туда — нарушение C-I1 (checks/instruction_consistency.py). Состояния агентов
#: живут в `lab/state/` (в git не входит: lab/.gitignore -> state/).
STORE = REPO / "lab" / "state" / "coord-hints.json"

#: Шаблон подсказки. Каждая — гипотеза, которую можно ПОДТВЕРДИТЬ или ОПРОВЕРГНУТЬ.
HINTS: dict[str, dict] = {
    "0011": {
        "title": "claims 810 с — почему",
        "hypotheses": [
            {
                "h": "Одна и та же работа пересчитывается многократно (нет кэша).",
                "cmd": "cd /root/marfagenez && grep -c 'python3' run.sh; for f in $(grep -oE 'checks/[a-z_0-9]+\\.py' run.sh | sort -u); do /usr/bin/time -f \"%e $f\" python3 \"$f\" >/dev/null 2>>/tmp/claims.time; done; sort -rn /tmp/claims.time | head -20",
                "expect": "два-три файла с большим временем, которые вызываются повторно",
                "if_not": "Иди к гипотезе 2.",
            },
            {
                "h": "Регулярка или парсинг в двойном цикле — как было в strict_front (14 544 компиляции, 15 с из 18.6).",
                "cmd": "cd /root/marfagenez && python3 -c \"import cProfile,pstats,sys; sys.argv=['x']; import importlib; m=importlib.import_module('tools.claims'); cProfile.run('m.main()','/tmp/p.out')\" 2>/dev/null; python3 -c \"import pstats; pstats.Stats('/tmp/p.out').sort_stats('cumulative').print_stats(15)\"",
                "expect": "re._compile или re.search высоко в cumulative",
                "if_not": "Иди к гипотезе 3.",
            },
            {
                "h": "Ожидание внешнего процесса (git, cargo, Lean) — тогда Python не виноват.",
                "cmd": "cd /root/marfagenez && grep -nE 'subprocess|check_output|run\\(' $(grep -rlE 'claims' --include='*.py' tools checks | head -5) | head -20",
                "expect": "вызовы git/cargo/lean внутри горячего цикла",
                "if_not": "Гипотезы исчерпаны: напиши честно «810 с — честная работа», это тоже результат.",
            },
        ],
    },
    "0012": {
        "title": "exp 432 с — сколько стоит археология",
        "hypotheses": [
            {
                "h": "Часть exp* нужна только при изменении модели, но считается каждый прогон.",
                "cmd": "cd /root/marfagenez && for f in $(grep -oE 'checks/exp[a-z_0-9]*\\.py' run.sh | sort -u); do /usr/bin/time -f \"%e $f\" python3 \"$f\" >/dev/null 2>>/tmp/exp.time; done; sort -rn /tmp/exp.time",
                "expect": "2–3 скрипта дают почти всё время",
                "if_not": "Иди к гипотезе 2.",
            },
            {
                "h": "Скрипты делают много шагов, которых можно меньше (steps=200000 и подобное).",
                "cmd": "cd /root/marfagenez && grep -nE 'steps *[:=] *[0-9]{5,}|range\\([0-9]{5,}\\)|for _ in range\\([0-9]{4,}\\)' $(grep -oE 'checks/exp[a-z_0-9]*\\.py' run.sh | sort -u) | head -10",
                "expect": "жёстко заданные большие числа шагов",
                "if_not": "Напиши «время честное», это тоже результат.",
            },
        ],
    },
    "0013": {
        "title": "audit 654 с — что он делает",
        "hypotheses": [
            {
                "h": "audit пересчитывает одно и то же (кеш не используется).",
                "cmd": "cd /root/marfagenez && ls checks/audit*.py tools/*audit*.py 2>/dev/null; grep -nE 'def main|for .* in|subprocess' $(ls checks/audit*.py tools/*audit*.py 2>/dev/null | head -3) | head -20",
                "expect": "вложенный цикл по файлам с одинаковой проверкой",
                "if_not": "Иди к гипотезе 2.",
            },
            {
                "h": "audit вызывает git на каждый файл (git — 0.14–0.24 с на status).",
                "cmd": "cd /root/marfagenez && grep -c 'git ' $(ls checks/audit*.py tools/*audit*.py 2>/dev/null | head -3) 2>/dev/null",
                "expect": "много вызовов git; при N файлах N × 0.2 с",
                "if_not": "Напиши честно, что нашёл.",
            },
        ],
    },
    # Базовая подсказка, применимая к ЛЮБОЙ задаче производительности.
    "L1": {
        "title": "F-021 баланс — проверить, верен ли документ",
        "hypotheses": [
            {
                "h": "Баланс kappa*J_A + (1-kappa)*J_A + Delta = J_M неверен при 0<kappa<1: остаток J_M - J_A зависит от kappa, то есть ДВА разных порога.",
                "cmd": "cd /root/marfagenez && sed -n '1,80p' docs/FORMULA-ROUND2-F-021.md | grep -nE 'kappa|J_A|J_M|Delta'",
                "expect": "в документе J_A отождествлён с J_M без учёта kappa — тогда формализация повторит ошибку",
                "if_not": "Если kappa сокращается, формулируй баланс как два неравенства, а не одно равенство.",
            },
            {
                "h": "Правильный баланс — два порога, а не один.",
                "cmd": "cd /root/marfagenez && grep -nE 'порог|threshold|critical' docs/FORMULA-ROUND2-F-021.md | head -5",
                "expect": "один порог, хотя должно быть два",
                "if_not": "Запиши вердикт not_formalizable с причиной — это тоже результат.",
            },
        ],
    },
    "L2": {
        "title": "F-028 CV^2 = ln4-1 — проверить вывод из правила",
        "hypotheses": [
            {
                "h": "CV^2 = ln 4 - 1 НЕ следует из правила s_d = a*s_b + b: при sigma=0 правило даёт 0, а формула 0.386.",
                "cmd": "cd /root/marfagenez && grep -nE 's_d|s_b|CV|ln 4|ln4' docs/FORMULA-ROUND2-F-028.md | head -8",
                "expect": "правило и формула опираются на разные предположения (например, лог-нормальность)",
                "if_not": "Найди, при каких допущениях формула верна, и запиши ИХ явно.",
            },
        ],
    },
    "L3": {
        "title": "F-002 плато — граница применимости T(D)",
        "hypotheses": [
            {
                "h": "F-002 выводит плато при ПОСТОЯННОМ T, а core/src/organ.rs::aging_mortality даёт T = 1/mu(D), mu = floor + rate(1-q)^p + lambda*D.",
                "cmd": "cd /root/marfagenez && sed -n '265,268p' core/src/organ.rs; grep -n 'ГРАНИЦА ПРИМЕНИМОСТИ' docs/FORMULA-ROUND2-F-002.md",
                "expect": "при T=const и h=0.999 формула даёт 370.4, а измерено 30.027 — постоянный T опровергнут в 12 раз",
                "if_not": "Формализуй ОБОБЩЕНИЕ: D = delta*T(D)/(1-h) как уравнение, а не подстановку.",
            },
        ],
    },
    "L4": {
        "title": "F-011 ниша — R не определена",
        "hypotheses": [
            {
                "h": "F-011 не формализуема: величина экологического изменения R не определена в документе.",
                "cmd": "cd /root/marfagenez && grep -nE 'R |ниша|Delta R' docs/FORMULA-NICHE.md | head -6",
                "expect": "документ сам говорит «чтобы посчитать Delta R, нужно знать как...» — то есть R открыта",
                "if_not": "Если R определена неявно, выпиши её определение и только потом формализуй.",
            },
        ],
    },
    "L5": {
        "title": "Bm-линия: сборка в Medium (27 теорем не находятся)",
        "hypotheses": [
            {
                "h": "Новые BmSimplicity/BmSpectral/BmSpectrum лежат в КОРНЕ laws/, а не в laws/Medium/, поэтому их 27 теорем не попадают в цель Medium и lean_axioms пишет «no #print axioms output» для 29 теорем.",
                "cmd": "cd /root/marfagenez && ls laws/Bm*.lean; grep -c 'Bm' laws/Medium.lean; timeout 900 /root/.elan/bin/lake build Medium 2>&1 | tail -2",
                "expect": "0 импортов Bm* в Medium.lean и unknown target BmSimplicity",
                "if_not": "Если импорт есть, проверь .lake/build: возможно нужен lake build после добавления.",
            },
        ],
    },
    "_hint": {
        "title": "Общее правило для ЛЮБОЙ задачи линщика",
        "hypotheses": [
            {
                "h": "Сначала проверь, существует ли утверждение: наивная формализация ошибки документа хуже отказа от формализации.",
                "cmd": "cd /root/marfagenez && python3 checks/lean_tautology.py; python3 checks/lean_axioms.py 2>&1 | tail -2",
                "expect": "оба чистые; если нет — сначала починить, потом добавлять",
                "if_not": "Запиши вердикт not_formalizable с причиной. Это принятый результат.",
            },
        ],
    },
    "_general": {
        "title": "Общее правило поиска",
        "hypotheses": [
            {
                "h": "Сначала замер, потом гипотеза. Не оптимизируй то, что не измерил.",
                "cmd": "cd /root/marfagenez && /usr/bin/time -f '%e s' python3 <файл>",
                "expect": "число секунд, которое можно сравнить ДО и ПОСЛЕ",
                "if_not": "Без числа до — нет числа после, и результат нельзя принять.",
            },
            {
                "h": "Ищи работу, которую делают ЗРЯ, а не «медленный язык».",
                "cmd": "cd /root/marfagenez && python3 -c \"import cProfile; cProfile.run(open('<файл>').read(), '/tmp/p')\" 2>/dev/null; python3 -c \"import pstats; pstats.Stats('/tmp/p').sort_stats('cumulative').print_stats(10)\"",
                "expect": "одна функция с непропорционально большим cumulative",
                "if_not": "Время размазано — тогда это честная работа, и язык её не уберёт.",
            },
        ],
    },
}


def load() -> dict:
    if not STORE.exists():
        return {"comments": {}}
    try:
        return json.loads(STORE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"comments": {}}


def save(data: dict) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def show(tid: str) -> str:
    hint = HINTS.get(tid)
    if not hint:
        return f"нет подсказки для {tid} (есть: {', '.join(sorted(HINTS))})"
    L = [f"# {tid}: {hint['title']}", ""]
    for i, h in enumerate(hint["hypotheses"], 1):
        L.append(f"## Гипотеза {i}")
        L.append(f"**Что думаем:** {h['h']}")
        L.append("")
        L.append("**Как проверить:**")
        L.append("```bash")
        L.append(h["cmd"])
        L.append("```")
        L.append("")
        L.append(f"**Если верна:** {h['expect']}")
        L.append(f"**Если не верна:** {h['if_not']}")
        L.append("")
    L.append("## Как оставить комментарий")
    L.append("")
    L.append("```bash")
    L.append(f"python3 tools/coord_hint.py --comment {tid} --agent <ты> \\")
    L.append('  --text "гипотеза N: подтверждена/опровергнута, число до → после"')
    L.append("```")
    return "\n".join(L)


def add_comment(tid: str, agent: str, text: str) -> None:
    d = load()
    d.setdefault("comments", {}).setdefault(tid, []).append({
        "agent": agent,
        "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "text": text,
    })
    save(d)


def comments(tid: str | None = None) -> str:
    d = load()
    c = d.get("comments", {})
    if tid:
        c = {tid: c.get(tid, [])}
    if not any(c.values()):
        return "комментариев нет"
    L = []
    for k in sorted(c):
        if not c[k]:
            continue
        L.append(f"## {k}")
        for e in c[k]:
            L.append(f"  [{e['at']}] {e['agent']}: {e['text']}")
        L.append("")
    return "\n".join(L)


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    case("подсказка 0011 есть", "0011" in HINTS)
    case("подсказка общего правила есть", "_general" in HINTS)
    case("у каждой подсказки есть гипотезы",
         all(HINTS[k].get("hypotheses") for k in HINTS))
    case("у каждой гипотезы есть команда",
         all(h.get("cmd") for k in HINTS for h in HINTS[k]["hypotheses"]))
    case("у каждой гипотезы есть if_not",
         all(h.get("if_not") for k in HINTS for h in HINTS[k]["hypotheses"]))
    case("show возвращает markdown", show("0011").startswith("# 0011"))
    case("нет подсказки — внятно", "нет подсказки" in show("9999"))
    case("пустые комментарии", "нет" in comments("0000"))
    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--show")
    ap.add_argument("--comment")
    ap.add_argument("--agent", default="?")
    ap.add_argument("--text")
    ap.add_argument("--comments", nargs="?", const="")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    if a.comment:
        if not a.text:
            print("нужен --text")
            return 2
        add_comment(a.comment, a.agent, a.text)
        print(f"комментарий к {a.comment} добавлен ({a.agent})")
        return 0

    if a.comments is not None:
        print(comments(a.comments or None))
        return 0

    if a.show:
        print(show(a.show))
        return 0

    print("подсказки:")
    for k in sorted(HINTS):
        print(f"  {k}: {HINTS[k]['title']} ({len(HINTS[k]['hypotheses'])} гипотез)")
    print("\nпоказать: --show <id>   оставить комментарий: --comment <id> --agent X --text '...'")
    return 0


if __name__ == "__main__":
    sys.exit(main())
