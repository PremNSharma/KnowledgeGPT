import tempfile
import unittest
from unittest.mock import patch


class ApiTests(unittest.TestCase):
    def test_pipeline(self):
        from fastapi.testclient import TestClient
        from main import app, Assistant
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as root:
            engine = Assistant(root)
            with patch("main.engine", return_value=engine), TestClient(app) as client:
                query = {"question": "When must I submit travel expenses?"}
                self.assertFalse(client.post("/ask", json=query).json()["sources"])
                self.assertEqual(client.post("/ask", json={"question":" "}).status_code, 422)
                files = {"file": ("guide.txt", b"Submit travel expenses within 14 days.")}
                doc = client.post("/documents", files=files).json()
                self.assertTrue(doc["created"])
                self.assertFalse(client.post("/documents", files=files).json()["created"])
                self.assertEqual(client.post("/index").json()["indexed"], 1)
                self.assertEqual(client.post("/search", json=query).json()["sources"][0]["name"], "guide.txt")
                response = client.post("/ask", json=query).json()
                self.assertTrue(response["sources"])
                self.assertTrue(response["answer"])
                self.assertEqual(client.delete("/documents/" + doc["id"]).status_code, 200)
                self.assertFalse(client.get("/documents").json())
                self.assertFalse(client.post("/search", json=query).json()["sources"])
