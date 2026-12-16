#!/usr/bin/env python3
"""P3: deterministic, explicitly non-trusted index of Lean declarations and KG formulas.

This indexer reads only blobs from a pinned Git commit. It does not run Lean or
claim theorem/type/axiom verification. A later trusted Lean exporter may fill
semantic fields; static source hashes are not normalized Lean statement hashes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

try:
    from .cf_common import (
        CFError, assert_full_git_sha, canonical_json, clean_text, load_json,
        pinned_blob, run_git, sha256_bytes, write_immutable,
    )
except ImportError:  # direct `python lab/lean_formula_index.py` invocation
    from cf_common import (
        CFError, assert_full_git_sha, canonical_json, clean_text, load_json,
        pinned_blob, run_git, sha256_bytes, write_immutable,
    )

# Словарь отношений/статусов НЕ дублируется: единственный источник истины —
# checks/lean_graph.py (он же валидирует реестр связей). Иначе индекс и
# валидатор расходятся в праве принять один и тот же файл (класс дефекта 14.12:
# вердикты LINK-REVIEW 08.12 broken/weaker/revoked и relation=derived
# отвергались индексатором, хотя валидатор их знал).
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
from checks.lean_graph import REVIEW_STATUSES, SECTION_RELATIONS  # noqa: E402

DECL_RE = re.compile(
    r"(?m)^[ \t]*(?P<prefix>(?:(?:@[A-Za-z0-9_'.()\[\] ,]+)[ \t]*\n[ \t]*)*"
    r"(?:(?:private|protected|noncomputable|unsafe|partial|noncomputable|mutual)[ \t]+)*)"
    r"(?P<kind>theorem|lemma|def|abbrev|opaque|structure|inductive|class)[ \t]+"
    r"(?P<name>[A-Za-z_][A-Za-z0-9_'.]*)"
)
# `\r?` не косметика: четыре файла в дереве имеют CRLF (laws/Medium/Organization.lean,
# MachineryThreshold.lean, RepairAbsorbing.lean, laws/Legacy/FFI.lean). Без него `$` не
# совпадает после `\r`, namespace терялся, и объявления уезжали в индекс БЕЗ префикса
# `Medium.` — восемь связей реестра (`Medium.organization_*`, `Medium.IsRAFStrong`, …)
# выглядели как «декларации нет в индексе» (E003), хотя декларации на месте.
NAMESPACE_RE = re.compile(r"^[ \t]*namespace[ \t]+([A-Za-z_][A-Za-z0-9_'.]*)[ \t]*\r?$", re.M)
END_RE = re.compile(r"^[ \t]*end(?:[ \t]+([A-Za-z_][A-Za-z0-9_'.]*))?[ \t]*(?:--[^\r\n]*)?\r?$", re.M)
IMPORT_RE = re.compile(r"^[ \t]*import[ \t]+([^\n]+)", re.M)
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def mask_lean_comments_and_strings(source: str) -> str:
    """Replace nested comments and strings with spaces, preserving offsets/newlines."""
    out = list(source)
    i = 0
    n = len(source)
    comment_depth = 0
    in_string = False
    while i < n:
        if comment_depth:
            if source.startswith("/-", i):
                out[i] = out[i + 1] = " "
                comment_depth += 1
                i += 2
            elif source.startswith("-/", i):
                out[i] = out[i + 1] = " "
                comment_depth -= 1
                i += 2
            else:
                if source[i] != "\n":
                    out[i] = " "
                i += 1
            continue
        if in_string:
            if source[i] == "\\":
                if source[i] != "\n":
                    out[i] = " "
                if i + 1 < n:
                    if source[i + 1] != "\n":
                        out[i + 1] = " "
                    i += 2
                else:
                    i += 1
            elif source[i] == '"':
                out[i] = " "
                in_string = False
                i += 1
            else:
                if source[i] != "\n":
                    out[i] = " "
                i += 1
            continue
        if source.startswith("/-", i):
            out[i] = out[i + 1] = " "
            comment_depth = 1
            i += 2
        elif source.startswith("--", i):
            while i < n and source[i] != "\n":
                out[i] = " "
                i += 1
        elif source[i] == '"':
            out[i] = " "
            in_string = True
            i += 1
        else:
            i += 1
    if comment_depth:
        raise CFError("unterminated Lean block comment")
    if in_string:
        raise CFError("unterminated Lean string literal")
    return "".join(out)


def _namespace_for_offset(masked: str, offset: int) -> str:
    stack: list[str] = []
    for match in re.finditer(r"(?m)^[ \t]*(namespace[ \t]+([A-Za-z_][A-Za-z0-9_'.]*)|end(?:[ \t]+([A-Za-z_][A-Za-z0-9_'.]*))?)[ \t]*(?:--[^\r\n]*)?\r?$", masked[:offset]):
        if match.group(2):
            item = match.group(2)
            current = ".".join(stack)
            if current and item.startswith(current + "."):
                stack.append(item[len(current) + 1:])
            else:
                stack.append(item)
        else:
            closing = match.group(3)
            if not stack:
                continue
            if not closing:
                stack.pop()
            else:
                names = [".".join(stack[:i + 1]) for i in range(len(stack))]
                if closing in names:
                    idx = names.index(closing)
                    stack = stack[:idx]
                elif closing == stack[-1]:
                    stack.pop()
    return ".".join(stack)


def _header_end(masked: str, start: int, next_start: int) -> tuple[int, bool]:
    """Return declaration header end at the first top-level ':=', if present."""
    segment = masked[start:next_start]
    depths = {"(": 0, "[": 0, "{": 0}
    for i, char in enumerate(segment):
        if char in depths:
            depths[char] += 1
        elif char == ")":
            depths["("] = max(0, depths["("] - 1)
        elif char == "]":
            depths["["] = max(0, depths["["] - 1)
        elif char == "}":
            depths["{"] = max(0, depths["{"] - 1)
        elif char == ":" and i + 1 < len(segment) and segment[i + 1] == "=" and not any(depths.values()):
            return start + i, True
    return next_start, False


def parse_lean_declarations(path: str, source: bytes) -> tuple[list[dict[str, Any]], list[str]]:
    try:
        text = source.decode("utf-8", "strict")
    except UnicodeDecodeError as exc:
        raise CFError(f"Lean source is not UTF-8: {path}") from exc
    masked = mask_lean_comments_and_strings(text)
    imports = sorted({m.group(1).strip().split()[0] for m in IMPORT_RE.finditer(masked)})
    matches = list(DECL_RE.finditer(masked))
    declarations: list[dict[str, Any]] = []
    for idx, match in enumerate(matches):
        start = match.start()
        stop = matches[idx + 1].start() if idx + 1 < len(matches) else len(masked)
        header_end, has_body = _header_end(masked, start, stop)
        raw_header = text[start:header_end].strip()
        if not raw_header:
            continue
        namespace = _namespace_for_offset(masked, start)
        raw_name = match.group("name")
        public_name = raw_name if raw_name.startswith("_root_.") else f"{namespace}.{raw_name}" if namespace else raw_name
        start_line = text.count("\n", 0, start) + 1
        private = bool(re.search(r"\bprivate\b", match.group("prefix")))
        # Lean mangles private declarations into implementation-scoped names.
        # Do not pretend the source spelling is the real exported declaration name.
        full_name = (
            f"_private_source.{sha256_bytes((path + ':' + str(start_line) + ':' + raw_name).encode('utf-8'))[:16]}.{raw_name}"
            if private else public_name
        )
        end_line = text.count("\n", 0, header_end) + 1
        declarations.append({
            "full_name": full_name,
            "kind": match.group("kind"),
            "module": path.removesuffix(".lean").replace("/", ".").removeprefix("laws."),
            "file": path,
            "line_start": start_line,
            "line_end": end_line,
            "private_source_declaration": private,
            "has_body": has_body,
            "statement_source": raw_header,
            "statement_source_sha256": sha256_bytes(" ".join(raw_header.split()).encode("utf-8")),
            # These fields intentionally remain unavailable until Lean itself exports them.
            "lean_statement_sha256": None,
            "axioms": None,
            "declaration_dependencies": None,
            "build_verdict": "not_run",
            "semantic_status": "static_source_only",
        })
    return declarations, imports


def parse_kg_nodes(raw: bytes) -> tuple[list[dict[str, Any]], str, list[dict[str, Any]]]:
    digest = sha256_bytes(raw)
    try:
        text = raw.decode("utf-8", "strict")
    except UnicodeDecodeError as exc:
        raise CFError("kg/nodes.jsonl is not UTF-8") from exc
    nodes: list[dict[str, Any]] = []
    graph_nodes: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise CFError(f"kg/nodes.jsonl:{line_no}: invalid JSON: {exc}") from exc
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not isinstance(item.get("kind"), str):
            raise CFError(f"kg/nodes.jsonl:{line_no}: expected object with string id and kind")
        if item["id"] in seen:
            raise CFError(f"kg/nodes.jsonl:{line_no}: duplicate node id {item['id']}")
        seen.add(item["id"])
        data = item.get("data") if isinstance(item.get("data"), dict) else {}
        relations = item.get("relations") if isinstance(item.get("relations"), list) else []
        label = item.get("text") or item.get("label") or item.get("title") or item["id"]
        epistemic = item.get("epistemic")
        knowledge_status = item.get("knowledge_status") or data.get("knowledge_status")
        # Preserve the source epistemic label verbatim. Do not silently map
        # project-specific labels such as "established" into schema enums.
        if item["kind"] != "formula":
            graph_node = {
                "id": item["id"],
                "kind": item["kind"],
                "label": label,
                "text": item.get("text"),
                "status": item.get("status") or data.get("status"),
                "epistemic": epistemic if isinstance(epistemic, str) else None,
                "context": item.get("context") if isinstance(item.get("context"), dict) else {},
                "formal_statement": data.get("formal_statement"),
                "relations": relations,
                "evidence": item.get("evidence") if isinstance(item.get("evidence"), list) else [],
                "provenance": item.get("provenance") if isinstance(item.get("provenance"), str) else None,
                "references": data.get("references") if isinstance(data.get("references"), list) else [],
                "dependencies": data.get("dependencies") if isinstance(data.get("dependencies"), list) else [],
                # Preserve gap-specific material without promoting it to a
                # formal statement. This is useful to P6 triage only.
                "gap_context": {
                    key: data[key] for key in (
                        "left", "right", "missing_relation", "required_test",
                        "existing_evidence", "lit_ref",
                    ) if key in data
                } if item["kind"] == "gap" else {},
                "source_node_sha256": sha256_bytes(canonical_json(item)),
            }
            graph_nodes.append(graph_node)
        if item["kind"] == "formula":
            math = item.get("math") if isinstance(item.get("math"), dict) else {}
            exact_statement = math.get("statement") or data.get("formal_statement") or data.get("statement")
            statement_source = (
                "math.statement" if math.get("statement") else
                "data.formal_statement" if data.get("formal_statement") else
                "data.statement" if data.get("statement") else None
            )
            if not isinstance(exact_statement, str) or not exact_statement.strip():
                exact_statement = None
                statement_source = None
            status_value = knowledge_status if isinstance(knowledge_status, str) else None
            nodes.append({
                "formula_id": item["id"],
                "kind": "formula",
                "label": label,
                "statement": exact_statement.strip() if isinstance(exact_statement, str) else None,
                "statement_source": statement_source,
                "knowledge_status": status_value,
                "epistemic": epistemic if isinstance(epistemic, str) else None,
                "empirical_status": item.get("empirical_status") or data.get("empirical_status"),
                "latex": math.get("latex") if isinstance(math.get("latex"), str) else None,
                "math_structure": math.get("structure") if isinstance(math.get("structure"), (dict, list, str, int, float, bool)) or math.get("structure") is None else None,
                "math_units": math.get("units") if isinstance(math.get("units"), dict) else {},
                "math_checked": math.get("checked") if isinstance(math.get("checked"), dict) else None,
                "math_symbols": math.get("symbols") if isinstance(math.get("symbols"), dict) else {},
                "context": item.get("context") if isinstance(item.get("context"), dict) else {},
                "evidence": item.get("evidence") if isinstance(item.get("evidence"), list) else [],
                "provenance": item.get("provenance") if isinstance(item.get("provenance"), str) else None,
                "relations": relations,
                "source_node_sha256": sha256_bytes(canonical_json(item)),
            })
    return sorted(nodes, key=lambda x: x["formula_id"]), digest, sorted(graph_nodes, key=lambda x: x["id"])


def read_mapping(raw: bytes, formula_ids: set[str], declaration_names: set[str]) -> tuple[list[dict[str, Any]], str]:
    digest = sha256_bytes(raw)
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CFError(f"invalid link manifest: {exc}") from exc
    if not isinstance(doc, dict) or doc.get("schema") != "lean-formula-links/v1" or not isinstance(doc.get("links"), list):
        raise CFError("link manifest must be lean-formula-links/v1 with links array")
    links: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    allowed_relations = set(SECTION_RELATIONS["links"])
    for i, link in enumerate(doc["links"]):
        if not isinstance(link, dict):
            raise CFError(f"link manifest links[{i}] must be an object")
        formula_id = clean_text(link.get("formula_id"), f"links[{i}].formula_id")
        declaration = clean_text(link.get("declaration"), f"links[{i}].declaration")
        relation = clean_text(link.get("relation"), f"links[{i}].relation")
        if formula_id not in formula_ids:
            raise CFError(f"link references formula absent from pinned KG: {formula_id}")
        if declaration not in declaration_names:
            raise CFError(f"link references Lean declaration absent from pinned source: {declaration}")
        if relation not in allowed_relations:
            raise CFError(f"unsupported semantic relation {relation!r}; never use same_as")
        key = (formula_id, declaration)
        if key in seen:
            raise CFError(f"duplicate formula/declaration link: {key}")
        seen.add(key)
        assumptions = link.get("assumptions", [])
        if not isinstance(assumptions, list) or any(not isinstance(x, str) or not x.strip() for x in assumptions):
            raise CFError(f"links[{i}].assumptions must be a list of non-empty strings")
        review_status = link.get("review_status", "unreviewed")
        if not isinstance(review_status, str) or review_status not in REVIEW_STATUSES:
            raise CFError(f"links[{i}].review_status is invalid")
        review_note = link.get("review_note", "")
        if not isinstance(review_note, str):
            raise CFError(f"links[{i}].review_note must be a string")
        links.append({
            "formula_id": formula_id,
            "declaration": declaration,
            "relation": relation,
            "assumptions": assumptions,
            "review_status": review_status,
            "review_note": review_note,
        })
    return sorted(links, key=lambda x: (x["formula_id"], x["declaration"])), digest


def build_index(repo: Path, commit: str, manifest_path: str) -> dict[str, Any]:
    assert_full_git_sha(commit)
    run_git(repo, "cat-file", "-e", f"{commit}^{{commit}}")
    tree = run_git(repo, "ls-tree", "-r", "--name-only", commit).splitlines()
    lean_paths = sorted(p for p in tree if p.endswith(".lean") and (p.startswith("laws/Medium/") or p.startswith("laws/Legacy/")))
    if not lean_paths:
        raise CFError("pinned tree contains no laws/Medium or laws/Legacy Lean files")

    declarations: list[dict[str, Any]] = []
    imports_by_file: dict[str, list[str]] = {}
    for path in lean_paths:
        source = pinned_blob(repo, commit, path)
        parsed, imports = parse_lean_declarations(path, source)
        declarations.extend(parsed)
        imports_by_file[path] = imports
    declarations.sort(key=lambda x: (x["module"], x["line_start"], x["full_name"]))
    # Инвентарь ведётся по ПОЛНОМУ имени декларации, а Lean видит имена
    # помодульно: два модуля вправе объявить `Medium.bm_spectrum`, если они не
    # импортируют друг друга (конвенция репозитория — самодостаточный «carry»
    # чужого блока verbatim, см. шапку laws/Medium/GammaAnchor.lean).
    # До 14.12 здесь стоял жёсткий запрет на любое совпадение имён: с 02.12
    # (появление carry-файлов) пересборка индекса падала, и весь Lean-контур
    # молча жил на индексе от 02.12. Правило теперь различает два случая:
    #   * одинаковый текст заголовка (statement_source_sha256) и один kind —
    #     это verbatim carry: в индексе одна запись, источник назван в
    #     carried_verbatim_in;
    #   * разный текст или разный kind — это РАСХОЖДЕНИЕ, а не carry: падаем.
    name_groups: dict[str, list[dict[str, Any]]] = {}
    for item in declarations:
        name_groups.setdefault(item["full_name"], []).append(item)
    duplicate_carries: list[dict[str, Any]] = []
    kept: list[dict[str, Any]] = []
    for name in sorted(name_groups):
        group = sorted(name_groups[name], key=lambda x: (x["module"], x["line_start"]))
        if len(group) == 1:
            kept.append(group[0])
            continue
        heads = {g["statement_source_sha256"] for g in group}
        kinds = {g["kind"] for g in group}
        if len(heads) > 1 or len(kinds) > 1:
            detail = ", ".join(f"{g['module']}:{g['line_start']}" for g in group)
            raise CFError(f"conflicting declarations share one name {name}: {detail}")
        primary = group[0]
        primary["carried_verbatim_in"] = [g["module"] for g in group[1:]]
        primary["carry_count"] = len(group)
        duplicate_carries.append({
            "full_name": name,
            "modules": [g["module"] for g in group],
            "files": [g["file"] for g in group],
            "statement_source_sha256": primary["statement_source_sha256"],
            "policy": "verbatim_carry_kept_once",
        })
        kept.append(primary)
    declarations = sorted(kept, key=lambda x: (x["module"], x["line_start"], x["full_name"]))

    kg_raw = pinned_blob(repo, commit, "kg/nodes.jsonl")
    formulas, kg_sha, graph_nodes = parse_kg_nodes(kg_raw)
    mapping_raw = pinned_blob(repo, commit, manifest_path)
    public_declaration_names = {
        x["full_name"] for x in declarations
        if not x.get("private_source_declaration")
    }
    links, mapping_sha = read_mapping(mapping_raw, {x["formula_id"] for x in formulas}, public_declaration_names)

    lean_toolchain = pinned_blob(repo, commit, "laws/lean-toolchain").decode("utf-8", "strict").strip()
    lake_manifest_raw = pinned_blob(repo, commit, "laws/lake-manifest.json")
    manifest = json.loads(lake_manifest_raw)
    mathlib_revision = next((p.get("rev") for p in manifest.get("packages", []) if p.get("name") == "mathlib"), None)
    return {
        "schema": "lean-formula-index/v1",
        "base_commit": commit,
        "generated_from_git_tree_only": True,
        "trust_status": "static_inventory_unverified",
        "kg": {"path": "kg/nodes.jsonl", "sha256": kg_sha, "formula_count": len(formulas)},
        "link_manifest": {"path": manifest_path, "sha256": mapping_sha},
        "toolchain": {"lean": lean_toolchain, "mathlib_revision": mathlib_revision, "lake_manifest_sha256": sha256_bytes(lake_manifest_raw)},
        "source_files": [
            {"path": path, "git_blob_sha": run_git(repo, "rev-parse", f"{commit}:{path}"), "imports": imports_by_file[path]}
            for path in lean_paths
        ],
        "declarations": declarations,
        "duplicate_carries": duplicate_carries,
        "formulas": formulas,
        "graph_nodes": graph_nodes,
        "links": links,
        "unlinked_formula_ids": sorted({x["formula_id"] for x in formulas} - {x["formula_id"] for x in links}),
        "unlinked_declarations": sorted({x["full_name"] for x in declarations if x["kind"] in {"theorem", "lemma"}} - {x["declaration"] for x in links}),
        "limitations": [
            "Static source inventory only; no Lean/Lake command was executed by this indexer.",
            "statement_source_sha256 hashes exact source header text after whitespace folding; it is not a Lean-normalized expression hash.",
            "lean_statement_sha256, declaration_dependencies, axioms and build_verdict remain unavailable/not_run.",
            "A formula-to-declaration link is a typed research relation, not equivalence or proof that the graph statement is correct.",
            "Only explicit links in the pinned manifest are emitted; no name-based fuzzy matching is performed.",
            "Two modules may declare the same full name without importing each other; when the source header text is identical such a verbatim carry is indexed once and named in carried_verbatim_in. Divergent texts under one name are an error.",
            "CRLF sources are tolerated (namespace/end/import patterns accept a trailing carriage return); a CRLF file is not otherwise normalized, so source offsets stay exact.",
            "Private source declarations receive synthetic inventory IDs because their Lean kernel names are compiler-mangled; they cannot be linked or passed to the optional public-declaration exporter.",
        ],
    }



def apply_lean_export(index: dict[str, Any], export_doc: dict[str, Any], export_raw: bytes) -> dict[str, Any]:
    if export_doc.get("schema") != "lean-index-export/v1":
        raise CFError("Lean export artifact must be lean-index-export/v1")
    if export_doc.get("base_commit") != index.get("base_commit"):
        raise CFError("Lean export base_commit differs from index")
    if export_doc.get("index_sha256") != sha256_bytes(canonical_json(index)):
        raise CFError("Lean export is not bound to the exact static index")
    toolchain = index.get("toolchain", {})
    if export_doc.get("toolchain") != toolchain.get("lean"):
        raise CFError("Lean export toolchain differs from pinned index")
    if export_doc.get("lake_manifest_sha256") != toolchain.get("lake_manifest_sha256"):
        raise CFError("Lean export Lake manifest differs from pinned index")
    reports = export_doc.get("reports")
    if not isinstance(reports, list):
        raise CFError("Lean export reports must be an array")
    by_name = {x.get("declaration"): x for x in reports if isinstance(x, dict)}
    for declaration in index["declarations"]:
        report = by_name.get(declaration["full_name"])
        if not report:
            continue
        if report.get("lean_type_report_sha256") is not None:
            digest = report["lean_type_report_sha256"]
            if not isinstance(digest, str) or not SHA_RE.fullmatch(digest):
                raise CFError(f"invalid Lean type report hash for {declaration['full_name']}")
            # This is a hash of pretty-printed #check output, not a canonical
            # kernel expression hash. Keep lean_statement_sha256 null.
            declaration["lean_type_report_sha256"] = digest
        if report.get("axioms") is not None:
            if not isinstance(report["axioms"], list) or any(not isinstance(x, str) for x in report["axioms"]):
                raise CFError(f"invalid axiom list for {declaration['full_name']}")
            declaration["axioms"] = sorted(set(report["axioms"]))
        declaration["axiom_report"] = report.get("axiom_report")
        declaration["lean_type_report"] = report.get("lean_type_report")
        declaration["semantic_status"] = "local_lean_metadata_untrusted"
        declaration["build_verdict"] = export_doc.get("build_verdict", "not_run")
    index["trust_status"] = "local_lean_metadata_untrusted"
    index["lean_export"] = {
        "sha256": sha256_bytes(export_raw),
        "execution_status": export_doc.get("execution_status"),
        "build_verdict": export_doc.get("build_verdict"),
    }
    index["limitations"].append("Optional Lean export was produced by ordinary local Lake/Lean execution and remains untrusted; it is not a validation/v1 result.")
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--commit", default=None, help="full pinned commit; defaults to current HEAD")
    parser.add_argument("--link-manifest", default="lab/lean-formula-links.json")
    parser.add_argument("--lean-export", type=Path, default=None, help="optional matching lean-index-export/v1 artifact")
    parser.add_argument("--output", default=None, help="immutable output path; defaults under lab/state/lean-index")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        repo = args.repo.resolve()
        commit = args.commit or str(run_git(repo, "rev-parse", "HEAD"))
        index = build_index(repo, commit, args.link_manifest)
        if args.lean_export is not None:
            export_raw = args.lean_export.read_bytes()
            export_doc = json.loads(export_raw)
            index = apply_lean_export(index, export_doc, export_raw)
        payload = canonical_json(index) + b"\n"
        out = Path(args.output) if args.output else repo / "lab/state/lean-index" / f"index-{commit[:12]}.json"
        if not out.is_absolute():
            out = repo / out
        print(json.dumps({"schema": index["schema"], "commit": commit, "files": len(index["source_files"]), "declarations": len(index["declarations"]), "formulas": len(index["formulas"]), "links": len(index["links"]), "unlinked_formula_ids": len(index["unlinked_formula_ids"]), "output": str(out), "sha256": sha256_bytes(payload), "trust_status": index["trust_status"]}, ensure_ascii=False, indent=2))
        if not args.dry_run:
            write_immutable(out, payload, repo)
        return 0
    except (CFError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"lean_formula_index: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
