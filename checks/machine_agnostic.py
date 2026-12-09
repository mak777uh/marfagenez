#!/usr/bin/env python3
"""checks/machine_agnostic.py — допущение о машине разработчика как запись с границей, а не как привычка.

## Зачем

Гейт живёт в двух местах: на ноутбуке в WSL (`/root/marfagenez`, elan в `/root/.elan`, общий
склад Mathlib в `/root/lean/medium/.lake`, мост через `/mnt/c/111/wsl-bridge`) и на хостед-раннере
GitHub Actions, где нет ни `/root`-склада, ни `/mnt/c`, а иногда нет и `.git`. Разница вылезала
дважды и оба раза стоила цикла: прогон 48202865179 краснел `PermissionError` на
`/root/.elan/bin/lean`, а копия дерева без `.git` роняла проверки, которые считают себя
независимыми от машины (`P-209`).

До сих пор это лечилось разовым `grep`. Разовый `grep` не помнит, что обещал: новая проверка
приносит новое допущение, и никто не обязан его назвать. Этот прибор держит реестр
`lab/machine-assumptions.json`: каждое место, где проверка трогает МАШИНУ (а не дерево),
должно быть записано вместе с тем, что произойдёт там, где этого места нет.

## Что считается допущением о машине

* **путь машины** — строковый литерал вида `/root/…`, `/mnt/<буква>/…`, `/home/<имя>/…`:
  это чужая файловая система, а не дерево репозитория;
* **факт хоста** — литерал `/proc/…`: память, версия ядра, `boot_id`. На другой машине там
  другие числа, и прибор обязан знать, читает ли он хост по делу или это фикстура;
* **git** — вызов `git` в списке аргументов. `git` есть в клоне и нет в копии без `.git`;
  список таких проверок ведётся целиком, потому что ошибка `P-209` была именно про них.

## Что проверяется

* **F1 полнота** — каждое найденное допущение записано в реестр с `mitigation` и `reason`;
* **F2 отсутствие зомби** — запись реестра обязана соответствовать факту: файл подключён в
  `run.sh` и литерал в нём всё ещё есть. Реестр, который живёт дольше кода, — это ложь;
* **F3 доказательство подстраховки** — `mitigation` не слово, а свойство файла: `skip` требует
  маркера пропуска (`return 3` или `_SKIP`), `env` — `os.environ`, `flag` — `add_argument`,
  `fallback` — проверки существования (`exists()`). `store` и `fixture` — проза, потому что
  доказывать там нечего: склад читается как данные, фикстура не открывается никогда;
* **F4 равенство списка git** — набор проверок, зовущих `git`, обязан совпасть с реестром.
  Новая проверка с `git` — красное с просьбой сказать, что она делает без `.git`.

Чего прибор НЕ делает: не переписывает код и не решает, законно ли допущение. Он требует, чтобы
допущение было названо. Решение остаётся за тем, кто его вносит.

## Пределы

Прибор статический: он читает исходники и не запускает проверки. Значит, он видит пути в
литералах и не видит путей, собранных из `os.environ` до вызова (`BRIDGE_LIVE_PATH`). Такие
места попадают в реестр по литералу-значению по умолчанию — этого достаточно, потому что
подстраховка там и находится.

Сам прибор хост не читает: он зеленеет и на ноутбуке, и на раннере. Иначе он стал бы тем,
что проверяет.

## Использование

    python3 checks/machine_agnostic.py            # инвентарь и вердикт
    python3 checks/machine_agnostic.py --selftest
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "lab/machine-assumptions.json"
SCHEMA = 1

#: Проверки гейта живут в двух каталогах: `checks/` и `tools/`. Раньше сканировался только
#: первый, поэтому `tools/gen_status.py` — которая зовёт git без защиты — в реестр не попадала
#: (sceptic, цикл 1163).
WIRED_RE = re.compile(r"((?:checks|tools)/[A-Za-z0-9_\-]+\.py)")
MACHINE_PATH = re.compile(r"""["'](/(?:root|mnt/[a-z]|home/[^/"']+)/[^"'\n]*)["']""")
HOST_PROC = re.compile(r"""["'](/proc/[^"'\n]*)["']""")
GIT_CALL = re.compile(r"""["']git["']\s*,""")

