import unittest, pocket_nas as n


class Coverage(unittest.TestCase):
    def test_replanned(self):
        t = {
            "PS-201ccc": {"replan": {"siblings": []}},
            "PS-201dc": {"accepted": "a" * 40},
            "PS-201fc": {"accepted": "b" * 40},
        }
        stages = {k: "Done" for k in t}
        stages["PS-201ccc"] = "Review"

        def check():
            return n.covered("PS-201ccc", t, stages)

        self.assertFalse(check())
        t["PS-201ccc"]["covered_by"] = ["PS-201dc", "PS-201fc"]
        self.assertTrue(check())
        self.assertNotIn("accepted", t["PS-201ccc"])
        stages["PS-201fc"] = "Review"
        self.assertFalse(check())
        stages["PS-201fc"] = "Done"
        t["PS-201fc"]["superseded"] = True
        self.assertFalse(check())

    def test_unrelated(self):
        self.assertFalse(
            n.covered(
                "PS-201ccc",
                {
                    "PS-201ccc": {
                        "replan": {"siblings": []},
                        "covered_by": ["PS-202a"],
                    },
                    "PS-202a": {"accepted": "a" * 40},
                },
                {"PS-202a": "Done"},
            )
        )
