#!/usr/bin/env python3
"""checks/task_schema_contract.py — схема task/v1 против требований документов ролей (A5/П4).

## Дефект, который это ловит

Аудит 02.12 (EXPERIMENTER-AUDIT §3, П4) назвал ровно это: `lab/schemas/v1/task.schema.json`
требовал `mode`, `hypothesis`, `controls`, `falsification`, а `DESIGNER.md:49-67` и
`MAIN.md:278,299-304` объявляли обязательными ещё `sham`, `analysis_plan`,
`discriminating_prediction`, `decision_delta`. Два документа ролей говорили
«обязательно», схема — «нет», и **ничто не сверяло эти два утверждения**. Разойтись
они могли в любую сторону: документ мог потребовать поле, которого нет ни в одной
машине, а схема — требовать то, чего не требует ни один документ.

## Правило

Для каждого поля, которое документы ролей объявляют обязательным для
подтверждающего дизайна experiments, обязано быть исполнение, названное в
`lab/schemas/v1/role-required.json`:

    schema    — поле в required схемы task/v1: публикацию без него сервис отвергает
    v2        — поле в required схемы experiment-spec/v2: обязательно для новых дизайнов
    debt      — машины нет, долг записан числом и владельцем (docs/PROBLEMS.md P-036)
    v2+debt   — машина для новых дизайнов есть, для уже опубликованных версий — долг

Чекер сверяет это в шесть сторон и КРАСНЕЕТ на любом расхождении:

    1. документы → контракт:  поле, которое документ требует, обязано быть в контракте;
    2. контракт → документы:  запись контракта, которой документы не требуют, — устарела;
    3. контракт → schema:     enforcement=schema обязан быть в required схемы v1;
    4. контракт → v2:         enforcement=v2 обязан быть в required схемы v2;
    5. контракт → уже машинно: enforcement=debt не может стоять в required (запись устарела);
    6. форма:                 $defs v1 == properties v2 для analysis_plan,
                              discriminating_prediction, decision_delta (одна форма,
                              а не две, которые разойдутся).

## Замер до решения (02.12, HEAD 6f4bf54f, `mode=ro` по lab/state/control.db)

    task_versions всего                       259
      из них mode=experiment                   24   (остальные — knowledge/legacy ingest)
    поле                    есть в spec   непусто   если поставить в required
    hypothesis                   24          24        0 поломок
    falsification                24          24        0
    controls.fires/silent/specific 17         17        7  (уже в required — нарушают 7 версий)
    controls.sham                15          15        9
    expected_effect              24          24        0
    analysis_plan                24          24        0    ← поставлен в required
    axes / parameters            24          24        0
    seeds                        24          22        0    (7 пишут его прозой)
    limitations                  24          24        0
    formula_context               0           0       24
    discriminating_prediction     0           0       24
    decision_delta                0           0       24

Решения по числам, а не по вкусу:

  * `analysis_plan` — В required. Все 24 опубликованные версии уже несут его
    непустым: обязательность стоит 0 поломок и закрывает разрыв документов.
  * `expected_effect`, `axes`, `parameters`, `seeds`, `limitations` — в v2 required
    (в v2 `expected_effect` требуется на уровне `design.arms[]`), в task/v1 остаются
    опциональными по решению аудита §6: старые task/v1 читаются, миграции нет.
  * `controls.sham`, `formula_context` — остаются долгом (см. ниже): в required они
    не поставлены, потому что часть уже опубликованных версий их не несёт.

## Замер решения по P-041 (04.12, HEAD bdd3f9f1, копия живой БД через sqlite3 Backup API)

    task_versions 270; документов task/v1 84; legacy ingest 186; mode=experiment 33
    discriminating_prediction   есть 0   непусто 0   нет 33
    decision_delta              есть 0   непусто 0   нет 33

  Повторный замер того же дня (272 строки, 01:18Z) даёт 86 документов и 35
  mode=experiment: за время работы канон опубликовал ещё две версии без этих полей по
  старой схеме. Отсюда и правило ниже: число таких версий — снимок, а не константа.

  Предпосылка записи P-041 «схема ЗАПРЕЩАЕТ эти два поля» замером не подтверждается:
  в `$defs.spec_experiments` `additionalProperties: true`, и оба имени уже были в
  `properties` (объект 1:1 с experiment-spec/v2). Запрещена была не ФОРМА поля, а
  ОТСУТСТВИЕ обязательности: публикация без них проходила, и долг рос на каждой новой
  версии. Отказ `{"error": 400, "message": "task/v1 validation failed: $.spec: expected
  exactly one matching spec branch, got 0"}`, который видел автор P-041, давало то, что
  при `required`, спрятанном за `oneOf`, нет ветки, которая сходится: `oneOf` глотает
  причину и печатает только число совпавших веток.

  Поэтому закрыт корень, а не счётчик: оба поля поставлены в `required` схемы task/v1
  (публикация отвергается на входе), и каждому дан ВТОРОЙ тип — строка не короче 30
  символов, чтобы честный короткий ответ был допустим там, где численных величин ещё
  нет. Что 30: «n/a» (3), «нет» (3), «не знаю» (7), «пока нет» (8) и ровно тот
  антипаттерн, который документ роли называет инвентарём, а не экспериментом —
  «никакое решение не изменится» (28) — короче 30 и отвергаются, а честная короткая
  фраза вида «Ниже порога — переделываю дизайн.» (33) проходит.

  Цена честности, измеренная, а не предположенная: 35 уже опубликованных
  mode=experiment версий (замер 04.12 01:18Z на копии живой БД, 272 строки) этих полей
  не несут и неизменяемы (append-only + sha256), поэтому после правки они не проходят
  текущую схему. Это не «долг контракта»
  (счётчик 3 упал 34 → 26, потому что поля больше не долг), а отдельный, названный
  класс «версия старше требования» — LATE_REQUIRED_SPEC_LIMIT. Он отделён от P-037
  намеренно: иначе 7 нарушений P-037 (seeds прозой) спрятались бы в числе 33.

## Три границы вместо одной (как в checks/finding_artifacts.py)

    DEBT_LIMIT = 26                  дефектов контракта (секция 3): 24 опубликованные
                                     version без controls.sham/formula_context + 1
                                     документ task-drafts, который считается ещё и
                                     битым документом в секции 4, — так счётчик считал
                                     и раньше. Ровно столько → зелёный гейт, больше →
                                     RED (это НОВЫЙ дефект), меньше → напоминание
                                     опустить границу. Число измерено на 04.12;
                                     поднято быть не может.
    SPEC_DEBT_LIMIT = 7              версий, чей spec не проходит $defs.spec_experiments
                                     по ДРУГИМ полям (seeds прозой, controls без fires)
                                     — класс и владелец P-037.
    LATE_REQUIRED_SPEC_LIMIT = 28    версий, чей spec перестал проходить схему ровно
                                     потому, что они старше требования P-041: после
                                     исключения discriminating_prediction и
                                     decision_delta из required такой spec проходит.
                                     Отдельное число, отдельный владелец (P-041),
                                     только вниз: переиздание с
                                     supersedes_version уменьшает его.
    --strict                         любой дефект → RED: режим, в который переходят,
                                     когда долг закрыт. Молчаливый `return 0` отвергнут:
                                     это болезнь T1.
    rc=3                             измерить нечем (нет БД): это НЕ зелёно. «Не смог
                                     измерить» и «измерил, всё хорошо» — разные
                                     утверждения, и первое не имеет права выглядеть
                                     как второе.

## Что здесь НЕ проверяется

  * 186 из 259 payload в БД — legacy ingest (`schema != task/v1`, без `spec`); аудит §6
    оставляет их читаемыми. Они считаются и печатаются числом, но не дефектом.
  * валидность полного документа task/v1 в БД (32 из 73 не проходят по `base_commit`,
    `note`, `seeds`) — это P-037, отдельный класс; здесь печатается числом, краснеет
    только валидность документов в `task-drafts/`, где дизайнер ещё может её исправить.
  * публикация/сервис не трогаются: проверка только читает (`mode=ro` по БД).
  * строка вместо объекта в discriminating_prediction/decision_delta проверяется
    ТОЛЬКО по длине (>= 30). Численной машины для строки нет: `separation >=
    threshold > 0` умеет проверять только объектная форма (lab/validators/
    experiment_spec_check.py, experiment-spec/v2). То есть строка от 30 символов
    отсекает «n/a» и «никакое решение не изменится», но не отличает честный
    короткий ответ от хорошо написанной отписки. Это цена того, что честная фраза
    допустима; для новых дизайнов v2 остаётся строже.
  * фрагменты task-drafts (`spec` без `schema=task/v1`) по спеке не проверяются —
    как и раньше; документ-черновик проверяется целиком (секция 4) и там отсутствие
    обязательного поля краснеет сразу, до публикации.

## Использование

    python3 checks/task_schema_contract.py             # warn: контракт + замер, rc=0 при долге
    python3 checks/task_schema_contract.py --strict    # любой дефект → rc=1
    python3 checks/task_schema_contract.py --measure   # только таблица замера
    python3 checks/task_schema_contract.py --list      # перечислить дефекты
    python3 checks/task_schema_contract.py --json      # машинный вывод
    python3 checks/task_schema_contract.py --selftest  # фикстуры в памяти, дерево не читается
    python3 checks/task_schema_contract.py --db /tmp/x.db --drafts /tmp/drafts \
            --schema /tmp/task.schema.json --contract /tmp/role-required.json   # planted defect
    # rc=3 (TASK_SCHEMA_UNMEASURED): БД нет — измерить нечем, это не «зелено»
"""

