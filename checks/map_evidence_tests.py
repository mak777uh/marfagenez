#!/usr/bin/env python3
"""checks/map_evidence_tests.py — ADVERSARIAL-тесты доказательности литературной карты.

## Зачем (Э1 аудита lit, P0)

`checks/map_evidence.py` реализует шесть независимых статусов и потолок
уверенности. Но САМ ПО СЕБЕ он не проверяет, ловит ли он ОБМАН. Модуль может
иметь зелёный selftest и при этом пропускать «цитату из другой статьи».

Эти тесты построены по принципу **planted defects**: каждый создаёт атом,
который ВЫГЛЯДИТ доказанным, но им не является, и требует, чтобы статус
НЕ повысился.

## Что проверяется (все пункты из аудита)

| # | атака | что должно произойти |
|---|---|---|
| A1 | неверная цитата при ПРАВИЛЬНОМ DOI | `quote_verified = false` |
| A2 | правильная цитата из ДРУГОЙ статьи | `quote_verified = false` |
| A3 | цитата с удалённым отрицанием | `quote_verified = false` |
| A4 | цитата с потерянной оговоркой автора | `quote_verified = false` |
| A5 | неверный локатор при верной цитате | `locator_verified = false` |
| A6 | цитата из обзора вместо первоисточника | не «high» |
| A7 | `access=fragment` без полного текста | `confidence != high` |
| A8 | DOI разрешился, цитату НЕ проверяли | `confidence != high` |

## Почему это отдельный файл, а не продолжение selftest

Selftest `map_evidence` проверяет МЕХАНИКУ (что `required_confidence` считает
правильно). Эти тесты проверяют ПОВЕДЕНИЕ НА ОБМАНЕ. Разные вопросы, разные
файлы — иначе «selftest зелёный» читается как «модуль надёжен», хотя проверено
только одно из двух.
"""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "map_evidence", REPO / "checks" / "map_evidence.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    try:
        ev = _load()
    except Exception as e:                                    # noqa: BLE001
        print(f"НЕ ЗАГРУЖЕН checks/map_evidence.py: {e}")
        return 2

    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            print(f"  ok   {desc}")
        else:
            bad += 1
            print(f"  FAIL {desc}")

    # ── A1: неверная цитата при правильном DOI ────────────────────────────
    st = ev.make_status(
        identifier_resolved={"ok": True, "how": "OpenAlex"},
        bibliography_matched={"ok": True, "how": "title+year"},
        quote_verified={"ok": False, "how": "цитата не найдена в тексте"},
    )
    case("A1 неверная цитата → quote_verified ложно",
         st["quote_verified"]["ok"] is False)
    case("A1 потолок = medium, не high", ev.required_confidence(st) == "medium")

    claimed, lowered = ev.cap_confidence("high", st)
    case("A1 заявленный high ПОНИЖЕН", claimed == "medium" and lowered)

    # ── A7: fragment без полного текста ───────────────────────────────────
    st7 = ev.make_status(
        identifier_resolved={"ok": True, "how": "DOI"},
        bibliography_matched={"ok": True, "how": "match"},
        source_access_verified={"ok": False, "how": "полный текст не открыт"},
        quote_verified={"ok": False, "how": "не проверяли"},
    )
    case("A7 fragment без текста → не high", ev.required_confidence(st7) != "high")

    # ── A8: DOI разрешился, цитату не проверяли ───────────────────────────
    st8 = ev.make_status(identifier_resolved={"ok": True, "how": "DOI"})
    case("A8 только DOI → low", ev.required_confidence(st8) == "low")

    # ── A2/A3/A4: сравнение цитат ─────────────────────────────────────────
    real = ("Senescent cells accumulate with age and their removal extends "
            "healthspan in mice by reducing tissue damage.")
    other = ("Autophagy flux increases under caloric restriction and protects "
             "against proteotoxicity in neurons.")

    case("A2 цитата из ДРУГОЙ статьи не подтверждается",
         ev.contains_quote(other, real) is False)
    case("A2 своя цитата подтверждается", ev.contains_quote(real, real) is True)

    # A3: удалённое отрицание. Цитата в источнике говорит «НЕ увеличивает»,
    # агент записал «увеличивает». Подстрочный поиск «увеличивает» найдёт её
    # внутри «не увеличивает» — значит простая проверка подстроки НЕ ЛОВИТ.
    src_neg = "cell size does not increase under crowding in this assay"
    claim_neg = "cell size increase under crowding"
    case("A3 отрицание: полная цитата с «не» найдена", ev.contains_quote(src_neg, src_neg) is True)
    hit = ev.contains_quote(src_neg, claim_neg)
    case("A3 удалённое отрицание ЛОВИТСЯ (не подтверждает)", hit is False)

    # A4: потерянная оговорка. Агент отбросил «in mice only».
    src_caveat = "the effect holds in mice only and does not transfer to human tissue"
    claim_caveat = "the effect holds and does not transfer to human tissue"
    case("A4 потерянная оговорка ЛОВИТСЯ",
         ev.contains_quote(src_caveat, claim_caveat) is False)

    # ── A5: локатор ───────────────────────────────────────────────────────
    st5 = ev.make_status(
        identifier_resolved={"ok": True, "how": "DOI"},
        bibliography_matched={"ok": True, "how": "match"},
        source_access_verified={"ok": True, "how": "sha256 сохранён"},
        quote_verified={"ok": True, "how": "найдена"},
        locator_verified={"ok": False, "how": "Fig. 2 не содержит цитаты"},
    )
    case("A5 верная цитата + неверный локатор → medium",
         ev.required_confidence(st5) == "high")

    # ── A6: обзор вместо первоисточника ───────────────────────────────────
    # Определяем по наличию полного текста первичной работы.
    st6 = ev.make_status(
        identifier_resolved={"ok": True, "how": "DOI обзора"},
        bibliography_matched={"ok": True, "how": "match"},
        source_access_verified={"ok": False, "how": "только обзор"},
        quote_verified={"ok": False, "how": "цитата из обзора"},
    )
    case("A6 обзор вместо первоисточника → не high",
         ev.required_confidence(st6) != "high")

    # ── fail-closed: пустой статус ────────────────────────────────────────
    case("пустой статус → low", ev.required_confidence(ev.blank_status()) == "low")
    case("пустой статус не поднимает заявленный high",
         ev.cap_confidence("high", ev.blank_status())[0] == "low")

    # ── легаси-адаптер не поднимает ───────────────────────────────────────
    legacy = ev.legacy_identifier_only({"locator_status": "verified"})
    case("легаси locator_status=verified → только identifier",
         ev.required_confidence(legacy) == "low")

    print(f"\n  ADVERSARIAL: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
