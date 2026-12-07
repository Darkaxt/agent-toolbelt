import contextlib
import importlib.util
import io
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "families" / "byparr-fetch" / "codex" / "skills" / "byparr-fetch"
SCRIPT = SKILL_ROOT / "scripts" / "byparr_fetch.py"

spec = importlib.util.spec_from_file_location("byparr_fetch", SCRIPT)
byparr_fetch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(byparr_fetch)

PAGE = (
    "<html><head><title>Mod page | Nexus</title><style>.x{}</style></head>"
    "<body><script>var secret=1;</script><h1>WS Tools</h1><p>Local  coop&amp;more</p>"
    "<ul><li>One</li><li>Two</li></ul></body></html>"
)


class FakeByparr(BaseHTTPRequestHandler):
    reply: dict = {}
    requests: list = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeByparr.requests.append((self.path, body))
        data = json.dumps(FakeByparr.reply).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class ByparrFetchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeByparr)
        cls.endpoint = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def run_main(self, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = byparr_fetch.main(argv)
        return code, json.loads(out.getvalue())

    def test_success_saves_text_and_html_without_cookies(self):
        FakeByparr.requests = []
        FakeByparr.reply = {
            "status": "ok", "message": "Success",
            "solution": {"url": "https://www.nexusmods.com/x", "status": 200, "response": PAGE,
                         "cookies": [{"name": "cf_clearance", "value": "TOKEN-VALUE"}]},
        }
        with tempfile.TemporaryDirectory() as temp, patch.object(byparr_fetch, "check_public_url", lambda url: None):
            code, result = self.run_main(
                ["--url", "https://www.nexusmods.com/x", "--endpoint", self.endpoint, "--output-dir", temp]
            )
            text = Path(result["text_path"]).read_text(encoding="utf-8")
            saved = "".join(p.read_text(encoding="utf-8") for p in Path(temp).iterdir())
        self.assertEqual(code, 0)
        self.assertTrue(result["ok"])
        self.assertEqual(result["title"], "Mod page | Nexus")
        self.assertEqual(text, "WS Tools\nLocal coop&more\nOne\nTwo\n")
        self.assertNotIn("secret", text)
        self.assertNotIn("TOKEN-VALUE", saved + json.dumps(result))
        path, body = FakeByparr.requests[0]
        self.assertEqual(path, "/v1")
        self.assertEqual(body, {"cmd": "request.get", "url": "https://www.nexusmods.com/x", "maxTimeout": 60000})

    def test_solver_error_is_reported(self):
        FakeByparr.reply = {"status": "error", "message": "Timeout solving challenge", "solution": None}
        with tempfile.TemporaryDirectory() as temp, patch.object(byparr_fetch, "check_public_url", lambda url: None):
            code, result = self.run_main(
                ["--url", "https://example.com/", "--endpoint", self.endpoint, "--output-dir", temp]
            )
            self.assertEqual(list(Path(temp).iterdir()), [])
        self.assertEqual(code, 1)
        self.assertFalse(result["ok"])
        self.assertIn("Timeout", result["error"])

    def test_page_error_status_is_not_ok(self):
        FakeByparr.reply = {"status": "ok", "solution": {"status": 404, "url": "https://example.com/", "response": PAGE}}
        with tempfile.TemporaryDirectory() as temp, patch.object(byparr_fetch, "check_public_url", lambda url: None):
            code, result = self.run_main(
                ["--url", "https://example.com/", "--endpoint", self.endpoint, "--output-dir", temp]
            )
        self.assertEqual(code, 1)
        self.assertFalse(result["ok"])
        self.assertEqual(result["http_status"], 404)

    def test_missing_endpoint_and_unreachable_service(self):
        with patch.dict("os.environ", {}, clear=True):
            code, result = self.run_main(["--url", "https://example.com/"])
        self.assertEqual(code, 2)
        self.assertIn("BYPARR_URL", result["error"])
        with patch.object(byparr_fetch, "check_public_url", lambda url: None):
            code, result = self.run_main(
                ["--url", "https://example.com/", "--endpoint", "http://127.0.0.1:9", "--max-timeout-ms", "1000"]
            )
        self.assertEqual(code, 3)

    def test_private_and_tailnet_targets_are_refused(self):
        for url in ("http://localhost:8080/", "http://127.0.0.1/", "http://192.168.1.10/x",
                    "https://box.tail1234.ts.net:8191/", "file:///C:/x", "ftp://example.com/"):
            with self.subTest(url=url):
                self.assertIsNotNone(byparr_fetch.check_public_url(url))
        code, result = self.run_main(["--url", "http://10.0.0.5/", "--endpoint", self.endpoint])
        self.assertEqual(code, 2)
        self.assertFalse(result["ok"])

    def test_skill_routes_before_the_browser(self):
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill.startswith("---\nname: byparr-fetch\n"))
        self.assertIn("403", skill.split("---")[1])
        self.assertIn("before falling back to the browser", skill)
        self.assertIn("BYPARR_URL", skill)
        self.assertNotIn("ts.net:", skill)


if __name__ == "__main__":
    unittest.main()
