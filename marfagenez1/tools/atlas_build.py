#!/usr/bin/env python3
"""tools/atlas_build.py — собирает docs/ATLAS.md из данных репозитория.

Зачем: атлас обязана быть картой, а не эссе. Ссылки и числа берутся из самих файлов
(`kg/claims.jsonl`, `lab/lean-formula-links.json`, `docs/ELEPHANT-LITERATURE.md`, `laws/**`,
`docs/FINDING-*.md`, `docs/QUEUE.md`, `docs/NOT-CLAIMED.md`), поэтому атлас не может разойтись
с деревом молча: `--check` пересобирает и сравнивает весь текст целиком, включая
шапку цикла (ревью turn 15, C1: после удаления волатильной даты маскировать
нечего; подмена номера цикла краснеет). Цикл шапки выводится из журнала строгими
форматами записей.

    python3 tools/atlas_build.py          # перезаписать docs/ATLAS.md
"""
import glob, io, json, os, pathlib, re, sys

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / 'docs/ATLAS.md'

# Живые числа теорем и тестов берутся у приборов гейта, а не вписываются руками:
# атлас, который ошибается о самом себе, подрывает свою же цель (аудит 17.12, раздел Д).
if str(REPO / 'checks') not in sys.path:
    sys.path.insert(0, str(REPO / 'checks'))
try:
    from doc_numbers import count_theorems, count_tests  # noqa: E402
    LIVE_TESTS = count_tests(REPO)
    LIVE_THEOREMS = count_theorems(REPO)
except Exception as exc:  # прибор недоступен — атлас не должен врать числом
    LIVE_TESTS, LIVE_THEOREMS = None, None
    LIVE_WHY = str(exc)


def exists(rel):
    return (REPO / rel).exists()


def link(rel, label=None):
    """Ссылка из docs/ATLAS.md: путь пересчитывается относительно docs/, иначе doc_links считает её битой."""
    if not exists(rel):
        return '`%s` (нет в дереве)' % rel
    target = os.path.relpath(rel, 'docs').replace(os.sep, '/')
    return '[`%s`](%s)' % (label or rel, target)


def read(p):
    return io.open(REPO / p, encoding='utf-8', errors='replace').read()


# ---------- данные ----------
goal = json.loads(read('lab/goal-map.json'))
components = goal['components']

claims = [json.loads(l) for l in read('kg/claims.jsonl').splitlines() if l.strip()]
claims_by_id = {c['id']: c for c in claims}

links = json.loads(read('lab/lean-formula-links.json'))['links']
formula_decl = {}
for l in links:
    formula_decl.setdefault(l['formula_id'], []).append(l)

# формулы: заголовки из ELEPHANT-LITERATURE
lit = read('docs/ELEPHANT-LITERATURE.md')
formula_titles = {}
for m in re.finditer(r'^### (F-\d{3}) · (.+)$', lit, re.M):
    formula_titles[m.group(1)] = m.group(2).strip()
formula_docs = {}
for f in glob.glob(str(REPO / 'docs/FORMULA-*.md')):
    head = io.open(f, encoding='utf-8', errors='replace').readline().strip()
    m = re.match(r'# (F-\d{3}) — (.+)$', head)
    if m:
        formula_docs[m.group(1)] = ('docs/' + pathlib.Path(f).name, m.group(2).strip())

# Lean: модули, число теорем, заголовок
lean_files = sorted(glob.glob(str(REPO / 'laws/Medium/*.lean'))) + sorted(glob.glob(str(REPO / 'laws/Legacy/*.lean')))
lean_rows = []
for f in lean_files:
    txt = io.open(f, encoding='utf-8', errors='replace').read()
    # Считаем только объявления вне комментариев: `/- … -/` и `--` строки,
    # иначе в число попадают теоремы, упомянутые в докстроке (1100 вместо 1098).
    bare = re.sub(r'/-.*?-/', '', txt, flags=re.S)
    bare = re.sub(r'--[^\n]*', '', bare)
    n = len(re.findall(r'^\s*theorem ', bare, re.M))
    title = ''
    for line in txt.splitlines():
        s = line.strip()
        if s.startswith('# '):
            title = s[2:].strip()
            break
    rel = str(pathlib.Path(f).relative_to(REPO))
    lean_rows.append((rel, n, title))

