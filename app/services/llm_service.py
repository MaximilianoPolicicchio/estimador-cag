from dataclasses import dataclass

import httpx

from app.config import Settings
from app.context.examples import ESTIMATION_EXAMPLES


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


def generate_estimation(transcription: str) -> EstimationResult:
    settings = Settings()
    if settings.openai_api_key is None:
        raise MissingLLMConfiguration("Definí OPENAI_API_KEY en el archivo .env.")

    try:
        response = httpx.post(
            "https://api.openai.com/v1/responses",
            headers={"Authorization": f"Bearer {settings.openai_api_key.get_secret_value()}"},
            json={
                "model": settings.llm_model,
                "instructions": build_system_prompt(),
                "input": transcription,
                "max_output_tokens": 1200,
                "store": False,
            },
            timeout=20.0,
        )
    except ImportError as exc:
        if "socksio" not in str(exc):
            raise
        raise LLMTransportConfigurationError(
            "El proxy SOCKS del entorno requiere el paquete socksio para conectarse a OpenAI."
        ) from exc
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