from __future__ import annotations

import argparse
import copy
import json
import pathlib
import re
import sqlite3
import sys
import tempfile
from typing import Any, Iterable

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHEMA_V1 = ROOT / "lab" / "schemas" / "v1" / "task.schema.json"
COMMON_V1 = ROOT / "lab" / "schemas" / "v1" / "common.schema.json"
SCHEMA_V2 = ROOT / "lab" / "schemas" / "v2" / "experiment-spec.schema.json"
CONTRACT = ROOT / "lab" / "schemas" / "v1" / "role-required.json"
DB_DEFAULT = ROOT / "lab" / "state" / "control.db"
DRAFTS_DEFAULT = ROOT / "task-drafts"

#: Измеренный долг: 24 опубликованные mode=experiment версии без одного из полей
#: {controls.sham, formula_context} + 1 документ task-drafts (он же — битый документ
#: в секции 4; счётчик складывает обе секции, так было и раньше).
#: Ровно DEBT_LIMIT → зелёный гейт; больше → RED; меньше → напоминание опустить.
#: Запись долга: docs/PROBLEMS.md P-036.
#:
#: 04.12 перебазировано по замеру на HEAD bdd3f9f1 (копия живой БД): дефектов 26,
#: до этой правки их было 34 при границе 26 — гейт был красный. Почему прежнее
#: число 26 было плохой границей: она ограничивала величину, которая росла ПО
#: УСТРОЙСТВУ — discriminating_prediction и decision_delta не были обязательны при
#: публикации, поэтому каждая новая mode=experiment версия добавляла дефект, и
#: границу приходилось поднимать (25 → 26 на P-080), описывая рост, который можно
#: было не допустить. После правки эти два поля в required схемы, рост закрыт на
#: входе (публикация без них отвергается), и в этой границе их больше нет.
#: Число может только падать.
DEBT_LIMIT = 26  # 04.12: замер 26 при 26 — не рост, а новое устройство счёта.

#: Другой класс: 7 версий не проходят $defs.spec_experiments по полям, которые
#: УЖЕ в required (seeds прозой; controls без fires). Долг P-037, свой владелец.
SPEC_DEBT_LIMIT = 7

#: Поля, которые поставлены в required схемы task/v1 04.12 (P-041). Версии,
#: опубликованные раньше, их не несут и неизменяемы, поэтому текущая схема их
#: отвергает — но ровно и только из-за этих двух имён. Такой spec отделяется от
#: нарушений P-037: класс «версия старше требования», свой владелец и своё число.
LATE_REQUIRED_FIELDS = ("discriminating_prediction", "decision_delta")

#: Замеры 04.12, оба на копии живой БД через sqlite3 Backup API (mode=ro):
#:   строк 270 (01:00Z): невалидных 33, из них 26 — ровно из-за LATE_REQUIRED_FIELDS,
#:                       7 — P-037;
#:   строк 272 (01:18Z): невалидных 35, из них 28 — LATE_REQUIRED_FIELDS, 7 — P-037.
#: Разница не в счёте: канон опубликовал EXP-2026-4119 и EXP-2026-4120 по старой схеме,
#: пока эта ветка писалась. Поэтому число здесь — СНИМОК растущего счётчика, и оно
#: может только падать: как только схема с этим требованием станет каноном, публикация
#: без полей отвергается сервисом, и рост возможен лишь в обход (прямая запись в БД) —
#: такой обход краснит гейт, потому что он выходит за снимок.
LATE_REQUIRED_SPEC_LIMIT = 28

MARK_OK = "TASK_SCHEMA_OK"
MARK_WARN = "TASK_SCHEMA_WARN"
MARK_RED = "TASK_SCHEMA_RED"
MARK_UNMEASURED = "TASK_SCHEMA_UNMEASURED"

TOKEN = re.compile(r"`([^`]+)`")
#: имя поля: нижний регистр и подчёркивания. Цифры запрещены намеренно:
#: `sham600` и `EXP-…-4101` в документах — примеры значений и id, а не имена.
FIELD_SHAPE = re.compile(r"^(?:controls\.)?[a-z][a-z_]*$")


# --------------------------------------------------------------------------- io


