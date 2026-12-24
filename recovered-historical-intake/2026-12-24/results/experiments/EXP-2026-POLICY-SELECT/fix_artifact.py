import io

p = "docs/agent/AGENT_LOG.md"
s = io.open(p, encoding="utf-8").read()
old = "- **artifact:** `core/tests/policy_select.rs` (6 тестов, 32 сида \u00d7 300 шагов на плечо), `docs/PREREG-POLICY-SELECT.md`, `docs/FINDING-POLICY-SELECT.md`"
new = ("- **artifact:** docs/FINDING-POLICY-SELECT.md@вердикт и что не доказано, "
       "docs/PREREG-POLICY-SELECT.md@плечи и прогнозы, "
       "core/tests/policy_select.rs@6 тестов, 32 сида \u00d7 300 шагов на плечо")
n = s.count(old)
assert n == 1, "matches: %d" % n
io.open(p, "w", encoding="utf-8").write(s.replace(old, new))
print("artifact fixed")
