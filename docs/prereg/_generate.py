#!/usr/bin/env python3
"""Генератор предрегистраций D-Q4…D-Q9 в формате `spec_experiments`.

ПОЧЕМУ отдельный скрипт, а не шесть JSON-файлов, написанных руками:
`prereg_sha` — SHA-256 канонического JSON **без** самого поля. Руками это
поле вписать нельзя: любая правка любого другого поля обязана менять хэш.
Скрипт считает и вставляет хэш сам, поэтому рассинхронизации «документ
изменён, хэш забыт» не существует.

Запуск: python3 docs/prereg/_generate.py
Пишет: docs/prereg/D-QN.json (шесть файлов)
"""
from __future__ import annotations

import hashlib
import json
import pathlib

DATE = "2026-12-01"
SEEDS = list(range(7301, 7325))  # 24 сида: единица репликации — seed-мир

# Общий блок калибровки (docs/prereg/README.md §2.3).
BASE_CALIBRATION = {
    "C0": 1.0,
    "tau_steps": 10.0,
    "damage_load": 0.1,
    "Cmin": 0.5,
    "E_energy_per_step": 1.0,
    "gamma_star": 1.0,
    "cR_star_of_gamma": "1 + gamma",
    "anchor_points": {
        "H": {"gamma": 0.5, "cR": 1.0, "expected": "Alive"},
        "S": {"gamma": 0.5, "cR": 2.0, "expected": "Starved"},
        "C": {"gamma": 2.0, "cR": 2.0, "expected": "Collapse"},
        "C-cheap": {"gamma": 2.0, "cR": 1.0, "expected": "Collapse"},
    },
}


def prereg_sha(doc: dict) -> str:
    """SHA-256 канонического JSON без поля prereg_sha.

    ПОЧЕМУ canonical: `json.dumps(sort_keys=True, separators=(",",":"))` не
    зависит от отступов и порядка ключей, поэтому один и тот же документ
    даёт один и тот же хэш в любом редакторе и в любом Python.
    """
    body = {k: v for k, v in doc.items() if k != "prereg_sha"}
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def stage(
    sid: str,
    *,
    title: str,
    question_ref: str,
    hypothesis: str,
    falsification: str,
    controls: dict,
    expected_effect: str,
    parameters: dict,
    axes: list,
    seeds: list,
    prior_results: list,
    kg_refs: list,
    competing: list,
    decision_delta: dict,
    threshold_log_bf: float,
    held_out: str,
    lean_basis: list,
    assumptions: list,
    target_setup: str,
    limitations: str,
    run_blocker: str,
) -> dict:
    """Один документ предрегистрации.

    ПОЧЕМУ `discriminating_prediction` дублирует `falsification` дословно:
    `tools/kg_mining.py` требует `spec.falsification == discriminating_prediction`
    побайтово; формулировать тезис дважды — верный способ их расшуметь.
    """
    spec = {
        "mode": "experiment",
        "hypothesis": hypothesis,
        "target_setup": target_setup,
        "expected_effect": expected_effect,
        "parameters": parameters,
        "axes": axes,
        "seeds": seeds,
        "controls": controls,
        "falsification": falsification,
        "prior_results": prior_results,
        "kg_refs": kg_refs,
        # --- расширения prereg/v1 (task.schema разрешает additionalProperties) ---
        "prereg": {
            "schema": "prereg/v1",
            "stage": sid,
            "date_preregistered": DATE,
            "question_ref": question_ref,
            "competing_explanations": competing,
            "discriminating_prediction": falsification,
            "decision_delta": decision_delta,
            "threshold_log_bf": threshold_log_bf,
            "held_out": held_out,
            "outcome": "pending",
            "run_ref": None,
            "lean_basis_discharged": lean_basis,
            "assumptions_not_proved": assumptions,
            "limitations": limitations,
            "run_blocker": run_blocker,
            "markdown_path": f"docs/prereg/{sid}.md",
            "author": "compartment (T-P2-3)",
            "branch": "prereg/P2-3",
        },
    }
    doc = {
        "stage": sid,
        "title": title,
        "generated_by": "docs/prereg/_generate.py",
        "spec": spec,
    }
    doc["prereg_sha"] = prereg_sha(doc)
    return doc


DOCS: list[dict] = []

