import http.client
import json
import threading
import unittest

from frontierforge import __version__
from gui.backend.server import make_server

ENGINE_IDS = ["quantum", "neuro", "risk", "photonic", "cellular",
              "reversible", "reservoir"]


class GuiBackendTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server("127.0.0.1", 0)
        cls.host, cls.port = cls.server.server_address[:2]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection(self.host, self.port, timeout=20)
        payload = None
        request_headers = dict(headers or {})
        if body is not None:
            payload = body if isinstance(body, (str, bytes)) else json.dumps(body)
            request_headers.setdefault("Content-Type", "application/json")
        connection.request(method, path, body=payload, headers=request_headers)
        response = connection.getresponse()
        data = response.read()
        response_headers = {key.lower(): value for key, value in response.getheaders()}
        connection.close()
        if "application/json" in response_headers.get("content-type", ""):
            return response.status, response_headers, json.loads(data)
        return response.status, response_headers, data

    def test_health_and_security_headers(self):
        status, headers, body = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["version"], __version__)
        self.assertEqual(body["engine_count"], 7)
        self.assertEqual(body["mode"], "cpu-simulation")
        self.assertIn("default-src 'self'", headers["content-security-policy"])
        self.assertEqual(headers["x-content-type-options"], "nosniff")
        self.assertEqual(headers["x-frame-options"], "DENY")
        self.assertEqual(headers["cache-control"], "no-store")

    def test_meta_and_engine_catalog(self):
        status, _, body = self.request("GET", "/api/meta")
        self.assertEqual(status, 200)
        self.assertEqual(body["name"], "FrontierForge")
        self.assertEqual(body["engine_count"], 7)

        status, _, body = self.request("GET", "/api/engines")
        self.assertEqual(status, 200)
        self.assertEqual(body["count"], 7)
        self.assertEqual([engine["id"] for engine in body["engines"]], ENGINE_IDS)
        for engine in body["engines"]:
            self.assertNotIn("run", engine)
            self.assertIsInstance(engine["params"], list)
            for spec in engine["params"]:
                self.assertLessEqual(spec["min"], spec["default"])
                self.assertGreaterEqual(spec["max"], spec["default"])

    def test_static_frontend_is_served(self):
        status, headers, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["content-type"])
        text = body.decode("utf-8")
        self.assertIn('id="engine-list"', text)
        self.assertIn('type="module"', text)
        self.assertIn("/app.js", text)
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)

        for path, marker in (("/app.js", "runEngine"),
                             ("/logic.js", "barWidth"),
                             ("/styles.css", "--accent")):
            status, _, body = self.request("GET", path)
            self.assertEqual(status, 200)
            self.assertIn(marker, body.decode("utf-8"))

    def test_every_engine_runs_with_defaults(self):
        for engine_id in ENGINE_IDS:
            with self.subTest(engine=engine_id):
                status, _, body = self.request(
                    "POST", "/api/run", {"engine": engine_id, "params": {}})
                self.assertEqual(status, 200, body)
                self.assertTrue(body["ok"])
                self.assertEqual(body["engine"], engine_id)
                self.assertGreaterEqual(body["duration_ms"], 0)
                self.assertGreaterEqual(len(body["summary"]), 4)
                self.assertGreaterEqual(len(body["bars"]), 2)
                self.assertTrue(body["insight"])
                self.assertTrue(body["generated_at"].endswith("Z"))
                self.assertIsInstance(body["result"], dict)

    def test_custom_parameters_are_applied(self):
        status, _, body = self.request("POST", "/api/run", {
            "engine": "quantum", "params": {"qubits": 3, "angle_steps": 4}})
        self.assertEqual(status, 200)
        self.assertEqual(body["params"], {"qubits": 3, "angle_steps": 4})
        self.assertEqual(body["result"]["qubits"], 3)

        status, _, body = self.request("POST", "/api/run", {
            "engine": "risk", "params": {"failures": 1, "trials": 10, "threshold": 0.2}})
        self.assertEqual(status, 200)
        self.assertEqual(body["params"]["failures"], 1)
        self.assertGreaterEqual(body["result"]["probability_true_failure_rate_exceeds_threshold"], 0)

    def test_invalid_requests_are_rejected(self):
        cases = [
            ({"engine": "missing"}, 400),
            ({"engine": "quantum", "params": {"nope": 1}}, 400),
            ({"engine": "quantum", "params": {"qubits": 4.5}}, 400),
            ({"engine": "quantum", "params": {"qubits": 99}}, 400),
            ({"engine": "risk", "params": {"failures": 9, "trials": 3}}, 400),
            ({"engine": 42}, 400),
            ({}, 400),
        ]
        for payload, expected in cases:
            with self.subTest(payload=payload):
                status, _, body = self.request("POST", "/api/run", payload)
                self.assertEqual(status, expected)
                self.assertFalse(body["ok"])
                self.assertTrue(body["error"])

        status, _, body = self.request(
            "POST", "/api/run", "{bad json",
            {"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        self.assertIn("JSON", body["error"])

        status, _, body = self.request(
            "POST", "/api/run", "engine=quantum",
            {"Content-Type": "text/plain"})
        self.assertEqual(status, 415)
        self.assertIn("application/json", body["error"])

        status, _, body = self.request("POST", "/api/run", "x" * (70 * 1024))
        self.assertEqual(status, 413)

    def test_method_and_path_errors(self):
        status, headers, body = self.request("GET", "/api/run")
        self.assertEqual(status, 405)
        self.assertEqual(headers["allow"], "POST")
        self.assertFalse(body["ok"])

        status, _, body = self.request("GET", "/api/nope")
        self.assertEqual(status, 404)
        self.assertFalse(body["ok"])

        status, _, body = self.request("GET", "/missing-file.txt")
        self.assertEqual(status, 404)
        self.assertFalse(body["ok"])

    def test_path_traversal_is_blocked(self):
        for path in ("/%2e%2e/README.md", "/..%2ffrontierforge/cli.py",
                     "/%2e%2e%2ffrontierforge/photonic.py"):
            with self.subTest(path=path):
                status, _, body = self.request("GET", path)
                self.assertIn(status, (403, 404))
                self.assertFalse(body["ok"])

    def test_head_returns_no_body(self):
        status, headers, body = self.request("HEAD", "/")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"")
        self.assertGreater(int(headers["content-length"]), 0)


if __name__ == "__main__":
    unittest.main()
