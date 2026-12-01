#!/usr/bin/env python3
"""lab/toolchain.py — поиск Lean toolchain без опоры на окружение.

## Зачем (01.12, цена: сутки без единого прогона)

`lake` живёт в `/root/.elan/bin`, но по умолчанию НЕ в PATH. Только 2 из 10
инструментов вызывали `lake`/`lean`, предварительно выставив PATH:

    с PATH:   tools/lean_stepwise.sh, run.sh
    без PATH: lab/validators/lean_candidate_runner.py  <- runner экспериментов!
              checks/planted_defects.py, lean_axioms.py, ci_workflow.py,
              reach.py, dispatcher.py, lab/lean_index_export.py

Результат: `lake env lean` падал с `No such file or directory`, а прогон
выглядел как «упал от неизвестной причины». 18 попыток S3 сгорели так.

## Правило

Инструмент, падающий от того, что кто-то не выставил переменную, — дефект
инструмента, а не окружения. Этот модуль НАХОДИТ toolchain сам.

## Использование

    from lab.toolchain import require_lean, lake_cmd

    lake_cmd()       -> путь к lake (или None)
    require_lean()   -> (lake, lean) или RuntimeError с внятным текстом
    ensure_path()    -> добавить каталог toolchain в os.environ["PATH"]
"""
from __future__ import annotations

import os
import pathlib
import shutil

# Порядок поиска: сначала elan-дома пользователя, затем системы.
_CANDIDATES = [
    "/root/.elan/bin",
    os.path.expanduser("~/.elan/bin"),
    "/root/marfagenez/laws/.elan/bin",
    "/usr/local/bin",
    "/usr/bin",
]


def _find(name: str) -> str | None:
    """Найти исполняемый файл: PATH, затем известные каталоги."""
    hit = shutil.which(name)
    if hit:
        return hit
    for d in _CANDIDATES:
        p = pathlib.Path(d) / name
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return None


def lake_cmd() -> str | None:
    return _find("lake")


def lean_cmd() -> str | None:
    return _find("lean")


def ensure_path() -> str | None:
    """Добавить каталог toolchain в PATH текущего процесса. Возвращает его."""
    lake = _find("lake")
    if not lake:
        return None
    d = str(pathlib.Path(lake).parent)
    parts = os.environ.get("PATH", "").split(os.pathsep)
    if d not in parts:
        os.environ["PATH"] = os.pathsep.join([d] + parts)
    return d


def require_lean() -> tuple[str, str]:
    """Вернуть (lake, lean) или упасть с объяснением, где искать."""
    lake, lean = _find("lake"), _find("lean")
    if lake and lean:
        ensure_path()
        return lake, lean
    raise RuntimeError(
        "Lean toolchain не найден. Искал: "
        + ", ".join(_CANDIDATES)
        + ". Установка: `curl -sSf https://raw.githubusercontent.com/leanprover/elan/"
          "master/elan-init.sh | sh -s -- -y` (потом `cd laws && lake exe cache get`)."
    )


if __name__ == "__main__":
    try:
        lake, lean = require_lean()
        print(f"lake: {lake}")
        print(f"lean: {lean}")
    except RuntimeError as e:
        print(f"ОШИБКА: {e}")
        raise SystemExit(1)
