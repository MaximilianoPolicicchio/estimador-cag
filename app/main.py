from fastapi import FastAPI

from app.routers.estimations import router

app = FastAPI(
    title="Estimador CAG",
    description="Genera estimaciones de software a partir de transcripciones y ejemplos estáticos.",
)
app.include_router(router, prefix="/api/v1")


@app.get("/health", tags=["Estado"])
def health() -> dict[str, str]:
    return {"status": "ok"}
