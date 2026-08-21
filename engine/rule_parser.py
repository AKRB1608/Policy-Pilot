from __future__ import annotations

import re
from typing import Optional

from .models import Decision, PolicyRule


class PolicyParseError(ValueError):
    pass


def _money(text: str) -> float:
    return float(text.replace(",", "").replace("$", "").strip())


def parse_natural_language_policy(text: str, rule_id: str, name: Optional[str] = None, priority: int = 50) -> PolicyRule:
    """Parse common business-policy patterns without requiring an LLM."""
    raw = " ".join(text.strip().split())
    if not raw:
        raise PolicyParseError("Enter a policy description.")

    lower = raw.casefold()

    if "approve" in lower or "auto-approve" in lower or "auto approve" in lower:
        decision = Decision.APPROVE
    elif "reject" in lower or "deny" in lower:
        decision = Decision.REJECT
    elif "escalate" in lower or "review" in lower:
        decision = Decision.ESCALATE
    else:
        raise PolicyParseError("Could not identify APPROVE, REJECT, or ESCALATE.")

    dept = None
    m = re.search(r"\bfor\s+([A-Za-z][A-Za-z &/-]*?)(?=\s+(?:expenses?|claims?|purchases?|under|over|above|below|between|at|with)\b|[.,]|$)", raw, re.I)
    if m:
        candidate = m.group(1).strip()
        if candidate.casefold() not in {"all", "any", "employees"}:
            dept = candidate

    category = None
    category_patterns = [
        r"(?:for|on)\s+([A-Za-z][A-Za-z &/-]*?)\s+(?:purchases?|expenses?)\b",
        r"\b([A-Za-z][A-Za-z &/-]*?)\s+(?:purchases?|expenses?)\b",
    ]
    for pat in category_patterns:
        cm = re.search(pat, raw, re.I)
        if cm:
            candidate = cm.group(1).strip()
            if candidate.casefold() not in {"all", "any", "the"} and candidate.casefold() != (dept or "").casefold():
                category = candidate
                break

    minimum = None
    maximum = None

    between = re.search(r"\bbetween\s+\$?([\d,]+(?:\.\d+)?)\s+and\s+\$?([\d,]+(?:\.\d+)?)", raw, re.I)
    if between:
        minimum, maximum = _money(between.group(1)), _money(between.group(2))
    else:
        under = re.search(r"\b(?:under|below|less than)\s+\$?([\d,]+(?:\.\d+)?)", raw, re.I)
        over = re.search(r"\b(?:over|above|greater than|more than)\s+\$?([\d,]+(?:\.\d+)?)", raw, re.I)
        if under:
            maximum = _money(under.group(1))
        if over:
            minimum = _money(over.group(1))

    if minimum is None and maximum is None and not dept and not category:
        raise PolicyParseError(
            "No supported condition was detected. Try a department, category, or amount threshold."
        )

    rule_name = name.strip() if name and name.strip() else raw[:70]
    return PolicyRule(
        rule_id=rule_id.strip().upper(),
        name=rule_name,
        description=raw,
        department=dept,
        category=category,
        minimum_amount=minimum,
        maximum_amount=maximum,
        decision=decision,
        priority=priority,
        enabled=True,
    )
