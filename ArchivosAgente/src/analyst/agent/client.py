from __future__ import annotations

from openai import OpenAI

from analyst.config import Settings


def create_client(settings: Settings) -> OpenAI:
    """Crea un cliente OpenAI apuntando al base_url configurado."""
    return OpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
    )
