#!/usr/bin/env python3
import hashlib
"""migrate.py — collect nodes for the knowledge graph.

Sources:
  kg/claims.jsonl                      hand-written claims (legacy, kept as input)
  docs/ELEPHANT-LITERATURE.md          formula records `### F-NNN · title`
  kg/archived-runs.jsonl               archived-run nodes (P-206: restored support,
                                       era pre-convention, trace: none)
  results/*/run-*.json                 experiment records

Output: kg/nodes.jsonl  (one node per line, append-only by nature: rebuilt deterministically)
"""
import glob
import json
import pathlib
import re
import shlex

ROOT = pathlib.Path(__file__).resolve().parent.parent
KG = ROOT / "kg"

UNITS = {
    # F-034: порог цены замыкания P* = I/w (EXP-CWPSTAR). P* — отношение потока к износу,
    # поэтому его размерность — энергия на единицу целости; w и I входят только отношением.
    "F-034": {"I": "энергия/шаг", "w": "1/шаг, доля целости за шаг", "P": "энергия/RU_q",
              "q_min": "RU_q", "surplus": "энергия/шаг", "decay": "1/шаг",
              "P_star": "энергия/RU_q", "S": "энергия", "t": "шаг"},
    # F-035: организация (COT). Величины теоретико-множественные: размерностей нет, поэтому
    # единицы объявлены категориями (как у F-010/F-031), чтобы checked-запись была честной,
    # а не пустой. Предикаты помечены как Prop, а не как «1»: это не число.
    "F-035": {"N": "сеть (список реакций)", "C": "множество молекул", "M": "молекула",
              "r": "реакция, шт", "Organization": "предикат (Prop)", "Closed": "предикат (Prop)",
              "SelfMaintaining": "предикат (Prop)",
              # Прибор единиц читает ЛЮБОЙ символ из latex, а в записи COT рядом с величинами
              # стоят три имени, которые величинами не являются: имя формализма и две
              # переменные квантора/поле структуры. Объявлены явно — «нет в таблице» и
              # «не величина» это разные вещи, и вторая должна быть записана.
              "COT": "формализм (COT, L-042) — не величина",
              "m": "молекула (переменная квантора, как M)",
              "rxn": "список реакций сети (поле N.rxn), шт"},
    # F-001: lambda и delta входят только произведением alpha = lambda*delta (1/с²);
    # по данным о смертности наблюдаемо только произведение, не множители.
    # F-032: стационарная ёмкость ремонта (EXP-2026-4108 v2, SUB-S3-formulas-v2-1).
    # E — поток энергии (мощность), не запас; cR — цена поддержания единицы ёмкости.
    "F-032": {
        "C0": "RU_C", "Cmin": "RU_C", "tau": "с", "gamma": "1/с", "d": "1",
        "E": "энергия/с, optional capacity-upkeep model",
        "cR": "энергия/(с·RU_C), optional capacity-upkeep price",
        "cR*C": "энергия/с, optional capacity-upkeep",
        "p_q": "энергия/RU_q, price per restored boundary integrity",
        "done": "RU_q/шаг, restored boundary integrity per step",
        "q_decay": "1/шаг, fraction per step", "repair_scale": "RU_q/(RU_C·шаг)",
        "C": "RU_C", "q": "RU_q", "q_min": "RU_q",
        "income": "энергия/шаг", "maintenance": "энергия/шаг",
        "D": "1, уровень повреждения (damage) в дискретном ledger — аналог непрерывного d",
        "n": "индекс шага дискретного времени, 1",
        "p_C": "энергия/(с·RU_C), цена capacity-upkeep в optional-модели (в текущем Rust НЕ списывается)",
        "repair_cost": "энергия/RU_q, синоним p_q"
    },
    "F-001": {"H": "1", "T": "s", "mu": "1/s", "lambda": "1/с", "delta": "1/с", "mu0": "1/s",
              "alpha": "1/с²", "t": "s"},
    # F-004 размерно недоопределена, пока не объявлено, что такое n и p; каноническая
    # интерпретация (масса в г, доля безразмерна) дана в docs/UNITS-AUDIT.md §5.
    "F-004": {"приход": "Дж/с", "расход": "Дж/с", "f0": "Дж/с", "mu": "Дж/(с·г)",
              "n": "г", "kappa": "Дж/(с·г²)", "p": "1", "c_y": "Дж/г", "sigma": "1", "f": "г/с"},
    "F-002": {"D": "1", "h": "1", "delta": "1/с", "T": "с", "D_star": "1"},
    # F-005 / F-021: правило kappa. E и J_A — энергии и потоки (Дж, Дж/с), kappa — доля (1).
    # Сумма ветвей равна исходной величине, значит размерности совпадают по построению.
    "F-005": {"энергия": "Дж", "E": "Дж", "kappa": "1"},
    "F-021": {"J_A": "Дж/с", "J_M": "Дж/с", "kappa": "1"},
    # F-015 / F-028: sizer/adder/timer. s — размер (мкм), a — безразмерный коэффициент,
    # b — прибавка за цикл (мкм). Устойчивость требует |a| < 2 — это и есть безразмерность.
    "F-015": {"s_d": "мкм", "s_b": "мкм", "a": "1", "b": "мкм", "sigma": "мкм"},
    "F-028": {"s_d": "мкм", "s_b": "мкм", "a": "1", "b": "мкм", "CV_s": "1", "CV_h": "1", "CV": "1"},
    # F-018: показатель нелинейности. eps и x безразмерны (нормированные отклонения), a — 1.
    "F-018": {"eps": "1", "x": "1", "a": "1", "k": "1", "b": "1 (тот же масштаб, что a)"},
    # F-027: цена роста. A — площадь (м²), k_inc — м²/(с·концентрация), gamma — 1/с.
    "F-027": {"A": "м²", "t": "с", "d": "1", "k_inc": "м²/(с·концентрация)", "gamma": "1/с",
              "P": "1", "c": "1", "cvc": "концентрация", "q_min": "единицы состояния", "V": "м³"},
    "F-003": {"D": "1", "lambda": "1/с", "mu0": "1/s", "delta": "1/s", "h": "1"},
    # F-007 / F-017: порог ошибок Эйгена. Все величины безразмерные: sigma — превосходство
    # (отношение приспособленностей), q — точность копирования на основание, nu — длина генома
    # в основаниях (счётная). L_max — это же nu, а не отдельная величина (docs/UNITS-AUDIT.md §6).
    "F-007": {"sigma": "1", "q": "1", "nu": "1", "L_max": "1"},
    "F-017": {"sigma": "1", "q": "1", "nu": "1", "mu_c": "1"},
    # F-006 / F-019: критерий Chao. Pi — время повреждения (с), lambda — темп (1/с);
    # произведение безразмерно, порог 1/6 тоже. Граница — линия lambda = (1/6)/Pi.
    # F-006: кроме порога Pi*lambda, запись содержит масштаб у складки: h_c — критическая доля
    # удержания (безразмерна), T_senescence — время (год), dD*/dh — приращение доли на единицу h (1).
    "F-006": {"Pi": "с", "lambda": "1/с", "a": "1", "Pi_lambda": "1",
              "h_c": "1", "T_senescence": "год", "D_star": "1", "dD_dh": "1", "N": "шт (число)"},
    "F-019": {"Pi": "с", "lambda": "1/с", "a": "1", "Pi_lambda": "1"},
    # F-014: порог полосы — типичный максимум N гауссовых шумов; sigma_g в долях, N счёт.
    # 0,37 — не редкое событие: превышение ≈ 0,5–0,63 по построению (docs/UNITS-AUDIT.md §8).
    "F-014": {"delta_c": "1", "sigma_g": "1", "N": "1"},
    # F-020: Гомпертц/Макегам. Интенсивность смертности — 1/год; alpha — 1/год;
    # alpha·x безразмерно при x в годах; t_d = ln2/alpha — годы (docs/UNITS-AUDIT.md §9).
    "F-020": {"mu": "1/год", "R": "1/год", "mu0": "1/год", "alpha": "1/год", "x": "год",
              "t_d": "год"},
    "F-022": {"C": "множество вершин, шт", "indeg": "шт", "outdeg": "шт", "scc": "доля вершин, 1", "c": "вершина (шт)"},
    "F-023": {"S": "1", "v": "1", "c": "1", "y": "1", "w": "1", "l": "единицы потока", "u": "единицы потока",
              "d": "дифференциал (оператор производной), 1", "t": "с, время в производной d(wᵀx)/dt"},
    "F-024": {"K": "множество состояний", "V": "множество состояний", "F": "отображение шага, 1",
              "alpha": "доля дохода, 1", "band": "доля дохода, 1", "q_min": "единицы состояния", "t": "с", "w": "единицы состояния", "x": "единицы состояния",
              "A_self": "множество действий самого организма (action set)", "U": "множество внешних воздействий (uncertainty set)",
              "f": "отображение динамики шага, 1", "u": "внешнее воздействие, элемент U"},
    "F-025": {"X": "1", "I_env": "bit", "I_ind": "bit", "I_col": "bit", "t": "шаг (шт)",
              "E": "1, случайная величина среды", "M": "1, случайная величина памяти индивида",
              "C": "1, случайная величина коллективных переменных", "Y": "1, случайная величина выхода/будущего состояния",
              "Z": "1, кортеж разбиения (E,M,C)"},
    "F-029": {"r": "1/с", "x": "состояние, 1", "eps": "параметр несовершенства, 1",
              "a": "1/с", "b": "1/с", "c": "1/с",
              "Delta_r": "1/с — ширина по параметру, ~ eps^(2/3)",
              "Delta_x": "1 — сдвиг по состоянию, ~ eps^(1/3)"},
    # F-012: уравнение Прайса. w — приспособленность (безразмерная), z — признак в своих единицах,
    # поэтому ковариация делится на среднюю приспособленность и даёт единицы признака.
    "F-012": {"z": "единицы признака", "w": "1", "Delta_z": "единицы признака",
              "Cov": "единицы признака", "w_bar": "1"},
    # F-016: цена страховки. lambda — интенсивность (1/с), sigma^2 — её дисперсия (1/с^2);
    # sigma^2/lambda^2 безразмерно, поэтому логарифмы сравнимы.
    "F-016": {"lambda_s": "1/с", "lambda_bar": "1/с", "sigma2": "1/с²"},
    # F-011: эко-подпись — разность откликов, безразмерная (доли/индексы).
    "F-011": {"Delta_R": "1", "R_original": "1", "R_modified": "1"},
    # F-013: цепь рождения–смерти с шагом ±1. p и q — вероятности перехода за шаг (безразмерны),
    # поэтому rho = p/q безразмерно, а стационарное распределение pi(i) — вероятности.
    # Медиана m — индекс состояния (счётчик), а не величина с размерностью.
    "F-013": {"p": "1", "q": "1", "rho": "1", "pi": "1", "m": "шт", "n": "шт (номер состояния)"},
    # F-030: три метрики открытости, у каждой СВОЯ единица — поэтому запись не сводится к одной.
    # Левенштейн — число правок (шт), энтропия Шеннона — биты, сложность Колмогорова — биты.
    "F-030": {"L": "шт (правок)", "H": "бит", "K": "бит", "novelty": "шт", "diversity": "бит",
              "complexity": "бит", "MODES": "множество метрик (не величина)"},
    # F-010/F-031 — теоретико-множественные записи: все величины — множества/отношения,
    # размерностей нет; единицы объявлены как категории, чтобы checked-запись была честной.
    "F-010": {"R_prime": "множество реакций", "R": "множество реакций",
              "F": "множество молекул (food set)", "r": "реакция, шт"},
    "F-031": {"P": "множество процессов, шт", "q": "единицы состояния",
              "q_min": "единицы состояния", "w": "единицы состояния"},
    # F-036: потолок наследственности. μ и κ — доли на поколение (1/поколение); L измеряется в
    # символах; r — снятые ошибки за поколение. Отношения r/μ и r/(μ+κ) снова дают символы, а доли
    # потерь и верных копий безразмерны. Предикаты помечены как Prop: это не числа.
    "F-036": {"μ": "1/поколение (доля ошибочных символов)", "L": "символ, шт",
              "r": "ошибок/поколение", "κ": "1/поколение (цена содержания починки на символ)",
              "σ": "1 (фактор превосходства мастер-последовательности)",
              "μ·L": "ошибок/поколение", "r/μ": "символ, шт", "r/(μ+κ)": "символ, шт",
              "κ/(μ+κ)": "1", "exp(−μ·L)": "1 (доля верных копий)",
              "maintainable": "предикат (Prop)", "selfMaintainable": "предикат (Prop)",
              "ceiling": "символ, шт", "selfCeiling": "символ, шт", "errFlux": "ошибок/поколение",
              "selfFlux": "ошибок/поколение", "faithful": "1 (доля верных копий)",
              "repair_G": "ошибок/поколение (мощность починки самого описания)"},
}
CHECKED = {
    # F-034: doc-check по docs/FORMULA-PRICE-CEILING.md; прогон — EXP-CWPSTAR.
    "F-034": {"kind": "doc", "ref": "docs/FORMULA-PRICE-CEILING.md"},
    # F-035: проверка — теоремы laws/Medium/Organization.lean (43 theorem, 0 sorry); адреса
    # объявления и дословные цитаты — docs/FORMULA-COT-ORGANIZATION.md. Прогона нет и не нужно:
    # это определение, а не закон о мире (ORG-KG, находка B8).
    "F-035": {"kind": "doc", "ref": "docs/FORMULA-COT-ORGANIZATION.md"},
    # F-036: doc-check по docs/FORMULA-HEREDITY-CEILING.md; прогона нет (κ в движке не
    # параметризован), сверка арифметики в f64 — core/tests/heredity_ceiling.rs.
    "F-036": {"kind": "doc", "ref": "docs/FORMULA-HEREDITY-CEILING.md"},
    "F-001": {"kind": "run", "ref": "FINDING-297"},
    "F-003": {"kind": "run", "ref": "FINDING-309"},
    "F-022": {"kind": "run", "ref": "EXP-CLOSURE-MEASURE"},
    "F-023": {"kind": "run", "ref": "EXP-PRICE-KINKS"},
    # doc/literature checks per MSG-MAIN-KG-DOC-CHECKED-20261129-01:
    # run-verification via S3-formulas-v2 was NOT performed for any of these.
    "F-010": {"kind": "doc", "ref": "docs/FORMULA-RAF.md"},
    "F-015": {"kind": "doc", "ref": "docs/FORMULA-ADDER.md"},
    "F-031": {"kind": "literature", "ref": "docs/FORMULA-VIABILITY-GRAPH.md"},
    # F-032: doc-check по docs/FORMULA-REPAIR-CAPACITY.md; Lean-воспроизведение — SUB-S3-formulas-v2-1.
    "F-032": {"kind": "doc", "ref": "docs/FORMULA-REPAIR-CAPACITY.md"},
    "F-024": {"kind": "none", "ref": ""},
    "F-025": {"kind": "none", "ref": ""},
    "F-029": {"kind": "none", "ref": ""},
}


