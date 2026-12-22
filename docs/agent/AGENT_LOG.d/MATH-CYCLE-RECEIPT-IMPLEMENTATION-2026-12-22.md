# Research-cycle receipt runtime implementation — append-only commit receipts

Branch: `ext/MATH-CYCLE-RECEIPT-IMPLEMENTATION-002`
Base: `e61f85683ae0d058f78ffceaf9fe4a16d5319ef6` (current mathematical-contour infrastructure branch).

This entry records the implementation commits after the base. It does not claim that the new validator is already enabled for any canonical task; rollout remains opt-in by exact pinned TaskVersion profile.

| Commit | Change |
|---|---|
| `8f9672f0608838c49fe5b14b13df39bb95fc6389` | Add onboarding guidance for the opt-in receipt contract. |
| `fe64d0e693de0f284c2f3aae7474e696ab03facc` | Add implementation design and validation-boundary documentation. |
| `0174a6325019b473a44d4e7ce857b9ca3cd91e46` | Render the opt-in receipt contract in worker context. |
| `c5652fc21bdd6fcef4a53a5c637319d2c467451f` | Extend the research-cycle projection with exact pinned-profile metadata. |
| `89a814bd919ffb7ba9787da6232566de6a4132c2` | Add strict receipt/v1 JSON Schema. |
| `985aae3ea43451a41237b8e108534457e05262ab` | Add worker-context receipt identity and terminal-rendering tests. |
| `0321f2cbb687366f4589d3807edaf4a4e8c588c9` | Add opt-in versus legacy research-cycle tests. |
| `be5a4d31dee5c1f2bfac40c41dd76c1a96044f2b` | Add receipt schema, integrity, handoff and temporary Git/SQLite integration tests. |
| `f506576246f1c34dbd1ec5bed10c966090af0d2f` | Add code-department opt-in cycle profile. |
| `cc0cbd35f29f8a459c88c219fa8565d91c04a48b` | Add experiments-department opt-in cycle profile. |
| `7eeb36b95a348cb43cf8d1494c1695f34c072288` | Add formulas-department opt-in cycle profile. |
| `1a9ab7b93cb5efdb80b1d553af6a1d23e52614f7` | Add knowledge-department opt-in cycle profile. |
| `96f8cad2259cc628fd090b53bcb11322d92d2e33` | Add deterministic fail-closed trusted receipt validator. |
| `dfffc8cec59805e4e07e02f5344c14c6502ffb6d` | Connect conditional receipt validation to main submission validation. |
| `bb6e3f16626db88863d066222e4916d722e86c79` | Declare JSON Schema validation as an explicit runtime dependency. |

## Guardrails retained

- Legacy profiles and previously published TaskVersions are not changed.
- No default profile is switched to the new opt-in profile.
- Receipt validation does not promote scientific status or replace independent review.
- Existing bundle, scope, decision and integration checks remain authoritative.
- No network calls, new database, queue, role, or permission are introduced.
