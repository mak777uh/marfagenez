import io

edits = [
    ("docs/agent/BRIEF-LAB-AGENT.md", [
        ("движение, память, дележ; 608 тестов |", "движение, память, дележ; 614 тестов |"),
        ("| дерево | 608 тестов, 404 находки, 4 фигуры,",
         "| дерево | 614 тестов, 405 находок, 4 фигуры,"),
    ]),
    ("docs/plans/PLAN-MASTER-2026-12.md", [
        ("Полный прогон на все 608 тестов", "Полный прогон на все 614 тестов"),
    ]),
]

for path, pairs in edits:
    s = io.open(path, encoding="utf-8").read()
    for old, new in pairs:
        n = s.count(old)
        assert n == 1, "%s: %d matches for %r" % (path, n, old[:50])
        s = s.replace(old, new)
    io.open(path, "w", encoding="utf-8").write(s)
    print("updated", path)
