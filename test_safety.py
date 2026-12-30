import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import download
import repair_demo
import watch


class Safety(unittest.TestCase):
    def test_origins(self):
        for address in [
            "https://example.com",
            "https://localhost",
            "file:///tmp",
            "https://a@13.127.46.229",
            watch.LIVE + "?secret=test",
            watch.LIVE + "/extra",
        ]:
            with self.assertRaises(ValueError):
                watch.http_reader(address)

    def test_redirects(self):
        for dest in [
            "http://huggingface.co/x",
            "https://example.com",
            "https://otherhf.co",
        ]:
            with self.assertRaises(ValueError):
                download.TrustedRedirect().redirect_request(
                    None, None, 302, None, None, dest
                )

    def test_http_contract(self):
        with patch("watch.http.client.HTTPSConnection") as conn:
            res = conn.return_value.getresponse.return_value.__enter__.return_value
            read = watch.http_reader(watch.LIVE)
            res.status = 302
            self.assertEqual(read("ready"), "http_302")
            res.status = 200
            res.headers.get_content_type.return_value = "text/html"
            self.assertEqual(read("ready"), "invalid")
            res.headers.get_content_type.return_value = "application/json"
            for data in (b"x" * 65537, b"{", b"null"):
                res.read.return_value = data
                self.assertEqual(read("ready"), "invalid")
            res.read.return_value = b'{"ready":true}'
            self.assertEqual(read("ready"), "ok")

    def test_corrupt_model(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "model"
            path.write_bytes(b"incomplete")
            with self.assertRaises(ValueError):
                download.verify(path)

    def test_stop_during_planning(self):
        def stop(_):
            watch.os.environ["WATCH_DISABLED"] = "1"
            return "check_health", 1

        with patch.dict(watch.os.environ, {}), self.assertRaises(InterruptedError):
            watch.investigate(watch.fixture("outage"), stop)

    def test_missing_tokens(self):
        for tokens in [True, 0, -1, 100000]:
            r = watch.investigate(
                watch.fixture("ranking"), lambda _, n=tokens: ("compare_modes", n)
            )
            self.assertEqual(r["decision"], "review")

    def test_contradictory_evidence(self):
        read = watch.fixture("ranking")
        r = watch.investigate(
            lambda k: "empty" if k.startswith("dense:") else read(k),
            lambda _: ("compare_modes", 54),
        )
        self.assertEqual(r["decision"], "review")

    def test_report_escape_and_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            for scenario in ["alias", "healthy"]:
                r = watch.investigate(
                    watch.fixture(scenario), lambda _: ("check_english", 54)
                )
                r["source"] = "<script>bad</script>"
                watch.save(r, path)
                self.assertNotIn(
                    "<script>", (path / "report.html").read_text(encoding="utf8")
                )
                self.assertEqual(
                    (path / "candidate.json").exists(), scenario == "alias"
                )

    def test_repair(self):
        self.assertEqual(
            repair_demo.replay(repair_demo.original)("hybrid:Алматы"), "empty"
        )
        self.assertEqual(
            repair_demo.replay(repair_demo.repaired)("hybrid:Алматы"), "ok"
        )
