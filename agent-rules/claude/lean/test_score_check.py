"""Pins for score_check.py: each test builds a small git repo and checks one measured part."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import score_check

BLOCK = "\n".join("    total_%d = compute_value(item_%d, rate=%d)" % (i, i, i) for i in range(10))


class Repo:
    def __init__(self):
        self.dir = Path(tempfile.mkdtemp())
        self.git("init", "-q")
        self.git("config", "user.email", "t@t")
        self.git("config", "user.name", "t")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.dir, check=True, capture_output=True)

    def commit(self, files):
        for name, text in files.items():
            path = self.dir / name
            if text is None:
                path.unlink()
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "c", "--allow-empty")
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.dir, capture_output=True, text=True).stdout.strip()


class ScoreCheck(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.base = self.repo.commit({"app.py": "def run(item_0):\n" + BLOCK + "\n    return total_0\n"})

    def score(self, files):
        return score_check.check(self.repo.dir, self.base, self.repo.commit(files))

    @unittest.skipUnless(shutil.which("ruff"), "ruff not installed")
    def test_crammed_code_counts_as_formatted(self):
        r = self.score({"more.py": "a = 1; b = 2; c = 3\n"})
        self.assertEqual(r["size"]["net"], 3)

    def test_deletion_scores_full_size_and_credit(self):
        r = self.score({"app.py": "def run(item_0):\n    return item_0\n"})
        self.assertLess(r["size"]["net"], 0)
        self.assertEqual((r["size"]["points"], r["deletion"]["points"]), (35, 10))

    def test_copy_of_existing_code_is_found(self):
        r = self.score({"copy.py": "def run_again(item_0):\n" + BLOCK + "\n    return total_1\n"})
        self.assertEqual(r["one_owner"]["points"], 0)
        self.assertEqual(r["one_owner"]["copies"][0]["copy_of"], "app.py")

    def test_new_class_and_module_cost_reach(self):
        r = self.score({"models.py": "class Order:\n    pass\n"})
        self.assertEqual(r["reach"]["new"]["class"], ["Order"])
        self.assertEqual(r["reach"]["points"], 5)

    def test_moved_class_is_not_new(self):
        self.base = self.repo.commit({"a.py": "class Order:\n    pass\n"})
        r = self.score({"a.py": None, "b.py": "class Order:\n    pass\n"})
        self.assertEqual(r["reach"]["new"]["class"], [])

    def test_anything_not_source_fails_gate4(self):
        r = self.score({"out.csv": "a,b\n", "scratch/try.py": "x = 1\n", "run_state.json": "{}", "a.pyc": "x"})
        self.assertFalse(r["gate4"]["pass"])
        self.assertEqual(len(r["gate4"]["failures"]), 4)

    def test_config_docs_and_assets_are_source(self):
        r = self.score({"pyproject.toml": "[x]\n", "package.json": "{}", "public/logo.png": "x", "README.md": "x"})
        self.assertTrue(r["gate4"]["pass"])

    def test_repo_declares_its_own_source(self):
        r = self.score({".lean-source": "# fixtures\ntests/fixtures/*\n", "tests/fixtures/po.json": "{}"})
        self.assertTrue(r["gate4"]["pass"])

    def test_secret_fails_gate4_without_printing_it(self):
        fake = "pass" + 'word = "hunter2hunter2"\n'  # built at runtime so this file holds no secret-shaped line
        r = self.score({"cfg.py": fake})
        self.assertEqual(r["gate4"]["failures"], ["possible secret (rule 17): cfg.py:1"])

    @unittest.skipUnless(shutil.which("ruff"), "ruff not installed")
    def test_swallowed_error_is_a_new_habit(self):
        r = self.score({"risky.py": "def f(g):\n    try:\n        return g()\n    except Exception:\n        pass\n"})
        self.assertIn("risky.py: S110 (rule 11)", r["habits"])

    def test_tests_do_not_count_as_product(self):
        r = self.score({"tests/test_app.py": "def test_x():\n    assert True\n"})
        self.assertEqual((r["size"]["net"], r["reach"]["files"]), (0, 0))


if __name__ == "__main__":
    unittest.main()
