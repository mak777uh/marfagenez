# Research-cycle receipt — design and rollout contract

**Status:** implementation-ready infrastructure design; no runtime enforcement is claimed by this document.
**Scope:** evidence that a worker performed the required bounded cross-surface cycle before/during/after a task. This is process evidence, not scientific validation.
**Existing sources:** `lab/research_cycle.py`, `docs/RESEARCH-CYCLE-AND-AGENT-MESH.md`, `lab/schemas/v1/submission.schema.json`, `lab/schemas/v1/task.schema.json`, registered validator profiles under `lab/validators/profiles/`.

## 1. Problem and invariant

The current cycle builder returns a context instruction and explicitly reports that submission validation does not enforce cycle completion. A role can therefore submit a structurally valid bundle without a machine-readable record showing whether literature, formal/mathematical, and empirical surfaces were checked.

The invariant to implement:

> Every submission governed by the new cycle profile carries one content-addressed receipt, bound to the exact TaskVersion and submission base, which records an honest status for all three research surfaces and a traceable handoff for actionable cross-surface findings.

A receipt MUST NOT:
- claim that a search found nothing when the source was unavailable or not searched;
- promote a hypothesis, formula, theorem, publication, or experiment to a stronger epistemic status;
- treat an abstract/metadata-only source as full-text examined;
- treat a technical failure or missing dataset as a scientific negative result;
- authorize writes, network access, task publication, integration, or status promotion;
- replace the independent reviewer or main's acceptance decision.

## 2. Artifact contract

Use a standalone UTF-8 JSON artifact inside the submission bundle, e.g. `research-cycle/receipt.json`. Its bytes and SHA-256 are already covered by the existing artifact manifest and bundle hash. Do not add an unrecognized top-level field to `submission/v1`: that schema has `additionalProperties: false`.

Proposed schema identifier: `research-cycle-receipt/v1`.

Required top-level fields:

| Field | Contract |
|---|---|
| `schema` | Exact constant `research-cycle-receipt/v1` |
| `task_id`, `task_version`, `task_version_sha256` | Exact immutable task identity |
| `agent_id`, `department` | Must match the agent_id recorded by the trusted Control Plane submission and immutable TaskVersion. This is record binding, not cryptographic authentication of the running process. |
| `base_commit` | Must match the submission's declared base commit |
| `cycle_started_at`, `cycle_completed_at` | RFC3339 timestamps; completion cannot precede start |
| `stages` | Required `before`, `during`, `after` records |
| `surfaces` | Exactly `literature`, `formal`, `empirical`; each has a truthful status and evidence |
| `handoffs` | Actionable cross-role findings routed through the existing Control Plane, or explicit empty list with reason |
| `limitations` | What this receipt does not establish |

Each surface status is one of:
- `checked_relevant` — relevant sources/references were inspected and are listed;
- `checked_no_match` — a bounded search was actually performed; query/scope and source snapshot are recorded;
- `unavailable` — access/tool/source was unavailable, with reason;
- `not_applicable` — a concrete reason explains why this surface cannot affect the task;
- `not_checked` — allowed only in a draft/incomplete receipt; validator rejects it for a completed cycle.

Each evidence item records the exact reference or query, access level, locator where relevant, source/content hash when available, and a short statement of what was actually checked. Do not require a fabricated hash for an unavailable external source; record the unavailable state and attempted locator instead.

The `stages` object records a non-empty action summary for each stage. The `after` stage records output candidates and their destination (bundle artifact, message to main, or no output with reason). A receipt is not a free-form self-attestation: it is a compact index to verifiable bundle artifacts, pinned inputs, and Control Plane message IDs.

## 3. Validator behavior

Add a versioned registered validator profile, initially opt-in for newly published tasks. The validator reads the receipt from the declared bundle artifact; it does not trust a path or digest supplied only inside the receipt.

The canonical receipt path is exactly `research-cycle/receipt.json` (not an arbitrary suffix). Every newly published TaskVersion that pins a department-specific cycle profile MUST include that exact path in `write_scope`. Task publication rejects a cycle profile whose task scope does not authorize the receipt, and worker entry repeats the check so imported/legacy tasks fail before work rather than at submission. The receipt remains an ordinary content-addressed bundle artifact; no exemption from write-scope or bundle-integrity checks is introduced.

Validation must check:

