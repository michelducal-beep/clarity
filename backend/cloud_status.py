import os
import re


async def claude_metadata(client):
    """Model availability only. No prompts, portfolio data or text generation."""
    model = os.getenv("ANTHROPIC_MODEL", "")
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key or not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", model):
        return "missing_or_invalid"
    if os.getenv("CLARITY_CLOUD_AI_ENABLED") != "1":
        return "disabled"
    try:
        response = await client.get(
            "https://api.anthropic.com/v1/models/" + model,
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
        )
        if response.status_code == 429:
            return "rate_limited"
        if response.status_code != 200:
            return "unverified"
        body = response.json()
        return (
            "metadata_verified"
            if body.get("type") == "model" and body.get("id")
            else "unverified"
        )
    except Exception:
        return "unverified"
