"""Supported LLM API providers for bring-your-own-key settings.

The user only picks a provider and pastes their API key. The base URL
and default model for each provider are decided here, not by the user.
All of these expose an OpenAI-compatible chat completions API.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

PROVIDERS: dict[str, dict[str, str]] = {
    "Groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "openai/gpt-oss-120b",
    },
    "Google AI Studio": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-3.8-flash",
    },
    "OpenRouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "meta-llama/llama-3.3-70b-instruct",
    },
    "OpenAI": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
}

DEFAULT_PROVIDER = "Groq"


def provider_config(provider: str) -> dict[str, str] | None:
    return PROVIDERS.get(provider)


def test_api_key(provider: str, api_key: str) -> tuple[bool, str]:
    """Check a key against the provider. Returns (ok, message).

    Uses the models list endpoint, which validates the key without
    spending tokens on a completion.
    """
    config = provider_config(provider)
    if config is None:
        return False, f"Unknown provider: {provider}"
    api_key = api_key.strip().strip('"\'')
    request = urllib.request.Request(
        f"{config['base_url']}/models",
        headers={"Authorization": f"Bearer {api_key}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            json.loads(response.read() or b"{}")
        return True, f"Your {provider} API key is working."
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            body = json.loads(exc.read() or b"{}")
            error = body.get("error") or {}
            detail = (error.get("message", "") if isinstance(error, dict) else str(error))
            detail = detail or body.get("message", "") or body.get("detail", "")
        except Exception:
            pass
        suffix = f" Provider said: {detail}" if detail else ""
        if exc.code in (401, 403):
            return False, (f"{provider} rejected this API key."
                           f"{suffix} Check that the key is active and belongs "
                           f"to the selected {provider} account.")
        return False, f"{provider} returned an error ({exc.code}).{suffix}"
    except urllib.error.URLError as exc:
        reason = str(getattr(exc, "reason", "")).strip()
        detail = f" ({reason})" if reason else ""
        return False, f"Could not reach {provider}{detail}. Check your connection and try again."
    except TimeoutError:
        return False, f"{provider} timed out while checking the key. Try again."
    except Exception as exc:
        return False, f"Could not reach {provider}: {exc}"
