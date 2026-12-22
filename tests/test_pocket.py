import unittest


class Recovery(unittest.TestCase):
    def test_budget(self):
        import pocket

        self.assertEqual(pocket.decision("ready", None, 0, 0, 0), "dispatch")
        self.assertEqual(pocket.decision("running", None, 0, 950, 1), "wait")
        self.assertEqual(pocket.decision("running", None, 0, 950, 500), "inspect")
        self.assertEqual(
            pocket.decision("blocked", "context length exceeded", 0, 120, 90), "split"
        )
        self.assertEqual(pocket.decision("blocked", "timeout", 0, 120, 90), "retry")
        self.assertEqual(pocket.decision("blocked", "timeout", 1, 120, 90), "split")
        self.assertEqual(pocket.decision("blocked", "context", 2, 120, 90), "pm")
        self.assertEqual(pocket.decision("done", None, 0, 0, 0), "review")
        self.assertEqual(pocket.decision("todo", None, 0, 0, 0), "wait")
