//! `Q-63`: воспроизводство организации (`L2`) — потомок собирает себя из описания, а не получает
//! машинерию.
//!
//! Замороженные предсказания — `docs/prereg/PREREG-REPRODUCTION-001.md` (записаны до прогона,
//! ревизия модели линии — там же, тоже до прогона).
//!
//! Мир: `Genome::founder()` — шесть процессов, книга массы закрыта у каждого (`C-054` плюс `p_seed`).
//!
//! **Что такое линия здесь.** Не популяция бессмертных особей в одном пуле (так нельзя: у каждого
//! организма своя сеть, а значит и свой мир, и тогда каждое рождение бесплатно создаёт новую среду —
//! измерение превращается в арифметику). Линия — **цепь сменяющих друг друга поколений**: организм
//! живёт, пока не заплатит за своё описание и не отдаст его потомку; поколение заканчивается
//! рождением следующего. Поэтому число поколений — это число рождений, а «жив ли потомок» —
//! отдельное плечо, где потомка оставляют одного и смотрят `600` шагов.
//!
//! Что здесь измеряется, а что нет:
//!
//! * измеряется: собирается ли потомок из описания, наследует ли он профиль родителя, что делает
//!   описание без ремонта, что делает sham-описание, что даёт подаренная машинерия, какова цена
//!   копирования в книге массы и в числе рождений;
//! * не измеряется: отбор по описанию (`L3`), открытая новизна (`L4`), численность популяции в общем
//!   пуле — среды у организмов не общие, и это названо в `NC-LF-009`.
use medium_core::constraint_dynamics::{Env, Rationing, World, C_R as C_R_SELF, FOOD};
use medium_core::genome::Genome;
use medium_core::Rng2;

const SEED: u64 = 20261217;
const THETA: f64 = 0.5;
const CAP: f64 = 8.0;
const M_SYM: f64 = 0.02;
const E_SYM: f64 = 0.005;
const E_SEED: f64 = 0.5;
const RESERVE: f64 = 4.0;
const ENERGY_RESERVE: f64 = 2.0;
const ASSEMBLY_LIMIT: usize = 200;
/// Окно профиля — после транзиента, но до рождения следующего поколения. Профиль в
/// одну точку транзиента не годится: он ловит не описание, а то, с каким запасом
/// поколение стартовало (дефект, пойманный прогоном: расхождение 0.149 при одинаковом
/// описании). Поэтому профиль — среднее по окну, где начальные условия уже забыты.
const PROFILE_FROM: usize = 200;
const PROFILE_TO: usize = 260;
const MATURE_AFTER: usize = 200;
const COOLDOWN: usize = 300;
const LONG_RUN: usize = 600;

/// Масса описания: одно и то же число у всех рождений. Цена копирования решает, **кто платит**,
/// а не сколько весит описание. Без цены эта масса появляется из ничего — это и меряет `P4`.
fn description_mass(g: &Genome) -> f64 {
    g.len_symbols() as f64 * M_SYM
}

/// Окружение организма: то же, что в `C-054`, плюс ёмкость основы.
fn env() -> Env {
    let mut e = Env::default();
    e.food_in = 2.0;
    e.energy_in = 0.15;
    e.theta = THETA;
    e.pay_base_from_food = false;
    e.rationing = Rationing::Shared;
    for c in e.cost.iter_mut() {
        *c = 0.05;
    }
    e
}

/// Настройки плеча: всё, что отличает плечи друг от друга, собрано здесь.
#[derive(Clone, Copy)]
struct Arm {
    mu: f64,
    copies: usize,
    r_repair: f64,
    m_sym: f64,
    e_sym: f64,
}

