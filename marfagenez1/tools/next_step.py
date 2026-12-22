#!/usr/bin/env python3
"""tools/next_step.py — какой шаг ближе к слону: ранжирование клауз docs/GOAL-CLAUSES.md.

## Дефект, который это лечит

Циклы 1275–1283 выбирались по привычке: следующая названная ограниченность прошлой находки. Это локальный
подъём в пространстве параметров, а не движение к цели. Таблица клауз (`docs/GOAL-CLAUSES.md`) переводит
цель в статусы и ближайшие ходы; этот инструмент их ранжирует и проверяет, что очередной цикл не ушёл в
сторону.

## Правило ранга

    ранг = вес(статус) / цена(ход)

где вес: none→partial = 2, partial→proven = 3 (закрыть уже стоящий механизм дешевле и полезнее), а цена
берётся из колонки «ближайший ход»: 1 — одна связь/множитель, 2 — новый механизм, 3 — новый мир.

## Флаги

    python3 tools/next_step.py            # напечатать ранжированный список и топ
    python3 tools/next_step.py --check    # rc=1, если последний цикл журнала не назвал ни одну клаузу из топа-3
    python3 tools/next_step.py --selftest
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLAUSES = ROOT / 'docs/GOAL-CLAUSES.md'
LOG = ROOT / 'docs/agent/AGENT_LOG.md'

# Цена хода по ключевому слову в колонке «ближайший ход»: чем больше, тем дороже.
COST = {'множитель': 1, 'одна связь': 1, 'связь': 1, 'новый механизм': 2, 'механизма': 2, 'мир': 3}


def parse(text):
    rows = []
    for line in text.splitlines():
        if not line.startswith('| **G'):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) < 7:
            continue
        gid = re.search(r'\*\*(G\d+)\*\*', cells[0])
        if not gid:
            continue
        rows.append({
            'id': gid.group(1),
            'centrality': int(cells[2]),
            'clause': cells[1],
            'status': cells[3].strip('*').lower(),
            'evidence': cells[4],
            'mover': cells[5],
            'blocker': cells[6],
        })
    return rows


def cost_of(mover):
    low = mover.lower()
    for k, v in sorted(COST.items(), key=lambda kv: -len(kv[0])):
        if k in low:
            return v
    return 2


def ranked(rows):
    out = []
    for r in rows:
        if r['status'] == 'proven':
            continue
        weight = 3 if r['status'] == 'partial' else 2
        c = cost_of(r['mover'])
        out.append((weight * r["centrality"] / c, r))
    return sorted(out, key=lambda p: -p[0])


def top_ids(rows, n=3):
    return [r['id'] for _, r in ranked(rows)[:n]]


def check(root):
    text = CLAUSES.read_text(encoding='utf-8')
    rows = parse(text)
    if not rows:
        return ['NEXT_STEP_RED: в docs/GOAL-CLAUSES.md не разобрано ни одной клаузы — проверка не может сработать']
    blind = [r['id'] for r in rows if r.get('centrality', 0) == 0 and r['status'] != 'proven']
    if blind:
        print('NEXT_STEP_INFO: слепые зоны метрики (центр 0, вне топа без override): ' + ', '.join(blind))
    want = top_ids(rows)
    if not LOG.exists():
        return ['NEXT_STEP_RED: нет журнала циклов']
    log = LOG.read_text(encoding='utf-8')
    # Последний цикл: от последнего заголовка до конца файла.
    idx = log.rfind('### Цикл ')
    tail = log[idx:] if idx >= 0 else ''
    if not tail:
        return ['NEXT_STEP_RED: в журнале нет записей о циклах']
    import re as _re
    if any(_re.search(rf'\b{cid}\b', tail[:2500]) for cid in want):
        return []
    if 'override:' in tail:
        return []
    return [
        'NEXT_STEP_RED: последний цикл не назвал ни одну клаузу из топа ' + ', '.join(want) +
        ' — либо назови клаузу в записи цикла, либо добавь override: <причина>'
    ]


def selftest():
    import tempfile
    global CLAUSES, LOG
    cases = []
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / 'docs').mkdir()
        head = ['| id | клауза | центр | статус | свидетельство | ближайший ход | блокер |',                '|---|---|---|---|---|---|---|']
        body = [
            '| **G1** | a | 3 | **proven** | — | — | — |',
            '| **G2** | b | 3 | **partial** | — | одна связь | — |',
            '| **G6** | c | 2 | **none** | — | новый механизм | — |',
        ]
        (root / 'docs/GOAL-CLAUSES.md').write_text('\n'.join(head + body) + '\n', encoding='utf-8')
        old_c, old_l = CLAUSES, LOG
        CLAUSES, LOG = root / 'docs/GOAL-CLAUSES.md', root / 'docs/agent/AGENT_LOG.md'
        (root / 'docs/agent').mkdir()
        # 1. журнала нет — краснеет
        cases.append(('no_log_red', bool(check(root))))
        # 2. цикл называет клаузу из топа — зелено (G2 весит 3/1 = 3, G6 — 2/2 = 1)
        LOG.write_text('### Цикл 1 — x\n- **target:** G2\n', encoding='utf-8')
        cases.append(('named_green', not check(root)))
        # 3. цикл не называет — краснеет
        LOG.write_text('### Цикл 1 — x\n- **target:** skin\n', encoding='utf-8')
        cases.append(('unnamed_red', bool(check(root))))
        # 4. override с причиной — зелено
        LOG.write_text('### Цикл 1 — x\n- **target:** skin\n- override: срочный гейт\n', encoding='utf-8')
        cases.append(('override_green', not check(root)))
        # 5. пустая таблица — краснеет, а не молчит
        CLAUSES.write_text('ничего\n', encoding='utf-8')
        cases.append(('empty_red', bool(check(root))))
        CLAUSES, LOG = old_c, old_l
    bad = [n for n, ok in cases if not ok]
    for n, ok in cases:
        print(('OK   ' if ok else 'FAIL ') + n)
    print(f'NEXT_STEP_SELFTEST: {len(cases)} cases, {len(bad)} failures')
    return 0 if not bad else 1


def main():
    if '--selftest' in sys.argv:
        return selftest()
    rows = parse(CLAUSES.read_text(encoding='utf-8'))
    if '--check' in sys.argv:
        problems = check(ROOT)
        for p in problems:
            print(p)
        return 1 if problems else 0
    print('ранг | клауза | статус | ближайший ход')
    for score, r in ranked(rows):
        print(f"{score:4.2f} | {r['id']} | {r['status']} | {r['mover'][:70]}")
    print('топ:', ', '.join(top_ids(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
