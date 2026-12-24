import json
from functools import lru_cache

from groq import Groq

from app.config import settings


@lru_cache(maxsize=1)
def client() -> Groq:
    return Groq(api_key=settings.groq_api_key, max_retries=10, timeout=60)


def structured(model: str, system: str, user: str, name: str, schema: dict) -> dict:
    """One call with strict JSON-schema output (constrained decoding on Groq's gpt-oss models)."""
    resp = client().chat.completions.create(
        model=model,
        temperature=0,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        response_format={"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}},
    )
    return json.loads(resp.choices[0].message.content)


def strict_object(properties: dict) -> dict:
    """Groq strict mode wants every property required and no extra keys."""
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}
