# PolicyPilot — AI-Assisted Expense Approval Agent

PolicyPilot is a local, interview-ready demonstration of a policy-driven expense approval workflow.

## Project Overview

The application accepts configurable business policies, evaluates a batch of synthetic expense claims, produces `APPROVE`, `REJECT`, or `ESCALATE`, and records a traceable explanation for every automated decision.

## Problem Statement

The Supervity assessment requires genuinely configurable rules, batch processing, traceability, non-technical rule editing, edge-case handling, and transparent reasoning.

## Solution

```text
Natural-Language Policy
        ↓
Policy Parser
        ↓
Pydantic Validation
        ↓
JSON Policy Store
        ↓
Deterministic Rule Engine
        ↓
Decision + Evaluation Trace
        ↓
Human Review / Audit Log
```

The deterministic rule engine is the source of truth for policy decisions. AI is supplementary and cannot override deterministic policy evaluation.

## Tech Stack

- Python 3.11+
- Streamlit
- Pandas
- Pydantic
- python-dotenv
- pytest
- Optional Anthropic Claude API

## Features

- Dashboard with decision metrics
- 20 synthetic claims
- Configurable JSON policy rules
- Natural-language policy parser
- Rule priority and conflict resolution
- Boundary and invalid-claim handling
- Claim-level evaluation trace
- Human approval/rejection override for escalations
- Persistent audit log
- Grounded assistant
- Optional Claude explanation
- Automated tests

## Rule Engine

Rules are stored in `data/rules.json`, not embedded in Python source code.

Higher priority wins when multiple rules match. Disabled rules are ignored.

If no rule safely applies, the engine returns `ESCALATE`.

Invalid amounts and missing required fields also return `ESCALATE` rather than silently guessing.

## Conflict Resolution

Example:

- R001: Sales up to $500 → APPROVE, priority 10
- R002: Any expense above $2,000 → ESCALATE, priority 100

A claim matching both is `ESCALATE` because R002 has the higher priority. The evaluation trace exposes the matched rules and resolution.

## Ambiguity Handling

The built-in parser intentionally supports common patterns such as:

> Auto-approve expenses under $500 for Sales.

If a policy cannot be safely parsed, it is rejected with an actionable message and is not saved.

## Human-in-the-Loop

`ESCALATE` is a review state, not a dead end. A reviewer can manually approve or reject an escalated claim and optionally record a reason. The override is stored in the audit log.

## AI Usage

AI is optional. Without an API key, the complete core application remains functional.

When configured, Claude receives only structured claim facts, the already-determined result, the matched rule, and the evaluation trace. It can explain the decision but cannot alter it.

## Installation

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install:

```bash
pip install -r requirements.txt
```

## Environment

Copy `.env.example` to `.env` and optionally add:

```text
ANTHROPIC_API_KEY=
```

No API key is required for the assessment demo.

## Running

```bash
streamlit run app.py
```

## Testing

```bash
pytest -q
```

## Example Policy

> Auto-approve expenses under $500 for Sales.

The parser converts it into a validated structured rule with a Sales department condition, a $500 maximum, and `APPROVE` as the decision.

## Example Decision

A $2,750 Sales claim matches the Sales rule only if its amount is within the Sales threshold; it also matches the global high-value escalation rule. The high-value rule has priority 100, so the final decision is `ESCALATE`.

## Design Tradeoff

“I intentionally separated policy evaluation from the LLM. The LLM can help translate or explain natural-language policies, but the final decision is produced by a deterministic rules engine. This makes the system auditable, reproducible, safer, and easier to debug.”

## Assumptions

- Amounts are evaluated in the currency stored on the claim; the sample data uses USD.
- Threshold comparisons are inclusive at explicitly configured boundaries.
- No matching rule means `ESCALATE`.
- Invalid claim data means `ESCALATE`.
- Rule IDs are unique.
- Priority is a non-negative integer.

## Future Improvements

- richer condition groups (`AND`/`OR`)
- versioned policies and effective dates
- database-backed audit storage
- role-based access control
- currency normalization
- richer natural-language parsing with schema-constrained LLM output

## Supervity Requirement Mapping

| Supervity Requirement | Implementation |
|---|---|
| Plain-English configurable rules | Rule Management + parser |
| Batch expense processing | Claims processor |
| Approve/Reject/Escalate | Deterministic engine |
| Traceable rationale | Evaluation trace |
| Non-technical rule editing | Rule UI |
| Edge cases | Validation + escalation |
| Transparent rules | JSON configuration + priorities |
| Human review | Manual override |
| Auditability | Audit Log |

## Demo Walkthrough

1. Open Dashboard.
2. Process Claims.
3. Show the three decision classes and approval rate.
4. Open a conflict case such as `EXP-1003` or `EXP-1007`.
5. Expand the evaluation trace.
6. Open Policy Rules and parse a new natural-language policy.
7. Save it only after validation.
8. Open an escalated claim and perform a human override.
9. Open Audit Log and show the stored evidence.

## Five-Minute Presentation

### 0:00–2:00 — Architecture

“PolicyPilot separates policy interpretation from policy enforcement. Business rules live outside the source code as validated JSON. The parser converts common natural-language policies into structured Pydantic models. The deterministic rule engine evaluates claims and resolves conflicts using explicit priority. This is deliberate: the LLM is not the final decision maker.”

### 2:00–4:00 — Live Application

“Here is the dashboard with 20 synthetic claims. I can process the entire batch and see approve, reject, and escalate counts. I can filter claims and inspect a decision. The trace shows each condition, matching rule, priority comparison, and final decision. From the Rules page, a non-technical user can enter a sentence such as ‘Auto-approve expenses under $500 for Sales’, preview the structured rule, and save it only after validation. Escalated claims can be manually approved or rejected, and the override is audited.”

### 4:00–5:00 — Design Tradeoff

“The key engineering decision is that deterministic policy evaluation remains the source of truth. AI can help parse or explain, but it cannot change the decision. That gives us reproducibility, auditability, predictable edge-case behavior, and a clean human-in-the-loop path.”

## GitHub Submission Checklist

- [ ] Remove `.venv`
- [ ] Keep `.env` out of Git
- [ ] Run `pytest -q`
- [ ] Run `streamlit run app.py`
- [ ] Process sample claims
- [ ] Test adding/editing/disabling a rule
- [ ] Test human override
- [ ] Verify `data/audit_log.json`
- [ ] Commit README and all source/data files
- [ ] Add a screenshot/GIF only if useful

## Final Quality Checklist

- [x] Rules outside source code
- [x] Deterministic decisions
- [x] Priority-based conflict resolution
- [x] Traceable rationale
- [x] Edge-case escalation
- [x] Human override
- [x] Audit log
- [x] Optional AI
- [x] No API key required
- [x] Test suite included
