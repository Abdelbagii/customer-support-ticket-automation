import os
import tempfile
import unittest

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

@unittest.skipIf(TestClient is None, "FastAPI test dependencies not installed")
class ApiTests(unittest.TestCase):
    def test_api_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["TICKET_DB"] = os.path.join(tmp, "test.db")
            try:
                from api import app
                with TestClient(app) as client:
                    self.assertEqual(client.get("/health").status_code, 200)
                    response = client.post("/tickets", json={"subject":"Refund","message":"Please refund my order"})
                    self.assertEqual(response.status_code, 201)
                    ticket = response.json()
                    url = "/tickets/" + ticket["id"]
                    self.assertEqual(client.get(url).status_code, 200)
                    self.assertEqual(client.post(url + "/draft").status_code, 200)
                    self.assertEqual(client.patch(url + "/department", json={"department":"Returns & Refunds"}).status_code, 200)
                    self.assertEqual(client.patch(url + "/department", json={"department":"Invalid"}).status_code, 422)
                    self.assertEqual(client.patch(url + "/status", json={"status":"Resolved"}).status_code, 200)
                    self.assertEqual(client.patch(url + "/status", json={"status":"Resolved"}).status_code, 409)
                    self.assertEqual(client.get("/stats").json()["total"], 1)
                    self.assertEqual(client.post("/tickets", json={"subject":"", "message":"x"}).status_code, 422)
            finally:
                os.environ.pop("TICKET_DB", None)
