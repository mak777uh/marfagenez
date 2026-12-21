from __future__ import annotations

import unittest

from lab.math_graph_scout import (
    EXPECTED_DOI,
    EXPECTED_QUOTE,
    build_report,
    discover_formula_pairs,
    formula_readiness,
    selftest,
)


def formula(fid: str, unit_x: str = "g"):
    return {
        "id": fid,
        "kind": "formula",
        "math": {
            "statement": "y = a*x",
            "structure": {"op": "mul", "args": [{"symbol": "a"}, {"symbol": "x"}]},
            "symbols": {
                "a": {"definition": "rate coefficient", "unit": "1/s"},
                "x": {"definition": "resource amount", "unit": unit_x},
                "y": {"definition": "rate", "unit": "g/s"},
            },
            "units": {"a": "1/s", "x": unit_x, "y": "g/s"},
            "assumptions": [],
        },
        "relations": [],
    }


class MathGraphScoutTests(unittest.TestCase):
    def test_selftest(self):
        self.assertEqual(selftest(), 0)

    def test_latex_only_formula_is_not_machine_ready(self):
        node = {
            "id": "F-OLD", "kind": "formula",
            "math": {"latex": "H(T)=integral mu(t) dt", "structure": "", "units": {}},
        }
        status = formula_readiness(node)
        self.assertFalse(status["ready_for_semantic_composition"])
        self.assertIn("math.statement", status["missing"])
        self.assertIn("typed math.symbols", status["missing"])

    def test_only_explicit_typed_and_dimension_matched_edges_are_candidates(self):
        left = formula("F-1")
        right = formula("F-2")
        left["relations"] = [{"type": "derived_from", "target": "F-2"}]
        candidates = discover_formula_pairs([left, right])
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["status"], "candidate_requires_semantic_review")
        self.assertTrue(candidates[0]["not_a_derived_theorem"])

        incompatible = formula("F-3", unit_x="s")
        left["relations"] = [{"type": "derived_from", "target": "F-3"}]
        self.assertEqual(discover_formula_pairs([left, incompatible]), [])

    def test_crosswalk_card_keeps_external_theorem_and_local_finite_result_separate(self):
        literature = {
            "id": "L-113",
            "kind": "claim",
            "text": "Hordijk, Steel & Dittrich 2018 — closed RAFs are chemical organizations",
            "epistemic": "hypothesis",
            "provenance": "extracted",
            "data": {
                "level_kind": "fragment_read",
                "artifact_sha256": "a" * 64,
                "locator": {"doi": EXPECTED_DOI},
            },
        }
        pilot_text = (
            "22 002 networks, 176 016 carrier cases; "
            "DynamicOrg ⇏ RAF in 14 603 cases. "
        )
        pilot_raw = pilot_text.encode("utf-8")
        kg_raw = b"fixture kg snapshot"
        incomplete = {
            "id": "F-INCOMPLETE",
            "kind": "formula",
            "math": {"latex": "H(T)=integral mu(t) dt", "structure": "", "units": {}},
        }
        report = build_report(
            "1" * 40,
            [literature, incomplete],
            pilot_text,
            kg_raw,
            pilot_raw,
        )
        self.assertEqual(report["schema"], "math-graph-scout-report/v1")
        self.assertEqual(report["formula_inventory"]["exact_machine_ready"], 0)
        self.assertEqual(report["formula_inventory"]["data_pending"], 1)
        self.assertEqual(len(report["compositions"]), 1)
        self.assertEqual(report["compositions"][0]["status"], "candidate")
        self.assertEqual(report["compositions"][0]["reported_nonconverse_cases"], 14603)
        self.assertIn("not a proof that", report["compositions"][0]["synthesis"])
        card = report["external_evidence_cards"][0]
        self.assertEqual(card["source"]["doi"], EXPECTED_DOI)
        self.assertEqual(card["source"]["quoted_fragment"], EXPECTED_QUOTE)
        self.assertLessEqual(card["source"]["quote_word_count"], 25)
        self.assertEqual(card["result"]["units"], "not_applicable: logical/theoretical result")
        self.assertTrue(card["not_a_claim_update"])
        self.assertEqual(card["source"]["project_registry_epistemic"], "hypothesis")
        self.assertEqual(card["source"]["project_registry_provenance"], "extracted")


if __name__ == "__main__":
    unittest.main()
