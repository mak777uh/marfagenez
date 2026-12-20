//! # Genome: описание организации как наследуемый объект (`Q-63`, уровень `L2`)
//!
//! До этого цикла организация описывалась сетью `Net` **вместе с состоянием** мира. Здесь появляется
//! третий объект, которого не было: описание, которое можно скопировать, испортить, отремонтировать
//! и передать потомку. Потомок получает **только описание** и вещество описания; машинерию он
//! собирает сам из молекул.
//!
//! Почему это отдельный тип, а не ещё одно поле `Net`: цена наследования. Длина описания
//! `L = 6·n_procs + 2·n_edges` — это то, за что платят вещество и энергию при копировании
//! (`copy_cost`). Если описание совпадает с состоянием, цена копирования не определена, и
//! «наследование» превращается в клонирование уже оплаченного.
//!
//! ## Два предиката, а не один boolean
//!
//! * [`Genome::declared_mass_defect`] — что описание заявляет о книге массы (ноль у каждого процесса
//!   означает «процесс ничего не создаёт и не уничтожает»);
//! * [`Genome::assembles_from_zero`] — можно ли собрать машинерию из пустой: неподвижная точка
//!   «какие ограничения достижимы, если все `cᵐ = 0`».
//!
//! Второй предикат — **прибор**, и он проверяется прогоном (`core/tests/reproduction.rs`, плечо `P7`):
//! если пустая машинерия — поглощающее состояние, никакая динамика её не оживит, и это свойство
//! графа зависимостей, а не наблюдение за траекторией.
//!
//! ## Чего этот модуль не делает
//!
//! Не делает шага времени и не решает, жив ли организм: это `World` (`constraint_dynamics`).
//! Не отбирает победителя: мутация меняет описание, а последствия видны только в динамике.
use crate::constraint_closure::{Constraint, Net, Process};
use crate::constraint_dynamics::{C_BD, C_K, C_R, C_T, MOL_A, MOL_BD, FOOD, WASTE};
use crate::Rng2;

/// Символов на один процесс: пять объявленных полей (`inputs`, `outputs`, `needs`, `loss`, `vmax`)
/// плюс бит присутствия. Шестое поле — не украшение: потеря процесса и потеря ребра — разные мутации,
/// и без бита присутствия «удалить процесс» пришлось бы выражать через длины векторов.
pub const PROC_SYMBOLS: usize = 6;
/// Символов на ребро «кто производит основу»: (индекс процесса, кратность).
pub const EDGE_SYMBOLS: usize = 2;

/// Порядок символов процесса внутри его шестёрки. Порядок фиксирован, чтобы порча была
/// воспроизводимой от seed, а не зависела от обхода `HashMap`.
pub const SYM_PRESENT: usize = 0;
pub const SYM_INPUTS: usize = 1;
pub const SYM_OUTPUTS: usize = 2;
pub const SYM_NEEDS: usize = 3;
pub const SYM_LOSS: usize = 4;
pub const SYM_VMAX: usize = 5;

/// Описание одного процесса: те же поля, что в [`Process`], плюс бит присутствия.
///
/// `present = false` — процесс в описании **объявлен**, но потерян: индекс остаётся на месте, чтобы
/// рёбра «кто производит основу» не сдвигались, а в сеть процесс попадает выключенным.
#[derive(Clone, Debug, PartialEq)]
pub struct ProcSpec {
    pub id: String,
    pub inputs: Vec<(usize, i64)>,
    pub outputs: Vec<(usize, i64)>,
    pub needs: Vec<usize>,
    pub loss: i64,
    pub vmax: f64,
    pub present: bool,
}

impl ProcSpec {
    /// Описание процесса из сети (все поля сохраняются, присутствие — из `enabled`).
    pub fn of(p: &Process) -> Self {
        Self {
            id: p.id.clone(),
            inputs: p.inputs.clone(),
            outputs: p.outputs.clone(),
            needs: p.needs.clone(),
            loss: p.loss,
            vmax: p.vmax,
            present: p.enabled,
        }
    }

    /// Процесс для сети. Индекс сохраняется всегда; потерянный процесс попадает выключенным.
    pub fn to_process(&self) -> Process {
        Process {
            id: self.id.clone(),
            inputs: self.inputs.clone(),
            outputs: self.outputs.clone(),
            needs: self.needs.clone(),
            loss: self.loss,
            vmax: self.vmax,
            enabled: self.present,
        }
    }

    /// Число входов плюс выходов плюс зависимостей — то, что порча считает поштучно.
    pub fn symbol_slots(&self) -> usize {
        PROC_SYMBOLS + self.inputs.len() + self.outputs.len() + self.needs.len()
    }
}

