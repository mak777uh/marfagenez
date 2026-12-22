# Research Cycle and Agent Mesh

**Status:** first operational contract; not a claim that every retrieval connector or cross-harness transport is already implemented.

**Canonical control state:** existing SQLite Control Plane and its messages/message_receipts tables. The scientific knowledge graph, Lean/formula graph and experiment records remain separate evidence surfaces.

## 1. One scientific cycle across all roles

A workcell is a point of view, not a boundary around the science. Every task starts and ends with a bounded pass over three linked surfaces:

1. **Literature and published data.** Find primary sources, experimental tables and supplements, datasets, methods, operating conditions, failures and contradictions. Preserve DOI/PMID/arXiv, exact locator, units, object, method and conditions.
2. **Mathematics and formalization.** Check statements, assumptions, units, parameter ranges, Lean theorems and formula-to-theorem links. Distinguish a theorem from an empirical fit or literature claim.
3. **Experiments and datasets.** Check internal runs, passports, controls, seeds, raw data, failures, voids, measurement floor and reusable external datasets.

The literature evidence layer is currently represented through source files and evidence/claim nodes in the existing KG; it is not a reason to create a second literature database. Formula/Lean and experiment/run records retain their own types and provenance. Link them by stable IDs and evidence relations; do not collapse their semantics into one generic node. The agent context compiler also routes explicit TaskVersion references (including formula, literature, theorem, experiment, run, dataset, evidence and source references) through the existing KG reference resolver and its one-hop evidence neighbourhood. Strict KG ID fields fail closed when unresolved; other cross-surface references remain visible as unresolved rather than being dropped. The same resolver is available interactively through repeated CLI --ref arguments, so an agent can follow a newly found source or result without rebuilding another index. The literature-map integration uses `kg/lit-refs.json` as the KG-to-literature-atom crosswalk and `literature/map/atoms.jsonl` plus `edges.jsonl` as the native literature layer. For an explicit formula/claim/experiment ID, the agent receives only its mapped atoms and one-hop literature neighbours, bounded to 32 atoms and 64 edges; the full 2,536-atom map is never dumped into context. Formula nodes also carry their bounded `math` record (LaTeX, symbol units and checked reference) and declared `data.lit_ref` IDs. DOI/PMID/arXiv/URL/locator references in TaskVersion `sources` are queried directly. Source-map SHA-256 values are included. A missing/invalid literature map is shown as UNAVAILABLE/INVALID_INDEX, not as an empty literature result; unknown source references remain explicit. Confidence, locator/access status and KG epistemic status are preserved independently; no source import promotes a formula or claim.

## 2. Before, during and after

**Before work:** inspect all three surfaces shallowly. Follow explicit task references first, then one-hop neighbours, contradictions, gaps and high-impact candidates. For each surface record one of: found and relevant, searched with no relevant match, unavailable, or not yet checked. "Not found" is not "does not exist"; unavailable is not empty.

**During work:** cross-check every quantitative observation against source, units, population/object, method, conditions, uncertainty and alternatives. A literature import should look for formula and experiment correspondences. A mathematical derivation should look for published assumptions and internal/external data that constrain its parameters. An experiment design should look for prior failures and controls, published methods/datasets, and formal predictions. Technical failure, timeout or void run is not scientific refutation.

**After work:** emit separate candidate outputs for the literature/KG, formula/Lean and experiment layers. Each candidate carries an immutable source locator/version and hash where available, conditions, epistemic status, uncertainty, contradictions and cross-links. A candidate is not automatically an accepted claim, theorem or empirical law. Main (or an independent authorised reviewer) integrates and changes canonical status after validation.

## 3. Demand-bounded retrieval and impact

Do not paste entire graphs or datasets into an agent prompt. Every entry performs a cheap coverage pass across the three surfaces; deep retrieval is activated by explicit references, a contradiction, a missing dependency, a quantitative result, a failed design, or a high expected-impact opportunity.