# --- D-Q4 ---------------------------------------------------------------
DOCS.append(
    stage(
        "D-Q4",
        title="Равное состояние (q, D), разный путь: несёт ли счётчик ремонтов R скрытую память",
        question_ref="Q-021",
        hypothesis=(
            "При k_repair > 0 два организма, приведённые к одинаковым (q, D), но разными путями "
            "(A: острый удар + много ремонтов, R велико; B: медленный дрейф без ремонтов, R около 0), "
            "имеют разные распределения будущих жизней, и хвост B переживает хвост A."
        ),
        falsification=(
            "Гипотеза опровергнута в модели, если при k_repair > 0 и точно выровненных (q, D) "
            "(|q_A-q_B| <= 1e-9, |D_A-D_B| <= 1e-9) распределения будущих жизней веток A и B неразличимы: "
            "|Δmedian| < 1 шаг И |Δq10| < 2 шага И p > 0.05 по лог-ранк тесту на всех горизонтах из "
            "{2000, 5000, 10000}; ИЛИ если различие хвостов присутствует при k_repair = 0 в том же размере "
            "(эффект несёт путь, а не счётчик R)."
        ),
        controls={
            "fires": (
                "Синтетическая калибровка на заданном k_repair = 0.1 и пуассоновском потоке жизней с известным "
                "сдвигом Δq10 = 5 шагов: прибор обязан восстановить сдвиг в пределах +-1 шаг; не восстановил — void."
            ),
            "silent": (
                "Перемешанные метки A/B в блоках: p > 0.05 обязано сохраняться на перемешанных метках; "
                "если паттерн хвостов сохраняется — его производит шум выравнивания, а не путь."
            ),
            "specific": (
                "Ветка A' (равный счётчик R, компенсированный бюджет) воспроизводит сдвиг A — значит его несёт R, "
                "а не энергия; при k_repair = 0 сдвиг исчезает; sham-путь A без ремонтов ведёт себя как B."
            ),
        },
        expected_effect=(
            "Δmedian(B-A) = +8 +-3 шага, Δq10(B-A) = +15 +-5 шагов при k_repair = 0.1, gamma = 0.5, cR = 0.5, "
            "T = 5000; монотонно по k_repair (k=0.02 -> +5; 0.05 -> +10; 0.2 -> +25); при k_repair = 0 ровно "
            "Δq10 = 0 +-1 шаг; Δq10 растёт с gamma."
        ),
        parameters={
            "calibration": BASE_CALIBRATION,
            "k_repair": [0.0, 0.02, 0.05, 0.1, 0.2],
            "q_at_alignment": 0.5,
            "D_at_alignment": 0.8,
            "horizon_steps": [2000, 5000, 10000],
            "alignment_precision": 1e-09,
            "unit_of_replication": "seed-world",
        },
        axes=[
            {"name": "k_repair", "values": [0.0, 0.02, 0.05, 0.1, 0.2], "unit": "1/repair", "role": "carrier"},
            {"name": "gamma", "values": [0.2, 0.5, 0.9], "unit": "1/step", "role": "all below gamma_star = 1.0"},
            {"name": "cR", "values": [0.0, 0.5, 1.0], "unit": "energy/(step*RU)", "role": "all <= cR_star(gamma)"},
            {"name": "horizon", "values": [2000, 5000, 10000], "unit": "steps", "role": "saturation control"},
            {"name": "path", "values": ["A", "B", "A-prime"], "role": "alignment arm"},
        ],
        seeds=SEEDS,
        prior_results=[
            "FINDING-297: organ_history.rs выровнял только q при разном D (339/258 шагов) — D-Q4 выравнивает обе переменные",
            "FINDING-EXP-2026-4108: детерминированный класс Compartment-эксперимента принят (5/5 gates)",
            "EXP-2026-4101 v2: driver без обязательных R_clock/sham и с zero-based seeds — блокер сохранён",
        ],
        kg_refs=["I-002", "B6-02-0002", "DIP55-0010", "DIP55-0003", "FINDING-297"],
        competing=[
            "E1: R — реальная третья переменная, ремонт изнашивает аппарат (I-002 верно для нашего класса)",
            "E2: (q, D) — полное состояние; различие идёт только от неидеального выравнивания по построению",
            "E3: различие создаёт шум выравнивания (остаточная дисперсия q и D), а не R",
            "E4: различие создаёт энергетический след пути, а не счётчик ремонтов",
        ],
        decision_delta={
            "if_positive": (
                "R входит в состояние как третья переменная; снимается потолок «состояние = (q, D)»; "
                "линия «наследование и память» (пункт 9 очереди) получает механизм и разблокируется; "
                "D-Q10 остаётся отдельной осью e(D) против R."
            ),
            "if_negative": (
                "I-002 отклоняется для нашего класса систем; линия «наследование и память» требует иного механизма; "
                "FINDING-297 полностью объясняется уровнем D, модель остаётся марковской по (q, D) как закрытое отрицание."
            ),
            "if_void": "Прибор переделывается; предрегистрация получает новую версию и новый prereg_sha.",
        },
        threshold_log_bf=3.0,
        held_out="seeds [7325, 7326, 7327, 7328] — вне подгонки; знак Δq10 > 0 при k_repair > 0, размер в пределах +-40 % основной оценки",
        lean_basis=[
            "Medium.CompartmentDiscrete.capacity_step_error",
            "Medium.CompartmentDiscrete.capacity_step_strictly_contracts",
            "Medium.CompartmentDiscrete.boundary_floor_iff_at_floor",
            "Medium.CompartmentDiscrete.repair_capacity_floor_iff",
            "Medium.CompartmentDiscrete.stationary_capacity_meets_floor_iff",
            "Medium.RepairCapacity.stationary_anti_mono",
            "Medium.RepairCapacity.collapse_threshold_pos",
        ],
        assumptions=[
            "R и k_repair в Lean отсутствуют — гипотеза ступени, не теорема",
            "I-002/B6-02-0002 — атом карты, переносимость в наш класс не установлена",
            "Распределение, а не среднее (DIP55-0003): теория о моментах не применима напрямую",
            "Влияние R не доказывает полноту (q, D) при отсутствии R",
        ],
        target_setup=(
            "Два организма ведутся к одинаковым (q = 0.5, D = 0.8) разными путями: A — острый удар D 0->0.8 за 20 шагов "
            "и ремонт до q = 0.5; B — дрейф D 0->0.8 за 2000 шагов без ремонтов; A' — как A с компенсированным бюджетом. "
            "Затем одинаковое возмущение; метрика — распределение будущих жизней (не среднее)."
        ),
        limitations=(
            "Перенос на биологию отсутствует; k_repair не измеряется, а свипуется; mu(t) не измеряется (F-032 §4); "
            "не-марковость по R не равна полноте (q, D, R)."
        ),
        run_blocker="Driver EXP-2026-4101 v2 не содержит R_clock/sham и выводит zero-based seeds — исправить до публикации задачи",
    )
)