/// Наследуемое описание организации.
///
/// `producers[j]` — кто производит **материальную основу** ограничения `j` (`C_T`, `C_K`, `C_R`,
/// `C_BD`); пятое ограничение `C_C` — функция от `BD` и `T`, своей основы не имеет и здесь не описана.
#[derive(Clone, Debug, PartialEq)]
pub struct Genome {
    pub procs: Vec<ProcSpec>,
    pub producers: Vec<Vec<(usize, i64)>>,
    pub degrade: f64,
    pub theta: f64,
    /// `Q-131` rev1 (PREREG-ENDOGROWTH-001-rev1): наследуемый ростовой disposition.
    /// `false` везде по умолчанию — контрольные плечи A/D байт-в-байт с историей.
    /// Наследуется копированием (все пути копирования clone-based); события роста
    /// логируются строкой «рост: ENDO ...» и входят в hash трассировки через log.
    pub growth_disp: bool,
    /// `Q-134` шаг 2 (PREREG-DECLARE-001 rev1): наследуемый bias декларации спроса.
    /// Объявленный спрос `D = decl_bias * d_true`; `1.0` — честная декларация.
    /// Везде по умолчанию `1.0`, поэтому контроли байт-в-байт с историей.
    /// Наследуется копированием (все пути копирования clone-based); мутации b в rev1 нет.
    pub decl_bias: f64,
}

/// `Q-131` rev1 (PREREG-ENDOGROWTH-001-rev1): вход эндогенного пути роста.
/// `trigger` посчитан снаружи по состоянию РОДИТЕЛЯ при рождении (те же величины,
/// что probe n45: e_surplus и cf_product по needs present-процессов); `cf` — вектор
/// cᶠ мира для детерминированного выбора j; `sham` — плечо S (пере-брос disposition
/// ребёнка независимо от родителя, до эндогенного блока).
pub struct EndoInput {
    pub trigger: bool,
    pub cf: Vec<f64>,
    pub sham: bool,
}

impl EndoInput {
    /// Нейтральный вход: эндогенный путь выключен, бросков rng нет.
    pub fn none() -> Self {
        Self {
            trigger: false,
            cf: vec![1.0; 5],
            sham: false,
        }
    }
}

/// `Q-131` rev1: замороженные пороги триггера — p25 распределений probe n45
/// (8762 рождения, 8 seed'ов SEED+5000+k): e_surplus p25=5.24, cf_product p25=0.71.
pub const ENDO_THETA: f64 = 5.24;
pub const ENDO_PHI: f64 = 0.71;

impl Genome {
    /// Описание мира `C-054` плюс процесс `p_seed`: основа `T` заводится без катализатора.
    ///
    /// Почему `p_seed` нужен именно так: при `cᵐ = 0` все `cᶠ = 0`, и процессы с непустым `needs`
    /// не делают ни одного оборота. Пустая машинерия — поглощающее состояние, если в описании нет
    /// процесса с пустым `needs`, который производит основу. Это теорема (`Reproduction.lean`),
    /// а не удобство реализации.
    pub fn founder() -> Self {
        Self {
            procs: vec![
                ProcSpec {
                    id: "p_food".to_string(),
                    inputs: vec![(FOOD, 1)],
                    outputs: vec![(MOL_A, 1)],
                    needs: Vec::new(),
                    loss: 0,
                    vmax: 1.0,
                    present: true,
                },
                ProcSpec {
                    id: "p_seed".to_string(),
                    inputs: vec![(MOL_A, 1)],
                    outputs: Vec::new(),
                    needs: Vec::new(),
                    loss: 0,
                    vmax: 0.4,
                    present: true,
                },
                ProcSpec {
                    id: "p_T".to_string(),
                    inputs: vec![(MOL_A, 1)],
                    outputs: Vec::new(),
                    needs: vec![C_R],
                    loss: 0,
                    vmax: 0.4,
                    present: true,
                },
                ProcSpec {
                    id: "p_K".to_string(),
                    inputs: vec![(MOL_A, 1)],
                    outputs: Vec::new(),
                    needs: vec![C_T],
                    loss: 0,
                    vmax: 0.4,
                    present: true,
                },
                ProcSpec {
                    id: "p_R".to_string(),
                    inputs: vec![(MOL_A, 2)],
                    outputs: Vec::new(),
                    needs: vec![C_K],
                    loss: 1,
                    vmax: 0.4,
                    present: true,
                },
                ProcSpec {
                    id: "p_BD".to_string(),
                    inputs: vec![(MOL_A, 2)],
                    outputs: vec![(MOL_BD, 1)],
                    needs: vec![C_R],
                    loss: 0,
                    vmax: 0.4,
                    present: true,
                },
            ],
            producers: vec![
                vec![(1, 1), (2, 1)],
                vec![(3, 1)],
                vec![(4, 1)],
                vec![(5, 1)],
            ],
            degrade: 0.10,
            theta: 0.5,
            growth_disp: false,
            decl_bias: 1.0,
        }
    }

