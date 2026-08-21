from __future__ import annotations

from typing import Iterable

from .models import Decision, DecisionResult, ExpenseClaim, PolicyRule


class RuleEngine:
    """Deterministic policy evaluator. This is the source of truth for decisions."""

    def __init__(self, rules: Iterable[PolicyRule]):
        self.rules = [rule for rule in rules if rule.enabled]

    @staticmethod
    def _matches(claim: ExpenseClaim, rule: PolicyRule, trace: list[str]) -> bool:
        matched = True

        if rule.department is not None:
            ok = claim.department.strip().casefold() == rule.department.strip().casefold()
            trace.append(
                f"Rule {rule.rule_id}: department {claim.department!r} "
                f"{'MATCH' if ok else 'NO MATCH'} (expected {rule.department!r})"
            )
            matched &= ok

        if rule.category is not None:
            ok = claim.category.strip().casefold() == rule.category.strip().casefold()
            trace.append(
                f"Rule {rule.rule_id}: category {claim.category!r} "
                f"{'MATCH' if ok else 'NO MATCH'} (expected {rule.category!r})"
            )
            matched &= ok

        if rule.minimum_amount is not None:
            ok = claim.amount >= rule.minimum_amount
            trace.append(
                f"Rule {rule.rule_id}: amount ${claim.amount:,.2f} >= "
                f"${rule.minimum_amount:,.2f} → {'MATCH' if ok else 'NO MATCH'}"
            )
            matched &= ok

        if rule.maximum_amount is not None:
            ok = claim.amount <= rule.maximum_amount
            trace.append(
                f"Rule {rule.rule_id}: amount ${claim.amount:,.2f} <= "
                f"${rule.maximum_amount:,.2f} → {'MATCH' if ok else 'NO MATCH'}"
            )
            matched &= ok

        if (
            rule.department is None
            and rule.category is None
            and rule.minimum_amount is None
            and rule.maximum_amount is None
        ):
            trace.append(f"Rule {rule.rule_id}: unconditional rule → MATCH")

        return bool(matched)

    def evaluate(self, claim: ExpenseClaim) -> DecisionResult:
        trace = [
            f"Claim {claim.claim_id}: department={claim.department!r}, "
            f"category={claim.category!r}, amount={claim.amount:,.2f} {claim.currency}"
        ]

        if claim.amount <= 0:
            trace.append("Validation: amount must be greater than zero → INVALID")
            return DecisionResult(
                claim_id=claim.claim_id,
                decision=Decision.ESCALATE,
                rationale="Invalid claim amount. Human review is required.",
                evaluation_trace=trace,
                status="INVALID_CLAIM",
            )

        if not claim.department.strip():
            trace.append("Validation: department is missing → INVALID")
            return DecisionResult(
                claim_id=claim.claim_id,
                decision=Decision.ESCALATE,
                rationale="Department is missing. Human review is required.",
                evaluation_trace=trace,
                status="INVALID_CLAIM",
            )

        if not claim.category.strip():
            trace.append("Validation: category is missing → INVALID")
            return DecisionResult(
                claim_id=claim.claim_id,
                decision=Decision.ESCALATE,
                rationale="Category is missing. Human review is required.",
                evaluation_trace=trace,
                status="INVALID_CLAIM",
            )

        matches: list[PolicyRule] = []
        for rule in self.rules:
            rule_trace: list[str] = []
            if self._matches(claim, rule, rule_trace):
                matches.append(rule)
                trace.extend(rule_trace)
                trace.append(f"Rule {rule.rule_id} → MATCH")
            else:
                trace.extend(rule_trace)
                trace.append(f"Rule {rule.rule_id} → NO MATCH")

        if not matches:
            trace.append("No applicable policy rule was found → ESCALATE")
            return DecisionResult(
                claim_id=claim.claim_id,
                decision=Decision.ESCALATE,
                rationale="No applicable policy rule was found. Human review is required.",
                evaluation_trace=trace,
                status="NO_MATCH",
            )

        matches.sort(key=lambda r: (-r.priority, r.rule_id))
        selected = matches[0]
        trace.append(
            "Matched rules: " + ", ".join(f"{r.rule_id}(priority={r.priority})" for r in matches)
        )
        if len(matches) > 1:
            trace.append(
                f"Conflict resolution: {selected.rule_id} wins because it has the highest priority "
                f"({selected.priority})."
            )
        else:
            trace.append(f"No higher-priority matching rule than {selected.rule_id}.")

        trace.append(f"Final decision → {selected.decision.value}")

        rationale = (
            f"{selected.name} matched the claim. "
            f"Priority {selected.priority} selected this rule"
            + (" over other matching rules." if len(matches) > 1 else ".")
        )

        return DecisionResult(
            claim_id=claim.claim_id,
            decision=selected.decision,
            matched_rule_id=selected.rule_id,
            matched_rule_name=selected.name,
            rationale=rationale,
            evaluation_trace=trace,
            status="AUTOMATED",
        )
