"""Read-only semantic grouping of legacy run.sh call sites."""
from __future__ import annotations
import hashlib, json, re, shlex
from pathlib import Path
from typing import Any
from lab.verification.legacy_inventory import inventory_text

PREFLIGHT_RE = re.compile(r"^\s*preflight_check\s+([A-Za-z0-9_.-]+)\s+(.+?)\s*$")
RUN_TIMED_RE = re.compile(r'^\s*run_timed\s+"([^"]+)"\s+(.+?)\s*$')
DIRECT_RE = re.compile(r"^\s*(python3|python|bash|sh|cargo|lake)\s+(.+?)\s*$")
FUNCTION_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*\(\)\s*\{")
SECTION_RE = re.compile(r'^\s*section\s+"([^"]+)"')
SHELL_OPERATORS = ("||", "&&", "2>&1", ">>", "<<-", "<<<", "|", ">", "<", ";")
VARIABLE_RE = re.compile(r"\$(?:\{[^}]*\}|[A-Za-z_][A-Za-z0-9_]*)")
COMMAND_SUB_RE = re.compile(r"\$\(|\x60")
GLOB_RE = re.compile(r"(?<!\\)[*?\[]")
CONTINUATION_RE = re.compile(r"\\\s*$")

def _sha(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def _features(command_text: str) -> list[str]:
    found: list[str] = []
    if CONTINUATION_RE.search(command_text): found.append("line_continuation")
    if COMMAND_SUB_RE.search(command_text): found.append("command_substitution")
    if VARIABLE_RE.search(command_text): found.append("runtime_variable_expansion")
    if GLOB_RE.search(command_text): found.append("shell_glob_or_pattern")
    for token in SHELL_OPERATORS:
        if token in command_text: found.append("shell_operator:" + token)
    if "$((" in command_text or "$[" in command_text:
        found.append("shell_arithmetic_expansion")
    return sorted(set(found))

def _argv_prefix(command_text: str) -> tuple[list[str], str | None]:
    try:
        parts = shlex.split(command_text, comments=True, posix=True)
    except ValueError as exc:
        return [], "shlex:" + str(exc)
    argv: list[str] = []
    for part in parts:
        if part in SHELL_OPERATORS: break
        argv.append(part)
    if not argv: return [], "empty_command_prefix"
    return argv, None

def _function_sections(run_text: str) -> dict[str, list[str]]:
    """Map literal section() labels declared inside each function.

    A helper called by a section function may run under different callers.
    Its runtime section cannot be inferred from lexical proximity, so it
    deliberately remains unresolved.
    """
    labels: dict[str, set[str]] = {}
    current_function: str | None = None
    for line in run_text.splitlines():
        function_match = FUNCTION_RE.match(line)
        if function_match:
            current_function = function_match.group(1)
        section_match = SECTION_RE.match(line)
        if section_match and current_function:
            label = section_match.group(1)
            # Dynamic shell expansion is not a literal section identity.
            if "$" not in label and "`" not in label:
                labels.setdefault(current_function, set()).add(label)
        if line == "}":
            current_function = None
    return {key: sorted(value) for key, value in labels.items()}


def _callsite_records(run_text: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    current_function: str | None = None
    function_sections = _function_sections(run_text)

    for line_number, raw_line in enumerate(run_text.splitlines(), 1):
        function_match = FUNCTION_RE.match(raw_line)
        if function_match:
            current_function = function_match.group(1)

        section_candidates = function_sections.get(current_function or "", [])
        section = section_candidates[0] if len(section_candidates) == 1 else None
        if len(section_candidates) > 1:
            section_status = "multiple_literal_sections_in_current_function"
        elif len(section_candidates) == 1:
            section_status = "declared_in_current_function"
        elif current_function:
            section_status = "not_resolved_from_current_function"
        else:
            section_status = "no_function_context"

        code = raw_line.split("#", 1)[0]
        match = PREFLIGHT_RE.match(code)
        if match:
            kind, wrapper = "preflight", "preflight_check"
            label, command_text = match.groups()
        else:
            match = RUN_TIMED_RE.match(code)
            if match:
                kind, wrapper = "run_timed", "run_timed"
                label, command_text = match.groups()
            else:
                match = DIRECT_RE.match(code)
                if not match:
                    if raw_line == "}":
                        current_function = None
                    continue
                executable, tail = match.groups()
                kind, wrapper = "direct", "shell_direct"
                label, command_text = f"{executable}:{line_number}", executable + " " + tail

        argv, parse_error = _argv_prefix(command_text)
        features = _features(command_text)
        if parse_error:
            features.append(parse_error)
        normalized = " ".join(command_text.split())
        handling_signal = (
            "informational_marker" if re.search(r"\b(?:INFO|SKIP|VOID)\b", raw_line)
            else "blocking_marker" if re.search(r"\b(?:FAIL|RED|bad\s*=)\b", raw_line)
            else "not_resolved"
        )
        records.append({
            "id": f"{kind}:{line_number}:{label}",
            "kind": kind,
            "label": label,
            "line": line_number,
            "function": current_function,
            "section": section,
            "section_candidates": section_candidates,
            "section_context_status": section_status,
            "wrapper": wrapper,
            "command_text": command_text,
            "normalized_command": normalized,
            "argv_prefix": argv,
            "parse_error": parse_error,
            "shell_features": sorted(set(features)),
            "caller_return_semantics": (
                "preflight_wrapper_and_gate_policy_require_review" if kind == "preflight"
                else "run_timed_propagates_rc_but_caller_branch_requires_review" if kind == "run_timed"
                else "direct_shell_status_and_caller_context_require_review"
            ),
            "caller_signal": handling_signal,
            "selftest_flag": "--selftest" in argv,
            "execution_owner": "run.sh",
            "contract_status": "unreviewed",
            "cacheable": False,
        })
        if raw_line == "}":
            current_function = None

    return records


def audit_text(run_text: str) -> dict[str, Any]:
    legacy = inventory_text(run_text)
    callsites = _callsite_records(run_text)
    groups: dict[str, dict[str, Any]] = {}
    for callsite in callsites:
        identity = ({"argv": callsite["argv_prefix"]} if not callsite["shell_features"] else
                    {"opaque_command": callsite["normalized_command"],
                     "shell_features": callsite["shell_features"]})
        candidate_id = "legacy-" + _sha(identity)[:16]
        callsite["candidate_action_id"] = candidate_id
        group = groups.setdefault(candidate_id, {
            "id": candidate_id, "identity": identity,
            "argv_candidate": callsite["argv_prefix"] if not callsite["shell_features"] else None,
            "opaque": bool(callsite["shell_features"]), "callsite_ids": [], "callsites": []})
        group["callsite_ids"].append(callsite["id"])
        group["callsites"].append(callsite)
    action_groups = []
    for candidate_id, group in groups.items():
        rows = group["callsites"]
        unresolved = ["complete_effective_input_set", "declared_output_set",
            "toolchain_and_environment_fingerprint", "side_effect_and_resource_contract",
            "determinism_and_seed_semantics", "exit_code_and_caller_policy",
            "positive_and_negative_regression_fixture", "reviewed_migration_owner"]
        group.update({
            "callsite_count": len(rows),
            "wrappers": sorted({x["wrapper"] for x in rows}),
            "functions": sorted({x["function"] for x in rows if x["function"]}),
            "sections": sorted({x["section"] for x in rows if x["section"]}),
            "section_context_unresolved_callsites": sum(not x["section"] for x in rows),
            "selftest_callsites": sum(bool(x["selftest_flag"]) for x in rows),
            "blocking_signals": sum(x["caller_signal"] == "blocking_marker" for x in rows),
            "informational_signals": sum(x["caller_signal"] == "informational_marker" for x in rows),
            "candidate_action_spec": {
                "schema": "marfagenez.action-spec-candidate/v1", "id": candidate_id,
                "review_status": "unreviewed", "executor_argv": group["argv_candidate"],
                "inputs": [], "outputs": [], "toolchain": {}, "environment": {},
                "effect_class": "unknown", "determinism": "unknown",
                "resources": {"parallel_safe": False, "group": "unassigned"},
                "timeout_seconds": None, "result_semantics": "unknown",
                "cache_policy": "disabled", "unresolved": unresolved},
            "migration_eligible": False,
            "migration_blocker": ("shell_or_runtime_semantics_unresolved" if group["opaque"]
                                   else "input_output_and_execution_contracts_unreviewed")})
        action_groups.append(group)
    action_groups.sort(key=lambda item: (-item["callsite_count"], item["id"]))
    counts = {kind: sum(x["kind"] == kind for x in callsites)
              for kind in ("preflight", "run_timed", "direct")}
    return {
        "schema": "marfagenez.legacy-action-audit/v1", "source": "run.sh",
        "source_sha256": legacy["source_sha256"], "callsite_count": len(callsites),
        "action_candidate_count": len(action_groups),
        "duplicate_callsite_count": len(callsites) - len(action_groups),
        "counts_by_kind": counts,
        "legacy_inventory_counts": {"preflight": legacy["preflight_count"],
            "run_timed": legacy["run_timed_count"], "direct": legacy["direct_count"],
            "sections": legacy["section_count"]},
        "consistency": {
            "callsite_count_matches_legacy_inventory": len(callsites) == legacy["invocation_count"],
            "counts_match_legacy_inventory": counts == {
                "preflight": legacy["preflight_count"], "run_timed": legacy["run_timed_count"],
                "direct": legacy["direct_count"]}},
        "review_status": "inventory_only_no_action_contracts_promoted",
        "callsite_records": callsites, "action_candidates": action_groups,
        "limitations": [
            "Groups are exact-argv candidates, not proof of semantic equivalence.",
            "Shell control flow is only flagged, never evaluated or reconstructed.",
            "Caller handling, including INFO/FAIL branches, still requires source review.",
            "Inputs, outputs, environment, toolchain, side effects and determinism are unresolved.",
            "No command is executed and no candidate is cacheable or eligible for selective PASS."]}

def build_action_audit(root: Path) -> dict[str, Any]:
    path = root / "run.sh"
    try: source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"cannot read run.sh for action audit: {exc}") from exc
    return audit_text(source)

def render_action_audit(root: Path, *, include_all: bool = False, limit: int = 30) -> dict[str, Any]:
    if not 1 <= limit <= 2000: raise ValueError("action audit limit must be 1..2000")
    report = build_action_audit(root)
    if not include_all:
        report["callsite_records"] = report["callsite_records"][:limit]
        report["action_candidates"] = report["action_candidates"][:limit]
        report["truncated"] = report["callsite_count"] > limit or report["action_candidate_count"] > limit
    return report