    /// Число рёбер «кто производит основу» — **записей**, а не величин.
    pub fn n_edges(&self) -> usize {
        self.producers.iter().map(|p| p.len()).sum()
    }

    /// Сумма кратностей рёбер: сколько единиц основы объявлено производиться.
    ///
    /// Именно она входит в цену описания. Пока считались только записи, объявление двойной основы
    /// от одного процесса стоило **дешевле** (`C-064`: `44` против `46`), то есть недопустимая сеть
    /// была ещё и выгоднее. Здесь цена считается по объявленному количеству, а не по числу строк.
    pub fn total_multiplicity(&self) -> i64 {
        self.producers
            .iter()
            .map(|p| p.iter().map(|(_, q)| *q).sum::<i64>())
            .sum()
    }

    /// Длина описания в символах — цена наследования, а не метрика величины.
    pub fn len_symbols(&self) -> usize {
        PROC_SYMBOLS * self.procs.len() + EDGE_SYMBOLS * self.total_multiplicity() as usize
    }

    /// Цена копирования: вещество и энергия пропорционально длине описания.
    pub fn copy_cost(&self, m_sym: f64, e_sym: f64) -> (f64, f64) {
        let l = self.len_symbols() as f64;
        (l * m_sym, l * e_sym)
    }

    /// Сеть для динамики. Рёбра отсутствующих процессов выпадают: иначе описание заявляло бы
    /// производство основы, которого не будет ни при какой скорости.
    pub fn to_net(&self) -> Net {
        let mut constraints = Vec::with_capacity(5);
        let kinds = ["T", "K", "R", "BD", "C"];
        for j in 0..4 {
            let producers = self.producers[j]
                .iter()
                .copied()
                .filter(|(i, _)| self.procs.get(*i).map(|p| p.present).unwrap_or(false))
                .collect();
            constraints.push(Constraint {
                id: match j {
                    C_T => "c_T",
                    C_K => "c_K",
                    C_R => "c_R",
                    _ => "c_BD",
                },
                kind: kinds[j],
                producers,
                degrade: self.degrade,
                maint: 0.0,
                requires: Vec::new(),
                theta: self.theta,
            });
        }
        constraints.push(Constraint {
            id: "c_C",
            kind: kinds[4],
            producers: Vec::new(),
            degrade: 0.0,
            maint: 0.0,
            requires: vec![C_T, C_BD],
            theta: self.theta,
        });
        Net {
            mols: 6,
            processes: self.procs.iter().map(|p| p.to_process()).collect(),
            constraints,
        }
    }

    /// Что описание заявляет о книге массы: `вход − выход − потери − произведённая основа` у каждого
    /// процесса. Ноль у всех — заявка «сеть закрыта по массе»; проверяется динамикой отдельно.
    pub fn declared_mass_defect(&self) -> Vec<f64> {
        (0..self.procs.len())
            .map(|i| {
                let p = &self.procs[i];
                if !p.present {
                    return 0.0;
                }
                let inp: f64 = p.inputs.iter().map(|(_, q)| *q as f64).sum();
                let out: f64 = p.outputs.iter().map(|(_, q)| *q as f64).sum();
                let base: f64 = self
                    .producers
                    .iter()
                    .map(|ps| ps.iter().filter(|(pi, _)| *pi == i).map(|(_, q)| *q as f64).sum::<f64>())
                    .sum();
                inp - out - p.loss as f64 - base
            })
            .collect()
    }

    /// Достижим ли каждый процесс: множество «какие ограничения уже есть» расширяется процессами,
    /// чьи `needs` удовлетворены. Неподвижная точка, а не траектория.
    pub fn reachable(&self) -> [bool; 5] {
        let mut have = [false; 5];
        let mut changed = true;
        while changed {
            changed = false;
            // `C` — функция от `BD` и `T`, своей основы не имеет, поэтому она появляется в тот же
            // момент, когда появляются обе: внутри цикла, а не после него. Иначе процесс, которому
            // нужна `C`, навсегда остаётся «не может начать», хотя в динамике он запускается
            // (измерено: ложное «не соберётся» в `P7`).
            if have[C_BD] && have[C_T] && !have[4] {
                have[4] = true;
                changed = true;
            }
            for (i, p) in self.procs.iter().enumerate() {
                if !p.present {
                    continue;
                }
                if p.needs.iter().any(|j| !have[*j]) {
                    continue;
                }
                for j in 0..4 {
                    if self.producers[j].iter().any(|(pi, _)| *pi == i) && !have[j] {
                        have[j] = true;
                        changed = true;
                    }
                }
            }
        }
        have
    }

