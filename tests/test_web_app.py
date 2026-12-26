import json
import os
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rise_simulator import MAX_SCENARIO_BYTES  # noqa: E402


class WebApplicationIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.token = "rise-integration-test-" + ("x" * 48)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            cls.port = listener.getsockname()[1]
        env = os.environ.copy()
        env["RISE_API_TOKEN"] = cls.token
        env["RISE_DISRUPTION_THRESHOLD"] = "0.95"
        cls.server = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", "app:app",
                "--host", "127.0.0.1", "--port", str(cls.port),
                "--log-level", "warning", "--limit-concurrency", "12",
            ],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        for _ in range(100):
            if cls.server.poll() is not None:
                raise RuntimeError("RISE web process exited before becoming ready.")
            try:
                with urlopen(cls.base_url + "/healthz", timeout=1) as response:
                    if response.status == 200:
                        break
            except (URLError, TimeoutError, OSError):
                time.sleep(0.1)
        else:
            cls.server.terminate()
            raise RuntimeError("RISE web process did not become ready within 10 seconds.")

    @classmethod
    def tearDownClass(cls):
        if cls.server.poll() is None:
            cls.server.terminate()
            try:
                cls.server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls.server.kill()
                cls.server.wait(timeout=5)

    def request(self, method, path, payload=None, *, auth=True, raw_body=None):
        data = raw_body
        headers = {}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        elif raw_body is not None:
            headers["Content-Type"] = "application/json"
        if auth:
            headers["Authorization"] = "Bearer " + self.token
        request = Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            with urlopen(request, timeout=5) as response:
                body = response.read()
                return response.status, response.headers, body
        except HTTPError as error:
            return error.code, error.headers, error.read()

    def test_health_readiness_static_console_and_security_headers(self):
        status, headers, body = self.request("GET", "/healthz", auth=False)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["status"], "ok")
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertIn("default-src 'self'", headers["Content-Security-Policy"])

        ready_status, _, ready_body = self.request("GET", "/readyz", auth=False)
        self.assertEqual(ready_status, 200)
        self.assertEqual(json.loads(ready_body)["builtin_scenario_count"], 2)

        ui_status, _, ui_body = self.request("GET", "/", auth=False)
        self.assertEqual(ui_status, 200)
        self.assertIn(b"RISE", ui_body)

        css_status, _, css_body = self.request("GET", "/assets/styles.css", auth=False)
        self.assertEqual(css_status, 200)
        self.assertIn(b"@media", css_body)

    def test_api_requires_a_valid_bearer_token(self):
        status, headers, body = self.request("GET", "/api/scenarios", auth=False)
        self.assertEqual(status, 401)
        self.assertEqual(headers["WWW-Authenticate"], "Bearer")
        self.assertIn(b"bearer access token", body)

        request = Request(
            self.base_url + "/api/scenarios",
            headers={"Authorization": "Bearer incorrect-token"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 401)

    def test_catalogue_and_builtin_scenario_lookup(self):
        status, _, body = self.request("GET", "/api/scenarios")
        self.assertEqual(status, 200)
        items = json.loads(body)["items"]
        self.assertEqual(len(items), 2)
        baseline = next(item for item in items if item["event_count"] == 0)
        disrupted = next(item for item in items if item["event_count"] > 0)
        self.assertEqual(disrupted["node_count"], 6)

        status, _, body = self.request("GET", "/api/scenarios/" + baseline["id"])
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["scenario"]["id"], baseline["id"])

        status, _, _ = self.request("GET", "/api/scenarios/not-a-built-in-scenario")
        self.assertEqual(status, 404)

    def test_environment_threshold_is_the_api_default(self):
        status, _, body = self.request("GET", "/api/config")
        self.assertEqual(status, 200)
        config = json.loads(body)
        self.assertEqual(config["default_disruption_threshold"], 0.95)
        scenario = json.loads(
            (ROOT / "examples" / "national_resilience.json").read_text(encoding="utf-8")
        )
        status, _, body = self.request("POST", "/api/simulations", {"scenario": scenario})
        self.assertEqual(status, 200, body.decode("utf-8"))
        self.assertEqual(json.loads(body)["parameters"]["disruption_threshold"], 0.95)

    def test_validation_simulation_and_comparison_end_to_end(self):
        baseline = json.loads(
            (ROOT / "examples" / "national_resilience_baseline.json").read_text(encoding="utf-8")
        )
        scenario = json.loads(
            (ROOT / "examples" / "national_resilience.json").read_text(encoding="utf-8")
        )
        command = {"scenario": scenario, "disruption_threshold": 0.95}

        status, _, body = self.request("POST", "/api/scenarios/validate", command)
        self.assertEqual(status, 200, body.decode("utf-8"))
        validation = json.loads(body)
        self.assertTrue(validation["valid"])
        self.assertEqual(validation["scenario"]["node_count"], 6)

        status, _, body = self.request("POST", "/api/simulations", command)
        self.assertEqual(status, 200, body.decode("utf-8"))
        report = json.loads(body)
        self.assertEqual(report["engine_version"], "1.5.0")
        self.assertEqual(report["parameters"]["disruption_threshold"], 0.95)
        self.assertEqual(len(report["daily"]), 21)

        status, _, body = self.request(
            "POST",
            "/api/comparisons",
            {"baseline": baseline, "scenario": scenario, "disruption_threshold": 0.95},
        )
        self.assertEqual(status, 200, body.decode("utf-8"))
        comparison = json.loads(body)
        self.assertEqual(comparison["parameters"]["disruption_threshold"], 0.95)
        self.assertEqual(len(comparison["node_deltas"]), 6)
        self.assertLess(comparison["delta"]["mean_resilience_change_pct_points"], 0)

    def test_scenario_validation_and_threshold_errors_are_structured(self):
        status, _, body = self.request(
            "POST", "/api/scenarios/validate", {"scenario": {"id": "broken"}}
        )
        self.assertEqual(status, 422)
        self.assertEqual(json.loads(body)["error"], "scenario_validation")

        scenario = json.loads(
            (ROOT / "examples" / "national_resilience.json").read_text(encoding="utf-8")
        )
        status, _, body = self.request(
            "POST", "/api/simulations", {"scenario": scenario, "disruption_threshold": 0}
        )
        self.assertEqual(status, 422)
        self.assertIn(b"disruption_threshold", body)

    def test_oversized_request_body_is_rejected(self):
        # Send an oversized declared Content-Length without uploading 10 MiB
        # of data. The ASGI middleware must reject from headers alone.
        import http.client

        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.putrequest("POST", "/api/scenarios/validate")
        connection.putheader("Content-Type", "application/json")
        connection.putheader("Content-Length", str(MAX_SCENARIO_BYTES + 1))
        connection.endheaders()
        response = connection.getresponse()
        payload = response.read()
        connection.close()

        self.assertEqual(response.status, 413)
        self.assertIn(b"exceeds", payload)


if __name__ == "__main__":
    unittest.main()
