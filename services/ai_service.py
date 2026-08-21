from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv

load_dotenv()


def is_available() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY"))


def explain_with_ai(claim: dict[str, Any], result: dict[str, Any], rule: dict[str, Any] | None) -> str:
    """Optional grounded explanation. The model receives only already-evaluated facts."""
    if not is_available():
        raise RuntimeError("ANTHROPIC_API_KEY is not configured.")

    from anthropic import Anthropic

    client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    prompt = (
        "Explain this expense-policy decision in concise plain English. "
        "Do not change, reinterpret, or question the final decision. "
        "Use only the supplied facts. Mention the matched rule and key trace evidence.\n\n"
        f"CLAIM:\n{claim}\n\nRESULT:\n{result}\n\nRULE:\n{rule}"
    )
    response = client.messages.create(
        model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest"),
        max_tokens=220,
        temperature=0,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(block.text for block in response.content if getattr(block, "type", "") == "text").strip()
