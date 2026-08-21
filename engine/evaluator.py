from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable

from .models import AuditRecord, Decision, DecisionResult, ExpenseClaim, PolicyRule
from .rule_engine import RuleEngine


def evaluate_claims(claims: Iterable[ExpenseClaim], rules: Iterable[PolicyRule]):
    engine = RuleEngine(rules)
    results = []
    audits = []
    rules_by_id = {r.rule_id: r for r in rules}

    for claim in claims:
        result = engine.evaluate(claim)
        result.evaluated_at = datetime.now(timezone.utc)
        results.append(result)
        selected_rule = rules_by_id.get(result.matched_rule_id or "")
        audits.append(
            AuditRecord(
                claim_id=claim.claim_id,
                original_decision=result.decision,
                matched_rule_id=result.matched_rule_id,
                matched_rule_name=result.matched_rule_name,
                rule_priority=selected_rule.priority if selected_rule else None,
                evaluation_trace=result.evaluation_trace,
                final_decision=result.final_decision,
            )
        )
    return results, audits


def deterministic_explanation(claim: ExpenseClaim, result: DecisionResult, rules: dict[str, PolicyRule]) -> str:
    if result.status == "INVALID_CLAIM":
        return result.rationale
    if result.status == "NO_MATCH":
        return result.rationale
    rule = rules.get(result.matched_rule_id or "")
    if not rule:
        return result.rationale
    condition_parts = []
    if rule.department:
        condition_parts.append(f"department is {rule.department}")
    if rule.category:
        condition_parts.append(f"category is {rule.category}")
    if rule.minimum_amount is not None:
        condition_parts.append(f"amount is at least ${rule.minimum_amount:,.2f}")
    if rule.maximum_amount is not None:
        condition_parts.append(f"amount is at most ${rule.maximum_amount:,.2f}")
    condition = " and ".join(condition_parts) or "the rule is unconditional"
    return (
        f"{claim.claim_id} was {result.decision.value.lower()} because rule {rule.rule_id} "
        f"({rule.name}) matched: {condition}. "
        f"The rule has priority {rule.priority}."
    )
