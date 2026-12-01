#!/usr/bin/env python3
"""lab/validators/review_artifact.py — валидатор артефакта steward-ревью (T-P2-2).

ЧТО ДЕЛАЕТ: проверяет `review/v1`-документ (лежит рядом с VAL-записью) против
`lab/schemas/v1/review.schema.json` и против правил, которые схемой не выразить:

  1. схема (закрытая: неизвестное поле — отказ, а не молчаливое ослабление);
  2. `reviewer_id != author_id` — «независимое ревью» это аудируемый факт, а не
     декларация; автор сдачи не может быть ревьюером сам себе;
  3. `independence.shared_attempt_with_author=false` и непустой basis;
  4. `commands` непустой, и `verdict=accepted` невозможен при rc!=0;
  5. `checks_covered` — подмножество фактических имена проверок VAL-записи
     (когда передана `validation_checks`);
  6. порядок времени: reviewed_at <= created_at.

ПОЧЕМУ отдельный модуль, а не только service: сервис обязан отказать на
записи (это и есть enforcement), но тот же валидатор нужен до записи — агенту
и CLI (`lab-cli review-record --dry-run`), иначе ошибку видно только как
BadRequest после неудачного INSERT. Заодно он тестируется без БД.

ПОЧЕМУ своя проверка, а не `jsonschema`: как и у task/v1 в lab/service/control.py,
внешний пакет не обязан стоять в окружении. Комментарии в коде объясняют
каждое правило, чтобы отказ был понятен без чтения схемы.

usage:
  python3 -m lab.validators.review_artifact FILE.json [--validation-json VAL.json]
  python3 -m lab.validators.review_artifact --selftest
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = REPO_ROOT / "lab" / "schemas" / "v1" / "review.schema.json"
COMMON_SCHEMA_PATH = REPO_ROOT / "lab" / "schemas" / "v1" / "common.schema.json"


class ReviewArtifactError(ValueError):
    """Нарушение контракта review/v1. Сообщение — для человека, не код."""


# ------------------------------------------------------------------ схема
def _schema() -> tuple[dict, dict]:
    review_schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    common_schema = json.loads(COMMON_SCHEMA_PATH.read_text(encoding="utf-8"))
    return review_schema, common_schema


def _pointer(document: Any, fragment: str) -> Any:
    """Разрешение JSON-pointer вида #/$defs/sha256 (RFC 6901, с ~0/~1)."""
    if fragment in ("", "#"):
        return document
    if not fragment.startswith("#/"):
        raise ReviewArtifactError(f"неподдерживаемая ссылка схемы: {fragment}")
    current: Any = document
    for token in fragment[2:].split("/"):
        token = token.replace("~1", "/").replace("~0", "~")
        if not isinstance(current, dict) or token not in current:
            raise ReviewArtifactError(f"неразрешимая ссылка схемы: {fragment}")
        current = current[token]
    return current


