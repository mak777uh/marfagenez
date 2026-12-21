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

Score сам по себе ещё не порядок. Сверху стоит **класс** хода: сначала те, что двигают расстояние
(у хода есть компонента карты с `level < 3`), затем обслуживание. Иначе обслуживание с клаузой `—`
получает средний вес карты и уровень `1` и легально перебивает движение: цикл 1309 показал ровно это
(`Q-04` 2.000, `Q-06` 2.000, `Q-10` 0.600 выше `Q-27` 0.500 и `Q-25` 0.150). `--check` поэтому требует
назвать ход из топа **двигающих**, а обслуживание берётся только с `override:`.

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
EXECUTED_RE = re.compile(r'\bисполнен(?:а|о|ы)?\b', re.IGNORECASE)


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


def moves_distance(row, comps):
    """Ход двигает расстояние, только если у него есть компонента карты ниже уровня 3.

    Обслуживание (клауза `—`) и ходы по компонентам, уже стоящим на 3, расстояния не меняют:
    уровень 3 — потолок карты, и прибавка там невозможна.
    """
    key = row['component']
    if key not in comps:
        return False
    return float(comps[key].get('level', 0)) < 3.0


def is_closed(row):
    """Ход исполнен и закрыт: он выходит из ранга, но остаётся в таблице как запись.

    Без этого исполненный ход с высоким score навсегда остаётся первым — ровно то, что
    случилось с Q-01 в цикле 1291: он получил 6.000 уже ПОСЛЕ исполнения.
    """
    # Граница: это не разбор естественного языка. Отрицание «не исполнен»
    # по-прежнему считается закрытым (0 таких строк на 21.12); явный readiness
    # остаётся авторитетным состоянием. Word-boundary отсекает «исполнение».
    return bool(EXECUTED_RE.search(row['move'])) or row.get('readiness') == 'закрыт'


def ranked(root=ROOT):
    comps = json.loads((root / 'lab/goal-vector.json').read_text(encoding='utf-8')).get('components', {})
    rows = parse_queue((root / 'docs/QUEUE.md').read_text(encoding='utf-8'))
    for r in rows:
        r['score'] = round(score(r, comps), 3)
        r['closed'] = is_closed(r)
        r['moves'] = moves_distance(r, comps)
        key = r['component']
        r['delta_units'] = (round(float(comps[key].get('weight', 1)) * (3.0 - float(comps[key].get('level', 0))), 2)
                            if r['moves'] else 0.0)
    open_rows = [r for r in rows if not r['closed']]
    closed_rows = sorted([r for r in rows if r['closed']], key=lambda r: r['id'])
    moving = sorted([r for r in open_rows if r['moves']], key=lambda r: (-r['score'], r['id']))
    upkeep = sorted([r for r in open_rows if not r['moves']], key=lambda r: (-r['score'], r['id']))
    return moving + upkeep + closed_rows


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
    moving_top = [r['id'] for r in open_rows if r['moves']][:3]
    lead = moving_top or top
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
    if named and (named in lead or named in closed_ids):
        print('goal_queue: зелено — цикл взял %s из топа двигающих %s' % (named, ', '.join(lead)))
        return True
    if named and named in top:
        print('GOAL_QUEUE_RED: %s — обслуживание, а открытые ходы %s двигают расстояние: '
              'возьми один из них или добавь `override: <причина>`' % (named, ', '.join(lead)))
        return False
    if any('override:' in ln for ln in fields):
        print('goal_queue: зелено — override с причиной (топ двигающих был %s)' % ', '.join(lead))
        return True
    print('GOAL_QUEUE_RED: последний цикл не назвал ход из топа двигающих %s — назови `queue: Q-xx` или добавь `override: <причина>`' % ', '.join(lead))
    return False


