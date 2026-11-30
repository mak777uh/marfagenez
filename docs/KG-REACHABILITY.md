# KG reachability audit

Conclusion nodes checked: 163.

| Graph measure | Count |
|---|---:|
| Nodes after rebuild | 1206 |
| Edges after rebuild | 915 |
| Isolated before (frozen baseline) | 511 |
| Isolated after rebuild | 114 |
| Baseline isolates still isolated | 110 |
| New isolates | 4 |
| Change vs baseline | -397 |

| Conclusion-path status | Nodes |
|---|---:|
| isolated | 13 |
| no-link | 133 |
| no-source | 11 |
| reachable | 6 |

New isolated graph-node IDs outside the frozen legacy list:

- `L-109`
- `L-110`
- `L-111`
- `L-112`

These four nodes currently have source/evidence references but no graph relations; they
therefore remain `no-link` conclusion rows rather than source-less `new-isolated` rows.
Do not turn their evidence references into support edges without an explicit reviewed
relation in the canonical literature/knowledge map.

A node is reachable only if a directed path reaches an experiment, its result-data
artifact, and then a code source/commit locator. Literature-only evidence does not
count as an experimental code path. Isolated is a baseline orphan; new-isolated is
a new conclusion node with no incident edge and no source. No-source and no-link
identify separate repair jobs. The audit never treats a mechanically linked artifact
as scientific support.

Reproduce after python3 kg/migrate.py and python3 kg/kg.py build:

    python3 tools/kg_reach.py --write
    python3 checks/kg_edges.py
    python3 -m unittest checks.test_kg_reach