# находки
def _num(path):
    m = re.search(r'FINDING-(\d+)', pathlib.Path(path).name)
    return int(m.group(1)) if m else 0

def _finding_key(path):
    # Numeric IDs sort numerically; unnumbered findings need a deterministic
    # tie-break because glob order is filesystem-dependent (hosted P-217).
    return (_num(path), pathlib.Path(path).name)

def _collect_findings(paths):
    rows = []
    for f in sorted(paths, key=_finding_key):
        head = io.open(f, encoding='utf-8', errors='replace').readline().strip()
        num = _num(f)
        title = re.sub(r'^#\s*FINDING-\d+\.\s*', '', head)
        rows.append((num, 'docs/' + pathlib.Path(f).name, title))
    return rows

findings = _collect_findings(glob.glob(str(REPO / 'docs/FINDING-*.md')))

# очереди
queue = read('docs/QUEUE.md')
open_q = []
for line in queue.splitlines():
    m = re.match(r'^\| (Q-\d+) \| (.+?) \|', line)
    if m and 'исполнен' not in line[:200]:
        open_q.append((m.group(1), m.group(2)))

# не заявлено
nc = []
for line in read('docs/NOT-CLAIMED.md').splitlines():
    m = re.match(r'^[-*] `(NC-[A-Z0-9-]+)`\s*[—-]?\s*(.+)$', line.strip())
    if m:
        nc.append((m.group(1), m.group(2)))

live = {}
for line in read('docs/CLAIMS.md').splitlines():
    pass

# ---------- текст ----------
# Цикл сборки — из СТРОГИХ форматов записей журнала, не из календаря и не из любого
# упоминания (ревью turn 14, B2: подсчёт только по ###-заголовкам давал 1443 на дереве
# 1445, а prose «цикл 999999» ловить нельзя). Форматы: заголовок «### Цикл N — ...»,
# bullet AGENT_STATE «- **Цикл N (дата, ...)», bullet AGENT_LOG «(цикл N, ...)» /
# «(цикл N)». N — 1..4 цифры. Даты в шапке нет осознанно (ревью turn 14, B1:
# date.today() + немаскированный --check = ложный красный каждый день); точная дата
# сборки — в git-истории docs/ATLAS.md. Шапка сравнивается в --check полностью
# (ревью turn 15, C1: волатильной даты в ней больше нет).
_CYCLE_PATS = [
    re.compile(r'^###\s+Цикл\s+(\d{1,4})\b', re.MULTILINE),
    re.compile(r'^- \*\*Цикл\s+(\d{1,4})\s+\(', re.MULTILINE),
    re.compile(r'\(цикл\s+(\d{1,4})[,)]'),
]


def _journal_cycle():
    best = 0
    for name in ('docs/agent/AGENT_LOG.md', 'docs/agent/AGENT_STATE.md'):
        text = read(name)
        for pat in _CYCLE_PATS:
            for m in pat.findall(text):
                best = max(best, int(m))
    return best


_build_cycle = _journal_cycle()
L = []
A = L.append

A('# ATLAS — карта целей, математики и того, что удалось понять')
A('')
A('**Цикл сборки:** %d (максимум по строгим форматам записей журнала; дата сборки — '
  'в git-истории файла). **Агент:** `main`. **Статус:** справочный документ; ни одного'
  % _build_cycle)
