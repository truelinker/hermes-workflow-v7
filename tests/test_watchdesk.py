import unittest, watchdesk as w


class Monitor(unittest.TestCase):
    def test_compare(self):
        a = dict(
            feature="PS-202",
            main="a",
            checkpoint="b",
            ref="PS-202k",
            worker="done",
            phase="plan",
            merged=4,
            done=10,
            open=[],
        )
        self.assertEqual(w.decide(None, a, 0), "baseline")
        self.assertEqual(w.decide(a, a, 1200), "PM")
        self.assertEqual(w.decide(a, a, 60), "early")
        self.assertEqual(w.decide(a, dict(a, main="new"), 1200), "progress")
        self.assertEqual(w.decide(a, dict(a, phase="hold"), 10), "PM")
        self.assertEqual(w.decide(a, dict(a, worker="running"), 1200), "Qwen")
        self.assertEqual(w.decide(a, dict(a, phase="complete"), 1200), "complete")

    def test_inquiry(self):
        i = {"id": "abc", "at": 1, "feature": "PS-202"}
        self.assertEqual(w.follow(i, {}, 1300, "PS-202"), "escalate")
        self.assertEqual(
            w.follow(i, {"id": "abc", "status": "fixed"}, 1300, "PS-202"), "fixed"
        )
        self.assertEqual(w.follow(i, {}, 1300, "PS-203"), "advanced")

    def test_stall_chain(self):
        import tempfile, pathlib, contextlib, io, json, pocket
        from unittest.mock import patch

        b = dict(
            feature="PS-202", phase="plan", worker="idle", ref=None, tid=None, main="a"
        )
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(w, "D", pathlib.Path(tmp)),
            patch.object(w, "snapshot", return_value=b),
            patch.object(w.time, "time", return_value=2400),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            w.save("last", dict(at=1200, data=b))
            w.check()
            i = w.read("inquiry")
            self.assertEqual(i["owner"], "PM")
            w.check()
            self.assertEqual(w.read("inquiry"), i)
            with patch.object(pocket.sp, "run") as run:
                run.return_value.returncode = 1
                self.assertEqual(pocket.tick({"phase": "hold"})["inquiry"], i["id"])
            w.save("reply", dict(id=i["id"], status="fixed", at=2400))
            b["main"] = "b"
            w.save("last", dict(at=1100, data=dict(b, main="a")))
            w.check()
            self.assertFalse(w.read("inquiry"))

    def test_relay(self):
        msg = "**Current status**\n**PM:** test\n**Qwen:** test\n**Blocking:** None"
        self.assertEqual(w.extract("## Response\n\n" + msg), msg)
        self.assertFalse(w.extract("## Response\n\n[SILENT]"))
        self.assertFalse(w.extract("## Response\n\n" + msg + "\nextra"))
