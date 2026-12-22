import unittest, tempfile, pathlib, io, contextlib, json
from unittest.mock import patch
import watchdesk as w


class FeatureAge(unittest.TestCase):
    def test_merges_do_not_restart_clock(self):
        b = dict(feature="PS-206", phase="plan", worker="idle", ref=None, tid=None)
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(w, "D", pathlib.Path(tmp)),
            patch.object(w, "snapshot", return_value=b),
        ):

            def cycle(t):
                b.update(main=str(t), checkpoint=str(t), open=[t])
                with (
                    patch.object(w.time, "time", return_value=t),
                    contextlib.redirect_stdout(io.StringIO()) as out,
                ):
                    w.check()
                return json.loads(out.getvalue())

            for t in (100, 1300, 2500, 3699):
                self.assertFalse(cycle(t)["inquiry"])
            i = cycle(3700)["inquiry"]
            self.assertEqual(i.get("owner"), "PM")
            self.assertEqual(cycle(4900)["followup"], "escalate")
            self.assertEqual(w.read("inquiry"), i)
            w.save("reply", dict(id=i["id"], status="fixed", at=5000))
            self.assertFalse(cycle(6100)["inquiry"])
            self.assertNotEqual(cycle(7300)["inquiry"]["id"], i["id"])
            b["feature"] = "PS-207"
            self.assertFalse(cycle(8500)["inquiry"])
            self.assertEqual(cycle(9700)["feature_age_seconds"], 1200)
            b["phase"] = "complete"
            self.assertFalse(cycle(12100)["inquiry"])