def load_json(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _validators(schema: dict, common: dict, drop_required: tuple[str, ...] = ()):
    """(валидатор полного документа, валидатор spec_experiments) Draft2020-12.

    jsonschema 4.19 умеет $ref на common.schema.json только через registry;
    раздел $defs отдельно не валидируется (в нём абсолютные ссылки #/$defs/...),
    поэтому для spec собирается корень-обёртка с теми же $defs.

    `drop_required` убирает имена из required `$defs.spec_experiments` в КОПИИ
    $defs. Это нужно, чтобы отличить «версия не проходит схему вообще» (P-037)
    от «версия старше требования P-041»: если spec проходит схему без этих имён
    и только на них падает с ними — причина ровно в них. Схема на диске при этом
    не меняется: инструмент читает её, а не правит.
    """
    from jsonschema import Draft202012Validator
    from referencing import Registry, Resource
    from referencing.jsonschema import DRAFT202012

    schema, common = _absolutize(schema), _absolutize(common)
    resources = [(d.get("$id", ""), Resource.from_contents(d, default_specification=DRAFT202012))
                 for d in (schema, common) if d.get("$id")]
    full = Draft202012Validator(schema, registry=Registry().with_resources(resources))

    defs = copy.deepcopy(schema.get("$defs", {}))
    spec_def = defs.get("spec_experiments")
    if drop_required and isinstance(spec_def, dict):
        spec_def["required"] = [n for n in spec_def.get("required", [])
                                if n not in drop_required]

    # База обёртки — URI в каталоге схем, не `urn:`: иначе $ref "common.schema.json"
    # из скопированных $defs резолвится относительно urn и не находится.
    wrapper_id = (ROOT / "lab" / "schemas" / "v1" / "_spec_wrapper.json").resolve().as_uri()
    wrapper = {"$schema": schema.get("$schema", "https://json-schema.org/draft/2020-12/schema"),
               "$id": wrapper_id,
               "$defs": defs,
               "$ref": "#/$defs/spec_experiments"}
    spec = Draft202012Validator(wrapper, registry=Registry().with_resources(
        [(wrapper_id, Resource.from_contents(wrapper, default_specification=DRAFT202012))] + resources))
    return full, spec


def _absolutize(schema: dict) -> dict:
    """Копия схемы с `$id`, приведённым к абсолютному file-URI.

    `referencing` >= 0.30 не строит базу из относительного `$id`: со схемой, у которой
    `$id` = "lab/schemas/v1/task.schema.json", ссылка `common.schema.json#/$defs/sha256`
    даёт `Unresolvable` и трейсбек, то есть прибор краснеет без единой правки кода —
    вердикт зависел от версии библиотеки, а не от дерева (P-079). С абсолютным file-URI
    ссылка резолвится рядом со схемой, как и задумано в файлах.
    """
    ident = schema.get("$id", "")
    if not ident or "://" in ident:
        return schema
    path = ROOT / ident
    if not path.exists():
        return schema
    out = copy.deepcopy(schema)
    out["$id"] = path.resolve().as_uri()
    return out


def is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, dict, set)):
        return len(value) == 0
    return False


def field_state(spec: dict, name: str) -> tuple[bool, bool]:
    """(есть, непусто) для поля, возможно вложенного через точку."""
    if "." in name:
        head, tail = name.split(".", 1)
        parent = spec.get(head)
        if not isinstance(parent, dict) or tail not in parent:
            return False, False
        return True, not is_empty(parent[tail])
    if name not in spec:
        return False, False
    return True, not is_empty(spec.get(name))


# ------------------------------------------------------------------ документы

def region_text(root: pathlib.Path, decl: dict) -> tuple[str, str]:
    """(текст региона, ошибка). Якорь обязан встречаться РОВНО один раз.

    Документ, из которого требование нельзя прочитать (якорь переехал или
    размножился), — это дефект, а не «требований нет»: тишина парсера не должна
    выглядеть как согласие документов.
    """
    path = root / decl["path"]
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return "", f"{decl['path']}: не читается ({exc})"

    anchor = decl["anchor"]
    hits = [i for i, line in enumerate(lines) if anchor in line]
    if len(hits) != 1:
        return "", (f"{decl['path']}: якорь «{anchor}» найден {len(hits)} раз "
                    f"(ожидался 1) — требование документа не читается")

    index = hits[0]
    kind = decl.get("kind", "paragraph")
    if kind == "row":
        return lines[index], ""
    if kind == "table":
        chunk = []
        for line in lines[index:]:
            if not line.lstrip().startswith("|"):
                break
            chunk.append(line)
        return "\n".join(chunk), ""
    chunk = []
    for line in lines[index:]:
        if not line.strip():
            break
        chunk.append(line)
    return "\n".join(chunk), ""


def canonical_fields(text: str, vocabulary: dict) -> tuple[set[str], list[str]]:
    """(поля, нераспознанные имена) из бэктик-имён региона."""
    fields: set[str] = set()
    unknown: list[str] = []
    for raw in TOKEN.findall(text):
        token = raw.strip()
        if not FIELD_SHAPE.match(token):
            continue  # пути, id, «no_unseeded_random: true», Q-NNN — не имена полей
        if token in vocabulary:
            mapped = vocabulary[token]
            if mapped:
                fields.add(mapped)
            continue
        # имя поля, которого нет в словаре: это либо новое требование документа,
        # либо слово из прозы в бэктиках. Разбирает человек — печатаем числом.
        unknown.append(token)
    return fields, unknown


def doc_fields(root: pathlib.Path, contract: dict) -> tuple[set[str], list[str], list[str]]:
    fields: set[str] = set()
    errors: list[str] = []
    unknown: list[str] = []
    vocabulary = contract.get("vocabulary", {})
    for decl in contract.get("declared_in", []):
        text, err = region_text(root, decl)
        if err:
            errors.append(err)
            continue
        got, strange = canonical_fields(text, vocabulary)
        fields |= got
        unknown += [f"{decl['path']}: {name}" for name in strange]
    return fields, errors, unknown


# ------------------------------------------------------------------- контракт

def required_names(node: Any, prefix: str = "") -> dict[str, list[str]]:
    """Имя поля → где оно в required (по всем уровням узла схемы)."""
    found: dict[str, list[str]] = {}
    if isinstance(node, dict):
        for name in node.get("required", []) or []:
            found.setdefault(name, []).append(prefix or "$")
        for key, value in node.items():
            if key in ("properties", "$defs"):
                for name, child in (value or {}).items():
                    child_prefix = f"{prefix}.{key}.{name}" if prefix else f"{key}.{name}"
                    for k, v in required_names(child, child_prefix).items():
                        found.setdefault(k, []).extend(v)
            elif key in ("items", "additionalProperties", "oneOf", "anyOf", "allOf"):
                if isinstance(value, dict):
                    for k, v in required_names(value, f"{prefix}.{key}").items():
                        found.setdefault(k, []).extend(v)
                elif isinstance(value, list):
                    for i, item in enumerate(value):
                        for k, v in required_names(item, f"{prefix}.{key}[{i}]").items():
                            found.setdefault(k, []).extend(v)
    return found


def v1_required(schema: dict) -> set[str]:
    spec = schema.get("$defs", {}).get("spec_experiments", {})
    names = set(spec.get("required", []))
    controls = (spec.get("properties", {}).get("controls") or {}).get("required", [])
    names |= {f"controls.{c}" for c in controls}
    return names


def strip_descriptions(node: Any) -> Any:
    if isinstance(node, dict):
        return {k: strip_descriptions(v) for k, v in node.items() if k != "description"}
    if isinstance(node, list):
        return [strip_descriptions(v) for v in node]
    return node


def shape_at(node: Any, path: str) -> Any:
    current = node
    for part in [p for p in path.split("/") if p]:
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list):
            current = current[int(part)]
        else:
            return None
    return current