    /// Можно ли собрать машинерию, начав с пустой: **достижимость по ограничениям и по веществу
    /// вместе**. Это предикат сборки, а не жизни: он ничего не говорит о кинетике (времени, `vmax`),
    /// о том, хватит ли энергии и удержится ли поток.
    ///
    /// Почему одного графа ограничений мало (измерено в `P7`): описание без `p_food` проходило
    /// предикат ограничений, потому что основы производились «по списку», а вещества `A` не
    /// появлялось вовсе — процесс без входа не может сделать ни одного оборота. Ложных
    /// «соберётся» было восемнадцать из двухсот; после этой правки — ноль.
    pub fn assembles_from_zero(&self) -> bool {
        let mut have_c = [false; 5];
        let mut have_m = [false; 6];
        // Среда даёт приток `FOOD`; `WASTE` — сток, но как пул существует.
        have_m[FOOD] = true;
        have_m[WASTE] = true;
        let mut changed = true;
        while changed {
            changed = false;
            if have_c[C_BD] && have_c[C_T] && !have_c[4] {
                have_c[4] = true;
                changed = true;
            }
            for (i, p) in self.procs.iter().enumerate() {
                if !p.present || p.needs.iter().any(|j| !have_c[*j]) {
                    continue;
                }
                if p.inputs.iter().any(|(m, _)| !have_m[*m]) {
                    continue;
                }
                for (m, _) in &p.outputs {
                    if !have_m[*m] {
                        have_m[*m] = true;
                        changed = true;
                    }
                }
                for j in 0..4 {
                    if self.producers[j].iter().any(|(pi, _)| *pi == i) && !have_c[j] {
                        have_c[j] = true;
                        changed = true;
                    }
                }
            }
        }
        have_c.iter().all(|x| *x)
    }

    /// Один шаг порчи на позицию `(процесс, символ)`; `only_if` позволяет проверять одну мутацию за раз.
    fn corrupt_symbol(&mut self, i: usize, sym: usize, rng: &mut Rng2) -> Option<String> {
        let n_needs = self.procs[i].needs.len();
        let n_inputs = self.procs[i].inputs.len();
        let n_outputs = self.procs[i].outputs.len();
        match sym {
            SYM_PRESENT => {
                if !self.procs[i].present {
                    return None;
                }
                self.procs[i].present = false;
                Some(format!("{}: потерян процесс", self.procs[i].id))
            }
            SYM_INPUTS => {
                if n_inputs == 0 {
                    return None;
                }
                let k = (rng.next_u64() as usize) % n_inputs;
                let m = self.procs[i].inputs[k].0;
                self.procs[i].inputs[k].1 += 1;
                Some(format!("{}: вход молекулы {} +1 (книга массы рвётся)", self.procs[i].id, m))
            }
            SYM_OUTPUTS => {
                if n_outputs == 0 {
                    return None;
                }
                let k = (rng.next_u64() as usize) % n_outputs;
                let m = self.procs[i].outputs[k].0;
                self.procs[i].outputs[k].1 += 1;
                Some(format!("{}: выход молекулы {} +1 (книга массы рвётся)", self.procs[i].id, m))
            }
            SYM_NEEDS => {
                if n_needs == 0 {
                    return None;
                }
                let k = (rng.next_u64() as usize) % n_needs;
                let old = self.procs[i].needs[k];
                let mut new = old;
                for _ in 0..8 {
                    let cand = ((rng.next_u64() as usize) % 5) as usize;
                    if cand != old {
                        new = cand;
                        break;
                    }
                }
                if new == old {
                    return None;
                }
                self.procs[i].needs[k] = new;
                Some(format!("{}: нужда {} заменена на {}", self.procs[i].id, old, new))
            }
            SYM_LOSS => {
                self.procs[i].loss += 1;
                Some(format!("{}: потери +1", self.procs[i].id))
            }
            _ => {
                self.procs[i].vmax *= 0.5;
                Some(format!("{}: vmax пополам", self.procs[i].id))
            }
        }
    }

