from __future__ import annotations

import subprocess
import unittest

from lab.math_graph_scout import (
    EXPECTED_DOI,
    EXPECTED_QUOTE,
    ROOT,
    build_report,
    main,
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
    def test_current_checkout_pinned_dry_run(self):
        head = subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
        ).strip()
        self.assertEqual(main(["--commit", head, "--dry-run"]), 0)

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

        bad_tree = formula("F-BAD")
        bad_tree["math"]["structure"] = {"op": "mul", "args": [{"symbol": "undeclared"}]}
        bad_status = formula_readiness(bad_tree)
        self.assertFalse(bad_status["ready_for_semantic_composition"])
        self.assertIn("typed math.structure AST with declared symbol leaves", bad_status["missing"])

        unknown_operator = formula("F-UNKNOWN-OP")
        unknown_operator["math"]["structure"] = {"op": "invented_operator", "args": [{"symbol": "a"}]}
        self.assertFalse(formula_readiness(unknown_operator)["ready_for_semantic_composition"])

        wrong_arity = formula("F-WRONG-ARITY")
        wrong_arity["math"]["structure"] = {"op": "div", "args": [{"symbol": "a"}]}
        self.assertFalse(formula_readiness(wrong_arity)["ready_for_semantic_composition"])

        nonfinite_constant = formula("F-NAN")
        nonfinite_constant["math"]["structure"] = {"op": "mul", "args": [{"symbol": "a"}, {"value": float("nan")}]}
        self.assertFalse(formula_readiness(nonfinite_constant)["ready_for_semantic_composition"])

        unit_conflict = formula("F-UNIT-CONFLICT")
        unit_conflict["math"]["units"]["x"] = "s"
        unit_status = formula_readiness(unit_conflict)
        self.assertFalse(unit_status["ready_for_semantic_composition"])
        self.assertIn("math.units disagrees with symbol unit definitions: x", unit_status["missing"])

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
            "DynamicOrg ⇏ RAF in 14 603 cases; "
            "2 357 substantive cases; 350 zero-enabled boundaries; raf_source."
        )
        kg_raw = b"fixture kg snapshot"
        source_texts = {
            "docs/MATH-PILOT-02-CLOSURE-SEPARATION.md": pilot_text + " 2 357; 350; raf_source",
            "docs/FINDING-2030.md": "10.1088/1367-2630/aa9fcd Theorem 2 papers/hordijk18-raf-cot.pdf fragment_read section §2.2 and §3",
            "checks/closed_raf_organization.py": "def closed_raf_cp def expand_to_rn org.raf_source flux_organization",
            "docs/FINDING-2032.md": "Theorem 2(ii) in RN",
            "docs/FINDING-2033.md": "S·v ≥ 0 flow flux",
            "docs/FINDING-2034.md": "spontaneous_nonfood Theorem 2(ii)",
            "docs/FINDING-2035.md": "RN из R' rprime_bad = 0 (800 сетей)",
        }
        source_raw = {name: text.encode("utf-8") for name, text in source_texts.items()}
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
            source_raw,
        )
        self.assertEqual(report["schema"], "math-graph-scout-report/v1")
        self.assertEqual(report["formula_inventory"]["exact_machine_ready"], 0)
        self.assertEqual(report["formula_inventory"]["data_pending"], 1)
        self.assertEqual(len(report["compositions"]), 1)
        self.assertEqual(report["compositions"][0]["status"], "bounded_computational_result_with_unresolved_projection")
        self.assertEqual(report["compositions"][0]["new_internal_result"]["dynamic_org_without_raf_cases"], 14603)
        self.assertIn("not a theorem about the project's DynamicOrg step operator", report["compositions"][0]["what_is_not_derived"][0])
        self.assertEqual(report["compositions"][0]["prior_theorem_check"]["status"], "computationally_checked_on_declared_small_samples_not_a_Lean_proof")
        card = report["external_evidence_cards"][0]
        self.assertEqual(card["source"]["doi"], EXPECTED_DOI)
        self.assertEqual(card["source"]["quoted_fragment"], EXPECTED_QUOTE)
        self.assertLessEqual(card["source"]["quote_word_count"], 25)
        self.assertEqual(card["result"]["units"], "not_applicable: logical/theoretical result")
        self.assertTrue(card["not_a_claim_update"])
        self.assertEqual(card["source"]["project_registry_epistemic"], "hypothesis")
        self.assertEqual(card["source"]["project_registry_provenance"], "extracted")
        self.assertEqual(card["source"]["prior_project_reading_record"]["finding"], "FINDING-2030")
        self.assertFalse(card["source"]["prior_project_reading_record"]["full_article_reviewed"])


if __name__ == "__main__":
    unittest.main()
