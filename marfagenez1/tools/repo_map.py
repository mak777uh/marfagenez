#!/usr/bin/env python3
"""tools/repo_map.py — карта репозитория, генерируемая из реальности.

## Зачем

Новому главному агенту нужна карта: где что лежит, как работает, что есть.
Рукописная карта устаёт за день (за 01.12 `AGENT_STATE.md` вырос до 1093 строк,
`checks_coverage` показывал 73 из 255). Эта генерируется из файлов и базы.

## Что считает

1. Дерево верхнего уровня с числом файлов и назначением.
2. Ключевые каталоги: где код, где данные, где доки, где канон.
3 Карта связей: гейт -> секции -> инструменты; автоматика -> логи.
4. Что НЕ подключено (файлы инструментов без вызова) — сигнал P-009.
5. Размер и здоровье: число файлов, тестов, теорем, проблем.

## Использование

    python3 tools/repo_map.py            # напечатать
    python3 tools/repo_map.py --write    # записать docs/REPO-MAP.md

Вызывается автоматически из watcher раз в 10 минут (карта не обязана быть
секундной свежести, но не должна отставать на дни).
"""
from __future__ import annotations

import argparse
import datetime
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path("/root/marfagenez")
OUT = REPO / "docs/REPO-MAP.md"

# Верхний уровень: назначение каждого каталога. Знание, а не догадка —
# правится руками при появлении нового каталога.
TOP_PURPOSE = {
    "core":         "Rust-движок: организмы, компоненты, мир (cargo)",
    "laws":         "Lean: законы и теоремы (72 модуля, Mathlib)",
    "tools":        "утилиты лабы (метрики, мост, синки)",
    "checks":       "проверки гейта + эксперименты",
    "lab":          "control plane: сервис, CLI, схемы, политика, тесты",
    "kg":           "граф знаний (NDJSON) — КАНОН",
    "literature":   "литературная карта — КАНОН",
    "docs":         "документы: формулы, FINDING, аудиты, онбординг",
    "results":      "результаты прогонов экспериментов",
    "pipelines":    "конвейеры обработки",
    "papers":       "исходники статей",
    "viz":          "визуализация",
    "probes":       "зонды",
    "scratch":      "черновики",
    ".github":      "CI",
    ".coord":       "координация — КАНОН",
    "formulas":     "реестры формул",
    "scripts":      "скрипты",
    "exports":      "экспорты для внешних читателей",
    "lab-drafts":   "черновики задач и сообщений",
    "research":     "исследовательские заметки",
    "skills":       "навыки агентов",
    "task-drafts":  "черновики постановок",
    "verus":        "Verus (верификация Rust)",
}

# Артефакты сборки: не считаем и не показываем.
# .cache — кэш lake (8533 файла в laws/), .lake — oleans. Без них laws/ = 72 модуля.
SKIP_DIRS = {"__pycache__", ".lake", ".cache", "node_modules", "target", ".git",
             ".pytest_cache", ".ruff_cache", ".mypy_cache"}


def sh(cmd: list[str]) -> str:
    try:
        r = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True, timeout=60)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def count_files(d: pathlib.Path, pattern: str = "*") -> int:
    """Считать файлы, НЕ заходя в артефакты сборки (.lake и т.п.)."""
    n = 0
    try:
        for f in d.rglob(pattern):
            if set(f.parts) & SKIP_DIRS:
                continue
            n += 1
    except OSError:
        return 0
    return n


def tree_rows() -> list[tuple[str, int, str]]:
    rows = []
    for p in sorted(REPO.iterdir()):
        if p.name in SKIP_DIRS:
            continue
        if not p.is_dir() or p.name.startswith("."):
            if p.name not in (".github", ".coord"):
                continue
        n = count_files(p)
        rows.append((p.name, n, TOP_PURPOSE.get(p.name, "—")))
    return rows


def gate_sections() -> list[tuple[str, int]]:
    """Секции run.sh и сколько инструментов в каждой."""
    try:
        text = (REPO / "run.sh").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    out = []
    for m in re.finditer(r'^do_(\w+)\(\)\s*\{', text, re.M):
        name = m.group(1)
        # тело функции до следующей функции
        start = m.end()
        nxt = re.search(r'^do_\w+\(\)\s*\{', text[start:], re.M)
        body = text[start:start + (nxt.start() if nxt else 3000)]
        tools = len(re.findall(r'^\s+(python3|bash) ([\w./-]+)', body, re.M))
        out.append((name, tools))
    return out


def not_connected() -> list[str]:
    """Файлы в tools/ и checks/, имя которых не встречается в run.sh/watcher."""
    try:
        gate = (REPO / "run.sh").read_text(encoding="utf-8", errors="replace")
        watch = pathlib.Path("/mnt/c/111/wsl-bridge/watcher.sh")
        wt = watch.read_text(encoding="utf-8", errors="replace") if watch.exists() else ""
    except OSError:
        return []
    hay = gate + wt
    miss = []
    for d in ("tools", "checks"):
        for f in sorted((REPO / d).glob("*.py")):
            if f.name not in hay and f.stem not in hay:
                miss.append(f"{d}/{f.name}")
    return miss