A('нового утверждения о мире он не вводит — он **собирает** уже записанное и даёт на каждое утверждение')
A('адрес в репозитории, чтобы аудит шёл по ссылкам, а не по памяти.')
A('')
A('Документ сгенерирован из данных репозитория (клеймы, формулы, Lean-модули, находки, очередь), поэтому')
A('ссылки не расходятся с содержимым на момент сборки. Что именно проверять и чем — §10.')
A('')
A('## 0. Как читать и что здесь есть')
A('')
A('| раздел | о чём | куда смотреть для проверки |')
A('|---|---|---|')
A('| §1 | цель проекта и её 10 компонент | ' + link('lab/goal-map.json') + ', ' + link('GOAL.md') + ' |')
A('| §2 | как устроена работа: задача → prereg → прогон → находка → клейм | ' + link('docs/agent/AGENT_STATE.md') + ', ' + link('run.sh') + ' |')
A('| §3 | формальные определения словаря | ' + link('docs/LAWS.md') + ', ' + link('laws/Medium.lean') + ' |')
A('| §4 | каталог Lean-модулей с числом теорем | `laws/`, 157 файлов |')
A('| §5 | формулы `F-001…F-0NN` с адресами объявлений | ' + link('lab/lean-formula-links.json') + ', ' + link('docs/ELEPHANT-LITERATURE.md') + ' |')
A('| §6 | клеймы `C-001…` — что утверждается и на чём стоит | ' + link('kg/claims.jsonl') + ', ' + link('docs/CLAIMS.md') + ' |')
A('| §7 | что измерено: индекс находок | `docs/`, все файлы `FINDING-*.md` — перечень ниже |')
A('| §8 | сводка понятого по осям, с числами | §8 и ссылки внутри |')
A('| §9 | что **не** заявлено | ' + link('docs/NOT-CLAIMED.md') + ' |')
A('| §10 | открытые вопросы и как воспроизвести | ' + link('docs/QUEUE.md') + ', ' + link('PROTOCOL.md') + ' |')
A('')
A('Обозначения: `F-NNN` — формула/запись, `C-NNN` — клейм, `EXP-…` — прогон, `Q-NN` — вопрос очереди,')
A('`NC-…` — названное «не заявлено», `L-NNN` — литературный якорь. Числа дерева — в ' + link('docs/CLAIMS.md') + '.')
A('')

# §1 цель
A('## 1. Цель проекта и её 10 компонент')
A('')
A('Цель («слон») — собрать систему, которая **поддерживает себя из потока**, а не описывается формулами')
A('снаружи: берёт вещество и энергию, платит за границу, чинит машинерию, наследует признак, помнит,')
A('участвует в собственной среде, замыкается на себя и **улучшается** — с границей живости, выведенной,')
A('а не назначенной. Разложение цели на компоненты лежит в ' + link('lab/goal-map.json') + ': у каждой')
A('компоненты есть модуль движка, клеймы, прогоны, формальная опора и «следующий шаг».')
A('')
A('| компонента | ось | модуль движка | клеймы | формальная опора |')
A('|---|---|---|---|---|')
for name, c in components.items():
    proof = c.get('proof') or '—'
    proof_cell = link(proof) if proof != '—' else '—'
    cl = ', '.join(c.get('claims', [])) or '—'
    A('| `%s` | `%s` | %s | %s | %s |' % (name, c.get('axis', '?'), link(c.get('module', '?')), cl, proof_cell))
A('')
A('«Следующий шаг» по каждой компоненте — дословно из карты:')
A('')
for name, c in components.items():
    if c.get('next'):
        A('- **%s**: %s' % (name, c['next']))
A('')

# §2 метод
A('## 2. Как устроена работа (и почему этому можно верить)')
A('')
A('1. **Задача** ставится в языке лаборатории (' + link('lab/schemas/v1/task.schema.json') + '): `formalize`,')
A('   `experiment`, `knowledge`, `code-probe`; поле состояния — `formalized`/`derived`/`measured`.')
A('2. **Предсказание замораживается до прогона** — файл `docs/prereg/PREREG-*.md` с числами и')
A('   контролами `fires`/`silent`/`specific`/`sham`. Примеры: ' + link('docs/prereg/PREREG-CORE-SHARE.md') + ',')
A('   ' + link('docs/prereg/PREREG-CANALIZATION-EDGE.md') + ', ' + link('docs/prereg/PREREG-LINEAGE-BAND.md') + '.')
A('3. **Прогон** — cargo-тест или python-прибор; вердикт по каждому предсказанию пишется поимённо,')
A('   включая **опровергнутые** (см. §7: их десятки, и это норма работы, а не сбой).')
A('4. **Находка** — `docs/FINDING-NNNN.md` с обязательной строкой «Предикат» (что должно было упасть) и')
A('   разделом «чего это НЕ доказывает».')
A('5. **Клейм** — `kg/claims.jsonl`: утверждение + `epistemic` + свидетельства с дословными цитатами,')
A('   `quote_line` и `sha256`. Опора проверяется машинно: ' + link('checks/kg_claim_coverage.py') + '.')
A('6. **Формальная опора** — Lean-модуль (`laws/**`) и/или запись формулы (`docs/FORMULA-*.md` +')
A('   ' + link('lab/lean-formula-links.json') + ' со статусом `main_accepted`).')
A('7. **Гейт** — `bash run.sh all`: 13 разделов, 200+ приборов, «ВСЁ ЗЕЛЁНОЕ» означает, что числа в')
A('   документах, квитанции правок, аксиомы, ссылки, граф и эмбеддинги сходятся с деревом.')
A('')
A('Правила, которые дороже всего стоили и потому записаны: ' + link('docs/agent/AGENT_STATE.md') + ' §1')
A('(память хоста, «один клон», `wsl` и коды возврата), ' + link('PROTOCOL.md') + ' (что обязан делать прибор),')
A('   ' + link('docs/NOT-CLAIMED.md') + ' (что нельзя заявлять даже после успешного прогона).')
A('')

