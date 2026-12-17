from openai import OpenAI

from app.core.config import settings


client = OpenAI(
    api_key=settings.llm_api_key,
    base_url=settings.llm_base_url,
)


def chat(messages: list[dict], tools: list[dict] | None = None):
    response = client.chat.completions.create(
        model=settings.llm_model,
        messages=messages,
        tools=tools,
        tool_choice="auto" if tools else None,
    )
    return response
