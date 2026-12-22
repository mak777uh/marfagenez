"""Does every new finding say what it gives the elephant?

`AUTONOMY.md` §1.1a asks, before any experiment: which part of the elephant in `GOAL.md` §1a does this step
add to? Written answers live where the result lives, so each new finding carries a line

    **Слону:** ...

The rule starts on a date, and the check only applies to findings dated on or after it: older findings are
records of how the work went and are not rewritten (the project's cardinal rule about its own past).

    python3 checks/finding_elephant_line.py
"""

from __future__ import annotations

import pathlib
import re
import sys

# findings dated before this day are history and are not rewritten
RULE_DATE = '2026-11-19'
MARKER = '**Слону:**'

#: Номера находок, с которых правило действует ПРИ ЛЮБОМ формате даты. Дефект (цикл 1405,
#: аудит софта производства): plain «Дата:» без bold-маркеров не матчится regex и файл
#: молча пропускается — так FINDING-2212/2213 ушли от линии «Слону». Лазейка закрыта
#: храповиком по номеру: FINDING-2214 — первая находка полного формата; старая история
#: (номера меньше) не переписывается и ведётся прежним правилом (bold-дата + RULE_DATE).
RULE_NUMBER = 2214

#: дата в ЛЮБОМ формате (с bold-маркерами или без) — только для новых находок
DATE_ANY_RE = re.compile(r'(?:\*\*)?Дата:(?:\*\*)?\s*(\d{4}-\d{2}-\d{2})')
NUM_RE = re.compile(r'FINDING-(\d+)')


def main(argv: list[str]) -> int:
    root = pathlib.Path(__file__).resolve().parent.parent
    docs = root / 'docs'
    checked = 0
    missing = []
    for p in sorted(docs.glob('FINDING-*.md')):
        text = p.read_text(encoding='utf-8')
        num = NUM_RE.search(p.name)
        number = int(num.group(1)) if num else 0
        if number >= RULE_NUMBER:
            # новые находки: правило действует при ЛЮБОМ формате даты; отсутствие
            # читаемой даты — дефект оформления, а не способ уйти от проверки
            checked += 1
            if not DATE_ANY_RE.search(text):
                missing.append(p.name + ' (не читается дата)')
            elif MARKER not in text:
                missing.append(p.name)
            continue
        m = re.search(r'\*\*Дата:\*\*\s*(\d{4}-\d{2}-\d{2})', text)
        if not m:
            continue
        if m.group(1) < RULE_DATE:
            continue
        checked += 1
        if MARKER not in text:
            missing.append(p.name)

    if not checked:
        print(f'  ok    no findings dated {RULE_DATE} or later yet')
        print()
        print('Правило действует на новые находки; пока их нет.')
        return 0

    if missing:
        for name in missing:
            print(f'  WRONG {name} has no «{MARKER}» line (AUTONOMY.md §1.1a)')
        print()
        print(f'РАСХОЖДЕНИЙ: {len(missing)}')
        return 1

    print(f'  ok    all {checked} findings dated {RULE_DATE}+ say what they give the elephant')
    print()
    print('Проверка пройдена.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