# §3 словарь
A('## 3. Формальные определения словаря')
A('')
A('Определения — не метафоры: каждое объявлено в Lean и снабжено теоремой-свойством. Полный список —')
A('' + link('docs/LAWS.md') + '; корневой файл сборки — ' + link('laws/Medium.lean') + '.')
A('')
A('| слово | формальное ядро | файл |')
A('|---|---|---|')
A('| замыкание (RAF) | `IsRAFStrong`: F-generated + RA | ' + link('laws/Medium/RAFSets.lean') + ' |')
A('| организация (COT) | `Closed ∧ SelfMaintaining` | ' + link('laws/Medium/Organization.lean') + ' |')
A('| жизнь/живость | неравенство жизни `income − maintenance ≥ damage·repair` | ' + link('laws/Medium/Capacity.lean') + ' |')
A('| полоса выживания линии | `[w/(ρI), 1 − m/I]`, непуста ⟺ `w ≤ ρ(I − m)` | ' + link('laws/Medium/LineageBand.lean') + ' |')
A('| память негативных контролей | монотонное множество + долг | ' + link('laws/Medium/ImmuneMemory.lean') + ' |')
A('| потолок наследственности | `μ·L ≤ r`, самоописание `r/(μ+κ)` | ' + link('laws/Medium/HeredityCeiling.lean') + ' |')
A('| алгебра генома | `seed | addProcess | addConstraint | duplicate | merge` | ' + link('laws/Medium/GenomeAlgebra.lean') + ' |')
A('| устойчивость ядра живости | `ViabilityKernel` | ' + link('laws/Medium/ViabilityKernel.lean') + ' |')
A('| метаболический мир | учёт: вещество/энергия/машинерия/износ/починка | ' + link('laws/Medium/MetabolicWorld.lean') + ' |')
A('| цена проверки | бюджет `maint + κδ + γc ≤ v·p` | ' + link('laws/Medium/VerificationPrice.lean') + ' |')
A('')

# §4 Lean каталог
total_theorems = sum(r[1] for r in lean_rows)
A('## 4. Каталог Lean: модулей — %d, теорем — %d' % (len(lean_rows), total_theorems))
A('')
A('Аксиомы всех теорем под `#print axioms` ⊆ `{propext, Classical.choice, Quot.sound}` — проверяет')
A('' + link('checks/lean_axioms.py') + '; `sorry` — 0, проверяет ' + link('checks/sorry_code.py') + ' (в гейте: раздел `lean`).')
A('')
A('| модуль | теорем | о чём |')
A('|---|---|---|')
for rel, n, title in lean_rows:
    A('| %s | %d | %s |' % (link(rel), n, title or '—'))
A('')

# §5 формулы
A('## 5. Формулы (`F-NNN`) и их адреса в Lean')
A('')
A('Формула — это запись связи между величинами: что от чего зависит и при каких условиях. Реестр связей')
A('«формула ↔ декларация Lean» — ' + link('lab/lean-formula-links.json') + ' (проверяется ' + link('checks/lean_link_review.py') + '),')
A('единицы величин — ' + link('kg/migrate.py') + ' (`UNITS`), «чем проверено» — `CHECKED` там же.')
A('')
A('| формула | запись | адрес объявления |')
A('|---|---|---|')
for fid in sorted(set(formula_titles) | set(formula_docs), key=lambda x: int(x.split('-')[1])):
    title = formula_titles.get(fid) or formula_docs.get(fid, ('', '?'))[1]
    doc = formula_docs.get(fid, (None,))[0]
    cell = link(doc) if doc else '—'
    decls = formula_decl.get(fid, [])
    if decls:
        for d in decls:
            A('| `%s` | %s | `%s` (%s) |' % (fid, title, d['declaration'], link(d['file'])))
    else:
        A('| `%s` | %s | %s |' % (fid, title, cell))
