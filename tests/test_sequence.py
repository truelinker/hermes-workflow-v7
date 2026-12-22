import unittest, pocket as p, roadmap as r
from unittest.mock import patch


class Sequence(unittest.TestCase):
    def test_order(self):
        board = {k: "Done" for _, k, *_ in r.plan}
        board.update(
            {
                "PS-007": "Waiting",
                "PS-008": "Review",
                "PS-012": "Waiting",
                "PS-201": "Waiting",
            }
        )
        self.assertEqual(p.next_feature(board, {}), "PS-007")
        board["PS-007"] = "Done"
        self.assertEqual(p.next_feature(board, {}), "PS-008")
        board["PS-008"] = "Done"
        self.assertEqual(p.next_feature(board, {}), "PS-012")
        board["PS-012"] = "Done"
        self.assertEqual(p.next_feature(board, {}), "PS-201")
        self.assertEqual(
            p.next_feature(board, {"PS-007": {"lane": "Review"}}), "PS-007"
        )

    def test_block_before_create(self):
        with (
            patch.object(p, "current_feature", return_value="PS-007"),
            patch.object(p, "kb") as kb,
        ):
            for ref in ("PS-008e", "PS-201d", "PS-301a", "PS-999"):
                with self.assertRaisesRegex(ValueError, "PS-007"):
                    p.enqueue({"tasks": {}}, ref, "test", [])
            kb.assert_not_called()

    def test_longest(self):
        self.assertEqual(p.feature("PS-010bc"), "PS-010b")
        self.assertEqual(p.feature("PS-007fc"), "PS-007")

    def test_complete(self):
        self.assertIsNone(p.next_feature({k: "Done" for _, k, *_ in r.plan}, {}))
