from typing import Annotated

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints

from app.services.llm_service import (
    IncompleteEstimation,
    LLMTransportConfigurationError,
    MissingLLMConfiguration,
    generate_estimation,
)

router = APIRouter(tags=["Estimaciones"])


class EstimationRequest(BaseModel):
    transcription: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1)
    ]


class EstimationResponse(BaseModel):
    estimation: str
    model: str
    provider: str


@router.post("/estimate", response_model=EstimationResponse)
def estimate(request: EstimationRequest) -> EstimationResponse:
    try:
        result = generate_estimation(request.transcription)
    except MissingLLMConfiguration as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        if status in (401, 403):
            raise HTTPException(
                status_code=503, detail="OpenAI rechazó la clave o el acceso al modelo."
            ) from exc
        if status == 429:
            raise HTTPException(
                status_code=503, detail="OpenAI alcanzó un límite. Revisá la cuota y el saldo."
            ) from exc
        raise HTTPException(status_code=502, detail="OpenAI rechazó la solicitud.") from exc
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="OpenAI no respondió a tiempo.") from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail="No se pudo conectar con OpenAI.") from exc
    except (IncompleteEstimation, LLMTransportConfigurationError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return EstimationResponse(
        estimation=result.estimation,
        model=result.model,
        provider=result.provider,
    )
