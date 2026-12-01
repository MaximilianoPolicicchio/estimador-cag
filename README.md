# Estimador CAG

Proyecto 1 del curso AI Engineering. FastAPI recibe una transcripción, el servicio agrega dos ejemplos de estimaciones al mensaje de sistema y OpenAI devuelve una estimación en Markdown. FastAPI empaqueta el resultado en JSON. La integración usa la API Responses mediante HTTP con `httpx`, disponible en el entorno local. `instructions` e `input` cumplen la misma función que en `client.responses.create()`.

## Probar desde PowerShell

1. Abrí esta carpeta en una terminal. Si falta `.env`, crealo con `Copy-Item .env.example .env`. Completá `OPENAI_API_KEY` en el archivo local. Los valores por defecto son `openai` y `gpt-4o-mini`.
2. Ejecutá `uv sync` para instalar las dependencias.
3. Ejecutá `uv run uvicorn app.main:app --reload`.
4. En [Swagger](http://127.0.0.1:8000/docs), abrí **POST /api/v1/estimate**, elegí **Try it out** y pegá el JSON de [transcripcion-landing.json](examples/transcripcion-landing.json). Pulsá **Execute**.

Si el recargador falla al iniciar en Windows, ejecutá `uv run uvicorn app.main:app`.

También podés probar desde otra terminal:

```powershell
curl.exe -i http://127.0.0.1:8000/health
curl.exe -i "http://127.0.0.1:8000/api/v1/estimate" -H "Content-Type: application/json" --data-binary "@examples/transcripcion-landing.json"
```

`GET /health` comprueba que la aplicación responde. `POST /api/v1/estimate` comprueba además la integración con OpenAI y usa crédito. El campo `model` muestra la versión que respondió y `provider` indica el proveedor.

## Chat con Streamlit

Desde la raíz, con `OPENAI_API_KEY` configurada en `.env`:

```powershell
uv run --with-requirements requirements-streamlit.txt streamlit run streamlit_app.py
```

Abrí [el chat](http://localhost:8501), pegá una transcripción y probá un ajuste con un segundo mensaje. La interfaz reutiliza el prompt CAG de FastAPI y llama a OpenAI mediante el mismo servicio Python, así que puede ejecutarse sin iniciar Uvicorn. La respuesta se muestra a medida que llegan los fragmentos. Durante la sesión, el historial queda visible y se envía al modelo para que entienda los ajustes.

El panel lateral muestra el prompt, los ejemplos y las métricas de la última generación completada. Si necesitás probar una transcripción distinta desde cero, abrí el chat en otra pestaña.

## Cómo viaja la transcripción

1. `app/routers/estimations.py` recibe el JSON y valida `transcription`. Swagger y curl son clientes de esta API.
2. `app/services/llm_service.py` llama a OpenAI. Envía las reglas y los dos ejemplos como `instructions` y la transcripción como `input`.
3. `app/context/examples.py` contiene las referencias ficticias. CAG las incluye completas en cada llamada. No se usa base de datos ni búsqueda.
4. FastAPI devuelve `estimation`, `model` y `provider`. Mirá si el resultado separa alcance, riesgos y supuestos, y si trata las cuatro semanas como objetivo del cliente.

## Validación automática

`uv run python -m unittest discover -s tests -v` verifica la estructura, Swagger, salud, el contrato JSON y que los ejemplos lleguen al mensaje de sistema. La prueba simula la frontera con OpenAI para ejecutarse sin clave ni consumo de crédito. El workflow de GitHub Actions ejecuta estas verificaciones en push y pull request.
