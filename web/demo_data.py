"""Autofill payloads and canonical demo data for the web wizard.

The canonical persona used to auto-fill Party A / Party B inputs is derived
from `scenarios/sme_payment.py`. A hardcoded BATNA typical-ranges dict serves
the "I don't know" helper on the BATNA screen.
"""
from __future__ import annotations


PARTY_A_AUTOFILL: dict = {
    "party_name": "Alpha Consulting Ltd",
    "preferred_payment_pence": 1_200_000,         # £12,000
    "walkaway_payment_pence": 850_000,            # £8,500
    "payment_rationale": "We completed the work; £12,000 was invoiced.",
    "timeline_preference": "immediate",
    "interest_preference": "statutory",
    "written_release_preference": "no",
    "worth_timeline_pence": 50_000,
    "worth_interest_pence": 20_000,
    "worth_release_pence": 30_000,
    "batna_escalation": "small_claims",
    "batna_cost_pence": 200_000,
    "batna_duration_months": 7,
    "batna_p_success": 0.75,
    "batna_p_collection": 0.85,
}


PARTY_B_AUTOFILL: dict = {
    "party_name": "Beta Holdings Ltd",
    "preferred_payment_pence": 600_000,           # £6,000
    "walkaway_payment_pence": 900_000,            # £9,000
    "payment_rationale": "We paid 6,000; we think that is fair.",
    "timeline_preference": "90d",
    "interest_preference": "none",
    "written_release_preference": "yes",
    "worth_timeline_pence": 30_000,
    "worth_interest_pence": 30_000,
    "worth_release_pence": 80_000,
    "batna_escalation": "defend_small_claims",
    "batna_cost_pence": 250_000,
    "batna_duration_months": 7,
    "batna_p_success": 0.40,
    "batna_p_collection": 1.0,
}


BATNA_TYPICAL_RANGES: dict = {
    # All monetary values in pence. Durations in months. Probabilities 0..1.
    "small_claims": {
        "cost_pence":      {"low": 150_000,  "median": 250_000, "high": 400_000},
        "duration_months": {"low": 4,        "median": 6,       "high": 10},
        "p_success":       {"low": 0.40,     "median": 0.60,    "high": 0.80},
        "p_collection":    {"low": 0.50,     "median": 0.75,    "high": 0.95},
    },
    "arbitration": {
        "cost_pence":      {"low": 500_000,  "median": 1_200_000, "high": 3_000_000},
        "duration_months": {"low": 3,        "median": 6,         "high": 12},
        "p_success":       {"low": 0.40,     "median": 0.55,      "high": 0.75},
        "p_collection":    {"low": 0.60,     "median": 0.80,      "high": 0.95},
    },
    "walk_away": {
        "cost_pence":      {"low": 0,        "median": 0,      "high": 0},
        "duration_months": {"low": 0,        "median": 0,      "high": 0},
        "p_success":       {"low": 0.0,      "median": 0.0,    "high": 0.0},
        "p_collection":    {"low": 0.0,      "median": 0.0,    "high": 0.0},
    },
}