# --- D-Q5 ---------------------------------------------------------------
DOCS.append(
    stage(
        "D-Q5",
        title="Двухосевой порог: какой показатель у члена скорости (v/v*)^k",
        question_ref="Q-021",
        hypothesis=(
            "На градуированном цифровом исходе (число шагов жизни) изолиния выживания в плоскости (L, v) "
            "описывается L/L* + (v/v*)^k <= 1 с k = 2, и k = 2 побеждает устойчиво по AIC-разрыву над k = 1 "
            "и k = 3 при равном числе свободных параметров."
        ),
        falsification=(
            "Гипотеза опровергнута, если хотя бы на двух из трёх gamma-срезов {0.2, 0.5, 0.9} преимущество k = 2 "
            "над лучшим из k in {1,3} составляет ΔAIC < 10, ИЛИ если победивший k сдвигается более чем на 0.3 "
            "при измельчении шага dt in {1, 0.5, 0.25, 0.125} (показатель произведён дискретизацией, а не механизмом)."
        ),
        controls={
            "fires": (
                "Синтетический генератор с заданным k_true in {1,2,3} и известными L*, v*: прибор обязан восстановить "
                "k_true на всех трёх значениях отдельными прогонами; не восстановил — void."
            ),
            "silent": (
                "Перемешанные метки L/v в блоках: подгонка не должна давать устойчивого победителя "
                "(|ΔAIC| < 2 на 95 % бутстрап-выборок); иначе прибор видит шум как сигнал."
            ),
            "specific": (
                "Ось уровня проверяется отдельно: при v = 0 граница по L обязана совпасть с закрытой формой до "
                "|ΔL|/L* <= 1e-6 (проверка доказанного); при cR -> 0 форма члена не обязана меняться; "
                "контроль дискретизации: победивший k не сдвигается при dt -> 0."
            ),
        },
        expected_effect=(
            "k = 2.0 +-0.25 на всех трёх срезах; ΔAIC(k=2 | k=1) > 25; ΔAIC(k=2 | k=3) > 10; "
            "v*(gamma) сдвигается не более +-15 %; на held_out gamma = 0.7: k в пределах 2.0 +-0.4; "
            "при dt = 0.125 сдвиг k не более 0.3."
        ),
        parameters={
            "calibration": BASE_CALIBRATION,
            "cR_fixed": 0.5,
            "L_over_Lstar": [0.2, 0.4, 0.6, 0.8, 0.9, 1.0, 1.1, 1.2],
            "v_over_vstar": [0.125, 0.25, 0.5, 1.0, 2.0, 4.0],
            "dt": [1.0, 0.5, 0.25, 0.125],
            "horizon_steps": 5000,
            "fitted_forms": [1, 2, 3],
            "free_parameters_per_form": 1,
            "Lstar_source": "repair_capacity_floor_iff + stationary_capacity_meets_floor_iff (closed form, fixed)",
            "unit_of_replication": "seed-world",
        },
        axes=[
            {"name": "gamma", "values": [0.2, 0.5, 0.9], "unit": "1/step", "role": "diagram slice"},
            {"name": "L_over_Lstar", "values": [0.2, 0.4, 0.6, 0.8, 0.9, 1.0, 1.1, 1.2], "role": "level axis"},
            {"name": "v_over_vstar", "values": [0.125, 0.25, 0.5, 1.0, 2.0, 4.0], "role": "rate axis"},
            {"name": "dt", "values": [1.0, 0.5, 0.25, 0.125], "role": "discretization control"},
            {"name": "k_form", "values": [1, 2, 3], "role": "competing form"},
        ],
        seeds=SEEDS,
        prior_results=[
            "I-049: показатель скорости 1/2/3 неразличим данными — литературные исходы бинарны",
            "I-050/I-055: градуированный ряд 2 Гр при 0,5/2/10 Гр/мин -> 0,39/0,24/0,20",
            "FINDING-316: sqrt-масштаб у порога — универсальный масштаб складки, предсказывает степень 2",
            "EXP-2026-4102 v3: текущая голова ready FIFO, нужен v3-closeout и driver на новой base",
        ],
        kg_refs=["C-005", "C-007", "FINDING-316", "FINDING-306", "I-039", "I-040", "I-049", "I-050", "I-055"],
        competing=[
            "E1: член скорости квадратичный (k=2), как предсказывает sqrt-масштаб складки FINDING-316",
            "E2: член скорости линейный (k=1): груз и темп складываются аддитивно",
            "E3: все три формы неразличимы даже на градуированном исходе — I-049 воспроизводится системно",
            "E4: показатель — артефакт дискретизации шага, а не свойство мира",
        ],
        decision_delta={
            "if_positive": (
                "Двухосевая формула (L/L*) + (v/v*)^2 <= 1 становится рабочей моделью с измеренным показателем; "
                "FINDING-316 получает мост на наш порог; C-005 получает вторую независимую проверку степени 2."
            ),
            "if_negative": (
                "I-049 переносится на градуированный исход: неразличимость системна, а не от бедности данных — "
                "закрывает целое направление; мост FINDING-316 -> наш порог не установлен; C-007 расходится."
            ),
            "if_void": "Прибор переделывается; предрегистрация получает новую версию и новый prereg_sha.",
        },
        threshold_log_bf=4.0,
        held_out="gamma = 0.7, L = 0.75*L*, v in {0.5, 2.0}*v*, dt = 1 — срез вне подгонки формы; k в пределах 2.0 +-0.4",
        lean_basis=[
            "Medium.CompartmentDiscrete.boundary_floor_iff_at_floor",
            "Medium.CompartmentDiscrete.boundary_floor_preserved",
            "Medium.CompartmentDiscrete.repair_capacity_floor_iff",
            "Medium.CompartmentDiscrete.stationary_capacity_meets_floor_iff",
            "Medium.CompartmentDiscrete.boundary_repair_price_ceiling_iff",
        ],
        assumptions=[
            "Члена скорости v в Lean нет — k вводится ступенью",
            "I-049: показатель неразличим данными — это и есть ниша, не опора",
            "FINDING-316: sqrt у порога — saddle-node, связка k=2 <-> sqrt есть предсказание-мост, не доказательство",
            "Дискретность меняет эффективную форму — обязателен контроль dt",
        ],
        target_setup=(
            "Сетка (L x v) на движке trace: L — стартовое повреждение, v — скорость нарастания стресса "
            "(--damage-rate). Исход градуированный — число шагов жизни, а не бинарный. L* фиксирован закрытой формой, "
            "свободный параметр — только v* на каждую форму."
        ),
        limitations=(
            "Перенос на биологию: литературные исходы бинарны по бедности измерения, градуированность — свойство модели; "
            "k может зависеть от cR, d, tau — не свипуется; L* как закрытая форма вне стационара не проверяется; "
            "проверяются три конкретные формы, а не пространство форм."
        ),
        run_blocker="Нужен v3-closeout EXP-2026-4102 и driver на новой base с обязательной секцией §15",
    )
)