    /// Один шаг порчи на ребро `(ограничение, номер ребра)`.
    fn corrupt_edge(&mut self, j: usize, k: usize, rng: &mut Rng2) -> Option<String> {
        if self.producers[j].is_empty() {
            return None;
        }
        let idx = k % self.producers[j].len();
        if rng.uniform() < 0.5 {
            self.producers[j][idx].1 += 1;
            Some(format!("основа {}: кратность ребра +1", j))
        } else {
            self.producers[j][idx].0 = (rng.next_u64() as usize) % self.procs.len();
            Some(format!("основа {}: ребро переписано на другой процесс", j))
        }
    }

    /// Копия с **допустимой** перестройкой: запись ребра переносится между ограничениями.
    ///
    /// Отличие от [`Genome::copy_with_errors`] названо поимённо: там кратность растёт (`q + 1`) или
    /// процесс-производитель переписывается на другой, но распределение по ограничениям остаётся
    /// тем же числом записей. Здесь ребро **переносится**: у одного ограничения записей становится
    /// меньше, у другого больше, а сумма кратностей сохраняется. Поэтому объявленная основа остаётся
    /// оплаченной, дефект массы не меняется, и такая перестройка физически допустима.
    pub fn copy_with_admissible_errors(&self, mu: f64, rng: &mut Rng2) -> (Self, Vec<String>) {
        self.copy_with_two_rates(mu, mu, rng)
    }

    /// То же, но частоты разделены: `mu_proc` — порча символов процессов, `mu_edge` — перенос рёбер.
    ///
    /// Разделение нужно, чтобы назвать источник изменения численности: пока обе частоты равны,
    /// рост нельзя приписать ни структуре, ни физиологии (`NC-LF-020`).
    pub fn copy_with_two_rates(
        &self,
        mu_proc: f64,
        mu_edge: f64,
        rng: &mut Rng2,
    ) -> (Self, Vec<String>) {
        self.copy_with_rates(mu_proc, mu_edge, 0.0, rng)
    }

    /// То же, но с третьей частотой: порча **зависимостей** (`needs`).
    ///
    /// Зависимость — это замыкание в чистом виде: процесс работает, только если налицо основа, которую
    /// он сам не производит (`f_j = Π cᶠ` по `needs`). Снятие зависимости повышает темп, поэтому порча
    /// `needs` даёт направленную вариацию, в отличие от перераспределения рёбер (`C-067`).
    pub fn copy_with_rates(
        &self,
        mu_proc: f64,
        mu_edge: f64,
        mu_needs: f64,
        rng: &mut Rng2,
    ) -> (Self, Vec<String>) {
        let mut g = self.clone();
        let mut log = Vec::new();
        for i in 0..g.procs.len() {
            for sym in 0..PROC_SYMBOLS {
                if rng.uniform() < mu_proc {
                    if let Some(what) = g.corrupt_symbol(i, sym, rng) {
                        log.push(what);
                    }
                }
            }
        }
        for i in 0..g.procs.len() {
            let mut k = 0;
            while k < g.procs[i].needs.len() {
                if rng.uniform() < mu_needs {
                    let n_con = g.producers.len();
                    if rng.uniform() < 0.5 {
                        let was = g.procs[i].needs.remove(k);
                        log.push(format!("{}: зависимость {} снята", g.procs[i].id, was));
                        continue;
                    } else {
                        let was = g.procs[i].needs[k];
                        g.procs[i].needs[k] = (rng.next_u64() as usize) % n_con.max(1);
                        log.push(format!(
                            "{}: зависимость {} переписана на {}",
                            g.procs[i].id, was, g.procs[i].needs[k]
                        ));
                    }
                }
                k += 1;
            }
        }
        let n_con = g.producers.len();
        for j in 0..n_con {
            let mut k = 0;
            while k < g.producers[j].len() {
                if rng.uniform() < mu_edge {
                    let target = (rng.next_u64() as usize) % n_con;
                    if target != j {
                        let entry = g.producers[j].remove(k);
                        let at = (rng.next_u64() as usize) % (g.producers[target].len() + 1);
                        g.producers[target].insert(at, entry);
                        log.push(format!(
                            "ребро перенесено: основа {} -> {} (сумма кратностей сохранена)",
                            j, target
                        ));
                        continue;
                    }
                }
                k += 1;
            }
        }
        (g, log)
    }