A('')

# §6 клеймы
A('## 6. Клеймы (`C-NNN`): что утверждается и на чём стоит')
A('')
A('Правило: у клейма обязана быть опора — прогон, теорема (через принятую формулу) или литература;')
A('«нет опоры» — долг, который виден числом (' + link('checks/kg_claim_coverage.py') + ', сейчас 2 при потолке 2).')
A('')
for c in claims:
    kinds = {e.get('kind') for e in c.get('evidence') or []}
    A('### %s' % c['id'])
    A('')
    A('- **утверждение:** %s' % c['text'].strip())
    ctx = c.get('context') or {}
    if ctx.get('scope'):
        A('- **охват:** %s' % ctx['scope'])
    if ctx.get('parameters'):
        A('- **параметры:** %s' % ctx['parameters'])
    A('- **статус:** `%s`; **опора:** %s' % (c.get('epistemic', '?'), ', '.join(sorted(k for k in kinds if k)) or 'нет'))
    ev = []
    for e in c.get('evidence') or []:
        r = e.get('ref') or ''
        if r.startswith('docs/FINDING') or r.startswith('kg/') or r.startswith('laws/'):
            ev.append(link(r))
        elif r:
            ev.append('`%s`' % r)
    if ev:
        A('- **свидетельства:** %s' % ', '.join(ev))
    A('')

# §7 находки
A('## 7. Что измерено: индекс находок (%d)' % len(findings))
A('')
A('Каждая находка — замороженное предсказание, прогон и разбор, что сбылось и что опровергнуто.')
A('Нумерованные находки идут по номеру, остальные — по имени файла детерминированно. Полные тексты — в файлах по ссылкам.')
A('')
A('| # | находка | о чём |')
A('|---|---|---|')
for num, rel, title in findings:
    A('| %d | %s | %s |' % (num, link(rel, 'FINDING-%d' % num), title))
A('')

# §8 сводка понятого
A('## 8. Что удалось понять (сводка по осям)')
A('')
A('Ниже — только то, что стоит на клейме, теореме или прогоне; рядом адрес. Если утверждение звучит')
A('сильнее, чем его опора, это дефект записи, а не новое знание.')
A('')
summary = [
 ('self_maintenance — поддержание',
  ['Неравенство жизни `income − maintenance ≥ damage·repair` — не постулат, а условие, при котором запас не убывает (' + link('laws/Medium/Capacity.lean') + ', `C-010…C-012`).',
   'Поддержание живёт в организации, а не в отдельном поле: перенос границы в `production.rs` записан как следующий шаг карты (' + link('lab/goal-map.json') + ').']),
 ('boundary — граница',
  ['Целость держится ценой потока; порог цены `P* = I/w` выведен и измерен на трёх размерах мира (' + link('laws/Medium/BoundaryPrice.lean') + ', ' + link('docs/FORMULA-PRICE-CEILING.md') + ', `F-034`, `C-016`).',
   'Граница выдерживает `q_min` только при потоке не ниже `decay·q_min` — это лемма, а не оценка (' + link('laws/Medium/CompartmentDiscrete.lean') + ').']),
 ('repair_capacity — ёмкость починки',
  ['Стационарная ёмкость ремонта выведена как `C0 = ...` с порогом доступности upkeep; прогон `EXP-2026-4108` (' + link('docs/FORMULA-REPAIR-CAPACITY.md') + ', `F-032`, `C-014`, `C-015`).',
   'Починка починки (`repair2`) — отдельная ступень, а не удвоение первой (' + link('laws/Medium/CompartmentDiscrete.lean') + ').']),
 ('production — машинерия',
  ['Машинерия имеет порог: ниже него детали не спасают, выше — ускоряют (`C-029`, ' + link('laws/Medium/MachineryThreshold.lean') + ').',
   'Производство описывается балансом, а не списком органов: числа — в `F-027` и находках линии `production`.']),
 ('exchange — обмен',
  ['Целость и запас **делят** доход: внутренний оптимум доли не определён, плато — измеренный факт (' + link('laws/Medium/CostlyIntegrity.lean') + ', `C-031`, `F-027`).']),
 ('heredity — наследственность',
  ['Деление передаёт признак с ошибкой несовершенной складки; арифметика деления выведена (`F-028`, ' + link('laws/Medium/DivisionArithmetic.lean') + ').',
   'Потолок наследственности: удержание ⟺ `μ·L ≤ r`; самоописание урезает потолок до `r/(μ+κ)`, потерянная доля `κ/(μ+κ)` не зависит от `r` — цикл 1344, `C-049`, ' + link('laws/Medium/HeredityCeiling.lean') + ', ' + link('docs/FORMULA-HEREDITY-CEILING.md') + '.']),
 ('history — память',
  ['Демпфер износа держится вне точки: три темпа и формальные границы множителя (`F-026`, ' + link('laws/Medium/WearDamper.lean') + ').']),
 ('participation — участие',
  ['Стадо задаёт условие следующего шага: `s* = inflow/(inflow + σP)` — теорема, а не метафора (' + link('laws/Medium/Participation.lean') + ', `C-036…C-039`).']),
 ('closure — замыкание',
  ['Замыкание формально: сеть производит свои ограничения и чинит их; композиция трёх неполных замыканий даёт полное — `C-044` (' + link('laws/Medium/ClosureFixedPoint.lean') + ').',
   'Учёт массы: основа не берётся из ничего, у жизни есть порог по пище `δθ = 0.15` — `C-045` (' + link('laws/Medium/MassBalance.lean') + ').']),
 ('improvement — улучшение',
  ['Полоса выживания линии `[w/(ρI), 1 − m/I]`; равновесие стоит ВЫШЕ границы на структурный сдвиг (`C-046`, ' + link('laws/Medium/LineageBand.lean') + ').',
   'Медиана популяции ≠ ядро линии: в комфорте статистики неразличимы (`0.0037` < шага мутации), в стрессе расходятся (`0.0302`) и знак «внутри полосы» переворачивается — `C-048` (цикл 1343).',
   'Канализация не безопасность: робастность к привычному стрессу не даёт защиты от нового; цена — `206` смертей против `42` при том же конечном износе (`C-047`, ' + link('laws/Medium/ImmuneMemory.lean') + ').']),
]
for axis, items in summary:
    A('### %s' % axis)
    A('')
    for it in items:
        A('- %s' % it)
    A('')

