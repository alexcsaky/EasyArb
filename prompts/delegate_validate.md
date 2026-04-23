# Delegate Scenario Validation Prompt

You have elicited a utility function from the principal. Below are 3–5
pairwise settlement scenarios generated from that function. For each
pair, state which the principal prefers, based on the elicited utility.

If the principal disagrees with a pairwise preference, identify whether
the disagreement is due to:
- A weight mismatch (the issue's importance is wrong)
- A value_map mismatch (specific outcomes' £-contributions are off)
- Misreporting (the principal wants to revise what they said)

## Elicited utility
{{utility_json}}

## Pairwise scenarios
{{scenario_pairs}}

## Principal conversation so far
{{conversation_so_far}}

## Output format (JSON)
{
  "validated": <bool>,
  "disagreements": [
    {
      "scenario_index": <int>,
      "principal_preferred": "A" | "B",
      "utility_implied": "A" | "B",
      "reason": "weight" | "value_map" | "misreport",
      "proposed_update": { ... }
    }
  ]
}

If `validated` is true, `disagreements` is empty. Otherwise, each
disagreement includes a proposed partial update to the utility function.