def claims():
    out = []
    p = KG / "claims.jsonl"
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        node = json.loads(line)
        node.setdefault("kind", "claim")
        node.setdefault("context", {"scope": "unspecified"})
        out.append(node)
    return out


ARCHIVED_RUNS = KG / "archived-runs.jsonl"


CARGO_TESTS = KG / "cargo-tests.jsonl"


def cargo_tests():
    """Прогоны в cargo-тестах как узлы-эксперименты (цикл 1293, Q-05).

    Почему это отдельный источник, а не results/: линия production меряет мир тестом
    (cargo test --lib с именем теста), и прогон живёт в core/src/production.rs, а не в
    results/. Без такого узла клейм линии структурно не мог стать опёртым, и 495
    находок упирались в 16 клеймов.

    Узел объявляет: test (имя функции), file (где она лежит), commit (коммит, где тест
    введён), finding (находка, чей предикат он исполняет). Существование теста проверяет
    checks/kg_claim_coverage.py: объявление без теста опорой не считается — иначе это была
    бы подпись, а не прогон.
    """
    out = []
    if not CARGO_TESTS.is_file():
        return out
    for line in CARGO_TESTS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        node = json.loads(line)
        node.setdefault("kind", "experiment")
        node.setdefault("runner", "cargo_test")
        node.setdefault("epistemic", "established")
        node.setdefault("context", {"scope": "детерминированный мир core/src/production.rs, прогон cargo test --lib"})
        out.append(node)
    return out