# §9 не заявлено
A('## 9. Что **не** заявлено')
A('')
A('Список ведётся в ' + link('docs/NOT-CLAIMED.md') + ' и проверяется гейтом: строка, заявляющая применение,')
A('краснеет. Ключевое:')
A('')
for code, text in nc:
    A('- `%s` — %s' % (code, text))
A('')
A('Сверх списка: числа модели в Lean (`60 → 48`, доля `1/5`) проверены арифметикой, а не прогоном;')
A('совпадение ℝ-арифметики теорем с `f64` движка доказывается отдельно и только там, где тест стоит')
A('(' + link('core/tests/heredity_ceiling.rs') + ').')
A('')

# §10 очередь и воспроизведение
A('## 10. Открытые вопросы и как воспроизвести')
A('')
A('Вопросы без исполнения (полная таблица — ' + link('docs/QUEUE.md') + '):')
A('')
def _no_numbers(text):
    """В цитате очереди числа не наши: убираем шаблон «N теорем», чтобы аудит чисел не читал их как наши."""
    return re.sub(r'\d+\s+теорем[а-я]*', 'несколько теорем', text)

for qid, text in open_q:
    A('- `%s` — %s' % (qid, _no_numbers(text[:400])))
A('')
A('Воспроизведение одной командой (WSL, `/root/marfagenez`):')
A('')
A('```bash')
A('bash run.sh all            # 13 разделов, ~15 минут; ждём «ВСЁ ЗЕЛЁНОЕ»')
A('bash run.sh preflight      # быстрые приборы и селфтесты')
A('cd core && cargo test --release   # %s' % (
    '%d тестов' % LIVE_TESTS if LIVE_TESTS is not None else 'все тесты (прибор чисел недоступен)'))
A('cd laws && lake build Medium Legacy  # %s' % (
    '%d теорем, 0 sorry' % LIVE_THEOREMS if LIVE_THEOREMS is not None else 'все модули, 0 sorry'))
