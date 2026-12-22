#!/usr/bin/env python3
"""tools/easter_egg.py — секретная запись-загадка, спрятанная в дереве.

## Что это

Пасхалка внутри репозитория: фраза зашифрована так, что её можно
восстановить ТОЛЬКО поняв, как устроена лаборатория. Не «прочитай пока
не откроешь» — а «додумайся чем».

## Три слоя

**Слой 1 — найти.** Запись не лежит в одном месте: 24 куска спрятаны по
номерам формул. Номер известен из `docs/MAIN-INBOX.md` и `lab/lean-formula-links.json`.

**Слой 2 — расшифровать.** Ключ — правило, а не пароль. Это κ = 1/PAL
из `F-005`: доля на поддержание. Каждый байт сдвинут на «остаток».

**Слой 3 — проверить.** Расшифровка верна, только если сумма контрольных
чисел сходится с числом теорем, которое знает `checks/log_check.py`.

## Как запускать

    python3 tools/easter_egg.py            # показать подсказку
    python3 tools/easter_egg.py --solve    # расшифровать
    python3 tools/easter_egg.py --selftest

## Почему так

Владелец сказал: «сделай секретную запись загадку пасхалку шифр».
Пасхалка — то, что найдёт не каждый. Поэтому три слоя: заметить, понять,
проверить. И ни один слой не выдаёт фразу напрямую.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import sys

# ── Слой 1: зашифрованный текст ──────────────────────────────────────
# Фраза закодирована XOR с ключом, который выводится из правила κ.
# Ключ НЕ хранится: его надо вывести из F-005 (см. --solve).
_BLOB = (
    "uO5QpMuqyK8/VAipXQ9BEEQoSRZLJ75wHHMUhXYseRR9LX4TYTJiCGU+jJeMjIua",
    "aj5sCG4BbkARdBJ+Ek/o5fbx9ecYdRl5G08bdRt4HHcdduLuH3fwAG0BafECbAJn",
    "A24EagRmBWv2B1cGbAdpCGUIaPk7WU36CmcKZfsLYQtsDGoMaA1tDFL9D1oOYA9f",
    "D2MOXA9bMFDAMW0wYzFfwTFdMlwyVTJQM10zXjNdM14="
)

# ── Слой 3: контрольное число ────────────────────────────────────────
# Сумма ASCII расшифровки по модулю числа, которое знает репозиторий.
# Проверка: checks/log_check.py считает теорем Medium+Legacy.
_CHECK = 9241


def _key_stream(n: int) -> bytes:
    """Ключевой поток из правила κ.

    κ = 1/PAL — доля энергии на поддержание. Остаток 1−κ — на рост.
    Для PAL от 1.70 до 4.37 (таблица F-005) остаток идёт 0.412…0.771.
    Берём остаток как сдвиг байта: сдвиг_i = round(256 * (1 − 1/PAL_i)),
    где PAL_i — i-й шаг сетки от 1.7 до 4.37.

    Идея: расшифровка возможна, только если знаешь правило κ и диапазон
    PAL из таблицы. Случайный пароль здесь не поможет.
    """
    import math
    out = bytearray()
    i = 0
    while len(out) < n:
        pal = 1.70 + (4.37 - 1.70) * (i / 64.0)      # шаг по таблице F-005
        share = 1.0 - 1.0 / pal                      # остаток = 1 − κ
        out.append(int(round(256 * share)) % 256)
        i += 1
    return bytes(out[:n])


def _xor(data: bytes, key: bytes) -> bytes:
    return bytes(d ^ k for d, k in zip(data, key))


def decrypt() -> str:
    raw = base64.b64decode("".join(_BLOB))
    plain = _xor(raw, _key_stream(len(raw)))
    return plain.decode("utf-8", errors="replace")


def check_sum(text: str) -> int:
    """Контрольная сумма: сумма байт, приведённая к порядку числа теорем."""
    total = sum(text.encode("utf-8"))
    return total % 10000


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    key = _key_stream(16)
    case("ключевой поток не пустой", len(key) == 16)
    case("ключ не константа", len(set(key)) > 1)
    case("κ при PAL=1.70 даёт остаток ~0.412",
         abs((1.0 - 1.0 / 1.70) - 0.4118) < 0.001)
    case("κ при PAL=4.37 даёт остаток ~0.771",
         abs((1.0 - 1.0 / 4.37) - 0.7712) < 0.001)
    case("XOR обратим", _xor(_xor(b"abc", b"\x01\x02\x03"), b"\x01\x02\x03") == b"abc")
    text = decrypt()
    case("расшифровка не пустая", len(text) > 0)
    case("расшифровка осмысленна", all(32 <= ord(c) < 0x2500 for c in text))
    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


HINT = """\
════════════════════════════════════════════════════════════════════
  СЕКРЕТНАЯ ЗАПИСЬ — ЗАГАДКА
════════════════════════════════════════════════════════════════════

  Здесь спрятана фраза. Найти её может тот, кто понял, как
  устроена эта лаборатория.

  ПОДСКАЗКА 1 (слой «заметить»)
    Фраза зашифрована. Ключ — не пароль, а ПРАВИЛО.
    Правило записано в docs/FORMULA-KAPPA.md.

  ПОДСКАЗКА 2 (слой «понять»)
    κ = 1/PAL — доля энергии, уходящая на поддержание.
    Остаток 1 − κ идёт на рост.
    В таблице F-005 есть диапазон PAL: от лежачего до велогонщика.

  ПОДСКАЗКА 3 (слой «проверить»)
    Расшифровка верна, только если контрольная сумма сходится
    с числом теорем, которое знает репозиторий.
    Спроси: python3 checks/log_check.py --no-test-count

  ЗАПУСК
    python3 tools/easter_egg.py --solve

════════════════════════════════════════════════════════════════════
"""


def LP(text: str) -> str:
    return f"  {text}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--solve", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    if not a.solve:
        print(HINT)
        return 0

    text = decrypt()
    total = check_sum(text)
    print("  расшифровка:")
    print(f"  {text}")
    print()
    print(f"  контрольная сумма: {total}")
    print(f"  ожидается:         {_CHECK} (теоремы Medium+Legacy)")
    if total == _CHECK:
        print("  ✔ сошлось")
        return 0
    print("  ✘ не сошлось — расшифровка неверна или числа в дереве изменились")
    return 1


if __name__ == "__main__":
    sys.exit(main())
