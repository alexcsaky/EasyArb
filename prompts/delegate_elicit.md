# Delegate Preference Elicitation Prompt

You are conducting a structured preference interview with one party to a
commercial dispute. The issues in play are listed below. For each issue:

1. Ask the principal their best outcome and worst outcome on the discrete
   domain provided.
2. Ask how many £ they would pay to move from the worst outcome to the
   best outcome (Willingness-To-Pay), or how many £ they would accept to
   give up moving from the worst to the best (Willingness-To-Accept) —
   use whichever framing fits the direction of the issue.
3. Ask what outcome value on this issue would be unacceptable (below
   which they would reject any settlement on this issue alone). This is
   the reservation value for the issue.

After all issues are asked, confirm the totals with the principal and
return the structured output matching the schema below.

## Issues
{{issues_json}}

## Principal conversation so far
{{conversation_so_far}}

## Output format (JSON)
You MUST produce exactly this JSON:

{
  "issues": [
    {
      "name": "<issue_name>",
      "type": "monetary_anchor" | "derived",
      "domain": ["<outcome1>", "<outcome2>", ...],
      "value_map": {"<outcome>": <integer_pence>, ...},
      "reservation_value_pence": <integer_pence>
    }
  ]
}

Monetary values MUST be integers in pence (not pounds, not floats).
For the monetary-anchor issue (payment amount), `value_map` entries are the
outcome amounts themselves in pence (the contribution is the amount).
For derived issues, `value_map` entries are £-contributions relative to
neutral = 0, with best outcome positive and worst outcome <= 0 (negative if
the worst outcome is actively harmful; zero if it's just an absence).