def contract_discrepancies(schema: dict, v2: dict, contract: dict,
                           documented: set[str], parse_errors: list[str]) -> tuple[list[str], list[str]]:
    """(расхождения, к сведению). Каждое расхождение — красное."""
    bad: list[str] = list(parse_errors)
    info: list[str] = []

    fields = contract.get("fields", {})
    need_v1 = v1_required(schema)
    # required_names отдаёт листовые имена с путями; для «controls.sham» в v2
    # требуется лист «sham» (design.controls.required), для «decision_delta» —
    # корневое required. Поэтому сверяем лист, а путь печатаем в объяснении.
    need_v2 = required_names(v2)

    for name in sorted(documented - set(fields)):
        where = "в required схемы task/v1" if name in need_v1 else "ни в required task/v1"
        bad.append(f"документы ролей требуют `{name}`, а контракта на него нет: "
                   f"ни в role-required.json, ни ({where}) — требование в прозе без машины")

    for name, entry in sorted(fields.items()):
        parts = set(str(entry.get("enforcement", "")).split("+"))
        if name not in documented:
            bad.append(f"role-required.json объявляет `{name}`, но ни один документ роли "
                       f"этого не требует — запись устарела (правь документ или контракт)")
        if "schema" in parts and name not in need_v1:
            bad.append(f"`{name}`: enforcement=schema, но в required схемы task/v1 его нет")
        leaf = name.split(".")[-1]
        if "v2" in parts and leaf not in need_v2:
            bad.append(f"`{name}`: enforcement=v2, но в required схемы experiment-spec/v2 его нет")
        if "debt" in parts and name in need_v1:
            bad.append(f"`{name}`: enforcement=debt, но он УЖЕ в required схемы — "
                       f"долг закрыт, запись долга устарела (P-036)")
        if not parts & {"schema", "v2", "debt"}:
            bad.append(f"`{name}`: enforcement={entry.get('enforcement')!r} — неизвестное значение")

    for name, paths in (contract.get("shape_parity") or {}).items():
        # Стороны несимметричны: в v1 форма может лежать под oneOf (строка|объект),
        # в v2 — прямо в property. Поэтому путь задаётся для каждой стороны.
        if isinstance(paths, str):
            paths = {"v1": paths, "v2": paths}
        left = shape_at(schema.get("$defs", {}).get(name), paths.get("v1", ""))
        right = shape_at((v2.get("properties") or {}).get(name), paths.get("v2", ""))
        if left is None or right is None:
            bad.append(f"форма `{name}`: нет в {'$defs v1' if left is None else 'properties v2'} — сравнивать нечего")
        elif strip_descriptions(left) != strip_descriptions(right):
            bad.append(f"форма `{name}` разошлась: $defs v1 ≠ properties v2 "
                       f"(одна форма обязана быть одна)")

    # mode — конверт, `controls` — группа (её листья controls.* сверяются отдельно):
    # это не поля дизайна, и «документы их не называют» — не расхождение.
    for name in sorted(need_v1 - documented - set(fields) - {"mode", "controls"}):
        info.append(f"`{name}`: в required схемы есть, документы ролей его не называют "
                    f"(схема строже документов — это не дефект)")
    return bad, info


# --------------------------------------------------------------------- данные

def db_documents(db_path: pathlib.Path) -> tuple[list[dict], str, bool]:
    """Опубликованные task_version. Только чтение: mode=ro, файл не открывается на запись.

    Три состояния, и они не равны друг другу:
      * файла нет — это СОСТОЯНИЕ (lab/state/ в git не лежит, в свежем worktree его
        законно нет): печатаем примечание, зелёный;
      * файл есть и читается — измеряем;
      * файл есть, но таблицы/схемы нет — это ПОЛОМКА, а не долг: иначе удаление
        строк из control.db зеленело бы гейт (fail-open, болезнь gate_wiring).
    """
    if not db_path.exists():
        return [], (f"БД нет: {db_path} — измерение по опубликованным версиям недоступно "
                    f"(это состояние, а не дефект: lab/state/ в git не лежит)"), False
    try:
        uri = "file:%s?mode=ro" % db_path
        con = sqlite3.connect(uri, uri=True)
    except sqlite3.Error as exc:
        return [], f"БД есть, но не открывается только-на-чтение: {exc}", True
    try:
        rows = con.execute(
            "SELECT task_id, version, payload_json FROM task_versions ORDER BY task_id, version"
        ).fetchall()
    except sqlite3.Error as exc:
        return [], f"БД есть, но task_versions не читается: {exc}", True
    finally:
        con.close()

    docs: list[dict] = []
    for task_id, version, payload in rows:
        try:
            doc = json.loads(payload)
        except ValueError:
            continue
        docs.append({"id": task_id, "version": version, "doc": doc,
                     "source": "db", "diagram": doc.get("schema") == "task/v1"})
    return docs, "", False


def draft_documents(drafts_dir: pathlib.Path) -> tuple[list[dict], str]:
    if not drafts_dir.is_dir():
        return [], f"нет каталога {drafts_dir} — черновики не проверены"
    docs: list[dict] = []
    for path in sorted(drafts_dir.glob("*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            docs.append({"id": path.name, "version": None, "doc": {}, "source": "draft",
                         "diagram": False, "error": f"{path.name}: не JSON ({exc})"})
            continue
        docs.append({"id": path.name, "version": None, "doc": doc, "source": "draft",
                     "diagram": doc.get("schema") == "task/v1"})
    return docs, ""


def experiment_items(docs: Iterable[dict]) -> list[dict]:
    out = []
    for item in docs:
        spec = item["doc"].get("spec")
        if isinstance(spec, dict) and spec.get("mode") == "experiment":
            item = dict(item)
            item["spec"] = spec
            out.append(item)
    return out


def measure(docs: list[dict], names: list[str]) -> dict:
    """Замер по опубликованным документам task/v1 (legacy ingest в счёт не идёт)."""
    rows = []
    db_rows = [d for d in docs if d["source"] == "db"]
    documents = [d for d in docs if d.get("diagram")]
    experiments = experiment_items(documents)
    for name in names:
        have = nonempty = 0
        for item in experiments:
            present, filled = field_state(item["spec"], name)
            if present:
                have += 1
            if filled:
                nonempty += 1
        rows.append({"field": name, "have": have, "nonempty": nonempty,
                     "missing": len(experiments) - have,
                     "breaks_if_required": len(experiments) - nonempty})
    return {"rows": rows, "db_rows": len(db_rows), "documents": len(documents),
            "experiments": len(experiments)}


def contract_defects(docs: list[dict], contract: dict) -> list[dict]:
    debt = [name for name, entry in contract.get("fields", {}).items()
            if "debt" in str(entry.get("enforcement", "")).split("+")]
    out = []
    for item in experiment_items(docs):
        missing = [name for name in debt if not field_state(item["spec"], name)[1]]
        if missing:
            out.append({"id": item["id"], "version": item["version"],
                        "source": item["source"], "missing": sorted(missing)})
    return out


def spec_violations(docs: list[dict], schema: dict, common: dict) -> list[dict]:
    """Версии, чей spec не проходит $defs.spec_experiments, с причиной.

    `late=True` — spec проходит ту же схему, если убрать из required имена
    LATE_REQUIRED_FIELDS: значит, причина ровно в них, то есть версия старше
    требования P-041. Иначе — это класс P-037 (spec сломан по своей сути:
    seeds прозой, controls без fires), и он считается отдельным числом.
    Классификация fail-closed: если spec не проходит и БЕЗ этих имён, он
    попадает в `late=False`, то есть в строгий счётчик.
    """
    _, spec_validator = _validators(schema, common)
    _, late_validator = _validators(schema, common, drop_required=LATE_REQUIRED_FIELDS)
    bad = []
    for item in experiment_items(docs):
        errors = list(spec_validator.iter_errors(item["spec"]))
        if not errors:
            continue
        late = not list(late_validator.iter_errors(item["spec"]))
        bad.append({"id": item["id"], "version": item["version"], "late": late,
                    "error": errors[0].message[:120]})
    return bad


