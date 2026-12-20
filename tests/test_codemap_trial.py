import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("trial", Path(__file__).parent.parent / "eval/codemap/trial.py")
trial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trial)


class TrialTest(unittest.TestCase):
    def test_named_files_reads_the_last_file_list(self):
        answer = 'First {"files": ["a.ts"]} then\n{"files": ["./src/b.ts", " .github/c.yml "]}'
        self.assertEqual(trial.named_files(answer), ["src/b.ts", ".github/c.yml"])
        self.assertIsNone(trial.named_files("no list here"))

    def test_score(self):
        self.assertEqual(trial.score(["a", "b", "x"], ["a", "b", "c", "d"]),
                         {"recall": 0.5, "precision": 0.667, "f1": 0.571})
        self.assertEqual(trial.score(None, ["a"]), {"recall": 0.0, "precision": 0.0, "f1": 0.0})

    def test_apply_arm(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree, source = Path(tmp, "tree"), Path(tmp, "source")
            (tree / "docs").mkdir(parents=True)
            source.mkdir()
            (tree / "docs/OLD.md").write_text("old")
            (tree / "AGENTS.md").write_text("- keep\n- read docs/OLD.md\n")
            (source / "MAP.md").write_text("map")
            trial.apply_arm(tree, {"remove": ["docs/OLD.md", "missing"], "drop_lines": {"AGENTS.md": "OLD"},
                                   "copy": {"docs/ARCHITECTURE.md": "MAP.md"}, "append": {"AGENTS.md": ["- new"]}}, source)
            self.assertFalse((tree / "docs/OLD.md").exists())
            self.assertEqual((tree / "docs/ARCHITECTURE.md").read_text(), "map")
            self.assertEqual((tree / "AGENTS.md").read_text(), "- keep\n- new\n")


if __name__ == "__main__":
    unittest.main()
