from collections.abc import Iterator

import httpx
import streamlit as st

from app.context.examples import ESTIMATION_EXAMPLES
from app.services.llm_service import (
    ChatMessage,
    IncompleteEstimation,
    LLMTransportConfigurationError,
    MissingLLMConfiguration,
    StreamMetrics,
    build_system_prompt,
    stream_estimation,
)


def _render_sidebar(metrics: StreamMetrics | None) -> None:
    with st.sidebar:
        st.header("Contexto CAG")
        with st.expander("Prompt activo"):
            st.code(build_system_prompt(), language=None)
        with st.expander("Estimaciones de referencia"):
            for example in ESTIMATION_EXAMPLES:
                st.caption(example["meeting_summary"])
                st.markdown(example["estimation"])

        st.subheader("Última llamada completada")
        if metrics is None:
            st.caption("Las métricas aparecen al recibir una estimación.")
            return

        st.text(metrics.model)
        input_column, output_column = st.columns(2)
        input_column.metric("Tokens de entrada", metrics.input_tokens)
        output_column.metric("Tokens de salida", metrics.output_tokens)
        st.metric("Tiempo", f"{metrics.elapsed_seconds:.2f} s")


def _show_estimation(
    messages: list[ChatMessage],
) -> tuple[str, StreamMetrics] | None:
    metrics: StreamMetrics | None = None

    def text_fragments() -> Iterator[str]:
        nonlocal metrics
        for item in stream_estimation(messages):
            if isinstance(item, StreamMetrics):
                metrics = item
            else:
                yield item

    try:
        answer = st.write_stream(text_fragments())
    except (MissingLLMConfiguration, IncompleteEstimation, LLMTransportConfigurationError) as exc:
        st.error(str(exc))
        return None
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        if status in (401, 403):
            st.error("Revisá la clave de OpenAI y el acceso al modelo.")
        elif status == 429:
            st.error("OpenAI alcanzó un límite. Revisá la cuota o intentá más tarde.")
        else:
            st.error(f"OpenAI rechazó la solicitud (HTTP {status}).")
        return None
    except httpx.RequestError:
        st.error("No se pudo completar la conexión con OpenAI. Intentá de nuevo.")
        return None

    if not isinstance(answer, str) or not answer.strip() or metrics is None:
        st.error("La estimación llegó incompleta. Intentá de nuevo.")
        return None
    return answer, metrics


st.set_page_config(page_title="Estimador CAG")
st.title("Estimador CAG")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "last_metrics" not in st.session_state:
    st.session_state.last_metrics = None

messages: list[ChatMessage] = st.session_state.messages
for message in messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Pegá una transcripción o pedí un ajuste"):
    if prompt := prompt.strip():
        user_message: ChatMessage = {"role": "user", "content": prompt}
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            result = _show_estimation([*messages, user_message])

        if result is not None:
            answer, metrics = result
            messages.extend([user_message, {"role": "assistant", "content": answer}])
            st.session_state.last_metrics = metrics

_render_sidebar(st.session_state.last_metrics)
