import unittest, pocket as p
from unittest.mock import patch


class Replan(unittest.TestCase):
    def test_release(self):
        for status in ["running", "ready", "done"]:
            m = dict(id="t", depth=2)
            s = dict(active="PS-201ccc", tasks={"PS-201ccc": m}, pending=[])
            with patch.object(
                p, "pulse", return_value=[0, status, 0, 0, 0, None, None]
            ):
                if status != "done":
                    with self.assertRaises(ValueError):
                        p.replan(
                            s, "PS-201ccc", "focus rejected; split guard and focus"
                        )
                    self.assertTrue(s["active"])
                    continue
                p.replan(s, "PS-201ccc", "focus rejected; split guard and focus")
                self.assertIsNone(s["active"])
                self.assertIn("replan", m)
                self.assertFalse(m.get("accepted"))
                self.assertFalse(m.get("superseded"))
                with self.assertRaises(ValueError):
                    p.replan(s, "PS-201ccc", "duplicate")
