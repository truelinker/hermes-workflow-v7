import unittest, pocket_lanes as l


class Links(unittest.TestCase):
    def test_refs(self):
        keys = ["PS-002", "PS-004", "PS-010", "PS-010b"]
        self.assertEqual(
            l.prkeys("PS-002/004/006: integrate", keys), {"PS-002", "PS-004"}
        )
        self.assertEqual(l.prkeys("PS-010: test", keys), {"PS-010"})
        self.assertEqual(l.prkeys("PS-010bc: test", keys), {"PS-010b"})
        self.assertEqual(l.prkeys("unrelated", keys), set())
