import os
import sys
import time
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ["RC_SOLVER_COMMAND"] = f"{sys.executable} {ROOT / 'tests' / 'fake_solver.py'}"
os.environ.pop("RC_API_KEY", None)

from solver_api.app import create_app  # noqa: E402
from solver_api.models import RecaptchaTaskInput, SolveVersion  # noqa: E402
from solver_api.solver import spec_from_2captcha  # noqa: E402


class ApiTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_ctx = TestClient(create_app(ROOT))
        cls.client = cls.client_ctx.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_ctx.__exit__(None, None, None)

    def test_enterprise_task_mapping_and_proxy(self):
        spec = spec_from_2captcha(RecaptchaTaskInput(
            type="RecaptchaV3EnterpriseTask",
            websiteURL="https://example.test",
            websiteKey="6Lel38UnAAAAAMRwKj9qLH2Ws4Tf2uTDQCyfgR6b",
            enterprisePayload={"action": "demo_action"},
            proxyType="socks5",
            proxy="127.0.0.1:1080",
        ))
        self.assertEqual(spec.version, SolveVersion.V3)
        self.assertTrue(spec.enterprise)
        self.assertEqual(spec.action, "demo_action")
        self.assertEqual(spec.proxy, "socks5://127.0.0.1:1080")

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])

    def test_2captcha_flow(self):
        created = self.client.post("/createTask", json={
            "clientKey": "local",
            "task": {
                "type": "RecaptchaV3TaskProxyless",
                "websiteURL": "https://example.test",
                "websiteKey": "6LfB5_IbAAAAAMCtsjEHEHKqcB9iQocwwxTiihJu",
                "pageAction": "demo_action",
                "timeoutSeconds": 15,
            },
        })
        self.assertEqual(created.status_code, 200)
        task_id = created.json()["taskId"]
        result = None
        for _ in range(50):
            result = self.client.post("/getTaskResult", json={
                "clientKey": "local", "taskId": task_id}).json()
            if result.get("status") == "ready":
                break
            time.sleep(0.05)
        self.assertEqual(result["status"], "ready")
        self.assertGreater(len(result["solution"]["gRecaptchaResponse"]), 300)

    def test_native_sync_solve(self):
        response = self.client.post("/v1/solve", json={
            "url": "https://example.test",
            "sitekey": "6LfB5_IbAAAAAMCtsjEHEHKqcB9iQocwwxTiihJu",
            "version": "v3",
            "action": "demo_action",
            "timeoutSeconds": 15,
        })
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "ready")
        self.assertGreater(len(body["solution"]["token"]), 300)

    def test_legacy_flow(self):
        created = self.client.get("/in.php", params={
            "key": "local", "method": "userrecaptcha", "version": "v3",
            "googlekey": "6LfB5_IbAAAAAMCtsjEHEHKqcB9iQocwwxTiihJu",
            "pageurl": "https://example.test", "action": "demo_action",
        })
        self.assertTrue(created.text.startswith("OK|"))
        task_id = created.text.split("|", 1)[1]
        result = "CAPCHA_NOT_READY"
        for _ in range(50):
            result = self.client.get("/res.php", params={
                "key": "local", "action": "get", "id": task_id}).text
            if result.startswith("OK|"):
                break
            time.sleep(0.05)
        self.assertTrue(result.startswith("OK|"))
