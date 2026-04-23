"""Settlement document rendering (SPEC §10)."""
from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict


class SettlementDocInput(BaseModel):
    model_config = ConfigDict(frozen=True)

    party_a_name: str
    party_a_address: str | None = None
    party_b_name: str
    party_b_address: str | None = None
    dispute_summary: str
    settlement_terms: dict[str, str]
    # Optional rationale block (from Mediator.generate_rationale). When present,
    # it is rendered between the dispute summary and the terms so principals
    # can see the joint-principle reasoning alongside the proposal.
    rationale_summary: str | None = None
    rationale_why_this: str | None = None
    issue_rationales: list[dict[str, str]] = []
    signed_date: date | None = None


def render_settlement_markdown(doc: SettlementDocInput) -> str:
    terms_lines: list[str] = []
    for i, (issue, outcome) in enumerate(doc.settlement_terms.items(), start=1):
        terms_lines.append(f"{i}. **{issue}**: {outcome}")
    terms_block = "\n".join(terms_lines) if terms_lines else "(no terms)"

    rationale_block = ""
    if doc.rationale_summary or doc.rationale_why_this or doc.issue_rationales:
        rationale_parts = ["## Why this settlement"]
        if doc.rationale_summary:
            rationale_parts.append(doc.rationale_summary)
        if doc.rationale_why_this:
            rationale_parts.append(doc.rationale_why_this)
        if doc.issue_rationales:
            rationale_parts.append("")
            for ir in doc.issue_rationales:
                rationale_parts.append(f"- **{ir.get('issue_name', '?')}**: {ir.get('rationale', '')}")
        rationale_block = "\n".join(rationale_parts) + "\n\n"

    return f"""# SETTLEMENT AGREEMENT

**Between:** {doc.party_a_name}{', of ' + doc.party_a_address if doc.party_a_address else ''}
**And:** {doc.party_b_name}{', of ' + doc.party_b_address if doc.party_b_address else ''}

**Regarding:** {doc.dispute_summary}

{rationale_block}The parties agree to settle this matter on the following terms:

{terms_block}

**Mutual release:** Upon performance of the above terms, neither party shall make any further claim against the other arising from this matter.

This agreement becomes legally binding when signed by both parties. Until then, it is a proposed settlement only.

---

Signed: _______________  Date: __________  ({doc.party_a_name})

Signed: _______________  Date: __________  ({doc.party_b_name})
"""