def document_violations(docs: list[dict], schema: dict, common: dict) -> list[dict]:
    """Полный документ task/v1 из task-drafts против Draft2020-12 схемы."""
    full, _ = _validators(schema, common)
    bad = []
    for item in docs:
        if item["source"] != "draft" or not item.get("diagram"):
            continue  # фрагмент (без schema=task/v1) — не документ, а кусок; считается отдельно
        if item.get("error"):
            bad.append({"id": item["id"], "error": item["error"]})
            continue
        errors = list(full.iter_errors(item["doc"]))
        if errors:
            bad.append({"id": item["id"], "error": errors[0].message[:120]})
    return bad


def legacy_count(docs: list[dict]) -> int:
    return sum(1 for d in docs if d["source"] == "db" and not d.get("diagram"))


def draft_fragments(docs: list[dict]) -> int:
    return sum(1 for d in docs if d["source"] == "draft" and not d.get("diagram"))


# --------------------------------------------------------------------- отчёт

def report(root: pathlib.Path, schema_path: pathlib.Path, contract_path: pathlib.Path,
           db_path: pathlib.Path, drafts_dir: pathlib.Path,
           v2_path: pathlib.Path | None = None) -> dict:
    result: dict[str, Any] = {"discrepancies": [], "info": [], "unknown": [], "notes": [],
                              "broken": [], "contract_defects": [], "spec_violations": [],
                              "document_violations": [], "measure": None}
    try:
        schema = load_json(schema_path)
        contract = load_json(contract_path)
        common = load_json(root / "lab" / "schemas" / "v1" / "common.schema.json")
        v2 = load_json(v2_path or (root / "lab" / "schemas" / "v2" / "experiment-spec.schema.json"))
    except (OSError, ValueError) as exc:
        result["fatal"] = f"не читается схема/контракт: {exc}"
        return result

    documented, parse_errors, unknown = doc_fields(root, contract)
    bad, info = contract_discrepancies(schema, v2, contract, documented, parse_errors)
    result["discrepancies"] = bad
    result["info"] = info
    result["unknown"] = unknown
    result["documented"] = sorted(documented)

    docs, db_note, db_broken = db_documents(db_path)
    drafts, drafts_note = draft_documents(drafts_dir)
    # «Измерил» — это «БД была и открылась». Пустой файл и нечитаемая таблица уже
    # попали в broken (rc=1), а отсутствие файла означает «измерить нечем» (rc=3):
    # три состояния базы не равны друг другу, см. db_documents.
    result["measured"] = db_path.exists() and not db_broken
    if db_broken:
        result["broken"] = [db_note]
    elif db_note:
        result["notes"].append(db_note)
    if drafts_note:
        result["notes"].append(drafts_note)
    every = docs + drafts

    names = sorted(contract.get("fields", {}))
    result["measure"] = measure(docs, names)
    result["legacy"] = legacy_count(docs)
    result["draft_fragments"] = draft_fragments(drafts)
    result["contract_defects"] = contract_defects(every, contract)
    result["spec_violations"] = spec_violations(docs, schema, common)
    result["document_violations"] = document_violations(drafts, schema, common)
    result["draft_documents"] = sum(1 for d in drafts if d.get("diagram"))
    return result


def spec_debt_split(violations: list[dict]) -> tuple[int, int]:
    """(версии старше требования P-041, прочие нарушения спека = P-037)."""
    late = sum(1 for v in violations if v.get("late"))
    return late, len(violations) - late


def verdict(result: dict, strict: bool) -> tuple[int, str]:
    if result.get("fatal"):
        return 2, "FATAL"
    if result.get("broken"):
        return 1, "поломка входа: " + "; ".join(result["broken"])[:160]
    if result["discrepancies"]:
        return 1, "контракт схемы с документами разошёлся"
    if not result.get("measured", True):
        # Не смог измерить — это НЕ «измерил, всё хорошо». Отдельный код, чтобы
        # гейт не мог покрасить отсутствие БД в зелёный (fail-closed на входе).
        return 3, ("измерить нечем: БД опубликованных версий нет — контракт сверен, "
                   "фактический долг НЕ измерен, зелёного вердикта нет")
    defects = len(result["contract_defects"]) + len(result["document_violations"])
    late, other = spec_debt_split(result["spec_violations"])
    if strict and (defects or late or other):
        return 1, f"strict: любой дефект красный ({defects} контракта, {other} спека P-037, {late} старше P-041)"
    if defects > DEBT_LIMIT:
        return 1, f"рост долга: {defects} > DEBT_LIMIT {DEBT_LIMIT} (это новый дефект)"
    if other > SPEC_DEBT_LIMIT:
        return 1, f"рост долга спека (P-037): {other} > SPEC_DEBT_LIMIT {SPEC_DEBT_LIMIT}"
    if late > LATE_REQUIRED_SPEC_LIMIT:
        return 1, (f"рост числа версий старше требования P-041: {late} > "
                   f"LATE_REQUIRED_SPEC_LIMIT {LATE_REQUIRED_SPEC_LIMIT} — новая "
                   f"mode=experiment версия без discriminating_prediction/decision_delta?")
    return 0, "в границах записанного долга"