# --- D-Q6 ---------------------------------------------------------------
DOCS.append(
    stage(
        "D-Q6",
        title="Что именно расходится у порога: груз D, его производная или время до смерти",
        question_ref="Q-021",
        hypothesis=(
            "У порога (h -> 1) в нашей модели расходится время до смерти (alpha_время -> 1 как 1/(1-h)), "
            "тогда как средний груз D-бар остаётся конечным (alpha_груз около 0), а производная dD-бар/dt расходится "
            "с alpha_произв -> 1: класс перехода — потеря сходимости линейного множителя, а не saddle-node FINDING-316."
        ),
        falsification=(
            "Гипотеза E1 опровергнута, если на пяти h-точках {0.99, 0.995, 0.998, 0.999, 0.9995} лог-лог регрессия даёт "
            "alpha_груз > 0.2 (груз расходится) ИЛИ alpha_время < 0.5 (время не расходится). "
            "Отдельно: если alpha_груз in [0.4, 0.6], то C-005 подтверждён и FINDING-316 переносится на нашу модель, "
            "и наша заявка на иной тип перехода падает — исход считается по E1, а не по внешним claim'ам."
        ),
        controls={
            "fires": (
                "Синтетика с заданными alpha_груз = 0 и alpha_время = 1: прибор обязан восстановить оба показателя "
                "с ошибкой <= 0.15; не восстановил — void."
            ),
            "silent": (
                "Перемешанные метки h по блокам: регрессия не должна давать R^2 > 0.5 и показателей в предсказанном "
                "диапазоне; дала — прибор видит h там, где его нет."
            ),
            "specific": (
                "Репер h = 0.9 даёт плато D-бар (alpha_груз = 0 +-0.1) как FINDING-306; репер gamma > gamma* даёт Collapse, "
                "а не расходимость (коллапс и расходимость различаются); узел a = 0 держится на gamma, не на h — сдвиг gamma "
                "при фиксированном h воспроизводит расходимость времени, значит механизм есть потеря множителя."
            ),
        },
        expected_effect=(
            "alpha_время = 1.00 +-0.15 на всех трёх срезах; alpha_груз = 0.0 +-0.1 (груз конечен — отличие от FINDING-316); "
            "alpha_произв = 1.00 +-0.15; C* конечен на всех точках с ошибкой <= 1e-12; T_смерти на held_out с ошибкой <= 15 %; "
            "R^2 >= 0.95 на alpha_время."
        ),
        parameters={
            "C0": 1.0,
            "tau_steps": 1000.0,
            "damage_load": 1.0,
            "Cmin": 0.5,
            "gamma_star": 0.001,
            "E_energy_per_step": 1.0,
            "cR_fixed": 0.5,
            "h_inherit": [0.99, 0.995, 0.998, 0.999, 0.9995],
            "gamma": [0.0005, 0.0009, 0.00099],
            "horizon_steps": 200000,
            "reper_h": 0.9,
            "reper_gamma_above": 0.001001,
            "note_grid_override": (
                "Своя сетка, объявлена до прогона: при базовом блоке README (tau=10, gamma~1, load=0.1) множитель "
                "a = 1 - 1/tau - gamma*load = -0.2 — пила, не сходимость. Узел a = 0 держится на gamma при tau = 1000."
            ),
            "unit_of_replication": "seed-world",
        },
        axes=[
            {"name": "h_inherit", "values": [0.99, 0.995, 0.998, 0.999, 0.9995], "role": "carrier"},
            {"name": "gamma", "values": [0.0005, 0.0009, 0.00099], "unit": "1/step", "role": "all below gamma_star = 1e-3"},
            {"name": "quantity", "values": ["D_bar", "dD_bar_dt", "T_death"], "role": "three measured quantities"},
            {"name": "horizon", "values": [200000], "unit": "steps", "role": "saturation; doubled at two points"},
        ],
        seeds=SEEDS,
        prior_results=[
            "FINDING-316 (статус: заявка снята): у Chao 2010 у порога стоит складка, груз конечен, расходятся производная и время",
            "FINDING-306: organic_damage_drift — при h<1 плато, при h=1 рост; корневой закон 12.9/21.1/30.3 против 1/(1-h)",
            "FINDING-EXP-2026-4103: D-Q6/D-Q5 closeout обработан main",
        ],
        kg_refs=["C-005", "C-007", "FINDING-316", "FINDING-306", "F-029", "Q-021"],
        competing=[
            "E1 (наше): расходится время, a = 1 - 1/tau - gamma*load -> 0; alpha_время ~ 1, alpha_груз ~ 0",
            "E2: расходится груз D-бар ~ (1-h)^(-1/2) — прямое предсказание FINDING-316",
            "E3: расходится производная, груз конечен — ровно как у Chao",
            "E4: C-005 верен, alpha_груз ~ 0.5 — корневой закон складки",
            "E5: C-007 верен, показатель 1/(m+1) по каналам",
        ],
        decision_delta={
            "if_positive": (
                "Заявка на иной тип перехода держится: расходится время, груз конечен — отличие от FINDING-316 сохранено "
                "и обосновано формулой; FINDING-316 закрывается как класс saddle-node; C-005 опровергнут для нашего класса."
            ),
            "if_negative": (
                "FINDING-316 переносится на нашу модель, заявка на новизну падает окончательно (второй раз после Chao); "
                "C-005 подтверждается; линия D-Q6 закрывается как репликация, ресурсы уходят на D-Q7..D-Q9."
            ),
            "if_void": "Реперы H/S/C/C-cheap не воспроизвелись на tau=10 — прибор переделывается.",
        },
        threshold_log_bf=3.0,
        held_out="h = 0.9998 (между последними точками, вне регрессии) и gamma = 0.0007; T_смерти предсказан с ошибкой <= 15 %",
        lean_basis=[
            "Medium.CompartmentDiscrete.capacity_step_error",
            "Medium.CompartmentDiscrete.stationary_capacity_meets_floor_iff",
            "Medium.RepairCapacity.stationary_anti_mono",
            "Medium.CompartmentDiscrete.capacity_step_strictly_contracts",
        ],
        assumptions=[
            "Расходимость по h в Lean не записана — перенос множителя a на h есть гипотеза ступени",
            "D-бар на длинном горизонте закрытой формы не имеет — асимптотика измеряется",
            "FINDING-316 — внешний результат (реконструкция Chao 2010), не наша модель",
            "C-005 и C-007 противоречат друг другу; проверяются они, а не третье утверждение",
        ],
        target_setup=(
            "Механика organ_damage_drift с фиксированными h; измеряются три величины: средний груз D-бар(t) на длинном "
            "горизонте, его производная dD-бар/dt, характеристическое время выхода/смерти. Показатель alpha в каждой "
            "f(h) ~ (1-h)^(-alpha) — лог-лог регрессия по пяти точкам."
        ),
        limitations=(
            "Перенос на биологию отсутствует: h — модельный параметр; у Chao не переизмеряется, сравниваются классы; "
            "alpha универсальностью не обладает (один класс калибровки); mu(t) не измеряется; горизонт 2e5 может быть "
            "недостаточен — контроль удвоением T в двух точках."
        ),
        run_blocker="Горизонт 2e5 шагов — самый тяжёлый из ступеней; порядок «после 2-3» соблюдается",
    )
)

