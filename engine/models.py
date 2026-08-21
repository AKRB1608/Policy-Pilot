from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Decision(str, Enum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    ESCALATE = "ESCALATE"


class ExpenseClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str
    employee: str
    department: str
    category: str
    amount: float
    currency: str = "USD"
    date: date
    description: str
    manager: str
    location: str

    @field_validator("amount")
    @classmethod
    def amount_must_be_finite(cls, value: float) -> float:
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("Amount must be a finite number.")
        return value


class PolicyRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule_id: str
    name: str
    description: str
    department: Optional[str] = None
    category: Optional[str] = None
    minimum_amount: Optional[float] = None
    maximum_amount: Optional[float] = None
    decision: Decision
    priority: int = Field(default=50, ge=0)
    enabled: bool = True

    @field_validator("minimum_amount", "maximum_amount")
    @classmethod
    def non_negative_threshold(cls, value: Optional[float]) -> Optional[float]:
        if value is not None and value < 0:
            raise ValueError("Thresholds cannot be negative.")
        return value

    @field_validator("maximum_amount")
    @classmethod
    def maximum_not_below_minimum(cls, value: Optional[float], info):
        minimum = info.data.get("minimum_amount")
        if value is not None and minimum is not None and value < minimum:
            raise ValueError("maximum_amount cannot be below minimum_amount.")
        return value


class DecisionResult(BaseModel):
    claim_id: str
    decision: Decision
    matched_rule_id: Optional[str] = None
    matched_rule_name: Optional[str] = None
    rationale: str
    evaluation_trace: list[str] = Field(default_factory=list)
    status: str = "AUTOMATED"
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    human_override: Optional[Decision] = None
    reviewer_reason: Optional[str] = None
    reviewer: Optional[str] = None
    override_at: Optional[datetime] = None

    @property
    def final_decision(self) -> Decision:
        return self.human_override or self.decision


class AuditRecord(BaseModel):
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    claim_id: str
    original_decision: Decision
    matched_rule_id: Optional[str]
    matched_rule_name: Optional[str]
    rule_priority: Optional[int]
    evaluation_trace: list[str]
    final_decision: Decision
    human_override: Optional[Decision] = None
    reason: Optional[str] = None