def render(result: dict, status: str, code: int, verbose: bool) -> str:
    out = []
    add = out.append
    add("TASK_SCHEMA_CONTRACT — схема task/v1 против требований документов ролей (A5/П4)")
    add("")
    add("== 1. Контракт: что документы требуют и чем это исполняется ==")
    add("  документы ролей называют полями: %d" % len(result.get("documented") or []))
    report_contract = result.get("_contract_fields") or {}
    for name in result.get("documented") or []:
        enforcement = report_contract.get(name, {}).get("enforcement", "НЕТ КОНТРАКТА")
        add("    %-28s → %s" % (name, enforcement))
    add("  расхождений схемы с документами: %d" % len(result["discrepancies"]))
    for line in result["discrepancies"]:
        add("    РАСХОЖДЕНИЕ: %s" % line)
    for line in result["info"]:
        add("    к сведению: %s" % line)
    for line in result["unknown"]:
        add("    имя в бэкетиках, которого нет в словаре контракта: %s" % line)
    for line in result.get("broken") or []:
        add("    ПОЛОМКА: %s" % line)
    for note in result["notes"]:
        add("    примечание: %s" % note)

    add("")
    add("== 2. Замер по опубликованным task_version (БД, mode=ro) ==")
    m = result.get("measure") or {"rows": [], "db_rows": 0, "documents": 0, "experiments": 0}
    add("  строк task_versions: %d; документов task/v1: %d; legacy ingest (не task/v1): %d;"
        % (m["db_rows"], m["documents"], result.get("legacy", 0)))
    add("  из документов mode=experiment: %d" % m["experiments"])
    if not result.get("measured", True):
        add("  ЗАМЕР НЕВОЗМОЖЕН: нет БД опубликованных версий — фактический долг не измерен.")
        add("  Это не «зелено»: rc=3 (%s), а не 0. Сверка контракта выше от БД не зависит."
            % MARK_UNMEASURED)
    if not m["experiments"]:
        add("  замер пуст: нет ни одной mode=experiment версии — проверять нечего (см. примечания)")
    else:
        add("  | %-28s | есть | непусто | нет | если поставить в required |" % "поле")
        add("  |%-30s|------|---------|-----|---------------------------|" % ("-" * 30))
        required_set = set(result.get("_required_v1") or [])
        for row in m["rows"]:
            add("  | %-28s | %4d | %7d | %3d | %+25d |"
                % (row["field"], row["have"], row["nonempty"], row["missing"], row["breaks_if_required"]))
        add("  в required схемы сейчас: %s" % (", ".join(sorted(required_set)) or "—"))

    add("")
    add("== 3. Дефекты контракта (долг P-036) ==")
    # Число здесь — то же, которое сравнивает verdict: контракт + битые документы
    # из task-drafts. Раньше печаталось только первое, и при нуле битых документов
    # это совпадало; после P-041 документ-черновик без двух полей стал битым, и
    # печать «25 при границе 26» рядом с вердиктом по 26 вводила бы в заблуждение.
    defects = len(result["contract_defects"]) + len(result["document_violations"])
    add("  дефектов контракта: %d (в том числе битых документов task-drafts: %d), "
        "граница DEBT_LIMIT=%d"
        % (defects, len(result["document_violations"]), DEBT_LIMIT))
    if defects < DEBT_LIMIT:
        add("    ВНИМАНИЕ: долг меньше границы — опусти DEBT_LIMIT до %d, иначе следующий "
            "дефект спрячется за старым числом" % defects)
    if verbose:
        for item in result["contract_defects"]:
            add("    %s%s (%s): нет %s"
                % (item["id"], "" if item["version"] is None else " v%s" % item["version"],
                   item["source"], ", ".join(item["missing"])))
    add("")
    add("== 4. task-drafts: валидация по Draft2020-12 ==")
    add("  документов (schema=task/v1): %d; фрагментов (не документ): %d; битых документов: %d"
        % (result.get("draft_documents", 0), result.get("draft_fragments", 0),
           len(result["document_violations"])))
    for item in result["document_violations"]:
        add("    БИТЫЙ ДОКУМЕНТ %s: %s" % (item["id"], item["error"]))
    add("")
    add("== 5. Спец-валидация $defs.spec_experiments (схема применяется) ==")
    late, other = spec_debt_split(result["spec_violations"])
    add("  невалидных версий всего: %d" % (late + other))
    add("    старше требования P-041 (нет discriminating_prediction/decision_delta): "
        "%d, граница LATE_REQUIRED_SPEC_LIMIT=%d" % (late, LATE_REQUIRED_SPEC_LIMIT))
    add("    прочие нарушения схемы (P-037: seeds прозой, controls без fires): "
        "%d, граница SPEC_DEBT_LIMIT=%d" % (other, SPEC_DEBT_LIMIT))
    if late < LATE_REQUIRED_SPEC_LIMIT:
        add("    ВНИМАНИЕ: версий старше требования меньше границы — опусти "
            "LATE_REQUIRED_SPEC_LIMIT до %d" % late)
    if other < SPEC_DEBT_LIMIT:
        add("    ВНИМАНИЕ: долг спека меньше границы — опусти SPEC_DEBT_LIMIT до %d" % other)
    if verbose:
        for item in result["spec_violations"]:
            add("    %s v%s%s: %s"
                % (item["id"], item["version"],
                   "" if item.get("late") else " [P-037]", item["error"]))
    add("")
    add("ИТОГ: rc=%d — %s" % (code, status))
    marker = {0: MARK_OK, 1: MARK_RED, 3: MARK_UNMEASURED}.get(code, MARK_WARN)
    add(marker)
    return "\n".join(out)


# ------------------------------------------------------------------ selftest

