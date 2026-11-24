import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.context.examples import ESTIMATION_EXAMPLES
from app.main import app

ROOT = Path(__file__).resolve().parents[1]


class EstimatorTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_project_structure(self):
        for name in (
            "app/__init__.py", "app/main.py", "app/config.py",
            "app/routers/__init__.py", "app/routers/estimations.py",
            "app/services/__init__.py", "app/services/llm_service.py",
            "app/context/__init__.py", "app/context/examples.py",
            ".env.example", "pyproject.toml", "README.md",
            "examples/transcripcion-landing.json",
        ):
            with self.subTest(name=name):
                self.assertTrue((ROOT / name).is_file())
        self.assertIn(".env", (ROOT / ".gitignore").read_text().splitlines())
        self.assertGreaterEqual(len(ESTIMATION_EXAMPLES), 2)

    def test_health_and_swagger(self):
        self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertEqual(self.client.get("/docs").status_code, 200)
        routes = self.client.get("/openapi.json").json()["paths"]
        self.assertIn("post", routes["/api/v1/estimate"])

    def test_blank_transcription(self):
        response = self.client.post("/api/v1/estimate", json={"transcription": "  "})
        self.assertEqual(response.status_code, 422)

    @patch("app.services.llm_service.Settings")
    @patch("app.services.llm_service.httpx.post")
    def test_post_sends_static_examples_and_returns_json(self, mock_post, mock_settings):
        mock_settings.return_value = SimpleNamespace(
            openai_api_key=SecretStr("test-only"),
            llm_model="gpt-4o-mini",
            llm_provider="openai",
        )
        mock_post.return_value = httpx.Response(
            200,
            request=httpx.Request("POST", "https://api.openai.com/v1/responses"),
            json={
                "status": "completed",
                "model": "gpt-4o-mini",
                "output": [{
                    "type": "message",
                    "content": [{"type": "output_text", "text": "## Estimación: landing"}],
                }],
            },
        )
        payload = json.loads(
            (ROOT / "examples/transcripcion-landing.json").read_text(encoding="utf-8")
        )
        response = self.client.post("/api/v1/estimate", json=payload)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "estimation": "## Estimación: landing",
            "model": "gpt-4o-mini",
            "provider": "openai",
        })
        mock_post.assert_called_once()
        self.assertEqual(mock_post.call_args.args, ("https://api.openai.com/v1/responses",))
        call = mock_post.call_args.kwargs["json"]
        self.assertEqual(call["input"], payload["transcription"])
        for example in ESTIMATION_EXAMPLES:
            self.assertIn(example["meeting_summary"], call["instructions"])
            self.assertIn(example["estimation"], call["instructions"])

    @patch("app.services.llm_service.Settings")
    def test_missing_key_keeps_health_up_and_returns_503(self, mock_settings):
        mock_settings.return_value = SimpleNamespace(openai_api_key=None)
        self.assertEqual(self.client.get("/health").status_code, 200)
        result = self.client.post("/api/v1/estimate", json={"transcription": "Una landing."})
        self.assertEqual(result.status_code, 503)
