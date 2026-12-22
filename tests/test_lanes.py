import unittest
import pocket_lanes as l


class Layout(unittest.TestCase):
    def test_parent(self):
        p = {"PS-010": 40, "PS-010b": 41, "PS-008": 38}
        self.assertEqual(l.parent("PS-010bc", p), 41)
        self.assertEqual(l.parent("PS-008a", p), 38)
        with self.assertRaises(ValueError):
            l.parent("PS-099", p)

    def test_root(self):
        t = {
            "PS-008": {},
            "PS-008a": {"superseded": True},
            "PS-008ac": {"depth": 1},
            "PS-008c": {"depth": 0},
        }
        self.assertEqual(l.root("PS-008ac", t), "PS-008a")
        self.assertEqual(l.root("PS-008c", t), "PS-008c")
        self.assertEqual(l.root("PS-008as1", t), "PS-008as1")

    def test_gate(self):
        self.assertEqual(l.gate("Done", False, ["Done"]), "Review")
        self.assertEqual(l.gate("Done", True, ["Review"]), "Review")
        self.assertEqual(l.gate("Done", True, ["Done"]), "Done")

    def test_merge(self):
        from pocket_merge import eligible

        sha = "a" * 40
        base = "b" * 40
        pr = dict(
            user=dict(login="qwen4-worker"),
            state="open",
            mergeable=True,
            draft=False,
            base=dict(ref="main", sha=base),
            head=dict(sha=sha, repo=dict(full_name="example/PocketShell")),
        )
        reviews = [
            dict(
                user=dict(login="pm"), state="APPROVED", commit_id=sha, dismissed=False
            )
        ]
        self.assertTrue(eligible(pr, reviews, {sha}, base))
        self.assertFalse(eligible(pr, [], {sha}, base))
        self.assertFalse(eligible(pr, reviews, {sha}, sha))
        self.assertFalse(eligible(pr, reviews, set(), base))
        self.assertFalse(
            eligible(dict(pr, user=dict(login="pm")), reviews, {sha}, base)
        )
        self.assertFalse(eligible(pr, [dict(reviews[0], commit_id=base)], {sha}, base))
