# Mediator Rationale Prompt

Generate a settlement rationale at the **joint-principle level**. You MUST
NOT mention any specific private values of either party. Permitted forms:
"Both parties valued …", "within both parties' acceptable ranges", "the
reference letter was added because it was valued by both parties".
Prohibited: "the other party was willing to accept anything above £X",
"the other party's BATNA is weaker", "the other party weighted X at 0.3".

## Decision record summary
{{decision_summary_json}}

## Values that MUST NOT appear in your output
Numeric values (in £): {{negation_numerics}}
Strings: {{negation_strings}}

## Output format (JSON)
{
  "settlement_summary": "<plain-language description of what is proposed>",
  "why_this": "<one paragraph on the principle behind the selection>",
  "issue_rationales": [
    {"issue_name": "<name>", "rationale": "<sentence at joint-principle level>"}
  ]
}
