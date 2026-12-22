import unittest, pocket_merge as m


class Owner(unittest.TestCase):
    def test_owner(self):
        rev = dict(
            user=dict(login="example"),
            state="APPROVED",
            commit_id="a" * 40,
            dismissed=False,
        )
        self.assertTrue(m.owner_ok([rev], "a" * 40))
        for r in [
            [],
            [dict(rev, dismissed=True)],
            [dict(rev, user=dict(login="pm"))],
            [dict(rev, commit_id="b" * 40)],
            [rev, dict(rev, state="REQUEST_CHANGES")],
        ]:
            self.assertFalse(m.owner_ok(r, "a" * 40))
