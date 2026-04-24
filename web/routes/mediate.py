"""Mediate terminal routes: kick off mediation, poll status, render settlement, download."""
from __future__ import annotations

import os
from unittest.mock import MagicMock

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse

from src.runner import SettlementResult, WizardSubmission, run_web_session
from web.routes.wizard import COOKIE_NAME
from web.state import WizardSession, get_or_create

router = APIRouter()


def _mediator_anthropic_factory():
    """Default factory. Patchable in tests via `patch("web.routes.mediate._mediator_anthropic_factory", ...)`."""
    if os.environ.get("OFFLINE_MODE") == "1":
        return _offline_mediator()
    from anthropic import Anthropic
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return _offline_mediator()
    return Anthropic(api_key=key)


def _offline_mediator():
    canned = (
        '{"settlement_summary": "The parties agree on a settlement within both '
        'parties\' acceptable ranges.","why_this": "Selected for greatest mutual '
        'benefit over each party\'s alternatives.","issue_rationales": []}'
    )
    m = MagicMock()
    m.messages.create.return_value = MagicMock(content=[MagicMock(text=canned)])
    return m


def _session_from_request(request: Request) -> WizardSession:
    sid = request.cookies.get(COOKIE_NAME)
    return get_or_create(sid)


def _party_b_complete(session: WizardSession) -> bool:
    d = session.party_b_draft
    required = [
        d.preferred_payment_pence, d.walkaway_payment_pence,
        d.timeline_preference, d.interest_preference, d.written_release_preference,
        d.batna_escalation, d.batna_cost_pence, d.batna_duration_months,
        d.batna_p_success, d.batna_p_collection,
    ]
    return all(v is not None for v in required)


@router.post("/step/13/confirm")
async def step_13_confirm(request: Request):
    session = _session_from_request(request)
    if session.active_role != "party_b":
        return RedirectResponse(url="/step/1", status_code=303)
    if session.sealed_party_a is None:
        raise HTTPException(status_code=400, detail="Party A is not sealed.")
    if not _party_b_complete(session):
        raise HTTPException(status_code=400, detail="Party B inputs are incomplete.")

    # Resolve the factory at call time (so test monkey-patches take effect).
    factory = globals()["_mediator_anthropic_factory"]

    submission = WizardSubmission(
        dispute_context=session.dispute_context.model_dump(),
        party_a=session.sealed_party_a.model_dump(),
        party_b=session.party_b_draft.model_dump(),
    )
    result: SettlementResult = run_web_session(
        submission=submission,
        mediator_anthropic_factory=factory,
    )
    session.settlement_status = result.status
    session.settlement_markdown = result.settlement_markdown
    session.impasse_artefact = result.impasse_artefact
    session.active_role = "sealed"
    session.current_step = 14

    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        "mediate_interstitial.html",
        {
            "current_step": 14, "total_steps": 14,
            "active_role": session.active_role,
            "session_id": session.session_id,
        },
    )


@router.get("/mediate/status/{session_id}")
async def mediate_status(session_id: str):
    session = get_or_create(session_id)
    if session.settlement_status is not None:
        return RedirectResponse(url="/step/14", status_code=303)
    # Still pending (shouldn't happen in the sync implementation, but
    # returning interstitial HTML keeps htmx polling alive).
    return HTMLResponse("<div>Still mediating…</div>")


@router.get("/step/14", response_class=HTMLResponse)
async def step_14(request: Request):
    session = _session_from_request(request)
    templates = request.app.state.templates
    if session.settlement_status == "success":
        return templates.TemplateResponse(
            request,
            "step_14_settlement.html",
            {
                "current_step": 14, "total_steps": 14,
                "active_role": session.active_role,
                "markdown": session.settlement_markdown,
                "session_id": session.session_id,
            },
        )
    if session.settlement_status == "impasse":
        return templates.TemplateResponse(
            request,
            "settlement_impasse.html",
            {
                "current_step": 14, "total_steps": 14,
                "active_role": session.active_role,
                "artefact": session.impasse_artefact,
            },
        )
    if session.settlement_status == "stall":
        return templates.TemplateResponse(
            request,
            "settlement_stall.html",
            {
                "current_step": 14, "total_steps": 14,
                "active_role": session.active_role,
            },
        )
    # No status → mediation not started yet.
    return RedirectResponse(url="/step/1", status_code=303)


@router.get("/download/settlement/{session_id}")
async def download_settlement(session_id: str):
    session = get_or_create(session_id)
    if not session.settlement_markdown:
        raise HTTPException(status_code=404, detail="No settlement available for download.")
    return PlainTextResponse(
        content=session.settlement_markdown,
        media_type="text/markdown",
        headers={"Content-Disposition": 'attachment; filename="settlement.md"'},
    )