Use a short opportunity record: question/dependency; literature, formula and experiment IDs (or unresolved references); expected impact 1–5; cost and prerequisites; observation that changes the decision; independent verifying role.

A new next-node choice may therefore be "search literature for an existing dataset/method", "derive a constraint from current formulas", "reanalyse a prior failed run", or "design a discriminating experiment". None is privileged by role.

## 4. Inter-agent messages and safe boundaries

Use the existing Control Plane message/v1 protocol. Do not create another mailbox, shared-folder queue, socket broker or task database.

- Workers can message main, a specific agent, department:<name>, or all; use a thread_id to keep a question and reply together. The inbox audience is derived from rights.json: research principals see department:research plus experiments/formulas/knowledge; main sees every workcell. An optional --department narrows visibility but cannot widen the principal scope.
- message-inbox is read-only, paginated and reports total unread/awaiting-ack counts across all pages. Long bodies show a truncated preview; use message-get by ID to fetch the complete body. Neither listing nor fetching marks the message read. message-read performs a recipient/scope preflight; message-ack is separate and comes only after handling or explicit deferral.
- Finish the current atomic action and create a checkpoint before processing messages. At that safe boundary, check the inbox before claiming a new task. This is cooperative scheduling, not preemption.
- Handle critical, then urgent, then normal messages; preserve FIFO order within a severity. Acknowledge only after handling, answering, or recording an explicit deferral/owner.
- Separate FYI from actionable handoff. FYI: requires_read=true, requires_ack=false, blocks_claim=false, blocks_submit=false, halt=false. An actionable request that must be handled before the next task: address the specific agent, set requires_read=true, requires_ack=true, blocks_claim=true, but keep blocks_submit=false and halt=false. This lets the current lease heartbeat and submit finish while the next claim waits for handling/deferral and ack. Use a department recipient with those blocking flags only when the entire workcell is the intended recipient. Use blocks_submit/halt only for a genuine integrity or safety stop. A message is not a task-version change and cannot silently rewrite an active task.
- If a request is outside the worker's scope, request clarification or route it to main. If a worker notices a concrete defect in another contour, send a concise evidence-backed message; do not edit that contour's files.

SQLite transactions and receipts are the serialization mechanism. Workers use isolated worktrees and submit artifacts. Main owns cross-scope integration and canonical graph changes. This permits agents in separate harnesses to coordinate through the same Control Plane, provided they are configured to use the same canonical database/runtime.

## 5. Daily role audits and laboratory audit

Every agent identity has a 24-hour audit interval. On every context entry, the compiler calculates whether that agent's last reported audit is current, due, invalid or unknown. The main context also exposes statuses for principals registered in rights.json.

A completion is reported as an ordinary Control Plane message:

- thread_id: role-audit/<agent-id>;
- ref: role-audit/<agent-id>;
- to: main;
- kind: info;
- requires_read: true;
- requires_ack: false (main may acknowledge separately);
- no blocking flags and no halt;
- body: JSON matching role-audit-report/v1 with completed=true, non-empty reviewed and metrics, findings (possibly empty), a factual summary, and SHA-256 of the audited scope snapshot.

The audit is self-reported, not independently validated merely because a message exists. Main reviews reported findings and performs a lab-wide audit at least once per 24 hours: all roles, messages, queue/leases, research surfaces, code/gates, failed work, integration and wasted effort. Main sends the next audit assignments and records accepted improvements through the normal task/integration path.

No permanent polling daemon is introduced. Due checks run on agent/main entry and at safe task boundaries. A terminal that is never entered cannot execute an audit by itself; an external orchestrator may invoke the one-shot entry/status command. The repository supplies the durable due calculation and prompt, not a guarantee that a dormant external harness is awakened.

## 6. Terminal commands and operational limits

The intended CLI entry points are:

