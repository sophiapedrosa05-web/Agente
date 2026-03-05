from __future__ import annotations

import json
import logging

from openai import OpenAI
from openai.types.chat import ChatCompletionMessageParam

from analyst.agent.prompts import ANALYSIS_PROMPT, EMAIL_HTML_PROMPT, SYSTEM_PROMPT
from analyst.agent.tools import TOOLS, ToolContext
from analyst.config import Settings

logger = logging.getLogger(__name__)


def _run_tool_loop(
    client: OpenAI,
    settings: Settings,
    messages: list[ChatCompletionMessageParam],
    tools: list | None,
    max_iterations: int,
) -> str:
    """Loop genérico: llama al LLM, despacha tools, repite hasta finish."""
    for iteration in range(1, max_iterations + 1):
        logger.info("Iteración %d/%d", iteration, max_iterations)

        kwargs: dict = dict(
            model=settings.llm_model,
            messages=messages,
            temperature=settings.agent_temperature,
        )
        if tools:
            kwargs["tools"] = tools

        response = client.chat.completions.create(**kwargs)
        choice = response.choices[0]
        message = choice.message

        # Append assistant message
        assistant_msg: dict = {"role": "assistant", "content": message.content or ""}
        if message.tool_calls:
            assistant_msg["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in message.tool_calls
            ]
        messages.append(assistant_msg)

        if choice.finish_reason == "stop" or not message.tool_calls:
            return message.content or ""

        # Dispatch tool calls - this only happens when tools is not None
        # and the ToolContext is passed via closure
        yield_results = []
        for tc in message.tool_calls:
            fn_name = tc.function.name
            try:
                fn_args = json.loads(tc.function.arguments)
            except json.JSONDecodeError:
                fn_args = {}
            logger.info("Tool call: %s(%s)", fn_name, fn_args)
            # _tool_ctx is injected by the caller
            result = _current_tool_ctx.dispatch(fn_name, fn_args)
            yield_results.append((tc.id, result))

        for tool_call_id, result in yield_results:
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call_id,
                    "content": result,
                }
            )

    logger.warning("Se alcanzó el máximo de iteraciones (%d)", max_iterations)
    return messages[-1].get("content", "") if isinstance(messages[-1], dict) else ""


# Module-level context for tool dispatch (set before calling _run_tool_loop)
_current_tool_ctx: ToolContext


def run_analysis(
    client: OpenAI,
    settings: Settings,
    tool_ctx: ToolContext,
) -> str:
    """Fase 1: Análisis con tools. Retorna texto plano del reporte."""
    global _current_tool_ctx
    _current_tool_ctx = tool_ctx

    messages: list[ChatCompletionMessageParam] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": ANALYSIS_PROMPT},
    ]

    logger.info("Iniciando Fase 1: Análisis")
    return _run_tool_loop(
        client, settings, messages, TOOLS, settings.agent_max_iterations
    )


def run_html_generation(
    client: OpenAI,
    settings: Settings,
    analysis: str,
) -> str:
    """Fase 2: Convierte el análisis a HTML. Sin tools."""
    messages: list[ChatCompletionMessageParam] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": EMAIL_HTML_PROMPT.format(analysis=analysis),
        },
    ]

    logger.info("Iniciando Fase 2: Generación HTML")
    result = _run_tool_loop(client, settings, messages, None, 1)

    # Strip markdown code fences if present
    result = result.strip()
    if result.startswith("```"):
        lines = result.split("\n")
        # Remove first line (```html) and last line (```)
        if lines[-1].strip() == "```":
            lines = lines[1:-1]
        else:
            lines = lines[1:]
        result = "\n".join(lines)

    return result