def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print("  FAIL %s" % desc)

    contract = {
        "vocabulary": {"hypothesis": "hypothesis", "sham": "controls.sham", "controls": None,
                       "separation": None, "analysis_plan": "analysis_plan",
                       "decision_delta": "decision_delta"},
        "declared_in": [],
        "fields": {
            "hypothesis": {"enforcement": "schema"},
            "controls.sham": {"enforcement": "v2+debt"},
            "analysis_plan": {"enforcement": "schema"},
            "decision_delta": {"enforcement": "v2+debt"},
        },
        "shape_parity": {"decision_delta": ""},
    }
    schema = {"$defs": {
        "spec_experiments": {
            "required": ["mode", "hypothesis", "falsification", "analysis_plan"],
            "properties": {"controls": {"required": ["fires", "silent", "specific"]}}},
        "decision_delta": {"type": "object", "required": ["passed", "failed"]}}}
    # v2 требует decision_delta КОРНЕВЫМ required, а controls.sham — в design.controls
    v2 = {"required": ["decision_delta"],
          "properties": {
              "decision_delta": {"type": "object", "required": ["passed", "failed"]},
              "design": {"required": ["controls"], "properties": {
                  "controls": {"required": ["fires", "silent", "specific", "sham"]}}}}}
    v2_required = required_names(v2)
    case("required_names видит вложенное required", "passed" in v2_required)
    case("v1_required склеивает controls.*", v1_required(schema) ==
         {"mode", "hypothesis", "falsification", "analysis_plan",
          "controls.fires", "controls.silent", "controls.specific"})

    # 1. чистый контракт
    d, _ = contract_discrepancies(schema, v2, contract,
                                  {"hypothesis", "controls.sham", "analysis_plan"}, [])
    case("чистый контракт не даёт расхождений (decision_delta в документы не попал)", len(d) == 1
         and "decision_delta" in d[0])

    # 2. документ требует поле, которого нет в контракте → RED
    vocab = dict(contract["vocabulary"], threshold=None, passed=None)
    got, strange = canonical_fields("`separation`, `threshold`, `passed`, `sham`, `controls`", vocab)
    case("подформа и группа (separation/threshold/controls → null) не становятся требованиями",
         got == {"controls.sham"} and strange == [])
    d, _ = contract_discrepancies(schema, v2, contract,
                                  {"hypothesis", "controls.sham", "analysis_plan", "decision_delta"}, [])
    case("полный контракт без расхождений", d == [])

    d, _ = contract_discrepancies(schema, v2, contract,
                                  {"hypothesis", "controls.sham", "analysis_plan",
                                   "decision_delta", "formula_context"}, [])
    case("требование документа без контракта красит", any("formula_context" in x for x in d))

    # 3. enforcement=schema, а required не содержит → RED
    broken = json.loads(json.dumps(contract))
    broken["fields"]["analysis_plan"] = {"enforcement": "schema"}
    schema_no_ap = json.loads(json.dumps(schema))
    schema_no_ap["$defs"]["spec_experiments"]["required"].remove("analysis_plan")
    d, _ = contract_discrepancies(schema_no_ap, v2, broken,
                                  {"hypothesis", "controls.sham", "analysis_plan", "decision_delta"}, [])
    case("schema-claim без required красит", any("analysis_plan" in x and "required" in x for x in d))

    # 4. enforcement=v2, а v2 не требует → RED
    v2_no = {"required": [], "properties": {
        "design": {"properties": {"controls": {"required": ["sham"]}}}}}
    d, _ = contract_discrepancies(schema, v2_no, contract,
                                  {"hypothesis", "controls.sham", "analysis_plan", "decision_delta"}, [])
    case("v2-claim без required в v2 красит", any("decision_delta" in x and "v2" in x for x in d))

    # 5. enforcement=debt, а поле уже в required → устаревшая запись → RED
    schema_all = json.loads(json.dumps(schema))
    schema_all["$defs"]["spec_experiments"]["required"].append("decision_delta")
    d, _ = contract_discrepancies(schema_all, v2, contract,
                                  {"hypothesis", "controls.sham", "analysis_plan", "decision_delta"}, [])
    case("debt-claim при наличии required красит", any("устарела" in x for x in d))

    # 6. форма разошлась → RED
    v2_shape = {"required": ["decision_delta"], "properties": {
        "decision_delta": {"type": "object", "required": ["passed"]},
        "design": {"properties": {"controls": {"required": ["sham"]}}}}}
    d, _ = contract_discrepancies(schema, v2_shape, contract,
                                  {"hypothesis", "controls.sham", "analysis_plan", "decision_delta"}, [])
    case("расхождение формы v1/v2 красит", any("форма" in x for x in d))

    # 7. якорь документа не найден → RED (тишина парсера не согласие)
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "doc.md").write_text("| поле | что |\n| `sham` | x |\n", encoding="utf-8")
        c = {"vocabulary": contract["vocabulary"],
             "declared_in": [{"path": "doc.md", "kind": "table",
                              "anchor": "| поле | что |"}]}
        got, errs, _ = doc_fields(root, c)
        case("таблица документа читается", got == {"controls.sham"} and not errs)

        c["declared_in"][0]["anchor"] = "| поле | чего нет |"
        got, errs, _ = doc_fields(root, c)
        case("пропавший якорь даёт ошибку, а не пустое требование", got == set() and len(errs) == 1)

        (root / "doc.md").write_text("| a | b |\n| `sham` | x |\n| a | b |\n", encoding="utf-8")
        c["declared_in"][0]["anchor"] = "| a | b |"
        got, errs, _ = doc_fields(root, c)
        case("размножившийся якорь даёт ошибку", len(errs) == 1 and "3" not in errs[0])

    # 8. замер: пустая строка — не значение
    docs = [{"id": "EXP-1", "version": 1, "source": "db", "diagram": True,
             "doc": {"schema": "task/v1", "spec": {"mode": "experiment",
                                                   "analysis_plan": "  ",
                                                   "controls": {"sham": "sham600"}}}}]
    m = measure(docs, ["analysis_plan", "controls.sham", "decision_delta"])
    by = {row["field"]: row for row in m["rows"]}
    case("пробельная строка не считается непустой", by["analysis_plan"]["have"] == 1
         and by["analysis_plan"]["nonempty"] == 0)
    case("вложенное controls.sham считается", by["controls.sham"]["nonempty"] == 1)
    case("отсутствующее поле считается отсутствующим", by["decision_delta"]["have"] == 0)

    # 9. дефекты контракта: долг = поля с enforcement *debt*
    defects = contract_defects(docs, contract)
    case("version без decision_delta — дефект", len(defects) == 1
         and "decision_delta" in defects[0]["missing"])
    case("sham не дефект (он есть)", "controls.sham" not in defects[0]["missing"])

    docs_clean = [{"id": "EXP-2", "version": 1, "source": "db", "diagram": True,
                   "doc": {"schema": "task/v1", "spec": {"mode": "experiment",
                                                         "controls": {"sham": "s"}}}}]
    docs_clean[0]["doc"]["spec"]["decision_delta"] = {"passed": "x"}
    case("полный набор полей — 0 дефектов", contract_defects(docs_clean, contract) == [])

    # 10. не-experiment версия вне контракта
    other = [{"id": "K-1", "version": 1, "source": "db", "diagram": True,
              "doc": {"schema": "task/v1", "spec": {"mode": "expand_source"}}}]
    case("knowledge-версия не дефект", contract_defects(other, contract) == [])

    # 11. фрагмент черновика не документ и не проверяется схемой целиком
    with tempfile.TemporaryDirectory() as tmp:
        d = pathlib.Path(tmp)
        (d / "a-draft.json").write_text('{"spec": {"mode": "experiment"}}', encoding="utf-8")
        (d / "b.json").write_text('{"schema": "task/v1", "id": "EXP-9"}', encoding="utf-8")
        drafts, note = draft_documents(d)
        case("фрагмент отличается от документа", draft_fragments(drafts) == 1 and not note)
        schema_min = {"$schema": "https://json-schema.org/draft/2020-12/schema",
                      "$id": "urn:t", "type": "object",
                      "required": ["schema", "id", "version"], "properties": {}}
        common_min = {"$schema": "https://json-schema.org/draft/2020-12/schema",
                      "$id": "urn:c", "$defs": {}}
        violations = document_violations(drafts, schema_min, common_min)
        case("документ без version — дефект, фрагмент — нет",
             len(violations) == 1 and violations[0]["id"] == "b.json")

    # 12. границы: ровно DEBT_LIMIT — зелено, больше — красный
    def fake(n: int, spec_bad: int = 0, late: int = 0, measured: bool = True) -> dict:
        return {"discrepancies": [], "contract_defects": [{}] * n,
                "document_violations": [],
                "spec_violations": [{}] * spec_bad + [{"late": True}] * late,
                "measured": measured,
                "measure": {"rows": [], "total_documents": 0, "experiments": 1}}

    case("ровно DEBT_LIMIT — rc=0", verdict(fake(DEBT_LIMIT), False)[0] == 0)
    case("DEBT_LIMIT+1 — rc=1", verdict(fake(DEBT_LIMIT + 1), False)[0] == 1)
    case("меньше DEBT_LIMIT — тоже rc=0", verdict(fake(1), False)[0] == 0)
    case("strict: один дефект — rc=1", verdict(fake(1), True)[0] == 1)
    case("strict: ноль дефектов — rc=0", verdict(fake(0), True)[0] == 0)
    case("спек сверх границы — rc=1", verdict(fake(0, SPEC_DEBT_LIMIT + 1), False)[0] == 1)
    case("спек ровно на границе — rc=0", verdict(fake(0, SPEC_DEBT_LIMIT), False)[0] == 0)
    case("версии старше P-041 ровно на границе — rc=0",
         verdict(fake(0, 0, LATE_REQUIRED_SPEC_LIMIT), False)[0] == 0)
    case("версий старше P-041 больше границы — rc=1",
         verdict(fake(0, 0, LATE_REQUIRED_SPEC_LIMIT + 1), False)[0] == 1
         and "P-041" in verdict(fake(0, 0, LATE_REQUIRED_SPEC_LIMIT + 1), False)[1])
    case("класс P-037 не прячется за классом P-041",
         verdict(fake(0, SPEC_DEBT_LIMIT + 1, LATE_REQUIRED_SPEC_LIMIT), False)[0] == 1)
    case("strict красит и от версий старше P-041",
         verdict(fake(0, 0, 1), True)[0] == 1)
    case("без БД — rc=3, а не 0 (неизмеренное не зелено)",
         verdict(fake(0, 0, 0, measured=False), False)[0] == 3)
    _broken_contract = fake(0, 0, 0, measured=False)
    _broken_contract["discrepancies"] = ["x"]
    case("без БД, но контракт разошёлся — rc=1: расхождение видно и без БД",
         verdict(_broken_contract, False)[0] == 1)

    # 12c. классификация «версия старше требования» против нарушений P-037
    schema_min = {"$schema": "https://json-schema.org/draft/2020-12/schema",
                  "$id": "urn:selftest-spec", "$defs": {"spec_experiments": {
                      "type": "object",
                      "required": ["mode", "hypothesis", "analysis_plan"] + list(LATE_REQUIRED_FIELDS),
                      "properties": {"mode": {"const": "experiment"},
                                     "hypothesis": {"type": "string", "minLength": 1},
                                     "analysis_plan": {"type": "string", "minLength": 1},
                                     "discriminating_prediction": {"type": "string", "minLength": 30},
                                     "decision_delta": {"type": "string", "minLength": 30}}}}}
    common_min = {"$schema": "https://json-schema.org/draft/2020-12/schema",
                  "$id": "urn:selftest-common", "$defs": {}}
    late_doc = {"id": "EXP-X", "version": 1, "source": "db", "diagram": True,
                "doc": {"schema": "task/v1", "spec": {"mode": "experiment",
                                                      "hypothesis": "h",
                                                      "analysis_plan": "a"}}}
    got = spec_violations([late_doc], schema_min, common_min)
    case("spec без двух полей P-041 классифицируется как late",
         len(got) == 1 and got[0]["late"] is True)
    other_doc = {"id": "EXP-Y", "version": 1, "source": "db", "diagram": True,
                 "doc": {"schema": "task/v1", "spec": {"mode": "experiment",
                                                       "analysis_plan": "a"}}}
    got = spec_violations([other_doc], schema_min, common_min)
    case("spec, сломанный не только полями P-041, — строгий класс (fail-closed)",
         len(got) == 1 and got[0]["late"] is False)
    full_doc = {"id": "EXP-Z", "version": 1, "source": "db", "diagram": True,
                "doc": {"schema": "task/v1", "spec": {
                    "mode": "experiment", "hypothesis": "h", "analysis_plan": "a",
                    "discriminating_prediction": "наша величина 0.9 против 0.2 у конкурента",
                    "decision_delta": "ниже порога — переделываю дизайн, а не запускаю"}}}
    case("spec с обоими полями не попадает в невалидные",
         spec_violations([full_doc], schema_min, common_min) == [])
    short_doc = {"id": "EXP-W", "version": 1, "source": "db", "diagram": True,
                 "doc": {"schema": "task/v1", "spec": {
                     "mode": "experiment", "hypothesis": "h", "analysis_plan": "a",
                     "discriminating_prediction": "n/a",
                     "decision_delta": "никакое решение не изменится"}}}
    case("заглушки короче 30 символов отвергаются схемой (обе ветки — не строка короче)",
         len(spec_violations([short_doc], schema_min, common_min)) == 1)

    # 12b. три состояния БД не равны: нет файла — состояние, пустой файл — поломка
    with tempfile.TemporaryDirectory() as tmp:
        missing = pathlib.Path(tmp) / "nope.db"
        docs, note, broken = db_documents(missing)
        case("нет файла БД — состояние, а не поломка", docs == [] and not broken and "БД нет" in note)
        empty = pathlib.Path(tmp) / "empty.db"
        empty.write_bytes(b"")
        docs, note, broken = db_documents(empty)
        case("пустой файл БД — поломка (fail-closed)", broken and "не читается" in note)

    # 13. расхождение контракта красит даже при нулевом долге
    r = fake(0)
    r["discrepancies"] = ["x"]
    case("расхождение схемы с документами красит в warn", verdict(r, False)[0] == 1)

    print("  SELFTEST: %d ok, %d bad" % (ok, bad))
    return 0 if bad == 0 else 1