#: Подстраховки, которые прибор умеет доказывать по тексту файла.
PROOFS: dict[str, tuple[str, ...]] = {
    "skip": ("return 3", "_SKIP"),
    "env": ("os.environ", "environ.get"),
    "flag": ("add_argument",),
    "fallback": ("exists()", "is_file()"),
}
#: Подстраховки без машинного доказательства: смысл записан словами, проверяется человеком.
PROSE = ("store", "fixture")
MITIGATIONS = tuple(sorted(PROOFS)) + PROSE


def wired_checks(root: pathlib.Path = ROOT) -> list[str]:
    """Имена проверок, подключённых в `run.sh` — гейт, а не весь каталог `checks/`."""
    text = (root / "run.sh").read_text(encoding="utf-8")
    return sorted(set(WIRED_RE.findall(text)))


def detect(files: dict[str, str]) -> dict[str, dict]:
    """Что в исходниках трогает машину. Чистая функция: работает и на выдуманном дереве."""
    machine: dict[str, list[str]] = {}
    proc: dict[str, list[str]] = {}
    git: list[str] = []
    for name in sorted(files):
        src = files[name]
        found = sorted(set(MACHINE_PATH.findall(src)))
        if found:
            machine[name] = found
        host = sorted(set(HOST_PROC.findall(src)))
        if host:
            proc[name] = host
        if GIT_CALL.search(src):
            git.append(name)
    return {"machine": machine, "proc": proc, "git": git}


def _entries(registry: dict) -> dict[tuple[str, str], dict]:
    """(файл, литерал) -> запись реестра; пути и `/proc` лежат в одном списке."""
    out: dict[tuple[str, str], dict] = {}
    for item in registry.get("paths", []):
        out[(str(item.get("file", "")), str(item.get("literal", "")))] = item
    return out


def judge(facts: dict, registry: dict, files: dict[str, str],
          wired: list[str] | None = None) -> tuple[list[str], list[str]]:
    """(красное, предупреждения). `wired` = None — не проверять зомби (для selftest)."""
    errors: list[str] = []
    warn: list[str] = []

    if registry.get("schema") != SCHEMA:
        return [f"реестр схемы {registry.get('schema')!r}, прибор знает только {SCHEMA}"], warn

    entries = _entries(registry)
    detected: dict[tuple[str, str], str] = {}
    for name, lits in facts["machine"].items():
        for lit in lits:
            detected[(name, lit)] = "путь машины"
    for name, lits in facts["proc"].items():
        for lit in lits:
            detected[(name, lit)] = "факт хоста"

    # F1 + F3: каждое допущение названо, подстраховка доказана.
    for key, kind in sorted(detected.items()):
        name, lit = key
        item = entries.get(key)
        if item is None:
            errors.append(f"F1 {name}: {kind} `{lit}` не записан в реестр — назови подстраховку "
                          f"и границу («работает там, где этого пути нет») в "
                          f"lab/machine-assumptions.json")
            continue
        mitigation = str(item.get("mitigation", ""))
        if mitigation not in MITIGATIONS:
            errors.append(f"F3 {name}: `{lit}` — неизвестная подстраховка `{mitigation}`; "
                          f"допустимые: {', '.join(MITIGATIONS)}")
            continue
        if len(str(item.get("reason", "")).strip()) < 20:
            errors.append(f"F3 {name}: `{lit}` — причина короче 20 символов, граница "
                          f"применимости не названа")
        need = PROOFS.get(mitigation)
        if need and not any(marker in files.get(name, "") for marker in need):
            errors.append(f"F3 {name}: заявлено `{mitigation}`, но в файле нет ни "
                          f"{' ни '.join(repr(m) for m in need)} — подстраховка обещана, "
                          f"а не сделана")

    # F2: реестр не живёт дольше кода.
    for key in sorted(entries):
        name, lit = key
        if wired is not None and name not in wired:
            errors.append(f"F2 {name}: запись про `{lit}`, а проверка не подключена в run.sh "
                          f"— реестр помнит то, чего в гейте нет")
        elif key not in detected:
            errors.append(f"F2 {name}: запись про `{lit}`, но такого литерала в файле больше "
                          f"нет — сними запись, иначе она врёт о дереве")

    # F4: список зовущих git ведётся целиком.
    declared_git = registry.get("git", {})
    have = sorted(str(x) for x in declared_git.get("files", []))
    live = sorted(facts["git"])
    if len(str(declared_git.get("reason", "")).strip()) < 20:
        errors.append("F4: у раздела `git` нет причины — почему это допущение о машине")
    for name in sorted(set(live) - set(have)):
        errors.append(f"F4 {name}: зовёт git, но не записан в раздел `git.files` — скажи, "
                      f"что она делает на копии дерева без `.git`, и внеси её")
    for name in sorted(set(have) - set(live)):
        errors.append(f"F4 {name}: записана в `git.files`, но git больше не зовёт — сними запись")
    if have != live:
        warn.append(f"раздел git: в реестре {len(have)}, зовут {len(live)}")
    return errors, warn


