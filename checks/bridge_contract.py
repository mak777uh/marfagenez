#!/usr/bin/env python3
"""Контракт моста v3.1 (BS-1/BS-2) — checks/bridge_contract.py.

Обе стороны, по правилу приёмки «подложенный дефект -> RED по имени»:

Позитивная (зелёная): чистый watcher v3.1 на /tmp-базе ведёт себя по контракту:
  - синглтон под flock: второй экземпляр не исполняет команды;
  - квитанция JSON несёт published/started/ended/exit/outcome/sha256,
    sha256 считается ПОСЛЕ tr -d '\\r';
  - timeout --kill-after: rc=124 -> outcome=timeout (unknown != failed);
  - отказ при неудачном cd: exit=95, именованный outcome=cd-refused,
    никакого `|| cd /`;
  - коллизия номера: SKIP-COLLISION, .rejected, out не тронут (CODE-2026-0001);
  - протокол .ready: строгость (WATCHER_STRICT_READY) и legacy-окно;
  - bridge_put v3: PID в имени tmp — два публикатора одного slug не портят
    контент; mv -n + именованный отказ при занятом номере;
  - bridge_seq v3: счётчик из файла, выдаёт подряд идущие номера, O(1).

Негативная (красная): мутант watcher'а БЕЗ flock — два экземпляра исполняют
одну команду; контракт-проверка это ловит и краснеет ПО ИМЕНИ. Selftest
утверждает, что на чистом watcher'е проверка зелёная, на мутанте — красная:
иначе детектор не имеет зубов.

Запуск:  python3 checks/bridge_contract.py --selftest
Метрика: python3 checks/bridge_contract.py --latency <spool-dir>   (BS-0.2:
p50/p95 publish->start из квитанций; спул — $WATCHER_HOT/spool/{long,fast}).

Все прогоны selftest — на временных базах, живой мост не трогается.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WATCHER = ROOT / "tools" / "bridge" / "watcher.sh"
PUT = ROOT / "tools" / "bridge_put.sh"
SEQ = ROOT / "tools" / "bridge_seq.sh"


def base_env(base: Path, hot: Path, **kw) -> dict[str, str]:
    env = {
        "WATCHER_BASE": str(base),
        "WATCHER_HOT": str(hot),
        "WATCHER_CWD": str(base / "repo"),
        "WATCHER_LEGACY_WINDOW": "5",
    }
    env.update({k: str(v) for k, v in kw.items()})
    return env


def make_base(tmp: Path) -> tuple[Path, Path]:
    base = Path(tempfile.mkdtemp(dir=tmp))
    hot = Path(tempfile.mkdtemp(dir=tmp))
    for d in ("cmd", "cmd/fast", "out", "out/fast", "log", "repo"):
        (base / d).mkdir(parents=True, exist_ok=True)
    for d in ("log", "spool/long", "spool/fast"):
        (hot / d).mkdir(parents=True, exist_ok=True)
    return base, hot


def put(base: Path, lane: str, slug: str, body: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "WATCHER_BASE": str(base)}
    return subprocess.run([str(PUT), lane, slug, "-"], input=body, capture_output=True,
                          text=True, timeout=30, env=env)


def tick(base: Path, hot: Path, **kw) -> subprocess.CompletedProcess:
    env = {**os.environ, **base_env(base, hot, WATCHER_ONCE=1, **kw)}
    return subprocess.run([str(WATCHER)], capture_output=True, text=True, timeout=90, env=env)


def watcher_log(hot: Path) -> list[str]:
    logf = hot / "log" / "watcher.log"
    return logf.read_text(encoding="utf-8").splitlines() if logf.exists() else []


def receipt(base: Path, hot: Path, lane: str, name: str) -> dict | None:
    f = hot / "spool" / lane / f"{name}.json"
    if not f.exists():
        return None
    return json.loads(f.read_text(encoding="utf-8"))


# --- проверяемая логика контракта -------------------------------------------


def check_single_execution(watcher_path: Path, tmp: Path) -> tuple[bool, str]:
    """Контракт синглтона: два экземпляра watcher'а, запущенные на одну базу,
    дают ровно ОДИН отказ «уже работает» (flock) и одну исполненную команду.
    На мутанте без flock отказа нет ни у кого — проверка краснеет по имени."""
    base, hot = make_base(tmp)
    p = put(base, "fast", "probe", "sleep 1.2; echo done\n")
    if p.returncode != 0:
        return False, f"bridge_put отказал: {p.stderr.strip()}"
    env = {**os.environ, **base_env(base, hot, WATCHER_ONCE=1)}
    a = subprocess.Popen([str(watcher_path)], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, env=env)
    b = subprocess.Popen([str(watcher_path)], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, env=env)
    ao, ae = a.communicate(timeout=60)
    bo, be = b.communicate(timeout=60)
    refusals = (ao + ae).count("уже работает") + (bo + be).count("уже работает")
    runs = [ln for ln in watcher_log(hot) if " run: fast/" in ln]
    if refusals != 1:
        return False, (f"отказов синглтона «уже работает»: {refusals} (обязан быть 1) — "
                       f"второй экземпляр вошёл без flock")
    if len(runs) != 1:
        return False, f"run-строк {len(runs)} вместо 1"
    return True, "отказов синглтона: 1, run-строк: 1"


# --- сценарии selftest -------------------------------------------------------


def sc_single_instance(tmp: Path) -> tuple[str, bool, str]:
    ok, detail = check_single_execution(WATCHER, tmp)
    return "single_instance_flock", ok, detail


def sc_receipt_contract(tmp: Path) -> tuple[str, bool, str]:
    base, hot = make_base(tmp)
    body = "echo привет\n"
    p = put(base, "fast", "rcpt", body)
    if p.returncode != 0:
        return "receipt_contract", False, f"bridge_put отказал: {p.stderr.strip()}"
    t = tick(base, hot)
    if t.returncode != 0:
        return "receipt_contract", False, f"tick rc={t.returncode}: {t.stdout[-200:]} {t.stderr[-200:]}"
    name = "001-rcpt"
    r = receipt(base, hot, "fast", name)
    if r is None:
        return "receipt_contract", False, "квитанция не записана"
    for field in ("published", "started", "ended", "exit", "outcome", "sha256"):
        if field not in r:
            return "receipt_contract", False, f"в квитанции нет поля {field}"
    want_sha = hashlib.sha256(body.replace("\r", "").encode()).hexdigest()
    if r["sha256"] != want_sha:
        return "receipt_contract", False, f"sha256 не сходится: {r['sha256']} != {want_sha}"
    if not (r["started"] >= r["published"] and r["ended"] >= r["started"]):
        return "receipt_contract", False, f"порядок времени нарушен: {r}"
    if r["outcome"] != "ok" or r["exit"] != 0:
        return "receipt_contract", False, f"исход не ok: {r}"
    out = base / "out" / "fast" / f"{name}.out"
    if "[exit=0]" not in out.read_text(encoding="utf-8"):
        return "receipt_contract", False, "в out нет строки [exit=0]"
    return "receipt_contract", True, f"sha256={r['sha256'][:12]}…, outcome=ok, время согласовано"


def sc_collision(tmp: Path) -> tuple[str, bool, str]:
    base, hot = make_base(tmp)
    out = base / "out" / "fast" / "001-coll.out"
    out.write_text("SENTINEL\n", encoding="utf-8")
    # Команду с занятым номером кладём вручную: put v3 берёт номер из
    # состояния и на занятый не попадёт (это и есть его контракт).
    cmd = base / "cmd" / "fast" / "001-coll.sh"
    cmd.write_text("echo x\n", encoding="utf-8")
    (base / "cmd" / "fast" / "001-coll.sh.ready").write_text("ready\n", encoding="utf-8")
    t = tick(base, hot)
    logtxt = "\n".join(watcher_log(hot))
    rej = base / "cmd" / "fast" / "001-coll.rejected"
    if t.returncode == 0:
        return "collision_skip", False, "тик вернул 0 при коллизии"
    if "SKIP-COLLISION" not in logtxt:
        return "collision_skip", False, "нет SKIP-COLLISION в логе"
    if not rej.exists():
        return "collision_skip", False, "команда не переименована в .rejected"
    if out.read_text(encoding="utf-8") != "SENTINEL\n":
        return "collision_skip", False, "существующий out был перезаписан"
    return "collision_skip", True, "SKIP-COLLISION, .rejected, out не тронут"


def sc_timeout(tmp: Path) -> tuple[str, bool, str]:
    base, hot = make_base(tmp)
    p = put(base, "fast", "slow", "sleep 5\n")
    if p.returncode != 0:
        return "timeout_semantics", False, f"bridge_put отказал: {p.stderr.strip()}"
    tick(base, hot, WATCHER_TIMEOUT_FAST=1, WATCHER_KILL_AFTER=1)
    r = receipt(base, hot, "fast", "001-slow")
    out = base / "out" / "fast" / "001-slow.out"
    body = out.read_text(encoding="utf-8") if out.exists() else ""
    if r is None:
        return "timeout_semantics", False, "квитанции нет"
    if r["outcome"] != "timeout" or r["exit"] != 124:
        return "timeout_semantics", False, (
            f"ожидался outcome=timeout/exit=124, получено {r['outcome']}/{r['exit']}")
    if "[exit=124]" not in body:
        return "timeout_semantics", False, "в out нет [exit=124]"
    return "timeout_semantics", True, "rc=124 -> outcome=timeout (не failed)"


def sc_cd_refusal(tmp: Path) -> tuple[str, bool, str]:
    base, hot = make_base(tmp)
    p = put(base, "fast", "cdchk", "pwd\n")
    if p.returncode != 0:
        return "cd_refusal", False, f"bridge_put отказал: {p.stderr.strip()}"
    tick(base, hot, WATCHER_CWD="/nonexistent-marfa-repo")
    r = receipt(base, hot, "fast", "001-cdchk")
    out = base / "out" / "fast" / "001-cdchk.out"
    body = out.read_text(encoding="utf-8") if out.exists() else ""
    if r is None:
        return "cd_refusal", False, "квитанции нет"
    if r["outcome"] != "cd-refused" or r["exit"] != 95:
        return "cd_refusal", False, f"ожидался cd-refused/95, получено {r['outcome']}/{r['exit']}"
    if "отказ cd" not in body or "/nonexistent-marfa-repo" not in body:
        return "cd_refusal", False, f"отказ не именованный: {body!r}"
    return "cd_refusal", True, "отказ при неудачном cd именованный (exit=95), не `|| cd /`"


def sc_ready_protocol(tmp: Path) -> tuple[str, bool, str]:
    base, hot = make_base(tmp)
    cmd = base / "cmd" / "fast" / "001-ready.sh"
    cmd.write_text("echo r\n", encoding="utf-8")
    os.utime(cmd, (time.time() - 1, time.time() - 1))  # свежий файл, без .ready

    # strict: без .ready не исполняется никогда
    tick(base, hot, WATCHER_STRICT_READY=1)
    if (base / "out" / "fast" / "001-ready.out").exists():
        return "ready_protocol", False, "strict: команда без .ready исполнилась"
    if not cmd.exists():
        return "ready_protocol", False, "strict: команда исчезла без исполнения"

    # strict: с .ready исполняется
    (base / "cmd" / "fast" / "001-ready.sh.ready").write_text("ready\n", encoding="utf-8")
    tick(base, hot, WATCHER_STRICT_READY=1)
    if not (base / "out" / "fast" / "001-ready.out").exists():
        return "ready_protocol", False, "strict: команда с .ready не исполнена"

    # legacy-окно: старый файл без .ready исполняется в дефолтном режиме
    cmd2 = base / "cmd" / "fast" / "002-legacy.sh"
    cmd2.write_text("echo l\n", encoding="utf-8")
    old = time.time() - 30
    os.utime(cmd2, (old, old))
    tick(base, hot)
    if not (base / "out" / "fast" / "002-legacy.out").exists():
        return "ready_protocol", False, "legacy: старая команда без .ready не исполнена"
    return "ready_protocol", True, "strict без .ready держит, с .ready исполняет; legacy-окно работает"


def sc_put_pid_tmp(tmp: Path) -> tuple[str, bool, str]:
    base, hot = make_base(tmp)
    env = {**os.environ, "WATCHER_BASE": str(base)}
    procs = [
        subprocess.Popen([str(PUT), "fast", "same-slug", "-"], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        for _ in range(2)
    ]
    results = []
    for i, pr in enumerate(procs):
        out, err = pr.communicate(input=f"echo publisher-{i}\n", timeout=30)
        results.append((pr.returncode, out.strip(), err.strip()))
    if any(rc != 0 for rc, _, _ in results):
        return "put_pid_tmp", False, f"параллельная публикация упала: {results}"
    cmds = sorted((base / "cmd" / "fast").glob("*same-slug.sh"))
    if len(cmds) != 2:
        return "put_pid_tmp", False, f"ожидались 2 команды, лежит {len(cmds)}: {results}"
    contents = sorted(c.read_text(encoding="utf-8") for c in cmds)
    if contents != ["echo publisher-0\n", "echo publisher-1\n"]:
        return "put_pid_tmp", False, f"контент испорчен или перемешан: {contents}"
    orphans = [p.name for p in (base / "cmd" / "fast").glob(".*tmp*")]
    if orphans:
        return "put_pid_tmp", False, f"остались сироты-времянки: {orphans}"
    missing_ready = [c.name for c in cmds if not Path(str(c) + ".ready").exists()]
    if missing_ready:
        return "put_pid_tmp", False, f"нет .ready-маркеров: {missing_ready}"
    return "put_pid_tmp", True, "два публикатора одного slug: два tmp (PID), контент цел, .ready на месте"


def sc_put_busy_number(tmp: Path) -> tuple[str, bool, str]:
    base, hot = make_base(tmp)
    # счётчик «на 1»: следующий номер put'а — 2; занимаем его ТЕМ ЖЕ slug'ом
    # (имя команды = номер-slug, коллизия только при совпадении обоих)
    (base / "seq").mkdir(parents=True, exist_ok=True)
    (base / "seq" / "fast").write_text("1\n", encoding="utf-8")
    (base / "cmd" / "fast" / "002-busy.sh").write_text("echo hand\n", encoding="utf-8")
    p = put(base, "fast", "busy", "echo x\n")
    if p.returncode == 0:
        return "put_busy_number", False, f"публикация на занятый номер прошла: {p.stdout.strip()}"
    if "номер занят" not in p.stderr:
        return "put_busy_number", False, f"отказ не именованный: {p.stderr.strip()!r}"
    return "put_busy_number", True, "занятый номер 002 (тот же slug) -> именованный отказ «номер занят»"


def sc_seq_counter(tmp: Path) -> tuple[str, bool, str]:
    base, hot = make_base(tmp)
    # холодный старт: в out/fast лежит 005 — счётчик обязан стартовать с 006
    (base / "out" / "fast" / "005-past.out").write_text("x\n", encoding="utf-8")
    env = {**os.environ, "WATCHER_BASE": str(base)}
    n1 = subprocess.run([str(SEQ), "fast"], capture_output=True, text=True, env=env)
    if n1.returncode != 0 or n1.stdout.strip() != "6":
        return "seq_counter", False, f"холодный старт: {n1.stdout.strip()!r} != 6"
    cf = base / "seq" / "fast"
    if not cf.exists() or cf.read_text().strip() != "6":
        return "seq_counter", False, "файл счётчика не создан/не записан"
    n2 = subprocess.run([str(SEQ), "fast"], capture_output=True, text=True, env=env)
    if n2.stdout.strip() != "7":
        return "seq_counter", False, f"инкремент: {n2.stdout.strip()!r} != 7"
    n3 = subprocess.run([str(SEQ), "fast"], capture_output=True, text=True, env=env)
    if n3.stdout.strip() != "8":
        return "seq_counter", False, f"инкремент 2: {n3.stdout.strip()!r} != 8"
    return "seq_counter", True, "счётчик из файла (005 -> 6,7,8), O(1) без скана каталогов"


def sc_mutant_flock_red(tmp: Path) -> tuple[str, bool, str]:
    """Мутант без flock ДОЛЖЕН краснить контракт синглтона."""
    mutant = tmp / "watcher-mutant.sh"
    src = WATCHER.read_text(encoding="utf-8")
    if "if ! flock -n 9; then" not in src:
        return "mutant_flock_red", False, "в watcher.sh не найден flock -n 9 — мутант не построить"
    mutant.write_text(src.replace("if ! flock -n 9; then", "if false; then"), encoding="utf-8")
    mutant.chmod(0o755)
    ok, detail = check_single_execution(mutant, tmp)
    if ok:
        return "mutant_flock_red", False, (
            "мутант без flock НЕ пойман: детектор синглтона зелёный на нарушителе — "
            "у проверки нет зубов")
    return "mutant_flock_red", True, f"мутант без flock краснеет по имени: {detail}"


SCENARIOS = [
    sc_single_instance,
    sc_receipt_contract,
    sc_collision,
    sc_timeout,
    sc_cd_refusal,
    sc_ready_protocol,
    sc_put_pid_tmp,
    sc_put_busy_number,
    sc_seq_counter,
    sc_mutant_flock_red,
]


def selftest() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="bridge-contract-"))
    bad = 0
    print("# Контракт моста v3.1 (BS-1/BS-2): обе стороны на /tmp-базах")
    print()
    try:
        for fn in SCENARIOS:
            name, ok, detail = fn(tmp)
            print(f"{'GREEN' if ok else 'RED'}  {name}: {detail}")
            if not ok:
                bad += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print()
    if bad:
        print(f"ИТОГ: RED — провалено сценариев: {bad}")
        return 1
    print("ИТОГ: GREEN — все стороны контракта выдержаны, мутант без flock пойман")
    return 0


# --- BS-0.2: p50/p95 publish->start из квитанций -----------------------------


def percentile(sorted_vals: list[float], p: float) -> float:
    """Ближайший-ранг: index = ceil(p/100 * n) - 1 (детерминированный)."""
    if not sorted_vals:
        raise ValueError("пустой набор — перцентиль не считается")
    idx = max(0, math.ceil(p / 100 * len(sorted_vals)) - 1)
    return sorted_vals[idx]


def cmd_latency(spools: list[Path], out: io.TextIOBase = sys.stdout) -> int:
    receipts: list[dict] = []
    for spool in spools:
        if not spool.exists():
            print(f"нет спула: {spool}", file=sys.stderr)
            continue
        for f in sorted(spool.glob("*.json")):
            try:
                receipts.append(json.loads(f.read_text(encoding="utf-8")))
            except (json.JSONDecodeError, OSError) as e:
                print(f"битая квитанция {f}: {e}", file=sys.stderr)
    deltas = sorted(
        r["started"] - r["published"]
        for r in receipts
        if isinstance(r.get("published"), (int, float))
        and isinstance(r.get("started"), (int, float))
    )
    if not deltas:
        print("НЕ ПОСЧИТАНО: ни одной годной квитанции с published/started")
        return 2
    print(f"квитанций: {len(deltas)}; publish->start, сек: "
          f"p50={percentile(deltas, 50)} p95={percentile(deltas, 95)}", file=out)
    return 0


def latency_selftest() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="bridge-latency-"))
    try:
        spool = tmp / "spool" / "fast"
        spool.mkdir(parents=True)
        rows = [  # published, started: дельты 1..10 (ближайший-ранг: p50=5, p95=10)
            (100, 101), (200, 202), (300, 303), (400, 404), (500, 505),
            (600, 606), (700, 707), (800, 808), (900, 909), (1000, 1010),
        ]
        for i, (pub, st) in enumerate(rows):
            (spool / f"{i:03d}-x.json").write_text(
                json.dumps({"name": str(i), "lane": "fast", "published": pub,
                            "started": st, "ended": st + 1, "exit": 0,
                            "outcome": "ok", "sha256": "0" * 64}) + "\n",
                encoding="utf-8")
        (spool / "broken.json").write_text("{нет json", encoding="utf-8")
        buf = io.StringIO()
        rc = cmd_latency([spool], out=buf)
        line = buf.getvalue().strip()
        if rc != 0:
            print(f"RED  latency_selftest: rc={rc}")
            return 1
        if "p50=5" not in line or "p95=10" not in line or "квитанций: 10" not in line:
            print(f"RED  latency_selftest: неожиданный вывод: {line!r}")
            return 1
        # пустой спул — «НЕ ПОСЧИТАНО», а не ноль (урок леджера M0)
        rc2 = cmd_latency([tmp / "пусто"], out=io.StringIO())
        if rc2 == 0:
            print("RED  latency_selftest: пустой спул дал 0 вместо «НЕ ПОСЧИТАНО»")
            return 1
        print("GREEN  latency_selftest: p50=5 p95=10 на известных дельтах 1..10 (ближайший-ранг); пустой спул — НЕ ПОСЧИТАНО")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    args = sys.argv[1:]
    if "--selftest" in args:
        return selftest()
    if "--latency-selftest" in args:
        return latency_selftest()
    if "--latency" in args:
        i = args.index("--latency")
        rest = args[i + 1:]
        dirs = [Path(a) for a in rest] if rest else \
            [Path(os.environ.get("WATCHER_HOT", "/run/marf-bridge")) / "spool" / lane
             for lane in ("long", "fast")]
        return cmd_latency(dirs)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
