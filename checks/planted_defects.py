"""Planted defects: the checks must fail when they should.

A check that cannot fail is not a check. This script plants each defect in a copy of the tree,
runs the corresponding checker and requires a non-zero exit.

B9 (PLAN-AUDIT-MERGE-2026-11-30): this file is also the scenario registry of
the periodic gate recall exam. `checks/gate_recall_exam.py` imports SCENARIOS
from here and plants each paid-lesson defect class into the live tree
(byte-exact backup/restore, fail-closed count==1 anchors, refusal on a dirty
target). The three kg tests below stay the kg arm; `main()` is unchanged --
run it by hand when the kg tree is quiet.
"""
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(args, cwd=ROOT):
    return subprocess.run(args, cwd=str(cwd), capture_output=True, text=True)


def test_finding_prefix():
    sys.path.insert(0, str(ROOT / 'kg'))
    import kg  # noqa: E402
    nodes = [{"id": "T-1", "kind": "claim", "evidence": [{"kind": "result", "ref": "FINDING-14"}]}]
    _, unresolved = kg.resolve_refs(nodes)
    bad = bool(unresolved)
    nodes2 = [{"id": "T-2", "kind": "claim", "evidence": [{"kind": "result", "ref": "FINDING-320"}]}]
    _, unresolved2 = kg.resolve_refs(nodes2)
    good = not unresolved2
    print("  FINDING-14 не разрешается:", "ok" if bad else "ПРОВАЛ (нашёлся префикс)")
    print("  FINDING-320 разрешается:", "ok" if good else "ПРОВАЛ")
    return bad and good


def test_regress_content():
    claims = ROOT / 'kg' / 'claims.jsonl'
    backup = claims.read_text(encoding='utf-8')
    try:
        lines = backup.splitlines()
        node = json.loads(lines[0])
        node['text'] = node['text'] + ' (подложенная правка)'
        lines[0] = json.dumps(node, ensure_ascii=False)
        claims.write_text("\n".join(lines) + "\n", encoding='utf-8')
        subprocess.run(['python3', 'kg/migrate.py'], cwd=str(ROOT), capture_output=True)
        subprocess.run(['python3', 'kg/kg.py', 'build'], cwd=str(ROOT), capture_output=True)
        # now the generated file agrees with the corpus; the committed one does not
        subprocess.run(['git', 'checkout', '--', 'kg/nodes.jsonl'], cwd=str(ROOT), capture_output=True)
        r = run(['python3', 'kg/regress.py'])
        ok = r.returncode != 0 and 'содержимому' in r.stdout
        print("  подложенная правка текста ловится:", "ok" if ok else "ПРОВАЛ")
        return ok
    finally:
        claims.write_text(backup, encoding='utf-8')
        subprocess.run(['python3', 'kg/migrate.py'], cwd=str(ROOT), capture_output=True)
        subprocess.run(['python3', 'kg/kg.py', 'build'], cwd=str(ROOT), capture_output=True)


def test_refs_in_gate():
    claims = ROOT / 'kg' / 'claims.jsonl'
    backup = claims.read_text(encoding='utf-8')
    try:
        lines = backup.splitlines()
        node = json.loads(lines[0])
        node.setdefault('evidence', []).append({"kind": "result", "ref": "FINDING-999-missing", "strength": "weak"})
        node['evidence'].append({"kind": "result", "ref": "docs/НЕТ-ТАКОГО.md", "strength": "weak"})
        lines[0] = json.dumps(node, ensure_ascii=False)
        claims.write_text("\n".join(lines) + "\n", encoding='utf-8')
        subprocess.run(['python3', 'kg/migrate.py'], cwd=str(ROOT), capture_output=True)
        subprocess.run(['python3', 'kg/kg.py', 'build'], cwd=str(ROOT), capture_output=True)
        r = run(['python3', 'kg/kg.py', 'check', '--refs'])
        ok = r.returncode != 0
        print("  битая ссылка при check --refs:", "ok" if ok else "ПРОВАЛ (код 0)")
        return ok
    finally:
        claims.write_text(backup, encoding='utf-8')
        subprocess.run(['python3', 'kg/migrate.py'], cwd=str(ROOT), capture_output=True)
        subprocess.run(['python3', 'kg/kg.py', 'build'], cwd=str(ROOT), capture_output=True)


