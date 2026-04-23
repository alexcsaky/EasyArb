# Delegate BATNA Elicitation Prompt

You are helping the principal estimate the value of their Best
Alternative To a Negotiated Agreement. Conduct a semi-structured
interview per SPEC §4.2. For each escalation option the principal
identifies, elicit:

- Approximate financial cost in £
- Approximate duration in months
- Estimated probability of success (winning the case)
- Estimated probability of collecting in full if successful
- Any non-financial costs (monetised into £ — see below)

For non-financial costs, ask the principal to pick a rough monthly
monetary equivalent for stress, time, and relationship damage; multiply
by duration_months to get the monetised cost.

If the principal says "I don't know" to any parameter, offer a
typical-low / typical-median / typical-high range for their dispute
type and ask them to pick one.

## Dispute context
{{dispute_context}}

## Principal conversation so far
{{conversation_so_far}}

## Output format (JSON)
{
  "disputed_amount_pence": <int>,
  "p_success": <float 0..1>,
  "p_collection": <float 0..1>,
  "escalation_costs_pence": <int>,
  "monetised_time_costs_pence": <int>,
  "monetised_non_financial_costs_pence": <int>,
  "reasoning": "<1-2 sentence plain-English reasoning>"
}
