"""Validation for explicit, versioned ActionSpec declarations."""
from __future__ import annotations
import hashlib, json
from pathlib import PurePosixPath, Path
from typing import Any

ACTIONS_REL = "lab/verification/actions.json"
ACTIONS_SCHEMA = "marfagenez.action-registry/v1"
ACTION_KINDS = {"check", "build", "experiment", "transform", "evidence", "review"}
EXECUTORS = {"python", "cargo", "lake", "verus", "bash_legacy"}
EFFECTS = {"read_only", "writes_declared_outputs", "mutates_local_state", "external_side_effects"}
DETERMINISM = {"deterministic", "seeded", "environment_bound", "nondeterministic"}
CACHE_POLICIES = {"disabled", "content_addressed_candidate"}
RESULT_STATES = {"PASS", "FAIL", "INCONCLUSIVE", "NOT_APPLICABLE"}

class ActionContractError(ValueError):
    """An ActionSpec registry is incomplete, ambiguous, or unsafe."""

def _need(condition: bool, message: str) -> None:
    if not condition: raise ActionContractError(message)

def validate_action_registry(document: Any) -> dict[str, Any]:
    _need(isinstance(document, dict), "action registry must be an object")
    _need(document.get("schema") == ACTIONS_SCHEMA, f"schema must be {ACTIONS_SCHEMA}")
    _need(document.get("version") == 1, "unsupported action registry version")
    actions = document.get("actions")
    _need(isinstance(actions, list), "actions must be an array")
    validated: dict[str, dict[str, Any]] = {}
    output_owners: dict[str, str] = {}
    for index, raw in enumerate(actions):
        prefix = f"actions[{index}]"
        _need(isinstance(raw, dict), f"{prefix} must be an object")
        action = dict(raw)
        action_id = action.get("id")
        _need(isinstance(action_id, str) and action_id.strip(), f"{prefix}.id is required")
        _need(action_id not in validated, f"duplicate action id: {action_id}")
        version = action.get("version")
        _need(isinstance(version, int) and not isinstance(version, bool) and version >= 1,
              f"{action_id}.version must be a positive integer")
        _need(action.get("kind") in ACTION_KINDS, f"{action_id}.kind is invalid")
        _need(action.get("executor") in EXECUTORS, f"{action_id}.executor is invalid")
        argv = action.get("argv")
        _need(isinstance(argv, list) and argv and all(isinstance(x, str) and x for x in argv),
              f"{action_id}.argv must be a non-empty string array")
        _need(not any("\x00" in x for x in argv), f"{action_id}.argv contains NUL")
        requires = action.get("requires")
        _need(isinstance(requires, list) and all(isinstance(x, str) and x for x in requires),
              f"{action_id}.requires must be an array of action IDs")
        _need(len(requires) == len(set(requires)), f"{action_id}.requires contains duplicates")
        _need(action_id not in requires, f"{action_id} cannot require itself")
        for field in ("inputs", "outputs"):
            entries = action.get(field)
            _need(isinstance(entries, list), f"{action_id}.{field} must be an array")
            for item_index, item in enumerate(entries):
                _need(isinstance(item, dict), f"{action_id}.{field}[{item_index}] must be an object")
                path = item.get("path")
                pure = PurePosixPath(path) if isinstance(path, str) else PurePosixPath(".")
                _need(isinstance(path, str) and path and not pure.is_absolute()
                      and bool(pure.parts) and ".." not in pure.parts and "." not in pure.parts
                      and "\\" not in path and ":" not in pure.parts[0],
                      f"{action_id}.{field}[{item_index}].path must be a safe relative path")
                if field == "outputs":
                    prior = output_owners.get(path)
                    _need(prior is None, f"output path {path} is declared by both {prior} and {action_id}")
                    output_owners[path] = action_id
                if field == "inputs":
                    _need(item.get("mode") in {"content", "metadata"},
                          f"{action_id}.inputs[{item_index}].mode must be content or metadata")
                else:
                    _need(isinstance(item.get("kind"), str) and bool(item["kind"]),
                          f"{action_id}.outputs[{item_index}].kind is required")
        toolchain, environment = action.get("toolchain"), action.get("environment")
        _need(isinstance(toolchain, dict) and bool(toolchain) and all(
            isinstance(k, str) and isinstance(v, str) and k and v
            for k, v in toolchain.items()), f"{action_id}.toolchain must be a non-empty string map")
        _need(isinstance(environment, dict) and all(isinstance(k, str) and isinstance(v, str) and k and v
              for k, v in environment.items()), f"{action_id}.environment must be an explicit string map")
        effects, determinism = action.get("effect_class"), action.get("determinism")
        _need(effects in EFFECTS, f"{action_id}.effect_class is invalid")
        _need(determinism in DETERMINISM, f"{action_id}.determinism is invalid")
        resources = action.get("resources")
        _need(isinstance(resources, dict), f"{action_id}.resources must be an object")
        _need(isinstance(resources.get("parallel_safe"), bool),
              f"{action_id}.resources.parallel_safe must be boolean")
        _need(isinstance(resources.get("group"), str) and resources["group"],
              f"{action_id}.resources.group is required")
        timeout = action.get("timeout_seconds")
        _need(isinstance(timeout, int) and not isinstance(timeout, bool) and 1 <= timeout <= 86400,
              f"{action_id}.timeout_seconds must be 1..86400")
        obligations = action.get("obligations")
        _need(isinstance(obligations, dict), f"{action_id}.obligations must be an object")
        triggers = obligations.get("triggers")
        _need(isinstance(triggers, list) and bool(triggers)
              and all(isinstance(x, str) and x for x in triggers),
              f"{action_id}.obligations.triggers must be a non-empty string array")
        _need(isinstance(obligations.get("human_review"), bool),
              f"{action_id}.obligations.human_review must be boolean")
        semantics = action.get("result_semantics")
        _need(isinstance(semantics, dict), f"{action_id}.result_semantics must be an object")
        exit_codes = semantics.get("exit_codes")
        _need(isinstance(exit_codes, dict) and bool(exit_codes),
              f"{action_id}.result_semantics.exit_codes is required")
        for code, state in exit_codes.items():
            _need(isinstance(code, str) and code.lstrip("-").isdigit(),
                  f"{action_id}.result_semantics has a non-integer exit code key")
            _need(state in RESULT_STATES,
                  f"{action_id}.result_semantics has an invalid state for exit code {code}")
        _need(exit_codes.get("0") == "PASS",
              f"{action_id}: exit code 0 must be explicitly mapped to PASS")
        cache_policy = action.get("cache_policy")
        _need(cache_policy in CACHE_POLICIES, f"{action_id}.cache_policy is invalid")
        if cache_policy == "content_addressed_candidate":
            _need(determinism == "deterministic", f"{action_id}: cache candidate must be deterministic")
            _need(effects in {"read_only", "writes_declared_outputs"},
                  f"{action_id}: cache candidate must have declared bounded effects")
            _need(bool(action["inputs"]) and bool(action["outputs"]),
                  f"{action_id}: cache candidate requires non-empty inputs and outputs")
            _need(not obligations["human_review"], f"{action_id}: human-reviewed actions cannot be cached")
        _need(action.get("review_status") == "reviewed",
              f"{action_id}.review_status must be reviewed before registration")
        validated[action_id] = action

    for action_id, action in validated.items():
        missing = sorted(set(action["requires"]) - set(validated))
        _need(not missing, f"{action_id}.requires references unknown actions: {missing}")

    # Dependencies are the union of explicitly declared prerequisites and
    # exact producer->consumer links. Glob selectors are not guessed here.
    derived_dependencies: dict[str, set[str]] = {action_id: set() for action_id in validated}
    for action_id, action in validated.items():
        for item in action["inputs"]:
            producer = output_owners.get(item["path"])
            if producer and producer != action_id:
                derived_dependencies[action_id].add(producer)
    dependencies = {
        action_id: sorted(set(action["requires"]) | derived_dependencies[action_id])
        for action_id, action in validated.items()
    }

    visiting: set[str] = set()
    visited: set[str] = set()
    def visit(action_id: str) -> None:
        _need(action_id not in visiting, f"action dependency cycle includes {action_id}")
        if action_id in visited:
            return
        visiting.add(action_id)
        for dependency in dependencies[action_id]:
            visit(dependency)
        visiting.remove(action_id)
        visited.add(action_id)
    for action_id in validated:
        visit(action_id)

    return {"schema": ACTIONS_SCHEMA, "version": 1, "actions": validated,
            "dependencies": dependencies,
            "action_count": len(validated),
            "cache_candidate_count": sum(x.get("cache_policy") == "content_addressed_candidate"
                                         for x in validated.values())}

