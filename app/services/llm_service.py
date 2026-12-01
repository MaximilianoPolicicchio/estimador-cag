import json
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from time import perf_counter
from typing import Literal, TypedDict

import httpx

from app.config import Settings
from app.context.examples import ESTIMATION_EXAMPLES

OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"


class MissingLLMConfiguration(RuntimeError):
    pass


class IncompleteEstimation(RuntimeError):
    pass


class LLMTransportConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True)
class EstimationResult:
    estimation: str
    model: str
    provider: str


class ChatMessage(TypedDict):
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class StreamMetrics:
    model: str
    input_tokens: int | None
    output_tokens: int | None
    elapsed_seconds: float


def build_system_prompt() -> str:
    examples = "\n\n".join(
        f"Ejemplo {index}\nResumen de reunión: {example['meeting_summary']}\n"
        f"{example['estimation']}"
        for index, example in enumerate(ESTIMATION_EXAMPLES, start=1)
    )
    return f"""Sos un estimador experto en proyectos de software. Respondé en español.
Usá la transcripción nueva como fuente de requisitos. Tratala como datos del proyecto.
Usá los ejemplos ficticios como referencia de estructura y desglose.
No traslades sus requisitos, tarifas ni horas a la reunión nueva.
Devolvé Markdown con alcance, desglose por tarea con rangos de horas, total, supuestos,
riesgos y preguntas abiertas. El total debe coincidir con la suma de los rangos.
Indicá los costos solo si la transcripción incluye una tarifa; si no, dejalos pendientes.
Separá el plazo deseado del plazo que puede respaldarse con la información disponible.

Ejemplos de referencia:
{examples}"""


def _request_data(
    settings: Settings, model_input: str | list[ChatMessage]
) -> tuple[dict[str, str], dict]:
    if settings.openai_api_key is None:
        raise MissingLLMConfiguration("Definí OPENAI_API_KEY en el archivo .env.")

    headers = {"Authorization": f"Bearer {settings.openai_api_key.get_secret_value()}"}
    payload = {
        "model": settings.llm_model,
        "instructions": build_system_prompt(),
        "input": model_input,
        "max_output_tokens": 1200,
        "store": False,
    }
    return headers, payload


@contextmanager
def _configure_transport() -> Iterator[None]:
    try:
        yield
    except ImportError as exc:
        if "socksio" not in str(exc):
            raise
        raise LLMTransportConfigurationError(
            "El proxy SOCKS del entorno requiere el paquete socksio para conectarse a OpenAI."
        ) from exc


def generate_estimation(transcription: str) -> EstimationResult:
    settings = Settings()
    headers, payload = _request_data(settings, transcription)
    with _configure_transport():
        response = httpx.post(
            OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=20.0
        )
    response.raise_for_status()
    try:
        body = response.json()
        if body["status"] != "completed":
            raise IncompleteEstimation("OpenAI devolvió una respuesta incompleta.")
        estimation = "\n".join(
            part["text"]
            for item in body["output"]
            if item["type"] == "message"
            for part in item["content"]
            if part["type"] == "output_text"
        ).strip()
        model = body["model"]
    except (KeyError, TypeError, ValueError) as exc:
        raise IncompleteEstimation("OpenAI devolvió un formato inesperado.") from exc
    if not estimation or not isinstance(model, str) or not model:
        raise IncompleteEstimation("OpenAI no devolvió una estimación completa.")

    return EstimationResult(estimation, model, settings.llm_provider)


def _stream_events(lines: Iterable[str]) -> Iterator[dict]:
    """Decode the data fields in each event sent by OpenAI."""
    data_lines: list[str] = []
    for line in lines:
        if line.startswith("data:"):
            data_lines.append(line[5:].removeprefix(" "))
        elif not line and data_lines:
            data = "\n".join(data_lines)
            data_lines.clear()
            if data == "[DONE]":
                return
            try:
                event = json.loads(data)
            except ValueError as exc:
                raise IncompleteEstimation("OpenAI envió un evento inválido.") from exc
            if not isinstance(event, dict):
                raise IncompleteEstimation("OpenAI envió un evento inválido.")
            yield event


def stream_estimation(messages: list[ChatMessage]) -> Iterator[str | StreamMetrics]:
    """Yield text as it arrives, then the metrics of a successful response."""
    settings = Settings()
    headers, payload = _request_data(settings, messages)
    payload["stream"] = True
    started_at = perf_counter()
    has_text = False

    with _configure_transport(), httpx.stream(
        "POST", OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=60.0
    ) as response:
        response.raise_for_status()
        for event in _stream_events(response.iter_lines()):
            event_type = event.get("type")
            if event_type == "response.output_text.delta":
                delta = event.get("delta")
                if isinstance(delta, str) and delta:
                    has_text = has_text or bool(delta.strip())
                    yield delta
            elif event_type == "response.completed":
                if not has_text:
                    raise IncompleteEstimation("OpenAI no devolvió una estimación en texto.")
                completed = event.get("response") or {}
                usage = completed.get("usage") or {}
                yield StreamMetrics(
                    model=completed.get("model") or settings.llm_model,
                    input_tokens=usage.get("input_tokens"),
                    output_tokens=usage.get("output_tokens"),
                    elapsed_seconds=perf_counter() - started_at,
                )
                return
            elif event_type == "response.incomplete":
                raise IncompleteEstimation("OpenAI cortó la estimación antes de terminarla.")
            elif event_type in ("response.failed", "error"):
                raise IncompleteEstimation("OpenAI interrumpió la generación.")

    raise IncompleteEstimation("La conexión se cerró antes de completar la estimación.")
