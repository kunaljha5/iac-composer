"""Research-agent LLM client.

Currently backed by AWS Bedrock (Nova Lite) via the unified Converse API. The
provider/model/region are configurable via .env. Credentials come from the standard
AWS chain (env vars, shared config, instance role). All calls degrade gracefully:
callers should treat failures as "no LLM available" and fall back.
"""
from backend.config import settings


def is_configured() -> bool:
    """Whether an LLM provider is wired up. Actual auth is validated at call time."""
    return settings.llm_provider == "bedrock"


def _bedrock_client():
    import boto3

    return boto3.client("bedrock-runtime", region_name=settings.bedrock_region)


def complete(prompt: str, *, system: str | None = None, max_tokens: int = 1024) -> str:
    """Single-turn completion. Raises on any provider/auth error."""
    if settings.llm_provider != "bedrock":
        raise RuntimeError(f"Unsupported llm_provider: {settings.llm_provider}")

    client = _bedrock_client()
    kwargs: dict = {
        "modelId": settings.bedrock_model_id,
        "messages": [{"role": "user", "content": [{"text": prompt}]}],
        "inferenceConfig": {"maxTokens": max_tokens, "temperature": 0.2},
    }
    if system:
        kwargs["system"] = [{"text": system}]
    resp = client.converse(**kwargs)
    return resp["output"]["message"]["content"][0]["text"].strip()
