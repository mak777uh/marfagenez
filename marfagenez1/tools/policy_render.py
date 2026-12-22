#!/usr/bin/env python3
"""tools/policy_render.py - CODE-2026-0007 (optional). Write POLICY block from lab/policy/rights.json.

Inserts/updates  <!-- BEGIN POLICY --> ... <!-- END POLICY -->  in the given documents
(default: docs/CODER-OPERATIONS.md, docs/WORKER-INSTRUCTIONS.md, lab/workcells/coder/ROLE.md).
Only touches the marked block; rest of file unchanged. read rights.json (not canon).
usage: python3 tools/policy_render.py [DOC ...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BEGIN = "<!-- BEGIN POLICY -->"
END = "<!-- END POLICY -->"

DEFAULT_DOCS = ["docs/CODER-OPERATIONS.md", "docs/WORKER-INSTRUCTIONS.md", "lab/workcells/coder/ROLE.md"]


def render_policy(rights: dict, role: str = "coder") -> str:
    r = rights["roles"][role]
    g = r["git"]
    lines = [
        "",
        "# Координация и права (из lab/policy/rights.json, role=%s)" % role,
        "",
        "- agent_id=%s, instance_id=%s, department=%s" % (r.get("agent_id"), r.get("instance_id"), r.get("department")),
        "- git push: только ветки %s; **may_push_master=%s**; force=%s; amend=%s; rebase=%s; add -A=%s"
        % (", ".join("`%s`" % b for b in g.get("may_push_branches", [])),
           str(g.get("may_push_master", False)).lower(), str(g.get("may_force_push", False)).lower(),
           str(g.get("may_amend", False)).lower(), str(g.get("may_rebase", False)).lower(), str(g.get("may_add_all", False)).lower()),
        "- merge в master / PR: %s; в master не пушить" % (g.get("merge_master_by", "main"),),
        "- claim: required=%s, fallback=%s, one_task_at_a_time=true, no_claim_loop; claim делает main от agent_id"
        % (str(r["claim"].get("required", False)).lower(), r["claim"].get("fallback", "main_claims_on_behalf")),
        "- publish_tasks=%s (publish by %s); task channel: %s"
        % (str(r.get("publish_tasks", False)).lower(), r.get("publish_by", "main"), r.get("task_channel", "docs/CODER-QUEUE.md")),
        "- write_scope_roots: %s" % ", ".join("`%s`" % x for x in r.get("write_scope_roots", [])),
        "- forbidden_roots: %s" % ", ".join("`%s`" % x for x in r.get("forbidden_roots", [])),
        "",
    ]
    return "\n".join(lines)


def upsert_block(path: Path, block: str) -> None:
    text = path.read_text(encoding="utf-8")
    payload = BEGIN + block + END
    if BEGIN in text and END in text:
        pre = text.split(BEGIN)[0]
        post = text.split(END, 1)[1]
        path.write_text(pre + payload + post, encoding="utf-8")
    else:
        sep = "" if text.endswith("\n") else "\n"
        path.write_text(text + sep + "\n" + payload + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parent.parent
    rights = json.loads((root / "lab" / "policy" / "rights.json").read_text(encoding="utf-8"))
    block = render_policy(rights, "coder")
    docs = argv[1:] or DEFAULT_DOCS
    for d in docs:
        p = root / d
        upsert_block(p, block)
        print("rendered policy ->", d)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
