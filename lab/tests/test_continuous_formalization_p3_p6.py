from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from lab.cf_common import CFError, sha256_bytes, canonical_json, write_immutable
from lab.lean_formula_index import build_index, mask_lean_comments_and_strings, parse_lean_declarations, apply_lean_export
from lab.formula_context_builder import build_context
from lab.formula_literature_queries import build_plan
from lab.math_backlog import build_backlog, default_backlog_path


class GitFixture:
    def __init__(self, root: Path):
        self.root = root
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        subprocess.run(["git", "-C", str(root), "config", "user.email", "test@example.invalid"], check=True)
        subprocess.run(["git", "-C", str(root), "config", "user.name", "Test"], check=True)

    def write(self, path: str, content: str):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def commit(self):
        subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(self.root), "commit", "-qm", "fixture"], check=True)
        return subprocess.check_output(["git", "-C", str(self.root), "rev-parse", "HEAD"], text=True).strip()


class P3Tests(unittest.TestCase):
    def test_nested_comments_and_strings_are_not_declarations(self):
        source = 'theorem real : True := by trivial\n/- /- theorem fake : False := by sorry -/ -/\n#eval "theorem hidden : False"\n'
        masked = mask_lean_comments_and_strings(source)
        self.assertEqual(source.count("\n"), masked.count("\n"))
        declarations, _ = parse_lean_declarations("laws/Medium/Test.lean", source.encode())
        self.assertEqual([x["full_name"] for x in declarations], ["real"])

    def test_pinned_index_preserves_real_kg_shape_and_explicit_links(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            f = GitFixture(repo)
            f.write("laws/Medium/Foo.lean", "namespace Medium\ntheorem feed_law (x : Nat) : x = x := by rfl\nend Medium\n")
            f.write("laws/Legacy/Bar.lean", "theorem legacy : True := by trivial\n")
            f.write("laws/lean-toolchain", "leanprover/lean4:v4.36.0-rc2\n")
            f.write("laws/lake-manifest.json", '{"packages": []}')
            node = {"id":"F-001","kind":"formula","text":"Hazard","epistemic":"established","math":{"latex":"H(T)=integral mu(t) dt","structure":{"type":"string","value":""},"units":{"H":"1","T":"s"},"checked":{"kind":"run","ref":"R-1"}},"relations":[]}
            f.write("kg/nodes.jsonl", json.dumps(node)+"\n")
            f.write("lab/lean-formula-links.json", json.dumps({"schema":"lean-formula-links/v1","links":[{"formula_id":"F-001","declaration":"Medium.feed_law","relation":"formalizes","assumptions":[],"review_status":"steward_reviewed"}]}))
            commit = f.commit()
            index = build_index(repo, commit, "lab/lean-formula-links.json")
            self.assertEqual(index["trust_status"], "static_inventory_unverified")
            self.assertEqual(index["formulas"][0]["latex"], node["math"]["latex"])
            self.assertIsNone(index["formulas"][0]["statement"])
            self.assertEqual(index["links"][0]["review_status"], "steward_reviewed")
            theorem = next(x for x in index["declarations"] if x["full_name"] == "Medium.feed_law")
            self.assertIsNone(theorem["lean_statement_sha256"])
            self.assertIsNone(theorem["axioms"])
            self.assertEqual(theorem["build_verdict"], "not_run")

    def test_private_source_names_cannot_be_linked(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            f = GitFixture(repo)
            f.write("laws/Medium/Foo.lean", "namespace Medium\nprivate theorem hidden : True := by trivial\nend Medium\n")
            f.write("laws/Legacy/Bar.lean", "theorem legacy : True := by trivial\n")
            f.write("laws/lean-toolchain", "leanprover/lean4:v4.36.0-rc2\n")
            f.write("laws/lake-manifest.json", '{"packages": []}')
            f.write("kg/nodes.jsonl", '{"id":"F-1","kind":"formula","math":{"statement":"True"}}\n')
            f.write("lab/lean-formula-links.json", json.dumps({"schema":"lean-formula-links/v1","links":[{"formula_id":"F-1","declaration":"Medium.hidden","relation":"formalizes"}]}))
            commit = f.commit()
            with self.assertRaises(CFError):
                build_index(repo, commit, "lab/lean-formula-links.json")

    def test_pretty_print_hash_is_never_promoted_to_kernel_statement_hash(self):
        index = {"schema":"lean-formula-index/v1","base_commit":"1"*40,"declarations":[{"full_name":"A.t","lean_statement_sha256":None,"axioms":None,"declaration_dependencies":None,"build_verdict":"not_run","semantic_status":"static_source_only"}],"limitations":[],"trust_status":"static_inventory_unverified","toolchain":{"lean":"leanprover/lean4:v4.36.0-rc2","lake_manifest_sha256":"b"*64}}
        export = {"schema":"lean-index-export/v1","base_commit":"1"*40,"index_sha256":sha256_bytes(canonical_json(index)),"toolchain":"leanprover/lean4:v4.36.0-rc2","lake_manifest_sha256":"b"*64,"reports":[{"declaration":"A.t","lean_type_report_sha256":"a"*64,"axioms":["propext"],"lean_type_report":"A.t : True"}],"build_verdict":"not_run","execution_status":"local_untrusted_not_validator"}
        result = apply_lean_export(index, export, canonical_json(export))
        self.assertIsNone(result["declarations"][0]["lean_statement_sha256"])
        self.assertEqual(result["trust_status"], "local_lean_metadata_untrusted")


class P4P5P6Tests(unittest.TestCase):
    def setUp(self):
        self.commit = "1"*40
        self.index = {"schema":"lean-formula-index/v1","base_commit":self.commit,
            "formulas":[{"formula_id":"F-1","statement":"y = a*x","math_symbols":{"a":{},"x":{},"y":{}}}],
            "links":[{"formula_id":"F-1","declaration":"Medium.linear","relation":"formalizes","review_status":"steward_reviewed"}]}
        self.input = {"schema":"formula-context-input/v1","design_id":"EXP-1","created_at":"2026-11-30T10:00:00Z","base_commit":self.commit,
            "question":"Does rate scale with resource?","selection":"used","reason":"Exact graph statement is available.","target_system":"cell model",
            "arms":[{"id":"low","condition":"x=1","role":"test"},{"id":"high","condition":"x=2","role":"test"}],
            "controls":{"fires":"positive","silent":"no resource","specific":"mechanism disabled"},
            "formulas":[{"formula_id":"F-1","disposition":"used","knowledge_status":"hypothesis","formal_status":"not_started","empirical_status":"not_evaluated",
                "units":["dimensionless"],"parameter_ranges":["a in [0.1,0.9]"],"preconditions":["a constant during run"],
                "variables":[{"symbol":"x","definition":"available resource","unit":"dimensionless"}],"lean_declarations":["Medium.linear"],
                "predictions":[{"arm_id":"low","metric":"rate","value":0.2,"unit":"dimensionless","uncertainty":0.01,"prediction":"0.2","falsifier":"not 0.2"},{"arm_id":"high","metric":"rate","value":0.4,"unit":"dimensionless","uncertainty":0.01,"prediction":"0.4","falsifier":"not 0.4"}]}],
            "falsifier":{"metric":"rate","criterion":"slope differs","threshold":0.05,"unit":"dimensionless","decision_rule":"reject outside interval","pre_registered":True},
            "sensitivity":[{"parameter":"a","low":"0.1","high":"0.9","metric":"rate","unit":"dimensionless","low_prediction":0.1,"high_prediction":0.9,"method":"endpoint grid"}],
            "prior_experiments":[],"contradictions":[],"gaps":[]}

    def test_formula_context_freezes_independent_statuses_and_arm_predictions(self):
        ctx = build_context(self.input, self.index, "a"*64)
        self.assertEqual(ctx["formulas"][0]["formal_status"], "not_started")
        self.assertEqual(ctx["formulas"][0]["empirical_status"], "not_evaluated")
        self.assertEqual(len(ctx["formulas"][0]["predictions"]), 2)
        self.assertEqual(ctx["snapshot_sha256"], build_context(self.input, self.index, "a"*64)["snapshot_sha256"])

    def test_formula_context_rejects_incomplete_units_and_non_discriminating_pair(self):
        bad = json.loads(json.dumps(self.input))
        bad["formulas"][0]["units"] = []
        with self.assertRaises(CFError):
            build_context(bad, self.index, "a"*64)
        idx = json.loads(json.dumps(self.index))
        idx["formulas"].append({"formula_id":"F-2","statement":"y = a+x"})
        idx["links"].append({"formula_id":"F-2","declaration":"Medium.other","relation":"formalizes","review_status":"steward_reviewed"})
        doc = json.loads(json.dumps(self.input))
        second = json.loads(json.dumps(doc["formulas"][0]))
        second["formula_id"] = "F-2"; second["lean_declarations"] = ["Medium.other"]
        second["predictions"] = [dict(p, value=p["value"]+0.001) for p in second["predictions"]]
        doc["formulas"].append(second); doc["distinguishability"] = {"metric":"rate","unit":"dimensionless","minimum_abs_difference":0.1}
        with self.assertRaisesRegex(CFError, "non_discriminating_design"):
            build_context(doc, idx, "a"*64)

    def test_none_applicable_is_explicit_and_query_generation_does_not_invent_sources(self):
        doc = json.loads(json.dumps(self.input)); doc["selection"]="none_applicable"; doc["formulas"]=[]
        doc.pop("falsifier", None); doc["sensitivity"]=[]
        ctx = build_context(doc, self.index, "a"*64)
        plan = build_plan({"schema":"formula-context/v1","question":"What controls repair?","target_system":"organism","formulas":[],"contradictions":[],"gaps":["no exact repair formula"]}, "b"*64)
        self.assertEqual(ctx["formulas"], [])
        self.assertTrue(any(q["purpose"]=="research-question-gap" for q in plan["queries"]))
        self.assertTrue(all(q["primary_study_only_for_support"] for q in plan["queries"]))

    def test_backlog_raises_missing_formula_statement_and_gap_without_claiming_proof(self):
        index = {"schema":"lean-formula-index/v1","base_commit":self.commit,
            "formulas":[{"formula_id":"F-1","statement":None,"latex":"H(T)=integral mu(t) dt","math_units":{"H":"1"},"math_symbols":{}}],
            "graph_nodes":[{"id":"GAP-1","kind":"gap","status":"open","formal_statement":None,"relations":[],"gap_context":{"required_test":"two disjoint cycles"}}],
            "links":[],"declarations":[]}
        backlog = build_backlog(index, [])
        formula = next(x for x in backlog["ranked_candidates"] if x["kind"]=="formula_statement_completion")
        gap = next(x for x in backlog["ranked_candidates"] if x["kind"]=="open_gap_bridge_review")
        self.assertIn("not a parsed AST", formula["blockers"][0])
        self.assertIn("not a formal theorem statement", gap["rationale"])
        self.assertEqual(backlog["queue_effects"], "none")
        self.assertTrue(all(x["task_published"] is False for x in backlog["ranked_candidates"]))


    def test_formula_context_requires_an_explicit_parameter_range_or_not_applicable_note(self):
        bad = json.loads(json.dumps(self.input))
        bad["formulas"][0]["parameter_ranges"] = []
        with self.assertRaisesRegex(CFError, "parameter_ranges"):
            build_context(bad, self.index, "a"*64)

    def test_literature_plan_uses_formula_level_parameter_ranges(self):
        context = build_context(self.input, self.index, "a"*64)
        plan = build_plan(context, "b"*64)
        range_queries = [
            item for item in plan["queries"]
            if item["purpose"] == "parameter-range-and-operational-definition"
        ]
        self.assertTrue(range_queries)
        self.assertTrue(any('"a in [0.1,0.9]"' in item["query"] for item in range_queries))

    def test_unreviewed_lean_link_is_a_backlog_item_not_an_accepted_link(self):
        index = json.loads(json.dumps(self.index))
        index["links"][0]["review_status"] = "unreviewed"
        backlog = build_backlog(index, [])
        pending = next(
            item for item in backlog["ranked_candidates"]
            if item["kind"] == "pending_lean_link_review"
        )
        self.assertEqual(pending["source_refs"], ["F-1", "Medium.linear"])
        self.assertTrue(pending["requires_main_scientific_review"])
        self.assertFalse(pending["task_published"])

    def test_closed_and_formalized_opportunities_do_not_reenter_backlog(self):
        for status in ("closed", "formalized"):
            opportunity = {
                "schema": "formula-opportunity/v1",
                "id": f"FO-terminal-{status}",
                "opportunity_status": status,
                "links": {"kg_node_ids": ["GAP-1"]},
                "missing_items": [],
            }
            backlog = build_backlog(self.index, [opportunity])
            self.assertFalse(any(
                item["kind"] in {"integrated_formula_opportunity", "data_completion_for_formula_opportunity"}
                for item in backlog["ranked_candidates"]
            ), status)

    def test_default_backlog_path_is_bound_to_exact_snapshot_hash(self):
        first = default_backlog_path(Path("repo"), self.commit, "a"*64)
        replay = default_backlog_path(Path("repo"), self.commit, "a"*64)
        changed = default_backlog_path(Path("repo"), self.commit, "b"*64)
        self.assertEqual(first, replay)
        self.assertNotEqual(first, changed)
        self.assertIn("backlog-" + self.commit[:12] + "-aaaaaaaaaaaa.json", str(first))


class ImmutableArtifactTests(unittest.TestCase):
    def test_immutable_write_is_replay_safe_and_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); target=root/"state"/"artifact.json"; payload=b'{"ok":true}\n'
            digest=write_immutable(target,payload,root)
            self.assertEqual(write_immutable(target,payload,root),digest)
            with self.assertRaisesRegex(CFError,"conflict"):
                write_immutable(target,b'{"ok":false}\n',root)
            outside=root/"outside"; outside.write_bytes(payload)
            link=root/"state"/"link"; link.symlink_to(outside)
            with self.assertRaises(CFError):
                write_immutable(link,payload,root)


if __name__ == "__main__":
    unittest.main()
