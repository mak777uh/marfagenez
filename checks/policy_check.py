#!/usr/bin/env python3
"""tools/policy_check.py - CODE-2026-0007. lab/policy/rights.json is single source of role rights.

Reads rights.json; verifies the three docs do not contradict it. rc=0 consistent; rc=1 drift,
prints file:line | what is said | what should be. read-only.

Checks:
  * rights.json valid + has roles coder, main, exper, lit + required keys;
  * role 'coder' hard invariants: may_push_master=false, may_force_push=false, may_amend=false,
    may_rebase=false, publish_tasks=false, may_push_branches=['coder/**'], claim.required=true;
  * docs/CODER-OPERATIONS.md, docs/WORKER-INSTRUCTIONS.md, lab/workcells/coder/ROLE.md:
      - if a <!-- BEGIN POLICY -->..<!-- END POLICY --> block exists, it must equal render_policy();
      - no contradicting statements (e.g. allows push master, force-push, amend, rebase,
        'любые действия' git push, publish_tasks true, claim not required, may_push_master true).
usage: python3 tools/policy_check.py [REPO_ROOT]   (reproduce).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# reuse renderer
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
try:
    from policy_render import BEGIN, END, render_policy  # type: ignore
except Exception as exc:  # pragma: no cover - защита от тихого согласия
    # Раньше здесь подставлялся рендер, возвращающий "", и КАЖДЫЙ POLICY-блок
    # объявлялся расходящимся: проверка не могла позеленеть никогда, а гейт
    # этого не видел, потому что стояла после `return 0` (02.12).
    print(f"POLICY_CHECK_BROKEN: не удалось импортировать policy_render: {exc}")
    print("  проверка не имеет права сравнивать с пустой строкой — это не расхождение, а поломка инструмента")
    sys.exit(2)

DOCS = ["docs/CODER-OPERATIONS.md", "docs/WORKER-INSTRUCTIONS.md", "lab/workcells/coder/ROLE.md"]
REQUIRED_ROLES = ["coder", "main", "exper", "lit"]
REQUIRED_KEYS = ["agent_id", "git", "claim", "publish_tasks"]

FORBID_CTX = ("запрещ", "нельзя", "никогда", "защищ", "forbidden", "только у main", "не push", "не `", "не сам", "требует main", "не вправе", "нельзя", "no ")

def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1

def _forbidden_ctx(text: str, m: re.Match) -> bool:
    ctx = text[max(0, m.start() - 60): m.end() + 60].lower()
    return any(w in ctx for w in FORBID_CTX)

def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    issues: list[tuple[str, int, str, str]] = []

    rj = root / "lab" / "policy" / "rights.json"
    if not rj.is_file():
        print(f"POLICY_DRIFT: нет {rj}"); return 1
    try:
        rights = json.loads(rj.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"POLICY_DRIFT: rights.json не JSON: {exc}"); return 1

    roles = rights.get("roles", {})
    for role in REQUIRED_ROLES:
        if role not in roles:
            issues.append((str(rj), 0, f"роль {role} отсутствует", "добавить роль " + role))
    coder = roles.get("coder", {})
    g = coder.get("git", {})
    cl = coder.get("claim", {})
    # X-02 hard invariants for coder
    inv = [
        (g.get("may_push_master") is False, "coder.git.may_push_master", False),
        (g.get("may_force_push") is False, "coder.git.may_force_push", False),
        (g.get("may_amend") is False, "coder.git.may_amend", False),
        (g.get("may_rebase") is False, "coder.git.may_rebase", False),
        (coder.get("publish_tasks") is False, "coder.publish_tasks", False),
        (g.get("may_push_branches") == ["coder/**"], "coder.git.may_push_branches", ["coder/**"]),
    ]
    def _dig(d, dotted):
        cur = d
        for k in dotted.split("."):
            cur = cur.get(k) if isinstance(cur, dict) else None
        return cur
    for ok, name, want in inv:
        if not ok:
            issues.append((str(rj), 0, f"{name}={json.dumps(_dig(roles, name))}", f"{name} должно быть {json.dumps(want)}"))
    # explicit tamper check (d)
    if g.get("may_push_master") is True:
        issues.append((str(rj), 0, "coder.git.may_push_master=true", "должно быть false (master только main)"))
    if g.get("may_force_push") is True:
        issues.append((str(rj), 0, "coder.git.may_force_push=true", "должно быть false"))
    for key in REQUIRED_KEYS:
        if key not in coder:
            issues.append((str(rj), 0, f"coder.{key} отсутствует", "обязательное поле"))

    # X-03 claim contract present
    if not cl.get("required", False):
        issues.append((str(rj), 0, "coder.claim.required=false", "X-03: claim required (fallback main_claims_on_behalf)"))
    # X-01 publish
    if coder.get("publish_tasks"):
        issues.append((str(rj), 0, "coder.publish_tasks=true", "X-01: кодер не публикует задачи; publish by main"))

    rendered = render_policy(rights, "coder")

    for rel in DOCS:
        p = root / rel
        if not p.is_file():
            issues.append((rel, 0, "файл отсутствует", "документ должен существовать")); continue
        text = p.read_text(encoding="utf-8", errors="replace")

        # block consistency
        if BEGIN in text and END in text:
            inner = text.split(BEGIN, 1)[1].split(END, 1)[0]
            if inner.strip() != rendered.strip():
                issues.append((rel, _line(text, text.index(BEGIN)), "POLICY-блок расходится с rights.json", "запусти tools/policy_render.py"))
        # X-02 contradiction scan (whole doc)
        low_flags = [
            (re.compile(r"git push\b[^\n]*origin\s+master\b", re.I), "git push origin master", "запрещено: may_push_master=false"),
            (re.compile(r"git push\b[^\n]*--force", re.I), "git push --force", "запрещено: may_force_push=false"),
            (re.compile(r"git commit\s+--amend", re.I), "git commit --amend", "запрещено: may_amend=false"),
            (re.compile(r"git rebase\b", re.I), "git rebase", "запрещено: may_rebase=false"),
        ]
        for rx, said, want in low_flags:
            for m in rx.finditer(text):
                if _forbidden_ctx(text, m):
                    continue
                issues.append((rel, _line(text, m.start()), said, want))
        # X-02 'любые действия' vague git push contradicting precise rights
        for m in re.finditer(r"любые действия[^\n]*git push", text, re.I):
            issues.append((rel, _line(text, m.start()), "любые действия с git push", "точно: только coder/**; master/force/amend/rebase нет; claim/publish main"))
        # explicit wrong boolean inside doc
        for m in re.finditer(r"may_push_master[\'\"\s:=]*true", text, re.I):
            issues.append((rel, _line(text, m.start()), "may_push_master=true", "должно быть false"))

    if issues:
        print("POLICY_DRIFT: расхождения с lab/policy/rights.json")
        for f, ln, said, want in issues:
            print(f"  {f}:{ln} | {said} | {want}")
        return 1
    print("policy ok: lab/policy/rights.json единый источник; документы не расходятся (X-01/X-02/X-03)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
