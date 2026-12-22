import unittest, subprocess, services
from unittest.mock import patch

route = "9443/api/v1/repos/example/PocketShell/pulls?state=all&limit=50"


class PullRead(unittest.TestCase):
    def test_partial_timeout(self):
        with patch.object(
            subprocess,
            "check_output",
            side_effect=[
                subprocess.CalledProcessError(28, "curl", output=b"[{"),
                b"[]",
            ],
        ) as call:
            self.assertEqual(services.request(route, "dummy"), [])
            self.assertEqual(call.call_count, 2)
            cmd = call.call_args.args[0]
            self.assertEqual(cmd[cmd.index("--max-time") + 1], "30")

    def test_fail_closed(self):
        for code, payload, count in [
            (28, None, 2),
            (22, None, 1),
            (28, {"title": "test"}, 1),
        ]:
            with patch.object(
                subprocess,
                "check_output",
                side_effect=subprocess.CalledProcessError(code, "curl"),
            ) as call:
                with self.assertRaises(subprocess.CalledProcessError):
                    services.request(route, "dummy", payload)
                self.assertEqual(call.call_count, count)
