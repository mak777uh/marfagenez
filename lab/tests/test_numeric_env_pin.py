"""P-147 / X2: контракт прибора `checks/numeric_env_pin.py`.

Дефект, который эти тесты держат: артефакт `SUB-EXP-2026-4117-1` воспроизводится
только при запиненных потоках BLAS, а записано это не было. Правило, которое
теперь проверяется прибором: если драйвер сдачи импортирует numpy/scipy, то
`environment.json` этой сдачи обязан содержать OMP_NUM_THREADS,
OPENBLAS_NUM_THREADS и MKL_NUM_THREADS (и версию импортированной библиотеки).

Четыре кейса названы по поведению, которое можно было сломать молча:

  1. поля на месте                        -> clean, rc=0
  2. поля нет                             -> отказ С ИМЕНЕМ ПОЛЯ и путём драйвера
  3. драйвер numpy не импортирует         -> not_applicable, rc=0
  4. пустой environment.json               -> отказ

Плюс две пробы на границы, которые легко потерять: отсутствующий
`environment.json` — тоже отказ (а не «поля пустые, значит чисто»), и манифест
решает, какие `*.py` считать драйверами (иначе копия теории в `raw/` заставила
бы пинить потоки у сдачи, которая numpy не зовёт). И один тест на CLI: счёт
проверенных сдач печатает сам прибор — иначе секция гейта зеленеет, не сказав,
сколько сдач она посмотрела.

Дерево читается только в тесте CLI и только во временной копии: остальные тесты
строят фикстуры в `tempfile.mkdtemp` и удаляют их в `tearDown`.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = REPO / "checks" / "numeric_env_pin.py"
SPEC = importlib.util.spec_from_file_location("numeric_env_pin", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
pin = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pin)

FULL_ENV = {
    "OMP_NUM_THREADS": "1",
    "OPENBLAS_NUM_THREADS": "1",
    "MKL_NUM_THREADS": "1",
    "numpy": "2.5.5",
    "scipy": "1.16.3",
}
NUMPY_DRIVER = "import json\nimport numpy as np\nfrom scipy.linalg import eig\n"
PLAIN_DRIVER = "import json\nprint(json.dumps({}))\n"


class NumericEnvPinTest(unittest.TestCase):
    """Фикстура: одна сдача EXP-TEST-0001 под временным корнем."""

    def setUp(self) -> None:
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="numeric_env_pin_test_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.sub = self.tmp / "results" / "experiments" / "EXP-TEST-0001"
        self.sub.mkdir(parents=True)

    # -- строители фикстуры ------------------------------------------------
    def write(self, rel: str, text: str) -> pathlib.Path:
        path = self.sub / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def manifest(self, *paths: str) -> None:
        self.write("submission.json", json.dumps(
            {"schema": "submission/v1",
             "artifacts": [{"path": p} for p in paths]}))

    def checked_by_manifest(self, driver: str = "raw/driver.py") -> None:
        """Сдача с манифестом и одним драйвером внутри своего каталога."""
        self.manifest(f"results/experiments/EXP-TEST-0001/{driver}")

    def run_tree(self, debt=frozenset(), strict: bool = False,
                 reasons=None) -> dict:
        return pin.check_tree(self.tmp, debt=debt, strict=strict, reasons=reasons)

    def unit(self, stats: dict) -> dict:
        return stats["units"][0]

    # -- 1: поля на месте ---------------------------------------------------
    def test_fields_present_passes(self) -> None:
        self.write("raw/driver.py", NUMPY_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", json.dumps(FULL_ENV))
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 0)
        self.assertEqual(self.unit(stats)["status"], "clean")
        self.assertEqual(stats["checked"], 1)
        self.assertEqual(stats["not_applicable"], 0)
        self.assertEqual(stats["defects"], [])

    # -- 2: поля нет --------------------------------------------------------
    def test_missing_field_is_refused_with_its_name(self) -> None:
        self.write("raw/driver.py", NUMPY_DRIVER)
        self.checked_by_manifest()
        rest = {k: v for k, v in FULL_ENV.items() if k != "MKL_NUM_THREADS"}
        self.write("environment.json", json.dumps(rest))
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 1)
        entry = self.unit(stats)
        self.assertEqual(entry["status"], "defect")
        self.assertEqual(entry["missing"], ["MKL_NUM_THREADS"])
        line = pin.defect_line(entry)
        # отказ обязан быть адресным: имя поля И путь драйвера
        self.assertIn("MKL_NUM_THREADS", line)
        self.assertIn("results/experiments/EXP-TEST-0001/raw/driver.py", line)
        # имя поля, которое НА МЕСТЕ, в отказе не появляется
        self.assertNotIn("OMP_NUM_THREADS", line)

    # -- 3: numpy не импортируется -----------------------------------------
    def test_driver_without_numpy_is_not_applicable(self) -> None:
        self.write("raw/driver.py", PLAIN_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", "{}")   # пустой, но правила нет — не дефект
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 0)
        self.assertEqual(self.unit(stats)["status"], "not_applicable")
        self.assertEqual(stats["checked"], 0)
        self.assertEqual(stats["not_applicable"], 1)

    # -- 4: пустой environment.json ----------------------------------------
    def test_empty_environment_json_is_refused(self) -> None:
        self.write("raw/driver.py", NUMPY_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", "{}")
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 1)
        entry = self.unit(stats)
        self.assertEqual(entry["status"], "defect")
        line = pin.defect_line(entry)
        self.assertIn("OMP_NUM_THREADS", line)
        self.assertIn("raw/driver.py", line)

    def test_zero_byte_environment_json_is_refused(self) -> None:
        self.write("raw/driver.py", NUMPY_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", "")
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 1)
        self.assertEqual(self.unit(stats)["status"], "defect")
        self.assertTrue(any("пустой" in note for note in self.unit(stats)["notes"]))

    def test_missing_environment_json_is_refused(self) -> None:
        self.write("raw/driver.py", NUMPY_DRIVER)
        self.checked_by_manifest()
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 1)
        self.assertTrue(any("нет файла" in note for note in self.unit(stats)["notes"]))

    # -- границы ------------------------------------------------------------
    def test_manifest_decides_which_py_files_are_drivers(self) -> None:
        # названный драйвер numpy не зовёт, а копия теории рядом — зовёт:
        # пинить потоки обязана сдача, чей ДРАЙВЕР зависит от BLAS, а не та,
        # у которой в raw/ лежит чужая копия.
        self.write("raw/driver.py", PLAIN_DRIVER)
        self.write("raw/theory_copy.py", NUMPY_DRIVER)
        self.checked_by_manifest("raw/driver.py")
        self.write("environment.json", "{}")
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 0)
        self.assertEqual(self.unit(stats)["status"], "not_applicable")

    def test_version_field_accepted_in_two_spellings(self) -> None:
        self.write("raw/driver.py", "import numpy\n")
        self.checked_by_manifest()
        env = {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
               "MKL_NUM_THREADS": "1", "numpy_version": "2.5.5"}
        self.write("environment.json", json.dumps(env))
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 0)
        self.assertEqual(self.unit(stats)["status"], "clean")

    def test_debt_is_warn_for_named_submission_and_red_for_new_one(self) -> None:
        self.write("raw/driver.py", NUMPY_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", "{}")
        debt = frozenset({"EXP-TEST-0001"})
        reasons = {"EXP-TEST-0001": "влита до пина; владелец experiments"}

        named = self.run_tree(debt=debt, reasons=reasons)
        self.assertEqual(pin.report_silent(named), 0)
        self.assertEqual([e["name"] for e in named["debt"]], ["EXP-TEST-0001"])
        self.assertEqual(named["defects"], [])

        unnamed = self.run_tree(debt=frozenset(), reasons=reasons)
        self.assertEqual(pin.report_silent(unnamed), 1)
        self.assertEqual(unnamed["debt"], [])

        strict = self.run_tree(debt=debt, reasons=reasons, strict=True)
        self.assertEqual(pin.report_silent(strict), 1)

    # -- P-163: долг без причины — не долг (fail-closed) --------------------
    def test_debt_without_reason_is_red(self) -> None:
        self.write("raw/driver.py", NUMPY_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", "{}")
        stats = self.run_tree(debt=frozenset({"EXP-TEST-0001"}), reasons={})
        self.assertEqual(pin.report_silent(stats), 1)
        self.assertEqual(stats["debt_unexplained"], ["EXP-TEST-0001"])
        self.assertEqual(stats["debt"], [])
        out = pin.report_text(stats)
        self.assertIn("долг без причины", out)
        self.assertIn("обязательн", out)

    def test_debt_reason_is_printed_next_to_the_name(self) -> None:
        self.write("raw/driver.py", NUMPY_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", "{}")
        reason = "влита до пина; владелец experiments; без пина не принимается"
        stats = self.run_tree(debt=frozenset({"EXP-TEST-0001"}),
                              reasons={"EXP-TEST-0001": reason})
        out = pin.report_text(stats)
        self.assertIn("причина: " + reason, out)
        self.assertIn("причина и владелец есть у 1", out)
        self.assertNotIn("долг без причины", out)

    def test_clean_submission_with_unexplained_debt_is_red(self) -> None:
        # пины на месте, но имя в DEBT без причины — это ошибка конфигурации,
        # а не свойство сдачи: «решено не смотреть» без «почему» не проходит.
        self.write("raw/driver.py", NUMPY_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", json.dumps(FULL_ENV))
        stats = self.run_tree(debt=frozenset({"EXP-TEST-0001"}), reasons={})
        self.assertEqual(pin.report_silent(stats), 1)
        self.assertIn("EXP-TEST-0001", pin.report_text(stats))

    def test_reason_without_debt_name_is_note_only(self) -> None:
        self.write("raw/driver.py", NUMPY_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", json.dumps(FULL_ENV))
        stats = self.run_tree(debt=frozenset(),
                              reasons={"EXP-TEST-9999": "мёртвая причина"})
        self.assertEqual(pin.report_silent(stats), 0)
        out = pin.report_text(stats)
        self.assertIn("NOTE EXP-TEST-9999", out)
        self.assertIn("мёртвая строка", out)

    # -- CLI: счёт проверенных сдач печатает прибор -------------------------
    def test_cli_reports_number_of_checked_submissions(self) -> None:
        self.write("raw/driver.py", NUMPY_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", json.dumps(FULL_ENV))
        out = subprocess.run(
            [sys.executable, str(SCRIPT), "--check", "--root", str(self.tmp)],
            capture_output=True, text=True, check=False)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("проверено 1", out.stdout)
        self.assertIn("зелено", out.stdout)

    def test_cli_red_on_copy_without_pin(self) -> None:
        self.write("raw/driver.py", NUMPY_DRIVER)
        self.checked_by_manifest()
        env = {k: v for k, v in FULL_ENV.items() if k != "OPENBLAS_NUM_THREADS"}
        self.write("environment.json", json.dumps(env))
        out = subprocess.run(
            [sys.executable, str(SCRIPT), "--check", "--root", str(self.tmp)],
            capture_output=True, text=True, check=False)
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn("OPENBLAS_NUM_THREADS", out.stdout)
        self.assertIn("raw/driver.py", out.stdout)


if __name__ == "__main__":
    unittest.main()
