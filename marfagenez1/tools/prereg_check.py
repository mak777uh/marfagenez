#!/usr/bin/env python3
"""T-P2-3: предрегистрации линии D-Q4…D-Q9 и scoreboard §6.3.

ПОЧЕМУ этот файл существует. Аудит §6.2 (M-02) считает «долю сбывшихся
предрегистрационных предсказаний» и требует, чтобы предсказание было
зафиксировано content-addressed снапшотом ДО прогона, с заранее объявленными
порогом `log_bf` и `held_out`. Руками такое обязательство не держится: любой
редактор может поменять предсказание после того, как увидел результат.
Поэтому:

* `docs/prereg/D-QN.json` — предрегистрация, чей `prereg_sha` зависит от
  ВСЕХ полей, кроме самого `prereg_sha`. Правка предсказания меняет SHA,
  и scoreboard это показывает;
* `docs/agent/PREDICTIONS.md` — генерируемая проекция тех же JSON в колонках
  ровно из §6.3. Руками её не правят (как `docs/agent/METRICS.md`).

ПОЧЕМУ не переносим исторический `docs/PREDICTIONS.md`. Его формат `P-NNN`
не имеет колонок `log_bf`/`held_out`, а правило файла — «записи не удаляются
и не переписываются». Переписать 20 записей значит стереть историю; поэтому
§6.3 получает свой артефакт, а старый остаётся как есть.

Запуск:
    python3 tools/prereg_check.py --write   # сгенерировать scoreboard
    python3 tools/prereg_check.py --check    # rc=1 если scoreboard отстал
    python3 tools/prereg_check.py --selftest # проверить сам чекер без дерева
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
from typing import Any

REPO = pathlib.Path(__file__).resolve().parents[1]

PREREG_DIR = pathlib.Path("docs/prereg")
SCOREBOARD = pathlib.Path("docs/agent/PREDICTIONS.md")
STAGES = ["D-Q4", "D-Q5", "D-Q6", "D-Q7", "D-Q8", "D-Q9"]

# Колонки §6.3 консолидированного аудита, дословно.
SCOREBOARD_COLUMNS = [
    "prereg_sha",
    "date_preregistered",
    "question_ref",
    "competing_explanations",
    "predicted_effect",
    "threshold_log_bf",
    "held_out",
    "run_ref",
    "outcome",
    "decision_taken",
]

OUTCOMES = {"fulfilled", "refuted", "void", "not_applicable", "pending"}

# Обязательные поля `spec_experiments` по lab/schemas/v1/task.schema.json.
SPEC_REQUIRED = ("mode", "hypothesis", "controls", "falsification")
CONTROL_REQUIRED = ("fires", "silent", "specific")
FALSIFICATION_MIN = 15


def canonical_sha(doc: dict[str, Any]) -> str:
    """SHA-256 канонического JSON без поля prereg_sha.

    ПОЧЕМУ именно так: `sort_keys` + компактные разделители не зависят от
    отступов и порядка ключей, поэтому один документ даёт один хэш в любом
    редакторе. Если бы хэш считался по файлу байт-в-байт, любое переформатирование
    (2 -> 4 пробела) выглядело бы как смена предсказания.
    """
    body = {k: v for k, v in doc.items() if k != "prereg_sha"}
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def load_stage(repo: pathlib.Path, stage: str) -> tuple[dict[str, Any] | None, list[str]]:
    """Загрузить и проверить одну предрегистрацию. Возвращает (документ, ошибки)."""
    path = repo / PREREG_DIR / f"{stage}.json"
    errors: list[str] = []
    if not path.exists():
        return None, [f"{stage}: нет файла {path}"]
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, [f"{stage}: битый JSON: {exc}"]

    spec = doc.get("spec")
    if not isinstance(spec, dict):
        return None, [f"{stage}: нет объекта spec"]

    # 1. Форма spec_experiments — правила видны глазами, а не только через jsonschema
    #    (тот же довод, что в tools/kg_mining.py: jsonschema может не стоять).
    for key in SPEC_REQUIRED:
        if not spec.get(key):
            errors.append(f"{stage}: spec без обязательного поля {key}")
    if spec.get("mode") != "experiment":
        errors.append(f"{stage}: spec.mode != experiment")
    fals = spec.get("falsification", "")
    if not isinstance(fals, str) or len(fals) < FALSIFICATION_MIN:
        errors.append(f"{stage}: falsification короче {FALSIFICATION_MIN} символов")

    controls = spec.get("controls") or {}
    for key in CONTROL_REQUIRED:
        if not controls.get(key):
            errors.append(f"{stage}: controls без {key}")

    # 2. Блок prereg/v1 — обязательства до прогона.
    pre = spec.get("prereg") or {}
    if pre.get("schema") != "prereg/v1":
        errors.append(f"{stage}: нет prereg/v1 блока")
    # ПОЧЕМУ дословное равенство: kg_mining.py требует
    # spec.falsification == discriminating_prediction. Если они разойдутся,
    # одно и то же предсказание существует в двух видах и «опровергнуто»
    # считается против того, которое удобнее.
    if pre.get("discriminating_prediction") != fals:
        errors.append(f"{stage}: discriminating_prediction != falsification")
    if not pre.get("competing_explanations") or len(pre["competing_explanations"]) < 2:
        errors.append(f"{stage}: нужно >= 2 competing_explanations")
    if not pre.get("decision_delta"):
        errors.append(f"{stage}: нет decision_delta (иначе это инвентарь)")
    dd = pre.get("decision_delta") or {}
    for key in ("if_positive", "if_negative"):
        if not dd.get(key):
            errors.append(f"{stage}: decision_delta без {key}")
    if not pre.get("held_out"):
        errors.append(f"{stage}: нет held_out")
    if not isinstance(pre.get("threshold_log_bf"), (int, float)):
        errors.append(f"{stage}: threshold_log_bf не число")
    if pre.get("outcome") not in OUTCOMES:
        errors.append(f"{stage}: outcome вне {sorted(OUTCOMES)}")

    # 3. Lean-опора: каждая ступень обязана назвать, на что она опирается.
    basis = pre.get("lean_basis_discharged") or []
    if not basis:
        errors.append(f"{stage}: нет lean_basis_discharged — опора не названа")
    for name in basis:
        if not _lean_decl_exists(repo, name):
            errors.append(f"{stage}: Lean-декларация {name} не найдена в laws/")

    # 4. Markdown-документ ступени существует (человекочитаемая версия).
    md = repo / PREREG_DIR / f"{stage}.md"
    if not md.exists():
        errors.append(f"{stage}: нет {md}")

    # 5. Хэш сходится: иначе предсказание правили после фиксации.
    want = doc.get("prereg_sha")
    got = canonical_sha(doc)
    if want != got:
        errors.append(f"{stage}: prereg_sha не сходится (в файле {want}, пересчёт {got})")
    return doc, errors


_LEAN_CACHE: dict[pathlib.Path, str] = {}
_LEAN_CACHE_ROOT: pathlib.Path | None = None


def _lean_decl_exists(repo: pathlib.Path, qualified: str) -> bool:
    """Есть ли `theorem`/`lemma`/`def` с таким именем в laws/.

    ПОЧЕМУ проверяем по тексту, а не зовём Lean: сборка одного модуля —
    6,6 ГиБ RSS (docs/TOOLS-REGISTRY.md §5), а задача T-P2-3 обязана
    оставаться дешёвой. Текстовой проверки достаточно, чтобы поймать
    опечатку в имени и ссылку на несуществующую теорему — это её цель.

    ПОЧЕМУ кэш привязан к корню, а не просто `if not _LEAN_CACHE`:
    `selftest()` читает законы из временного дерева. Без сброса кэша при
    смене корня синтетические имена (или их отсутствие) утекали бы в
    проверку настоящего дерева — и чекер либо врал бы, либо падал.
    """
    global _LEAN_CACHE_ROOT
    root = repo.resolve()
    if _LEAN_CACHE_ROOT != root:
        _LEAN_CACHE.clear()
        _LEAN_CACHE_ROOT = root
        for path in (repo / "laws").rglob("*.lean"):
            try:
                _LEAN_CACHE[path] = path.read_text(encoding="utf-8")
            except OSError:
                _LEAN_CACHE[path] = ""
    # Допускаем и полное имя (`Medium.CompartmentDiscrete.capacity_step_error`),
    # и короткое (`capacity_step_error`): предрегистрация должна звать теорему
    # так, как её видно в файле, а не после импорта.
    short = qualified.split(".")[-1]
    for text in _LEAN_CACHE.values():
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("--"):
                continue
            # `@[simp]` и подобные атрибуты стоят на строке выше, объявление — своя строка.
            if not stripped.startswith(("theorem", "lemma", "def", "abbrev", "noncomputable")):
                continue
            # Границы по пробелу обязательны: иначе `capacity_step` найдётся
            # внутри `capacity_step_error` и проверка перестанет различать имена.
            padded = f" {stripped.replace('(', ' (').replace(':', ' :')} "
            if f" {short} " in padded:
                return True
    return False


def collect(repo: pathlib.Path) -> tuple[list[dict[str, Any]], list[str]]:
    docs: list[dict[str, Any]] = []
    errors: list[str] = []
    for stage in STAGES:
        doc, errs = load_stage(repo, stage)
        errors.extend(errs)
        if doc is not None:
            docs.append(doc)
    # Лишние D-QN.json вне списка ступеней — тоже дефект: scoreboard их не покажет.
    known = {f"{s}.json" for s in STAGES}
    extra = sorted(p.name for p in (repo / PREREG_DIR).glob("D-Q*.json") if p.name not in known)
    if extra:
        errors.append(f"предрегистрации вне списка ступеней: {', '.join(extra)}")
    return docs, errors


def _cell(value: Any) -> str:
    """Одна ячейка markdown-таблицы: без переводов строк и без сырых `|`."""
    if value is None:
        return "—"
    text = str(value).replace("|", "\\|").replace("\n", " ").strip()
    return text or "—"


def render_scoreboard(docs: list[dict[str, Any]]) -> str:
    """Markdown-scoreboard §6.3 из предрегистраций.

    ПОЧЕМУ колонки фиксированы списком SCOREBOARD_COLUMNS, а не берутся из
    документов: §6.3 объявляет ровно эти десять. Свободная схема позволила бы
    потом «упростить» таблицу и потерять `held_out` — ворота Q-022.
    """
    lines = [
        "# SCOREBOARD предсказаний — §6.3",
        "",
        "> **Сгенерировано, не редактировать руками.** Источник: `docs/prereg/D-Q4…D-Q9.json`.",
        "> Перегенерация: `python3 tools/prereg_check.py --write`. Проверка свежести: `--check`.",
        "> Формат колонок — дословно §6.3 консолидированного аудита `docs/audit/2026-12-01-consolidated-audit.md`.",
        "",
        "**Зачем этот файл.** Аудит §6.3: «именно этот файл — ответ на „сколько понимания мы получили\"",
        "а не счётчики тестов». Строка = предрегистрация. `outcome` живёт в JSON и меняется `exper`",
        "**после прогона**; сюда он попадает перегенерацией, чтобы нельзя было подкрутить исход в таблице.",
        "",
        "**Ворота (M-02).** Учитываются только предсказания, зафиксированные content-addressed",
        "снапшотом (`prereg_sha`) **до** прогона, с заранее объявленным `threshold_log_bf` и `held_out`.",
        "Постдикция не считается. `void` и `refuted` остаются в знаменателе — они и есть результат.",
        "",
        f"**Ступеней предрегистрировано: {len(docs)}.**",
        "",
        "| " + " | ".join(SCOREBOARD_COLUMNS) + " |",
        "|" + "|".join("---" for _ in SCOREBOARD_COLUMNS) + "|",
    ]
    for doc in docs:
        spec = doc["spec"]
        pre = spec["prereg"]
        dd = pre.get("decision_delta") or {}
        # decision_taken — пока решения нет: прогона не было. Это честная пустота,
        # а не «принято» по умолчанию.
        if pre.get("outcome") == "pending":
            decision_taken = "— (прогона не было)"
        else:
            decision_taken = dd.get("if_positive") if pre.get("outcome") == "fulfilled" else dd.get("if_negative")
        cells = [
            f"`{doc['prereg_sha'][:12]}`",
            pre.get("date_preregistered"),
            f"`{pre.get('question_ref')}` ({pre.get('stage')})",
            str(len(pre.get("competing_explanations") or [])),
            (spec.get("expected_effect") or "")[:160],
            pre.get("threshold_log_bf"),
            pre.get("held_out"),
            pre.get("run_ref"),
            f"`{pre.get('outcome')}`",
            decision_taken,
        ]
        lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")

    # Легенда идёт ПОСЛЕ пустой строки и заголовка «## Легенда»; данные — до неё.
    # Разделитель нужен, чтобы счёт строк-предрегистраций не захватывал легенду,
    # где тоже встречается слово `pending`.
    lines += [
        "",
        "<!-- scoreboard-data-end -->",
        "",
        "## Легенда `outcome`",
        "",
        "| значение | смысл |",
        "|---|---|",
        "| `pending` | предрегистрация зафиксирована, прогона не было |",
        "| `fulfilled` | предсказание сбылось при исправных контролях |",
        "| `refuted` | предсказание не сбылось при исправных контролях — **полноценный результат** |",
        "| `void` | прибор/провенанс не выдержал; в знаменателе остаётся |",
        "| `not_applicable` | механизм в этом классе систем отсутствует; `N/A` **не** считается подтверждением |",
        "",
        "## Что этот scoreboard НЕ показывает",
        "",
        "Число строк — **инвентарь** (INV-10), не достижение. Прогресс — в переходе `pending` ->",
        "`fulfilled`/`refuted`, то есть в M-02. Пока все строки `pending`, M-02 не определена:",
        "знаменатель пуст по существу, а не по ошибке.",
        "",
    ]
    return "\n".join(lines)


def write_scoreboard(repo: pathlib.Path) -> pathlib.Path:
    docs, errors = collect(repo)
    if errors:
        raise SystemExit("предрегистрации с ошибками, scoreboard не пишется:\n  " + "\n  ".join(errors))
    path = repo / SCOREBOARD
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_scoreboard(docs), encoding="utf-8")
    return path


def check(repo: pathlib.Path) -> list[str]:
    docs, errors = collect(repo)
    path = repo / SCOREBOARD
    if not path.exists():
        errors.append(f"нет {path}: scoreboard §6.3 не создан")
        return errors
    want = render_scoreboard(docs)
    got = path.read_text(encoding="utf-8")
    if want != got:
        errors.append(f"{path} отстал от docs/prereg/*.json: перегенерируйте `--write`")
    return errors


def selftest() -> int:
    """Самопроверка чекера на синтетике: ни дерево, ни ручная правка не нужны."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "docs/prereg").mkdir(parents=True)
        (root / "laws/Medium").mkdir(parents=True)
        (root / "laws/Medium/T.lean").write_text(
            "namespace Medium\ntheorem foo (x : ℝ) : x = x := rfl\nend Medium\n", encoding="utf-8"
        )
        long_text = "x" * 40
        spec = {
            "mode": "experiment",
            "hypothesis": long_text,
            "falsification": long_text,
            "controls": {"fires": "f", "silent": "s", "specific": "p"},
            "prereg": {
                "schema": "prereg/v1",
                "stage": "D-Q4",
                "date_preregistered": "2026-12-01",
                "question_ref": "Q-021",
                "competing_explanations": ["a", "b"],
                "discriminating_prediction": long_text,
                "decision_delta": {"if_positive": "p", "if_negative": "n"},
                "threshold_log_bf": 3.0,
                "held_out": "h",
                "outcome": "pending",
                "run_ref": None,
                "lean_basis_discharged": ["Medium.foo"],
            },
        }
        doc = {"stage": "D-Q4", "title": "t", "spec": spec}
        doc["prereg_sha"] = canonical_sha(doc)
        (root / "docs/prereg/D-Q4.json").write_text(json.dumps(doc), encoding="utf-8")
        (root / "docs/prereg/D-Q4.md").write_text("# D-Q4\n", encoding="utf-8")
        for stage in STAGES[1:]:
            d = json.loads(json.dumps(doc))
            d["stage"] = stage
            d["spec"] = json.loads(json.dumps(spec))
            d["spec"]["prereg"]["stage"] = stage
            d["prereg_sha"] = canonical_sha(d)
            (root / "docs/prereg" / f"{stage}.json").write_text(json.dumps(d), encoding="utf-8")
            (root / "docs/prereg" / f"{stage}.md").write_text("# ok\n", encoding="utf-8")

        checks: list[tuple[str, bool]] = []
        path = root / "docs/prereg/D-Q4.json"

        def restore_clean() -> dict[str, Any]:
            """Вернуть D-Q4 в валидное состояние перед каждой проверкой.

            ПОЧЕМУ это функция, а не копипаста. Каждый кейс ниже портит файл
            ПО-СВОЕМУ и обязан быть независим от предыдущего: иначе тест
            «устаревший scoreboard» падает из-за того, что его сломал тест
            «подкрученное предсказание», и настоящая причина потеряна.
            """
            fresh = json.loads(json.dumps(doc))
            fresh["prereg_sha"] = canonical_sha(fresh)
            path.write_text(json.dumps(fresh), encoding="utf-8")
            return fresh

        # 1. Чистое дерево проходит.
        restore_clean()
        write_scoreboard(root)
        checks.append(("чистое дерево: --check молчит", check(root) == []))

        # 2. Подкрученное предсказание после фиксации обязано покраснеть.
        craft = restore_clean()
        craft["spec"]["hypothesis"] = "y" * 40
        path.write_text(json.dumps(craft), encoding="utf-8")
        checks.append(("правка гипотезы без пересчёта SHA краснеет", any("prereg_sha" in e for e in check(root))))

        # 3. Устаревший scoreboard краснеет.
        restore_clean()
        write_scoreboard(root)
        sb = root / SCOREBOARD
        sb.write_text(sb.read_text(encoding="utf-8") + "\nправка руками\n", encoding="utf-8")
        checks.append(("scoreboard, правленный руками, краснеет", any("отстал" in e for e in check(root))))

        # 4. Ссылка на несуществующую теорему краснеет.
        d = restore_clean()
        d["spec"]["prereg"]["lean_basis_discharged"] = ["Medium.nonexistent_theorem"]
        d["prereg_sha"] = canonical_sha(d)
        path.write_text(json.dumps(d), encoding="utf-8")
        checks.append(("несуществующая Lean-декларация краснеет", any("не найдена" in e for e in check(root))))

        # 5. Отсутствие decision_delta краснеет (предрегистрация -> инвентарь).
        d = restore_clean()
        d["spec"]["prereg"]["decision_delta"] = {}
        d["prereg_sha"] = canonical_sha(d)
        path.write_text(json.dumps(d), encoding="utf-8")
        checks.append(("пустой decision_delta краснеет", any("decision_delta" in e for e in check(root))))

        # 6. Нет falsification -> краснеет. Пустой falsification короче minLength,
        #    поэтому ловится ещё и правилом схемы, а не только блоком prereg.
        d = restore_clean()
        d["spec"]["falsification"] = ""
        d["spec"]["prereg"]["discriminating_prediction"] = ""
        d["prereg_sha"] = canonical_sha(d)
        path.write_text(json.dumps(d), encoding="utf-8")
        checks.append(("пустой falsification краснеет", any("falsification" in e for e in check(root))))

        # 7. Выход за список ступеней краснеет (иначе строка исчезнет из scoreboard молча).
        restore_clean()
        (root / "docs/prereg/D-Q99.json").write_text("{}", encoding="utf-8")
        checks.append(("лишний D-Q99.json краснеет", any("вне списка" in e for e in check(root))))
        (root / "docs/prereg/D-Q99.json").unlink()

        bad = [name for name, ok in checks if not ok]
        for name, ok in checks:
            print(f"  {'PASS' if ok else 'FAIL'}  {name}")
        print(f"selftest: {len(checks) - len(bad)}/{len(checks)}")
        return 0 if not bad else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    ap.add_argument("--write", action="store_true", help="сгенерировать docs/agent/PREDICTIONS.md")
    ap.add_argument("--check", action="store_true", help="rc=1 если scoreboard отстал или предрегистрация дефектна")
    ap.add_argument("--selftest", action="store_true", help="самопроверка на синтетике")
    ap.add_argument("--repo", default=None, help="корень репозитория (по умолчанию — родитель tools/)")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    repo = pathlib.Path(args.repo) if args.repo else REPO
    if args.write:
        path = write_scoreboard(repo)
        docs, _ = collect(repo)
        print(f"scoreboard: {path} ({len(docs)} строк)")
        return 0
    if args.check:
        errors = check(repo)
        if errors:
            for e in errors:
                print(f"FAIL: {e}", file=sys.stderr)
            return 1
        docs, _ = collect(repo)
        print(f"OK: {len(docs)} предрегистраций, scoreboard свеж")
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