# --- D-Q7 ---------------------------------------------------------------
DOCS.append(
    stage(
        "D-Q7",
        title="chi = g_внутр / g_граница: согласованность внутренней организации и границы",
        question_ref="Q-011",
        hypothesis=(
            "Выживание зависит от chi: при chi вдали от 1 (особенно chi < 1) число поколений до гибели падает, "
            "и это падение не объясняется только пересечением q-порога — оно идёт через разбавление внутреннего материала; "
            "кривая по chi немонотонна с максимумом при chi около 1."
        ),
        falsification=(
            "Гипотеза опровергнута, если выживание не зависит от chi: медианы числа поколений до гибели на шести "
            "chi-точках {0.1, 0.32, 0.5, 1.0, 3.2, 10} различаются менее чем на 15 % на всех трёх gamma-срезах при исправном "
            "fires-контроле и стабилизации по T. Вторая форма: если при фиксированном эффективном gamma_eff = gamma * f(chi) "
            "(f(chi) = 1/chi, объявлено заранее) кривые поколений по chi совпадают (|Delta| < 10 %), то chi не является "
            "отдельной переменной и «согласованность» сводится к оси подавления."
        ),
        controls={
            "fires": (
                "Синтетический генератор разбавления с заданными g_внутр и известным числом поколений: при chi = 0.1 прибор "
                "обязан восстановить падение числа поколений в пределах +-15 % от заданного; не восстановил — void."
            ),
            "silent": (
                "Перемешанные метки chi по блокам: подгонка «поколения ~ chi» на перемешанных должна дать R^2 < 0.2; "
                "больше — прибор видит chi там, где его нет."
            ),
            "specific": (
                "Равное done: плечо с подкачкой done до равного уровня для всех chi не должно давать chi-эффекта "
                "(даёт — эффект идёт мимо границы); правило f(chi) = 1/chi: при фиксированном gamma_eff кривые совпадают, "
                "если chi — переразметка; правило «RAF неизменен»: число поколений не меняется от изменения RAF."
            ),
        },
        expected_effect=(
            "N/N0 = 0.35 +-0.1 при chi = 0.1; 0.85 +-0.1 при chi = 10 (асимметрия); N/N0(1) = 1.0 — максимум; "
            "сдвиг N между T=8000 и T=16000 < 5 %; на held_out chi = 1.8: N/N0 in [0.75, 1.0]; "
            "при фиксированном gamma_eff разброс по chi остаётся > 15 % (chi не переразметка)."
        ),
        parameters={
            "calibration": BASE_CALIBRATION,
            "cR_fixed": 0.5,
            "chi": [0.1, 0.32, 0.5, 1.0, 3.2, 10.0],
            "f_chi": "1/chi",
            "generations_cap": [2000, 4000, 8000, 16000],
            "raf_structure": "fixed across arms",
            "baseline_N0_at_gamma_0.5": 300,
            "unit_of_replication": "seed-world",
        },
        axes=[
            {"name": "chi", "values": [0.1, 0.32, 0.5, 1.0, 3.2, 10.0], "role": "carrier; 1.0 is the coherence control"},
            {"name": "gamma", "values": [0.2, 0.5, 0.9], "unit": "1/step", "role": "all below gamma_star = 1.0"},
            {"name": "T", "values": [2000, 4000, 8000, 16000], "unit": "generations", "role": "horizon control"},
            {"name": "raf_structure", "values": ["fixed"], "role": "held constant by design"},
        ],
        seeds=SEEDS,
        prior_results=[
            "FAST-S7A-05: разбавление при рассогласовании",
            "L-104: computational autopoiesis — рамка, не измерение",
            "ELEPHANT-MAP §1 часть 4",
            "FINDING-self-maintenance: самоподдержание изучено, производство предпосылок — нет",
        ],
        kg_refs=["F-011", "L-104", "FAST-S7A-05", "Q-011"],
        competing=[
            "E1: динамическая согласованность — самостоятельное условие; chi != 1 убивает даже при покрытой границе",
            "E2: chi действует только через доказанную границу decay*qmin <= done",
            "E3: зависимость — артефакт горизонта (при большем T эффект исчезает)",
            "E4: зависимость от chi — просто переразметка gamma",
        ],
        decision_delta={
            "if_positive": (
                "Динамическая согласованность входит отдельной осью; Compartment в core получает вторую границу помимо gamma "
                "и cR; L-104/FAST-S7A-05 получают первое численное подтверждение в нашем классе; D-Q9 получает ось для knock-out."
            ),
            "if_negative": (
                "Динамическая согласованность не является условием существования в этом классе систем — прямая цитата критерия "
                "очереди; линия «разделение» требует иного механизма; L-104 переносится в NOT-CLAIMED без нашей поддержки."
            ),
            "if_void": "Прибор или горизонт не выдержал — новая версия предрегистрации.",
        },
        threshold_log_bf=3.0,
        held_out="chi = 1.8 (между 1.0 и 3.2) и gamma = 0.35; тот же знак и размер +-30 %",
        lean_basis=[
            "Medium.CompartmentDiscrete.boundary_floor_iff_at_floor",
            "Medium.CompartmentDiscrete.boundary_floor_preserved",
            "Medium.CompartmentDiscrete.repair_capacity_floor_iff",
            "Medium.CompartmentDiscrete.stationary_capacity_meets_floor_iff",
            "Medium.CompartmentDiscrete.boundary_repair_price_ceiling_iff",
            "Medium.CompartmentDiscrete.energy_non_decreasing_when_repair_affordable",
        ],
        assumptions=[
            "chi и скорости g_внутр/g_граница в Lean отсутствуют",
            "CPA / computational autopoiesis (L-104) — литературный якорь, не наша формула",
            "Разбавление при рассогласовании (FAST-S7A-05) — наблюдение из литературы, переносимость не установлена",
            "F-011 — формула, статус не verified",
            "Отсутствие зависимости не равно «согласованность не нужна» — контроль горизонта обязателен",
        ],
        target_setup=(
            "Sweep chi in {0.1 .. 10} лог-равномерно, RAF/структура неизменны; метрики: разбавление внутреннего материала, "
            "число поколений до гибели, потеря самоподдержания. Внутренняя скорость g_внутр и скорость границы g_граница — "
            "раздельные параметры."
        ),
        limitations=(
            "Перенос на CPA/автопоэзис отсутствует; правило f(chi) = 1/chi — одно из многих; chi = 1 оптимален в этой модели, "
            "не в мире; T = 16000 может быть мало для chi > 3.2."
        ),
        run_blocker="Требует Compartment в core с раздельными g_внутр/g_граница; в текущем core/src/compartment.rs одна ось (gamma, tau)",
    )
)

