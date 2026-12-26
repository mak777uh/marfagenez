# Literature agent report — transfer map and role tuning (2026-12-27)

**Role:** Literature (`cab-lit`), synthesis and graph links recorded by Main. **Owner direction:** use scientific knowledge/articles/publications/datasets to expand the mathematical picture; tiny clarification runs allowed, big experiments not yet. All sources below are actually verified open texts; no metadata-only PMC record was counted as verified.

## 1. New verified open sources

### Autocatalytic sets / RAF theory
- **Autocatalytic Sets and the Origin of Life**, *Entropy* 2010, 12, 1733–1742, DOI `10.3390/e12071733`, **CC BY 3.0**, open-access MDPI HTML plain text.
- Work `w-entropy-12-1733`, version `v-entropy-12-1733`, snapshot `snap-entropy-12-1733`, rights `rights-entropy-12-1733-ccby`.
- Passage `p-entropy-raf-catalytic-closure` (verbatim definition of RA/F/RAF and statement that RAF captures catalytic closure supported by a steady supply of food molecules); verification `pv-0eb99a2753eb`, reviewed **verified**.
- Observation `obs_raf_food_closure`; verified stance `st-entropy-raf-closure` (`supports`, explicit RAF-framework assumption delta).

### Reflected random walks / Lindley queueing recursion
- **Limit theorem for reflected random walks**, Hoang-Long Ngo & Marc Peigné, arXiv:1910.01343 (2019), arXiv nonexclusive-distrib 1.0.
- Work `w-arxiv-1910-01343`, version `v-arxiv-1910-01343`, snapshot, rights `rights-arxiv-1910-01343`.
- Passage `p-arxiv-lindley-process` (verbatim correspondence: queuing process is Lindley process for single-server waiting times); verification `pv-9b97590f55c5`, reviewed **verified**.
- Observation `obs_lindley_queue_correspondence`; verified stance `st-arxiv-lindley-queue` (`supports`, explicit scope on reflected load, not unreflected signed recursion).

Two PMC candidates (`PMC1317512`, `PMC4113915`) returned metadata-only JATS without body and without sufficient open full-text/license basis; **not registered as verified passages/sources**.

## 2. Transferable mathematical structures and new directions

### A. Closure fixed points and RAF/food sets
RAF theory defines a reaction set as RA (each reaction catalyzed by a molecule of the set) and F (each reactant constructible from a food set F), jointly RAF; it is explicitly a *catalytic closure* self-sustaining under steady food supply. This suggests a future formal operator:
`closure_F(R)` = least fixed point of enabled reactions from food F, with autocatalysis constraint; compare with COT `Closed`/`SelfMaintaining` on molecule sets. They are **analogous but not equivalent** (reaction-set autocatalysis + food generation vs molecule-set closure/self-maintenance). Candidate future directions: least-fixed-point operator on finite lists; monotonicity and closure-operator laws; random catalytic network emergence threshold (RAF percolation) as a later mathematical model for novelty/emergence.

### B. Lindley recursion / reflected load / queueing
Our `LineageDynamics` recursion is an **unreflected signed random walk** `D_{n+1}=D_n+inflow_n−repair`. The verified arXiv source identifies reflected loads with the **Lindley process** for single-server queues:
`W_{n+1}=max(0, W_n + X_{n+1} − r)` (with repair r modeled as a drift term).
- Deterministic lemma `repair >= inflow` from our Lean model corresponds to the **zero-drift boundary**, not the full stochastic stability condition.
- New hypothesis `hyp_lindley_lineage_load_stability`: for i.i.d. damage inflows with mean `E[X]`, stochastic stability is expected under **negative mean drift `E[X] < r`**; at equality the centered reflected walk is null-recurrent under square-integrability (source abstract), which is a boundary, not guaranteed stability.
- Explicitly **not proved** in Lean and not empirical; future mathematical directions: reflected nonnegative load Lean model with `max 0`; rational/probability drift theorem; buffer/capacity and ruin probability; connection to birth-death F-013.

### C. Error threshold and quasispecies
Existing verified PMC1289388 support: replacement rate `w_i(1−μ_i)` controls genotype persistence in a two-genotype model; error catastrophe is an equilibrium change, not automatically population extinction. This remains a model-specific L2 anchor; not equivalent to our integer-load dynamics and does not prove F-013.

## 3. Graph artifacts

- New note `note-literature-transfer-map-2026-12-27` (finding, L2, significance 58) with all four directions and disanalogies.
- Links: transfer note → both verified passages (`uses`), → open-system and lineage notes (`related_to`); lineage note updated with Lindley direction and linked to `p-arxiv-lindley-process`.
- Candidate hypothesis `hyp_lindley_lineage_load_stability` linked to transfer note; kept candidate/hypothesis, not accepted as formula/theorem.
- Evidence counts increased from 5/5/5 to **7 works / 7 verified passages / 7 verified stances**; blocked 7 unchanged, WIP 0, stale 0.
- Literature role tuned in `spec/KNOWLEDGE-LOOP.md`: mandatory **transfer protocol** after source verification (formal structure → mapping → disanalogy/limits → candidate hypothesis/formula or explicit no-transfer); prefer cross-domain open full texts; metadata-only PMC without open body does not count; no search-log notes; no new lab requests/hypotheses presented as proved/empirical.

## 4. What is genuinely new / limits

- **New verified knowledge:** RAF/catalytic-closure source, Lindley/reflected-load source, two verified stances; cross-domain transfer map with explicit non-equivalence.
- **New candidate mathematics:** stochastic Lindley drift hypothesis `E[inflow] < repair` with equality/null-recurrence boundary; future closure fixed-point operator and random catalytic network emergence direction.
- **Not done / not claimed:** no new Lean theorem for Lindley drift or RAF equivalence; no stochastic simulation counted as empirical; no new experiments or lab requests; no foreign research lane.

## 5. Verification / backup

- Backup before/after block recorded in final report; DB SHA in final response.
- `run.ps1 verify` pass includes Lean guard; no C# changes (only spec/report/DB).
