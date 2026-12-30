import os
import runpy
import unittest
from importlib.util import find_spec
from unittest.mock import patch

from dotenv import load_dotenv
from fastapi.testclient import TestClient

load_dotenv()

from app.database.database import Base


class WebhookTests(unittest.TestCase):
    def test_disabled_whatsapp_webhooks_return_404(self):
        with (
            patch.dict(os.environ, {"WHATSAPP_ENABLED": "false"}),
            patch.object(Base.metadata, "create_all"),
        ):
            app = runpy.run_path(find_spec("app.main").origin)["app"]

        with TestClient(app) as client:
            self.assertEqual(client.get("/webhook").status_code, 404)
            self.assertEqual(client.post("/webhook", json={}).status_code, 404)

            paths = client.get("/openapi.json").json()["paths"]
            self.assertNotIn("/webhook", paths)
            self.assertIn("post", paths["/telegram/webhook"])