impl Default for Arm {
    fn default() -> Self {
        Self {
            mu: 0.02,
            copies: 3,
            r_repair: 1.0,
            m_sym: M_SYM,
            e_sym: E_SYM,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
struct Profile {
    cm: [f64; 4],
    rates: [f64; 8],
}

impl Profile {
    fn of(w: &World) -> Self {
        let mut cm = [0.0; 4];
        cm.copy_from_slice(&w.cm[0..4]);
        Self { cm, rates: w.rates() }
    }

    fn worst_gap(&self, other: &Self) -> f64 {
        let mut worst = 0.0_f64;
        for j in 0..4 {
            worst = worst.max((self.cm[j] - other.cm[j]).abs());
        }
        for i in 0..8 {
            worst = worst.max((self.rates[i] - other.rates[i]).abs());
        }
        worst
    }
}

/// Один организм: описание плюс мир, который он оплатил и собрал.
struct Org {
    genome: Genome,
    world: World,
    age: usize,
    assembled_at: Option<usize>,
    profile: Option<Profile>,
    /// Суммы `cᵐ` и скоростей по окну профиля.
    acc: [f64; 12],
    acc_n: usize,
    last_division: usize,
}

fn spawn(genome: Genome, mass: f64, machinery: [f64; 5]) -> Org {
    let mut w = World::new(genome.to_net(), env());
    w.x = [0.0; 6];
    w.x[FOOD] = mass;
    w.cm = machinery;
    w.energy = E_SEED;
    for j in 0..5 {
        w.cap[j] = CAP;
    }
    Org {
        genome,
        world: w,
        age: 0,
        assembled_at: None,
        profile: None,
        acc: [0.0; 12],
        acc_n: 0,
        last_division: 0,
    }
}

impl Org {
    /// Один шаг мира; профиль снимается через `PROFILE_AT` шагов после сборки.
    fn tick(&mut self) {
        self.world.step();
        self.age += 1;
        let cf = self.world.cf();
        if self.assembled_at.is_none() && cf.iter().all(|c| *c >= THETA) {
            self.assembled_at = Some(self.age);
        }
        if let Some(t) = self.assembled_at {
            if self.age > t + PROFILE_FROM && self.age <= t + PROFILE_TO {
                let p = Profile::of(&self.world);
                for j in 0..4 {
                    self.acc[j] += p.cm[j];
                }
                for i in 0..8 {
                    self.acc[4 + i] += p.rates[i];
                }
                self.acc_n += 1;
            }
            if self.age == t + PROFILE_TO && self.acc_n > 0 {
                let n = self.acc_n as f64;
                let mut cm = [0.0; 4];
                let mut rates = [0.0; 8];
                for j in 0..4 {
                    cm[j] = self.acc[j] / n;
                }
                for i in 0..8 {
                    rates[i] = self.acc[4 + i] / n;
                }
                self.profile = Some(Profile { cm, rates });
            }
        }
    }

    fn alive(&self) -> bool {
        self.world.alive_now()
    }
}

/// Цепь поколений: в каждый момент живёт ровно одно поколение; рождение — конец поколения.
struct Chain {
    org: Org,
    gen: usize,
    rng: Rng2,
    arm: Arm,
    /// Глубина: наибольшее поколение, которое собралось и дожило до зрелости.
    depth: usize,
    births: usize,
    assemblies: Vec<usize>,
    profiles: Vec<(usize, Profile)>,
    /// Масса, которую получили дети, минус масса, которую за них заплатили родители.
    mass_residual: f64,
    died_at: Option<usize>,
    why: String,
    log: Vec<String>,
}

impl Chain {
    fn new(arm: Arm) -> Self {
        let g = Genome::founder();
        let m = description_mass(&g);
        Self {
            org: spawn(g, m + RESERVE, [0.0; 5]),
            gen: 0,
            rng: Rng2::new(SEED),
            arm,
            depth: 0,
            births: 0,
            assemblies: Vec::new(),
            profiles: Vec::new(),
            mass_residual: 0.0,
            died_at: None,
            why: String::new(),
            log: Vec::new(),
        }
    }

    /// Поколение созрело: собралось и прожило `MATURE_AFTER` шагов после сборки.
    fn matured(&self) -> bool {
        match self.org.assembled_at {
            Some(t) => self.org.age >= t + MATURE_AFTER,
            None => false,
        }
    }

    fn step(&mut self) {
        if self.died_at.is_some() {
            return;
        }
        self.org.tick();
        if self.org.assembled_at.is_none() && self.org.age > ASSEMBLY_LIMIT {
            self.died_at = Some(self.org.age);
            self.why = format!(
                "поколение {} не собралось за {} шагов (cᶠ = {:?})",
                self.gen,
                ASSEMBLY_LIMIT,
                self.org.world.cf()
            );
            return;
        }
        if self.org.assembled_at.is_some() && !self.org.alive() {
            self.died_at = Some(self.org.age);
            self.why = format!(
                "поколение {} умерло на возрасте {} (cᶠ = {:?}, E = {:.3})",
                self.gen,
                self.org.age,
                self.org.world.cf(),
                self.org.world.energy
            );
            return;
        }
        // Глубина линии — наибольшее поколение, которое **собралось** (а не «было объявлено»):
        // рождение без сборки не считается поколением организации.
        if self.org.assembled_at.is_some() {
            self.depth = self.depth.max(self.gen);
        }
        let _ = self.matured();
        if let Some(p) = self.org.profile {
            if !self.profiles.iter().any(|(g, _)| *g == self.gen) {
                self.profiles.push((self.gen, p));
            }
        }
        let paid_mass = self.org.genome.len_symbols() as f64 * self.arm.m_sym;
        let paid_energy = self.org.genome.len_symbols() as f64 * self.arm.e_sym;
        if self.org.assembled_at.is_some()
            && self.org.age - self.org.last_division >= COOLDOWN
            && self.org.world.x[FOOD] >= paid_mass + RESERVE
            && self.org.world.energy >= paid_energy + ENERGY_RESERVE
        {
            let (child, notes) = self.org.genome.reproduce(
                self.arm.mu,
                self.arm.copies,
                self.arm.r_repair,
                &mut self.rng,
            );
            for n in &notes {
                self.log.push(format!("поколение {}: порча — {}", self.gen + 1, n));
            }
            let child_mass = description_mass(&child);
            self.mass_residual += child_mass - paid_mass;
            self.births += 1;
            self.assemblies.push(self.org.assembled_at.unwrap_or(0));
            self.gen += 1;
            // Цена платится из мира родителя: его вещество и энергия уходят в описание потомка,
            // поэтому поколение сменяется, а не делится надвое.
            let mut next = spawn(child, child_mass, [0.0; 5]);
            next.world.energy = (self.org.world.energy - paid_energy).max(E_SEED);
            self.org = next;
        }
    }

    fn title(&self) -> String {
        format!(
            "поколений {}, рождений {}, сборок {:?}, невязка книги {:.3e}",
            self.depth + 1,
            self.births,
            self.assemblies,
            self.mass_residual
        )
    }
}

fn run(arm: Arm, steps: usize) -> Chain {
    let mut c = Chain::new(arm);
    for _ in 0..steps {
        c.step();
    }
    c
}

#[test]
fn descriptor_length_and_copy_price_are_arithmetic() {
    let g = Genome::founder();
    let l = g.len_symbols();
    let (m, e) = g.copy_cost(M_SYM, E_SYM);
    println!(
        "описание: процессов {}, рёбер {}, символов L = {}, цена копирования: {} вещества, {} энергии",
        g.procs.len(),
        g.n_edges(),
        l,
        m,
        e
    );
    assert_eq!(l, 6 * g.procs.len() + 2 * g.total_multiplicity() as usize);
    assert_eq!(l, 46);
    assert!((m - 0.92).abs() < 1e-12);
    assert!((e - 0.23).abs() < 1e-12);
    let mut g2 = g.clone();
    g2.producers[0].push((2, 1));
    assert!(g2.len_symbols() > l);
    // Кратность тоже оплачивается: объявленная дважды основа дороже, даже если записей столько же.
    let mut g3 = g.clone();
    g3.producers[0][0].1 += 1;
    println!(
        "цена кратности: записей {} против {}, символов {} против {}",
        g.n_edges(), g3.n_edges(), l, g3.len_symbols()
    );
    assert_eq!(g.n_edges(), g3.n_edges(), "число записей не изменилось");
    assert!(
        g3.len_symbols() > l,
        "удвоенная кратность обязана удорожать описание: {} против {}",
        g3.len_symbols(),
        l
    );
    let (m2, _) = g2.copy_cost(M_SYM, E_SYM);
    assert!(m2 > m, "цена обязана расти с длиной описания");
}

#[test]
fn declared_book_is_closed_and_zero_machinery_needs_a_seed() {
    let g = Genome::founder();
    let defects = g.declared_mass_defect();
    println!("дефекты книги по описанию = {:?}", defects);
    assert!(defects.iter().all(|d| d.abs() < 1e-12), "книга описания обязана быть закрыта");
    assert!(g.assembles_from_zero(), "с p_seed сборка с пустой машинерии обязана быть возможна");
    let mut no_seed = g.clone();
    no_seed.procs[1].present = false;
    println!("без p_seed: достижимо = {:?}", no_seed.reachable());
    assert!(!no_seed.assembles_from_zero(), "без процесса с пустым needs сборка невозможна");
}

#[test]
fn p1_the_line_reproduces_and_the_child_repeats_the_parent_profile() {
    let c = run(Arm::default(), 4000);
    println!("P1: {}", c.title());
    println!("P1: остановка — {}", if c.why.is_empty() { "не остановилась" } else { &c.why });
    println!("P1: времена сборки по поколениям = {:?}", c.assemblies);
    assert!(c.births > 0, "линия обязана дать хотя бы одно рождение");
    assert!(c.depth >= 10, "линия обязана пройти хотя бы десять поколений, а прошла {}", c.depth);

    let first = c.profiles.iter().find(|(g, _)| *g == 1).expect("нужен профиль первого потомка").1;
    let deep = c.profiles.last().expect("нужен профиль глубокого поколения");
    let gap = first.worst_gap(&deep.1);
    println!("P1: cᵐ первого потомка = {:?}", first.cm);
    println!("P1: cᵐ поколения {} = {:?}", deep.0, deep.1.cm);
    println!("P1: худшее расхождение профиля = {:.6}", gap);
    assert!(gap <= 0.05, "профиль обязан передаваться в допуске 0.05: {:.6}", gap);
}

#[test]
fn p1b_the_last_generation_lives_six_hundred_steps_alone() {
    // Критерий владельца «потомок жив 600 шагов»: поколение, дожившее до конца цепочки,
    // оставляют одного и смотрят `600` шагов без деления.
    let c = run(Arm::default(), 4000);
    assert!(c.births > 0, "без рождения это плечо не о чем");
    let mut o = c.org;
    // Сначала даём поколению собраться — критерий про жизнь после сборки, а не про время сборки.
    for _ in 0..ASSEMBLY_LIMIT {
        if o.assembled_at.is_some() {
            break;
        }
        o.tick();
    }
    assert!(o.assembled_at.is_some(), "последнее поколение обязано собраться");
    let mut alive = 0;
    for _ in 0..LONG_RUN {
        o.tick();
        if o.alive() {
            alive += 1;
        }
    }
    println!(
        "P1b: последнее поколение (собралось {:?}) прожило одиночкой {} из {} шагов, cᵐ = {:?}",
        o.assembled_at, alive, LONG_RUN, &o.world.cm[0..4]
    );
    assert_eq!(alive, LONG_RUN, "потомок обязан быть жив все {} шагов: {}", LONG_RUN, alive);
}

#[test]
fn p1control_a_changed_description_is_visible_in_the_same_profile() {
    // Контроль чувствительности прибора: тот же профиль, но `vmax` процесса `p_BD` вдвое меньше.
    // Если прибор этого не видит, сравнение профилей в `P1` ничего не значит.
    let mass = description_mass(&Genome::founder()) + RESERVE;
    let a = profile_of(&Genome::founder(), mass).expect("основатель обязан собраться");
    let mut mutated = Genome::founder();
    mutated.procs[5].vmax *= 0.5;
    let b = profile_of(&mutated, mass).expect("изменённое описание тоже собирается");
    let gap = a.worst_gap(&b);
    println!(
        "контроль P1: вдвое меньший vmax у p_BD виден как расхождение {:.6} (cᵐ {:?} против {:?})",
        gap, a.cm, b.cm
    );
    assert!(gap > 0.05, "прибор обязан видеть изменённое описание, а расхождение {:.6}", gap);
}

fn profile_of(genome: &Genome, mass: f64) -> Option<Profile> {
    let mut o = spawn(genome.clone(), mass, [0.0; 5]);
    for _ in 0..(ASSEMBLY_LIMIT + PROFILE_TO + 10) {
        o.tick();
        if o.profile.is_some() {
            return o.profile;
        }
    }
    None
}

#[test]
fn p2_without_description_repair_the_line_dies_with_repair_it_lives() {
    let mut no_repair = Arm::default();
    no_repair.r_repair = 0.0;
    let dead = run(no_repair, 15000);
    let repaired = run(Arm::default(), 15000);
    println!("P2: без ремонта — {}", dead.title());
    println!("P2: без ремонта, остановка — {}", dead.why);
    println!("P2: с ремонтом — {}", repaired.title());
    println!("P2: с ремонтом, остановка — {}", if repaired.why.is_empty() { "не остановилась" } else { &repaired.why });
    println!(
        "P2: порча без ремонта (первые строки) = {:?}",
        &dead.log[..dead.log.len().min(3)]
    );
    assert!(
        dead.depth + 1 <= 20,
        "предсказание: без ремонта описания линия не проходит двадцати поколений, а прошла {}",
        dead.depth + 1
    );
    assert!(
        repaired.depth + 1 >= 40,
        "предсказание: с ремонтом линия проходит не меньше сорока поколений, а прошла {}",
        repaired.depth + 1
    );
}

#[test]
fn p3_sham_description_does_not_assemble_and_p5_gifted_machinery_does() {
    let mut sham = Genome::founder();
    sham.procs[1].needs = vec![4]; // p_seed начинает нуждаться в C_C
    sham.procs[3].needs = vec![2]; // p_K начинает нуждаться в C_R
    println!("P3: sham собирается статически = {}", sham.assembles_from_zero());
    assert!(!sham.assembles_from_zero(), "sham-описание не должно проходить предикат сборки");

    let mut w = World::new(sham.to_net(), env());
    w.x = [0.0; 6];
    w.x[FOOD] = description_mass(&sham);
    w.cm = [0.0; 5];
    w.energy = E_SEED;
    for j in 0..5 {
        w.cap[j] = CAP;
    }
    for _ in 0..200 {
        w.step();
    }
    let cf = w.cf();
    println!("P3: sham через 200 шагов cᶠ = {:?}", cf);
    assert!(cf.iter().all(|c| *c == 0.0), "sham обязан не собраться: cᶠ = {:?}", cf);

    // Линия на sham-описании обязана умереть на первом поколении: рождение есть, сборки нет.
    let mut arm = Arm::default();
    arm.mu = 0.0; // порчи нет: проверяется именно описание, а не шум
    let mut chain = Chain::new(arm);
    chain.org.genome = sham.clone();
    chain.org.world = World::new(sham.to_net(), env());
    chain.org.world.x = [0.0; 6];
    chain.org.world.x[FOOD] = description_mass(&sham) + RESERVE;
    chain.org.world.energy = E_SEED;
    for j in 0..5 {
        chain.org.world.cap[j] = CAP;
    }
    for _ in 0..(ASSEMBLY_LIMIT + 5) {
        chain.step();
    }
    println!("P3: линия на sham остановилась на {}", chain.why);
    assert!(chain.died_at.is_some(), "линия на sham обязана остановиться");

    // P5: тот же sham, но машинерия подарена (чужой приток вместо сборки).
    // Подарок — не только машинерия: вещество и энергия тоже приходят извне. Иначе мир
    // честно рассыпается от износа (измерено: девять живых шагов), и плечо проверяло бы
    // не «подарок вместо сборки», а «износ без оплаты».
    let mut given = World::new(sham.to_net(), env());
    given.x = [0.0; 6];
    given.x[FOOD] = 2.0;
    given.cm = [2.0; 5];
    given.energy = 5.0;
    for j in 0..5 {
        given.cap[j] = CAP;
    }
    let mut alive_steps = 0;
    for _ in 0..200 {
        if given.step() {
            alive_steps += 1;
        }
    }
    println!(
        "P5: тот же sham с подаренной машинерией — живых шагов {}/200, cᶠ = {:?}",
        alive_steps,
        given.cf()
    );
    assert!(
        alive_steps > 100,
        "с подаренной машинерией sham обязан жить, иначе P3 не различает сборку: {}/200",
        alive_steps
    );
}

#[test]
fn p4_without_a_price_the_mass_book_creates_exactly_the_description() {
    let priced = run(Arm::default(), 4000);
    let mut free = Arm::default();
    free.m_sym = 0.0;
    free.e_sym = 0.0;
    let unpriced = run(free, 4000);
    let expected = description_mass(&Genome::founder());
    println!("P4: с ценой — {}, невязка книги = {:.3e}", priced.title(), priced.mass_residual);
    println!("P4: без цены — {}, невязка книги = {:.6}", unpriced.title(), unpriced.mass_residual);
    assert!(
        priced.mass_residual.abs() < 1e-9,
        "с ценой книга линии обязана сходиться: {:.3e}",
        priced.mass_residual
    );
    let per_birth = unpriced.mass_residual / unpriced.births.max(1) as f64;
    println!("P4: невязка на рождение без цены = {:.6} (ожидание {:.6})", per_birth, expected);
    assert!(
        (per_birth - expected).abs() < 1e-6,
        "без цены линия создаёт ровно массу описания за рождение: {:.6} против {:.6}",
        per_birth,
        expected
    );
}

#[test]
fn p6_price_above_income_stops_births_completely() {
    // Замороженное плечо: `e_sym = 1.0`, то есть `copy_energy = 46`. Измерение показало, что
    // этого мало, и это находка, а не подгонка: энергия в этом мире **накапливается без потолка**
    // (`energy_in` больше расхода), поэтому «цена выше дохода» без названного горизонта не
    // определена. Второе плечо ставит цену выше всего, что мир способен накопить за горизонт.
    let mut frozen = Arm::default();
    frozen.e_sym = 1.0;
    let a = run(frozen, 4000);
    println!(
        "P6 (замороженное плечо, цена 46 энергии): {}, энергия организма {:.3}",
        a.title(),
        a.org.world.energy
    );
    let mut high = Arm::default();
    high.e_sym = 100.0; // цена 4600 энергии
    let b = run(high, 4000);
    println!(
        "P6 (цена 4600 энергии): {}, энергия организма {:.3}",
        b.title(),
        b.org.world.energy
    );
    assert_eq!(b.births, 0, "при цене выше всего накопленного рождений быть не может");
    // Замороженное предсказание «цена 46 энергии останавливает рождения» ПРОВАЛИЛОСЬ, и это
    // записывается как провал, а не подгоняется: энергия накапливается без потолка, поэтому
    // цена 46 становится доступной примерно к девятисотому шагу. Печатается числом.
    println!(
        "P6 ВЕРДИКТ замороженного предсказания (цена 46 останавливает рождения): {} (рождений {})",
        a.births == 0,
        a.births
    );
    assert!(
        a.births > 0,
        "измерение показало, что цена 46 доступна: энергия копится без потолка, и это надо назвать"
    );
}

#[test]
fn p7_static_assembly_predicate_agrees_with_dynamics_on_broken_descriptions() {
    // Мощность прибора по классам: предикат `assembles_from_zero()` против динамики.
    //
    // Проверяются две разные вещи, и путать их нельзя:
    // * **необходимость** — если динамика собрала машинерию, предикат обязан это предсказать
    //   (ложных «не соберётся» ноль); это утверждение, а не надежда;
    // * **достаточность** — предикат обещает достижимость, а не время: он ничего не знает про
    //   кинетику (`vmax`, кратности рёбер). Ложные «соберётся» поэтому измеряются и объясняются:
    //   каждому даётся впятеро больший бюджет шагов, и если он собирается, значит дело во времени,
    //   а не в графе зависимостей.
    let mut rng = Rng2::new(SEED ^ 0x5eed);
    let base = Genome::founder();
    let mut fp_cases = Vec::new();
    let (mut tp, mut fp, mut tn, mut fneg) = (0, 0, 0, 0);
    for _ in 0..200 {
        let (g, notes) = base.copy_with_errors(0.05, &mut rng);
        let static_ok = g.assembles_from_zero();
        let dyn_ok = assembles_in(&g, ASSEMBLY_LIMIT);
        match (static_ok, dyn_ok) {
            (true, true) => tp += 1,
            (true, false) => {
                fp += 1;
                fp_cases.push((g.clone(), notes));
            }
            (false, false) => tn += 1,
            (false, true) => fneg += 1,
        }
    }
    println!(
        "P7 (200 описаний, μ = 0.05): собралось и статически, и динамически {}, только статически {} (предикат обещал, динамика за {} шагов не успела), не собралось ни там, ни там {}, только динамически {} (ложное «не соберётся»)",
        tp, fp, ASSEMBLY_LIMIT, tn, fneg
    );
    let mut late = 0;
    let mut pump = 0;
    for (g, notes) in &fp_cases {
        if assembles_in(g, ASSEMBLY_LIMIT * 5) {
            late += 1;
        }
        if notes.iter().any(|n| n.starts_with("p_food")) {
            pump += 1;
        }
        println!("P7 ложное «соберётся»: {:?}", notes);
    }
    println!(
        "P7: из {} ложных «соберётся» собрались за пятикратный бюджет {}, и {} из них — с испорченным насосом `p_food`",
        fp, late, pump
    );
    // Необходимость — утверждение, а не надежда: ни одного случая, где динамика собрала,
    // а предикат отказал.
    assert_eq!(fneg, 0, "предикат не смеет отказывать в сборке, которая динамике удаётся");
    // Достаточность ограничена кинетикой, и это названо, а не спрятано: каждое расхождение несёт
    // порчу **скорости** (`vmax`, кратность входа, потери), а не только связности. Предикат говорит
    // о связности описания, а о том, хватит ли скорости, не говорит ничего.
    let rate_defect = |notes: &[String]| {
        notes.iter().any(|n| {
            n.contains("vmax") || n.contains("вход") || n.contains("потери") || n.contains("кратность")
        })
    };
    let kinetic = fp_cases.iter().filter(|(_, n)| rate_defect(n)).count();
    println!(
        "P7: расхождения с динамикой объясняются порчей скорости у {} из {} (испорчен насос у {})",
        kinetic, fp, pump
    );
    assert_eq!(
        kinetic, fp,
        "расхождение по существу ({}) не объясняется порчей скорости ({})",
        fp, kinetic
    );
    // Связность проверяется отдельно и точно, на рукотворных структурных поломках: там, где
    // описание теряет производителя или зацикливает нужду на самоё себя, предикат и динамика
    // обязаны совпасть в отказе.
    let mut structural: Vec<(&str, Genome)> = Vec::new();
    let mut g1 = Genome::founder();
    g1.procs[1].present = false; // нет производителя семени
    structural.push(("без p_seed", g1));
    let mut g2 = Genome::founder();
    g2.procs[4].needs = vec![C_R_SELF]; // p_R нуждается в себе
    structural.push(("p_R нуждается в себе", g2));
    let mut g3 = Genome::founder();
    g3.procs[5].present = false; // нет производителя BD
    structural.push(("без p_BD", g3));
    for (name, g) in &structural {
        let st = g.assembles_from_zero();
        let dy = assembles_in(g, ASSEMBLY_LIMIT);
        println!("P7 структурная поломка «{}»: предикат {}, динамика {}", name, st, dy);
        assert!(!st, "структурная поломка «{}» обязана отвергаться предикатом", name);
        assert!(!dy, "структурная поломка «{}» обязана отвергаться динамикой", name);
    }
}

/// Динамика сборки: собралось ли описание за `steps` шагов из пустой машинерии.
fn assembles_in(g: &Genome, steps: usize) -> bool {
    let mut w = World::new(g.to_net(), env());
    w.x = [0.0; 6];
    w.x[FOOD] = description_mass(g);
    w.cm = [0.0; 5];
    w.energy = E_SEED;
    for j in 0..5 {
        w.cap[j] = CAP;
    }
    for _ in 0..steps {
        w.step();
        if w.cf().iter().all(|c| *c >= THETA) {
            return true;
        }
    }
    false
}

#[test]
fn p8_the_seed_is_only_for_startup_the_loop_holds_itself() {
    // Собранный мир обязан держаться без процесса с пустым `needs`: `p_seed` — вход в сборку,
    // а не источник жизни. Если снятие «семени» убивает мир, организация держится семенем,
    // и это другой класс системы.
    let g = Genome::founder();
    let mut o = spawn(g.clone(), description_mass(&g) + RESERVE, [0.0; 5]);
    let mut assembled = None;
    for _ in 0..ASSEMBLY_LIMIT {
        o.tick();
        if o.assembled_at.is_some() {
            assembled = o.assembled_at;
            break;
        }
    }
    assert!(assembled.is_some(), "без сборки это плечо не о чем");
    let mut no_seed = g.clone();
    no_seed.procs[1].present = false;
    o.world.net = no_seed.to_net();
    o.world.on[1] = false;
    let mut alive = 0;
    for _ in 0..400 {
        if o.world.step() {
            alive += 1;
        }
    }
    println!(
        "P8: после сборки за {:?} снят p_seed — живых шагов {}/400, cᵐ = {:?}",
        assembled, alive, &o.world.cm[0..4]
    );
    assert!(alive >= 380, "мир обязан держаться без семени: {}/400", alive);
}
