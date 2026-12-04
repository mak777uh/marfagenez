"""The governed networks of EXP-2026-4121, written down before any calculation.

Three networks come from the task statement (EXP-2026-4121 axes.network):

  scc_counterexample  the network of docs/PROBLEMS.md P-108 and
                      docs/audit/2026-12-04-CLOSURE-TOPOLOGY-REVIEW.md §2.1
  bow_tie             a closed core with two wings that hang off it
  organ_rs_extracted  read out of core/src/organ.rs by a command, not drawn

A fourth, supplementary arm (bow_tie_unfed) exists only to exercise the
deletion operator on the same shape: the same core, the wings not fed by it.

Nothing here is computed: the numbers below are the input, the verdicts are in
predictions_cwlin.json and are frozen by sha256 before the run.
"""

from fractions import Fraction

from cwlin import Network


def network_scc_counterexample():
    """r1: A -> 1/2 B, r2: B -> 1/2 C, r3: C -> 1/2 A (P-108, audit §2.1)."""
    return Network(
        "scc_counterexample",
        ["A", "B", "C"],
        [
            ("r1", {"A": Fraction(-1), "B": Fraction(1, 2)}),
            ("r2", {"B": Fraction(-1), "C": Fraction(1, 2)}),
            ("r3", {"C": Fraction(-1), "A": Fraction(1, 2)}),
        ],
        source="docs/PROBLEMS.md P-108; docs/audit/2026-12-04-CLOSURE-TOPOLOGY-REVIEW.md §2.1",
    )


def network_bow_tie():
    """A closed core C1/C2, a lossy wing W1/W2, a drain D, wings fed by the core.

    b1: C1 -> C1 + C2      core: C1 catalyses C2
    b2: C2 -> C2 + C1      core: C2 catalyses C1
    b3: C1 -> C1 + W1      core feeds the wing
    b4: C2 -> C2 + W2      core feeds the wing
    b5: W1 -> 1/2 W2       lossy wing conversion
    b6: W2 -> 1/2 W1       lossy wing conversion
    b7: C2 -> C2 + D       core feeds the drain
    b8: D  -> 0            drain
    """
    f = Fraction
    return Network(
        "bow_tie",
        ["C1", "C2", "W1", "W2", "D"],
        [
            ("b1", {"C2": f(1)}),
            ("b2", {"C1": f(1)}),
            ("b3", {"W1": f(1)}),
            ("b4", {"W2": f(1)}),
            ("b5", {"W1": f(-1), "W2": f(1, 2)}),
            ("b6", {"W2": f(-1), "W1": f(1, 2)}),
            ("b7", {"D": f(1)}),
            ("b8", {"D": f(-1)}),
        ],
        source="constructed for EXP-2026-4121; core + lossy wing + drain",
    )


def network_bow_tie_unfed():
    """Same core, the wings are not fed: b3 and b4 of the bow tie are dropped."""
    f = Fraction
    return Network(
        "bow_tie_unfed",
        ["C1", "C2", "W1", "W2", "D"],
        [
            ("b1", {"C2": f(1)}),
            ("b2", {"C1": f(1)}),
            ("b5", {"W1": f(-1), "W2": f(1, 2)}),
            ("b6", {"W2": f(-1), "W1": f(1, 2)}),
            ("b7", {"D": f(1)}),
            ("b8", {"D": f(-1)}),
        ],
        source="bow_tie without the two feeding reactions b3, b4",
    )
