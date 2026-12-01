import json
import unittest
from unittest.mock import patch

import httpx
from pydantic import SecretStr

from app.config import Settings
from app.services.llm_service import (
    IncompleteEstimation,
    StreamMetrics,
    build_system_prompt,
    stream_estimation,
)


class ProviderStream(httpx.SyncByteStream):
    def __init__(self, events):
        self.events = events
        self.events_read = 0

    def __iter__(self):
        for event in self.events:
            self.events_read += 1
            yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode()


class StreamingTests(unittest.TestCase):
    def test_outputs_each_fragment_before_completion_and_reports_usage(self):
        messages = [
            {"role": "user", "content": "Estimá un portal de turnos."},
            {"role": "assistant", "content": "Estimación inicial."},
            {"role": "user", "content": "Agregá notificaciones."},
        ]
        provider_stream = ProviderStream([
            {"type": "response.output_text.delta", "delta": "## Alcance"},
            {"type": "response.output_text.delta", "delta": "\nAgenda y avisos."},
            {"type": "response.completed", "response": {
                "model": "gpt-4o-mini-test",
                "usage": {"input_tokens": 200, "output_tokens": 8},
            }},
        ])
        settings = Settings(_env_file=None, openai_api_key=SecretStr("test-only"))

        def reply(request):
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.url.path, "/v1/responses")
            payload = json.loads(request.content)
            self.assertEqual(payload["instructions"], build_system_prompt())
            self.assertEqual(payload["input"], messages)
            self.assertTrue(payload["stream"])
            return httpx.Response(200, stream=provider_stream)

        with httpx.Client(transport=httpx.MockTransport(reply)) as fake_client:
            with patch("app.services.llm_service.Settings", return_value=settings):
                with patch("app.services.llm_service.httpx.stream", fake_client.stream):
                    fragments = stream_estimation(messages)
                    self.assertEqual(next(fragments), "## Alcance")
                    self.assertEqual(provider_stream.events_read, 1)
                    self.assertEqual(next(fragments), "\nAgenda y avisos.")
                    metrics = next(fragments)
                    self.assertIsInstance(metrics, StreamMetrics)
                    self.assertEqual(metrics.model, "gpt-4o-mini-test")
                    self.assertEqual((metrics.input_tokens, metrics.output_tokens), (200, 8))
                    self.assertGreaterEqual(metrics.elapsed_seconds, 0)
                    self.assertEqual(list(fragments), [])

    def test_truncated_response_is_reported_as_incomplete(self):
        provider_stream = ProviderStream([
            {"type": "response.output_text.delta", "delta": "Texto parcial"},
            {"type": "response.incomplete"},
        ])
        transport = httpx.MockTransport(
            lambda _: httpx.Response(200, stream=provider_stream)
        )
        settings = Settings(_env_file=None, openai_api_key=SecretStr("test-only"))
        with httpx.Client(transport=transport) as fake_client:
            with patch("app.services.llm_service.Settings", return_value=settings):
                with patch("app.services.llm_service.httpx.stream", fake_client.stream):
                    stream = stream_estimation([{"role": "user", "content": "Estimá una web."}])
                    self.assertEqual(next(stream), "Texto parcial")
                    with self.assertRaises(IncompleteEstimation):
                        next(stream)
