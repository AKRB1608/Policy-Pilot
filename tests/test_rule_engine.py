from datetime import date

import pytest

from engine.models import Decision, ExpenseClaim, PolicyRule
from engine.rule_engine import RuleEngine


def claim(amount=350, department="Sales", category="Travel", claim_id="T"):
    return ExpenseClaim(
        claim_id=claim_id, employee="Test User", department=department,
        category=category, amount=amount, currency="USD", date=date(2026,8,1),
        description="Test", manager="Manager", location="Test City"
    )


def rule(rule_id, decision, priority=50, department=None, category=None, minv=None, maxv=None, enabled=True):
    return PolicyRule(
        rule_id=rule_id, name=rule_id, description=rule_id, decision=decision,
        priority=priority, department=department, category=category,
        minimum_amount=minv, maximum_amount=maxv, enabled=enabled
    )


def test_sales_under_threshold():
    r=RuleEngine([rule("R1",Decision.APPROVE,10,department="Sales",maxv=500)]).evaluate(claim(499))
    assert r.decision == Decision.APPROVE


def test_amount_above_escalation_threshold():
    r=RuleEngine([rule("R2",Decision.ESCALATE,100,minv=2000.01)]).evaluate(claim(2500))
    assert r.decision == Decision.ESCALATE


def test_rejection_threshold():
    r=RuleEngine([rule("R4",Decision.REJECT,120,minv=5000.01)]).evaluate(claim(5001))
    assert r.decision == Decision.REJECT


def test_boundary_amount():
    rules=[rule("R1",Decision.APPROVE,10,department="Sales",maxv=500)]
    assert RuleEngine(rules).evaluate(claim(500)).decision == Decision.APPROVE


def test_conflicting_rules():
    rules=[
        rule("LOW",Decision.APPROVE,10,department="Sales",maxv=5000),
        rule("HIGH",Decision.ESCALATE,100,minv=2000.01),
    ]
    r=RuleEngine(rules).evaluate(claim(2500))
    assert r.decision == Decision.ESCALATE
    assert r.matched_rule_id == "HIGH"


def test_priority_resolution():
    rules=[
        rule("A",Decision.APPROVE,20,maxv=5000),
        rule("B",Decision.REJECT,30,maxv=5000),
    ]
    r=RuleEngine(rules).evaluate(claim(300))
    assert r.matched_rule_id == "B"


def test_disabled_rule():
    r=RuleEngine([rule("OFF",Decision.REJECT,999,maxv=5000,enabled=False)]).evaluate(claim(300))
    assert r.decision == Decision.ESCALATE


def test_no_matching_rule():
    r=RuleEngine([rule("R1",Decision.APPROVE,10,department="Sales",maxv=500)]).evaluate(claim(900,department="Legal"))
    assert r.decision == Decision.ESCALATE
    assert r.status == "NO_MATCH"


def test_missing_department():
    r=RuleEngine([rule("R1",Decision.APPROVE,10,maxv=500)]).evaluate(claim(300,department=""))
    assert r.decision == Decision.ESCALATE
    assert r.status == "INVALID_CLAIM"


def test_invalid_amount():
    r=RuleEngine([rule("R1",Decision.APPROVE,10,maxv=500)]).evaluate(claim(0))
    assert r.decision == Decision.ESCALATE
    assert r.status == "INVALID_CLAIM"