def _type_ok(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        # bool — подкласс int в Python; «rc=true» не должен проходить как 1.
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "null":
        return value is None
    raise ReviewArtifactError(f"неподдерживаемый тип схемы: {expected}")


def _rfc3339(value: str, path: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ReviewArtifactError(f"{path}: ожидался RFC3339") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        # Время без зоны нельзя сравнивать между артефактами — и тем более
        # доказывать им «что ревью было после сдачи».
        raise ReviewArtifactError(f"{path}: время обязано содержать timezone")
    return parsed


def _check_schema(value: Any, schema: dict, review_schema: dict,
                  common_schema: dict, path: str = "$") -> None:
    """Проверка подмножества JSON-Schema, которое использует review.schema.json.

    Неизвестное КЛЮЧЕВОЕ СЛОВО схемы — отказ (fail closed): иначе опечатка в
    схеме молча выключила бы проверку, и артефакт стал бы «зелёным» даром.
    """
    if not isinstance(schema, dict):
        raise ReviewArtifactError(f"{path}: узел схемы должен быть объектом")

    ref = schema.get("$ref")
    if ref is not None:
        if not isinstance(ref, str):
            raise ReviewArtifactError(f"{path}: $ref должен быть строкой")
        if ref.startswith("#/"):
            target = _pointer(review_schema, ref)
        elif ref.startswith("common.schema.json#/"):
            target = _pointer(common_schema, ref[len("common.schema.json"):])
        else:
            raise ReviewArtifactError(f"{path}: неподдерживаемая ссылка: {ref}")
        _check_schema(value, target, review_schema, common_schema, path)

    if "type" in schema:
        expected = schema["type"]
        if not isinstance(expected, str) or not _type_ok(value, expected):
            raise ReviewArtifactError(
                f"{path}: ожидался {expected}, получено {type(value).__name__}")

    if "const" in schema and value != schema["const"]:
        raise ReviewArtifactError(f"{path}: значение обязано быть {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        raise ReviewArtifactError(f"{path}: значение вне зарегистрированного enum")

    if isinstance(value, dict):
        for field in schema.get("required", []):
            if field not in value:
                raise ReviewArtifactError(f"{path}: отсутствует обязательное поле {field!r}")
        properties = schema.get("properties", {})
        if not isinstance(properties, dict):
            raise ReviewArtifactError(f"{path}: properties должен быть объектом")
        for field, field_schema in properties.items():
            if field in value:
                _check_schema(value[field], field_schema, review_schema,
                              common_schema, f"{path}.{field}")
        additional = schema.get("additionalProperties", True)
        extras = [f for f in value if f not in properties]
        if additional is False and extras:
            raise ReviewArtifactError(
                f"{path}: неизвестные поля: {', '.join(sorted(extras))}")
        if isinstance(additional, dict):
            for field in extras:
                _check_schema(value[field], additional, review_schema,
                              common_schema, f"{path}.{field}")

    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            raise ReviewArtifactError(
                f"{path}: нужно не меньше {schema['minItems']} элементов")
        if "items" in schema:
            for index, item in enumerate(value):
                _check_schema(item, schema["items"], review_schema,
                              common_schema, f"{path}[{index}]")

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            raise ReviewArtifactError(
                f"{path}: строка короче {schema['minLength']} символов")
        if "pattern" in schema:
            try:
                matched = re.search(schema["pattern"], value)
            except re.error as exc:
                raise ReviewArtifactError(
                    f"{path}: некорректный pattern в схеме: {exc}") from exc
            if matched is None:
                raise ReviewArtifactError(
                    f"{path}: строка не соответствует {schema['pattern']!r}")
        if schema.get("format") == "date-time":
            _rfc3339(value, path)

    if "minimum" in schema and isinstance(value, (int, float)) and not isinstance(value, bool):
        if value < schema["minimum"]:
            raise ReviewArtifactError(f"{path}: значение меньше {schema['minimum']}")

    annotations = {"$schema", "$id", "$defs", "title", "description", "default",
                   "examples", "deprecated", "readOnly", "writeOnly"}
    assertions = {"$ref", "type", "const", "enum", "required", "properties",
                  "additionalProperties", "items", "minItems", "minLength",
                  "pattern", "format", "minimum"}
    unknown = set(schema) - annotations - assertions
    if unknown:
        raise ReviewArtifactError(
            f"{path}: неподдерживаемые ключевые слова схемы: {', '.join(sorted(unknown))}")


# ------------------------------------------------- правила сверх схемы
def validate_review(doc: Any, *, validation_checks: list[str] | None = None,
                    expected_author_id: str | None = None) -> dict:
    """Полная проверка артефакта ревью. Возвращает его же (для цепочек).

    `validation_checks` — имена checks из VAL-записи: без них `checks_covered`
    был бы списком слов, а не покрытием. `expected_author_id` — автор сдачи из
    БД: если он передан, сервис не верит полю author_id в документе.
    """
    review_schema, common_schema = _schema()
    if not isinstance(doc, dict):
        raise ReviewArtifactError("артефакт ревью должен быть объектом")
    _check_schema(doc, review_schema, review_schema, common_schema)

    author = doc["author_id"]
    reviewer = doc["reviewer_id"]
    # ПРАВИЛО T-P2-2: ревьюер не может быть автором. Сравнение на уровне
    # agent_id (роль), а не instance_id: смена контейнера не делает ревью
    # независимым, а другой agent_id — делает (это и есть аудируемый факт).
    if _norm_agent(reviewer) == _norm_agent(author):
        raise ReviewArtifactError(
            f"reviewer_id={reviewer!r} совпадает с автором сдачи "
            f"author_id={author!r}: независимое ревью невозможно")
    if expected_author_id is not None and _norm_agent(author) != _norm_agent(expected_author_id):
        # Сервис знает автора из submissions.agent_id; расхождение означает,
        # что документ пытается представить авторство иным, чем оно есть.
        raise ReviewArtifactError(
            f"review.author_id={author!r} не совпадает с автором сдачи "
            f"{expected_author_id!r}")

    independence = doc["independence"]
    if independence["shared_attempt_with_author"] is not False:
        raise ReviewArtifactError(
            "independence.shared_attempt_with_author должен быть false: "
            "ревью, сделанное на той же попытке, что и сдача, не независимо")
    if not independence["basis"].strip():
        raise ReviewArtifactError("independence.basis пуст: чем доказана независимость?")

    if not doc["commands"]:
        raise ReviewArtifactError("commands пуст: ревью без команды — декларация, а не факт")
    failed = [c["cmd"] for c in doc["commands"] if c["rc"] != 0]
    if failed and doc["verdict"] == "accepted":
        # accepted при красной команде — это ровно класс «зелёный без оснований».
        raise ReviewArtifactError(
            f"verdict=accepted невозможен при command rc!=0: {failed}")

    covered = doc["checks_covered"]
    if len(set(covered)) != len(covered):
        raise ReviewArtifactError("checks_covered содержит повторы")
    if validation_checks is not None:
        known = set(validation_checks)
        unknown = [name for name in covered if name not in known]
        if unknown:
            raise ReviewArtifactError(
                f"checks_covered ссылается на проверки, которых нет в VAL-записи: {unknown}")

    reviewed_at = _rfc3339(doc["reviewed_at"], "$.reviewed_at")
    created_at = _rfc3339(doc["created_at"], "$.created_at")
    if created_at < reviewed_at:
        raise ReviewArtifactError("created_at раньше reviewed_at: время ревью нарушено")
    return doc


def _norm_agent(value: str) -> str:
    """Один agent_id — одна идентичность; регистр не должен создавать «другого»."""
    return value.strip().casefold()


def load_and_validate(path: str | Path, *,
                      validation_checks: list[str] | None = None,
                      expected_author_id: str | None = None) -> dict:
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    return validate_review(doc, validation_checks=validation_checks,
                           expected_author_id=expected_author_id)


# ------------------------------------------------------------- selftest
def _selftest() -> int:
    """Самопроверка чекера без дерева и БД: эталон проходит, дефекты краснеют.

    ПОЧЕМУ здесь: это тот же тест, что в lab/tests, но запускаемый на месте —
    чтобы валидатор можно было проверить там, где он стоит, не ставя pytest.
    """
    example = REPO_ROOT / "lab" / "schemas" / "v1" / "review.example.json"
    if not example.is_file():
        print("SELFTEST_FAIL: нет review.example.json", file=sys.stderr)
        return 1
    base = json.loads(example.read_text(encoding="utf-8"))
    checks = ["trusted_gate", "cross_links"]
    failures: list[str] = []

    def expect_green(doc, label):
        try:
            validate_review(doc, validation_checks=checks)
        except ReviewArtifactError as exc:
            failures.append(f"{label}: должен быть зелёным, отказано: {exc}")

    def expect_red(doc, label, needle):
        try:
            validate_review(doc, validation_checks=checks)
        except ReviewArtifactError as exc:
            if needle not in str(exc):
                failures.append(f"{label}: отказ не по той причине: {exc}")
        else:
            failures.append(f"{label}: дефект не пойман")

    expect_green(base, "эталон")

    doc = json.loads(json.dumps(base)); doc["reviewer_id"] = doc["author_id"]
    expect_red(doc, "ревьюер-автор", "совпадает с автором")

    doc = json.loads(json.dumps(base)); doc["reviewer_id"] = doc["author_id"].upper()
    expect_red(doc, "ревьюер-автор в другом регистре", "совпадает с автором")

    doc = json.loads(json.dumps(base)); doc["independence"]["shared_attempt_with_author"] = True
    expect_red(doc, "общая попытка", "shared_attempt_with_author")

    doc = json.loads(json.dumps(base)); doc["commands"] = []
    expect_red(doc, "пустые команды", "нужно не меньше 1 элементов")

    doc = json.loads(json.dumps(base)); doc["commands"][0]["rc"] = 1
    expect_red(doc, "accepted при rc=1", "rc!=0")

    doc = json.loads(json.dumps(base)); doc["checks_covered"] = ["ghost_check"]
    expect_red(doc, "чужая проверка", "которых нет в VAL")

    doc = json.loads(json.dumps(base)); doc["extra"] = 1
    expect_red(doc, "лишнее поле", "неизвестные поля")

    doc = json.loads(json.dumps(base)); doc["created_at"] = "2026-11-27T00:00:00Z"
    expect_red(doc, "время назад", "created_at раньше reviewed_at")

    try:
        validate_review(base, validation_checks=checks, expected_author_id="fast-02")
    except ReviewArtifactError as exc:
        if "не совпадает с автором сдачи" not in str(exc):
            failures.append(f"подмена авторства: отказ не по той причине: {exc}")
    else:
        failures.append("подмена авторства: дефект не пойман")

    if failures:
        for item in failures:
            print(f"SELFTEST_FAIL: {item}", file=sys.stderr)
        return 1
    print("SELFTEST_OK: 9 дефектов поймано, эталон зелёный")
    return 0


def main(argv: list[str]) -> int:
    args = argv[1:]
    if "--selftest" in args:
        return _selftest()
    if not args:
        print(__doc__, file=sys.stderr)
        return 2
    checks = None
    if "--validation-json" in args:
        index = args.index("--validation-json")
        val = json.loads(Path(args[index + 1]).read_text(encoding="utf-8"))
        checks = [c["name"] for c in val.get("checks", []) if isinstance(c, dict)]
        args = args[:index] + args[index + 2:]
    try:
        doc = load_and_validate(args[0], validation_checks=checks)
    except (ReviewArtifactError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, "review_id": doc["id"],
                      "reviewer_id": doc["reviewer_id"],
                      "author_id": doc["author_id"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