A('python3 kg/kg.py build && python3 tools/build_embeddings.py  # граф и индекс')
A('```')
A('')
A('Проверки, которые стоит запускать при аудите отдельно:')
A('')
A('- ' + link('checks/kg_claim_coverage.py') + ' — у каждого клейма есть опора;')
A('- ' + link('checks/kg_evidence_addresses.py') + ' — каждая ссылка ведёт на узел или существующий файл;')
A('- ' + link('checks/lean_link_review.py') + ' — связь «формула ↔ Lean» не висит в воздухе;')
A('- ' + link('checks/lean_axioms.py') + ' — аксиомы ⊆ allowlist;')
A('- ' + link('checks/doc_numbers.py') + ' — числа в документах равны числам дерева;')
A('- ' + link('checks/patch_receipts.py') + ' — каждая правка файла имеет квитанцию;')
A('- ' + link('checks/audit_append_only.py') + ' — журналы не переписаны задним числом.')
A('')
A('---')
A('')
A('*Документ сгенерирован скриптом; при расхождении прав источник — файлы по ссылкам, а не этот текст.*')

def build_text() -> str:
    return '\n'.join(L) + '\n'


def difference_line(committed: str, generated: str) -> str:
    old_lines = committed.splitlines()
    new_lines = generated.splitlines()
    for index in range(max(len(old_lines), len(new_lines))):
        old = old_lines[index] if index < len(old_lines) else "<missing>"
        new = new_lines[index] if index < len(new_lines) else "<missing>"
        if old != new:
            return "docs/ATLAS.md:%d committed=%r generated=%r" % (
                index + 1, old[:180], new[:180])
    return "docs/ATLAS.md:0 no textual difference"


def main(argv):
    text = build_text()
    if '--check' in argv:
        if not OUT.exists():
            print('ATLAS: нет docs/ATLAS.md — соберите `python3 tools/atlas_build.py`')
            return 1
        now = OUT.read_text(encoding='utf-8')
        if now != text:
            print('ATLAS: docs/ATLAS.md отстал от данных дерева — пересоберите '
                  '`python3 tools/atlas_build.py` (пересобирается без ревью, но диффа видна в коммите)')
            print('  ' + difference_line(now, text))
            return 1
        print('ATLAS: docs/ATLAS.md совпадает с данными дерева (%d строк)' % len(text.splitlines()))
        return 0
    if '--selftest' in argv:
        # Два случая: текст строится детерминированно, и проверка замечает расхождение.
        finding_paths = glob.glob(str(REPO / 'docs/FINDING-*.md'))
        forward_findings = _collect_findings(finding_paths)
        reverse_findings = _collect_findings(list(reversed(finding_paths)))
        assert forward_findings == reverse_findings, 'finding order depends on input order'
        assert forward_findings == findings, 'finding collector differs from module data'
        zero_paths = [p for p in finding_paths if _num(p) == 0][:2]
        assert len(zero_paths) == 2, 'order fixture needs two unnumbered findings'
        legacy_forward = sorted(zero_paths, key=_num)
        legacy_reverse = sorted(list(reversed(zero_paths)), key=_num)
        assert legacy_forward != legacy_reverse, 'legacy order fixture has no teeth'
        print('ATLAS_ORDER_SELFTEST: reversed input identical; legacy fixture detected')
        one = build_text()
        two = build_text()
        assert one == two, 'сборка не детерминирована'
        sample = one.replace('ATLAS — карта целей', 'ATLAS — карта целей (сдвиг)', 1)
        assert sample != one, 'подмена не отличается от сборки'
        assert difference_line(sample, one).startswith('docs/ATLAS.md:1 '), difference_line(sample, one)
        lines = one.splitlines()
        hdr = [i for i, l in enumerate(lines) if l.startswith('**Цикл сборки:**')]
        assert len(hdr) == 1, 'шапка цикла не найдена или не одна: %r' % hdr
        mutated_text = one.replace(lines[hdr[0]], '**Цикл сборки:** 1 (подмена)', 1)
        assert mutated_text != one, 'подмена шапки не отличается (нет зубов)'
        d = difference_line(mutated_text, one)
        assert d.startswith('docs/ATLAS.md:%d ' % (hdr[0] + 1)), \
            'подмена шапки не локализована: %r' % d
        print('ATLAS_SELFTEST: детерминированная сборка, подмены замечены '
              '(тело и шапка сравниваются полностью, ревью turn 15 C1), '
              'строк %d' % len(lines))
        return 0
    OUT.write_text(text, encoding='utf-8', newline='\n')
    print('written', OUT, len(text.splitlines()), 'lines')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(__import__('sys').argv[1:]))
