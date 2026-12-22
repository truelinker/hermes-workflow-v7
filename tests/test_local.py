import unittest, json, tempfile, subprocess
from pathlib import Path
import local


class LocalRun(unittest.TestCase):
    def test_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "example"
            local.run(repo, local.example, None)
            log = subprocess.check_output(
                ["git", "-C", repo, "log", "--merges", "--oneline"], text=True
            )
            self.assertEqual(len(log.splitlines()), len(local.example))
            events = [
                json.loads(line)
                for line in (repo / ".git/events.jsonl").read_text().splitlines()
            ]
            self.assertIn("reject", [e["action"] for e in events])
            self.assertEqual(events[-1]["action"], "complete")
            with self.assertRaises(FileExistsError):
                local.run(repo, local.example, None)

    def test_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "example"
            with self.assertRaises(ValueError):
                local.run(repo, local.example, lambda prompt: ["untrusted"])
            self.assertEqual(
                subprocess.check_output(
                    ["git", "-C", repo, "rev-list", "--count", "main"], text=True
                ).strip(),
                "1",
            )

    def test_no_writes_on_bad_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                local.run(
                    Path(tmp) / "output",
                    [dict(local.example[0], name="../escape")],
                    None,
                )
            self.assertFalse((Path(tmp) / "escape.py").exists())

    def test_profile_review_veto(self):
        from unittest.mock import patch

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(local, "ask", return_value={"approve": False}) as ask,
        ):
            repo = Path(tmp) / "lab"
            with self.assertRaises(RuntimeError):
                local.run(repo, local.example, None, ("pm", "worker", "monitor"))
            self.assertEqual(ask.call_args.args[0], "pm")
            self.assertEqual(
                subprocess.check_output(
                    ["git", "-C", repo, "rev-list", "--count", "main"], text=True
                ).strip(),
                "1",
            )
