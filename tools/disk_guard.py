#!/usr/bin/env python3
"""tools/disk_guard.py — не давать диску кончиться.

## Проблема (01.12)

`C:` свободно упало с ~30 ГБ до 7.6 ГБ. Причина: 

  1. `/var/tmp/marfagenez-gatepin-*` — 8.2 ГБ. Копия дерева от `run.sh all`,
     который прервали по таймауту. Копия осталась.
  2. `/root/wt/*/laws/.lake` — каждая копия Mathlib по 200 МБ…6.4 ГБ.
     `git worktree add` НЕ переносит `.lake`, и каждый агент копировал
     Mathlib в свой worktree, чтобы скомпилировать один файл.
  3. `/tmp/wt*`, `/tmp/hooktest*` — тестовые worktree по 220 МБ, десятки.
  4. `/root/lean/medium` — 13 ГБ отдельная сборка Mathlib.

**Главное:** `df` внутри WSL показывает размер VHD (898 «свободно»), а не место
на хосте. Индикатор — `Get-PSDrive C` на Windows (P-023).

## Второй раз, 07.12: дампы падений

`C:` ушёл в ноль, и дистрибутив начал отдавать I/O error (`getpwnam(root)
failed`) — это выглядело как сломанный репозиторий, а был полный диск. Причина:
`%TEMP%\\wsl-crashes\\*.dmp`, дамп памяти упавшего процесса, по 2.1 ГБ за штуку.
Тестовые бинарники линкуют Lean-рантайм, где упавший `assert` не разворачивается
(`failed to initiate panic`), а обрывается; четыре таких падения дали 8.1 ГБ.
Ключа, чтобы выключить дампы, в WSL 2.7.3 нет (`wsl2.crashDumpEnabled`
отвергается как неизвестный), поэтому их можно только видеть и удалять.

**Почему инструмент молчал.** `main()` печатал «нечего чистить» и возвращал 0
**до** проверки места: при пустом списке кандидатов ответ не зависел от
свободного места вовсе. Дампов в кандидатах не было, значит места было 15 МБ, а
прибор говорил «ок». Теперь вердикт считает `verdict(free, n)`, дампы — в списке,
а «нечего чистить» больше не означает «всё хорошо».

## Что делает

    --check      показать, сколько занято и сколько освободится (rc=1 если <5 ГБ)
    --clean      удалить безопасное: gate-pin, тестовые worktree, брошенные .lake
    --selftest

    --check также печатает строку vhdx: фактический размер виртуального диска
    на хосте против занятого внутри — «диск раздут на N» (P-045). Строка
    отчётная: на rc не влияет, сжатие vhdx — действие владельца машины.

## Что считается безопасным к удалению

| путь | почему безопасно |
|---|---|
| `/var/tmp/marfagenez-gatepin-*` | копия дерева для гейта; восстанавливается прогоном |
| `/tmp/wt*`, `/tmp/hooktest*`, `/tmp/audit-wt` | тестовые worktree гейта |
| `/root/wt/*/laws/.lake` где worktree неактивен | копия Mathlib; нужен `.lake` только активной сборке |
| `/tmp/*.orig.lean`, `/tmp/*.bak` | резервные копии правок |

**НЕ трогает:** `/root/wt/lit260/laws/.lake` (рабочая сборка), `lab/state/`, `kg/`, `laws/`.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import pathlib
import shutil
import time
import subprocess
import sys
import tempfile

MIN_FREE_GB = 5.0

#: Q-115 (docs/QUEUE.md): двухступенчатый --check. Отчёт полного скана, который
#: пишет watcher (задача Windows marfa-disk-guard -> --clean каждые 30 минут;
#: период измерен по C:\Users\Admin\disk-guard-cron.log 19.12: 5:48, 6:18, ...).
#: TTL чуть выше периода watcher'а: пока отчёт свеж, гейт не делает du-обход;
#: протух или отсутствует — гейт сканирует сам (fail-closed, самовосстановление).
#: Пути и TTL переопределяются env только для тестов.
REPORT = pathlib.Path(os.environ.get("DISK_GUARD_REPORT", "/tmp/disk-guard-report.json"))
REPORT_TTL_S = float(os.environ.get("DISK_GUARD_REPORT_TTL_S", str(40 * 60)))

#: Безопасные к удалению шаблоны (glob от корня).
SAFE_PATTERNS = (
    "/var/tmp/marfagenez-gatepin-*",
    "/tmp/wt*",
    "/tmp/hooktest*",
    "/tmp/audit-wt",
    "/tmp/cleantest",
    "/tmp/ds-probe",
    "/tmp/prop3",
    "/tmp/shallow",
)

#: Дампы падений WSL. Лежат на хосте, поэтому ищутся не `df`, а по пути `%TEMP%`.
DUMP_ROOT_GLOB = "/mnt/c/Users/*/AppData/Local/Temp/wsl-crashes"

#: VHDX виртуального диска WSL на хосте. P-045: прибор обязан мерить его
#: фактический размер против занятого внутри и говорить «диск раздут на N».
#: Переопределяется env только для тестов.
VHDX_GLOB = os.environ.get("DISK_GUARD_VHDX_GLOB",
                           "/mnt/c/Users/*/AppData/Local/wsl/*/ext4.vhdx")

#: Worktree, у которого `.lake` НЕ удаляем: там идёт работа.
KEEP_LAKE_IN = ("lit260", "marfagenez")

#: Одноразовые песочницы — вторая причина смерти диска (08.12). Каждый клон в
#: /tmp, которому понадобился Lean, строит СВОЙ Mathlib: `laws/.lake` на 6-8 ГБ.
#: cargo-скретчи в /tmp добавляют ещё гигабайты (`/tmp/cc`: 2.4 ГБ target).
#: Правила самоочистки: чистый (или «одноразово грязный») клон старше часа
#: тишины удаляется целиком; тяжёлая сборка внутри живого клона удаляется,
#: если сама молчит дольше часа. Свежая работа не трогается никогда.
SCRATCH_ROOT = "/tmp"
SCRATCH_MIN_AGE_S = 3600
SCRATCH_MIN_MB = 300

#: Грязь, которая не делает клон «работой»: одноразовые следы прогонов.
IGNORED_DIRTY = (
    "lab/perf-ledger",
    "docs/MAIN-INBOX",
    "docs/PROBE-TRIAGE",
    "docs/agent/MAIL-INBOX",
)


def host_free_gb() -> float | None:
    """Свободно на C: (Windows). Именно это правда, не `df`."""
    try:
        r = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command",
             "(Get-PSDrive C).Free/1GB"],
            capture_output=True, text=True, timeout=20)
        return float(r.stdout.strip().replace(",", "."))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def used_inside_gb() -> float | None:
    """Занято внутри WSL (GiB) по statvfs корня; None, если не измерить."""
    try:
        st = os.statvfs("/")
        return (st.f_blocks - st.f_bfree) * st.f_frsize / 1024.0 ** 3
    except OSError:
        return None


def vhdx_inflation(glob_override: str | None = None,
                   used_gb: float | None = None) -> list[dict] | None:
    """Фактический размер vhdx на хосте против занятого внутри (P-045).

    Отчётные данные только: на rc прибор не влияет (сжатие vhdx — действие
    владельца машины, не условие гейта). Нет совпадений — None (хост не виден,
    чисел не выдумываем). Несколько vhdx или занято не измерено — атрибуции
    нет: честно говорим только размер на хосте.
    """
    pattern = (glob_override or VHDX_GLOB).lstrip("/")
    matches = [p for p in pathlib.Path("/").glob(pattern) if p.is_file()]
    if not matches:
        return None
    single = len(matches) == 1
    out = []
    for p in sorted(matches):
        try:
            host_gb = p.stat().st_size / 1024.0 ** 3
        except OSError:
            continue
        entry = {"path": str(p), "host_gb": host_gb,
                 "used_gb": None, "inflated_gb": None}
        if single and used_gb is not None:
            entry["used_gb"] = used_gb
            entry["inflated_gb"] = host_gb - used_gb
        out.append(entry)
    return out or None


def du_gb(p: pathlib.Path) -> float:
    try:
        r = subprocess.run(["du", "-sm", str(p)], capture_output=True, text=True, timeout=120)
        return float(r.stdout.split()[0]) / 1024.0
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return 0.0


def dump_dirs(root_override: str | None = None) -> list[pathlib.Path]:
    """Каталоги дампов: все найденные или тот, что указан явно (для проб)."""
    if root_override:
        p = pathlib.Path(root_override)
        return [p] if p.is_dir() else []
    return [d for d in pathlib.Path("/").glob(DUMP_ROOT_GLOB.lstrip("/")) if d.is_dir()]


def dump_files(root_override: str | None = None) -> list[tuple[pathlib.Path, float]]:
    """Файлы дампов с размерами в ГБ, крупнейший первым."""
    out: list[tuple[pathlib.Path, float]] = []
    for d in dump_dirs(root_override):
        for f in d.glob("*.dmp"):
            try:
                out.append((f, f.stat().st_size / 1024.0 ** 3))
            except OSError:
                continue
    return sorted(out, key=lambda x: -x[1])


def verdict(free_gb: float | None, n_candidates: int) -> int:
    """Вердикт зависит от свободного места, и только от него.

    Пустой список кандидатов — это «причина вне известных шаблонов», а не «всё
    хорошо» (07.12: места 15 МБ, кандидатов 0, вердикт был «ок»).
    """
    if free_gb is None:
        return 0  # хост не виден (чужой раннер) — не выдумываем число
    return 1 if free_gb < MIN_FREE_GB else 0


def write_report(free_gb, cands, heavy) -> None:
    """Полный скан → отчёт для стадии 1 (Q-115). Отчёт — удобство, не условие
    вердикта: его отсутствие никогда не делает проверку зелёной."""
    try:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        payload = {"ts": time.time(), "free_gb": free_gb,
                   "candidates": [[str(p), sz] for p, sz in cands],
                   "heavy": [[str(p), mb] for p, mb in heavy]}
        tmp = REPORT.with_name(REPORT.name + ".tmp")
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        os.replace(tmp, REPORT)
    except OSError:
        pass


def read_report():
    """Свежий отчёт или None. Протухший/битый — None: гейт сканирует сам."""
    try:
        data = json.loads(REPORT.read_text(encoding="utf-8"))
        age = time.time() - float(data["ts"])
        if age < 0 or age > REPORT_TTL_S:
            return None
        return data
    except (OSError, ValueError, KeyError, json.JSONDecodeError):
        return None


CORE_PATTERN = "/proc/sys/kernel/core_pattern"
#: Строка, которую пишем вместо ловушки дампов.
CORE_PATTERN_SAFE = "|/bin/false"


def core_pattern_action(current: str) -> str | None:
    """Что делать с `core_pattern`: вернуть новую строку или `None` (трогать нечего).

    Источник 16 ГБ дампов на C: (08.12.2026) — WSL ставит `|/wsl-capture-crash`,
    и каждый падающий `cargo test` пишет dmp по 2.1 ГБ в `%TEMP%/wsl-crashes`.
    `/proc` не переживает перезапуск WSL: правка в `wsl-boot.sh` уже откатилась
    один раз, поэтому правило держит ЭТОТ прибор, который планировщик запускает
    каждые полчаса. Чистка дампов без глушения источника — лечение симптома.
    """
    if "wsl-capture-crash" in (current or ""):
        return CORE_PATTERN_SAFE
    return None


def enforce_core_pattern(pattern_path: str | pathlib.Path = CORE_PATTERN) -> tuple[bool, str]:
    """Погасить ловушку дампов. Возвращает (изменили, что напечатать)."""
    p = pathlib.Path(pattern_path)
    try:
        current = p.read_text(encoding="utf-8", errors="replace").strip()
    except OSError as e:
        return False, f"CORE_PATTERN: не прочитать ({e}) — дампы не погашены"
    want = core_pattern_action(current)
    if want is None:
        return False, f"CORE_PATTERN: {current} — дампы не пишутся"
    try:
        p.write_text(want + "\n", encoding="utf-8")
    except OSError as e:
        return False, f"CORE_PATTERN: {current} — НЕ ПЕРЕПИСАН ({e}); жди дампов"
    return True, f"CORE_PATTERN: {current} -> {want} (источник дампов погашен)"


WORKTREE_ROOT = "/root/wt"
#: Удалять ли тяжёлые сборки в worktree. По умолчанию НЕТ: см. пояснение в candidates().
WORKTREES_CLEANABLE = False
#: Порог, с которого worktree показывается в отчёте: ниже — шум.
WORKTREE_REPORT_MB = 800


def heavy_worktrees(root: str | pathlib.Path = WORKTREE_ROOT,
                    min_mb: float = WORKTREE_REPORT_MB) -> list[tuple[pathlib.Path, float]]:
    """Самые тяжёлые worktree — только для отчёта, ничего не удаляет.

    08.12.2026: рабочая копия чужого агента (`/root/wt/cslib-probe`, сборка
    Mathlib+CSLib) заняла 7.8 ГБ и никто этого не видел: `--check` печатал только
    шаблоны из `SAFE_PATTERNS`, да и те лишь в `/tmp`. Удалять чужие worktree прибор
    не имеет права (там может идти прогон), но обязан показывать число — тогда
    место объясняется, а не ищется вручную.
    """
    base = pathlib.Path(root)
    if not base.is_dir():
        return []
    out: list[tuple[pathlib.Path, float]] = []
    for d in sorted(base.iterdir()):
        if not d.is_dir():
            continue
        mb = du_mb(d)
        if mb >= min_mb:
            out.append((d, mb))
    out.sort(key=lambda x: -x[1])
    return out


def du_mb(p: pathlib.Path) -> float:
    """Размер каталога в МБ (0, если не читается)."""
    try:
        r = subprocess.run(["du", "-sm", str(p)], capture_output=True, text=True, timeout=300)
        return float(r.stdout.split()[0])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return 0.0


def old_enough(p: pathlib.Path, now: float, min_age_s: float) -> bool:
    """Молчал ли путь дольше min_age_s."""
    try:
        return (now - p.stat().st_mtime) >= min_age_s
    except OSError:
        return False


def dirty_beyond_ignorable(d: pathlib.Path) -> str | None:
    """Незакоммиченная РАБОТА клона, без одноразовых следов прогонов.

    None — работы нет или её не видно. Unknown (git упал) трактуется как работа:
    незнакомое состояние не удаляется (fail-closed).
    """
    r = subprocess.run(["git", "status", "--porcelain"], cwd=d,
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return "git status недоступен"
    lines = [ln for ln in r.stdout.splitlines()
             if ln.strip() and not any(g in ln for g in IGNORED_DIRTY)]
    return lines[0] if lines else None


def scratch_candidates(
    root: str = SCRATCH_ROOT,
    now: float | None = None,
    min_age_s: float = SCRATCH_MIN_AGE_S,
    min_mb: float = SCRATCH_MIN_MB,
) -> list[tuple[pathlib.Path, float, str]]:
    """Кандидаты на удаление среди песочниц /tmp: (путь, МБ, причина).

    Классификация чистая (время и пороги — аргументы), поэтому selftest
    проверяет её на синтетике, не заполняя диск.
    """
    now = time.time() if now is None else now
    out: list[tuple[pathlib.Path, float, str]] = []
    base = pathlib.Path(root)
    if not base.is_dir():
        return out
    for d in sorted(base.iterdir()):
        if not d.is_dir():
            continue
        try:
            has_git = (d / ".git").exists()
        except OSError:
            continue
        if has_git:
            dirty = dirty_beyond_ignorable(d)
            if dirty is not None:
                # Клон с работой целиком не трогается; его тяжёлая сборка —
                # можно, если она сама молчит дольше часа.
                for sub in ("laws/.lake", "core/target"):
                    heavy = d / sub
                    if heavy.is_dir() and old_enough(heavy, now, min_age_s):
                        sz = du_mb(heavy)
                        if sz >= min_mb:
                            out.append((heavy, sz, f"тяжёлая сборка в клоне с работой ({dirty[:40]})"))
                continue
            if not old_enough(d, now, min_age_s):
                continue
            sz = du_mb(d)
            if sz >= min_mb:
                out.append((d, sz, "чистый клон, молчит дольше часа"))
        else:
            if not old_enough(d, now, min_age_s):
                continue
            sz = du_mb(d)
            if sz >= min_mb:
                out.append((d, sz, "тяжёлый каталог без .git"))
    return sorted(out, key=lambda x: -x[1])


def candidates(root_override: str | None = None) -> list[tuple[pathlib.Path, float]]:
    out = []
    for pat in SAFE_PATTERNS:
        for p in pathlib.Path("/").glob(pat.lstrip("/")):
            if p.is_dir():
                out.append((p, du_gb(p)))
    # `.lake` в worktree: ТОЛЬКО отчётом, пока не попросили флагом.
    # 08.12.2026: планировщик зовёт `--clean` каждые полчаса, а worktree — это
    # живая работа агента: его сборка удаляется лишь осознанным
    # `--clean-worktrees`. Иначе получается «помощь», которая ломает
    # инкрементальную сборку чужого наряда (`/root/wt/lorg/laws/.lake` попал в
    # список через минуты после создания).
    wt = pathlib.Path("/root/wt")
    if wt.exists() and WORKTREES_CLEANABLE:
        for d in wt.iterdir():
            if not d.is_dir() or d.name in KEEP_LAKE_IN:
                continue
            lake = d / "laws/.lake"
            if lake.exists():
                out.append((lake, du_gb(lake)))
    # Дампы падений: память упавших процессов. Удалять безопасно — падение уже
    # записано в логах, а дамп этот проект не читает.
    out.extend(dump_files(root_override))
    # Одноразовые песочницы /tmp: клоны с собственным Mathlib и cargo-скретчи.
    for p, sz_mb, _why in scratch_candidates():
        out.append((p, sz_mb / 1024.0))
    return sorted(out, key=lambda x: -x[1])


#: Метка живости, которую ставит `run.sh` при создании пина.
PIN_LIVE_MARKER = pathlib.Path("/var/tmp/marfagenez-gatepin-LIVE")

#: Минимальный возраст изменения пина (с). Даже без метки: пин, который
#: менялся только что, почти наверняка ЖИВОЙ. Метка может остаться от упавшего
#: прогона, mtime не врёт.
PIN_MIN_AGE_S = 600

#: Префикс пина: только эти каталоги защищены, остальное чистится как раньше.
PIN_PREFIX = "marfagenez-gatepin-"


def pin_is_live(path: str) -> tuple[bool, str]:
    """Живой ли пин. -> (жив, причина).

    ПРИЧИНА (P0-3): `watcher.sh` каждые 5 минут запускает `--clean`, если мало
    места на C:. Он сносил `/var/tmp/marfagenez-gatepin-*` через rmtree, и если
    прогон `run.sh all` шёл в этот момент, пин исчезал посреди работы —
    `test`/`build`/`reach` падали на отсутствующих файлах и это выглядело как
    провал КОДА (инцидент gate-prof).
    """
    name = pathlib.Path(path).name
    if not name.startswith(PIN_PREFIX):
        return False, ""
    # 1. Явная метка живости
    try:
        if PIN_LIVE_MARKER.exists():
            content = PIN_LIVE_MARKER.read_text(encoding="utf-8").strip()
            if path in content:
                return True, f"метка живости {PIN_LIVE_MARKER} указывает на этот пин"
    except OSError:
        pass
    # 2. Возраст изменения
    try:
        age = time.time() - pathlib.Path(path).stat().st_mtime
        if age < PIN_MIN_AGE_S:
            return True, f"пин менялся {int(age)} с назад (< {PIN_MIN_AGE_S} с)"
    except OSError:
        pass
    return False, ""


def selftest() -> int:
    ok = bad = 0

    def case(desc, cond, want=True):
        nonlocal ok, bad
        if cond == want:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    case("lit260 в KEEP", "lit260" in KEEP_LAKE_IN)
    case("marfagenez в KEEP", "marfagenez" in KEEP_LAKE_IN)
    case("gatepin в шаблонах", any("gatepin" in p for p in SAFE_PATTERNS))
    # P0-3: живой пин не трогаем
    case("чужой каталог не пин", pin_is_live("/var/tmp/other-123") == (False, ""))
    case("старый пин без метки не защищён",
         pin_is_live("/var/tmp/marfagenez-gatepin-OLD999")[0] is False)
    # 07.12: вердикт обязан зависеть от места, а не от списка кандидатов.
    case("мало места и нечего чистить -> красный", verdict(0.5, 0) == 1)
    case("мало места и есть кандидаты -> красный", verdict(1.0, 3) == 1)
    case("много места -> зелёный", verdict(50.0, 0) == 0)
    case("ровно порог -> зелёный", verdict(MIN_FREE_GB, 0) == 0)
    case("хост не виден -> не красный", verdict(None, 0) == 0)
    case("шаблон дампов ведёт в wsl-crashes", "wsl-crashes" in DUMP_ROOT_GLOB)
    with tempfile.TemporaryDirectory() as wt:
        planted = pathlib.Path(wt) / "heavy"
        planted.mkdir()
        (planted / "blob.bin").write_bytes(b"x" * (3 * 1024 * 1024))
        case("тяжёлый worktree виден", [d.name for d, _ in heavy_worktrees(wt, min_mb=1)] == ["heavy"])
        case("лёгкий worktree не шумит", heavy_worktrees(wt, min_mb=1000) == [])
    case("сборка в worktree не удаляется без флага", WORKTREES_CLEANABLE is False)
    case("ловушка дампов гасится", core_pattern_action("|/wsl-capture-crash %t %E") == CORE_PATTERN_SAFE)
    case("без ловушки ничего не трогаем", core_pattern_action(CORE_PATTERN_SAFE) is None)
    case("обычная строка «core» не трогается", core_pattern_action("core") is None)
    with tempfile.TemporaryDirectory() as tmp:
        planted = pathlib.Path(tmp) / "wsl-crash-planted.dmp"
        planted.write_bytes(b"x" * 2048)
        found = dump_files(tmp)
        case("подложенный дамп найден и посчитан", len(found) == 1 and found[0][0] == planted)
        case("каталог без дампов даёт пустой список", dump_files(str(pathlib.Path(tmp) / "nope")) == [])

    # P-045: замер инфляции vhdx — отчётный, rc не меняет.
    with tempfile.TemporaryDirectory() as td:
        vhdx_dir = pathlib.Path(td)
        big = vhdx_dir / "ext4.vhdx"
        with open(big, "wb") as f:
            f.truncate(5 * 1024 ** 3)  # sparse 5 GiB
        glob = str(vhdx_dir / "*.vhdx")
        entries = vhdx_inflation(glob, used_gb=3.0)
        case("один vhdx: инфляция считается точно",
             entries is not None and len(entries) == 1
             and abs(entries[0]["inflated_gb"] - 2.0) < 1e-6
             and abs(entries[0]["host_gb"] - 5.0) < 1e-6)
        single_no_used = vhdx_inflation(glob, used_gb=None)
        case("один vhdx без used: атрибуции нет",
             single_no_used is not None and len(single_no_used) == 1
             and single_no_used[0]["inflated_gb"] is None)
        neg = vhdx_inflation(glob, used_gb=99.0)
        case("отрицательная инфляция считается честно",
             neg is not None and len(neg) == 1
             and neg[0]["inflated_gb"] is not None and neg[0]["inflated_gb"] < 0)
        other = vhdx_dir / "second.vhdx"
        with open(other, "wb") as f:
            f.truncate(1024 ** 3)
        multi = vhdx_inflation(glob, used_gb=3.0)
        case("два vhdx: инфляция не заявляется",
             multi is not None and len(multi) == 2
             and all(e["inflated_gb"] is None for e in multi))
        case("нет совпадений -> None",
             vhdx_inflation(str(vhdx_dir / "nope" / "*.vhdx"), used_gb=3.0) is None)

    # Q-115: двухступенчатый --check (стадия 1 без du-обхода, fail-closed).
    global REPORT
    saved = {"REPORT": REPORT, "candidates": candidates,
             "heavy_worktrees": heavy_worktrees, "enforce_core_pattern": enforce_core_pattern,
             "vhdx_inflation": vhdx_inflation, "used_inside_gb": used_inside_gb}
    try:
        with tempfile.TemporaryDirectory() as td:
            REPORT = pathlib.Path(td) / "report.json"
            calls = {"n": 0}

            def fake_candidates(root_override=None):
                calls["n"] += 1
                return [(pathlib.Path("/tmp/planted-scratch"), 1.5)]

            globals()["candidates"] = fake_candidates
            globals()["heavy_worktrees"] = lambda *a, **k: []
            globals()["enforce_core_pattern"] = lambda: (False, "test")
            globals()["used_inside_gb"] = lambda: 3.0
            globals()["vhdx_inflation"] = lambda *a, **k: [
                {"path": "/fake/ext4.vhdx", "host_gb": 5.0,
                 "used_gb": 3.0, "inflated_gb": 2.0}]

            def run_main(args):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = main(args)
                return rc, buf.getvalue()

            rc, out = run_main(["--check", "--free-gb", "100"])
            case("первый прогон сканирует и пишет отчёт",
                 rc == 0 and calls["n"] == 1 and REPORT.exists())
            case("скан помечен в выводе", "[скан: полный" in out)
            rc, out = run_main(["--check", "--free-gb", "100"])
            case("свежий отчёт пропускает скан", rc == 0 and calls["n"] == 1)
            case("пропуск помечен в выводе", "пропущен" in out)
            case("список кандидатов читается из отчёта", "planted-scratch" in out)
            case("строка vhdx печатается в --check",
                 "vhdx" in out and "раздут на 2.0" in out)
            globals()["vhdx_inflation"] = lambda *a, **k: [
                {"path": "/fake/ext4.vhdx", "host_gb": 5.0,
                 "used_gb": 6.0, "inflated_gb": -1.0}]
            rc, out = run_main(["--check", "--free-gb", "100"])
            case("отрицательная инфляция печатается как аномалия",
                 rc == 0 and "аномалия" in out)
            globals()["vhdx_inflation"] = lambda *a, **k: [
                {"path": "/fake/ext4.vhdx", "host_gb": 5.0,
                 "used_gb": 3.0, "inflated_gb": 2.0}]
            rc, out = run_main(["--check", "--free-gb", "3.0"])
            case("мало места при свежем отчёте -> красный", rc == 1 and "МАЛО МЕСТА" in out)
            case("инфляция vhdx не меняет красный вердикт",
                 rc == 1 and "vhdx" in out)
            case("красный сканирует, чтобы показать что чистить", calls["n"] == 2)
            data = json.loads(REPORT.read_text(encoding="utf-8"))
            data["ts"] = time.time() - REPORT_TTL_S - 60
            REPORT.write_text(json.dumps(data), encoding="utf-8")
            rc, out = run_main(["--check", "--free-gb", "100"])
            case("протухший отчёт -> гейт сканирует сам", rc == 0 and calls["n"] == 3)
            REPORT.write_text("не json", encoding="utf-8")
            rc, out = run_main(["--check", "--free-gb", "100"])
            case("битый отчёт -> гейт сканирует сам", rc == 0 and calls["n"] == 4)
    finally:
        REPORT = saved["REPORT"]
        globals()["candidates"] = saved["candidates"]
        globals()["heavy_worktrees"] = saved["heavy_worktrees"]
        globals()["enforce_core_pattern"] = saved["enforce_core_pattern"]
        globals()["vhdx_inflation"] = saved["vhdx_inflation"]
        globals()["used_inside_gb"] = saved["used_inside_gb"]

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--clean", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--clean-worktrees", action="store_true",
                    help="разрешить удаление laws/.lake в /root/wt (по умолчанию только отчёт)")
    ap.add_argument("--force-pins", action="store_true",
                    help="сносить даже ЖИВОЙ пин (осознанно; по умолчанию защищён)")
    ap.add_argument("--free-gb", type=float, default=None,
                    help="подставить свободное место (для проб; по умолчанию — хост)")
    ap.add_argument("--dump-root", type=str, default=None,
                    help="искать дампы здесь, а не в %%TEMP%% (для проб)")
    ap.add_argument("--quiet", action="store_true",
                    help="для планировщика: молчать, если чистить нечего и место есть")
    a = ap.parse_args(argv)

    force_pins = a.force_pins
    global WORKTREES_CLEANABLE
    WORKTREES_CLEANABLE = bool(a.clean_worktrees)

    if a.selftest:
        return selftest()

    # Источник дампов глушится на каждом запуске: правка /proc не переживает
    # перезапуск WSL, а планировщик зовёт этот прибор каждые полчаса.
    changed_pattern, pattern_msg = enforce_core_pattern()
    if changed_pattern or not a.quiet:
        print(f"  {pattern_msg}")
    free = a.free_gb if a.free_gb is not None else host_free_gb()
    rc = verdict(free, 0)

    # Q-115: двухступенчатый --check. Вердикт зависит ТОЛЬКО от свободного
    # места (verdict), поэтому стадия 1 — host_free_gb за секунды. Полный
    # du-обход нужен лишь для списка «что чистить»: при красном вердикте,
    # при --clean (это watcher) или когда свежего отчёта нет — тогда гейт
    # сканирует сам (fail-closed).
    need_scan = bool(a.clean) or rc == 1 or free is None
    report = None if need_scan else read_report()
    if report is not None:
        cands = [(pathlib.Path(p), float(sz)) for p, sz in report.get("candidates", [])]
        heavy = [(pathlib.Path(p), float(mb)) for p, mb in report.get("heavy", [])]
        if not a.quiet:
            print(f"  [скан: пропущен — свежий отчёт watcher'а, возраст "
                  f"{int(time.time() - float(report['ts']))} с]")
    else:
        if not a.quiet and not need_scan:
            print("  [скан: полный du-обход — свежего отчёта watcher'а нет]")
        cands = candidates(a.dump_root)
        heavy = heavy_worktrees() if not a.quiet else []
        write_report(free, cands, heavy)
    total = sum(sz for _, sz in cands)

    if not a.quiet:
        print("=== disk_guard ===")
    if free is not None:
        print(f"  C: свободно {free:.1f} ГБ (реальный индикатор; df в WSL врёт — P-023)")
    for entry in vhdx_inflation(used_gb=used_inside_gb()) or []:
        host_gb = entry["host_gb"]
        used_gb = entry["used_gb"]
        inflated_gb = entry["inflated_gb"]
        if inflated_gb is None:
            print(f"  C: vhdx {entry['path']}: {host_gb:.1f} ГБ на хосте "
                  f"(занято внутри не атрибутировано)")
        elif inflated_gb >= 0.5:
            print(f"  C: vhdx {host_gb:.1f} ГБ на хосте, внутри занято {used_gb:.1f} ГБ — "
                  f"диск раздут на {inflated_gb:.1f} ГБ (не возвращено хосту; "
                  f"сжатие — владельцу машины, P-045)")
        elif inflated_gb >= 0:
            print(f"  C: vhdx {host_gb:.1f} ГБ на хосте, внутри {used_gb:.1f} ГБ — "
                  f"раздутия нет (разница {inflated_gb:.1f} ГБ)")
        else:
            print(f"  C: vhdx {host_gb:.1f} ГБ на хосте, внутри занято {used_gb:.1f} ГБ — "
                  f"отрицательная разница {inflated_gb:.1f} ГБ: аномалия замера "
                  f"(sparse vhdx), не заявление")
    if cands:
        if not a.quiet:
            print(f"  безопасно удалить: {len(cands)} объектов, {total:.1f} ГБ")
        for p, sz in cands[:12]:
            if not a.quiet:
                print(f"    {sz:6.2f} ГБ  {p}")
        if len(cands) > 12 and not a.quiet:
            print(f"    … и ещё {len(cands) - 12}")
    elif not a.quiet:
        print("  безопасно удалить: нечего — причина занятого места вне известных шаблонов")

    if not a.quiet and heavy:
        print("  тяжёлые worktree (только отчёт; прибор их не удаляет):")
        for d, mb in heavy[:6]:
            print(f"    {mb / 1024:5.1f} ГБ  {d}")

    if a.clean:
        removed = 0.0
        remaining = []
        for p, sz in cands:
            live, why = pin_is_live(p)
            if live and not force_pins:
                print(f"    ПРОПУЩЕН {p}: {why} — идёт прогон; --force-pins чтобы снести")
                remaining.append((p, sz))
                continue
            try:
                if p.is_file():
                    p.unlink()
                else:
                    shutil.rmtree(p)
                removed += sz
            except OSError as e:
                print(f"    НЕ УДАЛЕНО {p}: {e}")
                remaining.append((p, sz))
        print(f"\n  удалено: {removed:.1f} ГБ")
        f2 = host_free_gb()
        if f2 is not None:
            print(f"  C: свободно {f2:.1f} ГБ")
        # Отчёт после чистки: в нём только то, что осталось (живые пины,
        # неудалённое) — гейт не должен показывать уже снесённое.
        write_report(f2 if f2 is not None else free, remaining, [])
        return 0

    if rc == 1:
        print(f"\n  МАЛО МЕСТА: {free:.1f} ГБ < {MIN_FREE_GB} ГБ — запусти --clean")
        if not cands:
            print("  известных кандидатов нет: смотри объём C: целиком, а не только шаблоны")
        return 1
    if not a.quiet:
        print("\n  ок; запусти --clean если нужно освободить")
    return rc


if __name__ == "__main__":
    sys.exit(main())