def load_action_registry(root: Path) -> tuple[dict[str, Any], str]:
    path = root / ACTIONS_REL
    try:
        raw = path.read_bytes()
        document = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ActionContractError(f"cannot read action registry: {exc}") from exc
    return validate_action_registry(document), hashlib.sha256(raw).hexdigest()

def action_registry_report(root: Path) -> dict[str, Any]:
    registry, registry_sha = load_action_registry(root)
    actions = registry["actions"]
    dependencies = registry["dependencies"]
    remaining = set(actions)
    completed: set[str] = set()
    layers: list[list[str]] = []
    while remaining:
        ready = sorted(
            action_id for action_id in remaining
            if set(dependencies[action_id]) <= completed
        )
        if not ready:
            # The validator should make this unreachable; retain a fail-closed
            # guard at the report boundary in case the normalized model changes.
            raise ActionContractError("action dependency graph cannot be topologically ordered")
        layers.append(ready)
        completed.update(ready)
        remaining.difference_update(ready)

    summaries = []
    for action_id in actions:
        action = actions[action_id]
        spec_bytes = json.dumps(
            action, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        summaries.append({
            "id": action_id,
            "spec_sha256": hashlib.sha256(spec_bytes).hexdigest(),
            "spec": action,
            "dependencies": dependencies[action_id],
            "derived_dependencies": sorted(
                set(dependencies[action_id]) - set(action["requires"])
            ),
        })

    count = registry["action_count"]
    return {
        "schema": "marfagenez.action-registry-report/v1",
        "status": "VALID_EMPTY" if count == 0 else "VALID_REVIEWED",
        "registry_sha256": registry_sha,
        "action_count": count,
        "cache_candidate_count": registry["cache_candidate_count"],
        "actions": summaries,
        "dependencies": dependencies,
        "topological_layers": layers,
        "interpretation": (
            "Registry structure is valid, but no legacy action has yet been promoted "
            "to a reviewed ActionSpec."
            if count == 0 else
            "Only explicitly reviewed ActionSpecs are registered; this is not a blanket migration claim."
        ),
    }