def selftest():
    import tempfile
    cases = []
    cases.append(('noun_execution_stays_open', not is_closed({'move': '**исполнение** откладывается', 'readiness': 'дизайн'})))
    cases.append(('executed_feminine_closes', is_closed({'move': '**охрана исполнена (1329):**', 'readiness': 'есть'})))
    cases.append(('executed_neuter_closes', is_closed({'move': '**исполнено (1340):**', 'readiness': 'прогон'})))
    cases.append(('executed_plural_closes', is_closed({'move': '**кэши исполнены (1402):**', 'readiness': 'есть'})))
    cases.append(('executed_half_preserved', is_closed({'move': '**исполнен наполовину (1302):**', 'readiness': 'есть'})))
    cases.append(('readiness_closed_without_keyword', is_closed({'move': 'обычный текст', 'readiness': 'закрыт'})))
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
        # Q-01: 3 * 2 * 0.6 * 1 / 1 = 3.6; Q-02: 2.0 * 2 * 1.0 * 0.5 / 1 = 2.0; Q-03/Q-04: 1 * 3 * 0.3 / 3 = 0.3
        cases.append(('rank_when_artifact_missing', rows[0]['id'] == 'Q-01'))
        # Класс: обслуживание с бо́льшим score (2.0) стоит НИЖЕ двигающих с 0.3.
        cases.append(('moving_before_maintenance', [r['id'] for r in rows[:3]] == ['Q-01', 'Q-03', 'Q-04']
                      and rows[3]['id'] == 'Q-02'))
        cases.append(('maintenance_has_no_delta', rows[3]['moves'] is False and rows[3]['delta_units'] == 0.0))
        cases.append(('moving_delta_is_weight_times_gap', rows[0]['delta_units'] == 6.0))
        log = root / 'docs/agent/AGENT_LOG.md'
        log.write_text('### Цикл 1 — x\n- queue: Q-01\n', encoding='utf-8')
        cases.append(('top_named_green', bool(check(root))))
        # Обслуживание в топе общего ранга, но не в топе двигающих — красное без override.
        log.write_text('### Цикл 2 — x\n- queue: Q-02\n', encoding='utf-8')
        cases.append(('maintenance_named_red', not check(root)))
        log.write_text('### Цикл 3 — x\n- queue: Q-09\n', encoding='utf-8')
        cases.append(('off_top_red', not check(root)))
        log.write_text('### Цикл 4 — x\n- override: срочный прибор\n', encoding='utf-8')
        cases.append(('override_green', bool(check(root))))
        # Закрытый ход выходит из ранга, но запись, которая его исполнила, остаётся законной.
        with (root / 'docs/QUEUE.md').open('a', encoding='utf-8') as fh:
            fh.write('| Q-05 | **исполнен:** закрытый ход | G2 | skin | есть | 1 | закрыт | 14.12 |\n')
        rows2 = ranked(root)
        cases.append(('closed_leaves_rank', all(r['id'] != 'Q-05' for r in rows2 if not r['closed'])))
        log.write_text('### Цикл 5 — x\n- queue: Q-05\n', encoding='utf-8')
        cases.append(('closed_named_green', bool(check(root))))
        # Слово «override» в объяснении — не поле записи: проверка обязана остаться красной.
        log.write_text('### Цикл 6 — x\n\nздесь explained: ни queue, ни поля override нет, только слово override:\n',
                       encoding='utf-8')
        cases.append(('override_in_prose_red', not check(root)))
    # Очередь без двигающих ходов: тогда обслуживание и есть единственный ход, и оно зелено.
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / 'docs').mkdir()
        (root / 'lab').mkdir()
        (root / 'docs/agent').mkdir()
        (root / 'lab/goal-vector.json').write_text(json.dumps({'components': {
            'skin': {'weight': 3, 'level': 3}}}), encoding='utf-8')
        (root / 'docs/QUEUE.md').write_text(
            '| id | ход | клауза | компонента | готовность | цена | Δ | обновлено |\n'
            '|---|---|---|---|---|---|---|---|\n'
            '| Q-02 | мусор | — | — | есть | 1 | снят | 14.12 |\n', encoding='utf-8')
        (root / 'docs/agent/AGENT_LOG.md').write_text('### Цикл 1 — x\n- queue: Q-02\n', encoding='utf-8')
        cases.append(('upkeep_only_queue_green', bool(check(root))))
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
        delta = ('-%.0f' % r['delta_units']) if r['moves'] else '  —'
        print('  %-5s %-10s %-7s score %5.3f Δ %-4s %s' % (r['id'], r['component'], mark, r['score'], delta, r['move'][:56]))
    open_rows = [x for x in rows if not x['closed']]
    top3 = [x['id'] for x in open_rows if x['moves']][:3] or [x['id'] for x in open_rows][:3]
    print('ТОП-3 двигающих: ' + ', '.join(top3))
    return 0


if __name__ == '__main__':
    sys.exit(main())