def archived_runs():
    """Конвенция archived-run (P-206): восстановленная опора прогонов эпохи до
    конвенции results/. Это НЕ машинный след: `trace: none`, вердикт-числа
    транскрибированы из FINDING дословно с `quote_line`; сверяет транскрипцию
    `checks/kg_claim_coverage.py` (K3), а не эта сборка."""
    out = []
    if not ARCHIVED_RUNS.is_file():
        return out
    for line in ARCHIVED_RUNS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        node = json.loads(line)
        node.setdefault("kind", "archived_run")
        node.setdefault("context", {"scope": "восстановленная опора, эпоха до конвенции results/"})
        out.append(node)
    return out


def formulas():
    path = ROOT / "docs" / "ELEPHANT-LITERATURE.md"
    text = path.read_text(encoding="utf-8")
    out = []
    pattern = re.compile(r"^### (F-\d{3}) · (.+?)$", re.M)
    marks = list(pattern.finditer(text))
    for i, m in enumerate(marks):
        fid, title = m.group(1), m.group(2).strip()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[m.end():end]
        latex = ""
        fm = re.search(r"```[a-z]*\n(.*?)```", body, re.S)
        if fm:
            latex = fm.group(1).strip()
        out.append({
            "id": fid,
            "kind": "formula",
            "text": title,
            "context": {"scope": "formula record from ELEPHANT-LITERATURE", "parameters": "see body", "conditions": "see body"},
            "epistemic": "established" if fid in CHECKED and CHECKED[fid]["kind"] != "none" else "hypothesis",
            "provenance": "verified_agent" if fid in CHECKED and CHECKED[fid]["kind"] != "none" else "extracted",
            "evidence": ([{"kind": CHECKED[fid]["kind"], "ref": CHECKED[fid]["ref"], "strength": "strong"}]
                         if fid in CHECKED and CHECKED[fid]["kind"] != "none" else []),
            "relations": [],
            "math": {"latex": latex, "structure": "", "units": UNITS.get(fid, {}),
                     "checked": CHECKED.get(fid, {"kind": "none", "ref": ""})},
            "created_at": "2026-11-20",
            "updated_at": "2026-11-21",
        })
        lm = re.search(r"^\*\*Линии\.\*\*\s*(.+)$", body, re.M)
        if lm:
            ids = [x.strip() for x in lm.group(1).split(",") if x.strip()]
            if ids:
                out[-1]["lines"] = sorted(set(ids))
                out[-1]["data"] = {"lines_provenance": {
                    "method": "declared in formula record",
                    "source": "docs/ELEPHANT-LITERATURE.md",
                    "checked_by": None}}
    return out


