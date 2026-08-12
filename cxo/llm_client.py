"""
Thin wrapper around the Groq API so the rest of the app doesn't care which
SDK version or model string is in use. Swap providers here if needed.
"""

import os
from groq import Groq

DEFAULT_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

_client = None


def get_client() -> Groq:
    global _client
    if _client is None:
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError(
                "GROQ_API_KEY is not set. Export it before running the app, "
                "e.g. `export GROQ_API_KEY=gsk_...`"
            )
        _client = Groq(api_key=api_key)
    return _client


def complete(system_prompt: str, user_prompt: str, max_tokens: int = 400) -> str:
    """Single-turn completion: one persona, one prompt, one response.

    We intentionally do NOT maintain a running multi-turn `messages` list per
    persona. Each call is stateless and receives the full context it needs
    (persona system prompt + data grounding + conversation-so-far) explicitly
    in the user prompt. This keeps persona reasoning isolated per call while
    still sharing context -- see DESIGN_WRITEUP.md.
    """
    client = get_client()
    resp = client.chat.completions.create(
        model=DEFAULT_MODEL,
        max_tokens=max_tokens,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return (resp.choices[0].message.content or "").strip()
