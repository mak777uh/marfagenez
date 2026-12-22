# Research-cycle receipt/v1 — runtime implementation

**Status:** implemented as an opt-in submission validator. It is not enabled globally and does not rewrite existing TaskVersions.

## Why this exists

The existing research cycle already presents three evidence surfaces — literature, formal/mathematical, and empirical/experimental — and three work stages — before, during, and after. Previously this contract was only a context instruction and a due-audit expectation. A worker could submit without a machine-readable record showing which surfaces were checked, which were unavailable, and which cross-role findings were handed to main.

This implementation closes that gap without adding a queue, database, network call, or new permission system.

## Rollout and compatibility

Four versioned profiles are available:

| Department | Opt-in validator profile |
|---|---|
| experiments | `experiments-cycle-v1@1.0.0` |
| formulas | `formulas-cycle-v1@1.0.0` |
| knowledge | `knowledge-cycle-v1@1.0.0` |
| code | `code-cycle-v1@1.0.0` |

A receipt is mandatory only when the immutable TaskVersion pins the matching department profile. The main coordinator selects that profile when publishing a **new** TaskVersion. No existing task is rewritten, no legacy profile is changed, and no global default is switched on by this implementation.

The worker context compiler reads the pinned validator list and renders the receipt requirement, selected profile, exact task identity/hash, Control Plane-recorded agent_id (identity binding, not cryptographic authentication), department, base commit and schema path in the ordinary text entry. Without the matching opt-in profile, the text explicitly says that the receipt is not mandatory and the previous submission contract remains in force.

## Artifact contract

The bundle contains exactly one JSON artifact at the fixed path:

```text
research-cycle/receipt.json
```

This exact path must be present in the immutable TaskVersion `write_scope`. Task publication rejects a cycle profile without that scope entry, and the worker context compiler independently refuses entry for imported/legacy TaskVersions that do not reserve it. The receipt is therefore not a hidden extra write outside the task's authorization.

Its schema is `lab/schemas/v1/research-cycle-receipt.schema.json`, with identifier `research-cycle-receipt/v1`. The top-level identity is bound to the trusted submission and immutable TaskVersion:

- `task_id`, `task_version`, `task_version_sha256`;
- `agent_id`, `department`, `base_commit`;
- cycle start/completion timestamps;
- ordered `before`, `during`, `after` stage records;
- exactly the `literature`, `formal`, `empirical` evidence surfaces;
- real Control Plane handoffs, or a reason why none were needed;
- explicit limitations.

Each evidence item is attached to a submission artifact path and SHA-256. A `checked_no_match` claim requires a bounded query record **and** a separately attached source/index snapshot with its own path and hash. Full-text, dataset and repository snapshot claims require a locator and the corresponding immutable artifact. The validator reads the exact uploaded content-addressed blobs from the trusted ArtifactStore, verifies the Control Plane artifact metadata and uploader ownership, rejects symlink/hard-link blobs, and compares hashes and sizes with both the receipt and submission manifest. Checkout files at matching paths are never used as evidence bytes.

## Surface statuses

| Status | Meaning and required evidence |
|---|---|
| `checked_relevant` | At least one concrete source, dataset or artifact is attached. |
| `checked_no_match` | A bounded query record and its pinned snapshot are attached. This is not a claim of exhaustive absence. |
| `unavailable` | The surface could not be inspected; a reason is required. It must not be relabelled as no-match. |
| `not_applicable` | The surface does not apply to this task; a reason is required. |
| `not_checked` | Permitted only for an incomplete draft; rejected in a completed receipt. |

Every stage has a timezone-aware timestamp and at least one action. They must be ordered:

```text
cycle_started_at <= before <= during <= after <= cycle_completed_at <= submission.submitted_at
```

A handoff names the real message ID, thread and purpose. The Control Plane record must show that it was sent by the submitting agent, addressed to `main` or `all`, bound through `ref=task_id`, and created inside the recorded cycle. If there are no handoffs, `none_reason` is mandatory.

## Validation path

The trusted main submission validator selects the profile already pinned in TaskVersion. For a cycle profile it:

1. verifies profile identity and that the profile registers `research_cycle_receipt`;
2. reloads the immutable TaskVersion and recomputes its canonical SHA-256;
3. verifies task, department, version, submission hash and base commit agreement;
4. requires exactly one receipt artifact at the pre-authorized path, checks its media type, size and uploaded blob bytes;
5. validates the strict JSON Schema, rejecting unknown fields and duplicate JSON keys;
6. resolves evidence paths against the submission manifest and trusted artifact metadata, checks actual uploaded blob bytes and snapshot hashes, and rejects symlinks/hard links;
7. resolves every handoff against the existing Control Plane messages table and validates sender, recipient, task, thread and time.

The validator is deterministic and local; it does not search the web, mutate the Control Plane, write the scientific graph, or create a second submission format. The existing bundle-integrity, write-scope, review, decision and integration gates remain authoritative.

## What a green receipt does not mean

A green receipt means only that the required process record is present, internally consistent, content-addressed and bound to the trusted task/submission/message records. It does **not** establish that a literature interpretation is correct, a theorem is valid, an experiment is sound, or a scientific claim is true. It cannot change a claim's epistemic status, accept a Lean link, approve a finding, or authorize integration. Those decisions remain in the existing independent review and main-integration path.

## Tests

`lab/tests/test_research_cycle_receipt.py` covers schema failures, missing surfaces, false no-match claims, missing/mismatched query snapshots, source access-level claims, task/hash binding, stage ordering, handoff validation, legacy-profile compatibility, and an isolated SQLite + ArtifactStore integration path including checkout decoys, corrupted uploaded blobs, duplicate JSON keys and symlinked blobs.

`lab/tests/test_research_cycle.py` verifies that the exact profile pin turns the requirement on and a legacy profile does not. `lab/tests/test_agent_environment.py` verifies that workers receive the receipt contract and exact identity pins in terminal text.