def automation() -> list[tuple[str, str, str]]:
    """Хуки в watcher: инструмент, частота, лог."""
    p = pathlib.Path("/mnt/c/111/wsl-bridge/watcher.sh")
    if not p.exists():
        return []
    text = p.read_text(encoding="utf-8", errors="replace")
    out = []
    for m in re.finditer(r'timeout \d+ python3 tools/(\w+\.py)[^>]*>>?([\w/.-]+)', text):
        out.append((m.group(1), "60 с", m.group(2)))
    return out


def health() -> dict[str, str | int]:
    d: dict[str, str | int] = {}
    d["HEAD"] = sh(["git", "rev-parse", "--short", "HEAD"]) or "?"
    ahead = sh(["git", "rev-list", "--count", "origin/master..HEAD"])
    d["ahead"] = ahead or "0"
    d["lean_modules"] = count_files(REPO / "laws", "*.lean")
    d["tests"] = len(list((REPO / "lab/tests").glob("test_*.py")))
    d["checks"] = len(list((REPO / "checks").glob("*.py")))
    d["tools"] = len(list((REPO / "tools").glob("*.py")))
    d["findings"] = len(list((REPO / "docs").glob("FINDING*.md")))
    d["formulas"] = len(list((REPO / "docs").glob("FORMULA*.md")))
    try:
        probs = (REPO / "docs/PROBLEMS.md").read_text(encoding="utf-8")
        d["problems"] = len(re.findall(r"^### P-", probs, re.M))
    except OSError:
        d["problems"] = "?"
    return d


def build() -> str:
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    h = health()
    L = ["# REPO-MAP — карта репозитория", "",
         f"Обновлено `{now}` · `python3 tools/repo_map.py --write` (watcher, раз в 10 мин)",
         "", "> Генерируется из файлов и базы. Руками не править — правьте `TOP_PURPOSE` в скрипте.",
         "", f"`HEAD` `{h['HEAD']}` · ahead `{h['ahead']}` · "
         f"Lean **{h['lean_modules']}** · checks **{h['checks']}** · tools **{h['tools']}** · "
         f"тестов **{h['tests']}** · FINDING **{h['findings']}** · "
         f"FORMULA **{h['formulas']}** · проблем **{h['problems']}**", ""]

    L += ["## Где что лежит", "", "| каталог | файлов | что там |", "|---|---|---|"]
    for name, n, purpose in tree_rows():
        L.append(f"| `{name}/` | {n} | {purpose} |")
    L.append("")

    L += ["## Как работает гейт", "",
          "`bash run.sh <секция>` или `bash run.sh all`. Каждая секция — функция `do_<имя>`.", "",
          "| секция | инструментов внутри |", "|---|---|"]
    for name, n in gate_sections():
        L.append(f"| `{name}` | {n} |")
    L.append("")

    autos = automation()
    if autos:
        L += ["## Что работает само (watcher, без вызова)", "",
              "| инструмент | частота | лог |", "|---|---|---|"]
        for tool, freq, log in autos:
            L.append(f"| `tools/{tool}` | {freq} | `{log}` |")
        L.append("")
        L += ["Почты и ветки: `docs/agent/MAIL-INBOX.md`, `docs/CODER-INBOX.md`.",
              "Мост: `/mnt/c/111/wsl-bridge/watcher.sh` исполняет `cmd/*.sh` → `out/*.out`.", ""]

    miss = not_connected()
    if miss:
        L += [f"## Не подключено ({len(miss)}) — кандидаты в P-009", "",
              "Файлы есть, но `run.sh` и watcher их не зовут. Это может быть эксперимент,",
              "а может быть забытая защита. Проверять по одному.", ""]
        L += [f"- `{m}`" for m in miss[:25]]
        if len(miss) > 25:
            L.append(f"- … и ещё {len(miss) - 25}")
        L.append("")
    else:
        L += ["## Не подключено: нет", ""]

    L += ["## Ключевые файлы", "",
          "| файл | зачем |", "|---|---|",
          "| `run.sh` | гейт: секции проверок |",
          "| `lab/MAIN.md` | инструкция главного |",
          "| `lab/CHARTER.md` | устав, классы автономности |",
          "| `lab/policy/rights.json` | **единый источник** прав и обязанностей |",
          "| `lab/cli/main.py` | CLI control plane |",
          "| `lab/state/control.db` | задачи, сдачи, валидации, сообщения |",
          "| `docs/TOOLS-REGISTRY.md` | реестр инструментов |",
          "| `docs/PROBLEMS.md` | реестр найденных проблем |",
          "| `docs/agent/METRICS.md` | метрики из базы |",
          "| `docs/agent/CONTOURS.md` | доля времени main по контурам |",
          "| `docs/agent/RESEARCH-PICTURE.md` | картина исследования |",
          "| `docs/agent/AGENT_STATE.md` | состояние (≤250 строк) |",
          "| `docs/agent/TERMS.md` | термины |",
          "", "## Канон — не трогать без явного решения", "",
          "`literature/map/`, `kg/`, `laws/`, `docs/FORMULA-*`, `lab/MAIN.md`, "
          "`lab/CHARTER.md`, `.coord/`, `lab/state/control.db`", ""]

    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    text = build()
    if a.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text, encoding="utf-8")
        print(f"записано: {OUT.relative_to(REPO)} ({len(text.splitlines())} строк)")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