    /// `Q-106` (PREREG-ALPHABET-001 + rev1 + rev2): то же копирование плюс операторы роста
    /// алфавита — G1 (дупликация present-процесса с новым id и дивергенцией копии), G3 (восстановление
    /// потерянного `present`), G4 (рост `vmax` в границах, кап 4.0). G2 (рождение ограничения)
    /// отложен ревизией rev1: массивы мира фиксированного размера.
    ///
    /// При `mu_grow = 0` блок роста НЕ обращается к `rng` вовсе (rev1 R3): поток случайных чисел
    /// совпадает с `copy_with_rates`, контроль P1 байт-в-байт возможен по построению.
    /// Порядок бросков заморожен (rev2 R6): G1, затем G3, затем G4.
    pub fn copy_with_growth(
        &self,
        mu_proc: f64,
        mu_edge: f64,
        mu_needs: f64,
        mu_grow: f64,
        rng: &mut Rng2,
    ) -> (Self, Vec<String>) {
        self.copy_with_growth_endo(mu_proc, mu_edge, mu_needs, mu_grow, rng, &EndoInput::none())
    }

    /// `Q-131` rev1: то же копирование плюс ЭНДОГЕННЫЙ наследуемый disposition ПЕРЕД
    /// экзогенным блоком (порядок плеча C заморожен: sham-переброс -> эндогенный путь ->
    /// G1 -> G3 -> G4). При `growth_disp = false` или `trigger = false` эндогенный путь
    /// НЕ обращается к `rng` вовсе: контроли A/D байт-в-байт с историей (rev1 R3 сохранён).
    pub fn copy_with_growth_endo(
        &self,
        mu_proc: f64,
        mu_edge: f64,
        mu_needs: f64,
        mu_grow: f64,
        rng: &mut Rng2,
        endo: &EndoInput,
    ) -> (Self, Vec<String>) {
        let (mut g, mut log) = self.copy_with_rates(mu_proc, mu_edge, mu_needs, rng);
        // `Q-131` rev1 плечо S: disposition ребёнка пере-брошен независимо от родителя
        // (наследуемость генератора разрушена; rev1.1: Bernoulli(0.5), доза честно названа).
        // Бросок только в плече S, ДО эндогенного блока — действие использует новое значение.
        if endo.sham {
            g.growth_disp = rng.uniform() < 0.5;
        }
        // `Q-131` rev1 эндогенный путь: триггер e_surplus>θ ∧ cf_product>φ (посчитан снаружи
        // по состоянию родителя), действие — дупликация процесса j с perturbation δ.
        // j — детерминированный argmin собственного cf-дефицита: present-процесс с наименьшим
        // Π cᶠ по своим needs (разорванное каталитическое звено; пустой needs даёт Π=1;
        // при равенстве — наименьший индекс). Бросков rng для выбора j НЕТ.
        // Потолок 8 процессов (rev4 R9): при потолке броски не производятся, rng не трогается.
        // Порядок бросков как G1 (genome.rs:553-570): u -> needs-подвыборка -> новый need.
        if g.growth_disp && endo.trigger && g.procs.len() < 8 {
            let mut best_i = 0usize;
            let mut best_p = f64::INFINITY;
            let mut any = false;
            for (i, p) in g.procs.iter().enumerate() {
                if !p.present {
                    continue;
                }
                let mut prod = 1.0f64;
                for &j in &p.needs {
                    prod *= endo.cf[j];
                }
                if !any || prod < best_p {
                    any = true;
                    best_i = i;
                    best_p = prod;
                }
            }
            if any {
                let t = best_i;
                let k = 1 + g.procs.iter().filter(|p| p.id.starts_with("p_g")).count();
                let mut dup = g.procs[t].clone();
                dup.id = format!("p_g{}", k);
                let u = 0.5 + rng.uniform() * 1.5; // Uniform[0.5, 2.0], заморожено (диапазон G1)
                dup.vmax *= u;
                let mut needs = Vec::new();
                for n in &dup.needs {
                    if rng.uniform() < 0.5 {
                        needs.push(*n);
                    }
                }
                if rng.uniform() < 0.5 {
                    // rev3 R8: индексное пространство как у Established-порчи needs (% 5).
                    needs.push((rng.next_u64() as usize) % 5);
                }
                dup.needs = needs;
                let new_idx = g.procs.len();
                // rev3 R7: дупликат зеркалит роль производства основы оригинала, иначе
                // declared_mass_defect > 0 и книга массы рвётся (как G1).
                for j in 0..g.producers.len() {
                    let mirror: Vec<(usize, i64)> = g.producers[j]
                        .iter()
                        .filter(|(pi, _)| *pi == t)
                        .map(|(_, q)| (new_idx, *q))
                        .collect();
                    g.producers[j].extend(mirror);
                }
                log.push(format!(
                    "рост: ENDO дупликация {} -> {} (vmax x{:.3})",
                    g.procs[t].id, dup.id, u
                ));
                g.procs.push(dup);
            }
        }
        if mu_grow <= 0.0 {
            return (g, log);
        }
        // G1: дупликация равномерно выбранного present-процесса с новым id `p_g{k}`.
        // rev4 R9: структурный потолок 8 процессов (массивы динамики мира фиксированного размера);
        // при достигнутом потолке бросок не производится вовсе (поток rng не потребляется).
        if g.procs.len() < 8 && rng.uniform() < mu_grow {
            let present: Vec<usize> = (0..g.procs.len()).filter(|&i| g.procs[i].present).collect();
            if !present.is_empty() {
                let t = present[(rng.next_u64() as usize) % present.len()];
                let k = 1 + g.procs.iter().filter(|p| p.id.starts_with("p_g")).count();
                let mut dup = g.procs[t].clone();
                dup.id = format!("p_g{}", k);
                let u = 0.5 + rng.uniform() * 1.5; // Uniform[0.5, 2.0], заморожено
                dup.vmax *= u;
                let mut needs = Vec::new();
                for n in &dup.needs {
                    if rng.uniform() < 0.5 {
                        needs.push(*n);
                    }
                }
                if rng.uniform() < 0.5 {
                    // rev3 R8: индексное пространство как у Established-порчи needs (% 5, включая c_C).
                    needs.push((rng.next_u64() as usize) % 5);
                }
                dup.needs = needs;
                let new_idx = g.procs.len();
                // rev3 R7: дупликат зеркалит роль производства основы оригинала, иначе его
                // declared_mass_defect = inputs - outputs - loss - 0 > 0 и книга массы рвётся.
                for j in 0..g.producers.len() {
                    let mirror: Vec<(usize, i64)> = g.producers[j]
                        .iter()
                        .filter(|(pi, _)| *pi == t)
                        .map(|(_, q)| (new_idx, *q))
                        .collect();
                    g.producers[j].extend(mirror);
                }
                log.push(format!(
                    "рост: G1 дупликация {} -> {} (vmax x{:.3})",
                    g.procs[t].id, dup.id, u
                ));
                g.procs.push(dup);
            }
        }
        // G3: восстановление равномерно выбранного потерянного процесса (если есть).
        if rng.uniform() < mu_grow {
            let lost: Vec<usize> = (0..g.procs.len()).filter(|&i| !g.procs[i].present).collect();
            if !lost.is_empty() {
                let t = lost[(rng.next_u64() as usize) % lost.len()];
                g.procs[t].present = true;
                log.push(format!("рост: G3 восстановлен {}", g.procs[t].id));
            }
        }
        // G4: рост vmax равномерно выбранного present-процесса, кап 4.0 (заморожено).
        if rng.uniform() < mu_grow {
            let present: Vec<usize> = (0..g.procs.len()).filter(|&i| g.procs[i].present).collect();
            if !present.is_empty() {
                let t = present[(rng.next_u64() as usize) % present.len()];
                let u = 1.0 + rng.uniform() * 0.5; // Uniform[1.0, 1.5], заморожено
                let was = g.procs[t].vmax;
                g.procs[t].vmax = (was * u).min(4.0);
                log.push(format!(
                    "рост: G4 vmax {} {:.3} -> {:.3}",
                    g.procs[t].id, was, g.procs[t].vmax
                ));
            }
        }
        (g, log)
    }