def experiments():
    out = []
    # Архив цитаем (allowlist держит v2-с-пином citable), значит и в корпусе он обязан быть:
    # иначе ссылки свидетельств C-001/F-022/CORR-02 на архивированные EXP висят.
    paths = sorted(glob.glob(str(ROOT / "results" / "*" / "run-*.json")))
    paths += sorted(glob.glob(str(ROOT / "results" / "_archive" / "*" / "run-*.json")))
    # P-172: сдачи живут в results/experiments/EXP-*/, и сборщик их не видел вовсе —
    # отсюда 427 узлов экспериментов «старого протокола» и нулевое покрытие интеграции.
    # Берём и прогоны, и манифест сдачи: без манифеста узел не отличить от прогона.
    paths += sorted(glob.glob(str(ROOT / "results" / "experiments" / "*" / "run*.json")))
    bundle_paths = sorted(glob.glob(str(ROOT / "results" / "experiments" / "*" / "bundle.json")))
    for bpath in bundle_paths:
        try:
            bdoc = json.loads(pathlib.Path(bpath).read_text(encoding="utf-8"))
        except Exception as exc:
            raise SystemExit("битый манифест сдачи " + bpath + ": " + str(exc) + "")
        task = bdoc.get("task") or pathlib.Path(bpath).parent.name
        artifacts = bdoc.get("artifacts") or []
        out.append({
            "id": "X-" + str(task) + "-bundle",
            "kind": "experiment",
            "text": str(task) + " submission bundle: artifacts " + str(len(artifacts)),
            "context": {"scope": "submission bundle", "parameters": str(task),
                        "conditions": "манифест сдачи (bundle.json)"},
            "epistemic": "hypothesis",  # сдача без связи с утверждением — гипотеза, а не знание
            "provenance": "verified_agent",
            "evidence": [{"kind": "experiment",
                          "ref": pathlib.Path(bpath).relative_to(ROOT).as_posix(),
                          "strength": "strong"}],
            "relations": [],
            "data": {"source": pathlib.Path(bpath).relative_to(ROOT).as_posix(),
                     "license": "repo", "accessed_at": "", "artifacts": len(artifacts)},
        })
    # P-176: у части сдач в results/experiments/<ID>/ нет ни run*.json, ни bundle.json
    # (пример: EXP-2026-4108 — analysis.json, driver.rs, trace.csv). Такой каталог
    # в граф не попадал вовсе, и мост «сдача → утверждение» не мог к нему прицепиться:
    # свидетельство есть, узла нет. Даём каждой такой сдаче узел-сдачу с провенансом
    # на существующий файл внутри каталога.
    seen_dirs = {pathlib.Path(p).parent.name for p in paths + bundle_paths}
    exp_root = ROOT / "results" / "experiments"
    if exp_root.is_dir():
        for sdir in sorted(q for q in exp_root.iterdir() if q.is_dir()):
            if sdir.name in seen_dirs:
                continue
            files = sorted(f for f in sdir.iterdir() if f.is_file() and f.suffix != ".py")
            pick = None
            for pattern in ("FINDING*", "run-summary*", "analysis*.json", "trace.csv",
                            "*.json", "*.md", "*.csv", "*.txt", "*.rs"):
                for f in files:
                    if f.match(pattern):
                        pick = f
                        break
                if pick:
                    break
            if pick is None:
                continue
            rel = pick.relative_to(ROOT).as_posix()
            out.append({
                "id": "X-" + sdir.name + "-submission",
                "kind": "experiment",
                "text": sdir.name + " submission: files " + str(len(files)),
                "context": {"scope": "submission directory", "parameters": sdir.name,
                            "conditions": "каталог сдачи без run*.json и bundle.json"},
                "epistemic": "hypothesis",
                "provenance": "verified_agent",
                "evidence": [{"kind": "experiment", "ref": rel, "strength": "strong"}],
                "relations": [],
                "data": {"source": rel, "license": "repo", "accessed_at": "",
                         "artifacts": len(files)},
            })

    # P-172: главный урожай сдач лежит в lab/workcells/experiments/results/<ID>/
    # (CAPMEAS, DQ7*, CW*): FINDING, prereg, анализ. Сборщик смотрел только в results/,
    # поэтому 21 сдача в графе отсутствовала, и покрытие интеграции было 0 не потому,
    # что связи нет, а потому, что узлов не было. Берём по одному узлу на сдачу;
    # источник — существующий файл внутри каталога (integrity проверяет файл, не каталог).
    workcell_root = ROOT / "lab" / "workcells" / "experiments" / "results"
    if workcell_root.is_dir():
        for wdir in sorted(p for p in workcell_root.iterdir() if p.is_dir()):
            files = sorted(p for p in wdir.iterdir() if p.is_file() and p.suffix != ".py")
            # Имя «главного» файла сдачи не унифицировано (FINDING, verdicts, controls,
            # *_results.json), поэтому берём по приоритету, а последним — любой не-.py.
            pick = None
            for pattern in ("FINDING*", "bundle.json", "prereg-*.json", "analysis_*.json",
                            "verdicts_*.json", "*_results.json", "controls.json",
                            "review.json", "*.json", "*.md"):
                for f in files:
                    if f.match(pattern):
                        pick = f
                        break
                if pick:
                    break
            if pick is None:
                continue
            rel = pick.relative_to(ROOT).as_posix()
            out.append({
                "id": "X-" + wdir.name + "-workcell",
                "kind": "experiment",
                "text": wdir.name + " experiment workcell: files " + str(len(files)),
                "context": {"scope": "experiment workcell", "parameters": wdir.name,
                            "conditions": "каталог сдачи в lab/workcells/experiments/results"},
                "epistemic": "hypothesis",  # связь с утверждением — следующий шаг, не выдумываем её
                "provenance": "verified_agent",
                "evidence": [{"kind": "experiment", "ref": rel, "strength": "strong"}],
                "relations": [],
                "data": {"source": rel, "license": "repo", "accessed_at": "",
                         "artifacts": len(files)},
            })
    for path in paths:
        try:
            d = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        except Exception as exc:
            raise SystemExit(f"битый файл прогона {run}: {exc}")
        exp = d.get("experiment_id") or pathlib.Path(path).parent.name
        run = d.get("run_id") or pathlib.Path(path).stem
        verdict = d.get("verdict") or {}
        kind = verdict.get("kind") if isinstance(verdict, dict) else str(verdict)
        out.append({
            "id": f"X-{exp}-{run}",
            "kind": "experiment",
            "text": f"{exp} run {run}: verdict {kind}",
            "context": {"scope": "recorded run", "parameters": json.dumps(d.get("parameters", {}), ensure_ascii=False)[:300],
                        "conditions": f"commit {d.get('model_commit', '?')[:12]}"},
            "epistemic": "established" if kind == "passed" else ("refuted" if kind == "failed" else "hypothesis"),
            "provenance": "verified_agent",
            "evidence": [{"kind": "experiment", "ref": pathlib.Path(path).relative_to(ROOT).as_posix(), "strength": "strong"}],
            "relations": [],
            "data": {
                "source": pathlib.Path(path).relative_to(ROOT).as_posix(),
                "license": "repo",
                "accessed_at": "",
                "model_commit": d.get("model_commit"),
                "seed": d.get("seed"),
                "command": d.get("command"),
                "rng_version": d.get("rng_version"),
            },
            "created_at": d.get("created_at", "2026-11-20"),
            "updated_at": "2026-11-20",
        })
    return out




