"""P-147 / X2 и M-143: контракт прибора `checks/numeric_env_pin.py`, два слоя.

Дефект, который эти тесты держат: артефакт `SUB-EXP-2026-4117-1` воспроизводится
только при запиненных потоках BLAS, а записано это не было.

  Первый слой (X2): если драйвер сдачи импортирует numpy/scipy, то
  `environment.json` этой сдачи обязан содержать OMP_NUM_THREADS,
  OPENBLAS_NUM_THREADS и MKL_NUM_THREADS (и версию импортированной библиотеки).

  Второй слой (M-143): и сам драйвер обязан выставить те же три переменные в
  `os.environ` ДО первого импорта numpy/scipy. Манифестная запись говорит,
  каким окружение БЫЛО, и не мешает рантайму гулять: у 4117 без пина 10 из 37
  строк отличаются от артефакта, с пином — 0.

Кейсы названы по поведению, которое можно было сломать молча:

  1. поля на месте                           -> clean, rc=0
  2. поля нет                                -> отказ С ИМЕНЕМ ПОЛЯ и путём драйвера
  3. пин в драйвере ДО импорта               -> clean, rc=0
  4. пин в драйвере ПОСЛЕ импорта            -> отказ со строкой импорта и «пин мимо цели»
  5. пина нет                                -> отказ, названы все три переменные
  6. пин в функции ниже модульного импорта   -> отказ (иначе зелёный на ложном пине)
  7. драйвер numpy не импортирует            -> not_applicable, rc=0
  8. существующий драйвер из долга           -> WARN, rc=0; --strict -> RED
  9. долг по полям не прощает пин (и наоборот) -> RED: два слоя, два списка
 10. копия прибора с выключенным правилом    -> `--selftest` копии краснеет

Десятый кейс — проба на пустоту пробы: правило выключается в КОПИИ файла
(`RULE_DRIVER_PIN = False`), и `--selftest` копии обязан покраснеть. Если он
останется зелёным, значит пробы ничего не проверяют.

Дерево читается только во временной копии (`tempfile.mkdtemp`), которая
удаляется в `tearDown`: на живом дереве тесты не пишут.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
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
#: Драйвер, который пинит потоки ДО импорта: правило второго слоя выполнено.
PINNED_DRIVER = (
    "import os\n"
    "os.environ.setdefault(\"OMP_NUM_THREADS\", \"1\")\n"
    "os.environ.setdefault(\"OPENBLAS_NUM_THREADS\", \"1\")\n"
    "os.environ.setdefault(\"MKL_NUM_THREADS\", \"1\")\n"
    "import numpy as np\n"
    "from scipy.linalg import eig\n"
)
#: Драйвер с numpy/scipy и без пина вовсе.
UNPINNED_DRIVER = "import json\nimport numpy as np\nfrom scipy.linalg import eig\n"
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
        self.manifest(f"results/experiments/{self.sub.name}/{driver}")

    def run_tree(self, debt=frozenset(), strict: bool = False,
                 debt_driver=frozenset()) -> dict:
        return pin.check_tree(self.tmp, debt=debt, strict=strict,
                              debt_driver=debt_driver)

    def unit(self, stats: dict) -> dict:
        return stats["units"][0]

    def lines(self, stats: dict) -> str:
        return "\n".join(pin.layer_lines(self.unit(stats)))

    # -- 1: поля на месте ---------------------------------------------------
    def test_fields_present_passes(self) -> None:
        self.write("raw/driver.py", PINNED_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", json.dumps(FULL_ENV))
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 0)
        self.assertEqual(self.unit(stats)["status"], "clean")
        self.assertEqual(stats["checked"], 1)
        self.assertEqual(stats["not_applicable"], 0)
        self.assertEqual(stats["defects"], [])
        self.assertEqual(self.unit(stats)["pin_defects"], [])

    # -- 2: поля нет --------------------------------------------------------
    def test_missing_field_is_refused_with_its_name(self) -> None:
        self.write("raw/driver.py", PINNED_DRIVER)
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

    # -- 3: пин до импорта --------------------------------------------------
    def test_pin_before_import_is_clean(self) -> None:
        self.write("raw/driver.py", PINNED_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", json.dumps(FULL_ENV))
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 0)
        entry = self.unit(stats)
        self.assertEqual(entry["status"], "clean")
        # пин засчитан ИМЕННО как стоящий до импорта, а не «где-то есть»
        report = pin.driver_pin_report(PINNED_DRIVER)
        self.assertEqual(report["import_line"], 5)
        self.assertEqual(report["missing"], [])
        self.assertEqual(report["pinned"], list(pin.THREAD_FIELDS))
        self.assertEqual(report["late"], [])

    # -- 4: пин после импорта ----------------------------------------------
    def test_pin_after_import_is_refused_with_line_and_names(self) -> None:
        self.write("raw/driver.py",
                   "import numpy as np\n"
                   "import os\n"
                   "os.environ[\"OMP_NUM_THREADS\"] = \"1\"\n"
                   "os.environ[\"OPENBLAS_NUM_THREADS\"] = \"1\"\n"
                   "os.environ[\"MKL_NUM_THREADS\"] = \"1\"\n")
        self.checked_by_manifest()
        self.write("environment.json", json.dumps(FULL_ENV))   # поля на месте!
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 1)
        entry = self.unit(stats)
        self.assertEqual(entry["status"], "defect")
        self.assertEqual(entry["env_missing"], [], "первый слой тут не при чём")
        line = self.lines(stats)
        # адрес: файл драйвера и СТРОКА импорта
        self.assertIn("results/experiments/EXP-TEST-0001/raw/driver.py:1", line)
        # имя, выставленное после импорта, назван отдельно
        self.assertIn("OMP_NUM_THREADS", line)
        self.assertIn("пин мимо цели", line)

    # -- 5: пина нет --------------------------------------------------------
    def test_no_pin_at_all_is_refused(self) -> None:
        self.write("raw/driver.py", UNPINNED_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", json.dumps(FULL_ENV))
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 1)
        entry = self.unit(stats)
        self.assertEqual(entry["status"], "defect")
        self.assertEqual(len(entry["pin_defects"]), 1)
        defect = entry["pin_defects"][0]
        self.assertEqual(defect["driver"], "results/experiments/EXP-TEST-0001/raw/driver.py")
        self.assertEqual(defect["line"], 2)
        self.assertEqual(defect["missing"], list(pin.THREAD_FIELDS))
        line = self.lines(stats)
        for name in pin.THREAD_FIELDS:
            self.assertIn(name, line)
        self.assertIn("raw/driver.py:2", line)

    # -- 6: ложный пин: в функции ниже модульного импорта -------------------
    def test_pin_inside_function_below_import_is_refused(self) -> None:
        # пины стоят в функции, которая вызывается уже ПОСЛЕ импорта numpy:
        # в тексте они левее конца файла, но импорт выполнялся раньше
        self.write("raw/driver.py",
                   "import os\n"
                   "def pin():\n"
                   "    os.environ[\"OMP_NUM_THREADS\"] = \"1\"\n"
                   "    os.environ[\"OPENBLAS_NUM_THREADS\"] = \"1\"\n"
                   "    os.environ[\"MKL_NUM_THREADS\"] = \"1\"\n"
                   "import numpy as np\n"
                   "pin()\n")
        self.checked_by_manifest()
        self.write("environment.json", json.dumps(FULL_ENV))
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 1)
        self.assertEqual(self.unit(stats)["status"], "defect")
        self.assertIn("raw/driver.py:6", self.lines(stats))

    # -- 7: numpy не импортируется -----------------------------------------
    def test_driver_without_numpy_is_not_applicable(self) -> None:
        self.write("raw/driver.py", PLAIN_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", "{}")   # пустой, но правила нет — не дефект
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 0)
        self.assertEqual(self.unit(stats)["status"], "not_applicable")
        self.assertEqual(stats["checked"], 0)
        self.assertEqual(stats["not_applicable"], 1)

    # -- 8: долг: существующий драйвер из DEBT_DRIVER -----------------------
    def test_driver_in_debt_is_warn_and_strict_is_red(self) -> None:
        # имя сдачи ровно то, что стоит в списке долга прибора
        self.sub.rmdir()
        self.sub = self.tmp / "results" / "experiments" / "EXP-2026-4117"
        self.sub.mkdir(parents=True)
        self.assertIn("EXP-2026-4117", pin.DEBT_DRIVER)
        self.write("raw/driver.py", UNPINNED_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", json.dumps(FULL_ENV))   # поля есть, пина нет

        named = self.run_tree(debt=pin.DEBT, debt_driver=pin.DEBT_DRIVER)
        self.assertEqual(pin.report_silent(named), 0, "долг не красит прогон")
        self.assertEqual(self.unit(named)["status"], "debt")
        self.assertEqual(self.unit(named)["debt_layers"], ["driver"])
        self.assertEqual([e["name"] for e in named["debt"]], ["EXP-2026-4117"])
        self.assertEqual(named["defects"], [])
        out = subprocess.run(
            [sys.executable, str(SCRIPT), "--check", "--root", str(self.tmp)],
            capture_output=True, text=True, check=False)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("WARN", out.stdout)
        self.assertIn("EXP-2026-4117", out.stdout)

        strict = self.run_tree(debt=pin.DEBT, debt_driver=pin.DEBT_DRIVER,
                               strict=True)
        self.assertEqual(pin.report_silent(strict), 1, "--strict красит и долг")

        fresh = self.run_tree(debt=frozenset(), debt_driver=frozenset())
        self.assertEqual(pin.report_silent(fresh), 1, "имя не в долге — сразу RED")

    # -- 9: два слоя, два списка долга -------------------------------------
    def test_debt_lists_are_separate(self) -> None:
        # сдача в долге по ПОЛЯМ и с новым дефектом по пину: имя в DEBT
        # отсутствие пина не прощает — иначе один список прикрывал бы два дефекта
        self.write("driver.py", UNPINNED_DRIVER)
        self.write("environment.json", "{}")
        stats = self.run_tree(debt=frozenset({"EXP-TEST-0001"}),
                              debt_driver=frozenset())
        self.assertEqual(pin.report_silent(stats), 1)
        entry = self.unit(stats)
        self.assertEqual(entry["status"], "defect")
        self.assertEqual(entry["debt_layers"], ["environment.json"])
        self.assertEqual(entry["free_layers"], ["driver"])

        # и наоборот: имя в DEBT_DRIVER не прощает отсутствие полей
        stats = self.run_tree(debt=frozenset(),
                              debt_driver=frozenset({"EXP-TEST-0001"}))
        self.assertEqual(pin.report_silent(stats), 1)
        entry = self.unit(stats)
        self.assertEqual(entry["debt_layers"], ["driver"])
        self.assertEqual(entry["free_layers"], ["environment.json"])

    # -- границы ------------------------------------------------------------
    def test_manifest_decides_which_py_files_are_drivers(self) -> None:
        # названный драйвер numpy не зовёт, а копия теории рядом — зовёт:
        # пинить потоки обязана сдача, чей ДРАЙВЕР зависит от BLAS, а не та,
        # у которой в raw/ лежит чужая копия.
        self.write("raw/driver.py", PLAIN_DRIVER)
        self.write("raw/theory_copy.py", UNPINNED_DRIVER)
        self.checked_by_manifest("raw/driver.py")
        self.write("environment.json", "{}")
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 0)
        self.assertEqual(self.unit(stats)["status"], "not_applicable")

    def test_version_field_accepted_in_two_spellings(self) -> None:
        self.write("raw/driver.py", PINNED_DRIVER)
        self.checked_by_manifest()
        env = {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
               "MKL_NUM_THREADS": "1", "numpy_version": "2.5.5",
               "scipy_version": "1.16.3"}
        self.write("environment.json", json.dumps(env))
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 0)
        self.assertEqual(self.unit(stats)["status"], "clean")

    def test_zero_byte_environment_json_is_refused(self) -> None:
        self.write("raw/driver.py", PINNED_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", "")
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 1)
        self.assertEqual(self.unit(stats)["status"], "defect")
        self.assertTrue(any("пустой" in note for note in self.unit(stats)["notes"]))

    def test_missing_environment_json_is_refused(self) -> None:
        self.write("raw/driver.py", PINNED_DRIVER)
        self.checked_by_manifest()
        stats = self.run_tree()
        self.assertEqual(pin.report_silent(stats), 1)
        self.assertTrue(any("нет файла" in note for note in self.unit(stats)["notes"]))

    # -- прямое поведение разбора ------------------------------------------
    def test_driver_pin_report_forms(self) -> None:
        def report(source: str):
            return pin.driver_pin_report(source)

        # three accepted spellings, all before the import
        for source in (
            "import os\n"
            "os.environ[\"OMP_NUM_THREADS\"]=\"1\"\n"
            "os.environ[\"OPENBLAS_NUM_THREADS\"]=\"1\"\n"
            "os.environ[\"MKL_NUM_THREADS\"]=\"1\"\n"
            "import numpy\n",
            "import os\n"
            "os.environ.setdefault(\"OMP_NUM_THREADS\",\"1\")\n"
            "os.environ.setdefault(\"OPENBLAS_NUM_THREADS\",\"1\")\n"
            "os.environ.setdefault(\"MKL_NUM_THREADS\",\"1\")\n"
            "import numpy\n",
            "import os\n"
            "os.environ.update({\"OMP_NUM_THREADS\":\"1\",\"OPENBLAS_NUM_THREADS\":\"1\",\n"
            "                   \"MKL_NUM_THREADS\":\"1\"})\n"
            "from scipy.linalg import eig\n",
        ):
            got = report(source)
            self.assertIsNotNone(got)
            self.assertEqual(got["missing"], [], source)
            self.assertTrue(got["parsed"])

        # нелитеральное имя не засчитывается и называется в примечании
        nonliteral = report(
            "import os\n"
            "for _n in (\"OMP_NUM_THREADS\",):\n"
            "    os.environ[_n] = \"1\"\n"
            "import numpy\n")
        self.assertEqual(nonliteral["missing"], list(pin.THREAD_FIELDS))
        self.assertTrue(any("нелитеральным" in note for note in nonliteral["notes"]))

        # файл без numpy/scipy правилом не покрыт вовсе
        self.assertIsNone(report("import json\nprint(1)\n"))

    # -- CLI: копия без пина в драйвере красная ----------------------------
    def test_cli_red_on_copy_without_driver_pin(self) -> None:
        self.write("raw/driver.py", UNPINNED_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", json.dumps(FULL_ENV))
        out = subprocess.run(
            [sys.executable, str(SCRIPT), "--check", "--root", str(self.tmp)],
            capture_output=True, text=True, check=False)
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn("raw/driver.py:2", out.stdout)
        self.assertIn("OMP_NUM_THREADS", out.stdout)

    def test_cli_green_on_copy_with_driver_pin(self) -> None:
        self.write("raw/driver.py", PINNED_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", json.dumps(FULL_ENV))
        out = subprocess.run(
            [sys.executable, str(SCRIPT), "--check", "--root", str(self.tmp)],
            capture_output=True, text=True, check=False)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("проверено 1", out.stdout)
        self.assertIn("зелено", out.stdout)

    # -- CLI: счёт проверенных сдач печатает прибор -------------------------
    def test_cli_reports_number_of_checked_submissions(self) -> None:
        self.write("raw/driver.py", PINNED_DRIVER)
        self.checked_by_manifest()
        self.write("environment.json", json.dumps(FULL_ENV))
        out = subprocess.run(
            [sys.executable, str(SCRIPT), "--check", "--root", str(self.tmp)],
            capture_output=True, text=True, check=False)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("проверено 1", out.stdout)

    def test_cli_red_on_copy_without_pin(self) -> None:
        self.write("raw/driver.py", PINNED_DRIVER)
        self.checked_by_manifest()
        env = {k: v for k, v in FULL_ENV.items() if k != "OPENBLAS_NUM_THREADS"}
        self.write("environment.json", json.dumps(env))
        out = subprocess.run(
            [sys.executable, str(SCRIPT), "--check", "--root", str(self.tmp)],
            capture_output=True, text=True, check=False)
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn("OPENBLAS_NUM_THREADS", out.stdout)
        self.assertIn("raw/driver.py", out.stdout)

    # -- 10: проба не пустая: правило, выключенное в копии, обязано краснеть -
    def test_selftest_notices_disabled_rule(self) -> None:
        work = pathlib.Path(tempfile.mkdtemp(prefix="numeric_env_pin_copy_"))
        self.addCleanup(shutil.rmtree, work, True)
        original = SCRIPT.read_text(encoding="utf-8")
        anchor = "RULE_DRIVER_PIN = True"
        self.assertIn(anchor, original, "якорь мутации пропал из прибора")

        copy = work / "numeric_env_pin.py"
        copy.write_text(original, encoding="utf-8")

        # 1) копия как есть: проба зелёная (иначе мутация ничего не докажет)
        clean_run = subprocess.run([sys.executable, str(copy), "--selftest"],
                                   capture_output=True, text=True, check=False)
        self.assertEqual(clean_run.returncode, 0, clean_run.stdout + clean_run.stderr)

        # 2) та же копия с выключенным правилом второго слоя: проба обязана
        #    покраснеть, назвав провал, а не пройти пустой
        copy.write_text(original.replace(anchor, "RULE_DRIVER_PIN = False"),
                        encoding="utf-8")
        mutated = subprocess.run([sys.executable, str(copy), "--selftest"],
                                 capture_output=True, text=True, check=False)
        self.assertEqual(mutated.returncode, 1, mutated.stdout + mutated.stderr)
        self.assertIn("SELFTEST FAIL", mutated.stdout)
        self.assertRegex(mutated.stdout, r"SELFTEST FAIL [^\n]*пин")

        # 3) проба не пустая: проб в ней не меньше, чем кейсов в этом файле
        probes = int(re.search(r"--selftest: (\d+) проб", clean_run.stdout).group(1))
        self.assertGreaterEqual(probes, 15, clean_run.stdout)

        # 4) и в самом дереве правило включено
        self.assertTrue(pin.RULE_DRIVER_PIN)


if __name__ == "__main__":
    unittest.main()
