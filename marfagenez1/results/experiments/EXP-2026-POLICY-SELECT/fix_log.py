import io

p = "docs/agent/AGENT_LOG.md"
s = io.open(p, encoding="utf-8").read()

pairs = [
    ("исправлено плечом с\nоборотом (≈2500 рождений и смертей)",
     "исправлено плечом с\nоборотом (≈2000–2600 рождений и столько же смертей за прогон)"),
    ("пре-существующий `births.rs::a_child_gets_the_parents_cell_\nand_the_parents_policy`",
     "пре-существующий\n`births.rs::a_child_gets_the_parents_cell_and_the_parents_policy`"),
]
for old, new in pairs:
    n = s.count(old)
    assert n == 1, "matches %d for %r" % (n, old[:40])
    s = s.replace(old, new)
io.open(p, "w", encoding="utf-8").write(s)
print("log polished")