# --- D-Q8 ---------------------------------------------------------------
DOCS.append(
    stage(
        "D-Q8",
        title="Ниша feedback / yoked / clamped: участие в создании своих условий",
        question_ref="Q-011",
        hypothesis=(
            "Feedback-плечо отличается от yoked: q_env имеет медиану >= 0.05 и нижнюю 95%-бутстрап-границу > 0 на 64 тестовых "
            "средах, тогда как yoked даёт q_env = 0 — собственная деятельность системы меняет её будущие условия."
        ),
        falsification=(
            "Гипотеза опровергнута, если любое из: (а) эффект не переживает создателя (после удаления строителя q_env неотличим "
            "от no_builder); (б) A \\ B_mapped пусто; (в) fires- или sham-плечо воспроизводит q_env > 0; (г) delay-matched контраст "
            "не подтверждается; (д) cap_excluded > 0.2 (медиана по средам) — исход grid_artifact_suspected; (е) контраст живёт "
            "только при lambda = 1.0."
        ),
        controls={
            "fires": (
                "do(s = 0): принудительное обнуление деятельности обязано дать ровно no_builder (q_env = 0); не дало — прибор "
                "не связывает s с исходом."
            ),
            "silent": "no_builder: без строителя q_env = 0 по построению; любое q_env > 0 здесь — шум прибора, а не эффект.",
            "specific": (
                "sham (оплата C без изменения среды) даёт q_env = 0 — даёт > 0 значит эффект есть оплата; leftover: A \\ B_mapped "
                "пусто значит нет эффекта; delay-matched пары при равной задержке — различие обязано сохраниться иначе эффект есть задержка."
            ),
        },
        expected_effect=(
            "median(q_env) >= 0.05 при s = 0.05, kappa = 5, lambda = 1, bootstrap-lower > 0 на 64 средах; sham и no_builder дают "
            "ровно q_env = 0; медиана(q_env) при s = 0.2 в 1.5-2.5 раза выше, чем при s = 0.02; cap_excluded медиана < 0.05; "
            "вторичные lambda in {0.5, 2.0} дают median(q_env) >= 0.03."
        ),
        parameters={
            "damage_rate_model": "d0/(1+kappa*s)",
            "d0": 0.01,
            "kappa_primary": 5.0,
            "kappa_secondary": [2.0, 10.0],
            "s": [0.0, 0.02, 0.05, 0.1, 0.2],
            "gamma": [0.2, 0.5, 0.9],
            "cR_fixed": 0.5,
            "lambda": [1.0, 0.5, 2.0],
            "lambda_primary": 1.0,
            "grid_G_states": 648,
            "grid_G_map_local_cells_max": 1.0,
            "confirmatory_environments": 64,
            "note_grid_override": (
                "Ступень следует операционализации PROP-EXPER-HSPACE rev 5 (d0=0.01, kappa=5), а не блоку README §2.3 "
                "с фиксированным d — расхождение объявлено до прогона."
            ),
            "unit_of_replication": "seed-world",
        },
        axes=[
            {"name": "arm", "values": ["feedback", "no_builder", "sham", "yoked"], "role": "treatment arms"},
            {"name": "s", "values": [0.0, 0.02, 0.05, 0.1, 0.2], "role": "activity intensity"},
            {"name": "kappa", "values": [5.0, 2.0, 10.0], "role": "environment strength; 5.0 primary"},
            {"name": "gamma", "values": [0.2, 0.5, 0.9], "unit": "1/step", "role": "diagram slice"},
            {"name": "lambda", "values": [1.0, 0.5, 2.0], "role": "fit control; 1.0 primary"},
        ],
        seeds=SEEDS,
        prior_results=[
            "PROP-EXPER-HSPACE-20261126-2319 rev 5: proposal опубликован, payload_sha256=a75894e8...80f6 принят main",
            "EXP-2026-4104: задача ещё не опубликована; прогон запрещён до неё",
            "Q-011, F-011, L-104, EV-FINDING-158/191/192/270/271/275",
        ],
        kg_refs=["F-011", "L-104", "Q-011"],
        competing=[
            "E1: деятельность создаёт условия — feedback != yoked по q_env",
            "E2: различие — артефакт задержки (feedback получает среду раньше)",
            "E3: различие — артефакт сетки (контраст живёт только на G_map)",
            "E4: различие — оплата, а не среда (sham воспроизводит)",
            "E5: различие живёт только при lambda = 1.0",
        ],
        decision_delta={
            "if_positive": (
                "Участие в создании своих условий — измеримое свойство нашего класса; EXP-2026-4104 получает научную основу; "
                "система производит предпосылки удержания — шаг за пределы самоподдержания."
            ),
            "if_negative": (
                "Собственная деятельность не меняет будущие условия в этом классе — прямая цитата критерия очереди; "
                "ELEPHANT-MAP (часть про среду) теряет механизм; EXP-2026-4104 закрывается без публикации; "
                "D-Q9 не получает ось «среда»."
            ),
            "if_void": "grid_artifact_suspected: сетка G_map переделывается; PROP-EXPER-HSPACE ревизуется до прогона.",
        },
        threshold_log_bf=3.5,
        held_out="s = 0.035 и gamma = 0.35 вне окна; median(q_env) in [0.03, 0.08], bootstrap-lower > 0",
        lean_basis=[
            "Medium.CompartmentDiscrete.boundary_floor_iff_at_floor",
            "Medium.CompartmentDiscrete.boundary_floor_preserved",
            "Medium.CompartmentDiscrete.repair_capacity_floor_iff",
            "Medium.CompartmentDiscrete.stationary_capacity_meets_floor_iff",
            "Medium.CompartmentDiscrete.boundary_repair_price_ceiling_iff",
            "Medium.CompartmentDiscrete.energy_non_decreasing_when_repair_affordable",
        ],
        assumptions=[
            "«Создание своих условий» не формализовано: feedback/yoked/V_T в Lean отсутствуют",
            "A = V_T(build) \\ V_T(no_builder) — вычисление на сетке, не теорема; артефакты сетки возможны",
            "Yoked — свойство контроля, не механизма",
            "q_env — производная величина: статистика, не доказательство",
        ],
        target_setup=(
            "Main-owned Habitat wrapper: создатель платит C за локальное shelter s, затем удаляется; проба использует фиксированную "
            "политику. damage_rate = d0/(1+kappa*s), d0 = 0.01, kappa = 5. Марковское состояние G включает energy, damage и local cells; "
            "V_T — backward reachability. A = V_T(build) \\ V_T(no_builder); основной контраст — A \\ B_mapped после leftover-сопоставления."
        ),
        limitations=(
            "Одна фиксированная политика и локальный статический патч: не полный viability kernel Life, не эволюция, "
            "не закрытие общего feedback/yoked/clamped вопроса; проверены шесть конкретных альтернатив (E2-E5), не все возможные."
        ),
        run_blocker="Прогон запрещён до публикации EXP-2026-4104 с main-owned Habitat driver",
    )
)