1. JSON Schema and strict unknown-field rejection.
2. Exactly one receipt artifact for tasks requiring the cycle.
3. Task ID/version/hash, agent, department and base-commit equality against trusted intake records.
4. Three required surface keys and legal status values.
5. Every `checked_relevant` / `checked_no_match` item has a resolvable pinned reference or a reproducible bounded query record; `checked_no_match` cannot be empty prose.
6. Every external source access level is consistent with the evidence actually present; no full-text claim without a full-text snapshot and locator.
7. Stage timestamps and ordering are valid; each stage has a meaningful action record.
8. Handoff IDs resolve to messages sent through the existing Control Plane and addressed to main (or a permitted main-visible audience). A missing handoff is allowed only when the receipt gives a reason and no actionable cross-role finding exists.
9. Receipt references resolve to artifacts included in the bundle or to immutable Control Plane/source records; mismatched hashes fail closed.
10. Receipt cannot change scientific status: validator result remains a process-quality result, separate from `scientific_outcome`, Decision and Integration.

The validator MUST NOT attempt broad network searches, infer that a query was exhaustive, or silently reinterpret `unavailable` as `checked_no_match`.

## 4. Compatibility and rollout

Do not make the receipt mandatory for all historical submissions in one step.

- Phase A: schema + validator selftests; profile available but not assigned by default.
- Phase B: main assigns the new profile to newly published tasks and pins its version in TaskVersion. Existing tasks retain their original profile set.
- Phase C: compare receipt outcomes against independent manual review; collect false positives, false negatives, overhead and missing-evidence cases.
- Phase D: only after successful negative-fixture and full-gate validation, consider making it the default for new research tasks.
- Legacy tasks remain readable; no retroactive rejection or mutation of immutable TaskVersions.

The receipt validator must not be used as the scientific phase switch. The current rollout phase is still a main-controlled policy decision. A future machine-enforced phase gate needs its own canonical, versioned permission source and fail-closed authorization path; a prose phase label or receipt is not that authority.

## 5. Required negative fixtures

At minimum, tests must reject:
- missing receipt on a task whose pinned validator profile requires it;
- duplicate receipt artifacts;
- task version/hash or base-commit mismatch;
- missing one of the three surfaces;
- `not_checked` in a completed receipt;
- `checked_no_match` with no query/scope evidence;
- unavailable source falsely labelled `checked_no_match`;
- full-text access claim without full-text snapshot/locator;
- unknown status or unknown schema fields;
- future or reversed timestamps;
- message ID not found, wrong recipient, or wrong task/thread;
- reference hash mismatch or artifact path outside the submission manifest.

Positive fixtures must cover all five surface statuses, a valid empty-handoff reason, and a valid multi-message handoff. Tests must also prove that legacy submissions without the new profile remain valid.

## 6. Implementation sequence

1. Add `lab/schemas/v1/research-cycle-receipt.schema.json` (or a separately versioned schema directory if the repository's schema policy requires it).
2. Add a pure receipt validator with no writes, network, or side effects.
3. Register a new immutable validator profile; do not silently modify existing profile versions.
4. Add trusted profile dispatch and bundle-artifact lookup at the existing validation boundary.
5. Add positive and negative fixtures, including legacy compatibility.
6. Add a small CLI/reporting path for workers to inspect receipt errors before submit; do not create a second queue or receipt database.
7. Pin the profile on new tasks only after independent review and full CI.

The first implementation should validate receipts supplied by workers. Automatic receipt generation may follow later, but must derive facts from actual context/source/message records rather than fill fields with optimistic defaults.

## 7. Cost and operational constraints

- Receipt validation should be local and deterministic; target sub-second runtime for ordinary receipts.
- No network calls in the validator.
- Bound evidence and handoff counts; reject oversized payloads with explicit limits rather than truncating silently.
- Reuse current artifact SHA-256, TaskVersion pins, Control Plane messages and validator registry.
- Keep the receipt immutable with the submission bundle. Corrections require a new submission attempt, not in-place mutation.

## 8. Acceptance criteria

This design is ready for implementation when:
- schema and profile versioning are explicit;
- task/submission identity is bound to trusted records;
- three-surface statuses cannot collapse unavailable into no-match;
- the validator has meaningful negative fixtures and passes legacy compatibility tests;
- no new queue, DB, rights principal, status-promotion path or network capability is introduced;
- full repository gate is green.

**Non-goal:** this design does not perform literature research, theorem discovery, KG enrichment, experimental analysis or experiment execution. It formalizes only the evidence contract for a future cross-surface work cycle.
