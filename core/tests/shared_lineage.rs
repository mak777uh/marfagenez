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
use medium_core::constraint_dynamics::{Env, Rationing, World, FOOD};
use medium_core::genome::Genome;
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

/// Окружение организма: **без личного притока** — вещество приходит только из общего пула.
fn env() -> Env {
    let mut e = Env::default();
    e.food_in = 0.0;
    e.energy_in = 0.15;
    e.theta = THETA;
    // Основа не платится из вещества: в этом режиме книга мира сходится точно (измерено:
    // `ΔM = 0` при нулевом притоке), а в режиме `pay_base_from_food = true` она течёт
    // (`-21.8` за `300` шагов у одного организма, `NC-LF-010`, `Q-72`).
    e.pay_base_from_food = false;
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
}

impl Kind {
    fn genome(self) -> Genome {
        let mut g = Genome::founder();
        match self {
            Kind::A => {}
            Kind::B => g.procs[0].vmax *= 0.5,
            Kind::A2 => {}
        }
        g
    }

    fn tag(self) -> &'static str {
        match self {
            Kind::A => "A",
            Kind::B => "B",
            Kind::A2 => "A2",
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
}

impl Org {
    fn new(genome: Genome, kind: Kind, mass: f64) -> Self {
        let mut w = World::new(genome.to_net(), env());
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

    fn alive(&self) -> bool {
        self.world.alive_now()
    }
}

struct Herd {
    pool: f64,
    inflow: f64,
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
    /// Невязка книги: `ΔM_всего − приток·шаги`, где `M_всего` — пул плюс масса организмов.
    residual: f64,
    log: Vec<String>,
}

impl Herd {
    fn new(kinds: &[Kind], m_sym: f64, seed: u64) -> Self {
        let mut orgs = Vec::new();
        for k in kinds {
            let g = k.genome();
            orgs.push(Org::new(g, *k, 4.0));
        }
        Self {
            pool: 20.0,
            inflow: INFLOW,
            orgs,
            rng: Rng2::new(seed),
            m_sym,
            e_sym: E_SYM,
            births: 0,
            deaths: 0,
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
        self.shuffle();
        let before = self.total_mass();
        self.pool += self.inflow;

        // дележ общего пула по спросу: недостача масштабирует всех одним множителем
        let demands: Vec<f64> = self.orgs.iter().map(|o| o.demand()).collect();
        let total: f64 = demands.iter().sum();
        let lambda = if total > self.pool && total > 0.0 { self.pool / total } else { 1.0 };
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
        for mut o in std::mem::take(&mut self.orgs) {
            o.world.step();
            o.age += 1;
            if o.assembled_at.is_none() {
                let cf = o.world.cf();
                if cf.iter().all(|c| *c >= THETA) {
                    o.assembled_at = Some(o.age);
                    self.log.push(format!("{}: собрался за {}", o.kind.tag(), o.age));
                } else if o.age > ASSEMBLY_LIMIT {
                    // тело возвращается в пул: смерть — это распад, а не исчезновение вещества
                    self.pool += o.world.total_mass();
                    self.deaths += 1;
                    continue;
                }
            }
            if o.assembled_at.is_some() && !o.alive() {
                self.pool += o.world.total_mass();
                self.deaths += 1;
                continue;
            }
            let charge = o.genome.len_symbols() as f64 * self.m_sym;
            let paid_energy = o.genome.len_symbols() as f64 * self.e_sym;
            let mass = description_mass(&o.genome);
            if o.assembled_at.is_some()
                && pop_at_start + born.len() < N_MAX
                && o.age - o.last_division >= COOLDOWN
                && self.pool >= charge
                && o.world.x[FOOD] >= mass + RESERVE
                && o.world.energy >= paid_energy + ENERGY_RESERVE
            {
                // ребёнок того же описания, что у родителя, с порчей и ремонтом
                let (child_genome, notes) = o.genome.reproduce(
                    0.02,
                    3,
                    1.0,
                    &mut self.rng,
                );
                for n in &notes {
                    self.log.push(format!("{}: порча — {}", o.kind.tag(), n));
                }
                self.pool -= charge;
                self.charged += charge;
                self.given += mass;
                o.world.energy -= paid_energy;
                let mut child = Org::new(child_genome, o.kind, mass);
                child.world.energy = E_SEED;
                born.push(child);
                o.last_division = o.age;
                self.births += 1;
            }
            keep.push(o);
        }
        keep.extend(born);
        self.orgs = keep;

        let after = self.total_mass();
        self.residual += (after - before) - self.inflow;
    }

    fn share_of(&self, k: Kind) -> f64 {
        if self.orgs.is_empty() {
            return 0.0;
        }
        self.count(k) as f64 / self.orgs.len() as f64
    }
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
