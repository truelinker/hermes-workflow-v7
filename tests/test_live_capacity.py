import unittest, pocket as p
from unittest.mock import patch


class Capacity(unittest.TestCase):
    def test_history_does_not_block(self):
        s = {"tasks": {str(i): {"superseded": True} for i in range(96)}}
        with (
            patch.object(p, "current_feature", return_value="PS-205"),
            patch.object(p, "kb", side_effect=RuntimeError("queue checked")),
        ):
            with self.assertRaisesRegex(RuntimeError, "queue checked"):
                p.enqueue(s, "PS-205ccc", "fix", [], 2)
        self.assertEqual(len(s["tasks"]), 96)

    def test_keep_limits(self):
        for count, depth in [(96, 2), (0, 3)]:
            with self.assertRaises(ValueError):
                p.enqueue(
                    {"tasks": {str(i): {} for i in range(count)}},
                    "PS-205ccc",
                    "fix",
                    [],
                    depth,
                )

    def test_monitor(self):
        s = {"active": None, "pending": [{"ref": "PS-205ccc"}]}
        with patch.object(p, "enqueue", side_effect=ValueError("capacity")):
            self.assertEqual(p.monitor(s)["action"], "dispatch_blocked")
            self.assertEqual(s["pending"][0]["ref"], "PS-205ccc")