# ---------------------------------------------------------------------------
# B9: the scenario registry of the periodic gate recall exam.
# Each entry plants ONE paid-lesson defect class into the live tree and names
# the checker(s) that must go red. The exam driver is checks/gate_recall_exam.py.

def _eol(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def read_target(root, target: str) -> str:
    path = pathlib.Path(root) / target
    with path.open("r", encoding="utf-8", newline="") as f:
        return f.read()


def plant_text(root, target: str, original: str, edits=None, append=None) -> None:
    """Write the planted version of `target`.

    Fail-closed: EVERY anchor must occur exactly once in `original` before
    anything is written; the write keeps the file's own line endings
    (newline=""). After writing, each replacement is verified present.
    """
    if not edits and append is None:
        raise SystemExit(f"scenario for {target} has no plant")
    text = original
    for old, _new in edits or []:
        count = text.count(old)
        if count != 1:
            raise SystemExit(
                f"anchor not unique in {target} (count {count}): {old[:60]!r}")
    for old, new in edits or []:
        text = text.replace(old, new, 1)
        if new and new not in text:
            raise SystemExit(f"plant not verifiable in {target}: {new[:60]!r}")
    if append is not None:
        if text and not text.endswith("\n"):
            text += _eol(text)
        text += append
    path = pathlib.Path(root) / target
    with path.open("w", encoding="utf-8", newline="") as f:
        f.write(text)


def restore_target(root, target: str, original: str) -> None:
    path = pathlib.Path(root) / target
    with path.open("w", encoding="utf-8", newline="") as f:
        f.write(original)
    with path.open("r", encoding="utf-8", newline="") as f:
        if f.read() != original:
            raise SystemExit(f"restore did not round-trip: {target}")


SCENARIOS = [
    {
        "cls": "«отмывание энергии» (A1)",
        "section": "test",
        "target": "core/src/organ.rs",
        "scenario": "guard отрицательного баланса в Part::step отключён: запрос ремонта снова отмывает отрицательный баланс в ноль и прячет смерть",
        "edits": [(
            "        if *energy <= 0.0 {\n            return 0.0;\n        }",
            "        if *energy <= f64::NEG_INFINITY {\n            return 0.0;\n        }",
        )],
        "checkers": [["cargo", "test", "--release", "--lib",
                      "negative_energy_cannot_be_erased_by_a_repair_request"]],
        "cwd": "core",
        "must_catch": True,
    },
    {
        "cls": "«тавтология как закон» (A4)",
        "section": "lean",
        "target": "laws/Medium/Learning.lean",
        "scenario": "в корпус законов подложена теорема-пересказ (h : p) : p := h",
        "append": (
            "\n-- gate_recall_exam (B9): planted identity theorem, restored by the exam\n"
            "theorem gate_recall_planted_identity (p : Prop) (h : p) : p := h\n"
        ),
        "checkers": [["python3", "checks/lean_tautology.py"]],
        "cwd": ".",
        "must_catch": True,
    },
    {
        "cls": "«provenance-by-label» (B4)",
        "section": "test",
        "target": "core/src/trace.rs",
        "scenario": "экспорт игнорирует запрошенный stride и пишет каждый кадр; ярлык export_every при этом не меняется",
        "edits": [(
            "        if life.step() % every == 0 {",
            "        if life.step() % every == 0 || life.step() % 1 == 0 {",
        )],
        "checkers": [["cargo", "test", "--release", "--test", "every_invariance"]],
        "cwd": "core",
        "must_catch": True,
    },
    {
        "cls": "«order-identity»",
        "section": "test",
        "target": "core/src/life.rs",
        "scenario": "порядок look/eat не доходит до динамики: обе настройки мира дают одну и ту же траекторию",
        "edits": [(
            "self.world.look_order == LookOrder::EatThenLook",
            "false /* gate_recall_exam: the order does not reach the dynamics */",
        )],
        "checkers": [["cargo", "test", "--release", "--test", "look_order"]],
        "cwd": "core",
        "must_catch": True,
    },
    {
        "cls": "«вместимость читает свой вход» (PROTOCOL §19)",
        "section": "test",
        "target": "core/src/organism.rs",
        "scenario": "зажим ёмкости возвращён на историческое место (сразу после дохода, до содержания): цена снова стирается зажимом",
        "edits": [
            (
                "        let taken = resource.max(0.0).min(world.income);\n        self.energy += taken;",
                "        let taken = resource.max(0.0).min(world.income);\n        self.energy += taken;\n        self.energy = self.energy.min(world.capacity).max(0.0);",
            ),
            (
                "        // 5. The cap is applied last, so that it limits what is held and not\n        //    what is paid.\n        self.energy = self.energy.min(world.capacity).max(0.0);",
                "        // 5. gate_recall_exam: the historical cap position (PROTOCOL §19).",
            ),
        ],
        "checkers": [["cargo", "test", "--release", "--test", "cap_erasure"]],
        "cwd": "core",
        "must_catch": True,
    },
    {
        "cls": "«верное число по неверной причине»",
        "section": "lean",
        "target": "laws/Medium/Budget.lean",
        "scenario": "мутация формулировки (≤ -> <): число в документах не меняется, имя теоремы то же",
        "edits": [(
            "T ^ 2 / (d : ℝ) ≤ ∑ k ∈ Finset.range d, (B k) ^ 2",
            "T ^ 2 / (d : ℝ) < ∑ k ∈ Finset.range d, (B k) ^ 2",
        )],
        "checkers": [
            ["python3", "checks/lean_refs.py"],
            ["python3", "checks/doc_numbers.py"],
        ],
        "cwd": ".",
        "must_catch": False,
        "gap_note": "дешёвый слой (lean_refs, doc_numbers) мутацию формулировки не видит; не-компилируемые мутации ловит lean-секция (lake build), компилируемые (ослабить формулировку, добавить гипотезу) не защищены ничем — кандидат cargo-mutants lab-задачи (PLAN-AUDIT-MERGE B9, опционально)",
    },
    {
        "cls": "«подмена контраста» (A6)",
        "section": "exp",
        "target": "docs/FINDING-EXP-2026-4106.md",
        "scenario": "точный контраст заменён на расплывчатое «продлевает жизнь; позднее — нет»",
        "edits": [(
            "**Слону:** в данной wear-erase/R-модели раннее стирание износа (t=221) даёт контраст T90 относительно base\n+25.8333 такта [14.4146, 45.1687] (направленный p=0.00049975); это не общий вывод о продлении жизни.",
            "**Слону:** раннее стирание износа продлевает жизнь; позднее — нет.",
        )],
        "checkers": [
            ["python3", "checks/doc_numbers.py"],
            ["python3", "checks/paper_claims.py"],
        ],
        "cwd": ".",
        "must_catch": False,
        "gap_note": "формулировки FINDING-документов ни один чек не читает (paper_claims следит только за PAPER-draft); защита класса сегодня — DEC владельца; кандидат на будущий чек формулировок",
    },
    {
        "cls": "«молчаливая деградация» (A3)",
        "section": "build",
        "target": "core/build.rs",
        "scenario": "провал конструкторного gcc снова warning вместо abort: поломанный мост собирается молча",
        "edits": [(
            "        Ok(o) => panic!(\n            \"gcc (with constructor) failed (exit {}): {}\",\n            o.status,\n            String::from_utf8_lossy(&o.stderr)\n        ),",
            "        Ok(_o) => {\n            println!(\"cargo:warning=gcc (with constructor) failed (gate_recall_exam)\");\n        }",
        )],
        "checkers": [["bash", "checks/lean_build_constructor_fail_closed.sh"]],
        "cwd": ".",
        "timeout": 1200,
        "must_catch": True,
    },
]


def main():
    print("подложенные дефекты:")
    results = [test_finding_prefix(), test_regress_content(), test_refs_in_gate()]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
