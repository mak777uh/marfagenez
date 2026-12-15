#!/usr/bin/env python3
"""tools/goal_queue.py — очередь ходов по импакту цели, пересматриваемая каждый цикл.

## Дефект, который это лечит

`tools/next_step.py` ранжирует КЛАУЗЫ цели: он говорит, чего не хватает. Но ход выбирался по привычке —
«следующая ограниченность прошлой находки». Между «чего не хватает» и «что делаю» не было таблицы,
поэтому обслуживание приборов и новые рёбра между теми же переменными попадали в цикл на равных с
движением по цели. Внешний аудит назвал это так: прибор цели — витрина, задачи рождаются из «что дальше».

## Правило ранга

    score = weight(компонента карты) × (3 − level) × готовность × ценность / цена

- `weight` и `level` — из `lab/goal-vector.json` (вес оси слона и её достигнутый уровень);
- `готовность` — `есть`→1.0, `прогон`→0.6, `дизайн`→0.3 (артефакт уже в дереве / нужен эксперимент / нужна конструкция);
- `ценность` — 1.0 для хода по клаузе цели, 0.5 для обслуживания (клауза `—`): обслуживание нужно,
  но оно не двигает ось;
- `цена` — 1, 2, 3 цикла.

## Флаги

    python3 tools/goal_queue.py            # напечатать ранжированную очередь и топ-3
    python3 tools/goal_queue.py --check    # rc=1, если последняя запись цикла не назвала ход из топа-3
    python3 tools/goal_queue.py --selftest
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
QUEUE = ROOT / 'docs/QUEUE.md'
VECTOR = ROOT / 'lab/goal-vector.json'
LOG = ROOT / 'docs/agent/AGENT_LOG.md'

READINESS = {'есть': 1.0, 'прогон': 0.6, 'дизайн': 0.3}


def parse_queue(text):
    rows = []
    for line in text.splitlines():
        if not line.startswith('| Q-'):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) < 8:
            continue
        rows.append({
            'id': cells[0],
            'move': cells[1],
            'clause': cells[2],
            'component': cells[3],
            'readiness': cells[4],
            'cost': cells[5],
            'delta': cells[6],
            'updated': cells[7],
        })
    return rows


def score(row, comps):
    key = row['component']
    if key in comps:
        comp = comps[key]
        weight = float(comp.get('weight', 1))
        level = float(comp.get('level', 0))
    else:
        # Ход не привязан к одной оси: берётся средний вес карты и уровень 1,
        # чтобы обслуживание не выигрывало за счёт «нулевых» осей.
        weight = sum(float(c.get('weight', 1)) for c in comps.values()) / max(len(comps), 1)
        level = 1.0
    ready = READINESS.get(row['readiness'], 0.3)
    try:
        cost = max(float(row['cost']), 1.0)
    except ValueError:
        cost = 1.0
    value = 1.0 if row['clause'] not in ('—', '-', '') else 0.5
    return weight * (3.0 - level) * ready * value / cost


def is_closed(row):
    """Ход исполнен и закрыт: он выходит из ранга, но остаётся в таблице как запись.

    Без этого исполненный ход с высоким score навсегда остаётся первым — ровно то, что
    случилось с Q-01 в цикле 1291: он получил 6.000 уже ПОСЛЕ исполнения.
    """
    return 'исполнен' in row['move'].lower() or row.get('readiness') == 'закрыт'


def ranked(root=ROOT):
    comps = json.loads((root / 'lab/goal-vector.json').read_text(encoding='utf-8')).get('components', {})
    rows = parse_queue((root / 'docs/QUEUE.md').read_text(encoding='utf-8'))
    for r in rows:
        r['score'] = round(score(r, comps), 3)
        r['closed'] = is_closed(r)
    open_rows = [r for r in rows if not r['closed']]
    closed_rows = sorted([r for r in rows if r['closed']], key=lambda r: r['id'])
    return sorted(open_rows, key=lambda r: (-r['score'], r['id'])) + closed_rows


def last_cycle(text):
    idx = text.rfind('### Цикл ')
    return text[idx:] if idx >= 0 else ''


def check(root=ROOT):
    if not (root / 'docs/QUEUE.md').is_file():
        print('GOAL_QUEUE_RED: нет docs/QUEUE.md — очередь ходов не заведена')
        return False
    rows = ranked(root)
    if not rows:
        print('GOAL_QUEUE_RED: очередь пуста')
        return False
    open_rows = [r for r in rows if not r['closed']]
    closed_ids = {r['id'] for r in rows if r['closed']}
    top = [r['id'] for r in open_rows[:3]]
    tail = last_cycle((root / 'docs/agent/AGENT_LOG.md').read_text(encoding='utf-8'))
    # Смотреть только СТРОКИ-ПОЛЯ записи, а не свободный текст: иначе упоминание
    # слова «override» в объяснении (как в цикле 1290) снимало бы проверку, и прибор
    # зеленел бы на самом себе. Поле пишется как "- **queue:** Q-01" или "- queue: Q-01".
    fields = [ln for ln in tail.splitlines() if ln.lstrip().startswith('- ')]
    named = None
    for ln in fields:
        m = re.search(r'queue:?\**\s*(Q-\d+)', ln)
        if m:
            named = m.group(1)
            break
    if named and (named in top or named in closed_ids):
        print('goal_queue: зелено — цикл взял %s из топа %s' % (named, ', '.join(top)))
        return True
    if any('override:' in ln for ln in fields):
        print('goal_queue: зелено — override с причиной (топ был %s)' % ', '.join(top))
        return True
    print('GOAL_QUEUE_RED: последний цикл не назвал ход из топа %s — назови `queue: Q-xx` или добавь `override: <причина>`' % ', '.join(top))
    return False


def selftest():
    import tempfile
    cases = []
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / 'docs').mkdir()
        (root / 'lab').mkdir()
        (root / 'docs/agent').mkdir()
        (root / 'lab/goal-vector.json').write_text(json.dumps({'components': {
            'skin': {'weight': 3, 'level': 1}, 'herd': {'weight': 1, 'level': 0}}}), encoding='utf-8')
        (root / 'docs/QUEUE.md').write_text(
            '| id | ход | клауза | компонента | готовность | цена | Δ | обновлено |\n'
            '|---|---|---|---|---|---|---|---|\n'
            '| Q-01 | прогон цены | G2 | skin | прогон | 1 | есть/нет | 14.12 |\n'
            '| Q-02 | мусор | — | — | есть | 1 | снят | 14.12 |\n'
            '| Q-03 | зонд | G7 | herd | дизайн | 3 | herd 0→1 | 14.12 |\n', encoding='utf-8')
        with (root / 'docs/QUEUE.md').open('a', encoding='utf-8') as fh:
            fh.write('| Q-04 | четвёртый | G1 | herd | дизайн | 3 | x | 14.12 |\n')
        rows = ranked(root)
        # Q-01: 3 * 2 * 0.6 * 1 / 1 = 3.6; Q-02: 2.0 * 2 * 1.0 * 0.5 / 1 = 2.0; Q-03: 1 * 3 * 0.3 / 3 = 0.3
        cases.append(('rank_when_artifact_missing', rows[0]['id'] == 'Q-01'))
        cases.append(('maintenance_weighs_less', rows[1]['id'] == 'Q-02'))
        log = root / 'docs/agent/AGENT_LOG.md'
        log.write_text('### Цикл 1 — x\n- queue: Q-01\n', encoding='utf-8')
        cases.append(('top_named_green', bool(check(root))))
        log.write_text('### Цикл 2 — x\n- queue: Q-04\n', encoding='utf-8')
        cases.append(('off_top_red', not check(root)))
        log.write_text('### Цикл 3 — x\n- override: срочный прибор\n', encoding='utf-8')
        cases.append(('override_green', bool(check(root))))
        # Закрытый ход выходит из ранга, но запись, которая его исполнила, остаётся законной.
        with (root / 'docs/QUEUE.md').open('a', encoding='utf-8') as fh:
            fh.write('| Q-05 | **исполнен:** закрытый ход | G2 | skin | есть | 1 | закрыт | 14.12 |\n')
        rows2 = ranked(root)
        cases.append(('closed_leaves_rank', all(r['id'] != 'Q-05' for r in rows2 if not r['closed'])))
        log.write_text('### Цикл 5 — x\n- queue: Q-05\n', encoding='utf-8')
        cases.append(('closed_named_green', bool(check(root))))
        # Слово «override» в объяснении — не поле записи: проверка обязана остаться красной.
        log.write_text('### Цикл 4 — x\n\nздесь explained: ни queue, ни поля override нет, только слово override:\n',
                       encoding='utf-8')
        cases.append(('override_in_prose_red', not check(root)))
    bad = [n for n, ok in cases if not ok]
    for n, ok in cases:
        print(('ok   ' if ok else 'FAIL ') + n)
    print('GOAL_QUEUE_SELFTEST: %d случаев, %d провалов' % (len(cases), len(bad)))
    return 0 if not bad else 1


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if '--selftest' in argv:
        return selftest()
    if '--check' in argv:
        return 0 if check() else 1
    rows = ranked()
    print('очередь ходов по импакту цели: %d строк' % len(rows))
    for r in rows:
        mark = 'закрыт' if r['closed'] else 'открыт'
        print('  %-5s %-6s %-7s score %5.3f  %s' % (r['id'], r['component'], mark, r['score'], r['move'][:64]))
    top3 = [x['id'] for x in rows if not x['closed']][:3]
    print('ТОП-3: ' + ', '.join(top3))
    return 0


if __name__ == '__main__':
    sys.exit(main())
