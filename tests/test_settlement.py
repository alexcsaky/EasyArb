from src.settlement import SettlementDocInput, render_settlement_markdown


def test_rendered_settlement_contains_required_clauses():
    doc = SettlementDocInput(
        party_a_name="Alpha Consulting Ltd",
        party_a_address="1 Alpha Street, London",
        party_b_name="Beta Holdings Ltd",
        party_b_address="2 Beta Road, London",
        dispute_summary="Final invoice dispute over £12,000.",
        settlement_terms={
            "payment_amount": "8500",
            "payment_timeline": "30d",
            "written_release": "yes",
        },
        signed_date=None,
    )
    md = render_settlement_markdown(doc)
    assert "SETTLEMENT AGREEMENT" in md
    assert "Alpha Consulting Ltd" in md
    assert "Beta Holdings Ltd" in md
    assert "Mutual release" in md
    assert "legally binding when signed" in md
    assert "8500" in md


def test_rendered_settlement_handles_missing_optional_fields():
    doc = SettlementDocInput(
        party_a_name="A",
        party_a_address=None,
        party_b_name="B",
        party_b_address=None,
        dispute_summary="x",
        settlement_terms={},
        signed_date=None,
    )
    md = render_settlement_markdown(doc)
    assert "SETTLEMENT AGREEMENT" in md