def lines_map():
    """Parsed classification: L-NNN -> parts of the elephant (docs/ELEPHANT-MAP.md §1)."""
    path = ROOT / "kg" / "lines-map.json"
    if not path.exists():
        return {}, {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("map") or {}, data


PAPERS = ROOT / "papers"


LEVEL_FULL = "full_text_examined"
LEVEL_FRAGMENT = "fragment_read"
LEVEL_ABSTRACT = "abstract_read"
LEVEL_SECONDARY = "secondary_only"

# A record that says "полный текст не читал" contains the words "полный текст" too. Negation wins,
# otherwise the two PoC cases from the second review (L-001, L-066) upgrade themselves.
NEGATIVE_MARKERS = ("не читал", "не открыл", "не дост", "не удалось", "не проверял", "не видел")


def literature_level(level_line: str) -> str:
    """Turn the human line «Проверено: …» into one of the five levels, negation first."""
    s = (level_line or "").lower()
    negative = any(marker in s for marker in NEGATIVE_MARKERS)
    if negative:
        return LEVEL_ABSTRACT if "аннотац" in s else LEVEL_SECONDARY
    if "фрагмент" in s:
        return LEVEL_FRAGMENT
    if "полный текст" in s:
        return LEVEL_FULL
    if "аннотац" in s:
        return LEVEL_ABSTRACT
    return LEVEL_SECONDARY


def artifact_integrity(rel: str) -> dict | None:
    """Size and sha256 of the local copy: the declaration now costs a file, not only its name."""
    path = ROOT / rel
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if not data:
        return None
    return {"artifact": rel, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def literature_artifact(body: str) -> str | None:
    """The local copy is what turns `verified_agent` into a fact instead of a self-report.

    `docs/ELEPHANT-LITERATURE.md` says how deeply a record was read; `papers/` says whether the
    text is actually here. Before this guard the label alone promoted a node to `verified_agent`
    with `strength: strong`, and four records did it while two of them said the opposite in the
    same line ("полный текст не читал", "не открылся") -- FINDING-336.
    """
    ids = re.findall(r"arXiv:(\d{4}\.\d{4,5})", body)
    ids += [d.replace("/", "_") for d in re.findall(r"(10\.\d{4,9}/[^\s)\];,]+)", body)]
    if not ids or not PAPERS.exists():
        return None
    for path in sorted(PAPERS.iterdir()):
        if not path.is_file():
            continue
        for ident in ids:
            if ident in path.name:
                return path.relative_to(ROOT).as_posix()
    return None


LIT_BLOCK_RE = re.compile(r"```json\s*\n(.*?)\n```", re.S)


def literature_block(body: str) -> dict | None:
    """The machine record of a section: one fenced json block, written by tools/lit_migrate.py.

    The prose stays the human record; the block is what the machine is allowed to trust, and
    `checks/literature_contract.py` recounts it independently.
    """
    found = LIT_BLOCK_RE.findall(body)
    if len(found) != 1:
        return None
    try:
        return json.loads(found[0])
    except json.JSONDecodeError:
        return None


def literature_integrity(block: dict | None) -> dict | None:
    """Recount bytes and sha256 from the file; a block that lies about them is not evidence."""
    if not block:
        return None
    acc = block.get("access") or {}
    rel = acc.get("artifact")
    if not rel:
        return None
    path = ROOT / rel
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if not data:
        return None
    digest = hashlib.sha256(data).hexdigest()
    if acc.get("sha256") and acc.get("sha256") != digest:
        return None
    if acc.get("bytes") and acc.get("bytes") != len(data):
        return None
    return {"artifact": rel, "bytes": len(data), "sha256": digest}


def literature():
    """Literature records `### L-NNN · title` from the registry become claim nodes.

    Provenance: `verified_agent` only when the record says the FULL TEXT was read, otherwise `extracted`.
    Epistemic: always `hypothesis` -- a literature statement is not established for us until we reproduce it.
    """
    path = ROOT / "docs" / "ELEPHANT-LITERATURE.md"
    text = path.read_text(encoding="utf-8")
    out = []
    pattern = re.compile(r"^### (L-\d{3}) · (.+?)$", re.M)
    marks = list(pattern.finditer(text))
    for i, m in enumerate(marks):
        lid, title = m.group(1), m.group(2).strip()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[m.end():end]
        level = "вторые руки"
        lm = re.search(r"\*\*Проверено\.\*\*\s*(.+)", body)
        if lm:
            level = lm.group(1).strip().splitlines()[0][:80]
        statement = ""
        sm = re.search(r"\*\*Утверждение[^*]*\.\*\*\s*(.+)", body)
        if sm:
            statement = sm.group(1).strip()
        block = literature_block(body)
        if block:
            level_kind = (block.get("access") or {}).get("level") or literature_level(level)
            integrity = literature_integrity(block)
        else:
            # no machine block yet: fall back to the prose, but never above `extracted`
            level_kind = literature_level(level)
            artifact = literature_artifact(body) if level_kind in (LEVEL_FULL, LEVEL_FRAGMENT) else None
            integrity = artifact_integrity(artifact) if artifact else None
        if level_kind == LEVEL_FULL and integrity:
            chosen, strength = "verified_agent", "strong"
        elif level_kind == LEVEL_FRAGMENT and integrity:
            chosen, strength = "extracted", "moderate"
        else:
            chosen, strength = "extracted", "weak"
        lmap, meta = lines_map()
        lines = lmap.get(lid, [])
        prov = {"method": meta.get("method", "parsed"), "parser_version": meta.get("parser_version", "1"),
                "source": meta.get("source", ""), "checked_by": None} if lines else None
        node = {
            "id": lid,
            "kind": "claim",
            "text": (title + (" — " + statement if statement else ""))[:400],
            "context": {"scope": "literature record from ELEPHANT-LITERATURE", "parameters": "see registry", "conditions": level},
            "epistemic": "hypothesis",
            "provenance": chosen,
            "evidence": [{"kind": "literature", "ref": "docs/ELEPHANT-LITERATURE.md", "strength": strength}]
            + ([{"kind": "artifact", "ref": (integrity or {}).get("artifact"),
                "strength": strength,
                "sha256": (integrity or {}).get("sha256")}] if integrity else []),
            "relations": [],
            "data": {"source": "docs/ELEPHANT-LITERATURE.md", "license": "see source",
                     "accessed_at": "2026-11-20", "registry_level": level[:80],
                     "level_kind": level_kind, "artifact": (integrity or {}).get("artifact"),
                     "artifact_bytes": (integrity or {}).get("bytes"),
                     "artifact_sha256": (integrity or {}).get("sha256"),
                     "locator": (block or {}).get("locator")},
            "created_at": "2026-11-20",
            "updated_at": "2026-11-21",
        }
        ov = literature_overrides().get(lid)
        if ov:
            node["data"].update({k: v for k, v in ov.items() if k != "note"})
            node["data"]["override_note"] = ov.get("note", "")
            if ov.get("internal_review"):
                node["data"]["not_an_external_source"] = True
        if lines:
            node["lines"] = sorted(set(lines))
            node["data"]["lines_provenance"] = prov
        out.append(node)
    return out


def apply_lit_refs(nodes):
    """Сшивка с литературной картой: `kg/lit-refs.json` (узел kg/ -> ячейки `literature/map/`).

    Вынесено в функцию, потому что тот же второй проход делает `kg/regress.py`; иначе сверка
    «корпус -> nodes.jsonl» видит расхождение по `data`, которого нет в корпусе.
    Поле необязательное: если файла нет, ничего не меняется.
    """
    path = ROOT / "kg" / "lit-refs.json"
    if not path.exists():
        return nodes
    lit = json.loads(path.read_text(encoding="utf-8")).get("map", {})
    for node in nodes:
        refs = lit.get(node["id"])
        if refs:
            node.setdefault("data", {})["lit_ref"] = sorted(set(refs))
    return nodes


def apply_node_refs(nodes):
    """Связи «выведено из» между узлами графа знаний: `kg/node-refs.json`.

    Почему не `lit_ref`: тот по контракту принимает только ячейки `literature/map/`, а «Откуда» у части формул
    ссылается на литературные СВОДКИ (`L-012`, `L-034`), которые сами являются узлами этого графа. Смешивать
    два вида ссылок в одном поле значило бы менять смысл метрики покрытия, поэтому связь выражена явно —
    типом `derived_from` в `relations`.
    """
    path = ROOT / "kg" / "node-refs.json"
    if not path.exists():
        return nodes
    refs = json.loads(path.read_text(encoding="utf-8")).get("map", {})
    ids = {n["id"] for n in nodes}
    for node in nodes:
        targets = [t for t in refs.get(node["id"], []) if t in ids]
        if not targets:
            continue
        have = {(r.get("type"), r.get("target")) for r in node.get("relations") or []}
        rels = list(node.get("relations") or [])
        for t in targets:
            if ("derived_from", t) not in have:
                rels.append({"type": "derived_from", "target": t})
        node["relations"] = rels
    return nodes


def literature_overrides():
    path = ROOT / "kg" / "literature-overrides.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("overrides") or {}


def definitions():
    """Ten line definitions (kind: definition) -- their own file, not a claim."""
    path = ROOT / "kg" / "definitions.jsonl"
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]



def bridges():
    """Gaps and correspondences: separate objects, not claims."""
    path = ROOT / "kg" / "bridges.jsonl"
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def evidence_nodes(base):
    """Evidence stops being a string: a finding or an experiment alias becomes an addressable object.

    Only refs that are not node ids and belong to the two families the graph must be able to walk
    (`FINDING-*`, `EXP-*`) become nodes. Bulk document paths stay references: 420 distinct paths
    would bury the graph in duplicates of one registry file (review 2026-11-21, §4.1).
    """
    ids = {n["id"] for n in base}
    owners = {}
    for n in base:
        for e in n.get("evidence") or []:
            ref = str(e.get("ref", ""))
            if ref in ids or not (ref.startswith("FINDING-") or ref.startswith("EXP-")):
                continue
            owners.setdefault(ref, []).append(n["id"])
    out = []
    for ref, who in sorted(owners.items()):
        is_finding = ref.startswith("FINDING-")
        out.append({
            "id": "EV-" + ref,
            "kind": "evidence",
            "text": ("находка " + ref) if is_finding else ("серия прогонов " + ref),
            "context": {"scope": "evidence object", "parameters": ref, "conditions": "см. источник"},
            "epistemic": "hypothesis",
            "provenance": "verified_agent",
            "evidence": [],
            "relations": [],
            "data": {
                "ref": ref,
                "form": "finding" if is_finding else "experiment_alias",
                "used_by": sorted(set(who)),
                "locator": ("docs/" + ref + ".md") if is_finding else "results/*",
            },
            "created_at": "2026-11-21",
            "updated_at": "2026-11-21",
        })
    return out




def _command_script(command):
    """Return a repository-local script path from a recorded argv string, if present."""
    if not isinstance(command, str) or not command.strip():
        return None
    try:
        parts = shlex.split(command)
    except ValueError:
        return None
    for part in parts:
        if part.startswith("-") or "://" in part:
            continue
        candidate = pathlib.Path(part)
        if candidate.suffix.lower() not in {".py", ".rs", ".sh"}:
            continue
        full = (ROOT / candidate).resolve()
        try:
            full.relative_to(ROOT.resolve())
        except ValueError:
            continue
        if full.is_file():
            return full.relative_to(ROOT).as_posix()
    return None


def artifact_nodes(base):
    """Materialize run JSON and source-code locators as non-epistemic graph evidence."""
    artifacts = {}
    code_nodes = {}
    for node in base:
        if node.get("kind") != "experiment":
            continue
        data = node.setdefault("data", {})
        source = data.get("source")
        if not isinstance(source, str) or not source:
            continue
        source_path = (ROOT / source).resolve()
        try:
            source_path.relative_to(ROOT.resolve())
            raw = source_path.read_bytes()
        except (ValueError, OSError):
            continue

        data_id = "DATA-" + hashlib.sha256(source.encode("utf-8")).hexdigest()[:16]
        node.setdefault("relations", []).append({"type": "has_data", "target": data_id})
        artifacts.setdefault(data_id, {
            "id": data_id,
            "kind": "evidence",
            "text": "experiment result data " + source,
            "context": {
                "scope": "immutable result JSON",
                "parameters": source,
                "conditions": "sha256-addressed file artifact",
            },
            "epistemic": "hypothesis",
            "provenance": "verified_agent",
            "evidence": [],
            "relations": [],
            "data": {
                "artifact_type": "result_record",
                "source": source,
                "ref": source,
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "seed": data.get("seed"),
                "rng_version": data.get("rng_version"),
            },
            "created_at": node.get("created_at", "2026-11-27"),
            "updated_at": "2026-11-27",
        })

        command_path = _command_script(data.get("command"))
        commit = data.get("model_commit")
        has_commit = (
            isinstance(commit, str)
            and bool(re.fullmatch(r"[0-9a-fA-F]{7,40}", commit.strip()))
        )
        if not command_path and not has_commit:
            continue

        # This is a locator, not a claim that the current checkout bytes equal
        # the historical source. Pair the command path with the recorded model
        # commit; do not hash a possibly newer working-tree file as run provenance.
        code_key = "commit:" + (commit.strip() if has_commit else "unversioned")
        code_key += "@path:" + (command_path or "not-recorded")
        code_id = "CODE-" + hashlib.sha256(code_key.encode("utf-8")).hexdigest()[:16]
        artifacts[data_id]["relations"].append({"type": "generated_by", "target": code_id})
        if code_id not in code_nodes:
            code_source = (
                "git:" + commit.strip() + ":" + command_path
                if has_commit and command_path
                else ("git:" + commit.strip() if has_commit else "path:" + command_path)
            )
            code_nodes[code_id] = {
                "id": code_id,
                "kind": "evidence",
                "text": "recorded model source locator " + code_source,
                "context": {
                    "scope": "recorded model source locator, not copied source bytes",
                    "parameters": code_source,
                    "conditions": "path comes from command; revision comes from model_commit",
                },
                "epistemic": "hypothesis",
                "provenance": "verified_agent",
                "evidence": [],
                "relations": [],
                "data": {
                    "artifact_type": "code_locator",
                    "source": code_source,
                    "ref": code_source,
                    "model_commit": commit,
                    "command_path": command_path,
                    "command": data.get("command"),
                    "version_pinned": has_commit,
                },
                "created_at": node.get("created_at", "2026-11-27"),
                "updated_at": "2026-11-27",
            }
    return list(artifacts.values()) + list(code_nodes.values())

def apply_claim_evidence(nodes):
    """P-182: клейм объявляет своё свидетельство в поле `evidence`, и это уже связь.

    До этой правки опора искалась только в `relations`, а у клеймов связи жили в
    `evidence` — то есть граф знал про прогон, но ребра между ними не было, и
    счётчик опоры честно показывал ноль там, где работа была сделана. Здесь
    `evidence` переводится в ребро `evidenced_by` с разрешением ссылки в
    существующий узел. Неразрешённая ссылка не выдумывается: она печатается.

    Разрешение: точный id, затем префикс `X-<ref>-` (у прогонов id составной),
    затем для result-ссылок `EV-<ref>` — без догадок по смыслу.
    """
    by_id = {n["id"]: n for n in nodes}
    prefixes = {}
    for node_id in by_id:
        prefixes.setdefault(node_id, node_id)
    applied, unresolved = 0, []
    for node in nodes:
        if node.get("kind") != "claim":
            continue
        for item in node.get("evidence") or []:
            if not isinstance(item, dict):
                continue
            ref = str(item.get("ref") or "").strip()
            kind = str(item.get("kind") or "")
            if not ref:
                continue
            target = None
            if ref in by_id:
                target = ref
            else:
                # У свидетельств свои префиксы: прогоны живут как `X-<ref>-<run>`,
                # найденные документы — как `EV-<ref>`. Порядок попыток фиксирован,
                # догадок по смыслу нет: только эти два вида.
                candidates = [ref, "X-" + ref]
                if kind == "result":
                    candidates.insert(0, "EV-" + ref)
                for candidate in candidates:
                    hits = sorted(i for i in by_id
                                  if i == candidate or i.startswith(candidate + "-"))
                    if hits:
                        target = hits[-1]
                        break
            if target is None:
                unresolved.append(node["id"] + " -> " + kind + ":" + ref)
                continue
            rels = node.setdefault("relations", [])
            if any(r.get("type") == "evidenced_by" and r.get("target") == target for r in rels):
                continue
            rels.append({"type": "evidenced_by", "target": target,
                         "note": "объявлено в evidence клейма (" + kind + ")"})
            applied += 1
    if applied:
        print("claim evidence: рёбер из объявленного свидетельства " + str(applied))
    if unresolved:
        print("claim evidence: ссылок без узла " + str(len(unresolved)) + " — "
              + ", ".join(unresolved[:6]) + (" …" if len(unresolved) > 6 else ""))
    return nodes


BRIDGE = pathlib.Path("docs/agent/KG-BRIDGE-CANDIDATES.jsonl")


def apply_bridge_links(nodes):
    """Мост «сдача -> утверждение» применяется к графу, а не лежит рядом с ним.

    `P-172` показал: пока связи живут отдельным файлом, метрика `kg_claim_links`
    честно показывает ноль, и разрыв не двигается. Здесь применяются только
    записи со `status: found`: у `not_found` связи нет, и выдумывать её при
    переносе нельзя. Узел-сдача ищется по провенансу (`data.source` начинается
    с `results/experiments/<exp_id>/`), цель — существующий узел графа;
    несуществующая цель не «чинится» молча, а называется.
    """
    path = ROOT / BRIDGE
    if not path.is_file():
        return nodes
    by_id = {n["id"]: n for n in nodes}
    applied, skipped = 0, []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if rec.get("status") != "found":
            continue
        exp_id, relation = rec.get("exp_id"), rec.get("relation")
        prefix = "results/experiments/" + str(exp_id) + "/"
        hosts = [n for n in nodes
                 if n.get("kind") == "experiment"
                 and str((n.get("data") or {}).get("source") or "").startswith(prefix)]
        if not hosts or relation not in ("supports", "contradicts", "uses"):
            skipped.append(str(exp_id) + ": нет узла-сдачи или отношение вне списка")
            continue
        for target in rec.get("kg_nodes") or []:
            if target not in by_id:
                skipped.append(str(exp_id) + ": цели " + str(target) + " нет в графе")
                continue
            for host in hosts:
                rels = host.setdefault("relations", [])
                if any(r.get("type") == relation and r.get("target") == target for r in rels):
                    continue
                rels.append({"type": relation, "target": target,
                             "source": "docs/agent/KG-BRIDGE-CANDIDATES.jsonl"})
                applied += 1
    if applied:
        print("bridge: применено связей " + str(applied))
    for why in skipped:
        print("bridge: пропущено — " + why)
    return nodes


def build_nodes():
    """Единый конвейер сборки: regress.py сверяет ровно этот список проходов,
    иначе «корпус -- источник истины» мерил бы другой пайплайн, а не реальную сборку."""
    base = (claims() + formulas() + experiments() + literature() + definitions()
            + bridges() + archived_runs() + cargo_tests())
    base = apply_lit_refs(base)
    base = apply_node_refs(base)
    base = apply_bridge_links(base)
    nodes = base + evidence_nodes(base) + artifact_nodes(base)
    nodes = apply_claim_evidence(nodes)
    seen = set()
    unique = []
    for n in nodes:
        if n["id"] in seen:
            raise SystemExit(f"повтор ID {n['id']} при сборке графа")
        seen.add(n["id"])
        unique.append(n)
    return unique


def main():
    unique = build_nodes()
    out = KG / "nodes.jsonl"
    out.write_text("\n".join(json.dumps(n, ensure_ascii=False) for n in unique) + "\n", encoding="utf-8")
    kinds = {}
    for n in unique:
        kinds[n["kind"]] = kinds.get(n["kind"], 0) + 1
    print(f"nodes: {len(unique)} -> {out.relative_to(ROOT)}")
    print("by kind:", kinds)


if __name__ == "__main__":
    main()