~~~text
python3 lab/cli/main.py message-inbox --agent <agent-id>
python3 lab/cli/main.py message-inbox --agent <agent-id> --offset <next_offset>
python3 lab/cli/main.py message-get --agent <agent-id> --message <MSG-ID>
python3 lab/cli/main.py message-read --message <MSG-ID> --agent <agent-id>
python3 lab/cli/main.py message-ack --message <MSG-ID> --agent <agent-id>
python3 lab/cli/main.py role-audit-status --agent <agent-id>
python3 lab/cli/main.py research-cycle --department <department> --ref <ID> --ref <ID>
python3 lab/cli/main.py research-cycle --department knowledge --ref F-003
~~~

This protocol does not create terminal tabs, switch focus between GUI terminals, start subagents, or make isolated harnesses share credentials. Those are host/harness responsibilities. It gives them a common, durable coordination protocol and commands, with no requirement that they use the same terminal UI.

## 7. Rollout and retirement of legacy paths

Keep the current task/message Control Plane and canonical research pipeline in place. The new cycle is initially additive: context projection, read-only inbox, audit due state, and protocol simulation. Do not bypass existing validation, submissions, reviews, trusted gates or main integration.

For each later migration, compare old and new paths on identical inputs: coverage, missed findings, false positives, reproducibility, latency, resource use and failure visibility. Retire a legacy route only after the replacement demonstrates equal-or-better detection on a blinded regression set and a rollback path remains. No cutover is inferred from a successful unit test or a few green runs.


## 8. Поток задач и ресурсная экономика

Для задач, связанных с производительностью, самообучением, распределением ресурсов, простоями или адаптацией, применять отдельный протокол [STREAM-ECONOMY-RESEARCH-PROGRAM.md](STREAM-ECONOMY-RESEARCH-PROGRAM.md), связанный с разделом 10 GOAL.md.

Это не обязательная дополнительная работа для каждого агента. Маршрут включается по предметной релевантности. В нём обязательны различение потока задач и физического/вычислительного ресурса, входа и выхода, качества и скорости, стоимости и полезной производительности, внешнего и внутреннего времени. Сначала инвентаризация существующих приборов и replay, затем baseline, дефицит, простой/resume, замкнутая адаптация и лишь потом наследуемое самообучение.

До появления данных не объявлять «пищей» один скаляр, не считать ускорение доказательством эволюции и не вводить смерть как обязательную реакцию на ресурсный дефицит. Для вычислительной системы проверять graceful degradation, checkpoint/resume и отсутствие бессмысленной фоновой активности. Для модели живой организации физический обмен и возможность остановки потока остаются отдельным эмпирическим вопросом.

В каждом релевантном TaskVersion агент должен оставить ссылки на: поток/датасет и его паспорт; входы и критерии корректного выхода; baseline и контроли; ресурсные лимиты и метод измерения; prereg/stop rule; run IDs и сырые результаты; формулы/Lean, если возникло формальное утверждение; литературу, если она ограничивает механизм. Неизмеренные ресурсы и неизвестные поля маркируются явно, а не приравниваются к нулю.


### Resource-clock worlds and task-blind external evaluation

For relevant experiments, do not assume the world is directly instructed to optimize the human task. Keep separate: (1) resource-input port, (2) world behavior/output port, (3) fixed external task adapter and independent evaluator, (4) resource regulator. The regulator may translate verified external quality/cost into a bounded future resource-flow profile; the world receives the flow, not the task label, reward, target answer or error gradient. Treat this as indirect selection pressure, not selection-free evolution.

Test whether internal transition rate follows available/assimilated resource, including smooth slowdown, thresholds, buffers, hysteresis and complete pause. Do not hard-code a single clock law. Include leakage controls, open-loop resource control, shuffled feedback, equal-total-resource profiles and frozen-world baselines. A task-specific adapter must remain fixed and versioned. See section 9A of [STREAM-ECONOMY-RESEARCH-PROGRAM.md](STREAM-ECONOMY-RESEARCH-PROGRAM.md).
