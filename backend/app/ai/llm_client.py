import json
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


def get_client():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is missing. Add it to backend/.env and restart the API.")
    return OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")


def _model():
    return os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")


def ask_chat(messages: list, temperature: float = 0.65, max_tokens: int = 900) -> str:
    response = get_client().chat.completions.create(
        model=_model(), messages=messages, temperature=temperature, max_tokens=max_tokens
    )
    content = response.choices[0].message.content
    if not content:
        raise RuntimeError("The AI provider returned an empty response.")
    return content.strip()


def ask_json(system_prompt: str, user_prompt: str) -> dict:
    response = get_client().chat.completions.create(
        model=_model(),
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        max_tokens=900,
    )
    content = response.choices[0].message.content or "{}"
    return json.loads(content)
