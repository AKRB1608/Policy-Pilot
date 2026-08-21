from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from engine.evaluator import deterministic_explanation, evaluate_claims
from engine.models import Decision, DecisionResult, ExpenseClaim, PolicyRule
from engine.rule_parser import PolicyParseError, parse_natural_language_policy
from services.ai_service import explain_with_ai, is_available
from utils.storage import load_audit_log, load_json, load_rules, save_json

load_dotenv()

BASE = Path(__file__).parent
RULES_PATH = BASE / "data" / "rules.json"
CLAIMS_PATH = BASE / "data" / "claims.csv"
AUDIT_PATH = BASE / "data" / "audit_log.json"

st.set_page_config(page_title="PolicyPilot", page_icon="🛡️", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 1.2rem; padding-bottom: 2rem;}
[data-testid="stMetricValue"] {font-size: 1.65rem;}
.small-muted {color:#6b7280; font-size:0.88rem;}
.rule-card {padding:0.7rem 0; border-bottom:1px solid #e5e7eb;}
</style>
""", unsafe_allow_html=True)


def load_claims():
    df = pd.read_csv(CLAIMS_PATH, dtype={"department":"string","category":"string"})
    claims = []
    errors = {}
    for _, row in df.iterrows():
        data = row.to_dict()
        data["department"] = "" if pd.isna(data["department"]) else str(data["department"])
        data["category"] = "" if pd.isna(data["category"]) else str(data["category"])
        try:
            claims.append(ExpenseClaim.model_validate(data))
        except Exception as exc:
            errors[str(data.get("claim_id", "UNKNOWN"))] = str(exc)
    return df, claims, errors


def save_rules(rules):
    save_json(RULES_PATH, rules)


def save_audits(audits):
    save_json(AUDIT_PATH, audits)


def process_claims():
    _, claims, errors = load_claims()
    rules = load_rules(RULES_PATH)
    results, audits = evaluate_claims(claims, rules)
    for claim_id, message in errors.items():
        results.append(DecisionResult(
            claim_id=claim_id,
            decision=Decision.ESCALATE,
            rationale=f"Malformed claim: {message}. Human review is required.",
            evaluation_trace=[f"Claim validation failed → {message}"],
            status="INVALID_CLAIM",
        ))
    save_audits(audits)
    st.session_state["results"] = {r.claim_id: r.model_dump(mode="json") for r in results}
    st.session_state["processed_at"] = datetime.now().isoformat(timespec="seconds")


def get_results():
    raw = st.session_state.get("results", {})
    return {k: DecisionResult.model_validate(v) for k, v in raw.items()}


def decision_badge(decision):
    return {"APPROVE":"🟢 APPROVE","REJECT":"🔴 REJECT","ESCALATE":"🟠 ESCALATE"}[decision.value]


def sidebar():
    st.sidebar.title("🛡️ PolicyPilot")
    st.sidebar.caption("AI-assisted expense approval agent")
    page = st.sidebar.radio(
        "Navigation",
        ["Dashboard", "Claims", "Policy Rules", "Audit Log", "AI Assistant"],
    )
    st.sidebar.divider()
    st.sidebar.caption("Architecture")
    st.sidebar.code("Natural Language\n      ↓\nPolicy Parser\n      ↓\nValidated Rules\n      ↓\nDeterministic Engine\n      ↓\nDecision + Trace\n      ↓\nAudit / Human Review", language="text")
    st.sidebar.info("AI is supplementary. The deterministic rule engine is the source of truth.")
    return page


def dashboard():
    st.title("Policy Decision Dashboard")
    st.caption("Batch evaluation of synthetic expense claims using configurable policy rules.")

    if st.button("⚙️ Process Claims", type="primary", use_container_width=True):
        process_claims()
        st.rerun()

    results = get_results()
    _, claims, errors = load_claims()
    if not results:
        st.warning("No evaluation has been run in this session yet.")
        st.write("The sample dataset is ready. Click **Process Claims** to generate decisions and audit records.")
        return

    decisions = [r.final_decision.value for r in results.values()]
    total = len(results)
    approved = decisions.count("APPROVE")
    rejected = decisions.count("REJECT")
    escalated = decisions.count("ESCALATE")
    total_value = sum(c.amount for c in claims if c.claim_id in results)
    approval_rate = approved / total * 100 if total else 0

    a,b,c,d,e,f = st.columns(6)
    a.metric("TOTAL CLAIMS", total)
    b.metric("APPROVED", approved)
    c.metric("REJECTED", rejected)
    d.metric("ESCALATED", escalated)
    e.metric("TOTAL VALUE", f"${total_value:,.0f}")
    f.metric("APPROVAL RATE", f"{approval_rate:.1f}%")

    st.subheader("Decision distribution")
    chart = pd.DataFrame({"Decision":["APPROVE","REJECT","ESCALATE"],"Count":[approved,rejected,escalated]}).set_index("Decision")
    st.bar_chart(chart)

    st.subheader("Claims")
    claim_map = {c.claim_id:c for c in claims}
    rows=[]
    for cid, r in results.items():
        c = claim_map.get(cid)
        rows.append({
            "Claim ID": cid,
            "Employee": c.employee if c else "—",
            "Department": c.department if c else "—",
            "Amount": c.amount if c else None,
            "Decision": r.final_decision.value,
            "Rule": r.matched_rule_id or "NONE",
            "Status": r.status,
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def claims_page():
    st.title("Claims")
    st.caption("Inspect individual claims, deterministic decisions, traces, and human overrides.")
    _, claims, errors = load_claims()
    results = get_results()
    if not results:
        st.info("Process claims from the Dashboard first.")
        return

    claim_map = {c.claim_id:c for c in claims}
    departments = sorted({c.department for c in claims if c.department})
    categories = sorted({c.category for c in claims if c.category})
    x,y,z = st.columns(3)
    decision_filter = x.selectbox("Decision", ["ALL","APPROVE","REJECT","ESCALATE"])
    dept_filter = y.selectbox("Department", ["ALL"] + departments)
    cat_filter = z.selectbox("Category", ["ALL"] + categories)

    filtered=[]
    for cid, r in results.items():
        c=claim_map.get(cid)
        if not c: continue
        if decision_filter != "ALL" and r.final_decision.value != decision_filter: continue
        if dept_filter != "ALL" and c.department != dept_filter: continue
        if cat_filter != "ALL" and c.category != cat_filter: continue
        filtered.append(cid)

    selected = st.selectbox("Select claim", filtered)
    c = claim_map[selected]
    r = results[selected]
    rules = {x.rule_id:x for x in load_rules(RULES_PATH)}

    st.markdown(f"### {selected} — {decision_badge(r.final_decision)}")
    if r.human_override:
        st.warning(f"Human override applied: {r.human_override.value}. Reason: {r.reviewer_reason or 'Not supplied.'}")

    left,right = st.columns(2)
    with left:
        st.subheader("Claim Information")
        st.json(c.model_dump(mode="json"))
    with right:
        st.subheader("Applied Rule")
        if r.matched_rule_id and r.matched_rule_id in rules:
            rule=rules[r.matched_rule_id]
            st.write(f"**{rule.rule_id} — {rule.name}**")
            st.write(rule.description)
            st.write(f"Priority: **{rule.priority}**")
        else:
            st.write("No policy rule matched.")

        st.subheader("Decision Explanation")
        st.write(deterministic_explanation(c, r, rules))

    with st.expander("Evaluation Trace", expanded=True):
        for i, line in enumerate(r.evaluation_trace, 1):
            st.write(f"{i}. {line}")

    if r.final_decision == Decision.ESCALATE:
        st.subheader("Human Review")
        reviewer = st.text_input("Reviewer name", key=f"reviewer_{selected}")
        reason = st.text_area("Reviewer reason (optional)", key=f"reason_{selected}")
        p,q = st.columns(2)
        if p.button("✅ Approve Manually", key=f"approve_{selected}"):
            apply_override(selected, Decision.APPROVE, reviewer, reason)
            st.rerun()
        if q.button("❌ Reject Manually", key=f"reject_{selected}"):
            apply_override(selected, Decision.REJECT, reviewer, reason)
            st.rerun()

    st.subheader("Explain with AI")
    if is_available():
        if st.button("✨ Explain with AI", key=f"ai_{selected}"):
            rule_data = rules[r.matched_rule_id].model_dump(mode="json") if r.matched_rule_id in rules else None
            try:
                text = explain_with_ai(c.model_dump(mode="json"), r.model_dump(mode="json"), rule_data)
                st.success("AI-assisted explanation")
                st.write(text)
            except Exception as exc:
                st.error(f"AI explanation unavailable: {exc}")
    else:
        st.caption("Deterministic explanation is active. Add ANTHROPIC_API_KEY to enable optional AI explanations.")


def apply_override(claim_id, decision, reviewer, reason):
    results=get_results()
    r=results[claim_id]
    r.human_override=decision
    r.reviewer=reviewer.strip() or "Reviewer"
    r.reviewer_reason=reason.strip() or None
    r.override_at=datetime.now()
    r.status="HUMAN_OVERRIDDEN"
    st.session_state["results"][claim_id]=r.model_dump(mode="json")
    audits=load_audit_log(AUDIT_PATH)
    for a in audits:
        if a.claim_id == claim_id:
            a.human_override=decision
            a.final_decision=decision
            a.reason=r.reviewer_reason
            break
    save_audits(audits)


def rules_page():
    st.title("Policy Rules")
    st.caption("Business users can manage validated policy configuration without editing Python code.")
    rules=load_rules(RULES_PATH)

    with st.expander("➕ Create rule from plain English", expanded=True):
        text=st.text_area("Business policy", placeholder="Auto-approve expenses under $500 for Sales.")
        c1,c2,c3=st.columns(3)
        rule_id=c1.text_input("Rule ID", value=f"R{max([int(r.rule_id[1:]) for r in rules if r.rule_id[1:].isdigit()] or [0])+1:03d}")
        name=c2.text_input("Rule name")
        priority=c3.number_input("Priority", min_value=0, value=50, step=10)
        if st.button("Parse & Preview"):
            try:
                parsed=parse_natural_language_policy(text, rule_id, name, int(priority))
                st.session_state["parsed_rule"]=parsed.model_dump(mode="json")
            except (PolicyParseError, ValueError) as exc:
                st.error(str(exc))
        if "parsed_rule" in st.session_state:
            parsed=PolicyRule.model_validate(st.session_state["parsed_rule"])
            st.json(parsed.model_dump(mode="json"))
            if st.button("Save validated rule"):
                if any(r.rule_id == parsed.rule_id for r in rules):
                    st.error("Rule ID already exists.")
                else:
                    rules.append(parsed)
                    save_rules(rules)
                    del st.session_state["parsed_rule"]
                    st.success("Validated rule saved.")
                    st.rerun()

    st.subheader("Configured policies")
    for rule in rules:
        with st.container(border=True):
            a,b,c,d=st.columns([1.5,3,1.5,1.2])
            a.write(f"**{rule.rule_id}**")
            b.write(f"**{rule.name}**\n\n{rule.description}")
            c.write(f"{rule.decision.value}\n\nPriority {rule.priority}")
            if d.button("Disable" if rule.enabled else "Enable", key=f"toggle_{rule.rule_id}"):
                rule.enabled=not rule.enabled
                save_rules(rules)
                st.rerun()
            st.caption(
                f"Department={rule.department or 'ANY'} · Category={rule.category or 'ANY'} · "
                f"Min={rule.minimum_amount if rule.minimum_amount is not None else '—'} · "
                f"Max={rule.maximum_amount if rule.maximum_amount is not None else '—'} · "
                f"Status={'Enabled' if rule.enabled else 'Disabled'}"
            )
            edit_col, delete_col = st.columns(2)
            if edit_col.button("Edit", key=f"edit_{rule.rule_id}"):
                st.session_state["editing_rule"]=rule.model_dump(mode="json")
            if delete_col.button("Delete", key=f"delete_{rule.rule_id}"):
                rules=[r for r in rules if r.rule_id != rule.rule_id]
                save_rules(rules)
                st.rerun()

    if "editing_rule" in st.session_state:
        st.divider()
        st.subheader("Edit rule")
        current=PolicyRule.model_validate(st.session_state["editing_rule"])
        with st.form("edit_rule"):
            en=st.text_input("Name", current.name)
            desc=st.text_area("Description", current.description)
            dept=st.text_input("Department", current.department or "")
            cat=st.text_input("Category", current.category or "")
            minv=st.number_input("Minimum amount", min_value=0.0, value=float(current.minimum_amount or 0), step=100.0)
            maxv=st.number_input("Maximum amount (0 = none)", min_value=0.0, value=float(current.maximum_amount or 0), step=100.0)
            dec=st.selectbox("Decision", [d.value for d in Decision], index=[d.value for d in Decision].index(current.decision.value))
            pri=st.number_input("Priority", min_value=0, value=current.priority, step=10)
            enabled=st.checkbox("Enabled", current.enabled)
            if st.form_submit_button("Save changes"):
                try:
                    updated=PolicyRule(
                        rule_id=current.rule_id,name=en,description=desc,
                        department=dept or None,category=cat or None,
                        minimum_amount=minv if minv else None,maximum_amount=maxv if maxv else None,
                        decision=Decision(dec),priority=int(pri),enabled=enabled
                    )
                    rules=[updated if r.rule_id==updated.rule_id else r for r in rules]
                    save_rules(rules)
                    del st.session_state["editing_rule"]
                    st.success("Rule updated.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))


def audit_page():
    st.title("Audit Log")
    st.caption("Every processed claim leaves a traceable record.")
    audits=load_audit_log(AUDIT_PATH)
    if not audits:
        st.info("No audit records yet. Process claims from the Dashboard.")
        return
    rows=[]
    for a in audits:
        rows.append({
            "Timestamp": a.timestamp.isoformat(),
            "Claim": a.claim_id,
            "Original": a.original_decision.value,
            "Rule": a.matched_rule_id or "NONE",
            "Priority": a.rule_priority if a.rule_priority is not None else "—",
            "Final": a.final_decision.value,
            "Human Override": a.human_override.value if a.human_override else "—",
            "Reason": a.reason or "",
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    selected=st.selectbox("Inspect audit trace", [a.claim_id for a in audits])
    record=next(a for a in audits if a.claim_id==selected)
    with st.expander(f"Trace — {selected}", expanded=True):
        for i,line in enumerate(record.evaluation_trace,1):
            st.write(f"{i}. {line}")


def assistant_page():
    st.title("AI Assistant")
    st.caption("Answers are grounded in stored evaluation results; it does not independently evaluate policy.")
    _, claims, _ = load_claims()
    results=get_results()
    if not results:
        st.info("Process claims first.")
        return
    claim_ids=list(results)
    cid=st.selectbox("Claim", claim_ids)
    question=st.text_input("Question", value=f"Why was {cid} escalated?")
    if st.button("Answer"):
        r=results[cid]
        c=next(x for x in claims if x.claim_id==cid)
        if "why" in question.casefold() or "reason" in question.casefold():
            st.success(deterministic_explanation(c, r, {x.rule_id:x for x in load_rules(RULES_PATH)}))
        else:
            st.info("This assistant is intentionally limited to stored decision facts. Inspect the claim trace for supported details.")
        with st.expander("Stored evidence"):
            st.json({
                "decision": r.final_decision.value,
                "matched_rule": r.matched_rule_id,
                "status": r.status,
                "evaluation_trace": r.evaluation_trace,
            })


page=sidebar()
if page=="Dashboard":
    dashboard()
elif page=="Claims":
    claims_page()
elif page=="Policy Rules":
    rules_page()
elif page=="Audit Log":
    audit_page()
else:
    assistant_page()