# ----------------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description="Схема task/v1 против требований документов ролей (A5/П4)")
    ap.add_argument("--strict", action="store_true", help="любой дефект → rc=1")
    ap.add_argument("--measure", action="store_true", help="только таблица замера")
    ap.add_argument("--list", action="store_true", dest="list_defects", help="перечислить дефекты")
    ap.add_argument("--json", action="store_true", help="машинный вывод")
    ap.add_argument("--selftest", action="store_true", help="фикстуры в памяти, дерево не читается")
    ap.add_argument("--db", default=str(DB_DEFAULT), help="путь к control.db (только чтение)")
    ap.add_argument("--drafts", default=str(DRAFTS_DEFAULT), help="каталог task-drafts")
    ap.add_argument("--schema", default=str(SCHEMA_V1), help="схема task/v1")
    ap.add_argument("--contract", default=str(CONTRACT), help="role-required.json")
    ap.add_argument("--v2", default=str(SCHEMA_V2), help="схема experiment-spec/v2")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    result = report(ROOT, pathlib.Path(a.schema), pathlib.Path(a.contract),
                    pathlib.Path(a.db), pathlib.Path(a.drafts), pathlib.Path(a.v2))
    code, status = verdict(result, a.strict)

    # контракт нужен рендеру: подмешиваем enforcement, не таща его через measure()
    if not result.get("fatal"):
        try:
            result["_contract_fields"] = load_json(pathlib.Path(a.contract)).get("fields", {})
            result["_required_v1"] = sorted(v1_required(load_json(pathlib.Path(a.schema))))
        except (OSError, ValueError):
            result["_contract_fields"] = {}
            result["_required_v1"] = []

    if a.json:
        payload = {k: v for k, v in result.items() if not k.startswith("_")}
        payload["rc"] = code
        payload["status"] = status
        payload["debt_limit"] = DEBT_LIMIT
        payload["spec_debt_limit"] = SPEC_DEBT_LIMIT
        payload["late_required_spec_limit"] = LATE_REQUIRED_SPEC_LIMIT
        payload["late_required_spec"] = spec_debt_split(result["spec_violations"])[0]
        payload["p037_spec"] = spec_debt_split(result["spec_violations"])[1]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return code

    if a.measure:
        m = result.get("measure") or {"rows": [], "experiments": 0, "documents": 0, "db_rows": 0}
        if not result.get("measured", True):
            print("ЗАМЕР НЕВОЗМОЖЕН: нет БД опубликованных версий (%s) — rc=3, а не 0"
                  % MARK_UNMEASURED)
            return code
        print("mode=experiment версий: %d (документов task/v1: %d, legacy ingest: %d, строк БД: %d)"
              % (m["experiments"], m["documents"], result.get("legacy", 0), m["db_rows"]))
        print("| поле                        | есть | непусто | нет | сломает если required |")
        print("|-----------------------------|------|---------|-----|-----------------------|")
        for row in m["rows"]:
            print("| %-27s | %4d | %7d | %3d | %21d |"
                  % (row["field"], row["have"], row["nonempty"], row["missing"],
                     row["breaks_if_required"]))
        return code

    print(render(result, status, code, verbose=a.list_defects or code != 0 or a.strict))
    return code


if __name__ == "__main__":
    sys.exit(main())