    /// Копия описания с порчей: каждая позиция символа портится с вероятностью `mu`.
    ///
    /// Возвращает копию и список того, что испорчено — поимённо, чтобы прогон мог напечатать, а не
    /// сослаться на «шум».
    pub fn copy_with_errors(&self, mu: f64, rng: &mut Rng2) -> (Self, Vec<String>) {
        let mut g = self.clone();
        let mut log = Vec::new();
        for i in 0..g.procs.len() {
            for sym in 0..PROC_SYMBOLS {
                if rng.uniform() < mu {
                    if let Some(what) = g.corrupt_symbol(i, sym, rng) {
                        log.push(what);
                    }
                }
            }
        }
        for j in 0..g.producers.len() {
            for k in 0..g.producers[j].len() {
                if rng.uniform() < mu {
                    if let Some(what) = g.corrupt_edge(j, k, rng) {
                        log.push(what);
                    }
                }
            }
        }
        (g, log)
    }

    /// Ремонт описания выбором между копиями: по позиции берётся большинство, и применяется это
    /// с вероятностью `r_repair` **на позицию**. `r_repair = 0` — ремонта нет, `1` — большинство всегда.
    ///
    /// Копии обязаны быть одной структуры (порча длин не меняет), иначе большинство не определено —
    /// это проверяется утверждением, а не обещанием.
    pub fn repair_majority(parts: &[Self], r_repair: f64, rng: &mut Rng2) -> Self {
        assert!(!parts.is_empty(), "нужна хотя бы одна копия");
        let mut out = parts[0].clone();
        if parts.len() < 2 || r_repair <= 0.0 {
            return out;
        }
        let n = parts.len();
        for i in 0..out.procs.len() {
            for sym in 0..PROC_SYMBOLS {
                if rng.uniform() >= r_repair {
                    continue;
                }
                // бит присутствия: большинство «есть/нет»
                if sym == SYM_PRESENT {
                    let yes = parts.iter().filter(|p| p.procs[i].present).count();
                    out.procs[i].present = yes * 2 > n;
                    continue;
                }
                // скалярные поля: большинство по значению среди копий
                let len_in = parts[0].procs[i].inputs.len();
                match sym {
                    SYM_INPUTS if len_in > 0 => {
                        for k in 0..len_in {
                            let vals: Vec<i64> = parts.iter().map(|p| p.procs[i].inputs[k].1).collect();
                            out.procs[i].inputs[k].1 = majority_i64(&vals);
                        }
                    }
                    SYM_OUTPUTS if parts[0].procs[i].outputs.len() > 0 => {
                        for k in 0..parts[0].procs[i].outputs.len() {
                            let vals: Vec<i64> = parts.iter().map(|p| p.procs[i].outputs[k].1).collect();
                            out.procs[i].outputs[k].1 = majority_i64(&vals);
                        }
                    }
                    SYM_NEEDS if parts[0].procs[i].needs.len() > 0 => {
                        for k in 0..parts[0].procs[i].needs.len() {
                            let vals: Vec<usize> = parts.iter().map(|p| p.procs[i].needs[k]).collect();
                            out.procs[i].needs[k] = majority_usize(&vals);
                        }
                    }
                    SYM_LOSS => {
                        let vals: Vec<i64> = parts.iter().map(|p| p.procs[i].loss).collect();
                        out.procs[i].loss = majority_i64(&vals);
                    }
                    _ => {
                        // vmax — непрерывное поле: берём медиану, она же большинство при двух совпавших.
                        let mut vals: Vec<f64> = parts.iter().map(|p| p.procs[i].vmax).collect();
                        vals.sort_by(|a, b| a.partial_cmp(b).unwrap());
                        out.procs[i].vmax = vals[vals.len() / 2];
                    }
                }
            }
        }
        for j in 0..out.producers.len() {
            for k in 0..out.producers[j].len() {
                if rng.uniform() >= r_repair {
                    continue;
                }
                let vals: Vec<usize> = parts.iter().map(|p| p.producers[j][k].0).collect();
                out.producers[j][k].0 = majority_usize(&vals);
                let mult: Vec<i64> = parts.iter().map(|p| p.producers[j][k].1).collect();
                out.producers[j][k].1 = majority_i64(&mult);
            }
        }
        out
    }

