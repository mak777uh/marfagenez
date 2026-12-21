# ATLAS — карта целей, математики и того, что удалось понять

**Цикл сборки:** 1445 (максимум по строгим форматам записей журнала; дата сборки — в git-истории файла). **Агент:** `main`. **Статус:** справочный документ; ни одного
нового утверждения о мире он не вводит — он **собирает** уже записанное и даёт на каждое утверждение
адрес в репозитории, чтобы аудит шёл по ссылкам, а не по памяти.

Документ сгенерирован из данных репозитория (клеймы, формулы, Lean-модули, находки, очередь), поэтому
ссылки не расходятся с содержимым на момент сборки. Что именно проверять и чем — §10.

## 0. Как читать и что здесь есть

| раздел | о чём | куда смотреть для проверки |
|---|---|---|
| §1 | цель проекта и её 10 компонент | [`lab/goal-map.json`](../lab/goal-map.json), [`GOAL.md`](../GOAL.md) |
| §2 | как устроена работа: задача → prereg → прогон → находка → клейм | [`docs/agent/AGENT_STATE.md`](agent/AGENT_STATE.md), [`run.sh`](../run.sh) |
| §3 | формальные определения словаря | [`docs/LAWS.md`](LAWS.md), [`laws/Medium.lean`](../laws/Medium.lean) |
| §4 | каталог Lean-модулей с числом теорем | `laws/`, 157 файлов |
| §5 | формулы `F-001…F-0NN` с адресами объявлений | [`lab/lean-formula-links.json`](../lab/lean-formula-links.json), [`docs/ELEPHANT-LITERATURE.md`](ELEPHANT-LITERATURE.md) |
| §6 | клеймы `C-001…` — что утверждается и на чём стоит | [`kg/claims.jsonl`](../kg/claims.jsonl), [`docs/CLAIMS.md`](CLAIMS.md) |
| §7 | что измерено: индекс находок | `docs/`, все файлы `FINDING-*.md` — перечень ниже |
| §8 | сводка понятого по осям, с числами | §8 и ссылки внутри |
| §9 | что **не** заявлено | [`docs/NOT-CLAIMED.md`](NOT-CLAIMED.md) |
| §10 | открытые вопросы и как воспроизвести | [`docs/QUEUE.md`](QUEUE.md), [`PROTOCOL.md`](../PROTOCOL.md) |

Обозначения: `F-NNN` — формула/запись, `C-NNN` — клейм, `EXP-…` — прогон, `Q-NN` — вопрос очереди,
`NC-…` — названное «не заявлено», `L-NNN` — литературный якорь. Числа дерева — в [`docs/CLAIMS.md`](CLAIMS.md).

## 1. Цель проекта и её 10 компонент

Цель («слон») — собрать систему, которая **поддерживает себя из потока**, а не описывается формулами
снаружи: берёт вещество и энергию, платит за границу, чинит машинерию, наследует признак, помнит,
участвует в собственной среде, замыкается на себя и **улучшается** — с границей живости, выведенной,
а не назначенной. Разложение цели на компоненты лежит в [`lab/goal-map.json`](../lab/goal-map.json): у каждой
компоненты есть модуль движка, клеймы, прогоны, формальная опора и «следующий шаг».

| компонента | ось | модуль движка | клеймы | формальная опора |
|---|---|---|---|---|
| `stomach` | `self_maintenance` | [`core/src/organism.rs`](../core/src/organism.rs) | C-010, C-011, C-012 | [`laws/Medium/Capacity.lean`](../laws/Medium/Capacity.lean) |
| `skin` | `boundary` | [`core/src/closure_dyn.rs`](../core/src/closure_dyn.rs) | C-019, C-020, C-021, C-022, C-023, C-024, C-029 | [`laws/Medium/BoundaryPrice.lean`](../laws/Medium/BoundaryPrice.lean) |
| `repair2` | `repair_capacity` | [`core/src/compartment.rs`](../core/src/compartment.rs) | C-009, C-014, C-015, C-016, C-025 | [`laws/Medium/CompartmentDiscrete.lean`](../laws/Medium/CompartmentDiscrete.lean) |
| `production` | `production` | [`core/src/production.rs`](../core/src/production.rs) | C-017, C-018, C-022, C-023, C-024, C-026, C-029 | [`laws/Medium/MachineryThreshold.lean`](../laws/Medium/MachineryThreshold.lean) |
| `exchange` | `exchange` | [`core/src/exchange.rs`](../core/src/exchange.rs) | C-031, C-032, C-033, C-034 | [`laws/Medium/CostlyIntegrity.lean`](../laws/Medium/CostlyIntegrity.lean) |
| `heredity` | `heredity` | [`core/src/closure_division.rs`](../core/src/closure_division.rs) | C-027, C-028 | [`laws/Medium/DivisionArithmetic.lean`](../laws/Medium/DivisionArithmetic.lean) |
| `memory` | `history` | [`core/src/memory.rs`](../core/src/memory.rs) | C-030 | [`laws/Medium/WearDamper.lean`](../laws/Medium/WearDamper.lean) |
| `herd` | `participation` | [`core/src/shape_world.rs`](../core/src/shape_world.rs) | C-008, C-035 | [`laws/Medium/Participation.lean`](../laws/Medium/Participation.lean) |
| `closure` | `closure` | [`core/src/constraint_dynamics.rs`](../core/src/constraint_dynamics.rs) | C-036, C-037, C-038, C-044, C-045 | — |
| `improvement` | `improvement` | [`core/src/lineage.rs`](../core/src/lineage.rs) | C-039, C-046, C-047 | — |
| `reproduction` | `reproduction` | [`core/src/constraint_dynamics.rs`](../core/src/constraint_dynamics.rs) | C-057, C-058, C-059, C-060, C-061, C-062, C-063, C-064, C-065, C-066, C-067, C-068, C-069, C-070, C-071, C-072, C-073, C-074, C-075, C-076, C-077, C-078, C-079, C-080, C-081, C-082, C-083, C-084, C-085, C-086, C-087, C-088, C-089, C-090, C-091, C-092, C-093, C-094, C-095, C-096, C-097, C-098, C-099, C-100, C-101, C-102, C-103, C-104, C-105, C-106, C-107, C-108, C-109, C-110, C-111, C-112, C-113, C-114, C-115, C-116, C-117, C-118, C-119, C-120, C-121, C-122, C-123, C-124 | [`laws/Medium/Reproduction.lean`](../laws/Medium/Reproduction.lean) |
| `open_evolution` | `open_evolution` | [`core/src/genome.rs`](../core/src/genome.rs) | C-138, C-139, C-140, C-141, C-142, C-143, C-144 | — |

«Следующий шаг» по каждой компоненте — дословно из карты:

- **stomach**: закон поддержания живёт в организации, а не в поле: перенести границу income − maintenance ≥ dr·rc в production.rs
- **skin**: второй путь при r0 ВЫШЕ порога: ускоряют ли детали уже живую машинерию (ниже порога не спасают — C-029); затем формальный класс для C-029
- **repair2**: Q-22: второй класс инструмента для production (формальный или литературный) — без него маркер held-out не даёт уровня 3
- **production**: Q-21: внешний ремонт машинерии против порога — обходит ли подкормка катализ
- **exchange**: уровень 3 достигнут: цена доли, порог насыщения и граница полосы выведены. Дальше — held-out вне kappa = 0.5 (Q-34): сдвигается ли полоса вместе с полунасыщением потерь, или dr = I/w_need есть свойство модели при любом kappa
- **heredity**: другой TRIGGER: лестница делений и предсказание Δ при M* ≠ 80
- **memory**: польза демпфера для жизни мира (Q-29): импульсы разной частоты против одной и той же суммы — снижает ли демпфер смертность, а не только износ
- **herd**: уровень 3 достигнут: среда следующего шага задана составом стада и порог по составу выведен. Дальше — участие как изменение ПРАВИЛ, а не запаса: меняет ли стадо поведение особи (внутреннюю модель среды), а не только её доход
- **closure**: Q-46 (формальный класс улучшения: полоса w/(ρI) ≤ g ≤ 1 − m/I и порог вымирания) — уровень оси improvement 2 → 3; затем Q-57 (иммунная память ≠ канализация) и Q-58 (порог ошибок с починкой описания)
- **improvement**: Q-45 (растущее пространство признаков) и Q-58 (порог ошибок с починкой описания); остаток защиты — проба checks/canalization_edge.py ждёт объявленной модели lab/canalization-model.json
- **reproduction**: формальный класс оси open_evolution (лемма, Q-129) и конкурентное преимущество выросших типов; held-out на свежих seed'ах
- **open_evolution**: Q-137 закрыт partial (C-144, FINDING-2235): канал 1-го поколения подтверждён, каскада 2-го поколения нет, L4 не закрыт; следующие движущие — Q-132 (S3 проприоцепция, PREREG-PROPRIO-001 skel) + Q-134 шаг 2 (DECLARE) + Q-191 (MATH-PILOT-01: read-only ресурсные потоки A/G/Gn/Gf по MATH-CONTOUR-001); следующий ранг — Q-139 (S2F), Q-190 (Lean resource margin после Q-149), Q-192/Q-193; per-process видимость defect (N6 ledger_openness)

## 2. Как устроена работа (и почему этому можно верить)

1. **Задача** ставится в языке лаборатории ([`lab/schemas/v1/task.schema.json`](../lab/schemas/v1/task.schema.json)): `formalize`,
   `experiment`, `knowledge`, `code-probe`; поле состояния — `formalized`/`derived`/`measured`.
2. **Предсказание замораживается до прогона** — файл `docs/prereg/PREREG-*.md` с числами и
   контролами `fires`/`silent`/`specific`/`sham`. Примеры: [`docs/prereg/PREREG-CORE-SHARE.md`](prereg/PREREG-CORE-SHARE.md),
   [`docs/prereg/PREREG-CANALIZATION-EDGE.md`](prereg/PREREG-CANALIZATION-EDGE.md), [`docs/prereg/PREREG-LINEAGE-BAND.md`](prereg/PREREG-LINEAGE-BAND.md).
3. **Прогон** — cargo-тест или python-прибор; вердикт по каждому предсказанию пишется поимённо,
   включая **опровергнутые** (см. §7: их десятки, и это норма работы, а не сбой).
4. **Находка** — `docs/FINDING-NNNN.md` с обязательной строкой «Предикат» (что должно было упасть) и
   разделом «чего это НЕ доказывает».
5. **Клейм** — `kg/claims.jsonl`: утверждение + `epistemic` + свидетельства с дословными цитатами,
   `quote_line` и `sha256`. Опора проверяется машинно: [`checks/kg_claim_coverage.py`](../checks/kg_claim_coverage.py).
6. **Формальная опора** — Lean-модуль (`laws/**`) и/или запись формулы (`docs/FORMULA-*.md` +
   [`lab/lean-formula-links.json`](../lab/lean-formula-links.json) со статусом `main_accepted`).
7. **Гейт** — `bash run.sh all`: 13 разделов, 200+ приборов, «ВСЁ ЗЕЛЁНОЕ» означает, что числа в
   документах, квитанции правок, аксиомы, ссылки, граф и эмбеддинги сходятся с деревом.

Правила, которые дороже всего стоили и потому записаны: [`docs/agent/AGENT_STATE.md`](agent/AGENT_STATE.md) §1
(память хоста, «один клон», `wsl` и коды возврата), [`PROTOCOL.md`](../PROTOCOL.md) (что обязан делать прибор),
   [`docs/NOT-CLAIMED.md`](NOT-CLAIMED.md) (что нельзя заявлять даже после успешного прогона).

## 3. Формальные определения словаря

Определения — не метафоры: каждое объявлено в Lean и снабжено теоремой-свойством. Полный список —
[`docs/LAWS.md`](LAWS.md); корневой файл сборки — [`laws/Medium.lean`](../laws/Medium.lean).

| слово | формальное ядро | файл |
|---|---|---|
| замыкание (RAF) | `IsRAFStrong`: F-generated + RA | [`laws/Medium/RAFSets.lean`](../laws/Medium/RAFSets.lean) |
| организация (COT) | `Closed ∧ SelfMaintaining` | [`laws/Medium/Organization.lean`](../laws/Medium/Organization.lean) |
| жизнь/живость | неравенство жизни `income − maintenance ≥ damage·repair` | [`laws/Medium/Capacity.lean`](../laws/Medium/Capacity.lean) |
| полоса выживания линии | `[w/(ρI), 1 − m/I]`, непуста ⟺ `w ≤ ρ(I − m)` | [`laws/Medium/LineageBand.lean`](../laws/Medium/LineageBand.lean) |
| память негативных контролей | монотонное множество + долг | [`laws/Medium/ImmuneMemory.lean`](../laws/Medium/ImmuneMemory.lean) |
| потолок наследственности | `μ·L ≤ r`, самоописание `r/(μ+κ)` | [`laws/Medium/HeredityCeiling.lean`](../laws/Medium/HeredityCeiling.lean) |
| алгебра генома | `seed | addProcess | addConstraint | duplicate | merge` | [`laws/Medium/GenomeAlgebra.lean`](../laws/Medium/GenomeAlgebra.lean) |
| устойчивость ядра живости | `ViabilityKernel` | [`laws/Medium/ViabilityKernel.lean`](../laws/Medium/ViabilityKernel.lean) |
| метаболический мир | учёт: вещество/энергия/машинерия/износ/починка | [`laws/Medium/MetabolicWorld.lean`](../laws/Medium/MetabolicWorld.lean) |
| цена проверки | бюджет `maint + κδ + γc ≤ v·p` | [`laws/Medium/VerificationPrice.lean`](../laws/Medium/VerificationPrice.lean) |

## 4. Каталог Lean: модулей — 160, теорем — 1123

Аксиомы всех теорем под `#print axioms` ⊆ `{propext, Classical.choice, Quot.sound}` — проверяет
[`checks/lean_axioms.py`](../checks/lean_axioms.py); `sorry` — 0, проверяет [`checks/sorry_code.py`](../checks/sorry_code.py) (в гейте: раздел `lean`).

| модуль | теорем | о чём |
|---|---|---|
| [`laws/Medium/AdderNoise.lean`](../laws/Medium/AdderNoise.lean) | 4 | — |
| [`laws/Medium/Aliveness.lean`](../laws/Medium/Aliveness.lean) | 4 | Aliveness: предикат живости не имеет права судить производную величину |
| [`laws/Medium/BirthDeath.lean`](../laws/Medium/BirthDeath.lean) | 19 | Цепь рождения–смерти `F-013`: стационарное распределение и CDF-медиана |
| [`laws/Medium/BmSimplicity.lean`](../laws/Medium/BmSimplicity.lean) | 7 | — |
| [`laws/Medium/BmSpectral.lean`](../laws/Medium/BmSpectral.lean) | 10 | — |
| [`laws/Medium/BmSpectrum.lean`](../laws/Medium/BmSpectrum.lean) | 10 | — |
| [`laws/Medium/BodySize.lean`](../laws/Medium/BodySize.lean) | 4 | — |
| [`laws/Medium/BodySizeAlgebra.lean`](../laws/Medium/BodySizeAlgebra.lean) | 8 | Алгебра закона размера тела: чего не было в `BodySize.lean` |
| [`laws/Medium/Boundary.lean`](../laws/Medium/Boundary.lean) | 3 | — |
| [`laws/Medium/BoundaryAlgebra.lean`](../laws/Medium/BoundaryAlgebra.lean) | 7 | Алгебра закона границы: то, чего не было в `Boundary.lean` |
| [`laws/Medium/BoundaryPrice.lean`](../laws/Medium/BoundaryPrice.lean) | 4 | Цена границы: инвариант стационарности и его сторона |
| [`laws/Medium/Bounded.lean`](../laws/Medium/Bounded.lean) | 2 | — |
| [`laws/Medium/Bridge.lean`](../laws/Medium/Bridge.lean) | 3 | — |
| [`laws/Medium/Bridge2.lean`](../laws/Medium/Bridge2.lean) | 4 | — |
| [`laws/Medium/Budget.lean`](../laws/Medium/Budget.lean) | 5 | — |
| [`laws/Medium/CapScale.lean`](../laws/Medium/CapScale.lean) | 11 | — |
| [`laws/Medium/Capacity.lean`](../laws/Medium/Capacity.lean) | 51 | Carrying capacity: how many organisms a cell can hold |
| [`laws/Medium/CapacityLaw.lean`](../laws/Medium/CapacityLaw.lean) | 10 | — |
| [`laws/Medium/CascadeCeiling.lean`](../laws/Medium/CascadeCeiling.lean) | 3 | Потолок каскада: R₀ ≤ k−1 и depth ≤ k при ЛЮБОМ распределении шаблона |
| [`laws/Medium/ChannelExponents.lean`](../laws/Medium/ChannelExponents.lean) | 4 | — |
| [`laws/Medium/ChaoBranch.lean`](../laws/Medium/ChaoBranch.lean) | 1 | — |
| [`laws/Medium/ChaoLine.lean`](../laws/Medium/ChaoLine.lean) | 5 | — |
| [`laws/Medium/Child.lean`](../laws/Medium/Child.lean) | 4 | — |
| [`laws/Medium/Choice.lean`](../laws/Medium/Choice.lean) | 0 | — |
| [`laws/Medium/Circle.lean`](../laws/Medium/Circle.lean) | 4 | — |
| [`laws/Medium/ClosureFixedPoint.lean`](../laws/Medium/ClosureFixedPoint.lean) | 14 | ClosureFixedPoint: замыкание как неподвижная точка — выведено из шага CCN |
| [`laws/Medium/ClosureGraph.lean`](../laws/Medium/ClosureGraph.lean) | 3 | Замыкание как свойство графа: условие степеней НЕ достаточно |
| [`laws/Medium/ClosureTwoLevel.lean`](../laws/Medium/ClosureTwoLevel.lean) | 5 | Итерации «катализатор уже есть» не заменяют второй уровень |
| [`laws/Medium/CompartmentDiscrete.lean`](../laws/Medium/CompartmentDiscrete.lean) | 9 | Discrete compartment contract |
| [`laws/Medium/Compression.lean`](../laws/Medium/Compression.lean) | 3 | — |
| [`laws/Medium/Convergence.lean`](../laws/Medium/Convergence.lean) | 7 | The field: convergence to equilibrium |
| [`laws/Medium/Corrected.lean`](../laws/Medium/Corrected.lean) | 4 | — |
| [`laws/Medium/CostSplit.lean`](../laws/Medium/CostSplit.lean) | 6 | Цена роста против цены удержания: размерностное различение |
| [`laws/Medium/CostlyIntegrity.lean`](../laws/Medium/CostlyIntegrity.lean) | 5 | Цена доли и граница полосы: формальная сторона обмена |
| [`laws/Medium/Crowding.lean`](../laws/Medium/Crowding.lean) | 8 | The crowding law: how many organisms survive on one cell |
| [`laws/Medium/CumulativeHazard.lean`](../laws/Medium/CumulativeHazard.lean) | 10 | Накопленный риск и моменты времени жизни (F-001) |
| [`laws/Medium/Cwlin.lean`](../laws/Medium/Cwlin.lean) | 6 | Замыкание как LP: строгий сертификат исключает самоподдержание |
| [`laws/Medium/CycleBoundary.lean`](../laws/Medium/CycleBoundary.lean) | 10 | Спектральная граница поддержания: `Π a = Π d`, а не знак определителя |
| [`laws/Medium/DamagePlateau.lean`](../laws/Medium/DamagePlateau.lean) | 13 | — |
| [`laws/Medium/DamageRoot.lean`](../laws/Medium/DamageRoot.lean) | 3 | — |
| [`laws/Medium/DeathLaw.lean`](../laws/Medium/DeathLaw.lean) | 13 | — |
| [`laws/Medium/Density.lean`](../laws/Medium/Density.lean) | 3 | — |
| [`laws/Medium/DensityAlgebra.lean`](../laws/Medium/DensityAlgebra.lean) | 8 | Алгебра закона плотности: предел, монотонность, аддитивность |
| [`laws/Medium/DepNoSelfLoop.lean`](../laws/Medium/DepNoSelfLoop.lean) | 5 | Условие зависимостей БЕЗ ПЕТЕЛЬ: что именно оно проверяет |
| [`laws/Medium/Dimension.lean`](../laws/Medium/Dimension.lean) | 5 | — |
| [`laws/Medium/Dissolution.lean`](../laws/Medium/Dissolution.lean) | 7 | Растворение границы: условие удержания и асимметрия восстановления |
| [`laws/Medium/DivisionArithmetic.lean`](../laws/Medium/DivisionArithmetic.lean) | 3 | Арифметика деления: пара держит массу родителя, доля заполнения наследуется |
| [`laws/Medium/Dq7Chain.lean`](../laws/Medium/Dq7Chain.lean) | 16 | Dq7Chain — цепочка DQ7I→N в Lean: ширина гонки, мониторинг, показатель хвоста |
| [`laws/Medium/Dq7ChainPeclet.lean`](../laws/Medium/Dq7ChainPeclet.lean) | 7 | Dq7ChainPeclet — цель независимого движка D-Q7 и правило исключения `NOT-MEASURED` |
| [`laws/Medium/Dq7ChainSpectral.lean`](../laws/Medium/Dq7ChainSpectral.lean) | 20 | Dq7ChainSpectral — спектральная цепочка D-Q7 одним утверждением |
| [`laws/Medium/DriftAtlas.lean`](../laws/Medium/DriftAtlas.lean) | 9 | — |
| [`laws/Medium/DriftInvariant.lean`](../laws/Medium/DriftInvariant.lean) | 5 | — |
| [`laws/Medium/DriftKernel.lean`](../laws/Medium/DriftKernel.lean) | 20 | — |
| [`laws/Medium/DriftRace.lean`](../laws/Medium/DriftRace.lean) | 21 | DriftRace — диффузионная гонка дрейфа (D-Q7i) |
| [`laws/Medium/Duality.lean`](../laws/Medium/Duality.lean) | 5 | Двойственность LP: инвариант относится к СОСТОЯНИЮ, а не к потокам |
| [`laws/Medium/EdgeWidth.lean`](../laws/Medium/EdgeWidth.lean) | 7 | Ширина края выживания: координаты и модели измерений D-Q7f/g/h |
| [`laws/Medium/Effort.lean`](../laws/Medium/Effort.lean) | 0 | — |
| [`laws/Medium/EigenThreshold.lean`](../laws/Medium/EigenThreshold.lean) | 4 | Порог ошибок Эйгена: точная граница и малошумная форма |
| [`laws/Medium/ExtremeScale.lean`](../laws/Medium/ExtremeScale.lean) | 2 | — |
| [`laws/Medium/Feed.lean`](../laws/Medium/Feed.lean) | 8 | The other order of operations: regrow, then take |
| [`laws/Medium/Feedback.lean`](../laws/Medium/Feedback.lean) | 3 | — |
| [`laws/Medium/Field.lean`](../laws/Medium/Field.lean) | 10 | The field: how taking from a cell changes it |
| [`laws/Medium/Filling.lean`](../laws/Medium/Filling.lean) | 3 | — |
| [`laws/Medium/FoldPeriodic.lean`](../laws/Medium/FoldPeriodic.lean) | 3 | `%` on `ℝ` is zero — and the fold as it was written does nothing |
| [`laws/Medium/FormEconomy.lean`](../laws/Medium/FormEconomy.lean) | 6 | Порог платёжеспособности формы (F-004) |
| [`laws/Medium/GammaAnchor.lean`](../laws/Medium/GammaAnchor.lean) | 14 | — |
| [`laws/Medium/GenomeAlgebra.lean`](../laws/Medium/GenomeAlgebra.lean) | 14 | GenomeAlgebra: конструктивный геном — алгебра описаний, а не сдвиг числа |
| [`laws/Medium/GenomeClosure.lean`](../laws/Medium/GenomeClosure.lean) | 9 | GenomeClosure: переписывание генома сохраняет организацию (`T-EM1`) |
| [`laws/Medium/Gompertz.lean`](../laws/Medium/Gompertz.lean) | 6 | Гомпертц и Макегам: время удвоения опасности и постоянная разность |
| [`laws/Medium/GrainBetHedging.lean`](../laws/Medium/GrainBetHedging.lean) | 9 | Зерно среды задаёт тип bet-hedging: структурное различие |
| [`laws/Medium/Growing.lean`](../laws/Medium/Growing.lean) | 3 | — |
| [`laws/Medium/Growth.lean`](../laws/Medium/Growth.lean) | 5 | — |
| [`laws/Medium/HeredityCeiling.lean`](../laws/Medium/HeredityCeiling.lean) | 13 | HeredityCeiling: починка описания поднимает потолок сложности, самоописание — опускает |
| [`laws/Medium/ITIDecomp.lean`](../laws/Medium/ITIDecomp.lean) | 5 | ITI-разложение: условная информация не аддитивна |
| [`laws/Medium/ImmuneMemory.lean`](../laws/Medium/ImmuneMemory.lean) | 8 | ImmuneMemory: память негативных контролей монотонна, а робастность не равна безопасности |
| [`laws/Medium/InfoBoundary.lean`](../laws/Medium/InfoBoundary.lean) | 4 | Граница удержания информации: точное решение и занижённая классика |
| [`laws/Medium/Insurance.lean`](../laws/Medium/Insurance.lean) | 10 | Цена страховки `F-016`: вогнутость `log` и знак премии |
| [`laws/Medium/Invasion.lean`](../laws/Medium/Invasion.lean) | 4 | Invasion: порог вторжения из участия — и поправка коэффициента `σ` |
| [`laws/Medium/KappaRule.lean`](../laws/Medium/KappaRule.lean) | 6 | Правило κ: распределение энергии и предел при PAL → 1 |
| [`laws/Medium/KappaThreshold.lean`](../laws/Medium/KappaThreshold.lean) | 9 | — |
| [`laws/Medium/Learning.lean`](../laws/Medium/Learning.lean) | 1 | — |
| [`laws/Medium/Learning2.lean`](../laws/Medium/Learning2.lean) | 3 | — |
| [`laws/Medium/LineageBand.lean`](../laws/Medium/LineageBand.lean) | 10 | LineageBand: полоса выживания наследуемого признака — алгебра, не подбор |
| [`laws/Medium/LivingDescription.lean`](../laws/Medium/LivingDescription.lean) | 8 | LivingDescription: свидетель существования — сеть, где `Organization` и `SelfReferential` держатся вместе |
| [`laws/Medium/MachineryThreshold.lean`](../laws/Medium/MachineryThreshold.lean) | 3 | Порог восстановления машинерии: замкнутая форма и её условие |
| [`laws/Medium/MassBalance.lean`](../laws/Medium/MassBalance.lean) | 10 | MassBalance: основа не берётся из ничего — и у жизни есть порог по пище |
| [`laws/Medium/Matched.lean`](../laws/Medium/Matched.lean) | 3 | — |
| [`laws/Medium/Matter.lean`](../laws/Medium/Matter.lean) | 4 | — |
| [`laws/Medium/MetabolicWorld.lean`](../laws/Medium/MetabolicWorld.lean) | 10 | MetabolicWorld: учёт как экземпляр, событийное время, оракул вне границы |
| [`laws/Medium/MomentsLaw.lean`](../laws/Medium/MomentsLaw.lean) | 3 | — |
| [`laws/Medium/MonitorGap.lean`](../laws/Medium/MonitorGap.lean) | 15 | MonitorGap — мониторинг против формы (D-Q7k) |
| [`laws/Medium/Noise.lean`](../laws/Medium/Noise.lean) | 4 | — |
| [`laws/Medium/Novelty.lean`](../laws/Medium/Novelty.lean) | 3 | — |
| [`laws/Medium/NoveltyEntropy.lean`](../laws/Medium/NoveltyEntropy.lean) | 3 | — |
| [`laws/Medium/Organization.lean`](../laws/Medium/Organization.lean) | 47 | Организация как предикат: `Closed ∧ SelfMaintaining` (chemical organization theory) |
| [`laws/Medium/OrganizationBridge.lean`](../laws/Medium/OrganizationBridge.lean) | 8 | Мост «организация ≠ жизнь»: замкнутость и самоподдержание не покупают шаг |
| [`laws/Medium/Others.lean`](../laws/Medium/Others.lean) | 2 | — |
| [`laws/Medium/Participation.lean`](../laws/Medium/Participation.lean) | 4 | Участие: стадо задаёт условие следующего шага |
| [`laws/Medium/Period.lean`](../laws/Medium/Period.lean) | 4 | — |
| [`laws/Medium/PeriodAlgebra.lean`](../laws/Medium/PeriodAlgebra.lean) | 9 | Алгебра закона периода: чего не было в `Period.lean` |
| [`laws/Medium/PriceIdentity.lean`](../laws/Medium/PriceIdentity.lean) | 4 | — |
| [`laws/Medium/Probability.lean`](../laws/Medium/Probability.lean) | 3 | — |
| [`laws/Medium/Project.lean`](../laws/Medium/Project.lean) | 4 | — |
| [`laws/Medium/RAFSets.lean`](../laws/Medium/RAFSets.lean) | 43 | RAF-множества: замыкание из пищи и монотонность |
| [`laws/Medium/Radial.lean`](../laws/Medium/Radial.lean) | 3 | — |
| [`laws/Medium/Regimes.lean`](../laws/Medium/Regimes.lean) | 3 | — |
| [`laws/Medium/RepairAbsorbing.lean`](../laws/Medium/RepairAbsorbing.lean) | 6 | Замыкание ремонта: внутреннее восстановление необратимо, внешнее rescue — нет |
| [`laws/Medium/RepairCapacity.lean`](../laws/Medium/RepairCapacity.lean) | 5 | — |
| [`laws/Medium/RepairEconomy.lean`](../laws/Medium/RepairEconomy.lean) | 6 | RepairEconomy: починка описания платится проверенным извлечением (`Q-50` × `T-EM3`) |
| [`laws/Medium/RepairRecords.lean`](../laws/Medium/RepairRecords.lean) | 4 | — |
| [`laws/Medium/Reproduction.lean`](../laws/Medium/Reproduction.lean) | 11 | Reproduction: цена наследования и поглощающая пустая машинерия |
| [`laws/Medium/Responding.lean`](../laws/Medium/Responding.lean) | 3 | — |
| [`laws/Medium/Reweight.lean`](../laws/Medium/Reweight.lean) | 4 | — |
| [`laws/Medium/Rotation.lean`](../laws/Medium/Rotation.lean) | 4 | — |
| [`laws/Medium/SafePressure.lean`](../laws/Medium/SafePressure.lean) | 8 | — |
| [`laws/Medium/SaturationInvisibility.lean`](../laws/Medium/SaturationInvisibility.lean) | 11 | SaturationInvisibility: ребро видно только в дефиците |
| [`laws/Medium/SecondQuantity.lean`](../laws/Medium/SecondQuantity.lean) | 1 | — |
| [`laws/Medium/Selection2.lean`](../laws/Medium/Selection2.lean) | 3 | — |
| [`laws/Medium/SelfDescriptionFixedPoint.lean`](../laws/Medium/SelfDescriptionFixedPoint.lean) | 5 | SelfDescriptionFixedPoint: самоописание как одна формулировка, а не четыре соседних модуля |
| [`laws/Medium/SelfReference.lean`](../laws/Medium/SelfReference.lean) | 11 | SelfReference: описание как ограничение внутри сети, которую оно кодирует (`T-EM3`) |
| [`laws/Medium/Settled.lean`](../laws/Medium/Settled.lean) | 6 | The settled level of a cell |
| [`laws/Medium/Shape.lean`](../laws/Medium/Shape.lean) | 4 | — |
| [`laws/Medium/SharedPool.lean`](../laws/Medium/SharedPool.lean) | 11 | SharedPool: один пул — одна цена (дележ субстрата, энергии и ёмкости в одном шаге) |
| [`laws/Medium/ShockShape.lean`](../laws/Medium/ShockShape.lean) | 24 | ShockShape — форма закона удара в режиме вымирания (D-Q7j) |
| [`laws/Medium/SizerAdder.lean`](../laws/Medium/SizerAdder.lean) | 7 | — |
| [`laws/Medium/Stationary.lean`](../laws/Medium/Stationary.lean) | 4 | — |
| [`laws/Medium/StrengthenedIdentities.lean`](../laws/Medium/StrengthenedIdentities.lean) | 5 | — |
| [`laws/Medium/Structure.lean`](../laws/Medium/Structure.lean) | 3 | — |
| [`laws/Medium/Support.lean`](../laws/Medium/Support.lean) | 4 | — |
| [`laws/Medium/SurvivalKernel.lean`](../laws/Medium/SurvivalKernel.lean) | 8 | Ядро выживания `F-024`: оператор шага, убывание цепочки, инвариантность предела |
| [`laws/Medium/Symmetry.lean`](../laws/Medium/Symmetry.lean) | 1 | — |
| [`laws/Medium/TailCapComposition.lean`](../laws/Medium/TailCapComposition.lean) | 9 | — |
| [`laws/Medium/TailLaw.lean`](../laws/Medium/TailLaw.lean) | 12 | — |
| [`laws/Medium/Teaching.lean`](../laws/Medium/Teaching.lean) | 1 | — |
| [`laws/Medium/Threshold.lean`](../laws/Medium/Threshold.lean) | 3 | — |
| [`laws/Medium/Threshold3.lean`](../laws/Medium/Threshold3.lean) | 2 | — |
| [`laws/Medium/ThresholdAlgebra.lean`](../laws/Medium/ThresholdAlgebra.lean) | 7 | Алгебра закона порога: связь порога с выживанием |
| [`laws/Medium/Timescale.lean`](../laws/Medium/Timescale.lean) | 4 | — |
| [`laws/Medium/TwoAxes.lean`](../laws/Medium/TwoAxes.lean) | 4 | — |
| [`laws/Medium/TwoD.lean`](../laws/Medium/TwoD.lean) | 3 | — |
| [`laws/Medium/TwoDeaths.lean`](../laws/Medium/TwoDeaths.lean) | 3 | — |
| [`laws/Medium/VerificationPrice.lean`](../laws/Medium/VerificationPrice.lean) | 9 | VerificationPrice: цена проверки — сколько проверок за такт организм может себе позволить (`Q-59`) |
| [`laws/Medium/Viability.lean`](../laws/Medium/Viability.lean) | 16 | Окна, горизонты и пороги жизнеспособности: законы D-Q7..D-Q14 |
| [`laws/Medium/ViabilityGraph.lean`](../laws/Medium/ViabilityGraph.lean) | 5 | Внутреннее ограничение выживания из графа процессов |
| [`laws/Medium/ViabilityKernel.lean`](../laws/Medium/ViabilityKernel.lean) | 6 | Ядро жизнеспособности: направление включений и пример, где K ≠ Viab(K) |
| [`laws/Medium/Walls.lean`](../laws/Medium/Walls.lean) | 3 | — |
| [`laws/Medium/WearDamper.lean`](../laws/Medium/WearDamper.lean) | 5 | Демпфер износа: границы множителя памяти |
| [`laws/Medium/WideFormsThree.lean`](../laws/Medium/WideFormsThree.lean) | 7 | — |
| [`laws/Medium/WideFormsTwo.lean`](../laws/Medium/WideFormsTwo.lean) | 7 | — |
| [`laws/Medium/WitnessFlux.lean`](../laws/Medium/WitnessFlux.lean) | 4 | Свидетель потока из доказательства §3: арифметика проверена в Lean |
| [`laws/Legacy/Convergence2.lean`](../laws/Legacy/Convergence2.lean) | 3 | — |
| [`laws/Legacy/Equiv.lean`](../laws/Legacy/Equiv.lean) | 2 | Эквивалентность: `FFI.saturation` и `Saturation.spread` |
| [`laws/Legacy/FFI.lean`](../laws/Legacy/FFI.lean) | 0 | FFI: законы, вызываемые из Rust |
| [`laws/Legacy/InsuranceBounds.lean`](../laws/Legacy/InsuranceBounds.lean) | 4 | — |
| [`laws/Legacy/Race.lean`](../laws/Legacy/Race.lean) | 4 | Закон гонки |
| [`laws/Legacy/Reaction.lean`](../laws/Legacy/Reaction.lean) | 5 | Закон реакции |
| [`laws/Legacy/SaddleNode.lean`](../laws/Legacy/SaddleNode.lean) | 4 | Нормальная форма saddle-node: `ẋ = r + x²` |
| [`laws/Legacy/Saturation.lean`](../laws/Legacy/Saturation.lean) | 6 | Закон насыщения — с оговоркой |
| [`laws/Legacy/Tilt.lean`](../laws/Legacy/Tilt.lean) | 3 | Закон наклона |
| [`laws/Legacy/Time.lean`](../laws/Legacy/Time.lean) | 4 | Закон времени |

## 5. Формулы (`F-NNN`) и их адреса в Lean

Формула — это запись связи между величинами: что от чего зависит и при каких условиях. Реестр связей
«формула ↔ декларация Lean» — [`lab/lean-formula-links.json`](../lab/lean-formula-links.json) (проверяется [`checks/lean_link_review.py`](../checks/lean_link_review.py)),
единицы величин — [`kg/migrate.py`](../kg/migrate.py) (`UNITS`), «чем проверено» — `CHECKED` там же.

| формула | запись | адрес объявления |
|---|---|---|
| `F-001` | Кумулятивная опасность и жизнь | `Medium.survival_pos` ([`laws/Medium/CumulativeHazard.lean`](../laws/Medium/CumulativeHazard.lean)) |
| `F-001` | Кумулятивная опасность и жизнь | `Medium.survival_le_one` ([`laws/Medium/CumulativeHazard.lean`](../laws/Medium/CumulativeHazard.lean)) |
| `F-001` | Кумулятивная опасность и жизнь | `Medium.cumHazard_mono` ([`laws/Medium/CumulativeHazard.lean`](../laws/Medium/CumulativeHazard.lean)) |
| `F-001` | Кумулятивная опасность и жизнь | `Medium.survival_antitone` ([`laws/Medium/CumulativeHazard.lean`](../laws/Medium/CumulativeHazard.lean)) |
| `F-001` | Кумулятивная опасность и жизнь | `Medium.hazard_one_time` ([`laws/Medium/CumulativeHazard.lean`](../laws/Medium/CumulativeHazard.lean)) |
| `F-001` | Кумулятивная опасность и жизнь | `Medium.survival_at_hazard_one` ([`laws/Medium/CumulativeHazard.lean`](../laws/Medium/CumulativeHazard.lean)) |
| `F-001` | Кумулятивная опасность и жизнь | `Medium.median_time` ([`laws/Medium/CumulativeHazard.lean`](../laws/Medium/CumulativeHazard.lean)) |
| `F-001` | Кумулятивная опасность и жизнь | `Medium.mean_lifetime` ([`laws/Medium/CumulativeHazard.lean`](../laws/Medium/CumulativeHazard.lean)) |
| `F-001` | Кумулятивная опасность и жизнь | `Medium.hazard_one_time_eq_mean` ([`laws/Medium/CumulativeHazard.lean`](../laws/Medium/CumulativeHazard.lean)) |
| `F-001` | Кумулятивная опасность и жизнь | `Medium.median_lt_hazard_one` ([`laws/Medium/CumulativeHazard.lean`](../laws/Medium/CumulativeHazard.lean)) |
| `F-002` | Порог доли удержания | [`docs/FORMULA-ROUND2-F-002.md`](FORMULA-ROUND2-F-002.md) |
| `F-003` | Самоограничение повреждения (корневой закон) | — |
| `F-004` | Цена поддержания и замыкание | `Medium.form_quadratic_factor` ([`laws/Medium/FormEconomy.lean`](../laws/Medium/FormEconomy.lean)) |
| `F-004` | Цена поддержания и замыкание | `Medium.formThreshold_pos` ([`laws/Medium/FormEconomy.lean`](../laws/Medium/FormEconomy.lean)) |
| `F-004` | Цена поддержания и замыкание | `Medium.formThreshold_root` ([`laws/Medium/FormEconomy.lean`](../laws/Medium/FormEconomy.lean)) |
| `F-004` | Цена поддержания и замыкание | `Medium.formAlive_iff_threshold` ([`laws/Medium/FormEconomy.lean`](../laws/Medium/FormEconomy.lean)) |
| `F-004` | Цена поддержания и замыкание | `Medium.formAlive_of_threshold_le` ([`laws/Medium/FormEconomy.lean`](../laws/Medium/FormEconomy.lean)) |
| `F-004` | Цена поддержания и замыкание | `Medium.not_formAlive_of_lt_threshold` ([`laws/Medium/FormEconomy.lean`](../laws/Medium/FormEconomy.lean)) |
| `F-005` | Доля ресурса в поддержание (правило κ) | `Medium.kappa_split_complete` ([`laws/Medium/KappaRule.lean`](../laws/Medium/KappaRule.lean)) |
| `F-005` | Доля ресурса в поддержание (правило κ) | `Medium.kappa_at_one` ([`laws/Medium/KappaRule.lean`](../laws/Medium/KappaRule.lean)) |
| `F-005` | Доля ресурса в поддержание (правило κ) | `Medium.remainder_at_one_is_zero` ([`laws/Medium/KappaRule.lean`](../laws/Medium/KappaRule.lean)) |
| `F-005` | Доля ресурса в поддержание (правило κ) | `Medium.kappa_between_zero_and_one` ([`laws/Medium/KappaRule.lean`](../laws/Medium/KappaRule.lean)) |
| `F-005` | Доля ресурса в поддержание (правило κ) | `Medium.remainder_positive_of_active` ([`laws/Medium/KappaRule.lean`](../laws/Medium/KappaRule.lean)) |
| `F-006` | Складка Chao и её универсальный масштаб | [`docs/FORMULA-ROUND2-F-006.md`](FORMULA-ROUND2-F-006.md) |
| `F-007` | Порог ошибок | `Medium.info_boundary_log` ([`laws/Medium/InfoBoundary.lean`](../laws/Medium/InfoBoundary.lean)) |
| `F-007` | Порог ошибок | `Medium.info_boundary_positive_iff` ([`laws/Medium/InfoBoundary.lean`](../laws/Medium/InfoBoundary.lean)) |
| `F-007` | Порог ошибок | `Medium.exact_boundary_less_than_classic` ([`laws/Medium/InfoBoundary.lean`](../laws/Medium/InfoBoundary.lean)) |
| `F-008` | Viability kernel | [`docs/FORMULA-ROUND2-F-008.md`](FORMULA-ROUND2-F-008.md) |
| `F-009` | Замыкание ограничений (структурное) | `Medium.selfloop_fails_strong` ([`laws/Medium/DepNoSelfLoop.lean`](../laws/Medium/DepNoSelfLoop.lean)) |
| `F-009` | Замыкание ограничений (структурное) | `Medium.selfloop_passes_weak_but_not_strong` ([`laws/Medium/DepNoSelfLoop.lean`](../laws/Medium/DepNoSelfLoop.lean)) |
| `F-009` | Замыкание ограничений (структурное) | `Medium.strong_implies_weak` ([`laws/Medium/DepNoSelfLoop.lean`](../laws/Medium/DepNoSelfLoop.lean)) |
| `F-009` | Замыкание ограничений (структурное) | `Medium.two_loops_no_selfloops` ([`laws/Medium/DepNoSelfLoop.lean`](../laws/Medium/DepNoSelfLoop.lean)) |
| `F-010` | RAF | `Medium.closure_includes_food` ([`laws/Medium/RAFSets.lean`](../laws/Medium/RAFSets.lean)) |
| `F-010` | RAF | `Medium.IsRAFStrong` ([`laws/Medium/RAFSets.lean`](../laws/Medium/RAFSets.lean)) |
| `F-011` | Ниша и её изменение | [`docs/FORMULA-ROUND2-F-011.md`](FORMULA-ROUND2-F-011.md) |
| `F-012` | Многоуровневый отбор (Прайс) | `Medium.price_identity_unnormalised` ([`laws/Medium/PriceIdentity.lean`](../laws/Medium/PriceIdentity.lean)) |
| `F-012` | Многоуровневый отбор (Прайс) | `Medium.selection_identity` ([`laws/Medium/PriceIdentity.lean`](../laws/Medium/PriceIdentity.lean)) |
| `F-012` | Многоуровневый отбор (Прайс) | `Medium.transmission_identity` ([`laws/Medium/PriceIdentity.lean`](../laws/Medium/PriceIdentity.lean)) |
| `F-013` | Цепь рождения–смерти и «честная вероятность» как медиана | `Medium.geom_partial_sum` ([`laws/Medium/BirthDeath.lean`](../laws/Medium/BirthDeath.lean)) |
| `F-013` | Цепь рождения–смерти и «честная вероятность» как медиана | `Medium.geom_median_threshold` ([`laws/Medium/BirthDeath.lean`](../laws/Medium/BirthDeath.lean)) |
| `F-013` | Цепь рождения–смерти и «честная вероятность» как медиана | `Medium.geom_median_rho` ([`laws/Medium/BirthDeath.lean`](../laws/Medium/BirthDeath.lean)) |
| `F-013` | Цепь рождения–смерти и «честная вероятность» как медиана | `Medium.geom_median_width_le_one` ([`laws/Medium/BirthDeath.lean`](../laws/Medium/BirthDeath.lean)) |
| `F-013` | Цепь рождения–смерти и «честная вероятность» как медиана | `Medium.geom_median_from_rho_boundary` ([`laws/Medium/BirthDeath.lean`](../laws/Medium/BirthDeath.lean)) |
| `F-013` | Цепь рождения–смерти и «честная вероятность» как медиана | `Medium.geom_median_rho_boundary` ([`laws/Medium/BirthDeath.lean`](../laws/Medium/BirthDeath.lean)) |
| `F-013` | Цепь рождения–смерти и «честная вероятность» как медиана | `Medium.p_star_from_rho` ([`laws/Medium/BirthDeath.lean`](../laws/Medium/BirthDeath.lean)) |
| `F-013` | Цепь рождения–смерти и «честная вероятность» как медиана | `Medium.p_star_mono` ([`laws/Medium/BirthDeath.lean`](../laws/Medium/BirthDeath.lean)) |
| `F-013` | Цепь рождения–смерти и «честная вероятность» как медиана | `Medium.p_star_lt_half` ([`laws/Medium/BirthDeath.lean`](../laws/Medium/BirthDeath.lean)) |
| `F-014` | Порог полосы без возвращающей силы | — |
| `F-015` | Sizer / adder / timer | — |
| `F-016` | Цена страховки (Тулджапурак) | `Medium.insurance_second_order_fails` ([`laws/Medium/Insurance.lean`](../laws/Medium/Insurance.lean)) |
| `F-016` | Цена страховки (Тулджапурак) | `Medium.log_one_add_ge_sub_sq_div_two` ([`laws/Legacy/InsuranceBounds.lean`](../laws/Legacy/InsuranceBounds.lean)) |
| `F-016` | Цена страховки (Тулджапурак) | `Medium.insurance_error_bound` ([`laws/Legacy/InsuranceBounds.lean`](../laws/Legacy/InsuranceBounds.lean)) |
| `F-016` | Цена страховки (Тулджапурак) | `Medium.log_one_add_le_sub_sq_div_two_of_nonpos` ([`laws/Legacy/InsuranceBounds.lean`](../laws/Legacy/InsuranceBounds.lean)) |
| `F-017` | Порог ошибок Эйгена | `Medium.eigen_boundary_q` ([`laws/Medium/EigenThreshold.lean`](../laws/Medium/EigenThreshold.lean)) |
| `F-017` | Порог ошибок Эйгена | `Medium.muCritical` ([`laws/Medium/EigenThreshold.lean`](../laws/Medium/EigenThreshold.lean)) |
| `F-017` | Порог ошибок Эйгена | `Medium.mu_exact_less_than_approx` ([`laws/Medium/EigenThreshold.lean`](../laws/Medium/EigenThreshold.lean)) |
| `F-018` | Показатель и порядок нелинейности | `Medium.twoLinearChannels_refute_count_law` ([`laws/Medium/ChannelExponents.lean`](../laws/Medium/ChannelExponents.lean)) |
| `F-018` | Показатель и порядок нелинейности | `Medium.twoQuadraticChannels_refute_count_law` ([`laws/Medium/ChannelExponents.lean`](../laws/Medium/ChannelExponents.lean)) |
| `F-019` | Критерий равновесия Chao (подтверждён локатором) | — |
| `F-020` | Надёжность: Гомпертц, Макегам и плато из избыточности | `Medium.gompertz_ratio` ([`laws/Medium/Gompertz.lean`](../laws/Medium/Gompertz.lean)) |
| `F-020` | Надёжность: Гомпертц, Макегам и плато из избыточности | `Medium.doubling_time` ([`laws/Medium/Gompertz.lean`](../laws/Medium/Gompertz.lean)) |
| `F-020` | Надёжность: Гомпертц, Макегам и плато из избыточности | `Medium.doubling_time_independent_of_R` ([`laws/Medium/Gompertz.lean`](../laws/Medium/Gompertz.lean)) |
| `F-020` | Надёжность: Гомпертц, Макегам и плато из избыточности | `Medium.makeham_minus_gompertz` ([`laws/Medium/Gompertz.lean`](../laws/Medium/Gompertz.lean)) |
| `F-020` | Надёжность: Гомпертц, Макегам и плато из избыточности | `Medium.makeham_doubling_slower` ([`laws/Medium/Gompertz.lean`](../laws/Medium/Gompertz.lean)) |
| `F-021` | Правило κ и приоритет поддержания | [`docs/FORMULA-ROUND2-F-021.md`](FORMULA-ROUND2-F-021.md) |
| `F-022` | Замыкание как свойство графа | `Medium.two_loops_has_inout` ([`laws/Medium/ClosureGraph.lean`](../laws/Medium/ClosureGraph.lean)) |
| `F-022` | Замыкание как свойство графа | `Medium.two_loops_not_reachable` ([`laws/Medium/ClosureGraph.lean`](../laws/Medium/ClosureGraph.lean)) |
| `F-022` | Замыкание как свойство графа | `Medium.closure_condition_not_sufficient` ([`laws/Medium/ClosureGraph.lean`](../laws/Medium/ClosureGraph.lean)) |
| `F-023` | Двойственная задача и смысл цены | `Medium.holds_iff` ([`laws/Medium/Dissolution.lean`](../laws/Medium/Dissolution.lean)) |
| `F-023` | Двойственная задача и смысл цены | `Medium.dissolution_when_cost_rises` ([`laws/Medium/Dissolution.lean`](../laws/Medium/Dissolution.lean)) |
| `F-023` | Двойственная задача и смысл цены | `Medium.dissolution_independent_of_damage` ([`laws/Medium/Dissolution.lean`](../laws/Medium/Dissolution.lean)) |
| `F-023` | Двойственная задача и смысл цены | `Medium.asymmetry_is_irreversible` ([`laws/Medium/Dissolution.lean`](../laws/Medium/Dissolution.lean)) |
| `F-023` | Двойственная задача и смысл цены | `Medium.moiety_conservation` ([`laws/Medium/Duality.lean`](../laws/Medium/Duality.lean)) |
| `F-023` | Двойственная задача и смысл цены | `Medium.wv_not_conserved` ([`laws/Medium/Duality.lean`](../laws/Medium/Duality.lean)) |
| `F-023` | Двойственная задача и смысл цены | `Medium.shadow_prices_shift_by_w` ([`laws/Medium/Duality.lean`](../laws/Medium/Duality.lean)) |
| `F-024` | Ядро выживания и его граница | `Medium.kernel_step_subset` ([`laws/Medium/SurvivalKernel.lean`](../laws/Medium/SurvivalKernel.lean)) |
| `F-024` | Ядро выживания и его граница | `Medium.kernel_antitone` ([`laws/Medium/SurvivalKernel.lean`](../laws/Medium/SurvivalKernel.lean)) |
| `F-024` | Ядро выживания и его граница | `Medium.kernel_fixed_is_invariant` ([`laws/Medium/SurvivalKernel.lean`](../laws/Medium/SurvivalKernel.lean)) |
| `F-024` | Ядро выживания и его граница | `Medium.kernel_fixed_is_invariant_iff` ([`laws/Medium/SurvivalKernel.lean`](../laws/Medium/SurvivalKernel.lean)) |
| `F-024` | Ядро выживания и его граница | `Medium.kernel_sInf_invariant` ([`laws/Medium/SurvivalKernel.lean`](../laws/Medium/SurvivalKernel.lean)) |
| `F-024` | Ядро выживания и его граница | `Medium.kernel_iter_fixed_point` ([`laws/Medium/SurvivalKernel.lean`](../laws/Medium/SurvivalKernel.lean)) |
| `F-025` | ITI: разложение временной информации | `Medium.decomposition_is_tautology` ([`laws/Medium/ITIDecomp.lean`](../laws/Medium/ITIDecomp.lean)) |
| `F-026` | Зерно среды задаёт тип bet-hedging | `Medium.logGrowth` ([`laws/Medium/GrainBetHedging.lean`](../laws/Medium/GrainBetHedging.lean)) |
| `F-026` | Зерно среды задаёт тип bet-hedging | `Medium.arithMean` ([`laws/Medium/GrainBetHedging.lean`](../laws/Medium/GrainBetHedging.lean)) |
| `F-026` | Зерно среды задаёт тип bet-hedging | `Medium.logGrowth_negative` ([`laws/Medium/GrainBetHedging.lean`](../laws/Medium/GrainBetHedging.lean)) |
| `F-026` | Зерно среды задаёт тип bet-hedging | `Medium.geom_mean_decreases` ([`laws/Medium/GrainBetHedging.lean`](../laws/Medium/GrainBetHedging.lean)) |
| `F-026` | Зерно среды задаёт тип bet-hedging | `Medium.arithmetic_mean_flat` ([`laws/Medium/GrainBetHedging.lean`](../laws/Medium/GrainBetHedging.lean)) |
| `F-026` | Зерно среды задаёт тип bet-hedging | `Medium.grain_difference_structural` ([`laws/Medium/GrainBetHedging.lean`](../laws/Medium/GrainBetHedging.lean)) |
| `F-026` | Зерно среды задаёт тип bet-hedging | `Medium.loss_at_sigma_two` ([`laws/Medium/GrainBetHedging.lean`](../laws/Medium/GrainBetHedging.lean)) |
| `F-026` | Зерно среды задаёт тип bet-hedging | `Medium.loss_is_e_squared` ([`laws/Medium/GrainBetHedging.lean`](../laws/Medium/GrainBetHedging.lean)) |
| `F-027` | Цена роста против цены удержания | `Medium.dimensions_differ` ([`laws/Medium/CostSplit.lean`](../laws/Medium/CostSplit.lean)) |
| `F-027` | Цена роста против цены удержания | `Medium.cannot_add_sum_varies` ([`laws/Medium/CostSplit.lean`](../laws/Medium/CostSplit.lean)) |
| `F-027` | Цена роста против цены удержания | `Medium.cost_split_differs` ([`laws/Medium/CostSplit.lean`](../laws/Medium/CostSplit.lean)) |
| `F-028` | Adder, sizer и линии родства | [`docs/FORMULA-ROUND2-F-028.md`](FORMULA-ROUND2-F-028.md) |
| `F-029` | Нормальные формы и размытие перехода | `Medium.saddleNode_zero` ([`laws/Legacy/SaddleNode.lean`](../laws/Legacy/SaddleNode.lean)) |
| `F-029` | Нормальные формы и размытие перехода | `Medium.saddleNode_no_root_pos` ([`laws/Legacy/SaddleNode.lean`](../laws/Legacy/SaddleNode.lean)) |
| `F-029` | Нормальные формы и размытие перехода | `Medium.saddleNode_two_roots_neg` ([`laws/Legacy/SaddleNode.lean`](../laws/Legacy/SaddleNode.lean)) |
| `F-029` | Нормальные формы и размытие перехода | `Medium.saddleNode_root_regimes` ([`laws/Legacy/SaddleNode.lean`](../laws/Legacy/SaddleNode.lean)) |
| `F-030` | Метрики открытости (если понадобятся) | [`docs/FORMULA-ROUND2-F-030.md`](FORMULA-ROUND2-F-030.md) |
| `F-031` | Внутреннее ограничение выживания из графа | `Medium.SelfSupporting` ([`laws/Medium/ViabilityGraph.lean`](../laws/Medium/ViabilityGraph.lean)) |
| `F-031` | Внутреннее ограничение выживания из графа | `Medium.waste_not_in_closure` ([`laws/Medium/ViabilityGraph.lean`](../laws/Medium/ViabilityGraph.lean)) |
| `F-031` | Внутреннее ограничение выживания из графа | `Medium.closure_excludes_sinks` ([`laws/Medium/ViabilityGraph.lean`](../laws/Medium/ViabilityGraph.lean)) |
| `F-032` | Стационарная ёмкость ремонта: порог и доступность upkeep | `Medium.CompartmentDiscrete.repair_capacity_floor_iff` ([`laws/Medium/CompartmentDiscrete.lean`](../laws/Medium/CompartmentDiscrete.lean)) |
| `F-032` | Стационарная ёмкость ремонта: порог и доступность upkeep | `Medium.CompartmentDiscrete.stationary_capacity_meets_floor_iff` ([`laws/Medium/CompartmentDiscrete.lean`](../laws/Medium/CompartmentDiscrete.lean)) |
| `F-032` | Стационарная ёмкость ремонта: порог и доступность upkeep | `Medium.collapse_threshold` ([`laws/Medium/RepairCapacity.lean`](../laws/Medium/RepairCapacity.lean)) |
| `F-033` | Квадратичный закон хвоста вымирания и его CAP-скейлинг | `Medium.quadSurv_width` ([`laws/Medium/Dq7Chain.lean`](../laws/Medium/Dq7Chain.lean)) |
| `F-033` | Квадратичный закон хвоста вымирания и его CAP-скейлинг | `Medium.capLinear_iff_cross` ([`laws/Medium/TailCapComposition.lean`](../laws/Medium/TailCapComposition.lean)) |
| `F-034` | Порог цены замыкания: сколько может стоить единица целости | `Medium.CompartmentDiscrete.boundary_repair_price_ceiling_iff` ([`laws/Medium/CompartmentDiscrete.lean`](../laws/Medium/CompartmentDiscrete.lean)) |
| `F-035` | Организация как предикат: `Closed ∧ SelfMaintaining` | `Medium.COT.organization_iff_organizationB` ([`laws/Medium/Organization.lean`](../laws/Medium/Organization.lean)) |
| `F-035` | Организация как предикат: `Closed ∧ SelfMaintaining` | `Medium.COT.organization_closed` ([`laws/Medium/Organization.lean`](../laws/Medium/Organization.lean)) |
| `F-035` | Организация как предикат: `Closed ∧ SelfMaintaining` | `Medium.COT.organization_selfmaintaining` ([`laws/Medium/Organization.lean`](../laws/Medium/Organization.lean)) |
| `F-035` | Организация как предикат: `Closed ∧ SelfMaintaining` | `Medium.COT.raf_organization` ([`laws/Medium/Organization.lean`](../laws/Medium/Organization.lean)) |
| `F-035` | Организация как предикат: `Closed ∧ SelfMaintaining` | `Medium.COT.closed_not_selfmaintaining` ([`laws/Medium/Organization.lean`](../laws/Medium/Organization.lean)) |
| `F-035` | Организация как предикат: `Closed ∧ SelfMaintaining` | `Medium.COT.raf_catalyst_dropped_rejects` ([`laws/Medium/Organization.lean`](../laws/Medium/Organization.lean)) |
| `F-035` | Организация как предикат: `Closed ∧ SelfMaintaining` | `Medium.COT.union_not_organization` ([`laws/Medium/Organization.lean`](../laws/Medium/Organization.lean)) |
| `F-036` | Потолок наследственности: починка описания держит сложность, самоописание урезает | `Medium.Heredity.maintainable_iff_le_ceiling` ([`laws/Medium/HeredityCeiling.lean`](../laws/Medium/HeredityCeiling.lean)) |

## 6. Клеймы (`C-NNN`): что утверждается и на чём стоит

Правило: у клейма обязана быть опора — прогон, теорема (через принятую формулу) или литература;
«нет опоры» — долг, который виден числом ([`checks/kg_claim_coverage.py`](../checks/kg_claim_coverage.py), сейчас 2 при потолке 2).

### C-001

- **утверждение:** Цена удержания целости — теневая цена ограничения: она равна нулю ровно тогда, когда ограничение не отнимает ресурс у лучшего использования.
- **охват:** бюджетная LP-модель с тремя назначениями
- **параметры:** income 1.0, q_min 0.5, d 0.05
- **статус:** `established`; **опора:** experiment, formula, result
- **свидетельства:** `EXP-SHADOW-PRICE`, `FINDING-317`, `F-023`

### C-002

- **утверждение:** Цена удержания кусочно-постоянна и ломается в точке, где перестаёт связывать ёмкость лучшего использования.
- **охват:** тот же бюджет плюс ёмкость починки
- **параметры:** I 1.0, store floor 0.1, repair cap 0.5, weights (2,5,1)
- **статус:** `established`; **опора:** experiment, result
- **свидетельства:** `EXP-PRICE-KINKS`, `FINDING-318`, `FINDING-320`

### C-003

- **утверждение:** Мера замыкания (доля вершин в наибольшей сильно связной компоненте) различает цепочку, частичный цикл и замкнутый цикл: 0.25 / 0.75 / 1.0.
- **охват:** граф из четырёх частей, рёбра вручную
- **параметры:** n = 4
- **статус:** `established`; **опора:** experiment, formula, result
- **свидетельства:** `EXP-CLOSURE-MEASURE`, `FINDING-319`, `F-022`

### C-004

- **утверждение:** Порог равновесия при симметричном делении у Chao: Πλ ≤ 1/6.
- **охват:** модель нагрузки повреждений Chao 2010
- **параметры:** Π — минимальное время деления, λ — темп накопления повреждения
- **статус:** `established`; **опора:** experiment, formula, literature
- **свидетельства:** `EXP-2026-4204`, `L-051`, `F-019`

### C-005

- **утверждение:** Корневая расходимость D* ~ (1-h)^(-1/2) у нашего порога — универсальный масштаб у полюса параметра, а не собственный результат; это не обязательно складка (см. F-029).
- **охват:** наш закон плато и модель Chao
- **параметры:** λ, μ0, δ
- **статус:** `hypothesis`; **опора:** literature, result
- **свидетельства:** `FINDING-316`, `L-023`

### C-006

- **утверждение:** Полоса допуска — проекция ядра выживания на ось доли дохода, а её ширина — расстояние между границами выживания.
- **охват:** модель (q, w) с катастрофой
- **параметры:** не измерялись
- **статус:** `hypothesis`; **опора:** experiment, formula, literature
- **свидетельства:** `EXP-2026-4202`, `L-065`, `L-066`, `F-024`

### C-007

- **утверждение:** Показатель расходимости равен 1/(m+1), где m — число каналов удаления.
- **охват:** общая гипотеза о каналах
- **параметры:** m
- **статус:** `refuted`; **опора:** formula, literature
- **свидетельства:** `F-018`, `L-081`

### C-008

- **утверждение:** Вина за потерю размера в линии морфологии — отсутствие механизма наследственности формы (эффект матрицы), а не ошибка отбора.
- **охват:** линия наследственности 247-256
- **параметры:** p_grow 0.27
- **статус:** `bounded`; **опора:** experiment, literature, result
- **свидетельства:** `EXP-2026-4203`, `L-076`, `FINDING-247`

### C-009

- **утверждение:** В модели F-032 коллапс от подавления способности и голод от непосильного upkeep способности — различные границы: Cmin может оставаться непересечённым, но cR*C*>E уже означает стационарную недоступность. Это не тождественно существующей оплате boundary repair done в Compartment.
- **охват:** preconfirmatory graph cell for Q-021 and EXP-2026-4108 v2; коллапс способности и голод upkeep — различные границы
- **параметры:** H=(0.5,1), S=(0.5,2), C=(2,2), C-cheap=(2,1); standalone RK4; q=1, q_decay=0, repair_scale=0; no energy reservoir
- **статус:** `hypothesis`; **опора:** doc, formula
- **свидетельства:** `F-032`, `docs/FORMULA-REPAIR-CAPACITY.md`

### C-010

- **утверждение:** Закон поддержания не зависит от размера мира: sustains() ⇔ income − maintenance ≥ damage_rate·repair_cost; граница income = 1.8211 (1.7911 + 0.02·1.5) и весь переход — включая времена жизни ниже границы (42 и 124 до шага) — одинаковы для N ∈ {12, 24, 48, 96}.
- **охват:** held-out тест закона поддержания FINDING-149 на четырёх размерах мира
- **параметры:** maintenance 1.7911, dr 0.02, rc 1.5, regrow 0.99, T 20000, N {12,24,48,96}, плечи sighted/stay
- **статус:** `established`; **опора:** archived_run, result
- **свидетельства:** `FINDING-176`, `FINDING-176`, `AR-FINDING-176`

### C-011

- **утверждение:** Полная граница выживания edge = max(s/dr, min(K·s, capacity + s)), где s = income − maintenance и K = min{k : fl_sum_k(dr) ≥ 1.0}, подтверждена held-out: две конфигурации ёмкости переключаются в предсказанных разных краях (0.4 против 0.3333).
- **охват:** held-out тест полной границы (FINDING-149) на двух ветвях
- **параметры:** dr 0.3, K 4, s 0.1 (income 1.8911), capacity {1.0, 0.2}, T 20000, плечо stay
- **статус:** `established`; **опора:** archived_run, result
- **свидетельства:** `FINDING-177`, `FINDING-177`, `AR-FINDING-177`

### C-012

- **утверждение:** На поле с пиками закон поддержания применяется к реализованному избытку: poor ≥ (maintenance + dr·rc)/regrow; граница по номинальному избытку опровергнута (переключение на 1.8395/1.8496, а не 1.8211/1.8311).
- **охват:** исправленный закон поддержания на бедной клетке решётки
- **параметры:** regrow 0.99, nominal income 3.0, rc {1.5, 2.0}, poor-сетка, T 20000
- **статус:** `established`; **опора:** archived_run, result
- **свидетельства:** `FINDING-178`, `AR-FINDING-178`

### C-013

- **утверждение:** У постоянного расхода есть резкий порог вымирания: 11 — живой (24/24), 12 — мёртвый (0/24); порог объясняется долей достижимого запаса (f* = f0/14.679) и задаётся достижимой формой, а не средой.
- **охват:** линия FINDING-219..229: порог вымирания по постоянному расходу
- **параметры:** f0 {11, 12}, 24 плеча на точку, пик g(s) = 14.679, f = stock/stock_max
- **статус:** `established`; **опора:** archived_run, result
- **свидетельства:** `FINDING-226`, `FINDING-229`, `AR-FINDING-226`, `AR-FINDING-229`

### C-014

- **утверждение:** Ремонтная способность падает ниже пола ровно на пороге подавления: C* = C0/(1 + tau*gamma*d) <= Cmin <=> gamma* <= gamma, где gamma* = (C0 - Cmin)/(tau*d*Cmin); на самом пороге C* равен полу (равенство включено), и gamma* > 0 при 0 < Cmin < C0.
- **охват:** стационарная алгебра ремонтной способности (модель I-018), формализована в laws/Medium/RepairCapacity.lean
- **параметры:** плечи EXP-2026-4108: C0 = 1, tau = 10, d = 0.1, Cmin = 0.5 -> gamma* = 1.0; прогон 0.99 / 1.00 / 1.01
- **статус:** `established`; **опора:** doc, experiment, formula, result
- **свидетельства:** `F-032`, `EXP-2026-4108`, `EXP-2026-4108`, `docs/FORMULA-REPAIR-CAPACITY.md`

### C-015

- **утверждение:** Минимальная ремонтная способность выводится из износа границы, а не постулируется: C_min,derived = decay*q_min/repair_scale, и условие «износ при q_min покрыт» (decay*q_min <= repair_scale*C) эквивалентно C_min,derived <= C — эквивалентность, а не односторонняя оценка; вышедшая на пол способность стоит на нём, не проваливаясь.
- **охват:** дискретный контракт Compartment (laws/Medium/CompartmentDiscrete.lean); соответствие текущему ядру — model-scoped, не доказано
- **параметры:** decay, q_min, repair_scale > 0; плечо bd-g1.00 прогона EXP-2026-4108: пол Cmin = 0.5, стационар сел на него точно (C* = 0.5)
- **статус:** `established`; **опора:** doc, experiment, formula, result
- **свидетельства:** `F-032`, `EXP-2026-4108`, `EXP-2026-4108`, `docs/FORMULA-REPAIR-CAPACITY.md`

### C-016

- **утверждение:** Порог цены замыкания — отношение потока к износу, P* = I/w: ниже порога запас не тает, на пороге дрейф нулевой (ровно 0.0), выше порога мир умирает на шаге t = S/(P*w - I) от пустого запаса, а не от износа границы (q на смерти не ниже 0.9993 в плечах с запасом).
- **охват:** детерминированный мир CW2 core/src/closure_dyn.rs, три размера из base_setup(); форма неравенства — Medium.CompartmentDiscrete.boundary_repair_price_ceiling_iff; соответствие R-арифметики теоремы и f64-арифметики движка не доказано
- **параметры:** I = 2.0 / 2.0 / 3.0; w = 0.005 / 0.004 / 0.005; P* = 400 / 500 / 600; S = 40 и 0; горизонт 1200 шагов; 18 замороженных плеч + 2 незамороженные точки кривой
- **статус:** `bounded`; **опора:** doc, experiment, formula, result
- **свидетельства:** `F-034`, `EXP-CWPSTAR`, `EXP-CWPSTAR`, `EXP-CWPSTAR`, `docs/FORMULA-PRICE-CEILING.md`

### C-017

- **утверждение:** При ротации удара по максимуму предел распределённой машинерии предсказуем очередью урона: R = sum(G^j(a), j=0..m-1)/N, S = min(2, repair_rate*R/decay), a = G^m(a) - cap_wear*decay*S при G(x) = x + cap_build*(1-x)*x; совпадение с симуляцией до шестого знака на N = 2, 5, 8 при k = 0 и k = 1. Предел задаёт наличие нуля, а не средняя способность: равные узлы 0.665475 дают 0.974302, как и 0.8873.
- **охват:** детерминированный мир core/src/production.rs, repair_tract с 4 узлами, насыщенный surplus
- **параметры:** repair_rate 0.05, cap_build 0.20, cap_wear 0.50, decay 0.02, caps [1.0,0.4,0.4,0.4,2.0], 3000 шагов
- **статус:** `bounded`; **опора:** run
- **свидетельства:** `EXP-CARGO-2115`

### C-018

- **утверждение:** Цена роста машинерии из общего с ремонтом границы потока платится, но исход не меняет: при цене 0.30 полоса энергии не различает историю ни в одной из 7 точек (оба мира дают массу 2.0000 и способность 0.9743). Различие появляется только выше цены 95 и нерегулярно: 99 — оба мертвы, 100 — оба живы, 120 — гибнет лучший старт 0.9, а худший 0.3 выживает.
- **охват:** тот же мир; energy_inflow 0.2…2.0, cap_energy_per_unit 0…120, repair_nodes 4, cap_rebuild_parts 0
- **параметры:** energy_inflow 0.2/0.4/0.6/0.8/1.0/1.5/2.0 и 0.65/0.70/0.75/0.85/0.90; цена 0/0.1/0.2/0.3/0.5/0.8 и 1/3/10/30/40/50/60/70/80/85/90/95/99/100/101/105/110/120; 3000 шагов
- **статус:** `bounded`; **опора:** run
- **свидетельства:** `EXP-CARGO-2116`

### C-019

- **утверждение:** Граница гибели способности чиниться предсказуема по двум параметрам машинерии: r_crit ~ 0.023*cap_wear/cap_build. Предсказание прошло held-out на трёх точках вне сетки подбора (0.25/0.60, 0.15/0.30, 0.40/0.90) с отклонениями 1.4% / 10.1% / 12.6% при допуске 30%, названном до замера. Постоянная эмпирическая: аналитического вывода нет, перенос на другие запасы, ёмкости и repair_rate не проверялся.
- **охват:** детерминированный мир core/src/production.rs; бисекция по r_crit (24 шага), критерий — жив после 3000 шагов
- **параметры:** cap_build/cap_wear 0.25/0.60, 0.15/0.30, 0.40/0.90; подбор на десяти точках (FINDING-2109); repair_rate 0.05, ёмкость 2.0, запасы 0.4, профиль research
- **статус:** `bounded`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2110`, [`docs/FINDING-2110.md`](FINDING-2110.md)

### C-020

- **утверждение:** Множитель сохранности границы на захвате пищи не меняет исход, пока граница насыщена: при k = 0, 0.5, 1 и притоке 0.02...2.0 разница массы ровно 0.0000 во всех 36 прогонах, включая режимы гибели. Причина арифметическая: установившаяся масса равна ёмкости, integrity = 1.0, значит 1^k = 1; там же, где мир гибнет, узкое место — пул, а не обмен. Следствие: замыкание петли требует дефицита на самой границе, а не множителя при избытке.
- **охват:** детерминированный мир core/src/production.rs, правило uptake_integrity; тест prereg_loop_uptake_gated_by_integrity
- **параметры:** caps [1.0,0.4,0.4,0.4,2.0], repair_tract 4 узла по 0.9, chain_scale 16, part_rate 0.02, repair_rate 0.05, decay 0.02, q_min 0.2, 3000 шагов; приток 0.02...2.0, uptake_max 0.3/0.6/1.0/2.0
- **статус:** `bounded`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2117`, [`docs/FINDING-2117.md`](FINDING-2117.md)

### C-021

- **утверждение:** Динамика массы границы бистабильна, а не имеет полосы: на сетке подачи деталей 0.036...0.048 (шаг 0.002) установившаяся целость равна либо 1.0000, либо мир мёртв — точек с 0 < integrity < 1 ноль. Переключение лежит между 0.046 и 0.048, то есть при 1.175*capacity*decay, тогда как инвариант шапки L-BOUNDARY-PRICE-1 называет capacity*decay: инвариант необходимый, но не точный. Время до гибели растёт с подачей (65, 68, 73, 79, 90, 114 шагов) и не превышает 300, то есть порог резкий. Множитель сохранности на захвате не меняет массу ни в одной точке (наибольшая разница 0.000000).
- **охват:** детерминированный мир core/src/production.rs; тест prereg_boundary_threshold_is_sharp_not_a_band; 14 прогонов
- **параметры:** ёмкость границы 2.0, decay 0.02, repair_rate 0.05, chain_scale 16, repair_tract 4 узла по 0.9, q_min 0.2, подача 0.036...0.048, food_inflow 1.0, 3000 шагов
- **статус:** `bounded`; **опора:** doc, proof, run
- **свидетельства:** `EXP-CARGO-2118`, [`docs/FINDING-2118.md`](FINDING-2118.md), [`laws/Medium/BoundaryPrice.lean`](../laws/Medium/BoundaryPrice.lean)

### C-022

- **утверждение:** Ребро «производство деталей -> починка границы» критично: удаление процесса make_part на шаге 200 убивает живой мир на шаге 288 (масса 0.3973, целость 0.1986), тогда как полный мир и sham живы на горизонте 3000, а внешний подвоз границы (skin_supply 0.05 при выключенной внутренней починке) удерживает мир живым без автономии. Момент смерти предсказуем аналитически: ln(5)/decay = 80.47 шага износа плюс запас деталей 0.36 при расходе 0.04 за шаг = 9 шагов, итого 289.47 против замера 288 (ошибка 1.5 шага); без буфера предсказание 280.47 дало бы ошибку 7.5 шага.
- **охват:** детерминированный мир core/src/production.rs; тест prereg_knockout_parts_breaks_the_circuit; 4 плеча
- **параметры:** ёмкость границы 2.0, decay 0.02, q_min 0.2, repair_rate 0.05, chain_scale 16, part_rate 0.02, repair_tract 4 узла по 0.9, food_inflow 1.0, нокаут на шаге 200, горизонт 3000
- **статус:** `bounded`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2119`, [`docs/FINDING-2119.md`](FINDING-2119.md)

### C-023

- **утверждение:** Восстановление после нокаута производства деталей односторонне на уровне катализа: make_part объявлен с needs: [PART], поэтому PART = 0 — поглощающее состояние, и возврат ребра не возвращает производство. Окно спасения задаёт запас деталей, а не способность чинить: 0.32 деталей при износе 0.04 за шаг дают 8 шагов; замер — возврат на +8 спасает мир (детали 0.04, масса возвращается к 2.0000), на +10 гибнет на шаге 288 (детали 0.0000), как и без возврата. Критерий prereg («repair_rate·cap > decay·S», окно 22…24 шага) опровергнут: на шаге +30 способность даже выросла до 0.9814, и это не спасает.
- **охват:** детерминированный мир core/src/production.rs; тест prereg_restore_window_after_parts_knockout; плечи 0/8/10/20/30
- **параметры:** ёмкость границы 2.0, decay 0.02, q_min 0.2, repair_rate 0.05, chain_scale 16, part_rate 0.02, repair_tract 4 узла по 0.9, нокаут make_part на шаге 200, горизонт 3000
- **статус:** `bounded`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2120`, [`docs/FINDING-2120.md`](FINDING-2120.md)

### C-024

- **утверждение:** Восстановление машинерии имеет порог, и порог задаёт не избыток ресурса, а произведение r·(1−r) в росте: износ harm = cap_wear·worn падает на один худший узел, а рост grow = cap_build·(1−r)·surplus·r идёт у всех узлов, поэтому в среднем по узлам износ делится на их число. Отсюда r_crit = (1−√(1−4·(cap_wear·decay·S/узлов)/(cap_build·surplus)))/2 = 0.025658 при S = 2.0 и четырёх узлах. Замер: стартовая способность 0.025 гибнет на шаге 79 так же, как ноль, а 0.030 восстанавливается до 0.9743 при массе 2.0000 и мире, живом до горизонта 1000. Prereg-предсказание r_crit = 0.1127 опровергнуто: плечи 0.10, 0.112, 0.115 выжили.
- **охват:** детерминированный мир core/src/production.rs; тест prereg_machinery_has_a_restoration_threshold; плечи r0 = 0/0.025/0.030/0.10/0.112/0.115/0.13
- **параметры:** четыре узла ремонта, ёмкость границы 2.0 поставлена полной, decay 0.02, q_min 0.2, surplus пищи и деталей не ограничен, горизонт 1000
- **статус:** `bounded`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2121`, [`docs/FINDING-2121.md`](FINDING-2121.md)

### C-025

- **утверждение:** Стационарный порог подавления способности чинить не достаточен в дискретной реализации. Формула C* = C0/(1 + tau*gamma*D) верна вне сетки подбора: на трёх чужих точках замер совпал с ней до 1.4e-15. Порог gamma* = (C0 - Cmin)/(tau*D*Cmin) держится с точностью до тысячной доли: ниже — отсек жив (0.2001668 при gamma*·(1−1e-3)), выше — смерть от коллапса на шаге 13 при стационарном значении 0.1998335 < Cmin. Но когда множитель одного шага a = 1 − 1/tau − gamma*D отрицателен, обрезка c >= 0 даёт второй, более низкий порог немедленного коллапса gamma*D >= 1 − Cmin/C0: при C0 = 1, tau = 2, D = 1, Cmin = 0.2 значение 0.85 (это 0.425·gamma*) убивает отсек на первом шаге, хотя стационарная формула обещает C* = 0.37037, а 0.79 оставляет его живым с 0.3875969. Условие монотонности a > 0 эквивалентно tau > C0/Cmin.
- **охват:** детерминированный отсек core/src/compartment.rs; тест prereg_compartment_law_holds_out_of_sample; P1 — три точки вне сетки, P2 — одна, P3 — две
- **параметры:** P1: (C0=1.5,tau=7,gamma=0.03,D=0.8,Cmin=0.2), (0.9,30,0.02,1.3,0.15), (2.0,3,0.05,2.0,0.3); P2: (1.2,12,gamma*,1,0.2) с gamma* = 0.4166667; P3: (1.0,2,0.85 и 0.79,1,0.2); горизонт 2000 шагов
- **статус:** `bounded`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2122`, [`docs/FINDING-2122.md`](FINDING-2122.md)

### C-026

- **утверждение:** Порог восстановления способности чинить линеен по износу: r_crit = (1 − sqrt(1 − 4K))/2 с K = cap_wear*decay*S/(узлов*cap_build). Замер на двух точках износа вне подбора: при decay 0.01 предсказан 0.0126603 и пара «гибнет/живёт» встала вокруг него (плечо 0.8·r_crit гибнет на шаге 160, 1.25·r_crit живёт с массой 2.0000), при decay 0.04 — 0.0527864 (гибель на шаге 39, жизнь с массой 1.2109); контроль при decay 0.02 воспроизводит 0.0256584 и шаг 79. Шаг гибели ниже порога масштабируется обратно износу: 160/79/39 против предсказанных 158/79/40. Формальная сторона: laws/Medium/MachineryThreshold.lean доказывает тождество K < r(1−r) ⟺ (r−1/2)^2 < 1/4−K и что объявленный r_crit обнуляет избыток.
- **охват:** детерминированный мир core/src/production.rs; тест prereg_machinery_threshold_holds_out_of_sample; три точки износа по два плеча
- **параметры:** cap_wear 0.5, cap_build 0.20, четыре узла, граница поставлена полной (S = 2.0), decay 0.01/0.02/0.04, горизонт 1000
- **статус:** `bounded`; **опора:** doc, proof, run
- **свидетельства:** `EXP-CARGO-2123`, [`docs/FINDING-2123.md`](FINDING-2123.md), [`laws/Medium/MachineryThreshold.lean`](../laws/Medium/MachineryThreshold.lean)

### C-027

- **утверждение:** Наследование повреждения при делении по массе не сбрасывает часы организации: линия с наследованной целостью умирает на том же шаге, что опорный мир без делений (406 = 406 побитово по шагу), а рука со сбросом повреждения покупает 132 шага (538). То есть деление не омолаживает организацию: ребёнок продолжает рекуррентность родителя, а различие рук — единственное, что деление меняет в часах.
- **охват:** CW5-носитель core/src/closure_division.rs; интеграционный тест core/tests/closure_division.rs, W1–W8 поставлены прогоном
- **параметры:** триггер массы M*, наследование целости бит-в-бит против сброса в 1.0, горизонт 800, смерть = первый шаг с q < 1e-9
- **статус:** `bounded`; **опора:** doc, proof, run
- **свидетельства:** `EXP-CARGO-CW5-W1`, [`docs/FINDING-CW5-DIVISION.md`](FINDING-CW5-DIVISION.md), [`laws/Medium/DivisionArithmetic.lean`](../laws/Medium/DivisionArithmetic.lean)

### C-028

- **утверждение:** Правило деления с наследованием повреждения переносится вне замороженной точки. Замороженная рекуррентность q' = (1+k)q - w с k = income/PRICE и w = WEAR предсказала смерть опорного мира на 256 при PRICE = 1000 (замер 258), на 128 при WEAR = 0.010 (замер 130), отсутствие смерти при PRICE = 250, где q* = 0.625 < 1 (замер: горизонт 800 пройден живым), и жизнь ребёнка с наследованной целостью q0 = 0.875199 в 215.7 шага (замер 218). Сдвиг на 2 шага одинаков во всех трёх смертях и принадлежит дискретности первого шага, а не закону.
- **охват:** CW5-носитель, интеграционный тест prereg_w1_holds_out_of_sample; четыре точки вне замороженного режима
- **параметры:** WEAR 0.005 и 0.010, PRICE 250/500/1000, income 2.0, rate 0.02, trigger 80, горизонт 800, смерть по q < 1e-9
- **статус:** `bounded`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2124`, [`docs/FINDING-2124.md`](FINDING-2124.md)

### C-029

- **утверждение:** Внешний материал не обходит порог восстановления машинерии. В мире, где способность чинить распределена по четырём узлам, включение сборки машинерии из деталей (cap_rebuild_parts = 0.02, запас деталей 0.20) не меняет ничего: мир с r0 = 0 гибнет на шаге 79 при способности 0.0000, как и без деталей, а граница устойчивой жизни на сетке 1e-3 совпадает точно (0.0280 и 0.0280). Причина в шаге: рост узла равен cap_build·(1−r)·surplus·r, а детали только ограничивают поток сверху, min(parts/цена, wanted). Порог принадлежит петле «рост ∝ способность», а не каналу снабжения.
- **охват:** мир FINDING-2121 (четыре узла, граница полная), тест prereg_external_parts_rebuild_machinery_below_threshold
- **параметры:** r0 в {0, 0.025} и скан 0.020…0.034 с шагом 1e-3; cap_build 0.20, cap_wear 0.50, cap_rebuild_parts 0 и 0.02, part_rate 0.02 и 1e-6, горизонт 1000
- **статус:** `bounded`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2125`, [`docs/FINDING-2125.md`](FINDING-2125.md)

### C-030

- **утверждение:** История меняет ответ системы на одно и то же состояние. В мире с пластичностью (медленная переменная slow_fullness входит в износ как decay·(0.5+0.5·slow)) при уравненных массе и целости на шаге 105 рука с историей теряет на износе за 20 шагов 0.695964225 против 0.710494699 у руки без истории — на 2.0 % меньше; целость 0.977017887 против 0.969752651. В мире без памяти те же две руки совпадают бит-в-бит (0.738830231088), а ответ на повторный импульс через 300 шагов совпадает с первым до 0.000e0. Внешняя разница -0.195 в паре с историей принадлежит недостаче массы, а не памяти: это показал контроль с равной массой. Держится вне точки: при memory_rate 0.05 / 0.1 / 0.2 износ с историей 0.705029320 / 0.695964225 / 0.693435738 — строго убывает по темпу, а без пластичности руки совпадают при всех трёх темпах (0.738830231, разница 0.000e0); формальная сторона — laws/Medium/WearDamper.lean (границы множителя, но не польза).
- **охват:** мир production.rs с repair_from_parts и пластичностью, тест prereg_history_changes_the_answer_to_the_same_pulse
- **параметры:** memory_rate 0.1, plasticity true/false, импульс 0.30·capacity внешнего уноса, масса на шаге 105 уравнена 0.80·capacity, замер износа за 20 шагов, горизонт 1000
- **статус:** `bounded`; **опора:** doc, proof, run
- **свидетельства:** `EXP-CARGO-2126`, [`docs/FINDING-2126.md`](FINDING-2126.md), `EXP-CARGO-2128`, [`laws/Medium/WearDamper.lean`](../laws/Medium/WearDamper.lean)

### C-031

- **утверждение:** Бюджет одного дохода не создаёт закона смеси для двух величин. При замороженных параметрах (I=1, d=0.5, floor=0.001, rate=1, p=2, starve=1, w_need=0.5) оптимальная доля beta не определена единственным образом: при dr=0.2 плато безразличия [0.500, 0.900], при dr=1 оно сжимается в точку [0.500, 0.500], при dr=5 исчезает и остаётся beta*=0.450. Границы плато выводятся как [d/I, 1 − w_need·dr/I] и совпали с замером до 0.002. В режиме без плато (d=2I, w_need=1) внутренний оптимум есть только при dr/d = 0.05, 0.1, 0.25 (beta* = 0.9, 0.8, 0.5; доля запаса 0.690, 0.714, 0.800), а начиная с dr/d = 1 оптимум перескакивает на противоположный край beta*=1. Динамика при этом сходится к своим равновесиям точно.
- **охват:** новый модуль core/src/exchange.rs, интеграционный тест core/tests/exchange.rs
- **параметры:** I 1.0, d 0.5 и 2.0, floor 0.001, rate 1.0, p 2.0, starve 1.0, w_need 0.5 и 1.0, dr 0.1…10, сетка beta 0.001
- **статус:** `bounded`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2127`, [`docs/FINDING-2127.md`](FINDING-2127.md)

### C-032

- **утверждение:** Связь двух величин не делает оптимум доли единственным, пока целость можно насытить. Покупка целости из запаса (поток min(beta·I, w)) совпадает с дележом дохода бит-в-бит там, где запас не ограничивает: 0 расхождений на 834, 1334 и 1501 точках при dr = 0.2, 1, 5. Обслуживание (запас замедляет распад, d_eff = d/(1 + w/w_half)) расширяет плато безразличия, а не сжимает: ширина 0.400 → 0.809 при dr = 0.2 и 0.000 → 0.207 при dr = 1, потому что насыщение q = 1 становится дешевле. Доля запаса в оптимуме при обслуживании падает с dr/d (наклон -0.037, r = -0.82). Динамика при этом сходится к устойчивым формулам в обеих связях (q = 1, w = 0.5 из двух стартов).
- **охват:** новый модуль core/src/coupling.rs, интеграционный тест core/tests/coupling.rs
- **параметры:** I 1.0, d 0.5, floor 0.001, rate 1.0, p 2.0, starve 1.0, w_need 0.5, w_half 1.0, dr 0.1…10, сетка beta 0.001
- **статус:** `bounded`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2129`, [`docs/FINDING-2129.md`](FINDING-2129.md)

### C-033

- **утверждение:** Если потери растут с самой целостью (loss = d·q·(1 + q/kappa), kappa = 0.5), у каждой доли появляется цена и плато безразличия исчезает: при dr = 0.2, 1, 5 плато пусто, а опасность в оптимуме 0.0733, 0.2510, 1.0224 строго выше floor = 0.001, тогда как при дележе дохода (C-031), покупке и обслуживании (C-032) плато выживало. Единственного закона при этом нет: оптимум внутри (beta* = 0.900, 0.500, 0.735) но U-образен по засухе, а доля запаса держится 0.398-0.500 лишь до dr/d = 4 и обваливается до 0 и 0.076 при dr/d = 10 и 20, где оптимум уходит на край beta = 1: запас нечем удержать, w* = (1-beta)·I/dr.
- **охват:** core/src/coupling.rs вариант Costly, тест core/tests/costly.rs
- **параметры:** I 1.0, d 0.5, floor 0.001, rate 1.0, p 2.0, starve 1.0, w_need 0.5, kappa 0.5, dr 0.1…10, сетка beta 0.001
- **статус:** `bounded`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2130`, [`docs/FINDING-2130.md`](FINDING-2130.md)

### C-034

- **утверждение:** Граница полосы обмена выводится, а не подбирается: если потери растут с целостью (loss = d·q·(1 + q/kappa)), то запас в нужном объёме недостижим ни при какой доле ровно тогда, когда w_need·dr ≥ I, то есть за пределами dr = I/w_need. При I = 1, d = 0.5, w_need = 0.5, kappa = 0.5 это dr = 2 (dr/d = 4). Замер садится на вывод с точностью шага сетки: граница 1.950 против 2.000, q*(beta=1) = 0.780776 = kappa/2·(sqrt(17) − 1) до шестого знака, а за границей оптимум уходит в целость монотонно (beta* = 0.420, 0.500, 0.632, 0.816, 0.938, 1.000 на dr/d = 5, 6, 8, 12, 16, 20). Насыщение q = 1 требует притока d·(1 + 1/kappa) = 1.5 > I = 1, поэтому потолок q* = 0.780776 недостижим задаром.
- **охват:** laws/Medium/CostlyIntegrity.lean (формальный класс) + core/tests/costly.rs, мир core/src/coupling.rs вариант Costly
- **параметры:** I 1.0, d 0.5, floor 0.001, rate 1.0, p 2.0, starve 1.0, w_need 0.5, kappa 0.5, dr 0.05…40, сетка beta 0.001
- **статус:** `bounded`; **опора:** doc, lean, run
- **свидетельства:** `EXP-CARGO-2131`, [`laws/Medium/CostlyIntegrity.lean`](../laws/Medium/CostlyIntegrity.lean), [`docs/FINDING-2131.md`](FINDING-2131.md)

### C-035

- **утверждение:** Среда следующего шага задана составом стада, а не средой заранее: при общем запасе income_i = σ·p_i·s и stock' = stock + inflow·(1−s) − Σ income_i полнота в стационаре равна s* = inflow/(inflow + σ·P), где P = Σ p_i. Замер совпал с выводом до девятого знака при N = 1, 3, 9 (0.384615385, 0.172413793, 0.064935065), а sham без общего запаса не меняет доход бит-в-бит (8.000000000000 при N = 1 и N = 5), тогда как в пуле та же особь получает 3.076923 одна и 0.519481 в стаде из девяти. Порог по составу выведен: P_crit = inflow·(p_f/u_f − 1/σ) = 75, N_crit = 9.375 — маржа +0.019480519 при N = 9 и −0.029411765 при N = 10; три held-out конфигурации вне подбора (2×2 при inflow 2, 3×3 при inflow 5 и 2) переворачиваются на предсказанных 3/4, 3/4 и 1/2.
- **охват:** core/src/shape_world.rs (общий запас Pool), core/tests/participation.rs, laws/Medium/Participation.lean
- **параметры:** σ 1.0, μ 0.1, κ 0.05, fixed_cost 0, stock_max 100, stock0 100, inflow 5 и 2, формы 2×2 и 3×3, 400 шагов, энергия особей 1e6 (смертей нет по построению)
- **статус:** `bounded`; **опора:** doc, lean, run
- **свидетельства:** `EXP-CARGO-2132`, [`laws/Medium/Participation.lean`](../laws/Medium/Participation.lean), [`docs/FINDING-2132.md`](FINDING-2132.md)

### C-036

- **утверждение:** Замыкание петли «граница → обмен → производство → граница» в базовом режиме ConstraintClosureNet не установлено, хотя все восемь осей карты стоят на уровне 3. Снятие зависимости моторов (p5, p6, p7) от границы не меняет траекторию ни в одном знаке: при cᶠ_BD ≡ 1.0 (минимум 1.0000 за 2000 шагов) множитель Π cᶠ_needs умножается на единицу, и энергия в обоих прогонах равна 2059.209. Энергия тоже не связывает: минимум 6.81 при старте 5.0 и притоке 2.0 за шаг. Потеря идёт только вперёд по рёбрам needs: выключение единственного производителя катализатора даёт t_loss K = 23, T = 94, R = 94, BD = 145, и ни одно плечо не возвращает повреждение к границе. Критерий живости cᶠ ≥ θ не требует потока: при δ = 0 мир остаётся «жив» все 2000 шагов при нулевых скоростях всех восьми процессов и энергии 0.000, то есть предикат живости допускает замороженный мир так же, как мёртвый мир циклов 1240–1267.
- **охват:** core/src/constraint_dynamics.rs, core/tests/ccn_arms.rs, docs/plans/SPEC-CCN-001.md
- **параметры:** старт основы T = K = R = 1.5 при θ = 0.5, горизонт 2000, δ = 0.03 у T/K/R и 0.02 у BD, food_in 1.0, energy_in 2.0, возврат механизма и sham на шаге 20
- **статус:** `bounded`; **опора:** doc, lean, run
- **свидетельства:** `EXP-CARGO-2133`, [`docs/FINDING-2133.md`](FINDING-2133.md), [`laws/Medium/SaturationInvisibility.lean`](../laws/Medium/SaturationInvisibility.lean)

### C-037

- **утверждение:** Ребро «граница → моторы» в ConstraintClosureNet несёт нагрузку тогда и только тогда, когда граница не насыщена: в насыщенном режиме снятие зависимости моторов от границы даёт ровно нулевое расхождение (2059.209 против 2059.209, бит-в-бит), в напряжённом режиме (δ_BD 0.150, vmax(p4) 0.35, cᵐ_BD(0) 0.90, E_in 0.80, cost ×2) — 0.025993224. Обратное ребро «ремонт → граница» существует и быстрое: шок cᵐ_R × 0.5 на шаге 1 даёт Δcᶠ_BD 0.09609 через шаг и 0.23091 через пять. Но переднее ребро скрыто всегда: Δcᶠ_T = Δcᶠ_K = 0.00000, потому что cᵐ ограничений накапливается без потолка (производство не зависит от cᵐ, износ пропорционален δ·cᵐ), все cᶠ садятся на clamp, и рабочим окном остаётся транзиент из семи шагов (cᶠ_BD по шагам 1…10: 0.705, 0.647, 0.596, 0.591, 0.642, 0.741, 0.872, 1.000, 1.000, 1.000). Поэтому шок cᵐ_R −= 0.20 на шаге 100 не виден вовсе (Δcᶠ_BD = 0.000000), а тот же шок в насыщенном мире невидим и на шаге 1 (0.000000000).
- **охват:** core/src/constraint_dynamics.rs, core/tests/ccn_tension.rs, core/tests/ccn_calib.rs, core/tests/ccn_shock_probe.rs
- **параметры:** напряжённый режим: δ_BD 0.150, vmax(p4) 0.35, cᵐ_BD(0) 0.90, E_in 0.80, cost ×2.0, старт T = K = R = 1.5, горизонт 400; насыщенный режим: δ_BD 0.020, vmax(p4) 0.50, E_in 2.0, cost ×1
- **статус:** `bounded`; **опора:** doc, lean, run
- **свидетельства:** `EXP-CARGO-2134`, [`docs/FINDING-2134.md`](FINDING-2134.md), [`laws/Medium/SaturationInvisibility.lean`](../laws/Medium/SaturationInvisibility.lean)

### C-038

- **утверждение:** Ёмкость основы замыкает петлю в стационаре. При cᵐ(t+1) = cᵐ + P·(1 − cᵐ/K) − δ·cᵐ неподвижная точка равна cᵐ* = P·K/(δ·K + P) и совпадает с замером точно (cᵐ_BD 0.816446 против вывода 0.816446, |Δ|/вывод 0.000000), живость требует P ≥ 0.75·δ·K/(K − 0.75) — порог проверен тремя точками вокруг него (0.26134 ≥ 0.16031 жив; 0.26158 < 0.26719 мёртв; 0.22675 < 0.28688 мёртв), а не-насыщенность требует K < 1. С ёмкостью повреждение передаётся в обе стороны в стационаре: шок cᵐ_R × 0.5 на шаге 100 даёт Δcᶠ_BD 0.010092, Δcᶠ_T 0.000396 и Δcᶠ_K 0.000133, тогда как без ёмкости (K = ∞) тот же шок даёт ровно 0.000000000. Предикат живости, включающий производную величину C = BD·T, делает такой мир мёртвым по построению (C = 0.4923 при живых основаниях 0.62…0.78).
- **охват:** core/src/constraint_dynamics.rs (поле cap), core/tests/ccn_capped.rs, core/tests/ccn_calib4.rs
- **параметры:** K = 0.95, δ_BD 0.045, δ_T = δ_K = δ_R 0.010, vmax(p4) 0.80, vmax(p5,p6,p7) = 0.60/0.60/0.50, E_in 0.80, cost ×2.0, старт на ёмкости, горизонт 300
- **статус:** `bounded`; **опора:** doc, lean, run
- **свидетельства:** `EXP-CARGO-2135`, [`docs/FINDING-2135.md`](FINDING-2135.md), [`laws/Medium/ClosureFixedPoint.lean`](../laws/Medium/ClosureFixedPoint.lean)

### C-039

- **утверждение:** Улучшение в наследуемом признаке возможно, но только за движущейся средой. В мире линии (признак g — доля притока в починку; смерть от распада целости d ≥ 1 или голода e ≤ 0; рождение по порогу энергии; приспособленность измеряется вне динамики) живая полоса равна w/(ρI) ≤ g ≤ 1 − m/I, и в неподвижной среде приспособленность насыщается: 13 → 16 за первые 20 поколений и ноль прироста в следующих сорока (ḡ 0.1483 → 0.2241 → 0.2262 → 0.2271; смертей 5035, рождений 6835). При сдвиге среды w 0.100 → 0.144 за 60 поколений признак идёт за краем (ḡ → 0.2781 при крае 0.288) и приспособленность растёт дальше (13 → 19). При сдвиге w +0.005 за поколение популяция вымирает на 16-м поколении, потому что полоса исчезает при w > I(1 − m/I) = 0.15. Контроль без смертей даёт обратный знак: приспособленность 13 → 11, ḡ 0.1483 → 0.0749. Это не дрейф: рождение остаётся по порогу энергии, а в рост идёт доля (1 − g), поэтому в контроле работает направленный отбор по плодовитости против большого g (поправка цикла 1326, theorems growth_monotone_in_g / wear_band_lower в laws/Medium/LineageBand.lean). При mutation = 0 улучшение такое же (13 → 16), значит оно одноразовое, из запаса стартовой вариации, а не накопительное.
- **охват:** core/src/lineage.rs, core/tests/ccn_evolution.rs, core/tests/ccn_calib5.rs
- **параметры:** I 0.50, w 0.100, m 0.350, ρ 1.0, wear_shock 0.020, порог рождения 1.20, цена ребёнка 0.40, потолок 2000, мутация 0.020, старт 200 особей g = 0.15 ± 0.15, поколение 20 шагов, горизонт 60 поколений, испытание I 0.20 / w 0.110 / m 0.020 на 400 шагов
- **статус:** `bounded`; **опора:** doc, lean, run
- **свидетельства:** `EXP-CARGO-2136`, [`docs/FINDING-2136.md`](FINDING-2136.md), [`laws/Medium/LineageBand.lean`](../laws/Medium/LineageBand.lean), [`docs/FINDING-2137.md`](FINDING-2137.md)

### C-040

- **утверждение:** Время жизни в испытании `Lineage::assay_steps` имеет закрытую форму. Износ в испытании детерминирован (`wear_shock = 0`), поэтому урон за шаг равен `Δ(g) = 0.110 − 0.20·g`, и смерть наступает на шаге `assay(g) = ⌈1/Δ(g)⌉`; при `g < 0.9` голод не наступает, значит вся смерть идёт по целости. Формула воспроизводит пять записанных наблюдений `FINDING-2136` без подгонки: `ḡ 0.1483 → 13`, `0.2241 → 16`, `0.2262 → 16`, `0.2271 → 16`, `0.2781 → 19`. Следствие: плато `16` в плече `A` — не потолок мутации, а значение формы при равновесном `ḡ ≈ 0.224`; насыщение происходит в признаке (отбор по плодовитости против большого `g` при смерти от целости ниже края `w/(ρI)`), а `assay` лишь показывает его. Оптимум самой формы (`g → 0.9`, `assay → 200`) лежит вне живого множества, поэтому `assay` — измерение, а не приспособленность мира.
- **охват:** core/src/lineage.rs (assay_steps, Env intake 0.20 / wear 0.110 / maint 0.020 / repair_rate 1.00), core/tests/ccn_evolution.rs (плечи A, B, C, D, E)
- **параметры:** I_a = 0.20, w_a = 0.110, m_a = 0.020, ρ = 1.00, wear_shock = 0, горизонт 200
- **статус:** `bounded`; **опора:** artifact, doc, run
- **свидетельства:** `EXP-CARGO-2136`, [`docs/FINDING-2139.md`](FINDING-2139.md), `checks/assay_closed_form.py`

### C-041

- **утверждение:** Порог вторжения следует из участия и несёт множитель `σ`. При полноте `s* = inflow/(inflow + herd)`, где `herd = σ·P`, маржа мутанта `σ·p·s* − u` положительна тогда и только тогда, когда `herd < σ·inflow·(p/u − 1/σ)`; в этой точке маржа равна нулю, то есть граница вторжения совпадает с порогом `Participation.herd_threshold`. Больший признак при том же стаде даёт строго больший доход, а при большем стаде маржа строго ниже. Внешняя формула без множителя `σ` совпадает с выведенной только при `σ = 1` (случай замера: `P_crit = 75` при `inflow 5, p/u 16`); при `σ = 0.5` выведенная граница равна `37.5` против `75` у формулы без `σ`.
- **охват:** laws/Medium/Participation.lean (fullness, herd_sets_the_condition, herd_threshold), laws/Medium/Invasion.lean
- **параметры:** σ = 1, inflow = 5, p/u = 16 (замер); предсказание при σ = 0.5: herd_crit = 37.5
- **статус:** `established`; **опора:** doc, lean, run
- **свидетельства:** [`laws/Medium/Invasion.lean`](../laws/Medium/Invasion.lean), [`docs/FINDING-2140.md`](FINDING-2140.md), `EXP-CARGO-2132`, `EXP-CARGO-2142`, [`docs/FINDING-2142.md`](FINDING-2142.md)

### C-042

- **утверждение:** Производную величину нельзя судить тем же порогом, что основания: из `cᶠ = clamp((cᵐ − θ)/(1 − θ), 0, 1)` следует, что в точке «ровно живое основание» (`cᵐ = θ(2 − θ)`) функциональность равна `θ`, а произведение `cᶠ · cᶠ = θ²` строго меньше `θ` при `0 < θ < 1`. Значит предикат «все `cᶠ ≥ θ`, включая производную `C = cᶠ_BD · cᶠ_T`», объявляет мёртвым мир, все основания которого живы — это строгое сужение живого множества, а не мера осторожности. Числовой свидетель цикла 1320: `(7/10)² = 49/100 < 1/2`. Обратная сторона: базовый предикат не влечёт поток, поэтому `alive ⇒ Σ v > 0` — отдельное требование (`Q-41`).
- **охват:** laws/Medium/Aliveness.lean, laws/Medium/ClosureFixedPoint.lean (cfun, functional_alive_iff), laws/Medium/WitnessFlux.lean
- **параметры:** θ = 0.5 (как в core/src/constraint_dynamics.rs), свидетель 7/10
- **статус:** `bounded`; **опора:** doc, lean, run
- **свидетельства:** [`laws/Medium/Aliveness.lean`](../laws/Medium/Aliveness.lean), [`docs/FINDING-2141.md`](FINDING-2141.md), `EXP-CARGO-2135`

### C-043

- **утверждение:** Полоса `w/(ρI) ≤ g ≤ 1 − m/I` — условие жизни **особи**, а не порог популяции. Прогон: при `ρ = 0.50` полоса пуста, и ни один из 19 проверенных признаков не выживает без рождений (теорема держится), но популяция с рождениями не вымирает — `N = 2000`, `ḡ = 0.163687` (ниже нижнего края `0.40`), смертей `138188`, рождений `139988`. Механизм измерен: новорождённый входит с `d = 0` и успевает родить прежде, чем накопит урон до `1`, поэтому число поддерживается **оборотом** особей, а не долгой жизнью каждой. Прежнее предсказание (`PREREG-LINEAGE-RHO`) об вымирании популяции при пустой полосе **опровергнуто**; в непустой полосе середина живёт (`ρ = 0.68 / 0.70 / 1.00`), а точка ниже нижнего края умирает — то есть теорема верна на своём уровне.
- **охват:** core/tests/lineage_rho_individual.rs, laws/Medium/LineageBand.lean, docs/prereg/PREREG-LINEAGE-RHO-2.md
- **параметры:** I = 0.5, m = 0.35, w = 0.10, wear_shock = 0, mutation = 0.02 (популяция) / 0 (особь), горизонт 60–100 поколений по 20 шагов
- **статус:** `bounded`; **опора:** doc, lean, run
- **свидетельства:** `EXP-CARGO-2143`, [`docs/FINDING-2143.md`](FINDING-2143.md), [`laws/Medium/LineageBand.lean`](../laws/Medium/LineageBand.lean)

### C-044

- **утверждение:** Замыкание петли держится в рабочей точке, а не только в теореме: при производстве P = 0.5 (задано по построению), износе δ = 0.30 и ёмкости K = 1.20 стационар основы равен cᵐ* = P·K/(δK+P) = 0.6976744 с точностью до седьмого знака, функциональность cᶠ* = 0.3953488, поток Σv = 0.5 > 0, дрейф массы в стационаре 0.0. Снятие ребра производителя роняет основу и поток до нуля за 50 шагов — петля не самоподдерживается без ребра. Контроли: silent (P = 0) даёт ноль, specific (δ = 0) садится на ёмкость K, sham без ребра даёт ноль, то есть падение относится к ребру.
- **охват:** core/tests/closure_flow.rs, laws/Medium/ClosureFixedPoint.lean, laws/Medium/LivingDescription.lean
- **параметры:** P = 0.5, δ = 0.30, K = 1.20, θ = 0.5, горизонт 400, среднее по последним 40 шагам
- **статус:** `established`; **опора:** doc, lean, run
- **свидетельства:** [`laws/Medium/ClosureFixedPoint.lean`](../laws/Medium/ClosureFixedPoint.lean), [`docs/FINDING-2152.md`](FINDING-2152.md), `EXP-CARGO-2152`

### C-045

- **утверждение:** Учёт массы в CCN замыкается, если прирост основы ограничен наличным веществом и списывается с него, а износ возвращается в отходы: суммарная масса (вещество + отходы + основа) за шаг меняется ровно на внешний подвод пищи (замер 1.4e-14; теорема mass_step_paid). При этом рабочая точка не смещается: при изобилии пищи стационар прежний cᵐ* = P·K/(δK+P) = 0.6976744, а без оплаты в том же мире масса растёт с 5.0 до 105.2 за 400 шагов при неизменном запасе вещества — «вещество из ничего». У жизни появляется порог по пище: при δ = 0.30 и θ = 0.5 нужно food_in ≥ δ·θ = 0.15; ниже порога стационар равен food_in/δ (при 0.10 это 0.3333333, и мир мёртв, cᶠ = 0).
- **охват:** core/src/constraint_dynamics.rs (Env.pay_base_from_food), core/tests/mass_balance.rs, laws/Medium/MassBalance.lean
- **параметры:** δ = 0.30, K = 1.20, θ = 0.5, P = 0.5 (задано по построению), горизонт 400, среднее по последним 40 шагам
- **статус:** `established`; **опора:** doc, lean, run
- **свидетельства:** [`laws/Medium/MassBalance.lean`](../laws/Medium/MassBalance.lean), [`docs/FINDING-2153.md`](FINDING-2153.md), `EXP-CARGO-2153`

### C-046

- **утверждение:** У линии (наследуемый признак g, приток I, износ w, поддержание m, починка ρ·g·I) есть полоса выживания: энергия не убывает при g ≤ 1 − m/I, урон не растёт при g ≥ w/(ρI), полоса непуста ровно при w ≤ ρ(I − m), иначе вымирание неизбежно (теоремы wear_band_lower, energy_band_upper, band_nonempty_iff, band_empty_iff_extinction). Наибольший запас энергии среди выживающих у g* = w/(ρI) (gstar_is_argmax), но равновесие популяции стоит ВЫШЕ границы: при I = 0.5, w = 0.10, m = 0.35 за 60 поколений медиана g = 0.2282 (сдвиг +0.0282), max g = 0.2992 при границе 0.30; сдвиг не растёт с мутацией (0.0265 / 0.0269 / 0.0282 / 0.0231 при mutation 0 / 0.01 / 0.02 / 0.04), то есть он структурный, а не мутационный груз. При пустой полосе (w = 0.18 > ρ(I − m) = 0.15) популяция вымирает за 33 шага. Испытание (rate = w_a − ρ_a·I_a·g) при g=0.20 даёт 15 шагов, при 0.25 — 17, то есть выносливость растёт с g, а отбор ведёт g вниз: цель отбора и метрика «лучше» указывают в разные стороны.
- **охват:** core/tests/lineage_band.rs, laws/Medium/LineageBand.lean, docs/prereg/PREREG-LINEAGE-BAND.md
- **параметры:** отбор: I = 0.50, w = 0.10, m = 0.35, ρ = 1.00, wear_shock = 0, mutation = 0.02, 60 поколений; испытание: I = 0.20, w = 0.110, m = 0.020, горизонт 40
- **статус:** `established`; **опора:** doc, lean, run
- **свидетельства:** [`laws/Medium/LineageBand.lean`](../laws/Medium/LineageBand.lean), [`docs/FINDING-2154.md`](FINDING-2154.md), `EXP-CARGO-2154`

### C-047

- **утверждение:** Память негативных контролей монотонна (проверенное не исчезает, долг не растёт, а проверка класса из долга уменьшает его строго; утверждение «все известные классы проверены» опровергается одним свидетелем, поэтому bounded-негатив не равен исключению). Робастность к привычному стрессу не даёт безопасности: точка g = 0.2282 при ρ = 1, I = 0.5 выживает при износе w = 0.10 и гибнет при w = 0.13 (нижний край w/(ρI) = 0.26). Измерено: после 60 поколений при w = 0.10 доля особей ниже нового края 0.8920 — почти вся вариация была нейтральна и стала смертельной; скачок износа стоит 206 смертей из 361 за 63 шага, плавный сдвиг того же конечного износа — 42 (путь считается числом); сжатие нейтрального волокна (0.13 − 0.10)/(ρI) = 0.06. Граница применимости названа прогоном: медиана популяции не равна краю — 318 из 400 живых сидят ниже края (обречённые новорождённые), поэтому «популяция приспособилась» по медиане не читается; старт, уже не соответствующий краю, дороже скачка (255 против 206), а согласованный старт при том же износе стоит 8 смертей.
- **охват:** laws/Medium/ImmuneMemory.lean, core/tests/canalization_edge.rs, checks/canalization_edge.py, docs/prereg/PREREG-CANALIZATION-EDGE.md
- **параметры:** I = 0.50, m = 0.35, ρ = 1.00, wear_shock = 0; этап 1: 60 поколений при w = 0.10, старт 60 особей g₀ = 0.25 ± 0.05; этап 2: A — скачок к w = 0.13, B — плавно +0.0005 за шаг
- **статус:** `established`; **опора:** doc, lean, run
- **свидетельства:** [`laws/Medium/ImmuneMemory.lean`](../laws/Medium/ImmuneMemory.lean), [`docs/FINDING-2155.md`](FINDING-2155.md), `EXP-CARGO-2155`

### C-048

- **утверждение:** Вывод о приспособленности популяции зависит от статистики: медиана популяции — не то же, что ядро линии. Определены `edge(w) = w/(rho·I)`, `share(w)` (доля живых с g >= edge), `med_core(w)` (медиана ядра, NaN при пустом ядре). Измерено при I = 0.50, m = 0.35, rho = 1.00, mutation = 0.02, старт 60 особей g0 = 0.25 +- 0.05: в благоприятном режиме (60 поколений при w = 0.10, край 0.20) живых 361, share = 0.8753, med_pop = 0.2282, med_core = 0.2319, разрыв 0.0037 — меньше шага мутации 0.02, статистики неразличимы; после 60 поколений при w = 0.13 (край 0.26) живых 400, share = 0.2025 (81 из 400), med_pop = 0.2412, med_core = 0.2714, разрыв 0.0302 — в 1.5 шага мутации, статистики расходятся. Знак вывода переворачивается ровно на стрессовом плече: полоса выживания там [0.26, 0.30], медиана популяции 0.2412 вне полосы, медиана ядра 0.2714 внутри. Испытание по ядру 18 против 17 по популяции: цена выбора статистики — один шаг, не два. На пустом ядре (w = 0.16, край 0.32 выше потолка признака 0.2992) share = 0, med_core = NaN, испытание 0: статистика не выдумывает число. Граница чтения: часть сита в комфорте уже есть — 45 из 361 живых (0.1247) сидят ниже края 0.20, то есть обречённые новорождённые — свойство мутации, а не стресса. Прежние выводы благоприятного плеча не переписываются (обе медианы внутри полосы), переписывается чтение стрессового плеча из FINDING-2155: «318 из 400 ниже края» относится к популяции, ядро сидит внутри новой полосы.
- **охват:** core/src/lineage.rs (edge, median_g, viable_share, core_median, assay_core), core/tests/lineage_core_share.rs, docs/prereg/PREREG-CORE-SHARE.md
- **параметры:** I = 0.50, m = 0.35, rho = 1.00, wear_shock = 0, mutation = 0.02, 60 особей g0 = 0.25 ± 0.05; этап 1 — 60 поколений при w = 0.10, этап 2 — ещё 60 при w = 0.13; specific — 60 при w = 0.16; испытание вне мира: intake 0.20, wear 0.110, maint 0.020, horizon 200
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** [`docs/FINDING-2156.md`](FINDING-2156.md), `EXP-CARGO-2156`

### C-049

- **утверждение:** Починка описания держит сложность, самоописание — урезает потолок. Определены errFlux μ L = μ·L, maintainable μ r L (μ·L ≤ r), ceiling μ r = r/μ; доказана эквивалентность maintainable μ r L ↔ L ≤ r/μ (μ > 0), то есть условие роста сложности μ·L < repair_G. Без починки удерживается только пустое описание (r = 0 ⇒ L = 0); при μ = 0 потолка нет; рост на один символ возможен ровно тогда, когда запас r − μ·L не меньше цены символа μ; потолок монотонно растёт с мощностью починки и падает с долей ошибок. Если описание обязано кодировать и свою починку (цена κ на символ), поток ошибок становится (μ + κ)·L, удержание равносильно L ≤ r/(μ + κ), потолок строго ниже обычного при κ > 0, а потерянная доля потолка равна κ/(μ + κ) и НЕ зависит от мощности починки r. Quasispecies-якорь: доля верных копий exp(−μ·L) держится выше σ⁻¹ ровно тогда, когда μ·L < ln σ. Числа модели: при μ = 0.02, κ = 0.005, r = 1.2 потолок 60, потолок самоописания 48, потерянная доля 1/5; описание длины 50 удерживается без самоописания и не удерживается с ним.
- **охват:** laws/Medium/HeredityCeiling.lean, docs/FORMULA-HEREDITY-CEILING.md, docs/FINDING-2157.md
- **параметры:** μ — доля ошибочных символов на поколение; L — длина описания; r — мощность починки (снятых ошибок за поколение); κ — цена содержания починки на символ; σ — фактор превосходства мастер-последовательности
- **статус:** `established`; **опора:** doc, formula, lean, run
- **свидетельства:** `F-036`, [`laws/Medium/HeredityCeiling.lean`](../laws/Medium/HeredityCeiling.lean), [`docs/FINDING-2157.md`](FINDING-2157.md), `EXP-CARGO-2157`

### C-050

- **утверждение:** Рост пространства признаков не даёт новизны: при векторном признаке (k каналов, годность — конъюнкция g_i ≥ w_i/(ρI) по всем каналам) и покоординатной мутации ядро пусто уже при k = 2. Измерено при I = 0.50, m = 0.05, ρ = 1.00, mutation = 0.02, старт Σg = 0.25, 120 поколений: k = 1 даёт долю годных 0.9750 (медиана суммы долей 0.2487, запас канала +0.0244), а k = 2, 3, 4, 5 и 10 (дешёвые каналы w = 0.02) дают годных РОВНО 0.0000 при 400 живых: популяция держится рождениями, а не годностью (k = 2: 1495 рождений при 1155 смертях; медианы суммы долей 0.3420 / 0.4066 / 0.4803 / 0.5042 / 0.2536, запас по каналу отрицателен от −0.0151 до −0.0514). Событие роста пространства убивает мир целиком даже при дешёвом канале: add_channel(0.02) после 40 поколений даёт 0 живых, как и add_channel(0.10). Причина названа: мутация покоординатна, шаг 0.02 против порога канала 0.20, а избыток энергии (I(1 − Σg) − m ≈ 0.28 за шаг при пороге рождения 1.20) позволяет размножаться до смерти от урона — r-отбор снимает давление с признака. Следствие: новое умение должно наследоваться как одно описание (D-Q13, F-036), а не как независимые координаты. Побочно: «популяция жива» и «линия годна» расходятся до предела — 400 живых при нуле годных, устойчиво.
- **охват:** core/src/space.rs, core/tests/growing_space.rs, docs/prereg/PREREG-MULTICHANNEL.md
- **параметры:** I = 0.50, m = 0.05, ρ = 1.00, mutation = 0.02, wear_shock = 0, старт 60 особей с Σg = 0.25 (равномерно по каналам), max_population = 400, 120 поколений, сид 2026_1217; плечи k = 1, 2, 3, 4, 5 при w = 0.10, k = 10 при w = 0.02, sham 0.10 + 0.10 против 0.20
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** [`docs/FINDING-2158.md`](FINDING-2158.md), `EXP-CARGO-2158`

### C-051

- **утверждение:** Прежний свидетель динамического замыкания не жив по собственному предикату модели: в мире closure_flow cᶠ по ограничениям T/K/R/BD/C равны 0.3953488 / 0.0000000 / 0.0000000 / 1.0000000 / 0.3953488 при пороге θ = 0.5, поэтому alive_now() = false. Единственный процесс этого мира не имеет ни входов, ни выходов, ни потребностей, ни цены (cost = 0), а энергия насыщена (energy_in = 20), то есть мир проверяет стационар уравнения cᵐ* = P·K/(δK+P), а не самоподдержание. Утверждение C-044 и уровень closure = 3 опирались на проверку формулы; динамическое замыкание этим свидетелем не демонстрируется.
- **охват:** core/tests/closure_alive.rs, core/tests/closure_flow.rs, laws/Medium/LivingDescription.lean
- **параметры:** δ = 0.30, K_cap = 1.20, vmax = 0.50, θ = 0.5, energy_in = 20, все cost = 0, food_in = 0
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** [`docs/FINDING-2159.md`](FINDING-2159.md), `EXP-CARGO-2159`

### C-052

- **утверждение:** Динамическое замыкание продемонстрировано в сети, где каждый процесс зависит от продукта другого: p_food: FOOD→A (объявленный внешний источник), p_T: A→[T] needs K, p_K: A→[K] needs T, p_R: A+BD→[R] needs T,K, p_BD: A→BD needs R; компартмент C = BD × T. При δ = 0.10, ёмкости 4.0, θ = 0.5, пище 2.0 за шаг, энергии 0.15 за шаг при цене 0.05 за оборот и оплаченной основе (pay_base_from_food) мир жив 600 шагов без единого мигания: все cᶠ = 1.000, cᵐ_T = 1.538, x_BD = 1.000 (граница в стационаре), энергия ограничена (36.54). Абляции точны: снятие T или K обнуляет всё (цикл T↔K держит остальное), снятие R оставляет T и K по 1.000 и уносит BD и C, снятие производителя границы уносит BD и C. Внешние потоки проверены: без пищи — смерть, без энергии — смерть (E = 0.917). Наследования и размножения в этой сети нет.
- **охват:** core/tests/closure_selfmaintain.rs, core/src/constraint_dynamics.rs, core/src/constraint_closure.rs
- **параметры:** δ = 0.10, cap = 4.0, θ = 0.5, food_in = 2.0, energy_in = 0.15, cost = 0.05 за оборот, pay_base_from_food = true, старт cᵐ = 2.0, x_A = 2.0, x_BD = 1.0, горизонт 600
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** [`docs/FINDING-2159.md`](FINDING-2159.md), `EXP-CARGO-2160`

### C-053

- **утверждение:** В движке ConstraintClosureNet прежний режим шага (Greedy) рождает вещество при конкуренции за один запас: два процесса, просящие вместе три единицы из пула в одну, оба получают полный оборот, потому что скорости считаются по снимку состояния, а недостачу срезает max(0.0). Измерено: при притоке 20.0 за 20 шагов масса мира выросла на 39.0, то есть 19.0 единиц вещества не оплачены ничем. Порядок процессов причиной не является: перестановка описания не меняет ни массы, ни пулов ни в одном режиме (max(0.0) идемпотентен), поэтому названный аудитом механизм уточнён: дефект даёт снимок скоростей, а не последовательность исполнения. Режим Rationing::Shared нормирует спрос одним для ресурса множителем lambda = min(1, запас/спрос) по веществу, по энергии (за вычетом обязанности поддержания) и по ёмкости основы, и тогда книга сходится: прирост массы равен притоку с расхождением 4.5e-13 за 200 шагов, дележ пропорционален спросу (2.000000000 при спросе 2:1), энергия не уходит в минус и её книга сходится до 0.0e0 на 200 шагах, остаток обязанности поддержания считается, а не прощается. Ёмкость основы перестала срезать доход (made*room уничтожал вещество) и стала четвёртым общим ресурсом. Живой мир замыкания цикла 1346 под честными книгами остаётся живым: 600/600 шагов, все cf = 1.000, недоплата энергии 0, недоплата основы 0.8 за 600 шагов. При этом его книга закрывается только после вычета двух поимённых дефектов: p_R: A + BD -> [R] имеет дефект +1 (BD уходит в основу, но не списывается), p_BD: A -> BD имеет дефект -1 (одна единица A даёт и вещество BD, и основу BD сразу). Тождество проверяется на каждом из 600 шагов до 1e-9: прирост массы = приток - сумма (дефект_i * v_i).
- **охват:** core/src/constraint_dynamics.rs, core/tests/shared_pool.rs, laws/Medium/SharedPool.lean
- **параметры:** дефект: два процесса (1 FOOD -> 1 A и 2 FOOD -> 2 B), food_in = 1.0, energy_in = 0.0, все cost = 0, старт x = [0, 0.5, 0.5, 0.5, 1.0, 0]; замыкание 1346: delta = 0.10, cap = 4.0, theta = 0.5, food_in = 2.0, energy_in = 0.15, cost = 0.05, старт cm = 2.0, x_A = 2.0, x_BD = 1.0, горизонт 600
- **статус:** `established`; **опора:** doc, proof, run
- **свидетельства:** [`docs/FINDING-2161.md`](FINDING-2161.md), [`docs/FINDING-2161.md`](FINDING-2161.md), [`docs/FINDING-2161.md`](FINDING-2161.md), `EXP-CARGO-2161`, [`laws/Medium/SharedPool.lean`](../laws/Medium/SharedPool.lean)

### C-054

- **утверждение:** Существует сеть, у которой дефект массы равен нулю у каждого процесса, и её книга закрывается без вычетов: p_food: FOOD -> A (1:1), p_T: A -> [T] needs K, p_K: A -> [K] needs T, p_R: A + BD -> [R] with loss 1 needs T,K (дефект 2-0-1-1 = 0), p_BD: 2A -> BD needs R (дефект 2-1-0-1 = 0). Измерено при delta = 0.10, cap = 4.0, theta = 0.5, energy_in = 0.15, cost = 0.05, режим Rationing::Shared и оплате основы веществом: дефекты всех пяти процессов нулевые, макс. расхождение книги 4.547e-13 (food_in 2.0) и 5.911e-13 (food_in 2.4) за 600 шагов, недоплата основы нулевая, мир жив 600/600 при cf = [1,1,1,1,1]. Замороженное до прогона предсказание Q-62 (гибель при food_in 2.0 не позже 200-го шага) ОПРОВЕРГНУТО: мир жив все 600 шагов. Причина измерена: предел ставит насос, а не приток — при food_in 1.0, 2.0, 5.0 и 20.0 скорости совпадают (v = [1.0, 0.2, 0.2, 0.2, 0.2], cm_T = 2.0), а излишек пищи копится в пуле (x_FOOD = 14.8 / 314.8 / 1214.8 / 5714.8 за 300 шагов). Контроль: на той же сети с возвращёнными дефектами (+1 у p_R, -1 у p_BD) при равных скоростях дефекты гасятся и книга сходится (0.0), а при одном дефекте p_R расхождение -57.239034 за 300 шагов.
- **охват:** core/tests/closure_closed_book.rs, core/src/constraint_dynamics.rs, laws/Medium/SharedPool.lean
- **параметры:** delta = 0.10, cap = 4.0, theta = 0.5, energy_in = 0.15, cost = 0.05, vmax p_food = 1.0, vmax остальных 0.40, food_in = 1.0/2.0/2.4/5.0/20.0, старт cm = 2.0, x_A = 2.0, x_BD = 1.0, горизонт 600
- **статус:** `established`; **опора:** doc, proof, run
- **свидетельства:** [`docs/FINDING-2162.md`](FINDING-2162.md), [`docs/FINDING-2162.md`](FINDING-2162.md), [`docs/FINDING-2162.md`](FINDING-2162.md), [`docs/FINDING-2162.md`](FINDING-2162.md), [`docs/FINDING-2162.md`](FINDING-2162.md), `EXP-CARGO-2162`, [`laws/Medium/SharedPool.lean`](../laws/Medium/SharedPool.lean)

### C-055

- **утверждение:** Спасение извне отличает ядро организации от производимых частей. На одной сети (дефект книги 0) процесс снимается на 100-м шаге и возвращается на 200-м. Абляция p_R без спасения: мир жил 109/600, cf = [1.0, 1.0, 0.0, 0.0, 0.0] (T и K живы, R, BD, C нет). Возврат p_R на 200-м: работа вернулась на 204-м шаге, мир жил 505/600 и к концу горизонта cf = [1,1,1,1,1] — ребро не коррелирует с жизнью, а возвращает её. Возврат p_T на 200-м НЕ оживляет мир: жил 108/600, возврата не произошло (None), потому что p_T требует работающего K, а K к этому времени погас: цикл T↔K не заводится с одной стороны. Отсюда измеренное определение: ядро организации — это множество частей, абляция которых не спасается возвратом той же части, а части, производимые остатком мира, спасаются. Подача основы T извне (0.20 за шаг, шаги 200..400) возвращает работу на 212-м шаге (189/201 шагов в окне подачи), но после снятия подачи мир гаснет (9/199): внешняя подпитка — костыль, а не ремонт. Sham-контроль (тождественное спасение того же флага) мир не оживляет: жил 108/600, ожил = false.
- **охват:** core/tests/closure_rescue.rs, core/src/constraint_dynamics.rs
- **параметры:** delta = 0.10, cap = 4.0, theta = 0.5, food_in = 2.0, energy_in = 0.15, cost = 0.05, абляция на шаге 100, спасение на 200, внешняя основа C_T = 0.20 на шагах 200..400, горизонт 600
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** [`docs/FINDING-2162.md`](FINDING-2162.md), [`docs/FINDING-2162.md`](FINDING-2162.md), [`docs/FINDING-2162.md`](FINDING-2162.md), [`docs/FINDING-2162.md`](FINDING-2162.md), `EXP-CARGO-2163`

### C-056

- **утверждение:** Организация восстанавливает повреждённые условия собственного восстановления и не восстанавливает отсутствующие. На сети p_food: FOOD→A, p_T: A→[T] needs K, p_K: A→[K] needs T, p_R: A+BD→[R] loss 1 needs T,K, p_BD: 2A→BD needs R (дефект книги 0): повреждение одной части восстанавливается на любой глубине за 1–2 шага, включая полное обнуление основы; совместное повреждение ядра T и K ниже порога theta = 0.5 — поглощающее состояние (пять уровней 0.00…0.40 мертвы, три уровня 1.00/1.20/1.60 живы), то есть бассейн притяжения есть дополнение к {cᶠ_T < theta и cᶠ_K < theta}. Различение измерено одним вмешательством: временная подача основы T извне (0.20 за шаг, шаги 1..200) при ПОВРЕЖДЁННОМ ТЕЛЕ (основы T и K обнулены, процессы целы) заводит цикл, и после снятия подачи мир жив 400/400, все основы вернулись к 2.0; при СНЯТОЙ ЧАСТИ (p_T выключен) та же подача держит работу (200/200 шагов), а после снятия мир гаснет (9/400, все cᶠ = 0). Уточнение C-055: «костыль» относится к отсутствующей части; повреждённое тело восстанавливается полностью, то есть ремонт второго порядка реален, но ограничен поглощающим множеством ядра. Прибор проверен протоколом plant-and-recover: внедрённое повреждение видно (cᶠ_T = 0 при cm_T = 0.40), восстановление видно (шаг 2), sham-повреждение того же размера не видно вовсе.
- **охват:** core/tests/second_order_repair.rs, core/src/constraint_dynamics.rs
- **параметры:** delta = 0.10, cap = 4.0, theta = 0.5, food_in = 2.0, energy_in = 0.15, cost = 0.05, равновесная основа 2.0, повреждение на шаге 100, внешняя основа C_T = 0.20 на шагах 1..200, горизонт 600
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** [`docs/FINDING-2163.md`](FINDING-2163.md), [`docs/FINDING-2163.md`](FINDING-2163.md), [`docs/FINDING-2163.md`](FINDING-2163.md), [`docs/FINDING-2163.md`](FINDING-2163.md), `EXP-CARGO-2164`

### C-057

- **утверждение:** Описание организации стало носителем: линия воспроизводит организацию, а не состояние. Описание (шесть процессов, пять ограничений, L = 46 символов = 6·n_procs + 2·n_edges) копируется с ценой 0.92 вещества и 0.23 энергии, потомок получает только описание и его массу, машинерию собирает сам: основатель собирается за 58 шагов, потомки — за 15, профиль (cᵐ и скорости, среднее по окну после транзиента) совпадает у первого потомка и у четырнадцатого поколения до 0.000000, тогда как изменение одного vmax видно тем же прибором как 0.595238. Без ремонта описания (r = 0, μ = 0.02 на символ) линия кончается на восьмом поколении, с тремя копиями и большинством — проходит 50 поколений. Sham-описание (переставленные needs) не собирается вовсе (cᶠ = 0 через 200 шагов), а то же sham с подаренной машинерией живёт 200/200: различается сборка, а не жизнеспособность текста. Без цены копирования книга массы линии не сходится ровно на массу описания за рождение (11.96 за 13 рождений = 0.92 на рождение). Предикат сборки (достижимость по ограничениям и по веществу вместе) точен как необходимое условие: из 200 испорченных описаний ложных «не соберётся» ноль; ложные «соберётся» (восемь) все несут порчу скорости, у семи из восьми испорчен насос p_food. Снятие процесса с пустым needs после сборки мир не убивает (400/400 шагов): пустая машинерия поглощающа, поэтому семя нужно только для входа в сборку.
- **охват:** core/src/genome.rs, core/tests/reproduction.rs, laws/Medium/Reproduction.lean
- **параметры:** θ = 0.5, cap = 8.0, food_in = 2.0, energy_in = 0.15, cost = 0.05, degrade = 0.10, m_sym = 0.02, e_sym = 0.005, копий описания 3, μ = 0.02 (и 0.05 в P7), потолок бюджета сборки 200 шагов, горизонты 4000 и 15000 шагов
- **статус:** `established`; **опора:** doc, lean, run
- **свидетельства:** [`docs/FINDING-2164.md`](FINDING-2164.md), [`docs/FINDING-2164.md`](FINDING-2164.md), [`docs/FINDING-2164.md`](FINDING-2164.md), [`docs/FINDING-2164.md`](FINDING-2164.md), [`docs/FINDING-2164.md`](FINDING-2164.md), [`docs/FINDING-2164.md`](FINDING-2164.md), [`docs/FINDING-2164.md`](FINDING-2164.md), `EXP-CARGO-2165`, [`laws/Medium/Reproduction.lean`](../laws/Medium/Reproduction.lean)

### C-058

- **утверждение:** Различие в описании стало причиной различия в воспроизводстве без функции приспособленности. Среда одна на всех: пул вещества с притоком 8.0 за шаг, личного притока нет, тело умершего возвращается в пул. Две породы описания различаются одним скаляром при одинаковой длине (L = 46, значит одинаковая цена): A — насос p_food.vmax = 1.0, B — 0.5. В 20 независимых прогонах смеси A+B 3:3 по 1500 шагов доля A равна 1.000 и фиксация наступает в 20 прогонах из 20, а в нулевом контроле — смеси двух одинаковых описаний — средняя доля 0.500 и фиксация в 3 из 20. Нулевой контроль поймал дефект постановки: до перемешивания порядка организмов доля первого вида была 0.657 при одинаковых описаниях, то есть преимущество давала очередь на рождение, а не сеть. Цена наследия на общем пуле — арифметика: с ценой пул отдаёт детям ровно столько, сколько берёт (разница 0.000e0), без цены отдаёт 0.920000 на рождение из ничего. Два замороженных предсказания опровергнуты по одной причине: пул не связывает (численность 18 при потолке счёта 20 и полном пуле 8700.068; отношение рождений с ценой и без 1.000), поэтому ёмкость из потока не измерена, а книга мира в этом режиме течёт (-1.437e4 за 3000 шагов при pay_base_from_food = true).
- **охват:** core/tests/shared_lineage.rs, core/src/genome.rs
- **параметры:** приток 8.0 за шаг на пул, θ = 0.5, cap = 8.0, energy_in = 0.15, cost = 0.05, degrade = 0.10, m_sym = 0.02, e_sym = 0.005, копий описания 3, μ = 0.02, ремонт большинством r = 1, потолок счёта 20, горизонты 600 и 1500 и 3000 шагов, 20 повторностей на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2165.md`](FINDING-2165.md), [`docs/FINDING-2165.md`](FINDING-2165.md), [`docs/FINDING-2165.md`](FINDING-2165.md), [`docs/FINDING-2165.md`](FINDING-2165.md), [`docs/FINDING-2165.md`](FINDING-2165.md)

### C-059

- **утверждение:** Поток связывает книгу экологии, но не численность. В общем пуле (приток 8.0 за шаг, основа не платится из вещества, рождение требует капитала x_FOOD ≥ масса + 4.0) книга сходится: невязка «пул плюс все организмы минус приток» равна 2.965e-10 за 3000 шагов — впервые закрывается книга не одной линии, а экологии. Но численность ставят не поток и не потолок счёта (24): организмов 2, рождений 22, смертей 22, а в пуле остаётся 18124.080 неиспользованного вещества, потому что приём организма ограничен мощностью насоса (1.0 за шаг), а не богатством среды. Насос ровно покрывает собственный оборот описания, излишка нет, и второго организма содержать не из чего. Отсюда два опровергнутых предсказания по одной причине: N* в [7, 9] не достигнут (измерено 2) и цена наследия не видна в рождениях (23 против 23, отношение 1.000), хотя сама цена считается точно (0.920000 на рождение без цены, ноль разницы с ценой). Отбор по описанию при этом стал чище: 20 прогонов из 20 фиксируют быстрое описание, а нуль из двух одинаковых описаний стоит ровно по центру во всех двадцати прогонах (средняя доля 0.500, фиксаций 0).
- **охват:** core/tests/shared_lineage.rs, core/src/constraint_dynamics.rs
- **параметры:** приток 8.0 на пул, θ = 0.5, cap = 8.0, energy_in = 0.15, cost = 0.05, degrade = 0.10, pay_base_from_food = false, m_sym = 0.02, e_sym = 0.005, копий 3, μ = 0.02, r = 1, потолок счёта 24, капитал рождения 4.0, горизонты 600/1500/3000, 20 повторностей
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2166.md`](FINDING-2166.md), [`docs/FINDING-2166.md`](FINDING-2166.md), [`docs/FINDING-2166.md`](FINDING-2166.md), [`docs/FINDING-2166.md`](FINDING-2166.md)

### C-060

- **утверждение:** Излишек в описании — рычаг, но ёмкости из потока не даёт. Удвоение насоса (p_food.vmax 1.0 → 2.0) при той же длине описания и той же цене даёт за 1500 шагов 104 рождения против 23 и 24 организма против нуля, то есть излишек существует и оплачивает воспроизводство. Но предсказание «численность растёт с притоком и не касается потолка» опровергнуто: при потолке счёта 96 численность 4 при притоке 4 и 96 при притоках 16 и 64, в пуле при притоке 16 остаётся 9263.710 невыбранного вещества. Связывает учётная граница, потому что энергия выдаётся каждому организму отдельно (0.15 за шаг) и растёт вместе с числом организмов. По той же причине цена наследия при насыщении невидима: 356 рождений с ценой против 352 без цены (отношение 0.989). Отдельно закрыта книга мира: у каждой недостающей граммы теперь есть имя. При оплате основы из вещества невязка −2.073e2 равна отданной основе 207.275090 до 3.695e-13, из которой машинерия получила 191.686363, а недоплата названа 15.588727. И порча описаний создаёт сети, не сохраняющие массу: при порче 0.02 невязка 2.525839e2 равна дефекту описаний 2.525839e2 с обратным знаком (остаток 3.794e-11), а при точном копировании невязка 2.058e-11 и дефект 0.000000e0. Ноль дефекта — не свойство основателя, а инвариант, которого геномная алгебра не сохраняет.
- **охват:** core/tests/shared_lineage.rs, core/src/constraint_dynamics.rs
- **параметры:** приток 4/8/16/32/64, θ = 0.5, cap = 8.0, energy_in = 0.15, cost = 0.05, degrade = 0.10, m_sym = 0.02, e_sym = 0.005, копий 3, μ = 0.02 и μ = 0, r = 1, потолки счёта 24 и 96, капитал рождения 4.0, горизонты 1200/1500/2000/300
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2167.md`](FINDING-2167.md), [`docs/FINDING-2167.md`](FINDING-2167.md), [`docs/FINDING-2167.md`](FINDING-2167.md), [`docs/FINDING-2167.md`](FINDING-2167.md), [`docs/FINDING-2167.md`](FINDING-2167.md)

### C-061

- **утверждение:** Ёмкость ставит наименьший поток, и это впервые измерено ниже потолка счёта. Когда энергия приходит из общего пула (приток J на всех, тот же дележ по спросу, что и у вещества), численность за 2000 шагов равна 2 при J = 0.15, 9 при J = 0.6 и 8 при J = 2.4, причём в последнем случае в пуле энергии остаётся 1627.700 невыбранной: при богатой энергии ограничением стало вещество, а не энергия. Отсюда закон минимума: при J = 2.4 и притоке вещества 8.0 численность 8, при том же J и притоке вещества 32.0 — 68, а при бедной энергии 0.6 и том же богатом веществе 32.0 — 11. То есть ёмкость растёт, когда поднимается наименьший поток, и не растёт, когда поднимается не он. Книга энергии при этом сходится: при J = 0.6 за 800 шагов выдано 480.000000, потрачено 467.599401, изменение энергии 12.400599 совпадает с ожиданием до 1.465e-12. Это стало возможно после одного исправления: тело ребёнка оплачивает родитель, а энергия умершего тела записывается как потраченная. Исправление сместило числа плеч с рождениями (дефект описаний 2.525839e2 → 2.486170e2, рождения при насыщении 356 против 352 → 331 против 350), но структура выводов C-060 сохранилась.
- **охват:** core/tests/shared_lineage.rs, core/src/constraint_dynamics.rs
- **параметры:** общий пул энергии: J = 0.15/0.6/2.4, приток вещества 8.0/32.0, θ = 0.5, cap = 8.0, cost = 0.05, degrade = 0.10, m_sym = 0.02, e_sym = 0.005, копий 3, μ = 0.02, r = 1, потолок счёта 96, капитал рождения 4.0, горизонты 2000 и 800
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2168.md`](FINDING-2168.md), [`docs/FINDING-2168.md`](FINDING-2168.md), [`docs/FINDING-2168.md`](FINDING-2168.md), [`docs/FINDING-2168.md`](FINDING-2168.md)

### C-062

- **утверждение:** Цена наследия видна там, где ёмкость ставит поток, и её величина измерена двумя способами. При общем пуле энергии J = 0.6 и притоке вещества 8.0 (потолок счёта 96, горизонт 2000 шагов) с ценой описания держится 9 организмов и 206 рождений, без цены — 11 организмов и 203 рождения: отношение численностей 1.222 при пороге 1.2. Рождения почти равны (206 против 203), то есть сдвиг даёт цена капитала рождения, а не множитель темпа. Второй способ строже: невязка книги без цены равна ровно массе снятых описаний — 0.920000 на рождение (186.760 на 203 рождения) до 1.032e-11, а остальная часть невязки есть уже названный дефект описаний от порчи (−347.790132); с ценой невязка 5.789e1 равна дефекту −57.885001 до 1.697e-11. Отбор по описанию при связанном потоке держится: десять прогонов смеси A (насос 1.0) и B (насос 0.5) 3:3 дают долю A 1.000 при нулевом контроле A+A2 0.446, то есть прошлые 20/20 из C-058 не были свойством насыщения счёта. Но различие между A и B — один скаляр, поэтому отбор по структуре сети этим не измерен.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** общий пул энергии J = 0.6, приток вещества 8.0, θ = 0.5, cap = 8.0, cost = 0.05, degrade = 0.10, m_sym = 0.02 и 0.0, e_sym = 0.005, копий 3, μ = 0.02, r = 1, потолок счёта 96, капитал рождения 4.0, горизонт 2000, 10 повторностей
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2169.md`](FINDING-2169.md), [`docs/FINDING-2169.md`](FINDING-2169.md), [`docs/FINDING-2169.md`](FINDING-2169.md)

### C-063

- **утверждение:** Структура видна только там, где производство основы ограничивает. Две породы равной длины (L = 46), с одинаковым числом рёбер (5), одинаковым набором шести процессов и одинаковым насосом различаются только распределением этих пяти рёбер: у разделения основу T делают два процесса, у общего производителя — один, а удвоение уходит на K. При износе основы 0.1 и связанном потоке (J = 0.6, вещество 8.0, потолок 96) разделение даёт 7 организмов и 108 рождений, общий производитель 8 и 120, то есть преимущества нет, а смесь 3:3 в десяти прогонах даёт долю 0.743 при нуле 0.446 — это дрейф, а не отбор. При износе 0.4 те же пять рёбер дают 13 организмов и 157 рождений против 9 и 114: когда производство основы связывает, структура решает. Причина подтверждена сбитым производителем после сборки: у разделения основа T держится ещё 743 шага и остаётся 6 организмов при 39 рождениях, у общего производителя — 0 шагов и 0 организмов. Отдельно назван отказ прибора: выключение p_seed до сборки убивает обе породы на шаге 0, потому что p_seed — единственный процесс без зависимостей, с которого начинается сборка.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** деградация основы 0.1 и 0.4, J = 0.6, приток вещества 8.0, θ = 0.5, cap = 8.0, cost = 0.05, m_sym = 0.02, e_sym = 0.005, копий 3, μ = 0.02, потолок счёта 96, горизонты 2000 и 800, 10 повторностей
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2170.md`](FINDING-2170.md), [`docs/FINDING-2170.md`](FINDING-2170.md), [`docs/FINDING-2170.md`](FINDING-2170.md), [`docs/FINDING-2170.md`](FINDING-2170.md)

### C-064

- **утверждение:** Наследуемая перестройка рёбер существует, но в этой архитектуре не закрепляется, и причина физическая, а не ценовая. Старт — Bottle (основа T от одного производителя), метрика — суммарная кратность рёбер к основе T. Вариация есть: при одной копии и снятом ремонте за 3000 шагов записано 20 порч рёбер, максимальная кратность достигала 2, рождений 268, смертей 257. Закрепления нет: при износе 0.4 живых 8 при доле двойного производителя 0.000 и средней кратности 1.000, при износе 0.1 живых 11 при тех же 0.000 и 1.000; и с тремя копиями при полном ремонте, и с одной копией без ремонта (12 организмов при 0.4, 14 при 0.1). Причина проверена посадкой варианта: двойная основа от одного процесса даёт 0 организмов и 0 рождений при длине описания 44, тогда как разделение даёт 13 организмов и 157 рождений при длине 46 — то есть недопустимая сеть даже дешевле в копировании, но не собирается, а дефект её описания отрицателен (−54.591777 за прогон). Отсюда же дефект модели цены: n_edges считает записи, а не кратности, поэтому удвоенная кратность ребра не оплачивается описанием. Книга мира при этом сходится: при износе 0.4 невязка 181.605939 равна дефекту −181.605939 до 2.913e-11.
- **охват:** core/tests/shared_lineage.rs, core/src/genome.rs
- **параметры:** старт Bottle, износ основы 0.4 и 0.1, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, cost = 0.05, m_sym = 0.02, e_sym = 0.005, копий 3 и 1, ремонт 1.0 и 0.0, μ = 0.02, потолок счёта 96, горизонты 3000 и 2000
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2171.md`](FINDING-2171.md), [`docs/FINDING-2171.md`](FINDING-2171.md), [`docs/FINDING-2171.md`](FINDING-2171.md), [`docs/FINDING-2171.md`](FINDING-2171.md), [`docs/FINDING-2171.md`](FINDING-2171.md)

### C-065

- **утверждение:** Цена описания считает объявленную основу, допустимая перестройка рёбер физически корректна, но предсказанная раскладка не закрепляется. Длина описания теперь L = 6·n_procs + 2·Σ q: у разделения записей 5, сумма кратностей 5, длина 46; у двойной основы записей 4, сумма кратностей 5, длина тоже 46, тогда как счёт по записям дал бы 44 — то есть исправление снимает скидку, а не вводит штраф (предсказание «48 против 46» опровергнуто). Недопустимая сеть по-прежнему не собирается: 0 организмов и дефект −54.591777 за 2000 шагов. Перенос ребра между ограничениями при неизменной сумме кратностей книгу не рвёт: при износе 0.4 невязка 9692.712842 равна дефекту −9692.712842 до 1.364e-10, при износе 0.1 — 7649.299438 против −7649.299438 до 2.583e-10. Но раскладка, которая в C-063 была лучше, не занимает популяцию: доля организмов с двумя записями у основы T равна 0.059 при износе 0.4 (17 живых) и 0.000 при 0.1 (13 живых); из 17 организмов 15 сохраняют стартовую раскладку Bottle, один имеет слитые основы R и BD, один — раскладку A. Численность 17 против 8 у той же породы без перестройки (C-063) перестройке не приписывается: пятнадцать из семнадцати несут стартовую раскладку, значит источник роста — порча процессов, и её надо отделить.
- **охват:** core/src/genome.rs, core/tests/shared_lineage.rs
- **параметры:** цена L = 6·n_procs + 2·Σ q; старт Bottle и Double; износ основы 0.4 и 0.1; J = 0.6; вещество 8.0; θ = 0.5; cap = 8.0; m_sym = 0.02; e_sym = 0.005; копий 1; ремонт 0; μ = 0.02; потолок счёта 96; горизонты 3000 и 2000
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2172.md`](FINDING-2172.md), [`docs/FINDING-2172.md`](FINDING-2172.md), [`docs/FINDING-2172.md`](FINDING-2172.md), [`docs/FINDING-2172.md`](FINDING-2172.md), [`docs/FINDING-2172.md`](FINDING-2172.md)

### C-066

- **утверждение:** Рост численности в линии даёт порча описаний, а не структура. Разделение частот (mu_proc для символов процессов, mu_edge для переноса рёбер) при износе 0.4 за 3000 шагов даёт: только рёбра — 7 организмов, 166 рождений, доля дефектных описаний 0.000 и дефект 0.000000; только процессы — 14 организмов, 293 рождения, доля дефектных 1.000 и дефект −9034.309451; оба — 17 организмов, 251 рождение, доля 1.000 и дефект −9692.712842. То есть перенос рёбер сам по себе численность не меняет (7 при базовой 8) и массу сохраняет точно, а двукратный рост даёт порча процессов, причём все живые организмы в этом плече несут ненулевой поэлементный дефект массы: рост идёт от описаний, создающих вещество из ничего. Книга во всех трёх плечах сходится с названным дефектом: остатки 1.432e-11, 2.547e-10 и 1.364e-10. Отсюда рабочее правило: рост считается структурным только при mu_proc = 0 и нулевом дефекте описаний; прежнее наблюдение 17 против 8 в C-065 было эксплуатацией дефекта, а не организацией.
- **охват:** core/src/genome.rs (copy_with_two_rates), core/tests/shared_lineage.rs
- **параметры:** старт Bottle, износ основы 0.4, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, m_sym = 0.02, e_sym = 0.005, копий 1, ремонт 0, частоты mu_proc и mu_edge по 0.02 или 0, потолок счёта 96, горизонт 3000
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2173.md`](FINDING-2173.md), [`docs/FINDING-2173.md`](FINDING-2173.md), [`docs/FINDING-2173.md`](FINDING-2173.md), [`docs/FINDING-2173.md`](FINDING-2173.md)

### C-067

- **утверждение:** Перенос рёбер нейтрален: при выключенной порче процессов структура блуждает, а не отбирается. Износ основы 0.4, mu_proc = 0, mu_edge = 0.02, 3000 шагов: пять seed’ов дают доли организмов с двумя записями у основы T 0.000, 0.700, 0.000, 0.440, 0.140 (средняя 0.257 ± 0.274), а при износе 0.1 — 0.430, 0.000, 0.000, 0.100, 0.670 (средняя 0.239 ± 0.265). Различие средних 0.018 меньше разбросов, поэтому режимы неразличимы, а один прогон давал ложную картину: 0.000 при 0.4 против 0.429 при 0.1. Численность при износе 0.4 с переносом 7 организмов и 166 рождений, без переноса 9 и 160; по пяти повторностям 7, 10, 9, 9, 7 против 9, то есть преимущества нет. Зато книга в этом режиме точная: дефект описаний 0.000000000 в обоих плечах, невязка 1.432e-11 с переносом и −1.933e-11 без него — перенос ребра между ограничениями не создаёт и не уничтожает массу ни на грамм. Отсюда ответ на Q-79: в этой архитектуре структурной эволюции нет даже в чистом измерении, и это ответ мира, а не отсутствие прибора.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, износ основы 0.4 и 0.1, mu_proc = 0, mu_edge = 0.02 и 0, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, m_sym = 0.02, e_sym = 0.005, потолок счёта 96, горизонт 3000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2174.md`](FINDING-2174.md), [`docs/FINDING-2174.md`](FINDING-2174.md), [`docs/FINDING-2174.md`](FINDING-2174.md), [`docs/FINDING-2174.md`](FINDING-2174.md), [`docs/FINDING-2174.md`](FINDING-2174.md)

### C-068

- **утверждение:** Снятие зависимостей не закрепляется, и причина нейтральности структуры названа: доля организма в общем пуле пропорциональна demand(), а demand() возвращает net.processes[0].vmax, то есть мощность насоса, без учёта needs и f_j. Поэтому темп внутренних процессов и структура на долю не влияют. Измерено при mu_proc = 0, mu_edge = 0, mu_needs = 0.02, 3000 шагов, старт Bottle с четырьмя записями needs: среднее число зависимостей 2.778, 3.750, 3.143, 2.778, 3.667 (среднее 3.223) при износе 0.4 и 3.125, 2.556, 2.333, 3.889, 3.667 (среднее 3.114) при износе 0.1, доля организмов без зависимостей 0.000 в обоих режимах при старте 4. Различие средних 0.109 меньше разброса, численность 9, 8, 7, 9, 9 против 8, 9, 9, 9, 9. Снятие зависимости обязано повышать темп (v = vmax·Π cᶠ), то есть это направленная вариация, и она всё равно не даёт потомства. Дефект описаний при этом 0.000000000, книга сходится. Отсюда: нейтральность структуры в этой архитектуре — свойство правила дележа, а не организации, и все прежние отрицательные результаты по структуре (C-064, C-067) объясняются одним механизмом, а не набором частных причин.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ основы 0.4 и 0.1, mu_proc = 0, mu_edge = 0, mu_needs = 0.02, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, m_sym = 0.02, e_sym = 0.005, потолок счёта 96, горизонт 3000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2175.md`](FINDING-2175.md), [`docs/FINDING-2175.md`](FINDING-2175.md), [`docs/FINDING-2175.md`](FINDING-2175.md)

### C-069

- **утверждение:** Правило дележа общего пула — не свободный параметр модели, а условие существования: оно одновременно задаёт ландшафт отбора и порог выживания. Замена делителя с мощности насоса (vmax) на пропускную способность (demands()[0] = vmax·min(1, E/10)·Π cᶠ) при неизменном пуле уменьшает выдачу каждому, и воспроизводство прекращается: при износе 0.4 организмов 0, 0, 0, 0, 0 в пяти повторностях (вымирание), при износе 0.1 — организмов 1, 1, 1, 1, 1 и рождений 0, 0, 0, 0, 0 за 3000 шагов при среднем числе зависимостей ровно 4.000 (старт 4, изменения нет). Контроль на том же seed’е воспроизводит 1362 точно: дележ по насосу даёт среднее 3.223 и организмов 9, 8, 7, 9, 9. Дефект описаний 0.000000000 во всех плечах: смена правила дележа учёт массы не трогает. Отсюда: предсказание «при дележе по пропускной способности структура станет видимой» опровергнуто, механизм C-068 в чистом виде не проверен (опыт менял распределение и величину одновременно), а корректная постановка требует нормировки выдачи.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ основы 0.4 и 0.1, mu_proc = 0, mu_edge = 0, mu_needs = 0.02, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, m_sym = 0.02, e_sym = 0.005, потолок счёта 96, горизонт 3000, пять seed’ов на режим, флаг throughput_ration
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2176.md`](FINDING-2176.md), [`docs/FINDING-2176.md`](FINDING-2176.md), [`docs/FINDING-2176.md`](FINDING-2176.md), [`docs/FINDING-2176.md`](FINDING-2176.md)

### C-070

- **утверждение:** В этой обстановке связывает энергия, а не вещество: из 3000 шагов дележ энергии был связывающим (λ_E < 1) на 2675 шагах, а дележ вещества — на 0 шагах, в обоих плечах. Поэтому объяснение C-068 снимается: доля в веществе считается по vmax насоса, но вещество не является дефицитом, и различие долей вдвое (demands()[0]/vmax от 0.2525 до 0.5095 у организмов одного плеча) ничего не меняет. Прямая проверка: при нормированном дележе по пропускной способности (сумма спроса приведена к насосной, меняется только распределение) структура совпадает с контролем до третьего знака — среднее число зависимостей 3.223 и организмы 9, 8, 7, 9, 9 в обоих плечах, доля без зависимостей 0.000, — хотя оборот вырос (рождений 178.0 против 160, +11.3%), и книга остаётся точной (дефект 0.000000000). Связывающий ресурс — энергия, и её спрос считается так же слепо: energy_demand() = Σ cost_i·vmax_i + Σ maint_j·cᵐ_j, без needs и f_j. Исправленная формулировка: причиной невидимости структуры может быть только дележ связывающего ресурса, то есть энергии, и это ещё не проверено.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_proc = 0, mu_edge = 0, mu_needs = 0.02 и 0, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, m_sym = 0.02, e_sym = 0.005, потолок счёта 96, горизонт 3000, пять seed’ов на режим, флаг normalise_ration
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2177.md`](FINDING-2177.md), [`docs/FINDING-2177.md`](FINDING-2177.md), [`docs/FINDING-2177.md`](FINDING-2177.md), [`docs/FINDING-2177.md`](FINDING-2177.md)

### C-071

- **утверждение:** Дележ связывающего ресурса по структуре не делает структуру выбираемой: при спросе на энергию вида Σ cost·vmax·Π cᶠ с нормировкой суммы к прежней доля организмов без зависимостей остаётся 0.000 в пяти повторностях из пяти, а среднее число зависимостей не падает, а растёт — 3.759 против 3.223 в контроле при разбросе того же порядка. Это не артефакт вымирания и не артефакт несвязывающего ресурса: популяция жива (10, 10, 10, 10, 10 организмов и 178 рождений в контрольном плече без порчи), энергия связывает 2599, 2655, 2660, 2596, 2660 шагов из 3000, дефект описаний 0.000000000 во всех плечах. Вместе с C-068, C-069 и C-070 это означает, что все четыре канала дележа — вещество по vmax, вещество по f_j, нормированное вещество и структурная энергия — исчерпаны как объяснение невидимости структуры. Остаётся рождение: кто, когда и при каком условии получает потомство.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_proc = 0, mu_edge = 0, mu_needs = 0.02 и 0, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, m_sym = 0.02, e_sym = 0.005, потолок счёта 96, горизонт 3000, пять seed’ов на режим, флаги structure_energy, normalise_energy
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2178.md`](FINDING-2178.md), [`docs/FINDING-2178.md`](FINDING-2178.md), [`docs/FINDING-2178.md`](FINDING-2178.md), [`docs/FINDING-2178.md`](FINDING-2178.md)

### C-072

- **утверждение:** Рождение в этой модели задаётся таймером, а не экономикой организма: из шести клапанов рождения срабатывает только пауза между делениями, а cap, pool, food и energy не срабатывают ни разу. Измерено при порче needs 0.02, износе 0.4 и пяти seed’ах: счёт отказов в контроле даёт cap 0, pool 0, food 0, energy 0 против cooldown 7424 на пять прогонов, а расслабление каждого из четырёх экономических клапанов вчетверо даёт точно те же траектории — среднее число зависимостей 3.223, доля без зависимостей 0.000, рождений 178.0, организмы 9, 8, 7, 9, 9, дефект описаний 0.000000000. Единственный работающий клапан структуру не различает: он считает шаги, а не работу. Расслабление паузы с 40 до 10 шагов даёт рождения 37, 209, 37, 37, 37 и популяции 0, 8, 0, 0, 0, то есть пауза — условие выживания, а не настройка. Отсюда: структура невидима не из-за политики дележа и не из-за «неправильного» критерия рождения, а потому что рождение не зависит от произведённого потока вовсе — экономика определяет, кто выживет, но не кто оставит потомство. Счётчик отказов как мера узкого места опровергнут: он считает время пребывания в ожидании, поэтому «доминирующий клапан» получается по построению.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_proc = 0, mu_edge = 0, mu_needs = 0.02, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 40, запас вещества 4.0, запас энергии 2.0, горизонт 3000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2179.md`](FINDING-2179.md), [`docs/FINDING-2179.md`](FINDING-2179.md), [`docs/FINDING-2179.md`](FINDING-2179.md), [`docs/FINDING-2179.md`](FINDING-2179.md)

### C-073

- **утверждение:** Пока пауза между делениями является таймером, рождение не может реагировать на работу, какую бы переменную в него ни поставить. Измерено при порче needs 0.02, износе 0.4, паузе 40 и пяти seed’ах: замена клапана «запас вещества x[FOOD] ≥ масса + 4» на «произведённый избыток surplus = Σ(base_made − maint) ≥ масса + 4» даёт точно те же траектории, что контроль — среднее число зависимостей 3.223, доля без зависимостей 0.000, рождения 180, 180, 181, 176, 173 (среднее 178.0), организмы 9, 8, 7, 9, 9, дефект описаний 0.000000000; плечо без порчи даёт организмы 9, 9, 9, 9, 9 и рождения 160. Отсюда: оба клапана не связывают (C-072), темп задаёт таймер, и проверка «рождение по работе» требует снять паузу как темп, оставив её только защитой от мгновенного деления. Это тот же урок, что нулевой результат на несвязывающем ресурсе в Q-82: сравнивались два выражения, которые никогда не различаются.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_proc = 0, mu_edge = 0, mu_needs = 0.02 и 0, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 40, запас вещества 4.0, запас энергии 2.0, горизонт 3000, пять seed’ов на режим, флаг birth_by_flow
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2180.md`](FINDING-2180.md), [`docs/FINDING-2180.md`](FINDING-2180.md), [`docs/FINDING-2180.md`](FINDING-2180.md)

### C-074

- **утверждение:** Рождение, оплаченное произведённой массой, слепо к дефицитному ресурсу и потому ведёт к перелёту и общему коллапсу. Измерено при износе 0.4, паузе 1 шаг, рождении по избытку surplus = Σ(base_made − maint) и пяти seed’ах: организмы 0, 0, 0, 0, 0 и рождения 26 в каждой повторности; трасса численности 50 → 1, 100 → 2, 250 → 18, 500 → 0 при общем пуле вещества 370 → 4024 → 24024, starved = 0.0 и base_made = 1092.5. То есть вещество не кончилось (двадцать четыре тысячи единиц в пуле), а кончилась энергия: она делится на всех, и восемнадцать организмов на тот же приток не оставляют никому достаточно, чтобы держать основу ограничений выше порога. Отсюда: цена потомства должна быть выражена в дефицитном ресурсе (энергии), иначе воспроизводство либо не реагирует на работу (C-073), либо разрушает себя. Утверждение «рождение по работе проверено» снимается: проверено рождение по работе в свободной валюте.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_proc = 0, mu_edge = 0, mu_needs = 0.02 и 0, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, запас вещества 4.0, запас энергии 2.0, горизонт 3000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2181.md`](FINDING-2181.md), [`docs/FINDING-2181.md`](FINDING-2181.md), [`docs/FINDING-2181.md`](FINDING-2181.md)

### C-075

- **утверждение:** Оплата потомства энергией при выключенном структурном дележе энергии несовместима с жизнью при J_low: организмы 0, 0, 0, 0, 0 и рождения 26 в каждой из пяти повторностей, как и при оплате массой (C-074). Но та же оплата оживляет популяцию, если спрос на энергию считается с множителем Π cᶠ: организмы 10, 7, 14, 11, 10, рождения 179, 122, 139, 197, 133 (среднее 154.0), дефект описаний 0.000000000. То есть экономика потомства и экономика дележа должны быть выражены в одном ресурсе и одной мерой: рассогласование даёт либо нейтральность структуры (C-073), либо коллапс (C-074). В согласованном режиме среднее число зависимостей впервые падает — 3.606 против 4.000 на старте (по seed’ам 3.900, 4.000, 3.786, 2.545, 3.800), — но доля организмов без зависимостей остаётся 0.000, поэтому отбор по структуре не заявляется: направление появилось, закрепления нет.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_proc = 0, mu_edge = 0, mu_needs = 0.02 и 0, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг при оплате энергией, горизонт 3000, пять seed’ов на режим, флаги birth_by_energy и structure_energy
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2182.md`](FINDING-2182.md), [`docs/FINDING-2182.md`](FINDING-2182.md), [`docs/FINDING-2182.md`](FINDING-2182.md)

### C-076

- **утверждение:** Структура в этой архитектуре не отбирается: за 12000 шагов в согласованном режиме (цена потомства в энергии, спрос на энергию с множителем Π cᶠ) среднее число зависимостей на конце горизонта составляет 4.000, 4.000, 3.667, 3.500, 3.750 (среднее 3.783), то есть выше, чем на 3000 шагах (3.606), а доля организмов без зависимостей равна 0.000 во всех пяти seed’ах. При этом вариант достижим и возникает: во втором прогоне на шаге 11000 трасса даёт среднее 1.364 и долю без зависимостей 0.364 при 11 организмах, а к шагу 12000 всё возвращается к 3.667 и 0.000. Популяция при этом жива (организмы 2, 11, 9, 4, 8), дефект описаний 0.000000000. Отсюда: падение 4.000 → 3.606 на коротком горизонте было дрейфом, а не отбором; вместе с C-068, C-069, C-070, C-071, C-073, C-074 и C-075 это закрывает L3 окончательно и отрицательно — ни одно правило дележа и ни один критерий рождения не дают конструкции преимущества, а вариант без зависимостей появляется и теряется. Следующая работа не может быть политикой: нужен другой носитель наследственности.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, горизонт 12000, пять seed’ов, трасса по 1000
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2183.md`](FINDING-2183.md), [`docs/FINDING-2183.md`](FINDING-2183.md), [`docs/FINDING-2183.md`](FINDING-2183.md), [`docs/FINDING-2183.md`](FINDING-2183.md)

### C-077

- **утверждение:** Передача ребёнку половины собранной основы cᵐ при каждом делении несовместима с жизнью при J_low: организмы 1, 1, 1, 1, 1 без порчи и 1, 0, 1, 1, 1 с порчей при рождениях 51 и 48, 40, 50, 50, 51, потому что родитель лишается собственной опоры. При этом среднее число зависимостей в плече с порчей падает до 2.400 против 3.606 в контроле и 4.000 на старте — впервые за двенадцать циклов структура сдвигается вдвое, — но отбор не заявляется: доля организмов без зависимостей 0.000 во всех пяти seed’ах, а популяция из одного организма даёт ту же цифру и при полном отсутствии выбора. Книга мира при передаче сходится: дефект описаний 0.000000000 и невязка 2.487e-11, то есть передача основы действительно перенос, а не создание. Направление названо: цена потомства впервые зависит от организации, и передачу надо делать посильной — отдавать долю основы только сверх порога поддержания.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, передача 0.5 собранной основы cᵐ, горизонт 3000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2184.md`](FINDING-2184.md), [`docs/FINDING-2184.md`](FINDING-2184.md), [`docs/FINDING-2184.md`](FINDING-2184.md), [`docs/FINDING-2184.md`](FINDING-2184.md)

### C-078

- **утверждение:** Посильная передача машинерии совместима с жизнью, но не является носителем различия: при передаче только избытка основы сверх порога (give_j = max(0, cᵐ_j − 1.0) · 0.5) организмы 12, 12, 12, 12, 12 и рождения 108 без порчи, а с порчей needs 0.02 — организмы 12, 18, 6, 10, 8 и рождения 107, 151, 132, 133, 132 (среднее 131.0) при среднем числе зависимостей 3.989 против 4.000 на старте и 3.606 в контроле без передачи. Доля организмов без зависимостей 0.000 во всех пяти seed’ах, дефект описаний 0.000000000, книга сходится. Отсюда: сдвиг до 2.400 в C-077 давала рана родителя, а не наследство, и причина видна из устройства модели — основа cᵐ не кодирует конструкцию, она уравнивается притоком и ёмкостью, а различие живёт только в описании. Наследование общего достояния носителем отбора быть не может, пока машинерия не станет специфичной: ребёнок должен получать основу только тех ограничений, которые требуют его собственные процессы, а стоимость поддержания основы должна зависеть от их числа.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, передача избытка основы над порогом 1.0 с долей 0.5, горизонт 3000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2185.md`](FINDING-2185.md), [`docs/FINDING-2185.md`](FINDING-2185.md), [`docs/FINDING-2185.md`](FINDING-2185.md)

### C-079

- **утверждение:** Стоимости поддержания основы в обвязке нет вовсе: maint_base_j = 0.0 для всех четырёх ограничений, поэтому структурный множитель содержания умножается на ноль и опыт не может ничего изменить. Измерено прямым совпадением: плечо со структурным содержанием maint_j = maint_base_j · (1 + 0.5·refs_j) и плечо с содержанием как в модели дают одинаковые траектории до последней цифры — организмы 10, 7, 14, 11, 10, рождения 179, 122, 139, 197, 133 (среднее 154.0), среднее число зависимостей 3.606. Отсюда: структура не оплачивается нигде — ни в цене копии (зависимости не входят в len_symbols), ни в содержании (maint = 0), ни в рождении (темп задаёт пауза, C-072). Эти три нуля объясняют все прежние отрицательные результаты одной причиной, а не набором частных.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, горизонт 3000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2186.md`](FINDING-2186.md), [`docs/FINDING-2186.md`](FINDING-2186.md)

### C-080

- **утверждение:** Структурная цена содержания при J_low работает как порог существования, а не как преимущество. При содержании maint_base = 0.02 и множителе (1 + 0.5·refs_j): организмы 0, 0, 0, 0, 0 и рождения 23, 23, 14, 14, 14 (среднее 17.6) — вымирание во всех пяти повторностях; без структурного множителя те же 0.02 дают организмы 4, 4, 4, 4, 4 и рождения 129; контроль с нулевым содержанием даёт 10, 7, 14, 11, 10 и 154.0. Разведочно при 0.005 со структурой выжили два seed’а из пяти (организмы 13 и 23) без сдвига структуры (число зависимостей 3.846 и 3.957), при 0.01 — вымирание во всех. Причина количественная: 0.02 · (1 + 0.5·4) = 0.06 на ограничение, четыре ограничения — 0.24 энергии за шаг на организм против притока 0.6 в шаг на всю популяцию. Отсюда условие носителя уточняется: цена должна не только различать конструкции, но и быть посильной при данном притоке, иначе отбор подменяется вымиранием. Дефект описаний 0.000000000, книга сходится.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 0.6, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, maint_base 0, 0.005, 0.01, 0.02 со структурным множителем и без, горизонт 3000, пять seed’ов
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2186.md`](FINDING-2186.md), [`docs/FINDING-2186.md`](FINDING-2186.md), [`docs/FINDING-2186.md`](FINDING-2186.md), [`docs/FINDING-2186.md`](FINDING-2186.md)

### C-081

- **утверждение:** Структурная цена содержания работает потолком численности, а не различителем конструкций. Измеренное обязательство 0.208782 энергии за шаг на организм даёт ёмкость J/N* ≈ 11.5 организма при J = 2.4 и ≈ 3.1 при J = 0.6; линия к шагу 200 набирает 14 организмов, то есть перелетает потолок, и вымирает во всех пяти повторностях (рождения 59, 75, 62, 96, 62), тогда как без цены три seed’а из пяти дают 41, 50, 56 организмов и 487.6 рождений. При цене без порчи все пять seed’ов дают ровно 62 рождения — траектория не зависит от seed’а вовсе. Значит поднятие притока вчетверо поднимает потолок, но не делает цену различителем: смерть наступает от перенаселения, а не от разницы конструкций.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4 и 0.6, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, горизонт 3000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2187.md`](FINDING-2187.md), [`docs/FINDING-2187.md`](FINDING-2187.md), [`docs/FINDING-2187.md`](FINDING-2187.md)

### C-082

- **утверждение:** Структура описания в этой онтологии не дрейфует и не отбирается — она сохраняется целиком или теряется целиком. Без цены и без порчи выжившая линия держит ровно 4.000 записи needs, а погибшая — ноль (организмы 0, 0, 42, 0, 42; нужды 0.0, 0.0, 4.0, 0.0, 4.0). При порче 0.02 и ремонте описания, равном нулю, структура эродирует до 1.807 в среднем, потому что записи needs разрушаются и ничто их не восстанавливает. Отсюда переопределение прежних чтений: падение среднего числа зависимостей в этой модели есть эрозия описания без канала восстановления, а не отбор, и «выживание» здесь бинарно по seed’у, а не градиентно.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4 и 0.6, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, горизонт 3000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2187.md`](FINDING-2187.md), [`docs/FINDING-2187.md`](FINDING-2187.md)

### C-083

- **утверждение:** Цена содержания основы измерена прибором, а не оценена: обязательство поддержания равно 0.208782 энергии за шаг на организм при cᵐ = 1.394, 2.782, 1.393, 1.390 и refs = 1, 1, 2, 0 (maint_j = 0.03, 0.03, 0.04, 0.02), при J = 0.6 — 0.194910, без содержания — ровно 0.000000. Оценка 0.24 в C-080 была верхней: она считала refs_j = 4 на каждое ограничение, тогда как четыре записи needs распределены по ограничениям (1, 1, 2, 0). Вывод C-080 о непосильности при J = 0.6 сохраняется, но опирается теперь на измерение: ёмкость J/обязательство равна примерно 3.1 организма при J = 0.6 и 11.5 при J = 2.4.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4 и 0.6, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, горизонт 3000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2187.md`](FINDING-2187.md)

### C-084

- **утверждение:** Право на рождение, оплаченное обязательством поддержания ещё одного организма, не спасает линию. При J = 2.4 с ценой погибают все пять seed’ов и с гейтом, и без него: рождения 61, 61, 61, 61, 129 (среднее 74.6) в плече без порчи, 134, 74, 127, 135, 127 (среднее 119.4) в плече с порчей и 70.8 без гейта; контроль без цены даёт три выживших seed’а из пяти (организмы 50, 45, 45, рождения 1287.0). Гейт меняет число рождений и не меняет исход, значит ограничение не в праве на рождение.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, правило рождения birth_pays_obligation включено и выключено, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2188.md`](FINDING-2188.md), [`docs/FINDING-2188.md`](FINDING-2188.md), [`docs/FINDING-2188.md`](FINDING-2188.md)

### C-085

- **утверждение:** Линия при высоком притоке гибнет не от голода по веществу и не от перенаселения пула, а оттого, что не собираются новорождённые. В умирающем seed’е без цены к шагу 500 — 18 организмов, 120 рождений, 103 смерти и собрано 0; пул вещества 3067.587 и растёт линейно до 8024.000 к шагу 1000 при притоке 8 за шаг, то есть не связывает. При этом приток энергии связан в 215 шагах из 500: энергия делится на всех, и её доля не покрывает постройку основы до порога сборки, поэтому потомство распадается по пределу сборки.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, правило рождения birth_pays_obligation включено и выключено, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2188.md`](FINDING-2188.md), [`docs/FINDING-2188.md`](FINDING-2188.md), [`docs/FINDING-2188.md`](FINDING-2188.md)

### C-086

- **утверждение:** Обязательство содержания забирает 39.1% спроса энергии: на 200 шаге при 14 организмах обязательство 1.345652 (в среднем 0.0961 на организм) против спроса 3.445652, тогда как без цены спрос 2.100000. На 200 шаге приток ещё не связан ни в одном шаге, а к шагу 500 связан в 215 шагах из 500 — связывание наступает по мере роста популяции. Значит цена сокращает именно тот бюджет, из которого строится основа потомства.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, правило рождения birth_pays_obligation включено и выключено, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2188.md`](FINDING-2188.md), [`docs/FINDING-2188.md`](FINDING-2188.md)

### C-087

- **утверждение:** Потолок N* = J / обязательство не является границей численности. Число 0.208782 в C-081 — обязательство самого крупного организма, а не среднее: среднее по четырнадцати организмам 0.0961, то есть оценка ёмкости по среднему 2.4 / 0.0961 ≈ 25, а не 11.5, и живой seed держит 45–50 организмов при J = 2.4 — вчетверо больше первой оценки. Связывание энергии ограничивает скорость постройки основы, а не число тел; вывод C-081 о том, что цена не стала различителем, сохраняется, но его причина точнее названа в C-085 и C-086.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, правило рождения birth_pays_obligation включено и выключено, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2188.md`](FINDING-2188.md)

### C-088

- **утверждение:** Ни передача основы потомству, ни гейт на рождение не меняют исход при цене содержания. При J = 2.4 цена без передачи даёт организмы 0, 0, 0, 0, 0 и рождения 59, 75, 62, 96, 62 (среднее 70.8); цена с передачей половины основы сверх порога 1.0 — тоже 0, 0, 0, 0, 0 при рождениях ровно 60 в каждом seed’е; цена с передачей и порчей — 0, 0, 0, 0, 0 и рождения 128, 60, 128, 60, 126 (среднее 100.4); контроль без цены — 0, 50, 0, 45, 45 и 1287.0 рождений. Передача и гейт меняют число рождений и не меняют исход, значит узкое место не в основе новорождённого и не в праве на потомство.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, передача основы 0.5 сверх порога 1.0 включена и выключена, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2189.md`](FINDING-2189.md), [`docs/FINDING-2189.md`](FINDING-2189.md), [`docs/FINDING-2189.md`](FINDING-2189.md)

### C-089

- **утверждение:** Линия при J = 2.4 живёт в режиме перелёта и обвала, а не отбора. Умирающий seed с ценой и передачей: к шагу 400 — 46 организмов, спрос энергии 8.598 при притоке 2.4, λ = 0.279; к шагу 500 — ноль организмов и 46 смертей за сто шагов. Контроль без цены в том же seed: к шагу 300 — 82 организма и λ = 0.195, к шагу 400 — 73 организма и 26 смертей, к шагу 500 — 16 организмов и 57 смертей, к шагу 600 — ноль. Обвал переживают три seed’а из пяти без цены и ни один с ценой; во время обвала сравнивать конструкции некого, поэтому отбор в этом режиме невозможен по устройству, а не по нехватке вариантов.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, передача основы 0.5 сверх порога 1.0 включена и выключена, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2189.md`](FINDING-2189.md), [`docs/FINDING-2189.md`](FINDING-2189.md)

### C-090

- **утверждение:** Цена убивает через дележ: при λ < 1 организм получает долю λ·(производство + обязательство), а обязательство списывается полностью, поэтому производство основы теряет (1 − λ)·обязательство каждый шаг. Измерено: 1.224 за шаг при λ = 0.279 и обязательстве 1.698. Без цены потеря производства от цены равна нулю при том же связывании (λ = 0.195 в контроле), поэтому голод есть, а ценового вычета нет. Значит канал смерти — непропорциональное списание обязательства, а не различие конструкций.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02 и 0, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, передача основы 0.5 сверх порога 1.0 включена и выключена, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2189.md`](FINDING-2189.md), [`docs/FINDING-2189.md`](FINDING-2189.md)

### C-091

- **утверждение:** Пропорциональная оплата содержания снимает канал C-090 и не делает цену посильной: рождения выросли втрое-впятеро (252.4 при содержании 0.02 и 356.2 при 0.04 против 70.8 при непропорциональной оплате), но выжило по одному seed’у из пяти в обоих ценовых плечах, тогда как контроль без цены даёт три из пяти (организмы 50, 45, 45; рождения 1287.0). Значит канал непропорционального списания существовал и был снят, но он не был причиной гибели линии.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, пропорциональная оплата содержания включена и выключена, передача основы выключена, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2190.md`](FINDING-2190.md), [`docs/FINDING-2190.md`](FINDING-2190.md), [`docs/FINDING-2190.md`](FINDING-2190.md)

### C-092

- **утверждение:** Единственные выжившие ценовые линии дают среднее число зависимостей 2.875 (содержание 0.02, 16 организмов) и 2.8955 (содержание 0.04, 67 организмов) — ниже 4.000, но это по одной повторности и при порче 0.02 без ремонта описания, поэтому падение согласуется с эрозией (C-082), а не доказывает отбор. Средние по ценовым плечам (0.575 и 0.579) считать нельзя: четыре погибших seed’а вносят нули по определению.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, пропорциональная оплата содержания включена и выключена, передача основы выключена, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2190.md`](FINDING-2190.md), [`docs/FINDING-2190.md`](FINDING-2190.md)

### C-093

- **утверждение:** Исход определяется перелётом и обвалом, а не ценой: в контроле и в обоих ценовых плечах линия входит в перелёт с λ около 0.2–0.28 и обваливается, а выживание остаётся редким исходом (3/5 без цены, 1/5 при 0.02, 1/5 при 0.04). Удвоение цены не упорядочивает выживание: при 0.04 выживший seed дал 1417 рождений против 685 при 0.02, поэтому различие между 0.02 и 0.04 неотличимо от шума перелёта. Пока перелёт не погашен правилом рождения, ценовую ось измерять нельзя.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, пропорциональная оплата содержания включена и выключена, передача основы выключена, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2190.md`](FINDING-2190.md), [`docs/FINDING-2190.md`](FINDING-2190.md)

### C-094

- **утверждение:** Гейт по обязательству вырожден при нулевой цене: порог рождения равен paid + резерв + k·обязательство, а обязательство при нулевом содержании равно нулю, поэтому плечи k = 0 и k = 100 совпали до последней цифры (организмы 0, 50, 0, 45, 45; рождения 118, 2125, 470, 1830, 1892; min λ 0.195, 0.167, 0.190, 0.167, 0.167). Разведочный скан подтверждает: при содержании 0 все k от 0 до 20 дают одни и те же числа. Предсказание D1 было неопровержимым по построению — это ошибка замысла опыта, а не результат.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, гейт по обязательству k = 0, 1, 2, 5, 10, 20, 100 и 250, пропорциональная оплата выключена, горизонт 12000 (скан 4000), пять seed’ов (скан два)
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2191.md`](FINDING-2191.md), [`docs/FINDING-2191.md`](FINDING-2191.md)

### C-095

- **утверждение:** При цене гейт по обязательству убивает линию, не гася перелёт: при k = 100 и содержании 0.02 организмы 0, 0, 0, 0, 0 и рождения 0 во всех пяти seed’ах, при k = 250 то же. Порог 1.23 + 100·0.096 ≈ 10.8 недостижим, потому что избыток счёта того же порядка, что цена копии (1.23), то есть в десять раз меньше порога: гейт запрещает всякое размножение, и линия кончается на основателе. min λ = 1.000 в этих плечах означает лишь отсутствие деления, а не отсутствие перелёта.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, гейт по обязательству k = 0, 1, 2, 5, 10, 20, 100 и 250, пропорциональная оплата выключена, горизонт 12000 (скан 4000), пять seed’ов (скан два)
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2191.md`](FINDING-2191.md), [`docs/FINDING-2191.md`](FINDING-2191.md)

### C-096

- **утверждение:** В достижимом диапазоне k перелёт всё равно не гасится: при цене 0.02 и k от 0 до 20 наименьшая доля дележа держится на 0.159–0.180 при всех k, организмы нулевые во всех плечах, кроме k = 20 (один seed дал 2 организма и 435 рождений), а рождения шумят от 59 до 435 без монотонной связи с k. Значит право на рождение меняет, кто делится, а не как часто идёт деление; темп задаёт пауза (C-072), и гасить перелёт нужно ею.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, пауза 1 шаг, birth_by_energy и structure_energy включены, гейт по обязательству k = 0, 1, 2, 5, 10, 20, 100 и 250, пропорциональная оплата выключена, горизонт 12000 (скан 4000), пять seed’ов (скан два)
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2191.md`](FINDING-2191.md)

### C-097

- **утверждение:** Темп рождения задаётся паузой, и пауза решает исход: при cooldown = 50 при J = 2.4 выживают все пять seed’ов (организмы 27, 33, 29, 52, 28; рождения 1161, 1071, 1259, 1288, 1191, среднее 1194.0) против трёх из пяти при cooldown = 1 (организмы 0, 50, 0, 45, 45; рождения 1287.0). При cooldown = 200 линия гибнет без потомства: организмы 0, 0, 0, 0, 0 и рождения 0 во всех пяти seed’ах, потому что основатель не доживает до первого разрешённого деления. Значит у паузы есть нижняя граница по выживанию и верхняя по жизни основателя, и это первый режим в линии Q-88–Q-98, где при J = 2.4 выживают все пять повторностей.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, содержание 0, гейт по обязательству выключен, передача основы выключена, cooldown 1, 50 и 200, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2192.md`](FINDING-2192.md), [`docs/FINDING-2192.md`](FINDING-2192.md), [`docs/FINDING-2192.md`](FINDING-2192.md)

### C-098

- **утверждение:** Связывание притока не является болезнью: при cooldown = 50 наименьшая доля дележа равна 0.205, 0.203, 0.216, 0.267, 0.239, и приток связан в 11363, 11437, 11448, 11466, 11367 шагах из 12000, то есть почти всегда, — и при этом живы все пять seed’ов. В контроле доля опускается до 0.167, и выживают три. Значит λ около 0.2 есть нормальный режим медленной жизни, а гибельна не нехватка доли, а темп рождения, обгоняющий сборку потомства; метрикой перелёта надо считать число несобранных новорождённых, а не λ.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, содержание 0, гейт по обязательству выключен, передача основы выключена, cooldown 1, 50 и 200, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2192.md`](FINDING-2192.md), [`docs/FINDING-2192.md`](FINDING-2192.md)

### C-099

- **утверждение:** Предсказание P2 опровергнуто в буквальной форме и это содержательно: пауза 50 не поднимает наименьшую долю дележа (0.203 против 0.167 в контроле), а повышает выживание с 3/5 до 5/5. Монотонной связи между долей дележа и выживанием нет, поэтому прежние выводы, опиравшиеся на падение λ как на причину гибели, должны читаться как «падение λ сопровождало гибель», а не «падение λ вызывало гибель».
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, содержание 0, гейт по обязательству выключен, передача основы выключена, cooldown 1, 50 и 200, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2192.md`](FINDING-2192.md)

### C-100

- **утверждение:** В живом режиме (cooldown = 50) цена содержания работает рычагом: при выживании 5/5 во всех трёх плечах среднее число зависимостей равно 1.288 без цены, 0.732 при 0.02·(1+0.5·refs_j) и 0.280 при 0.04·(1+0.5·refs_j), а число организмов падает 33.8 → 16.6 → 9.6 при рождениях 1194.0 → 1199.8 → 782.6. Это первая проверка ценовой оси за линию Q-88–Q-99, где все замороженные предсказания выполнены; цена не налог и не приговор, а рычаг, и отклик монотонен по её величине.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, содержание 0, 0.02 и 0.04 с структурным множителем, гейт по обязательству и пропорциональная оплата выключены, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2193.md`](FINDING-2193.md), [`docs/FINDING-2193.md`](FINDING-2193.md), [`docs/FINDING-2193.md`](FINDING-2193.md)

### C-101

- **утверждение:** Цена отбирает отсутствие зависимостей, а не организацию: доля организмов без единой зависимости растёт с 0.111, 0.091, 0.414, 0.0, 0.607 (среднее 0.245) без цены до 0.438, 0.353, 0.588, 1.0, 0.353 (среднее 0.546) при 0.02 и до 1.0, 1.0, 1.0, 1.0, 0.0 (среднее 0.800) при 0.04, где в четырёх seed’ах из пяти вся популяция не имеет зависимостей. Причина в онтологии: needs есть только предусловие процесса (d_i = vmax·min(1, E/10)·Π cᶠ), то есть каждая зависимость сужает работу процесса и ничего не даёт взамен. Пока у зависимости нет платы, отбор по цене обязан её удалять.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, содержание 0, 0.02 и 0.04 с структурным множителем, гейт по обязательству и пропорциональная оплата выключены, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2193.md`](FINDING-2193.md)

### C-102

- **утверждение:** Эрозия и отбор различимы по доле организмов без зависимостей: структура падает и без цены (1.288 против 4.000 на старте) при том же ремонте описания, равном нулю, но доля нулевых там 0.245, а цена поднимает её до 0.546 и 0.800. Порча описания одинакова во всех трёх плечах, поэтому различие нельзя отнести к ней: доля нулевых зависит от цены, а эрозия от неё не зависит. Это и есть измеряемый различитель эрозии и отбора в этой онтологии.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, содержание 0, 0.02 и 0.04 с структурным множителем, гейт по обязательству и пропорциональная оплата выключены, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2193.md`](FINDING-2193.md)

### C-103

- **утверждение:** Плата за выполненные предусловия удерживает структуру под ценой почти на максимуме: при цене 0.02·(1+0.5·refs_j) и плате 0.5 среднее число зависимостей равно 3.753, при плате 2.0 — 3.959 (против 4.000 на старте), тогда как без платы та же цена даёт 0.732; доля организмов без зависимостей падает с 0.546 до 0.000 в обоих платных плечах, выживание 5/5, книга мира сходится. Плата начисляется только за удерживаемое: процесс без предусловий платы не получает вовсе.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, содержание 0 и 0.02 с структурным множителем, плата за предусловия 0, 0.5 и 2.0, гейт по обязательству и пропорциональная оплата выключены, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2194.md`](FINDING-2194.md), [`docs/FINDING-2194.md`](FINDING-2194.md), [`docs/FINDING-2194.md`](FINDING-2194.md)

### C-104

- **утверждение:** Плата перестраивает экономику линии: без платы при цене 0.02 среднее число организмов 16.6 и рождения 1199.8; при плате 0.5 — 11.6 организмов и 420.2 рождений; при плате 2.0 — 19.4 организма и 913.6 рождений. Слабая плата замедляет линию, сильная возвращает и численность, и рождения, удерживая структуру, то есть отклик по величине платы согласован по знаку с удержанием структуры.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, содержание 0 и 0.02 с структурным множителем, плата за предусловия 0, 0.5 и 2.0, гейт по обязательству и пропорциональная оплата выключены, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2194.md`](FINDING-2194.md), [`docs/FINDING-2194.md`](FINDING-2194.md)

### C-105

- **утверждение:** Условие отбора организации названо измерением: организация становится предметом отбора, когда за её выполнение платят. Без платы цена за содержание вычищает зависимости (0.732, доля пустых 0.546), с платой та же цена удерживает их почти полностью (3.958 в среднем по двум плечам, доля пустых 0.000). Значит прежние отрицательные результаты ценовой оси (C-081, C-088, C-091, C-095) объясняются не ценой, а отсутствием платы за организацию: цена работала ситом, а ситу нечего было просеивать в пользу сложности.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, содержание 0 и 0.02 с структурным множителем, плата за предусловия 0, 0.5 и 2.0, гейт по обязательству и пропорциональная оплата выключены, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2194.md`](FINDING-2194.md)

### C-106

- **утверждение:** Внутренний оптимум структуры не достигается при мультипликативной плате: квадратичная цена связей (coef 0.5 и power 2) не сдвигает среднее число зависимостей вниз — 3.943 против 3.959 при линейной, а при coef 2.0 и power 2 оно даже выше (3.983 против 3.943); доля организмов без зависимостей равна 0.000 во всех трёх плечах, выживание 5/5. Причина названа: бюджет процесса умножается на (1 + a·sat), sat падает произведением по всем предусловиям, поэтому снятие одной зависимости даёт скачок бюджета больше любого испытанного прироста цены.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, содержание 0.02, цена связей base·(1 + coef·refs^power) при coef 0.5 и 2.0 и power 1 и 2, плата за предусловия 2.0, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2195.md`](FINDING-2195.md), [`docs/FINDING-2195.md`](FINDING-2195.md)

### C-107

- **утверждение:** Односторонность отбора в этой онтологии имеет две стороны и обе измерены: при мультипликативной плате за предусловия отбор идёт к максимуму зависимостей (3.959–3.983 из 4.000 при цене 0.02), а без платы — к нулю (0.732 при той же цене, доля пустых 0.546). В обоих случаях оптимум лежит на границе, и середина требует сублинейной платы за предусловия, а не более жёсткой цены связей.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, содержание 0.02, цена связей base·(1 + coef·refs^power) при coef 0.5 и 2.0 и power 1 и 2, плата за предусловия 2.0, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2195.md`](FINDING-2195.md)

### C-108

- **утверждение:** Удорожание связей переносит издержки на популяцию, а не на конструкцию: при почти неизменной структуре (3.959, 3.943, 3.983) число организмов падает 19.4 → 16.6 → 12.4, а рождения 913.6 → 759.4 → 607.6. То есть цена связей не укорачивает построение, а съедает численность: линия платит населением.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, содержание 0.02, цена связей base·(1 + coef·refs^power) при coef 0.5 и 2.0 и power 1 и 2, плата за предусловия 2.0, горизонт 12000, пять seed’ов на режим
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2195.md`](FINDING-2195.md)

### C-109

- **утверждение:** Плата за предусловия в Q-100 есть преимущество в дележе, а не оплата произведённого: множитель 1 + a·needs_sat применяется к спросу всего организма (want[i]), тогда как предрегистрация PREREG-PAYOFF-001 обещала бюджет процесса, а needs_sat делит на все процессы и не проверяет present. Поэтому формулировка «организация стала предметом отбора» снята; удержание структуры 3.753 и 3.959 против 0.732 остаётся измеренным явлением, но объясняется правилом распределения энергии.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, содержание 0.02, плата за предусловия 0.5 и 2.0, горизонт 12000, пять seed’ов на плечо (прогон 1385)
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2196.md`](FINDING-2196.md), [`docs/FINDING-2196.md`](FINDING-2196.md)

### C-110

- **утверждение:** Конструктивной вариации в линии нет: copy_with_rates только снимает запись needs или переписывает её номер на случайный, новых записей не добавляет, present не восстанавливает, vmax только уменьшается. Поэтому структура 3.959 из 4.000 есть удержание стартового набора из четырёх записей, а не возникший максимум, и рост алфавита (дупликация и дивергенция процессов и ограничений) обязателен для L4.
- **охват:** core/src/genome.rs
- **параметры:** PROC_SYMBOLS, producers, mu_proc, mu_edge, mu_needs
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2196.md`](FINDING-2196.md), [`docs/FINDING-2196.md`](FINDING-2196.md)

### C-111

- **утверждение:** Уровень D: в онтологии medium-core знак катализа перевёрнут — rates умножает скорость на Π cᶠ_j при cᶠ ∈ [0,1], energy_demand считает Σ cost_i·vmax_i + maintenance и на needs не смотрит, у p_food и p_seed список needs пуст. Значит предельная выгода зависимости отрицательна по знаку при любых параметрах, C-101 есть теорема, а C-066…C-105 — один инвариант, измеренный много раз; проверяемое следствие — смена знака при перевороте катализа (Q-102).
- **охват:** core/src/constraint_dynamics.rs, core/src/genome.rs
- **параметры:** rates: p.vmax·substrate.min(1)·ene·f, f = Π cᶠ_j; energy_demand: Σ cost_i·vmax_i + maintenance
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2196.md`](FINDING-2196.md), [`docs/FINDING-2196.md`](FINDING-2196.md)

### C-112

- **утверждение:** Знак катализа перевёрнут: если выполненные предусловия снижают энергетическую цену оборота (ε = 0.1), организация удерживается без всякой платы. Без цены структура 2.315 против 1.288 без катализа, доля организмов без зависимостей 0.037 против 0.245, рождения 1708.2 против 1194.0, выживание 5/5 в обоих плечах. Под ценой 0.02 доля без зависимостей 0.082 против 0.546 в контроле. Это первый случай в линии, когда структура держится эндогенно, а не за экзогенную плату.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, needs_payoff = 0, катализ-цена cost_i·(ε + (1 − ε)(1 − Π cᶠ)) при ε = 0.1, содержание 0 и 0.02, горизонт 12000, пять seed’ов на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2197.md`](FINDING-2197.md), [`docs/FINDING-2197.md`](FINDING-2197.md)

### C-113

- **утверждение:** Усиление скорости при дележе общего пула нейтрально или гибельно, и это измерено с двух сторон: множитель в rates даёт те же числа, что контроль без усиления (16, 17, 17, 16, 17; структура 0.732; доля пустых 0.546), а множитель в rates и в спросе убивает линию (0/5, рождений 0). Причина названа: v_i = d_i·λ, поэтому усиление спроса поднимает знаменатель дележа. Усиливать надо цену работы (cost_i), а не её скорость.
- **охват:** core/src/constraint_dynamics.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, needs_payoff = 0, катализ-цена cost_i·(ε + (1 − ε)(1 − Π cᶠ)) при ε = 0.1, содержание 0 и 0.02, горизонт 12000, пять seed’ов на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2197.md`](FINDING-2197.md), [`docs/FINDING-2197.md`](FINDING-2197.md)

### C-114

- **утверждение:** Под ценой содержания 0.02 усиление в цене оборота пока не оплачивается: выжили 2 seed’а из пяти (организмы 15, 13, 0, 0, 0), рождения 377.6 против 1708.2 без цены, структура 0.707 против 0.732 в контроле. То есть выгода реальна, но меньше цены содержания при J = 2.4 и ε = 0.1; следующий шаг — лестница цены и утечки, а не новый механизм.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, needs_payoff = 0, катализ-цена cost_i·(ε + (1 − ε)(1 − Π cᶠ)) при ε = 0.1, содержание 0 и 0.02, горизонт 12000, пять seed’ов на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2197.md`](FINDING-2197.md)

### C-115

- **утверждение:** Посильность цены под катализом существует и она близка: при утечке 0.1 цены 0.005 и 0.01 держат пять seed’ов из пяти при структуре 1.947 и 2.132 и доле организмов без зависимостей 0.132 и 0.167, тогда как цена 0.02 даёт 2 живых из пяти. То есть выгода C-112 не только эндогенна, но и оплачиваема: цена вчетверо меньше прежней непосильной сосуществует с полной структурой.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, needs_payoff = 0, катализ-цена cost_i·(ε + (1 − ε)(1 − Π cᶠ)) при утечке 0.1 и 0.3, содержание 0 / 0.005 / 0.01 / 0.02, горизонт 12000, пять seed’ов на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2198.md`](FINDING-2198.md), [`docs/FINDING-2198.md`](FINDING-2198.md)

### C-116

- **утверждение:** Сильная выгода не лучше слабой под ценой: при утечке 0.3 (оборот дороже, чем при 0.1) структура выше на той же цене 0.01 — 2.433 против 2.132, а цену 0.02 переживают 4 seed’а против 2, с 848.0 рождений против 377.6 и 8025 связанных шагов против 4188. Значит «чем дешевле оборот, тем лучше» в этом режиме неверно; предсказание P3 было противоположным и опровергнуто.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, needs_payoff = 0, катализ-цена cost_i·(ε + (1 − ε)(1 − Π cᶠ)) при утечке 0.1 и 0.3, содержание 0 / 0.005 / 0.01 / 0.02, горизонт 12000, пять seed’ов на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2198.md`](FINDING-2198.md), [`docs/FINDING-2198.md`](FINDING-2198.md)

### C-117

- **утверждение:** Доля организмов без зависимостей при утечке 0.1 растёт с ценой монотонно (0.037 → 0.132 → 0.167), а печатаемое на цене 0.02 значение 0.082 есть артефакт смертности: три seed’а пусты и дают ноль по построению. Поэтому вывод о сохранении организации на последней ступени ограничен живыми плечами, и прибор доли не интерпретируется на вымершей популяции.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, needs_payoff = 0, катализ-цена cost_i·(ε + (1 − ε)(1 − Π cᶠ)) при утечке 0.1 и 0.3, содержание 0 / 0.005 / 0.01 / 0.02, горизонт 12000, пять seed’ов на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2198.md`](FINDING-2198.md)

### C-118

- **утверждение:** Различие между сильной и слабой скидкой локализовано после сборки: при цене 0.01 сильная скидка (ε = 0.1) теряет 712.2 собранных организма на пять seed’ов против 423.4, всего смертей 885.6 против 623.6, при почти равных пиках численности (73.8 против 72.2) и почти равном конце (19.8 против 18.6). То есть сильная скидка не перелетает выше — она чаще гибнет, уже собравшись.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, needs_payoff = 0, катализ-цена при утечке 0.1 и 0.3, содержание 0 и 0.01, горизонт 12000, пять seed’ов на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2199.md`](FINDING-2199.md)

### C-119

- **утверждение:** Связывание энергии не различает утечки: при цене 0.01 сильная скидка связывает 11164 шага из 12000 при min_lam 0.185, слабая — 11240 при 0.184, то есть больше 93% шагов в обоих плечах. Предсказанный прокси темпа («сильная скидка чаще связывает энергию») опровергнут: различие надо искать не в связывании, а в смертности собранных (C-118).
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, needs_payoff = 0, катализ-цена при утечке 0.1 и 0.3, содержание 0 и 0.01, горизонт 12000, пять seed’ов на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2199.md`](FINDING-2199.md)

### C-120

- **утверждение:** Доля гибели до сборки выше у слабой скидки: 0.321 против 0.196, то есть сильная скидка не убивает несобранных сильнее, и предсказание «сильная скидка слишком резко отделяет собранных от несобранных» в измеренной форме неверно. Отдельно измерено: без цены контроль ε = 0.1 упирается в потолок счёта (пик 96.0 при n_max = 96, конец 38.2), поэтому пик нельзя сравнивать между плечами с ценой и без.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, needs_payoff = 0, катализ-цена при утечке 0.1 и 0.3, содержание 0 и 0.01, горизонт 12000, пять seed’ов на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2199.md`](FINDING-2199.md), [`docs/FINDING-2199.md`](FINDING-2199.md)

### C-121

- **утверждение:** Смертность собранных при катализе равномерна, а не кучна: при цене 0.01 смерти после сборки по шести окнам дают 554, 525, 636, 676, 604, 566 при утечке 0.1 и 445, 312, 340, 315, 343, 362 при 0.3 (максимум не выше 1.5 минимума), доля смертей в окне пика и следующем за ним равна 0.303, а окно пика равно первому в обоих плечах. Значит гипотеза перелёта для этой пары опровергнута: сильная скидка повышает смертность ровно, без всплеска.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, needs_payoff = 0, катализ-цена при утечке 0.1 и 0.3, содержание 0.01, горизонт 12000, шесть окон по 2000 шагов, пять seed’ов на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2200.md`](FINDING-2200.md), [`docs/FINDING-2200.md`](FINDING-2200.md)

### C-122

- **утверждение:** Приборы основы и энергии в этом режиме слепы: starved/births и deficit/births равны 0.000 в обоих плечах, потому что base_starved не растёт (вещество не связывает), а energy_deficit накапливался только в момент гибели тела. Поэтому предсказания P2 и P3 недействительны, а не опровергнуты, и вопрос «основа или энергия» требует отдельного прибора «дефицит на организм-шаг» (Q-110).
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, needs_payoff = 0, катализ-цена при утечке 0.1 и 0.3, содержание 0.01, горизонт 12000, шесть окон по 2000 шагов, пять seed’ов на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2200.md`](FINDING-2200.md)

### C-123

- **утверждение:** Книга энергии в общем дележе (Rationing::Shared) замкнута по построению: недоплата энергии на 1000 организмо-шагов равна нулю и на заведомо непосильной цене 0.02 (0.0000 при 86076 организмо-шагах и 2/5 выживших), и в обоих плечах цены 0.01 (0.0000 при 250999 и 241871). Причина: скорость равна v_i = d_i·λ_E, и недостача входит в скорость раньше оплаты. Поэтому смертность нельзя объяснять недоплатой энергии — такой величины в этой архитектуре нет; наблюдаемый признак недостачи есть доля дележа (min_lam 0.118 при цене 0.02 против 0.185–0.216 в посильных плечах).
- **охват:** core/tests/shared_lineage.rs, core/src/constraint_dynamics.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, needs_payoff = 0, катализ-цена при утечке 0.1 и 0.3, содержание 0.01 и 0.02, горизонт 12000, пять seed’ов на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2201.md`](FINDING-2201.md)

### C-124

- **утверждение:** Недоплата в этих плечах обязана нормироваться на организмо-шаги, а не на рождения: численности различаются втрое (86076 организмо-шагов при 2/5 выживших против 250999 и 241871 при 5/5), поэтому деление на рождения давало ложные нули в цикле 1391. Это методическое утверждение, а не свойство модели: без него сравнение плеч по смертности превращается в сравнение по численности.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, θ = 0.5, cap = 8.0, потолок 96, cooldown 50, needs_payoff = 0, катализ-цена при утечке 0.1 и 0.3, содержание 0.01 и 0.02, горизонт 12000, пять seed’ов на плечо
- **статус:** `established`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2201.md`](FINDING-2201.md)

### C-127

- **утверждение:** Вымирание в `Herd` поглощающе, и это проверено запуском, а не соглашением: из пустой популяции ни один организм не появляется за 500 шагов полного притока, вещество и энергия идут в пул линейно (24.000 -> 4024.000 и 0.000 -> 1200.000), а проскок вымершего хвоста совпадает с обычным циклом бит-в-бит по всем наблюдаемым полям. Цена пустого шага измерена: 22 нс, то есть вымершая траектория 12000 шагов стоит 266 мкс — проскок не является рычагом времени, его ценность в том, что вымерший seed становится завершённым исходом, а не отсутствующим наблюдением.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, cooldown 50, потолок 96, горизонт 12000, пять seed'ов на плечо; мир без притока для гарантированной смерти, затем приток 8.0 и J 2.4
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** [`docs/FINDING-2202.md`](FINDING-2202.md), `EXP-CARGO-2204`

### C-129

- **утверждение:** Смертность собранных организмов под катализом не покупается бедностью дележа энергии: на подокнах 500 шагов доля смертей ниже медианы λ_E равна 0.522 при ε 0.1 (предсказано не меньше 0.60) и 0.546 при ε 0.3, то есть близка к 0.5 — случайному разбиению по медиане. Прибор при этом видит λ в 95.8% подокон, а медианная λ 0.659–0.711 подтверждает, что ресурс дефицитен. Вместе с C-121 (равномерность на окнах 2000 шагов) и C-123 (недоплаты по построению не бывает) это закрывает объяснение смертности энергетической бедностью на двух разрешениях; различие между плечами остаётся в сборке и предусловиях (C-120).
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, cooldown 50, потолок 96, цена 0.01, горизонт 12000, пять seed'ов на плечо, подокна 500 шагов
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2205`, [`docs/FINDING-2203.md`](FINDING-2203.md)

### C-130

- **утверждение:** Преимущество организации causally связано с СОБСТВЕННЫМ продуктом, а не только с правилом дележа: при цене 0.01 и ε 0.1 плата за собственный Δ base_made даёт 3.786 зависимости и 1809.6 рождений (5/5), а тот же показатель, переставленный между организмами, — 3.338 и 433.8 (5/5) при том же распределении и бюджете. Перераспределение само по себе тоже даёт преимущество (sham 3.338 против контроля 2.132), то есть работают оба механизма, и они разделены sham-контролем. Граница посильности награды измерена: при a = 2.0 вымирают оба плеча (0/5), независимо от связи с продуктом.
- **охват:** core/tests/shared_lineage.rs
- **параметры:** старт Bottle, четыре записи needs, износ 0.4, mu_needs = 0.02, mu_proc = 0, mu_edge = 0, копий 1, ремонт 0, J = 2.4, вещество 8.0, cooldown 50, цена 0.01, ε 0.1, горизонт 12000, пять seed'ов на плечо; s_i = clip(Δbase_made/среднее, 0, 4) за предыдущий шаг
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2206`, [`docs/FINDING-2204.md`](FINDING-2204.md)

### C-131

- **утверждение:** Специфичности предусловий в смертности нет: обнуление realised rate ЛЮБОГО процесса — и ссылающегося на ограничение (p_K, p_R, p_T+p_BD), и не ссылающегося (sham: p_food+p_seed) — смертельно для линии (0/5 выживших, 0 рождений против 5/5 и 904.4 в контроле). Прибор при этом валиден: rate_scale меняет только realised rate, cf() и demands() остаются бит-в-бит прежними, предикат живости не срабатывает. Ограничение метода: E2 сохраняет demands, поэтому смешивает потерю производства с бесполезной тратой доли пула, и разделить их этим прогоном нельзя.
- **охват:** core/tests/shared_lineage.rs + core/src/constraint_dynamics.rs
- **параметры:** старт Bottle, cooldown 50, J 2.4, цена 0.01, ε 0.1, горизонт 12000, пять seed'ов; Env::rate_scale default [1.0;8], плечи K_T/K_K/K_R/S
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2207`, [`docs/FINDING-2205.md`](FINDING-2205.md)

### C-132

- **утверждение:** Потеря производства процесса сама по себе смертельна для линии: обнуление СПРОСА процесса (demand_scale=0 — производство падает через d=0, и процесс ИСКЛЮЧАЕТСЯ из сумм λ, то есть без размывания дележа) убивает линию так же (0/5 выживших, 0 рождений), как обнуление скорости при сохранённом спросе (E2, плечо B). Размывание дележа не является необходимой компонентой смерти. Sham (demand_k.o. p_food+p_seed) умирает так же — эффект не специфичен для p_K. Все смерти доборочные (0 рождений, 0 смертей собранных по окнам); механизм доборочной смерти этим прогоном не разрешён, cf_below считает только собранных.
- **охват:** core/tests/shared_lineage.rs + core/src/constraint_dynamics.rs
- **параметры:** старт Bottle, cooldown 50, J 2.4, цена 0.01, ε 0.1, горизонт 12000, пять seed'ов; Env::demand_scale default [1.0;8], плечи A/B/C/D; prereg PREREG-DEMAND-KNOCKOUT-001 rev 4
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2208`, [`docs/FINDING-2208.md`](FINDING-2208.md)

### C-133

- **утверждение:** Доборочная смерть в knockout-плечах — это age-out по ASSEMBLY_LIMIT=200: сборка требует всех пяти cf ≥ 0.5 за 200 шагов возраста, и при knockout p_K условие невыполнимо, потому что cf[C_K]=0 (p_K — единственный производитель C_K), а downstream C_R/C_BD/C_C тоже 0 (разрыв каталитического цикла C_T→p_K→C_K→p_R→C_R→p_T→C_T); cf[C_T]=1 (бутстрап p_seed работает). Энергия в момент смерти 16.668>0 (в sham D — 30.65>0 при всех cf=0 из-за отсутствия MOL_A): голод энергией и нулевой поток как причины исключены. Убивает разрыв цикла поддержания основы.
- **охват:** core/tests/shared_lineage.rs (Herd::step, ветки смерти) + core/src/genome.rs (producers)
- **параметры:** ASSEMBLY_LIMIT=200, THETA=0.5, cooldown 50, J 2.4, горизонт 12000, пять seed'ов; инструмент Herd::autopsy; prereg PREREG-DEATH-AUTOPSY-001
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2209`, [`docs/FINDING-2209.md`](FINDING-2209.md)

### C-134

- **утверждение:** Смертельна потеря функционального снабжения потребителей, а не потеря производства самого производителя: при полностью обнулённом p_K (rate_k.o. или demand_k.o.) и replay-подпитке cm[C_K] по траектории контроля (оплаченной из общего пула) линия ВЫЖИВАЕТ — 3/5 seed'ов, 782.8/763.0 рождений против 0/5 и 0 рождений в том же прогоне без подпитки (плечо B). Материал без читаемости не спасает: в плече D (cf_zero[C_K]) линия умирает при cm[C_K]=1.0≥0.75 и cf[C_K]=0, и исход D идентичен исходу B (где материала нет) — решает сигнал cf у потребителей, а не наличие материала. Уточняет C-132: смертельна потеря продукта ДЛЯ ПОТРЕБИТЕЛЕЙ, а не потеря оборотов производителя. Границы: спасение частичное (3/5; два seed'а падают на шаге 114 после ~98 рождений, причина не разрешена); в геноме Kind::Bottle у C_K два производителя (p_K и p_T), и после разблокировки p_T со-производит C_K нативно.
- **охват:** core/tests/shared_lineage.rs (n36_assembly_knockout, харнесс Herd) + core/src/constraint_dynamics.rs (forced_zero, external_base, allocated)
- **параметры:** пять плеч × пять seed'ов, горизонт 12000, maint_setup(Kind::Bottle), cooldown 50, J 2.4, cat_cost=true, cat_leak=0.1, degrade 0.4, Shared; prereg PREREG-ASSEMBLY-KNOCKOUT-001 rev 1-3
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2210`, [`docs/FINDING-2210.md`](FINDING-2210.md)

### C-135

- **утверждение:** При закрытом алфавите рост пространства признаков без новизны невозможен: при фиксированных шести процессах и четырёх ограничениях и покоординатной порче новое не представимо — copy_with_rates только снимает и переписывает needs, новых записей не добавляет; дублирования процессов и рождения новых ограничений нет, present не восстанавливается, vmax только уменьшается. Открытая эволюция в смысле L4 (появление новых способов организации) в этой онтологии не выразима; рост значений не заменяет роста алфавита. Формализует ранее висячую ссылку «C-1345» из FINDING-2196 §3 и очереди Q-106 (эрратум цикла 1403: документы цитировали незарегистрированный клейм; ссылка исправлена на C-135).
- **охват:** core/src/genome.rs (copy_with_rates, ProcSpec) + docs/FINDING-2196.md §3
- **параметры:** фиксированные шесть процессов и четыре ограничения; порча mu_proc/mu_edge/mu_needs только удаляет и переписывает
- **статус:** `bounded`; **опора:** doc
- **свидетельства:** [`docs/FINDING-2196.md`](FINDING-2196.md)

### C-136

- **утверждение:** Преимущество платы causally связано с СОБСТВЕННОЙ удовлетворённостью организма, а не с «любой наследуемой конструкцией»: в interior-режиме при плате a=2.0 свой sat удерживает структуру 3.959 из 4.000 (5/5, рождений 913.6, доля без зависимостей 0.000), молчание даёт 0.732, а тот же бюджет за ПЕРЕМЕШАННЫЙ sat (циклический сдвиг на 1, распределение показателей и бюджет сохранены, связь «свой sat → своя награда» разорвана) даёт 0.346 (5/5, доля без зависимостей 0.779) — sham почти равен молчанию по структуре. Гипотеза «плата за любую наследуемую конструкцию» для оси sat опровергнута; вместе с C-130 (ось продукта) это второй sham-подтверждённый канал, через который плата поддерживает именно организацию. Наблюдение (не замороженное предсказание): в sham рождений больше (1239.6 против 913.6) при почти нулевой структуре — размножение и удержание организации развязаны.
- **охват:** core/tests/shared_lineage.rs (n37_needs_sham, needs_sham + rotate_left(1) в блоке платы)
- **параметры:** interior-режим: содержание 0.02·(1+0.5·refs_j), плата a=2.0, J=2.4, cooldown=50, порча needs 0.02, горизонт 12000, пять seed'ов на плечо; sham — rotate_left(1) вектора sat
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2211`, [`docs/FINDING-2213.md`](FINDING-2213.md)

### C-137

- **утверждение:** «Цена — рычаг» (C-100) НЕ переносится на всё живое окно: в замороженной сетке 30 точек (cooldown 30-80 x J 1.8-3.0, нечётные fit / чётные held-out, плечи 0/0.02/0.04 x 5 seed'ов, горизонт 12000) знак B<A соблюдается на 17 из 20 сравнимых точек, но переворачивается при cooldown=80, J 2.1-2.7 (точки 27 fit, 28 held-out, 29 fit: B 1.700/1.950/1.699 против A 1.215/1.345/1.281) — на held-out точке 28 переворот подтверждён; шаг C<=B соблюдается на 19 из 20, единственный переворот на fit-точке 9 (40, 2.7): C 0.300 > B 0.233. Опорная точка (50, 2.4) воспроизвела n21 байт-в-байт (A 1.288, B 0.732, C 0.280, 5/5), прибор чист (дефект <1e-9, книга <1e-6 во всех 450 прогонах). Вывод по предрегистрации: окно описывается кусками, единый знак не заявляется; C-100 локален к окрестности точки (50, 2.4) и области cooldown 30-70.
- **охват:** core/tests/shared_lineage.rs (n38_price_window, run_grid_point: cooldown и J параметризованы)
- **параметры:** живой режим как n21: содержание base*(1+0.5*refs_j) при base>0, J параметризован, cooldown параметризован, порча needs 0.02, горизонт 12000, пять seed'ов на точку и плечо; плечи A=0, B=0.02, C=0.04; плата за предусловия выключена
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2212`, [`docs/FINDING-2214.md`](FINDING-2214.md)

### C-138

- **утверждение:** Алфавит организации МОЖЕТ расти: операторы роста G1 (дупликация present-процесса с новым id p_g{k}, дивергенцией vmax и needs, зеркалом записей producers), G3 (восстановление present) и G4 (рост vmax, кап 4.0) порождают новые наследуемые процессы при целых книгах мира. В приборном прогоне n39 (prereg PREREG-ALPHABET-001 + rev1–rev4, режим = историческое плечо B n21) все пять seed'ев плеча B (mu_grow=0.02) превысили стартовый алфавит 11: максимум по прогону «present-процессы + ограничения» = 13/12/13/12/13, 81 строка лога «рост:»; контроль A (mu_grow=0) держался ровно 11 и воспроизвёл историческое плечо B n21 байт-в-байт; дефект <1e-9 и книга <1e-6 во всех 10 прогонах. Закрытость алфавита (C-135/C-110) была свойством оператора copy_with_rates, а не онтологии: L4 выразим в рамках структурного потолка реализации (8 процессов, массивы динамики фиксированного размера); неограниченный рост и рождение ограничений (G2) требуют перевода массивов в Vec (backlog).
- **охват:** core/src/genome.rs (copy_with_growth, ProcSpec.id -> String), core/src/constraint_closure.rs (Process.id -> String), core/tests/shared_lineage.rs (Herd.mu_grow, n39_alphabet_growth)
- **параметры:** режим n21 плечо B: содержание 0.02·(1+0.5·refs_j), J=2.4, cooldown=50, порча needs 0.02, mu_proc=mu_edge=0, горизонт 12000, пять seed'ов 20261217+k на плечо; mu_grow: A=0, B=0.02; G1 vmax x[0.5,2.0], G4 x[1.0,1.5] кап 4.0, потолок 8 процессов
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2213`, [`docs/FINDING-2215.md`](FINDING-2215.md)

### C-139

- **утверждение:** Выросшая новизна ПЕРСИСТИРУЕТ под отбором общего пула, и персистирование зависит от наследования фенотипа новизны: в прогоне n40 (prereg PREREG-NOVELTY-001 + rev1, плечи A/B/S по 5 seed'ов, горизонт H=50 поколений) плечо B (mu_grow=0.02) дало долю организмов с alpha>11 на горизонте 1.000 во всех пяти seed'ах, а sham S (то же распределение ростов, но фенотип новизны пере-брасывается при каждом рождении) — в среднем 0.680; маржа 0.320 против замороженных 0.2. Контроль A воспроизвёл историку n39 байт-в-байт; книги целы во всех 15 прогонах. Честно: 2 seed'а B и 2 seed'а S не достигли H=50 за 12000 шагов (метрика на шаге 12000, reached=false); персистирование != конкурентное преимущество — в этом режиме рост не вычищается отбором.
- **охват:** core/tests/shared_lineage.rs (Org.generation, Herd.sham_grow, run_n40, n40_novelty_selection), core/src/genome.rs (copy_with_growth, G1 распределения)
- **параметры:** режим n21 плечо B: содержание 0.02, J=J_AFFORD, cooldown=LIVE_PAUSE, горизонт 12000 шагов, метрика на первом шаге max generation>=50 (иначе шаг 12000, reached=false), пять seed'ов SEED+k на плечо; mu_grow: A=0, B=0.02, S=0.02+sham_grow; sham пере-брос фенотипа p_g*: vmax x[0.5,2.0], needs подвыборка 0.5 + один %5 с вероятностью 0.5
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2214`, [`docs/FINDING-2216.md`](FINDING-2216.md)

### C-140

- **утверждение:** Квалификация C-139 по репликации и конкуренции (FINDING-2217): часть C-139 о персистировании роста в богатом режиме ПОДТВЕРЖДЕНА на свежих seed'ах (P2f: 4/5 seed'ов с долей >= 0.5, среднее 0.835; один seed провалился до 0.176), но часть о зависимости персистирования от наследования фенотипа НЕ ПОДТВЕРЖДЕНА (P3f ложен: sham 0.933 > B 0.835, направление перевернулось против n40) — эффект seed-зависим. В режиме конкуренции за пул (exploratory миксер s6) выросшая новизна проигрывает: Gn vs A 0.056, G vs A 0.020, G vs Gn 0.300 (больший vmax новизны хуже — добавочный процесс съедает энергию); null-контроль валиден (0.498). Подтверждение конкуренции — по замороженному PREREG-NOVELTY-002.
- **охват:** core/tests/shared_lineage.rs (n40f_novelty_selection_fresh_seeds, s6_grown_novelty_competition, Kinds G/Gn/Gn2)
- **параметры:** n40f: seed'ы SEED+1000+k, те же плечи и метрика что n40; s6: смеси 3:3, 20 прогонов x 1500 шагов, режим дефолтного run, Kinds G (p_g1 x1.5) / Gn (x1.0) / Gn2 (метка)
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2215`, `EXP-CARGO-2216`, [`docs/FINDING-2217.md`](FINDING-2217.md)

### C-141

- **утверждение:** Выросшая новизна НЕ имеет конкурентного преимущества в режиме миксера — подтверждено замороженным prereg на свежих seed'ах (третье измерение). s6c rev2 (PREREG-NOVELTY-002-rev2, seed'ы SEED+4000+k, 4 смеси x 20 прогонов x 1500 шагов): null Gn vs Gn2 = 0.509 (прибор валиден), presence Gn vs A = 0.014, advantage G vs A = 0.000, phenotype G vs Gn = 0.308, фиксаций 0; книги целы (max per-seed |defect+residual| = 7.5e-10). Disadvantage реплицирован тремя наборами seed'ов: exploratory s6 (0.498/0.056/0.020/0.300), void-запуск SEED+2000 (диагностика C1-C4: 0.496/0.000/0.000/0.337), confirmatory rev2 SEED+4000 (0.509/0.014/0.000/0.308). Механизм (гипотеза): добавочный процесс съедает энергию (structured_energy_demand, цена копирования); больший vmax новизны хуже. Q-129 отвечен: преимущества нет.
- **охват:** core/tests/shared_lineage.rs (s6c_novelty_competition_confirmatory rev2, Kinds G/Gn/Gn2/A)
- **параметры:** 4 смеси 3:3 x 20 прогонов x 1500 шагов, режим дефолтного run, свежие seed'ы SEED+4000+k; ячейки C1-C5 заморожены в PREREG-NOVELTY-002-rev2
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2217`, `EXP-CARGO-2216`, [`docs/FINDING-2218.md`](FINDING-2218.md)

### C-142

- **утверждение:** Каскад новизны (S1, ветвящееся отношение R0) НЕ подтверждён на свежих seed'ах — null-результат, записан один раз по фальсификатору ideas-документа. n42 (PREREG-NOVELTY-CASCADE-001, seed'ы SEED+3000+k, 5 seed'ов на плечо): контроль A чист (0 событий роста); R0(B)=0.000 (0/31 G1 с p_g-шаблоном) против exploratory n41 0.061 (2/33); sham R0(S)=0.021 >= B — сигнал каскада не отличается от перемешанного контроля; выращенные p_g создаются (31) и получают G4-модификации (7/54), но не служат шаблонами G1-дупликации; книги целы (defect 0, residual 1.3e-8). Гипотеза «новизна порождает новизну» в текущем режиме не подтверждена; определение гейта L4 (GOAL.md:24-25) остаётся корректным как определение, но свидетельства каскада нет; open_evolution остаётся на уровне 2.
- **охват:** core/tests/shared_lineage.rs (n42_cascade_confirmatory; parentage из рост-строк лога)
- **параметры:** 3 плеча (A mu=0 / B mu=0.02 / S sham) x 5 свежих seed'ов SEED+3000+k; R0 = доля G1-событий с p_g-шаблоном; ячейки K1-K5 заморожены в PREREG-NOVELTY-CASCADE-001
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2218`, [`docs/FINDING-2218.md`](FINDING-2218.md)

### C-143

- **утверждение:** Потоковая самооплата новизны ПОДТВЕРЖДЕНА замороженным prereg (PREREG-SELFPAY-003, confirmatory n62, свежие seed’ы SEED+12200+k, 5 seed’ов на плечо): Kind::Gf (дупликат p_food — добавка ПОСТАВКИ лимитирующего субстрата MOL_A) в maint собирается в 5/5 seed’ов (focal_alive 15–18, births 21–27) и в миксере на горизонте C-141 (1500 шагов) персистирует с mean final share 0.5091 (focal_alive 6/6/6/6/6, org-steps frac 0.509, deaths_after 0 в 5/5) — сосуществование с A на паритете; Kind::Gn/G (добавка только СПРОСА, тот же класс «+1 процесс») дают share 0.0000 и вымирают (deaths_after 30/30). Фальсификатор Gf≡Gn не сработал. Механизм (FINDING-2231): все каскадные процессы consume MOL_A, единственный поставщик p_food ≤1.0/шаг; знак потока добавочного процесса (поставка против спроса) решает судьбу линии. NOT-CLAIMED: персистенция ≠ преимущество ≠ каскад — гейт L4 (каскад R₀ новизны для Gf-линий) НЕ измерен; share 0.51 — паритет с A, не вытеснение; нюанс capacity-vs-inflow (в позднем окне лимит — приток FOOD). Квалифицирует C-141: disadvantage новизны зависит от знака потока конструкции, а не от факта «+1 процесс». ID-заметка: планировавшийся в записях 1412→1413 ID «C-144» заменён на C-143 — реестр последовательный, максимум был C-142; неформальная заметка «C-143 pending (OOA A–B)» регистрации не было, OOA получит следующий ID при наличии confirmatory.
- **охват:** core/tests/shared_lineage.rs (n62_selfpay003_confirmatory; Kinds Gf/Gn/G/A; maint_kinds + Herd::new)
- **параметры:** maint 300 шагов (сборка founders к шагу 200, focal_alive, births focal) + mixer 1500 шагов (горизонт C-141, final share по seed’ам, org-steps frac); 5 свежих seed’ов SEED+12200+k на плечо; prereg PREREG-SELFPAY-003 заморожен коммитом c686e0d1 ДО прогона
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2219`, [`docs/FINDING-2233.md`](FINDING-2233.md), `docs/prereg/PREREG-SELFPAY-003.md`

### C-144

- **утверждение:** Канал первого поколения каскада новизны в фоне потоковой самооплаты ПОДТВЕРЖДЁН на confirmatory-уровне, каскад второго поколения НЕ подтверждён — частичный результат по замороженному PREREG-CASCADE-Gf-001 (ветка partial §3). n64 (SEED+12400+k, 5 seed’ов на клетку, maint 12000 шагов, 7 клеток): в клетке Gf grow founder-дупликат p_gf выбран шаблоном G1 в 3 из 10 событий (M1b=3) против 0/28 в A grow (репликация null n42, C-142) и 0/11 в Gf grow_sham; pers_orgs 21 vs 11 (sham), max_depth_incl_fdup 2 vs 1 — viability выращенных линий зависит от наследуемого фенотипа (ветка интерпретации sham-контраста объявлена ДО прогона). R0_created (шаблон — G1-созданный p_g*) = 0.0000 во всех клетках (0/10 Gf grow, 0/28 A grow, 0/11 sham): каскад второго поколения не подтверждён ни в одном фоне. Полный фальсификатор prereg §3 (R0=0 И M1b=0) НЕ сработал; применена ветка partial — клейм L4 НЕ делается, гейт L4 (GOAL.md) не закрыт, open_evolution остаётся уровнем 2, фронт Q-137 закрыт с формулировкой «механический канал без каскада», охота не возобновляется. Клейм формулирует наличие контраста (3/10 vs 0/28 vs 0/11), не величину эффекта. Побочное наблюдение без клейма: в Gn grow события G1 принадлежат A-организмам смешанного стада (focal Gn вымер во всех seed’ах) и дают R0_created=0.0698 (3/43), max_depth=2 — малые counts, кандидат в отдельный будущий prereg, не результат.
- **охват:** core/tests/shared_lineage.rs (n64_cascade_gf_confirmatory; классификация rev1 по тегу линии лога, глубина по ключам (тег, id))
- **параметры:** 7 клеток: arms {A, Gf, Gn} x mu_grow {0, 0.02} + Gf grow_sham; founders [X x3, A x3]; maint 12000 шагов (горизонт n41); K=5 свежих seed’ов SEED+12400+k на клетку; метрики M1b / R0_created / max_depth / pers_orgs заморожены в PREREG-CASCADE-Gf-001 §4
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2220`, [`docs/FINDING-2235.md`](FINDING-2235.md), `docs/prereg/PREREG-CASCADE-Gf-001.md`

### C-145

- **утверждение:** Знак отбора на честности объявленного спроса задаётся масштабной инвариантностью правила дележа — ПОДТВЕРЖДЕНО confirmatory n66 на свежих seed'ах 5/5 по замороженному PREREG-DECLARE-001 rev1.1 (θ=0.15, замороженному ДО прогона). При пропорциональном правиле (масштабно-инвариантном) инфляция отбирается: честные вымирают во всех 5 seed'ах (0/8, 0/7, 0/15, 0/16, 0/7 живых), 0% честных рождений во всех окнах, инфляторы 100% (min_lam 0.205–0.323 ≫ κ=0.10 — ветка λ>κ знакового анализа). При абсолютном пороге θ=0.15 честность фиксируется: все живые честные в 5/5 (7/7, 7/7, 8/8, 9/9, 8/8), последние окна 100% (24/24, 27/27, 33/33, 25/25, 24/24), инфляторы вымирают. P3 (нейтральность sham) как заморожено НЕ подтверждено: sham-реверс реплицирован (P-sham за честность выше полосы 5/5; A-sham против 3/5, в полосе 2/5) — записано как наблюдение с гипотезами механизма (FINDING-2237 §3), не как опровержение ядра и не входит в текст клейма. Фальсификаторы Ф1–Ф3 не сработали; книги целы во всех 21 прогоне (max |residual+defect| 1.96e-10 < 1e-6). СКОПИРОВАННОСТЬ: клейм о правиле дележа и отборе на точности декларации при фиксированных типах bias (мутации b в rev1 нет); НЕ о возникновении языка или коммуникации de novo; НЕ об окупаемости самопознания (Q-132/S3); open_evolution уровень не меняется (остаётся 2).
- **охват:** core/tests/shared_lineage.rs (n66_declare_confirmatory; harness DECLARE: Genome.decl_bias, блок деклараций в дележе энергии с ценой-переносом в e_pool, sham rotate_left(1))
- **параметры:** 5 клеток N/P/A/As/Ps x K=5 свежих seed'ов SEED+12700..12704; founders 6 = 3 честных b=1.0 + 3 инфлятора b=1.5 (паттерн s6); энерго-пул миксер j_in=J_LOW=0.6, INFLOW=8.0, N_MAX_ENERGY=96; 3000 шагов; θ=0.15 константа (медиана d_true основателей шага 1 в N-control diagnostic n65 = 0.150000); κ=0.10; метрики и пороги заморожены в PREREG-DECLARE-001 rev1 §4–5
- **статус:** `established`; **опора:** doc, run
- **свидетельства:** `EXP-CARGO-2221`, [`docs/FINDING-2237.md`](FINDING-2237.md), `docs/prereg/PREREG-DECLARE-001.md`

## 7. Что измерено: индекс находок (623)

Каждая находка — замороженное предсказание, прогон и разбор, что сбылось и что опровергнуто.
Нумерованные находки идут по номеру, остальные — по имени файла детерминированно. Полные тексты — в файлах по ссылкам.

| # | находка | о чём |
|---|---|---|
| 0 | [`FINDING-0`](FINDING-CHANNEL-INTEGRITY.md) | # FINDING-CHANNEL-INTEGRITY — канал не портит длинную ASCII-строку: порча приходит из генерации |
| 0 | [`FINDING-0`](FINDING-CLAIM-PSTAR.md) | # FINDING-CLAIM-PSTAR — порог цены замыкания `P* = I/w`: прогноз, прогон, вердикт |
| 0 | [`FINDING-0`](FINDING-CLAIMS-WAVE.md) | # FINDING-CLAIMS-WAVE — мост «прогон → утверждение» для законов цены замыкания |
| 0 | [`FINDING-0`](FINDING-COT-BRIDGE.md) | # FINDING-COT-BRIDGE |
| 0 | [`FINDING-0`](FINDING-COT-PRICE-EXPORT.md) | # FINDING-COT-PRICE-EXPORT — можно ли записать цену в структуру, и что это доказывает |
| 0 | [`FINDING-0`](FINDING-CW2-ARM-A.md) | # FINDING-CW2-ARM-A — плечо A: внешнее содержание отменяет порог полностью |
| 0 | [`FINDING-0`](FINDING-CW2-ARMS.md) | # FINDING-CW2-ARMS — плечо C (разомкнутая цепь) и мир починки без переплаты |
| 0 | [`FINDING-0`](FINDING-CW2-BOUNDARY-THRESHOLD.md) | # Цена границы: порог ровно там, где заморожено, а смерть выше порога — мгновенная |
| 0 | [`FINDING-0`](FINDING-CW2-DC02-DISCRIMINATORS.md) | # На минимальном мире CW2 самоподдержание держится не балансом, а взаимным восстановлением: три различителя DC-02 дали названные числа |
| 0 | [`FINDING-0`](FINDING-CW2-REPAIRFLOOR.md) | # FINDING-CW2-REPAIRFLOOR |
| 0 | [`FINDING-0`](FINDING-CW2-VITALITY.md) | # FINDING-CW2-VITALITY |
| 0 | [`FINDING-0`](FINDING-CW4-KNOCKOUT.md) | # FINDING-CW4-KNOCKOUT — прогноз против движка: точка нокаута и цена спасения |
| 0 | [`FINDING-0`](FINDING-CW5-DIVISION.md) | # FINDING-CW5-DIVISION — деление по массе с наследуемым повреждением: деление не переводит часы границы |
| 0 | [`FINDING-0`](FINDING-DQ7-CHAIN.md) | # FINDING — D-Q7: спектральная цепочка в Lean одним утверждением |
| 0 | [`FINDING-0`](FINDING-DQ7-SYNTHESIS.md) | # FINDING — EXP-2026-4111: синтез D-Q7, кросс-gb замыкание ε_res |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4102.md) | # FINDING-EXP-2026-4102. Показатель скорости на градуированном исходе |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4103.md) | # FINDING-EXP-2026-4103. Численная проверка полюса death-reset |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4106.md) | # FINDING-EXP-2026-4106. Стирание износа: фактический исход `passed` |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4107.md) | # FINDING-EXP-2026-4107. Детерминированный B pilot: все предрегистрированные проверки выполнены |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4108.md) | # FINDING — EXP-2026-4108 v2: две границы F-032 подтверждены раздельно (коллапс способности vs голод от upkeep способности) |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4109.md) | # FINDING — EXP-2026-4109 v1 (D-Q5 closeout): скорость не измеряется отдельно от дозы; двухосевой порог не поддержан этой постановкой |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4110.md) | # FINDING — EXP-2026-4110 (D-Q7s): третья сетка h=1.5625e-5 при gb=0.2 |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4112.md) | # FINDING — EXP-2026-4112 (D-Q7r-PIPE): governed reproduction D-Q7r, третья сетка h=1.5625e-5 при gb={0.4,0.8} |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4113.md) | # FINDING — EXP-2026-4113 (DQ7T): робастность Aitken-экстраполяции c_R на 4-й сетке h=7.8125e-6 |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4114.md) | # FINDING — EXP-2026-4114 (DQ7L-PIPE v2): держится ли ε_res-замыкание при смене размера ящика L? |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4115.md) | # FINDING — EXP-2026-4115 (DQ7X): независимая проверка c_eig методом Чебышёв-коллокации |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4116.md) | # FINDING — EXP-2026-4116 (DQ7U): порядок Ричардсона для c_eig и предел на мелкой сетке |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4117.md) | # FINDING — EXP-2026-4117 (DQ7V): пол решателя floor(Pe, N) для коллокации DQ7 |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4119.md) | # FINDING — EXP-2026-4119: законы сохранения и минимальные сечения на трёх сетях closure-world |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4120.md) | # FINDING — EXP-2026-4120 (CWVIA): ядро жизнеспособности редуцированной модели (E,q) |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4121.md) | # `FINDING-EXP-2026-4121`: пара (замкнутость, самоподдержание) с рациональным сертификатом различает сети, а F-022 — нет |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4122.md) | # `FINDING-EXP-2026-4122`: формула ремонта точна при независимом ρ и ломается, когда ρ конкурирует за ту же пропускную способность |
| 0 | [`FINDING-0`](FINDING-EXP-2026-4123.md) | # FINDING-EXP-2026-4123 — D3: внутренний ремонт необратим, внешний rescue возвращает, но контроль `t_cross = 1283` не воспроизводится |
| 0 | [`FINDING-0`](FINDING-MATH-TC-CAP-dense.md) | # MATH-TC / DQ-CAP20: провал закона на CAP=200 — граница применимости (переходный режим), не дефект формы и не шум |
| 0 | [`FINDING-0`](FINDING-POLICY-SELECT.md) | # FINDING-POLICY-SELECT. `sustains` механизмом не стал и стать не может; отбор политики по энергии есть, но в частоту не накапливается |
| 0 | [`FINDING-0`](FINDING-PROD-NET-2.md) | # FINDING-PROD-NET-2 — смерть от платы за целость: порог `d·q_min` подтверждён, катализатор больше не вымывается |
| 0 | [`FINDING-0`](FINDING-PROD-NET.md) | # FINDING-PROD-NET — организация есть, мир гибнет; граница как продукт на этой сети не держится |
| 0 | [`FINDING-0`](FINDING-RNG-INSTRUMENT.md) | # RNG instrument battery: LCG v1 vs xoshiro256++ v1 |
| 0 | [`FINDING-0`](FINDING-S3-FORMULAS-V2.md) | # FINDING-S3-FORMULAS-V2 — точный порог ремонтной способности и два режима смерти |
| 0 | [`FINDING-0`](FINDING-S3-FORMULAS-V3-R1-VERIFY.md) | # S3-formulas-v3-r1 (v7): проверка раунда формализации 24 записей без прогона |
| 0 | [`FINDING-0`](FINDING-S3-FORMULAS-V3-R1.md) | # S3-formulas-v3-r1: формализация 24 записей без прогона |
| 0 | [`FINDING-0`](FINDING-a-rich-cell-feeds-one.md) | # FINDING: a rich cell feeds one organism, and the reason is the feeding rule |
| 0 | [`FINDING-0`](FINDING-above-the-ceiling.md) | # Above the ceiling: the energy buffer pays for the second organism |
| 0 | [`FINDING-0`](FINDING-action-helps.md) | # Находка: действие помогает — и пять провалов до этого |
| 0 | [`FINDING-0`](FINDING-alpha-converges.md) | # Находка: `α = 2μ/σ²` верна в непрерывном пределе |
| 0 | [`FINDING-0`](FINDING-alternating-field-collapses.md) | # FINDING: `alternating` — не перемежающееся поле. Оно выравнивается за 6 шагов |
| 0 | [`FINDING-0`](FINDING-answering-room.md) | # Находка: отвечающая комната — и почему ограниченный ответ держит |
| 0 | [`FINDING-0`](FINDING-ask-lean.md) | # Находка: программа спрашивает Lean |
| 0 | [`FINDING-0`](FINDING-behavior-fixed.md) | # Находка: поведение после исправления трассировки |
| 0 | [`FINDING-0`](FINDING-blind-memory-never-rests.md) | # FINDING: a blind `memory` organism never stands still |
| 0 | [`FINDING-0`](FINDING-boundary.md) | # Находка: принцип, который нельзя нарушить незаметно |
| 0 | [`FINDING-0`](FINDING-brake-knee.md) | # Находка: тормоз имеет плато, потом обрыв |
| 0 | [`FINDING-0`](FINDING-capacity-exact.md) | # Находка: формула ёмкости подтверждена точно на двух значениях |
| 0 | [`FINDING-0`](FINDING-capacity-formula.md) | # Находка: ёмкость среды — точная формула |
| 0 | [`FINDING-0`](FINDING-capacity-is-47.md) | # The capacity is 47, and food is not what limits it |
| 0 | [`FINDING-0`](FINDING-capacity-is-a-cliff.md) | > **SUPERSEDED 2026-11-12.** The formula in this note was swept only along `maintenance`, which exercises the numerator. Sweeping `income` (EXP-52) shows the divisor was wrong and the predicted capacity is a ceiling, not a reached value. See `docs/FINDING-the-capacity-law-measured-the-wrong-ceiling.md`. The measurements below are real; the interpretation is not. |
| 0 | [`FINDING-0`](FINDING-capacity-is-about-48.md) | # The capacity of the field is about 48, not 80 |
| 0 | [`FINDING-0`](FINDING-capacity-is-seating.md) | # FINDING: ёмкость задаётся посадкой, а не полем |
| 0 | [`FINDING-0`](FINDING-capacity-is-the-number-of-feeding-cells.md) | # Ёмкость поля — это число клеток, которые могут кормить |
| 0 | [`FINDING-0`](FINDING-capacity-law.md) | # FINDING: ёмкость клетки — закон найден |
| 0 | [`FINDING-0`](FINDING-capacity-proved.md) | # Находка: ёмкость — 7 теорем, формула доказана |
| 0 | [`FINDING-0`](FINDING-capacity.md) | # Находка: ёмкость среды — число клеток, а не формула |
| 0 | [`FINDING-0`](FINDING-checkerboard-freeze.md) | # Sighted organisms freeze into a checkerboard, and that is why it holds the most |
| 0 | [`FINDING-0`](FINDING-checkerboard-is-the-rule.md) | # The sighted rule freezes into a checkerboard, and that is a property of the rule |
| 0 | [`FINDING-0`](FINDING-common-reaction.md) | # Находка: общая реакция сдвигает, но стена сужает |
| 0 | [`FINDING-0`](FINDING-convergence.md) | # Находка: сходимость к равновесию — 7 теорем, и одна ложная гипотеза |
| 0 | [`FINDING-0`](FINDING-correct-equilibrium.md) | # Находка: правильная формула равновесия — аномалия решена |
| 0 | [`FINDING-0`](FINDING-crossing-does-not-scale.md) | # FINDING — точка безразличия не масштабируется с доходом |
| 0 | [`FINDING-0`](FINDING-crowding-is-two.md) | # FINDING: почему скученность 2, а не 10 |
| 0 | [`FINDING-0`](FINDING-crowding-law.md) | # FINDING: сколько организмов кормит одна клетка |
| 0 | [`FINDING-0`](FINDING-crowding-two-vs-ten.md) | # FINDING: crowding is 2, and `k_max = 10` was never a count |
| 0 | [`FINDING-0`](FINDING-cycle.md) | # Находка: среда работает |
| 0 | [`FINDING-0`](FINDING-damping-threshold.md) | # Находка: порог, а не склон |
| 0 | [`FINDING-0`](FINDING-deaths-not-on-poor.md) | # Находка: потери не от бедных клеток — организмы уходят раньше |
| 0 | [`FINDING-0`](FINDING-empty-is-not-rich.md) | # FINDING: an empty cell is not a richer cell |
| 0 | [`FINDING-0`](FINDING-equiv.md) | # Находка: эквивалентность `FFI.saturation` и `Saturation.spread` доказана |
| 0 | [`FINDING-0`](FINDING-excess-dies-fast.md) | # Находка: все лишние гибнут на шаге 10 — и поле выше равновесия |
| 0 | [`FINDING-0`](FINDING-ffi-works.md) | # Находка: мост работает — и что было не так |
| 0 | [`FINDING-0`](FINDING-ffi.md) | # Находка: Rust вызывает Lean |
| 0 | [`FINDING-0`](FINDING-field-above-equilibrium.md) | # Находка: поле стабилизируется — правильная метрика подтвердила |
| 0 | [`FINDING-0`](FINDING-field-law.md) | # Находка: зрение выравнивает поле — 7 теорем |
| 0 | [`FINDING-0`](FINDING-field-segregates.md) | # Поле не рушится — оно расслаивается |
| 0 | [`FINDING-0`](FINDING-field-stable.md) | # Находка: поле стабилизируется, организмы движутся |
| 0 | [`FINDING-0`](FINDING-formula-confirmed.md) | # Находка: формула ёмкости подтверждена решающим тестом |
| 0 | [`FINDING-0`](FINDING-frozen-ceiling.md) | # Находка: 9.37 — это потолок, а не равновесие |
| 0 | [`FINDING-0`](FINDING-gradient-is-transient.md) | # FINDING: a gradient is transient, and any take makes one |
| 0 | [`FINDING-0`](FINDING-growing-room.md) | # Находка: растущая комната — три неверных предсказания |
| 0 | [`FINDING-0`](FINDING-hole-closed.md) | # Находка: дыра закрыта — `set_position` теперь приватный |
| 0 | [`FINDING-0`](FINDING-income-is-the-readout-not-the-field.md) | # FINDING: доход 0.30 — это не закон поля, а насыщение счётчика энергии |
| 0 | [`FINDING-0`](FINDING-k-max-is-a-count.md) | # Ёмкость клетки: `k_max` — это число, а не запас |
| 0 | [`FINDING-0`](FINDING-kmax-does-not-depend-on-r.md) | # `k_max` не зависит от `r` — и предсказание EXP-20 было неверным |
| 0 | [`FINDING-0`](FINDING-measuring-medium.md) | # Находка: измеряющая среда — три способа испортить |
| 0 | [`FINDING-0`](FINDING-memory-hurts.md) | # Находка: память вредит, если ресурс кончается |
| 0 | [`FINDING-0`](FINDING-memory-sees-for-free.md) | # FINDING: `memory` sees its neighbours for free, and that is the whole of its movement |
| 0 | [`FINDING-0`](FINDING-memory-weak.md) | # Находка: память бесполезна, если организм видит только свою клетку |
| 0 | [`FINDING-0`](FINDING-memory-without-action.md) | # Находка: память без действия ничего не стоит |
| 0 | [`FINDING-0`](FINDING-motion-doubles.md) | # Находка: движение удваивает ёмкость среды |
| 0 | [`FINDING-0`](FINDING-movement-pays-only-when-cheap.md) | # FINDING — движение окупается только когда оно дёшево |
| 0 | [`FINDING-0`](FINDING-narrow-period.md) | # Находка: узкий период не оставляет следа — если дать время |
| 0 | [`FINDING-0`](FINDING-need-is-maintenance-not-cost.md) | # FINDING: `need` — что именно должен забрать организм, чтобы остаться живым |
| 0 | [`FINDING-0`](FINDING-no-push-limit.md) | # Находка: `spread = B/√3` — это предел без толчка |
| 0 | [`FINDING-0`](FINDING-noise-creates-not-preserves.md) | # Находка: шум создаёт различие, но не сохраняет его |
| 0 | [`FINDING-0`](FINDING-observe-vs-act.md) | # Находка: наблюдение безвредно, вред от воздействия |
| 0 | [`FINDING-0`](FINDING-one-per-cell-was-a-strategy.md) | # FINDING: «одна клетка — один организм» — это следствие стратегии, не закон поля |
| 0 | [`FINDING-0`](FINDING-optimum-answer.md) | # Находка: оптимальное время ответа — это время заполнения |
| 0 | [`FINDING-0`](FINDING-oscillation-costs.md) | # Находка: колебание дороже пути |
| 0 | [`FINDING-0`](FINDING-overcrowding.md) | # Находка: ёмкость — жёсткий предел при перенаселении |
| 0 | [`FINDING-0`](FINDING-p-is-artifact.md) | # Находка: `p = 0.2` — артефакт подгонки, не физическая величина |
| 0 | [`FINDING-0`](FINDING-pairs-not-queues.md) | # FINDING — на общей клетке платится ремонт, а не очередь |
| 0 | [`FINDING-0`](FINDING-percent-on-real-is-zero.md) | # FINDING: `%` on `ℝ` is zero, and the "fold" never folded anything |
| 0 | [`FINDING-0`](FINDING-random-plateau-failed.md) | # Эксперимент EXP-06: провал контроля |
| 0 | [`FINDING-0`](FINDING-reaction-law.md) | # Находка: закон реакции — почему любая реакция уводит от закона |
| 0 | [`FINDING-0`](FINDING-reading-is-not-eating.md) | # FINDING — reading is not eating (EXP-30) |
| 0 | [`FINDING-0`](FINDING-readout-is-one-step-ahead.md) | # FINDING: the readout is one step ahead of the energy it explains |
| 0 | [`FINDING-0`](FINDING-remember-is-choice.md) | # Находка: `remember` — не память, а однократный выбор |
| 0 | [`FINDING-0`](FINDING-repair-limit.md) | # Находка: ограничение ремонта вредит — и почему три раза не получалось |
| 0 | [`FINDING-0`](FINDING-sample-bias.md) | # Находка: выборочный `sd` смещён при малом `n` |
| 0 | [`FINDING-0`](FINDING-saturation-proved.md) | # Находка: закон насыщения доказан |
| 0 | [`FINDING-0`](FINDING-saturation.md) | # Находка: нет оптимума — есть насыщение |
| 0 | [`FINDING-0`](FINDING-self-maintenance.md) | # Находка: у самоподдержания есть цена |
| 0 | [`FINDING-0`](FINDING-self-measuring.md) | # Находка: ребёнок, который смотрит на себя |
| 0 | [`FINDING-0`](FINDING-sighted-depletes.md) | # Находка: зрение выравнивает поле, а не истощает его |
| 0 | [`FINDING-0`](FINDING-standing-is-a-third.md) | # FINDING: standing still is 1/3, and EXP-41 was a sample of 24 |
| 0 | [`FINDING-0`](FINDING-standing-is-not-free.md) | # FINDING — в однородном поле движение окупается |
| 0 | [`FINDING-0`](FINDING-standing-is-the-policy-branch.md) | # FINDING: standing still is the policy's own branch, not the density |
| 0 | [`FINDING-0`](FINDING-static-count-is-a-ceiling.md) | # The static count is a ceiling, not a forecast |
| 0 | [`FINDING-0`](FINDING-the-77-was-a-default.md) | # FINDING: the 77 was a default value |
| 0 | [`FINDING-0`](FINDING-the-cap-is-applied-after-the-spend.md) | # The cap is applied after the spend, so the spend is free when the organism is rich |
| 0 | [`FINDING-0`](FINDING-the-capacity-finding-was-reading-its-own-input.md) | # FINDING: the capacity finding was reading its own input |
| 0 | [`FINDING-0`](FINDING-the-capacity-is-a-line-not-a-number.md) | > **WITHDRAWN IN ITS CENTRAL CLAIM, 2026-11-12.** The table below is real data |
| 0 | [`FINDING-0`](FINDING-the-capacity-law-measured-the-wrong-ceiling.md) | # The capacity law was measuring the wrong ceiling |
| 0 | [`FINDING-0`](FINDING-the-corrected-law-predicts-the-measured-capacity.md) | # FINDING: the corrected equilibrium predicts the measured capacity exactly |
| 0 | [`FINDING-0`](FINDING-the-death-threshold-is-the-movers.md) | # FINDING: the death threshold is `income − damage·repair`, and it is the mover's |
| 0 | [`FINDING-0`](FINDING-the-default-level-was-a-condition-nobody-wrote.md) | # The default level was a condition nobody wrote |
| 0 | [`FINDING-0`](FINDING-the-field-argument-did-not-reach-the-binary.md) | # The field argument did not reach the binary |
| 0 | [`FINDING-0`](FINDING-the-field-was-never-uniform.md) | # FINDING: the field was never uniform — 0.88 is `M·r`, the starved fixed point |
| 0 | [`FINDING-0`](FINDING-the-late-deaths-are-latecomers.md) | # The late deaths are latecomers, not a queue |
| 0 | [`FINDING-0`](FINDING-the-late-deaths-are-queued-starvation.md) | # The late deaths are starvation in a queue, and the queue is longer than any stretch |
| 0 | [`FINDING-0`](FINDING-the-latecomer-walks-a-full-field.md) | # The latecomer walks a full field |
| 0 | [`FINDING-0`](FINDING-the-loss-is-a-line-not-a-constant.md) | # The loss is a line in the share taken, not a constant |
| 0 | [`FINDING-0`](FINDING-the-move-cost-is-charged-but-the-population-has-two-regimes.md) | # The move cost is charged, and the population has two regimes, not one |
| 0 | [`FINDING-0`](FINDING-the-nominal-levels-are-ceilings.md) | # The nominal levels are ceilings, not the levels organisms meet |
| 0 | [`FINDING-0`](FINDING-the-sighted-organism-eats-its-own-cell.md) | # FINDING: the sighted organism moves because it eats its own cell |
| 0 | [`FINDING-0`](FINDING-the-sitter-threshold-is-the-movers-and-the-offset-is-the-window.md) | # FINDING: the sitter's threshold is the mover's, and the offset is the window |
| 0 | [`FINDING-0`](FINDING-the-surplus-has-a-price.md) | # The surplus above the bound is bought with movement, and it has a price |
| 0 | [`FINDING-0`](FINDING-the-surplus-is-gated-by-the-tank.md) | # The surplus is gated by the energy ceiling, and the gate is derivable |
| 0 | [`FINDING-0`](FINDING-the-surplus-was-a-field-built-at-the-wrong-level.md) | # FINDING: the surplus above the bound was a field built at the wrong level |
| 0 | [`FINDING-0`](FINDING-the-tank-explanation-is-wrong.md) | # FINDING: the tank explanation is wrong, and the surplus decays |
| 0 | [`FINDING-0`](FINDING-third-threshold-failed.md) | # Находка: третий порог не подтвердился в реальном прогоне |
| 0 | [`FINDING-0`](FINDING-third-threshold.md) | # Находка: третий порог — устойчивость `k < 1 − r` |
| 0 | [`FINDING-0`](FINDING-tilt-formalized.md) | # Находка: `Std` кончается на делении рациональных |
| 0 | [`FINDING-0`](FINDING-tilt-holds.md) | # Находка: формула наклона держится в новом коде |
| 0 | [`FINDING-0`](FINDING-time-formalized.md) | # Находка: время до стены — формализовано |
| 0 | [`FINDING-0`](FINDING-time-to-narrow.md) | # Находка: комната тратится быстрее, чем `B/μ` — и шум входит во время |
| 0 | [`FINDING-0`](FINDING-trace-inconsistent.md) | # Находка: `direction` в трассировке снят до шага, поле — после |
| 0 | [`FINDING-0`](FINDING-transient-is-one-step.md) | # FINDING: транзиент — один шаг, а не десять |
| 0 | [`FINDING-0`](FINDING-transition-is-not-at-income.md) | # FINDING: точка перехода — не `poor = income`, а `poor·(1+r) = income` |
| 0 | [`FINDING-0`](FINDING-transition-wrong.md) | # Находка: формула насыщения неверна в начале |
| 0 | [`FINDING-0`](FINDING-two-branches-of-cell-level.md) | # FINDING: две ветви уровня клетки, и почему `0.88` — не `cStar` |
| 0 | [`FINDING-0`](FINDING-two-capacities.md) | # FINDING — две ёмкости, и почему их нельзя путать |
| 0 | [`FINDING-0`](FINDING-two-dead-crowding-laws.md) | # FINDING: два кандидата на закон тесноты умерли, третий выжил |
| 0 | [`FINDING-0`](FINDING-two-death-mechanisms.md) | # Находка: смерти разбросаны — два механизма |
| 0 | [`FINDING-0`](FINDING-two-equilibria.md) | # A cell has two equilibria, and the second seat rotates |
| 0 | [`FINDING-0`](FINDING-two-orders-of-the-step.md) | # FINDING: два порядка в шаге клетки — take-then-regrow vs regrow-then-take |
| 0 | [`FINDING-0`](FINDING-two-orders-two-equilibria.md) | # FINDING: два порядка операций — два равновесия |
| 0 | [`FINDING-0`](FINDING-two-regimes.md) | # Находка: два режима — почему формула работает |
| 0 | [`FINDING-0`](FINDING-verus-41.md) | # Находка: 41 verified — все 16 функций доказаны |
| 0 | [`FINDING-0`](FINDING-verus.md) | # Находка: Verus доказал реальный Rust-код |
| 0 | [`FINDING-0`](FINDING-wide-room.md) | # Находка: широкая комната — не широкая жизнь |
| 80 | [`FINDING-80`](FINDING-80-was-real-and-the-gradient-is-where-sighting-loses.md) | # FINDING: 80 was real, and the gradient is where sighting loses |
| 84 | [`FINDING-84`](FINDING-084-the-trace-cannot-place-an-organism.md) | # FINDING-084 — `trace` cannot place an organism, so three arms in a row were one arm |
| 85 | [`FINDING-85`](FINDING-085-a-fed-on-cell-settles-below-its-ceiling.md) | # FINDING-085 — a fed-on cell settles at `M − income·(1−r)/r`, not at `M` |
| 86 | [`FINDING-86`](FINDING-086-the-field-cannot-go-below-zero.md) | # FINDING-086 — the field cannot go below zero, so a starved cell sits at `M·r` |
| 87 | [`FINDING-87`](FINDING-087-crowding-is-the-survival-count.md) | # FINDING-087 — crowding 2 is `kSatCount`, and the default layout is random |
| 88 | [`FINDING-88`](FINDING-088-the-surplus-is-a-rotation.md) | # FINDING-088 — the surplus above the bound is a rotation, and it costs nothing to keep |
| 94 | [`FINDING-94`](FINDING-094-settled-level-law.md) | M = 2.0, r = 0.8, t = 0.6, need = 0.6 |
| 140 | [`FINDING-140`](FINDING-140-the-step-order-was-wrong.md) | # FINDING-140 — порядок шага был записан наоборот |
| 141 | [`FINDING-141`](FINDING-141-the-crowding-law.md) | # FINDING-141: the crowding law, and why the old capacity law was half of it |
| 142 | [`FINDING-142`](FINDING-142-the-look-order-decides-whether-memory-works.md) | # FINDING-142 — порядок «смотреть / есть» решает, выживет ли память |
| 143 | [`FINDING-143`](FINDING-143.md) | Поддержание себя — вопрос только внутри окна цены |
| 144 | [`FINDING-144`](FINDING-144.md) | Нижняя граница окна по `rho` — это `World::sustains()` |
| 145 | [`FINDING-145`](FINDING-145.md) | Обе границы «окна» по `rho` — арифметика организации починки |
| 146 | [`FINDING-146`](FINDING-146.md) | Стратегии починки различаются, и различие имеет число |
| 147 | [`FINDING-147`](FINDING-147.md) | Полоса различия стратегий — это `dr·ceil(1/dr)`, арифметика кадентности |
| 148 | [`FINDING-148`](FINDING-148.md) | Граница — край дискретной динамики, а не неравенство; условие кадентности 145 неверно при `rc >= capacity + surplus` |
| 149 | [`FINDING-149`](FINDING-149.md) | Край ёмкости `capacity + surplus` существует, но на грубой сетке ёмкостей край не он |
| 150 | [`FINDING-150`](FINDING-150.md) | Часы урона `K` выводятся: `ceil(1/dr)` верна почти всюду и неверна в нескольких ulp вокруг `1/n` |
| 151 | [`FINDING-151`](FINDING-151.md) | Граница жизни переживает конкуренцию, но её вход — доля организма, а не средняя доля клетки |
| 152 | [`FINDING-152`](FINDING-152.md) | Доля мёртвого организма освобождается: смерть слабого спасает сильных — но только у `Proportional` и только в полосе `rc` |
| 153 | [`FINDING-153`](FINDING-153.md) | Рождаемость — переключатель, а не найденное свойство: у модели появилось второе плечо, но по умолчанию оно выключено |
| 154 | [`FINDING-154`](FINDING-154.md) | Хеш динамики не был версионирован, и потому сравнивать его было нельзя |
| 155 | [`FINDING-155`](FINDING-155.md) | Среда не задаёт вопрос о памяти: идеальное знание поля не стоит ничего |
| 156 | [`FINDING-156`](FINDING-156.md) | Цена чтения и пики: вопрос о памяти всё ещё не появляется, но уже по другим причинам |
| 157 | [`FINDING-157`](FINDING-157.md) | Память научилась не смотреть: trade-off есть в направлении, но его величина ниже `mde` |
| 158 | [`FINDING-158`](FINDING-158.md) | Единица повторности — среда, а не сид |
| 159 | [`FINDING-159`](FINDING-159.md) | Память окупается в 13 % объявленного семейства сред — и в среднем хуже |
| 160 | [`FINDING-160`](FINDING-160.md) | Хвосты несимметричны: выигрыш стоит 4 шага, проигрыш — 10 000 |
| 161 | [`FINDING-161`](FINDING-161.md) | Катастрофа памяти — это остановка, а не плохая память |
| 162 | [`FINDING-162`](FINDING-162.md) | Правило выхода убирает катастрофу, убирая память |
| 163 | [`FINDING-163`](FINDING-163.md) | Поле с движущимся пиком: память в 770 раз хуже зрения |
| 164 | [`FINDING-164`](FINDING-164.md) | Модель перехода не спасает память: не хватает не правила, а невидимости |
| 165 | [`FINDING-165`](FINDING-165.md) | Последняя клетка таблицы заполнена: память проигрывает и там |
| 166 | [`FINDING-166`](FINDING-166.md) | Мера «богатства среды» насыщается: у карты одна рабочая ось |
| 167 | [`FINDING-167`](FINDING-167.md) | Чувствительность карты к инструменту: доля пар разрешает чуть больше, кодировка решает остальное |
| 168 | [`FINDING-168`](FINDING-168.md) | Кольцо против линии: вывод переносится, числа — нет |
| 169 | [`FINDING-169`](FINDING-169.md) | Наша отрицательность — не про память, а про мир, где никто не двигается |
| 170 | [`FINDING-170`](FINDING-170.md) | E4 выполнен: петля **замкнута** через чтение метки — и тянет не туда |
| 171 | [`FINDING-171`](FINDING-171.md) | Регион как блок: тяга к своему следу — это генератор колебаний |
| 172 | [`FINDING-172`](FINDING-172.md) | Порча региона создаёт силу — но откликаться на неё нечем |
| 173 | [`FINDING-173`](FINDING-173.md) | Среда заставила двигаться — и оказалось, что двигаться нельзя |
| 174 | [`FINDING-174`](FINDING-174.md) | Регион, который кормит и которого не видно: цена есть, политики нет |
| 175 | [`FINDING-175`](FINDING-175.md) | Политика ухода за регионом построена и проигрывает везде |
| 176 | [`FINDING-176`](FINDING-176.md) | Закон поддержания не зависит от размера мира: N ∈ {12, 24, 48, 96} |
| 177 | [`FINDING-177`](FINDING-177.md) | Полная граница подтверждена: два разных края в одном тесте |
| 178 | [`FINDING-178`](FINDING-178.md) | Закон применяется к реализованному избытку: `poor ≥ (maintenance + dr·rc)/regrow` |
| 179 | [`FINDING-179`](FINDING-179.md) | «Жизнь» Конуэя посчитана: детектор работает, наш прибор молчит |
| 180 | [`FINDING-180`](FINDING-180.md) | Поле без игрока: структура появилась — но не движется |
| 181 | [`FINDING-181`](FINDING-181.md) | Цена как испытание: у структуры есть край, и он очень узкий |
| 182 | [`FINDING-182`](FINDING-182.md) | Резерв на месте не помогает: платить надо не там, где живёшь |
| 183 | [`FINDING-183`](FINDING-183.md) | Поиск движения: детектор исправлен дважды, но положительный контроль не сработал |
| 184 | [`FINDING-184`](FINDING-184.md) | Положительный контроль не получился с четырёх попыток: нужен эталон, а не подбор |
| 185 | [`FINDING-185`](FINDING-185.md) | Положительный контроль пройден: скорость предсказана и измерена с ошибкой 0.4 % |
| 186 | [`FINDING-186`](FINDING-186.md) | На линии: фронт контроль проходит, импульс Баркли не идёт — и причина та же, дискретизация |
| 187 | [`FINDING-187`](FINDING-187.md) | Движение найдено: фронт Баркли едет, и скорость зависит от `eps` |
| 188 | [`FINDING-188`](FINDING-188.md) | Движение — это резерв: фронт переживает цену, которая убивала пятно |
| 189 | [`FINDING-189`](FINDING-189.md) | Скорость зависит от того, что **впереди**: к богатому быстрее, чем к бедному |
| 190 | [`FINDING-190`](FINDING-190.md) | Импульс не получен и на четвёртой попытке: рефрактерный хвост гаснет сам |
| 191 | [`FINDING-191`](FINDING-191.md) | То, что я называл фронтом, — не уединённый импульс: среда за ним не возвращается в покой |
| 192 | [`FINDING-192`](FINDING-192.md) | Неподвижные точки посчитаны: среда восстанавливается за 750 единиц времени, а я смотрел 120 |
| 193 | [`FINDING-193`](FINDING-193.md) | Ловушка: возбудимость требует большого `ε`, а при большом `ε` видно только затухание |
| 194 | [`FINDING-194`](FINDING-194.md) | Условие возбудимости выведено и проверено, но оно же закрывает ловушку |
| 195 | [`FINDING-195`](FINDING-195.md) | Две формы в одном мире: механизм есть, и он побитово невидим для прежних прогонов |
| 196 | [`FINDING-196`](FINDING-196.md) | Переделка политик изменила поведение, и закреплённый хеш этого не увидел |
| 197 | [`FINDING-197`](FINDING-197.md) | Гейт иногда краснеет от того, что сам пересобирает прибор |
| 198 | [`FINDING-198`](FINDING-198.md) | Владение: клетка помнит хозяина, и его можно потерять |
| 199 | [`FINDING-199`](FINDING-199.md) | Владение стоит и ничего не приносит: цена кусается, дохода нет |
| 200 | [`FINDING-200`](FINDING-200.md) | Притязание с зубами: доля чужака решает, кто выживет |
| 201 | [`FINDING-201`](FINDING-201.md) | Вопрос «возвращается ли забота» этим прибором не ставится: возвращение смешано с сытостью |
| 202 | [`FINDING-202`](FINDING-202.md) | Отбор работает, но сходиться не к чему: репертуар без ниш |
| 203 | [`FINDING-203`](FINDING-203.md) | Ниша, которая убивает: бедная клетка ниже содержания — не ниша, а смерть |
| 204 | [`FINDING-204`](FINDING-204.md) | Нишевая среда выбирает: смесь в градиенте не похожа ни на один ровный мир |
| 205 | [`FINDING-205`](FINDING-205.md) | Острова выбирают **память**, а не зрение |
| 206 | [`FINDING-206`](FINDING-206.md) | Ансамбль: память растёт с **расстоянием между островами**, а не с пунктирностью |
| 207 | [`FINDING-207`](FINDING-207.md) | Не монотонно: пик около периода 12, и только крайние значения различимы |
| 208 | [`FINDING-208`](FINDING-208.md) | Окно восприятия: `k = 1` — ровно прежнее правило, и это по построению |
| 209 | [`FINDING-209`](FINDING-209.md) | Окно не обгоняет память — во всяком случае, не доказано |
| 210 | [`FINDING-210`](FINDING-210.md) | Когда взгляд платный, память выигрывает decisively |
| 211 | [`FINDING-211`](FINDING-211.md) | Пересечение цены: поиск окупается, пока шесть взглядов стоят меньше ~37 % запаса |
| 212 | [`FINDING-212`](FINDING-212.md) | Доля 37 % держится для узкого окна и перестаёт значить что-либо, когда взгляд неоплатим |
| 213 | [`FINDING-213`](FINDING-213.md) | Доля 37 % — не закон: в богатом мире порог падает, а не растёт |
| 214 | [`FINDING-214`](FINDING-214.md) | Формы нет: порог существует, но его положение не разрешается этим прибором |
| 215 | [`FINDING-215`](FINDING-215.md) | Форма с частями: геометрия и экономия, и ошибка, пойматая тестом |
| 216 | [`FINDING-216`](FINDING-216.md) | Мутация формы: рост храповиком, и почему размер не может регулировать мутация |
| 217 | [`FINDING-217`](FINDING-217.md) | Отбор по форме работает: предел компактных подтверждён, но отбор заканчивается |
| 218 | [`FINDING-218`](FINDING-218.md) | Общий ресурс: конкуренция появилась, и победила **одна клетка** |
| 219 | [`FINDING-219`](FINDING-219.md) | Фиксированный расход даёт **интервал** размеров: структура имеет минимум и максимум |
| 220 | [`FINDING-220`](FINDING-220.md) | Проверка интервала: мир не оседает — он колеблется и растёт |
| 221 | [`FINDING-221`](FINDING-221.md) | Нейтральная точка мутации `p_grow ≈ 0.27`, и переход обрывистый |
| 222 | [`FINDING-222`](FINDING-222.md) | Почему интервал так и не появился: **платёжеспособность ≠ приспособленность** |
| 223 | [`FINDING-223`](FINDING-223.md) | Цена рождения, пропорциональная размеру: рост замедляется, но не исчезает |
| 224 | [`FINDING-224`](FINDING-224.md) | Интервал **наблюдается** — в медиане, а не в среднем |
| 225 | [`FINDING-225`](FINDING-225.md) | Медиана не следует за интервалом: 224-я была прочитана слишком щедро |
| 226 | [`FINDING-226`](FINDING-226.md) | Порог вымирания по постоянному расходу: между 11 и 12, но предсказание числа было неверным |
| 227 | [`FINDING-227`](FINDING-227.md) | Порог 11/12 объяснён наблюдаемым запасом, и все три предсказания подтвердились |
| 228 | [`FINDING-228`](FINDING-228.md) | Порог **не** масштабируется со стартовым запасом: он исчезает вместе с первой формой |
| 229 | [`FINDING-229`](FINDING-229.md) | Открытая проверка закрыта: порог задаёт **достижимая форма**, а не среда |
| 230 | [`FINDING-230`](FINDING-230.md) | Синтез не склеился: видимость среды **не** отбирает зрение |
| 231 | [`FINDING-231`](FINDING-231.md) | «Окно + память» реализовано — и предсказание 230-й **опровергнуто** |
| 232 | [`FINDING-232`](FINDING-232.md) | Окно бесполезно не из-за цены: оно не помогает и при почти бесплатном взгляде |
| 233 | [`FINDING-233`](FINDING-233.md) | Окно не меняет ничего — теперь это утверждение с интервалами |
| 234 | [`FINDING-234`](FINDING-234.md) | Пункт B3 плана не выполнен: скрытые факторы не попали в контракт прогонов |
| 235 | [`FINDING-235`](FINDING-235.md) | Критерий B4 выполнен — но он слабее, чем вопрос, на который отвечает |
| 236 | [`FINDING-236`](FINDING-236.md) | Пункт D-3 (CI) упирается в права токена, а не в код |
| 237 | [`FINDING-237`](FINDING-237.md) | Медиана внутри интервала **всегда** — цена рождения за размер ни при чём |
| 238 | [`FINDING-238`](FINDING-238.md) | В непрерывной мере `x = n/p` все три предсказания подтвердились |
| 239 | [`FINDING-239`](FINDING-239.md) | Старт не решает — но **клетка не переживает первый шаг вообще** |
| 240 | [`FINDING-240`](FINDING-240.md) | Моё объяснение в 239-й было неверным: доля запаса `0.76` к старту не относится |
| 241 | [`FINDING-241`](FINDING-241.md) | `0.760` измерена напрямую и верна; а моя поправка 240-й заявляет больше, чем различает прогон |
| 242 | [`FINDING-242`](FINDING-242.md) | Коридор сужен до `(6.5, 6.7)` — и **обе** формулы из него исключены |
| 243 | [`FINDING-243`](FINDING-243.md) | Граница клетки = **6.655**: доля запаса **чередуется**, и это объясняет обе неудачи |
| 244 | [`FINDING-244`](FINDING-244.md) | Формула чередования обобщается на три размера запаса |
| 245 | [`FINDING-245`](FINDING-245.md) | Спрос складывается между формами: `f₁ = 1 − Σd/S` — точно |
| 246 | [`FINDING-246`](FINDING-246.md) | Порог по числу форм выведен и подтверждён: `k ≤ 9` живёт, `k = 10` гибнет |
| 247 | [`FINDING-247`](FINDING-247.md) | Наследование организации **есть** — но линия не держит форму: она расходится |
| 248 | [`FINDING-248`](FINDING-248.md) | Возвращающая сила **работает**, но не удерживает хвосты: P2 и P4 опровергнуты |
| 249 | [`FINDING-249`](FINDING-249.md) | Пол работает; сила от расстояния — **нет**, и вот почему |
| 250 | [`FINDING-250`](FINDING-250.md) | Честная вероятность роста — **0.36**, а не 0.6; и честность не даёт устойчивости |
| 251 | [`FINDING-251`](FINDING-251.md) | Сила, привязанная к честной точке, **работает** — но постоянный сдвиг лучше; хвосты не закрывает ничто |
| 252 | [`FINDING-252`](FINDING-252.md) | Полоса по `x` не ограничивает размер: **`x` — безразмерное отношение** |
| 253 | [`FINDING-253`](FINDING-253.md) | Регулировать **число клеток** — правильный уровень; хвост закрывается впервые |
| 254 | [`FINDING-254`](FINDING-254.md) | Честная вероятность **падает с размером**: 0.36 для четырёх клеток, ≈0.27 для десяти |
| 255 | [`FINDING-255`](FINDING-255.md) | **Две разные честные вероятности:** 0.27 для числа клеток, 0.36 для отношения |
| 256 | [`FINDING-256`](FINDING-256.md) | Регулятор размера **держит три цели**: 4, 10, 16 — впервые за линию |
| 257 | [`FINDING-257`](FINDING-257.md) | Порог полосы: держит **до δ = 0.25 включительно**, дальше съезжает по одной клетке |
| 258 | [`FINDING-258`](FINDING-258.md) | Кожа: цена удержания целостности и **логарифмический** закон жизни без починки |
| 259 | [`FINDING-259`](FINDING-259.md) | Интенсивность самоподдержания **выбирается ценой**: 1.3 порога, а не максимум |
| 260 | [`FINDING-260`](FINDING-260.md) | Свободная кожа: **нужда остаётся, цена исчезает**; и мир поддерживающих **застывает** |
| 261 | [`FINDING-261`](FINDING-261.md) | Общий запас: предсказание **опровергнуто в обратную сторону**, и обмен через границу появился |
| 262 | [`FINDING-262`](FINDING-262.md) | Журнал по шагам: **сходимость к нужде с двух сторон**; три моих предсказания неверны |
| 263 | [`FINDING-263`](FINDING-263.md) | Точка сходимости измерена: **1.40–1.43 нужды**, и это запас, а не сама нужда |
| 264 | [`FINDING-264`](FINDING-264.md) | Надбавка 40 % — **не запас против шума**; и слишком узкая мутация убивает линию |
| 265 | [`FINDING-265`](FINDING-265.md) | Цена сдвигает надбавку — но только пока популяция жива; и в модели есть **потолок дохода** |
| 266 | [`FINDING-266`](FINDING-266.md) | «Просить по нужде» вознаграждает просьбу; «пул платит за починку» — обрушивает популяцию |
| 267 | [`FINDING-267`](FINDING-267.md) | Что отличает поддержание от постоянства: **зависимость от потока** |
| 268 | [`FINDING-268`](FINDING-268.md) | Замкнутый круговорот **возможен**: форма живёт на собственном распаде |
| 269 | [`FINDING-269`](FINDING-269.md) | Популяция на замкнутом круговороте: **мёртвые кормят живых** |
| 270 | [`FINDING-270`](FINDING-270.md) | Плательщики **выигрывают полностью**: умереть — значит подарить своё вещество другим |
| 271 | [`FINDING-271`](FINDING-271.md) | Карман делает форму **самодостаточной** — и уничтожает сообщество |
| 272 | [`FINDING-272`](FINDING-272.md) | Смешанный возврат: переход **плавный**, «резкости» нет |
| 273 | [`FINDING-273`](FINDING-273.md) | В этом учёте **нет тесного режима**: вещество либо в избытке, либо смертельно |
| 274 | [`FINDING-274`](FINDING-274.md) | Потолок на **вещество** делает карман преимуществом: население от 450 до 5000 |
| 275 | [`FINDING-275`](FINDING-275.md) | Личный запас стоит чего-то, только если вмещает **один шаг починки** |
| 276 | [`FINDING-276`](FINDING-276.md) | Порог личного запаса **следует за нуждой**: `u_min` при трёх разных `q_min` |
| 277 | [`FINDING-277`](FINDING-277.md) | Переход **раньше** полного шага: между 0.8 и 0.9 нужды, а не на самой нужде |
| 278 | [`FINDING-278`](FINDING-278.md) | Множитель порога **плывёт**: 0.80 → 0.90 → 0.95, постоянной нет |
| 279 | [`FINDING-279`](FINDING-279.md) | Порядок: **оболочка важнее содержимого** — первая организация в проекте |
| 280 | [`FINDING-280`](FINDING-280.md) | Порядок переворачивается, но связь **всё равно наносит урон** |
| 281 | [`FINDING-281`](FINDING-281.md) | Связь **не работала вовсе**; после исправления она даёт закон цены границы |
| 282 | [`FINDING-282`](FINDING-282.md) | Глубина: закон умножения **не подтвердился**, и я не выдаю его за результат |
| 283 | [`FINDING-283`](FINDING-283.md) | Глубина: **предел есть даже при полной починке** — 8 держится, 16 нет |
| 284 | [`FINDING-284`](FINDING-284.md) | Предел глубины **следует за распадом**: медленнее распад — глубже организация |
| 285 | [`FINDING-285`](FINDING-285.md) | Механизм предела глубины **не тот, что я назвал**: часть на полной починке равна 1, а гейт всё равно ≈0.5 |
| 286 | [`FINDING-286`](FINDING-286.md) | Механизм предела глубины — **цена**, а не недостача: `income − maintenance ≥ n · d · cost` |
| 287 | [`FINDING-287`](FINDING-287.md) | Цена глубины — **сумма всех починок**, а не `n·d`: уточнение границы |
| 288 | [`FINDING-288`](FINDING-288.md) | Цена растёт с ценой частей, но **вдвое дешевле полной починки**: целое держат не идеальным |
| 289 | [`FINDING-289`](FINDING-289.md) | Взаимное лицензирование **рушится совместно**: разделение в этой форме нежизнеспособно |
| 290 | [`FINDING-290`](FINDING-290.md) | Разделение возможно — но только если часть **производит больше, чем тратит** |
| 291 | [`FINDING-291`](FINDING-291.md) | Поддержка **не помогает** ровно тогда, когда нужна: у порога поддерживающая часть сама на минимуме |
| 292 | [`FINDING-292`](FINDING-292.md) | Цена разделения — **равновесие**, а не постоянная: голодающая часть просит меньше |
| 293 | [`FINDING-293`](FINDING-293.md) | Настоящая запись: плечи разделения проведены через контракт, и два совпадения хэшей — результат |
| 294 | [`FINDING-294`](FINDING-294.md) | Угасание работает: средняя жизнь при постоянном `q` равна `1/μ(q)` — 64-кратная разница вместо «жив/мёртв» |
| 295 | [`FINDING-295`](FINDING-295.md) | Ступеньки на месте старого порога **нет**: 147 → 165 вместо «мертва → жива» |
| 296 | [`FINDING-296`](FINDING-296.md) | Избыток покупает жизнь — до целости, а дальше упирается в неё же; и у угасания есть поглощающее состояние |
| 297 | [`FINDING-297`](FINDING-297.md) | Прошлое: две формы с одинаковой целостью **не равны**, и жизнь считается квадратным уравнением |
| 298 | [`FINDING-298`](FINDING-298.md) | Молодость даёт преимущество — но умеренное: 58 % против 42 % |
| 299 | [`FINDING-299`](FINDING-299.md) | Наследование не приводит к вытеснению: даже при 0.95 доля **0.765** |
| 300 | [`FINDING-300`](FINDING-300.md) | Вытеснения не наступает и при накоплении: пик при `inherit = 1.0`, дальше преимущество **слабеет** |
| 301 | [`FINDING-301`](FINDING-301.md) | Смертельный вход: вытеснения всё равно нет, но картина **немонотонна** и я её не объясняю |
| 302 | [`FINDING-302`](FINDING-302.md) | Предсказание не сработало: ряд **остался** немонотонным, а B при смертельном входе — «вертушка» |
| 303 | [`FINDING-303`](FINDING-303.md) | Доли **не устойчивы к размеру популяции**: 0.790 при 200 формах и 0.990 при 2000 |
| 304 | [`FINDING-304`](FINDING-304.md) | При большой популяции преимущество **почти вытесняет**: 0.997 против 0.790 — «вытеснения нет» было эффектом малого N |
| 305 | [`FINDING-305`](FINDING-305.md) | Вытеснение требует **сильного** преимущества: слабое даёт фиксированные 0.54 при любом размере |
| 306 | [`FINDING-306`](FINDING-306.md) | Порог найден и он **ровно при `inherit = 1`**: ниже повреждение сходится, на нём — нет |
| 307 | [`FINDING-307`](FINDING-307.md) | Закон `h < 1` проверен прямо: **плато 2.05** против **линейного роста до 181.9** |
| 308 | [`FINDING-308`](FINDING-308.md) | Плато расходится как **`1/√(1−h)`**, а не `1/(1−h)` — и точная формула найдена и проверена |
| 309 | [`FINDING-309`](FINDING-309.md) | Решающая проверка: корневой закон точен в пределах **1 %**, а `1/(1−h)` завышает в **6.8 раза** |
| 310 | [`FINDING-310`](FINDING-310.md) | Сбережение **не выгодно**: тратить всё лучше при любой частоте засух |
| 311 | [`FINDING-311`](FINDING-311.md) | При смертельной засухе оптимум **внутри**: 0.75, а не 1.0 — впервые появился выбор |
| 312 | [`FINDING-312`](FINDING-312.md) | Оптимум — **плато, а не пик**: разброс 3 %, и «тратить всё» отстаёт на 2 % |
| 313 | [`FINDING-313`](FINDING-313.md) | Оптимум **не определяется**: вершина переезжает от выборки к выборке, а плато **сужается** при большем числе сидов |
| 314 | [`FINDING-314`](FINDING-314.md) | Полоса создаётся **катастрофой**, а не метрикой: без неё выбор острый (86 %), с ней — плоский (10 %) |
| 315 | [`FINDING-315`](FINDING-315.md) | Две опасности дают **сдвигающуюся смесь**, но оптимум не всегда внутри |
| 316 | [`FINDING-316`](FINDING-316.md) | Последний кандидат на новизну **снят**: `√` у порога — универсальный масштаб складки |
| 317 | [`FINDING-317`](FINDING-317.md) | Цена кожи — **теневая цена**, и она равна нулю ровно тогда, когда не мешает лучшему использованию |
| 318 | [`FINDING-318`](FINDING-318.md) | Цена удержания **ломается**: 1 до излома, 3 после — и излом там, где перестаёт связывать ёмкость починки |
| 319 | [`FINDING-319`](FINDING-319.md) | Мера замыкания различает структуры: 0.25 у цепочки, 0.75 у частичного цикла, 1.0 у замкнутого |
| 320 | [`FINDING-320`](FINDING-320-price-rule-vs-derivative.md) | # FINDING-320 — цена до излома равна нулю, а не единице |
| 321 | [`FINDING-321`](FINDING-321-exam-verdict.md) | # FINDING-321 — экзамен теперь умеет сказать «недействителен» |
| 322 | [`FINDING-322`](FINDING-322-judge-marginals.md) | # FINDING-322 — смещение маргиналов судьи: не «невозможно», а «монетка при 0.15» |
| 323 | [`FINDING-323`](FINDING-323-graph-navigation.md) | # FINDING-323 — граф стал проходимым: свидетельство перестало быть строкой |
| 324 | [`FINDING-324`](FINDING-324-inheritance-audit.md) | # FINDING-324 — наследство политики: код был прав, документация врала |
| 325 | [`FINDING-325`](FINDING-325-rho-window.md) | # FINDING-325 — окно жизни меряется против избытка, а не против дохода |
| 326 | [`FINDING-326`](FINDING-326-off-positions.md) | # FINDING-326 — «выключенное положение» проверено трассами, а не обещанием |
| 327 | [`FINDING-327`](FINDING-327-order-protocol.md) | # FINDING-327 — преимущество по индексу принадлежит порядку, а не организму |
| 328 | [`FINDING-328`](FINDING-328-room-isotropy.md) | # FINDING-328 — комната изотропна по отражению, и это проверено |
| 329 | [`FINDING-329`](FINDING-329-cap-erasure.md) | # FINDING-329 — цена на потолке стирается из состояния, но не из мира |
| 330 | [`FINDING-330`](FINDING-330-doc-absences.md) | # FINDING-330 — утверждения об отсутствии перечислены, а не находятся случайно |
| 331 | [`FINDING-331`](FINDING-331-journal-parsing.md) | # FINDING-331 — пустой список проходил все правила: проверка, которая не могла провалиться |
| 332 | [`FINDING-332`](FINDING-332-absences-audit.md) | # FINDING-332 — 33 «утверждения об отсутствии»: пять о коде, двадцать восемь об измерении |
| 333 | [`FINDING-333`](FINDING-333-phase-diagram.md) | # FINDING-333 — фазовая карта «повреждение × цена починки» |
| 334 | [`FINDING-334`](FINDING-334-damage-recovery.md) | # FINDING-334 — сколько повреждения можно починить: линия, а не область |
| 335 | [`FINDING-335`](FINDING-335-order-identity.md) | # FINDING-335 — порядок обхода меняет не число выживших, а их имена |
| 336 | [`FINDING-336`](FINDING-336-provenance-by-label.md) | # FINDING-336 — метка «читал полный текст» сама делала узел свидетельством |
| 337 | [`FINDING-337`](FINDING-337.md) | Граф `kg/` был не пуст, а невидим: 12 рёбер против 84 |
| 338 | [`FINDING-338`](FINDING-338.md) | Полоса — плато выигрыша, а не проекция ядра выживания |
| 339 | [`FINDING-339`](FINDING-339.md) | Нейтральная точка мутации не зависит от длины прогона — F-014 к ней неприменима |
| 340 | [`FINDING-340`](FINDING-340.md) | κ-схема и абсолютная поддержка неразличимы, пока κ выводится из данных |
| 341 | [`FINDING-341`](FINDING-341.md) | # FINDING-341 — ремонт падает с повреждением только в фокусных методах |
| 342 | [`FINDING-342`](FINDING-342.md) | # FINDING-342: излом цены, скачок состояния и необратимость — три разные подписи |
| 343 | [`FINDING-343`](FINDING-343.md) | # FINDING-343: «плато» F-002 — не плато, а снимок на конечном горизонте |
| 344 | [`FINDING-344`](FINDING-344.md) | # FINDING-344: три «неверифицированных» числа Reznik подтверждены по сырому Dataset S1 |
| 345 | [`FINDING-345`](FINDING-345.md) | # FINDING-345: одна экспонента `exp(−D/D_cap)` не описывает три набора данных о репарации |
| 346 | [`FINDING-346`](FINDING-346.md) | # FINDING-346: v3 — параметр насыщения относится к эндпоинту, а не к системе |
| 347 | [`FINDING-347`](FINDING-347.md) | # FINDING-347: показатель `ε^(2/3)` подтверждён для прямого перехода и нарушен для обратного |
| 348 | [`FINDING-348`](FINDING-348.md) | # FINDING-348: κ ≈ 1/PAL = 0,57–0,59 — совпадение по числу, а не по слову |
| 349 | [`FINDING-349`](FINDING-349.md) | # FINDING-349: `κ = 1/PAL` — тождество, а содержимое в том, что κ не константа |
| 350 | [`FINDING-350`](FINDING-350.md) | # FINDING-350: `κ = 1/PAL` в диапазоне 0,29–0,58 — одно число в модели описывает только покой |
| 351 | [`FINDING-351`](FINDING-351.md) | # FINDING-351: Аудит v3 recruitment-формулы — числа подтверждены, граница R(0)=C0 требует оговорки |
| 352 | [`FINDING-352`](FINDING-352.md) | # FINDING-352: Двухосевая запись (L/L*)+(v/v*)²≤1 штрафует снижение нагрузки: квадрат по скорости не различает знак |
| 353 | [`FINDING-353`](FINDING-353.md) | # FINDING-353: v3 воспроизводит оба набора одной парой параметров — впервые за три версии |
| 354 | [`FINDING-354`](FINDING-354.md) | # FINDING-354: запись «единицы добавлены» разошлась с кодом — исправлено |
| 355 | [`FINDING-355`](FINDING-355.md) | # FINDING-355: FORMULA-GENERAL — две чужие локаторы, фантомная ссылка B13-06 и окно-зависимость w |
| 356 | [`FINDING-356`](FINDING-356.md) | # FINDING-356: основание для v3 статистически не значимо — «инверсия» может быть шумом |
| 357 | [`FINDING-357`](FINDING-357.md) | # FINDING-357: Широкая область `docs/FINDING-*.md` проходит `take` без предупреждения |
| 450 | [`FINDING-450`](FINDING-450.md) | # FINDING-450: RD-модель не объясняет замедление RIF — эндпоинт опять решает |
| 451 | [`FINDING-451`](FINDING-451.md) | # FINDING-451: два «якорных» числа переключателя не имеют атома в карте |
| 452 | [`FINDING-452`](FINDING-452.md) | # FINDING-452: у C-002 появилась пара по величине — но только частичная |
| 453 | [`FINDING-453`](FINDING-453.md) | # FINDING-453: цитата в узле `L-073` обрезана на полуслове |
| 454 | [`FINDING-454`](FINDING-454.md) | # FINDING-454: показатель 2/3 в складке — это скорость свипа, а не несовершенство |
| 455 | [`FINDING-455`](FINDING-455.md) | # FINDING-455: 20 узлов помечены `extracted`, но источника у них нет |
| 456 | [`FINDING-456`](FINDING-456.md) | # FINDING-456: схема не умеет связывать формулу с литературным узлом |
| 457 | [`FINDING-457`](FINDING-457-repair-wear-hidden-memory.md) | Ремонтный износ — скрытая память: при равном состоянии история укорачивает жизнь на ~44 шага |
| 458 | [`FINDING-458`](FINDING-458-raf-weak-predicate-passes-what-instrument-rejects.md) | # FINDING-458 — слабый предикат RAF пропускает сеть, которую прибор отвергает |
| 1925 | [`FINDING-1925`](FINDING-1925-is-one-draw.md) | # FINDING: 1.925 — это один бросок, а не второй закон |
| 2026 | [`FINDING-2026`](FINDING-2026-11-12-rationed-take.md) | # FINDING 2026-11-12 — the rationed take is 0.65, not 0.75 |
| 2027 | [`FINDING-2027`](FINDING-2027.md) | # FINDING-2027 — граница выживания в три режима (поправка к FINDING-143) |
| 2028 | [`FINDING-2028`](FINDING-2028.md) | Запись L-060: sha256 сходится, а документ под ним — другая статья |
| 2029 | [`FINDING-2029`](FINDING-2029.md) | §3 первоисточника судит: `supp(R0)` — участники реакций набора, а не замыкание еды |
| 2030 | [`FINDING-2030`](FINDING-2030.md) | Текст 2018 года лежал на диске с 5 декабря: CP определена, и наш контрпример — граница её области |
| 2031 | [`FINDING-2031`](FINDING-2031.md) | CP измерена: контрпример выжил, но ни одна из наших сетей не попадает в область теоремы |
| 2032 | [`FINDING-2032`](FINDING-2032.md) | Теорема проверена на своей сети RN: держится на четырёх из пяти, ломается только на реакции без катализа |
| 2033 | [`FINDING-2033`](FINDING-2033.md) | Самоподдержание переписано по определению: на вердикты теоремы это не влияет, а предикат был другим |
| 2034 | [`FINDING-2034`](FINDING-2034.md) | Пример самих авторов лежит на границе теоремы, а область этой границы была названа неверно |
| 2035 | [`FINDING-2035`](FINDING-2035.md) | `RN` в теореме строится из `R'`, а не из всей сети: три цикла мы мерили разницу прочтений, а не область теоремы |
| 2036 | [`FINDING-2036`](FINDING-2036.md) | Самоподдержание стало конструкцией: свидетель из доказательства §3 совпадает с решателем на 341 наборе |
| 2037 | [`FINDING-2037`](FINDING-2037.md) | Объединение держит RAF и теряет замкнутость — но на нашем материале это видно только в фикстуре |
| 2038 | [`FINDING-2038`](FINDING-2038.md) | Ингибирование даёт неединственность замкнутых множеств, но не свободу исхода |
| 2039 | [`FINDING-2039`](FINDING-2039.md) | `min_slack` — масштаб свидетеля; терминал — не аттрактор; ноль в случайном классе — про мощность |
| 2040 | [`FINDING-2040`](FINDING-2040.md) | Свобода исхода не гибнет от добавки, но дешевеет с каждой, и добавка умеет её создавать |
| 2041 | [`FINDING-2041`](FINDING-2041.md) | Свободу исхода убивают только СРАБОТАВШИЕ добавки; половина добавок немая, и вся разница плеч — от этого |
| 2042 | [`FINDING-2042`](FINDING-2042.md) | Баланс закрыт, «немота» не свойство потолка, но сама метрика от потолка зависит |
| 2043 | [`FINDING-2043`](FINDING-2043.md) | Потолок счётчика стабилизируется на `K = 3` — кроме одной клетки; размер фазового пространства долю не объясняет |
| 2044 | [`FINDING-2044`](FINDING-2044.md) | Число аттракторов — функция потолка; устойчива только МЕТКА исхода |
| 2045 | [`FINDING-2045`](FINDING-2045.md) | Метка работает и на трёх линиях (100 % устойчива), а скелет симметричен: 46.9 % побед — шум |
| 2046 | [`FINDING-2046`](FINDING-2046.md) | У трёхлинейного скелета нет стороны; класс «одна линия» появляется только с `k ≥ 2` |
| 2047 | [`FINDING-2047`](FINDING-2047.md) | Доля сетей с одной уцелевшей линией насыщается: ~10.6 % на трёх линиях против ~40 % на двух |
| 2048 | [`FINDING-2048`](FINDING-2048.md) | Число линий — параметр устойчивости: полный коллапс падает 36.4 → 9.2 → 0.4 %, а «насыщение» на трёх линиях отозвано |
| 2049 | [`FINDING-2049`](FINDING-2049.md) | След, а не жизнь: «класс сосуществования» — разовый запуск, и это видно в обоих формализмах |
| 2050 | [`FINDING-2050`](FINDING-2050.md) | Полоса одиночных на трёх линиях 15–19 % без различимого роста после `k = 8`, на четырёх — плавный рост до полки 3.2–3.6 % |
| 2051 | [`FINDING-2051`](FINDING-2051.md) | След в классе: 10–15 % терминалов несут молекулу, которую уже ничто не производит |
| 2052 | [`FINDING-2052`](FINDING-2052.md) | Под меткой работы класс сосуществования почти пуст: «частично» 492 → 5, «все живы» 0.7 → 0.1 % |
| 2053 | [`FINDING-2053`](FINDING-2053.md) | Пары линий равномерны под обеими метками, но «все три живы» присутствие завышает на 13–24 % |
| 2054 | [`FINDING-2054`](FINDING-2054.md) | Счётная граница Левина не держится: одна добавка добавляет до трёх классов, и решает не «свой ингибитор», а живой |
| 2055 | [`FINDING-2055`](FINDING-2055.md) | Средний сдвиг от одной добавки не растёт с числом линий (+1.1 при двух и при семи), растёт только хвост — до числа линий |
| 2056 | [`FINDING-2056`](FINDING-2056.md) | Без добавок обход добавляет РОВНО один класс при любом числе линий — и поправка к 2055 |
| 2057 | [`FINDING-2057`](FINDING-2057.md) | Запас и работа — взаимоисключающие состояния одного мира; сток даёт работу, но не сожительство |
| 2058 | [`FINDING-2058`](FINDING-2058.md) | Поправка к 2057: от потолка продукта устояло, «скорость не решает» и «запас ни разу не совпал» — нет |
| 2059 | [`FINDING-2059`](FINDING-2059.md) | Сожительство не даётся ни порядком, ни стартом: победителя решает гонка за пищу, и линия всегда одна |
| 2060 | [`FINDING-2060`](FINDING-2060.md) | Сожительство достигается порогом запрета, а не параметрами: граница между 0.9 и 1.0 |
| 2061 | [`FINDING-2061`](FINDING-2061.md) | Долю сожительства задаёт потолок пищи, и задаёт арифметикой: b = 50·min(4, capF − 2) |
| 2062 | [`FINDING-2062`](FINDING-2062.md) | Классов исхода в мире два, а не три: коллапс не определён, потому что никто не умирает |
| 2063 | [`FINDING-2063`](FINDING-2063.md) | Код назвал законы: 5 анкеров в шапке и прибор, который не принимает пустой список |
| 2064 | [`FINDING-2064`](FINDING-2064.md) | Доказательство прогона стало данными: журнал, который сверяется с реестром |
| 2065 | [`FINDING-2065`](FINDING-2065.md) | Предикат у находки стал правилом с потолком, который ходит только вниз |
| 2066 | [`FINDING-2066`](FINDING-2066.md) | Предикат, который проверял длину: пять дыр, найденных sceptic-ом, и что вместо них |
| 2067 | [`FINDING-2067`](FINDING-2067.md) | Три линии: остаток потолка делится по потребностям, а очередь едоков решает, кому он достанется |
| 2068 | [`FINDING-2068`](FINDING-2068.md) | Перепрогон законов перестал повторяться: кэш по sha256 входов, 10 минут → 0.1 секунды |
| 2069 | [`FINDING-2069`](FINDING-2069.md) | Движок цикла не даёт: на записанной точке урон равен нулю все 200 шагов, а не ходит по кругу |
| 2070 | [`FINDING-2070`](FINDING-2070.md) | Мера запаса, инвариантная к инертной молекуле, оказалась вырожденной: у замкнутого RAF она равна нулю |
| 2071 | [`FINDING-2071`](FINDING-2071.md) | Мера жёсткости связи `eps_rel`: инвариантна, и на семействе связей равна `(1−θ)/(1+θ)` |
| 2072 | [`FINDING-2072`](FINDING-2072.md) | Стенд построен, а формула не перенеслась: на кольце мера вырождается |
| 2073 | [`FINDING-2073`](FINDING-2073.md) | Внутренний плательщик держит границу при `part_rate ≥ decay`, но роста нет: потолок вида его запрещает |
| 2074 | [`FINDING-2074`](FINDING-2074.md) | Деление удваивает цену шага, а цепь платит 0.020 части: второй клетки в этом мире не бывает, и деление смертельно |
| 2075 | [`FINDING-2075`](FINDING-2075.md) | Цена клетки делится на масштаб цепи: порог ставки равен `units · decay / scale`, и двухклеточная граница наконец оплачивается |
| 2076 | [`FINDING-2076`](FINDING-2076.md) | Потолок цепи задаёт ставка промежуточной реакции, а не потолки пулов: восемь раз по пулу не сдвинули ничего, вдвое по ставке сдвинули ровно вдвое |
| 2077 | [`FINDING-2077`](FINDING-2077.md) | Край формулы — не цепь, а починка за шаг: полная граница возможна не больше `repair_rate/decay = 2.5` клеток, и это число не двигается масштабом цепи |
| 2078 | [`FINDING-2078`](FINDING-2078.md) | Починка задаёт предел роста линейно: полных клеток ровно `repair_rate/decay` (1 / 2 / 5 при 0.02 / 0.05 / 0.10), а пул части — стена, которая обрывает, а не подрезает |
| 2079 | [`FINDING-2079`](FINDING-2079.md) | Вилка роста сходится как минимум трёх стен: 27 клеток сетки, каждая стена по очереди связывает |
| 2080 | [`FINDING-2080`](FINDING-2080.md) | Энергия не входит в вилку роста, потому что в этом мире недостача поддержания не считается долгом |
| 2081 | [`FINDING-2081`](FINDING-2081.md) | Поддержание как долг ставит энергию четвёртой стеной вилки: бюджеты 9.08 / 4.76 / 2.44 клетки проверены, 8 клеток с долгом садятся на 4.5 |
| 2082 | [`FINDING-2082`](FINDING-2082.md) | Долг не двигает три стены, пока энергия свободна: сетки 1245 и 1246 перепрогнаны с включённым upkeep, сдвиг 0 из 27 |
| 2083 | [`FINDING-2083`](FINDING-2083.md) | Масштаб цепи не делает вилку немонотонной: цена цепи за часть постоянна при широкой цепи, предел держит энергия 2 клетки |
| 2084 | [`FINDING-2084`](FINDING-2084.md) | Пределы вилки делятся на decay: девять клеток из девяти на трёх значениях износа, вдвое меньший decay удваивает предел до потолка вида |
| 2085 | [`FINDING-2085`](FINDING-2085.md) | Вилка ограничивает массу, а не число клеток: деление уводит клетки к потолку вида при любом бюджете |
| 2086 | [`FINDING-2086`](FINDING-2086.md) | Деление при доле дочери больше 0.5 печатает массу: 61.75 за 600 шагов при потолке 8.0, а при потолке 1.0 часть её обрезается |
| 2087 | [`FINDING-2087`](FINDING-2087.md) | Запрет печати массы делает вилку пределом массы: 5.00 при любой доле дочери, а названное созданное доходит до 29.29 |
| 2088 | [`FINDING-2088`](FINDING-2088.md) | Оплата создания: 18.92 оплаченного против 15.49 отказанного, а запас энергии созданное уменьшает |
| 2089 | [`FINDING-2089`](FINDING-2089.md) | Цена создания двигает произведённое, но не удержанное: 61.75 → 0, а масса одна и та же 5.00 |
| 2090 | [`FINDING-2090`](FINDING-2090.md) | Потолок вида обходится делением: масса 10.00 при потолке 8.00, и цена создания этого не меняет |
| 2091 | [`FINDING-2091`](FINDING-2091.md) | Вторая редакция 2090: потолок вида не обходится, а ошибочной была моя проверка — сравнивал массу с потолком одной клетки |
| 2092 | [`FINDING-2092`](FINDING-2092.md) | Потолок вида может быть стеной: при caps[SKIN] 0.25 масса 2.00 при бюджете 10.00, и потолок связывает в 4 точках из 6 |
| 2093 | [`FINDING-2093`](FINDING-2093.md) | Критерий деления сравнивает сумму, а не клетку: при пороге 1.0 организация доходит до восьми клеток с долей 0.625, и «клетка» в законе читается двояко |
| 2094 | [`FINDING-2094`](FINDING-2094.md) | Число клеток равно ceil(бюджет/порог), а масса остаётся бюджетом: двенадцать точек из двенадцати, и предсказание 1261 (floor) опровергнуто |
| 2095 | [`FINDING-2095`](FINDING-2095.md) | Организация умеет только прибавлять: при падении бюджета вдвое клеток осталось 2 вместо 1, а доля на клетку села ровно на половину порога |
| 2096 | [`FINDING-2096`](FINDING-2096.md) | Своё состояние превращает бюджет в порог: при `repair = decay·capacity` масса прыгает с 0.0003 на 8.0000, промежуточных состояний нет |
| 2097 | [`FINDING-2097`](FINDING-2097.md) | Второе время делает историю значимой: одни правила, старт 1.00 → 8.0000, старт 0.50 → 5.6458 |
| 2098 | [`FINDING-2098`](FINDING-2098.md) | Опыт сдвигает рабочую точку, а не предел: лучшее прошлое даёт +15% массы в переходе и ни грамма в пределе |
| 2099 | [`FINDING-2099`](FINDING-2099.md) | Закалка поднимает предел (3.4950 против 2.5000) по закрытой формуле, но прошлое предел не выбирает |
| 2100 | [`FINDING-2100`](FINDING-2100.md) | Линия о памяти и опыте стартовала ниже собственного порога смерти: в живом мире различие прошлых исчезает, а порог из 2096 остаётся |
| 2101 | [`FINDING-2101`](FINDING-2101.md) | Живой старт по всей линии 1240–1267: плечо 1260 стартует живым, плечи 1261–1266 — мёртвыми, а «полная граница при малом потолке» не собирается вовсе |
| 2102 | [`FINDING-2102`](FINDING-2102.md) | Правило клеток в живом мире: `ceil(бюджет/порог)` выполняется 12 точек из 12 при старте линии и рассыпается при старте на потолке вида — число клеток следует за стартовой массой, а не за бюджетом |
| 2103 | [`FINDING-2103`](FINDING-2103.md) | Линия роста тоже стартовала мёртвой, но её главный вывод выживает в живом мире: профицит 10.00 против дефицита 5.00 — ровно два бюджета |
| 2104 | [`FINDING-2104`](FINDING-2104.md) | Профиль исследовательского мира: конструктор отказывает мёртвому старту, массе сверх ёмкости и нездоровым числам — три отказа и одно разрешение |
| 2105 | [`FINDING-2105`](FINDING-2105.md) | Порог 2096 — не порог смерти, а порог насыщения: неподвижная масса равна min(починка/распад, потолок вида), пять точек из пяти; в таблицу 2100 попала чужая строка |
| 2106 | [`FINDING-2106`](FINDING-2106.md) | Нок процесса производства деталей убивает мир за 89 шагов, но вернуть процесс можно только в первые 5: sham удерживает массу, пока подвоз включён, и падает сразу после снятия |
| 2107 | [`FINDING-2107`](FINDING-2107.md) | Окно восстановимости задаёт процесс, ближайший к ремонту: 8 шагов при ноке деталей, 16 при ноке сборки COMP2, и 8 при двух ноках сразу — глубокий нок маскируется |
| 2108 | [`FINDING-2108`](FINDING-2108.md) | Способность чинить как состояние: урон границе излечим, урон машинерии — поглощающий, но разных пределов по истории нет — механизм даёт бистабильность |
| 2109 | [`FINDING-2109`](FINDING-2109.md) | У бистабильности есть измеренная граница: способность ниже 0.02–0.12 гибельна, и граница почти масштабируется как 0.023·cap_wear/cap_build |
| 2110 | [`FINDING-2110`](FINDING-2110.md) | Формула границы прошла held-out: три точки вне сетки подбора дали отклонения 1.4% / 10.1% / 12.6% |
| 2111 | [`FINDING-2111`](FINDING-2111.md) | Материальная машинерия не сделала предел функцией истории: при избытке деталей история стирается (0.8873 у всех), при дефиците мир гибнет (0.0000), и различие остаётся только у мёртвых (0.3888 / 0.1235 / 0.0000) |
| 2112 | [`FINDING-2112`](FINDING-2112.md) | PREREG-2120 исполнен: распределённая машинерия даёт предел по истории (0.9743 против 0.7265), но замороженные числа и контроль не сошлись — исход «неопределённый» |
| 2113 | [`FINDING-2113`](FINDING-2113.md) | PREREG-2130 исполнен: ребро «машинерия → детали» реализовано и физически слышно, но петлю не замыкает — порог не вырос (0.0545 против 0.0556), исход не зависит от истории, нок не короче |
| 2114 | [`FINDING-2114`](FINDING-2114.md) | Учёт массы и энергии исправлен: детали, вложенные в машинерию, больше не исчезают, а отчёт шага видит плату за создание |
| 2115 | [`FINDING-2115`](FINDING-2115.md) | Errata к 2112: урон ротируется, предел задаёт наличие нуля, а не среднее; модель очереди урона предсказывает R и S на шести точках |
| 2116 | [`FINDING-2116`](FINDING-2116.md) | PREREG-2131 исполнен: цена способности чинить платится, но зависимость не создаёт — замороженные плечи провалили H1, а различие исходов появляется только в окрестности потери устойчивости и там нерегулярно |
| 2117 | [`FINDING-2117`](FINDING-2117.md) | Ребро «граница → обмен» в насыщенном мире невидимо: 36 прогонов дали разницу массы ровно 0.0000 |
| 2118 | [`FINDING-2118`](FINDING-2118.md) | Полосы нет: граница переключается, а не держит промежуточную целость — и порог на 17.5% выше инварианта шапки |
| 2119 | [`FINDING-2119`](FINDING-2119.md) | Нокаут производства деталей убивает живой мир на шаге 288 при аналитическом предсказании 289.5: ребро критично, sham и внешний подвоз дают контроли |
| 2120 | [`FINDING-2120`](FINDING-2120.md) | Окно спасения после нокаута деталей — восемь шагов, и задаёт его запас деталей, а не способность чинить |
| 2121 | [`FINDING-2121`](FINDING-2121.md) | У способности чинить есть порог восстановления: `r_crit ≈ 0.0257`, и ниже него машинерия падает в ноль, а мир гибнет на 79-м шаге |
| 2122 | [`FINDING-2122`](FINDING-2122.md) | Закон отсека верен вне сетки подбора, но стационарный порог не достаточен: обрезка на нуле даёт второй порог `gamma·D ≥ 1 − Cmin/C0`, и он ниже первого |
| 2123 | [`FINDING-2123`](FINDING-2123.md) | Порог восстановления машинерии линеен по износу: три точки, шаг гибели масштабируется обратно износу, и есть формальная сторона |
| 2124 | [`FINDING-2124`](FINDING-2124.md) | Правило деления держится вне замороженной точки: цена и износ сдвигают смерть по формуле, а наследование остаётся невидимым |
| 2125 | [`FINDING-2125`](FINDING-2125.md) | Подвоз деталей не обходит порог восстановления машинерии: порог принадлежит петле, а не каналу снабжения |
| 2126 | [`FINDING-2126`](FINDING-2126.md) | История меняет ответ на одно и то же состояние: память снижает износ на 2.0 % при равной массе, а без памяти ответы совпадают бит-в-бит |
| 2127 | [`FINDING-2127`](FINDING-2127.md) | Бюджет одного дохода не даёт закона смеси: две величины дают плато безразличия, а за ним оптимум перескакивает с края на край |
| 2128 | [`FINDING-2128`](FINDING-2128.md) | Демпфер износа держится вне точки: выигрыш растёт с темпом памяти, а формальная сторона говорит только о границах множителя |
| 2129 | [`FINDING-2129`](FINDING-2129.md) | Две связи не дают единственного оптимума: покупка ничего не меняет, обслуживание делает безразличие шире |
| 2130 | [`FINDING-2130`](FINDING-2130.md) | Цена доли появилась: суперлинейные потери убирают плато безразличия, но оптимум не однообразен — U-форма и обвал края при сильной засухе |
| 2131 | [`FINDING-2131`](FINDING-2131.md) | Граница полосы выведена: `dr = I/w_need`, цена доли — теорема, а не настройка |
| 2132 | [`FINDING-2132`](FINDING-2132.md) | Стадо задаёт условие своего следующего шага: полнота `s* = inflow/(inflow + σ·P)` и порог по составу |
| 2133 | [`FINDING-2133`](FINDING-2133.md) | Замыкания нет: восемь осей на уровне 3 при неработающих рёбрах петли |
| 2134 | [`FINDING-2134`](FINDING-2134.md) | Ребро границы впервые несёт нагрузку — но только 7 шагов: `cᵐ` копится без потолка |
| 2135 | [`FINDING-2135`](FINDING-2135.md) | Потолок накопления замыкает петлю: рабочая точка, выведенный порог жизни и передача повреждения в обе стороны |
| 2136 | [`FINDING-2136`](FINDING-2136.md) | Улучшение есть, но только за движущейся средой: насыщение в неподвижной и вымирание при быстром сдвиге |
| 2137 | [`FINDING-2137`](FINDING-2137.md) | Полоса и порог вымирания выведены из уравнений — и контроль C оказался отбором, а не дрейфом |
| 2138 | [`FINDING-2138`](FINDING-2138.md) | Замыкание — неподвижная точка шага, а ребро видно только в дефиците |
| 2139 | [`FINDING-2139`](FINDING-2139.md) | Испытание имеет закрытую форму, и плато `16` — это её значение, а не потолок мутации |
| 2140 | [`FINDING-2140`](FINDING-2140.md) | Порог вторжения выведен из участия — и несёт множитель `σ`, потерянный во внешнем разборе |
| 2141 | [`FINDING-2141`](FINDING-2141.md) | Предикат живости не имеет права судить производную величину — это теорема, а не мнение |
| 2142 | [`FINDING-2142`](FINDING-2142.md) | Множитель `σ` в пороге вторжения подтверждён прогоном, формула без `σ` опровергнута |
| 2143 | [`FINDING-2143`](FINDING-2143.md) | Полоса живости — порог **особи**, а не популяции: предсказание прогона опровергнуто, и это измерено |
| 2144 | [`FINDING-2144`](FINDING-2144.md) | Учёт метаболического мира: событийное время, оракул вне границы, конечность жизни без дохода |
| 2145 | [`FINDING-2145`](FINDING-2145.md) | Конструктивный геном: синтаксис неограничен, а формы на фиксированном алфавите — нет (64) |
| 2146 | [`FINDING-2146`](FINDING-2146.md) | Переписывание генома сохраняет организацию: `T-EM1` смыкает алгебру описаний и предикат жизни |
| 2147 | [`FINDING-2147`](FINDING-2147.md) | Самоописание: описание живёт в сети, которую кодирует, и держится неравенством «починка ≥ износ» |
| 2148 | [`FINDING-2148`](FINDING-2148.md) | Починку описания платит только проверенное извлечение: `maint + κ·δ ≤ income` — эквивалентность |
| 2149 | [`FINDING-2149`](FINDING-2149.md) | Цена проверки: сколько проверок за такт организм может себе позволить — число, а не принцип |
| 2150 | [`FINDING-2150`](FINDING-2150.md) | Неподвижная точка самоописания собрана: организм ⟺ бюджет оплачен |
| 2151 | [`FINDING-2151`](FINDING-2151.md) | Свидетель существования: сеть, где организация и самоописание держатся вместе |
| 2152 | [`FINDING-2152`](FINDING-2152.md) | Замыкание держится в динамике: стационар, поток и падение при снятии ребра — измерено |
| 2153 | [`FINDING-2153`](FINDING-2153.md) | Масса при производстве основы: основа не берётся из ничего, и у жизни есть порог по пище |
| 2154 | [`FINDING-2154`](FINDING-2154.md) | Полоса выживания измерена: три предсказания провалились, четыре сбылись, и это результат |
| 2155 | [`FINDING-2155`](FINDING-2155.md) | Канализация не безопасность: износ пути измерен, но три предсказания провалились |
| 2156 | [`FINDING-2156`](FINDING-2156.md) | Медиана популяции против доли линии: знак вывода зависит от статистики |
| 2157 | [`FINDING-2157`](FINDING-2157.md) | Починка описания поднимает потолок сложности, а самоописание — опускает |
| 2158 | [`FINDING-2158`](FINDING-2158.md) | Рост пространства признаков не даёт новизны: конъюнкция каналов и покоординатная мутация оставляют пустое ядро |
| 2159 | [`FINDING-2159`](FINDING-2159.md) | Первое настоящее динамическое замыкание — и признание, что прежний свидетель не был живым |
| 2161 | [`FINDING-2161`](FINDING-2161.md) | # FINDING-2161 — Общий пул: дележ субстрата, энергии и ёмкости в одном шаге; конкуренция больше не рождает вещество |
| 2162 | [`FINDING-2162`](FINDING-2162.md) | # FINDING-2162 — Книга массы закрывается без вычетов; спасение извне отличает ядро организации от производимых частей |
| 2163 | [`FINDING-2163`](FINDING-2163.md) | # FINDING-2163 — Система восстанавливает повреждённые условия восстановления, но не заменяет отсутствующую часть |
| 2164 | [`FINDING-2164`](FINDING-2164.md) | # FINDING-2164 — Описание как носитель: линия воспроизводит организацию, а не состояние |
| 2165 | [`FINDING-2165`](FINDING-2165.md) | # FINDING-2165 — Отбор по описанию без функции приспособленности; ёмкость из потока не получилась |
| 2166 | [`FINDING-2166`](FINDING-2166.md) | # FINDING-2166 — Поток связывает книгу, но не численность: предел ставит безубыточный оборот |
| 2167 | [`FINDING-2167`](FINDING-2167.md) | # FINDING-2167: излишек работает, но ёмкость ставит учётная граница; у каждой недостающей граммы теперь есть имя |
| 2168 | [`FINDING-2168`](FINDING-2168.md) | # FINDING-2168: ёмкость ставит наименьший поток — энергия из общего пула впервые даёт предел ниже потолка счёта |
| 2169 | [`FINDING-2169`](FINDING-2169.md) | # FINDING-2169: цена наследия видна ниже ёмкости, и отбор по описанию держится при связанном потоке |
| 2170 | [`FINDING-2170`](FINDING-2170.md) | # FINDING-2170: структура видна только там, где производство основы ограничивает |
| 2171 | [`FINDING-2171`](FINDING-2171.md) | # FINDING-2171: наследуемая перестройка рёбер есть, но не закрепляется — и это физика, а не цена |
| 2172 | [`FINDING-2172`](FINDING-2172.md) | # FINDING-2172: цена считает кратность, допустимая перестройка не рвёт книгу — но предсказанная раскладка не закрепляется |
| 2173 | [`FINDING-2173`](FINDING-2173.md) | # FINDING-2173: рост численности даёт порча описаний, а не структура — и книга это называет |
| 2174 | [`FINDING-2174`](FINDING-2174.md) | # FINDING-2174: перенос рёбер нейтрален — структура блуждает, а не отбирается |
| 2175 | [`FINDING-2175`](FINDING-2175.md) | # FINDING-2175: даже снятие зависимостей не закрепляется — нейтральность структуры задаёт правило дележа |
| 2176 | [`FINDING-2176`](FINDING-2176.md) | # FINDING-2176: дележ по пропускной способности не делает структуру видимой — он убивает воспроизводство |
| 2177 | [`FINDING-2177`](FINDING-2177.md) | # FINDING-2177: связывает энергия, а не вещество — объяснение `C-068` опровергнуто собственным контролем |
| 2178 | [`FINDING-2178`](FINDING-2178.md) | # FINDING-2178: дележ связывающего ресурса по структуре тоже не делает её выбираемой — политики исчерпаны |
| 2179 | [`FINDING-2179`](FINDING-2179.md) | # FINDING-2179: рождение зависит от таймера, а не от экономики — четыре клапана не срабатывают ни разу |
| 2180 | [`FINDING-2180`](FINDING-2180.md) | # FINDING-2180: рождение по избытку даёт те же траектории, что контроль — темп задаёт пауза, а не клапан |
| 2181 | [`FINDING-2181`](FINDING-2181.md) | # FINDING-2181: рождение по работе оплачено свободной валютой — перелёт и коллапс за 500 шагов |
| 2182 | [`FINDING-2182`](FINDING-2182.md) | # FINDING-2182: оплата потомства энергией жива только в паре со структурным дележом — и там впервые падает структура |
| 2183 | [`FINDING-2183`](FINDING-2183.md) | # FINDING-2183: за 12000 шагов структура не отбирается — вариант появляется и исчезает, `L3` закрыт отрицательно |
| 2184 | [`FINDING-2184`](FINDING-2184.md) | # FINDING-2184: передача половины основы убивает линию, но структура впервые сдвигается |
| 2185 | [`FINDING-2185`](FINDING-2185.md) | # FINDING-2185: посильная передача машинерии совместима с жизнью, но структуру не сдвигает |
| 2186 | [`FINDING-2186`](FINDING-2186.md) | # FINDING-2186: структурная цена содержания невыразима — база равна нулю, а посильная цена убивает |
| 2187 | [`FINDING-2187`](FINDING-2187.md) | # FINDING-2187: цена структуры — потолок численности, а не различитель; структура сохраняется целиком или теряется целиком |
| 2188 | [`FINDING-2188`](FINDING-2188.md) | # FINDING-2188: гейт на рождение не спасает — гибнет не право на потомство, а сборка новорождённого |
| 2189 | [`FINDING-2189`](FINDING-2189.md) | # FINDING-2189: ни передача основы, ни гейт на рождение не спасают — цена убивает через дележ, а линия гибнет в обвале |
| 2190 | [`FINDING-2190`](FINDING-2190.md) | # FINDING-2190: пропорциональная оплата снимает ценовой канал, но цена не становится посильной — решает обвал |
| 2191 | [`FINDING-2191`](FINDING-2191.md) | # FINDING-2191: гейт по обязательству не гасит перелёт — при нулевой цене он вырожден, при большой цене убивает линию |
| 2192 | [`FINDING-2192`](FINDING-2192.md) | # FINDING-2192: пауза решает — при `cooldown = 50` впервые выживают все пять seed’ов, а связывание притока не болезнь |
| 2193 | [`FINDING-2193`](FINDING-2193.md) | # FINDING-2193: цена впервые работает рычагом — и отбирает отсутствие зависимостей, а не организацию |
| 2194 | [`FINDING-2194`](FINDING-2194.md) | # FINDING-2194: организация становится предметом отбора, когда за неё платят — структура удерживается почти на максимуме |
| 2195 | [`FINDING-2195`](FINDING-2195.md) | # FINDING-2195: внутренний оптимум не достигается — мультипликативная плата перекрывает любую испытанную цену связей |
| 2196 | [`FINDING-2196`](FINDING-2196.md) | # FINDING-2196: поправки к записям 1384–1386 — плата `Q-100` не соответствует своей предрегистрации, конструктивной вариации нет, `C-101` есть теорема из знака онтологии |
| 2197 | [`FINDING-2197`](FINDING-2197.md) | # FINDING-2197: знак катализа перевёрнут — предусловие начинает платить за себя, но цена `0.02` пока непосильна |
| 2198 | [`FINDING-2198`](FINDING-2198.md) | # FINDING-2198: цена посильности найдена, но утечка работает против предсказания — слабая выгода держит цену лучше сильной |
| 2199 | [`FINDING-2199`](FINDING-2199.md) | # FINDING-2199: цена сильной скидки платится собранными — но предсказанные прокси темпа и различия её не ловят |
| 2200 | [`FINDING-2200`](FINDING-2200.md) | # FINDING-2200: смертность собранных равномерна, а не кучна — гипотеза перелёта для катализа опровергнута, приборы основы и энергии оказались слепы |
| 2201 | [`FINDING-2201`](FINDING-2201.md) | # FINDING-2201: книга энергии в общем дележе замкнута по построению — недоплаты не бывает, поэтому дефицит не может объяснять смертность |
| 2202 | [`FINDING-2202`](FINDING-2202.md) | # FINDING-2202: прибор времени был слеп к четырём пятым гейта; парный дизайн вдвое дешевле независимого; вымирание поглощающе, но проскок хвоста даёт не время, а проверяемость |
| 2203 | [`FINDING-2203`](FINDING-2203.md) | # FINDING-2203: смерть собранных не покупается долей дележа — ни на окнах 2000, ни на подокнах 500 шагов |
| 2204 | [`FINDING-2204`](FINDING-2204.md) | # FINDING-2204: преимущество организации causally связано с СОБСТВЕННЫМ продуктом — плата за Δ base_made против перестановки (sham) |
| 2205 | [`FINDING-2205`](FINDING-2205.md) | # FINDING-2205: обнуление realised rate любого процесса смертельно — специфичности предусловий нет, и E2 смешивает производство с потраченной долей |
| 2206 | [`FINDING-2206`](FINDING-2206.md) | # FINDING-2206: вердикт `closed_raf_organization` закэширован артефактом с ключом по входам — 158.7 с → 0.5 с при неизменных входах, planted-дефект меняет ключ и краснеет |
| 2207 | [`FINDING-2207`](FINDING-2207.md) | # FINDING-2207: disk_free двухступенчатый — стадия 1 за 0.6 с вместо 22.6 с, planted-переполнение по-прежнему краснеет без единого du-обхода |
| 2208 | [`FINDING-2208`](FINDING-2208.md) | # FINDING-2208: независимые рычаги rate и demand — потеря производства сама смертельна: demand-knockout БЕЗ размывания дележа убивает так же, как E2; смерти доборочные, и cf_below их не видит |
| 2209 | [`FINDING-2209`](FINDING-2209.md) | # FINDING-2209: вскрытие доборочной смерти — age-out по ASSEMBLY_LIMIT=200 при разорванном каталитическом цикле; энергия НЕ причина (16.7 и 30.7 в момент смерти) |
| 2210 | [`FINDING-2210`](FINDING-2210.md) | # FINDING-2210: E4 knockout на уровне сборки — смертельна потеря функционального снабжения потребителей, а НЕ потеря производства; материал без читаемости не спасает |
| 2211 | [`FINDING-2211`](FINDING-2211.md) | # FINDING-2211: Q-120 — кэши зелёных вердиктов exp-лейна: tree_contract 37 с → 2.1 с на хите, stub_links 33 с → живой аудит одной подпроверки; planted-дефекты краснеют через кэш |
| 2212 | [`FINDING-2212`](FINDING-2212.md) | # FINDING-2212: Аудит 19.12 — софт производства и мета-цикл; батч исправлений 1403 (novelty в preflight, research-очередь оживлена, ключи кэшей по tracked-файлам, слепые зоны метрики видны) |
| 2213 | [`FINDING-2213`](FINDING-2213.md) | # FINDING-2213: плата удерживает структуру за СВОЮ удовлетворённость — sham за перемешанный sat разрушает удержание полностью (3.959 → 0.346) |
| 2214 | [`FINDING-2214`](FINDING-2214.md) | # FINDING-2214: held-out живого окна (Q-104): «цена — рычаг» НЕ переносится на всё окно — знак зависимости структуры от цены переворачивается при cooldown=80, C-100 локален к своей точке |
| 2215 | [`FINDING-2215`](FINDING-2215.md) | # FINDING-2215: алфавит организации МОЖЕТ расти — операторы G1/G3/G4 порождают новые процессы при целых книгах (приборный прогон Q-106, шаг к L4) |
| 2216 | [`FINDING-2216`](FINDING-2216.md) | # FINDING-2216: выросшая новизна ПЕРСИСТИРУЕТ под отбором общего пула, и персистирование зависит от наследования её фенотипа (прогон Q-128, prereg PREREG-NOVELTY-001 + rev1) |
| 2217 | [`FINDING-2217`](FINDING-2217.md) | # FINDING-2217: репликация n40 на свежих seed'ах НЕ подтвердила эффект наследования (P3f ложен), а миксер показал, что выросшая новизна проигрывает конкуренцию ( exploratory, цикл 1409) |
| 2218 | [`FINDING-2218`](FINDING-2218.md) | # FINDING-2218: подтверждающий s6c (rev2) — преимущества новизны НЕТ (третье измерение); каскад R0 (n42) НЕ подтверждён на свежих seed'ах; erratum прибора C5 — инварианты книг режимно-специфичны (цикл 1410) |
| 2219 | [`FINDING-2219`](FINDING-2219.md) | # FINDING-2219: вакуумная теорема wall_caps_diversity в Novelty.lean исправлена (PASS2 N0); тест невакуумности и planted-дефект детектор класса «вакуумная теорема» (цикл 1411) |
| 2220 | [`FINDING-2220`](FINDING-2220.md) | # FINDING-2220: полный аудит кода, математики, научного графа и очереди (цикл 1411) — находки с доказательствами, исправления, новая вершина очереди и дизайн следующих экспериментов |
| 2221 | [`FINDING-2221`](FINDING-2221.md) | # FINDING-2221 — Q-131 (S2): эндогенный наследуемый disposition порождает новизну БЕЗ экзогенных операторов (exploratory n46, цикл 1412) |
| 2222 | [`FINDING-2222`](FINDING-2222.md) | # FINDING-2222 — Q-131 (S2) CONFIRMATORY n47: эндогенный наследуемый disposition порождает новизну БЕЗ экзогенных операторов на свежих seed’ах (M2: 5/5), цена — births ≈ 0.09× контроля (M6) |
| 2223 | [`FINDING-2223`](FINDING-2223.md) | # FINDING-2223 — Q-133 (N2) probes n48/n49: каталитический канал гейта самооплаты на конструкции Kind::G вакуумен ПО КОНСТРУКЦИИ (p_g1 наследует пустые needs от p_seed); живые каналы в maint-режиме — e_surplus и world.energy; disadvantage новизны реплицирован в maint |
| 2224 | [`FINDING-2224`](FINDING-2224.md) | # FINDING-2224 — Q-133 (N2) exploratory n50 + диагностика n50d: прогон VOID-BY-INSTRUMENT (treatment не дифференцировался — гейт ни разу не закрылся при жизни G; окно M1 слепо к раннему вымиранию); G-founders в maint вымирают на шаге ~200–300 независимо от гейта; all-G популяция вымирает полностью; книги целы |
| 2225 | [`FINDING-2225`](FINDING-2225.md) | # FINDING-2225 — Q-133 (N2) demand-side: exploratory n53 + confirmatory n54 (свежие SEED+10000+k) — ФАЛЬСИФИКАТОР сработал ДВАЖДЫ (GsA vs A = 0.0050 ≤ 0.25 в обоих при связывающем гейте и целых книгах); sham-аномалия робастна (SA = 0.3167: шумовое снятие demand помогает G, голодное по времени — нет); трек demand-side ЗАКРЫТ по stopping rule |
| 2226 | [`FINDING-2226`](FINDING-2226.md) | # FINDING-2226 — Q-135 (Track 2) probe n52: каталитический канал cf[C_T] для Kind::Gt ЖИВОЙ в обоих режимах (миксер: бимодальный {0; 1.0}, p5=0.000/p25=1.000, n=7520; maint: med 0.454/p25 0.408, n=3000) — в отличие от вакуумного канала Kind::G (FINDING-2223); φ=0.5 заморожен в PREREG-SELFPAY-002-rev1 ДО реализации гейта |
| 2227 | [`FINDING-2227`](FINDING-2227.md) | # FINDING-2227 — Q-135 (Track 2) exploratory n55: VOID-BY-INSTRUMENT (treatment отсутствовал — Gts ≡ Gt ≡ S точно; канал cf[C_T] в миксере НАСЫЩАЕТСЯ в верхней моде для выживших); попутно разгадана механика ранней смерти G/Gt в maint (ASSEMBLY_LIMIT=200 + THETA=0.5: смерть несобравшихся); rev2 переносит price-side вопрос в maint на метрики сборки |
| 2228 | [`FINDING-2228`](FINDING-2228.md) | # FINDING-2228 — Q-135 (Track 2) exploratory n56: ФАЛЬСИФИКАТОР сработал — price-side гейт связал (gate_closed 0.250), но НЕ спас сборку (max_assembled_Gt = 0 во всех плечах, births_Gt = 0, org-steps идентичны 3000 — founders умирают несобравшимися на ~201 шаге независимо от гейта); price-side форма N2 ЗАКРЫТА; N2 в harness исчерпан в обеих формах |
| 2229 | [`FINDING-2229`](FINDING-2229.md) | # FINDING-2229 — Q-134 шаг 1б (N7) измерен: I(собственный cf; следующая доля) = 0.0327 бит, z=99.6 против shuffle-null (p<0.005, 200 перестановок) — НО это same-state механическая связка «cf → demand → share», а не предсказание будущего и не «самопознание»; cf[C_T] даёт ~0 (0.0012 ≈ null), сигнал несут cf[1..4]; вопрос окупаемости самопознания (Sensed vs read_cost) остаётся открытым и требует policy-эксперимента (Q-132/S3) |
| 2230 | [`FINDING-2230`](FINDING-2230.md) | # FINDING-2230 — probe n57 (cf-диагностика сборки в maint): блокирующие компоненты найдены — G застревает на cf[C_K]=0.25, Gt на cf[C_T]=0.454 и cf[C_R]→0 (НЕ на произведении cf[C_C]); founders G/Gt не собираются И не оставляют потомства (смерть на ASSEMBLY_LIMIT=200), A собирается на шагах ~95–170 и процветает; механизм — общий множитель ene=(E/10) в rates(): добавочный процесс непрерывно сливает энергию и притормаживает ВЕСЬ cf-каскад; приборный вопрос Q-135 ОТВЕЧЕН, открыт Q-136 (n58 + каскадно-осознанная новизна) |
| 2231 | [`FINDING-2231`](FINDING-2231.md) | # FINDING-2231 — n58/n59/n59b/n60: в миксере новизна СОБИРАЕТСЯ и размножается, но линия вымирает post-assembly (cf[C_BD]/cf[C_C] < 0.5 при ИЗБЫТОЧНОЙ энергии E=12–22, rates_any=true); в maint все формы (включая нейтральный Gn vmax×1.0) не собираются и оставляют 0 потомства; энергетическая гипотеза FINDING-2230 ОПРОВЕРГНута autopsy в обоих режимах — корень в конкуренции за поток MOL_A (все каскадные процессы consume MOL_A, единственный поставщик p_food ≤1.0/шаг); поправка к FINDING-2230 §Механизм; Q-136 уточнён: самооплата в валюте ПОТОКА (гипотеза H′: новизна, увеличивающая лимитирующий поток, проходит фильтр) |
| 2232 | [`FINDING-2232`](FINDING-2232.md) | # FINDING-2232 — n61 (diagnostic, SEED+12100+k): гипотеза H′ ПОДТВЕРЖДЕНА на диагностическом уровне — Kind::Gf (дупликат p_food, добавка ПОСТАВКИ MOL_A) в maint СОБИРАЕТСЯ во всех 3 seed’ах (deaths_unassembled=0 против 3/3 у G/Gn/Gt) и персистирует (focal_alive 13–18, births 24–30); в миксере персистирует с НУЛЁМ смертей (autopsy 0, focal_alive 6/6/6), тогда как контроль G вымирает в обоих режимах; самооплата в валюте ПОТОКА работает — confirmatory заморожен в PREREG-SELFPAY-003 ДО прогона (свежие SEED+12200+k, sham-контраст Gn) |
| 2233 | [`FINDING-2233`](FINDING-2233.md) | # FINDING-2233 — n62 CONFIRMATORY по замороженному PREREG-SELFPAY-003: гипотеза H′ ПОДТВЕРЖДЕНА — Kind::Gf (потоковая самооплата, дупликат p_food) собирается 5/5 seed’ов в maint и персистирует на горизонте C-141 (1500 шагов) с share 0.5091 (сосуществование с A 50/50), а Kind::Gn/G (добавка спроса, тот же класс «+1 процесс») — share 0.0000, вымирание; фальсификатор Gf≡Gn НЕ сработал |
| 2234 | [`FINDING-2234`](FINDING-2234.md) | # FINDING-2234 — n63 DIAGNOSTIC (exploratory): каскад R₀ в Gf-фоне — инструмент работоспособен, контроли чистые, null n42 в фоне A реплицирован (R0_created=0.0000), механический канал первого поколения обнаружен (M1b: p_gf выбран шаблоном G1); root-cause аномалии defect mixer локализован — источник путь reproduce(mu=0.02), не рост и не новизна |
| 2235 | [`FINDING-2235`](FINDING-2235.md) | # FINDING-2235 — n64 CONFIRMATORY по замороженному PREREG-CASCADE-Gf-001: ЧАСТИЧНЫЙ РЕЗУЛЬТАТ — канал первого поколения каскада в фоне потоковой самооплаты ПОДТВЕРЖДЁН (M1b: p_gf выбран шаблоном G1 в 3/10 событий против 0/28 у A и 0/11 у sham, фенотип-зависимо), каскад второго поколения НЕ подтверждён (R0_created=0.0000 во всех клетках); по замороженному prereg §3 клейм L4 НЕ делается, фронт Q-137 закрыт с формулировкой «механический канал без каскада» |
| 2236 | [`FINDING-2236`](FINDING-2236.md) | # FINDING-2236 — n65 DIAGNOSTIC (exploratory) игры деклараций по замороженному PREREG-DECLARE-001 rev1: ядро гипотезы ПОДДЕРЖАНО с чистым разделением (правило P: инфляторы побеждают 3/3 seed'а, честные вымирают; правило A при θ=0.15: честность фиксируется 3/3, инфляторы вымирают), sham-плечи дали НЕОЖИДАННЫЙ РЕВЕРС отбора (P3 как заморожено НЕ подтверждено: P-sham отбирает за честность выше полосы нейтральности 3/3, A-sham — против честности в 2/3); θ=0.15 заморожен по объявленному ДО диагностики правилу |
| 2237 | [`FINDING-2237`](FINDING-2237.md) | # FINDING-2237 — n66 CONFIRMATORY игры деклараций по замороженному PREREG-DECLARE-001 rev1.1 (θ=0.15): ядро гипотезы ПОДТВЕРЖДЕНО на свежих seed'ах 5/5 — знак отбора на честности объявленного спроса задаётся масштабной инвариантностью правила дележа (правило P: инфляторы побеждают, честные вымирают во всех 5 seed'ах с 0% честных рождений; правило A: честность фиксируется во всех 5 seed'ах, последние окна 100%); sham-реверс РЕПЛИЦИРОВАН (P3 как заморожено не подтверждено: P-sham за честность 5/5 выше полосы, A-sham против 3/5); зарегистрирован клейм C-145 (скопированный: о правиле дележа и отборе на точности декларации, не о возникновении языка) |
| 2238 | [`FINDING-2238`](FINDING-2238.md) | # FINDING-2238 — diagnostic n69 по замороженному PREREG-CASCADE-002 rev1 (цикл 1419): клетка A выполнена с целыми книгами (9/9, defect 0.000e0), но PA1 НЕ поддержано на диагностическом уровне — A+Gn дало R0_created 0/33 против 2/12 в чистом A (направление обратное, малые counts), наблюдение FINDING-2235 §3 (3/43) НЕ реплицировалось при порядке основателей prereg §1 и свежих seed'ах; чистый A сам дал вторичное G1-событие на seed+12800 (глубина 2) — n64-нуль 0/28 был малосчётным, не жёстким; контекст A+Gf — конкурентное исключение A (3/3), качественная реплика takeover'а n64 Gf-arm. Клетка B — VOID ДВАЖДЫ по замороженным правилам prereg §2: void-by-instrument (PB1 не выполнен: defect вернулся до 1.223e4 в 4/6 прогонов при сохранённых дефолтах mu_proc/mu_edge=0.02 — в n63 path-клетки их обнуляли) И void-by-power (births<20 в 5/6 прогонов). Это НЕ научный null: PB2/FB не оценивались. |
| 2239 | [`FINDING-2239`](FINDING-2239.md) | # FINDING-2239 — diagnostic n71 (Addendum A_k к PREREG-CASCADE-002 §7, цикл 1419): A_k НЕ равен нулю структурно — присоединённая новизна возникает и может доминировать (A+Gn seed+13202: A_k_alive=1.0000, 22 attached), но в большинстве seed'ов доминируют листья (A-pure +13201/+13202: A_k_alive=0.0000); R0 в разрезе роли линии НЕ атрибутируется (коллизии id Across организмов деградировали role-walk — PA-4 не решён); O1 из FINDING-2238 НЕ реплицировался на свежих seed-ах (R0_num=0 в 3/3 A-pure), O2 (исключение A контекстом A+Gf) реплицировался 3/3; mixer-клетка B — void-by-instrument реплицирован (defect до 9.601e3) |
| 2240 | [`FINDING-2240`](FINDING-2240.md) | # FINDING-2240 — confirmatory n70 (PREREG-CASCADE-002 rev1 §1+§3, цикл 1420): клетка A на свежих SEED+12900+0..4 (K=5) — замороженный порог PA1 (≥3/5 seed'ов) НЕ достигнут (A+Gn POS 2/5 против A-pure 0/5), но и фальсификатор FA формально НЕ сработал (разница в counts есть: R0_num 3 против 0) — случай «mixed», прямо не покрытый замороженными правилами; направление согласовано с herd-context гипотезой, но мощности недостаточно (Fisher p=0.114, exploratory); O2 (исключение A контекстом A+Gf) реплицировалось 5/5 — итого 11/11 по трём независимым блокам; книги целы 15/15 (void-by-instrument в клетке A нет) |
| 2241 | [`FINDING-2241`](FINDING-2241.md) | # FINDING-2241 — изолированный 4-плечевой тест reproduce (n72, PREREG-CASCADE-002 rev2 §1–2, цикл 1420): root-cause defect ПОДТВЕРЖДЁН изолированным измерением — старый путь рвёт книгу массы в 2.0% рождений, admissible-путь с mu_proc=0.02 (дефолт Herd::new) — в 28.0% (именно это давало void-by-instrument n69/n71 клетки B), перенос рёбер (mu_edge) книгу НЕ рвёт (0/500), чистый рост (все ставки 0, только mu_grow=0.02) книгу сохраняет (0/500) И производит наследуемую новизну (8/500 триалов, все present); planted-violations обнаружены 20/20 на обеих книгах — прибор имеет зубы; все предсказания P1–P5 PASS |
| 2242 | [`FINDING-2242`](FINDING-2242.md) | # FINDING-2242 — n73 diagnostic (PREREG-CASCADE-002 rev2 §3, цикл 1420): mixer clean-path — PB1-rev2 PASS на уровне стада (defect 0.000e0 во всех 6 прогонах, книга миксера сходится per seed: clean-path ремонт валиден в динамике), НО void-by-power 6/6 — births=6 на 12000 шагов в обоих фонах, binding constraint — клапан пула массы (142 728 отклонений против 234 cooldown), G1-событий 0; научный вопрос клетки B (PB2/FB) при этой конфигурации не оценивается; в миксере Gf-фон НЕ исключает A (aliveA=6/12) — в отличие от maint (O2, 11/11) |
| 2243 | [`FINDING-2243`](FINDING-2243.md) | # FINDING-2243 — n74 sweep (PREREG-CASCADE-002 rev3 §1, цикл 1420): арм M (mixer) НЕ проходит sizing ни при одном charge_scale (births=6 везде — пул съедается метаболизмом до ~0, цена копирования не binding), арм Maint (fully-clean, mu_needs=0 тоже) ПРОХОДИТ sizing во всех 3 миксах с чистыми книгами и новизной (A-pure: медиана 303 births, G1_pool 7; A+Gn: 498, G1_pool 24, одно R0-событие; A+Gf: 127, G1_pool 8); defect_max 0.000e0 везде; O2 (исключение A контекстом A+Gf) реплицировалось 3/3 — итого 14/14 по четырём блокам; confirmatory-конфигурация по замороженному правилу rev3 = арм Maint (rev3-addendum фиксирует её ДО confirmatory данных) |
| 2244 | [`FINDING-2244`](FINDING-2244.md) | # FINDING-2244 — n75 confirmatory (PREREG-CASCADE-002 rev3 addendum, цикл 1420): fully-clean maint, K=5, SEED+13700+0..4 — PB1 PASS (15/15 чистых книг); PB2-rev3 НЕ ПОДТВЕРЖДЁН (T1: R0 в фоне Gf = 0; T2: Fisher one-sided p=0.977, направление ОБРАТНОЕ — чистый A производит новизну на рождение в ~2 раза ЧАЩЕ, чем Gf в фоне Gf); при этом впервые в powered-прогоне чистый A даёт события ВТОРОГО поколения (R0_num 3, depth 2) и A+Gn тоже (R0_num 3, depth 2), но ветвление новизны субкритично: R0_tpl ≈ 0.10 (A-pure) и 0.077 (A+Gn) << 1, цепочки обрываются на depth 2; O2 (исключение A контекстом A+Gf) реплицировалось 5/5 — итого 19/19 по пяти блокам; herd-context преимущество A+Gn НЕ реплицировалось в fully-clean confirmatory (per-birth темп G1 ниже, чем в чистом A; Fisher p=0.928) |
| 2245 | [`FINDING-2245`](FINDING-2245.md) | # FINDING-2245 — Q-18 stage-1 exploratory sweep (PREREG-Q18-machinery-carrier, frozen `812dd49b`; harness `ece09d3d`): 36/36 прогонов погибли на шагах 41–212 (parts starvation, integrity < q_min=0.2), binding_k не сработал НИ РАЗУ из 3759 залогированных шагов (cap никогда не опускалась ниже 0.7753 при пороге binding ≤0.5), eligible-множество band-критерия пусто → **BAND NOT MET**; по замороженному stop rule §2 записан отрицательный дизайн-результат («полоса не найдена в этой замороженной сетке и конфигурации»), клейма нет, stage 2 не открывается |

## 8. Что удалось понять (сводка по осям)

Ниже — только то, что стоит на клейме, теореме или прогоне; рядом адрес. Если утверждение звучит
сильнее, чем его опора, это дефект записи, а не новое знание.

### self_maintenance — поддержание

- Неравенство жизни `income − maintenance ≥ damage·repair` — не постулат, а условие, при котором запас не убывает ([`laws/Medium/Capacity.lean`](../laws/Medium/Capacity.lean), `C-010…C-012`).
- Поддержание живёт в организации, а не в отдельном поле: перенос границы в `production.rs` записан как следующий шаг карты ([`lab/goal-map.json`](../lab/goal-map.json)).

### boundary — граница

- Целость держится ценой потока; порог цены `P* = I/w` выведен и измерен на трёх размерах мира ([`laws/Medium/BoundaryPrice.lean`](../laws/Medium/BoundaryPrice.lean), [`docs/FORMULA-PRICE-CEILING.md`](FORMULA-PRICE-CEILING.md), `F-034`, `C-016`).
- Граница выдерживает `q_min` только при потоке не ниже `decay·q_min` — это лемма, а не оценка ([`laws/Medium/CompartmentDiscrete.lean`](../laws/Medium/CompartmentDiscrete.lean)).

### repair_capacity — ёмкость починки

- Стационарная ёмкость ремонта выведена как `C0 = ...` с порогом доступности upkeep; прогон `EXP-2026-4108` ([`docs/FORMULA-REPAIR-CAPACITY.md`](FORMULA-REPAIR-CAPACITY.md), `F-032`, `C-014`, `C-015`).
- Починка починки (`repair2`) — отдельная ступень, а не удвоение первой ([`laws/Medium/CompartmentDiscrete.lean`](../laws/Medium/CompartmentDiscrete.lean)).

### production — машинерия

- Машинерия имеет порог: ниже него детали не спасают, выше — ускоряют (`C-029`, [`laws/Medium/MachineryThreshold.lean`](../laws/Medium/MachineryThreshold.lean)).
- Производство описывается балансом, а не списком органов: числа — в `F-027` и находках линии `production`.

### exchange — обмен

- Целость и запас **делят** доход: внутренний оптимум доли не определён, плато — измеренный факт ([`laws/Medium/CostlyIntegrity.lean`](../laws/Medium/CostlyIntegrity.lean), `C-031`, `F-027`).

### heredity — наследственность

- Деление передаёт признак с ошибкой несовершенной складки; арифметика деления выведена (`F-028`, [`laws/Medium/DivisionArithmetic.lean`](../laws/Medium/DivisionArithmetic.lean)).
- Потолок наследственности: удержание ⟺ `μ·L ≤ r`; самоописание урезает потолок до `r/(μ+κ)`, потерянная доля `κ/(μ+κ)` не зависит от `r` — цикл 1344, `C-049`, [`laws/Medium/HeredityCeiling.lean`](../laws/Medium/HeredityCeiling.lean), [`docs/FORMULA-HEREDITY-CEILING.md`](FORMULA-HEREDITY-CEILING.md).

### history — память

- Демпфер износа держится вне точки: три темпа и формальные границы множителя (`F-026`, [`laws/Medium/WearDamper.lean`](../laws/Medium/WearDamper.lean)).

### participation — участие

- Стадо задаёт условие следующего шага: `s* = inflow/(inflow + σP)` — теорема, а не метафора ([`laws/Medium/Participation.lean`](../laws/Medium/Participation.lean), `C-036…C-039`).

### closure — замыкание

- Замыкание формально: сеть производит свои ограничения и чинит их; композиция трёх неполных замыканий даёт полное — `C-044` ([`laws/Medium/ClosureFixedPoint.lean`](../laws/Medium/ClosureFixedPoint.lean)).
- Учёт массы: основа не берётся из ничего, у жизни есть порог по пище `δθ = 0.15` — `C-045` ([`laws/Medium/MassBalance.lean`](../laws/Medium/MassBalance.lean)).

### improvement — улучшение

- Полоса выживания линии `[w/(ρI), 1 − m/I]`; равновесие стоит ВЫШЕ границы на структурный сдвиг (`C-046`, [`laws/Medium/LineageBand.lean`](../laws/Medium/LineageBand.lean)).
- Медиана популяции ≠ ядро линии: в комфорте статистики неразличимы (`0.0037` < шага мутации), в стрессе расходятся (`0.0302`) и знак «внутри полосы» переворачивается — `C-048` (цикл 1343).
- Канализация не безопасность: робастность к привычному стрессу не даёт защиты от нового; цена — `206` смертей против `42` при том же конечном износе (`C-047`, [`laws/Medium/ImmuneMemory.lean`](../laws/Medium/ImmuneMemory.lean)).

## 9. Что **не** заявлено

Список ведётся в [`docs/NOT-CLAIMED.md`](NOT-CLAIMED.md) и проверяется гейтом: строка, заявляющая применение,
краснеет. Ключевое:


Сверх списка: числа модели в Lean (`60 → 48`, доля `1/5`) проверены арифметикой, а не прогоном;
совпадение ℝ-арифметики теорем с `f64` движка доказывается отдельно и только там, где тест стоит
([`core/tests/heredity_ceiling.rs`](../core/tests/heredity_ceiling.rs)).

## 10. Открытые вопросы и как воспроизвести

Вопросы без исполнения (полная таблица — [`docs/QUEUE.md`](QUEUE.md)):

- `Q-04` — контур здоровья: `AGENT_STATE` ≤ 250, TTL `METRICS`, `--science` с rc
- `Q-06` — гигиена: `control.db`, `lab/lab.db`, `core/tests/_dbg3.rs`, `q-queue.json`
- `Q-18` — смена носителя: полоса частичной целости в **машинерии** (`repair_nodes_cap`), а не в массе границы. FROZEN циклом 1445 (freeze-коммит; дизайн v5 после ревью turn 4 A1–A9 → v4 и turn 6 R1–R5 → v5, все применены): prereg `docs/prereg/PREREG-Q18-machinery-carrier.md`. predicted_delta: instrument `uptake_machinery: f64` (default 0.0), гейт захвата на `repair_capability`, min-of-three (production.rs:1
- `Q-10` — append-only: унаследованный долг вместо вечных пар в allowlist
- `Q-26` — второй путь при `r0` **выше** порога: ускоряют ли детали уже живую машинерию и сдвигает ли их цена порог
- `Q-34` — held-out вне `κ = 0.5`: сдвигается ли полоса `dr/d ≲ 4` с полунасыщением потерь
- `Q-31` — польза демпфера: снижает ли память **смертность**, а не только износ — импульсы разной частоты при одной сумме уноса против одной большой
- `Q-29` — польза памяти: даёт ли демпфер выигрыш в жизни мира, а не только в износе — импульсы разной частоты против одной и той же суммы
- `Q-07` — hosted CI: fast/full-лейны
- `Q-37` — резервный производитель катализатора: sham «механизм против материала» перестаёт быть тавтологией
- `Q-48` — размеры отклика CCN на шок: завести матрицы `B`, `A`, `vmax` в Lean и вывести `Δcᶠ` через якобиан `J = diag(1 − δ − P/K) + B·diag(vmax·φ)·Aᵀ·diag(f′)`; предсказание — ранжирование `Δcᶠ_BD > Δcᶠ_T > Δcᶠ_K` и порядок величины из `λ = 1 − δ − P/K = 0.6799`
- `Q-49` — различающий прогон стоячей вариации (`D₀`): сдвинуть `w` так, чтобы `g_min(t) > 0.30` (максимум стартового носителя `[0.15, 0.30]`), и сравнить плечи `mutation = 0` и `mutation = 0.020`
- `Q-50` — **спецификация и модуль есть (1331):** `docs/plans/SPEC-METABOLIC-001.md` + `laws/Medium/MetabolicWorld.lean` (несколько теорем: событийное время, оракул вне границы, конечность жизни без дохода); остаток — экземпляр-прогон на потоке. Абстрактный метаболический мир: учёт CCN как экземпляр, событийное время (нет событий — нет тактов — нет износа), оракул в TCB, который платит доход только за проверенное и
- `Q-51` — **первый срез есть (1332):** `laws/Medium/GenomeAlgebra.lean` — `Genome ::= seed
- `Q-53` — литературные якоря эволюционной математики (критическая скорость среды, adaptive dynamics, геометрический фитнес, error threshold) — полные тексты в `papers/` и перевод в наши символы; пока в пакетах стоит «проверено: аннотация» без артефактов
- `Q-55` — популяционный порог вымирания через оборот: при пустой полосе число держится рождениями, значит `N = 0` наступает при другом условии — вывести баланс «рождение успевает до `d ≥ 1`» и порог по `ρ`, `w`, цене ребёнка
- `Q-56` — нейро-обвязка как экземпляр метаболического мира: замороженная база = физика/TCB, периферия (адаптеры/эксперты/роутинг) = организмы с `cᵐ/cᶠ/δ/repair`, backprop внутри — эволюция снаружи, LLM как архитектор, консолидация адаптеров в базу по Болдуину; оракул — downstream на held-out потоке
- `Q-57` — иммунная память ≠ канализация: **(1) и (2) формально (1342):** `laws/Medium/ImmuneMemory.lean` — `memory_mono`, `debt_not_increasing`, `debt_strict`, `exclusion_claim_refutable` (bounded-негатив опровергается одним свидетелем); **(3) и (4) формально и измерено:** `canalization_not_security`, `cryptic_release`, `fiber_width_shrinks` + `core/tests/canalization_edge.rs` по замороженному `PREREG-CANAL
- `Q-64` — **карусель вещества:** отходы как ресурс — процесс `WASTE → FOOD`, оплаченный энергией, чтобы среда перестала быть безразличной к организации (аудит `BIO-FIRST-PRINCIPLES`, разрыв А). Предсказание заморозить: с каруселью мир живёт при притоке вдвое ниже, чем без неё, а доля массы, прошедшей круг, измеряется числом; без карусели тот же приток — смерть
- `Q-65` — **композиция B1: линия внутри мира CCN** — организмы мира линии питаются из пула `FOOD` мира замыкания, связь ровно одна и объявлена. Вывод до прогона: порог жизни `food_in ≥ δθ + N·I`, потолок численности `N* = (food_in − δθ)/I`. Критерий фальсификации: граница жизни не там, где сумма порогов, значит законы не складываются линейно, и это находка первого класса
- `Q-66` — **plant-and-recover как гейт новой линии:** `checks/negative_soundness.py` — каждый негатив в `NOT-CLAIMED`/`ELIMINATED`/kg обязан ссылаться на plant-контроль (внедрённая структура известного размера) и на same-size sham; метрика — «необоснованных негативов 0». Обобщает `grid_branch_coverage` (CODE-2026-0016) и наш `P-114`/`P-123`
- `Q-67` — **посаженный слон: измерить мощность детектора жизни.** Собрать мир, где организация посажена по построению (кирпичи: CW, `repair_capacity_floor_iff`, `compartment` с ремонтом второго порядка), и измерить, восстанавливает ли наш `alive_now()` посаженного слона и отвергает ли мёртвый и shuffle-контроль того же размера. Метрика: мощность по классам повреждений, а не бинарное «сработало»
- `Q-68` — **условные переходы вместо статистик состояний:** мерить `P(cᶠ_{t+1} ≥ θ
- `Q-69` — **порог, зависящий от числа попыток:** `checks/null_threshold.py`, `threshold_for(n) = sd·sqrt(2 ln n)`; каждое «лучшее из N» обязано бить size-matched null, а не фиксированную константу. Проверка на существующих best-of-N sweep'ах
- `Q-92` — **содержание основы с ненулевой базой.** `C-079` показал, что база равна нулю. Дать `maint_base = 0.02` со структурным множителем и без, три плеча по пять seed’ов. Итог: при `0.02·(1+0.5·refs)` организмы `0, 0, 0, 0, 0` и рождения `17.6` — вымирание; без множителя `4, 4, 4, 4, 4` и `129`; контроль `10, 7, 14, 11, 10` и `154.0`; при `0.005` выжили два seed’а без сдвига, при `0.01` вымирание. Цена с
- `Q-105` — **книга энергии и достижимость графа.** Сейчас `residual` — книга **массы** (`ΔM − приток·шаги`), а энергия проверяется только неравенством `granted ≤ j_in·шаги`. Считать `Δ(пул + Σ E) − (приток·шаги − потрачено)` по шагам и называть максимум и сумму модулей, а не одну невязку в конце. Там же — гейт «предрегистрация → формула → код → данные»: у каждого свежего клейма обязан быть путь к результату 
- `Q-112` — **инструмент цитат и sha (долг).** Правка находки после записи клеймов ломает `source_sha256`: дважды за цикл 1392 пришлось править вручную (`C-123`, `C-124`). Нужен `tools/claim_quote_refresh.py --check|--write`, который пересчитывает sha, находит сдвинувшуюся цитату по префиксу и печатает, что именно поменялось; подключить в preflight вместо ручной правки
- `Q-117` — **калибровка выбора хода (P2, не раньше `Q-113`/`Q-114`).** `tools/experiment_opportunity.py` считает `novelty^w · goal^w · discriminating^w · gap^w / cost`, а не `EIG`: `p(y
- `Q-119` — **дешёвый край вместо сетки: бисекция по seed (CRN) + шардирование** (`docs/AUDIT-IMPACT-SYNTHESIS.md` §7.12–13). Выживание каждого сида по δ в `run_f` есть **интервал** (δ входит только в `grow`, шум и моменты деления от δ не зависят), поэтому `S(δ)` восстанавливается из двух краёв на сид, а не из `~63–114` сеточных точек при `n = 2000`. Сначала лемма монотонности в Lean (уровень A), затем драйве
- `Q-127` — **дедуп-батч по аудиту 19.12 (F4/F5/F6).** selftest `closed_raf_organization` 42 с на каждый preflight (кэш обходит selftest по дизайну Q-113), `gate_coverage_fresh` стабильно 25 с, `exp_memory_sampling.py` 26.5 с, `exp_memory_cost.py` 20.5 с, `lean_ffi_feature.py` 19.5 с (медианы last10 из `lab/perf-ledger.jsonl`). Кэш вердиктов по паттерну Q-120 где входы детерминированы; для selftest — оптимиза
- `Q-121` — **метрики отдачи и бюджет на опровержение (P2).** Считать `K/hour` (подтверждённых различений на час), `cost per valid result`, `invalid run ratio`, `reuse ratio`, `reversal rate` (как часто независимая проверка опровергает предварительный вывод). Обязательный бюджет на различающие и отрицательные проверки: иначе выбор хода будет подтверждать собственную картину мира (`GOAL.md` §2). **Приёмка:** ч
- `Q-129` — **ОТВЕЧЕН (1410): конкурентного преимущества выросшей новизны НЕТ** — подтверждающий s6c по замороженному PREREG-NOVELTY-002-rev2 (свежие seed'ы SEED+4000+k, 20 прогонов x 1500 шагов на смесь): null Gn vs Gn2 = 0.509 (прибор валиден), presence Gn vs A = 0.014, advantage G vs A = 0.000, phenotype G vs Gn = 0.308, фиксаций 0, книги целы (per-seed
- `Q-130` — **ОТВЕЧЕН null (1410): каскад новизны R0 НЕ подтверждён** — подтверждающий n42 по замороженному PREREG-NOVELTY-CASCADE-001 (свежие seed'ы SEED+3000+k, 5 seed'ов на плечо): контроль A чист (0 событий роста), R0(B)=0.000 (0/31 G1 с p_g-шаблоном) против exploratory n41 0.061 (2/33); sham R0(S)=0.021 >= B — каскад не отличается от перемешанного контроля; выращенные p_g создаются (31) и получают G4 (7/
- `Q-131` — **S2: абляция терапии — эндогенный наследуемый генератор новизны (P0, из ideas NEILL-KRISHNAMURTI-L4 §S2, после null S1):** появляется ли конструктивная новизна (alpha>11) БЕЗ экзогенных G1/G3/G4, если описание несёт малый наследуемый growth disposition (триггер energy>θ ∧ cf-product>φ; действие — дупликация процесса j с perturbation δ, j по собственному cf-дефициту)? 4 плеча + sham: A экзогенные 
- `Q-132` — **S3: проприоцепция / acceptance envelope — цикл 1431 НЕЗАВИСИМЫЙ DESIGN REVIEW: NO-FREEZE.** Исходный Sensed-vs-blind и `cf/q` неидентифицируемы: native cf уже бесплатно входит в физику, Q-131/Q-135 уже читают own cf, соматического targeted repair нет, отдельного q()-канала нет, а `argmin(cf)` при multi-zero below-θ вырождается в выбор по индексу (FINDING-2209). Это void-by-instrument, НЕ биологи
- `Q-133` — **N2: самоокупающаяся новизна — гейт экспрессии p_g по катализу собственных предусловий (P0, из ideas PASS2 §N2; цель — механизм C-141):** выросший процесс удерживается только если катализ его предусловий (C-112: cost_i·(ε+(1−ε)(1−Π cᶠ))) покрывает structural demand (cost_i·vmax_i) + прирост цены копирования; тогда новизна платит за себя сама и обращает disadvantage C-141 (confirmatory база G vs A
- `Q-134` — **Минимальный коммуникационный трек (из OLD-001 E0/E1 + PASS2 §N7/§N4; docs/ideas/OPEN-LANGUAGE-DISCOVERY.md, docs/ideas/ORGANIZATIONAL-OPERATOR-ALGEBRA.md):** существует ли причинная коммуникация между организмами СВЕРХ физической связности общего пула/cf при равной объявленной цене? Шаг 1а ВЫПОЛНЕН (1412): E0-аудит каналов — docs/ideas/E0-CHANNEL-AUDIT.md (cf приватен на организм; общее только п
- `Q-135` — **Track 2 (N2 price-side): каталитическая самооплата на Kind::Gt (P0, единственная открытая форма N2 после закрытия demand-side/Q-133, FINDING-2225; skel docs/prereg/PREREG-SELFPAY-002.md):** p_g2 — дупликат p_K с НЕПУСТЫМИ needs [C_T] и producer-mirror (c_K ← p_g2); founder-сеть имеет каталитический 3-цикл (genome.rs: producers/needs), поэтому активность p_g2 катализирует собственное предусловие.
- `Q-136` — **Диагностика n58–n60 ВЫПОЛНЕНА (FINDING-2231, 20.12) + потоковая новизна (P0, продолжение гейта L4 «самоокупающийся каскад»):** n58 (SEED+11700+k): в maint ВСЕ формы новизны (G, нейтральный Gn vmax×1.0, Gt) не собираются и оставляют 0 потомства — блокирует само присутствие extra-процесса, доза-ответ G>Gn (сталл cf[C_K] 0.25 против 0.351; у Gt cf[C_T]=0.454 + cf[C_R]→0); в миксере все формы СОБИРА
- `Q-137` — **Каскад R₀ в Gf-фоне (P0, гейт L4, продолжение Q-136/C-143):** порождает ли потоковая самооплата дальнейшую новизну — условная гипотеза каскада при flow-selfpay (n42 закрыл S1 в фоне A, FINDING-2218; этот ход её НЕ переоткрывает). **Diagnostic n63 ВЫПОЛНЕН (FINDING-2234, SEED+12300+0..2, rev1):** прибор работоспособен (base-клетки дают ровно 0 событий роста), null n42 в фоне A реплицирован (A gro
- `Q-138` — **Каскад R₀: непроверенные клетки (P0, гейт L4, ВОЗОБНОВЛЕНИЕ фронта по решению владельца 20.12):** фронт закрыт в 1416 по stopping rule (Q-137, C-144 partial); владелец возобновил по вновь выявленным клеткам. Клетка A — herd-context модуляция (FINDING-2235 §3: A-организмы смешанного стада дали R0_created=0.0698 (3/43), глубина 2 против 0.0000 в чистом A; maint 12000 шагов, клетки A-pure/A+Gn/A+Gf
- `Q-139` — **Привязка мира к реальному потоку данных — шаблон Stream-to-Fitness (S2F; skel docs/prereg/PREREG-REALDATA-001.md, цикл 1419):** ряд x(t) → приток j_in(t) → evolve-стадо → readout → ошибка предсказания x(t+1) против замороженных nulls (персистентность/среднее/sham). Три клетки: instrument (синтетический AR(1) с известной структурой — void-by-instrument), reality (CPU-load машины владельца, CSV со
- `Q-140` — **Attachment-метрика A_k (внешний аудит 20.12, T1/K-1/A4; P0, ПЕРЕД n70):** read-only счётчик «новый id стал needs-входом у ≥1 другого генома за k шагов»; A_k = доля созданных id, ставших чужим входом/катализатором. Если A_k≈0 во всех клетках — каскад R₀>1 структурно невозможен в текущем классе ПО ПОСТРОЕНИЮ (новинки — листья-тупики), и A1/A4/A8 решаются одним замером вместо серии null. Гипотеза а
- `Q-141` — **Ремонт прибора defect-пути + программа клетки B — ЗАВЕРШЕНА (аудит A3; FINDING-2241…2244):** root-cause подтверждён изолированно (n72: старый reproduce рвёт книгу массы 2.0% рождений, mu_proc=0.02 дефолт Herd — 28.0%, mu_edge — 0/500, чистый рост — 0/500 разрывов + новизна 8/500 всех present; planted recall 20/20 обе книги); clean-path валиден в динамике (n73: PB1 PASS, defect 0.000e0 в 6/6); mi
- `Q-142` — **Статпороги по аудиту E1/T6 (P0, дёшево):** checks/power.py с таблицами MDE/min_events/seed_rule (sign-test: 5/5 p=0.031 значимо, 4/5 p=0.1875 нет; rule-of-three: births<20 исключает лишь R₀≥0.139, для 0.05 нужно ≥59 рождений; branching-CI для R₀: «все линии умерли» ≠ R₀≤1); правка prereg-шаблона (поля MDE, min_events, seed_rule); preflight отклоняет confirmatory без MDE. Наш свежий PA1 «≥3/5» (p
- `Q-143` — **PARKED / DESIGN-BLOCKED — НЕ НАУЧНЫЙ ОТВЕТ. REALDATA-001 rev1 по возвращённому аудиту (C1–C8/T9/K-3; разблокирован 20.12):** аудит ответил на открытые вопросы дизайна: readout — вектор (composition + novelty rate + age) с ОДНИМ замороженным скалярным score и весами ДО прогонов (readout_lock); nulls — лестница L1 (persistence+mean) / L2 (AR/Theta + sham-kill) / L3 (Fixed-Share на regime-switching
- `Q-144` — **ENTRY.md + REPRO-KIT.md (аудит F-0/F6; самый дешёвый высокоимпактный фикс):** публичный README описывает другое поколение модели, чем бриф (аудитор не найдёт C-141/миксер/C-143–145) — внешний воспроизводитель не может войти. Один docs/ENTRY.md (карта: где что лежит, какой commit соответствует брифу) + REPRO-KIT.md + reproduce.sh (окружение, seed-манифест, ожидаемые sha выводов) + синхрон live-чи
- `Q-145` — **Лицензия MITNC + Addendum A vs наука (аудит D7; юрист + владелец):** MITNC-1.0 bespoke, не OSI (OSD п.5/6 no discrimination); Addendum A запрещает использование «любым образом, включая оценку» субъектами с гео/политическими ограничениями доступа — может запрещать заказанный нами же внешний аудит аффилированными лицами. Нужны: юридический разбор enforceability, явный carve-out для научного аудита
- `Q-146` — **профиль priority не исполняется в CI (резидуал «a» ревью цикла 1444):** `bash run.sh priority` зелёный с цикла 1444, но ни `all`, ни `quick` его не диспетчеризуют, CI гоняет `all` — профиль может снова молча умереть; при этом GC-1 (`gate_coverage_fresh`) считает `research_priority.py` «в гейте» по статической ссылке внутри `do_priority` и НЕ видит неисполнение. Ход: сделать исполнение видимым (п
- `Q-147` — **do_priority глотает rc вызова --questions (резидуал «b» ревью 1444):** run.sh:2569–2574 — pipeline в `sed` + безусловный `return 0`, плюс молчаливый skip при отсутствии questions.json: живой silent-green путь в теперь-зелёном профиле. Ход: fail-closed — rc вызова обязан пропагироваться (pipefail/явная проверка), отсутствие questions.json — красное с именем, а не skip; selftest обе стороны
- `Q-148` — **семантический дрифт why-prose против value в lab/research-priority.json (observation ревью 1444):** схема-валидатор ловит форму, не смысл: ось `reproduction` носила why «уровень 0», пока value обновлён до 1.0 циклом 1408 (FINDING-2216). Текущий экземпляр исправлен в этом же пакете (строка 128); ход на класс: правило «why обязан ссылаться на тот же цикл/свидетель, что value» + проверка в goal_axe
- `Q-149` — прибор `leangraph` красный на master и не исполняется ни в одном гейте: `python3 checks/lean_graph.py` → ok:False, ERROR E006 (связь F-036 `Medium.Heredity.maintainable_iff_le_ceiling` использует relation `derived`, которого нет в SECTION_RELATIONS links={formalizes, proves_under_assumptions, implements}) + ERROR E003 (декларация не в индексе: индекс `03954dac` собран 17.12 ДО коммита `142bb2b0`, 
- `Q-150` — 4 внешних аудит-документа 21.12 приехали с systematic payload-коррупцией и НЕ закоммичены verbatim (records-пакет цикла 1445; независимо подтверждено ревью turn 14): `AUDIT-EXTERNAL-2026-12-21-IMPACT.md`, `AUDIT-DIALOGUE-2026-12-21.md` (в т.ч. CJK-спам-ссылки), `AUDIT-REDESIGN-2026-12-21-WORKLANE.md`, `AUDIT-EXTERNAL-2026-12-21-USEFUL-WORK.md`. Дискриминаторы класса (не число «смешанных слов» — он
- `Q-151` — T(Δ) — оборот вещества при неизменной организации (аудит A, шаг 1; PLAN-MASTER §6; CAMP-CW-2026-12): поле когорт в `core/src/closure_dyn.rs` + прогон кампании с пре-регистрацией (research/closure-world/PLAN-v0.1.md §10). Арифметическая половина закрыта (turnover_cohorts.py, gate 180). Без T(Δ) измерения жизни не отличают её от стойкости камня. NCA (§12) остаётся припаркованным, пока T(Δ) не закрыт
- `Q-152` — AUD-T7 — паритет «закон ↔ код» (аудит A, шаг 2; принят владельцем как Q-055 в lab/questions.jsonl): инвентаризация Verus/Lean↔`core`, двойник + parity-тест либо пометка «закон об абстрактной модели»; seeded differential parity через FFI; негативный контроль off-by-one краснеет. Сейчас мост «экспериментальный, полной эквивалентности нет» (NOT-CLAIMED.md) — главный структурный долг A-уровня
- `Q-153` — POLICY-SELECT — `sustains()` в динамику (аудит A, шаг 3; PLAN-MASTER §11): birth_threshold конечный, max_population > 0, policy_mutation; замороженный прогноз дрейфа доли политик к тем, у кого выше доля шагов sustains, против нейтрального плеча. Первый шаг от «арифметики» к «процессу» (главный вывод POSITIVE); побочно закрывает D3 кодом (life.rs:1268-1272). Нейтральная точка policy_mutation — отде
- `Q-154` — Термодинамический аудит без химии (аудит A, шаг 4; POSITIVE §9.5–9.6): KLD прямых/обращённых траекторий на УЖЕ существующих трассах + цикловая аффинность. Ноль = драйв декоративен. Фальсифицируемо за один прогон, нового стека нет; решает судьбу линии кожи до бумаги v2
- `Q-155` — Псевдогеометрия деления (аудит A, шаг 5; POSITIVE §9.10): `σ = B/X^{2/3}`, деление при `σ < σ_crit`; контроль `σ_crit = 0` → осмотический кризис при перекорме. +0 переменных состояния, деление становится исходом, а не параметром (механизм Zhu–Szostak на двух скалярах). Опровержимо: если σ не пересекает порог — записать и не трогать
- `Q-156` — Потолок 1 — излишек с пользой (аудит A, шаг 6; MODEL-CEILINGS): дать запасу пользу (буфер против k шагов нулевого притока). Предсказание ДО прогона: плечи yield=2 и 3 перестанут совпадать по хэшу, оптимальный yield станет конечным → в модели появится выбор
- `Q-157` — Потолок 3 — накопление повреждения (аудит A, шаг 7): damage растёт всегда и не чинится полностью → пол старения выведен, а не задан; средняя жизнь станет функцией истории. Объясняет механизм различия форм при равном q (339/258/128 измерено, механизм не объяснён)
- `Q-158` — RAF-сверка по наклону (аудит A, параллельно; PLAN-MASTER §13, поправки 1121–1123): наша кривая λ→~2.45 против их линейных 1.18–1.29; главный кандидат — их модуль R, посчитанный по упорядоченным парам. Это СВЕРКА, а не правка прибора: закрыть до того, как RAF-порог пойдёт в v2 как «подтверждённый»; иначе честно заявить расхождение результатом
- `Q-159` — Сверка с Chao 2010 полным текстом (аудит A §1.5; §8.3 — единственный кандидат на новизну, корневая расходимость плато `D* ~ √(1/(1−h))`): точечная проверка полного текста ДО того, как D*-закон пойдёт в бумагу v2. Сейчас сверка висит на аннотациях («не в аннотациях ≠ не в статьях» — честно помечено)
- `Q-160` — Счётчик содержательных законов (аудит A §1.2, аналог AxiomGuard из DQM-аудита): отчёт по теоремам с непустой посылкой, не-`rfl`, не возврат гипотезы — прибор против метрики-ловушки «несколько теорем» (GOAL §6, ELIMINATED п.11 уже признаёт проблему, прибора нет). Довести до прибора по итогам DQM-аудита
- `Q-161` — Проекция миров (аудит A §1.4, развитие Q-048): прибор — каждый новый мир обязан воспроизвести хотя бы одну величину предыдущего как предельное число, иначе Q-048 остаётся декларацией. Зоопарк миров (Life, ShapeWorld, Skin, Organ, Chain/Division, closure_dyn, CW) держится на дисциплине, но без прибора
- `Q-162` — KG: слои и метрики связности (аудит B §2.1–2.2): разделить граф на слои (свидетельства / утверждения / математические зависимости / эксперименты) с общими id; метрики navigational_connectivity (любые связи) vs epistemic_connectivity (строгие научные отношения) vs derivation_reachability (цепочка вывода). Сейчас 79% рёбер — происхождение артефактов, 430 компонент; связность через общий эксперимент 
- `Q-163` — KG: целостность витрины (аудит B §2.3): `checks/kg_graph_fresh.py` не сверяет полное содержимое узлов graph.json с nodes.jsonl и не проверяет производные рёбра из evidence/gap/correspondence; `kg.py build()` пишет несколько файлов обычным write_text — разрыв между записями даёт частично обновлённый набор. Ход: собирать ожидаемый граф одной функцией, сравнивать полное содержимое и все типы рёбер, г
- `Q-164` — Математический граф: machine-readable формулы (аудит B §3): из 36 формул 0/36 имеют точный machine-readable statement, структуру выражения, определения символов, явные предположения; checked ненулевой у 11/36 (разные виды проверки). Ход: пилот — 3–5 ключевых формул (T1 потолка каскада, K-формула §1 prereg Q-18, r_crit) получают полный машинный рекорд (выражение, символы, единицы, область, предполо
- `Q-165` — Стенд mathematical discovery (аудит D §13, развитие культуры planted-контролов проекта): три класса контрольных задач — известные законы (восстановление формул), неочевидные конструкции (скрытые ограничения), ловушки (корреляция без причинности, две формулы одинаково описывают train но расходятся на held-out). Метрики: Recovery, Precision, Falsification, Prediction (held-out), Identifiability. Отд
- `Q-166` — external_rescue_fraction (изъян п.7 CW v0.1, аудит A «параллельно»): первый кандидат на добивку после кампании CAMP-CW-2026-12
- `Q-167` — Балл импакта M-106 сам не измерен (аудит A §3): формулу балла зафиксировать в `lab/policy` и проверять прибором, иначе «очередь по импакту» — тихая рука
- `Q-168` — Слепая зона прибора живых чисел (наблюдение координатора 21.12 при пакете E0.1a): `checks/log_check.py` ловит «N теорем/файлов» только в определённом порядке слов и не ловит другие стале-числа — счётчики FINDING/проверок/Rust-тестов в старых таблицах (напр. docs/agent/PLAN-IMPACT.md:35 несёт 539 FINDING/206 проверок/743 теста при живых 623/211/889), варианты порядка слов, числа без единицы. Ход: р
- `Q-169` — Парсер очереди теряет строку Q-118 (аудит-5 §4.4, верифицировано 21.12: 149 строк начинаются с префикса «Q-», goal_queue разбирает 148): многострочная ячейка Q-118 (docs/QUEUE.md, первая строка с 2 pipe вместо 9) отбрасывается parse_queue (tools/goal_queue.py:46, принимает только len(cells) >= 8). Сама Q-118 — «граф не принимает исполнение прибора за опору (долг учёта)»: закрыть по существу как че
- `Q-170` — Витрина клауз отстала от кода: G7 (аудит-5 §2.2, верифицировано 21.12): docs/GOAL-CLAUSES.md:21 держит G7 = none с ходом «uptake_gated_by_integrity», но механизм уже есть в коде (core/src/production.rs:351/357/425/1066, поле uptake_integrity; нюанс: default 0.0 — множитель по умолчанию выключен, FINDING-2117 показала, что петля им не замыкается). next_step.py продолжает предлагать уже существующий
- `Q-171` — `tools/lean_kg_bridge.py:46` REVIEW_STATUSES не содержит `broken`/`weaker` (аудит-5 §4.1, верифицировано 21.12): в lab/lean-formula-links.json встречаются broken (4) и weaker (10) — 14 link_bad_review_status; при этом checks/lean_graph.py:56-57 REVIEW_STATUSES эти статусы ЗНАЕТ (LINK-REVIEW 08.12). Входит в пакет исправления Q-149: привести словарь бриджа к канону (добавить broken/weaker с семанти
- `Q-172` — KG: устаревшие sha источников (аудит-5 §4.2, верифицировано 21.12 независимым пересчётом: 758 пар source+source_sha256, ровно 6 стале-записей в 4 записях): C-039 и C-043 (обе ссылаются на laws/Medium/LineageBand.lean, sha 923c1d06c079… против фактического 040fd4a7a850…) в kg/nodes.jsonl И kg/claims.jsonl; EXP-CARGO-2128 (docs/FINDING-2128.md) и EXP-CARGO-2203 (docs/FINDING-2201.md) в nodes.jsonl. 
- `Q-173` — KG: 45 свежих FINDING (2100–2244) не заведены в граф (аудит-5 §4.2, верифицировано: kg find FINDING-2244 → 0 hits, FINDING-2100 → 0 hits; при этом elephant-map их всех называет — 145 находок новее 2099 в карте). Решение: либо заводить все FINDING в kg/nodes.jsonl, либо явно записать правило «в граф попадают только имеющие клейм» в KG-ARCHITECTURE.md. Плюс долг: 303 узла без relations/evidence, 739
- `Q-174` — KG: слепые витрины (аудит-5 §4.2): KIND_SCOPES (checks/claim_evidence_quote.py:66) не содержит вид `lean` — 15 записей с цитатами из Lean вообще не проверяются (строка 204: if kind not in KIND_SCOPES: continue); KINDS (kg/kg.py:42) не содержит assertion/lean_declaration; витрина противоречий (kg/kg.py contradictions) смотрит только relations.refutes + epistemic=refuted и не видит спорные клеймы; д
- `Q-175` — CI-слепота класса (аудит-5 §3.2, расширяет Q-146): 16 gate-классифицированных checks/*.py недостижимы из `run.sh all` — budget_model, corrected_model, cslib_probe, gate_recall_exam, gate_wiring, lean_graph, lean_index_carry, lit_status_audit, map_edge_semantics, map_evidence, map_evidence_tests, no_conflict_markers, perf_ledger_tests, proposals_applied, room_model, task_schema_contract (сидят в do
- `Q-176` — Q-18 follow-up — решение владельца (аудит-5 §5/§7): (а) независимый прогон аудитора воспроизвёл наш лог FINDING-2245 БАЙТ-В-БАЙТ (sha256 4676cab89509…) — независимая репликация отрицательного результата записана; (б) его диагностические прогоны в копии (НЕ prereg, не результаты): chain_scale=16 → 36/36 живы, но BAND NOT MET снова (только 2 различных win_cap_mean); chain_scale=16 + UPTAKE_MAX=0.5 →
- `Q-177` — Мелочи воспроизводимости аудитов (аудит-5 §3.1/§4.5/§8): pyproject.toml:5 requires-python " >=3.13" против gate.yml:61 python-version 3.14 — одно число привести к одному; инструкция будущим аудиторам записать в docs/AUDITS/README.md или ENTRY.md: clone --depth 1 НЕЛЬЗЯ (6 проверок ложно краснеют: audit_append_only, reproduce_pin, bundle_integrity, accepted_tools_wired, plan_status, problems_closur
- `Q-178` — Прибор payload_charset слеп к классу порчи «гомоглифа» (координатор, 21.12; верифицировано на байтах): в lab/gate-protects.json review_note с коммита 3e8ee22d (цикл 1443) стояли арабские буквы U+0627 U+062F U+0639 вместо первых букв слова «утверждается» — прибор не видел: RANGES только CJK 4E00–9FFF, zero-width 200B–200D, FEFF, FFFD (нет арабского 0600–06FF, деванагари 0900–097F, fullwidth FF01–FF
- `Q-179` — Триаж находок репо-скана вне RANGES payload_charset (координатор 21.12; скан 7562 tracked-файлов, 4214 текстовых; полный вывод сохранён в scratch координатора, 957 строк): подтверждённые гомоглифы — PROTOCOL.md:363 (латинская k в «кэш»), PROTOCOL.md:1073 (латинская a в формуле), checks/closure_algebra.py:335 (латинские ju в «Косараju»), checks/delay_threshold.py:64 (латинская c), checks/grid_branc
- `Q-180` — Причинные профили изменений в E0.2 P0 (расширение DESIGN-NEXT Фаза 0, решение владельца 3; аудит «функциональные профили» 21.12 + уточнение владельца 21.12): к паспорту новизны raw→viable→heritable→adaptive→self-financing добавить вектор причинных последствий Δ_i = Y(T_i(M),E) − Y(M,E) по координатам, реально сохранённым в логах n47/n58–60/n62/n64/n75 (производство, энергопотребление, births, выжи
- `Q-181` — Протокол причинной проверки изменения как расширение prereg-стандарта (культура Q-018/Q-022/Q-047, формат PREDICTIONS.md из DESIGN-NEXT W1b; уточнение владельца 21.12 §3): для каждого агент-предлагаемого изменения обязательны (1) зафиксированное исходное состояние (модель, параметры, seed, среда), (2) изоляция одного элемента, (3) вектор предсказаний ДО прогона — что изменится И что НЕ должно изме
- `Q-182` — Факторный дизайн взаимодействий изменений (аудит 21.12 §4 + уточнение владельца §2): I_{A,B} = Y(T_B(T_A(M))) − Y(T_A(M)) − Y(T_B(M)) + Y(M) на четырёх состояния g, T_A(g), T_B(g), T_B(T_A(g)); применять к парам операторов (G1×G4, G1×G3 и др.) ПОСЛЕ E0.2 P0 (Q-180), с предсказаниями до прогона; разложение Price — использовать существующий PriceIdentity в laws/Medium.lean, не дублировать; цель — ко
- `Q-183` — В prereg E1 = PREREG-L3-STRUCT-001 (DESIGN-NEXT Фаза 1а, решение владельца 4 — ретест НЕМЕДЛЕННО) добавить ДО прогона предсказанные функциональные последствия конкретных структурных изменений (вектор Y: births/линия, энергобаланс, выживание, книги — не только топологию), чтобы свидетели структуры читались как причинные профили; matched networks, degree-preserving sham, do-интервенция, абляция плат
- `Q-184` — Наследуемая ниша (DESIGN-NEXT Фаза 2 Вариант B, AUDIT-NICHE-2026-12-21; аудит 21.12 §5 + уточнение владельца п.3): отдельный prereg после диагностических ворот E0.2 (Q-180) и E1 (Q-183); в плечах A–F разделить эффекты СОЗДАНИЯ, ПЕРЕДАЧИ и ИСПОЛЬЗОВАНИЯ ниши и их взаимодействия (по Q-182); free-rider контроль центральный (C локально-вертикальная vs D public good), sham (E), подаренная ниша извне (F
- `Q-185` — Три статуса знания в существующем KG/клеймах (уточнение владельца 21.12 §4; вписать в слои Q-162, НЕ изобретать новый граф — решение владельца 16): разделить (1) формальную корректность (Lean-доказательство в заявленных предпосылках), (2) эмпирическую состоятельность (соответствие наблюдениям), (3) причинную роль (вмешательство в механизм даёт предсказанные последствия); Lean-доказательство само п
- `Q-186` — Внешний бенчмарк добавочной ценности самоэволюции для НАУЧНОЙ колеи (уточнение владельца 21.12 §5; развитие DESIGN-NEXT §5 и W6, не новый формат): когда система созреет — набор внешних задач и сравнение контуров: обычный / с самоэволюцией / с фиктивными изменениями / с ослабленными критериями проверки; метрики — held-out точность предсказаний, качество выбора следующих экспериментов, ресурсы на по
- `Q-188` — Резидуалы Q-187, отдельный design-пакет явной closure-семантики: (1) `tools/atlas_build.py:117` всё ещё использует substring в первых 200 символах вместо семантики `goal_queue.is_closed`; (2) word-boundary matcher реагирует на цитирование executed-маркеров в открытом тексте — черновик этой строки с примером словоформы был бы ошибочно закрыт, поэтому литералы из финальной редакции убраны; (3) отриц
- `Q-189` — Автоматизация MATH-CONTOUR-001 поверх существующих `ATLAS.md`, `kg/`, `lab/lean-formula-links.json`, `docs/FORMULA-*` и литературного DOI-контура (документ контура и первый ручной пилот приняты отдельным пакетом): регулярный обход ищет общие переменные с согласованными размерностями, совместимые предпосылки, композиции теорем, противоречия, формулы без свидетеля и результаты без объяснения; на каж
- `Q-190` — Формализация ресурсного запаса MATH-PILOT-01 ПОСЛЕ P0-починки Q-149: подготовленный черновик `ResourceMargin.lean` содержит только леммы `margin_nonneg_iff_lam_ge`, `theta_le_rate_iff`, `theta_le_rate_iff_margin` и тождество для фиксированного τ; перед пакетом независимо скомпилировать, добавить import/reach/registry и связать результат с существующим формульным/KG-реестром без дублирования `Share
- `Q-191` — MATH-PILOT-01, следующий научный шаг — read-only реконструкция ресурсных потоков A/G/Gn/Gf и исторических n58–n62 (FINDING-2231/2233): извлечь из `genome.rs` входы/выходы/vmax/предусловия, восстановить стехиометрию и фиксированные спросы, вычислить `M_r=A_r−τ_rD_r` и полный `M′` с пересчитанным `τ′`; сверить качественные предсказания Gn/Gf/дорогого поставщика с сохранёнными per-seed/per-event данн
- `Q-192` — MATH-PILOT-02 «структурная замкнутость ≠ потоковая и динамическая жизнеспособность»: исчерпывающий перебор малых реакционных сетей с независимыми вычислителями graph closure/RAF/COT, `MassMaintaining` и допустимых переходов; поиск минимальных контрпримеров и точных условий для конечных классов. Сначала спецификация общих определений и размерностей, затем перебор; без большой эволюционной симуляции
- `Q-193` — MATH-PILOT-03 композиция цены сложности, ремонта и наследования: семантическое соответствие параметров `HeredityCeiling`, `RepairEconomy`, `LineageBand` и `PriceIdentity` ДО любых объединённых неравенств; проверка размерностей, совместной допустимой области и исторических данных n47 с разделением discovery/validation. Если одинаково названные κ/r имеют разный физический смысл, законы остаются разд

Воспроизведение одной командой (WSL, `/root/marfagenez`):

```bash
bash run.sh all            # 13 разделов, ~15 минут; ждём «ВСЁ ЗЕЛЁНОЕ»
bash run.sh preflight      # быстрые приборы и селфтесты
cd core && cargo test --release   # 889 тестов
cd laws && lake build Medium Legacy  # 1130 теорем, 0 sorry
python3 kg/kg.py build && python3 tools/build_embeddings.py  # граф и индекс
```

Проверки, которые стоит запускать при аудите отдельно:

- [`checks/kg_claim_coverage.py`](../checks/kg_claim_coverage.py) — у каждого клейма есть опора;
- [`checks/kg_evidence_addresses.py`](../checks/kg_evidence_addresses.py) — каждая ссылка ведёт на узел или существующий файл;
- [`checks/lean_link_review.py`](../checks/lean_link_review.py) — связь «формула ↔ Lean» не висит в воздухе;
- [`checks/lean_axioms.py`](../checks/lean_axioms.py) — аксиомы ⊆ allowlist;
- [`checks/doc_numbers.py`](../checks/doc_numbers.py) — числа в документах равны числам дерева;
- [`checks/patch_receipts.py`](../checks/patch_receipts.py) — каждая правка файла имеет квитанцию;
- [`checks/audit_append_only.py`](../checks/audit_append_only.py) — журналы не переписаны задним числом.

---

*Документ сгенерирован скриптом; при расхождении прав источник — файлы по ссылкам, а не этот текст.*