# --- D-Q9 ---------------------------------------------------------------
DOCS.append(
    stage(
        "D-Q9",
        title="Граф процессов из кода + knockout/rescue: причинное замыкание",
        question_ref="Q-021",
        hypothesis=(
            "Построенный из кода граф процессов (энергия -> ремонт -> способность -> граница -> смерть, 7 узлов, 9 рёбер) "
            "замкнут и причинно корректен: каждый из 7 узлов при knock-out'е сдвигает исход в предсказанном направлении, "
            "а rescue возвращает исход побитово (тот же SHA траектории)."
        ),
        falsification=(
            "Гипотеза опровергнута, если: (а) >= 2 из 7 узлов при knock-out не дают сдвига, превышающего зарегистрированный порог "
            "эффекта; (б) любой rescue не восстанавливает SHA траектории контроля; (в) knock-out двух узлов даёт тот же сдвиг, что "
            "и каждого по отдельности (избыточность); (г) knock-out среднего узла (ремонт) даёт сдвиг, неотличимый от knock-out "
            "первого узла (энергия) — граф является цепочкой, а не сетью."
        ),
        controls={
            "fires": (
                "Каждый knock-out обязан сдвинуть исход в предсказанном направлении на gamma = 0.5: ko_N3 (способность заморожена "
                "на C0) снимает Collapse; ko_N2 (done = 0) даёт FellApart; ko_N1 (энергия бесконечна) снимает Starved — три точных "
                "предсказания вместо «сдвинулось»."
            ),
            "silent": (
                "seeds = [] воспроизводится: два независимых запуска дают одинаковый SHA (провенанс, не научный исход); "
                "расхождение значит void. ko_N7 (смерть) даёт Alive всегда; если не всегда — вырожденный узел, фиксируется."
            ),
            "specific": (
                "rescue_Ni после ko_Ni возвращает тот же SHA траектории, что none; ko_{N3,N2} даёт иной сдвиг, чем ko_N3 и ko_N2 "
                "по отдельности (нет избыточности); ko_N2 (средний) и ko_N1 (первый) дают разные сдвиги — граф сеть, не цепочка."
            ),
        },
        expected_effect=(
            "Бинарные исходы на 7 узлах: ko_N1 снимает Starved; ko_N2 вводит FellApart; ko_N3 снимает Collapse; ko_N4 снимает "
            "Collapse; ko_N5 снимает FellApart; ko_N6 и ko_N7 дают все Alive; rescue_N2/5/6 дают побитово тот же SHA; "
            "двойной ko_{N3,N2} даёт SHA, отличный от обоих одиночных; при gamma = 0.5, cR = 0.5 все сдвиги воспроизводятся."
        ),
        parameters={
            "calibration": BASE_CALIBRATION,
            "cR_fixed": 0.5,
            "nodes": ["N1_energy", "N2_repair_done", "N3_capacity", "N4_load", "N5_decay", "N6_integrity_q", "N7_death"],
            "edges": [
                "N1->N2", "N2->N6", "N3->N2", "N3->N5", "N4->N3", "N4->N5", "N5->N6", "N6->N7", "N3->N7",
            ],
            "knockouts": 7,
            "rescues": 3,
            "double_knockouts": ["N1,N3", "N3,N2", "N2,N6"],
            "horizon_steps": 10000,
            "unit_of_replication": "none (deterministic; seeds = [] is an asserted claim)",
        },
        axes=[
            {"name": "arm", "values": ["none", "ko_N1..ko_N7", "rescue_N2/5/6", "double_ko"], "role": "interventions"},
            {"name": "gamma", "values": [0.2, 0.5, 0.9], "unit": "1/step", "role": "diagram slice"},
            {"name": "s", "values": [0.0], "role": "constant load: graph without niche"},
        ],
        seeds=[],
        prior_results=[
            "F-022: не считалась на нашей модели (цитата DESIGN-QUEUE)",
            "FINDING-337: граф kg/ был не пуст, а невидим — про граф kg/, не про граф процессов",
            "EXP-2026-4108 v2: seeds = [] прецедент детерминированного класса (25 прогонов, 5/5 gates PASS)",
        ],
        kg_refs=["F-022", "FINDING-337", "Q-021"],
        competing=[
            "E1: граф верен — 7 узлов, 9 рёбер, knock-out каждого даёт предсказанный сдвиг",
            "E2: граф неполон — есть обходные пути, ряд узлов при knock-out не даёт эффекта",
            "E3: граф избыточен — несколько узлов суть один механизм под разными именами",
            "E4: rescue возвращает не то — исход совпадает, траектория нет",
            "E5: граф есть переразметка линейной цепочки",
        ],
        decision_delta={
            "if_positive": (
                "Граф замкнут и причинно корректен — F-022 впервые посчитан на нашей модели; Compartment в core получает карту "
                "причин (каждый узел даёт класс knock-out и rescue задач); формируется основание для D-Q2/D-Q3."
            ),
            "if_negative": (
                "Граф переделывается по результату (какие рёбра ложны — это ценнее положительного исхода); «граф был цепочкой, "
                "а не сетью» значит Compartment в core линейная система и D-Q7/D-Q8 на нём без новой структуры не работают; "
                "F-022 остаётся не посчитанным и это фиксируется явно."
            ),
            "if_void": "rescue не побитовый — реализация rescue неверна, ступень перезапускается с новой версией.",
        },
        threshold_log_bf=3.0,
        held_out="gamma = 0.7, cR = 0.75 вне трёх срезов; все 7 knock-out'ов дают предсказанные направления, rescue побитовый",
        lean_basis=[
            "Medium.CompartmentDiscrete.capacity_step_error",
            "Medium.CompartmentDiscrete.stationary_capacity_meets_floor_iff",
            "Medium.CompartmentDiscrete.boundary_floor_iff_at_floor",
            "Medium.CompartmentDiscrete.repair_capacity_floor_iff",
            "Medium.CompartmentDiscrete.boundary_repair_price_ceiling_iff",
            "Medium.CompartmentDiscrete.energy_non_decreasing_when_repair_affordable",
        ],
        assumptions=[
            "Графа процессов в Lean нет: F-022 не считалась, FINDING-337 — про граф kg/",
            "Причинность ≠ корреляция: do-оператор на детерминированной модели сильнее корреляции, слабее биологического опыта",
            "Полнота графа не проверяется — проверяется верность построенного графа",
            "Отсутствие утечки не доказывается: эффект может отсутствовать из-за обходного пути",
        ],
        target_setup=(
            "Граф процессов строится из core/src/compartment.rs (7 узлов, 9 рёбер, каждое звено имеет доказанную закрытую форму). "
            "knock-out узла — замена замороженным значением; rescue — возврат после knock-out'а с проверкой побитового SHA "
            "траектории. Двойные knock-out'ы — проверка аддитивности."
        ),
        limitations=(
            "Полнота графа не проверяется; биологическая причинность отсутствует (do на детерминированном коде); "
            "F-022 не доказывается совпадением с нашим графом; перенос на Life за пределами ступени "
            "(после переноса граф может получить узлы орган/кожа/поле)."
        ),
        run_blocker="Строго после переноса Compartment в core (пункт 1 очереди)",
    )
)


def main() -> int:
    out = pathlib.Path(__file__).resolve().parent
    for doc in DOCS:
        path = out / f"{doc['stage']}.json"
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{path.name}: prereg_sha={doc['prereg_sha'][:12]}...")
    print(f"{len(DOCS)} предрегистрации записаны в {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
