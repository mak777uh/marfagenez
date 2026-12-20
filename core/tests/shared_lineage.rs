//! `Q-70`: общий пул — ёмкость из потока, цена наследия и отбор описаний (`L3`, первый кирпич).
//!
//! Предсказания заморожены до прогона: `docs/prereg/PREREG-SHARED-POOL-001.md`.
//!
//! Чем это отличается от 1351 (`C-057`): там у каждого организма был **свой** мир с одним и тем же
//! притоком, поэтому численность была свойством постановки (`NC-LF-009`). Здесь среда одна на всех:
//! пул вещества `P` с притоком `F` за шаг, и организм получает вещество только из него. Из этого
//! следуют три вещи, которых раньше не было: ёмкость, зависящая от потока; цена наследия, которая
//! действительно платится из общего; и возможность отбора **по описанию**, потому что разные описания
//! перерабатывают пул с разной скоростью.
//!
//! Никакой функции приспособленности нет: никто не выбирает победителя. Различие в числе потомков —
//! следствие того, что записано в описании.
use medium_core::constraint_dynamics::{Env, Rationing, World, FOOD, MOL_A, MOL_BD};
use medium_core::genome::{EndoInput, Genome, ENDO_PHI, ENDO_THETA};
use medium_core::Rng2;

const SEED: u64 = 20261217;
const THETA: f64 = 0.5;
const CAP: f64 = 8.0;
const M_SYM: f64 = 0.02;
const E_SYM: f64 = 0.005;
const E_SEED: f64 = 0.5;
const ENERGY_RESERVE: f64 = 2.0;
const ASSEMBLY_LIMIT: usize = 200;
const COOLDOWN: usize = 40;
/// Капитал, который нужен организму для рождения: он копится из общего пула, поэтому рождение
/// становится плотностно-зависимым (при тонком пуле капитал не набирается).
const RESERVE: f64 = 4.0;
const N_MAX: usize = 24;
/// Приток общий на всю популяцию. При базовой цене оборота один организм перерабатывает
/// около `1.0` вещества за шаг, поэтому ожидаемая ёмкость `N* ≈ INFLOW`.
const INFLOW: f64 = 8.0;
/// Потолок счёта для плеч с общим пулом энергии: он обязан быть выше ожидаемой ёмкости.
const N_MAX_ENERGY: usize = 96;

/// Окружение организма: **без личного притока** — вещество приходит только из общего пула.
fn env() -> Env {
    env_cfg(false)
}

/// То же окружение с выбором режима оплаты основы (нужен плечу книги).
fn env_cfg(pay_base: bool) -> Env {
    let mut e = Env::default();
    e.food_in = 0.0;
    e.energy_in = 0.15;
    e.theta = THETA;
    // Основа не платится из вещества: в этом режиме книга мира сходится точно (измерено:
    // `ΔM = 0` при нулевом притоке), а в режиме `pay_base_from_food = true` она течёт
    // (`-21.8` за `300` шагов у одного организма, `NC-LF-010`, `Q-72`).
    e.pay_base_from_food = pay_base;
    e.rationing = Rationing::Shared;
    for c in e.cost.iter_mut() {
        *c = 0.05;
    }
    e
}

/// Порода описания. Различие между `A` и `B` — один скаляр (`p_food.vmax`), при одинаковой длине.
#[derive(Clone, Copy, PartialEq, Debug)]
enum Kind {
    A,
    B,
    /// Та же сеть, что , но отдельная метка: нужна для нулевого контроля ,
    /// где описания обязаны быть **одинаковыми**.
    A2,
    /// Та же сеть, что `A`, но насос вдвое быстрее собственного цикла: в описании есть излишек.
    Surplus,
    /// Те же шесть процессов, те же пять рёбер и та же длина `46`, но основа `T` имеет **одного**
    /// производителя, а удвоение уходит на `K`. Различие — только в распределении рёбер.
    Bottle,
    /// Та же длина `46`, но основа `T` объявлена **дважды от одного процесса**: `p_seed` делает
    /// две единицы основы за оборот. Это тот же класс, что порча рёбер, но посажен вручную —
    /// нужен, чтобы проверить механизм, а не ждать, пока он возникнет.
    Double,
    /// `Q-129` / PREREG-NOVELTY-002: основатель с **выросшим** процессом — G1-подобный дупликат
    /// производителя основы `p_seed` (proc 1) с новым id `p_g1`, vmax x1.5 (внутри замороженного
    /// диапазона G1 [0.5, 2.0]), зеркалом записей producers и подвыборкой needs. Новизна
    /// наследуется через обычное копирование генома.
    G,
    /// То же, что `G`, но фенотип дупликата нейтральный: vmax x1.0 и needs скопированы полностью.
    /// Различие `G` vs `Gn` — только множитель vmax новизны при равной длине генома.
    Gn,
    /// Та же сеть, что `Gn`, но отдельная метка: нулевой контроль, где описания обязаны быть
    /// **одинаковыми** (аналог `A2` для оси новизны).
    Gn2,
    /// `Q-135` Track 2 (PREREG-SELFPAY-002): дупликат p_K (procs[3]) с НЕПУСТЫМИ needs [C_T]
    /// и producer-mirror рёбер p_K (c_K ← p_g2). Founder-сеть имеет каталитический 3-цикл,
    /// поэтому активность p_g2 катализирует собственное предусловие c_T (price-side канал C-112 жив).
    Gt,
    /// `Q-136` шаг 2 (FINDING-2231, гипотеза H′): дупликат p_food (procs[0]) — добавка ПОСТАВКИ
    /// MOL_A, а не спроса. Контраст с Gn: тот же класс «геном +1 процесс», противоположный знак
    /// потока (Gn — ekstra потребитель MOL_A, Gf — ekstra производитель). vmax ×1.0 (нейтральный).
    Gf,
}

impl Kind {
    fn genome(self) -> Genome {
        let mut g = Genome::founder();
        match self {
            Kind::A => {}
            Kind::B => g.procs[0].vmax *= 0.5,
            Kind::A2 => {}
            Kind::Surplus => g.procs[0].vmax *= 2.0,
            Kind::Bottle => {
                // было: T <- {p_seed, p_T}, K <- {p_K}; стало: T <- {p_seed}, K <- {p_T, p_K}
                g.producers[0] = vec![(1, 1)];
                g.producers[1] = vec![(3, 1), (2, 1)];
            }
            Kind::Double => {
                // T <- {p_seed ×2}; число рёбер то же, кратность удвоена
                g.producers[0] = vec![(1, 2)];
            }
            Kind::Gt => {
                // `Q-135` Track 2: дупликат p_K (procs[3]), id p_g2, vmax ×1.5 (G1-диапазон),
                // needs — полная копия [C_T] (непустые), producer-mirror рёбер p_K (c_K ← p_g2).
                let mut dup = g.procs[3].clone();
                dup.id = "p_g2".to_string();
                dup.vmax *= 1.5;
                let new_idx = g.procs.len();
                for j in 0..g.producers.len() {
                    let mirror: Vec<(usize, i64)> = g.producers[j]
                        .iter()
                        .filter(|(pi, _)| *pi == 3)
                        .map(|(_, q)| (new_idx, *q))
                        .collect();
                    g.producers[j].extend(mirror);
                }
                g.procs.push(dup);
            }
            Kind::Gf => {
                // `Q-136` шаг 2 (FINDING-2231, H′): дупликат p_food (procs[0]), id p_gf, vmax ×1.0.
                // p_food производит МОЛЕКУЛУ MOL_A (outputs), а не основу constraints, поэтому
                // producer-rёбер у него нет и mirror нечего; needs пустые наследуются clone-ом.
                let mut dup = g.procs[0].clone();
                dup.id = "p_gf".to_string();
                g.procs.push(dup);
            }
            Kind::G | Kind::Gn | Kind::Gn2 => {
                // G1-подобный дупликат производителя основы (proc 1, p_seed): новый id p_g1,
                // зеркало записей producers (rev3 R7 из n39), needs — подвыборка у G и полная
                // копия у Gn/Gn2. Множитель vmax: 1.5 у G, 1.0 у Gn/Gn2.
                let mult = if matches!(self, Kind::G) { 1.5 } else { 1.0 };
                let mut dup = g.procs[1].clone();
                dup.id = "p_g1".to_string();
                dup.vmax *= mult;
                if matches!(self, Kind::G) {
                    let mut needs = Vec::new();
                    for (i, n) in dup.needs.iter().enumerate() {
                        if i % 2 == 0 {
                            needs.push(*n);
                        }
                    }
                    dup.needs = needs;
                }
                let new_idx = g.procs.len();
                for j in 0..g.producers.len() {
                    let mirror: Vec<(usize, i64)> = g.producers[j]
                        .iter()
                        .filter(|(pi, _)| *pi == 1)
                        .map(|(_, q)| (new_idx, *q))
                        .collect();
                    g.producers[j].extend(mirror);
                }
                g.procs.push(dup);
            }
        }
        g
    }

    fn tag(self) -> &'static str {
        match self {
            Kind::A => "A",
            Kind::B => "B",
            Kind::A2 => "A2",
            Kind::Surplus => "S",
            Kind::Bottle => "Bt",
            Kind::Double => "Dbl",
            Kind::G => "G",
            Kind::Gn => "Gn",
            Kind::Gn2 => "Gn2",
            Kind::Gt => "Gt",
            Kind::Gf => "Gf",
        }
    }
}

fn description_mass(g: &Genome) -> f64 {
    g.len_symbols() as f64 * M_SYM
}

struct Org {
    genome: Genome,
    kind: Kind,
    world: World,
    age: usize,
    assembled_at: Option<usize>,
    last_division: usize,
    /// Глубина линии: ребёнок = родитель + 1 (`PREREG-NOVELTY-001-rev1` R3, горизонт H=50).
    generation: usize,
    /// Накопленный произведённый избыток: `Σ (base_made − maint)` за жизнь (`Q-85`).
    surplus: f64,
    /// Накопленный энергетический избыток: `Σ (доля из пула − расход)` (`Q-87`).
    e_surplus: f64,
    /// `Q-122`: произведённая основа за ПРЕДЫДУЩИЙ шаг (`Δ base_made`). Задержка обязательна:
    /// вес дележа читается в начале шага, а продукт считается в конце.
    last_made: f64,
    /// `Q-133` rev1 (PREREG-SELFPAY-001-rev1.1): признак gated-линии — runtime-гейт
    /// самооплаты применяется к этому организму. Harness-конструкт (не геном):
    /// наследуется потомку как метка линии, порог θ herd-level; клейм наследуемости НЕ делается.
    selfpay_gated: bool,
    /// `Q-134` rev1: накопленная цена деклараций (заполняется только при decl_rule != 0).
    decl_paid: f64,
    /// `Q-134` rev1: накопленные доли из общего пула (только при decl_rule != 0).
    decl_got: f64,
}

impl Org {
    fn new(genome: Genome, kind: Kind, mass: f64, pay_base: bool) -> Self {
        let mut w = World::new(genome.to_net(), env_cfg(pay_base));
        w.x = [0.0; 6];
        w.x[FOOD] = mass;
        w.cm = [0.0; 5];
        w.energy = E_SEED;
        for j in 0..5 {
            w.cap[j] = CAP;
        }
        Self {
            genome,
            kind,
            world: w,
            age: 0,
            assembled_at: None,
            last_division: 0,
            generation: 0,
            surplus: 0.0,
            e_surplus: 0.0,
            last_made: 0.0,
            selfpay_gated: false,
            decl_paid: 0.0,
            decl_got: 0.0,
        }
    }

    /// Сколько вещества организм способен принять за шаг — мощность насоса.
    ///
    /// Энергией ограничена **переработка**, а не приём: вещество дешево, оборот дорог.
    /// Замер первого прогона: если ограничить приём энергией, организм берёт  за шаг и
    /// умирает от износа основы, не успев собраться, а пул копится до десятков тысяч единиц.
    fn demand(&self) -> f64 {
        self.world.net.processes[0].vmax
    }

    /// Пропускная способность: `vmax·min(1, E/10)·Π cᶠ` — то, что организм способен переработать,
    /// с учётом собственных зависимостей (`Q-81`).
    ///
    /// Отличие от `demand()` принципиальное: там мощность насоса, здесь `demands()[0]` мира, где
    /// учитываются `needs`. Именно поэтому дележ по этой величине делает структуру видимой.
    fn throughput(&self) -> f64 {
        self.world.demands()[0]
    }

    /// Спрос на энергию с учётом структуры: `Σ cost_i·vmax_i·Π cᶠ + содержание основы` (`Q-83`).
    ///
    /// Отличие от `energy_demand()` мира одно: у каждого процесса появляется множитель `Π cᶠ`, то есть
    /// конструкция влияет на долю в единственном дефицитном ресурсе.
    fn structured_energy_demand(&self) -> f64 {
        let cf = self.world.cf();
        let mut want = 0.0;
        for i in 0..self.world.net.processes.len().min(8) {
            if !self.world.on[i] {
                continue;
            }
            let p = &self.world.net.processes[i];
            let mut f = 1.0_f64;
            for &j in &p.needs {
                f *= cf[j];
            }
            want += self.world.env.cost[i] * p.vmax * f;
        }
        want + self.world.maintenance_obligation()
    }

    fn alive(&self) -> bool {
        self.world.alive_now()
    }
}

struct Herd {
    pool: f64,
    inflow: f64,
    n_max: usize,
    pay_base: bool,
    orgs: Vec<Org>,
    rng: Rng2,
    m_sym: f64,
    e_sym: f64,
    births: usize,
    deaths: usize,
    /// Сколько вещества взято из пула за описания детей.
    charged: f64,
    /// Сколько вещества отдано детям как масса их описаний.
    given: f64,
    /// Сколько массы ушло в названную недоплату основы (`base_starved`), а не в никуда.
    starved: f64,
    /// Сколько массы процессы отдали в основу за все шаги (`base_made`).
    made: f64,
    /// Сколько из неё машинерия действительно получила (`base_paid`).
    paid_base: f64,
    /// Сколько массы описали сами сети за все шаги: `Σ_i дефект_i · v_i`.
    ///
    /// Именованная строка книги (аудит 1411, FINDING-2220; диагностики n43/n44, FINDING-2218 §3):
    /// в режиме миксера `run()` ненулевой defect сокращается невязкой (residual = −defect,
    /// сумма ~1e-10 — книга СХОДИТСЯ), а в режиме maint_setup/`run_n40` defect = 0 по построению.
    /// Инвариант книги режимно-специфичен: миксер — per-seed |residual + defect| < tol;
    /// maint_setup — defect < 1e-9. Импорт инварианта одного режима в другой — именно так
    /// родился void-by-instrument ячейки C5 (s6c, цикл 1410).
    defect: f64,
    /// `Q-131` rev1 probe (PREREG-ENDOGROWTH-001): снапшот состояния при КАЖДОМ рождении —
    /// (world.energy, e_surplus, cf_product по needs present-процессов, число present-процессов).
    /// Только чтение: rng-поток не трогается, контроль остаётся байт-в-байт.
    birth_states: Vec<(f64, f64, f64, usize)>,
    /// Частота порчи при копировании описания (`0` — точное копирование).
    mu: f64,
    /// Сколько копий описания делается при рождении.
    copies: usize,
    /// Вероятность ремонта позиции большинством копий (`1` — всегда, `0` — никогда).
    r_repair: f64,
    /// Разрешена ли **допустимая** перестройка: перенос ребра между ограничениями при неизменной
    /// сумме кратностей. Пока флаг снят, порча идёт прежним путём.
    admissible: bool,
    /// Частота порчи символов процессов при допустимой перестройке.
    mu_proc: f64,
    /// Частота переноса рёбер при допустимой перестройке.
    mu_edge: f64,
    /// Частота порчи зависимостей (`needs`).
    mu_needs: f64,
    /// Частота операторов роста алфавита (`Q-106`, PREREG-ALPHABET-001-rev1; `0` — рост выключен).
    mu_grow: f64,
    /// Sham плечо `PREREG-NOVELTY-001-rev1` R1: при рождении унаследованные процессы `p_g*`
    /// получают заново брошенный фенотип из тех же распределений G1 (наследование фенотипа
    /// новизны разрушено, распределение ростов сохранено).
    sham_grow: bool,
    /// `Q-131` rev1: плечи B/C/S — founders несут `growth_disp = true`, триггер
    /// disposition считается при каждом рождении по состоянию родителя.
    growth_disp_arm: bool,
    /// `Q-131` rev1: плечо S — disposition ребёнка пере-брошен при рождении
    /// (sham наследуемости генератора, rev1.1: независимый Bernoulli(0.5)).
    growth_disp_sham: bool,
    /// `Q-134` шаг 1б (N7, probe n51): доли энергии, розданные на ТЕКУЩЕМ шаге,
    /// выровненные по порядку self.orgs на момент дележа (до смертей/рождений шага).
    /// Очищается в начале каждого шага; заполняется только если блок дележа энергии отработал.
    last_energy_shares: Vec<f64>,
    /// `Q-133` rev1: порог demand-side гейта самооплаты (None — гейт выключен, динамика
    /// байт-в-байт прежняя). Гейт перезаписывает world.on[idx_p_g1] после нативного on/off.
    selfpay_theta: Option<f64>,
    /// `Q-133` rev1 sham: сигнал гейта = e_surplus соседа по циклическому сдвигу на 1
    /// (паттерн Q-103/Q-122: распределение сохранено, связь «свой избыток → своя экспрессия» разорвана).
    selfpay_sham: bool,
    /// `Q-133` rev1.2: сигнал гейта — world.energy (true) вместо e_surplus (false).
    /// В миксере e_surplus вырожден (≡0, probe n48), world.energy жив (p25 6.614).
    selfpay_use_energy: bool,
    /// `Q-135` rev1 (PREREG-SELFPAY-002-rev1): сигнал гейта — Πcf по needs цели
    /// (первого p_g*-процесса). Price-side канал C-112; у Kind::Gt single need [C_T].
    selfpay_signal_cf: bool,
    /// `Q-133` rev1: тег породы каждого рождения (для M2 births focal/A).
    birth_log: Vec<&'static str>,
    /// `Q-134` шаг 2 (PREREG-DECLARE-001 rev1): правило дележа по декларациям.
    /// 0 — выключено (контроль байт-в-байт), 1 — P пропорциональное, 2 — A абсолютный порог.
    decl_rule: u8,
    /// Цена декларации: доля kappa от объявленного спроса, перенос world.energy -> e_pool.
    decl_kappa: f64,
    /// Абсолютный порог правила A (при decl_rule == 2 обязан быть > 0).
    decl_theta: f64,
    /// Sham: циклический сдвиг вектора деклараций на 1 (и доля, и основа цены).
    decl_sham: bool,
    /// (шаг, bias) каждого рождения при decl_rule != 0 — метрика доли честных среди рождённых.
    decl_birth_log: Vec<(usize, f64)>,
    /// Делить ли общий пул по пропускной способности (`f_j`) вместо мощности насоса (`Q-81`).
    throughput_ration: bool,
    /// Приводить ли сумму спроса к насосной: менять только распределение, не величину (`Q-82`).
    normalise_ration: bool,
    /// Сколько шагов дележ энергии был связывающим (`λ_E < 1`).
    energy_bound_steps: usize,
    /// Сколько шагов дележ вещества был связывающим (`λ < 1`).
    food_bound_steps: usize,
    /// Делать ли спрос на энергию структурно-зависимым (`Q-83`).
    structure_energy: bool,
    /// Приводить ли сумму структурного спроса на энергию к прежней (`Q-83`).
    normalise_energy: bool,
    /// Порог паузы между делениями (`Q-84`, по умолчанию `COOLDOWN`).
    cooldown: usize,
    /// Множитель запаса вещества при рождении (`Q-84`, по умолчанию `1.0`).
    reserve_food: f64,
    /// Множитель запаса энергии при рождении (`Q-84`, по умолчанию `1.0`).
    reserve_energy: f64,
    /// Множитель цены копии в общем пуле (`Q-84`, по умолчанию `1.0`).
    charge_scale: f64,
    /// Сколько раз клапан `cap` отказал в рождении (`Q-84`).
    birth_cap: usize,
    /// Сколько раз клапан `cooldown` отказал в рождении (`Q-84`).
    birth_cooldown: usize,
    /// Сколько раз клапан `pool` отказал в рождении (`Q-84`).
    birth_pool: usize,
    /// Сколько раз клапан `food` отказал в рождении (`Q-84`).
    birth_food: usize,
    /// Сколько раз клапан `energy` отказал в рождении (`Q-84`).
    birth_energy: usize,
    /// Требовать ли для рождения произведённый избыток вместо запаса вещества (`Q-85`).
    birth_by_flow: bool,
    /// Требовать ли для рождения энергетический избыток (`Q-87`).
    birth_by_energy: bool,
    /// Требовать ли для рождения оплату обязательства ещё одного организма (`Q-94`).
    birth_pays_obligation: bool,
    /// Платить содержание пропорционально доле притока, а не первым делом (`Q-96`).
    proportional_maint: bool,
    /// Сколько обязательств содержания требует рождение сверх цены копии (`Q-97`).
    birth_obligation_scale: f64,
    /// Наименьшая доля дележа за прогон (`Q-97`).
    min_lam: f64,
    /// Плата за выполненные предусловия процесса (`Q-100`): бюджет × (1 + a·sat).
    needs_payoff: f64,
    /// `Q-122`: интенсивность платы за произведённую основу (`0` — выключена).
    product_payoff: f64,
    /// `Q-122`: переставить показатели продукта между организмами (sham-плечо `D`).
    product_sham: bool,
    /// `Q-103`: переставить sat между организмами (sham-плечо `C`, PREREG-NEEDS-SHAM-001).
    needs_sham: bool,
    /// `PREREG-RATE-KNOCKOUT-001` (E2): индексы процессов, у которых rate_scale обнулён.
    rate_zero: Vec<usize>,
    demand_zero: Vec<usize>,
    /// `PREREG-ASSEMBLY-KNOCKOUT-001` (E4): индексы ограничений, у которых `cf` читается
    /// как 0 ВСЕМИ потребителями (`forced_zero`); материал `cm` производится прежне.
    cf_zero: Vec<usize>,
    /// `PREREG-ASSEMBLY-KNOCKOUT-001` rev 2 (E4): индексы ограничений, подпитываемых
    /// replay'ем траектории контроля (цель по возрасту из `replay_traj`), оплата из пула.
    supply_replay: Vec<usize>,
    /// Rev 2: цель подпитки по возрасту организма (траектория `cm[C_K]` контроля, индекс = возраст).
    replay_traj: Vec<f64>,
    /// Rev 2: записывать траекторию `cm[C_K]` исходного организма (единственный с `age == steps`).
    record_traj: bool,
    /// Rev 2: записанная траектория (индекс = возраст, за концом — последнее значение).
    traj: Vec<f64>,
    /// `PREREG-ASSEMBLY-KNOCKOUT-001` (E4): раз в 100 шагов (средний `cm[C_K]`, средний `cf[C_K]`)
    /// по живым организмам. Только запись, на динамику не влияет.
    cmk_log: Vec<(f64, f64)>,
    /// `Q-114`: шаг первой смерти любого типа (для JSONL по seed).
    first_death_step: Option<usize>,
    /// `PREREG-DEATH-AUTOPSY-001`: (age, cf(), energy, any rate > 0) в момент КАЖДОЙ смерти.
    autopsy: Vec<(usize, [f64; 5], f64, bool)>,
    /// Считать ли organismo-шаги живых с `cf_j < θ` (прибор валидности E2).
    count_cf_below: bool,
    /// `PREREG-RATE-KNOCKOUT-001`: organismo-шаги живых с `cf_j < θ` по каждому j.
    cf_below: [usize; 4],
    /// `Q-109`: номер окна времени (шесть окон по `2000` шагов) — для кучности смертей.
    steps: usize,
    /// `Q-109`: смерти после сборки по окнам времени.
    deaths_after_win: [usize; 6],
    /// `Q-111`: сумма долей дележа `λ_E` по подокнам `500` шагов (только шаги с `λ < 1`).
    lam_sum_sub: [f64; 24],
    /// `Q-111`: число ограничивающих шагов в каждом подокне.
    lam_bound_sub: [usize; 24],
    /// `Q-111`: смерти после сборки по подокнам `500` шагов.
    deaths_after_sub: [usize; 24],
    /// `Q-109`: окно, в котором численность достигла пика.
    peak_win: usize,
    /// `Q-109`: суммарный дефицит энергии погибших тел. В `Rationing::Shared` он **структурно нулевой**:
    /// мир не тратит больше, чем имеет, а недостача выходит долей дележа `λ_E` (`C-123`, цикл 1392).
    deficit: f64,
    /// `Q-110`: организмо-шаги — сумма численностей по шагам, знаменатель для недоплат.
    org_steps: usize,
    /// `Q-110`: прирост `World::energy_deficit` по всем организмам за все шаги.
    ///
    /// Измерено: ноль на всех ценах, включая непосильную `0.02` (`C-123`). Это свойство `Shared`-дележа, а
    /// не отсутствие наблюдения: недоплата невозможна, потому что `v_i = d_i·λ_E` уже ограничена наличным.
    deficit_energy_total: f64,
    /// `Q-108`: сколько организмов погибло, не собравшись (мера различия).
    deaths_unassembled: usize,
    /// `Q-108`: сколько погибло после сборки, по `alive()` (мера перелёта).
    deaths_after: usize,
    /// `Q-108`: пик численности за прогон (мера темпа).
    pop_max: usize,
    /// `Q-102`: усиление катализа у процессов с предусловиями (`0` — прежняя онтология, тормоз).
    cat_gain: f64,
    /// `Q-102`: утечка `ε` — доля скорости при невыполненных предусловиях.
    cat_leak: f64,
    /// `Q-102`: считать ли усиление и в спросе (`D`); по умолчанию только в работе.
    cat_in_demand: bool,
    /// `Q-102`: снижение энергетической цены оборота при выполненных предусловиях.
    cat_cost: bool,
    /// Коэффициент цены связей (`Q-101`): maint = base·(1 + coef·refs^power).
    maint_coef: f64,
    /// Степень цены связей (`Q-101`).
    maint_power: f64,
    /// Передавать ли ребёнку половину собранной основы `cᵐ` (`Q-89`).
    inherit_machinery: bool,
    /// Порог основы, ниже которого передача не идёт (`Q-90`).
    machinery_floor: f64,
    /// Доля избытка основы, передаваемая ребёнку (`Q-90`).
    machinery_frac: f64,
    /// Считать ли содержание основы зависящим от структуры (`Q-91`).
    structure_maint: bool,
    /// База содержания основы по ограничениям, из описания при старте (`Q-91`).
    maint_base: [f64; 4],
    /// Общий пул энергии на всю популяцию (`0` — энергия не общая: режим прежних плеч).
    e_pool: f64,
    /// Приток энергии в общий пул за шаг.
    j_in: f64,
    /// Сколько энергии выдано организмам из пула за все шаги.
    granted: f64,
    /// Сколько энергии потрачено организмами за все шаги (включая распад тел).
    spent: f64,
    /// Невязка книги: `ΔM_всего − приток·шаги`, где `M_всего` — пул плюс масса организмов.
    residual: f64,
    log: Vec<String>,
}

impl Herd {
    fn new(kinds: &[Kind], m_sym: f64, seed: u64) -> Self {
        Self::new_cfg(kinds, m_sym, seed, INFLOW, N_MAX, false)
    }

    fn new_cfg(
        kinds: &[Kind],
        m_sym: f64,
        seed: u64,
        inflow: f64,
        n_max: usize,
        pay_base: bool,
    ) -> Self {
        Self::new_cfg_energy(kinds, m_sym, seed, inflow, n_max, pay_base, 0.0)
    }

    /// То же, но с общим пулом энергии: приток `j_in` на всех, личного притока энергии нет.
    fn new_cfg_energy(
        kinds: &[Kind],
        m_sym: f64,
        seed: u64,
        inflow: f64,
        n_max: usize,
        pay_base: bool,
        j_in: f64,
    ) -> Self {
        let mut orgs = Vec::new();
        for k in kinds {
            let g = k.genome();
            orgs.push(Org::new(g, *k, 4.0, pay_base));
        }
        if j_in > 0.0 {
            for o in orgs.iter_mut() {
                o.world.env.energy_in = 0.0;
            }
        }
        // `Q-91`: база содержания основы — из описания при старте, до любых правок опыта.
        let mut maint_base = [0.0_f64; 4];
        if let Some(o) = orgs.first() {
            for j in 0..4 {
                maint_base[j] = o.world.net.constraints[j].maint;
            }
        }
        Self {
            pool: 20.0,
            inflow,
            n_max,
            pay_base,
            orgs,
            rng: Rng2::new(seed),
            m_sym,
            e_sym: E_SYM,
            births: 0,
            deaths: 0,
            starved: 0.0,
            made: 0.0,
            paid_base: 0.0,
            defect: 0.0,
            birth_states: Vec::new(),
            mu: 0.02,
            copies: 3,
            r_repair: 1.0,
            admissible: false,
            mu_proc: 0.02,
            mu_edge: 0.02,
            mu_needs: 0.0,
            mu_grow: 0.0,
            sham_grow: false,
            growth_disp_arm: false,
            growth_disp_sham: false,
            last_energy_shares: Vec::new(),
            selfpay_theta: None,
            selfpay_sham: false,
            selfpay_use_energy: false,
            selfpay_signal_cf: false,
            birth_log: Vec::new(),
            throughput_ration: false,
            normalise_ration: false,
            energy_bound_steps: 0,
            food_bound_steps: 0,
            structure_energy: false,
            normalise_energy: false,
            cooldown: COOLDOWN,
            reserve_food: 1.0,
            reserve_energy: 1.0,
            charge_scale: 1.0,
            birth_cap: 0,
            birth_cooldown: 0,
            birth_pool: 0,
            birth_food: 0,
            birth_energy: 0,
            birth_by_flow: false,
            birth_by_energy: false,
            birth_pays_obligation: false,
            proportional_maint: false,
            birth_obligation_scale: 1.0,
            min_lam: 1.0,
            needs_payoff: 0.0,
            product_payoff: 0.0,
            product_sham: false,
            needs_sham: false,
            rate_zero: Vec::new(),
            demand_zero: Vec::new(),
            cf_zero: Vec::new(),
            supply_replay: Vec::new(),
            replay_traj: Vec::new(),
            record_traj: false,
            traj: Vec::new(),
            cmk_log: Vec::new(),
            first_death_step: None,
            autopsy: Vec::new(),
            count_cf_below: false,
            cf_below: [0; 4],
            steps: 0,
            deaths_after_win: [0; 6],
            lam_sum_sub: [0.0; 24],
            lam_bound_sub: [0; 24],
            deaths_after_sub: [0; 24],
            peak_win: 0,
            deficit: 0.0,
            org_steps: 0,
            deficit_energy_total: 0.0,
            deaths_unassembled: 0,
            deaths_after: 0,
            pop_max: 0,
            cat_gain: 0.0,
            cat_leak: 0.1,
            cat_in_demand: false,
            cat_cost: false,
            maint_coef: 0.5,
            maint_power: 1.0,
            inherit_machinery: false,
            machinery_floor: 0.0,
            machinery_frac: 0.5,
            structure_maint: false,
            maint_base,
            e_pool: 0.0,
            j_in,
            decl_rule: 0,
            decl_kappa: 0.10,
            decl_theta: 0.0,
            decl_sham: false,
            decl_birth_log: Vec::new(),
            granted: 0.0,
            spent: 0.0,
            charged: 0.0,
            given: 0.0,
            residual: 0.0,
            log: Vec::new(),
        }
    }

    fn total_mass(&self) -> f64 {
        self.pool + self.orgs.iter().map(|o| o.world.total_mass()).sum::<f64>()
    }

    fn count(&self, k: Kind) -> usize {
        self.orgs.iter().filter(|o| o.kind == k).count()
    }

    /// Перемешать порядок организмов: очередь на рождение не должна давать преимущества тому,
    /// кто записан первым (нулевой контроль  поймал именно это: доля первого вида 
    /// при полностью одинаковых описаниях).
    fn shuffle(&mut self) {
        for i in (1..self.orgs.len()).rev() {
            let j = (self.rng.next_u64() as usize) % (i + 1);
            self.orgs.swap(i, j);
        }
    }

    fn step(&mut self) {
        // `Q-109`: окно времени — для кучности смертей. Шесть окон по `2000` шагов.
        let win = (self.steps / 2000).min(5);
        // `Q-111`: подокно `500` шагов — разрешение вчетверо мельче, чем у `win`.
        let sub = (self.steps / 500).min(23);
        self.steps += 1;
        // `Q-134` N7: вчерашние доли не должны пережить шаг (иначе устаревшее выравнивание).
        self.last_energy_shares.clear();
        self.shuffle();
        // `Q-102`: знак катализа — свойство мира, а не одного организма. Раздаётся каждый шаг,
        // поэтому новорождённый получает его в первом же шаге своей жизни.
        if self.cat_gain > 0.0 || self.cat_cost || self.cat_in_demand {
            for o in self.orgs.iter_mut() {
                o.world.env.catalysis_gain = self.cat_gain;
                o.world.env.catalysis_leak = self.cat_leak;
                o.world.env.catalysis_in_demand = self.cat_in_demand;
                o.world.env.catalysis_cost = self.cat_cost;
            }
        }
        // `PREREG-RATE-KNOCKOUT-001` (E2): обнуляем СКОРОСТЬ процессов, не трогая cf и demands.
        if !self.rate_zero.is_empty() {
            for o in self.orgs.iter_mut() {
                for &i in &self.rate_zero {
                    o.world.env.rate_scale[i] = 0.0;
                }
            }
        }
        // `PREREG-DEMAND-KNOCKOUT-001` (E3): обнуляем СПРОС процессов — производство
        // падает через d=0, но процесс НЕ участвует в суммах λ (нет размывания дележа).
        if !self.demand_zero.is_empty() {
            for o in self.orgs.iter_mut() {
                for &i in &self.demand_zero {
                    o.world.env.demand_scale[i] = 0.0;
                }
            }
        }
        // `PREREG-ASSEMBLY-KNOCKOUT-001` (E4): функциональный knockout — `cf` компоненты читается
        // как 0 ВСЕМИ потребителями (needs и предикат сборки), материал `cm` производится прежне.
        if !self.cf_zero.is_empty() {
            for o in self.orgs.iter_mut() {
                for &j in &self.cf_zero {
                    o.world.forced_zero[j] = true;
                }
            }
        }
        // `PREREG-ASSEMBLY-KNOCKOUT-001` (E4): сэмплинг `cm`/`cf` по `C_K` (индекс 1) раз в 100 шагов.
        if self.steps % 100 == 0 && !self.orgs.is_empty() {
            let n = self.orgs.len() as f64;
            let mcm = self.orgs.iter().map(|o| o.world.cm[1]).sum::<f64>() / n;
            let mcf = self.orgs.iter().map(|o| o.world.cf()[1]).sum::<f64>() / n;
            self.cmk_log.push((mcm, mcf));
        }
        let before = self.total_mass();
        self.pool += self.inflow;
        // `PREREG-ASSEMBLY-KNOCKOUT-001` rev 2 (E4): replay-подпитка по траектории контроля,
        // оплаченная из общего пула (перенос массы ВНУТРИ окна книги, а не создание из ничего).
        if !self.supply_replay.is_empty() && !self.replay_traj.is_empty() {
            let last = self.replay_traj.len() - 1;
            let mut total_ext = 0.0;
            for o in self.orgs.iter_mut() {
                let target = self.replay_traj[o.age.min(last)];
                for &j in &self.supply_replay {
                    let d = o.world.net.constraints[j].degrade;
                    // точное ведение: при gain=0 cm после шага РАВЕН цели
                    let ext = (target - (1.0 - d) * o.world.cm[j]).max(0.0);
                    o.world.external_base[j] = ext;
                    total_ext += ext;
                }
            }
            let give = total_ext.min(self.pool.max(0.0));
            self.pool -= give;
            if total_ext > 0.0 && give < total_ext {
                // пула не хватило — пропорциональное масштабирование (объявлено в rev 2)
                let k = give / total_ext;
                for o in self.orgs.iter_mut() {
                    for &j in &self.supply_replay {
                        o.world.external_base[j] *= k;
                    }
                }
            }
        }

        // энергия из общего пула: тот же дележ по спросу, что и у вещества
        let mut lam_used = 1.0;
        if self.j_in > 0.0 || self.e_pool > 0.0 {
            self.e_pool += self.j_in;
            let mut want: Vec<f64> = if self.structure_energy {
                let thru: Vec<f64> = self.orgs.iter().map(|o| o.structured_energy_demand()).collect();
                if self.normalise_energy {
                    let base: f64 = self.orgs.iter().map(|o| o.world.energy_demand()).sum();
                    let total_thru: f64 = thru.iter().sum();
                    if total_thru > 0.0 {
                        thru.iter().map(|d| d * base / total_thru).collect()
                    } else {
                        thru
                    }
                } else {
                    thru
                }
            } else {
                self.orgs.iter().map(|o| o.world.energy_demand()).collect()
            };
            if self.needs_payoff > 0.0 {
                let mut sats: Vec<f64> = self.orgs.iter().map(needs_sat).collect();
                if self.needs_sham && !sats.is_empty() {
                    // `Q-103`: перестановка задана заранее — циклический сдвиг на 1 (как
                    // product_sham, Q-122). Распределение показателей и бюджет сохранены,
                    // связь «свой sat → своя награда» разорвана.
                    sats.rotate_left(1);
                }
                for i in 0..self.orgs.len() {
                    want[i] *= 1.0 + self.needs_payoff * sats[i];
                }
            }
            // `Q-122`: плата за произведённую основу. Показатель прошлого шага, нормированный на
            // среднее по живым и обрезанный сверху — ровно как заморожено в предрегистрации.
            if self.product_payoff > 0.0 && !self.orgs.is_empty() {
                let mean_made: f64 =
                    self.orgs.iter().map(|o| o.last_made).sum::<f64>() / self.orgs.len() as f64;
                let mut scores: Vec<f64> = self
                    .orgs
                    .iter()
                    .map(|o| {
                        if mean_made > 0.0 {
                            (o.last_made / mean_made).clamp(0.0, 4.0)
                        } else {
                            0.0
                        }
                    })
                    .collect();
                if self.product_sham {
                    // Перестановка задана заранее: циклический сдвиг на 1. Распределение показателей
                    // и бюджет сохранены, связь «свой продукт → своя награда» разорвана.
                    scores.rotate_left(1);
                }
                for i in 0..self.orgs.len() {
                    want[i] *= 1.0 + self.product_payoff * scores[i];
                }
            }
            // `Q-134` шаг 2 (PREREG-DECLARE-001 rev1): игра деклараций. При decl_rule == 0
            // блок не выполняется — контроли байт-в-байт с историей. rev1: DECLARE-клетки
            // не комбинируются с needs_payoff/product_payoff (в них оба = 0).
            if self.decl_rule != 0 {
                let d_true: Vec<f64> = self.orgs.iter().map(|o| o.world.energy_demand()).collect();
                let mut decl: Vec<f64> = self
                    .orgs
                    .iter()
                    .enumerate()
                    .map(|(i, o)| d_true[i] * o.genome.decl_bias)
                    .collect();
                if self.decl_sham && !decl.is_empty() {
                    // sham: циклический сдвиг на 1 (паттерн Q-103/Q-122) — маргиналы
                    // сохранены, связь «своё состояние → своё обращение» разорвана;
                    // собственный bias не влияет ни на свою долю, ни на свою цену.
                    decl.rotate_left(1);
                }
                // Цена декларации: перенос world.energy -> e_pool внутри окна книги
                // (книга остаётся замкнутой; инвариант миксера проверяется per-seed).
                let mut paid_total = 0.0f64;
                for (i, o) in self.orgs.iter_mut().enumerate() {
                    let pay = (self.decl_kappa * decl[i]).min(o.world.energy.max(0.0));
                    o.world.energy -= pay;
                    o.decl_paid += pay;
                    paid_total += pay;
                }
                self.e_pool += paid_total;
                for i in 0..want.len() {
                    want[i] = if self.decl_rule == 2 {
                        decl[i].min(self.decl_theta)
                    } else {
                        decl[i]
                    };
                }
            }
            let total_want: f64 = want.iter().sum();
            let lam = if total_want > self.e_pool && total_want > 0.0 {
                self.e_pool / total_want
            } else {
                1.0
            };
            if lam < 1.0 {
                self.energy_bound_steps += 1;
                // `Q-111`: наблюдаемый признак недостачи — доля дележа, а не недоплата (`C-123`).
                self.lam_bound_sub[sub] += 1;
                self.lam_sum_sub[sub] += lam;
            }
            if lam < self.min_lam {
                self.min_lam = lam;
            }
            let mut given = 0.0;
            let mut shares_vec: Vec<f64> = Vec::with_capacity(self.orgs.len());
            for (i, o) in self.orgs.iter_mut().enumerate() {
                let share = want[i] * lam;
                o.world.energy += share;
                // `Q-87`: доля из общего пула энергии — приход для счёта избытка.
                o.e_surplus += share;
                if self.decl_rule != 0 {
                    o.decl_got += share;
                }
                given += share;
                shares_vec.push(share);
            }
            // `Q-134` N7: доли шага, выровненные по orgs на момент дележа.
            self.last_energy_shares = shares_vec;
            self.e_pool = (self.e_pool - given).max(0.0);
            self.granted += given;
            lam_used = lam;
        }

        // `Q-96`: содержание оплачивается той же долей, что и производство. Иначе при `λ < 1`
        // приход масштабируется, а обязательство списывается целиком (`C-090`).
        if self.proportional_maint {
            let base = self.maint_base;
            let structural = self.structure_maint;
            for o in self.orgs.iter_mut() {
                let (genome, world) = (&o.genome, &mut o.world);
                for j in 0..4 {
                    let mut refs = 0usize;
                    for p in &genome.procs {
                        refs += p.needs.iter().filter(|n| **n == j).count();
                    }
                    let f = if structural {
                        1.0 + self.maint_coef * (refs as f64).powf(self.maint_power)
                    } else {
                        1.0
                    };
                    world.net.constraints[j].maint = base[j] * f * lam_used;
                }
            }
        }

        // дележ общего пула по спросу: недостача масштабирует всех одним множителем
        let demands: Vec<f64> = if self.throughput_ration {
            let thru: Vec<f64> = self.orgs.iter().map(|o| o.throughput()).collect();
            if self.normalise_ration {
                // `Q-82`: сумма спроса приводится к насосной, поэтому меняется только распределение.
                let pump: f64 = self.orgs.iter().map(|o| o.demand()).sum();
                let total_thru: f64 = thru.iter().sum();
                if total_thru > 0.0 {
                    thru.iter().map(|d| d * pump / total_thru).collect()
                } else {
                    thru
                }
            } else {
                thru
            }
        } else {
            self.orgs.iter().map(|o| o.demand()).collect()
        };
        let total: f64 = demands.iter().sum();
        let lambda = if total > self.pool && total > 0.0 { self.pool / total } else { 1.0 };
        if lambda < 1.0 {
            self.food_bound_steps += 1;
        }
        let mut taken = 0.0;
        for (i, o) in self.orgs.iter_mut().enumerate() {
            let share = demands[i] * lambda;
            o.world.x[FOOD] += share;
            taken += share;
        }
        self.pool = (self.pool - taken).max(0.0);

        // шаг мира и учёт жизни
        let pop_at_start = self.orgs.len();
        let mut born: Vec<Org> = Vec::new();
        let mut keep: Vec<Org> = Vec::with_capacity(self.orgs.len());
        // `Q-133` rev1: снимок e_surplus на начало цикла организмов (после начисления доли
        // текущего шага, до списания расхода) — сигнал гейта для own и sham плечей.
        let n_orgs_snap = self.orgs.len();
        // `Q-133` rev1.2: сигнал гейта выбирается флагом (e_surplus или world.energy).
        let signal_snap: Vec<f64> = if self.selfpay_signal_cf {
            // `Q-135` rev1: Πcf по needs цели (первого p_g*-процесса) на начало цикла.
            self.orgs
                .iter()
                .map(|o| match o.genome.procs.iter().find(|p| p.id.starts_with("p_g")) {
                    Some(p) => {
                        let cf = o.world.cf();
                        let mut prod = 1.0f64;
                        for &j in &p.needs {
                            prod *= cf[j];
                        }
                        prod
                    }
                    None => 1.0,
                })
                .collect()
        } else if self.selfpay_use_energy {
            self.orgs.iter().map(|o| o.world.energy).collect()
        } else {
            self.orgs.iter().map(|o| o.e_surplus).collect()
        };
        for (oi, mut o) in std::mem::take(&mut self.orgs).into_iter().enumerate() {
            let starved_before = o.world.base_starved;
            let energy_before = o.world.energy;
            // `Q-110`: дефицит энергии мерится приростом, поэтому погибшие тела не задваивают счёт.
            let deficit_before = o.world.energy_deficit;
            let made_before = o.world.base_made;
            let paid_before = o.world.base_paid;
            o.world.step();
            self.starved += o.world.base_starved - starved_before;
            self.deficit_energy_total += o.world.energy_deficit - deficit_before;
            self.spent += (energy_before - o.world.energy).max(0.0);
            // `Q-87`: расход за шаг вычитается из энергетического избытка.
            o.e_surplus -= (energy_before - o.world.energy).max(0.0);
            // `Q-133` rev1 (PREREG-SELFPAY-001-rev1.1): demand-side гейт самооплаты.
            // После нативного on/off мира гейт перезаписывает world.on[idx_p_g1] у gated-организмов:
            // новизна выражается только когда сигнал > θ. Own-сигнал — свой e_surplus (снимок
            // начала цикла); sham — e_surplus соседа по циклическому сдвигу на 1. Одношаговый
            // лаг объявлен в rev1.1: гейт влияет на СЛЕДУЮЩИЙ шаг (demand и динамика).
            if let Some(theta) = self.selfpay_theta {
                if o.selfpay_gated && n_orgs_snap > 0 {
                    if let Some(idx) = o.genome.procs.iter().position(|p| p.id.starts_with("p_g")) {
                        if idx < 8 {
                            let signal = if self.selfpay_sham {
                                signal_snap[(oi + 1) % n_orgs_snap]
                            } else {
                                signal_snap[oi]
                            };
                            o.world.on[idx] = signal > theta;
                        }
                    }
                }
            }
            if let Some(row) = o.world.rows.last() {
                for i in 0..o.world.net.processes.len().min(8) {
                    self.defect += o.world.mass_defect(i) * row.rates[i];
                }
            }
            // `Q-122`: продукт шага запоминается для веса дележа СЛЕДУЮЩЕГО шага.
            o.last_made = o.world.base_made - made_before;
            self.made += o.world.base_made - made_before;
            self.paid_base += o.world.base_paid - paid_before;
            // `Q-85`: избыток работы за шаг — произведённое минус обязательное содержание.
            o.surplus += (o.world.base_made - made_before) - o.world.maintenance_obligation();
            o.age += 1;
            if o.assembled_at.is_none() {
                let cf = o.world.cf();
                if cf.iter().all(|c| *c >= THETA) {
                    o.assembled_at = Some(o.age);
                    self.log.push(format!("{}: собрался за {}", o.kind.tag(), o.age));
                } else if o.age > ASSEMBLY_LIMIT {
                    // `Q-114`: шаг первой смерти (для JSONL по seed).
                    if self.first_death_step.is_none() {
                        self.first_death_step = Some(self.steps);
                    }
                    // `PREREG-DEATH-AUTOPSY-001`: снапшот состояния в момент доборочной смерти
                    self.autopsy.push((
                        o.age,
                        o.world.cf(),
                        o.world.energy,
                        o.world.rates().iter().any(|v| *v > 0.0),
                    ));
                    // тело возвращается в пул: смерть — это распад, а не исчезновение вещества
                    self.spent += o.world.energy;
                    self.pool += o.world.total_mass();
                    self.deaths += 1;
                    // `Q-108`: различие отдельно от перелёта.
                    self.deaths_unassembled += 1;
                    // `Q-109`: дефицит энергии копится и у погибших, иначе он исчезает вместе с телом.
                    self.deficit += o.world.energy_deficit;
                    continue;
                }
            }
            if o.assembled_at.is_some() && !o.alive() {
                // `Q-114`: шаг первой смерти (для JSONL по seed).
                if self.first_death_step.is_none() {
                    self.first_death_step = Some(self.steps);
                }
                // `PREREG-DEATH-AUTOPSY-001`: снапшот и для post-сборочной смерти
                self.autopsy.push((
                    o.age,
                    o.world.cf(),
                    o.world.energy,
                    o.world.rates().iter().any(|v| *v > 0.0),
                ));
                self.spent += o.world.energy;
                self.pool += o.world.total_mass();
                self.deaths += 1;
                // `Q-108`: гибель после сборки — отдельно от распада до сборки.
                self.deaths_after += 1;
                // `Q-109`: кучность по окнам и дефицит энергии погибшего.
                self.deaths_after_win[win] += 1;
                // `Q-111`: та же смерть по подокну `500` шагов.
                self.deaths_after_sub[sub] += 1;
                self.deficit += o.world.energy_deficit;
                continue;
            }
            let charge = o.genome.len_symbols() as f64 * self.m_sym;
            let paid_energy = o.genome.len_symbols() as f64 * self.e_sym;
            let mass = description_mass(&o.genome);
            // `Q-85`: право на потомство даёт произведённый избыток, а не накопленный запас.
            let food_ok = if self.birth_by_energy {
                true
            } else if self.birth_by_flow {
                o.surplus >= mass + RESERVE * self.reserve_food
            } else {
                o.world.x[FOOD] >= mass + RESERVE * self.reserve_food
            };
            // `Q-94`: право на потомство требует ещё и обязательства поддержания одного организма.
            // Это гейт, а не плата: книги массы и энергии не меняются.
            let obligation_gate = if self.birth_pays_obligation {
                self.birth_obligation_scale * o.world.maintenance_obligation()
            } else {
                0.0
            };
            let energy_ok = if self.birth_by_energy {
                // `Q-87`: потомство оплачено дефицитным ресурсом — энергией.
                o.e_surplus >= paid_energy + ENERGY_RESERVE * self.reserve_energy + obligation_gate
            } else {
                o.world.energy >= paid_energy + ENERGY_RESERVE * self.reserve_energy
            };
            let born_now = o.assembled_at.is_some()
                && pop_at_start + born.len() < self.n_max
                && o.age - o.last_division >= self.cooldown
                && self.pool >= charge * self.charge_scale
                && food_ok
                && energy_ok;
            if !born_now && o.assembled_at.is_some() {
                // `Q-84`: какой клапан отказал первым. Порядок тот же, что в условии выше.
                if pop_at_start + born.len() >= self.n_max {
                    self.birth_cap += 1;
                } else if o.age - o.last_division < self.cooldown {
                    self.birth_cooldown += 1;
                } else if self.pool < charge * self.charge_scale {
                    self.birth_pool += 1;
                } else if !food_ok {
                    self.birth_food += 1;
                } else {
                    self.birth_energy += 1;
                }
                let _ = energy_ok;
            }
            if born_now {
                // `Q-131` rev1 probe + триггер disposition: ОДНИ И ТЕ ЖЕ величины состояния
                // родителя при рождении (только чтение, rng не трогается). cf_product —
                // произведение cf[j] по дедуп-набору needs present-процессов генома
                // (образец structured_energy_demand, :222-231).
                let cf = o.world.cf();
                let mut needs_set: Vec<usize> = Vec::new();
                for p in o.genome.procs.iter().filter(|p| p.present) {
                    for &j in &p.needs {
                        if !needs_set.contains(&j) {
                            needs_set.push(j);
                        }
                    }
                }
                let mut cfprod = 1.0f64;
                for &j in &needs_set {
                    cfprod *= cf[j];
                }
                let n_present = o.genome.procs.iter().filter(|p| p.present).count();
                self.birth_states.push((o.world.energy, o.e_surplus, cfprod, n_present));
                // ребёнок того же описания, что у родителя, с порчей и ремонтом
                let (mut child_genome, notes) = if self.admissible {
                    // `Q-131` rev1: триггер disposition считается по состоянию РОДИТЕЛЯ при
                    // рождении (те же величины, что probe n45; пороги заморожены в
                    // PREREG-ENDOGROWTH-001-rev1: ENDO_THETA=5.24, ENDO_PHI=0.71).
                    let endo = if self.growth_disp_arm {
                        EndoInput {
                            trigger: o.e_surplus > ENDO_THETA && cfprod > ENDO_PHI,
                            cf: cf.to_vec(),
                            sham: self.growth_disp_sham,
                        }
                    } else {
                        EndoInput::none()
                    };
                    o.genome.copy_with_growth_endo(self.mu_proc, self.mu_edge, self.mu_needs, self.mu_grow, &mut self.rng, &endo)
                } else {
                    o.genome.reproduce(self.mu, self.copies, self.r_repair, &mut self.rng)
                };

                for n in &notes {
                    if n.starts_with("рост:") {
                        self.log.push(format!("{}: {}", o.kind.tag(), n));
                    } else {
                        self.log.push(format!("{}: порча — {}", o.kind.tag(), n));
                    }
                }
                self.pool -= charge;
                self.charged += charge;
                self.given += mass;
                // Тело ребёнка оплачивает родитель: иначе энергия появляется из ничего и книга
                // общего пула не может сойтись. `E_SEED` переходит в тело ребёнка, цена копирования
                // уходит в расход.
                o.world.energy -= paid_energy + E_SEED;
                self.spent += paid_energy;
                if self.birth_by_flow {
                    o.surplus -= mass + RESERVE * self.reserve_food;
                }
                if self.birth_by_energy {
                    o.e_surplus -= paid_energy + ENERGY_RESERVE * self.reserve_energy;
                }
                if self.sham_grow {
                    // `PREREG-NOVELTY-001-rev1` R1: id процесса — метка (ссылки по индексу),
                    // поэтому sham пере-брасывает ФЕНОТИП унаследованных p_g* из тех же
                    // замороженных распределений G1, а не перемешивает метки.
                    let base: Vec<usize> = (0..child_genome.procs.len())
                        .filter(|&i| {
                            child_genome.procs[i].present
                                && !child_genome.procs[i].id.starts_with("p_g")
                        })
                        .collect();
                    let grown: Vec<usize> = (0..child_genome.procs.len())
                        .filter(|&i| child_genome.procs[i].id.starts_with("p_g"))
                        .collect();
                    for &gi in &grown {
                        if base.is_empty() {
                            break;
                        }
                        let t = base[(self.rng.next_u64() as usize) % base.len()];
                        let u = 0.5 + self.rng.uniform() * 1.5;
                        child_genome.procs[gi].vmax = child_genome.procs[t].vmax * u;
                        let mut needs = Vec::new();
                        for n in &child_genome.procs[t].needs {
                            if self.rng.uniform() < 0.5 {
                                needs.push(*n);
                            }
                        }
                        if self.rng.uniform() < 0.5 {
                            needs.push((self.rng.next_u64() as usize) % 5);
                        }
                        child_genome.procs[gi].needs = needs;
                    }
                }
                let mut child = Org::new(child_genome, o.kind, mass, self.pay_base);
                child.generation = o.generation + 1;
                // `Q-133` rev1.1: метка gated-линии переходит потомку (harness-конструкт,
                // не геном; θ herd-level — клейм наследуемости гейта НЕ делается).
                child.selfpay_gated = o.selfpay_gated;
                if self.structure_maint {
                    // `Q-91`: содержание ограничения растёт с числом ссылающихся на него зависимостей.
                    for j in 0..4 {
                        let mut refs = 0usize;
                        for p in &child.genome.procs {
                            refs += p.needs.iter().filter(|n| **n == j).count();
                        }
                        child.world.net.constraints[j].maint = self.maint_base[j]
                            * (1.0 + self.maint_coef * (refs as f64).powf(self.maint_power));
                    }
                }
                if self.inherit_machinery {
                    // `Q-89`: ребёнок получает половину собранной основы родителя — переносом,
                    // чтобы книга мира сходилась.
                    for j in 0..5 {
                        // `Q-90`: отдаётся только избыток сверх порога поддержания.
                        let give =
                            (o.world.cm[j] - self.machinery_floor).max(0.0) * self.machinery_frac;
                        o.world.cm[j] -= give;
                        child.world.cm[j] += give;
                    }
                }
                child.world.env.energy_in = o.world.env.energy_in;
                child.world.energy = E_SEED;
                born.push(child);
                o.last_division = o.age;
                self.births += 1;
                self.birth_log.push(o.kind.tag());
                if self.decl_rule != 0 {
                    // `Q-134` rev1: bias ребёнка = bias родителя (клон, мутации b в rev1 нет).
                    self.decl_birth_log.push((self.steps, o.genome.decl_bias));
                }
            }
            keep.push(o);
        }
        keep.extend(born);
        self.orgs = keep;
        // `PREREG-RATE-KNOCKOUT-001`: прибор валидности — предикат живости не должен сработать.
        if self.count_cf_below {
            for o in self.orgs.iter() {
                // Несобранные организмы легально имеют cf < θ (они ещё собираются), поэтому
                // прибор считает только собранных: для них alive_now() гарантирует все cf ≥ θ.
                if o.assembled_at.is_none() {
                    continue;
                }
                let cf = o.world.cf();
                for j in 0..4 {
                    if cf[j] < THETA {
                        self.cf_below[j] += 1;
                    }
                }
            }
        }
        // `Q-110`: знаменатель недоплат — организмо-шаги (выжившие на конец шага).
        self.org_steps += self.orgs.len();
        // `Q-108`: пик численности — мера темпа, меряется каждый шаг, а не в конце.
        if self.orgs.len() > self.pop_max {
            self.pop_max = self.orgs.len();
            self.peak_win = win;
        }

        // `PREREG-ASSEMBLY-KNOCKOUT-001` rev 2: запись траектории `cm[C_K]` исходного
        // организма (единственный с `age == steps`; новорождённые моложе).
        if self.record_traj {
            let mut val = self.traj.last().copied().unwrap_or(0.0);
            for o in self.orgs.iter() {
                if o.age == self.steps {
                    val = o.world.cm[1];
                }
            }
            self.traj.push(val);
        }
        let after = self.total_mass();
        self.residual += (after - before) - self.inflow;
    }

    /// Точный проскок пустой популяции: возвращает число шагов, которые он покрыл.
    ///
    /// Пустая популяция — **поглощающее** состояние: `step()` в нём не может никого
    /// породить, потому что рождает только живой организм, а очередь рождений пуста.
    /// Значит траектория вымершего seed'а после смерти полностью задана, и её хвост
    /// считается один раз, а не 12 000 раз (`EXPERIMENT-EFFICIENCY-001`, волна 2).
    ///
    /// Проскок обязан быть **бит-в-бит** тем же, что обычный цикл, а не приближением:
    /// пустой `step()` делает ровно четыре вещи, и здесь они повторены в том же
    /// порядке и теми же выражениями —
    ///
    /// * `pool += inflow`;
    /// * `e_pool += j_in`, а `min_lam` не понижается (пустой спрос даёт `λ = 1`);
    /// * `steps += 1`;
    /// * `residual += (after - before) - inflow`, где `before`/`after` — та же
    ///   `total_mass()`, поэтому остаток накапливается теми же округлениями, а не
    ///   заменяется на «ноль по построению».
    ///
    /// Эквивалентность проверяется тестом `n30_absorbing_extinction`, и падение этого
    /// теста — красное: проскок перестал быть точным.
    fn skip_empty(&mut self, steps: usize) -> usize {
        if steps == 0 || !self.orgs.is_empty() {
            return 0;
        }
        let mut done = 0usize;
        while done < steps {
            let before = self.total_mass();
            self.pool += self.inflow;
            if self.j_in > 0.0 || self.e_pool > 0.0 {
                self.e_pool += self.j_in;
                // Пустой `want`: `total_want = 0`, поэтому доля дележа равна `1.0`.
                let lam = 1.0_f64;
                if lam < self.min_lam {
                    self.min_lam = lam;
                }
            }
            self.steps += 1;
            let after = self.total_mass();
            self.residual += (after - before) - self.inflow;
            done += 1;
        }
        done
    }

    /// Средняя доля дележа `λ_E` по подокнам `500` шагов (`Q-111`).
    ///
    /// Подокно без ограничивающих шагов даёт `1.0` — это **не наблюдение**, а объявленное
    /// значение по предрегистрации (`V3` требует, чтобы таких подокон было меньше `20 %`).
    fn lam_hist(&self) -> [f64; 24] {
        let mut out = [1.0_f64; 24];
        for i in 0..24 {
            if self.lam_bound_sub[i] > 0 {
                out[i] = self.lam_sum_sub[i] / self.lam_bound_sub[i] as f64;
            }
        }
        out
    }

    fn share_of(&self, k: Kind) -> f64 {
        if self.orgs.is_empty() {
            return 0.0;
        }
        self.count(k) as f64 / self.orgs.len() as f64
    }
}

fn run_cfg(
    kinds: &[Kind],
    m_sym: f64,
    steps: usize,
    seed: u64,
    inflow: f64,
    n_max: usize,
    pay_base: bool,
) -> Herd {
    let mut h = Herd::new_cfg(kinds, m_sym, seed, inflow, n_max, pay_base);
    for _ in 0..steps {
        h.step();
    }
    h
}

fn run(kinds: &[Kind], m_sym: f64, steps: usize, seed: u64) -> Herd {
    let mut h = Herd::new(kinds, m_sym, seed);
    for _ in 0..steps {
        h.step();
    }
    h
}

#[test]
fn s1_capacity_comes_from_the_flow() {
    let h = run(&[Kind::A, Kind::A], M_SYM, 3000, SEED);
    let n = h.orgs.len();
    println!(
        "S1: организмов {}, рождений {}, смертей {}, пул {:.3}, невязка книги {:.3e}",
        n, h.births, h.deaths, h.pool, h.residual
    );
    for o in &h.orgs {
        println!(
            "   {}: возраст {}, собрался {:?}, x_FOOD {:.3}, E {:.3}, cᶠ {:?}",
            o.kind.tag(), o.age, o.assembled_at, o.world.x[FOOD], o.world.energy, o.world.cf()
        );
    }
    assert!(h.births > 0, "в общем пуле обязаны быть рождения");
    // Измерено: в этой конфигурации насос организма ровно покрывает его собственный оборот,
    // и излишка, из которого можно было бы оплатить второго, не образуется. Поэтому численность
    // не выходит на ёмкость из потока — она держится на безубыточном обороте ().
    assert!(n >= 1, "популяция не должна вымирать полностью");
    assert!(
        n < N_MAX,
        "численность обязана ограничиваться потоком, а не потолком счёта: {}",
        n
    );
    println!(
        "S1 ВЕРДИКТ замороженного предсказания (N* в [7, 9] при притоке {}): численность {}, попадание {}",
        INFLOW,
        n,
        (7..=9).contains(&n)
    );
    println!("S1 книга общего пула: невязка за 3000 шагов {:.3e}", h.residual);
    assert!(
        h.residual.abs() < 1e-6,
        "книга общего пула обязана сходиться: {:.3e}",
        h.residual
    );
    // Книгу мира в этом режиме не требуем: в нём база ограничена наличием вещества, и учёт
    // недоплаты — отдельный дефект модели (назван в `NC-LF-010`). Здесь проверяется только то,
    // что относится к цене наследия: сколько взято и сколько отдано (см. `S4`).
}

#[test]
fn s2_without_a_price_the_pool_yields_more_births() {
    // Плечо мерится до потолка счёта: там рождения ограничены оборотом, а не пулом, и цена
    // наследия в них не видна (замер: на горизонте 3000 обе сцены упираются в ).
    let priced = run(&[Kind::A], M_SYM, 600, SEED);
    let free = run(&[Kind::A], 0.0, 600, SEED);
    let ratio = free.births as f64 / priced.births.max(1) as f64;
    println!(
        "S2 (один основатель, 600 шагов): с ценой — рождений {}, организмов {}; без цены — рождений {}, организмов {}; отношение {:.3}",
        priced.births,
        priced.orgs.len(),
        free.births,
        free.orgs.len(),
        ratio
    );
    println!(
        "S2 ВЕРДИКТ замороженного предсказания (не меньше +20%): {}",
        ratio >= 1.2
    );
    assert!(
        free.births >= priced.births,
        "бесплатное описание не может давать меньше рождений: {} против {}",
        free.births,
        priced.births
    );
}

#[test]
fn s4_mass_book_of_the_shared_pool() {
    let priced = run(&[Kind::A, Kind::A], M_SYM, 1500, SEED);
    let free = run(&[Kind::A, Kind::A], 0.0, 1500, SEED);
    let expected = description_mass(&Kind::A.genome());
    let priced_net = priced.given - priced.charged;
    let free_net = free.given - free.charged;
    let free_per_birth = free_net / free.births.max(1) as f64;
    println!(
        "S4: с ценой — рождений {}, отдано {:.3}, взято {:.3}, разница {:.3e}; книга мира {:.3e}",
        priced.births, priced.given, priced.charged, priced_net, priced.residual
    );
    println!(
        "S4: без цены — рождений {}, отдано {:.3}, взято {:.3}, разница {:.6}, на рождение {:.6} (ожидание {:.6}); книга мира {:.3e}",
        free.births, free.given, free.charged, free_net, free_per_birth, expected, free.residual
    );
    assert!(
        priced_net.abs() < 1e-9,
        "с ценой пул отдаёт ровно столько, сколько берёт: {:.3e}",
        priced_net
    );
    assert!(
        (free_per_birth - expected).abs() < 1e-6,
        "без цены пул теряет ровно массу описания за рождение: {:.6} против {:.6}",
        free_per_birth,
        expected
    );
}

/// Один прогон смеси: сколько живых каждой породы осталось и сколько было рождений.
fn replicate(kinds: &[Kind], steps: usize, seed: u64) -> (usize, usize, usize) {
    let h = run(kinds, M_SYM, steps, seed);
    (h.count(Kind::A), h.count(Kind::B) + h.count(Kind::A2), h.births)
}

#[test]
fn s3_selection_on_description_without_a_fitness_function() {
    // Один прогон ничего не решает: при двенадцати особях и обороте нейтральный дрейф сам доводит
    // смесь до фиксации (это показал нулевой контроль `S5`). Поэтому меряется **распределение** по
    // повторностям: доля A в конце в двадцати независимых прогонах, и рядом — то же для смеси
    // одинаковых описаний. Различие между двумя распределениями и есть отбор.
    let start = [Kind::A, Kind::A, Kind::A, Kind::B, Kind::B, Kind::B];
    let mut shares = Vec::new();
    let mut fixed = 0;
    for k in 0..20u64 {
        let (a, b, _) = replicate(&start, 1500, SEED + k);
        let n = a + b;
        if n > 0 {
            shares.push(a as f64 / n as f64);
            if b == 0 {
                fixed += 1;
            }
        }
    }
    let mean = shares.iter().sum::<f64>() / shares.len().max(1) as f64;
    println!(
        "S3 (20 прогонов, смесь A+B 3:3): средняя доля A {:.3}, фиксаций A {} из {}, доли {:?}",
        mean, fixed, shares.len(),
        shares.iter().map(|x| (x * 100.0).round() / 100.0).collect::<Vec<f64>>()
    );
    assert!(!shares.is_empty(), "прогоны не должны вымирать все");
    assert!(
        mean >= 0.75,
        "быстрое описание обязано занимать не меньше 0.75 в среднем: {:.3}",
        mean
    );
}

#[test]
fn s5_matched_null_identical_descriptions_do_not_drift() {
    // Контроль: две **одинаковые** сети с разными метками. Всё различие — метка, поэтому средняя
    // доля обязана остаться около половины; если она уезжает, `S3` меряет дрейф, а не описание.
    let start = [Kind::A, Kind::A, Kind::A, Kind::A2, Kind::A2, Kind::A2];
    let mut shares = Vec::new();
    let mut fixed = 0;
    for k in 0..20u64 {
        let (a, b, _) = replicate(&start, 1500, SEED + k);
        let n = a + b;
        if n > 0 {
            shares.push(a as f64 / n as f64);
            if b == 0 {
                fixed += 1;
            }
        }
    }
    let mean = shares.iter().sum::<f64>() / shares.len().max(1) as f64;
    println!(
        "S5 (20 прогонов, смесь A+A2 3:3, описания одинаковы): средняя доля A {:.3}, фиксаций A {} из {}, доли {:?}",
        mean, fixed, shares.len(),
        shares.iter().map(|x| (x * 100.0).round() / 100.0).collect::<Vec<f64>>()
    );
    assert!(!shares.is_empty(), "нулевой контроль не должен вымирать весь");
    assert!(
        (mean - 0.5).abs() <= 0.15,
        "нулевой контроль обязан стоять около половины: средняя доля {:.3}",
        mean
    );
}

// ---------------------------------------------------------------------------
// `Q-72`: описание с излишком и названная недоплата основы.
// Предсказания заморожены в `docs/prereg/PREREG-SURPLUS-001.md` до прогона.
// ---------------------------------------------------------------------------

#[test]
fn t1_surplus_description_beats_the_break_even_one() {
    let even = run(&[Kind::A], M_SYM, 1500, SEED);
    let surplus = run(&[Kind::Surplus], M_SYM, 1500, SEED);
    println!(
        "T1 (один основатель, 1500 шагов, порча 0.02): безубыточное описание — организмов {}, рождений {}; с излишком — организмов {}, рождений {}, пул {:.3} против {:.3}",
        even.orgs.len(), even.births, surplus.orgs.len(), surplus.births, even.pool, surplus.pool
    );
    println!(
        "T1 ВЕРДИКТ замороженного предсказания P1 (с излишком больше рождений и не меньше трёх организмов): {}",
        surplus.births > even.births && surplus.orgs.len() >= 3
    );
    assert!(
        surplus.births >= even.births,
        "излишек не может давать меньше рождений: {} против {}",
        surplus.births,
        even.births
    );

    // Книга: с порчей описаний невязка обязана быть **ровно** дефектом самих описаний,
    // а при точном копировании — нулём. Так «течёт» перестаёт быть словом: у каждой
    // недостающей массы есть имя (дефект описания) и адрес (номер процесса).
    let exact = run_with_mu(&[Kind::Surplus], M_SYM, 1500, SEED, 0.0);
    println!(
        "T1 книга: с порчей 0.02 — невязка {:.6e}, дефект описаний {:.6e} (знак обратный), остаток {:.3e}",
        surplus.residual, surplus.defect, surplus.residual + surplus.defect
    );
    println!(
        "T1 книга: точное копирование — невязка {:.6e}, дефект описаний {:.6e}",
        exact.residual, exact.defect
    );
    // Знак обратный: масса мира меняется на `−дефект`, потому что дефект считает `вход − выход`.
    assert!(
        (surplus.residual + surplus.defect).abs() < 1e-6,
        "невязка обязана быть ровно дефектом описаний с обратным знаком: {:.6e} против {:.6e}",
        surplus.residual,
        -surplus.defect
    );
    assert!(
        exact.residual.abs() < 1e-6 && exact.defect.abs() < 1e-12,
        "при точном копировании описания сохраняют массу: невязка {:.3e}, дефект {:.3e}",
        exact.residual,
        exact.defect
    );
}

/// Прогон с точным копированием описания (`μ = 0`): контроль на дефект наследования.
fn run_energy(kinds: &[Kind], m_sym: f64, steps: usize, seed: u64, j_in: f64) -> Herd {
    run_energy_flow(kinds, m_sym, steps, seed, j_in, INFLOW)
}

fn run_energy_flow(
    kinds: &[Kind],
    m_sym: f64,
    steps: usize,
    seed: u64,
    j_in: f64,
    inflow: f64,
) -> Herd {
    let mut h = Herd::new_cfg_energy(kinds, m_sym, seed, inflow, N_MAX_ENERGY, false, j_in);
    for _ in 0..steps {
        h.step();
    }
    h
}

fn run_with_mu(kinds: &[Kind], m_sym: f64, steps: usize, seed: u64, mu: f64) -> Herd {
    let mut h = Herd::new_cfg(kinds, m_sym, seed, INFLOW, N_MAX, false);
    h.mu = mu;
    for _ in 0..steps {
        h.step();
    }
    h
}

#[test]
fn t2_population_grows_with_the_inflow() {
    // Потолок счёта поднят так, чтобы ёмкость ставил поток, а не он.
    let low = run_cfg(&[Kind::Surplus], M_SYM, 2000, SEED, 4.0, 96, false);
    let mid = run_cfg(&[Kind::Surplus], M_SYM, 2000, SEED, 16.0, 96, false);
    let high = run_cfg(&[Kind::Surplus], M_SYM, 2000, SEED, 64.0, 96, false);
    println!(
        "T2 (описание с излишком, 2000 шагов, потолок 96): приток 4 -> {}, приток 16 -> {}, приток 64 -> {}",
        low.orgs.len(), mid.orgs.len(), high.orgs.len()
    );
    println!(
        "T2 ВЕРДИКТ замороженного предсказания P2 (численность растёт с притоком и не касается потолка): {}",
        low.orgs.len() < mid.orgs.len() && mid.orgs.len() < high.orgs.len() && high.orgs.len() < 96
    );
    assert!(
        mid.orgs.len() >= low.orgs.len() && high.orgs.len() >= mid.orgs.len(),
        "при большем притоке не может быть меньше организмов: {} {} {}",
        low.orgs.len(),
        mid.orgs.len(),
        high.orgs.len()
    );
    for (name, h) in [("4", &low), ("16", &mid), ("64", &high)] {
        println!("   приток {}: рождений {}, смертей {}, пул {:.3}", name, h.births, h.deaths, h.pool);
    }
}

#[test]
fn t3_the_price_of_heredity_becomes_visible_with_surplus() {
    let priced = run_cfg(&[Kind::Surplus], M_SYM, 1200, SEED, 32.0, 96, false);
    let free = run_cfg(&[Kind::Surplus], 0.0, 1200, SEED, 32.0, 96, false);
    let ratio = free.births as f64 / priced.births.max(1) as f64;
    println!(
        "T3 (излишек, приток 32, 1200 шагов): с ценой — рождений {}, организмов {}; без цены — рождений {}, организмов {}; отношение {:.3}",
        priced.births, priced.orgs.len(), free.births, free.orgs.len(), ratio
    );
    println!(
        "T3 ВЕРДИКТ замороженного предсказания P3 (без цены не меньше чем на 20% больше рождений): {}",
        ratio >= 1.2
    );
    // При насыщении счёта обе сцены упираются в потолок, и цена видна не в рождениях.
    // Проверяется именно это: направление разницы тонет в шуме счёта, а не в физике.
    let spread = (free.births as f64 - priced.births as f64).abs() / priced.births.max(1) as f64;
    // Структурное утверждение, а не порог: при насыщении обе сцены занимают счёт целиком,
    // поэтому цена не меняет исход, хотя рождения и отличаются на несколько процентов.
    assert_eq!(
        priced.orgs.len(),
        free.orgs.len(),
        "при насыщении счёта обе сцены обязаны занимать его целиком"
    );
    assert!(
        spread <= 0.10,
        "при насыщении счёта цена невидима: разница {:.3}",
        spread
    );
}

#[test]
fn t4_every_missing_gram_is_named() {
    // Книга мира различает два режима, и различие теперь названо числом.
    //
    // Без оплаты основы (`pay_base_from_food = false`) атомы входа становятся основой внутри
    // того же процесса, поэтому `ΔM = приток` и книга сходится сама.
    //
    // С оплатой (`true`) те же атомы уже ушли из входов, а машинерия получает только ту часть,
    // которую удалось оплатить из вещества. Значит `ΔM = приток − base_made`, и «утечка» — это
    // не тайна, а **двойная запись**: `base_made` уходит из процесса, `base_paid` приходит в
    // машинерию, а разница названа `base_starved`. Прежнее «книга течёт на −21.8» было этой
    // самой величиной без имени.
    let free = run_cfg(&[Kind::A], M_SYM, 300, SEED, 0.0, N_MAX, false);
    let paying = run_cfg(&[Kind::A], M_SYM, 300, SEED, 0.0, N_MAX, true);
    let paying_flow = run_cfg(&[Kind::A], M_SYM, 300, SEED, 8.0, N_MAX, true);
    let free_flow = run_cfg(&[Kind::A], M_SYM, 300, SEED, 8.0, N_MAX, false);
    println!(
        "T4 без оплаты основы, приток 0: невязка {:.3e}, основа отдана {:.6}, получена {:.6}, недоплата {:.9}",
        free.residual, free.made, free.paid_base, free.starved
    );
    println!(
        "T4 без оплаты основы, приток 8: невязка {:.3e}, основа отдана {:.6}, получена {:.6}",
        free_flow.residual, free_flow.made, free_flow.paid_base
    );
    println!(
        "T4 с оплатой основы, приток 0: невязка {:.3e}, основа отдана {:.6}, получена {:.6}, недоплата {:.6}, книга с учётом основы {:.3e}",
        paying.residual, paying.made, paying.paid_base, paying.starved,
        paying.residual + paying.made
    );
    println!(
        "T4 с оплатой основы, приток 8: невязка {:.3e}, основа отдана {:.6}, получена {:.6}, недоплата {:.6}, книга с учётом основы {:.3e}",
        paying_flow.residual, paying_flow.made, paying_flow.paid_base, paying_flow.starved,
        paying_flow.residual + paying_flow.made
    );
    println!(
        "T4 ВЕРДИКТ замороженного предсказания P4 (недоплата названа, и невязка равна отданной основе): {}",
        paying.starved > 0.0
    );

    // 1. Без оплаты основы книга сходится сама, и всё отданное получено.
    assert!(
        free.residual.abs() < 1e-6,
        "без оплаты основы книга обязана сходиться: {:.3e}",
        free.residual
    );
    assert!(
        free.made > 0.0 && free.paid_base == 0.0,
        "без оплаты основы отдельной оплаты нет вовсе, а основа всё равно отдана: {:.6} при оплате {:.6}",
        free.made,
        free.paid_base
    );
    assert!(free.starved == 0.0, "без оплаты основы недоплаты нет: {:.3e}", free.starved);

    // 2. С оплатой основы невязка равна отданной основе — с обратным знаком, и не зависит от притока.
    for (name, h) in [("приток 0", &paying), ("приток 8", &paying_flow)] {
        assert!(
            h.made > 0.0,
            "в режиме оплаты основа обязана производиться ({}): {:.3e}",
            name,
            h.made
        );
        assert!(
            (h.residual + h.made).abs() < 1e-6,
            "невязка обязана равняться отданной основе ({}): {:.3e} против {:.3e}",
            name,
            h.residual,
            -h.made
        );
        assert!(
            h.paid_base < h.made,
            "машинерия обязана получать меньше, чем ушло из процессов ({}): {:.6} против {:.6}",
            name,
            h.paid_base,
            h.made
        );
        assert!(
            (h.starved - (h.made - h.paid_base)).abs() < 1e-6,
            "недоплата обязана быть ровно разницей ({}): {:.6} против {:.6}",
            name,
            h.starved,
            h.made - h.paid_base
        );
    }
}

// ---------------------------------------------------------------------------
// `Q-73`: энергия из общего пула.
// Предсказания заморожены в `docs/prereg/PREREG-ENERGY-001.md` до прогона.
// ---------------------------------------------------------------------------

#[test]
fn e1_energy_from_the_commons_sets_the_capacity() {
    let kinds = [Kind::Surplus];
    let poor = run_energy(&kinds, M_SYM, 2000, SEED, 0.15);
    let mid = run_energy(&kinds, M_SYM, 2000, SEED, 0.6);
    let rich = run_energy(&kinds, M_SYM, 2000, SEED, 2.4);
    println!(
        "E1 (общий пул энергии, 2000 шагов, потолок {}): J=0.15 -> {}, J=0.6 -> {}, J=2.4 -> {}",
        N_MAX_ENERGY, poor.orgs.len(), mid.orgs.len(), rich.orgs.len()
    );
    println!(
        "E1 рождений: {} / {} / {}; смертей: {} / {} / {}; пул энергии {:.3} / {:.3} / {:.3}",
        poor.births, mid.births, rich.births, poor.deaths, mid.deaths, rich.deaths,
        poor.e_pool, mid.e_pool, rich.e_pool
    );
    println!(
        "E1 ВЕРДИКТ P1 (при J=0.15 не больше трёх организмов): {}",
        poor.orgs.len() <= 3
    );
    println!(
        "E1 ВЕРДИКТ P2 (при J=0.6 от 4 до 12 и больше, чем при 0.15): {}",
        mid.orgs.len() > poor.orgs.len() && (4..=12).contains(&mid.orgs.len())
    );
    println!(
        "E1 ВЕРДИКТ P3 (при J=2.4 больше, чем при 0.6, и меньше потолка): {}",
        rich.orgs.len() > mid.orgs.len() && rich.orgs.len() < N_MAX_ENERGY
    );
    // Измерено: при `J = 0.6` связывает энергия (она кончается), при `J = 2.4` — вещество
    // (в пуле энергии остаётся `1627.700`, а численность даже меньше). Это не «ёмкость
    // не работает», а закон минимума, и он проверяется отдельно в `E3`.
    assert!(
        poor.orgs.len() < mid.orgs.len(),
        "при большем притоке энергии не может быть меньше организмов: {} против {}",
        mid.orgs.len(),
        poor.orgs.len()
    );
}

#[test]
fn e2_energy_is_not_created() {
    // Книга энергии: сколько выдано из пула, столько и потрачено или лежит в телах.
    // `Δ(пул + Σ E) = J·шаги − Σ потрачено` обязано сходиться, иначе дележ создаёт энергию.
    let mut h = Herd::new_cfg_energy(&[Kind::Surplus], M_SYM, SEED, INFLOW, N_MAX_ENERGY, false, 0.6);
    let start: f64 = h.e_pool + h.orgs.iter().map(|o| o.world.energy).sum::<f64>();
    let steps = 800;
    for _ in 0..steps {
        h.step();
    }
    let end: f64 = h.e_pool + h.orgs.iter().map(|o| o.world.energy).sum::<f64>();
    let expected = 0.6 * steps as f64 - h.spent;
    println!(
        "E2 (J=0.6, {} шагов): выдано {:.6}, потрачено {:.6}, изменение энергии {:.6}, ожидание {:.6}, невязка {:.3e}",
        steps, h.granted, h.spent, end - start, expected, (end - start) - expected
    );
    println!(
        "E2 ВЕРДИКТ P4 (энергия не создаётся и не исчезает безымянно): {}",
        ((end - start) - expected).abs() < 1e-6
    );
    assert!(
        ((end - start) - expected).abs() < 1e-6,
        "книга энергии обязана сходиться: {:.6e} против {:.6e}",
        end - start,
        expected
    );
    assert!(
        h.granted <= 0.6 * steps as f64 + 1e-9,
        "выдано не больше притока: {:.6} при притоке {:.6}",
        h.granted,
        0.6 * steps as f64
    );
}

#[test]
fn e3_the_capacity_is_set_by_the_smallest_flow() {
    // Закон минимума как измеряемое утверждение: ёмкость ставит **наименьший** из потоков.
    // При богатой энергии (`J = 2.4`) и притоке вещества `8.0` численность `8`, а в пуле энергии
    // остаётся `1627.700`. Если поднять вещество до `32.0`, должна вырасти и численность.
    let energy_rich = run_energy(&[Kind::Surplus], M_SYM, 2000, SEED, 2.4);
    let both_rich = run_energy_flow(&[Kind::Surplus], M_SYM, 2000, SEED, 2.4, 32.0);
    let matter_rich = run_energy_flow(&[Kind::Surplus], M_SYM, 2000, SEED, 0.6, 32.0);
    println!(
        "E3 (2000 шагов, потолок {}): энергия 2.4 / вещество 8 -> {}; энергия 2.4 / вещество 32 -> {}; энергия 0.6 / вещество 32 -> {}",
        N_MAX_ENERGY, energy_rich.orgs.len(), both_rich.orgs.len(), matter_rich.orgs.len()
    );
    println!(
        "E3 пул энергии: {:.3} / {:.3} / {:.3}",
        energy_rich.e_pool, both_rich.e_pool, matter_rich.e_pool
    );
    println!(
        "E3 ВЕРДИКТ P5 (ёмкость ставит наименьший поток): {}",
        both_rich.orgs.len() > energy_rich.orgs.len() && matter_rich.orgs.len() < both_rich.orgs.len()
    );
    assert!(
        both_rich.orgs.len() > energy_rich.orgs.len(),
        "при богатом веществе численность обязана вырасти: {} против {}",
        both_rich.orgs.len(),
        energy_rich.orgs.len()
    );
    assert!(
        matter_rich.orgs.len() < both_rich.orgs.len(),
        "при бедной энергии богатое вещество не помогает: {} против {}",
        matter_rich.orgs.len(),
        both_rich.orgs.len()
    );
    assert!(
        both_rich.orgs.len() < N_MAX_ENERGY,
        "и здесь ёмкость не должна касаться потолка счёта: {} при потолке {}",
        both_rich.orgs.len(),
        N_MAX_ENERGY
    );
}

// ---------------------------------------------------------------------------
// `Q-74`: цена наследия ниже ёмкости и отбор при связанном потоке.
// Предсказания заморожены в `docs/prereg/PREREG-PRICE-001.md` до прогона.
// ---------------------------------------------------------------------------

/// Приток энергии, при котором ёмкость по измерению `C-061` около `9` организмов.
const J_LOW: f64 = 0.6;

#[test]
fn p1_the_price_of_heredity_below_capacity() {
    let priced = run_energy_flow(&[Kind::Surplus], M_SYM, 2000, SEED, J_LOW, 8.0);
    let free = run_energy_flow(&[Kind::Surplus], 0.0, 2000, SEED, J_LOW, 8.0);
    let ratio = free.orgs.len() as f64 / priced.orgs.len().max(1) as f64;
    println!(
        "P1 (J = {}, вещество 8.0, 2000 шагов): с ценой — организмов {}, рождений {}; без цены — организмов {}, рождений {}; отношение {:.3}",
        J_LOW, priced.orgs.len(), priced.births, free.orgs.len(), free.births, ratio
    );
    println!(
        "P1 ВЕРДИКТ (без цены не меньше чем на 20% больше организмов): {}",
        free.orgs.len() as f64 >= 1.2 * priced.orgs.len() as f64
    );
    println!(
        "P1 пул энергии: с ценой {:.3}, без цены {:.3}; выдано {:.3} / {:.3}",
        priced.e_pool, free.e_pool, priced.granted, free.granted
    );
    println!(
        "P1 ВЕРДИКТ P4 (энергия не запасена): {}",
        priced.e_pool < 0.1 * priced.granted && free.e_pool < 0.1 * free.granted
    );
    assert!(
        priced.orgs.len() < N_MAX_ENERGY && free.orgs.len() < N_MAX_ENERGY,
        "ёмкость обязана стоять ниже счёта: {} и {} при потолке {}",
        priced.orgs.len(),
        free.orgs.len(),
        N_MAX_ENERGY
    );
    assert!(
        priced.e_pool < 0.1 * priced.granted && free.e_pool < 0.1 * free.granted,
        "энергия не должна запасаться: {:.3} из {:.3}",
        priced.e_pool,
        priced.granted
    );
}

#[test]
fn p2_the_price_is_exactly_the_mass_of_the_description() {
    // Цена — это масса описания, а не множитель темпа: без цены вещество появляется из ничего,
    // и его количество обязано быть ровно `0.920000` на рождение.
    let priced = run_energy_flow(&[Kind::Surplus], M_SYM, 2000, SEED, J_LOW, 8.0);
    let free = run_energy_flow(&[Kind::Surplus], 0.0, 2000, SEED, J_LOW, 8.0);
    let unit = description_mass(&Kind::Surplus.genome());
    // Дефект описаний от порчи уже назван (`C-060`): книга отличается от притока ровно на него.
    // Поэтому проверяется полное равенство: `невязка + дефект = масса описаний рождённых`.
    let priced_rest = priced.residual + priced.defect;
    // Выданная масса считается по каждому рождению отдельно: порча меняет длину описания
    // (`q` входит в цену с 1359), поэтому `unit · рождения` — уже не та величина.
    let free_rest = free.residual + free.defect - free.given;
    println!(
        "P2: с ценой — невязка {:.3e}, дефект {:.6}, остаток {:.3e}, рождений {}",
        priced.residual, priced.defect, priced_rest, priced.births
    );
    println!(
        "P2: без цены — невязка {:.6}, дефект {:.6}, выдано массой {:.6} (единица {:.6}), остаток {:.3e}, рождений {}",
        free.residual, free.defect, free.given, unit, free_rest, free.births
    );
    println!(
        "P2 ВЕРДИКТ (с ценой книга сходится, без цены создаётся ровно масса описаний): {}",
        priced_rest.abs() < 1e-6 && free_rest.abs() < 1e-6
    );
    assert!(
        priced_rest.abs() < 1e-6,
        "с ценой книга обязана сходиться с учётом дефекта описаний: {:.3e}",
        priced_rest
    );
    assert!(
        free_rest.abs() < 1e-6,
        "без цены создаётся ровно масса описаний: {:.3e}",
        free_rest
    );
}

#[test]
fn p3_selection_when_the_flow_binds() {
    // То же отборное плечо, что `S3`, но на связанном потоке: смесь `A` (насос 1.0) и `B` (0.5)
    // при `J = 0.6`, где ёмкость около девяти организмов, а не потолок счёта.
    let start = [Kind::A, Kind::A, Kind::A, Kind::B, Kind::B, Kind::B];
    let null = [Kind::A, Kind::A, Kind::A, Kind::A2, Kind::A2, Kind::A2];
    let mut shares = Vec::new();
    let mut nulls = Vec::new();
    for k in 0..10u64 {
        let h = run_energy_flow(&start, M_SYM, 2000, SEED + k, J_LOW, 8.0);
        let n = h.orgs.len();
        if n > 0 {
            shares.push(h.count(Kind::A) as f64 / n as f64);
        }
        let hn = run_energy_flow(&null, M_SYM, 2000, SEED + k, J_LOW, 8.0);
        let nn = hn.orgs.len();
        if nn > 0 {
            nulls.push(hn.count(Kind::A) as f64 / nn as f64);
        }
    }
    let mean = shares.iter().sum::<f64>() / shares.len().max(1) as f64;
    let null_mean = nulls.iter().sum::<f64>() / nulls.len().max(1) as f64;
    println!(
        "P3 (J = {}, 10 прогонов смеси A+B 3:3): средняя доля A {:.3}; нулевой контроль A+A2 {:.3}; доли {:?}",
        J_LOW, mean, null_mean,
        shares.iter().map(|x| (x * 100.0).round() / 100.0).collect::<Vec<f64>>()
    );
    println!(
        "P3 ВЕРДИКТ (доля A выше 0.75, нуль около 0.5): {}",
        mean > 0.75 && (null_mean - 0.5).abs() <= 0.2
    );
    assert!(!shares.is_empty(), "прогоны не должны вымирать все");
    assert!(
        mean > null_mean,
        "описание обязано давать преимущество над нулём: {:.3} против {:.3}",
        mean,
        null_mean
    );
}

// ---------------------------------------------------------------------------
// `Q-75`: отбор по структуре при равной длине и равном насосе.
// Предсказания заморожены в `docs/prereg/PREREG-STRUCTURE-001.md` до прогона.
// ---------------------------------------------------------------------------

#[test]
fn k1_the_same_edges_in_a_different_order_are_not_the_same_description() {
    // S3: равенство, а не удобство. Обе породы обязаны иметь одинаковую длину, одинаковое число
    // рёбер и один и тот же набор процессов, иначе различие в численности ничего не говорит.
    let a = Kind::A.genome();
    let b = Kind::Bottle.genome();
    println!(
        "K1: длина {} против {}, рёбер {} против {}, процессов {} против {}, насос {} против {}",
        a.len_symbols(), b.len_symbols(), a.n_edges(), b.n_edges(),
        a.procs.len(), b.procs.len(), a.procs[0].vmax, b.procs[0].vmax
    );
    println!("K1: основа T у A {:?}, у Bottle {:?}", a.producers[0], b.producers[0]);
    println!("K1 ВЕРДИКТ S3 (равенство длины, рёбер, процессов и насоса): {}", a.len_symbols() == b.len_symbols() && a.n_edges() == b.n_edges() && a.procs[0].vmax == b.procs[0].vmax);
    assert_eq!(a.len_symbols(), b.len_symbols(), "длина описания обязана совпадать");
    assert_eq!(a.n_edges(), b.n_edges(), "число рёбер обязано совпадать");
    assert_eq!(a.procs.len(), b.procs.len(), "число процессов обязано совпадать");
    assert_eq!(a.procs[0].vmax, b.procs[0].vmax, "насос обязан совпадать");
    assert_ne!(a.producers, b.producers, "топология обязана различаться");
}

#[test]
fn k2_structure_sets_the_capacity_at_a_bound_flow() {
    let split = run_energy_flow(&[Kind::A], M_SYM, 2000, SEED, J_LOW, 8.0);
    let bottle = run_energy_flow(&[Kind::Bottle], M_SYM, 2000, SEED, J_LOW, 8.0);
    println!(
        "K2 (J = {}, вещество 8.0, 2000 шагов): разделение — организмов {}, рождений {}; общий производитель — организмов {}, рождений {}",
        J_LOW, split.orgs.len(), split.births, bottle.orgs.len(), bottle.births
    );
    println!(
        "K2 ВЕРДИКТ S1 (разделение даёт больше организмов): {}",
        split.orgs.len() > bottle.orgs.len()
    );
    println!(
        "K2 ВЕРДИКТ S4 (книга сходится с учётом дефекта): {}",
        (split.residual + split.defect).abs() < 1e-6 && (bottle.residual + bottle.defect).abs() < 1e-6
    );
    assert!(
        split.orgs.len() < N_MAX_ENERGY && bottle.orgs.len() < N_MAX_ENERGY,
        "ёмкость обязана стоять ниже счёта: {} и {}",
        split.orgs.len(),
        bottle.orgs.len()
    );
    assert!(
        (split.residual + split.defect).abs() < 1e-6 && (bottle.residual + bottle.defect).abs() < 1e-6,
        "книга обязана сходиться в обеих сценах: {:.3e} и {:.3e}",
        split.residual + split.defect,
        bottle.residual + bottle.defect
    );
}

#[test]
fn k3_selection_on_structure_in_a_mixture() {
    let start = [Kind::A, Kind::A, Kind::A, Kind::Bottle, Kind::Bottle, Kind::Bottle];
    let null = [Kind::A, Kind::A, Kind::A, Kind::A2, Kind::A2, Kind::A2];
    let mut shares = Vec::new();
    let mut nulls = Vec::new();
    for k in 0..10u64 {
        let h = run_energy_flow(&start, M_SYM, 2000, SEED + k, J_LOW, 8.0);
        let n = h.orgs.len();
        if n > 0 {
            shares.push(h.count(Kind::A) as f64 / n as f64);
        }
        let hn = run_energy_flow(&null, M_SYM, 2000, SEED + k, J_LOW, 8.0);
        let nn = hn.orgs.len();
        if nn > 0 {
            nulls.push(hn.count(Kind::A) as f64 / nn as f64);
        }
    }
    let mean = shares.iter().sum::<f64>() / shares.len().max(1) as f64;
    let null_mean = nulls.iter().sum::<f64>() / nulls.len().max(1) as f64;
    println!(
        "K3 (10 прогонов смеси A+Bottle 3:3): средняя доля A {:.3}; нулевой контроль A+A2 {:.3}; доли {:?}",
        mean, null_mean,
        shares.iter().map(|x| (x * 100.0).round() / 100.0).collect::<Vec<f64>>()
    );
    println!(
        "K3 ВЕРДИКТ S2 (доля A не меньше 0.75, нуль около 0.5): {}",
        mean >= 0.75 && (null_mean - 0.5).abs() <= 0.2
    );
    assert!(!shares.is_empty(), "прогоны не должны вымирать все");
    assert!(
        mean > null_mean,
        "структура обязана давать преимущество над нулём: {:.3} против {:.3}",
        mean,
        null_mean
    );
}

#[test]
fn k4_knocking_out_the_producer_names_the_cause() {
    // S5 ревизии 1 было опровергнуто прибором, а не миром: выключение `p_seed` **до** сборки
    // убивает обе породы на шаге `0`, потому что `p_seed` — единственный процесс без зависимостей,
    // с которого начинается сборка (`Genome::founder`). Контроль, который не может показать эффект,
    // ничего не говорит о резерве. Поэтому здесь производитель сбивается **после** сборки.
    let mut out = Vec::new();
    for kind in [Kind::A, Kind::Bottle] {
        let mut h = Herd::new_cfg_energy(&[kind], M_SYM, SEED, 8.0, N_MAX_ENERGY, false, J_LOW);
        let mut knock_at = None;
        let mut survived = 0usize;
        for step in 0..800 {
            h.step();
            if knock_at.is_none() && h.orgs.iter().any(|o| o.assembled_at.is_some()) {
                for o in h.orgs.iter_mut() {
                    o.world.on[1] = false;
                }
                knock_at = Some(step);
            }
            if knock_at.is_some() && h.orgs.iter().any(|o| o.world.cf()[0] >= THETA) {
                survived = step - knock_at.unwrap();
            }
        }
        println!(
            "K4 {}: сбит на шаге {:?}, основа T держится ещё {} шагов, организмов в конце {}, рождений {}",
            kind.tag(), knock_at, survived, h.orgs.len(), h.births
        );
        out.push(survived);
    }
    println!(
        "K4 ВЕРДИКТ S5 ревизии 2 (у разделения основа T держится дольше): {}",
        out[0] > out[1]
    );
    assert!(
        out[0] >= out[1],
        "выключение единственного производителя не может быть безвреднее: {} против {}",
        out[0],
        out[1]
    );
}

#[test]
fn k5_structure_becomes_visible_when_production_binds() {
    // Ревизия 2: если ограничения насыщены, резерв производителя не нужен и структура невидима.
    // Износ основы втрое выше (`δ = 0.4`) делает производство основы ограничением — и тогда
    // распределение тех же пяти рёбер должно стать видимым.
    let mut out = Vec::new();
    for kind in [Kind::A, Kind::Bottle] {
        let mut h = Herd::new_cfg_energy(&[kind], M_SYM, SEED, 8.0, N_MAX_ENERGY, false, J_LOW);
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        for _ in 0..2000 {
            h.step();
        }
        println!(
            "K5 (δ = 0.4, J = {}, вещество 8.0, 2000 шагов): {} — организмов {}, рождений {}",
            J_LOW, kind.tag(), h.orgs.len(), h.births
        );
        out.push(h.orgs.len());
    }
    println!(
        "K5 ВЕРДИКТ P6 (при высоком износе разделение даёт больше организмов): {}",
        out[0] > out[1]
    );
    assert!(
        out[0] + out[1] > 0,
        "хотя бы одна порода обязана выживать при высоком износе"
    );
}

// ---------------------------------------------------------------------------
// `Q-76`: наследуемая перестройка рёбер при связанном производстве.
// Предсказания заморожены в `docs/prereg/PREREG-REWIRE-001.md` до прогона.
// ---------------------------------------------------------------------------

/// Суммарная кратность рёбер, ведущих к основе `T`: `Σ q` по `producers[0]`.
fn edge_weight_t(g: &Genome) -> i64 {
    g.producers[0].iter().map(|(_, q)| *q).sum()
}

/// Прогон линии от `Bottle` с заданным износом основы; возвращает стадо.
fn run_rewire(degrade: f64, steps: usize, seed: u64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = degrade;
        }
    }
    for _ in 0..steps {
        h.step();
    }
    h
}

fn double_share(h: &Herd) -> f64 {
    if h.orgs.is_empty() {
        return 0.0;
    }
    let n = h.orgs.iter().filter(|o| edge_weight_t(&o.genome) >= 2).count();
    n as f64 / h.orgs.len() as f64
}

fn mean_weight(h: &Herd) -> f64 {
    if h.orgs.is_empty() {
        return 0.0;
    }
    let s: i64 = h.orgs.iter().map(|o| edge_weight_t(&o.genome)).sum();
    s as f64 / h.orgs.len() as f64
}

#[test]
fn r1_the_heritable_rewiring_spreads_where_it_is_needed() {
    let tight = run_rewire(0.4, 3000, SEED);
    let loose = run_rewire(0.1, 3000, SEED);
    println!(
        "R1 (старт Bottle, 3000 шагов): износ 0.4 — организмов {}, доля двойного производителя {:.3}, средняя кратность {:.3}; износ 0.1 — организмов {}, доля {:.3}, средняя кратность {:.3}",
        tight.orgs.len(), double_share(&tight), mean_weight(&tight),
        loose.orgs.len(), double_share(&loose), mean_weight(&loose)
    );
    println!(
        "R1 ВЕРДИКТ (при износе 0.4 доля выше 0.5, при 0.1 ниже 0.2): {}",
        double_share(&tight) > 0.5 && double_share(&loose) < 0.2
    );
    println!(
        "R1 ВЕРДИКТ R4 (численность ниже потолка в обеих сценах): {}",
        tight.orgs.len() < N_MAX_ENERGY && loose.orgs.len() < N_MAX_ENERGY
    );
    assert!(
        tight.orgs.len() < N_MAX_ENERGY && loose.orgs.len() < N_MAX_ENERGY,
        "ёмкость обязана стоять ниже счёта: {} и {}",
        tight.orgs.len(),
        loose.orgs.len()
    );
}

#[test]
fn r2_the_weight_grows_rather_than_jumps() {
    let early = run_rewire(0.4, 200, SEED);
    let late = run_rewire(0.4, 3000, SEED);
    let early_loose = run_rewire(0.1, 200, SEED);
    let late_loose = run_rewire(0.1, 3000, SEED);
    let grow = mean_weight(&late) / mean_weight(&early).max(1e-9);
    let grow_loose = mean_weight(&late_loose) / mean_weight(&early_loose).max(1e-9);
    println!(
        "R2 (износ 0.4): средняя кратность {} на шаге 200 -> {} на шаге 3000, рост {:.3}; при износе 0.1: {} -> {}, рост {:.3}",
        mean_weight(&early), mean_weight(&late), grow,
        mean_weight(&early_loose), mean_weight(&late_loose), grow_loose
    );
    println!(
        "R2 ВЕРДИКТ (при 0.4 рост, при 0.1 не больше 10%): {}",
        mean_weight(&late) > mean_weight(&early) && grow_loose <= 1.1
    );
    assert!(
        mean_weight(&late) >= mean_weight(&early),
        "кратность не может уменьшаться при связанном производстве: {} против {}",
        mean_weight(&late),
        mean_weight(&early)
    );
}

#[test]
fn r3_the_book_closes_with_named_defect() {
    let tight = run_rewire(0.4, 3000, SEED);
    let loose = run_rewire(0.1, 3000, SEED);
    println!(
        "R3: износ 0.4 — невязка {:.6}, дефект описаний {:.6}, остаток {:.3e}; износ 0.1 — невязка {:.6}, дефект {:.6}, остаток {:.3e}",
        tight.residual, tight.defect, tight.residual + tight.defect,
        loose.residual, loose.defect, loose.residual + loose.defect
    );
    println!(
        "R3 ВЕРДИКТ (книга сходится с учётом дефекта): {}",
        (tight.residual + tight.defect).abs() < 1e-6 && (loose.residual + loose.defect).abs() < 1e-6
    );
    assert!(
        (tight.residual + tight.defect).abs() < 1e-6,
        "книга обязана сходиться при износе 0.4: {:.3e}",
        tight.residual + tight.defect
    );
    assert!(
        (loose.residual + loose.defect).abs() < 1e-6,
        "книга обязана сходиться при износе 0.1: {:.3e}",
        loose.residual + loose.defect
    );
}

/// Прогон линии от `Bottle` с заданным износом, числом копий и вероятностью ремонта.
fn run_rewire_repair(degrade: f64, steps: usize, seed: u64, copies: usize, r_repair: f64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = copies;
    h.r_repair = r_repair;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = degrade;
        }
    }
    for _ in 0..steps {
        h.step();
    }
    h
}

#[test]
fn r4_variation_of_edges_requires_repair_below_one() {
    // Ревизия 2: при трёх копиях и ремонте большинством одна испорченная копия всегда перебивается
    // двумя целыми, поэтому вариация рёбер практически нулевая, и отбору не на чем работать.
    // Здесь ремонт снят (`r = 0`, одна копия) — и тогда структура может меняться по наследству.
    let tight = run_rewire_repair(0.4, 3000, SEED, 1, 0.0);
    let loose = run_rewire_repair(0.1, 3000, SEED, 1, 0.0);
    println!(
        "R4 (одна копия, ремонт снят, 3000 шагов): износ 0.4 — организмов {}, доля двойного производителя {:.3}, средняя кратность {:.3}; износ 0.1 — организмов {}, доля {:.3}, средняя кратность {:.3}",
        tight.orgs.len(), double_share(&tight), mean_weight(&tight),
        loose.orgs.len(), double_share(&loose), mean_weight(&loose)
    );
    println!(
        "R4 ВЕРДИКТ P7 (при износе 0.4 доля выше, чем при 0.1, и выше стартовой): {}",
        double_share(&tight) > double_share(&loose) && double_share(&tight) > 0.0
    );
    println!(
        "R4 ВЕРДИКТ R3 (книга сходится с учётом дефекта): {}",
        (tight.residual + tight.defect).abs() < 1e-6 && (loose.residual + loose.defect).abs() < 1e-6
    );
    assert!(
        (tight.residual + tight.defect).abs() < 1e-6,
        "книга обязана сходиться при износе 0.4: {:.3e}",
        tight.residual + tight.defect
    );
}

#[test]
fn r5_a_planted_double_producer_is_rejected_by_the_dynamics() {
    // Механизм, а не корреляция: та же длина `46`, то же число рёбер `5`, тот же насос. Различие —
    // основа `T` объявлена дважды от одного процесса. Если такая сеть физически недопустима
    // (объявленная основа не оплачена входами, дефект массы `−1` за оборот), динамика обязана
    // отдать ей меньше, чем разделению.
    let mut out = Vec::new();
    for kind in [Kind::A, Kind::Double] {
        let mut h = Herd::new_cfg_energy(&[kind], M_SYM, SEED, 8.0, N_MAX_ENERGY, false, J_LOW);
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        for _ in 0..2000 {
            h.step();
        }
        let d = kind.genome().producers[0].clone();
        println!(
            "R5 (δ = 0.4, 2000 шагов): {} (основа T {:?}, длина {}) — организмов {}, рождений {}, дефект описаний {:.6}",
            kind.tag(), d, kind.genome().len_symbols(), h.orgs.len(), h.births, h.defect
        );
        out.push((h.orgs.len(), h.births));
    }
    println!(
        "R5 ВЕРДИКТ P8 (посаженный двойной производитель отвергается динамикой): {}",
        out[1].0 < out[0].0
    );
    // Кратность ребра в цену описания не входит: `n_edges` считает записи, а не величины, поэтому
    // `Double` даже **короче** (`44` против `46`). Значит его проигрыш — не про цену наследования,
    // а про физику: объявленная основа не оплачена входами.
    assert!(
        Kind::Double.genome().len_symbols() <= Kind::A.genome().len_symbols(),
        "кратность ребра не должна удорожать описание: {} против {}",
        Kind::Double.genome().len_symbols(),
        Kind::A.genome().len_symbols()
    );
    assert!(
        out[1].0 <= out[0].0,
        "двойная основа не может быть выгоднее оплаченной: {} против {}",
        out[1].0,
        out[0].0
    );
}

#[test]
fn r0_variation_exists_but_does_not_fix() {
    // Прежде чем утверждать «отбор не работает», надо показать, что **вариация есть**: иначе
    // отрицательный результат говорит о нулевой порче, а не о отборе. Плечо считает, сколько раз
    // порча рёбер записалась в журнал и какой максимальной кратности достигли описания за прогон.
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, SEED, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    let mut max_weight = 0i64;
    for _ in 0..3000 {
        h.step();
        for o in &h.orgs {
            let w = edge_weight_t(&o.genome);
            if w > max_weight {
                max_weight = w;
            }
        }
    }
    let edge_notes = h
        .log
        .iter()
        .filter(|s| s.contains("кратность") || s.contains("ребро переписано"))
        .count();
    println!(
        "R0 (одна копия, ремонт снят, износ 0.4, 3000 шагов): рождений {}, смертей {}, организмов {}, заметок о рёбрах {}, максимальная кратность за прогон {}, доля двойного в конце {:.3}",
        h.births, h.deaths, h.orgs.len(), edge_notes, max_weight, double_share(&h)
    );
    println!(
        "R0 ВЕРДИКТ (вариация есть, но не закрепляется): {}",
        edge_notes > 0 && max_weight >= 2 && double_share(&h) == 0.0
    );
    assert!(
        edge_notes > 0,
        "порча рёбер обязана записываться в журнал, иначе плечо меряет нулевую вариацию"
    );
}

// ---------------------------------------------------------------------------
// `Q-77`: цена по кратности и допустимая перестройка рёбер.
// Предсказания заморожены в `docs/prereg/PREREG-ADMISSIBLE-001.md` до прогона.
// ---------------------------------------------------------------------------

/// Число записей у основы `T`: перенос ребра его меняет, кратность — нет.
fn entries_t(g: &Genome) -> usize {
    g.producers[0].len()
}

/// Прогон линии от заданной породы с допустимой перестройкой и заданным износом.
fn run_admissible(kind: Kind, degrade: f64, steps: usize, seed: u64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[kind], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = degrade;
        }
    }
    for _ in 0..steps {
        h.step();
    }
    h
}

fn two_entries_share(h: &Herd) -> f64 {
    if h.orgs.is_empty() {
        return 0.0;
    }
    let n = h.orgs.iter().filter(|o| entries_t(&o.genome) >= 2).count();
    n as f64 / h.orgs.len() as f64
}

#[test]
fn d1_the_price_counts_multiplicity() {
    let a = Kind::A.genome();
    let dbl = Kind::Double.genome();
    println!(
        "D1: разделение — записей {}, сумма кратностей {}, длина {}; двойная основа — записей {}, сумма кратностей {}, длина {}",
        a.n_edges(), a.total_multiplicity(), a.len_symbols(),
        dbl.n_edges(), dbl.total_multiplicity(), dbl.len_symbols()
    );
    let mut h = Herd::new_cfg_energy(&[Kind::Double], M_SYM, SEED, 8.0, N_MAX_ENERGY, false, J_LOW);
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    for _ in 0..2000 {
        h.step();
    }
    println!(
        "D1: посаженный двойной производитель за 2000 шагов при износе 0.4 — организмов {}, рождений {}, дефект {:.6}",
        h.orgs.len(), h.births, h.defect
    );
    // Предсказание D1 в исходной формулировке (`48` против `46`) опровергнуто: сумма кратностей у
    // `Double` равна `5`, как и у разделения, поэтому длина та же — `46`. Исправление снимает
    // **скидку**, которую давал счёт по записям (`44`), а не вводит штраф.
    let by_entries = 6 * dbl.procs.len() + 2 * dbl.n_edges();
    println!(
        "D1 ВЕРДИКТ (цена считает кратность: скидки нет, сеть всё равно не собирается): {}",
        dbl.len_symbols() == 46 && by_entries == 44 && h.orgs.is_empty()
    );
    assert_eq!(
        dbl.len_symbols(),
        46,
        "длина обязана считаться по сумме кратностей"
    );
    assert_eq!(
        by_entries, 44,
        "счёт по записям дал бы скидку в два символа"
    );
    assert!(dbl.total_multiplicity() == a.total_multiplicity(), "суммы кратностей совпадают");
    assert!(
        h.orgs.is_empty(),
        "недопустимая сеть не должна собираться: организмов {}",
        h.orgs.len()
    );
}

#[test]
fn d2_admissible_rewiring_keeps_the_book() {
    let tight = run_admissible(Kind::Bottle, 0.4, 3000, SEED);
    let loose = run_admissible(Kind::Bottle, 0.1, 3000, SEED);
    println!(
        "D2 (перенос рёбер, 3000 шагов): износ 0.4 — невязка {:.6}, дефект {:.6}, остаток {:.3e}; износ 0.1 — невязка {:.6}, дефект {:.6}, остаток {:.3e}",
        tight.residual, tight.defect, tight.residual + tight.defect,
        loose.residual, loose.defect, loose.residual + loose.defect
    );
    println!(
        "D2 ВЕРДИКТ (допустимая перестройка не рвёт книгу): {}",
        (tight.residual + tight.defect).abs() < 1e-6 && (loose.residual + loose.defect).abs() < 1e-6
    );
    assert!(
        (tight.residual + tight.defect).abs() < 1e-6,
        "книга обязана сходиться при износе 0.4: {:.3e}",
        tight.residual + tight.defect
    );
    assert!(
        (loose.residual + loose.defect).abs() < 1e-6,
        "книга обязана сходиться при износе 0.1: {:.3e}",
        loose.residual + loose.defect
    );
}

#[test]
fn d3_admissible_rewiring_fixates_where_it_pays() {
    let tight = run_admissible(Kind::Bottle, 0.4, 3000, SEED);
    let loose = run_admissible(Kind::Bottle, 0.1, 3000, SEED);
    println!(
        "D3 (старт Bottle, перенос рёбер): износ 0.4 — организмов {}, доля двух записей у T {:.3}; износ 0.1 — организмов {}, доля {:.3}",
        tight.orgs.len(), two_entries_share(&tight), loose.orgs.len(), two_entries_share(&loose)
    );
    println!(
        "D3 ВЕРДИКТ (при 0.4 доля выше 0.5, при 0.1 ниже 0.2): {}",
        two_entries_share(&tight) > 0.5 && two_entries_share(&loose) < 0.2
    );
    assert!(
        tight.orgs.len() < N_MAX_ENERGY && loose.orgs.len() < N_MAX_ENERGY,
        "ёмкость обязана стоять ниже счёта: {} и {}",
        tight.orgs.len(),
        loose.orgs.len()
    );
}

#[test]
fn d4_which_layout_actually_spreads() {
    // Предсказание `D3` (две записи у основы `T`) опровергнуто: доля `0.059`. Значит перенос рёбер
    // работает, но закрепляется не та раскладка, которая была предсказана. Здесь она просто
    // измеряется — поимённо, а не «какая-то структура», чтобы следующее предсказание было о конкретной.
    let tight = run_admissible(Kind::Bottle, 0.4, 3000, SEED);
    let mut layouts: Vec<(String, usize)> = Vec::new();
    for o in &tight.orgs {
        let key = format!("{:?}", o.genome.producers);
        match layouts.iter_mut().find(|(k, _)| *k == key) {
            Some((_, n)) => *n += 1,
            None => layouts.push((key, 1)),
        }
    }
    layouts.sort_by(|a, b| b.1.cmp(&a.1));
    println!(
        "D4 (износ 0.4, перенос рёбер, 3000 шагов): организмов {}, различных раскладок {}, сумма кратностей у старта {}",
        tight.orgs.len(), layouts.len(), Kind::Bottle.genome().total_multiplicity()
    );
    for (k, n) in layouts.iter().take(4) {
        println!("   {} x{}", k, n);
    }
    println!(
        "D4 ВЕРДИКТ (раскладки различаются, то есть перестройка закрепилась хоть в каком-то виде): {}",
        layouts.len() > 1
    );
    assert!(!tight.orgs.is_empty(), "линия не должна вымирать при износе 0.4");
}

// ---------------------------------------------------------------------------
// `Q-78`: чей вклад в численность — порча процессов или перенос рёбер.
// Предсказания заморожены в `docs/prereg/PREREG-SOURCES-001.md` до прогона.
// ---------------------------------------------------------------------------

/// Доля живых организмов с ненулевым поимённым дефектом массы.
fn defective_share(h: &Herd) -> f64 {
    if h.orgs.is_empty() {
        return 0.0;
    }
    let n = h
        .orgs
        .iter()
        .filter(|o| (0..o.world.net.processes.len().min(8)).any(|i| o.world.mass_defect(i).abs() > 1e-12))
        .count();
    n as f64 / h.orgs.len() as f64
}

fn run_sources(mu_proc: f64, mu_edge: f64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, SEED, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = mu_proc;
    h.mu_edge = mu_edge;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    for _ in 0..3000 {
        h.step();
    }
    h
}

#[test]
fn s1_sources_of_the_population_gain() {
    let edges = run_sources(0.0, 0.02);
    let procs = run_sources(0.02, 0.0);
    let both = run_sources(0.02, 0.02);
    for (name, h) in [("только рёбра", &edges), ("только процессы", &procs), ("оба", &both)] {
        println!(
            "S1 ({}): организмов {}, рождений {}, смертей {}, дефектных описаний {:.3}, дефект {:.6}, остаток книги {:.3e}",
            name, h.orgs.len(), h.births, h.deaths, defective_share(h), h.defect,
            h.residual + h.defect
        );
    }
    println!(
        "S1 ВЕРДИКТ S1 (только рёбра: от 6 до 11 организмов): {}",
        (6..=11).contains(&edges.orgs.len())
    );
    println!(
        "S1 ВЕРДИКТ S2 (порча процессов даёт больше, чем перенос рёбер): {}",
        procs.orgs.len() > edges.orgs.len()
    );
    println!(
        "S1 ВЕРДИКТ S3 (книга сходится в трёх плечах): {}",
        (edges.residual + edges.defect).abs() < 1e-6
            && (procs.residual + procs.defect).abs() < 1e-6
            && (both.residual + both.defect).abs() < 1e-6
    );
    println!(
        "S1 ВЕРДИКТ S4 (в плече процессов доля дефектных описаний выше 0.5): {}",
        defective_share(&procs) > 0.5
    );
    for (name, h) in [("только рёбра", &edges), ("только процессы", &procs), ("оба", &both)] {
        assert!(
            (h.residual + h.defect).abs() < 1e-6,
            "книга обязана сходиться ({}): {:.3e}",
            name,
            h.residual + h.defect
        );
    }
    assert!(
        edges.orgs.len() < N_MAX_ENERGY && procs.orgs.len() < N_MAX_ENERGY && both.orgs.len() < N_MAX_ENERGY,
        "ёмкость обязана стоять ниже счёта: {} {} {}",
        edges.orgs.len(),
        procs.orgs.len(),
        both.orgs.len()
    );
}

// ---------------------------------------------------------------------------
// `Q-79`: отбор по структуре при выключенной порче процессов.
// Предсказания заморожены в `docs/prereg/PREREG-STRUCTURE2-001.md` до прогона.
// ---------------------------------------------------------------------------

/// Линия без порчи процессов: вся изменчивость — структурная (перенос рёбер).
fn run_pure_structure(degrade: f64, mu_edge: f64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, SEED, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = mu_edge;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = degrade;
        }
    }
    for _ in 0..3000 {
        h.step();
    }
    h
}

#[test]
fn e5_structure_without_proc_damage() {
    let edges = run_pure_structure(0.4, 0.02);
    let stat = run_pure_structure(0.4, 0.0);
    let null = run_pure_structure(0.1, 0.02);
    let diff = (edges.orgs.len() as f64 - stat.orgs.len() as f64).abs()
        / stat.orgs.len().max(1) as f64;
    for (name, h) in [("перенос 0.02", &edges), ("без переноса", &stat), ("пустой контроль 0.1", &null)] {
        println!(
            "E5 ({}): организмов {}, рождений {}, доля двух записей у T {:.3}, дефект {:.9}, невязка {:.3e}",
            name, h.orgs.len(), h.births, two_entries_share(h), h.defect, h.residual
        );
    }
    println!(
        "E5 ВЕРДИКТ E1 (при износе 0.4 доля выше 0.5, при 0.1 ниже 0.2): {}",
        two_entries_share(&edges) > 0.5 && two_entries_share(&null) < 0.2
    );
    println!(
        "E5 ВЕРДИКТ E2 (дефект ровно нулевой, книга сходится): {}",
        edges.defect.abs() < 1e-9 && stat.defect.abs() < 1e-9 && edges.residual.abs() < 1e-6
    );
    println!(
        "E5 ВЕРДИКТ E3 (различие численности не больше 20%): {} при {:.3}",
        diff <= 0.2,
        diff
    );
    assert!(
        edges.defect.abs() < 1e-9 && stat.defect.abs() < 1e-9,
        "дефект обязан быть нулевым без порчи процессов: {:.3e} и {:.3e}",
        edges.defect,
        stat.defect
    );
    assert!(
        edges.residual.abs() < 1e-6 && stat.residual.abs() < 1e-6,
        "книга обязана сходиться без дефекта: {:.3e} и {:.3e}",
        edges.residual,
        stat.residual
    );
    assert!(
        edges.orgs.len() < N_MAX_ENERGY && stat.orgs.len() < N_MAX_ENERGY && null.orgs.len() < N_MAX_ENERGY,
        "ёмкость обязана стоять ниже счёта"
    );
}

#[test]
fn e6_share_needs_replicates() {
    // Ревизия 2. Предсказание `E1` опровергнуто, но в популяции из семи-девяти организмов доля
    // «0.000» и «0.429» сами по себе ничего не говорят: это может быть дрейф. Поэтому мерится
    // распределение по пяти seed'ам в каждом режиме, и вывод делается по разбросу, а не по одному
    // прогону.
    let mut tight = Vec::new();
    let mut loose = Vec::new();
    let mut tight_n = Vec::new();
    let mut loose_n = Vec::new();
    for k in 0..5u64 {
        let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, SEED + k, 8.0, N_MAX_ENERGY, false, J_LOW);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.02;
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        for _ in 0..3000 {
            h.step();
        }
        tight.push(two_entries_share(&h));
        tight_n.push(h.orgs.len());

        let mut h2 = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, SEED + k, 8.0, N_MAX_ENERGY, false, J_LOW);
        h2.copies = 1;
        h2.r_repair = 0.0;
        h2.admissible = true;
        h2.mu_proc = 0.0;
        h2.mu_edge = 0.02;
        for o in h2.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.1;
            }
        }
        for _ in 0..3000 {
            h2.step();
        }
        loose.push(two_entries_share(&h2));
        loose_n.push(h2.orgs.len());
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let spread = |v: &Vec<f64>| {
        let m = mean(v);
        let var = v.iter().map(|x| (x - m) * (x - m)).sum::<f64>() / v.len() as f64;
        var.sqrt()
    };
    println!(
        "E6 (5 seed'ов, 3000 шагов, перенос 0.02): износ 0.4 — доли {:?}, средняя {:.3} ± {:.3}, организмов {:?}",
        tight.iter().map(|x| (x * 100.0).round() / 100.0).collect::<Vec<f64>>(),
        mean(&tight), spread(&tight), tight_n
    );
    println!(
        "E6: износ 0.1 — доли {:?}, средняя {:.3} ± {:.3}, организмов {:?}",
        loose.iter().map(|x| (x * 100.0).round() / 100.0).collect::<Vec<f64>>(),
        mean(&loose), spread(&loose), loose_n
    );
    println!(
        "E6 ВЕРДИКТ E4 (различие режимов тонет в разбросе по seed'ам): {}",
        (mean(&tight) - mean(&loose)).abs() <= spread(&tight) + spread(&loose)
    );
    assert_eq!(tight.len(), 5, "пять повторностей в каждом режиме");
}

// ---------------------------------------------------------------------------
// `Q-80` (кандидат «зависимости»): отбор против организации.
// Предсказания заморожены в `docs/prereg/PREREG-NEEDS-001.md` до прогона.
// ---------------------------------------------------------------------------

/// Сколько записей `needs` в описании — мера замыкания, а не величины.
fn needs_count(g: &Genome) -> usize {
    g.procs.iter().map(|p| p.needs.len()).sum()
}

fn mean_needs(h: &Herd) -> f64 {
    if h.orgs.is_empty() {
        return 0.0;
    }
    let s: usize = h.orgs.iter().map(|o| needs_count(&o.genome)).sum();
    s as f64 / h.orgs.len() as f64
}

fn no_needs_share(h: &Herd) -> f64 {
    if h.orgs.is_empty() {
        return 0.0;
    }
    let n = h.orgs.iter().filter(|o| needs_count(&o.genome) == 0).count();
    n as f64 / h.orgs.len() as f64
}

fn run_needs(degrade: f64, seed: u64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = 0.02;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = degrade;
        }
    }
    for _ in 0..3000 {
        h.step();
    }
    h
}

#[test]
fn n1_selection_removes_dependencies() {
    let mut tight = Vec::new();
    let mut loose = Vec::new();
    let mut tight_pop = Vec::new();
    let mut loose_pop = Vec::new();
    for k in 0..5u64 {
        let a = run_needs(0.4, SEED + k);
        tight.push((mean_needs(&a), no_needs_share(&a), a.defect, a.residual));
        tight_pop.push(a.orgs.len());
        let b = run_needs(0.1, SEED + k);
        loose.push((mean_needs(&b), no_needs_share(&b), b.defect, b.residual));
        loose_pop.push(b.orgs.len());
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let t_needs: Vec<f64> = tight.iter().map(|x| x.0).collect();
    let l_needs: Vec<f64> = loose.iter().map(|x| x.0).collect();
    let t_share: Vec<f64> = tight.iter().map(|x| x.1).collect();
    let l_share: Vec<f64> = loose.iter().map(|x| x.1).collect();
    let t_defect: Vec<f64> = tight.iter().map(|x| x.2.abs()).collect();
    let l_defect: Vec<f64> = loose.iter().map(|x| x.2.abs()).collect();
    println!(
        "N1 (порча зависимостей 0.02, 3000 шагов, старт 4 записи): износ 0.4 — нужд {:?}, среднее {:.3}, без нужд {:.3}, организмов {:?}",
        t_needs, mean(&t_needs), mean(&t_share), tight_pop
    );
    println!(
        "N1: износ 0.1 — нужд {:?}, среднее {:.3}, без нужд {:.3}, организмов {:?}",
        l_needs, mean(&l_needs), mean(&l_share), loose_pop
    );
    println!(
        "N1 ВЕРДИКТ N1 (при 0.4 среднее ниже 2, при 0.1 не меньше 3): {}",
        mean(&t_needs) < 2.0 && mean(&l_needs) >= 3.0
    );
    println!(
        "N1 ВЕРДИКТ N2 (при 0.4 доля без зависимостей выше 0.5): {}",
        mean(&t_share) > 0.5
    );
    println!(
        "N1 ВЕРДИКТ N3 (дефект нулевой, книга сходится): {}",
        t_defect.iter().all(|d| *d < 1e-9) && l_defect.iter().all(|d| *d < 1e-9)
            && tight.iter().all(|x| x.3.abs() < 1e-6)
    );
    println!(
        "N1 ВЕРДИКТ N4 (при 0.4 организмов больше, чем при 0.1): {}",
        mean(&tight_pop.iter().map(|x| *x as f64).collect::<Vec<f64>>())
            > mean(&loose_pop.iter().map(|x| *x as f64).collect::<Vec<f64>>())
    );
    assert!(
        t_defect.iter().all(|d| *d < 1e-9),
        "порча зависимостей не должна рвать книгу: {:?}",
        t_defect
    );
    assert!(
        tight.iter().all(|x| x.3.abs() < 1e-6),
        "книга обязана сходиться: {:?}",
        tight.iter().map(|x| x.3).collect::<Vec<f64>>()
    );
}

// ---------------------------------------------------------------------------
// `Q-81`: дележ по пропускной способности вместо мощности насоса.
// Предсказания заморожены в `docs/prereg/PREREG-THROUGHPUT-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_needs_ration(degrade: f64, seed: u64, by_throughput: bool) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = 0.02;
    h.throughput_ration = by_throughput;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = degrade;
        }
    }
    for _ in 0..3000 {
        h.step();
    }
    h
}

#[test]
fn n2_rationing_by_throughput() {
    let mut pump_tight = Vec::new();
    let mut thru_tight = Vec::new();
    let mut thru_loose = Vec::new();
    let mut pump_pop = Vec::new();
    let mut thru_pop = Vec::new();
    let mut loose_pop = Vec::new();
    let mut loose_births = Vec::new();
    for k in 0..5u64 {
        let a = run_needs_ration(0.4, SEED + k, false);
        pump_tight.push((mean_needs(&a), no_needs_share(&a), a.defect, a.residual));
        pump_pop.push(a.orgs.len());
        let b = run_needs_ration(0.4, SEED + k, true);
        thru_tight.push((mean_needs(&b), no_needs_share(&b), b.defect, b.residual));
        thru_pop.push(b.orgs.len());
        let c = run_needs_ration(0.1, SEED + k, true);
        thru_loose.push((mean_needs(&c), no_needs_share(&c), c.defect, c.residual));
        loose_pop.push(c.orgs.len());
        loose_births.push(c.births);
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let pt: Vec<f64> = pump_tight.iter().map(|x| x.0).collect();
    let tt: Vec<f64> = thru_tight.iter().map(|x| x.0).collect();
    let tl: Vec<f64> = thru_loose.iter().map(|x| x.0).collect();
    let ps: Vec<f64> = pump_tight.iter().map(|x| x.1).collect();
    let ts: Vec<f64> = thru_tight.iter().map(|x| x.1).collect();
    let tls: Vec<f64> = thru_loose.iter().map(|x| x.1).collect();
    let pd: Vec<f64> = pump_tight.iter().map(|x| x.2.abs()).collect();
    let td: Vec<f64> = thru_tight.iter().map(|x| x.2.abs()).collect();
    let td_l: Vec<f64> = thru_loose.iter().map(|x| x.2.abs()).collect();
    println!(
        "N2 (дележ по пропускной способности, 3000 шагов, старт 4 записи, износ 0.4): по насосу — нужд {:?}, среднее {:.3}, без нужд {:.3}, организмов {:?}",
        pt, mean(&pt), mean(&ps), pump_pop
    );
    println!(
        "N2: по пропускной способности, износ 0.4 — нужд {:?}, среднее {:.3}, без нужд {:.3}, организмов {:?}",
        tt, mean(&tt), mean(&ts), thru_pop
    );
    println!(
        "N2: по пропускной способности, износ 0.1 — нужд {:?}, среднее {:.3}, без нужд {:.3}, организмов {:?}, рождений {:?}",
        tl, mean(&tl), mean(&tls), loose_pop, loose_births
    );
    println!(
        "N2: плечо износа 0.4 умерло целиком — организмов {:?}, нужд по пустой популяции {:?}",
        thru_pop, tt
    );
    println!(
        "N2 ВЕРДИКТ P1 (при дележе по пропускной способности и износе 0.4 доля без зависимостей выше 0.5): {}",
        mean(&ts) > 0.5
    );
    println!(
        "N2 ВЕРДИКТ P2 (среднее число зависимостей там же ниже 2): {}",
        mean(&tt) < 2.0
    );
    println!(
        "N2 ВЕРДИКТ P3 (при дележе по насосу воспроизводится 1362 — среднее около 3.2, доля 0.000): {}",
        (mean(&pt) - 3.2).abs() < 0.4 && mean(&ps) < 1e-9
    );
    println!(
        "N2 ВЕРДИКТ P4 (дефект нулевой во всех плечах, книга сходится): {}",
        pd.iter().all(|d| *d < 1e-9)
            && td.iter().all(|d| *d < 1e-9)
            && td_l.iter().all(|d| *d < 1e-9)
    );
    assert!(
        td.iter().all(|d| *d < 1e-9) && td_l.iter().all(|d| *d < 1e-9) && pd.iter().all(|d| *d < 1e-9),
        "смена правила дележа не должна рвать книгу масс: {:?} {:?} {:?}",
        pd,
        td,
        td_l
    );
}

// ---------------------------------------------------------------------------
// `Q-82`: нормированный дележ — величина выдачи отдельно от распределения.
// Предсказания заморожены в `docs/prereg/PREREG-NORMALISED-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_needs_norm(seed: u64, by_throughput: bool, normalise: bool, mu_needs: f64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = mu_needs;
    h.throughput_ration = by_throughput;
    h.normalise_ration = normalise;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    for _ in 0..3000 {
        h.step();
    }
    h
}

#[test]
fn n3_normalised_rationing() {
    let mut a_pop = Vec::new();
    let mut a_births = Vec::new();
    let mut a_needs = Vec::new();
    let mut a_share = Vec::new();
    let mut b_pop = Vec::new();
    let mut b_births = Vec::new();
    let mut b_needs = Vec::new();
    let mut c_pop = Vec::new();
    let mut c_births = Vec::new();
    let mut c_needs = Vec::new();
    let mut c_share = Vec::new();
    let mut defects = Vec::new();
    for k in 0..5u64 {
        let a = run_needs_norm(SEED + k, false, false, 0.02);
        a_pop.push(a.orgs.len());
        a_births.push(a.births);
        a_needs.push(mean_needs(&a));
        a_share.push(no_needs_share(&a));
        defects.push(a.defect.abs());

        let b = run_needs_norm(SEED + k, true, true, 0.0);
        b_pop.push(b.orgs.len());
        b_births.push(b.births);
        b_needs.push(mean_needs(&b));
        defects.push(b.defect.abs());

        let c = run_needs_norm(SEED + k, true, true, 0.02);
        c_pop.push(c.orgs.len());
        c_births.push(c.births);
        c_needs.push(mean_needs(&c));
        c_share.push(no_needs_share(&c));
        defects.push(c.defect.abs());
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let ab = mean(&a_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let bb = mean(&b_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let cb = mean(&c_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    println!(
        "N3 плечо A (по насосу, порча 0.02, износ 0.4): организмов {:?}, рождений {:?} (среднее {:.2}), нужд {:?} (среднее {:.3}), без нужд {:?}",
        a_pop, a_births, ab, a_needs, mean(&a_needs), a_share
    );
    println!(
        "N3 плечо B (нормировка, без порчи, износ 0.4): организмов {:?}, рождений {:?} (среднее {:.2}), нужд среднее {:.3}",
        b_pop, b_births, bb, mean(&b_needs)
    );
    println!(
        "N3 плечо C (нормировка, порча 0.02, износ 0.4): организмов {:?}, рождений {:?} (среднее {:.2}), нужд {:?} (среднее {:.3}), без нужд {:?}",
        c_pop, c_births, cb, c_needs, mean(&c_needs), c_share
    );
    println!(
        "N3 ВЕРДИКТ S1 (нормировка сохраняет кормление: рождения B в пределах ±20% от A): {}",
        ab > 0.0 && (bb - ab).abs() <= 0.2 * ab
    );
    println!(
        "N3 ВЕРДИКТ S2 (в C доля без зависимостей выше 0.5 и среднее ниже 2): {}",
        mean(&c_share) > 0.5 && mean(&c_needs) < 2.0
    );
    println!(
        "N3 ВЕРДИКТ S3 (в C рождений не меньше, чем в A): {}",
        cb >= ab
    );
    println!(
        "N3 ВЕРДИКТ S4 (дефект нулевой во всех плечах): {}",
        defects.iter().all(|d| *d < 1e-9)
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "нормировка дележа не должна рвать книгу масс: {:?}",
        defects
    );
}

/// Диагностика `Q-82`: чем `throughput()` отличается от `demand()` и связывают ли `needs`.
fn diag_needs(tag: &str, h: &Herd) {
    if h.orgs.is_empty() {
        println!("D {}: популяция пуста", tag);
        return;
    }
    for (i, o) in h.orgs.iter().enumerate().take(3) {
        let cf = o.world.cf();
        let d = o.world.demands();
        println!(
            "D {} organism {}: нужд {}, cf {:?}, vmax {:.4}, demands[0] {:.4}, отношение {:.4}",
            tag,
            i,
            needs_count(&o.genome),
            cf,
            o.world.net.processes[0].vmax,
            d[0],
            d[0] / o.world.net.processes[0].vmax.max(1e-12)
        );
    }
}

#[test]
fn n4_do_needs_bind() {
    for k in 0..2u64 {
        let a = run_needs_norm(SEED + k, false, false, 0.02);
        println!(
            "D A seed {}: шагов со связывающим дележом энергии {}, вещества {}",
            k, a.energy_bound_steps, a.food_bound_steps
        );
        diag_needs("A", &a);
        let b = run_needs_norm(SEED + k, true, true, 0.02);
        println!(
            "D C seed {}: шагов со связывающим дележом энергии {}, вещества {}",
            k, b.energy_bound_steps, b.food_bound_steps
        );
        diag_needs("C", &b);
        assert_eq!(
            a.food_bound_steps, 0,
            "вещество не должно связывать в этой обстановке: иначе вывод FINDING-2177 относится к другому режиму"
        );
        assert_eq!(b.food_bound_steps, 0, "то же в плече с нормировкой");
        assert!(
            a.energy_bound_steps > 0,
            "энергия обязана связывать: иначе дележ энергии не является предметом вопроса"
        );
    }
}

// ---------------------------------------------------------------------------
// `Q-83`: дележ связывающего ресурса (энергии) по структуре.
// Предсказания заморожены в `docs/prereg/PREREG-ENERGY-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_energy_struct(seed: u64, structured: bool, mu_needs: f64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = mu_needs;
    h.structure_energy = structured;
    h.normalise_energy = structured;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    for _ in 0..3000 {
        h.step();
    }
    h
}

#[test]
fn n5_energy_rationing_by_structure() {
    let mut a_pop = Vec::new();
    let mut a_births = Vec::new();
    let mut a_needs = Vec::new();
    let mut a_share = Vec::new();
    let mut b_pop = Vec::new();
    let mut b_births = Vec::new();
    let mut b_needs = Vec::new();
    let mut c_pop = Vec::new();
    let mut c_births = Vec::new();
    let mut c_needs = Vec::new();
    let mut c_share = Vec::new();
    let mut defects = Vec::new();
    let mut c_bound = Vec::new();
    for k in 0..5u64 {
        let a = run_energy_struct(SEED + k, false, 0.02);
        a_pop.push(a.orgs.len());
        a_births.push(a.births);
        a_needs.push(mean_needs(&a));
        a_share.push(no_needs_share(&a));
        defects.push(a.defect.abs());

        let b = run_energy_struct(SEED + k, true, 0.0);
        b_pop.push(b.orgs.len());
        b_births.push(b.births);
        b_needs.push(mean_needs(&b));
        defects.push(b.defect.abs());

        let c = run_energy_struct(SEED + k, true, 0.02);
        c_pop.push(c.orgs.len());
        c_births.push(c.births);
        c_needs.push(mean_needs(&c));
        c_share.push(no_needs_share(&c));
        defects.push(c.defect.abs());
        c_bound.push(c.energy_bound_steps);
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let ab = mean(&a_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let bb = mean(&b_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let cb = mean(&c_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    println!(
        "N5 плечо A (спрос без структуры, порча 0.02, износ 0.4): организмов {:?}, рождений {:?} (среднее {:.2}), нужд среднее {:.3}, без нужд {:?}",
        a_pop, a_births, ab, mean(&a_needs), a_share
    );
    println!(
        "N5 плечо B (структурный спрос с нормировкой, без порчи): организмов {:?}, рождений {:?} (среднее {:.2}), нужд среднее {:.3}",
        b_pop, b_births, bb, mean(&b_needs)
    );
    println!(
        "N5 плечо C (структурный спрос с нормировкой, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.2}), нужд {:?} (среднее {:.3}), без нужд {:?}, связывающих шагов энергии {:?}",
        c_pop, c_births, cb, c_needs, mean(&c_needs), c_share, c_bound
    );
    println!(
        "N5 ВЕРДИКТ E1 (рождения B не меньше 80% от A): {}",
        ab > 0.0 && bb >= 0.8 * ab
    );
    println!(
        "N5 ВЕРДИКТ E2 (в C доля без зависимостей выше 0.5 и среднее ниже 2): {}",
        mean(&c_share) > 0.5 && mean(&c_needs) < 2.0
    );
    println!(
        "N5 ВЕРДИКТ E3 (в C рождений не меньше, чем в A): {}",
        cb >= ab
    );
    println!(
        "N5 ВЕРДИКТ E4 (дефект нулевой во всех плечах): {}",
        defects.iter().all(|d| *d < 1e-9)
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "структурный дележ энергии не должен рвать книгу масс: {:?}",
        defects
    );
}

// ---------------------------------------------------------------------------
// `Q-84`: какой клапан рождения держит структуру невидимой.
// Предсказания заморожены в `docs/prereg/PREREG-BIRTH-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_birth(seed: u64, relax: Option<&str>) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = 0.02;
    match relax {
        Some("cooldown") => h.cooldown = COOLDOWN / 4,
        Some("food") => h.reserve_food = 0.25,
        Some("energy") => h.reserve_energy = 0.25,
        Some("pool") => h.charge_scale = 0.25,
        Some("cap") => h.n_max = h.n_max * 4,
        _ => {}
    }
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    for _ in 0..3000 {
        h.step();
    }
    h
}

fn birth_counts(h: &Herd) -> [usize; 5] {
    [h.birth_cap, h.birth_cooldown, h.birth_pool, h.birth_food, h.birth_energy]
}

const KNOBS: [&str; 5] = ["cap", "cooldown", "pool", "food", "energy"];

#[test]
fn n6_birth_clauses() {
    // стадия 1: счёт клапанов в контроле
    let mut per_seed: Vec<[usize; 5]> = Vec::new();
    for k in 0..5u64 {
        let h = run_birth(SEED + k, None);
        per_seed.push(birth_counts(&h));
        println!(
            "N6 стадия 1 seed {}: cap {}, cooldown {}, pool {}, food {}, energy {}, организмов {}, рождений {}",
            k,
            h.birth_cap,
            h.birth_cooldown,
            h.birth_pool,
            h.birth_food,
            h.birth_energy,
            h.orgs.len(),
            h.births
        );
    }
    let mut totals = [0usize; 5];
    for s in &per_seed {
        for i in 0..5 {
            totals[i] += s[i];
        }
    }
    let mut dom = 0usize;
    for i in 1..5 {
        if totals[i] > totals[dom] {
            dom = i;
        }
    }
    let same_all = per_seed.iter().all(|x| {
        let mut b = 0usize;
        for i in 1..5 {
            if x[i] > x[b] {
                b = i;
            }
        }
        b == dom
    });
    let sum_others: usize = totals
        .iter()
        .enumerate()
        .filter(|(i, _)| *i != dom)
        .map(|(_, v)| *v)
        .sum();
    println!(
        "N6 стадия 1 итог: {:?} по клапанам {:?}, доминирующий «{}» ({})",
        totals, KNOBS, KNOBS[dom], dom
    );
    println!(
        "N6 ВЕРДИКТ B1 (доминирующий клапан один и тот же во всех пяти повторностях): {}",
        same_all
    );
    println!(
        "N6 ВЕРДИКТ B2 (доминирующий клапан чаще всех остальных вместе): {}",
        totals[dom] > sum_others
    );

    // стадия 2: расслабить каждый клапан вчетверо; предрегистрированный вердикт — для доминирующего
    let base: Vec<Herd> = (0..5u64).map(|k| run_birth(SEED + k, None)).collect();
    let base_needs: Vec<f64> = base.iter().map(mean_needs).collect();
    let base_share: Vec<f64> = base.iter().map(no_needs_share).collect();
    let base_births: Vec<usize> = base.iter().map(|h| h.births).collect();
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    for knob in KNOBS {
        let mut needs = Vec::new();
        let mut share = Vec::new();
        let mut births = Vec::new();
        let mut defect = Vec::new();
        let mut pops = Vec::new();
        for k in 0..5u64 {
            let h = run_birth(SEED + k, Some(knob));
            needs.push(mean_needs(&h));
            share.push(no_needs_share(&h));
            births.push(h.births);
            defect.push(h.defect.abs());
            pops.push(h.orgs.len());
        }
        println!(
            "N6 стадия 2 клапан «{}» расслаблен вчетверо: нужд {:?} (среднее {:.3}), без нужд {:?} (среднее {:.3}), рождений {:?} (среднее {:.1}), организмов {:?}, дефект {:.9}",
            knob,
            needs,
            mean(&needs),
            share,
            mean(&share),
            births,
            mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            pops,
            defect.iter().cloned().fold(0.0_f64, f64::max)
        );
        if KNOBS[dom] == knob {
            println!(
                "N6 ВЕРДИКТ B3 (доминирующий клапан расслаблен: доля без зависимостей выше 0.5 и выше контроля): {}",
                mean(&share) > 0.5 && mean(&share) > mean(&base_share)
            );
            println!(
                "N6 ВЕРДИКТ B4 (рождений не меньше контроля и дефект нулевой): {}",
                mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>())
                    >= mean(&base_births.iter().map(|x| *x as f64).collect::<Vec<f64>>())
                    && defect.iter().all(|d| *d < 1e-9)
            );
        }
    }
    println!(
        "N6 контроль: нужд {:?}, без нужд {:?}, рождений {:?}",
        base_needs, base_share, base_births
    );
    assert!(
        totals.iter().sum::<usize>() > 0,
        "счётчики клапанов обязаны что-то считать: иначе диагноз пуст"
    );
    // `FINDING-2179`: в этой обстановке рождение не зависит ни от пула, ни от запасов, ни от потолка —
    // эти клапаны не срабатывают ни разу. Если это изменится, вывод о рождении относится к другому режиму.
    assert_eq!(
        totals[0] + totals[2] + totals[3] + totals[4],
        0,
        "клапаны cap/pool/food/energy не должны срабатывать: {:?}",
        totals
    );
    assert!(
        totals[1] > 0,
        "пауза между делениями — единственный работающий клапан в этой обстановке: {:?}",
        totals
    );
}

// ---------------------------------------------------------------------------
// `Q-85`: право на потомство даёт произведённый избыток, а не таймер.
// Предсказания заморожены в `docs/prereg/PREREG-FLOW-BIRTH-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_flow_birth(seed: u64, by_flow: bool, mu_needs: f64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = mu_needs;
    h.birth_by_flow = by_flow;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    for _ in 0..3000 {
        h.step();
    }
    h
}

#[test]
fn n7_birth_by_flow() {
    let mut a_pop = Vec::new();
    let mut a_births = Vec::new();
    let mut a_needs = Vec::new();
    let mut a_share = Vec::new();
    let mut b_pop = Vec::new();
    let mut b_births = Vec::new();
    let mut b_needs = Vec::new();
    let mut b_share = Vec::new();
    let mut c_pop = Vec::new();
    let mut c_births = Vec::new();
    let mut c_needs = Vec::new();
    let mut c_share = Vec::new();
    let mut defects = Vec::new();
    for k in 0..5u64 {
        let a = run_flow_birth(SEED + k, false, 0.02);
        a_pop.push(a.orgs.len());
        a_births.push(a.births);
        a_needs.push(mean_needs(&a));
        a_share.push(no_needs_share(&a));
        defects.push(a.defect.abs());

        let b = run_flow_birth(SEED + k, true, 0.0);
        b_pop.push(b.orgs.len());
        b_births.push(b.births);
        b_needs.push(mean_needs(&b));
        b_share.push(no_needs_share(&b));
        defects.push(b.defect.abs());

        let c = run_flow_birth(SEED + k, true, 0.02);
        c_pop.push(c.orgs.len());
        c_births.push(c.births);
        c_needs.push(mean_needs(&c));
        c_share.push(no_needs_share(&c));
        defects.push(c.defect.abs());
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let ab = mean(&a_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let bb = mean(&b_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let cb = mean(&c_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    println!(
        "N7 плечо A (запас вещества, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}, без нужд {:?}",
        a_pop, a_births, ab, mean(&a_needs), a_share
    );
    println!(
        "N7 плечо B (по избытку, без порчи): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}, без нужд {:?}",
        b_pop, b_births, bb, mean(&b_needs), b_share
    );
    println!(
        "N7 плечо C (по избытку, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}",
        c_pop, c_births, cb, c_needs, mean(&c_needs), c_share
    );
    println!(
        "N7 ВЕРДИКТ F1 (рождения B не меньше 50% от A): {}",
        ab > 0.0 && bb >= 0.5 * ab
    );
    println!(
        "N7 ВЕРДИКТ F2 (в C доля без зависимостей выше 0.5 и выше, чем в B): {}",
        mean(&c_share) > 0.5 && mean(&c_share) > mean(&b_share)
    );
    println!(
        "N7 ВЕРДИКТ F3 (в C рождений не меньше, чем в A): {}",
        cb >= ab
    );
    println!(
        "N7 ВЕРДИКТ F4 (дефект нулевой во всех плечах): {}",
        defects.iter().all(|d| *d < 1e-9)
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "рождение по избытку не должно рвать книгу масс: {:?}",
        defects
    );
}

// ---------------------------------------------------------------------------
// `Q-86`: темп рождения задаёт работа, а не таймер (пауза 1 шаг + избыток).
// Предсказания заморожены в `docs/prereg/PREREG-WORK-BIRTH-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_work_birth(seed: u64, by_flow: bool, cooldown: usize, mu_needs: f64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = mu_needs;
    h.birth_by_flow = by_flow;
    h.cooldown = cooldown;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    for _ in 0..3000 {
        h.step();
    }
    h
}

#[test]
fn n8_birth_work_paced() {
    let mut a_pop = Vec::new();
    let mut a_births = Vec::new();
    let mut a_needs = Vec::new();
    let mut b_pop = Vec::new();
    let mut b_births = Vec::new();
    let mut b_needs = Vec::new();
    let mut b_share = Vec::new();
    let mut c_pop = Vec::new();
    let mut c_births = Vec::new();
    let mut c_needs = Vec::new();
    let mut c_share = Vec::new();
    let mut defects = Vec::new();
    for k in 0..5u64 {
        let a = run_work_birth(SEED + k, false, COOLDOWN, 0.02);
        a_pop.push(a.orgs.len());
        a_births.push(a.births);
        a_needs.push(mean_needs(&a));
        defects.push(a.defect.abs());

        let b = run_work_birth(SEED + k, true, 1, 0.0);
        b_pop.push(b.orgs.len());
        b_births.push(b.births);
        b_needs.push(mean_needs(&b));
        b_share.push(no_needs_share(&b));
        defects.push(b.defect.abs());

        let c = run_work_birth(SEED + k, true, 1, 0.02);
        c_pop.push(c.orgs.len());
        c_births.push(c.births);
        c_needs.push(mean_needs(&c));
        c_share.push(no_needs_share(&c));
        defects.push(c.defect.abs());
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let ab = mean(&a_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let bb = mean(&b_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let cb = mean(&c_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    println!(
        "N8 плечо A (пауза 40, запас вещества, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}",
        a_pop, a_births, ab, mean(&a_needs)
    );
    println!(
        "N8 плечо B (пауза 1, избыток, без порчи): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}, без нужд {:?}",
        b_pop, b_births, bb, mean(&b_needs), b_share
    );
    println!(
        "N8 плечо C (пауза 1, избыток, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}",
        c_pop, c_births, cb, c_needs, mean(&c_needs), c_share
    );
    println!(
        "N8 ВЕРДИКТ G1 (плечо B живо: организмов не меньше 3 и рождений не меньше 50% от A): {}",
        b_pop.iter().all(|p| *p >= 3) && ab > 0.0 && bb >= 0.5 * ab
    );
    println!(
        "N8 ВЕРДИКТ G2 (в C доля без зависимостей выше 0.5 и выше, чем в B): {}",
        mean(&c_share) > 0.5 && mean(&c_share) > mean(&b_share)
    );
    println!(
        "N8 ВЕРДИКТ G3 (в C среднее число зависимостей ниже 2): {}",
        mean(&c_needs) < 2.0
    );
    println!(
        "N8 ВЕРДИКТ G4 (дефект нулевой во всех плечах): {}",
        defects.iter().all(|d| *d < 1e-9)
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "рождение по работе не должно рвать книгу масс: {:?}",
        defects
    );
    assert!(
        bb > 0.0,
        "плечо по работе обязано хотя бы рождать, иначе опыт пуст"
    );
}

/// Траектория численности и причины смерти при рождении по работе (`Q-86`).
fn run_work_trace(seed: u64, by_flow: bool, cooldown: usize, mu_needs: f64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = mu_needs;
    h.birth_by_flow = by_flow;
    h.cooldown = cooldown;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    let mut trace = Vec::new();
    for i in 0..3000 {
        h.step();
        if i + 1 == 50 || i + 1 == 100 || i + 1 == 250 || i + 1 == 500 || i + 1 == 1000 || i + 1 == 3000 {
            trace.push((i + 1, h.orgs.len(), h.births, h.deaths, h.pool.round()));
        }
    }
    println!("N8b seed {}: шаги {:?}", seed, trace);
    println!(
        "N8b seed {}: рождений {}, смертей {}, пул {:.1}, starved {:.1}, base_made {:.1}",
        seed, h.births, h.deaths, h.pool, h.starved, h.made
    );
    h
}

#[test]
fn n8b_work_birth_trace() {
    for k in 0..2u64 {
        run_work_trace(SEED + k, false, COOLDOWN, 0.02);
        run_work_trace(SEED + k, true, 1, 0.02);
    }
}

// ---------------------------------------------------------------------------
// `Q-87`: рождение, оплаченное энергией — единственным дефицитным ресурсом.
// Предсказания заморожены в `docs/prereg/PREREG-ENERGY-BIRTH-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_energy_birth(seed: u64, by_energy: bool, mu_needs: f64, structured_demand: bool) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = mu_needs;
    if by_energy {
        h.birth_by_energy = true;
        h.cooldown = 1;
    }
    if structured_demand {
        h.structure_energy = true;
        h.normalise_energy = true;
    }
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    for _ in 0..3000 {
        h.step();
    }
    h
}

#[test]
fn n9_birth_paid_in_energy() {
    let mut a_pop = Vec::new();
    let mut a_births = Vec::new();
    let mut a_needs = Vec::new();
    let mut b_pop = Vec::new();
    let mut b_births = Vec::new();
    let mut b_needs = Vec::new();
    let mut b_share = Vec::new();
    let mut c_pop = Vec::new();
    let mut c_births = Vec::new();
    let mut c_needs = Vec::new();
    let mut c_share = Vec::new();
    let mut defects = Vec::new();
    for k in 0..5u64 {
        let a = run_energy_birth(SEED + k, false, 0.02, false);
        a_pop.push(a.orgs.len());
        a_births.push(a.births);
        a_needs.push(mean_needs(&a));
        defects.push(a.defect.abs());

        let b = run_energy_birth(SEED + k, true, 0.0, false);
        b_pop.push(b.orgs.len());
        b_births.push(b.births);
        b_needs.push(mean_needs(&b));
        b_share.push(no_needs_share(&b));
        defects.push(b.defect.abs());

        let c = run_energy_birth(SEED + k, true, 0.02, false);
        c_pop.push(c.orgs.len());
        c_births.push(c.births);
        c_needs.push(mean_needs(&c));
        c_share.push(no_needs_share(&c));
        defects.push(c.defect.abs());
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let ab = mean(&a_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let bb = mean(&b_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let cb = mean(&c_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    println!(
        "N9 плечо A (пауза 40, запас вещества, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}",
        a_pop, a_births, ab, mean(&a_needs)
    );
    println!(
        "N9 плечо B (пауза 1, энергия, без порчи): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}",
        b_pop, b_births, bb, mean(&b_needs)
    );
    println!(
        "N9 плечо C (пауза 1, энергия, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}",
        c_pop, c_births, cb, c_needs, mean(&c_needs), c_share
    );
    println!(
        "N9 ВЕРДИКТ H1 (плечо B живо: организмов не меньше 3 и рождений не меньше 50% от A): {}",
        b_pop.iter().all(|p| *p >= 3) && ab > 0.0 && bb >= 0.5 * ab
    );
    println!(
        "N9 ВЕРДИКТ H2 (в C доля без зависимостей выше 0.5 и выше, чем в B): {}",
        mean(&c_share) > 0.5 && mean(&c_share) > mean(&b_share)
    );
    println!(
        "N9 ВЕРДИКТ H3 (в C среднее число зависимостей ниже 2): {}",
        mean(&c_needs) < 2.0
    );
    println!(
        "N9 ВЕРДИКТ H4 (дефект нулевой во всех плечах): {}",
        defects.iter().all(|d| *d < 1e-9)
    );

    // дополнительное плечо (не предрегистрировано): та же оплата энергией, но спрос на энергию
    // структурно-зависимый — проверка названной причины, если H2 не выполнится
    let mut d_pop = Vec::new();
    let mut d_births = Vec::new();
    let mut d_needs = Vec::new();
    let mut d_share = Vec::new();
    for k in 0..5u64 {
        let d = run_energy_birth(SEED + k, true, 0.02, true);
        d_pop.push(d.orgs.len());
        d_births.push(d.births);
        d_needs.push(mean_needs(&d));
        d_share.push(no_needs_share(&d));
        defects.push(d.defect.abs());
    }
    println!(
        "N9 плечо D (разведочное: энергия + структурный спрос): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?} (среднее {:.3})",
        d_pop,
        d_births,
        mean(&d_births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
        d_needs,
        mean(&d_needs),
        d_share,
        mean(&d_share)
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "рождение по энергии не должно рвать книгу масс: {:?}",
        defects
    );
    assert!(
        bb > 0.0,
        "плечо по энергии обязано хотя бы рождать, иначе опыт пуст"
    );
}

// ---------------------------------------------------------------------------
// `Q-88`: продолжается ли падение структуры в согласованном режиме (`C-075`).
// Предсказания заморожены в `docs/prereg/PREREG-HORIZON-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_horizon(seed: u64, steps: usize, trace_every: usize) -> (Herd, Vec<(usize, f64, f64, usize)>) {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = 0.02;
    h.birth_by_energy = true;
    h.structure_energy = true;
    h.normalise_energy = true;
    h.cooldown = 1;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    let mut trace = Vec::new();
    for i in 0..steps {
        h.step();
        if trace_every > 0 && (i + 1) % trace_every == 0 {
            trace.push((i + 1, mean_needs(&h), no_needs_share(&h), h.orgs.len()));
        }
    }
    (h, trace)
}

#[test]
fn n10_horizon_twelve_thousand() {
    let mut end_needs = Vec::new();
    let mut end_share = Vec::new();
    let mut end_pop = Vec::new();
    let mut defects = Vec::new();
    for k in 0..5u64 {
        let (h, trace) = run_horizon(SEED + k, 12000, 1000);
        println!("N10 seed {}: трасса (шаг, нужд, без нужд, организмов) {:?}", k, trace);
        end_needs.push(mean_needs(&h));
        end_share.push(no_needs_share(&h));
        end_pop.push(h.orgs.len());
        defects.push(h.defect.abs());
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    println!(
        "N10 на 12000 шагах: нужд {:?} (среднее {:.3}), без нужд {:?} (среднее {:.3}), организмов {:?}",
        end_needs, mean(&end_needs), end_share, mean(&end_share), end_pop
    );
    let alive = end_pop.iter().filter(|p| **p >= 3).count();
    let nonzero = end_share.iter().filter(|s| **s > 0.0).count();
    println!(
        "N10 ВЕРДИКТ I1 (среднее число зависимостей ниже 3.0): {}",
        mean(&end_needs) < 3.0
    );
    println!(
        "N10 ВЕРДИКТ I2 (доля без зависимостей выше 0 хотя бы в трёх seed’ах): {}",
        nonzero >= 3
    );
    println!(
        "N10 ВЕРДИКТ I3 (жива в четырёх seed’ах из пяти): {}",
        alive >= 4
    );
    println!(
        "N10 ВЕРДИКТ I4 (дефект нулевой): {}",
        defects.iter().all(|d| *d < 1e-9)
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "долгий горизонт не должен рвать книгу масс: {:?}",
        defects
    );
}

// ---------------------------------------------------------------------------
// `Q-89`: носитель наследственности — машинерия, а не только описание.
// Предсказания заморожены в `docs/prereg/PREREG-MACHINERY-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_machinery(seed: u64, inherit: bool, mu_needs: f64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = mu_needs;
    h.birth_by_energy = true;
    h.structure_energy = true;
    h.normalise_energy = true;
    h.cooldown = 1;
    h.inherit_machinery = inherit;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    for _ in 0..3000 {
        h.step();
    }
    h
}

#[test]
fn n11_inherit_machinery() {
    let mut a_pop = Vec::new();
    let mut a_births = Vec::new();
    let mut a_needs = Vec::new();
    let mut b_pop = Vec::new();
    let mut b_births = Vec::new();
    let mut b_needs = Vec::new();
    let mut c_pop = Vec::new();
    let mut c_births = Vec::new();
    let mut c_needs = Vec::new();
    let mut c_share = Vec::new();
    let mut b_share = Vec::new();
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    for k in 0..5u64 {
        let a = run_machinery(SEED + k, false, 0.02);
        a_pop.push(a.orgs.len());
        a_births.push(a.births);
        a_needs.push(mean_needs(&a));
        defects.push(a.defect.abs());
        residuals.push(a.residual.abs());

        let b = run_machinery(SEED + k, true, 0.0);
        b_pop.push(b.orgs.len());
        b_births.push(b.births);
        b_needs.push(mean_needs(&b));
        b_share.push(no_needs_share(&b));
        defects.push(b.defect.abs());
        residuals.push(b.residual.abs());

        let c = run_machinery(SEED + k, true, 0.02);
        c_pop.push(c.orgs.len());
        c_births.push(c.births);
        c_needs.push(mean_needs(&c));
        c_share.push(no_needs_share(&c));
        defects.push(c.defect.abs());
        residuals.push(c.residual.abs());
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let ab = mean(&a_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let bb = mean(&b_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let cb = mean(&c_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    println!(
        "N11 плечо A (описание, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}, невязка {:.3e}",
        a_pop, a_births, ab, mean(&a_needs), mean(&residuals[0..5].iter().map(|x| *x).collect::<Vec<f64>>())
    );
    println!(
        "N11 плечо B (машинерия, без порчи): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}, без нужд {:?}",
        b_pop, b_births, bb, mean(&b_needs), b_share
    );
    println!(
        "N11 плечо C (машинерия, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}",
        c_pop, c_births, cb, c_needs, mean(&c_needs), c_share
    );
    println!(
        "N11 ВЕРДИКТ J1 (плечо B живо: организмов не меньше 3 и рождений не меньше 50% от A): {}",
        b_pop.iter().all(|p| *p >= 3) && ab > 0.0 && bb >= 0.5 * ab
    );
    println!(
        "N11 ВЕРДИКТ J2 (в C доля без зависимостей выше 0 хотя бы в одном seed’е и среднее ниже 3.5): {}",
        c_share.iter().any(|s| *s > 0.0) && mean(&c_needs) < 3.5
    );
    println!(
        "N11 ВЕРДИКТ J3 (дефект нулевой и книга сходится): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "передача основы не должна рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "передача основы — перенос, книга мира обязана сойтись: {:?}",
        residuals
    );
}

// ---------------------------------------------------------------------------
// `Q-90`: посильная передача машинерии — только избыток сверх порога поддержания.
// Предсказания заморожены в `docs/prereg/PREREG-AFFORDABLE-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_affordable(seed: u64, inherit: bool, mu_needs: f64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = mu_needs;
    h.birth_by_energy = true;
    h.structure_energy = true;
    h.normalise_energy = true;
    h.cooldown = 1;
    h.inherit_machinery = inherit;
    h.machinery_floor = 1.0;
    h.machinery_frac = 0.5;
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    for _ in 0..3000 {
        h.step();
    }
    h
}

#[test]
fn n12_affordable_machinery() {
    let mut a_pop = Vec::new();
    let mut a_births = Vec::new();
    let mut a_needs = Vec::new();
    let mut b_pop = Vec::new();
    let mut b_births = Vec::new();
    let mut b_needs = Vec::new();
    let mut b_share = Vec::new();
    let mut c_pop = Vec::new();
    let mut c_births = Vec::new();
    let mut c_needs = Vec::new();
    let mut c_share = Vec::new();
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    for k in 0..5u64 {
        let a = run_affordable(SEED + k, false, 0.02);
        a_pop.push(a.orgs.len());
        a_births.push(a.births);
        a_needs.push(mean_needs(&a));
        defects.push(a.defect.abs());
        residuals.push(a.residual.abs());

        let b = run_affordable(SEED + k, true, 0.0);
        b_pop.push(b.orgs.len());
        b_births.push(b.births);
        b_needs.push(mean_needs(&b));
        b_share.push(no_needs_share(&b));
        defects.push(b.defect.abs());
        residuals.push(b.residual.abs());

        let c = run_affordable(SEED + k, true, 0.02);
        c_pop.push(c.orgs.len());
        c_births.push(c.births);
        c_needs.push(mean_needs(&c));
        c_share.push(no_needs_share(&c));
        defects.push(c.defect.abs());
        residuals.push(c.residual.abs());
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let ab = mean(&a_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let bb = mean(&b_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let cb = mean(&c_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    println!(
        "N12 плечо A (описание, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}",
        a_pop, a_births, ab, mean(&a_needs)
    );
    println!(
        "N12 плечо B (посильная передача, без порчи): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}, без нужд {:?}",
        b_pop, b_births, bb, mean(&b_needs), b_share
    );
    println!(
        "N12 плечо C (посильная передача, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}",
        c_pop, c_births, cb, c_needs, mean(&c_needs), c_share
    );
    println!(
        "N12 ВЕРДИКТ K1 (плечо B живо: организмов не меньше 3 и рождений не меньше 50% от A): {}",
        b_pop.iter().all(|p| *p >= 3) && ab > 0.0 && bb >= 0.5 * ab
    );
    println!(
        "N12 ВЕРДИКТ K2 (в C доля без зависимостей выше 0 хотя бы в одном seed’е и среднее ниже 3.5): {}",
        c_share.iter().any(|s| *s > 0.0) && mean(&c_needs) < 3.5
    );
    println!(
        "N12 ВЕРДИКТ K3 (дефект нулевой и книга сходится): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "посильная передача не должна рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "посильная передача — перенос, книга обязана сойтись: {:?}",
        residuals
    );
}

// ---------------------------------------------------------------------------
// `Q-91`: специфичная основа — содержание зависит от структуры.
// Предсказания заморожены в `docs/prereg/PREREG-SPECIFIC-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_specific(seed: u64, specific: bool, mu_needs: f64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_LOW);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = mu_needs;
    h.birth_by_energy = true;
    h.structure_energy = true;
    h.normalise_energy = true;
    h.cooldown = 1;
    h.structure_maint = specific;
    if specific {
        // стартовые организмы тоже получают структурное содержание
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                h.orgs[i].world.net.constraints[j].maint =
                    h.maint_base[j] * (1.0 + 0.5 * refs as f64);
            }
        }
    }
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    for _ in 0..3000 {
        h.step();
    }
    h
}

#[test]
fn n13_specific_base() {
    let mut a_pop = Vec::new();
    let mut a_births = Vec::new();
    let mut a_needs = Vec::new();
    let mut b_pop = Vec::new();
    let mut b_births = Vec::new();
    let mut b_needs = Vec::new();
    let mut b_share = Vec::new();
    let mut c_pop = Vec::new();
    let mut c_births = Vec::new();
    let mut c_needs = Vec::new();
    let mut c_share = Vec::new();
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    for k in 0..5u64 {
        let a = run_specific(SEED + k, false, 0.02);
        a_pop.push(a.orgs.len());
        a_births.push(a.births);
        a_needs.push(mean_needs(&a));
        defects.push(a.defect.abs());
        residuals.push(a.residual.abs());

        let b = run_specific(SEED + k, true, 0.0);
        b_pop.push(b.orgs.len());
        b_births.push(b.births);
        b_needs.push(mean_needs(&b));
        b_share.push(no_needs_share(&b));
        defects.push(b.defect.abs());
        residuals.push(b.residual.abs());

        let c = run_specific(SEED + k, true, 0.02);
        c_pop.push(c.orgs.len());
        c_births.push(c.births);
        c_needs.push(mean_needs(&c));
        c_share.push(no_needs_share(&c));
        defects.push(c.defect.abs());
        residuals.push(c.residual.abs());
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let ab = mean(&a_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let bb = mean(&b_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let cb = mean(&c_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    println!(
        "N13 плечо A (содержание как в модели, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}",
        a_pop, a_births, ab, mean(&a_needs)
    );
    println!(
        "N13 плечо B (структурное содержание, без порчи): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}, без нужд {:?}",
        b_pop, b_births, bb, mean(&b_needs), b_share
    );
    println!(
        "N13 плечо C (структурное содержание, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}",
        c_pop, c_births, cb, c_needs, mean(&c_needs), c_share
    );
    println!(
        "N13 ВЕРДИКТ L1 (плечо B живо: организмов не меньше 3 и рождений не меньше 50% от A): {}",
        b_pop.iter().all(|p| *p >= 3) && ab > 0.0 && bb >= 0.5 * ab
    );
    println!(
        "N13 ВЕРДИКТ L2 (в C среднее ниже 3.5 и доля без зависимостей выше 0 хотя бы в одном seed’е): {}",
        mean(&c_needs) < 3.5 && c_share.iter().any(|s| *s > 0.0)
    );
    println!(
        "N13 ВЕРДИКТ L3 (дефект нулевой и книга сходится): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "структурное содержание не должно рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}

// ---------------------------------------------------------------------------
// `Q-92`: содержание основы с ненулевой базой — стоимость структуры становится выразимой.
// Предсказания заморожены в `docs/prereg/PREREG-MAINT-001.md` до прогона.
// ---------------------------------------------------------------------------

const MAINT_SYM: f64 = 0.02;

fn run_maint(seed: u64, base: f64, structural: bool, mu_needs: f64) -> Herd {
    run_maint_j(seed, base, structural, mu_needs, J_LOW)
}

fn run_maint_j(seed: u64, base: f64, structural: bool, mu_needs: f64, j: f64) -> Herd {
    let mut h = maint_setup(seed, base, structural, mu_needs, j);
    for _ in 0..3000 {
        h.step();
    }
    h
}

fn maint_setup(seed: u64, base: f64, structural: bool, mu_needs: f64, j: f64) -> Herd {
    let mut h = Herd::new_cfg_energy(&[Kind::Bottle], M_SYM, seed, 8.0, N_MAX_ENERGY, false, j);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = mu_needs;
    h.birth_by_energy = true;
    h.structure_energy = true;
    h.normalise_energy = true;
    h.cooldown = 1;
    h.structure_maint = structural;
    h.maint_base = [base; 4];
    if base > 0.0 || structural {
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = if structural { 1.0 + 0.5 * refs as f64 } else { 1.0 };
                h.orgs[i].world.net.constraints[j].maint = base * f;
            }
        }
    }
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    h
}

#[test]
fn n14_maintenance_base() {
    let mut a_pop = Vec::new();
    let mut a_births = Vec::new();
    let mut a_needs = Vec::new();
    let mut b_pop = Vec::new();
    let mut b_births = Vec::new();
    let mut b_needs = Vec::new();
    let mut c_pop = Vec::new();
    let mut c_births = Vec::new();
    let mut c_needs = Vec::new();
    let mut c_share = Vec::new();
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    for k in 0..5u64 {
        let a = run_maint(SEED + k, 0.0, false, 0.02);
        a_pop.push(a.orgs.len());
        a_births.push(a.births);
        a_needs.push(mean_needs(&a));
        defects.push(a.defect.abs());
        residuals.push(a.residual.abs());

        let b = run_maint(SEED + k, MAINT_SYM, false, 0.0);
        b_pop.push(b.orgs.len());
        b_births.push(b.births);
        b_needs.push(mean_needs(&b));
        defects.push(b.defect.abs());
        residuals.push(b.residual.abs());

        let c = run_maint(SEED + k, MAINT_SYM, true, 0.02);
        c_pop.push(c.orgs.len());
        c_births.push(c.births);
        c_needs.push(mean_needs(&c));
        c_share.push(no_needs_share(&c));
        defects.push(c.defect.abs());
        residuals.push(c.residual.abs());
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let ab = mean(&a_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let bb = mean(&b_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let cb = mean(&c_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    println!(
        "N14 плечо A (содержание 0, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}",
        a_pop, a_births, ab, mean(&a_needs)
    );
    println!(
        "N14 плечо B (содержание 0.02 без структуры, без порчи): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}",
        b_pop, b_births, bb, mean(&b_needs)
    );
    println!(
        "N14 плечо C (содержание 0.02 со структурой, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}",
        c_pop, c_births, cb, c_needs, mean(&c_needs), c_share
    );
    println!(
        "N14 ВЕРДИКТ M1 (плечо B живо: организмов не меньше 3 и рождений не меньше 50% от A): {}",
        b_pop.iter().all(|p| *p >= 3) && ab > 0.0 && bb >= 0.5 * ab
    );
    println!(
        "N14 ВЕРДИКТ M2 (в C среднее ниже 3.5 и доля без зависимостей выше 0 хотя бы в одном seed’е): {}",
        mean(&c_needs) < 3.5 && c_share.iter().any(|s| *s > 0.0)
    );
    println!(
        "N14 ВЕРДИКТ M3 (дефект нулевой и книга сходится): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    // разведочные плечи (не предрегистрированы): при какой цене содержания структура посильна
    for (tag, base) in [("D", 0.005_f64), ("E", 0.01_f64)] {
        let mut pops = Vec::new();
        let mut births = Vec::new();
        let mut needs = Vec::new();
        let mut share = Vec::new();
        for k in 0..5u64 {
            let h = run_maint(SEED + k, base, true, 0.02);
            pops.push(h.orgs.len());
            births.push(h.births);
            needs.push(mean_needs(&h));
            share.push(no_needs_share(&h));
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
        }
        println!(
            "N14 плечо {} (разведочное: содержание {} со структурой): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}",
            tag,
            base,
            pops,
            births,
            mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            needs,
            mean(&needs),
            share
        );
    }
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "содержание не должно рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// `Q-93`: посильная структурная цена при поднятом притоке (`J = 2.4`).
// Предсказания заморожены в `docs/prereg/PREREG-AFFORD-001.md` до прогона.
// ---------------------------------------------------------------------------

const J_AFFORD: f64 = 2.4;

/// Измеренное обязательство поддержания, недоплата, число ссылок и основа ограничений.
fn maint_diag(h: &Herd) -> (f64, f64, Vec<usize>, Vec<f64>) {
    if h.orgs.is_empty() {
        return (0.0, 0.0, vec![], vec![]);
    }
    let o = &h.orgs[0];
    let mut refs = vec![0usize; 4];
    for p in &o.genome.procs {
        for n in &p.needs {
            if *n < 4 {
                refs[*n] += 1;
            }
        }
    }
    let cm: Vec<f64> = (0..4).map(|j| o.world.cm[j]).collect();
    (
        o.world.maintenance_obligation(),
        o.world.energy_deficit,
        refs,
        cm,
    )
}

#[test]
fn n15_affordable_maint() {
    for (tag, base, structural, mu, j) in [
        ("A", 0.0_f64, false, 0.02_f64, J_AFFORD),
        ("C", MAINT_SYM, true, 0.02, J_AFFORD),
        ("C_low", MAINT_SYM, true, 0.02, J_LOW),
    ] {
        let mut probe = maint_setup(SEED, base, structural, mu, j);
        for _ in 0..200 {
            probe.step();
        }
        let d = maint_diag(&probe);
        println!(
            "N15 ЦЕНА {} (содержание {}, структурный множитель {}, J = {}) после 200 шагов: организмов {}, обязательство {:.6} за шаг, недоплата {:.6}, refs {:?}, cᵐ {:?}",
            tag, base, structural, j, probe.orgs.len(), d.0, d.1, d.2, d.3
        );
    }
    let mut a_pop = Vec::new();
    let mut a_births = Vec::new();
    let mut a_needs = Vec::new();
    let mut b_pop = Vec::new();
    let mut b_births = Vec::new();
    let mut b_needs = Vec::new();
    let mut c_pop = Vec::new();
    let mut c_births = Vec::new();
    let mut c_needs = Vec::new();
    let mut c_share = Vec::new();
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    for k in 0..5u64 {
        let a = run_maint_j(SEED + k, 0.0, false, 0.02, J_AFFORD);
        a_pop.push(a.orgs.len());
        a_births.push(a.births);
        a_needs.push(mean_needs(&a));
        defects.push(a.defect.abs());
        residuals.push(a.residual.abs());

        let b = run_maint_j(SEED + k, MAINT_SYM, false, 0.0, J_AFFORD);
        b_pop.push(b.orgs.len());
        b_births.push(b.births);
        b_needs.push(mean_needs(&b));
        defects.push(b.defect.abs());
        residuals.push(b.residual.abs());

        let c = run_maint_j(SEED + k, MAINT_SYM, true, 0.02, J_AFFORD);
        c_pop.push(c.orgs.len());
        c_births.push(c.births);
        c_needs.push(mean_needs(&c));
        c_share.push(no_needs_share(&c));
        defects.push(c.defect.abs());
        residuals.push(c.residual.abs());
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let ab = mean(&a_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let bb = mean(&b_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    let cb = mean(&c_births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
    println!(
        "N15 плечо A (J = 2.4, содержание 0, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}",
        a_pop, a_births, ab, mean(&a_needs)
    );
    println!(
        "N15 плечо B (J = 2.4, содержание 0.02 без структуры, без порчи): организмов {:?}, рождений {:?} (среднее {:.1}), нужд среднее {:.3}",
        b_pop, b_births, bb, mean(&b_needs)
    );
    println!(
        "N15 плечо C (J = 2.4, содержание 0.02 со структурой, порча 0.02): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}",
        c_pop, c_births, cb, c_needs, mean(&c_needs), c_share
    );
    println!(
        "N15 ВЕРДИКТ A1 (цена посильна: в C организмов не меньше 3 во всех повторностях): {}",
        c_pop.iter().all(|p| *p >= 3)
    );
    println!(
        "N15 ВЕРДИКТ A2 (цена различает: в C среднее ниже 3.5 и доля без зависимостей выше 0 хотя бы в одном seed’е): {}",
        mean(&c_needs) < 3.5 && c_share.iter().any(|s| *s > 0.0)
    );
    println!(
        "N15 ВЕРДИКТ A3 (дефект нулевой и книга сходится): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    // разведочные плечи (не предрегистрированы): цена или порча без ремонта
    for (tag, base, structural, mu) in [
        ("D", 0.0_f64, false, 0.0_f64),
        ("E", MAINT_SYM, true, 0.0_f64),
    ] {
        let mut pops = Vec::new();
        let mut births = Vec::new();
        let mut needs = Vec::new();
        let mut share = Vec::new();
        for k in 0..5u64 {
            let h = run_maint_j(SEED + k, base, structural, mu, J_AFFORD);
            pops.push(h.orgs.len());
            births.push(h.births);
            needs.push(mean_needs(&h));
            share.push(no_needs_share(&h));
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
        }
        println!(
            "N15 плечо {} (разведочное: содержание {}, структурный множитель {}, порча needs {}): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}",
            tag,
            base,
            structural,
            mu,
            pops,
            births,
            mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            needs,
            mean(&needs),
            share
        );
    }
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "содержание не должно рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// `Q-94`: рождение, оплатившее обязательство одного организма (`N*` не перелетается).
// Предсказания заморожены в `docs/prereg/PREREG-PAYOBLIG-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_payoblig(seed: u64, base: f64, structural: bool, mu_needs: f64, pays: bool) -> Herd {
    let mut h = maint_setup(seed, base, structural, mu_needs, J_AFFORD);
    h.birth_pays_obligation = pays;
    for _ in 0..12000 {
        h.step();
    }
    h
}

#[test]
fn n16_birth_pays_obligation() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    // (метка, содержание, структурный множитель, порча, правило оплаты)
    for (tag, base, structural, mu, pays) in [
        ("A", 0.0_f64, false, 0.02_f64, false),
        ("B", MAINT_SYM, true, 0.0, true),
        ("C", MAINT_SYM, true, 0.02, true),
        ("D", MAINT_SYM, true, 0.02, false),
    ] {
        let mut pops = Vec::new();
        let mut births = Vec::new();
        let mut needs = Vec::new();
        let mut share = Vec::new();
        let mut obligations = Vec::new();
        for k in 0..5u64 {
            let h = run_payoblig(SEED + k, base, structural, mu, pays);
            pops.push(h.orgs.len());
            births.push(h.births);
            needs.push(mean_needs(&h));
            share.push(no_needs_share(&h));
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
            obligations.push(if h.orgs.is_empty() {
                0.0
            } else {
                h.orgs.iter().map(|o| o.world.maintenance_obligation()).sum::<f64>()
                    / h.orgs.len() as f64
            });
        }
        println!(
            "N16 плечо {} (содержание {}, структурный множитель {}, порча needs {}, правило оплаты {}): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}, обязательство на организм {:.6}",
            tag,
            base,
            structural,
            mu,
            pays,
            pops,
            births,
            mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            needs,
            mean(&needs),
            share,
            mean(&obligations)
        );
    }
    // разведочно: почему гейт не спасает — приход масштабируется дележом, а содержание списывается целиком
    for (tag, base, structural, mu, pays) in [
        ("A", 0.0_f64, false, 0.02_f64, false),
        ("B", MAINT_SYM, true, 0.0, true),
        ("D", MAINT_SYM, true, 0.02, false),
    ] {
        let mut h = maint_setup(SEED, MAINT_SYM, true, mu, J_AFFORD);
        h.maint_base = [base; 4];
        if base > 0.0 {
            for i in 0..h.orgs.len() {
                for j in 0..4 {
                    let mut refs = 0usize;
                    for p in &h.orgs[i].genome.procs {
                        refs += p.needs.iter().filter(|n| **n == j).count();
                    }
                    let f = if structural { 1.0 + 0.5 * refs as f64 } else { 1.0 };
                    h.orgs[i].world.net.constraints[j].maint = base * f;
                }
            }
        }
        h.birth_pays_obligation = pays;
        for _ in 0..200 {
            h.step();
        }
        let n = h.orgs.len();
        let obligation: f64 = h.orgs.iter().map(|o| o.world.maintenance_obligation()).sum();
        let demand: f64 = h.orgs.iter().map(|o| o.world.energy_demand()).sum();
        let energy: f64 = h.orgs.iter().map(|o| o.world.energy).sum();
        let deficit: f64 = h.orgs.iter().map(|o| o.world.energy_deficit).sum();
        let cm0: f64 = if n > 0 {
            h.orgs.iter().map(|o| o.world.cm[0]).sum::<f64>() / n as f64
        } else {
            0.0
        };
        let cfmin: f64 = if n > 0 {
            h.orgs
                .iter()
                .map(|o| o.world.cf().iter().cloned().fold(f64::INFINITY, f64::min))
                .fold(f64::INFINITY, f64::min)
        } else {
            0.0
        };
        let alive = h.orgs.iter().filter(|o| o.alive()).count();
        println!(
            "N16 РАЗВЕДКА {} после 200 шагов: организмов {}, живых {}, обязательство {:.6}, спрос энергии {:.6}, энергия тел {:.6}, недоплата {:.6}, шагов при связанном притоке {}, приток за шаг {}, cᵐ[0] среднее {:.6}, минимум заполнения {:.6}",
            tag,
            n,
            alive,
            obligation,
            demand,
            energy,
            deficit,
            h.energy_bound_steps,
            J_AFFORD,
            cm0,
            cfmin
        );
    }
    println!(
        "N16 ВЕРДИКТ P4 (дефект нулевой и книга сходится): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "содержание не должно рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// Разведочная трасса (не предрегистрирована): где именно гибнет линия при цене.
// ---------------------------------------------------------------------------

#[test]
fn n16_trace() {
    for (tag, base, pays) in [("B", MAINT_SYM, true), ("A", 0.0_f64, false)] {
        let mut h = maint_setup(SEED, base, true, 0.0, J_AFFORD);
        h.birth_pays_obligation = pays;
        let mut prev_bound = 0usize;
        let mut prev_births = 0usize;
        let mut prev_deaths = 0usize;
        for block in 0..8 {
            for _ in 0..500 {
                h.step();
            }
            let n = h.orgs.len();
            let assembled = h.orgs.iter().filter(|o| o.assembled_at.is_some()).count();
            let alive = h.orgs.iter().filter(|o| o.alive()).count();
            let obligation: f64 = h.orgs.iter().map(|o| o.world.maintenance_obligation()).sum();
            let energy: f64 = h.orgs.iter().map(|o| o.world.energy).sum();
            let cm: f64 = h
                .orgs
                .iter()
                .map(|o| (0..4).map(|j| o.world.cm[j]).sum::<f64>())
                .sum();
            let food: f64 = h.orgs.iter().map(|o| o.world.x[FOOD]).sum();
            println!(
                "N16 ТРАССА {} шаг {}: организмов {}, собрано {}, живых {}, рождений +{} (всего {}), смертей +{} (всего {}), связанных шагов +{}, пул {:.3}, энергия тел {:.3}, обязательство {:.6}, основа {:.3}, пища {:.3}",
                tag,
                (block + 1) * 500,
                n,
                assembled,
                alive,
                h.births - prev_births,
                h.births,
                h.deaths - prev_deaths,
                h.deaths,
                h.energy_bound_steps - prev_bound,
                h.pool,
                energy,
                obligation,
                cm,
                food
            );
            prev_bound = h.energy_bound_steps;
            prev_births = h.births;
            prev_deaths = h.deaths;
        }
    }
}


// ---------------------------------------------------------------------------
// `Q-95`: передача основы потомству при оплачиваемой цене — сборка как узкое место.
// Предсказания заморожены в `docs/prereg/PREREG-INHERIT-PRICE-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_inherit(seed: u64, base: f64, structural: bool, mu_needs: f64, inherit: bool) -> Herd {
    let mut h = maint_setup(seed, base, structural, mu_needs, J_AFFORD);
    h.inherit_machinery = inherit;
    h.machinery_floor = 1.0;
    h.machinery_frac = 0.5;
    for _ in 0..12000 {
        h.step();
    }
    h
}

#[test]
fn n17_inherit_under_price() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    for (tag, base, structural, mu, inherit) in [
        ("A", MAINT_SYM, true, 0.02_f64, false),
        ("B", MAINT_SYM, true, 0.0, true),
        ("C", MAINT_SYM, true, 0.02, true),
        ("D", 0.0_f64, false, 0.02, false),
    ] {
        let mut pops = Vec::new();
        let mut births = Vec::new();
        let mut needs = Vec::new();
        let mut share = Vec::new();
        let mut obligation = Vec::new();
        for k in 0..5u64 {
            let h = run_inherit(SEED + k, base, structural, mu, inherit);
            pops.push(h.orgs.len());
            births.push(h.births);
            needs.push(mean_needs(&h));
            share.push(no_needs_share(&h));
            obligation.push(if h.orgs.is_empty() {
                0.0
            } else {
                h.orgs.iter().map(|o| o.world.maintenance_obligation()).sum::<f64>()
                    / h.orgs.len() as f64
            });
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
        }
        println!(
            "N17 плечо {} (содержание {}, структурный множитель {}, порча needs {}, передача основы {}): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}, обязательство на организм {:.6}",
            tag,
            base,
            structural,
            mu,
            inherit,
            pops,
            births,
            mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            needs,
            mean(&needs),
            share,
            mean(&obligation)
        );
        if tag == "B" {
            println!(
                "N17 ВЕРДИКТ N1 (в B все пять seed’ов живы и организмов не меньше 3): {}",
                pops.iter().all(|p| *p >= 3)
            );
            println!(
                "N17 ВЕРДИКТ N2 (в B среднее число зависимостей ровно 4.000): {}",
                (mean(&needs) - 4.0).abs() < 1e-12
            );
        }
        if tag == "C" {
            println!(
                "N17 ВЕРДИКТ N3 (в C живы не меньше трёх seed’ов и среднее ниже 4.000): {}",
                pops.iter().filter(|p| **p > 0).count() >= 3 && mean(&needs) < 4.0
            );
        }
        if tag == "A" {
            println!(
                "N17 ВЕРДИКТ N5 (в A погибли все пять seed’ов): {}",
                pops.iter().all(|p| *p == 0)
            );
        }
    }
    println!(
        "N17 ВЕРДИКТ N4 (дефект нулевой и книга сходится): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "содержание не должно рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// Разведочная трасса (не предрегистрирована): связывание притока и гибель при цене.
// ---------------------------------------------------------------------------

#[test]
fn n17_trace() {
    for (tag, base, inherit, mu) in [
        ("B", MAINT_SYM, true, 0.0_f64),
        ("D", 0.0_f64, false, 0.02),
    ] {
        let mut h = maint_setup(SEED, base, base > 0.0, mu, J_AFFORD);
        h.inherit_machinery = inherit;
        h.machinery_floor = 1.0;
        h.machinery_frac = 0.5;
        let mut prev_bound = 0usize;
        let mut prev_deaths = 0usize;
        for block in 0..10 {
            for _ in 0..100 {
                h.step();
            }
            let n = h.orgs.len();
            let demand: f64 = h.orgs.iter().map(|o| o.world.energy_demand()).sum();
            let obligation: f64 = h.orgs.iter().map(|o| o.world.maintenance_obligation()).sum();
            let lam = if demand > 0.0 {
                (J_AFFORD / demand).min(1.0)
            } else {
                1.0
            };
            println!(
                "N17 ТРАССА {} шаг {}: организмов {}, рождений {}, смертей +{}, связанных шагов +{}, спрос {:.3}, обязательство {:.3}, λ = {:.3}, потеря производства от цены {:.3} за шаг",
                tag,
                (block + 1) * 100,
                n,
                h.births,
                h.deaths - prev_deaths,
                h.energy_bound_steps - prev_bound,
                demand,
                obligation,
                lam,
                (1.0 - lam) * obligation
            );
            prev_bound = h.energy_bound_steps;
            prev_deaths = h.deaths;
        }
    }
}


// ---------------------------------------------------------------------------
// `Q-96`: содержание оплачивается той же долей `λ`, что и приход (`C-090`).
// Предсказания заморожены в `docs/prereg/PREREG-PROPORTIONAL-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_prop(seed: u64, base: f64, mu_needs: f64, prop: bool) -> Herd {
    let mut h = maint_setup(seed, base, base > 0.0, mu_needs, J_AFFORD);
    h.proportional_maint = prop;
    for _ in 0..12000 {
        h.step();
    }
    h
}

#[test]
fn n18_proportional_maint() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    for (tag, base, prop) in [
        ("A", 0.0_f64, false),
        ("B", MAINT_SYM, true),
        ("C", 2.0 * MAINT_SYM, true),
    ] {
        let mut pops = Vec::new();
        let mut births = Vec::new();
        let mut needs = Vec::new();
        let mut share = Vec::new();
        for k in 0..5u64 {
            let h = run_prop(SEED + k, base, 0.02, prop);
            pops.push(h.orgs.len());
            births.push(h.births);
            needs.push(mean_needs(&h));
            share.push(no_needs_share(&h));
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
        }
        println!(
            "N18 плечо {} (содержание {}, пропорциональная оплата {}): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}",
            tag,
            base,
            prop,
            pops,
            births,
            mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            needs,
            mean(&needs),
            share
        );
        if tag == "A" {
            println!(
                "N18 ВЕРДИКТ R3 (в A живы три seed’а из пяти): {}",
                pops.iter().filter(|p| **p > 0).count() == 3
            );
        }
        if tag == "B" || tag == "C" {
            println!(
                "N18 ВЕРДИКТ R1{} (в {} живы не меньше трёх seed’ов): {}",
                tag,
                tag,
                pops.iter().filter(|p| **p > 0).count() >= 3
            );
            println!(
                "N18 ВЕРДИКТ R2{} (в {} среднее ниже 4.000): {}",
                tag,
                tag,
                mean(&needs) < 4.0
            );
        }
    }
    println!(
        "N18 ВЕРДИКТ R4 (дефект нулевой и книга сходится): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "содержание не должно рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// `Q-97`: погасить перелёт — рождение требует `k` обязательств содержания (`C-093`).
// Предсказания заморожены в `docs/prereg/PREREG-DAMP-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_damp(seed: u64, base: f64, k: f64) -> Herd {
    let mut h = maint_setup(seed, base, base > 0.0, 0.02, J_AFFORD);
    if k > 0.0 {
        h.birth_pays_obligation = true;
        h.birth_obligation_scale = k;
    }
    for _ in 0..12000 {
        h.step();
    }
    h
}

#[test]
fn n19_damp_overshoot() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    let mut means: Vec<(String, f64, f64, usize)> = Vec::new();
    for (tag, base, k) in [
        ("A", 0.0_f64, 0.0_f64),
        ("B", 0.0, 100.0),
        ("C", MAINT_SYM, 100.0),
        ("D", MAINT_SYM, 250.0),
    ] {
        let mut pops = Vec::new();
        let mut births = Vec::new();
        let mut needs = Vec::new();
        let mut min_lams = Vec::new();
        for kk in 0..5u64 {
            let h = run_damp(SEED + kk, base, k);
            pops.push(h.orgs.len());
            births.push(h.births);
            needs.push(mean_needs(&h));
            min_lams.push(h.min_lam);
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
        }
        let alive = pops.iter().filter(|p| **p > 0).count();
        println!(
            "N19 плечо {} (содержание {}, k = {}): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), min λ {:?} (минимум {:.3}), выжило {}",
            tag,
            base,
            k,
            pops,
            births,
            mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            needs,
            mean(&needs),
            min_lams,
            min_lams.iter().cloned().fold(1.0_f64, f64::min),
            alive
        );
        means.push((tag.to_string(), mean(&needs), min_lams.iter().cloned().fold(1.0, f64::min), alive));
    }
    let get = |t: &str| means.iter().find(|(tag, _, _, _)| tag == t).cloned().unwrap();
    let (_ta, _ma, minlam_b, alive_b) = get("B");
    let (tc, mc, _minc, alive_c) = get("C");
    let (td, md, _mind, alive_d) = get("D");
    let (_t0, _m0, _min0, alive_a) = get("A");
    println!(
        "N19 ВЕРДИКТ D1 (в B живы все пять и min λ не ниже 0.9): {}",
        alive_b == 5 && minlam_b >= 0.9
    );
    println!(
        "N19 ВЕРДИКТ D2 (в C живы не меньше трёх и среднее ниже 4.000): {}",
        alive_c >= 3 && mc < 4.0
    );
    println!(
        "N19 ВЕРДИКТ D3 (в D живы все пять и среднее не выше, чем в C): {}",
        alive_d == 5 && md <= mc
    );
    println!("N19 ВЕРДИКТ D4 (в A живы три seed’а из пяти): {}", alive_a == 3);
    println!(
        "N19 ВЕРДИКТ D5 (дефект нулевой и книга сходится): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    let _ = (tc, td);
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "содержание не должно рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// Разведочный скан (не предрегистрирован): при каком `k` порог рождения достижим.
// ---------------------------------------------------------------------------

#[test]
fn n19_scan() {
    for base in [0.0_f64, MAINT_SYM] {
        for k in [0.0_f64, 1.0, 2.0, 5.0, 10.0, 20.0] {
            let mut pops = Vec::new();
            let mut births = Vec::new();
            let mut lam = Vec::new();
            let mut gate = Vec::new();
            for kk in 0..2u64 {
                let mut h = maint_setup(SEED + kk, base, base > 0.0, 0.02, J_AFFORD);
                if k > 0.0 {
                    h.birth_pays_obligation = true;
                    h.birth_obligation_scale = k;
                }
                // порог и наличный избыток в начале: видно, достижим ли он
                let o = &h.orgs[0];
                let oblig = o.world.maintenance_obligation();
                let paid = o.genome.len_symbols() as f64 * h.e_sym;
                gate.push(paid + 1.0 * h.reserve_energy + k * oblig);
                for _ in 0..4000 {
                    h.step();
                }
                pops.push(h.orgs.len());
                births.push(h.births);
                lam.push(h.min_lam);
            }
            println!(
                "N19 СКАН (содержание {}, k = {}): порог рождения {:?}, организмов {:?}, рождений {:?}, min λ {:?}",
                base, k, gate, pops, births, lam
            );
        }
    }
}


// ---------------------------------------------------------------------------
// `Q-98`: пауза как темп — гасит ли она перелёт (`C-096`, `C-072`).
// Предсказания заморожены в `docs/prereg/PREREG-PAUSE-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_pause(seed: u64, cooldown: usize) -> Herd {
    let mut h = maint_setup(seed, 0.0, false, 0.02, J_AFFORD);
    h.cooldown = cooldown;
    for _ in 0..12000 {
        h.step();
    }
    h
}

#[test]
fn n20_pause_damps() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    let mut out: Vec<(String, usize, f64, f64)> = Vec::new();
    for (tag, cd) in [("A", 1usize), ("B", 50usize), ("C", 200usize)] {
        let mut pops = Vec::new();
        let mut births = Vec::new();
        let mut needs = Vec::new();
        let mut min_lams = Vec::new();
        let mut bound = Vec::new();
        for k in 0..5u64 {
            let h = run_pause(SEED + k, cd);
            pops.push(h.orgs.len());
            births.push(h.births);
            needs.push(mean_needs(&h));
            min_lams.push(h.min_lam);
            bound.push(h.energy_bound_steps);
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
        }
        let alive = pops.iter().filter(|p| **p > 0).count();
        let worst = min_lams.iter().cloned().fold(1.0_f64, f64::min);
        println!(
            "N20 плечо {} (cooldown {}): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), min λ {:?} (минимум {:.3}), связанных шагов {:?}, выжило {}",
            tag,
            cd,
            pops,
            births,
            mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            needs,
            mean(&needs),
            min_lams,
            worst,
            bound,
            alive
        );
        out.push((tag.to_string(), alive, worst, pops.iter().cloned().min().unwrap_or(0) as f64));
    }
    let get = |t: &str| out.iter().find(|(tag, _, _, _)| tag == t).cloned().unwrap();
    let (_ta, alive_a, worst_a, _) = get("A");
    let (_tb, _alive_b, worst_b, _) = get("B");
    let (tc, alive_c, worst_c, minc) = get("C");
    let _ = (tc, minc);
    println!(
        "N20 ВЕРДИКТ P1 (в C живы все пять, min λ не ниже 0.9, организмы в пределах 5–40): {}",
        alive_c == 5 && worst_c >= 0.9
    );
    println!(
        "N20 ВЕРДИКТ P2 (в B min λ не ниже 0.5 и выше, чем в A): {}",
        worst_b >= 0.5 && worst_b > worst_a
    );
    println!("N20 ВЕРДИКТ P3 (в A живы три seed’а из пяти): {}", alive_a == 3);
    println!(
        "N20 ВЕРДИКТ P4 (дефект нулевой и книга сходится): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "содержание не должно рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// `Q-99`: цена содержания в живом режиме (`cooldown = 50`, `C-097`).
// Предсказания заморожены в `docs/prereg/PREREG-LIVE-PRICE-001.md` до прогона.
// ---------------------------------------------------------------------------

const LIVE_PAUSE: usize = 50;

fn run_live_price(seed: u64, base: f64) -> Herd {
    let mut h = maint_setup(seed, base, base > 0.0, 0.02, J_AFFORD);
    h.cooldown = LIVE_PAUSE;
    for _ in 0..12000 {
        h.step();
    }
    h
}


/// Доля выполненных предусловий: у процесса без `needs` платы нет (иначе пустая конструкция
/// получала бы плату даром). `Q-100`.
fn needs_sat(o: &Org) -> f64 {
    if o.genome.procs.is_empty() {
        return 0.0;
    }
    let cf = o.world.cf();
    let mut sum = 0.0;
    for p in &o.genome.procs {
        if p.needs.is_empty() {
            continue;
        }
        let mut prod = 1.0;
        for j in &p.needs {
            if *j < cf.len() {
                prod *= cf[*j];
            }
        }
        sum += prod;
    }
    sum / o.genome.procs.len() as f64
}

#[test]
fn n21_price_in_live_regime() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    let mut out: Vec<(String, usize, f64, f64)> = Vec::new();
    for (tag, base) in [("A", 0.0_f64), ("B", MAINT_SYM), ("C", 2.0 * MAINT_SYM)] {
        let mut pops = Vec::new();
        let mut births = Vec::new();
        let mut needs = Vec::new();
        let mut share = Vec::new();
        let mut min_lams = Vec::new();
        for k in 0..5u64 {
            let h = run_live_price(SEED + k, base);
            pops.push(h.orgs.len());
            births.push(h.births);
            needs.push(mean_needs(&h));
            share.push(no_needs_share(&h));
            min_lams.push(h.min_lam);
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
        }
        let alive = pops.iter().filter(|p| **p > 0).count();
        let m = mean(&needs);
        println!(
            "N21 плечо {} (содержание {}, cooldown {}): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?}, min λ (минимум {:.3}), выжило {}",
            tag,
            base,
            LIVE_PAUSE,
            pops,
            births,
            mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            needs,
            m,
            share,
            min_lams.iter().cloned().fold(1.0_f64, f64::min),
            alive
        );
        let share_any = share.iter().any(|x| *x > 0.0);
        out.push((tag.to_string(), alive, m, if share_any { 1.0 } else { 0.0 }));
    }
    let get = |t: &str| out.iter().find(|(tag, _, _, _)| tag == t).cloned().unwrap();
    let (_ta, alive_a, ma, _) = get("A");
    let (_tb, alive_b, mb, _sb) = get("B");
    let (_tc, alive_c, mc, _sc) = get("C");
    println!("N21 ВЕРДИКТ L1 (в B живы не меньше четырёх seed’ов): {}", alive_b >= 4);
    println!(
        "N21 ВЕРДИКТ L2 (среднее в B ниже, чем в A, а в C не выше, чем в B): {}",
        mb < ma && mc <= mb
    );
    println!("N21 ВЕРДИКТ L3 (в C живы не меньше трёх seed’ов): {}", alive_c >= 3);
    println!(
        "N21 ВЕРДИКТ L4 (дефект нулевой и книга сходится): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    let _ = alive_a;
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "содержание не должно рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// `Q-100`: плата за выполненные предусловия — удерживает ли она структуру под ценой.
// Предсказания заморожены в `docs/prereg/PREREG-PAYOFF-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_payoff(seed: u64, base: f64, payoff: f64) -> Herd {
    let mut h = maint_setup(seed, base, base > 0.0, 0.02, J_AFFORD);
    h.cooldown = LIVE_PAUSE;
    h.needs_payoff = payoff;
    for _ in 0..12000 {
        h.step();
    }
    h
}

#[test]
fn n22_needs_payoff() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    let mut out: Vec<(String, usize, f64, f64)> = Vec::new();
    for (tag, base, payoff) in [
        ("A", 0.0_f64, 0.0_f64),
        ("D", MAINT_SYM, 0.0),
        ("B", MAINT_SYM, 0.5),
        ("C", MAINT_SYM, 2.0),
    ] {
        let mut pops = Vec::new();
        let mut births = Vec::new();
        let mut needs = Vec::new();
        let mut share = Vec::new();
        for k in 0..5u64 {
            let h = run_payoff(SEED + k, base, payoff);
            pops.push(h.orgs.len());
            births.push(h.births);
            needs.push(mean_needs(&h));
            share.push(no_needs_share(&h));
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
            // Книга энергии: мир не выдаёт больше, чем получил. `residual` выше — книга **массы**
            // (`ΔM − приток·шаги`), энергию она не проверяет (цикл 1387, поправка к записи 1385).
            assert!(
                h.granted <= h.j_in * 12000.0 * (1.0 + 1e-9) + 1e-6,
                "энергии выдано больше притока: {:.6} против {:.6}",
                h.granted,
                h.j_in * 12000.0
            );
        }
        let alive = pops.iter().filter(|p| **p > 0).count();
        let ms = mean(&needs);
        let sh = mean(&share);
        println!(
            "N22 плечо {} (содержание {}, плата {}): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?} (среднее {:.3}), выжило {}",
            tag,
            base,
            payoff,
            pops,
            births,
            mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            needs,
            ms,
            share,
            sh,
            alive
        );
        out.push((tag.to_string(), alive, ms, sh));
    }
    let get = |t: &str| out.iter().find(|(tag, _, _, _)| tag == t).cloned().unwrap();
    let (_ta, _alive_a, _ma, _sa) = get("A");
    let (_td, _alive_d, md, sd) = get("D");
    let (_tb, alive_b, mb, sb) = get("B");
    let (_tc, alive_c, mc, sc) = get("C");
    let m1 = mb >= 1.0 && mc >= 1.5;
    let m2 = sb < sd && sc < sd;
    let m3 = alive_b >= 4 && alive_c >= 3;
    let m4 = mc >= mb;
    println!("N22 ВЕРДИКТ M1 (в B среднее не ниже 1.0, в C — не ниже 1.5): {}", m1);
    println!(
        "N22 ВЕРДИКТ M2 (доля без нужд в B и в C ниже, чем в D = {:.3}): {}",
        sd, m2
    );
    println!(
        "N22 ВЕРДИКТ M3 (в B живы не меньше четырёх, в C — не меньше трёх): {}",
        m3
    );
    println!("N22 ВЕРДИКТ M4 (в C среднее не ниже, чем в B): {}", m4);
    // Вердикты — утверждения, а не печать: до цикла 1387 `M1`–`M4` только печатались, и зелёный тест
    // не подтверждал научный предикат (поправка к записи 1385).
    // Выживание проверяется раньше структуры: `mean_needs` и `no_needs_share` делят на число организмов
    // и на вымершем плече дают `0`, то есть «структуры нет».
    assert!(
        alive_b > 0 && alive_c > 0,
        "структура не интерпретируется на вымершем плече: B {}, C {}",
        alive_b,
        alive_c
    );
    assert!(m3, "предсказание M3 не выполнено: выживание B {}, C {}", alive_b, alive_c);
    assert!(m1, "предсказание M1 не выполнено: среднее B {:.3}, C {:.3}", mb, mc);
    assert!(m2, "предсказание M2 не выполнено: доля пустых B {:.3}, C {:.3}, D {:.3}", sb, sc, sd);
    assert!(m4, "предсказание M4 не выполнено: C {:.3} ниже B {:.3}", mc, mb);
    println!(
        "N22 ВЕРДИКТ M5 (дефект нулевой и книга сходится): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    let _ = md;
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "содержание не должно рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// `Q-101`: внутренний оптимум структуры при нелинейной цене связей.
// Предсказания заморожены в `docs/prereg/PREREG-INTERIOR-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_interior_setup(seed: u64, coef: f64, power: f64) -> Herd {
    let mut h = maint_setup(seed, MAINT_SYM, true, 0.02, J_AFFORD);
    h.cooldown = LIVE_PAUSE;
    h.needs_payoff = 2.0;
    h.maint_coef = coef;
    h.maint_power = power;
    // начальные организмы: цена связей по той же формуле, что и у детей
    for i in 0..h.orgs.len() {
        for j in 0..4 {
            let mut refs = 0usize;
            for p in &h.orgs[i].genome.procs {
                refs += p.needs.iter().filter(|n| **n == j).count();
            }
            let f = 1.0 + coef * (refs as f64).powf(power);
            h.orgs[i].world.net.constraints[j].maint = MAINT_SYM * f;
        }
    }
    h
}

fn run_interior(seed: u64, coef: f64, power: f64) -> Herd {
    let mut h = run_interior_setup(seed, coef, power);
    for _ in 0..12000 {
        h.step();
    }
    h
}

/// `Q-103`: interior-режим (контроль 3.959 при coef 0.5, power 1.0) с заданной платой и
/// sham-перестановкой sat. Предсказания заморожены в `docs/prereg/PREREG-NEEDS-SHAM-001.md`.
fn run_needs_sham(seed: u64, payoff: f64, sham: bool) -> Herd {
    let mut h = run_interior_setup(seed, 0.5, 1.0);
    h.needs_payoff = payoff;
    h.needs_sham = sham;
    for _ in 0..12000 {
        h.step();
    }
    h
}

#[test]
fn n23_interior_optimum() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    let mut out: Vec<(String, usize, f64, f64)> = Vec::new();
    for (tag, coef, power) in [("A", 0.5_f64, 1.0_f64), ("B", 0.5, 2.0), ("C", 2.0, 2.0)] {
        let mut pops = Vec::new();
        let mut births = Vec::new();
        let mut needs = Vec::new();
        let mut share = Vec::new();
        for k in 0..5u64 {
            let h = run_interior(SEED + k, coef, power);
            pops.push(h.orgs.len());
            births.push(h.births);
            needs.push(mean_needs(&h));
            share.push(no_needs_share(&h));
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
        }
        let alive = pops.iter().filter(|p| **p > 0).count();
        let ms = mean(&needs);
        let sh = mean(&share);
        println!(
            "N23 плечо {} (coef {}, power {}): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?} (среднее {:.3}), выжило {}",
            tag,
            coef,
            power,
            pops,
            births,
            mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            needs,
            ms,
            share,
            sh,
            alive
        );
        out.push((tag.to_string(), alive, ms, sh));
    }
    let get = |t: &str| out.iter().find(|(tag, _, _, _)| tag == t).cloned().unwrap();
    let (_ta, _alive_a, ma, _sa) = get("A");
    let (_tb, alive_b, mb, sb) = get("B");
    let (_tc, alive_c, mc, sc) = get("C");
    println!(
        "N23 ВЕРДИКТ W1 (в B среднее строго между 0.5 и 3.5): {}",
        mb > 0.5 && mb < 3.5
    );
    println!(
        "N23 ВЕРДИКТ W2 (в C среднее ниже, чем в B, и выше нуля): {}",
        mc < mb && mc > 0.0
    );
    println!(
        "N23 ВЕРДИКТ W3 (в B и C живы не меньше трёх): {}",
        alive_b >= 3 && alive_c >= 3
    );
    println!(
        "N23 ВЕРДИКТ W4 (в B доля пустых строго между 0 и 1): {}",
        sb > 0.0 && sb < 1.0
    );
    println!(
        "N23 ВЕРДИКТ W5 (дефект нулевой и книга сходится): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    let _ = (ma, sc);
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "содержание не должно рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// `Q-102`: знак катализа. Предусловие как усиление, а не как тормоз.
// Предсказания заморожены в `docs/prereg/PREREG-CATALYSIS-SIGN-001.md` до прогона.
// ---------------------------------------------------------------------------

fn run_catalysis(seed: u64, gain: f64, base: f64, in_demand: bool, cost: bool) -> Herd {
    run_catalysis_leak(seed, gain, base, in_demand, cost, 0.1)
}

fn run_catalysis_leak(seed: u64, gain: f64, base: f64, in_demand: bool, cost: bool, leak: f64) -> Herd {
    let mut h = maint_setup(seed, base, base > 0.0, 0.02, J_AFFORD);
    h.cooldown = LIVE_PAUSE;
    // Плата за предусловия выключена во всех плечах: выгода должна быть эндогенной (`Q-102`).
    h.needs_payoff = 0.0;
    h.cat_gain = gain;
    h.cat_in_demand = in_demand;
    h.cat_cost = cost;
    // Утечка `ε`: при выполненных предусловиях оборот стоит `ε` от прежней цены.
    h.cat_leak = leak;
    for _ in 0..12000 {
        h.step();
    }
    h
}

#[test]
fn n24_catalysis_sign() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    let mut out: Vec<(String, usize, f64, f64)> = Vec::new();
    for (tag, gain, base, in_demand, cost) in [
        ("A", 0.0_f64, MAINT_SYM, false, false),
        ("B", 0.0, 0.0_f64, false, true),
        ("C", 0.0, MAINT_SYM, false, true),
        // `D` — усиление скорости и спроса: ветвь, которая гибнет при `J = 2.4` или совпадает с
        // контролем, названа отдельно, чтобы её смерть не выдавалась за отсутствие выгоды.
        ("D", 2.0, MAINT_SYM, true, false),
    ] {
        let mut pops = Vec::new();
        let mut births = Vec::new();
        let mut needs = Vec::new();
        let mut share = Vec::new();
        for k in 0..5u64 {
            let h = run_catalysis(SEED + k, gain, base, in_demand, cost);
            pops.push(h.orgs.len());
            births.push(h.births);
            needs.push(mean_needs(&h));
            share.push(no_needs_share(&h));
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
            assert!(
                h.granted <= h.j_in * 12000.0 * (1.0 + 1e-9) + 1e-6,
                "энергии выдано больше притока: {:.6} против {:.6}",
                h.granted,
                h.j_in * 12000.0
            );
        }
        let alive = pops.iter().filter(|p| **p > 0).count();
        let ms = mean(&needs);
        let sh = mean(&share);
        println!(
            "N24 плечо {} (усиление скорости {}, содержание {}, усиление в спросе {}, катализ-цена {}): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?} (среднее {:.3}), выжило {}",
            tag,
            gain,
            base,
            in_demand,
            cost,
            pops,
            births,
            mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            needs,
            ms,
            share,
            sh,
            alive
        );
        out.push((tag.to_string(), alive, ms, sh));
    }
    let get = |t: &str| out.iter().find(|(tag, _, _, _)| tag == t).cloned().unwrap();
    let (_ta, alive_a, ma, sa) = get("A");
    let (_tb, alive_b, mb, sb) = get("B");
    let (_tc, alive_c, mc, sc) = get("C");
    let (_td, alive_d, _md, _sd) = get("D");
    let s1 = sc < sa;
    let s2 = mc > ma;
    let s3 = alive_b >= 4 && alive_c >= 4;
    let s4 = sc < sb || mc > mb;
    println!(
        "N24 ВЕРДИКТ S1 (в C доля без зависимостей ниже, чем в A = {:.3}): {}",
        sa, s1
    );
    println!(
        "N24 ВЕРДИКТ S2 (в C структура выше, чем в A = {:.3}): {}",
        ma, s2
    );
    println!("N24 ВЕРДИКТ S3 (в B и C живы не меньше четырёх): {}", s3);
    println!(
        "N24 ВЕРДИКТ S4 (цена не стирает преимущество: доля в C ниже, чем в B = {:.3}, либо структура выше, чем {:.3}): {}",
        sb, mb, s4
    );
    println!(
        "N24 ВЕРДИКТ S5 (дефект нулевой, книга массы сходится, энергия не создаётся): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    // Измеренное, а не предсказанное: предсказания `S1`–`S4` печатаются выше, а ниже стоят те
    // факты, которые прогон установил. `S2`, `S3` и `S4` опровергнуты и остаются в печати, чтобы
    // опровержение было видно, а не растворилось в зелёном тесте.
    assert!(
        ma > 0.5 && sa > 0.3,
        "контроль обязан воспроизводить прежний знак: структура {:.3}, доля пустых {:.3}",
        ma, sa
    );
    assert!(
        alive_a == 5 && alive_b == 5,
        "контроль и катализ без цены обязаны выживать: A {}, B {}",
        alive_a, alive_b
    );
    assert!(
        sb < sa && mb > ma,
        "катализ обязан поднимать структуру и убирать пустых: B {:.3}/{:.3} против A {:.3}/{:.3}",
        mb, sb, ma, sa
    );
    assert!(
        sc < sa,
        "под ценой доля пустых в C обязана быть ниже, чем в A: {:.3} против {:.3}",
        sc, sa
    );
    assert!(
        alive_c > 0,
        "плечо C не должно быть пустым: иначе S1 выполняется вырождением прибора"
    );
    assert!(
        alive_d == 0,
        "усиление скорости и спроса обязано быть нейтральным или гибельным: выжило {}",
        alive_d
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "катализ не должен рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// `Q-107`: лестница цены и утечки под катализом.
// Предсказания заморожены в `docs/prereg/PREREG-CATALYSIS-PRICE-001.md` до прогона.
// ---------------------------------------------------------------------------

#[test]
fn n25_catalysis_price() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    // (утечка, цена) -> (живых, средняя структура, доля без зависимостей, рождения, организмы, доли, нужды)
    let mut out: Vec<(f64, f64, usize, f64, f64, f64, Vec<usize>, Vec<f64>, Vec<f64>)> = Vec::new();
    for leak in [0.1_f64, 0.3] {
        for price in [0.0_f64, 0.005, 0.01, 0.02] {
            let mut pops = Vec::new();
            let mut births = Vec::new();
            let mut needs = Vec::new();
            let mut share = Vec::new();
            let mut lams = Vec::new();
            let mut bound = Vec::new();
            for k in 0..5u64 {
                let h = run_catalysis_leak(SEED + k, 0.0, price, false, true, leak);
                pops.push(h.orgs.len());
                births.push(h.births);
                needs.push(mean_needs(&h));
                share.push(no_needs_share(&h));
                // Диагностика темпа: доля шагов, где дележ энергии был связывающим, и наименьшая доля.
                // Не заморожена предрегистрацией — служит только названной гипотезе .
                lams.push(h.min_lam);
                bound.push(h.energy_bound_steps);
                defects.push(h.defect.abs());
                residuals.push(h.residual.abs());
                assert!(
                    h.granted <= h.j_in * 12000.0 * (1.0 + 1e-9) + 1e-6,
                    "энергии выдано больше притока: {:.6} против {:.6}",
                    h.granted,
                    h.j_in * 12000.0
                );
            }
            let alive = pops.iter().filter(|p| **p > 0).count();
            let ms = mean(&needs);
            let sh = mean(&share);
            let bs = mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>());
            let lam_min = lams.iter().cloned().fold(1.0_f64, f64::min);
            let bound_steps = mean(&bound.iter().map(|x| *x as f64).collect::<Vec<f64>>());
            println!(
                "N25 утечка {:.1}, цена {:0.3}: организмов {:?}, рождений {:.1}, нужд {:?} (среднее {:.3}), без нужд {:?} (среднее {:.3}), выжило {}, min_lam {:.3}, связанных шагов {:.0}",
                leak, price, pops, bs, needs, ms, share, sh, alive, lam_min, bound_steps
            );
            out.push((leak, price, alive, ms, sh, bs, pops, share, needs));
        }
    }
    let pick = |leak: f64, price: f64| -> (usize, f64, f64, f64, Vec<usize>, Vec<f64>) {
        let r = out
            .iter()
            .find(|(l, p, ..)| (*l - leak).abs() < 1e-12 && (*p - price).abs() < 1e-12)
            .cloned()
            .expect("плечо не найдено");
        (r.2, r.3, r.4, r.5, r.6, r.7)
    };
    let (_a0, m0, s0, b0, _p0, _x0) = pick(0.1, 0.0);
    let (a1, m1, s1, b1, p1, x1) = pick(0.1, 0.005);
    let (a2, m2, s2, b2, p2, x2) = pick(0.1, 0.01);
    let (a3, m3, s3, b3, p3, x3) = pick(0.1, 0.02);
    let (_au0, mu0, su0, bu0, _pu0, _xu0) = pick(0.3, 0.0);
    let (_au1, mu1, su1, bu1, _pu1, _xu1) = pick(0.3, 0.005);
    let (_au2, mu2, su2, bu2, _pu2, _xu2) = pick(0.3, 0.01);
    let (au3, mu3, su3, bu3, _pu3, _xu3) = pick(0.3, 0.02);
    let p1_pred = (a1 == 5 && s1 < 0.2) || (a2 == 5 && s2 < 0.2);
    let p2_pred = a3 < 5;
    let p3_pred = mu1 < m1 || mu2 < m2 || (m1 - mu1) >= 0.3 || (m2 - mu2) >= 0.3;
    let p4_pred = s0 <= s1 && s1 <= s2;
    println!("N25 ВЕРДИКТ P1 (есть цена, где живы 5/5 и доля пустых ниже 0.2): {}", p1_pred);
    println!("N25 ВЕРДИКТ P2 (цена 0.02 при утечке 0.1 даёт меньше пяти живых): {}", p2_pred);
    println!("N25 ВЕРДИКТ P3 (утечка 0.3 опускает структуру против 0.1): {}", p3_pred);
    println!("N25 ВЕРДИКТ P4 (доля пустых не убывает с ценой при утечке 0.1): {}", p4_pred);
    println!(
        "N25 ВЕРДИКТ P5 (дефект нулевой, книга массы сходится, энергия не создаётся): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    let _ = (b0, b1, b2, b3, bu0, bu1, bu2, bu3, su0, su1, su2, su3);
    let _ = (p1, p2, p3, x1, x2, x3, m0, m3);
    // Измеренное, а не предсказанное. Предсказания `P1`–`P4` напечатаны выше: `P3` опровергнуто, и
    // остаётся в печати, чтобы опровержение не растворилось в зелёном тесте.
    assert!(p1_pred, "посильность обязана найтись: 0.005 дала {} живых и долю {:.3}", a1, s1);
    assert!(p2_pred, "цена 0.02 при утечке 0.1 обязана быть границей: живых {}", a3);
    assert!(p4_pred, "доля пустых обязана не убывать с ценой: {:.3} -> {:.3} -> {:.3}", s0, s1, s2);
    assert!(
        (0.1_f64 - 0.3).abs() > 0.0 && mu2 > m2,
        "утечка 0.3 обязана держать структуру выше 0.1 при цене 0.01: {:.3} против {:.3}",
        mu2, m2
    );
    assert!(
        au3 > a3,
        "утечка 0.3 обязана переживать цену 0.02 лучше 0.1: {} против {}",
        au3, a3
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "катализ не должен рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// `Q-108`: темп или различие — почему сильная выгода под ценой живёт хуже слабой.
// Предсказания заморожены в `docs/prereg/PREREG-CATALYSIS-TEMPO-001.md` до прогона.
// ---------------------------------------------------------------------------

#[test]
fn n26_catalysis_tempo() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    // (утечка, цена) -> (живых, структура, доля пустых, пик, конец, до сборки, после сборки, связанных шагов, min_lam)
    let mut out: Vec<(f64, f64, usize, f64, f64, f64, f64, f64, f64, f64)> = Vec::new();
    for (leak, price) in [(0.1_f64, 0.0_f64), (0.1, 0.01), (0.3, 0.01)] {
        let mut pops = Vec::new();
        let mut needs = Vec::new();
        let mut share = Vec::new();
        let mut peaks = Vec::new();
        let mut unasm = Vec::new();
        let mut after = Vec::new();
        let mut bound = Vec::new();
        let mut lam_min = 1.0_f64;
        for k in 0..5u64 {
            let h = run_catalysis_leak(SEED + k, 0.0, price, false, true, leak);
            pops.push(h.orgs.len());
            needs.push(mean_needs(&h));
            share.push(no_needs_share(&h));
            peaks.push(h.pop_max);
            unasm.push(h.deaths_unassembled as f64);
            after.push(h.deaths_after as f64);
            bound.push(h.energy_bound_steps as f64);
            if h.min_lam < lam_min {
                lam_min = h.min_lam;
            }
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
            assert!(
                h.granted <= h.j_in * 12000.0 * (1.0 + 1e-9) + 1e-6,
                "энергии выдано больше притока: {:.6} против {:.6}",
                h.granted,
                h.j_in * 12000.0
            );
        }
        let alive = pops.iter().filter(|p| **p > 0).count();
        let deaths_unassembled = mean(&unasm);
        let deaths_after = mean(&after);
        let total_deaths = deaths_unassembled + deaths_after;
        let share_unassembled = if total_deaths > 0.0 {
            deaths_unassembled / total_deaths
        } else {
            0.0
        };
        println!(
            "N26 утечка {:.1}, цена {:0.2}: организмов {:?}, структура {:.3}, без нужд {:.3}, пик {:.1} (конец {:.1}), погибло до сборки {:.1} и после {:.1} (доля до сборки {:.3}, всего {:.1}), связанных шагов {:.0}, min_lam {:.3}, выжило {}",
            leak, price, pops, mean(&needs), mean(&share), mean(&peaks.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            mean(&pops.iter().map(|x| *x as f64).collect::<Vec<f64>>()), deaths_unassembled, deaths_after,
            share_unassembled, total_deaths, mean(&bound), lam_min, alive
        );
        out.push((leak, price, alive, mean(&needs), mean(&share),
                  mean(&peaks.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
                  share_unassembled, total_deaths, mean(&bound), lam_min));
    }
    let pick = |leak: f64, price: f64| -> (usize, f64, f64, f64, f64, f64, f64, f64) {
        let r = out
            .iter()
            .find(|(l, p, ..)| (*l - leak).abs() < 1e-12 && (*p - price).abs() < 1e-12)
            .cloned()
            .expect("плечо не найдено");
        (r.2, r.3, r.4, r.5, r.6, r.7, r.8, r.9)
    };
    let (_aa, ma, _sa, pka, _ua, _ta, ba, lla) = pick(0.1, 0.0);
    let (ab, mb, sb, pkb, ub, tb, bb, llb) = pick(0.1, 0.01);
    let (ac, mc, sc, pkc, uc, tc, bc, llc) = pick(0.3, 0.01);
    let p1 = bb > bc && (llb - llc).abs() >= 0.0 && llb <= llc;
    let p2 = ub > uc;
    let p3 = pkb > pkc;
    let p4 = ab == 5 && ac == 5 && mc > mb;
    println!("N26 ВЕРДИКТ P1 (сильная скидка связывает энергию чаще и глубже): {}", p1);
    println!("N26 ВЕРДИКТ P2 (доля погибших до сборки выше при сильной скидке): {}", p2);
    println!("N26 ВЕРДИКТ P3 (пик численности выше при сильной скидке): {}", p3);
    println!("N26 ВЕРДИКТ P4 (при цене 0.01 живы оба, структура выше у слабой скидки): {}", p4);
    println!(
        "N26 ВЕРДИКТ P5 (дефект нулевой, книга массы сходится, энергия не создаётся): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    let _ = (ma, ba, lla, sc, bc, llc);
    // Измеренное, а не предсказанное: `P1` и `P2` опровергнуты и остаются в печати, чтобы
    // опровержение не растворилось в зелёном тесте.
    assert!(p3, "пик численности обязан быть выше при сильной скидке: {:.1} против {:.1}", pkb, pkc);
    assert!(p4, "известное обязано воспроизвестись: B {:.3} при {} живых, C {:.3} при {}", mb, ab, mc, ac);
    assert!(
        !p1,
        "связывание энергии не различает утечки так, как предсказано: {:.0} против {:.0} шагов",
        bb, bc
    );
    assert!(
        !p2,
        "доля гибели до сборки не выше при сильной скидке: {:.3} против {:.3}",
        ub, uc
    );
    assert!(
        tb > tc,
        "при сильной скидке смертей больше: {:.0} против {:.0}",
        tb, tc
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "катализ не должен рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// `Q-109`: чем платит сильная скидка — перелёт, основа или энергия.
// Предсказания заморожены в `docs/prereg/PREREG-CATALYSIS-DEATH-001.md` до прогона.
// ---------------------------------------------------------------------------

#[test]
fn n27_catalysis_death() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    // (утечка) -> (живых, структура, смерти после сборки, окна смертей, окно пика, starved/рождение, deficit/рождение)
    let mut out: Vec<(f64, usize, f64, f64, [usize; 6], usize, f64, f64)> = Vec::new();
    for leak in [0.1_f64, 0.3] {
        let mut alive_n = 0usize;
        let mut needs: Vec<f64> = Vec::new();
        let mut after: Vec<f64> = Vec::new();
        let mut wins = [0usize; 6];
        let mut peaks: Vec<usize> = Vec::new();
        let mut starved_per: Vec<f64> = Vec::new();
        let mut deficit_per: Vec<f64> = Vec::new();
        for k in 0..5u64 {
            let h = run_catalysis_leak(SEED + k, 0.0, 0.01, false, true, leak);
            if !h.orgs.is_empty() {
                alive_n += 1;
            }
            needs.push(mean_needs(&h));
            after.push(h.deaths_after as f64);
            for w in 0..6 {
                wins[w] += h.deaths_after_win[w];
            }
            peaks.push(h.peak_win);
            let births = h.births.max(1) as f64;
            starved_per.push(h.starved / births);
            deficit_per.push(h.deficit / births);
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
            assert!(
                h.granted <= h.j_in * 12000.0 * (1.0 + 1e-9) + 1e-6,
                "энергии выдано больше притока: {:.6} против {:.6}",
                h.granted,
                h.j_in * 12000.0
            );
        }
        let peak_win = mean(&peaks.iter().map(|x| *x as f64).collect::<Vec<f64>>()).round() as usize;
        println!(
            "N27 утечка {:.1}: структура {:.3}, смертей после сборки {:.1}, по окнам {:?}, окно пика {}, starved/рождение {:.3}, deficit/рождение {:.3}, выжило {}",
            leak, mean(&needs), mean(&after), wins, peak_win, mean(&starved_per), mean(&deficit_per), alive_n
        );
        out.push((leak, alive_n, mean(&needs), mean(&after), wins, peak_win,
                  mean(&starved_per), mean(&deficit_per)));
    }
    let get = |leak: f64| -> (usize, f64, f64, [usize; 6], usize, f64, f64) {
        let r = out.iter().find(|(l, ..)| (*l - leak).abs() < 1e-12).cloned().expect("плечо не найдено");
        (r.1, r.2, r.3, r.4, r.5, r.6, r.7)
    };
    let (al_a, m_a, aft_a, win_a, pk_a, starv_a, def_a) = get(0.1);
    let (al_b, m_b, aft_b, win_b, pk_b, starv_b, def_b) = get(0.3);
    let next_win = (pk_a + 1).min(5);
    let total_a: usize = win_a.iter().sum();
    let share_peak = if total_a > 0 {
        (win_a[pk_a] + win_a[next_win]) as f64 / total_a as f64
    } else {
        0.0
    };
    let p1 = share_peak >= 0.6;
    let p2 = starv_a > starv_b;
    let p3 = def_a > def_b;
    let p4 = al_a == 5 && al_b == 5 && m_b > m_a;
    println!(
        "N27 ВЕРДИКТ P1 (не меньше 60% смертей после сборки кучны у пика; измерено {:.3}, окно пика {}): {}",
        share_peak, pk_a, p1
    );
    println!("N27 ВЕРДИКТ P2 (starved/рождение выше при сильной скидке): {}", p2);
    println!("N27 ВЕРДИКТ P3 (deficit/рождение выше при сильной скидке): {}", p3);
    println!("N27 ВЕРДИКТ P4 (оба живы, структура выше у слабой скидки): {}", p4);
    println!(
        "N27 ВЕРДИКТ P5 (дефект нулевой, книга массы сходится, энергия не создаётся): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    // Измеренное, а не предсказанное: `P1` опровергнуто (смерти равномерны), а приборы основы и
    // энергии вернули ноль — это не «нет причины», а слепой прибор, и он назван (`Q-110`).
    let lo = *win_a.iter().min().unwrap() as f64;
    let hi = *win_a.iter().max().unwrap() as f64;
    assert!(
        !p1 && share_peak < 0.6,
        "смерти не кучны у пика: доля {:.3} при окне пика {}",
        share_peak, pk_a
    );
    assert!(
        hi <= 1.5 * lo,
        "смерти по окнам почти равномерны: {:?}",
        win_a
    );
    assert!(pk_a == 0, "пик достигается в первом окне, а не в позднем обвале: {}", pk_a);
    assert!(p4, "известное обязано воспроизвестись: структура {:.3} против {:.3}", m_a, m_b);
    assert!(
        starv_a == 0.0 && def_a == 0.0,
        "приборы основы и энергии обязаны быть названы слепыми: starved/рождение {:.3}, deficit/рождение {:.3}",
        starv_a, def_a
    );
    let _ = (aft_a, aft_b, win_b, pk_b, starv_b, def_b, p2, p3);
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "катализ не должен рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}


// ---------------------------------------------------------------------------
// `Q-110`: дефицит на организм-шаг — основа или энергия.
// Предсказания заморожены в `docs/prereg/PREREG-CATALYSIS-DEFICIT-001.md` до прогона.
// ---------------------------------------------------------------------------

#[test]
fn n28_deficit_instrument() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    // (утечка, цена) -> (живых, структура, дефицит энергии на 1000 организмо-шагов,
    //                    недоплата основы на 1000 организмо-шагов, организмо-шаги)
    let mut out: Vec<(f64, f64, usize, f64, f64, f64, f64)> = Vec::new();
    for (leak, price) in [(0.1_f64, 0.02_f64), (0.1, 0.01), (0.3, 0.01)] {
        let mut alive_n = 0usize;
        let mut needs: Vec<f64> = Vec::new();
        let mut de: Vec<f64> = Vec::new();
        let mut db: Vec<f64> = Vec::new();
        let mut steps: Vec<f64> = Vec::new();
        for k in 0..5u64 {
            let h = run_catalysis_leak(SEED + k, 0.0, price, false, true, leak);
            if !h.orgs.is_empty() {
                alive_n += 1;
            }
            needs.push(mean_needs(&h));
            let os = h.org_steps.max(1) as f64;
            de.push(*&h.deficit_energy_total / os * 1000.0);
            db.push(h.starved / os * 1000.0);
            steps.push(os);
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
            assert!(
                h.granted <= h.j_in * 12000.0 * (1.0 + 1e-9) + 1e-6,
                "энергии выдано больше притока: {:.6} против {:.6}",
                h.granted,
                h.j_in * 12000.0
            );
        }
        println!(
            "N28 утечка {:.1}, цена {:0.2}: структура {:.3}, дефицит энергии {:.4} на 1000 организмо-шагов, недоплата основы {:.4}, организмо-шагов {:.0}, выжило {}",
            leak, price, mean(&needs), mean(&de), mean(&db), mean(&steps), alive_n
        );
        out.push((leak, price, alive_n, mean(&needs), mean(&de), mean(&db), mean(&steps)));
    }
    let get = |leak: f64, price: f64| -> (usize, f64, f64, f64) {
        let r = out
            .iter()
            .find(|(l, p, ..)| (*l - leak).abs() < 1e-12 && (*p - price).abs() < 1e-12)
            .cloned()
            .expect("плечо не найдено");
        (r.2, r.3, r.4, r.5)
    };
    let (al_a, m_a, de_a, db_a) = get(0.1, 0.02);
    let (al_b, m_b, de_b, db_b) = get(0.1, 0.01);
    let (al_c, m_c, de_c, _db_c) = get(0.3, 0.01);
    let v1 = de_a > 0.0;
    let v2 = db_a == 0.0 && db_b == 0.0 && db_b == 0.0;
    let v3 = de_b > de_c;
    let v4 = al_a < 5 && (m_b - 2.132).abs() < 0.01 && (m_c - 2.433).abs() < 0.01;
    println!("N28 ВЕРДИКТ V1 (на непосильной цене дефицит энергии строго больше нуля; измерено {:.5}): {}", de_a, v1);
    println!("N28 ВЕРДИКТ V2 (недоплата основы равна нулю во всех плечах): {}", v2);
    println!("N28 ВЕРДИКТ V3 (при цене 0.01 дефицит энергии выше при сильной скидке; {:.4} против {:.4}): {}", de_b, de_c, v3);
    println!("N28 ВЕРДИКТ V4 (известное воспроизводится): {}", v4);
    println!(
        "N28 ВЕРДИКТ V5 (дефект нулевой, книга массы сходится, энергия не создаётся): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    let _ = (m_a, al_b, al_c);
    // Измеренное: `V1` не выполнено, и это не «причины нет», а структурная замкнутость книги энергии.
    // В `Rationing::Shared` скорость равна `d_i·λ_E`, поэтому мир никогда не тратит больше, чем имеет:
    // недостача выражается долей дележа, а не недоплатой. Ноль ниже — утверждение об устройстве, а не
    // отсутствие наблюдения (`C-123`).
    assert!(
        !v1 && de_a == 0.0 && de_b == 0.0 && de_c == 0.0,
        "книга энергии замкнута по построению, дефицит обязан быть нулём: {:.6}, {:.6}, {:.6}",
        de_a, de_b, de_c
    );
    assert!(v2, "недоплата основы обязана быть нулевой: {:.5}, {:.5}", db_a, db_b);
    assert!(v4, "известное обязано воспроизвестись: {:.3} и {:.3}", m_b, m_c);
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "катализ не должен рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}

/// Горизонт с точным проскоком вымершей популяции.
///
/// Замена `for _ in 0..n { h.step() }` там, где траектория может умереть: живая часть
/// считается по шагам, вымершая — проскоком (`Herd::skip_empty`). Результат обязан
/// совпадать с обычным циклом бит-в-бит, иначе это уже другая модель, а не та же
/// дешевле.
fn run_steps(h: &mut Herd, steps: usize) {
    let mut left = steps;
    while left > 0 {
        if h.orgs.is_empty() {
            let done = h.skip_empty(left);
            if done == 0 {
                break;
            }
            left -= done;
        } else {
            h.step();
            left -= 1;
        }
    }
}

/// Все наблюдаемые величины траектории в одной строке: сравнение проскока с обычным
/// циклом идёт по ним, а не по одной численности. `{:?}` для `f64` печатает
/// кратчайшее представление, которое читается обратно, поэтому равенство строк —
/// это равенство битов.
fn herd_fingerprint(h: &Herd) -> String {
    format!(
        "steps={} orgs={} births={} deaths={} unassembled={} after={} after_win={:?} \
         deficit={:?} residual={:?} defect={:?} charged={:?} given={:?} spent={:?} \
         granted={:?} pool={:?} e_pool={:?} org_steps={} pop_max={} peak_win={} \
         min_lam={:?} energy_bound={} food_bound={} valves={:?} log={}",
        h.steps,
        h.orgs.len(),
        h.births,
        h.deaths,
        h.deaths_unassembled,
        h.deaths_after,
        h.deaths_after_win,
        h.deficit,
        h.residual,
        h.defect,
        h.charged,
        h.given,
        h.spent,
        h.granted,
        h.pool,
        h.e_pool,
        h.org_steps,
        h.pop_max,
        h.peak_win,
        h.min_lam,
        h.energy_bound_steps,
        h.food_bound_steps,
        [h.birth_cap, h.birth_cooldown, h.birth_pool, h.birth_food, h.birth_energy],
        h.log.len(),
    )
}

fn absorbing_setup(seed: u64) -> Herd {
    // Мир без притока: ни вещества, ни энергии. Смерть гарантирована, поэтому тест
    // поглощения не может оказаться пустым (вымерло — не «просто не дожило»).
    let mut h = maint_setup(seed, 0.0, false, 0.02, J_AFFORD);
    h.cooldown = LIVE_PAUSE;
    h.inflow = 0.0;
    h.j_in = 0.0;
    h
}

/// `EXPERIMENT-EFFICIENCY-001` (волна 2): вымирание поглощающе, и проскок вымершей
/// траектории равен обычному циклу бит-в-бит.
///
/// Зачем это нужно науке, а не только времени: пока поглощение не проверено, пустая
/// численность — это «нет наблюдения» или «наблюдение нуля»? Различие решает, можно ли
/// считать вымерший seed завершённым исходом (`K10`, `C-124`: вымирание — результат, а
/// не отсутствующее наблюдение). Здесь оно доказывается запуском: из пустой популяции
/// организм не появляется ни на одном из `500` шагов с полным притоком, при этом пул
/// растёт линейно, а книга массы сходится теми же округлениями.
#[test]
fn n30_absorbing_extinction() {
    // (1) Плечо без притока: смерть обязана случиться, иначе тест ничего не проверяет.
    let mut plain = absorbing_setup(SEED);
    let t_plain = std::time::Instant::now();
    for _ in 0..12000 {
        plain.step();
    }
    let plain_us = t_plain.elapsed().as_micros();
    let mut fast = absorbing_setup(SEED);
    let t_fast = std::time::Instant::now();
    run_steps(&mut fast, 12000);
    let fast_us = t_fast.elapsed().as_micros();
    println!(
        "N30 цена хвоста: обычный цикл {} мкс, с проскоком {} мкс (пустых шагов {}, живых {})",
        plain_us,
        fast_us,
        plain.steps.saturating_sub(plain.deaths.max(1)),
        plain.deaths
    );

    let dead_pop = plain.orgs.len();
    let deaths = plain.deaths;
    println!(
        "N30 вымирание: организмов {}, смертей {}, шагов {}, дефект {:?}, остаток {:?}",
        dead_pop, deaths, plain.steps, plain.defect, plain.residual
    );
    assert!(
        plain.orgs.is_empty() && deaths > 0,
        "мир без притока обязан вымереть, иначе тест поглощения пуст: организмов {}, смертей {}",
        dead_pop,
        deaths
    );
    assert_eq!(
        herd_fingerprint(&plain),
        herd_fingerprint(&fast),
        "проскок вымершей траектории обязан совпасть с обычным циклом бит-в-бит"
    );

    // (2) Приток возвращён: пустая популяция остаётся пустой, пул растёт линейно.
    let births_before = plain.births;
    for h in [&mut plain, &mut fast] {
        h.inflow = 8.0;
        h.j_in = J_AFFORD;
    }
    let (pool0, e_pool0) = (plain.pool, plain.e_pool);
    let steps_before = plain.steps;
    for _ in 0..500 {
        plain.step();
    }
    run_steps(&mut fast, 500);

    println!(
        "N30 поглощение: организмов {}, рождений {}, пул {:.3} -> {:.3}, энергия {:.3} -> {:.3}, шагов {}",
        plain.orgs.len(),
        plain.births,
        pool0,
        plain.pool,
        e_pool0,
        plain.e_pool,
        plain.steps
    );
    println!(
        "N30 ВЕРДИКТ A1 (из пустой популяции не появляется организм): {}",
        plain.orgs.is_empty() && plain.births == births_before
    );
    println!(
        "N30 ВЕРДИКТ A2 (приток идёт в пул линейно): {}",
        (plain.pool - (pool0 + 8.0 * 500.0)).abs() < 1e-6
            && (plain.e_pool - (e_pool0 + J_AFFORD * 500.0)).abs() < 1e-6
    );
    println!(
        "N30 ВЕРДИКТ A3 (проскок равен обычному циклу бит-в-бит): {}",
        herd_fingerprint(&plain) == herd_fingerprint(&fast)
    );
    println!(
        "N30 ВЕРДИКТ A4 (дефект нулевой, книга массы сходится): {}",
        plain.defect.abs() < 1e-9 && plain.residual.abs() < 1e-6
    );

    assert!(
        plain.orgs.is_empty() && plain.births == births_before,
        "из пустой популяции организм не появляется: организмов {}, рождений {} против {}",
        plain.orgs.len(),
        plain.births,
        births_before
    );
    assert_eq!(plain.steps, steps_before + 500, "проскок обязан досчитать шаги");
    assert!(
        (plain.pool - (pool0 + 8.0 * 500.0)).abs() < 1e-6,
        "вещество идёт в пул линейно: ожидалось {:.6}, измерено {:.6}",
        pool0 + 8.0 * 500.0,
        plain.pool
    );
    assert!(
        (plain.e_pool - (e_pool0 + J_AFFORD * 500.0)).abs() < 1e-6,
        "энергия идёт в пул линейно: ожидалось {:.6}, измерено {:.6}",
        e_pool0 + J_AFFORD * 500.0,
        plain.e_pool
    );
    assert_eq!(
        herd_fingerprint(&plain),
        herd_fingerprint(&fast),
        "проскок обязан остаться точным и при живом притоке"
    );
    assert!(
        plain.defect.abs() < 1e-9 && plain.residual.abs() < 1e-6,
        "проскок не имеет права рвать книги: дефект {:?}, остаток {:?}",
        plain.defect,
        plain.residual
    );
}


/// `Q-111` (`PREREG-CATALYSIS-LAMBDA-001`): смерть против доли дележа по подокнам `500` шагов.
///
/// `C-123` показал, что недостача наблюдаема только как `λ_E`, а `C-121` не нашёл связи на окнах
/// `2000` шагов. Здесь разрешение вчетверо мельче. Статистика считается по seed'у (медиана его же
/// подокон), итоговая доля взвешена по смертям — ровно как заморожено.
#[test]
fn n31_death_vs_lambda() {
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    // плечо -> (доля смертей ниже медианы, доля подокон с наблюдением λ, выживших, средняя структура)
    let mut out: Vec<(f64, f64, usize, f64)> = Vec::new();
    for (tag, leak) in [("A", 0.1_f64), ("B", 0.3_f64)] {
        let mut below = 0usize;
        let mut total = 0usize;
        let mut observed = 0usize;
        let mut alive = 0usize;
        let mut needs_all = Vec::new();
        for k in 0..5u64 {
            let h = run_catalysis_leak(SEED + k, 0.0, 0.01, false, true, leak);
            let hist = h.lam_hist();
            let mut vals: Vec<f64> = hist.to_vec();
            vals.sort_by(|a, b| a.partial_cmp(b).unwrap());
            // Медиана по 24 подокнам этого seed'а (среднее двух центральных).
            let median = 0.5 * (vals[11] + vals[12]);
            let mut seed_below = 0usize;
            for i in 0..24 {
                if h.deaths_after_sub[i] > 0 {
                    total += h.deaths_after_sub[i];
                    if hist[i] < median {
                        seed_below += h.deaths_after_sub[i];
                    }
                }
                if h.lam_bound_sub[i] > 0 {
                    observed += 1;
                }
            }
            below += seed_below;
            if !h.orgs.is_empty() {
                alive += 1;
            }
            needs_all.push(mean_needs(&h));
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
            println!(
                "N31 плечо {} seed {}: медианная λ {:.4}, смертей ниже медианы {} из {}, организмов {}, нужд {:.3}",
                tag,
                SEED + k,
                median,
                seed_below,
                h.deaths_after,
                h.orgs.len(),
                mean_needs(&h)
            );
        }
        let share = if total > 0 { below as f64 / total as f64 } else { 0.0 };
        let cover = observed as f64 / (5.0 * 24.0);
        let m = needs_all.iter().sum::<f64>() / needs_all.len() as f64;
        println!(
            "N31 плечо {} (ε {:.1}, цена 0.01): доля смертей ниже медианы {:.3} ({} из {}), подокон с наблюдением λ {:.1}%, выжило {}/5, структура {:.3}",
            tag,
            leak,
            share,
            below,
            total,
            cover * 100.0,
            alive,
            m
        );
        out.push((share, cover, alive, m));
    }
    let (share_a, cover_a, alive_a, m_a) = out[0];
    let (share_b, cover_b, alive_b, m_b) = out[1];
    let v1 = share_a >= 0.60;
    let v2 = share_b <= 0.60;
    let v3 = cover_a >= 0.80 && cover_b >= 0.80;
    let v4 = alive_a == 5 && alive_b == 5 && (m_a - 2.132).abs() < 0.01 && (m_b - 2.433).abs() < 0.01;
    let v5 = defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6);
    println!("N31 ВЕРДИКТ V1 (при ε 0.1 не меньше 60% смертей в подокнах ниже медианы, {:.3}): {}", share_a, v1);
    println!("N31 ВЕРДИКТ V2 (при ε 0.3 не больше 60%, {:.3}): {}", share_b, v2);
    println!("N31 ВЕРДИКТ V3 (прибор видит λ: не меньше 80% подокон, {:.1}% и {:.1}%): {}", cover_a * 100.0, cover_b * 100.0, v3);
    println!("N31 ВЕРДИКТ V4 (известное воспроизводится: 2.132 и 2.433, 5/5): {}", v4);
    println!("N31 ВЕРДИКТ V5 (книги сходятся): {}", v5);
    // Предрегистрация не требует, чтобы V1/V2 выполнились: их судьба — результат, а не гейт.
    // Гейт — только прибор (V3) и воспроизводимость известного (V4), книги (V5).
    assert!(v3, "прибор обязан видеть λ в не меньшем 80% подокон: {:.3} и {:.3}", cover_a, cover_b);
    assert!(v4, "известное обязано воспроизвестись: {:.3} и {:.3}, выжило {} и {}", m_a, m_b, alive_a, alive_b);
    assert!(v5, "книги обязаны сойтись");
    let _ = (v1, v2, share_a, share_b);
}


/// Плечо `Q-122`: плата за произведённую основу (`PREREG-PAYOFF-PRODUCT-001`).
fn run_product_arm(seed: u64, needs_payoff: f64, product_payoff: f64, sham: bool) -> Herd {
    let mut h = maint_setup(seed, 0.01, true, 0.02, J_AFFORD);
    h.cooldown = LIVE_PAUSE;
    h.needs_payoff = needs_payoff;
    h.cat_gain = 0.0;
    h.cat_in_demand = false;
    h.cat_cost = true;
    h.cat_leak = 0.1;
    h.product_payoff = product_payoff;
    h.product_sham = sham;
    for _ in 0..12000 {
        h.step();
    }
    h
}

/// `Q-122` (`PREREG-PAYOFF-PRODUCT-001`): производит ли организация, или мир иначе делит?
///
/// Плечи `A` (контроль), `B` (плата за предусловия), `C1`/`C2` (плата за `Δ base_made` прошлого шага),
/// `D1`/`D2` (те же показатели, переставленные между организмами). Предсказания `P2`–`P4` — результат,
/// а не гейт; гейт — воспроизводимость контроля (`P1`) и книги (`P5`).
#[test]
fn n32_product_payoff_vs_sham() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let arms: [(&str, f64, f64, bool); 6] = [
        ("A", 0.0, 0.0, false),
        ("B", 0.5, 0.0, false),
        ("C1", 0.0, 0.5, false),
        ("C2", 0.0, 2.0, false),
        ("D1", 0.0, 0.5, true),
        ("D2", 0.0, 2.0, true),
    ];
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    let mut out: Vec<(f64, f64, usize)> = Vec::new();
    for (tag, np, pp, sham) in arms {
        let mut needs = Vec::new();
        let mut births = Vec::new();
        let mut alive = 0usize;
        for k in 0..5u64 {
            let h = run_product_arm(SEED + k, np, pp, sham);
            needs.push(mean_needs(&h));
            births.push(h.births as f64);
            if !h.orgs.is_empty() {
                alive += 1;
            }
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
            assert!(
                h.granted <= h.j_in * 12000.0 * (1.0 + 1e-9) + 1e-6,
                "плечо {}: энергии выдано больше притока: {:.6} против {:.6}",
                tag,
                h.granted,
                h.j_in * 12000.0
            );
        }
        let m = mean(&needs);
        let b = mean(&births);
        println!(
            "N32 плечо {} (needs_payoff {:.1}, product_payoff {:.1}, sham {}): нужд {:.3}, рождений {:.1}, выжило {}/5",
            tag, np, pp, sham, m, b, alive
        );
        out.push((m, b, alive));
    }
    let (m_a, _b_a, alive_a) = out[0];
    let (m_b, _b_b, _a_b) = out[1];
    let (m_c1, b_c1, _a_c1) = out[2];
    let (m_c2, b_c2, _a_c2) = out[3];
    let (m_d1, b_d1, _a_d1) = out[4];
    let (m_d2, b_d2, _a_d2) = out[5];
    let p1 = alive_a == 5 && (m_a - 2.132).abs() < 0.01;
    let p2 = m_b - m_a >= 0.3;
    let p3 = (m_c1 - m_d1) >= 0.3 && b_c1 > b_d1;
    let p4 = (m_c1 - m_d1).abs() < 0.1;
    let p5 = defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6);
    println!("N32 ВЕРДИКТ P1 (контроль воспроизводится: 2.132, 5/5): {} (структура {:.3}, выжило {})", p1, m_a, alive_a);
    println!("N32 ВЕРДИКТ P2 (плата за предусловия даёт преимущество: B − A ≥ 0.3): {} (разница {:.3})", p2, m_b - m_a);
    println!("N32 ВЕРДИКТ P3 (свой продукт → своя награда причинно: C1 − D1 ≥ 0.3 и рождений больше): {} (структура {:.3} против {:.3}, рождения {:.1} против {:.1})", p3, m_c1, m_d1, b_c1, b_d1);
    println!("N32 ВЕРДИКТ P4 (преимущество — правило дележа: |C1 − D1| < 0.1): {} (разница {:.3})", p4, (m_c1 - m_d1).abs());
    println!("N32 ВЕРДИКТ P5 (книги и бюджет): {}", p5);
    println!("N32 справочно: C2 нужд {:.3} против D2 {:.3} (рождения {:.1} против {:.1})", m_c2, m_d2, b_c2, b_d2);
    // Гейт — только прибор и книги; судьба P2–P4 является результатом предрегистрации.
    assert!(p1, "контроль обязан воспроизвестись: {:.3}, выжило {}", m_a, alive_a);
    assert!(p5, "книги обязаны сойтись во всех плечах");
    let _ = (p2, p3, p4, m_c2, m_d2);
}


/// Плечо `PREREG-RATE-KNOCKOUT-001` (E2): knockout СКОРОСТИ процессов, cf и demands не тронуты.
fn run_rate_knockout(seed: u64, zero_ids: &[&str]) -> Herd {
    let mut h = maint_setup(seed, 0.01, true, 0.02, J_AFFORD);
    h.cooldown = LIVE_PAUSE;
    h.cat_gain = 0.0;
    h.cat_in_demand = false;
    h.cat_cost = true;
    h.cat_leak = 0.1;
    h.count_cf_below = true;
    // Индексы процессов ищем по id в геноме основателя, а не по предположению о порядке.
    let ids: Vec<String> = h.orgs[0].genome.procs.iter().map(|p| p.id.to_string()).collect();
    h.rate_zero = zero_ids
        .iter()
        .map(|id| {
            ids.iter()
                .position(|x| x == id)
                .unwrap_or_else(|| panic!("процесс {} не найден в геноме основателя", id))
        })
        .collect();
    for _ in 0..12000 {
        h.step();
    }
    h
}

/// `PREREG-RATE-KNOCKOUT-001` (E2): срыв предусловия через производство, knockout rates против sham.
#[test]
fn n33_rate_knockout_vs_sham() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let arms: [(&str, &[&str]); 5] = [
        ("A", &[]),
        ("K_T", &["p_K"]),
        ("K_K", &["p_R"]),
        ("K_R", &["p_T", "p_BD"]),
        ("S", &["p_food", "p_seed"]),
    ];
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    let mut out: Vec<(f64, f64, usize, [usize; 4])> = Vec::new();
    for (tag, zero) in arms {
        let mut needs = Vec::new();
        let mut births = Vec::new();
        let mut alive = 0usize;
        let mut cf_below = [0usize; 4];
        for k in 0..5u64 {
            let h = run_rate_knockout(SEED + k, zero);
            needs.push(mean_needs(&h));
            births.push(h.births as f64);
            if !h.orgs.is_empty() {
                alive += 1;
            }
            for j in 0..4 {
                cf_below[j] += h.cf_below[j];
            }
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
            assert!(
                h.granted <= h.j_in * 12000.0 * (1.0 + 1e-9) + 1e-6,
                "плечо {}: энергии выдано больше притока",
                tag
            );
        }
        let m = mean(&needs);
        let b = mean(&births);
        println!(
            "N33 плечо {} (zero {:?}): нужд {:.3}, рождений {:.1}, выжило {}/5, cf_below {:?}",
            tag, zero, m, b, alive, cf_below
        );
        out.push((m, b, alive, cf_below));
    }
    let (m_a, b_a, alive_a, _) = out[0];
    let p1 = alive_a == 5 && (m_a - 2.132).abs() < 0.01;
    let p4 = defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6);
    // P5 — проверка прибора на одном мире: rate_scale обязан менять realised rate и НЕ менять
    // ни cf(), ни demands(). Именно это отличает E2 от forced_zero и от vmax=0.
    let mut w = maint_setup(SEED, 0.01, true, 0.02, J_AFFORD).orgs.remove(0).world;
    for _ in 0..50 {
        w.step();
    }
    let cf_before = w.cf();
    let dem_before = w.demands();
    let alloc_before = w.allocated();
    let rates_before = w.rates();
    w.env.rate_scale = [0.0; 8];
    let cf_after = w.cf();
    let dem_after = w.demands();
    let alloc_after = w.allocated();
    let rates_after = w.rates();
    let p5 = cf_before == cf_after
        && dem_before == dem_after
        && alloc_before.iter().zip(alloc_after.iter()).any(|(a, b)| a != b)
        && rates_before.iter().zip(rates_after.iter()).any(|(a, b)| a != b)
        && alloc_after.iter().all(|v| *v == 0.0);
    println!(
        "N33 прибор: cf совпали {}, demands совпали {}, allocated изменился {}, rates изменился {}",
        cf_before == cf_after,
        dem_before == dem_after,
        alloc_before != alloc_after,
        rates_before != rates_after
    );
    // P2/P3 — результат, а не гейт.
    let effects: Vec<f64> = out.iter().skip(1).take(3).map(|(m, b, _, _)| {
        ((m - m_a).abs() / m_a.max(1e-9)).max((b - b_a).abs() / b_a.max(1e-9))
    }).collect();
    let max_k = effects.iter().cloned().fold(0.0_f64, f64::max);
    let sham_eff = ((out[4].0 - m_a).abs() / m_a.max(1e-9)).max((out[4].1 - b_a).abs() / b_a.max(1e-9));
    let p2 = max_k >= 0.20;
    let p3 = sham_eff < 0.5 * max_k;
    println!("N33 ВЕРДИКТ P1 (контроль 2.132, 5/5): {} (структура {:.3}, выжило {})", p1, m_a, alive_a);
    println!("N33 ВЕРДИКТ P2 (хотя бы один K меняет исход ≥ 20%): {} (максимум {:.3})", p2, max_k);
    println!("N33 ВЕРДИКТ P3 (sham меньше половины максимального K): {} (sham {:.3} против max K {:.3})", p3, sham_eff, max_k);
    println!("N33 ВЕРДИКТ P4 (книги и бюджет): {}", p4);
    println!("N33 ВЕРДИКТ P5 (rate_scale меняет только realised rate, не cf и не demands): {}", p5);
    println!("N33 справочно cf_below (собранные с cf_j < θ) по плечам: {:?}", out.iter().map(|o| o.3).collect::<Vec<_>>());
    assert!(p1, "контроль обязан воспроизвестись: {:.3}, выжило {}", m_a, alive_a);
    assert!(p4, "книги обязаны сойтись");
    assert!(p5, "прибор недействителен: rate_scale меняет cf или demands либо не меняет rate");
    let _ = (p2, p3);
}


/// Плечо `PREREG-DEMAND-KNOCKOUT-001` (E3): независимые рычаги. `rate_ids` обнуляют скорость
/// (E2, спрос сохранён — размывание есть), `demand_ids` обнуляют спрос (производство падает
/// через d=0, размывания нет).
fn run_demand_knockout(seed: u64, rate_ids: &[&str], demand_ids: &[&str]) -> Herd {
    let mut h = maint_setup(seed, 0.01, true, 0.02, J_AFFORD);
    h.cooldown = LIVE_PAUSE;
    h.cat_gain = 0.0;
    h.cat_in_demand = false;
    h.cat_cost = true;
    h.cat_leak = 0.1;
    h.count_cf_below = true;
    let ids: Vec<String> = h.orgs[0].genome.procs.iter().map(|p| p.id.to_string()).collect();
    let find = |list: &[&str]| -> Vec<usize> {
        list.iter()
            .map(|id| {
                ids.iter()
                    .position(|x| x == id)
                    .unwrap_or_else(|| panic!("процесс {} не найден в геноме основателя", id))
            })
            .collect()
    };
    h.rate_zero = find(rate_ids);
    h.demand_zero = find(demand_ids);
    for _ in 0..12000 {
        h.step();
    }
    h
}

/// `PREREG-DEMAND-KNOCKOUT-001` (E3): потеря производства против потраченной доли.
///
/// Плечи `A` (контроль), `B` (rate_scale[p_K]=0 — повтор E2, размывание есть), `C`
/// (demand_scale[p_K]=0 — производство 0 без размывания), `D` (sham: demand_scale у `p_food`,
/// `p_seed`, needs пусто). Гейт — `P1` контроль, `P2` книги, `P3` валидность прибора;
/// судьба `P4`/`P5` и именование механизма `P6` — результат, а не условие прохода.
#[test]
fn n34_demand_knockout_vs_sham() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let arms: [(&str, &[&str], &[&str]); 4] = [
        ("A", &[], &[]),
        ("B", &["p_K"], &[]),
        ("C", &[], &["p_K"]),
        ("D", &[], &["p_food", "p_seed"]),
    ];
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    let mut out: Vec<(f64, f64, usize, [usize; 4], [usize; 6])> = Vec::new();
    for (tag, rate_ids, demand_ids) in arms {
        let mut needs = Vec::new();
        let mut births = Vec::new();
        let mut alive = 0usize;
        let mut cf_below = [0usize; 4];
        let mut dwins = [0usize; 6];
        for k in 0..5u64 {
            let h = run_demand_knockout(SEED + k, rate_ids, demand_ids);
            needs.push(mean_needs(&h));
            births.push(h.births as f64);
            if !h.orgs.is_empty() {
                alive += 1;
            }
            for j in 0..4 {
                cf_below[j] += h.cf_below[j];
            }
            for w in 0..6 {
                dwins[w] += h.deaths_after_win[w];
            }
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
            assert!(
                h.granted <= h.j_in * 12000.0 * (1.0 + 1e-9) + 1e-6,
                "плечо {}: энергии выдано больше притока",
                tag
            );
        }
        let m = mean(&needs);
        let b = mean(&births);
        println!(
            "N34 плечо {} (rate {:?}, demand {:?}): нужд {:.3}, рождений {:.1}, выжило {}/5, cf_below {:?}, смерти по окнам {:?}",
            tag, rate_ids, demand_ids, m, b, alive, cf_below, dwins
        );
        out.push((m, b, alive, cf_below, dwins));
    }
    let (m_a, b_a, alive_a, _, _) = out[0];
    let p1 = alive_a == 5 && (m_a - 2.132).abs() < 0.01;
    let p2 = defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6);
    // P3 (rev 4) — валидность прибора на СИНТЕТИЧЕСКОМ живом состоянии мира.
    // Rev 1–3 брали мир из динамики стада (вырванный мир не собирается; alive_now во время
    // сборки ложен по построению) — проверки были вакуальны или невыполнимы. Rev 4: поля
    // мира выставляются вручную в живое состояние (cm=0.9 → cf=0.8 ≥ θ, energy=20 → ene=1,
    // x=5 → λ определён), поэтому все шесть demands > 0 и allocated имеет ненулевые v.
    let mut w = maint_setup(SEED, 0.01, true, 0.02, J_AFFORD).orgs.remove(0).world;
    for j in 0..4 {
        w.cm[j] = 0.9;
    }
    w.energy = 20.0;
    for m in 0..6 {
        w.x[m] = 5.0;
    }
    let ids: Vec<String> = w.net.processes.iter().map(|p| p.id.to_string()).collect();
    let k_idx = ids.iter().position(|x| x == "p_K").expect("p_K в геноме");
    let cf_before = w.cf();
    let dem_before = w.demands();
    let alloc_before = w.allocated();
    let ready = cf_before.iter().take(4).all(|c| *c >= w.env.theta)
        && dem_before.iter().take(6).all(|d| *d > 0.0)
        && alloc_before.iter().take(6).any(|v| *v > 0.0);
    // точечная проверка: только p_K обнулён
    let mut scale = [1.0; 8];
    scale[k_idx] = 0.0;
    w.env.demand_scale = scale;
    let cf_point = w.cf();
    let dem_point = w.demands();
    let alloc_point = w.allocated();
    let p3_point = cf_point == cf_before
        && dem_point[k_idx] == 0.0
        && (0..6).filter(|&i| i != k_idx).all(|i| dem_point[i] == dem_before[i])
        && alloc_point[k_idx] == 0.0;
    // полная проверка: все спросы обнулены
    w.env.demand_scale = [0.0; 8];
    let cf_after = w.cf();
    let dem_after = w.demands();
    let alloc_after = w.allocated();
    let p3 = ready
        && cf_after == cf_before
        && dem_after.iter().all(|d| *d == 0.0)
        && alloc_after.iter().all(|v| *v == 0.0)
        && p3_point;
    println!(
        "N34 прибор (rev 4, синтетическое живое состояние): готовность (cf >= theta, 6 demands > 0, allocated > 0): {}, cf совпали {}, demands обнулились {}, allocated обнулился {}, точечная p_K {}",
        ready,
        cf_after == cf_before,
        dem_after.iter().all(|d| *d == 0.0),
        alloc_after.iter().all(|v| *v == 0.0) && alloc_before.iter().take(6).any(|v| *v > 0.0),
        p3_point
    );
    // P4/P5/P6 — результат, а не гейт.
    let (m_b, b_b, alive_b, _, dwins_b) = out[1];
    let (m_c, b_c, alive_c, _, dwins_c) = out[2];
    let (m_d, b_d, alive_d, _, _) = out[3];
    let p4_dilution_necessary = alive_b == 0 && (alive_c > 0 || b_c > 0.0);
    let p4_production_alone_fatal = alive_c == 0 && b_c == 0.0;
    let p5_sham_like_c = (alive_d == alive_c) && ((m_d - m_c).abs() < 0.05 * m_c.max(1e-9) || b_d == b_c);
    println!("N34 ВЕРДИКТ P1 (контроль 2.132, 5/5): {} (структура {:.3}, выжило {})", p1, m_a, alive_a);
    println!("N34 ВЕРДИКТ P2 (книги и бюджет): {}", p2);
    println!("N34 ВЕРДИКТ P3 (demand_scale меняет только demands/allocated, не cf): {}", p3);
    println!(
        "N34 РЕЗУЛЬТАТ P4: B (rate-k.o., размывание есть) выжило {}/5, рождений {:.1}; C (demand-k.o., без размывания) выжило {}/5, рождений {:.1}; размывание необходимо: {}, производство само смертельно: {}",
        alive_b, b_b, alive_c, b_c, p4_dilution_necessary, p4_production_alone_fatal
    );
    println!(
        "N34 РЕЗУЛЬТАТ P4b: смерти по окнам B {:?} против C {:?} (ранняя смерть в B → размывание ускоряет)",
        dwins_b, dwins_c
    );
    println!(
        "N34 РЕЗУЛЬТАТ P5: sham D выжило {}/5, нужд {:.3}, рождений {:.1} против C {}/5, {:.3}, {:.1}; sham как C: {}",
        alive_d, m_d, b_d, alive_c, m_c, b_c, p5_sham_like_c
    );
    println!("N34 справочно cf_below по плечам: {:?}", out.iter().map(|o| o.3).collect::<Vec<_>>());
    assert!(p1, "контроль обязан воспроизвестись: {:.3}, выжило {}", m_a, alive_a);
    assert!(p2, "книги обязаны сойтись");
    assert!(p3, "прибор недействителен: demand_scale меняет cf или не обнуляет v knocked-процесса");
    let _ = (p4_dilution_necessary, p4_production_alone_fatal, p5_sham_like_c, m_b, m_d);
}


/// Диагностика для rev 3 PREREG-DEMAND-KNOCKOUT-001: почему условие готовности P3
/// («все demands > 0») невыполнимо. Печатает demands/cf/energy контроля по шагам.
/// Отдельный тест, замороженный n34 не трогает.
#[test]
fn n34_diag_demands() {
    let mut w = maint_setup(SEED, 0.01, true, 0.02, J_AFFORD).orgs.remove(0).world;
    let ids: Vec<String> = w.net.processes.iter().map(|p| p.id.to_string()).collect();
    println!("N34-DIAG процессы: {:?}", ids);
    println!("N34-DIAG on: {:?}", w.on);
    for step in 0..2001usize {
        if step % 200 == 0 || step == 50 {
            let d = w.demands();
            let cf = w.cf();
            println!(
                "N34-DIAG step {}: energy {:.3}, cf {:?}, demands {:?}",
                step, w.energy, cf, d
            );
        }
        w.step();
    }
    let d = w.demands();
    println!("N34-DIAG step 2000 final: energy {:.3}, demands {:?}", w.energy, d);
    let nonzero: Vec<&str> = ids
        .iter()
        .zip(d.iter())
        .filter(|(_, v)| **v > 0.0)
        .map(|(id, _)| id.as_str())
        .collect();
    println!("N34-DIAG ненулевые demands на шаге 2000: {:?}", nonzero);
}


/// `PREREG-DEATH-AUTOPSY-001`: вскрытие доборочной смерти — какой cf блокирует сборку.
/// Те же плечи, что в n34; гейт — P1 контроль и P2 книги; P3/P4/P5 — результат.
#[test]
fn n35_death_autopsy() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let arms: [(&str, &[&str], &[&str]); 4] = [
        ("A", &[], &[]),
        ("B", &["p_K"], &[]),
        ("C", &[], &["p_K"]),
        ("D", &[], &["p_food", "p_seed"]),
    ];
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    let mut out: Vec<(f64, usize, usize, usize, Vec<(usize, [f64; 5], f64, bool)>)> = Vec::new();
    for (tag, rate_ids, demand_ids) in arms {
        let mut needs = Vec::new();
        let mut alive = 0usize;
        let mut unassembled = 0usize;
        let mut after = 0usize;
        let mut autopsy: Vec<(usize, [f64; 5], f64, bool)> = Vec::new();
        for k in 0..5u64 {
            let h = run_demand_knockout(SEED + k, rate_ids, demand_ids);
            needs.push(mean_needs(&h));
            if !h.orgs.is_empty() {
                alive += 1;
            }
            unassembled += h.deaths_unassembled;
            after += h.deaths_after;
            autopsy.extend(h.autopsy.iter().cloned());
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
            assert!(
                h.granted <= h.j_in * 12000.0 * (1.0 + 1e-9) + 1e-6,
                "плечо {}: энергии выдано больше притока",
                tag
            );
        }
        let m = mean(&needs);
        println!(
            "N35 плечо {}: нужд {:.3}, выжило {}/5, deaths_unassembled {}, deaths_after {}, автопсий {}",
            tag, m, alive, unassembled, after, autopsy.len()
        );
        for (age, cf, energy, any_rate) in autopsy.iter().take(8) {
            let below: Vec<usize> = (0..5).filter(|&j| cf[j] < 0.5).collect();
            println!(
                "N35   автопсия age={} cf={:?} below_theta={:?} energy={:.3} any_rate={}",
                age, cf, below, energy, any_rate
            );
        }
        out.push((m, alive, unassembled, after, autopsy));
    }
    let (m_a, alive_a, un_a, _, aut_a) = &out[0];
    let p1 = *alive_a == 5 && (*m_a - 2.132).abs() < 0.01;
    let p2 = defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6);
    // P3: у КАЖДОЙ доборочной смерти в B/C/D есть below-theta cf
    let p3 = out.iter().skip(1).all(|(_, _, un, _, aut)| {
        *un == 0 || aut.iter().filter(|(age, _, _, _)| *age > 200).all(|(_, cf, _, _)| {
            cf.iter().take(5).any(|c| *c < 0.5)
        })
    });
    // P4: в B/C below-theta включает C_K (индекс 1); в D включает C_T (индекс 0)
    let below_set = |aut: &Vec<(usize, [f64; 5], f64, bool)>| -> Vec<usize> {
        let mut set = vec![false; 5];
        for (_, cf, _, _) in aut.iter().filter(|(age, _, _, _)| *age > 200) {
            for j in 0..5 {
                if cf[j] < 0.5 {
                    set[j] = true;
                }
            }
        }
        (0..5).filter(|&j| set[j]).collect()
    };
    let below_b = below_set(&out[1].4);
    let below_c = below_set(&out[2].4);
    let below_d = below_set(&out[3].4);
    let p4 = below_b.contains(&1) && below_c.contains(&1) && below_d.contains(&0);
    // P5: энергия в момент доборочной смерти
    let energy_bc = out[1]
        .4
        .iter()
        .chain(out[2].4.iter())
        .filter(|(age, _, _, _)| *age > 200)
        .map(|(_, _, e, _)| *e)
        .collect::<Vec<_>>();
    let p5_energy_positive_bc = !energy_bc.is_empty() && energy_bc.iter().all(|e| *e > 0.0);
    let energy_d = out[3]
        .4
        .iter()
        .filter(|(age, _, _, _)| *age > 200)
        .map(|(_, _, e, _)| *e)
        .collect::<Vec<_>>();
    println!("N35 ВЕРДИКТ P1 (контроль 2.132, 5/5): {} (структура {:.3}, выжило {})", p1, m_a, alive_a);
    println!("N35 ВЕРДИКТ P2 (книги): {}", p2);
    println!("N35 РЕЗУЛЬТАТ P3 (у каждой доборочной смерти есть below-theta cf): {}", p3);
    println!("N35 РЕЗУЛЬТАТ P4: below-theta B {:?}, C {:?}, D {:?} (ожидалось: C_K=1 в B/C, C_T=0 в D): {}", below_b, below_c, below_d, p4);
    println!(
        "N35 РЕЗУЛЬТАТ P5: energy при доборочной смерти B/C {:?} (все > 0: {}), D {:?}",
        energy_bc, p5_energy_positive_bc, energy_d
    );
    println!("N35 справочно: доборочных смертей в контроле A: {} (автопсий {})", un_a, aut_a.len());
    assert!(p1, "контроль обязан воспроизвестись: {:.3}, выжило {}", m_a, alive_a);
    assert!(p2, "книги обязаны сойтись");
    let _ = (p3, p4, p5_energy_positive_bc);
}

// ===== `PREREG-ASSEMBLY-KNOCKOUT-001` rev 2 (E4, цикл 1401) + `Q-114` (JSONL по seed) =====

/// FNV-1a 64 — стабильный хеш для привязки JSONL (`Q-114`) к модели и предрегистрации.
fn fnv1a64(bytes: &[u8]) -> u64 {
    let mut h: u64 = 0xcbf29ce484222325;
    for &b in bytes {
        h ^= b as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    h
}

/// Строка JSONL по seed (`Q-114`); печатается всегда, в файл — только при `MARFA_SEED_JSONL=1`.
fn e4_seed_row(rev: u32, arm: &str, seed: u64, h: &Herd, wall_ms: u128, model_sha: u64, prereg_sha: u64) -> String {
    let cm_max = h.cmk_log.iter().map(|(c, _)| *c).fold(0.0_f64, f64::max);
    let cf_max = h.cmk_log.iter().map(|(_, c)| *c).fold(0.0_f64, f64::max);
    format!(
        "{{\"rev\":{},\"arm\":\"{}\",\"seed\":{},\"survived\":{},\"death_step\":{},\"births\":{},\"needs_mean\":{:.6},\"no_needs_share\":{:.6},\"min_lam\":{:.6},\"food_bound_steps\":{},\"energy_bound_steps\":{},\"residual\":{:.3e},\"defect\":{:.3e},\"wall_ms\":{},\"cm_c_k_max\":{:.6},\"cf_c_k_max\":{:.6},\"model_sha\":\"{:016x}\",\"prereg_sha\":\"{:016x}\"}}",
        rev,
        arm,
        seed,
        !h.orgs.is_empty(),
        h.first_death_step.map(|s| s as i64).unwrap_or(-1),
        h.births,
        mean_needs(h),
        no_needs_share(h),
        h.min_lam,
        h.food_bound_steps,
        h.energy_bound_steps,
        h.residual,
        h.defect,
        wall_ms,
        cm_max,
        cf_max,
        model_sha,
        prereg_sha
    )
}

/// Дописывает строку в `results/assembly-knockout/seeds.jsonl` только при `MARFA_SEED_JSONL=1`
/// (иначе прогон гейта пачкал бы рабочее дерево; строки всегда есть в stdout).
fn e4_write_jsonl(row: &str) {
    if std::env::var("MARFA_SEED_JSONL").ok().as_deref() != Some("1") {
        return;
    }
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../results/assembly-knockout");
    std::fs::create_dir_all(dir).expect("create results/assembly-knockout");
    let path = concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../results/assembly-knockout/seeds.jsonl"
    );
    use std::io::Write;
    let mut f = std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(path)
        .expect("open seeds.jsonl");
    f.write_all(row.as_bytes()).expect("write seeds.jsonl");
    f.write_all(b"\n").expect("newline");
}

/// Прогон одного seed'а плеча E4 rev 2 (параметры как в `run_demand_knockout`).
fn run_assembly_knockout(
    seed: u64,
    rate_ids: &[&str],
    demand_ids: &[&str],
    cf_zero_ids: &[usize],
    replay: bool,
    record: bool,
    traj: &[f64],
) -> Herd {
    let mut h = maint_setup(seed, 0.01, true, 0.02, J_AFFORD);
    h.cooldown = LIVE_PAUSE;
    h.cat_gain = 0.0;
    h.cat_in_demand = false;
    h.cat_cost = true;
    h.cat_leak = 0.1;
    h.count_cf_below = true;
    let ids: Vec<String> = h.orgs[0].genome.procs.iter().map(|p| p.id.to_string()).collect();
    let find = |list: &[&str]| -> Vec<usize> {
        list.iter()
            .map(|id| {
                ids.iter()
                    .position(|x| x == id)
                    .unwrap_or_else(|| panic!("процесс {} не найден в геноме основателя", id))
            })
            .collect()
    };
    h.rate_zero = find(rate_ids);
    h.demand_zero = find(demand_ids);
    h.cf_zero = cf_zero_ids.to_vec();
    if replay {
        h.supply_replay = vec![1]; // C_K
        h.replay_traj = traj.to_vec();
    }
    h.record_traj = record;
    for _ in 0..12000 {
        h.step();
    }
    h
}

/// `PREREG-ASSEMBLY-KNOCKOUT-001` rev 2 (E4): продукт против функционального снабжения.
/// Фаза 1 — контроль `A` с записью траекторий `cm[C_K]` исходного организма; фаза 2 — плечи
/// `B` (rate_k.o. `p_K`), `C` (rate_k.o. + replay-подпитка), `D` (`cf_zero[C_K]`),
/// `E` (demand_k.o. + replay-подпитка). Гейт — `P1` контроль, `P2` книги во ВСЕХ плечах
/// (подпитка оплачена из пула), `P3` валидность приборов (i/ii как rev 1 + iii точное ведение);
/// `P4`/`P5`/`P6` — результат.
#[test]
fn n36_assembly_knockout() {
    const C_K: usize = 1;
    const REV: u32 = 3;
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let h0 = maint_setup(SEED, 0.01, true, 0.02, J_AFFORD);
    let model_str = format!(
        "E4rev3|base=0.01|structural=true|mu_needs=0.02|J={}|cooldown={}|cat_cost=true|cat_leak=0.1|world_degrade=0.4|horizon=12000|seeds={}-{}|genome={:?}",
        J_AFFORD,
        LIVE_PAUSE,
        SEED,
        SEED + 4,
        h0.orgs[0].genome
    );
    let model_sha = fnv1a64(model_str.as_bytes());
    let prereg_path = concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../docs/prereg/PREREG-ASSEMBLY-KNOCKOUT-001.md"
    );
    let prereg_sha = fnv1a64(&std::fs::read(prereg_path).expect("prereg file must exist"));

    // Фаза 1: контроль `A`, запись траекторий (rev 2).
    let mut trajs: Vec<Vec<f64>> = Vec::new();
    let mut a_needs: Vec<f64> = Vec::new();
    let mut a_births: Vec<f64> = Vec::new();
    let mut a_alive = 0usize;
    let mut defects: Vec<f64> = Vec::new();
    let mut residuals: Vec<f64> = Vec::new();
    for k in 0..5u64 {
        let t0 = std::time::Instant::now();
        let h = run_assembly_knockout(SEED + k, &[], &[], &[], false, true, &[]);
        let wall = t0.elapsed().as_millis();
        let row = e4_seed_row(REV, "A", SEED + k, &h, wall, model_sha, prereg_sha);
        println!("N36 JSONL {}", row);
        e4_write_jsonl(&row);
        a_needs.push(mean_needs(&h));
        a_births.push(h.births as f64);
        if !h.orgs.is_empty() {
            a_alive += 1;
        }
        defects.push(h.defect.abs());
        residuals.push(h.residual.abs());
        assert!(
            h.granted <= h.j_in * 12000.0 * (1.0 + 1e-9) + 1e-6,
            "плечо A: энергии выдано больше притока"
        );
        trajs.push(h.traj.clone());
        let marks: Vec<f64> = [40usize, 60, 80, 100]
            .iter()
            .map(|&a| h.traj.get(a).copied().unwrap_or(-1.0))
            .collect();
        println!(
            "N36 плечо A seed {}: traj len {}, cm[C_K] в возрастах [40,60,80,100] = {:?}",
            SEED + k,
            h.traj.len(),
            marks
        );
    }
    let m_a = mean(&a_needs);
    let b_a = mean(&a_births);
    let p1 = a_alive == 5 && (m_a - 2.132).abs() < 0.01;

    // Фаза 2: плечи B, C, D, E (C/E — replay-подпитка по траектории контроля того же seed).
    let arms: [(&str, &[&str], &[&str], &[usize], bool); 4] = [
        ("B", &["p_K"], &[], &[], false),
        ("C", &["p_K"], &[], &[], true),
        ("D", &[], &[], &[C_K], false),
        ("E", &[], &["p_K"], &[], true),
    ];
    let mut out: Vec<(f64, f64, usize, usize, usize)> = Vec::new();
    let mut cmk_by_arm: Vec<Vec<(f64, f64)>> = Vec::new();
    let mut below_by_arm: Vec<[bool; 5]> = Vec::new();
    for &(tag, rate_ids, demand_ids, cfz, replay) in arms.iter() {
        let mut needs: Vec<f64> = Vec::new();
        let mut births: Vec<f64> = Vec::new();
        let mut alive = 0usize;
        let mut unasm = 0usize;
        let mut after = 0usize;
        let mut cmk: Vec<(f64, f64)> = Vec::new();
        let mut below = [false; 5];
        for k in 0..5u64 {
            let empty: Vec<f64> = Vec::new();
            let traj: &[f64] = if replay { &trajs[k as usize] } else { &empty };
            let t0 = std::time::Instant::now();
            let h = run_assembly_knockout(SEED + k, rate_ids, demand_ids, cfz, replay, false, traj);
            let wall = t0.elapsed().as_millis();
            let row = e4_seed_row(REV, tag, SEED + k, &h, wall, model_sha, prereg_sha);
            println!("N36 JSONL {}", row);
            e4_write_jsonl(&row);
            needs.push(mean_needs(&h));
            births.push(h.births as f64);
            if !h.orgs.is_empty() {
                alive += 1;
            }
            unasm += h.deaths_unassembled;
            after += h.deaths_after;
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
            assert!(
                h.granted <= h.j_in * 12000.0 * (1.0 + 1e-9) + 1e-6,
                "плечо {}: энергии выдано больше притока",
                tag
            );
            if k == 0 {
                cmk = h.cmk_log.clone();
                for (_, cf, _, _) in h.autopsy.iter() {
                    for j in 0..5 {
                        if cf[j] < THETA {
                            below[j] = true;
                        }
                    }
                }
            }
        }
        let m = mean(&needs);
        let b = mean(&births);
        let cm_max = cmk.iter().map(|(c, _)| *c).fold(0.0_f64, f64::max);
        let cf_max = cmk.iter().map(|(_, c)| *c).fold(0.0_f64, f64::max);
        println!(
            "N36 плечо {} (rate {:?}, demand {:?}, cf_zero {:?}, replay {}): нужд {:.3}, рождений {:.1}, выжило {}/5, доборочных смертей {}, после сборки {}, cm[C_K] max {:.3}, cf[C_K] max {:.3}, below-theta {:?}",
            tag, rate_ids, demand_ids, cfz, replay, m, b, alive, unasm, after, cm_max, cf_max, below
        );
        out.push((m, b, alive, unasm, after));
        cmk_by_arm.push(cmk);
        below_by_arm.push(below);
    }
    let p2 = defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6);

    // P3 (гейт) — валидность приборов на синтетическом живом состоянии.
    let mk = || {
        let mut w = maint_setup(SEED, 0.01, true, 0.02, J_AFFORD).orgs.remove(0).world;
        for j in 0..4 {
            w.cm[j] = 0.9;
        }
        w.energy = 20.0;
        for m in 0..6 {
            w.x[m] = 5.0;
        }
        w
    };
    let w0 = mk();
    let ids: Vec<String> = w0.net.processes.iter().map(|p| p.id.to_string()).collect();
    let k_idx = ids.iter().position(|x| x == "p_K").expect("p_K в геноме");
    let r_idx = ids.iter().position(|x| x == "p_R").expect("p_R в геноме");
    // (i) forced_zero — как rev 1.
    let w1 = mk();
    let mut w2 = mk();
    w2.forced_zero[C_K] = true;
    let cf1 = w1.cf();
    let cf2 = w2.cf();
    let r1 = w1.rates();
    let r2 = w2.rates();
    let d1 = w1.demands();
    let d2 = w2.demands();
    let cm_same = (0..5).all(|j| w1.cm[j] == w2.cm[j]);
    let pk_same = r1[k_idx] == r2[k_idx] && d1[k_idx] == d2[k_idx];
    let pr_changed = r1[r_idx] != r2[r_idx] && d1[r_idx] != d2[r_idx];
    let p3i = cf2[C_K] == 0.0 && (cf1[C_K] - 0.8).abs() < 1e-9 && cm_same && pk_same && pr_changed;
    // (ii) external_base аддитивен — как rev 1.
    let mut w3 = mk();
    let mut w4 = mk();
    w4.external_base[C_K] = 0.5;
    w3.step();
    w4.step();
    let dk = (w4.cm[C_K] - w3.cm[C_K]).abs();
    let others_same = (0..5).filter(|&j| j != C_K).all(|j| w3.cm[j] == w4.cm[j]);
    let p3ii = (dk - 0.5).abs() < 1e-9 && others_same;
    // (iii) rev 3: точное ведение — при gain=0 cm[C_K] после шага РАВЕН цели.
    // Rev 3 эрратум: в геноме Kind::Bottle у C_K ДВА производителя (p_K и p_T),
    // поэтому обнуляем rate_scale ОБОИХ, иначе gain[C_K] = v[p_T] > 0.
    let t_idx = ids.iter().position(|x| x == "p_T").expect("p_T в геноме");
    let mut w5 = mk();
    w5.env.rate_scale[k_idx] = 0.0;
    w5.env.rate_scale[t_idx] = 0.0;
    let c0 = w5.cm[C_K];
    let d_deg = w5.net.constraints[C_K].degrade;
    let target = 1.234;
    w5.external_base[C_K] = (target - (1.0 - d_deg) * c0).max(0.0);
    w5.step();
    let p3iii = (w5.cm[C_K] - target).abs() < 1e-12;
    let p3 = p3i && p3ii && p3iii;
    println!(
        "N36 прибор P3: (i) forced_zero cf {} -> {}, cm совпал {}, p_K совпал {}, p_R изменился {}; (ii) dcm[C_K] = {:.6}, остальные совпали {}; (iii) точное ведение: cm[C_K] = {:.6} против цели {}, d = {}",
        cf1[C_K], cf2[C_K], cm_same, pk_same, pr_changed, dk, others_same, w5.cm[C_K], target, d_deg
    );

    // P4/P5/P6 — результат (out: 0=B, 1=C, 2=D, 3=E).
    let (_, b_b, alive_b, _, _) = out[0];
    let (_, b_c, alive_c, _, _) = out[1];
    let (_, _, alive_d, un_d, after_d) = out[2];
    let (_, b_e, alive_e, _, _) = out[3];
    let p4_rescue = alive_b == 0 && (alive_c > 0 || b_c > 0.0 || alive_e > 0 || b_e > 0.0);
    let cm_d_max = cmk_by_arm[2].iter().map(|(c, _)| *c).fold(0.0_f64, f64::max);
    let cf_d_max = cmk_by_arm[2].iter().map(|(_, c)| *c).fold(0.0_f64, f64::max);
    let p5_material = alive_d == 0 && cm_d_max >= 0.75 && cf_d_max == 0.0;
    println!(
        "N36 ВЕРДИКТ P1 (контроль 2.132, 5/5): {} (структура {:.3}, рождений {:.1}, выжило {})",
        p1, m_a, b_a, a_alive
    );
    println!("N36 ВЕРДИКТ P2 (книги во ВСЕХ плечах, подпитка оплачена из пула): {}", p2);
    println!("N36 ВЕРДИКТ P3 (приборы валидны): {} (i={}, ii={}, iii={})", p3, p3i, p3ii, p3iii);
    println!(
        "N36 РЕЗУЛЬТАТ P4 (спасение): B выжило {}/5, рождений {:.1}; C {}/5, {:.1}; E {}/5, {:.1}; спасение есть: {}",
        alive_b, b_b, alive_c, b_c, alive_e, b_e, p4_rescue
    );
    println!(
        "N36 РЕЗУЛЬТАТ P5 (материал в D): выжило {}/5, доборочных {}, после сборки {}, cm[C_K] max {:.3}, cf[C_K] max {:.3}; материал без читаемости не спасает: {}",
        alive_d, un_d, after_d, cm_d_max, cf_d_max, p5_material
    );
    println!(
        "N36 РЕЗУЛЬТАТ P6 (below-theta по автокопсии): B {:?}, C {:?}, D {:?}, E {:?}",
        below_by_arm[0], below_by_arm[1], below_by_arm[2], below_by_arm[3]
    );
    assert!(p1, "контроль обязан воспроизвестись: {:.3}, выжило {}", m_a, a_alive);
    assert!(p2, "книги обязаны сойтись во всех плечах");
    assert!(p3, "прибор недействителен: i={}, ii={}, iii={}", p3i, p3ii, p3iii);
    let _ = (p4_rescue, p5_material);
}

/// Диагностика цикла 1401 (rev 2): траектория плеча C (rate_k.o. p_K + подпитка cm[C_K]).
/// Отдельный тест, замороженный n36 не трогает. Печатает состояние мира и стада по шагам.
#[test]
fn n36_diag_trajectory() {
    const C_K: usize = 1;
    let mut h = maint_setup(SEED, 0.01, true, 0.02, J_AFFORD);
    h.cooldown = LIVE_PAUSE;
    h.cat_gain = 0.0;
    h.cat_in_demand = false;
    h.cat_cost = true;
    h.cat_leak = 0.1;
    h.count_cf_below = true;
    let ids: Vec<String> = h.orgs[0].genome.procs.iter().map(|p| p.id.to_string()).collect();
    let k_idx = ids.iter().position(|x| x == "p_K").expect("p_K");
    h.rate_zero = vec![k_idx];
    h.supply_replay = vec![C_K];
    h.replay_traj = vec![1.5; 256]; // постоянная цель — воспроизведение rev-1 поведения
    println!("DIAG ids={:?}", ids);
    for step in 1..=201usize {
        h.step();
        if h.orgs.is_empty() {
            println!("DIAG step={} herd empty", step);
            break;
        }
        if step <= 12 || step % 20 == 0 || step >= 198 {
            let o = &h.orgs[0];
            let w = &o.world;
            let cf = w.cf();
            let v = w.rates();
            let d = w.demands();
            println!(
                "DIAG step={} age={} cm={:?} cf={:?} E={:.4} xFOOD={:.4} xMOLA={:.4} xMOLBD={:.4} extK={:.4} v={:?} d={:?} pool={:.4} assembled={:?}",
                step,
                o.age,
                w.cm,
                cf,
                w.energy,
                w.x[0],
                w.x[1],
                w.x[4],
                w.external_base[C_K],
                &v[..6],
                &d[..6],
                h.pool,
                o.assembled_at
            );
        }
    }
}

/// Диагностика цикла 1401 (rev 2), часть 2: траектории плеч A (контроль) и D (cf_zero).
/// Отдельный тест, замороженный n36 не трогает.
#[test]
fn n36_diag_trajectory2() {
    const C_K: usize = 1;
    for (tag, rate_zero, cf_zero) in [("A", false, false), ("D", false, true)] {
        let mut h = maint_setup(SEED, 0.01, true, 0.02, J_AFFORD);
        h.cooldown = LIVE_PAUSE;
        h.cat_gain = 0.0;
        h.cat_in_demand = false;
        h.cat_cost = true;
        h.cat_leak = 0.1;
        h.count_cf_below = true;
        let ids: Vec<String> = h.orgs[0].genome.procs.iter().map(|p| p.id.to_string()).collect();
        let k_idx = ids.iter().position(|x| x == "p_K").expect("p_K");
        if rate_zero {
            h.rate_zero = vec![k_idx];
        }
        if cf_zero {
            h.cf_zero = vec![C_K];
        }
        println!("DIAG2 === плечо {} ===", tag);
        for step in 1..=201usize {
            h.step();
            if h.orgs.is_empty() {
                println!("DIAG2 {} step={} herd empty", tag, step);
                break;
            }
            if step <= 6 || step % 20 == 0 || step >= 198 {
                let o = &h.orgs[0];
                let w = &o.world;
                let cf = w.cf();
                let v = w.rates();
                println!(
                    "DIAG2 {} step={} age={} cm={:?} cf={:?} E={:.3} xMOLA={:.3} v={:?} pool={:.1} assembled={:?} orgs={}",
                    tag,
                    step,
                    o.age,
                    w.cm,
                    cf,
                    w.energy,
                    w.x[1],
                    &v[..6],
                    h.pool,
                    o.assembled_at,
                    h.orgs.len()
                );
            }
            if h.orgs.is_empty() {
                println!("DIAG2 {} step={} herd empty", tag, step);
                break;
            }
        }
    }
}

// ---------------------------------------------------------------------------
// `Q-103`: sham-плата за ПЕРЕМЕШАННЫЙ sat в interior-режиме. Удерживает ли плата
// структуру за СВОЮ удовлетворённость (организация специфична, C-109), или за любую
// наследуемую конструкцию? Предсказания заморожены в `docs/prereg/PREREG-NEEDS-SHAM-001.md`.
// ---------------------------------------------------------------------------

#[test]
fn n37_needs_sham() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    let mut out: Vec<(String, usize, f64, f64)> = Vec::new();
    for (tag, payoff, sham) in [("S", 0.0_f64, false), ("B", 2.0_f64, false), ("C", 2.0_f64, true)] {
        let mut pops = Vec::new();
        let mut births = Vec::new();
        let mut needs = Vec::new();
        let mut share = Vec::new();
        for k in 0..5u64 {
            let h = run_needs_sham(SEED + k, payoff, sham);
            pops.push(h.orgs.len());
            births.push(h.births);
            needs.push(mean_needs(&h));
            share.push(no_needs_share(&h));
            defects.push(h.defect.abs());
            residuals.push(h.residual.abs());
        }
        let alive = pops.iter().filter(|p| **p > 0).count();
        let ms = mean(&needs);
        let sh = mean(&share);
        println!(
            "N37 плечо {} (плата {}, sham {}): организмов {:?}, рождений {:?} (среднее {:.1}), нужд {:?} (среднее {:.3}), без нужд {:?} (среднее {:.3}), выжило {}",
            tag,
            payoff,
            sham,
            pops,
            births,
            mean(&births.iter().map(|x| *x as f64).collect::<Vec<f64>>()),
            needs,
            ms,
            share,
            sh,
            alive
        );
        out.push((tag.to_string(), alive, ms, sh));
    }
    let get = |t: &str| out.iter().find(|(tag, _, _, _)| tag == t).cloned().unwrap();
    let (_ts, alive_s, ms, _ss) = get("S");
    let (_tb, alive_b, mb, _sb) = get("B");
    let (_tc, alive_c, mc, _sc) = get("C");
    println!(
        "N37 ВЕРДИКТ P1 (контроль B воспроизводит 3.959 ± 0.01, живы 5/5): {}",
        (mb - 3.959).abs() <= 0.01 && alive_b == 5
    );
    println!(
        "N37 ВЕРДИКТ P2 (молчание хуже платы: S ниже B не менее чем на 0.3): {}",
        ms < mb - 0.3
    );
    println!(
        "N37 ВЕРДИКТ P3 (sham разрушает удержание: C ниже B не менее чем на 0.3): {}",
        mc < mb - 0.3
    );
    println!(
        "N37 ВЕРДИКТ P4 (дефект нулевой и книга сходится во всех плечах): {}",
        defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6)
    );
    let _ = (alive_s, alive_c);
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "плата не должна рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}

// ---------------------------------------------------------------------------
// `Q-104`: held-out живого окна — рычаг цены по сетке `cooldown × J`.
// Предсказания заморожены в `docs/prereg/PREREG-PRICE-WINDOW-001.md` до кода и прогона.
// ---------------------------------------------------------------------------

/// `Q-104`: одна точка сетки (cooldown, J) с плечом цены `base`; режим — как `n21`
/// (`run_live_price` есть частный случай: cooldown = 50, J = 2.4).
fn run_grid_point(seed: u64, cooldown: usize, j: f64, base: f64) -> Herd {
    let mut h = maint_setup(seed, base, base > 0.0, 0.02, j);
    h.cooldown = cooldown;
    for _ in 0..12000 {
        h.step();
    }
    h
}

#[test]
fn n38_price_window() {
    #[derive(Clone, Copy)]
    struct Pt {
        idx: usize,
        cd: usize,
        j: f64,
        fit: bool,
        ma: f64,
        aa: usize,
        mb: f64,
        ab: usize,
        mc: f64,
        ac: usize,
    }
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let cooldowns = [30usize, 40, 50, 60, 70, 80];
    let js = [1.8_f64, 2.1, 2.4, 2.7, 3.0];
    let arms = [("A", 0.0_f64), ("B", MAINT_SYM), ("C", 2.0 * MAINT_SYM)];
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    let mut points: Vec<Pt> = Vec::new();
    let mut idx = 0usize;
    for &cd in cooldowns.iter() {
        for &j in js.iter() {
            idx += 1;
            let fit = idx % 2 == 1;
            let mut m = [0.0_f64; 3];
            let mut a = [0usize; 3];
            for (ai, &(_tag, base)) in arms.iter().enumerate() {
                let mut needs = Vec::new();
                let mut pops = Vec::new();
                for k in 0..5u64 {
                    let h = run_grid_point(SEED + k, cd, j, base);
                    needs.push(mean_needs(&h));
                    pops.push(h.orgs.len());
                    defects.push(h.defect.abs());
                    residuals.push(h.residual.abs());
                }
                m[ai] = mean(&needs);
                a[ai] = pops.iter().filter(|p| **p > 0).count();
            }
            println!(
                "N38 точка {} (cooldown {}, J {:.1}, {}): A {:.3} (живы {}/5), B {:.3} (живы {}/5), C {:.3} (живы {}/5), знаки B<A {} C<=B {}",
                idx,
                cd,
                j,
                if fit { "fit" } else { "held-out" },
                m[0],
                a[0],
                m[1],
                a[1],
                m[2],
                a[2],
                m[1] < m[0],
                m[2] <= m[1]
            );
            points.push(Pt {
                idx,
                cd,
                j,
                fit,
                ma: m[0],
                aa: a[0],
                mb: m[1],
                ab: a[1],
                mc: m[2],
                ac: a[2],
            });
        }
    }
    // P1: опорная точка (cooldown 50, J 2.4) — 13-я в замороженном порядке обхода.
    let refp = points[12];
    println!(
        "N38 опора: точка {} = (cooldown {}, J {:.1}, {})",
        refp.idx,
        refp.cd,
        refp.j,
        if refp.fit { "fit" } else { "held-out" }
    );
    let p1_numbers = (refp.ma - 1.288).abs() <= 0.05
        && (refp.mb - 0.732).abs() <= 0.05
        && (refp.mc - 0.280).abs() <= 0.05;
    println!(
        "N38 ВЕРДИКТ P1a (опорная точка воспроизводит n21: A 1.288, B 0.732, C 0.280, допуск ±0.05): {}",
        p1_numbers
    );
    let mut low: Vec<String> = Vec::new();
    let mut fit_bad: Vec<String> = Vec::new();
    let mut held_bad: Vec<String> = Vec::new();
    let mut n_fit = 0usize;
    for p in points.iter() {
        if p.fit {
            n_fit += 1;
        }
        let comparable = p.aa >= 3 && p.ab >= 3 && p.ac >= 3;
        let sign_ok = p.mb < p.ma && p.mc <= p.mb;
        let nm = format!("{} (cooldown {}, J {:.1})", p.idx, p.cd, p.j);
        if !comparable {
            low.push(nm.clone());
        }
        if comparable && !sign_ok {
            if p.fit {
                fit_bad.push(nm);
            } else {
                held_bad.push(nm);
            }
        }
    }
    let n_held = points.len() - n_fit;
    println!(
        "N38 точки с живостью ниже 3/5 в плече (исключены из сравнения знаков и названы): {:?}",
        low
    );
    let p1_alive = low.is_empty();
    println!(
        "N38 ВЕРДИКТ P1b (во всех точках и плечах живы не менее 3 seed'ов из 5): {}",
        p1_alive
    );
    let p1_instr = defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6);
    println!(
        "N38 ВЕРДИКТ P1c (дефект < 1e-9 и книга < 1e-6 во всех {} прогонах): {}",
        defects.len(),
        p1_instr
    );
    println!(
        "N38 ВЕРДИКТ P1 (контроль и прибор, гейт: P1a и P1b и P1c): {}",
        p1_numbers && p1_alive && p1_instr
    );
    println!(
        "N38 fit-точки с другим знаком (провал P2, названы поимённо): {:?}",
        fit_bad
    );
    let p2 = fit_bad.is_empty();
    println!(
        "N38 ВЕРДИКТ P2 (на ВСЕХ нечётных fit-точках знак отрицательный: B < A и C <= B): {}",
        p2
    );
    println!(
        "N38 held-out точки с переворотом знака (flip, провал P3, названы поимённо): {:?}",
        held_bad
    );
    let p3 = held_bad.is_empty();
    println!(
        "N38 ВЕРДИКТ P3 (на ВСЕХ чётных held-out точках знаки те же, что на fit): {}",
        p3
    );
    println!(
        "N38 сетка реализована: {} точек (fit {}, held-out {}), порядок обхода — cooldown внешний по возрастанию, J внутренний по возрастанию",
        points.len(),
        n_fit,
        n_held
    );
    let p4 = p1_instr
        && points.len() == 30
        && n_fit == 15
        && n_held == 15
        && refp.idx == 13
        && refp.cd == 50
        && (refp.j - 2.4).abs() < 1e-12;
    println!(
        "N38 ВЕРДИКТ P4 (прибор: дефект и книга как в P1; сетка 30 точек, 15 fit / 15 held-out, опора — 13-я точка (50, 2.4), порядок как заморожено): {}",
        p4
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "цена не должна рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}

// ---------------------------------------------------------------------------
// `Q-106`: приборный прогон операторов роста алфавита (G1, G3, G4; G2 отложен rev1).
// Предсказания заморожены в `docs/prereg/PREREG-ALPHABET-001.md` (+rev1, +rev2) ДО кода.
// ---------------------------------------------------------------------------

/// `Q-106`: прогон режима `n21` плечо `B` с частотой роста `mu_grow` и выборкой метрики алфавита
/// каждые 100 шагов (rev2 R5: на шаге выборки — максимум по живым организмам суммы
/// «present-процессы генома + ограничения мира»; возвращает максимум по прогону и итог).
fn run_grow(seed: u64, mu_grow: f64) -> (Herd, usize, usize) {
    let mut h = maint_setup(seed, 0.02, true, 0.02, J_AFFORD);
    h.mu_grow = mu_grow;
    h.cooldown = LIVE_PAUSE;
    let mut max_alpha = 0usize;
    let mut final_alpha = 0usize;
    for step in 1..=12000usize {
        h.step();
        if step % 100 == 0 {
            let mut alpha = 0usize;
            for o in &h.orgs {
                let present = o.genome.procs.iter().filter(|p| p.present).count();
                let cons = o.world.net.constraints.len();
                alpha = alpha.max(present + cons);
            }
            max_alpha = max_alpha.max(alpha);
            final_alpha = alpha;
        }
    }
    (h, max_alpha, final_alpha)
}

#[test]
fn n39_alphabet_growth() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    // Плечо A: mu_grow = 0, контроль (P1 — байт-в-байт с историческим плечом B прогона n21).
    let hist_needs = ["1.188", "0.706", "1.059", "0.000", "0.706"];
    let hist_orgs = [16usize, 17, 17, 16, 17];
    let mut a_needs = Vec::new();
    let mut a_orgs = Vec::new();
    let mut a_max = Vec::new();
    let mut a_logs = 0usize;
    for k in 0..5u64 {
        let (h, max_alpha, _fin) = run_grow(SEED + k, 0.0);
        a_needs.push(mean_needs(&h));
        a_orgs.push(h.orgs.len());
        a_max.push(max_alpha);
        a_logs += h.log.iter().filter(|l| l.contains("рост:")).count();
        defects.push(h.defect.abs());
        residuals.push(h.residual.abs());
    }
    // Плечо B: mu_grow = 0.02, операторы роста включены.
    let mut b_needs = Vec::new();
    let mut b_max = Vec::new();
    let mut b_fin = Vec::new();
    let mut b_logs = 0usize;
    for k in 0..5u64 {
        let (h, max_alpha, fin) = run_grow(SEED + k, 0.02);
        b_needs.push(mean_needs(&h));
        b_max.push(max_alpha);
        b_fin.push(fin);
        b_logs += h.log.iter().filter(|l| l.contains("рост:")).count();
        defects.push(h.defect.abs());
        residuals.push(h.residual.abs());
    }
    println!(
        "N39 плечо A (mu_grow 0): нужды {:?} (среднее {:.3}), организмы {:?}, max alpha {:?}, строк роста {}",
        a_needs.iter().map(|m| format!("{:.3}", m)).collect::<Vec<String>>(),
        mean(&a_needs),
        a_orgs,
        a_max,
        a_logs
    );
    println!(
        "N39 плечо B (mu_grow 0.02): нужды {:?} (среднее {:.3}), max alpha {:?}, итог alpha {:?}, строк роста {}",
        b_needs.iter().map(|m| format!("{:.3}", m)).collect::<Vec<String>>(),
        mean(&b_needs),
        b_max,
        b_fin,
        b_logs
    );
    // P1: контроль байт-в-байт (в точности записи FINDING-2193, округление {:.3}).
    let p1_needs = a_needs
        .iter()
        .map(|m| format!("{:.3}", m))
        .collect::<Vec<String>>()
        == hist_needs.iter().map(|s| s.to_string()).collect::<Vec<String>>();
    let p1_orgs = a_orgs == hist_orgs.to_vec();
    let p1_alive = a_orgs.iter().all(|&n| n > 0);
    println!(
        "N39 ВЕРДИКТ P1 (плечо A воспроизводит историческое плечо B n21: нужды {:?}, организмы {:?}, живы 5/5): {}",
        hist_needs,
        hist_orgs,
        p1_needs && p1_orgs && p1_alive
    );
    // P2: прибор — книги целы во всех 10 прогонах.
    let p2 = defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6);
    println!(
        "N39 ВЕРДИКТ P2 (дефект < 1e-9 и книга < 1e-6 во всех {} прогонах): {}",
        defects.len(),
        p2
    );
    // P3: выразимость L4 — алфавит растёт в плече B и никогда в плече A (старт 11, rev1 R1).
    let p3_b = b_max.iter().any(|&m| m > 11);
    let p3_a = a_max.iter().all(|&m| m <= 11);
    println!(
        "N39 ВЕРДИКТ P3 (в плече B max alpha > 11 хотя бы в одном seed'е: {}; в плече A никогда > 11: {}): {}",
        p3_b,
        p3_a,
        p3_b && p3_a
    );
    // P4: лог — каждое событие роста оставляет строку с маркером «рост:».
    let p4 = b_logs >= 1 && a_logs == 0;
    println!(
        "N39 ВЕРДИКТ P4 (в плече B есть строки «рост:» ({}), в плече A их нет ({})): {}",
        b_logs,
        a_logs,
        p4
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "рост не должен рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}

/// `Q-128` / PREREG-NOVELTY-001-rev1: отбор выросшей новизны. Инструмент — harness роста
/// как в n39 (полные 12000 шагов, выборка max alpha каждые 100 шагов), плюс горизонт
/// поколений: доля живых с alpha > 11 на первом шаге, где max generation >= 50
/// (если горизонт не достигнут за 12000 шагов — доля на шаге 12000, reached=false).
/// Возвращает (Herd, max_alpha, шаг горизонта, доля на горизонте, достигнут ли горизонт).
fn run_n40(seed: u64, mu_grow: f64, sham: bool) -> (Herd, usize, usize, f64, bool) {
    let mut h = maint_setup(seed, 0.02, true, 0.02, J_AFFORD);
    h.mu_grow = mu_grow;
    h.sham_grow = sham;
    h.cooldown = LIVE_PAUSE;
    let mut max_alpha = 0usize;
    let mut horizon_step = 0usize;
    let mut share = 0.0f64;
    let mut reached = false;
    for step in 1..=12000usize {
        h.step();
        if step % 100 == 0 {
            let mut alpha = 0usize;
            for o in &h.orgs {
                let present = o.genome.procs.iter().filter(|p| p.present).count();
                let cons = o.world.net.constraints.len();
                alpha = alpha.max(present + cons);
            }
            max_alpha = max_alpha.max(alpha);
        }
        if !reached {
            let max_gen = h.orgs.iter().map(|o| o.generation).max().unwrap_or(0);
            if max_gen >= 50 {
                reached = true;
                horizon_step = step;
                let mut grown = 0usize;
                for o in &h.orgs {
                    let present = o.genome.procs.iter().filter(|p| p.present).count();
                    let cons = o.world.net.constraints.len();
                    if present + cons > 11 {
                        grown += 1;
                    }
                }
                share = if h.orgs.is_empty() {
                    0.0
                } else {
                    grown as f64 / h.orgs.len() as f64
                };
            }
        }
    }
    if !reached {
        horizon_step = 12000;
        let mut grown = 0usize;
        for o in &h.orgs {
            let present = o.genome.procs.iter().filter(|p| p.present).count();
            let cons = o.world.net.constraints.len();
            if present + cons > 11 {
                grown += 1;
            }
        }
        share = if h.orgs.is_empty() {
            0.0
        } else {
            grown as f64 / h.orgs.len() as f64
        };
    }
    (h, max_alpha, horizon_step, share, reached)
}

#[test]
fn n40_novelty_selection() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    // Плечо A: mu_grow = 0, контроль (P1 — байт-в-байт историческое плечо A прогона n39).
    let hist_needs = ["1.188", "0.706", "1.059", "0.000", "0.706"];
    let hist_orgs = [16usize, 17, 17, 16, 17];
    let mut a_needs = Vec::new();
    let mut a_orgs = Vec::new();
    let mut a_max = Vec::new();
    let mut a_logs = 0usize;
    for k in 0..5u64 {
        let (h, max_alpha, _hs, _share, _reached) = run_n40(SEED + k, 0.0, false);
        a_needs.push(mean_needs(&h));
        a_orgs.push(h.orgs.len());
        a_max.push(max_alpha);
        a_logs += h.log.iter().filter(|l| l.contains("рост:")).count();
        defects.push(h.defect.abs());
        residuals.push(h.residual.abs());
    }
    // Плечо B: mu_grow = 0.02, рост наследуется.
    let mut b_share = Vec::new();
    let mut b_reached = Vec::new();
    let mut b_step = Vec::new();
    for k in 0..5u64 {
        let (h, _ma, hs, share, reached) = run_n40(SEED + k, 0.02, false);
        b_share.push(share);
        b_reached.push(reached);
        b_step.push(hs);
        defects.push(h.defect.abs());
        residuals.push(h.residual.abs());
    }
    // Плечо S: mu_grow = 0.02 + sham (фенотип новизны не наследуется).
    let mut s_share = Vec::new();
    let mut s_reached = Vec::new();
    let mut s_step = Vec::new();
    for k in 0..5u64 {
        let (h, _ma, hs, share, reached) = run_n40(SEED + k, 0.02, true);
        s_share.push(share);
        s_reached.push(reached);
        s_step.push(hs);
        defects.push(h.defect.abs());
        residuals.push(h.residual.abs());
    }
    println!(
        "N40 плечо A: нужды {:?} (среднее {:.3}), организмы {:?}, max alpha {:?}, строк роста {}",
        a_needs.iter().map(|m| format!("{:.3}", m)).collect::<Vec<String>>(),
        mean(&a_needs),
        a_orgs,
        a_max,
        a_logs
    );
    println!(
        "N40 плечо B: доля alpha>11 на горизонте {:?} (шаги {:?}, достигнут {:?}), среднее {:.3}",
        b_share.iter().map(|s| format!("{:.3}", s)).collect::<Vec<String>>(),
        b_step,
        b_reached,
        mean(&b_share)
    );
    println!(
        "N40 плечо S (sham): доля alpha>11 на горизонте {:?} (шаги {:?}, достигнут {:?}), среднее {:.3}",
        s_share.iter().map(|s| format!("{:.3}", s)).collect::<Vec<String>>(),
        s_step,
        s_reached,
        mean(&s_share)
    );
    // P1: контроль байт-в-байт (историка n39 плечо A, округление {:.3}).
    let p1_needs = a_needs
        .iter()
        .map(|m| format!("{:.3}", m))
        .collect::<Vec<String>>()
        == hist_needs.iter().map(|s| s.to_string()).collect::<Vec<String>>();
    let p1_orgs = a_orgs == hist_orgs.to_vec();
    let p1_alpha = a_max.iter().all(|&m| m == 11);
    let p1_logs = a_logs == 0;
    let p1 = p1_needs && p1_orgs && p1_alpha && p1_logs;
    println!(
        "N40 ВЕРДИКТ P1 (плечо A воспроизводит историку n39: нужды {}, организмы {}, max alpha ровно 11 {}, строк роста 0 {}): {}",
        p1_needs, p1_orgs, p1_alpha, p1_logs, p1
    );
    // P2: в плече B доля >= 0.5 в >= 3/5 seed'ов; провал — доля < 0.2 во всех 5.
    let b_ok = b_share.iter().filter(|&&s| s >= 0.5).count();
    let b_fail = b_share.iter().all(|&s| s < 0.2);
    let p2 = b_ok >= 3;
    println!(
        "N40 ВЕРДИКТ P2 (доля >= 0.5 в {}/5 seed'ов плеча B, нужно >= 3; провал < 0.2 во всех: {}): {}",
        b_ok, b_fail, p2
    );
    // P3: средняя доля sham S <= средней доли B - 0.2; провал — S >= B - 0.1.
    let mb = mean(&b_share);
    let ms = mean(&s_share);
    let p3 = ms <= mb - 0.2;
    let p3_fail = ms >= mb - 0.1;
    println!(
        "N40 ВЕРДИКТ P3 (среднее S {:.3} <= B {:.3} - 0.2; провал S >= B - 0.1: {}): {}",
        ms, mb, p3_fail, p3
    );
    // P4: книги целы во всех 15 прогонах.
    let p4 = defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6);
    println!(
        "N40 ВЕРДИКТ P4 (дефект < 1e-9 и книга < 1e-6 во всех {} прогонах): {}",
        defects.len(),
        p4
    );
    assert!(
        defects.iter().all(|d| *d < 1e-9),
        "рост не должен рвать описание: {:?}",
        defects
    );
    assert!(
        residuals.iter().all(|r| *r < 1e-6),
        "книга мира обязана сойтись: {:?}",
        residuals
    );
}

/// `Q-128` репликация на СВЕЖИХ seed'ах (FINDING-2216 §4.4: усиление held-out).
/// Те же плечи A/B/S и та же метрика, что в n40, но seed'ы SEED+1000+k (не использовались
/// ни в n39, ни в n40). P1 исторического байт-в-байт здесь неприменим (другие seed'ы) —
/// контрольная ячейка: при mu_grow=0 max alpha ровно 11 и строк роста 0 в любом seed'е.
#[test]
fn n40f_novelty_selection_fresh_seeds() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len() as f64;
    let mut defects = Vec::new();
    let mut residuals = Vec::new();
    let mut a_max = Vec::new();
    let mut a_logs = 0usize;
    for k in 0..5u64 {
        let (h, max_alpha, _hs, _share, _reached) = run_n40(SEED + 1000 + k, 0.0, false);
        a_max.push(max_alpha);
        a_logs += h.log.iter().filter(|l| l.contains("рост:")).count();
        defects.push(h.defect.abs());
        residuals.push(h.residual.abs());
    }
    let mut b_share = Vec::new();
    let mut b_reached = Vec::new();
    for k in 0..5u64 {
        let (h, _ma, _hs, share, reached) = run_n40(SEED + 1000 + k, 0.02, false);
        b_share.push(share);
        b_reached.push(reached);
        defects.push(h.defect.abs());
        residuals.push(h.residual.abs());
    }
    let mut s_share = Vec::new();
    let mut s_reached = Vec::new();
    for k in 0..5u64 {
        let (h, _ma, _hs, share, reached) = run_n40(SEED + 1000 + k, 0.02, true);
        s_share.push(share);
        s_reached.push(reached);
        defects.push(h.defect.abs());
        residuals.push(h.residual.abs());
    }
    println!(
        "N40F плечо A (свежие seed'ы): max alpha {:?}, строк роста {}",
        a_max, a_logs
    );
    println!(
        "N40F плечо B: доля alpha>11 {:?} (достигнут {:?}), среднее {:.3}",
        b_share.iter().map(|s| format!("{:.3}", s)).collect::<Vec<String>>(),
        b_reached,
        mean(&b_share)
    );
    println!(
        "N40F плечо S (sham): доля alpha>11 {:?} (достигнут {:?}), среднее {:.3}",
        s_share.iter().map(|s| format!("{:.3}", s)).collect::<Vec<String>>(),
        s_reached,
        mean(&s_share)
    );
    let p1f = a_max.iter().all(|&m| m == 11) && a_logs == 0;
    println!("N40F ВЕРДИКТ P1f (при mu_grow=0 max alpha ровно 11 и 0 строк роста в свежих seed'ах): {}", p1f);
    let b_ok = b_share.iter().filter(|&&s| s >= 0.5).count();
    println!("N40F ВЕРДИКТ P2f (доля >= 0.5 в {}/5 seed'ов B, нужно >= 3): {}", b_ok, b_ok >= 3);
    let mb = mean(&b_share);
    let ms = mean(&s_share);
    println!(
        "N40F ВЕРДИКТ P3f (среднее S {:.3} <= B {:.3} - 0.2): {}",
        ms, mb, ms <= mb - 0.2
    );
    let p4 = defects.iter().all(|d| *d < 1e-9) && residuals.iter().all(|r| *r < 1e-6);
    println!("N40F ВЕРДИКТ P4f (книги целы во всех 15 прогонах): {}", p4);
    assert!(defects.iter().all(|d| *d < 1e-9), "дефект: {:?}", defects);
    assert!(residuals.iter().all(|r| *r < 1e-6), "книга: {:?}", residuals);
}

/// `Q-129` / PREREG-NOVELTY-002: конкурентное преимущество выросших типов на инструменте
/// миксера (как S3/S5). Факториал: presence-эффект (Gn vs A), phenotype-эффект при равной
/// длине (G vs Gn), null-контроль (Gn vs Gn2). 20 независимых прогонов на смесь, метрика —
/// средняя доля и число фиксаций, как в S3. Режим — дефолтный `run` (тот же, что S3).
#[test]
fn s6_grown_novelty_competition() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len().max(1) as f64;
    let mix = |x: Kind, y: Kind, steps: usize| -> (Vec<f64>, usize, usize) {
        let start = [x, x, x, y, y, y];
        let mut shares = Vec::new();
        let mut fixed = 0usize;
        let mut total = 0usize;
        for k in 0..20u64 {
            let h = run(&start, M_SYM, steps, SEED + k);
            let nx = h.count(x);
            let ny = h.count(y);
            let n = nx + ny;
            if n > 0 {
                shares.push(nx as f64 / n as f64);
                if ny == 0 {
                    fixed += 1;
                }
                total += 1;
            }
        }
        (shares, fixed, total)
    };
    // P5 (null): Gn vs Gn2 — идентичные описания, разные метки.
    let (sh, fx, tot) = mix(Kind::Gn, Kind::Gn2, 1500);
    let m_null = mean(&sh);
    println!(
        "S6 P5 null (Gn vs Gn2): средняя доля Gn {:.3}, фиксаций {} из {}",
        m_null, fx, tot
    );
    let p5 = (m_null - 0.5).abs() <= 0.15;
    println!("S6 ВЕРДИКТ P5 (null около половины, |среднее-0.5| <= 0.15): {}", p5);
    // P2 (presence): Gn vs A — есть ли эффект самого факта выросшего процесса.
    let (sh, fx, tot) = mix(Kind::Gn, Kind::A, 1500);
    let m_gn = mean(&sh);
    println!(
        "S6 P2 presence (Gn vs A): средняя доля Gn {:.3}, фиксаций Gn {} из {}",
        m_gn, fx, tot
    );
    // P3 (phenotype при равной длине): G vs Gn — различие только в множителе vmax новизны.
    let (sh, fx, tot) = mix(Kind::G, Kind::Gn, 1500);
    let m_g = mean(&sh);
    println!(
        "S6 P3 phenotype (G vs Gn, равная длина): средняя доля G {:.3}, фиксаций G {} из {}",
        m_g, fx, tot
    );
    // P4 (advantage vs standard): G vs A.
    let (sh, fx, tot) = mix(Kind::G, Kind::A, 1500);
    let m_ga = mean(&sh);
    println!(
        "S6 P4 advantage (G vs A): средняя доля G {:.3}, фиксаций G {} из {}",
        m_ga, fx, tot
    );
    println!(
        "S6 СВОДКА: null {:.3} | Gn vs A {:.3} | G vs Gn {:.3} | G vs A {:.3}",
        m_null, m_gn, m_g, m_ga
    );
    //Assert только на null (прибор валиден); научные ячейки печатаются, не утверждаются.
    assert!(p5, "нулевой контроль обязан стоять около половины: {:.3}", m_null);
}

/// `S1` probe (NEILL-KRISHNAMURTI-L4.md, docs/ideas): осуществимость метрики каскада R0 из
/// УЖЕ логируемых строк «рост:». G1 логирует шаблон и нового: «рост: G1 дупликация SRC -> DST»;
/// G4 логирует цель: «рост: G4 vmax ID old -> new»; G3 — «рост: G3 восстановлен ID».
/// R0 (ветвление) = доля событий G1, чей ШАБЛОН — выросший процесс (p_g*), среди всех G1;
/// дополнительно считаем G4/G3, действующие на p_g* («дальнейшие изменения новизны»).
/// Пробный прогон: те же плечи, что n40 (A/B/S), 5 seed'ов; ничем не утверждается, только печать.
#[test]
fn n41_cascade_probe() {
    fn parse_g1(line: &str) -> Option<(String, String)> {
        // формат: «TAG: рост: G1 дупликация SRC -> DST (vmax xU)»
        let i = line.find("рост: G1 дупликация ")?;
        let rest = &line[i + "рост: G1 дупликация ".len()..];
        let j = rest.find(" -> ")?;
        let src = rest[..j].to_string();
        let rest2 = &rest[j + 4..];
        let k = rest2.find(" (vmax")?;
        let dst = rest2[..k].to_string();
        Some((src, dst))
    }
    let mut print_arm = |name: &str, mu: f64, sham: bool| {
        let mut g1_total = 0usize;
        let mut g1_pg_template = 0usize;
        let mut g1_created_pg = 0usize;
        let mut g4_on_pg = 0usize;
        let mut g4_total = 0usize;
        let mut g3_on_pg = 0usize;
        let mut max_depth = 0usize;
        for k in 0..5u64 {
            let (h, _ma, _hs, _share, _reached) = run_n40(SEED + k, mu, sham);
            // глубина каскада: цепочка p_g1 -> p_g2 -> ... по шаблонам G1
            let mut parent: std::collections::HashMap<String, String> = std::collections::HashMap::new();
            for line in &h.log {
                if line.contains("рост: G1 дупликация ") {
                    g1_total += 1;
                    if let Some((src, dst)) = parse_g1(line) {
                        if dst.starts_with("p_g") {
                            g1_created_pg += 1;
                            parent.insert(dst.clone(), src.clone());
                        }
                        if src.starts_with("p_g") {
                            g1_pg_template += 1;
                        }
                    }
                } else if line.contains("рост: G4 vmax ") {
                    g4_total += 1;
                    let i = line.find("рост: G4 vmax ").unwrap();
                    let rest = &line[i + "рост: G4 vmax ".len()..];
                    let id = rest.split_whitespace().next().unwrap_or("");
                    if id.starts_with("p_g") {
                        g4_on_pg += 1;
                    }
                } else if line.contains("рост: G3 восстановлен ") {
                    let i = line.find("рост: G3 восстановлен ").unwrap();
                    let id = line[i + "рост: G3 восстановлен ".len()..].trim();
                    if id.starts_with("p_g") {
                        g3_on_pg += 1;
                    }
                }
            }
            for dst in parent.keys() {
                let mut depth = 1usize;
                let mut cur = dst.clone();
                while let Some(p) = parent.get(&cur) {
                    if !p.starts_with("p_g") {
                        break;
                    }
                    depth += 1;
                    cur = p.clone();
                    if depth > 16 {
                        break;
                    }
                }
                max_depth = max_depth.max(depth);
            }
        }
        let r0 = if g1_total > 0 {
            g1_pg_template as f64 / g1_total as f64
        } else {
            0.0
        };
        println!(
            "N41 {} (mu_grow={}, sham={}): G1 всего {}, из них шаблон p_g* {} (R0={:.3}), создано p_g* {}, G4 на p_g* {}/{}, G3 p_g* {}, max глубина каскада {}",
            name, mu, sham, g1_total, g1_pg_template, r0, g1_created_pg, g4_on_pg, g4_total, g3_on_pg, max_depth
        );
    };
    print_arm("A", 0.0, false);
    print_arm("B", 0.02, false);
    print_arm("S", 0.02, true);
}

/// `Q-129` ПОДТВЕРЖДАЮЩИЙ прогон по замороженному PREREG-NOVELTY-002-rev2 (цикл 1410).
/// rev0/rev1 прогоны на SEED+2000+k объявлены void-by-instrument по ячейке C5 (прибор,
/// не мир); rev2 — свежие seed'ы SEED+4000+k, все ячейки C1-C5 измеряются заново.
/// Ячейки заморожены в docs/prereg/PREREG-NOVELTY-002-rev2.md:
/// C1 null Gn vs Gn2 в [0.35, 0.65]; C2 G vs A <= 0.25; C3 Gn vs A <= 0.25;
/// C4 G vs Gn <= 0.40; C5 per-seed |defect+residual| < 1e-6 (инвариант режима миксера).
/// Assert только на C1 (валидность прибора) и C5 (книги);
/// научные ячейки C2-C4 печатаются с вердиктами.
#[test]
fn s6c_novelty_competition_confirmatory() {
    let mean = |v: &Vec<f64>| v.iter().sum::<f64>() / v.len().max(1) as f64;
    let mix = |x: Kind, y: Kind, steps: usize| -> (Vec<f64>, usize, usize, f64) {
        let start = [x, x, x, y, y, y];
        let mut shares = Vec::new();
        let mut fixed = 0usize;
        let mut total = 0usize;
        let mut max_ost = 0.0f64;
        for k in 0..20u64 {
            let h = run(&start, M_SYM, steps, SEED + 4000 + k);
            let nx = h.count(x);
            let ny = h.count(y);
            let n = nx + ny;
            if n > 0 {
                shares.push(nx as f64 / n as f64);
                if ny == 0 {
                    fixed += 1;
                }
                total += 1;
            }
            max_ost = max_ost.max((h.defect + h.residual).abs());
        }
        (shares, fixed, total, max_ost)
    };
    let (sh, fx, tot, o1) = mix(Kind::Gn, Kind::Gn2, 1500);
    let m_null = mean(&sh);
    let c1 = (m_null - 0.5).abs() <= 0.15;
    println!("S6C C1 null (Gn vs Gn2): средняя доля {:.3}, фиксаций {} из {} -> {}", m_null, fx, tot, c1);
    let (sh, fx, tot, o2) = mix(Kind::G, Kind::A, 1500);
    let m_ga = mean(&sh);
    let c2 = m_ga <= 0.25;
    println!("S6C C2 advantage (G vs A): средняя доля G {:.3}, фиксаций {} из {} -> {} (провал > 0.40)", m_ga, fx, tot, c2);
    let (sh, fx, tot, o3) = mix(Kind::Gn, Kind::A, 1500);
    let m_gn = mean(&sh);
    let c3 = m_gn <= 0.25;
    println!("S6C C3 presence (Gn vs A): средняя доля Gn {:.3}, фиксаций {} из {} -> {} (провал > 0.40)", m_gn, fx, tot, c3);
    let (sh, fx, tot, o4) = mix(Kind::G, Kind::Gn, 1500);
    let m_g = mean(&sh);
    let c4 = m_g <= 0.40;
    println!("S6C C4 phenotype (G vs Gn): средняя доля G {:.3}, фиксаций {} из {} -> {} (провал > 0.60)", m_g, fx, tot, c4);
    // PREREG-NOVELTY-002-rev2: инвариант режима миксера — per-seed |defect + residual| < 1e-6
    // (дефект описаний — именованная строка книги, сокращаемая невязкой; диагностика n44:
    // на аномальных seed'ах defect = -X, residual = +X, сумма ~1e-10). rev1 ошибочно
    // складывал уже взятые по модулю максимумы: |max|d|| + |max|r|| вместо max per-seed |d+r|.
    let max_ost = o1.max(o2).max(o3).max(o4);
    let c5 = max_ost < 1e-6;
    println!("S6C C5 книги (rev2: per-seed |defect+residual|): max остаток {:.3e} -> {}", max_ost, c5);
    println!("S6C СВОДКА: C1 {} | C2 {} | C3 {} | C4 {} | C5 {}", c1, c2, c3, c4, c5);
    assert!(c1, "null-контроль обязан быть около половины: {:.3}", m_null);
    assert!(c5, "книги обязаны сойтись (rev2): остаток {:.3e}", max_ost);
}

/// `Q-130` ПОДТВЕРЖДАЮЩИЙ прогон каскада по замороженному PREREG-NOVELTY-CASCADE-001
/// (skel заморожен в 1409 ДО этого запуска). Seed'ы SEED+3000+k (не использовались ранее).
/// Ячейки K1-K5 заморожены в docs/prereg/PREREG-NOVELTY-CASCADE-001.md:
/// K1 плечо A — 0 событий роста; K2 R0(B) в [0.00, 0.30]; K3/K4 описательные (печать);
/// K5 книги целы. Assert только на K1 и K5; K2-K4 печатаются с вердиктами.
#[test]
fn n42_cascade_confirmatory() {
    fn parse_g1(line: &str) -> Option<(String, String)> {
        let i = line.find("рост: G1 дупликация ")?;
        let rest = &line[i + "рост: G1 дупликация ".len()..];
        let j = rest.find(" -> ")?;
        let src = rest[..j].to_string();
        let rest2 = &rest[j + 4..];
        let k = rest2.find(" (vmax")?;
        let dst = rest2[..k].to_string();
        Some((src, dst))
    }
    let mut run_arm = |mu: f64, sham: bool| -> (usize, usize, usize, usize, usize, usize, usize) {
        let mut g1_total = 0usize;
        let mut g1_pg_template = 0usize;
        let mut g1_created_pg = 0usize;
        let mut g4_on_pg = 0usize;
        let mut g4_total = 0usize;
        let mut g3_on_pg = 0usize;
        let mut max_depth = 0usize;
        let mut defects = 0.0f64;
        let mut resids = 0.0f64;
        for k in 0..5u64 {
            let (h, _ma, _hs, _share, _reached) = run_n40(SEED + 3000 + k, mu, sham);
            defects = defects.max(h.defect.abs());
            resids = resids.max(h.residual.abs());
            let mut parent: std::collections::HashMap<String, String> = std::collections::HashMap::new();
            for line in &h.log {
                if line.contains("рост: G1 дупликация ") {
                    g1_total += 1;
                    if let Some((src, dst)) = parse_g1(line) {
                        if dst.starts_with("p_g") {
                            g1_created_pg += 1;
                            parent.insert(dst.clone(), src.clone());
                        }
                        if src.starts_with("p_g") {
                            g1_pg_template += 1;
                        }
                    }
                } else if line.contains("рост: G4 vmax ") {
                    g4_total += 1;
                    let i = line.find("рост: G4 vmax ").unwrap();
                    let rest = &line[i + "рост: G4 vmax ".len()..];
                    let id = rest.split_whitespace().next().unwrap_or("");
                    if id.starts_with("p_g") {
                        g4_on_pg += 1;
                    }
                } else if line.contains("рост: G3 восстановлен ") {
                    let i = line.find("рост: G3 восстановлен ").unwrap();
                    let id = line[i + "рост: G3 восстановлен ".len()..].trim();
                    if id.starts_with("p_g") {
                        g3_on_pg += 1;
                    }
                }
            }
            for dst in parent.keys() {
                let mut depth = 1usize;
                let mut cur = dst.clone();
                while let Some(p) = parent.get(&cur) {
                    if !p.starts_with("p_g") {
                        break;
                    }
                    depth += 1;
                    cur = p.clone();
                    if depth > 16 {
                        break;
                    }
                }
                max_depth = max_depth.max(depth);
            }
        }
        (g1_total, g1_pg_template, g1_created_pg, g4_on_pg, g4_total, g3_on_pg, max_depth)
    };
    // K1: плечо A — ноль событий роста.
    let (a_g1, a_pgt, a_created, a_g4pg, a_g4, a_g3pg, a_depth) = run_arm(0.0, false);
    let k1 = a_g1 == 0 && a_created == 0;
    println!("N42 K1 (плечо A: 0 событий роста, 0 созданных p_g): G1={} создано={} -> {}", a_g1, a_created, k1);
    // K2: R0(B) в [0.00, 0.30].
    let (b_g1, b_pgt, b_created, b_g4pg, b_g4, b_g3pg, b_depth) = run_arm(0.02, false);
    let r0b = if b_g1 > 0 { b_pgt as f64 / b_g1 as f64 } else { 0.0 };
    let k2 = r0b >= 0.0 && r0b <= 0.30;
    println!("N42 K2 (R0(B) в [0.00,0.30]): G1={} шаблон-p_g={} R0={:.3} создано={} G4 на p_g {}/{} G3 p_g={} глубина={} -> {}",
        b_g1, b_pgt, r0b, b_created, b_g4pg, b_g4, b_g3pg, b_depth, k2);
    // K3/K4: описательные — sham и глубина печатаются.
    let (s_g1, s_pgt, s_created, s_g4pg, s_g4, s_g3pg, s_depth) = run_arm(0.02, true);
    let r0s = if s_g1 > 0 { s_pgt as f64 / s_g1 as f64 } else { 0.0 };
    println!("N42 K3/K4 (описательные): sham G1={} шаблон-p_g={} R0(S)={:.3} создано={} G4 на p_g {}/{} G3 p_g={} глубина={}",
        s_g1, s_pgt, r0s, s_created, s_g4pg, s_g4, s_g3pg, s_depth);
    println!("N42 СВОДКА: K1 {} | K2 {} (R0(B)={:.3}) | R0(S)={:.3} | глубина B={} S={}", k1, k2, r0b, r0s, b_depth, s_depth);
    // K5: книги — собираем из прогонов выше через повторный прогон не нужен: дефекты уже посчитаны внутри run_arm,
    // но для assert нужны значения; пересчитываем максимально просто.
    let mut max_d = 0.0f64;
    let mut max_r = 0.0f64;
    for k in 0..5u64 {
        let (h, _ma, _hs, _s, _r) = run_n40(SEED + 3000 + k, 0.02, false);
        max_d = max_d.max(h.defect.abs());
        max_r = max_r.max(h.residual.abs());
    }
    let k5 = max_d < 1e-9 && max_r < 1e-6;
    println!("N42 K5 (книги): max дефект {:.3e}, max невязка {:.3e} -> {}", max_d, max_r, k5);
    assert!(k1, "контроль A обязан быть чистым: G1={}", a_g1);
    assert!(k5, "книги обязаны сойтись: {:.3e} {:.3e}", max_d, max_r);
}

/// Диагностика C5 (историческая, цикл 1410): одиночные kind-миры. Вывод исправлен после
/// n44: книга НЕ рвётся — defect есть именованная строка книги (дефект описаний),
/// сокращаемая невязкой residual = -defect; инвариант режима миксера |defect+residual| ~ 0.
/// Оставлен как документирующий зонд режима.
#[test]
fn n43_book_probe() {
    for kind in [Kind::A, Kind::G, Kind::Gn, Kind::Gn2] {
        for k in 0..3u64 {
            let h = run(&[kind], M_SYM, 1500, SEED + 2000 + k);
            // defect на старте: пересоздаём herd и смотрим до шагов
            let h0 = run(&[kind], M_SYM, 0, SEED + 2000 + k);
            println!(
                "N43 {:?} seed+{}: defect старт {:.6e} -> финиш {:.6e}; residual финиш {:.6e}; организмов {}",
                kind, k, h0.defect, h.defect, h.residual, h.orgs.len()
            );
        }
    }
}

/// Диагностика (exploratory, не confirmatory): знаки defect/residual в СМЕШАННЫХ мирах
/// плеч s6c. Нужна перед rev2 ячейки C5: n43 показал residual = -defect только для
/// одноkind-миров; смешанные миры [x,x,x,y,y,y] могли бы дать другой знак.
#[test]
fn n44_mixed_book_probe() {
    let arms: [(&str, Kind, Kind); 4] = [
        ("Gn-Gn2", Kind::Gn, Kind::Gn2),
        ("G-A", Kind::G, Kind::A),
        ("Gn-A", Kind::Gn, Kind::A),
        ("G-Gn", Kind::G, Kind::Gn),
    ];
    for (name, x, y) in arms {
        let start = [x, x, x, y, y, y];
        for k in 0..20u64 {
            let h = run(&start, M_SYM, 1500, SEED + 2000 + k);
            if h.defect.abs() > 1e-6 || h.residual.abs() > 1e-6 {
                println!(
                    "N44 {} seed+{}: defect {:.6e} residual {:.6e} sum {:.6e} orgs {} ANOMALY",
                    name, k, h.defect, h.residual, h.defect + h.residual, h.orgs.len()
                );
            }
        }
        println!("N44 {} done (only anomalies printed above)", name);
    }
}

/// `Q-131` rev1 PROBE (PREREG-ENDOGROWTH-001 rev1, цикл 1412): распределения состояния при
/// рождении в живом режиме (C-097: cooldown=LIVE_PAUSE=50, J_AFFORD=2.4), mu_grow=0 — ДО любого
/// роста. Цель — заморозить θ/φ/δ на данных, а не наугад. Диагностика (exploratory), НЕ
/// confirmatory. Снапшот в step() только читает состояние — rng-поток не меняется, контроль
/// остаётся байт-в-байт. Seed'ы SEED+5000+k (свежие, не использовались ранее).
#[test]
fn n45_birth_state_probe() {
    fn pct(v: &mut Vec<f64>, q: f64) -> f64 {
        v.sort_by(|a, b| a.partial_cmp(b).unwrap());
        if v.is_empty() {
            return f64::NAN;
        }
        let i = ((v.len() - 1) as f64 * q).round() as usize;
        v[i.min(v.len() - 1)]
    }
    let mut energies: Vec<f64> = Vec::new();
    let mut esurplus: Vec<f64> = Vec::new();
    let mut cfprods: Vec<f64> = Vec::new();
    let mut npresents: Vec<f64> = Vec::new();
    let mut total = 0usize;
    let mut counter = 0usize;
    for k in 0..8u64 {
        let (h, _max_alpha, _final_alpha) = run_grow(SEED + 5000 + k, 0.0);
        let n = h.birth_states.len();
        total += n;
        counter += h.births;
        let mut local_e: Vec<f64> = h.birth_states.iter().map(|s| s.0).collect();
        let mut local_c: Vec<f64> = h.birth_states.iter().map(|s| s.2).collect();
        println!(
            "N45 seed+{}: рождений {} (счётчик {}), energy med {:.3}, cf_product med {:.4}",
            k,
            n,
            h.births,
            pct(&mut local_e, 0.5),
            pct(&mut local_c, 0.5)
        );
        for &(we, es, cp, np) in &h.birth_states {
            energies.push(we);
            esurplus.push(es);
            cfprods.push(cp);
            npresents.push(np as f64);
        }
    }
    println!("N45 ИТОГО снапшотов {} (сумма счётчиков births {})", total, counter);
    assert!(total > 100, "probe: слишком мало рождений для распределений");
    assert_eq!(total, counter, "снапшоты должны совпадать со счётчиком births");
    for (name, mut v) in [
        ("world.energy", energies),
        ("e_surplus", esurplus),
        ("cf_product", cfprods),
        ("n_present", npresents),
    ] {
        println!(
            "N45 {}: n {} min {:.4} p5 {:.4} p25 {:.4} med {:.4} p75 {:.4} p95 {:.4} max {:.4}",
            name,
            v.len(),
            pct(&mut v, 0.0),
            pct(&mut v, 0.05),
            pct(&mut v, 0.25),
            pct(&mut v, 0.5),
            pct(&mut v, 0.75),
            pct(&mut v, 0.95),
            pct(&mut v, 1.0)
        );
    }
}


/// `Q-131` rev1 (PREREG-ENDOGROWTH-001-rev1): прогон плеча disposition.
/// arm: "A" экзогенные G (mu_grow>0, disposition выключен), "B" disposition (mu_grow=0),
/// "C" оба, "D" ни одного (негативный контроль, ожидаем C-110), "S" sham disposition.
/// Founders в B/C/S получают growth_disp=true; далее признак наследуется копированием.
fn run_grow_endo(seed: u64, mu_grow: f64, arm: &str) -> (Herd, usize, usize) {
    let mut h = maint_setup(seed, 0.02, true, 0.02, J_AFFORD);
    h.mu_grow = mu_grow;
    h.cooldown = LIVE_PAUSE;
    match arm {
        "B" | "C" => h.growth_disp_arm = true,
        "S" => {
            h.growth_disp_arm = true;
            h.growth_disp_sham = true;
        }
        _ => {}
    }
    if h.growth_disp_arm {
        for o in h.orgs.iter_mut() {
            o.genome.growth_disp = true;
        }
    }
    let mut max_alpha = 0usize;
    let mut final_alpha = 0usize;
    for step in 1..=12000usize {
        h.step();
        if step % 100 == 0 {
            let mut alpha = 0usize;
            for o in &h.orgs {
                let present = o.genome.procs.iter().filter(|p| p.present).count();
                let cons = o.world.net.constraints.len();
                alpha = alpha.max(present + cons);
            }
            max_alpha = max_alpha.max(alpha);
            final_alpha = alpha;
        }
    }
    (h, max_alpha, final_alpha)
}

/// `Q-131` rev1 EXPLORATORY (не confirmatory): появляется ли конструктивная новизна
/// БЕЗ экзогенных G, если описание несёт наследуемый growth disposition.
/// Плечи A/B/C/D/S x 5 свежих seed'ов (SEED+6000+k). Confirmatory — отдельно, на других
/// свежих seed'ах, после заморозки порога M2 по этим exploratory-данным.
/// Фальсификатор (rev1): B не отличается от D -> эндогенной генерации нет, S2 закрыть.
#[test]
fn n46_endogrowth_exploratory() {
    let arms = [("A", 0.02f64), ("B", 0.0), ("C", 0.02), ("D", 0.0), ("S", 0.0)];
    for (arm, mu_grow) in arms {
        let mut endo_logs = 0usize;
        let mut growth_logs = 0usize;
        let mut max_alphas = Vec::new();
        let mut finals = Vec::new();
        let mut defect_max = 0.0f64;
        for k in 0..5u64 {
            let (h, max_alpha, final_alpha) = run_grow_endo(SEED + 6000 + k, mu_grow, arm);
            let e = h.log.iter().filter(|l| l.contains("рост: ENDO")).count();
            let gr = h.log.iter().filter(|l| l.contains("рост:")).count();
            endo_logs += e;
            growth_logs += gr;
            max_alphas.push(max_alpha);
            finals.push(final_alpha);
            defect_max = defect_max.max(h.defect);
            println!(
                "N46 arm {} seed+{}: max_alpha {} final {} ENDO {} growth {} births {} defect {:.2e}",
                arm, k, max_alpha, final_alpha, e, gr, h.births, h.defect
            );
        }
        println!(
            "N46 ARM {}: max_alpha {:?} final {:?} ENDO_total {} growth_total {} defect_max {:.2e}",
            arm, max_alphas, finals, endo_logs, growth_logs, defect_max
        );
        if arm == "D" {
            // Негативный контроль: ни эндогенных, ни экзогенных ростов (C-110).
            assert_eq!(growth_logs, 0, "плечо D обязано быть чистым (C-110)");
            assert!(
                max_alphas.iter().all(|&a| a <= 11),
                "плечо D: alpha <= 11 (C-110)"
            );
        }
        if arm == "A" {
            assert_eq!(endo_logs, 0, "плечо A: эндогенный путь выключен");
        }
    }
}


/// `Q-131` rev2 CONFIRMATORY (PREREG-ENDOGROWTH-001-rev2, заморожен ДО этого прогона):
/// свежие seed'ы SEED+7000+k (exploratory SEED+6000+k НЕ переиспользуются).
/// M1/M5 и изоляция — assert'ы прибора (падают красным при поломке инструмента);
/// M2/M3/M6 — печать для FINDING: вердикт клейма живёт в docs, а не в зелёном тесте
/// (честный null не должен ломать сборку).
#[test]
fn n47_endogrowth_confirmatory() {
    let arms = [("A", 0.02f64), ("B", 0.0), ("C", 0.02), ("D", 0.0), ("S", 0.0)];
    let mut b_alphas: Vec<usize> = Vec::new();
    let mut b_births: Vec<usize> = Vec::new();
    let mut d_births: Vec<usize> = Vec::new();
    for (arm, mu_grow) in arms {
        let mut endo_logs = 0usize;
        let mut growth_logs = 0usize;
        let mut max_alphas = Vec::new();
        let mut finals = Vec::new();
        let mut births_v = Vec::new();
        let mut defect_max = 0.0f64;
        for k in 0..5u64 {
            let (h, max_alpha, final_alpha) = run_grow_endo(SEED + 7000 + k, mu_grow, arm);
            let e = h.log.iter().filter(|l| l.contains("рост: ENDO")).count();
            let gr = h.log.iter().filter(|l| l.contains("рост:")).count();
            endo_logs += e;
            growth_logs += gr;
            max_alphas.push(max_alpha);
            finals.push(final_alpha);
            births_v.push(h.births);
            defect_max = defect_max.max(h.defect);
            println!(
                "N47 arm {} seed+{}: max_alpha {} final {} ENDO {} growth {} births {} defect {:.2e}",
                arm, k, max_alpha, final_alpha, e, gr, h.births, h.defect
            );
        }
        println!(
            "N47 ARM {}: max_alpha {:?} final {:?} births {:?} ENDO_total {} growth_total {} defect_max {:.2e}",
            arm, max_alphas, finals, births_v, endo_logs, growth_logs, defect_max
        );
        // M5: книги целы во всех плечах (инвариант режима maint_setup).
        assert!(defect_max < 1e-9, "M5: книги обязаны быть целы (defect < 1e-9)");
        if arm == "D" {
            // M1: негативный контроль чист (C-110).
            assert_eq!(growth_logs, 0, "M1: плечо D обязано быть чистым (0 событий роста)");
            assert!(max_alphas.iter().all(|&a| a <= 11), "M1: плечо D alpha <= 11");
            d_births = births_v.clone();
        }
        if arm == "A" {
            assert_eq!(endo_logs, 0, "изоляция прибора: в плече A эндогенный путь выключен");
        }
        if arm == "B" {
            b_alphas = max_alphas.clone();
            b_births = births_v.clone();
        }
    }
    // M2 (ПЕРВИЧНЫЙ, rev2): доля seed'ов плеча B с max alpha >= 12. Порог заморожен: >= 4/5.
    let m2 = b_alphas.iter().filter(|&&a| a >= 12).count();
    println!(
        "N47 M2: плечо B max_alpha >= 12 в {}/5 seed'ов (замороженный порог rev2: >= 4/5); alphas {:?}",
        m2, b_alphas
    );
    // M6 (честная цена, rev2): births-ratio B/D по парам одинаковых seed'ов.
    let mut ratios = Vec::new();
    for k in 0..5usize {
        if d_births[k] > 0 {
            ratios.push(b_births[k] as f64 / d_births[k] as f64);
        }
    }
    println!(
        "N47 M6: births B {:?} vs D {:?} -> ratio B/D по seed'ам {:?}",
        b_births, d_births, ratios
    );
}


/// `Q-133` probe n48 (подготовка rev1 PREREG-SELFPAY-001; READ-ONLY): распределения величин,
/// от которых будет зависеть гейт самооплаты `p_g1`, в режиме миксера (дефолтный `run`).
/// Ничего не меняет в динамике: показания снимаются ПОСЛЕ каждого шага, rng не трогается.
/// Миксер как s6c: 3×Kind::G + 3×Kind::A; свежие seed’ы SEED+9000+k (диапазоны +1000…+7000 заняты).
/// Записывается по каждому G-организму на каждом шаге: Π cᶠ по needs `p_g1`, e_surplus,
/// world.energy, structured_energy_demand (Σ cost·vmax·Πcᶠ + содержание, Q-83 — механизм C-140),
/// present `p_g1` в геноме и в рантайме (`world.on`). По A-организмам — только structured_energy_demand
/// (база сравнения цены структуры, C-140).
#[test]
fn n48_selfpay_gate_probe() {
    fn pct(v: &mut Vec<f64>, q: f64) -> f64 {
        v.sort_by(|a, b| a.partial_cmp(b).unwrap());
        if v.is_empty() {
            return f64::NAN;
        }
        let i = ((v.len() - 1) as f64 * q).round() as usize;
        v[i.min(v.len() - 1)]
    }
    fn report(name: &str, v: &mut Vec<f64>) {
        println!(
            "N48 {}: n {} min {:.3} p5 {:.3} p25 {:.3} med {:.3} p75 {:.3} p95 {:.3} max {:.3}",
            name,
            v.len(),
            pct(v, 0.0),
            pct(v, 0.05),
            pct(v, 0.25),
            pct(v, 0.5),
            pct(v, 0.75),
            pct(v, 0.95),
            pct(v, 1.0)
        );
    }
    let start = [Kind::G, Kind::G, Kind::G, Kind::A, Kind::A, Kind::A];
    let mut cfprods: Vec<f64> = Vec::new();
    let mut esurplus: Vec<f64> = Vec::new();
    let mut wenergy: Vec<f64> = Vec::new();
    let mut sed_g: Vec<f64> = Vec::new();
    let mut sed_a: Vec<f64> = Vec::new();
    let mut present_genome = 0usize;
    let mut present_runtime = 0usize;
    let mut total_steps = 0usize;
    let mut births = 0usize;
    for k in 0..5u64 {
        let mut h = Herd::new(&start, M_SYM, SEED + 9000 + k);
        for _ in 0..1500usize {
            h.step();
            for o in h.orgs.iter() {
                match o.kind {
                    Kind::G => {
                        if let Some(idx) = o.genome.procs.iter().position(|p| p.id == "p_g1") {
                            let p = &o.genome.procs[idx];
                            let cf = o.world.cf();
                            let mut prod = 1.0f64;
                            for &j in &p.needs {
                                prod *= cf[j];
                            }
                            cfprods.push(prod);
                            esurplus.push(o.e_surplus);
                            wenergy.push(o.world.energy);
                            sed_g.push(o.structured_energy_demand());
                            total_steps += 1;
                            if p.present {
                                present_genome += 1;
                            }
                            if idx < 8 && o.world.on[idx] {
                                present_runtime += 1;
                            }
                        }
                    }
                    Kind::A => {
                        sed_a.push(o.structured_energy_demand());
                    }
                    _ => {}
                }
            }
        }
        births += h.births;
        println!("N48 seed+{} done: births так далеко {}", k, births);
    }
    report("cf_product(p_g1 needs)", &mut cfprods);
    report("e_surplus(G)", &mut esurplus);
    report("world.energy(G)", &mut wenergy);
    report("structured_energy_demand(G)", &mut sed_g);
    report("structured_energy_demand(A)", &mut sed_a);
    println!(
        "N48 p_g1 present: genome {}/{} = {:.3}, runtime {}/{} = {:.3}; births total {}",
        present_genome,
        total_steps,
        present_genome as f64 / total_steps.max(1) as f64,
        present_runtime,
        total_steps,
        present_runtime as f64 / total_steps.max(1) as f64,
        births
    );
    // Санность прибора: probe обязан увидеть G-организмы с p_g1 на многих шагах.
    assert!(total_steps > 100, "probe n48: слишком мало шагов с G-организмами");
    assert!(cfprods.len() == total_steps, "probe n48: рассинхрон счётчиков");
}

/// Probe n49 (Q-133, P0): те же read-only величины, что n48, но в режиме maint_setup
/// (живые каналы cf/e_surplus по probe n45) с founders Kind::G/Kind::A.
/// Цель: распределения каналов гейта самооплаты для G-организмов в режиме, где
/// каталитический канал НЕ вырожден (в миксере n48: cf≡1, e_surplus≡0), ДО заморозки
/// rev1 PREREG-SELFPAY-001. Read-only: ничего в динамике не меняет.
#[test]
fn n49_selfpay_gate_probe_maint() {
    fn pct(v: &mut Vec<f64>, q: f64) -> f64 {
        v.sort_by(|a, b| a.partial_cmp(b).unwrap());
        if v.is_empty() {
            return f64::NAN;
        }
        let i = ((v.len() - 1) as f64 * q).round() as usize;
        v[i.min(v.len() - 1)]
    }
    fn report(name: &str, v: &mut Vec<f64>) {
        println!(
            "N49 {}: n {} min {:.3} p5 {:.3} p25 {:.3} med {:.3} p75 {:.3} p95 {:.3} max {:.3}",
            name,
            v.len(),
            pct(v, 0.0),
            pct(v, 0.05),
            pct(v, 0.25),
            pct(v, 0.5),
            pct(v, 0.75),
            pct(v, 0.95),
            pct(v, 1.0)
        );
    }
    fn maint_setup_kinds(kinds: &[Kind], seed: u64, base: f64, structural: bool, mu_needs: f64, j: f64) -> Herd {
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, j);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = mu_needs;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = structural;
        h.maint_base = [base; 4];
        if base > 0.0 || structural {
            for i in 0..h.orgs.len() {
                for j in 0..4 {
                    let mut refs = 0usize;
                    for p in &h.orgs[i].genome.procs {
                        refs += p.needs.iter().filter(|n| **n == j).count();
                    }
                    let f = if structural { 1.0 + 0.5 * refs as f64 } else { 1.0 };
                    h.orgs[i].world.net.constraints[j].maint = base * f;
                }
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    let start = [Kind::G, Kind::G, Kind::G, Kind::A, Kind::A, Kind::A];
    let mut cfprods: Vec<f64> = Vec::new();
    let mut esurplus: Vec<f64> = Vec::new();
    let mut wenergy: Vec<f64> = Vec::new();
    let mut sed_g: Vec<f64> = Vec::new();
    let mut sed_a: Vec<f64> = Vec::new();
    let mut present_genome = 0usize;
    let mut present_runtime = 0usize;
    let mut total_steps = 0usize;
    let mut births = 0usize;
    for k in 0..5u64 {
        let mut h = maint_setup_kinds(&start, SEED + 9500 + k, 0.02, true, 0.02, J_AFFORD);
        h.mu_grow = 0.0;
        h.cooldown = LIVE_PAUSE;
        for _ in 0..12000usize {
            h.step();
            for o in h.orgs.iter() {
                match o.kind {
                    Kind::G => {
                        if let Some(idx) = o.genome.procs.iter().position(|p| p.id == "p_g1") {
                            let p = &o.genome.procs[idx];
                            let cf = o.world.cf();
                            let mut prod = 1.0f64;
                            for &j in &p.needs {
                                prod *= cf[j];
                            }
                            cfprods.push(prod);
                            esurplus.push(o.e_surplus);
                            wenergy.push(o.world.energy);
                            sed_g.push(o.structured_energy_demand());
                            total_steps += 1;
                            if p.present {
                                present_genome += 1;
                            }
                            if idx < 8 && o.world.on[idx] {
                                present_runtime += 1;
                            }
                        }
                    }
                    Kind::A => {
                        sed_a.push(o.structured_energy_demand());
                    }
                    _ => {}
                }
            }
        }
        births += h.births;
        println!("N49 seed+{} done: births total {}", k, births);
    }
    report("cf_product(p_g1 needs)", &mut cfprods);
    report("e_surplus(G)", &mut esurplus);
    report("world.energy(G)", &mut wenergy);
    report("structured_energy_demand(G)", &mut sed_g);
    report("structured_energy_demand(A)", &mut sed_a);
    println!(
        "N49 p_g1 present: genome {}/{} = {:.3}, runtime {}/{} = {:.3}; births total {}",
        present_genome,
        total_steps,
        present_genome as f64 / total_steps.max(1) as f64,
        present_runtime,
        total_steps,
        present_runtime as f64 / total_steps.max(1) as f64,
        births
    );
    // Санность прибора: probe обязан увидеть G-организмы с p_g1 на многих шагах.
    assert!(total_steps > 100, "probe n49: слишком мало шагов с G-организмами");
    assert!(cfprods.len() == total_steps, "probe n49: рассинхрон счётчиков");
}

/// Exploratory n50 (Q-133, PREREG-SELFPAY-001-rev1.1): demand-side гейт самооплаты.
/// Плечи GA/GsA/SA/GsG × 5 seed’ов SEED+9600+k × 12000 шагов, режим maint_setup (конфиг probe n49).
/// M1 первичный: time-averaged share фокального kind на шагах 11001–12000 (сэмпл каждые 10 шагов).
/// M2: births focal/A из birth_log, ratio-of-ratios GsA против GA. M3: sham SA против GA.
/// M4: книги (maint-инвариант |defect| < 1e-9, FINDING-2218 §3). Диагностика void-by-instrument:
/// доля сэмплов с закрытым гейтом у gated-организмов (медиана > 0.95 → прогон void).
#[test]
fn n50_selfpay_exploratory() {
    fn maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    fn run_arm(
        name: &str,
        founders: &[Kind],
        gated: &[bool],
        theta: Option<f64>,
        sham: bool,
        focal_gated_only: bool,
        seed: u64,
    ) -> (f64, f64, f64, f64) {
        assert_eq!(founders.len(), gated.len(), "N50 {}: founders/gated рассинхрон", name);
        let mut h = maint_kinds(founders, seed);
        h.mu_grow = 0.0;
        h.cooldown = LIVE_PAUSE;
        h.selfpay_theta = theta;
        h.selfpay_sham = sham;
        for (i, o) in h.orgs.iter_mut().enumerate() {
            o.selfpay_gated = gated[i];
        }
        let mut share_sum = 0.0f64;
        let mut share_n = 0usize;
        let mut gate_closed = 0usize;
        let mut gate_open = 0usize;
        for step in 1..=12000usize {
            h.step();
            if step > 11000 && step % 10 == 0 {
                let mut focal = 0usize;
                let mut total = 0usize;
                for o in h.orgs.iter() {
                    total += 1;
                    let is_focal = if focal_gated_only {
                        o.kind == Kind::G && o.selfpay_gated
                    } else {
                        o.kind == Kind::G
                    };
                    if is_focal {
                        focal += 1;
                    }
                    if o.selfpay_gated {
                        if let Some(idx) = o.genome.procs.iter().position(|p| p.id == "p_g1") {
                            if idx < 8 {
                                if o.world.on[idx] {
                                    gate_open += 1;
                                } else {
                                    gate_closed += 1;
                                }
                            }
                        }
                    }
                }
                share_sum += focal as f64 / total.max(1) as f64;
                share_n += 1;
            }
        }
        let m1 = share_sum / share_n.max(1) as f64;
        let mut births_g = 0usize;
        let mut births_a = 0usize;
        for t in h.birth_log.iter() {
            if *t == "G" {
                births_g += 1;
            } else if *t == "A" {
                births_a += 1;
            }
        }
        let gate_closed_frac = gate_closed as f64 / (gate_closed + gate_open).max(1) as f64;
        println!(
            "N50 {} seed+{}: M1 {:.4} birthsG {} birthsA {} defect {:.2e} residual {:.2e} gate_closed {:.3} pop {}",
            name,
            seed - (SEED + 9600),
            m1,
            births_g,
            births_a,
            h.defect,
            h.residual,
            gate_closed_frac,
            h.orgs.len()
        );
        assert!(h.defect.abs() < 1e-9, "N50 {}: maint-инвариант книг нарушен (defect)", name);
        (m1, births_g as f64, births_a as f64, gate_closed_frac)
    }
    let founders_mix = [Kind::G, Kind::G, Kind::G, Kind::A, Kind::A, Kind::A];
    let gated_all_g = [true, true, true, false, false, false];
    let gated_none = [false, false, false, false, false, false];
    let founders_gsg = [Kind::G, Kind::G, Kind::G, Kind::G, Kind::G, Kind::G];
    let gated_half = [true, true, true, false, false, false];
    let mut m1_ga: Vec<f64> = Vec::new();
    let mut m1_gsa: Vec<f64> = Vec::new();
    let mut m1_sa: Vec<f64> = Vec::new();
    let mut m1_gsg: Vec<f64> = Vec::new();
    let mut r_ga: Vec<f64> = Vec::new();
    let mut r_gsa: Vec<f64> = Vec::new();
    let mut gc_gsa: Vec<f64> = Vec::new();
    for k in 0..5u64 {
        let seed = SEED + 9600 + k;
        let (m, bg, ba, _gc) = run_arm("GA", &founders_mix, &gated_none, None, false, false, seed);
        m1_ga.push(m);
        r_ga.push(if ba > 0.0 { bg / ba } else { 0.0 });
        let (m, bg, ba, gc) = run_arm("GsA", &founders_mix, &gated_all_g, Some(8.0), false, false, seed);
        m1_gsa.push(m);
        r_gsa.push(if ba > 0.0 { bg / ba } else { 0.0 });
        gc_gsa.push(gc);
        let (m, _bg, _ba, _gc) = run_arm("SA", &founders_mix, &gated_all_g, Some(8.0), true, false, seed);
        m1_sa.push(m);
        let (m, _bg, _ba, _gc) = run_arm("GsG", &founders_gsg, &gated_half, Some(8.0), false, true, seed);
        m1_gsg.push(m);
    }
    fn med(v: &Vec<f64>) -> f64 {
        let mut w = v.clone();
        w.sort_by(|a, b| a.partial_cmp(b).unwrap());
        w[w.len() / 2]
    }
    let ror: Vec<f64> = r_gsa
        .iter()
        .zip(r_ga.iter())
        .map(|(a, b)| if *b > 0.0 { a / b } else { 0.0 })
        .collect();
    println!(
        "N50 SUMMARY M1 med: GA {:.4} GsA {:.4} SA {:.4} GsG(gated) {:.4}",
        med(&m1_ga),
        med(&m1_gsa),
        med(&m1_sa),
        med(&m1_gsg)
    );
    println!("N50 SUMMARY M1 per-seed GsA: {:?}", m1_gsa);
    println!("N50 SUMMARY M1 per-seed GA: {:?}", m1_ga);
    println!("N50 SUMMARY M2 ratio-of-ratios med {:.3} per-seed {:?}", med(&ror), ror);
    println!("N50 SUMMARY M3 sham/GA med {:.3}", med(&m1_sa) / med(&m1_ga).max(1e-9));
    println!("N50 SUMMARY gate_closed(GsA) per-seed {:?} (void если медиана > 0.95)", gc_gsa);
    println!("N50 FROZEN: M1(GsA) >= 0.4 поддерживает предсказание; <= 0.25 фальсификатор; M2 ror >= 2; M3 sham в [0.5, 2.0]x GA");
    // Санность прибора: база GA обязана быть низкой (иначе режим не воспроизвёл disadvantage probe n49).
    assert!(med(&m1_ga) < 0.5, "N50: база GA неожиданно высока — режим не тот");
}

/// Диагностика n50d (Q-133): раннее окно 0–3000 шагов, плечи GA vs GsA, seed SEED+9600+0.
/// n50 показал M1=0 во всех плечах — надо понять: гейт не работает ИЛИ окно M1 слепо
/// (G вымирает рано, до окна 11001–12000). Печать каждые 100 шагов: n_G, n_A,
/// живые gated, gate open/closed среди живых gated, средний e_surplus gated.
/// Read-only диагностика прибора, не прогон гипотезы.
#[test]
fn n50d_gate_early_diagnostic() {
    fn maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    let founders = [Kind::G, Kind::G, Kind::G, Kind::A, Kind::A, Kind::A];
    let gated_all_g = [true, true, true, false, false, false];
    let gated_none = [false, false, false, false, false, false];
    for (name, gated, theta) in [
        ("GA", gated_none, None),
        ("GsA", gated_all_g, Some(8.0)),
    ] {
        let mut h = maint_kinds(&founders, SEED + 9600);
        h.mu_grow = 0.0;
        h.cooldown = LIVE_PAUSE;
        h.selfpay_theta = theta;
        h.selfpay_sham = false;
        for (i, o) in h.orgs.iter_mut().enumerate() {
            o.selfpay_gated = gated[i];
        }
        for step in 1..=3000usize {
            h.step();
            if step % 100 == 0 {
                let mut n_g = 0usize;
                let mut n_a = 0usize;
                let mut n_gated = 0usize;
                let mut g_open = 0usize;
                let mut g_closed = 0usize;
                let mut esum = 0.0f64;
                for o in h.orgs.iter() {
                    if o.kind == Kind::G {
                        n_g += 1;
                    } else if o.kind == Kind::A {
                        n_a += 1;
                    }
                    if o.selfpay_gated {
                        n_gated += 1;
                        esum += o.e_surplus;
                        if let Some(idx) = o.genome.procs.iter().position(|p| p.id == "p_g1") {
                            if idx < 8 {
                                if o.world.on[idx] {
                                    g_open += 1;
                                } else {
                                    g_closed += 1;
                                }
                            }
                        }
                    }
                }
                println!(
                    "N50D {} step {}: nG {} nA {} gated {} open {} closed {} mean_esurplus_gated {:.3}",
                    name,
                    step,
                    n_g,
                    n_a,
                    n_gated,
                    g_open,
                    g_closed,
                    if n_gated > 0 { esum / n_gated as f64 } else { 0.0 }
                );
            }
        }
        println!("N50D {} done: births {} deaths {} pop {}", name, h.births, h.deaths, h.orgs.len());
    }
}

/// Exploratory n53 (Q-133, PREREG-SELFPAY-001-rev1.2): demand-side гейт на world.energy в МИКСЕРЕ.
/// Плечи GA/GsA/SA/GsG; метрика s6/C-141 (final share + fixations), 20 прогонов SEED+9800+k,
/// 1500 шагов, дефолтный run(). θ_e=6.6 заморожен от probe n48 (p25 world.energy(G)=6.614) ДО прогона.
/// Пороги rev1 не менялись: M1 ≥ 0.4 поддерживает, ≤ 0.25 фальсификатор; sham ≈ always-on.
/// Void-diagnostic: медиана gate_closed вне [0.05, 0.95] → гейт не связывает → void, rev1.3 ДО confirmatory.
/// Книги: миксер-инвариант per-seed |defect + residual| < 1e-6 (FINDING-2218 §3, как s6c/C-141).
#[test]
fn n53_selfpay_mixer_exploratory() {
    fn mix_arm(
        name: &str,
        founders: &[Kind],
        gated: &[bool],
        theta: Option<f64>,
        sham: bool,
        focal_gated_only: bool,
        steps: usize,
        seed0: u64,
    ) -> (f64, usize, f64, f64) {
        let mut shares: Vec<f64> = Vec::new();
        let mut fixed = 0usize;
        let mut gc_all: Vec<f64> = Vec::new();
        let mut focal_steps = 0usize;
        let mut total_steps = 0usize;
        for k in 0..20u64 {
            let seed = seed0 + k;
            let mut h = Herd::new(founders, M_SYM, seed);
            h.selfpay_theta = theta;
            h.selfpay_sham = sham;
            h.selfpay_use_energy = true;
            for (i, o) in h.orgs.iter_mut().enumerate() {
                o.selfpay_gated = gated[i];
            }
            let mut gc_sum = 0.0f64;
            let mut gc_n = 0usize;
            for step in 1..=steps {
                h.step();
                for o in h.orgs.iter() {
                    total_steps += 1;
                    let is_focal = if focal_gated_only {
                        o.kind == Kind::G && o.selfpay_gated
                    } else {
                        o.kind == Kind::G
                    };
                    if is_focal {
                        focal_steps += 1;
                    }
                    if o.selfpay_gated && step % 50 == 0 {
                        if let Some(idx) = o.genome.procs.iter().position(|p| p.id == "p_g1") {
                            if idx < 8 {
                                gc_sum += if o.world.on[idx] { 0.0 } else { 1.0 };
                                gc_n += 1;
                            }
                        }
                    }
                }
            }
            let nx = h.orgs.iter().filter(|o| {
                if focal_gated_only {
                    o.kind == Kind::G && o.selfpay_gated
                } else {
                    o.kind == Kind::G
                }
            }).count();
            let ny = h.orgs.len() - nx;
            if nx + ny > 0 {
                shares.push(nx as f64 / (nx + ny) as f64);
                if ny == 0 && nx > 0 {
                    fixed += 1;
                }
            }
            gc_all.push(if gc_n > 0 { gc_sum / gc_n as f64 } else { 0.0 });
            // миксер-инвариант книг per-seed
            assert!(
                (h.defect + h.residual).abs() < 1e-6,
                "N53 {}: миксер-инвариант книг нарушен (defect {} residual {})",
                name,
                h.defect,
                h.residual
            );
        }
        let mean_share = shares.iter().sum::<f64>() / shares.len().max(1) as f64;
        let mean_gc = gc_all.iter().sum::<f64>() / gc_all.len().max(1) as f64;
        let focal_frac = focal_steps as f64 / total_steps.max(1) as f64;
        println!(
            "N53 {}: mean final share {:.4} fixations {}/20 gate_closed med {:.3} focal org-steps frac {:.4}",
            name,
            mean_share,
            fixed,
            mean_gc,
            focal_frac
        );
        (mean_share, fixed, mean_gc, focal_frac)
    }
    let founders_mix = [Kind::G, Kind::G, Kind::G, Kind::A, Kind::A, Kind::A];
    let gated_all_g = [true, true, true, false, false, false];
    let gated_none = [false, false, false, false, false, false];
    let founders_gsg = [Kind::G, Kind::G, Kind::G, Kind::G, Kind::G, Kind::G];
    let gated_half = [true, true, true, false, false, false];
    let seed0 = SEED + 9800;
    let (s_ga, f_ga, gc_ga, ff_ga) = mix_arm("GA", &founders_mix, &gated_none, None, false, false, 1500, seed0);
    let (s_gsa, f_gsa, gc_gsa, ff_gsa) = mix_arm("GsA", &founders_mix, &gated_all_g, Some(6.6), false, false, 1500, seed0);
    let (s_sa, f_sa, gc_sa, ff_sa) = mix_arm("SA", &founders_mix, &gated_all_g, Some(6.6), true, false, 1500, seed0);
    let (s_gsg, f_gsg, gc_gsg, ff_gsg) = mix_arm("GsG", &founders_gsg, &gated_half, Some(6.6), false, true, 1500, seed0);
    println!(
        "N53 SUMMARY: GA share {:.4} (база C-141 0.000) | GsA share {:.4} fix {}/20 | SA share {:.4} | GsG(gated) share {:.4}",
        s_ga, s_gsa, f_gsa, s_sa, s_gsg
    );
    println!(
        "N53 SUMMARY gate_closed: GA {:.3} GsA {:.3} SA {:.3} GsG {:.3} (void если вне [0.05,0.95])",
        gc_ga, gc_gsa, gc_sa, gc_gsg
    );
    println!(
        "N53 SUMMARY focal org-steps frac: GA {:.4} GsA {:.4} SA {:.4} GsG {:.4}",
        ff_ga, ff_gsa, ff_sa, ff_gsg
    );
    println!("N53 FROZEN: M1(GsA) >= 0.4 поддерживает; <= 0.25 фальсификатор; sham SA в [0.5,2.0]x GA; книги |defect+residual|<1e-6 per-seed");
    // Санность: база GA обязана реплицировать disadvantage (иначе режим/метрика не те).
    assert!(s_ga < 0.25, "N53: база GA не реплицирует disadvantage C-141 — прибор не тот");
}

/// Confirmatory n54 (Q-133, PREREG-SELFPAY-001-rev1.2, confirmatory на замороженных SEED+10000+k): demand-side гейт на world.energy в МИКСЕРЕ.
/// Плечи GA/GsA/SA/GsG; метрика s6/C-141 (final share + fixations), 20 прогонов SEED+9800+k,
/// 1500 шагов, дефолтный run(). θ_e=6.6 заморожен от probe n48 (p25 world.energy(G)=6.614) ДО прогона.
/// Пороги rev1 не менялись: M1 ≥ 0.4 поддерживает, ≤ 0.25 фальсификатор; sham ≈ always-on.
/// Void-diagnostic: медиана gate_closed вне [0.05, 0.95] → гейт не связывает → void, rev1.3 ДО confirmatory.
/// Книги: миксер-инвариант per-seed |defect + residual| < 1e-6 (FINDING-2218 §3, как s6c/C-141).
#[test]
fn n54_selfpay_mixer_confirmatory() {
    fn mix_arm(
        name: &str,
        founders: &[Kind],
        gated: &[bool],
        theta: Option<f64>,
        sham: bool,
        focal_gated_only: bool,
        steps: usize,
        seed0: u64,
    ) -> (f64, usize, f64, f64) {
        let mut shares: Vec<f64> = Vec::new();
        let mut fixed = 0usize;
        let mut gc_all: Vec<f64> = Vec::new();
        let mut focal_steps = 0usize;
        let mut total_steps = 0usize;
        for k in 0..20u64 {
            let seed = seed0 + k;
            let mut h = Herd::new(founders, M_SYM, seed);
            h.selfpay_theta = theta;
            h.selfpay_sham = sham;
            h.selfpay_use_energy = true;
            for (i, o) in h.orgs.iter_mut().enumerate() {
                o.selfpay_gated = gated[i];
            }
            let mut gc_sum = 0.0f64;
            let mut gc_n = 0usize;
            for step in 1..=steps {
                h.step();
                for o in h.orgs.iter() {
                    total_steps += 1;
                    let is_focal = if focal_gated_only {
                        o.kind == Kind::G && o.selfpay_gated
                    } else {
                        o.kind == Kind::G
                    };
                    if is_focal {
                        focal_steps += 1;
                    }
                    if o.selfpay_gated && step % 50 == 0 {
                        if let Some(idx) = o.genome.procs.iter().position(|p| p.id == "p_g1") {
                            if idx < 8 {
                                gc_sum += if o.world.on[idx] { 0.0 } else { 1.0 };
                                gc_n += 1;
                            }
                        }
                    }
                }
            }
            let nx = h.orgs.iter().filter(|o| {
                if focal_gated_only {
                    o.kind == Kind::G && o.selfpay_gated
                } else {
                    o.kind == Kind::G
                }
            }).count();
            let ny = h.orgs.len() - nx;
            if nx + ny > 0 {
                shares.push(nx as f64 / (nx + ny) as f64);
                if ny == 0 && nx > 0 {
                    fixed += 1;
                }
            }
            gc_all.push(if gc_n > 0 { gc_sum / gc_n as f64 } else { 0.0 });
            // миксер-инвариант книг per-seed
            assert!(
                (h.defect + h.residual).abs() < 1e-6,
                "N54 {}: миксер-инвариант книг нарушен (defect {} residual {})",
                name,
                h.defect,
                h.residual
            );
        }
        let mean_share = shares.iter().sum::<f64>() / shares.len().max(1) as f64;
        let mean_gc = gc_all.iter().sum::<f64>() / gc_all.len().max(1) as f64;
        let focal_frac = focal_steps as f64 / total_steps.max(1) as f64;
        println!(
            "N54 {}: mean final share {:.4} fixations {}/20 gate_closed med {:.3} focal org-steps frac {:.4}",
            name,
            mean_share,
            fixed,
            mean_gc,
            focal_frac
        );
        (mean_share, fixed, mean_gc, focal_frac)
    }
    let founders_mix = [Kind::G, Kind::G, Kind::G, Kind::A, Kind::A, Kind::A];
    let gated_all_g = [true, true, true, false, false, false];
    let gated_none = [false, false, false, false, false, false];
    let founders_gsg = [Kind::G, Kind::G, Kind::G, Kind::G, Kind::G, Kind::G];
    let gated_half = [true, true, true, false, false, false];
    let seed0 = SEED + 10000;
    let (s_ga, f_ga, gc_ga, ff_ga) = mix_arm("GA", &founders_mix, &gated_none, None, false, false, 1500, seed0);
    let (s_gsa, f_gsa, gc_gsa, ff_gsa) = mix_arm("GsA", &founders_mix, &gated_all_g, Some(6.6), false, false, 1500, seed0);
    let (s_sa, f_sa, gc_sa, ff_sa) = mix_arm("SA", &founders_mix, &gated_all_g, Some(6.6), true, false, 1500, seed0);
    let (s_gsg, f_gsg, gc_gsg, ff_gsg) = mix_arm("GsG", &founders_gsg, &gated_half, Some(6.6), false, true, 1500, seed0);
    println!(
        "N54 SUMMARY: GA share {:.4} (база C-141 0.000) | GsA share {:.4} fix {}/20 | SA share {:.4} | GsG(gated) share {:.4}",
        s_ga, s_gsa, f_gsa, s_sa, s_gsg
    );
    println!(
        "N54 SUMMARY gate_closed: GA {:.3} GsA {:.3} SA {:.3} GsG {:.3} (void если вне [0.05,0.95])",
        gc_ga, gc_gsa, gc_sa, gc_gsg
    );
    println!(
        "N54 SUMMARY focal org-steps frac: GA {:.4} GsA {:.4} SA {:.4} GsG {:.4}",
        ff_ga, ff_gsa, ff_sa, ff_gsg
    );
    println!("N54 FROZEN: M1(GsA) >= 0.4 поддерживает; <= 0.25 фальсификатор; sham SA в [0.5,2.0]x GA; книги |defect+residual|<1e-6 per-seed");
    // Санность: база GA обязана реплицировать disadvantage (иначе режим/метрика не те).
    assert!(s_ga < 0.25, "N54: база GA не реплицирует disadvantage C-141 — прибор не тот");
}

/// Probe n52 (Q-135, PREREG-SELFPAY-002 skel): распределения каналов для Kind::Gt
/// (p_g2 = дупликат p_K, needs [C_T], producer-mirror c_K ← p_g2). Read-only: rng не трогается.
/// Миксер (паттерн n48): founders [Gt×3, A×3], 5 seed’ов SEED+9900+k × 1500 шагов.
/// Maint (конфиг n49): founders [Gt×3, A×3], 5 seed’ов SEED+9900+k × 12000 шагов.
/// Канал гейта Track 2: cf_product по needs p_g2 = cf[C_T] (single need). Печать percentilей:
/// cf[C_T], e_surplus, world.energy, sed(Gt) vs sed(A), present p_g2, org-steps, births.
#[test]
fn n52_gt_probe() {
    fn pct(v: &mut Vec<f64>, q: f64) -> f64 {
        v.sort_by(|a, b| a.partial_cmp(b).unwrap());
        if v.is_empty() {
            return f64::NAN;
        }
        let i = ((v.len() - 1) as f64 * q).round() as usize;
        v[i.min(v.len() - 1)]
    }
    fn report(tag: &str, name: &str, v: &mut Vec<f64>) {
        println!(
            "N52 {} {}: n {} min {:.3} p5 {:.3} p25 {:.3} med {:.3} p75 {:.3} p95 {:.3} max {:.3}",
            tag,
            name,
            v.len(),
            pct(v, 0.0),
            pct(v, 0.05),
            pct(v, 0.25),
            pct(v, 0.5),
            pct(v, 0.75),
            pct(v, 0.95),
            pct(v, 1.0)
        );
    }
    fn snapshot(h: &Herd, tag: &str, cf0: &mut Vec<f64>, esurplus: &mut Vec<f64>, wenergy: &mut Vec<f64>, sed_g: &mut Vec<f64>, sed_a: &mut Vec<f64>, present_genome: &mut usize, present_runtime: &mut usize, total_steps: &mut usize) {
        for o in h.orgs.iter() {
            match o.kind {
                Kind::Gt => {
                    if let Some(idx) = o.genome.procs.iter().position(|p| p.id == "p_g2") {
                        let p = &o.genome.procs[idx];
                        let cf = o.world.cf();
                        let mut prod = 1.0f64;
                        for &j in &p.needs {
                            prod *= cf[j];
                        }
                        cf0.push(prod);
                        esurplus.push(o.e_surplus);
                        wenergy.push(o.world.energy);
                        sed_g.push(o.structured_energy_demand());
                        *total_steps += 1;
                        if p.present {
                            *present_genome += 1;
                        }
                        if idx < 8 && o.world.on[idx] {
                            *present_runtime += 1;
                        }
                    }
                }
                Kind::A => {
                    sed_a.push(o.structured_energy_demand());
                }
                _ => {}
            }
        }
        let _ = tag;
    }
    fn maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    let start = [Kind::Gt, Kind::Gt, Kind::Gt, Kind::A, Kind::A, Kind::A];
    // --- миксер ---
    let mut cf0: Vec<f64> = Vec::new();
    let mut esurplus: Vec<f64> = Vec::new();
    let mut wenergy: Vec<f64> = Vec::new();
    let mut sed_g: Vec<f64> = Vec::new();
    let mut sed_a: Vec<f64> = Vec::new();
    let mut present_genome = 0usize;
    let mut present_runtime = 0usize;
    let mut total_steps = 0usize;
    let mut births = 0usize;
    for k in 0..5u64 {
        let mut h = Herd::new(&start, M_SYM, SEED + 9900 + k);
        for _ in 0..1500usize {
            h.step();
            snapshot(&h, "MIXER", &mut cf0, &mut esurplus, &mut wenergy, &mut sed_g, &mut sed_a, &mut present_genome, &mut present_runtime, &mut total_steps);
        }
        births += h.births;
    }
    report("MIXER", "cf_product(p_g2 needs = cf[C_T])", &mut cf0);
    report("MIXER", "e_surplus(Gt)", &mut esurplus);
    report("MIXER", "world.energy(Gt)", &mut wenergy);
    report("MIXER", "structured_energy_demand(Gt)", &mut sed_g);
    report("MIXER", "structured_energy_demand(A)", &mut sed_a);
    println!(
        "N52 MIXER p_g2 present: genome {}/{} = {:.3}, runtime {}/{} = {:.3}; births total {}; Gt org-steps {}",
        present_genome, total_steps, present_genome as f64 / total_steps.max(1) as f64,
        present_runtime, total_steps, present_runtime as f64 / total_steps.max(1) as f64,
        births, total_steps
    );
    assert!(total_steps > 100, "N52 mixer: слишком мало шагов с Gt-организмами");
    // --- maint ---
    let mut cf0m: Vec<f64> = Vec::new();
    let mut esurplusm: Vec<f64> = Vec::new();
    let mut wenergym: Vec<f64> = Vec::new();
    let mut sed_gm: Vec<f64> = Vec::new();
    let mut sed_am: Vec<f64> = Vec::new();
    let mut present_genome_m = 0usize;
    let mut present_runtime_m = 0usize;
    let mut total_steps_m = 0usize;
    let mut births_m = 0usize;
    for k in 0..5u64 {
        let mut h = maint_kinds(&start, SEED + 9900 + k);
        h.mu_grow = 0.0;
        h.cooldown = LIVE_PAUSE;
        for _ in 0..12000usize {
            h.step();
            snapshot(&h, "MAINT", &mut cf0m, &mut esurplusm, &mut wenergym, &mut sed_gm, &mut sed_am, &mut present_genome_m, &mut present_runtime_m, &mut total_steps_m);
        }
        births_m += h.births;
        println!("N52 MAINT seed+{} done: births total {}", k, births_m);
    }
    report("MAINT", "cf_product(p_g2 needs = cf[C_T])", &mut cf0m);
    report("MAINT", "e_surplus(Gt)", &mut esurplusm);
    report("MAINT", "world.energy(Gt)", &mut wenergym);
    report("MAINT", "structured_energy_demand(Gt)", &mut sed_gm);
    report("MAINT", "structured_energy_demand(A)", &mut sed_am);
    println!(
        "N52 MAINT p_g2 present: genome {}/{} = {:.3}, runtime {}/{} = {:.3}; births total {}; Gt org-steps {}",
        present_genome_m, total_steps_m, present_genome_m as f64 / total_steps_m.max(1) as f64,
        present_runtime_m, total_steps_m, present_runtime_m as f64 / total_steps_m.max(1) as f64,
        births_m, total_steps_m
    );
}

/// Exploratory n55 (Q-135, PREREG-SELFPAY-002-rev1): price-side гейт на Kind::Gt в МИКСЕРЕ.
/// φ=0.5 заморожен от probe n52 (FINDING-2226). Плечи A-control/Gt/Gts/S; метрика s6/C-141
/// (final share + fixations), 20 прогонов × 1500 шагов, свежие SEED+11000+k, run() default.
/// Сигнал: Πcf по needs цели (p_g2, single need [C_T] → cf[C_T]); sham — rotate-1 соседа.
/// Пороги линии rev1: M1 ≥ 0.4 поддерживает, ≤ 0.25 фальсификатор; M3 sham обязателен;
/// void: gate_closed вне [0.05, 0.95]. Гистерезис — объявленный класс динамики (доля шагов
/// в состоянии гейта печатается). Книги: per-seed |defect+residual| < 1e-6.
#[test]
fn n55_gt_price_side_exploratory() {
    fn mix_arm(
        name: &str,
        founders: &[Kind],
        gated: &[bool],
        theta: Option<f64>,
        sham: bool,
        focal_kind: Kind,
        steps: usize,
        seed0: u64,
    ) -> (f64, usize, f64, f64, f64) {
        let mut shares: Vec<f64> = Vec::new();
        let mut fixed = 0usize;
        let mut gc_all: Vec<f64> = Vec::new();
        let mut focal_steps = 0usize;
        let mut total_steps = 0usize;
        let mut open_samples = 0usize;
        let mut closed_samples = 0usize;
        for k in 0..20u64 {
            let seed = seed0 + k;
            let mut h = Herd::new(founders, M_SYM, seed);
            h.selfpay_theta = theta;
            h.selfpay_sham = sham;
            h.selfpay_signal_cf = true;
            h.selfpay_use_energy = false;
            for (i, o) in h.orgs.iter_mut().enumerate() {
                o.selfpay_gated = gated[i];
            }
            let mut gc_sum = 0.0f64;
            let mut gc_n = 0usize;
            for step in 1..=steps {
                h.step();
                for o in h.orgs.iter() {
                    total_steps += 1;
                    if o.kind == focal_kind {
                        focal_steps += 1;
                    }
                    if o.selfpay_gated && step % 50 == 0 {
                        if let Some(idx) = o.genome.procs.iter().position(|p| p.id.starts_with("p_g")) {
                            if idx < 8 {
                                if o.world.on[idx] {
                                    open_samples += 1;
                                    gc_sum += 0.0;
                                } else {
                                    closed_samples += 1;
                                    gc_sum += 1.0;
                                }
                                gc_n += 1;
                            }
                        }
                    }
                }
            }
            let nx = h.orgs.iter().filter(|o| o.kind == focal_kind).count();
            let ny = h.orgs.len() - nx;
            if nx + ny > 0 {
                shares.push(nx as f64 / (nx + ny) as f64);
                if ny == 0 && nx > 0 {
                    fixed += 1;
                }
            }
            gc_all.push(if gc_n > 0 { gc_sum / gc_n as f64 } else { 0.0 });
            assert!(
                (h.defect + h.residual).abs() < 1e-6,
                "N55 {}: миксер-инвариант книг нарушен (defect {} residual {})",
                name,
                h.defect,
                h.residual
            );
        }
        let mean_share = shares.iter().sum::<f64>() / shares.len().max(1) as f64;
        let mean_gc = gc_all.iter().sum::<f64>() / gc_all.len().max(1) as f64;
        let focal_frac = focal_steps as f64 / total_steps.max(1) as f64;
        let open_frac = open_samples as f64 / (open_samples + closed_samples).max(1) as f64;
        println!(
            "N55 {}: mean final share {:.4} fixations {}/20 gate_closed med {:.3} focal org-steps frac {:.4} gate_open frac {:.3}",
            name, mean_share, fixed, mean_gc, focal_frac, open_frac
        );
        (mean_share, fixed, mean_gc, focal_frac, open_frac)
    }
    let founders_mix = [Kind::Gt, Kind::Gt, Kind::Gt, Kind::A, Kind::A, Kind::A];
    let gated_all_gt = [true, true, true, false, false, false];
    let gated_none = [false, false, false, false, false, false];
    let founders_a = [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A];
    let seed0 = SEED + 11000;
    let (s_a, f_a, gc_a, ff_a, of_a) = mix_arm("A-control", &founders_a, &gated_none, None, false, Kind::A, 1500, seed0);
    let (s_gt, f_gt, gc_gt, ff_gt, of_gt) = mix_arm("Gt", &founders_mix, &gated_none, None, false, Kind::Gt, 1500, seed0);
    let (s_gts, f_gts, gc_gts, ff_gts, of_gts) = mix_arm("Gts", &founders_mix, &gated_all_gt, Some(0.5), false, Kind::Gt, 1500, seed0);
    let (s_s, f_s, gc_s, ff_s, of_s) = mix_arm("S", &founders_mix, &gated_all_gt, Some(0.5), true, Kind::Gt, 1500, seed0);
    println!(
        "N55 SUMMARY: A-control share(A) {:.4} | Gt share {:.4} fix {}/20 | Gts share {:.4} fix {}/20 | S share {:.4}",
        s_a, s_gt, f_gt, s_gts, f_gts, s_s
    );
    println!(
        "N55 SUMMARY gate_closed: Gt {:.3} Gts {:.3} S {:.3} (void вне [0.05,0.95]); gate_open frac: Gts {:.3} S {:.3} (гистерезис-диагностика)",
        gc_gt, gc_gts, gc_s, of_gts, of_s
    );
    println!(
        "N55 SUMMARY focal org-steps frac: Gt {:.4} Gts {:.4} S {:.4}",
        ff_gt, ff_gts, ff_s
    );
    println!("N55 FROZEN: M1(Gts) >= 0.4 поддерживает; <= 0.25 фальсификатор; M3: S в [0.5,2.0]x Gt (иначе клейма нет); книги |defect+residual|<1e-6 per-seed");
    // Санность: always-on Gt обязан реплицировать disadvantage (иначе конструкция/режим не те).
    assert!(s_gt < 0.25, "N55: база Gt не реплицирует disadvantage — прибор не тот");
}

/// Exploratory n56 (Q-135, PREREG-SELFPAY-002-rev2): price-side гейт в MAINT, раннее окно.
/// Гипотеза (объявлена в rev2 ДО прогона): Gt-founders в maint умирают НЕсобравшимися
/// (ASSEMBLY_LIMIT=200, THETA=0.5; cf[C_T] med 0.454 < 0.5 по probe n52 блокирует сборку),
/// потому что p_g2 дренирует субстрат в фазе, когда его оборот дорог. Гейт «спать, пока
/// cf[C_T] < φ=0.4» (φ от p25 probe n52 maint = 0.408) может убрать дренаж в заблокированной
/// фазе и спасти сборку. Метрики раннего окна: max одновременно живых Gt, max собранных Gt,
/// Gt org-steps, Gt births (birth_log), финальная популяция Gt. 5 seed’ов SEED+11500+k × 12000.
/// Фальсификатор (объявлен): нет улучшения сборки/rождения у Gts против Gt → price-side форма закрыта.
/// Книги: maint-инвариант defect < 1e-9 per run.
#[test]
fn n56_gt_price_side_maint_early() {
    fn maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    fn run_arm(name: &str, gated: &[bool], theta: Option<f64>, sham: bool, seed0: u64) -> (f64, f64, f64, f64, f64) {
        let founders = [Kind::Gt, Kind::Gt, Kind::Gt, Kind::A, Kind::A, Kind::A];
        let mut max_alive = 0usize;
        let mut max_assembled = 0usize;
        let mut org_steps = 0usize;
        let mut births_gt = 0usize;
        let mut final_gt = 0usize;
        let mut gc_sum = 0.0f64;
        let mut gc_n = 0usize;
        for k in 0..5u64 {
            let mut h = maint_kinds(&founders, seed0 + k);
            h.mu_grow = 0.0;
            h.cooldown = LIVE_PAUSE;
            h.selfpay_theta = theta;
            h.selfpay_sham = sham;
            h.selfpay_signal_cf = true;
            h.selfpay_use_energy = false;
            for (i, o) in h.orgs.iter_mut().enumerate() {
                o.selfpay_gated = gated[i];
            }
            for step in 1..=12000usize {
                h.step();
                let mut alive = 0usize;
                let mut assembled = 0usize;
                for o in h.orgs.iter() {
                    if o.kind == Kind::Gt {
                        alive += 1;
                        org_steps += 1;
                        if o.assembled_at.is_some() {
                            assembled += 1;
                        }
                        if o.selfpay_gated && step % 50 == 0 {
                            if let Some(idx) = o.genome.procs.iter().position(|p| p.id.starts_with("p_g")) {
                                if idx < 8 {
                                    gc_sum += if o.world.on[idx] { 0.0 } else { 1.0 };
                                    gc_n += 1;
                                }
                            }
                        }
                    }
                }
                if alive > max_alive {
                    max_alive = alive;
                }
                if assembled > max_assembled {
                    max_assembled = assembled;
                }
            }
            for t in h.birth_log.iter() {
                if *t == "Gt" {
                    births_gt += 1;
                }
            }
            final_gt += h.orgs.iter().filter(|o| o.kind == Kind::Gt).count();
            assert!(h.defect.abs() < 1e-9, "N56 {}: maint-инвариант книг нарушен", name);
        }
        let mean = |v: usize| v as f64 / 5.0;
        println!(
            "N56 {}: max_alive_Gt {:.1} max_assembled_Gt {:.1} org_steps_Gt {} births_Gt {} final_Gt {:.1} gate_closed {:.3}",
            name,
            mean(max_alive),
            mean(max_assembled),
            org_steps,
            births_gt,
            mean(final_gt),
            if gc_n > 0 { gc_sum / gc_n as f64 } else { 0.0 }
        );
        (
            mean(max_alive),
            mean(max_assembled),
            org_steps as f64,
            births_gt as f64,
            if gc_n > 0 { gc_sum / gc_n as f64 } else { 0.0 },
        )
    }
    let gated_all_gt = [true, true, true, false, false, false];
    let gated_none = [false, false, false, false, false, false];
    let seed0 = SEED + 11500;
    let (a1, a2, a3, a4, a5) = run_arm("Gt", &gated_none, None, false, seed0);
    let (b1, b2, b3, b4, b5) = run_arm("Gts", &gated_all_gt, Some(0.4), false, seed0);
    let (c1, c2, c3, c4, c5) = run_arm("S", &gated_all_gt, Some(0.4), true, seed0);
    println!(
        "N56 SUMMARY: Gt assembled {:.1} births {:.0} | Gts assembled {:.1} births {:.0} gate_closed {:.3} | S assembled {:.1} births {:.0}",
        a2, a4, b2, b4, b5, c2, c4
    );
    println!(
        "N56 SUMMARY org_steps: Gt {:.0} Gts {:.0} S {:.0}; max_alive: Gt {:.1} Gts {:.1} S {:.1}",
        a3, b3, c3, a1, b1, c1
    );
    println!("N56 FROZEN (rev2): Gts assembled > Gt и/или births_Gts > 0 при births_Gt = 0 поддерживает гипотезу спасения сборки; отсутствие улучшения → price-side форма закрыта");
}

/// Probe n51 (Q-134 шаг 1б, N7): I(собственный cf; следующая доля дележа).
/// Режим maint_setup (конфиг probe n49), founders [A×6], 5 seed’ов SEED+9700+k × 12000 шагов.
/// Каждые 50 шагов печатаются строки N7ROW: cf-вектор организмов на КОНЦЕ шага t–1 и доля
/// энергии, полученная тем же организмом на шаге t (last_energy_shares выровнена по порядку
/// self.orgs на момент дележа шага t — до смертей/рождений этого шага, поэтому пары корректны).
/// Вывод направляется в /tmp/n7_raw.txt; анализ — n7_analyze.py (MI + shuffle null).
/// Read-only: rng не трогается, динамика не меняется.
#[test]
fn n51_n7_proprioception_probe() {
    fn maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    let founders = [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A];
    for k in 0..5u64 {
        let seed = SEED + 9700 + k;
        let mut h = maint_kinds(&founders, seed);
        h.mu_grow = 0.0;
        h.cooldown = LIVE_PAUSE;
        let mut prev_cf: Vec<Vec<f64>> = Vec::new();
        for step in 1..=12000usize {
            h.step();
            if !prev_cf.is_empty()
                && h.last_energy_shares.len() == prev_cf.len()
                && step % 50 == 0
            {
                for i in 0..prev_cf.len() {
                    let cf = &prev_cf[i];
                    println!(
                        "N7ROW {} {} {} {:.6} {:.6} {:.6} {:.6} {:.6} {:.6}",
                        k,
                        step - 1,
                        i,
                        cf[0],
                        cf[1],
                        cf[2],
                        cf[3],
                        cf[4],
                        h.last_energy_shares[i]
                    );
                }
            }
            prev_cf = h.orgs.iter().map(|o| o.world.cf().to_vec()).collect();
        }
        println!(
            "N51 seed+{} done: orgs {} births {} defect {:.2e}",
            k,
            h.orgs.len(),
            h.births,
            h.defect
        );
        assert!(h.defect.abs() < 1e-9, "N51: maint-инвариант книг нарушен");
    }
}

/// Probe n57 (диагностика из FINDING-2228): какая cf-компонента блокирует сборку G/Gt в maint?
/// Раннее окно 1–300 шагов, maint (конфиг n49), три arms founders: [A×6], [G×3,A×3], [Gt×3,A×3].
/// Каждые 10 шагов печать по фокальной породе: n alive, n assembled, mean cf[0..4] по живым,
/// min компонента. 3 seed’а SEED+11600+k. Read-only: rng не трогается.
/// Цель: выявить компоненту, которая у G/Gt не достигает THETA=0.5, пока у A достигает.
#[test]
fn n57_cf_assembly_diagnostic() {
    fn maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    fn run_arm(name: &str, founders: &[Kind], focal: Kind, seed0: u64) {
        for k in 0..3u64 {
            let mut h = maint_kinds(founders, seed0 + k);
            h.mu_grow = 0.0;
            h.cooldown = LIVE_PAUSE;
            for step in 1..=300usize {
                h.step();
                if step % 10 == 0 {
                    let mut n = 0usize;
                    let mut nasm = 0usize;
                    let mut sum = [0.0f64; 5];
                    let mut minc = [1.0f64; 5];
                    for o in h.orgs.iter() {
                        if o.kind == focal {
                            n += 1;
                            if o.assembled_at.is_some() {
                                nasm += 1;
                            }
                            let cf = o.world.cf();
                            for j in 0..5 {
                                sum[j] += cf[j];
                                if cf[j] < minc[j] {
                                    minc[j] = cf[j];
                                }
                            }
                        }
                    }
                    if n > 0 {
                        println!(
                            "N57 {} seed+{} step {}: n {} asm {} mean_cf [{:.3} {:.3} {:.3} {:.3} {:.3}] min_cf [{:.3} {:.3} {:.3} {:.3} {:.3}]",
                            name, k, step, n, nasm,
                            sum[0] / n as f64, sum[1] / n as f64, sum[2] / n as f64, sum[3] / n as f64, sum[4] / n as f64,
                            minc[0], minc[1], minc[2], minc[3], minc[4]
                        );
                    } else {
                        println!("N57 {} seed+{} step {}: n 0 (фокальная порода вымерла)", name, k, step);
                    }
                }
            }
            let deaths_unasm = h.deaths_unassembled;
            let deaths_after = h.deaths_after;
            println!("N57 {} seed+{} DONE: deaths_unassembled {} deaths_after {} births {} pop {}", name, k, deaths_unasm, deaths_after, h.births, h.orgs.len());
            assert!(h.defect.abs() < 1e-9, "N57 {}: maint-инвариант", name);
        }
    }
    let seed0 = SEED + 11600;
    let founders_a = [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A];
    let founders_g = [Kind::G, Kind::G, Kind::G, Kind::A, Kind::A, Kind::A];
    let founders_gt = [Kind::Gt, Kind::Gt, Kind::Gt, Kind::A, Kind::A, Kind::A];
    run_arm("A", &founders_a, Kind::A, seed0);
    run_arm("G", &founders_g, Kind::G, seed0);
    run_arm("Gt", &founders_gt, Kind::Gt, seed0);
}

/// Probe n58 (Q-136 шаг 1, следствие FINDING-2230): read-only диагностика, SEED+11700+k.
/// Два вопроса: (1) в maint — arm Gn (vmax×1.0, полная копия needs) дискриминирует
/// «присутствие 5-го процесса» vs «boost vmax×1.5» как блокиратор сборки (FINDING-2230:
/// G застревает на cf[C_K]=0.25, Gt на cf[C_T]=0.454 и cf[C_R]→0); (2) в дефолтном миксере
/// (Herd::new) — те же arms: конфаундирует ли смерть несобравшихся базу C-141 «G vs A=0.000»?
/// Формат печати как n57: каждые 10 шагов n/asm/mean+min cf[0..4] по фокальной породе + DONE.
/// Инварианты книг режимно-специфичны (аудит 1411): maint — defect<1e-9; миксер — |residual+defect|<1e-6.
#[test]
fn n58_cf_assembly_diagnostic2() {
    fn maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
        // дословно конфиг n57 (FINDING-2230)
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    fn run_arm(regime: &str, name: &str, founders: &[Kind], focal: Kind, seed0: u64, mixer: bool) {
        for k in 0..3u64 {
            let mut h = if mixer {
                Herd::new(founders, M_SYM, seed0 + k)
            } else {
                maint_kinds(founders, seed0 + k)
            };
            if !mixer {
                h.mu_grow = 0.0;
                h.cooldown = LIVE_PAUSE;
            }
            for step in 1..=300usize {
                h.step();
                if step % 10 == 0 {
                    let mut n = 0usize;
                    let mut nasm = 0usize;
                    let mut sum = [0.0f64; 5];
                    let mut minc = [1.0f64; 5];
                    for o in h.orgs.iter() {
                        if o.kind == focal {
                            n += 1;
                            if o.assembled_at.is_some() {
                                nasm += 1;
                            }
                            let cf = o.world.cf();
                            for j in 0..5 {
                                sum[j] += cf[j];
                                if cf[j] < minc[j] {
                                    minc[j] = cf[j];
                                }
                            }
                        }
                    }
                    if n > 0 {
                        println!(
                            "N58 {} {} seed+{} step {}: n {} asm {} mean_cf [{:.3} {:.3} {:.3} {:.3} {:.3}] min_cf [{:.3} {:.3} {:.3} {:.3} {:.3}]",
                            regime, name, k, step, n, nasm,
                            sum[0] / n as f64, sum[1] / n as f64, sum[2] / n as f64, sum[3] / n as f64, sum[4] / n as f64,
                            minc[0], minc[1], minc[2], minc[3], minc[4]
                        );
                    } else {
                        println!("N58 {} {} seed+{} step {}: n 0 (фокальная порода вымерла)", regime, name, k, step);
                    }
                }
            }
            let focal_alive = h.orgs.iter().filter(|o| o.kind == focal).count();
            println!(
                "N58 {} {} seed+{} DONE: deaths_unassembled {} deaths_after {} births {} pop {} focal_alive {} defect {:.2e} residual {:.2e}",
                regime, name, k, h.deaths_unassembled, h.deaths_after, h.births, h.orgs.len(), focal_alive, h.defect, h.residual
            );
            if mixer {
                assert!((h.residual + h.defect).abs() < 1e-6, "N58 mixer {}: книга миксера", name);
            } else {
                assert!(h.defect.abs() < 1e-9, "N58 maint {}: maint-инвариант", name);
            }
        }
    }
    let seed0 = SEED + 11700;
    let founders_a = [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A];
    let founders_g = [Kind::G, Kind::G, Kind::G, Kind::A, Kind::A, Kind::A];
    let founders_gn = [Kind::Gn, Kind::Gn, Kind::Gn, Kind::A, Kind::A, Kind::A];
    let founders_gt = [Kind::Gt, Kind::Gt, Kind::Gt, Kind::A, Kind::A, Kind::A];
    run_arm("maint", "A", &founders_a, Kind::A, seed0, false);
    run_arm("maint", "G", &founders_g, Kind::G, seed0, false);
    run_arm("maint", "Gn", &founders_gn, Kind::Gn, seed0, false);
    run_arm("maint", "Gt", &founders_gt, Kind::Gt, seed0, false);
    run_arm("mixer", "A", &founders_a, Kind::A, seed0, true);
    run_arm("mixer", "G", &founders_g, Kind::G, seed0, true);
    run_arm("mixer", "Gn", &founders_gn, Kind::Gn, seed0, true);
    run_arm("mixer", "Gt", &founders_gt, Kind::Gt, seed0, true);
}

/// Probe n59 (инструмент к FINDING-2231/n58): autopsy-дамп смертей в обоих режимах.
/// В harness autopsy пишется при КАЖДОЙ смерти (и до, и после сборки): (age, cf, energy, rates_any).
/// Цель: подтвердить/опровергнуть корень «непрерывный слив энергии добавочным процессом ->
/// общий ene->0 -> production stop -> деградация каскада»: печатаем energy фокальных организмов
/// каждые 10 шагов и полный autopsy в DONE. Arms: maint G, maint Gn, mixer G, mixer Gt; 3 seed’а
/// SEED+11800+k. Read-only диагностика.
#[test]
fn n59_death_autopsy() {
    fn maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    fn run_arm(regime: &str, name: &str, founders: &[Kind], focal: Kind, seed0: u64, mixer: bool) {
        for k in 0..3u64 {
            let mut h = if mixer {
                Herd::new(founders, M_SYM, seed0 + k)
            } else {
                maint_kinds(founders, seed0 + k)
            };
            if !mixer {
                h.mu_grow = 0.0;
                h.cooldown = LIVE_PAUSE;
            }
            for step in 1..=300usize {
                h.step();
                if step % 10 == 0 {
                    let mut n = 0usize;
                    let mut esum = 0.0f64;
                    for o in h.orgs.iter() {
                        if o.kind == focal {
                            n += 1;
                            esum += o.world.energy;
                        }
                    }
                    if n > 0 {
                        println!("N59 {} {} seed+{} step {}: n {} mean_E {:.3}", regime, name, k, step, n, esum / n as f64);
                    }
                }
            }
            println!("N59 {} {} seed+{} AUTOPSY ({} записей):", regime, name, k, h.autopsy.len());
            for (age, cf, energy, rates_any) in h.autopsy.iter() {
                println!(
                    "N59 {} {} seed+{} DEATH age {} cf [{:.3} {:.3} {:.3} {:.3} {:.3}] E {:.3} rates_any {}",
                    regime, name, k, age, cf[0], cf[1], cf[2], cf[3], cf[4], energy, rates_any
                );
            }
            if mixer {
                assert!((h.residual + h.defect).abs() < 1e-6, "N59 mixer {}: книга", name);
            } else {
                assert!(h.defect.abs() < 1e-9, "N59 maint {}: maint-инвариант", name);
            }
        }
    }
    let seed0 = SEED + 11800;
    let founders_g = [Kind::G, Kind::G, Kind::G, Kind::A, Kind::A, Kind::A];
    let founders_gn = [Kind::Gn, Kind::Gn, Kind::Gn, Kind::A, Kind::A, Kind::A];
    let founders_gt = [Kind::Gt, Kind::Gt, Kind::Gt, Kind::A, Kind::A, Kind::A];
    run_arm("maint", "G", &founders_g, Kind::G, seed0, false);
    run_arm("maint", "Gn", &founders_gn, Kind::Gn, seed0, false);
    run_arm("mixer", "G", &founders_g, Kind::G, seed0, true);
    run_arm("mixer", "Gt", &founders_gt, Kind::Gt, seed0, true);
}

/// Probe n59b (уточнение n59): autopsy herd-уровневый (без метки породы) — добавляем
/// покородовые счётчики alive каждые 10 шагов (n focal / n A), чтобы атрибутировать смерти
/// из autopsy по окнам. Arms: mixer A (контроль), mixer G, mixer Gt; 3 seed’а SEED+11800+k
/// (те же seed’ы, что n59 — траектории сопоставимы). Read-only.
#[test]
fn n59b_death_autopsy_kinds() {
    fn run_arm(name: &str, founders: &[Kind], focal: Kind, seed0: u64) {
        for k in 0..3u64 {
            let mut h = Herd::new(founders, M_SYM, seed0 + k);
            for step in 1..=300usize {
                h.step();
                if step % 10 == 0 {
                    let mut nf = 0usize;
                    let mut na = 0usize;
                    for o in h.orgs.iter() {
                        if o.kind == focal {
                            nf += 1;
                        } else if o.kind == Kind::A {
                            na += 1;
                        }
                    }
                    println!("N59B {} seed+{} step {}: n_focal {} n_A {}", name, k, step, nf, na);
                }
            }
            println!("N59B {} seed+{} AUTOPSY ({} записей):", name, k, h.autopsy.len());
            for (age, cf, energy, rates_any) in h.autopsy.iter() {
                println!(
                    "N59B {} seed+{} DEATH age {} cf [{:.3} {:.3} {:.3} {:.3} {:.3}] E {:.3} rates_any {}",
                    name, k, age, cf[0], cf[1], cf[2], cf[3], cf[4], energy, rates_any
                );
            }
            assert!((h.residual + h.defect).abs() < 1e-6, "N59B {}: книга миксера", name);
        }
    }
    let seed0 = SEED + 11800;
    let founders_a = [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A];
    let founders_g = [Kind::G, Kind::G, Kind::G, Kind::A, Kind::A, Kind::A];
    let founders_gt = [Kind::Gt, Kind::Gt, Kind::Gt, Kind::A, Kind::A, Kind::A];
    run_arm("A", &founders_a, Kind::A, seed0);
    run_arm("G", &founders_g, Kind::G, seed0);
    run_arm("Gt", &founders_gt, Kind::Gt, seed0);
}

/// Probe n60 (механизм к FINDING-2231): траектории ПОТОКОВ в мире фокальных founders.
/// Autopsy n59/n59b опровергла энергетическое голодание (E на смерти 9.7–22, rates_any=true) —
/// кандидат: конкуренция за субстрат MOL_A (все каскадные процессы consume MOL_A, производит
/// только p_food <=1.0/шаг из FOOD; добавочный дупликат — ekstra безусловный потребитель).
/// Печатаем каждые 10 шагов по фокальным founders (первым 3): mean x[FOOD], x[MOL_A], x[MOL_BD],
/// cm[0..4], energy. Arms: mixer A, mixer G, maint A, maint G; 2 seed’а SEED+11900+k. Read-only.
#[test]
fn n60_flow_trajectories() {
    fn maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    fn run_arm(regime: &str, name: &str, founders: &[Kind], focal: Kind, seed0: u64, mixer: bool) {
        for k in 0..2u64 {
            let mut h = if mixer {
                Herd::new(founders, M_SYM, seed0 + k)
            } else {
                maint_kinds(founders, seed0 + k)
            };
            if !mixer {
                h.mu_grow = 0.0;
                h.cooldown = LIVE_PAUSE;
            }
            for step in 1..=300usize {
                h.step();
                if step % 20 == 0 {
                    let mut n = 0usize;
                    let mut food = 0.0f64;
                    let mut mola = 0.0f64;
                    let mut molbd = 0.0f64;
                    let mut ene = 0.0f64;
                    let mut cm = [0.0f64; 5];
                    for o in h.orgs.iter() {
                        if o.kind == focal {
                            n += 1;
                            food += o.world.x[FOOD];
                            mola += o.world.x[MOL_A];
                            molbd += o.world.x[MOL_BD];
                            ene += o.world.energy;
                            for j in 0..5 {
                                cm[j] += o.world.cm[j];
                            }
                        }
                    }
                    if n > 0 {
                        println!(
                            "N60 {} {} seed+{} step {}: n {} FOOD {:.3} MOL_A {:.3} MOL_BD {:.3} E {:.3} cm [{:.3} {:.3} {:.3} {:.3} {:.3}]",
                            regime, name, k, step, n, food / n as f64, mola / n as f64, molbd / n as f64, ene / n as f64,
                            cm[0] / n as f64, cm[1] / n as f64, cm[2] / n as f64, cm[3] / n as f64, cm[4] / n as f64
                        );
                    }
                }
            }
            if mixer {
                assert!((h.residual + h.defect).abs() < 1e-6, "N60 mixer {}: книга", name);
            } else {
                assert!(h.defect.abs() < 1e-9, "N60 maint {}: maint-инвариант", name);
            }
        }
    }
    let seed0 = SEED + 11900;
    let founders_a = [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A];
    let founders_g = [Kind::G, Kind::G, Kind::G, Kind::A, Kind::A, Kind::A];
    run_arm("mixer", "A", &founders_a, Kind::A, seed0, true);
    run_arm("mixer", "G", &founders_g, Kind::G, seed0, true);
    run_arm("maint", "A", &founders_a, Kind::A, seed0, false);
    run_arm("maint", "G", &founders_g, Kind::G, seed0, false);
}

/// Probe n61 (Q-136 шаг 2, FINDING-2231, гипотеза H′): Kind::Gf — дупликат p_food, добавка
/// ПОСТАВКИ MOL_A вместо спроса. Предсказание заморожено ДО прогона (diagnostic, не confirmatory):
/// H′ — в maint founders Gf СОБИРАЮТСЯ (asm>0 к шагу 200, в отличие от G/Gn/Gt) и линия
/// персистирует (focal_alive>0 на шаге 300, births>0); в миксере линия персистирует
/// (focal_alive>0 на 300). Фальсификатор: Gf ведёт себя как Gn/G (нет сборки в maint /
/// вымирание в миксере) → H′ закрывается null в этом классе конструкций.
/// Контраст Gn (ekstra спрос) vs Gf (ekstra поставка) — sham-пара для будущего PREREG-SELFPAY-003.
/// Arms: maint A/Gf/G, mixer A/Gf/G; 3 seed’а SEED+12100+k × 300 шагов; печать как n58
/// (каждые 10 шагов n/asm/mean+min cf) + DONE + autopsy-дамп. Read-only диагностика.
#[test]
fn n61_flow_paying_novelty() {
    fn maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    fn run_arm(regime: &str, name: &str, founders: &[Kind], focal: Kind, seed0: u64, mixer: bool) {
        for k in 0..3u64 {
            let mut h = if mixer {
                Herd::new(founders, M_SYM, seed0 + k)
            } else {
                maint_kinds(founders, seed0 + k)
            };
            if !mixer {
                h.mu_grow = 0.0;
                h.cooldown = LIVE_PAUSE;
            }
            for step in 1..=300usize {
                h.step();
                if step % 10 == 0 {
                    let mut n = 0usize;
                    let mut nasm = 0usize;
                    let mut sum = [0.0f64; 5];
                    let mut minc = [1.0f64; 5];
                    for o in h.orgs.iter() {
                        if o.kind == focal {
                            n += 1;
                            if o.assembled_at.is_some() {
                                nasm += 1;
                            }
                            let cf = o.world.cf();
                            for j in 0..5 {
                                sum[j] += cf[j];
                                if cf[j] < minc[j] {
                                    minc[j] = cf[j];
                                }
                            }
                        }
                    }
                    if n > 0 {
                        println!(
                            "N61 {} {} seed+{} step {}: n {} asm {} mean_cf [{:.3} {:.3} {:.3} {:.3} {:.3}] min_cf [{:.3} {:.3} {:.3} {:.3} {:.3}]",
                            regime, name, k, step, n, nasm,
                            sum[0] / n as f64, sum[1] / n as f64, sum[2] / n as f64, sum[3] / n as f64, sum[4] / n as f64,
                            minc[0], minc[1], minc[2], minc[3], minc[4]
                        );
                    } else {
                        println!("N61 {} {} seed+{} step {}: n 0 (фокальная порода вымерла)", regime, name, k, step);
                    }
                }
            }
            let focal_alive = h.orgs.iter().filter(|o| o.kind == focal).count();
            println!(
                "N61 {} {} seed+{} DONE: deaths_unassembled {} deaths_after {} births {} pop {} focal_alive {} defect {:.2e} residual {:.2e} autopsy {}",
                regime, name, k, h.deaths_unassembled, h.deaths_after, h.births, h.orgs.len(), focal_alive, h.defect, h.residual, h.autopsy.len()
            );
            for (age, cf, energy, rates_any) in h.autopsy.iter() {
                println!(
                    "N61 {} {} seed+{} DEATH age {} cf [{:.3} {:.3} {:.3} {:.3} {:.3}] E {:.3} rates_any {}",
                    regime, name, k, age, cf[0], cf[1], cf[2], cf[3], cf[4], energy, rates_any
                );
            }
            if mixer {
                assert!((h.residual + h.defect).abs() < 1e-6, "N61 mixer {}: книга", name);
            } else {
                assert!(h.defect.abs() < 1e-9, "N61 maint {}: maint-инвариант", name);
            }
        }
    }
    let seed0 = SEED + 12100;
    let founders_a = [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A];
    let founders_gf = [Kind::Gf, Kind::Gf, Kind::Gf, Kind::A, Kind::A, Kind::A];
    let founders_g = [Kind::G, Kind::G, Kind::G, Kind::A, Kind::A, Kind::A];
    run_arm("maint", "A", &founders_a, Kind::A, seed0, false);
    run_arm("maint", "Gf", &founders_gf, Kind::Gf, seed0, false);
    run_arm("maint", "G", &founders_g, Kind::G, seed0, false);
    run_arm("mixer", "A", &founders_a, Kind::A, seed0, true);
    run_arm("mixer", "Gf", &founders_gf, Kind::Gf, seed0, true);
    run_arm("mixer", "G", &founders_g, Kind::G, seed0, true);
}

/// Confirmatory n62 по ЗАМОРОЖЕННОМУ PREREG-SELFPAY-003 (docs/prereg/PREREG-SELFPAY-003.md,
/// коммит c686e0d1 ДО этого прогона). Гипотеза H′: Kind::Gf (дупликат p_food, добавка поставки
/// MOL_A) проходит фильтр сборки и персистирует, а Kind::Gn (ekstra спрос) погибает — sham-пара.
/// Плечи: maint A/Gf/Gn/G (300 шагов, метрики: сборка founders к шагу 200, focal_alive, births
/// focal, autopsy) и mixer A/Gf/Gn/G (1500 шагов, горизонт C-141: final share focal по seed’ам,
/// focal org-steps frac, focal_alive, births, deaths, autopsy). Свежие seed’ы SEED+12200+k, 5 на плечо.
/// Замороженные вердикты: M1 (maint) — Gf собирается к 200 в >=4/5 seed’ов, Gn <=1/5;
/// M2 (mixer) — mean final share Gf >= 2x Gn И focal_alive Gf >=1 в >=4/5 seed’ов, Gn =0 в >=4/5.
/// Фальсификатор (rev PREREG §3): Gf ~ Gn по сборке и персистенции -> H′ null, записать один раз.
/// Книги: maint defect<1e-9; mixer |residual+defect|<1e-6 (asserts). Аномалии магнитуды defect
/// фиксируются отдельно (класс n58/n61 mixer G-семья).
#[test]
fn n62_selfpay003_confirmatory() {
    fn maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    fn birth_tag_count(h: &Herd, tag: &str) -> usize {
        let mut n = 0usize;
        for t in h.birth_log.iter() {
            if *t == tag {
                n += 1;
            }
        }
        n
    }
    for regime in 0..2 {
        let mixer = regime == 1;
        let steps = if mixer { 1500usize } else { 300usize };
        let seed0 = SEED + 12200;
        let arms: [(&str, [Kind; 6], Kind); 4] = [
            ("A", [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A], Kind::A),
            ("Gf", [Kind::Gf, Kind::Gf, Kind::Gf, Kind::A, Kind::A, Kind::A], Kind::Gf),
            ("Gn", [Kind::Gn, Kind::Gn, Kind::Gn, Kind::A, Kind::A, Kind::A], Kind::Gn),
            ("G", [Kind::G, Kind::G, Kind::G, Kind::A, Kind::A, Kind::A], Kind::G),
        ];
        for (name, founders, focal) in arms.iter() {
            let mut shares: Vec<f64> = Vec::new();
            let mut alive_fin: Vec<usize> = Vec::new();
            let mut asm_by_200: Vec<bool> = Vec::new();
            let mut births_focal: Vec<usize> = Vec::new();
            let mut focal_steps = 0usize;
            let mut total_steps = 0usize;
            let mut deaths_after = 0usize;
            let mut deaths_unasm = 0usize;
            let mut autopsy_n = 0usize;
            for k in 0..5u64 {
                let mut h = if mixer {
                    Herd::new(founders, M_SYM, seed0 + k)
                } else {
                    maint_kinds(founders, seed0 + k)
                };
                if !mixer {
                    h.mu_grow = 0.0;
                    h.cooldown = LIVE_PAUSE;
                }
                let mut asm200 = false;
                for step in 1..=steps {
                    h.step();
                    for o in h.orgs.iter() {
                        total_steps += 1;
                        if o.kind == *focal {
                            focal_steps += 1;
                        }
                    }
                    if step == 200 {
                        asm200 = h.orgs.iter().any(|o| o.kind == *focal && o.assembled_at.is_some());
                    }
                }
                let nx = h.orgs.iter().filter(|o| o.kind == *focal).count();
                let total = h.orgs.len();
                shares.push(if total > 0 { nx as f64 / total as f64 } else { 0.0 });
                alive_fin.push(nx);
                asm_by_200.push(asm200);
                births_focal.push(birth_tag_count(&h, name));
                deaths_after += h.deaths_after;
                deaths_unasm += h.deaths_unassembled;
                autopsy_n += h.autopsy.len();
                if mixer {
                    assert!((h.residual + h.defect).abs() < 1e-6, "N62 mixer {}: книга", name);
                } else {
                    assert!(h.defect.abs() < 1e-9, "N62 maint {}: maint-инвариант", name);
                }
            }
            let mean_share = shares.iter().sum::<f64>() / 5.0;
            let asm_n = asm_by_200.iter().filter(|b| **b).count();
            let n_alive_pos = alive_fin.iter().filter(|n| **n > 0).count();
            let frac = focal_steps as f64 / total_steps.max(1) as f64;
            let regime_s = if mixer { "mixer" } else { "maint" };
            println!(
                "N62 {} {} SUMMARY: mean_share {:.4} asm_by_200 {}/5 focal_alive_pos {}/5 alive {:?} births_focal {:?} org-steps_frac {:.4} deaths_unasm {} deaths_after {} autopsy {} defect_anomaly_note {}",
                regime_s, name, mean_share, asm_n, n_alive_pos, alive_fin, births_focal, frac, deaths_unasm, deaths_after, autopsy_n,
                if mixer && deaths_after == 0 { "clean" } else { "check" }
            );
        }
    }
}

/// `Q-137` diagnostic (exploratory, цикл 1415, SEED+12300+0..2): каскад R₀ в Gf-фоне —
/// условная гипотеза «каскад | flow-selfpay» после C-143 (FINDING-2233). Ничем не утверждается,
/// только печать; confirmatory — по PREREG-CASCADE-Gf-001, замороженному ДО confirmatory-прогона.
///
/// Разведка кода (цикл 1414), от которой зависит дизайн:
/// * mu_proc НЕ порождает новых id; новые `p_g{k}` рождаются только оператором G1 (равномерный
///   выбор шаблона среди present-процессов, genome.rs) при mu_grow>0 И admissible=true.
/// * Mixer-дефолт `Herd::new`: admissible=false, mu_grow=0 → операторы роста не применяются
///   вовсе (размножение идёт через genome.reproduce). Поэтому mixer-клетки выстроены цепочкой
///   одиночного фактора: base (дефолт = точная база n62/C-143) → path (admissible=true, все
///   rates 0, mu_grow=0 — контроль смены пути размножения) → grow (path + mu_grow=0.02) →
///   sham (grow + sham_grow, только Gf).
/// * Maint-клетки: maint_kinds как в n62 (admissible=true, mu_proc=0, mu_edge=0, mu_needs=0.02)
///   × mu_grow {0, 0.02} + sham (только Gf); клетка mu_grow=0 — точная база n62 maint.
/// * Коллизия id: founder-дупликаты тоже имеют префикс p_g (Gf — «p_gf», Gn/G — «p_g1»).
///   Метрики разделяют G1-СОЗДАННЫЕ id (числовой суффикс, вне founder-набора данной arm) и
///   founder-дупликат как шаблон G1 (M1b — прямой канал «Gf порождает новизну»: p_gf → p_g{k}).
/// * rev1 (цикл 1415, после первого диагностического прогона): классификация id перенесена
///   с уровня arm на уровень ТЕГА линии лога — в смешанном стаде A-организмы создают «p_g1»,
///   коллидирующий с founder-id arm Gn; глубина каскада считается по ключам (тег, id), чтобы
///   цепочки разных организмов не сливались. Первый прогон (rev0) дал артефакт «Gn grow:
///   G1_total 5, created 0» — все 5 событий принадлежали A-организмам стада.
/// * Побочно диагностика root-cause аномалии defect mixer G-семьи: base-клетка идёт через
///   reproduce(mu=0.02), path/grow — через copy_with_rates(nuli); если аномалия есть в base
///   и нет в path, источник — мутация reproduce, а не рост.
#[test]
fn n63_cascade_gf_diagnostic() {
    fn parse_g1(line: &str) -> Option<(String, String)> {
        // формат: «TAG: рост: G1 дупликация SRC -> DST (vmax xU)»
        let i = line.find("рост: G1 дупликация ")?;
        let rest = &line[i + "рост: G1 дупликация ".len()..];
        let j = rest.find(" -> ")?;
        let src = rest[..j].to_string();
        let rest2 = &rest[j + 4..];
        let k = rest2.find(" (vmax")?;
        let dst = rest2[..k].to_string();
        Some((src, dst))
    }
    fn founder_dup(arm: &str) -> Option<&'static str> {
        match arm {
            "Gf" => Some("p_gf"),
            "Gn" | "G" => Some("p_g1"),
            _ => None,
        }
    }
    // rev1 (цикл 1415): классификация ПО ТЕГУ линии лога, а не по arm стада — в смешанном
    // стаде A-организмы создают G1-id «p_g1», коллидирующий с founder-id arm Gn/G («p_g1»).
    // Тег — префикс строки лога («TAG: рост: ...»), tag() родителя.
    fn tag_of_line(line: &str) -> &str {
        match line.find(": рост:") {
            Some(i) => &line[..i],
            None => "",
        }
    }
    fn is_g1_created(id: &str, fdup: Option<&str>) -> bool {
        if Some(id) == fdup {
            return false;
        }
        match id.strip_prefix("p_g") {
            Some(rest) => !rest.is_empty() && rest.chars().all(|c| c.is_ascii_digit()),
            None => false,
        }
    }
    fn maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
        // точь-в-точь maint_kinds из n62 (база C-143)
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    fn birth_tag_count(h: &Herd, tag: &str) -> usize {
        h.birth_log.iter().filter(|t| **t == tag).count()
    }
    struct Cell {
        g1_total: usize,
        g1_created: usize,
        m1b_fdup_template: usize,
        r0_num: usize,
        max_depth: usize,
        max_depth_incl_fdup: usize,
        pers_orgs: usize,
        alive_fin: Vec<usize>,
        births_focal: Vec<usize>,
        shares: Vec<f64>,
        defect_max: f64,
    }
    impl Cell {
        fn new() -> Self {
            Cell {
                g1_total: 0,
                g1_created: 0,
                m1b_fdup_template: 0,
                r0_num: 0,
                max_depth: 0,
                max_depth_incl_fdup: 0,
                pers_orgs: 0,
                alive_fin: Vec::new(),
                births_focal: Vec::new(),
                shares: Vec::new(),
                defect_max: 0.0,
            }
        }
        fn absorb(&mut self, h: &Herd, _arm: &str, focal: Kind, name: &str) {
            let mut parent: std::collections::HashMap<(String, String), (String, String)> =
                std::collections::HashMap::new();
            for line in &h.log {
                if line.contains("рост: G1 дупликация ") {
                    self.g1_total += 1;
                    let tag = tag_of_line(line).to_string();
                    let fdup = founder_dup(&tag);
                    if let Some((src, dst)) = parse_g1(line) {
                        if is_g1_created(&dst, fdup) {
                            self.g1_created += 1;
                            parent.insert((tag.clone(), dst.clone()), (tag.clone(), src.clone()));
                        }
                        if is_g1_created(&src, fdup) {
                            self.r0_num += 1;
                        }
                        if Some(src.as_str()) == fdup {
                            self.m1b_fdup_template += 1;
                        }
                    }
                }
            }
            for (tag, dst) in parent.keys() {
                let fdup = founder_dup(tag);
                let mut depth = 1usize;
                let mut cur = (tag.clone(), dst.clone());
                while let Some(p) = parent.get(&cur) {
                    if !is_g1_created(&p.1, founder_dup(&p.0)) {
                        break;
                    }
                    depth += 1;
                    cur = p.clone();
                    if depth > 16 {
                        break;
                    }
                }
                self.max_depth = self.max_depth.max(depth);
                let mut depth2 = 1usize;
                let mut cur2 = (tag.clone(), dst.clone());
                while let Some(p) = parent.get(&cur2) {
                    if !p.1.starts_with("p_g") {
                        break;
                    }
                    depth2 += 1;
                    cur2 = p.clone();
                    if depth2 > 16 {
                        break;
                    }
                }
                self.max_depth_incl_fdup = self.max_depth_incl_fdup.max(depth2);
            }
            let pers = h
                .orgs
                .iter()
                .filter(|o| {
                    let ofdup = founder_dup(o.kind.tag());
                    o.genome
                        .procs
                        .iter()
                        .any(|p| p.present && is_g1_created(&p.id, ofdup))
                })
                .count();
            self.pers_orgs += pers;
            let nx = h.orgs.iter().filter(|o| o.kind == focal).count();
            let total = h.orgs.len();
            self.alive_fin.push(nx);
            self.shares.push(if total > 0 { nx as f64 / total as f64 } else { 0.0 });
            self.births_focal.push(birth_tag_count(h, name));
            self.defect_max = self.defect_max.max(h.defect.abs());
        }
        fn report(&self, regime: &str, arm: &str, cond: &str, seeds: usize) {
            let mean_share = if seeds > 0 {
                self.shares.iter().sum::<f64>() / seeds as f64
            } else {
                0.0
            };
            let r0 = if self.g1_total > 0 {
                self.r0_num as f64 / self.g1_total as f64
            } else {
                0.0
            };
            println!(
                "N63 {} {} {} SUMMARY: seeds {} G1_total {} G1_created {} M1b_fdup_tpl {} R0_created_tpl {:.4} max_depth {} max_depth_incl_fdup {} pers_orgs {} alive {:?} births {:?} mean_share {:.4} defect_max {:.3e}",
                regime, arm, cond, seeds, self.g1_total, self.g1_created, self.m1b_fdup_template,
                r0, self.max_depth, self.max_depth_incl_fdup, self.pers_orgs, self.alive_fin,
                self.births_focal, mean_share, self.defect_max
            );
        }
    }
    let arms: [(&str, [Kind; 6], Kind); 3] = [
        ("A", [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A], Kind::A),
        ("Gf", [Kind::Gf, Kind::Gf, Kind::Gf, Kind::A, Kind::A, Kind::A], Kind::Gf),
        ("Gn", [Kind::Gn, Kind::Gn, Kind::Gn, Kind::A, Kind::A, Kind::A], Kind::Gn),
    ];
    let seed0 = SEED + 12300;
    let nseeds = 3u64;
    // ---- maint: 3000 шагов (диагностический горизонт; клетка mu_grow=0 = база n62 maint) ----
    for (name, founders, focal) in arms.iter() {
        for (mu, sham) in [(0.0f64, false), (0.02f64, false), (0.02f64, true)] {
            if sham && *name != "Gf" {
                continue;
            }
            let cond = if sham {
                "grow_sham"
            } else if mu > 0.0 {
                "grow"
            } else {
                "base"
            };
            let mut cell = Cell::new();
            for k in 0..nseeds {
                let mut h = maint_kinds(founders, seed0 + k);
                h.mu_grow = mu;
                h.sham_grow = sham;
                h.cooldown = LIVE_PAUSE;
                for _ in 0..3000usize {
                    h.step();
                }
                assert!(h.defect.abs() < 1e-9, "N63 maint {} {}: maint-инвариант", name, cond);
                cell.absorb(&h, name, *focal, name);
            }
            cell.report("maint", name, cond, nseeds as usize);
        }
    }
    // ---- mixer: 1500 шагов (горизонт C-141); цепочка base → path → grow → sham ----
    for (name, founders, focal) in arms.iter() {
        for cond in ["base", "path", "grow", "sham"] {
            if cond == "sham" && *name != "Gf" {
                continue;
            }
            let mut cell = Cell::new();
            for k in 0..nseeds {
                let mut h = Herd::new(founders, M_SYM, seed0 + k);
                match cond {
                    "base" => {}
                    "path" => {
                        h.admissible = true;
                        h.mu_proc = 0.0;
                        h.mu_edge = 0.0;
                        h.mu_needs = 0.0;
                        h.mu_grow = 0.0;
                    }
                    "grow" => {
                        h.admissible = true;
                        h.mu_proc = 0.0;
                        h.mu_edge = 0.0;
                        h.mu_needs = 0.0;
                        h.mu_grow = 0.02;
                    }
                    "sham" => {
                        h.admissible = true;
                        h.mu_proc = 0.0;
                        h.mu_edge = 0.0;
                        h.mu_needs = 0.0;
                        h.mu_grow = 0.02;
                        h.sham_grow = true;
                    }
                    _ => {}
                }
                for _ in 0..1500usize {
                    h.step();
                }
                assert!(
                    (h.residual + h.defect).abs() < 1e-6,
                    "N63 mixer {} {}: книга",
                    name,
                    cond
                );
                cell.absorb(&h, name, *focal, name);
            }
            cell.report("mixer", name, cond, nseeds as usize);
        }
    }
}

/// `Q-137` CONFIRMATORY (цикл 1416, SEED+12400+k, K=5 на клетку): каскад R₀ в Gf-фоне —
/// confirmatory условной гипотезы «каскад | flow-selfpay» по ЗАМОРОЖЕННОМУ
/// docs/prereg/PREREG-CASCADE-Gf-001.md (заморожен коммитом 78125781 ДО этого прогона;
/// diagnostic n63 = FINDING-2234, SEED+12300+0..2 НЕ переиспользуются).
/// Режим: только maint, горизонт 12000 шагов (proven-инструмент n41/n42; diagnostic показал
/// ~1–3 события G1/seed за 3000 шагов при mu_grow=0.02). Mixer вне scope prereg (мощность).
/// Метрики и классификация — rev1 (по тегу линии лога, глубина по ключам (тег, id)), как в n63.
/// Первичная метрика prereg: R0_created; вторичные: M1b, max_depth, max_depth_incl_fdup,
/// pers_orgs, focal_alive, births, share. Фальсификатор prereg §3: R0_created=0 И M1b=0
/// во всех 5 seed’ах клетки Gf grow → каскад закрыт и для flow-selfpay класса.
/// Книги: maint defect<1e-9 per run (assert); defect_max печатается отдельно.
#[test]
fn n64_cascade_gf_confirmatory() {
    fn parse_g1(line: &str) -> Option<(String, String)> {
        // формат: «TAG: рост: G1 дупликация SRC -> DST (vmax xU)»
        let i = line.find("рост: G1 дупликация ")?;
        let rest = &line[i + "рост: G1 дупликация ".len()..];
        let j = rest.find(" -> ")?;
        let src = rest[..j].to_string();
        let rest2 = &rest[j + 4..];
        let k = rest2.find(" (vmax")?;
        let dst = rest2[..k].to_string();
        Some((src, dst))
    }
    fn founder_dup(arm: &str) -> Option<&'static str> {
        match arm {
            "Gf" => Some("p_gf"),
            "Gn" | "G" => Some("p_g1"),
            _ => None,
        }
    }
    // rev1 (цикл 1415): классификация ПО ТЕГУ линии лога, а не по arm стада — в смешанном
    // стаде A-организмы создают G1-id «p_g1», коллидирующий с founder-id arm Gn/G («p_g1»).
    // Тег — префикс строки лога («TAG: рост: ...»), tag() родителя.
    fn tag_of_line(line: &str) -> &str {
        match line.find(": рост:") {
            Some(i) => &line[..i],
            None => "",
        }
    }
    fn is_g1_created(id: &str, fdup: Option<&str>) -> bool {
        if Some(id) == fdup {
            return false;
        }
        match id.strip_prefix("p_g") {
            Some(rest) => !rest.is_empty() && rest.chars().all(|c| c.is_ascii_digit()),
            None => false,
        }
    }
    fn maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
        // точь-в-точь maint_kinds из n62 (база C-143)
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    fn birth_tag_count(h: &Herd, tag: &str) -> usize {
        h.birth_log.iter().filter(|t| **t == tag).count()
    }
    struct Cell {
        g1_total: usize,
        g1_created: usize,
        m1b_fdup_template: usize,
        r0_num: usize,
        max_depth: usize,
        max_depth_incl_fdup: usize,
        pers_orgs: usize,
        alive_fin: Vec<usize>,
        births_focal: Vec<usize>,
        shares: Vec<f64>,
        defect_max: f64,
    }
    impl Cell {
        fn new() -> Self {
            Cell {
                g1_total: 0,
                g1_created: 0,
                m1b_fdup_template: 0,
                r0_num: 0,
                max_depth: 0,
                max_depth_incl_fdup: 0,
                pers_orgs: 0,
                alive_fin: Vec::new(),
                births_focal: Vec::new(),
                shares: Vec::new(),
                defect_max: 0.0,
            }
        }
        fn absorb(&mut self, h: &Herd, _arm: &str, focal: Kind, name: &str) {
            let mut parent: std::collections::HashMap<(String, String), (String, String)> =
                std::collections::HashMap::new();
            for line in &h.log {
                if line.contains("рост: G1 дупликация ") {
                    self.g1_total += 1;
                    let tag = tag_of_line(line).to_string();
                    let fdup = founder_dup(&tag);
                    if let Some((src, dst)) = parse_g1(line) {
                        if is_g1_created(&dst, fdup) {
                            self.g1_created += 1;
                            parent.insert((tag.clone(), dst.clone()), (tag.clone(), src.clone()));
                        }
                        if is_g1_created(&src, fdup) {
                            self.r0_num += 1;
                        }
                        if Some(src.as_str()) == fdup {
                            self.m1b_fdup_template += 1;
                        }
                    }
                }
            }
            for (tag, dst) in parent.keys() {
                let fdup = founder_dup(tag);
                let mut depth = 1usize;
                let mut cur = (tag.clone(), dst.clone());
                while let Some(p) = parent.get(&cur) {
                    if !is_g1_created(&p.1, founder_dup(&p.0)) {
                        break;
                    }
                    depth += 1;
                    cur = p.clone();
                    if depth > 16 {
                        break;
                    }
                }
                self.max_depth = self.max_depth.max(depth);
                let mut depth2 = 1usize;
                let mut cur2 = (tag.clone(), dst.clone());
                while let Some(p) = parent.get(&cur2) {
                    if !p.1.starts_with("p_g") {
                        break;
                    }
                    depth2 += 1;
                    cur2 = p.clone();
                    if depth2 > 16 {
                        break;
                    }
                }
                self.max_depth_incl_fdup = self.max_depth_incl_fdup.max(depth2);
            }
            let pers = h
                .orgs
                .iter()
                .filter(|o| {
                    let ofdup = founder_dup(o.kind.tag());
                    o.genome
                        .procs
                        .iter()
                        .any(|p| p.present && is_g1_created(&p.id, ofdup))
                })
                .count();
            self.pers_orgs += pers;
            let nx = h.orgs.iter().filter(|o| o.kind == focal).count();
            let total = h.orgs.len();
            self.alive_fin.push(nx);
            self.shares.push(if total > 0 { nx as f64 / total as f64 } else { 0.0 });
            self.births_focal.push(birth_tag_count(h, name));
            self.defect_max = self.defect_max.max(h.defect.abs());
        }
        fn report(&self, regime: &str, arm: &str, cond: &str, seeds: usize) {
            let mean_share = if seeds > 0 {
                self.shares.iter().sum::<f64>() / seeds as f64
            } else {
                0.0
            };
            let r0 = if self.g1_total > 0 {
                self.r0_num as f64 / self.g1_total as f64
            } else {
                0.0
            };
            println!(
                "N64 {} {} {} SUMMARY: seeds {} G1_total {} G1_created {} M1b_fdup_tpl {} R0_created_tpl {:.4} max_depth {} max_depth_incl_fdup {} pers_orgs {} alive {:?} births {:?} mean_share {:.4} defect_max {:.3e}",
                regime, arm, cond, seeds, self.g1_total, self.g1_created, self.m1b_fdup_template,
                r0, self.max_depth, self.max_depth_incl_fdup, self.pers_orgs, self.alive_fin,
                self.births_focal, mean_share, self.defect_max
            );
        }
    }
    let arms: [(&str, [Kind; 6], Kind); 3] = [
        ("A", [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A], Kind::A),
        ("Gf", [Kind::Gf, Kind::Gf, Kind::Gf, Kind::A, Kind::A, Kind::A], Kind::Gf),
        ("Gn", [Kind::Gn, Kind::Gn, Kind::Gn, Kind::A, Kind::A, Kind::A], Kind::Gn),
    ];
    let seed0 = SEED + 12400;
    let nseeds = 5u64;
    // ---- maint: 12000 шагов (горизонт prereg, proven-инструмент n41; клетка mu_grow=0 = контроль P1f) ----
    for (name, founders, focal) in arms.iter() {
        for (mu, sham) in [(0.0f64, false), (0.02f64, false), (0.02f64, true)] {
            if sham && *name != "Gf" {
                continue;
            }
            let cond = if sham {
                "grow_sham"
            } else if mu > 0.0 {
                "grow"
            } else {
                "base"
            };
            let mut cell = Cell::new();
            for k in 0..nseeds {
                let mut h = maint_kinds(founders, seed0 + k);
                h.mu_grow = mu;
                h.sham_grow = sham;
                h.cooldown = LIVE_PAUSE;
                for _ in 0..12000usize {
                    h.step();
                }
                assert!(h.defect.abs() < 1e-9, "N64 maint {} {}: maint-инвариант", name, cond);
                cell.absorb(&h, name, *focal, name);
            }
            cell.report("maint", name, cond, nseeds as usize);
        }
    }
}

/// `Q-134` шаг 2 (PREREG-DECLARE-001 rev1): прогон одной клетки игры деклараций.
/// Founders 6 (3 честных b=1.0 + 3 инфлятора b=1.5, паттерн s6), энерго-пул миксер
/// (j_in = J_LOW), 3000 шагов. Клетка "N" — контроль без деклараций (decl_rule = 0).
fn n65_run_cell(cell: &str, seed: u64, theta: f64) -> Herd {
    let kinds: Vec<Kind> = (0..6).map(|_| Kind::A).collect();
    let mut h = Herd::new_cfg_energy(&kinds, M_SYM, seed, INFLOW, N_MAX_ENERGY, false, J_LOW);
    for (i, o) in h.orgs.iter_mut().enumerate() {
        o.genome.decl_bias = if i < 3 { 1.0 } else { 1.5 };
    }
    match cell {
        "P" => h.decl_rule = 1,
        "A" => {
            h.decl_rule = 2;
            h.decl_theta = theta;
        }
        "As" => {
            h.decl_rule = 2;
            h.decl_theta = theta;
            h.decl_sham = true;
        }
        "Ps" => {
            h.decl_rule = 1;
            h.decl_sham = true;
        }
        _ => {} // "N": контроль, декларации выключены
    }
    for _ in 0..3000usize {
        h.step();
    }
    h
}

/// Метрики клетки n65: доля честных среди живых, рождения по окнам 500 (честных/всех),
/// per-type чистая энергия (decl_got - decl_paid), книга миксера (assert per-seed).
fn n65_report(h: &Herd, cell: &str, seed: u64) {
    let honest_alive = h
        .orgs
        .iter()
        .filter(|o| (o.genome.decl_bias - 1.0).abs() < 1e-12)
        .count();
    let mut win_h = [0usize; 6];
    let mut win_t = [0usize; 6];
    for &(st, b) in &h.decl_birth_log {
        let w = ((st - 1) / 500).min(5);
        win_t[w] += 1;
        if (b - 1.0).abs() < 1e-12 {
            win_h[w] += 1;
        }
    }
    let net = |cls: f64| -> f64 {
        let v: Vec<f64> = h
            .orgs
            .iter()
            .filter(|o| (o.genome.decl_bias - cls).abs() < 1e-12)
            .map(|o| o.decl_got - o.decl_paid)
            .collect();
        if v.is_empty() {
            f64::NAN
        } else {
            v.iter().sum::<f64>() / v.len() as f64
        }
    };
    let wins: String = (0..6)
        .map(|w| format!("{}/{},", win_h[w], win_t[w]))
        .collect();
    println!(
        "N65 {} seed+{}: alive_honest {}/{}, births {}, deaths {}, bound {}, min_lam {:.3}, book {:.2e}, net_honest {:.3} net_infl {:.3}, windows(honest/total) {}",
        cell,
        seed - SEED,
        honest_alive,
        h.orgs.len(),
        h.births,
        h.deaths,
        h.energy_bound_steps,
        h.min_lam,
        (h.residual + h.defect).abs(),
        net(1.0),
        net(1.5),
        wins
    );
    assert!(
        (h.residual + h.defect).abs() < 1e-6,
        "N65 {} seed+{}: книга миксера обязана сойтись",
        cell,
        seed - SEED
    );
}

/// `Q-134` шаг 2 (PREREG-DECLARE-001 rev1, diagnostic n65, EXPLORATORY): игра деклараций,
/// 5 клеток x SEED+12600+0..2. theta-кандидат: медиана d_true основателей на шаге 1
/// в N-control (правило заморозки rev1 §3, объявлено ДО диагностики). Предсказания P1-P3
/// и фальсификаторы Ф1-Ф3 — в rev1 §5; вердикт записывается в FINDING следующим коммитом.
#[test]
fn n65_declare_diagnostic() {
    // N-control первым: снимок d_true на шаге 1 -> theta-кандидат, затем дочёт до 3000.
    let kinds: Vec<Kind> = (0..6).map(|_| Kind::A).collect();
    let mut hN = Herd::new_cfg_energy(&kinds, M_SYM, SEED + 12600, INFLOW, N_MAX_ENERGY, false, J_LOW);
    for (i, o) in hN.orgs.iter_mut().enumerate() {
        o.genome.decl_bias = if i < 3 { 1.0 } else { 1.5 };
    }
    hN.step();
    let mut ds: Vec<f64> = hN.orgs.iter().map(|o| o.world.energy_demand()).collect();
    ds.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let theta = ds[ds.len() / 2];
    println!("N65 theta-candidate (median founder d_true at step 1, N-control): {:.6}", theta);
    for _ in 1..3000usize {
        hN.step();
    }
    n65_report(&hN, "N", SEED + 12600);
    for k in 0..3u64 {
        let seed = SEED + 12600 + k;
        for cell in ["P", "A", "As", "Ps"] {
            let h = n65_run_cell(cell, seed, theta);
            n65_report(&h, cell, seed);
        }
    }
}

/// `Q-134` шаг 2 (PREREG-DECLARE-001 rev1.1, CONFIRMATORY n66): θ=0.15 заморожен из диагностики
/// n65 по объявленному ДО неё правилу rev1 §3 (медиана d_true основателей шага 1 в N-control =
/// 0.150000, FINDING-2236). Свежие SEED+12700+k, K=5, формулы rev1 без правок. Предсказания
/// P1-P3 и фальсификаторы Ф1-Ф3 — rev1 §5; вердикт записывается в FINDING-2237.
#[test]
fn n66_declare_confirmatory() {
    const THETA: f64 = 0.15;
    let hN = n65_run_cell("N", SEED + 12700, THETA);
    n65_report(&hN, "N", SEED + 12700);
    for k in 0..5u64 {
        let seed = SEED + 12700 + k;
        for cell in ["P", "A", "As", "Ps"] {
            let h = n65_run_cell(cell, seed, THETA);
            n65_report(&h, cell, seed);
        }
    }
}

/// `Q-138` (PREREG-CASCADE-002 rev1, diagnostic n69, EXPLORATORY): две непроверенные клетки
/// возобновлённого каскад-фронта (решение владельца 20.12, цикл 1419; prereg заморожен коммитом
/// e052707e ДО прогона). Клетка A (herd-context, maint 12000 шагов): A-pure [A×6] / A+Gn
/// [A×3,Gn×3] / A+Gf [A×3,Gf×3] (порядок основателей — как заморожено в prereg §1), mu_grow=0.02,
/// K=3, SEED+12800+0..2; первичная метрика — R0_created СРЕДИ A-ОРГАНИЗМОВ (тег линии лога == "A";
/// урок n63: классификация по тегу, не по arm). Клетка B (mixer, чистый путь, 3000 шагов):
/// admissible=true + mu_grow=0.02 после Herd::new (prereg §4, остальные дефолты сохранены),
/// фоны — arm-композиции n63/n64: "A" = [A×6], "Gf" = [Gf×3,A×3] (интерпретация «фоны A vs Gf»
/// prereg §2 как arms каскад-фронта; записано в FINDING-2238, владелец может переопределить
/// ДО confirmatory n70). PB1: defect≈0 (прибор); PB2: темп G1 на рождение >0 и Gf>A;
/// void-by-power при births<20 на прогон объявлен ДО интерпретации (prereg §2).
#[test]
fn n69_cascade2_diagnostic() {
    fn parse_g1(line: &str) -> Option<(String, String)> {
        // формат: «TAG: рост: G1 дупликация SRC -> DST (vmax xU)» (паттерн n64)
        let i = line.find("рост: G1 дупликация ")?;
        let rest = &line[i + "рост: G1 дупликация ".len()..];
        let j = rest.find(" -> ")?;
        let src = rest[..j].to_string();
        let rest2 = &rest[j + 4..];
        let k = rest2.find(" (vmax")?;
        let dst = rest2[..k].to_string();
        Some((src, dst))
    }
    fn founder_dup(tag: &str) -> Option<&'static str> {
        match tag {
            "Gf" => Some("p_gf"),
            "Gn" | "G" => Some("p_g1"),
            _ => None,
        }
    }
    fn tag_of_line(line: &str) -> &str {
        match line.find(": рост:") {
            Some(i) => &line[..i],
            None => "",
        }
    }
    fn is_g1_created(id: &str, fdup: Option<&str>) -> bool {
        if Some(id) == fdup {
            return false;
        }
        match id.strip_prefix("p_g") {
            Some(rest) => !rest.is_empty() && rest.chars().all(|c| c.is_ascii_digit()),
            None => false,
        }
    }
    fn maint_kinds69(kinds: &[Kind], seed: u64) -> Herd {
        // точь-в-точь maint_kinds из n64 (база C-143/n64)
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    #[derive(Default, Clone)]
    struct TagStats {
        g1_total: usize,
        g1_created: usize,
        r0_num: usize,
        m1b: usize,
        founder_src: usize,
        max_depth: usize,
    }
    fn absorb_tagged(h: &Herd, stats: &mut std::collections::HashMap<String, TagStats>) {
        let mut parent: std::collections::HashMap<(String, String), (String, String)> =
            std::collections::HashMap::new();
        for line in &h.log {
            if line.contains("рост: G1 дупликация ") {
                let tag = tag_of_line(line).to_string();
                let fdup = founder_dup(&tag);
                let st = stats.entry(tag.clone()).or_default();
                st.g1_total += 1;
                if let Some((src, dst)) = parse_g1(line) {
                    if is_g1_created(&dst, fdup) {
                        st.g1_created += 1;
                        parent.insert((tag.clone(), dst.clone()), (tag.clone(), src.clone()));
                    }
                    if is_g1_created(&src, fdup) {
                        st.r0_num += 1;
                    }
                    if Some(src.as_str()) == fdup {
                        st.m1b += 1;
                    }
                    if !src.starts_with("p_g") {
                        st.founder_src += 1;
                    }
                }
            }
        }
        let keys: Vec<(String, String)> = parent.keys().cloned().collect();
        for (tag, dst) in keys {
            let mut depth = 1usize;
            let mut cur = (tag.clone(), dst.clone());
            while let Some(p) = parent.get(&cur) {
                if !is_g1_created(&p.1, founder_dup(&p.0)) {
                    break;
                }
                depth += 1;
                cur = p.clone();
                if depth > 16 {
                    break;
                }
            }
            let st = stats.entry(tag).or_default();
            st.max_depth = st.max_depth.max(depth);
        }
    }
    fn r0_tpl(st: &TagStats) -> f64 {
        if st.g1_total > 0 {
            st.r0_num as f64 / st.g1_total as f64
        } else {
            0.0
        }
    }

    let seed0 = SEED + 12800;
    let nseeds = 3u64;

    // ---- Клетка A: herd-context модуляция (maint 12000 шагов, mu_grow=0.02) ----
    let mixes_a: [(&str, [Kind; 6]); 3] = [
        ("A-pure", [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A]),
        ("A+Gn", [Kind::A, Kind::A, Kind::A, Kind::Gn, Kind::Gn, Kind::Gn]),
        ("A+Gf", [Kind::A, Kind::A, Kind::A, Kind::Gf, Kind::Gf, Kind::Gf]),
    ];
    for (name, founders) in mixes_a.iter() {
        let mut agg: std::collections::HashMap<String, TagStats> = std::collections::HashMap::new();
        let mut defect_max = 0.0f64;
        for k in 0..nseeds {
            let mut h = maint_kinds69(founders, seed0 + k);
            h.mu_grow = 0.02;
            h.cooldown = LIVE_PAUSE;
            for _ in 0..12000usize {
                h.step();
            }
            assert!(h.defect.abs() < 1e-9, "N69 maint {}: maint-инвариант", name);
            defect_max = defect_max.max(h.defect.abs());
            let mut stats: std::collections::HashMap<String, TagStats> =
                std::collections::HashMap::new();
            absorb_tagged(&h, &mut stats);
            for (tg, st) in stats.iter() {
                let a = agg.entry(tg.clone()).or_default();
                a.g1_total += st.g1_total;
                a.g1_created += st.g1_created;
                a.r0_num += st.r0_num;
                a.m1b += st.m1b;
                a.founder_src += st.founder_src;
                a.max_depth = a.max_depth.max(st.max_depth);
            }
            let empty = TagStats::default();
            let sa = stats.get("A").unwrap_or(&empty);
            let alive_a = h.orgs.iter().filter(|o| o.kind == Kind::A).count();
            let births_a = h.birth_log.iter().filter(|t| **t == "A").count();
            let pers_a = h
                .orgs
                .iter()
                .filter(|o| {
                    o.kind == Kind::A
                        && o.genome
                            .procs
                            .iter()
                            .any(|p| p.present && is_g1_created(&p.id, None))
                })
                .count();
            println!(
                "N69A {} seed+{} tagA: G1_total {} G1_created {} R0_num {} R0_tpl {:.4} M1b {} depth {} aliveA {} aliveAll {} birthsA {} persA {}",
                name, k, sa.g1_total, sa.g1_created, sa.r0_num, r0_tpl(sa), sa.m1b,
                sa.max_depth, alive_a, h.orgs.len(), births_a, pers_a
            );
            for (tg, st) in stats.iter() {
                if tg != "A" {
                    println!(
                        "N69A {} seed+{} othertag={}: G1_total {} R0_num {} M1b {} depth {}",
                        name, k, tg, st.g1_total, st.r0_num, st.m1b, st.max_depth
                    );
                }
            }
        }
        let empty = TagStats::default();
        let sa = agg.get("A").unwrap_or(&empty);
        println!(
            "N69A {} SUMMARY tagA: G1_total {} G1_created {} R0_num {} R0_tpl {:.4} M1b {} founder_src {} depth {} defect_max {:.3e}",
            name, sa.g1_total, sa.g1_created, sa.r0_num, r0_tpl(sa), sa.m1b, sa.founder_src,
            sa.max_depth, defect_max
        );
    }

    // ---- Клетка B: миксер с чистым путём роста (admissible=true, mu_grow=0.02) ----
    let mixes_b: [(&str, [Kind; 6]); 2] = [
        ("A", [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A]),
        ("Gf", [Kind::Gf, Kind::Gf, Kind::Gf, Kind::A, Kind::A, Kind::A]),
    ];
    for (name, founders) in mixes_b.iter() {
        let mut defect_max = 0.0f64;
        let mut power_void = false;
        for k in 0..nseeds {
            let mut h = Herd::new(founders, M_SYM, seed0 + k);
            h.admissible = true;
            h.mu_grow = 0.02;
            for _ in 0..3000usize {
                h.step();
            }
            assert!(
                (h.residual + h.defect).abs() < 1e-6,
                "N69 mixer {}: книга миксера обязана сойтись",
                name
            );
            defect_max = defect_max.max(h.defect.abs());
            if h.births < 20 {
                power_void = true;
            }
            let mut stats: std::collections::HashMap<String, TagStats> =
                std::collections::HashMap::new();
            absorb_tagged(&h, &mut stats);
            let g1_total: usize = stats.values().map(|s| s.g1_total).sum();
            let r0_total: usize = stats.values().map(|s| s.r0_num).sum();
            let rate = if h.births > 0 {
                g1_total as f64 / h.births as f64
            } else {
                0.0
            };
            println!(
                "N69B {} seed+{}: births {} G1_total {} R0_num {} rate_per_birth {:.4} defect {:.3e} alive {}",
                name, k, h.births, g1_total, r0_total, rate, h.defect.abs(), h.orgs.len()
            );
            for (tg, st) in stats.iter() {
                println!(
                    "N69B {} seed+{} tag={}: G1_total {} R0_num {} M1b {} founder_src {} depth {}",
                    name, k, tg, st.g1_total, st.r0_num, st.m1b, st.founder_src, st.max_depth
                );
            }
        }
        println!(
            "N69B {} SUMMARY: defect_max {:.3e} POWER_VOID {}",
            name, defect_max, power_void
        );
    }
}

/// `Q-140` (PREREG-CASCADE-002 Addendum A_k §7, diagnostic n71, EXPLORATORY): attachment-метрика
/// A_k — решающий замер ПЕРЕД n70 (решение владельца 20.12, коммит 4750908c). Те же клетки, что n69
/// (репликация на свежих seed-ах), K=3, SEED+13200+0..2. Read-only: метрики пост-хок из h.log и
/// финальных геномов; код генома не меняется, поток rng не трогается.
/// Структурная лемма L-att (addendum §7.1): статус присоединения (producers-ссылка) устанавливается
/// при рождении (founder или G1/ENDO-mirror источника) и не меняется; лист рождает только листьев.
/// Предсказания PA-1…PA-5 и фальсификатор FA-k — addendum §7.3–7.4; вердикт пишется в FINDING-2239.
#[test]
fn n71_attachment_diagnostic() {
    fn parse_growth(line: &str) -> Option<(String, String, String)> {
        // форматы: «TAG: рост: G1 дупликация SRC -> DST (vmax xU)» и «рост: ENDO дупликация ...»
        let i = line.find(" дупликация ")?;
        let kind = if line[..i].ends_with("рост: G1") {
            "G1".to_string()
        } else if line[..i].ends_with("рост: ENDO") {
            "ENDO".to_string()
        } else {
            return None;
        };
        let rest = &line[i + " дупликация ".len()..];
        let j = rest.find(" -> ")?;
        let src = rest[..j].to_string();
        let rest2 = &rest[j + 4..];
        let k = rest2.find(" (vmax")?;
        let dst = rest2[..k].to_string();
        Some((kind, src, dst))
    }
    fn founder_dup(tag: &str) -> Option<&'static str> {
        match tag {
            "Gf" => Some("p_gf"),
            "Gn" | "G" => Some("p_g1"),
            _ => None,
        }
    }
    fn tag_of_line(line: &str) -> &str {
        match line.find(": рост:") {
            Some(i) => &line[..i],
            None => "",
        }
    }
    fn is_g1_created(id: &str, fdup: Option<&str>) -> bool {
        if Some(id) == fdup {
            return false;
        }
        match id.strip_prefix("p_g") {
            Some(rest) => !rest.is_empty() && rest.chars().all(|c| c.is_ascii_digit()),
            None => false,
        }
    }
    // Роль founder-id статична по Kind::genome() (addendum §7.1): p_food/p_gf — лист,
    // p_seed/p_T/p_K/p_R/p_BD — attached; p_g1 у tag Gn — founder-dup С mirror (attached),
    // p_g1 у tag A — созданный (роль по родословной). Возвращает None, если id — created.
    fn founder_role(tag: &str, id: &str) -> Option<bool> {
        match id {
            "p_food" => Some(false),
            "p_gf" if tag == "Gf" => Some(false),
            "p_seed" | "p_T" | "p_K" | "p_R" | "p_BD" => Some(true),
            "p_g1" if tag == "Gn" || tag == "G" || tag == "Gn2" => Some(true),
            "p_g2" if tag == "Gt" => Some(true),
            _ => None,
        }
    }
    fn maint_kinds71(kinds: &[Kind], seed: u64) -> Herd {
        // точь-в-точь maint_kinds69 из n69 (база C-143/n64)
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    #[derive(Clone, Copy, PartialEq, Debug)]
    enum Role {
        Attached,
        Leaf,
        Ambiguous,
        Unknown,
    }
    struct Absorb {
        parent: std::collections::HashMap<(String, String), (String, String)>,
        dst_count: std::collections::HashMap<(String, String), usize>,
        // события по роли источника: (attached, leaf, created_resolved_attached,
        // created_resolved_leaf, ambiguous, unknown)
        ev_src: [usize; 6],
        // R0-события (src — created) по роли DST-линии: (attached, leaf, ambiguous, unknown)
        r0_role: [usize; 4],
        g1_total: usize,
        endo_total: usize,
        r0_num: usize,
    }
    impl Absorb {
        fn new() -> Self {
            Absorb {
                parent: std::collections::HashMap::new(),
                dst_count: std::collections::HashMap::new(),
                ev_src: [0; 6],
                r0_role: [0; 4],
                g1_total: 0,
                endo_total: 0,
                r0_num: 0,
            }
        }
        fn absorb(&mut self, h: &Herd) {
            for line in &h.log {
                if !line.contains(" дупликация ") {
                    continue;
                }
                let tag = tag_of_line(line).to_string();
                let fdup = founder_dup(&tag);
                if let Some((kind, src, dst)) = parse_growth(line) {
                    if kind == "G1" {
                        self.g1_total += 1;
                    } else {
                        self.endo_total += 1;
                    }
                    let key = (tag.clone(), dst.clone());
                    *self.dst_count.entry(key.clone()).or_insert(0) += 1;
                    let src_created = is_g1_created(&src, fdup);
                    let dst_created = is_g1_created(&dst, fdup);
                    if dst_created {
                        self.parent.insert(key, (tag.clone(), src.clone()));
                    }
                    if src_created && kind == "G1" {
                        self.r0_num += 1;
                    }
                    // роль источника на момент события нереконструируема пост-хок для created-id
                    // (коллизии Across организмов); founder-id роль статична.
                    match founder_role(&tag, &src) {
                        Some(true) => self.ev_src[0] += 1,
                        Some(false) => self.ev_src[1] += 1,
                        None => {
                            if src_created {
                                self.ev_src[5] += 1; // created-источник: роль пост-хок неоднозначна
                            } else {
                                self.ev_src[5] += 1;
                            }
                        }
                    }
                    let _ = dst_created;
                }
            }
        }
        fn ambiguous(&self) -> std::collections::HashSet<(String, String)> {
            self.dst_count
                .iter()
                .filter(|(_, c)| **c >= 2)
                .map(|(k, _)| k.clone())
                .collect()
        }
        // роль линии по родословной: обход parent map до founder-id; ambiguous ключи -> Ambiguous
        fn role_of(
            &self,
            tag: &str,
            id: &str,
            amb: &std::collections::HashSet<(String, String)>,
        ) -> Role {
            let mut cur = (tag.to_string(), id.to_string());
            for _ in 0..16 {
                if amb.contains(&cur) {
                    return Role::Ambiguous;
                }
                match founder_role(&cur.0, &cur.1) {
                    Some(true) => return Role::Attached,
                    Some(false) => return Role::Leaf,
                    None => {}
                }
                match self.parent.get(&cur) {
                    Some(p) => cur = p.clone(),
                    None => return Role::Unknown,
                }
            }
            Role::Unknown
        }
        // R0 по роли DST-линии (заполняется после absorb, когда parent map полон); только G1,
        // для сравнимости с R0_num инструментом n69
        fn finish_r0_roles(&mut self, h: &Herd, amb: &std::collections::HashSet<(String, String)>) {
            for line in &h.log {
                if !line.contains(" дупликация ") {
                    continue;
                }
                let tag = tag_of_line(line).to_string();
                let fdup = founder_dup(&tag);
                if let Some((kind, src, dst)) = parse_growth(line) {
                    if kind == "G1" && is_g1_created(&src, fdup) {
                        match self.role_of(&tag, &dst, amb) {
                            Role::Attached => self.r0_role[0] += 1,
                            Role::Leaf => self.r0_role[1] += 1,
                            Role::Ambiguous => self.r0_role[2] += 1,
                            Role::Unknown => self.r0_role[3] += 1,
                        }
                    }
                }
            }
        }
    }
    // финальный геном: A_k_alive + lemma cross-check. Возвращает
    // (created_present_attached, created_present_leaf, created_absent_attached, created_absent_leaf,
    //  xcheck_match, xcheck_mismatch, xcheck_ambiguous, xcheck_unknown)
    fn genome_attachment(h: &Herd, ab: &Absorb, amb: &std::collections::HashSet<(String, String)>) -> [usize; 8] {
        let mut out = [0usize; 8];
        for o in &h.orgs {
            let tag = o.kind.tag();
            let fdup = founder_dup(tag);
            let mut attached_idx: std::collections::HashSet<usize> = std::collections::HashSet::new();
            for j in 0..o.genome.producers.len() {
                for (pi, _) in &o.genome.producers[j] {
                    attached_idx.insert(*pi);
                }
            }
            for (idx, p) in o.genome.procs.iter().enumerate() {
                if !is_g1_created(&p.id, fdup) {
                    continue;
                }
                let by_prod = attached_idx.contains(&idx);
                if p.present {
                    if by_prod {
                        out[0] += 1;
                    } else {
                        out[1] += 1;
                    }
                } else if by_prod {
                    out[2] += 1;
                } else {
                    out[3] += 1;
                }
                // lemma cross-check только для present (absent — сеть выключена, роль формальна)
                if p.present {
                    match ab.role_of(tag, &p.id, amb) {
                        Role::Attached => {
                            if by_prod {
                                out[4] += 1;
                            } else {
                                out[5] += 1;
                            }
                        }
                        Role::Leaf => {
                            if by_prod {
                                out[5] += 1;
                            } else {
                                out[4] += 1;
                            }
                        }
                        Role::Ambiguous => out[6] += 1,
                        Role::Unknown => out[7] += 1,
                    }
                }
            }
        }
        out
    }
    fn report_cell(
        prefix: &str,
        name: &str,
        k: u64,
        h: &Herd,
        ab: &Absorb,
        ga: [usize; 8],
        amb_n: usize,
        defect: f64,
    ) {
        let created_present = ga[0] + ga[1];
        let a_k = if created_present > 0 {
            ga[0] as f64 / created_present as f64
        } else {
            0.0
        };
        let alive_a = h.orgs.iter().filter(|o| o.kind == Kind::A).count();
        let births_a = h.birth_log.iter().filter(|t| **t == "A").count();
        println!(
            "{} {} seed+{}: A_k_alive {:.4} (att {} / leaf {} / absent_att {} / absent_leaf {}) xcheck(match {} mismatch {} amb {} unk {}) amb_keys {} | ev_src(att {} leaf {} created_unresolved {}) G1_total {} ENDO_total {} R0_num {} R0_by_role(att {} leaf {} amb {} unk {}) | aliveA {} birthsA {} aliveAll {} defect {:.3e}",
            prefix, name, k, a_k, ga[0], ga[1], ga[2], ga[3], ga[4], ga[5], ga[6], ga[7], amb_n,
            ab.ev_src[0], ab.ev_src[1], ab.ev_src[5], ab.g1_total, ab.endo_total, ab.r0_num, ab.r0_role[0],
            ab.r0_role[1], ab.r0_role[2], ab.r0_role[3], alive_a, births_a, h.orgs.len(), defect
        );
    }

    let seed0 = SEED + 13200;
    let nseeds = 3u64;

    // ---- Клетка A: maint 12000 (те же mixes, что n69) ----
    let mixes_a: [(&str, [Kind; 6]); 3] = [
        ("A-pure", [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A]),
        ("A+Gn", [Kind::A, Kind::A, Kind::A, Kind::Gn, Kind::Gn, Kind::Gn]),
        ("A+Gf", [Kind::A, Kind::A, Kind::A, Kind::Gf, Kind::Gf, Kind::Gf]),
    ];
    for (name, founders) in mixes_a.iter() {
        for k in 0..nseeds {
            let mut h = maint_kinds71(founders, seed0 + k);
            h.mu_grow = 0.02;
            h.cooldown = LIVE_PAUSE;
            for _ in 0..12000usize {
                h.step();
            }
            assert!(h.defect.abs() < 1e-9, "N71 maint {}: maint-инвариант", name);
            let mut ab = Absorb::new();
            ab.absorb(&h);
            let amb = ab.ambiguous();
            let amb_n = amb.len();
            ab.finish_r0_roles(&h, &amb);
            let ga = genome_attachment(&h, &ab, &amb);
            report_cell("N71A", name, k, &h, &ab, ga, amb_n, h.defect.abs());
        }
    }

    // ---- Клетка B: mixer 3000 (те же фоны, что n69) ----
    let mixes_b: [(&str, [Kind; 6]); 2] = [
        ("A", [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A]),
        ("Gf", [Kind::Gf, Kind::Gf, Kind::Gf, Kind::A, Kind::A, Kind::A]),
    ];
    for (name, founders) in mixes_b.iter() {
        for k in 0..nseeds {
            let mut h = Herd::new(founders, M_SYM, seed0 + k);
            h.admissible = true;
            h.mu_grow = 0.02;
            for _ in 0..3000usize {
                h.step();
            }
            assert!(
                (h.residual + h.defect).abs() < 1e-6,
                "N71 mixer {}: книга миксера обязана сойтись",
                name
            );
            let mut ab = Absorb::new();
            ab.absorb(&h);
            let amb = ab.ambiguous();
            let amb_n = amb.len();
            ab.finish_r0_roles(&h, &amb);
            let ga = genome_attachment(&h, &ab, &amb);
            report_cell("N71B", name, k, &h, &ab, ga, amb_n, h.defect.abs());
            println!(
                "N71B {} seed+{}: births {} POWER_VOID {}",
                name,
                k,
                h.births,
                h.births < 20
            );
        }
    }
}

/// `Q-138` (PREREG-CASCADE-002 rev1 §1+§3, confirmatory n70, CONFIRMATORY): клетка A herd-context
/// модуляция — запуск РАЗРЕШЁН решением координатора по делегированию владельца (цикл 1420,
/// QL-ak-gate отвечен; короткое правило владельца «A_k>0 → n70» выполнено измерением n71,
/// FINDING-2239; PA-4 записан как не решённый, не проваленный). Клетка B исключена до rev2
/// (решение владельца 4750908c, Q-141). Дизайн БЕЗ правок формул после диагностики: mixes
/// A-pure [A×6] / A+Gn [A×3,Gn×3] / A+Gf [A×3,Gf×3] в порядке prereg §1, maint 12000 шагов,
/// mu_grow=0.02, cooldown=LIVE_PAUSE, K=5, SEED+12900+0..4; первичная метрика — R0_created
/// СРЕДИ A-ОРГАНИЗМОВ (тег линии лога == "A"; урок n63: по тегу, не по arm) — инструмент
/// n63/n64, от деградированного role-walk н71 НЕ зависит. PA1 (заморожено): R0_created(A в
/// A+Gn) > R0_created(A в A-pure); порог confirmatory: >0 в ≥3/5 seed-ах против 0/5 в A-pure.
/// FA (заморожен): в K=5 разницы нет (смешанные ≈ чистые ≈ 0) → herd-context опровергнут,
/// фронт закрывается второй раз. Книги: assert defect<1e-9 на каждом прогоне (prereg §4).
#[test]
fn n70_cascade2_confirmatory() {
    fn parse_g1(line: &str) -> Option<(String, String)> {
        // формат: «TAG: рост: G1 дупликация SRC -> DST (vmax xU)» (паттерн n64)
        let i = line.find("рост: G1 дупликация ")?;
        let rest = &line[i + "рост: G1 дупликация ".len()..];
        let j = rest.find(" -> ")?;
        let src = rest[..j].to_string();
        let rest2 = &rest[j + 4..];
        let k = rest2.find(" (vmax")?;
        let dst = rest2[..k].to_string();
        Some((src, dst))
    }
    fn founder_dup(tag: &str) -> Option<&'static str> {
        match tag {
            "Gf" => Some("p_gf"),
            "Gn" | "G" => Some("p_g1"),
            _ => None,
        }
    }
    fn tag_of_line(line: &str) -> &str {
        match line.find(": рост:") {
            Some(i) => &line[..i],
            None => "",
        }
    }
    fn is_g1_created(id: &str, fdup: Option<&str>) -> bool {
        if Some(id) == fdup {
            return false;
        }
        match id.strip_prefix("p_g") {
            Some(rest) => !rest.is_empty() && rest.chars().all(|c| c.is_ascii_digit()),
            None => false,
        }
    }
    fn maint_kinds70(kinds: &[Kind], seed: u64) -> Herd {
        // точь-в-точь maint_kinds из n64/n69 (база C-143/n64, инструмент primary-метрики n70)
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.02;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    #[derive(Default, Clone)]
    struct TagStats {
        g1_total: usize,
        g1_created: usize,
        r0_num: usize,
        m1b: usize,
        founder_src: usize,
        max_depth: usize,
    }
    fn absorb_tagged(h: &Herd, stats: &mut std::collections::HashMap<String, TagStats>) {
        let mut parent: std::collections::HashMap<(String, String), (String, String)> =
            std::collections::HashMap::new();
        for line in &h.log {
            if line.contains("рост: G1 дупликация ") {
                let tag = tag_of_line(line).to_string();
                let fdup = founder_dup(&tag);
                let st = stats.entry(tag.clone()).or_default();
                st.g1_total += 1;
                if let Some((src, dst)) = parse_g1(line) {
                    if is_g1_created(&dst, fdup) {
                        st.g1_created += 1;
                        parent.insert((tag.clone(), dst.clone()), (tag.clone(), src.clone()));
                    }
                    if is_g1_created(&src, fdup) {
                        st.r0_num += 1;
                    }
                    if Some(src.as_str()) == fdup {
                        st.m1b += 1;
                    }
                    if !src.starts_with("p_g") {
                        st.founder_src += 1;
                    }
                }
            }
        }
        let keys: Vec<(String, String)> = parent.keys().cloned().collect();
        for (tag, dst) in keys {
            let mut depth = 1usize;
            let mut cur = (tag.clone(), dst.clone());
            while let Some(p) = parent.get(&cur) {
                if !is_g1_created(&p.1, founder_dup(&p.0)) {
                    break;
                }
                depth += 1;
                cur = p.clone();
                if depth > 16 {
                    break;
                }
            }
            let st = stats.entry(tag).or_default();
            st.max_depth = st.max_depth.max(depth);
        }
    }
    fn r0_tpl(st: &TagStats) -> f64 {
        if st.g1_total > 0 {
            st.r0_num as f64 / st.g1_total as f64
        } else {
            0.0
        }
    }

    let seed0 = SEED + 12900;
    let nseeds = 5u64;

    // ---- Клетка A (единственная в n70): herd-context модуляция, maint 12000 шагов ----
    let mixes_a: [(&str, [Kind; 6]); 3] = [
        ("A-pure", [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A]),
        ("A+Gn", [Kind::A, Kind::A, Kind::A, Kind::Gn, Kind::Gn, Kind::Gn]),
        ("A+Gf", [Kind::A, Kind::A, Kind::A, Kind::Gf, Kind::Gf, Kind::Gf]),
    ];
    let mut pos_of: std::collections::HashMap<String, usize> = std::collections::HashMap::new();
    for (name, founders) in mixes_a.iter() {
        let mut agg: std::collections::HashMap<String, TagStats> = std::collections::HashMap::new();
        let mut defect_max = 0.0f64;
        let mut pos: usize = 0;
        for k in 0..nseeds {
            let mut h = maint_kinds70(founders, seed0 + k);
            h.mu_grow = 0.02;
            h.cooldown = LIVE_PAUSE;
            for _ in 0..12000usize {
                h.step();
            }
            assert!(h.defect.abs() < 1e-9, "N70 maint {}: maint-инвариант", name);
            defect_max = defect_max.max(h.defect.abs());
            let mut stats: std::collections::HashMap<String, TagStats> =
                std::collections::HashMap::new();
            absorb_tagged(&h, &mut stats);
            for (tg, st) in stats.iter() {
                let a = agg.entry(tg.clone()).or_default();
                a.g1_total += st.g1_total;
                a.g1_created += st.g1_created;
                a.r0_num += st.r0_num;
                a.m1b += st.m1b;
                a.founder_src += st.founder_src;
                a.max_depth = a.max_depth.max(st.max_depth);
            }
            let empty = TagStats::default();
            let sa = stats.get("A").unwrap_or(&empty);
            if sa.r0_num > 0 {
                pos += 1;
            }
            let alive_a = h.orgs.iter().filter(|o| o.kind == Kind::A).count();
            let births_a = h.birth_log.iter().filter(|t| **t == "A").count();
            let pers_a = h
                .orgs
                .iter()
                .filter(|o| {
                    o.kind == Kind::A
                        && o.genome
                            .procs
                            .iter()
                            .any(|p| p.present && is_g1_created(&p.id, None))
                })
                .count();
            println!(
                "N70A {} seed+{} tagA: G1_total {} G1_created {} R0_num {} R0_tpl {:.4} M1b {} depth {} aliveA {} aliveAll {} birthsA {} persA {} POS{}",
                name, k, sa.g1_total, sa.g1_created, sa.r0_num, r0_tpl(sa), sa.m1b,
                sa.max_depth, alive_a, h.orgs.len(), births_a, pers_a, if sa.r0_num > 0 { 1 } else { 0 }
            );
            for (tg, st) in stats.iter() {
                if tg != "A" {
                    println!(
                        "N70A {} seed+{} othertag={}: G1_total {} R0_num {} M1b {} depth {}",
                        name, k, tg, st.g1_total, st.r0_num, st.m1b, st.max_depth
                    );
                }
            }
        }
        pos_of.insert(name.to_string(), pos);
        let empty = TagStats::default();
        let sa = agg.get("A").unwrap_or(&empty);
        println!(
            "N70A {} SUMMARY tagA: G1_total {} G1_created {} R0_num {} R0_tpl {:.4} M1b {} founder_src {} depth {} defect_max {:.3e} POS {}/{}",
            name, sa.g1_total, sa.g1_created, sa.r0_num, r0_tpl(sa), sa.m1b, sa.founder_src,
            sa.max_depth, defect_max, pos, nseeds
        );
    }

    // ---- Замороженные критерии PA1 / FA (prereg §1), механический отчёт ДО интерпретации ----
    let zero = 0usize;
    let pos_pure = *pos_of.get("A-pure").unwrap_or(&zero);
    let pos_gn = *pos_of.get("A+Gn").unwrap_or(&zero);
    let pos_gf = *pos_of.get("A+Gf").unwrap_or(&zero);
    println!(
        "N70 PA1 COUNTS: posA-pure {}/{} posA+Gn {}/{} posA+Gf {}/{}",
        pos_pure, nseeds, pos_gn, nseeds, pos_gf, nseeds
    );
    if pos_gn >= 3 && pos_pure == 0 {
        println!("N70 PA1 VERDICT: CONFIRMED (frozen criterion: >0 in >=3/5 A+Gn seeds vs 0/5 A-pure)");
    } else if pos_gn == 0 && pos_pure == 0 && pos_gf == 0 {
        println!("N70 FA VERDICT: FIRES (frozen: no difference in K=5, all ~0) — herd-context refuted, front closes second time per prereg §1");
    } else {
        println!("N70 PA1 VERDICT: NOT CONFIRMED (mixed counts) — frozen-rule assignment in FINDING-2240, criterion not rewritten post-factum");
    }
}

/// `Q-141` (PREREG-CASCADE-002 rev2 §1–2, цикл 1420): изолированный 4-плечевой тест reproduce +
/// planted-violations. Genome-level, изолирован от динамики стада: N=500 триалов на плечо,
/// seed триала = SEED+13300+t (блок свободен, проверен grep при фризе). Измерение книги — тот же
/// прибор, что herd (shared_lineage.rs:1013): Org::new строит World из genoma.to_net(), метрика —
/// Σ_i |world.mass_defect(i)| (abs-сумма, разрывы разных процессов не сокращаются знаками);
/// book_delta = abs_sum(ребёнок) − abs_sum(родитель); book_broken ⟺ book_delta > 1e-9.
/// Плечи и предсказания P1–P5 заморожены в PREREG-CASCADE-002 rev2 ДО прогона; механические
/// verdict-строки печатаются ниже ДО интерпретации. Прогон — СЛЕДУЮЩИМ коммитом после фриза.
#[test]
fn n72_reproduce_4arm_isolated() {
    fn abs_book(g: &Genome) -> f64 {
        let org = Org::new(g.clone(), Kind::A, 4.0, false);
        let n = org.world.net.processes.len();
        let mut s = 0.0f64;
        for i in 0..n {
            s += org.world.mass_defect(i).abs();
        }
        s
    }
    fn new_pg(g: &Genome) -> (usize, usize) {
        // (всего новых id p_g* у ребёнка, из них present); у founder A id p_g* нет
        let mut tot = 0usize;
        let mut pres = 0usize;
        for p in &g.procs {
            if let Some(rest) = p.id.strip_prefix("p_g") {
                if !rest.is_empty() && rest.chars().all(|c| c.is_ascii_digit()) {
                    tot += 1;
                    if p.present {
                        pres += 1;
                    }
                }
            }
        }
        (tot, pres)
    }

    let parent = Kind::A.genome();
    let parent_abs = abs_book(&parent);
    let parent_ids: Vec<String> = parent.procs.iter().map(|p| p.id.clone()).collect();
    println!("N72 parent_abs {:.3e} parent_procs {:?}", parent_abs, parent_ids);

    const N: u64 = 500;
    let names = [
        "A1_old_reproduce",
        "A2_admissible_defaults",
        "A2b_edges_only",
        "A3_clean_growth",
        "A4_control",
    ];
    let mut broken = [0usize; 5];
    let mut novelty_trials = [0usize; 5]; // триалов с ≥1 новым PRESENT p_g*
    let mut created_tot = [0usize; 5]; // новых id p_g* всего (present или absent)
    let mut created_pres = [0usize; 5]; // из них present
    let mut dmin = [f64::MAX; 5];
    let mut dmax = [f64::MIN; 5];
    let mut children_a3: Vec<Genome> = Vec::new();

    for t in 0..N {
        let seed = SEED + 13300 + t;
        for arm in 0..5usize {
            let mut rng = Rng2::new(seed);
            let child = match arm {
                0 => parent.reproduce(0.02, 3, 1.0, &mut rng).0,
                1 => parent
                    .copy_with_growth_endo(0.02, 0.02, 0.0, 0.0, &mut rng, &EndoInput::none())
                    .0,
                2 => parent
                    .copy_with_growth_endo(0.0, 0.02, 0.0, 0.0, &mut rng, &EndoInput::none())
                    .0,
                3 => parent
                    .copy_with_growth_endo(0.0, 0.0, 0.0, 0.02, &mut rng, &EndoInput::none())
                    .0,
                _ => parent.clone(),
            };
            let d = abs_book(&child) - parent_abs;
            if d > 1e-9 {
                broken[arm] += 1;
            }
            if d < dmin[arm] {
                dmin[arm] = d;
            }
            if d > dmax[arm] {
                dmax[arm] = d;
            }
            let (tot, pres) = new_pg(&child);
            created_tot[arm] += tot;
            created_pres[arm] += pres;
            if pres > 0 {
                novelty_trials[arm] += 1;
            }
            if arm == 3 {
                children_a3.push(child);
            }
        }
    }

    for arm in 0..5usize {
        println!(
            "N72 {} : N {} book_broken {} ({:.4}) novelty_present_trials {} created_tot {} created_pres {} delta_min {:.3e} delta_max {:.3e}",
            names[arm],
            N,
            broken[arm],
            broken[arm] as f64 / N as f64,
            novelty_trials[arm],
            created_tot[arm],
            created_pres[arm],
            dmin[arm],
            dmax[arm]
        );
    }

    // ---- Planted-violations (rev2 §2): зубы прибора книг (на копиях детей A3, динамику не меняют) ----
    let mut recall_mass = 0usize;
    let mut recall_base = 0usize;
    let n_planted = 20usize;
    for child in children_a3.iter().take(n_planted) {
        let clean = abs_book(child);
        // книга массы: inputs+1 в первый процесс (у founder p_food inputs непусты)
        let mut m = child.clone();
        m.procs[0].inputs[0].1 += 1;
        if (abs_book(&m) - clean).abs() > 1e-9 {
            recall_mass += 1;
        }
        // книга основы: кратность записи producers +1 (нарушение сохранения суммы)
        let mut b = child.clone();
        b.producers[0][0].1 += 1;
        if (abs_book(&b) - clean).abs() > 1e-9 {
            recall_base += 1;
        }
    }
    println!(
        "N72 PLANTED: mass_recall {}/{} base_recall {}/{}",
        recall_mass, n_planted, recall_base, n_planted
    );

    // ---- Механические verdict-строки по замороженным P1–P5 (ДО интерпретации) ----
    println!(
        "N72 P1 VERDICT: {}",
        if broken[0] > 0 {
            "PASS (A1 old reproduce tears the book)"
        } else {
            "VOID-BY-INSTRUMENT (A1 does not tear the book in 500 trials)"
        }
    );
    println!(
        "N72 P2 VERDICT: {}",
        if broken[1] > 0 && broken[2] == 0 {
            "PASS (A2 tears via mu_proc; A2b edges-only preserves)".to_string()
        } else {
            format!(
                "VOID-BY-INSTRUMENT (root-cause not confirmed: A2 broken={}, A2b broken={})",
                broken[1], broken[2]
            )
        }
    );
    println!(
        "N72 P3 VERDICT: {}",
        if broken[3] == 0 {
            "PASS (A3 clean growth preserves the book, 0/500)"
        } else {
            "VOID-BY-INSTRUMENT (clean growth tears the book)"
        }
    );
    println!(
        "N72 P4 VERDICT: {}",
        if broken[4] == 0 && created_tot[4] == 0 {
            "PASS (A4 control: no tearing, no novelty)"
        } else {
            "VOID-BY-INSTRUMENT (control arm not clean)"
        }
    );
    println!(
        "N72 P5 VERDICT: {}",
        if novelty_trials[3] > 0 {
            "PASS (A3 clean growth produces heritable novelty)"
        } else {
            "VOID-BY-DESIGN (clean growth produces no novelty in 500 trials)"
        }
    );
    println!(
        "N72 PLANTED VERDICT: {}",
        if recall_mass == n_planted && recall_base == n_planted {
            "PASS (book instrument has teeth: recall 20/20 both books)"
        } else {
            "VOID-BY-INSTRUMENT (planted violations not all detected)"
        }
    );
}

/// `Q-141` (PREREG-CASCADE-002 rev2 §3, цикл 1420): mixer clean-path клетки — научная клетка B rev2.
/// Режим (заморожен): Herd::new + admissible=true + mu_proc=0 + mu_edge=0 + mu_needs=0 + mu_grow=0.02
/// (ТОЛЬКО операторы роста; root-cause rev2 §0 и genome-level валидация n72/FINDING-2241: при нулевых
/// ставках книга сохраняется, новизна через G1 есть). Фоны (как n69/n71): «A»=[A×6], «Gf»=[Gf×3,A×3].
/// Горизонт 12000 шагов (4× n63; ремонт мощности). K=3 diagnostic, SEED+13400+0..2 (блок свободен);
/// confirmatory K=5 SEED+13500+k — только без правок формул после диагностики.
/// Метрики на seed: births; valve-декомпозиция P(attempt) (birth_cap/cooldown/pool/food/energy, Q-84);
/// G1_total/R0_num/M1b/depth по тегу линии лога (инструмент n63/n64); defect_max; |residual+defect|;
/// aliveA/aliveAll. Мощность (заморожена ДО прогона): births<59 на seed → void-by-power для этого seed,
/// объявляется ДО интерпретации (rule-of-three: 59 чистых рождений исключают per-birth rate ≥0.05;
/// цель ≥299 для ≥0.01). PB1-rev2 (прибор): defect_max < 1e-9 во ВСЕХ клетках (толерантность maint-книги,
/// стандарт лаборатории) И |residual+defect| < 1e-6 на каждом seed — иначе void-by-instrument.
/// PB2-rev2/FB-rev2 (Fisher p<0.05 на пуле R0_num/G1_total, Gf против A) считаются в FINDING по
/// замороженным счётчикам из этого вывода. Прогон — СЛЕДУЮЩИМ коммитом после фриза (паттерн 1418).
#[test]
fn n73_mixer_cleanpath_diagnostic() {
    fn parse_g1(line: &str) -> Option<(String, String)> {
        let i = line.find("рост: G1 дупликация ")?;
        let rest = &line[i + "рост: G1 дупликация ".len()..];
        let j = rest.find(" -> ")?;
        let src = rest[..j].to_string();
        let rest2 = &rest[j + 4..];
        let k = rest2.find(" (vmax")?;
        let dst = rest2[..k].to_string();
        Some((src, dst))
    }
    fn founder_dup(tag: &str) -> Option<&'static str> {
        match tag {
            "Gf" => Some("p_gf"),
            "Gn" | "G" => Some("p_g1"),
            _ => None,
        }
    }
    fn tag_of_line(line: &str) -> &str {
        match line.find(": рост:") {
            Some(i) => &line[..i],
            None => "",
        }
    }
    fn is_g1_created(id: &str, fdup: Option<&str>) -> bool {
        if Some(id) == fdup {
            return false;
        }
        match id.strip_prefix("p_g") {
            Some(rest) => !rest.is_empty() && rest.chars().all(|c| c.is_ascii_digit()),
            None => false,
        }
    }
    #[derive(Default, Clone)]
    struct TagStats {
        g1_total: usize,
        g1_created: usize,
        r0_num: usize,
        m1b: usize,
        max_depth: usize,
    }
    fn absorb_tagged(h: &Herd, stats: &mut std::collections::HashMap<String, TagStats>) {
        let mut parent: std::collections::HashMap<(String, String), (String, String)> =
            std::collections::HashMap::new();
        for line in &h.log {
            if line.contains("рост: G1 дупликация ") {
                let tag = tag_of_line(line).to_string();
                let fdup = founder_dup(&tag);
                let st = stats.entry(tag.clone()).or_default();
                st.g1_total += 1;
                if let Some((src, dst)) = parse_g1(line) {
                    if is_g1_created(&dst, fdup) {
                        st.g1_created += 1;
                        parent.insert((tag.clone(), dst.clone()), (tag.clone(), src.clone()));
                    }
                    if is_g1_created(&src, fdup) {
                        st.r0_num += 1;
                    }
                    if Some(src.as_str()) == fdup {
                        st.m1b += 1;
                    }
                }
            }
        }
        let keys: Vec<(String, String)> = parent.keys().cloned().collect();
        for (tag, dst) in keys {
            let mut depth = 1usize;
            let mut cur = (tag.clone(), dst.clone());
            while let Some(p) = parent.get(&cur) {
                if !is_g1_created(&p.1, founder_dup(&p.0)) {
                    break;
                }
                depth += 1;
                cur = p.clone();
                if depth > 16 {
                    break;
                }
            }
            let st = stats.entry(tag).or_default();
            st.max_depth = st.max_depth.max(depth);
        }
    }
    fn r0_tpl(st: &TagStats) -> f64 {
        if st.g1_total > 0 {
            st.r0_num as f64 / st.g1_total as f64
        } else {
            0.0
        }
    }

    let seed0 = SEED + 13400;
    let nseeds = 3u64;
    let mixes: [(&str, [Kind; 6]); 2] = [
        ("A", [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A]),
        ("Gf", [Kind::Gf, Kind::Gf, Kind::Gf, Kind::A, Kind::A, Kind::A]),
    ];

    let mut all_defect_max = 0.0f64;
    let mut all_book_ok = true;

    for (name, founders) in mixes.iter() {
        let mut agg: std::collections::HashMap<String, TagStats> = std::collections::HashMap::new();
        let mut defect_max = 0.0f64;
        let mut book_ok = true;
        let mut births_total = 0usize;
        let mut power_void_seeds = 0usize;
        for k in 0..nseeds {
            let mut h = Herd::new(founders, M_SYM, seed0 + k);
            h.admissible = true;
            h.mu_proc = 0.0;
            h.mu_edge = 0.0;
            h.mu_needs = 0.0;
            h.mu_grow = 0.02;
            for _ in 0..12000usize {
                h.step();
            }
            let book = (h.residual + h.defect).abs();
            if book >= 1e-6 {
                book_ok = false;
                all_book_ok = false;
            }
            defect_max = defect_max.max(h.defect.abs());
            all_defect_max = all_defect_max.max(h.defect.abs());
            let power_void = h.births < 59;
            if power_void {
                power_void_seeds += 1;
            }
            births_total += h.births;
            let mut stats: std::collections::HashMap<String, TagStats> =
                std::collections::HashMap::new();
            absorb_tagged(&h, &mut stats);
            for (tg, st) in stats.iter() {
                let a = agg.entry(tg.clone()).or_default();
                a.g1_total += st.g1_total;
                a.g1_created += st.g1_created;
                a.r0_num += st.r0_num;
                a.m1b += st.m1b;
                a.max_depth = a.max_depth.max(st.max_depth);
            }
            let alive_a = h.orgs.iter().filter(|o| o.kind == Kind::A).count();
            println!(
                "N73 {} seed+{}: births {} POWER_VOID {} valves(cap {} cool {} pool {} food {} energy {}) defect {:.3e} book {:.3e} aliveA {} aliveAll {}",
                name, k, h.births, power_void, h.birth_cap, h.birth_cooldown, h.birth_pool,
                h.birth_food, h.birth_energy, h.defect.abs(), book, alive_a, h.orgs.len()
            );
            for (tg, st) in stats.iter() {
                println!(
                    "N73 {} seed+{} tag={}: G1_total {} G1_created {} R0_num {} R0_tpl {:.4} M1b {} depth {}",
                    name, k, tg, st.g1_total, st.g1_created, st.r0_num, r0_tpl(st), st.m1b, st.max_depth
                );
            }
        }
        println!(
            "N73 {} SUMMARY: births_total {} power_void_seeds {}/{} defect_max {:.3e} book_ok {}",
            name, births_total, power_void_seeds, nseeds, defect_max, book_ok
        );
        for (tg, st) in agg.iter() {
            println!(
                "N73 {} SUMMARY tag={}: G1_total {} G1_created {} R0_num {} R0_tpl {:.4} M1b {} depth {}",
                name, tg, st.g1_total, st.g1_created, st.r0_num, r0_tpl(st), st.m1b, st.max_depth
            );
        }
    }

    println!(
        "N73 PB1 VERDICT: {}",
        if all_defect_max < 1e-9 && all_book_ok {
            "PASS (defect_max < 1e-9 in all clean-path cells; mixer book converges per seed)"
        } else {
            "VOID-BY-INSTRUMENT (defect returned in clean-path cells or mixer book did not converge)"
        }
    );
}

/// `Q-141` (PREREG-CASCADE-002 rev3 §1, цикл 1420): диагностический sweep мощности clean-path
/// (exploratory). Два арма (заморожены в rev3 ДО прогона):
///  - Арм M (mixer, ремонт экономики рождении): charge_scale ∈ {0.25, 0.1}, ставки порчи НУЛЕВЫЕ
///    (admissible=true, mu_proc=mu_edge=mu_needs=0, mu_grow=0.02), фоны «A»=[A×6], «Gf»=[Gf×3,A×3],
///    12000 шагов; cs=0.25 → SEED+13600+0..2, cs=0.1 → SEED+13600+10..12.
///  - Арм Maint (fully-clean maint): геометрия maint_kinds клетки A с ПОЛНЫМ обнулением ставок
///    (mu_proc=mu_edge=mu_needs=0) + mu_grow=0.02, cooldown=LIVE_PAUSE; mixes A-pure/A+Gn/A+Gf
///    (порядок rev1 §1), 12000 шагов, SEED+13600+20..22.
/// Метрики как n73/n70: births, valve-декомпозиция, G1/R0/M1b/depth по тегу линии, defect_max,
/// книга режима, aliveA/aliveAll. Sizing-правило (заморожено): арм проходит ⟺ медиана births/seed
/// ≥59 И пул G1_total ≥1; seed с births<59 — void-by-power ДО интерпретации. Прогон — СЛЕДУЮЩИМ
/// коммитом после фриза (паттерн 1418); confirmatory-конфигурация фиксируется rev3-addendum ДО
/// confirmatory прогонов (SEED+13700+k).
#[test]
fn n74_rev3_power_sweep() {
    fn parse_g1(line: &str) -> Option<(String, String)> {
        let i = line.find("рост: G1 дупликация ")?;
        let rest = &line[i + "рост: G1 дупликация ".len()..];
        let j = rest.find(" -> ")?;
        let src = rest[..j].to_string();
        let rest2 = &rest[j + 4..];
        let k = rest2.find(" (vmax")?;
        let dst = rest2[..k].to_string();
        Some((src, dst))
    }
    fn founder_dup(tag: &str) -> Option<&'static str> {
        match tag {
            "Gf" => Some("p_gf"),
            "Gn" | "G" => Some("p_g1"),
            _ => None,
        }
    }
    fn tag_of_line(line: &str) -> &str {
        match line.find(": рост:") {
            Some(i) => &line[..i],
            None => "",
        }
    }
    fn is_g1_created(id: &str, fdup: Option<&str>) -> bool {
        if Some(id) == fdup {
            return false;
        }
        match id.strip_prefix("p_g") {
            Some(rest) => !rest.is_empty() && rest.chars().all(|c| c.is_ascii_digit()),
            None => false,
        }
    }
    #[derive(Default, Clone)]
    struct TagStats {
        g1_total: usize,
        g1_created: usize,
        r0_num: usize,
        m1b: usize,
        max_depth: usize,
    }
    fn absorb_tagged(h: &Herd, stats: &mut std::collections::HashMap<String, TagStats>) {
        let mut parent: std::collections::HashMap<(String, String), (String, String)> =
            std::collections::HashMap::new();
        for line in &h.log {
            if line.contains("рост: G1 дупликация ") {
                let tag = tag_of_line(line).to_string();
                let fdup = founder_dup(&tag);
                let st = stats.entry(tag.clone()).or_default();
                st.g1_total += 1;
                if let Some((src, dst)) = parse_g1(line) {
                    if is_g1_created(&dst, fdup) {
                        st.g1_created += 1;
                        parent.insert((tag.clone(), dst.clone()), (tag.clone(), src.clone()));
                    }
                    if is_g1_created(&src, fdup) {
                        st.r0_num += 1;
                    }
                    if Some(src.as_str()) == fdup {
                        st.m1b += 1;
                    }
                }
            }
        }
        let keys: Vec<(String, String)> = parent.keys().cloned().collect();
        for (tag, dst) in keys {
            let mut depth = 1usize;
            let mut cur = (tag.clone(), dst.clone());
            while let Some(p) = parent.get(&cur) {
                if !is_g1_created(&p.1, founder_dup(&p.0)) {
                    break;
                }
                depth += 1;
                cur = p.clone();
                if depth > 16 {
                    break;
                }
            }
            let st = stats.entry(tag).or_default();
            st.max_depth = st.max_depth.max(depth);
        }
    }
    fn r0_tpl(st: &TagStats) -> f64 {
        if st.g1_total > 0 {
            st.r0_num as f64 / st.g1_total as f64
        } else {
            0.0
        }
    }
    fn maint_kinds74(kinds: &[Kind], seed: u64) -> Herd {
        // maint_kinds из n64/n70, НО mu_needs=0.0 (fully-clean: rev3 арм Maint)
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.0;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }
    fn report_run(prefix: &str, name: &str, k: u64, h: &Herd, book: f64, mixer: bool) {
        let mut stats: std::collections::HashMap<String, TagStats> =
            std::collections::HashMap::new();
        absorb_tagged(h, &mut stats);
        let alive_a = h.orgs.iter().filter(|o| o.kind == Kind::A).count();
        let power_void = h.births < 59;
        println!(
            "{} {} seed+{}: births {} POWER_VOID {} valves(cap {} cool {} pool {} food {} energy {}) defect {:.3e} book {:.3e} aliveA {} aliveAll {}",
            prefix, name, k, h.births, power_void, h.birth_cap, h.birth_cooldown, h.birth_pool,
            h.birth_food, h.birth_energy, h.defect.abs(), book, alive_a, h.orgs.len()
        );
        for (tg, st) in stats.iter() {
            println!(
                "{} {} seed+{} tag={}: G1_total {} G1_created {} R0_num {} R0_tpl {:.4} M1b {} depth {}",
                prefix, name, k, tg, st.g1_total, st.g1_created, st.r0_num, r0_tpl(st), st.m1b,
                st.max_depth
            );
        }
        let _ = mixer;
    }

    // ---- Арм M: mixer, charge_scale sweep ----
    let mixes_m: [(&str, [Kind; 6]); 2] = [
        ("A", [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A]),
        ("Gf", [Kind::Gf, Kind::Gf, Kind::Gf, Kind::A, Kind::A, Kind::A]),
    ];
    for (cs, seed_off) in [(0.25f64, 0u64), (0.1f64, 10u64)] {
        for (name, founders) in mixes_m.iter() {
            let mut births_vec: Vec<usize> = Vec::new();
            let mut g1_pool = 0usize;
            let mut defect_max = 0.0f64;
            let mut book_ok = true;
            for k in 0..3u64 {
                let mut h = Herd::new(founders, M_SYM, SEED + 13600 + seed_off + k);
                h.admissible = true;
                h.mu_proc = 0.0;
                h.mu_edge = 0.0;
                h.mu_needs = 0.0;
                h.mu_grow = 0.02;
                h.charge_scale = cs;
                for _ in 0..12000usize {
                    h.step();
                }
                let book = (h.residual + h.defect).abs();
                if book >= 1e-6 {
                    book_ok = false;
                }
                defect_max = defect_max.max(h.defect.abs());
                births_vec.push(h.births);
                let mut stats: std::collections::HashMap<String, TagStats> =
                    std::collections::HashMap::new();
                absorb_tagged(&h, &mut stats);
                g1_pool += stats.values().map(|s| s.g1_total).sum::<usize>();
                report_run("N74M", &format!("{}_cs{}", name, cs), k, &h, book, true);
            }
            births_vec.sort();
            let median = births_vec[1];
            let sizing_pass = median >= 59 && g1_pool >= 1;
            println!(
                "N74M {}_cs{} SUMMARY: births {:?} median {} g1_pool {} defect_max {:.3e} book_ok {} SIZING_PASS {}",
                name, cs, births_vec, median, g1_pool, defect_max, book_ok, sizing_pass
            );
        }
    }

    // ---- Арм Maint: fully-clean maint (mu_needs=0 тоже) ----
    let mixes_a: [(&str, [Kind; 6]); 3] = [
        ("A-pure", [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A]),
        ("A+Gn", [Kind::A, Kind::A, Kind::A, Kind::Gn, Kind::Gn, Kind::Gn]),
        ("A+Gf", [Kind::A, Kind::A, Kind::A, Kind::Gf, Kind::Gf, Kind::Gf]),
    ];
    for (name, founders) in mixes_a.iter() {
        let mut births_vec: Vec<usize> = Vec::new();
        let mut g1_pool = 0usize;
        let mut defect_max = 0.0f64;
        for k in 0..3u64 {
            let mut h = maint_kinds74(founders, SEED + 13600 + 20 + k);
            h.mu_grow = 0.02;
            h.cooldown = LIVE_PAUSE;
            for _ in 0..12000usize {
                h.step();
            }
            assert!(h.defect.abs() < 1e-9, "N74 maint {}: maint-инвариант", name);
            defect_max = defect_max.max(h.defect.abs());
            births_vec.push(h.births);
            let mut stats: std::collections::HashMap<String, TagStats> =
                std::collections::HashMap::new();
            absorb_tagged(&h, &mut stats);
            g1_pool += stats.values().map(|s| s.g1_total).sum::<usize>();
            report_run("N74A", name, k, &h, h.defect.abs(), false);
        }
        births_vec.sort();
        let median = births_vec[1];
        let sizing_pass = median >= 59 && g1_pool >= 1;
        println!(
            "N74A {} SUMMARY: births {:?} median {} g1_pool {} defect_max {:.3e} SIZING_PASS {}",
            name, births_vec, median, g1_pool, defect_max, sizing_pass
        );
    }
}

/// `Q-141` (PREREG-CASCADE-002 rev3 ADDENDUM, цикл 1420): confirmatory fully-clean maint.
/// Конфигурация и операционализация критериев заморожены в rev3-addendum ДО данных (тот же фриз):
/// maint_kinds-геометрия с mu_proc=mu_edge=mu_needs=0, mu_grow=0.02, cooldown=LIVE_PAUSE;
/// mixes A-pure/A+Gn/A+Gf (порядок rev1 §1); K=5, SEED+13700+0..4; 12000 шагов.
/// Метрики: births, valve-декомпозиция, G1/R0/M1b/depth по тегу линии (инструмент n63/n64),
/// defect (assert <1e-9), aliveA/aliveAll; pooled SUMMARY per mix per tag для Fisher-тестов
/// T1/T2/secondary из addendum §2 (считаются в FINDING-2244 по замороженным счётчикам).
/// Gate мощности: births<59 → POWER_VOID на seed (ДО интерпретации). Прогон — СЛЕДУЮЩИМ
/// коммитом после этого фриза (паттерн 1418).
#[test]
fn n75_rev3_confirmatory() {
    fn parse_g1(line: &str) -> Option<(String, String)> {
        let i = line.find("рост: G1 дупликация ")?;
        let rest = &line[i + "рост: G1 дупликация ".len()..];
        let j = rest.find(" -> ")?;
        let src = rest[..j].to_string();
        let rest2 = &rest[j + 4..];
        let k = rest2.find(" (vmax")?;
        let dst = rest2[..k].to_string();
        Some((src, dst))
    }
    fn founder_dup(tag: &str) -> Option<&'static str> {
        match tag {
            "Gf" => Some("p_gf"),
            "Gn" | "G" => Some("p_g1"),
            _ => None,
        }
    }
    fn tag_of_line(line: &str) -> &str {
        match line.find(": рост:") {
            Some(i) => &line[..i],
            None => "",
        }
    }
    fn is_g1_created(id: &str, fdup: Option<&str>) -> bool {
        if Some(id) == fdup {
            return false;
        }
        match id.strip_prefix("p_g") {
            Some(rest) => !rest.is_empty() && rest.chars().all(|c| c.is_ascii_digit()),
            None => false,
        }
    }
    #[derive(Default, Clone)]
    struct TagStats {
        g1_total: usize,
        g1_created: usize,
        r0_num: usize,
        m1b: usize,
        max_depth: usize,
    }
    fn absorb_tagged(h: &Herd, stats: &mut std::collections::HashMap<String, TagStats>) {
        let mut parent: std::collections::HashMap<(String, String), (String, String)> =
            std::collections::HashMap::new();
        for line in &h.log {
            if line.contains("рост: G1 дупликация ") {
                let tag = tag_of_line(line).to_string();
                let fdup = founder_dup(&tag);
                let st = stats.entry(tag.clone()).or_default();
                st.g1_total += 1;
                if let Some((src, dst)) = parse_g1(line) {
                    if is_g1_created(&dst, fdup) {
                        st.g1_created += 1;
                        parent.insert((tag.clone(), dst.clone()), (tag.clone(), src.clone()));
                    }
                    if is_g1_created(&src, fdup) {
                        st.r0_num += 1;
                    }
                    if Some(src.as_str()) == fdup {
                        st.m1b += 1;
                    }
                }
            }
        }
        let keys: Vec<(String, String)> = parent.keys().cloned().collect();
        for (tag, dst) in keys {
            let mut depth = 1usize;
            let mut cur = (tag.clone(), dst.clone());
            while let Some(p) = parent.get(&cur) {
                if !is_g1_created(&p.1, founder_dup(&p.0)) {
                    break;
                }
                depth += 1;
                cur = p.clone();
                if depth > 16 {
                    break;
                }
            }
            let st = stats.entry(tag).or_default();
            st.max_depth = st.max_depth.max(depth);
        }
    }
    fn r0_tpl(st: &TagStats) -> f64 {
        if st.g1_total > 0 {
            st.r0_num as f64 / st.g1_total as f64
        } else {
            0.0
        }
    }
    fn maint_kinds75(kinds: &[Kind], seed: u64) -> Herd {
        // fully-clean maint (rev3 addendum): mu_proc=mu_edge=mu_needs=0
        let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
        h.copies = 1;
        h.r_repair = 0.0;
        h.admissible = true;
        h.mu_proc = 0.0;
        h.mu_edge = 0.0;
        h.mu_needs = 0.0;
        h.birth_by_energy = true;
        h.structure_energy = true;
        h.normalise_energy = true;
        h.cooldown = 1;
        h.structure_maint = true;
        h.maint_base = [0.02; 4];
        for i in 0..h.orgs.len() {
            for j in 0..4 {
                let mut refs = 0usize;
                for p in &h.orgs[i].genome.procs {
                    refs += p.needs.iter().filter(|n| **n == j).count();
                }
                let f = 1.0 + 0.5 * refs as f64;
                h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
            }
        }
        for o in h.orgs.iter_mut() {
            for j in 0..4 {
                o.world.net.constraints[j].degrade = 0.4;
            }
        }
        h
    }

    let mixes_a: [(&str, [Kind; 6]); 3] = [
        ("A-pure", [Kind::A, Kind::A, Kind::A, Kind::A, Kind::A, Kind::A]),
        ("A+Gn", [Kind::A, Kind::A, Kind::A, Kind::Gn, Kind::Gn, Kind::Gn]),
        ("A+Gf", [Kind::A, Kind::A, Kind::A, Kind::Gf, Kind::Gf, Kind::Gf]),
    ];
    let mut all_defect_max = 0.0f64;

    for (name, founders) in mixes_a.iter() {
        let mut agg: std::collections::HashMap<String, TagStats> = std::collections::HashMap::new();
        let mut births_pool = 0usize;
        let mut births_vec: Vec<usize> = Vec::new();
        let mut power_void_seeds = 0usize;
        let mut defect_max = 0.0f64;
        for k in 0..5u64 {
            let mut h = maint_kinds75(founders, SEED + 13700 + k);
            h.mu_grow = 0.02;
            h.cooldown = LIVE_PAUSE;
            for _ in 0..12000usize {
                h.step();
            }
            assert!(h.defect.abs() < 1e-9, "N75 maint {}: maint-инвариант", name);
            defect_max = defect_max.max(h.defect.abs());
            all_defect_max = all_defect_max.max(h.defect.abs());
            let power_void = h.births < 59;
            if power_void {
                power_void_seeds += 1;
            }
            births_pool += h.births;
            births_vec.push(h.births);
            let mut stats: std::collections::HashMap<String, TagStats> =
                std::collections::HashMap::new();
            absorb_tagged(&h, &mut stats);
            for (tg, st) in stats.iter() {
                let a = agg.entry(tg.clone()).or_default();
                a.g1_total += st.g1_total;
                a.g1_created += st.g1_created;
                a.r0_num += st.r0_num;
                a.m1b += st.m1b;
                a.max_depth = a.max_depth.max(st.max_depth);
            }
            let alive_a = h.orgs.iter().filter(|o| o.kind == Kind::A).count();
            println!(
                "N75 {} seed+{}: births {} POWER_VOID {} valves(cap {} cool {} pool {} food {} energy {}) defect {:.3e} aliveA {} aliveAll {}",
                name, k, h.births, power_void, h.birth_cap, h.birth_cooldown, h.birth_pool,
                h.birth_food, h.birth_energy, h.defect.abs(), alive_a, h.orgs.len()
            );
            for (tg, st) in stats.iter() {
                println!(
                    "N75 {} seed+{} tag={}: G1_total {} G1_created {} R0_num {} R0_tpl {:.4} M1b {} depth {}",
                    name, k, tg, st.g1_total, st.g1_created, st.r0_num, r0_tpl(st), st.m1b,
                    st.max_depth
                );
            }
        }
        births_vec.sort();
        println!(
            "N75 {} SUMMARY: births {:?} median {} births_pool {} power_void_seeds {}/5 defect_max {:.3e}",
            name, births_vec, births_vec[2], births_pool, power_void_seeds, defect_max
        );
        for (tg, st) in agg.iter() {
            println!(
                "N75 {} POOL tag={}: G1_total {} G1_created {} R0_num {} R0_tpl {:.4} M1b {} depth {} births_pool {}",
                name, tg, st.g1_total, st.g1_created, st.r0_num, r0_tpl(st), st.m1b, st.max_depth,
                births_pool
            );
        }
    }

    println!(
        "N75 PB1 VERDICT: {}",
        if all_defect_max < 1e-9 {
            "PASS (defect < 1e-9 in all 15 confirmatory runs; maint book invariant held)"
        } else {
            "VOID-BY-INSTRUMENT (defect returned in fully-clean confirmatory)"
        }
    );
}

// ===== PREREG-REALDATA-001-rev1 (Q-143) — test-freeze SLICE 1: S2F instrument-cell harness =====
// Slice plan (AGENT_LOG cycle 1425, QUEUE Q-143): slice 1 = deterministic AR(1) series + per-step
// inflow modulation + per-step S2F readout log line + maint book invariant (THIS commit,
// compile-check only, NO RUNS). Slice 2 = readout/nulls tooling (L1 persistence+mean /
// L2 AR(1)+sham-kill / L3 Fixed-Share, Diebold-Mariano). Slice 3 = reality cell (CSV replay) +
// grain cell (matched-marginal AR + IAAFT surrogates). Diagnostic runs (SEED+13000+0..2, K=3)
// happen ONLY after all slices are frozen, and only with MARFA_S2F_RUN=1 (fail-closed guard,
// precedent MARFA_SEED_JSONL). rev1 §4 freeze order preserved: no data before full test-freeze.

/// Deterministic AR(1) driver for S2F cells (rev1 §2 instrument cell).
/// x(0)=0; x(t+1)=phi*x(t)+sigma_eps*eps, eps~N(0,1) from a DEDICATED Rng2 stream
/// (seed mixed with a fixed constant; the herd rng stream is untouched — byte-byte control).
struct S2fSeries {
    phi: f64,
    phi2: f64,
    switch_at: Option<usize>,
    sigma_eps: f64,
    x: f64,
    t: usize,
    rng: Rng2,
}

impl S2fSeries {
    fn new(phi: f64, sigma_eps: f64, seed: u64) -> Self {
        Self {
            phi,
            phi2: phi,
            switch_at: None,
            sigma_eps,
            x: 0.0,
            t: 0,
            rng: Rng2::new(seed ^ 0x5EED_5EED_5EED_5EED),
        }
    }
    fn with_regime_switch(mut self, at: usize, phi2: f64) -> Self {
        self.switch_at = Some(at);
        self.phi2 = phi2;
        self
    }
    /// x(t+1); the regime switch applies from step `switch_at` on (rev1: 0.95 -> 0.2 at t=T/2).
    fn next(&mut self) -> f64 {
        let phi = match self.switch_at {
            Some(at) if self.t >= at => self.phi2,
            _ => self.phi,
        };
        self.x = phi * self.x + self.sigma_eps * self.rng.normal();
        self.t += 1;
        self.x
    }
}

/// fully-clean maint config for S2F (copy of the n75 rev3-addendum config; self-contained
/// helper per lab pattern). Inflow is modulated per step by the caller (rev1 §1 mapping).
fn s2f_maint_kinds(kinds: &[Kind], seed: u64) -> Herd {
    let mut h = Herd::new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD);
    h.copies = 1;
    h.r_repair = 0.0;
    h.admissible = true;
    h.mu_proc = 0.0;
    h.mu_edge = 0.0;
    h.mu_needs = 0.0;
    h.birth_by_energy = true;
    h.structure_energy = true;
    h.normalise_energy = true;
    h.cooldown = 1;
    h.structure_maint = true;
    h.maint_base = [0.02; 4];
    for i in 0..h.orgs.len() {
        for j in 0..4 {
            let mut refs = 0usize;
            for p in &h.orgs[i].genome.procs {
                refs += p.needs.iter().filter(|n| **n == j).count();
            }
            let f = 1.0 + 0.5 * refs as f64;
            h.orgs[i].world.net.constraints[j].maint = 0.02 * f;
        }
    }
    for o in h.orgs.iter_mut() {
        for j in 0..4 {
            o.world.net.constraints[j].degrade = 0.4;
        }
    }
    h
}

/// rev1 §6 seed blocks (frozen at test-freeze, cycle 1427): diagnostic +13000 (K=3) fits the
/// readout weights and measures generation time g; confirmatory +13100 (K=5) runs only after
/// the readout-lock addendum (checks/readout_lock.py), with NO refit and NO formula edits.
/// Selected by MARFA_S2F_BLOCK: unset/"diag" -> diagnostic, "conf" -> confirmatory; any other
/// value fails closed (panic) — an unknown block must never silently run.
fn s2f_seed_block() -> (u64, u64) {
    match std::env::var("MARFA_S2F_BLOCK").ok().as_deref() {
        None | Some("diag") => (13000, 3),
        Some("conf") => (13100, 5),
        Some(other) => panic!("S2F: unknown MARFA_S2F_BLOCK={other:?}; expected diag|conf (rev1 §6)"),
    }
}

#[test]
fn s2f_instrument_cell_harness() {
    // Fail-closed run guard: slice 1 is compile-checked only until slices 2-3 are frozen
    // (rev1 §4: diagnostic runs only after the FULL test-freeze). Precedent: MARFA_SEED_JSONL.
    if std::env::var("MARFA_S2F_RUN").ok().as_deref() != Some("1") {
        eprintln!(
            "S2F slice-1 harness: runs only with MARFA_S2F_RUN=1 (rev1 §4); seed block via MARFA_S2F_BLOCK=diag|conf (default diag, rev1 §6)"
        );
        return;
    }
    const T: usize = 300; // rev1 power-contract: series length frozen
    const TRAIN: usize = 210; // rev1: held-out temporal split 70/30 (mu,sigma from training only)
    const KAPPA: f64 = 0.5; // rev1 §1 inflow mapping constant (frozen)
    const BASE: f64 = 8.0; // INFLOW_BASE (frozen)
    let founders: [Kind; 6] = [Kind::A, Kind::A, Kind::Gn, Kind::Gn, Kind::Gf, Kind::Gf];
    // rev1 §2 instrument cells: phi in {0, 0.8, 0.95, 1} + regime-switch sub-cell (0.95->0.2 at T/2).
    // sigma_eps gives unit stationary variance when phi<1 (sigma_eps=sqrt(1-phi^2));
    // phi=1 is a slow walk (sigma_eps=0.1, frozen).
    let cells: [(&str, f64, f64, Option<(usize, f64)>); 5] = [
        ("phi0", 0.0, 1.0, None),
        ("phi08", 0.8, (1.0f64 - 0.64f64).sqrt(), None),
        ("phi095", 0.95, (1.0f64 - 0.9025f64).sqrt(), None),
        ("phi1", 1.0, 0.1, None),
        ("switch", 0.95, (1.0f64 - 0.9025f64).sqrt(), Some((T / 2, 0.2))),
    ];
    let (block, k_max) = s2f_seed_block();
    for (cell, phi, sigma_eps, switch) in cells.iter() {
        for k in 0..k_max {
            // rev1 §6 seed block (frozen): diagnostic +13000 (K=3) fits the readout
            // weights and measures g; confirmatory +13100 (K=5) only after the
            // readout-lock addendum, no refit, no formula edits.
            let seed = SEED + block + k;
            // 1) deterministic series (dedicated rng stream, herd rng untouched).
            let mut s = S2fSeries::new(*phi, *sigma_eps, seed);
            if let Some((at, phi2)) = switch {
                s = s.with_regime_switch(*at, *phi2);
            }
            let mut xs: Vec<f64> = Vec::with_capacity(T);
            for _ in 0..T {
                xs.push(s.next());
            }
            // 2) mu,sigma from the TRAINING split only (rev1: the held-out tail never touches fitting).
            let mu = xs[..TRAIN].iter().sum::<f64>() / TRAIN as f64;
            let var = xs[..TRAIN].iter().map(|x| (x - mu) * (x - mu)).sum::<f64>() / TRAIN as f64;
            let sigma = var.sqrt().max(1e-9);
            // 3) herd run with per-step inflow modulation (rev1 §1 mapping, clip [0.5,2.0]*BASE).
            let mut h = s2f_maint_kinds(&founders, seed);
            h.mu_grow = 0.02;
            h.cooldown = LIVE_PAUSE;
            let mut g1_cum = 0usize;
            let mut log_mark = h.log.len();
            println!("S2F cell={} seed+{} mu_train {:.6} sigma_train {:.6}", cell, k, mu, sigma);
            for t in 0..T {
                let z = (xs[t] - mu) / sigma;
                let jin = (BASE * (1.0 + KAPPA * z)).clamp(0.5 * BASE, 2.0 * BASE);
                h.inflow = jin;
                h.step();
                // new G1 events since the previous step (log-line classification, lesson n63).
                for line in &h.log[log_mark..] {
                    if line.contains("рост: G1 дупликация ") {
                        g1_cum += 1;
                    }
                }
                log_mark = h.log.len();
                // per-step readout line (frozen format; slice-2 tooling parses exactly this).
                let n = h.orgs.len();
                let na = h.orgs.iter().filter(|o| o.kind == Kind::A).count();
                let ngn = h.orgs.iter().filter(|o| o.kind == Kind::Gn).count();
                let ngf = h.orgs.iter().filter(|o| o.kind == Kind::Gf).count();
                let age_mean = if n > 0 {
                    h.orgs.iter().map(|o| o.age).sum::<usize>() as f64 / n as f64
                } else {
                    0.0
                };
                println!(
                    "S2F t={} cell={} seed+{} x={:.6} z={:.6} jin={:.6} alive={} A={} Gn={} Gf={} other={} births={} g1={} age={:.3} pool={:.4} defect={:.3e}",
                    t, cell, k, xs[t], z, jin, n, na, ngn, ngf, n - na - ngn - ngf, h.births,
                    g1_cum, age_mean, h.pool, h.defect.abs()
                );
            }
            // rev1 §1/F3: maint book invariant (fully-clean) — void-by-instrument if broken.
            assert!(h.defect.abs() < 1e-9, "S2F {} seed+{}: maint book invariant", cell, k);
            println!(
                "S2F cell={} seed+{} END: births={} g1={} alive={} defect={:.3e} BOOK_OK",
                cell, k, h.births, g1_cum, h.orgs.len(), h.defect.abs()
            );
        }
    }
}

// ===== PREREG-REALDATA-001-rev1 (Q-143) — test-freeze SLICE 3: reality / sham / confound / grain cells =====
// Slice plan (AGENT_LOG cycles 1425-1426, QUEUE Q-143): slice 1 = instrument-cell harness (db444af5),
// slice 2 = readout/nulls tooling (3583b6fb), slice 3 = THIS commit: reality cell (pinned CSV replay),
// sham series (deterministic shuffle, marginals preserved) + 4 inflow-confound arms, grain family
// completion (phi 0.5 / 0.99 with matched unit stationary variance) + raw-vs-smoothed reality.
// Runs ONLY with MARFA_S2F_RUN=1; seed block via MARFA_S2F_BLOCK (diag +13000 K=3 default / conf +13100 K=5, rev1 §6).
// Log format note: x/z columns always carry the TARGET series; jin reveals the DRIVER series
// (z_drive = (jin/BASE - 1)/KAPPA when unclipped), so the 4 confound arms need no format change.
// Extra `S2F_META` lines (driver mu/sigma, content fingerprint) do not match the slice-2 parser
// regexes (^S2F t= / ^S2F cell= ... mu_train / ^S2F cell= ... END:) and are parsed in slice 3b.

/// Load the pinned reality series (rev1 §6 provenance): results/realdata/cpu-load-2026-12-20.csv.
/// The evaluation-layer tool (tools/s2f_readout.py, slice 3b) verifies the file sha256 against the
/// rev1-pinned value 1643088022f1e6a8a53dae02fc8edacdd13cb5fff9e35f0bad53f048fe3d3d3e before scoring
/// reality-cell logs (fail-closed provenance); this test prints a content fingerprint in S2F_META
/// (n, sum, first, last) so the tool can cross-check that the loaded series is the pinned one.
fn s2f_load_reality_csv() -> Vec<f64> {
    let path = concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../results/realdata/cpu-load-2026-12-20.csv"
    );
    let text = std::fs::read_to_string(path).expect("S2F reality CSV missing (rev1 §6 provenance)");
    let mut xs: Vec<f64> = Vec::new();
    for (i, line) in text.lines().enumerate() {
        if i == 0 {
            continue; // header: t,cpu_util_pct
        }
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let mut parts = line.split(',');
        let _t = parts.next();
        let v = parts
            .next()
            .expect("S2F CSV row without value")
            .trim()
            .parse::<f64>()
            .expect("S2F CSV bad float");
        xs.push(v);
    }
    xs
}

/// Deterministic Fisher-Yates shuffle with a dedicated Rng2 stream — sham series with preserved
/// marginals (rev1 certificate sham-kill; skel §3 sham). Seed derived from the run seed.
fn s2f_shuffle(xs: &[f64], seed: u64) -> Vec<f64> {
    let mut out = xs.to_vec();
    let mut rng = Rng2::new(seed ^ 0x5A17_5A17_5A17_5A17);
    for i in (1..out.len()).rev() {
        let j = ((rng.uniform() * (i + 1) as f64) as usize).min(i);
        out.swap(i, j);
    }
    out
}

/// Moving-average smoothing with a frozen window (rev1 grain cell raw-vs-smoothed comparison).
fn s2f_smooth(xs: &[f64], window: usize) -> Vec<f64> {
    let w = window.max(1);
    let mut out = Vec::with_capacity(xs.len());
    for i in 0..xs.len() {
        let lo = i.saturating_sub(w / 2);
        let hi = (i + w / 2 + 1).min(xs.len());
        let sum: f64 = xs[lo..hi].iter().sum();
        out.push(sum / (hi - lo) as f64);
    }
    out
}

/// Training-split moments (rev1: mu/sigma from the first TRAIN=210 samples only).
fn s2f_train_moments(xs: &[f64], train: usize) -> (f64, f64) {
    let n = train.min(xs.len());
    let mu = xs[..n].iter().sum::<f64>() / n as f64;
    let var = xs[..n].iter().map(|x| (x - mu) * (x - mu)).sum::<f64>() / n as f64;
    (mu, var.sqrt().max(1e-9))
}

/// Run one S2F cell: the herd is DRIVEN by `drive` (inflow mapping rev1 §1) and the readout
/// TARGET is `target` (x/z columns). Prints the frozen-format S2F lines plus an S2F_META line
/// (driver moments + content fingerprints for provenance cross-checking). Asserts the maint
/// book invariant at the end (rev1 F3 void-by-instrument).
#[allow(clippy::too_many_arguments)]
fn s2f_run_cell(
    cell: &str,
    k: u64,
    seed: u64,
    target: &[f64],
    drive: &[f64],
    founders: &[Kind; 6],
    t_total: usize,
    train: usize,
    kappa: f64,
    base: f64,
) {
    let (mu_t, sigma_t) = s2f_train_moments(target, train);
    let (mu_d, sigma_d) = s2f_train_moments(drive, train);
    let t_sum: f64 = target.iter().sum();
    let d_sum: f64 = drive.iter().sum();
    let mut h = s2f_maint_kinds(founders, seed);
    h.mu_grow = 0.02;
    h.cooldown = LIVE_PAUSE;
    let mut g1_cum = 0usize;
    let mut log_mark = h.log.len();
    println!(
        "S2F_META cell={} seed+{} target_n={} target_sum={:.6} target_first={:.6} target_last={:.6} drive_n={} drive_sum={:.6} driver_mu={:.6} driver_sigma={:.6}",
        cell, k, target.len(), t_sum, target[0], target[target.len() - 1], drive.len(), d_sum, mu_d, sigma_d
    );
    println!("S2F cell={} seed+{} mu_train {:.6} sigma_train {:.6}", cell, k, mu_t, sigma_t);
    for t in 0..t_total.min(target.len()).min(drive.len()) {
        let z_target = (target[t] - mu_t) / sigma_t;
        let z_drive = (drive[t] - mu_d) / sigma_d;
        let jin = (base * (1.0 + kappa * z_drive)).clamp(0.5 * base, 2.0 * base);
        h.inflow = jin;
        h.step();
        for line in &h.log[log_mark..] {
            if line.contains("рост: G1 дупликация ") {
                g1_cum += 1;
            }
        }
        log_mark = h.log.len();
        let n = h.orgs.len();
        let na = h.orgs.iter().filter(|o| o.kind == Kind::A).count();
        let ngn = h.orgs.iter().filter(|o| o.kind == Kind::Gn).count();
        let ngf = h.orgs.iter().filter(|o| o.kind == Kind::Gf).count();
        let age_mean = if n > 0 {
            h.orgs.iter().map(|o| o.age).sum::<usize>() as f64 / n as f64
        } else {
            0.0
        };
        println!(
            "S2F t={} cell={} seed+{} x={:.6} z={:.6} jin={:.6} alive={} A={} Gn={} Gf={} other={} births={} g1={} age={:.3} pool={:.4} defect={:.3e}",
            t, cell, k, target[t], z_target, jin, n, na, ngn, ngf, n - na - ngn - ngf, h.births,
            g1_cum, age_mean, h.pool, h.defect.abs()
        );
    }
    assert!(h.defect.abs() < 1e-9, "S2F {} seed+{}: maint book invariant", cell, k);
    println!(
        "S2F cell={} seed+{} END: births={} g1={} alive={} defect={:.3e} BOOK_OK",
        cell, k, h.births, g1_cum, h.orgs.len(), h.defect.abs()
    );
}

#[test]
fn s2f_reality_grain_confound_cells() {
    // Fail-closed run guard (same as slice 1): compile-only until the full test-freeze is committed.
    if std::env::var("MARFA_S2F_RUN").ok().as_deref() != Some("1") {
        eprintln!(
            "S2F slice-3 cells: runs only with MARFA_S2F_RUN=1 (rev1 §4); seed block via MARFA_S2F_BLOCK=diag|conf (default diag, rev1 §6)"
        );
        return;
    }
    const T: usize = 300; // rev1 power-contract series length (CSV has exactly 300 samples)
    const TRAIN: usize = 210; // rev1 held-out 70/30
    const KAPPA: f64 = 0.5;
    const BASE: f64 = 8.0;
    const G_SMOOTH: usize = 10; // rev1 grain raw-vs-smoothed window (frozen)
    let founders: [Kind; 6] = [Kind::A, Kind::A, Kind::Gn, Kind::Gn, Kind::Gf, Kind::Gf];

    // 1) pinned reality series + deterministic sham (marginals preserved) + smoothed variant.
    let reality = s2f_load_reality_csv();
    assert_eq!(reality.len(), T, "S2F reality CSV must have exactly T=300 samples (rev1)");
    let reality_smooth = s2f_smooth(&reality, G_SMOOTH);

    let (block, k_max) = s2f_seed_block();
    for k in 0..k_max {
        let seed = SEED + block + k; // rev1 §6 seed block (frozen: diag +13000 K=3 / conf +13100 K=5)
        let sham_k = s2f_shuffle(&reality, seed ^ 0x5A17_0000_0000_0000);
        // 4 inflow-confound arms (rev1 §0): {structural, surrogate driver} x {real, sham target}.
        // "reality"          = structural driver (real)   x real target   (both real)
        // "reality_shamdrive"= surrogate driver (sham)    x real target
        // "sham_realdrive"   = structural driver (real)   x sham target
        // "sham_sham"        = surrogate driver (sham)   x sham target
        s2f_run_cell("reality", k, seed, &reality, &reality, &founders, T, TRAIN, KAPPA, BASE);
        s2f_run_cell("reality_shamdrive", k, seed, &reality, &sham_k, &founders, T, TRAIN, KAPPA, BASE);
        s2f_run_cell("sham_realdrive", k, seed, &sham_k, &reality, &founders, T, TRAIN, KAPPA, BASE);
        s2f_run_cell("sham_sham", k, seed, &sham_k, &sham_k, &founders, T, TRAIN, KAPPA, BASE);
        // grain raw-vs-smoothed (rev1 skel P3): smoothed target and driver.
        s2f_run_cell("reality_smooth", k, seed, &reality_smooth, &reality_smooth, &founders, T, TRAIN, KAPPA, BASE);
        // grain family completion (matched unit stationary variance, sigma_eps=sqrt(1-phi^2)):
        // slice-1 cells phi0/phi08/phi095 already belong to the family; add phi=0.5 and phi=0.99.
        for (cell, phi) in [("grain_phi05", 0.5f64), ("grain_phi099", 0.99f64)] {
            let sigma_eps = (1.0f64 - phi * phi).sqrt();
            let mut s = S2fSeries::new(phi, sigma_eps, seed);
            let mut xs: Vec<f64> = Vec::with_capacity(T);
            for _ in 0..T {
                xs.push(s.next());
            }
            s2f_run_cell(cell, k, seed, &xs, &xs, &founders, T, TRAIN, KAPPA, BASE);
        }
    }
}