def collect(root: pathlib.Path = ROOT) -> tuple[dict, dict[str, str], list[str]]:
    """Исходники гейта и факты о них. Себя прибор не судит.

    Литералы вида `/root/a/b` внутри этого файла — фикстуры `--selftest`: они не открываются и не
    читаются ни на одной машине. Исключение названное (печатается в отчёте), а не тихое: `S9`
    убеждается, что чужие литералы по-прежнему ловятся, а `S2` — что незаписанный путь краснеет.
    """
    self_name = pathlib.Path(__file__).name
    wired = wired_checks(root)
    files: dict[str, str] = {}
    for name in wired:
        if name.rsplit("/", 1)[-1] == self_name:
            continue
        path = root / name
        if path.is_file():
            files[name] = path.read_text(encoding="utf-8", errors="replace")
    return detect(files), files, wired


def selftest() -> list[str]:
    problems: list[str] = []

    def reg(paths: list[tuple[str, str, str, str]], git_files: list[str],
            git_reason: str = "дерево — git-репозиторий; на копии без .git проверка молчит",
            schema: int = SCHEMA) -> dict:
        return {
            "schema": schema,
            "paths": [{"file": f, "literal": l, "mitigation": m, "reason": r}
                      for f, l, m, r in paths],
            "git": {"reason": git_reason, "files": git_files},
        }

    good_reason = "путь есть только на ноутбуке; на раннере список кандидатов пуст"
    fallback_src = 'CANDIDATES = ("/root/.elan/bin/lake",)\nif pathlib.Path(CANDIDATES[0]).exists():\n    pass\n'

    # S1: всё названо и доказано — зелено.
    files = {"a.py": fallback_src}
    facts = detect(files)
    err, _ = judge(facts, reg([("a.py", "/root/.elan/bin/lake", "fallback", good_reason)], []), files, ["a.py"])
    if err:
        problems.append(f"S1: названное допущение обязано быть зелёным, получено {err}")

    # S2 NEGATIVE: незнакомый путь машины — красное с просьбой назвать.
    files = {"b.py": 'STORE = "/root/lean/medium/.lake"\n'}
    err, _ = judge(detect(files), reg([], []), files, ["b.py"])
    if not any("F1" in e and "/root/lean/medium/.lake" in e for e in err):
        problems.append("S2 NEGATIVE: незаписанный путь машины не назван — допущение можно внести молча")

    # S3 NEGATIVE: зомби — литерал из файла убран, запись осталась.
    files = {"c.py": "x = 1\n"}
    err, _ = judge(detect(files), reg([("c.py", "/root/old/path", "store", good_reason)], []), files, ["c.py"])
    if not any("F2" in e for e in err):
        problems.append("S3 NEGATIVE: запись про исчезнувший литерал не краснеет — реестр врёт")

    # S3b NEGATIVE: запись про проверку, которой нет в гейте.
    files = {"d.py": 'P = "/root/x/y"\n'}
    err, _ = judge(detect(files), reg([("d.py", "/root/x/y", "store", good_reason)], []), files, ["other.py"])
    if not any("F2" in e and "не подключена" in e for e in err):
        problems.append("S3b NEGATIVE: запись про неподключённую проверку не краснеет")

    # S4 NEGATIVE: заявлен skip, а маркера пропуска нет.
    files = {"e.py": 'P = "/mnt/c/x/y"\n'}
    err, _ = judge(detect(files), reg([("e.py", "/mnt/c/x/y", "skip", good_reason)], []), files, ["e.py"])
    if not any("F3" in e and "skip" in e for e in err):
        problems.append("S4 NEGATIVE: `skip` без маркера пропуска принят — обещание вместо подстраховки")

    # S4b: тот же файл с маркером — зелено.
    files = {"e.py": 'P = "/mnt/c/x/y"\nif not P:\n    return 3\n'}
    err, _ = judge(detect(files), reg([("e.py", "/mnt/c/x/y", "skip", good_reason)], []), files, ["e.py"])
    if err:
        problems.append(f"S4b: skip с маркером обязан быть зелёным, получено {err}")

    # S5 NEGATIVE: новый зовущий git не записан.
    files = {"f.py": 'run(["git", "log"])\n'}
    err, _ = judge(detect(files), reg([], []), files, ["f.py"])
    if not any("F4" in e and "f.py" in e for e in err):
        problems.append("S5 NEGATIVE: новый вызов git не требует записи — .git снова станет невидимым")

    # S6 NEGATIVE: факт хоста не записан.
    files = {"g.py": 'M = pathlib.Path("/proc/meminfo")\n'}
    err, _ = judge(detect(files), reg([], []), files, ["g.py"])
    if not any("F1" in e and "/proc/meminfo" in e for e in err):
        problems.append("S6 NEGATIVE: чтение /proc без записи не краснеет")

    # S7 NEGATIVE: чужая схема реестра — отказ, а не догадка.
    files = {"h.py": "x = 1\n"}
    err, _ = judge(detect(files), reg([], [], schema=99), files, ["h.py"])
    if not any("схем" in e for e in err):
        problems.append("S7 NEGATIVE: неизвестная схема реестра принята")

    # S8 NEGATIVE: причина короче 20 символов — граница не названа.
    files = {"i.py": 'P = "/root/a/b"\n'}
    err, _ = judge(detect(files), reg([("i.py", "/root/a/b", "store", "надо")], []), files, ["i.py"])
    if not any("20" in e for e in err):
        problems.append("S8 NEGATIVE: пустая причина принята за границу применимости")

    # S9: прибор не путает дерево с машиной — относительные пути не считаются.
    files = {"j.py": 'P = pathlib.Path("core/src/lib.rs")\nQ = ROOT / "laws"\n'}
    if detect(files)["machine"] or detect(files)["proc"]:
        problems.append("S9: относительный путь принят за путь машины — прибор будет краснеть зря")

    return problems


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Допущения о машине разработчика: реестр и границы")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print(f"РАСХОЖДЕНИЕ: {p}")
        print("machine_agnostic selftest %s" % ("passed" if not problems else
                                                "FAILED (%d)" % len(problems)))
        return 0 if not problems else 1

    try:
        registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"MACHINE_AGNOSTIC_RED: реестр не читается: {exc}")
        return 2

    facts, files, wired = collect()
    errors, warn = judge(facts, registry, files, wired)
    total = sum(len(v) for v in facts["machine"].values()) + sum(len(v) for v in facts["proc"].values())
    print(f"MACHINE_AGNOSTIC: проверок в гейте {len(wired)}, из них трогают машину "
          f"{len(set(facts['machine']) | set(facts['proc']))}; допущений {total}, "
          f"зовущих git {len(facts['git'])}")
    for name in sorted(facts["machine"]):
        print(f"  путь машины  {name:32s} {', '.join(facts['machine'][name])}")
    for name in sorted(facts["proc"]):
        print(f"  факт хоста   {name:32s} {', '.join(facts['proc'][name])}")
    for w in warn:
        print(f"  предупреждение: {w}")
    if errors:
        print(f"MACHINE_AGNOSTIC_RED: {len(errors)}")
        for e in errors:
            print(f"  {e}")
        return 1
    print(f"MACHINE_AGNOSTIC: все {total} допущений названы, подстраховки доказаны, "
          f"список git совпадает — дерево проверяемо там, где этой машины нет")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
