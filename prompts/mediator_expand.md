# Mediator Issue Expansion Prompt

The two delegates have submitted preferences that, under Phase 1
optimisation, produced an unacceptably low gain (or no individually
rational settlement). Your job is to generate up to 5 candidate issues
NOT explicitly raised by either party but plausibly valued by both,
based on what each party has privately shared with you.

Each candidate MUST:
- Be grounded in specific information from at least one party's
  stated_interests, latent_interests, background, or communication style.
- Have a neutral description that could be shown to either delegate
  without revealing the other party's private data.
- Propose a discrete domain of at most 4 outcome values.
- Identify which party (A, B, or both) the candidate is most grounded in.

## Party A private summary
{{party_a_summary}}

## Party B private summary
{{party_b_summary}}

## Output format (JSON)
{
  "candidates": [
    {
      "issue_name": "<snake_case>",
      "neutral_description": "<neutral text suitable for either delegate>",
      "grounding": "A" | "B" | "both",
      "proposed_domain": ["<value1>", ..., "<up to 4 values>"]
    }
  ]
}

If you cannot ground any candidate, return {"candidates": []}.
Produce at most 5 candidates. Domains with more than 4 values are invalid.
