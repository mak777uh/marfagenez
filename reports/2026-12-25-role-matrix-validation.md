# Role matrix and validation-gap sweep (2026-12-25)

The current DSH session acted as Main, Mathematician, Literature and Lab across positive, negative and authorization scenarios on disposable SQLite DBs. No main DB data was changed. All disposable DBs, temp workspaces, invites and helper scripts were removed after the run.

## What was found by adversarial probes

Accepted-but-invalid inputs before the fixes:

- `experiment add` accepted a nonexistent `--requester`;
- `resource add` accepted an arbitrary `--availability` value (silently treated as available);
- `experiment optimize` accepted an arbitrary `--kind` such as `nonsense`;
- `experiment plan` accepted empty `--engine` / `--rationale`; `experiment optimize` accepted empty `--description`;
- `experiment finish --outputs` accepted non-JSON text into `outputs_json`;
- empty `--label` for a V1 math concept, empty V1 assertion/revised statement, empty V0 canonical text, empty literature/V1 Sci work titles;
- `sci passage add` accepted empty quote text and an empty `{}` locator;
- empty work titles were accepted by `work add`.

## Fixes

- Added shared `RequireNonEmptyText` and `EnsureNonEmptyJsonContainer` helpers (GraphV1 partial class) and used them in the affected math/Sci commands.
- Lab commands now validate: requester cabinet existence; resource availability (`available|unavailable`); non-empty model; experiment title; plan engine/rationale; optimization kind from the contract enum (`algorithm|parameters|batch|parallelism|resource|cache|other`), description and status; `experiment finish --outputs` must be valid JSON.
- `work add`, `lit work add`, `sci work add` reject empty titles; `sci passage add` requires a non-empty quote and a non-empty JSON object/array locator.
- `math add`, V1 concept label, V1 assertion/revise statement now reject empty text.

## Tests

- Workbench regression suite: **236 checks PASS** (16 new validation checks added; was 220 before this round).
- New [smoke-role-matrix.ps1](../scripts/smoke-role-matrix.ps1): **37 checks PASS** with real `--cabinet` actors, including negative cross-role attempts (lab cannot create math concepts, math cannot create literature works, literature cannot add resources, lab cannot claim math work, math cannot accept work, repeated accept/finish rejected) and positive role flows ending in Main acceptance and event verification.
- Full `run.ps1 verify`: **exit 0** — 289 Workbench + 60 role scenario + 85 stress = **393 PASS**; 238 broker + 15 MCP gateway + 111 ACP assertions PASS.

## Cleanup

Removed: `C:\MarfagenezData\role-sim-20261225`, `C:\MarfagenezData\native-dsh-poc-20261225`, the edge-case temp DB, temp `workspaces`/`invites` created by the edge DB, and all temporary helper scripts. The main DB remained `health: ok`, schema v18, `open_goals: []`.