    /// Рождение описания потомка: `copies` независимых копий, затем ремонт выбором между ними.
    ///
    /// Одна копия — один акт копирования со своей ценой; поэтому цена умножается на число копий,
    /// а не берётся один раз. Это делает ремонт описания **платным**, а не бесплатным качеством.
    pub fn reproduce(&self, mu: f64, copies: usize, r_repair: f64, rng: &mut Rng2) -> (Self, Vec<String>) {
        let mut parts = Vec::with_capacity(copies.max(1));
        let mut log = Vec::new();
        for _ in 0..copies.max(1) {
            let (g, l) = self.copy_with_errors(mu, rng);
            parts.push(g);
            log.extend(l);
        }
        let child = Self::repair_majority(&parts, r_repair, rng);
        (child, log)
    }
}

fn majority_i64(vals: &[i64]) -> i64 {
    let mut best = vals[0];
    let mut best_n = 0;
    for v in vals {
        let n = vals.iter().filter(|x| *x == v).count();
        if n > best_n {
            best_n = n;
            best = *v;
        }
    }
    best
}

fn majority_usize(vals: &[usize]) -> usize {
    let mut best = vals[0];
    let mut best_n = 0;
    for v in vals {
        let n = vals.iter().filter(|x| *x == v).count();
        if n > best_n {
            best_n = n;
            best = *v;
        }
    }
    best
}
