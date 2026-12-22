import unittest, pocket


class Rescue(unittest.TestCase):
    def test_idle(self):
        self.assertEqual(pocket.decision("scheduled", None, 0, 1800, 1800), "inspect")
        self.assertEqual(pocket.decision("ready", None, 0, 30, 30), "dispatch")
        self.assertEqual(pocket.decision("running", None, 0, 1201, 0), "inspect")

    def test_nontransient(self):
        self.assertEqual(
            pocket.decision("blocked", "permission denied", 0, 20, 20), "pm"
        )
        self.assertEqual(
            pocket.decision("blocked", "service unavailable", 0, 20, 20), "retry"
        )
