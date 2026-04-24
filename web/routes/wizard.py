"""Wizard route handlers: screens 1-13, autofill endpoints, seal endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError as _ValidationError

from web.demo_data import PARTY_A_AUTOFILL, PARTY_B_AUTOFILL
from web.state import (
    DisputeContext,
    PartyInputs,
    WizardSession,
    get_or_create,
)

router = APIRouter()

COOKIE_NAME = "wizard_session_id"


def _session_from_request(request: Request) -> tuple[WizardSession, bool]:
    """Look up or create the session for this request.

    Returns (session, is_new). Callers set the cookie on their response
    themselves when is_new is True — that's the only way to reliably stamp
    a cookie onto a TemplateResponse under Starlette 1.0's pattern.
    """
    sid = request.cookies.get(COOKIE_NAME)
    session = get_or_create(sid)
    is_new = (sid != session.session_id)
    return session, is_new


def _set_cookie_if_new(response, session: WizardSession, is_new: bool) -> None:
    if is_new:
        response.set_cookie(
            COOKIE_NAME, session.session_id, httponly=True, samesite="lax"
        )


async def _render_step_1(request: Request):
    """Helper: both `/` and `/step/1` render the welcome screen."""
    session, is_new = _session_from_request(request)
    templates = request.app.state.templates
    rendered = templates.TemplateResponse(
        request,
        "step_01_welcome.html",
        {
            "current_step": 1,
            "total_steps": 14,
            "active_role": session.active_role,
        },
    )
    _set_cookie_if_new(rendered, session, is_new)
    return rendered


@router.get("/", response_class=HTMLResponse)
async def root(request: Request):
    # Render step 1 directly — no redirect — so the cookie lands on the
    # first response the client sees (TestClient's cookie jar behaviour
    # otherwise hides the cookie from a subsequent /step/1 response).
    return await _render_step_1(request)


@router.get("/step/1", response_class=HTMLResponse)
async def step_1_welcome(request: Request):
    return await _render_step_1(request)


@router.post("/step/1/advance")
async def step_1_advance():
    return RedirectResponse(url="/step/2", status_code=303)


@router.get("/step/2", response_class=HTMLResponse)
async def step_2_get(request: Request):
    session, is_new = _session_from_request(request)
    templates = request.app.state.templates
    rendered = templates.TemplateResponse(
        request,
        "step_02_dispute_context.html",
        {
            "current_step": 2,
            "total_steps": 14,
            "active_role": session.active_role,
            "ctx": session.dispute_context,
            "error": None,
        },
    )
    _set_cookie_if_new(rendered, session, is_new)
    return rendered


@router.post("/step/2")
async def step_2_post(
    request: Request,
    party_a_name: str = Form(...),
    party_b_name: str = Form(...),
    one_line_summary: str = Form(...),
    disputed_amount_pounds: str = Form(...),
):
    session, is_new = _session_from_request(request)
    templates = request.app.state.templates
    try:
        pence = int(float(disputed_amount_pounds) * 100)
        ctx = DisputeContext(
            party_a_name=party_a_name.strip(),
            party_b_name=party_b_name.strip(),
            one_line_summary=one_line_summary.strip(),
            disputed_amount_pence=pence,
        )
    except (_ValidationError, ValueError):
        rendered = templates.TemplateResponse(
            request,
            "step_02_dispute_context.html",
            {
                "current_step": 2,
                "total_steps": 14,
                "active_role": session.active_role,
                "ctx": session.dispute_context,
                "error": "Disputed amount must be a positive whole number of pounds.",
            },
            status_code=400,
        )
        _set_cookie_if_new(rendered, session, is_new)
        return rendered
    session.dispute_context = ctx
    session.current_step = 3
    redir = RedirectResponse(url="/step/3", status_code=303)
    _set_cookie_if_new(redir, session, is_new)
    return redir


# ---------------------------------------------------------------------------
# Screen 3 — Party A intro (role switch into Party A)
# ---------------------------------------------------------------------------


@router.get("/step/3", response_class=HTMLResponse)
async def step_3_get(request: Request):
    session, is_new = _session_from_request(request)
    if session.active_role == "party_b" or session.active_role == "sealed":
        return RedirectResponse(url="/step/9", status_code=303)
    session.active_role = "party_a"
    templates = request.app.state.templates
    rendered = templates.TemplateResponse(
        request,
        "step_03_party_a_intro.html",
        {
            "current_step": 3,
            "total_steps": 14,
            "active_role": session.active_role,
        },
    )
    _set_cookie_if_new(rendered, session, is_new)
    return rendered


@router.post("/step/3/advance")
async def step_3_advance(request: Request):
    session, is_new = _session_from_request(request)
    session.active_role = "party_a"
    session.current_step = 4
    redir = RedirectResponse(url="/step/4", status_code=303)
    _set_cookie_if_new(redir, session, is_new)
    return redir


# ---------------------------------------------------------------------------
# Screen 4 — Party A payment preferences
# ---------------------------------------------------------------------------


def _render_party_a_payment(request: Request, session: WizardSession, error: str | None = None, status: int = 200):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        "step_04_party_a_payment.html",
        {
            "current_step": 4,
            "total_steps": 14,
            "active_role": session.active_role,
            "draft": session.party_a_draft,
            "error": error,
        },
        status_code=status,
    )


@router.get("/step/4", response_class=HTMLResponse)
async def step_4_get(request: Request):
    session, is_new = _session_from_request(request)
    if session.active_role in ("party_b", "sealed"):
        return RedirectResponse(url="/step/9", status_code=303)
    rendered = _render_party_a_payment(request, session)
    _set_cookie_if_new(rendered, session, is_new)
    return rendered


@router.post("/step/4")
async def step_4_post(
    request: Request,
    preferred_payment_pounds: str = Form(...),
    walkaway_payment_pounds: str = Form(...),
    payment_rationale: str = Form(""),
):
    session, is_new = _session_from_request(request)
    try:
        session.party_a_draft.preferred_payment_pence = int(float(preferred_payment_pounds) * 100)
        session.party_a_draft.walkaway_payment_pence = int(float(walkaway_payment_pounds) * 100)
        session.party_a_draft.payment_rationale = payment_rationale.strip() or None
    except ValueError:
        rendered = _render_party_a_payment(request, session, error="Amounts must be numbers.", status=400)
        _set_cookie_if_new(rendered, session, is_new)
        return rendered
    session.current_step = 5
    redir = RedirectResponse(url="/step/5", status_code=303)
    _set_cookie_if_new(redir, session, is_new)
    return redir


# ---------------------------------------------------------------------------
# Screen 5 — Party A other issues (timeline / interest / written release)
# ---------------------------------------------------------------------------


def _render_party_a_other(request: Request, session: WizardSession):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        "step_05_party_a_other_issues.html",
        {
            "current_step": 5,
            "total_steps": 14,
            "active_role": session.active_role,
            "draft": session.party_a_draft,
        },
    )


@router.get("/step/5", response_class=HTMLResponse)
async def step_5_get(request: Request):
    session, is_new = _session_from_request(request)
    if session.active_role in ("party_b", "sealed"):
        return RedirectResponse(url="/step/9", status_code=303)
    rendered = _render_party_a_other(request, session)
    _set_cookie_if_new(rendered, session, is_new)
    return rendered


@router.post("/step/5")
async def step_5_post(
    request: Request,
    timeline_preference: str = Form(...),
    interest_preference: str = Form(...),
    written_release_preference: str = Form(...),
    worth_timeline_pounds: str = Form("0"),
    worth_interest_pounds: str = Form("0"),
    worth_release_pounds: str = Form("0"),
):
    session, is_new = _session_from_request(request)
    d = session.party_a_draft
    d.timeline_preference = timeline_preference
    d.interest_preference = interest_preference
    d.written_release_preference = written_release_preference
    d.worth_timeline_pence = int(float(worth_timeline_pounds) * 100)
    d.worth_interest_pence = int(float(worth_interest_pounds) * 100)
    d.worth_release_pence = int(float(worth_release_pounds) * 100)
    session.current_step = 6
    redir = RedirectResponse(url="/step/6", status_code=303)
    _set_cookie_if_new(redir, session, is_new)
    return redir


# ---------------------------------------------------------------------------
# Screen 6 — Party A BATNA
# ---------------------------------------------------------------------------


def _render_party_a_batna(request: Request, session: WizardSession, error: str | None = None, status: int = 200):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        "step_06_party_a_batna.html",
        {
            "current_step": 6,
            "total_steps": 14,
            "active_role": session.active_role,
            "draft": session.party_a_draft,
            "error": error,
        },
        status_code=status,
    )


@router.get("/step/6", response_class=HTMLResponse)
async def step_6_get(request: Request):
    session, is_new = _session_from_request(request)
    if session.active_role in ("party_b", "sealed"):
        return RedirectResponse(url="/step/9", status_code=303)
    rendered = _render_party_a_batna(request, session)
    _set_cookie_if_new(rendered, session, is_new)
    return rendered


@router.post("/step/6")
async def step_6_post(
    request: Request,
    batna_escalation: str = Form(...),
    batna_cost_pounds: str = Form(...),
    batna_duration_months: str = Form(...),
    batna_p_success: str = Form(...),
    batna_p_collection: str = Form(...),
):
    session, is_new = _session_from_request(request)
    try:
        p_success = float(batna_p_success)
        p_collection = float(batna_p_collection)
        if not (0.0 <= p_success <= 1.0 and 0.0 <= p_collection <= 1.0):
            raise ValueError("probability must be in [0,1]")
        d = session.party_a_draft
        d.batna_escalation = batna_escalation
        d.batna_cost_pence = int(float(batna_cost_pounds) * 100)
        d.batna_duration_months = int(float(batna_duration_months))
        d.batna_p_success = p_success
        d.batna_p_collection = p_collection
    except ValueError:
        rendered = _render_party_a_batna(
            request, session,
            error="Probabilities must be between 0 and 1. Other fields must be numbers.",
            status=400,
        )
        _set_cookie_if_new(rendered, session, is_new)
        return rendered
    session.current_step = 7
    redir = RedirectResponse(url="/step/7", status_code=303)
    _set_cookie_if_new(redir, session, is_new)
    return redir


# ---------------------------------------------------------------------------
# Screens 7, 8 — Party A review + confirm-and-seal
# ---------------------------------------------------------------------------


@router.get("/step/7", response_class=HTMLResponse)
async def step_7_get(request: Request):
    session, is_new = _session_from_request(request)
    if session.active_role in ("party_b", "sealed"):
        return RedirectResponse(url="/step/9", status_code=303)
    templates = request.app.state.templates
    rendered = templates.TemplateResponse(
        request,
        "step_07_party_a_review.html",
        {
            "current_step": 7, "total_steps": 14,
            "active_role": session.active_role, "draft": session.party_a_draft,
        },
    )
    _set_cookie_if_new(rendered, session, is_new)
    return rendered


@router.post("/step/7/advance")
async def step_7_advance(request: Request):
    session, is_new = _session_from_request(request)
    session.current_step = 8
    redir = RedirectResponse(url="/step/8", status_code=303)
    _set_cookie_if_new(redir, session, is_new)
    return redir


@router.get("/step/8", response_class=HTMLResponse)
async def step_8_get(request: Request):
    session, is_new = _session_from_request(request)
    if session.active_role in ("party_b", "sealed"):
        return RedirectResponse(url="/step/9", status_code=303)
    templates = request.app.state.templates
    rendered = templates.TemplateResponse(
        request,
        "step_08_party_a_confirm.html",
        {
            "current_step": 8, "total_steps": 14,
            "active_role": session.active_role,
        },
    )
    _set_cookie_if_new(rendered, session, is_new)
    return rendered


# ---------------------------------------------------------------------------
# Autofill endpoints (canonical persona data for demos)
# ---------------------------------------------------------------------------


@router.post("/autofill/party_a")
async def autofill_party_a(request: Request):
    session, is_new = _session_from_request(request)
    if session.active_role not in ("shared", "party_a"):
        # Don't overwrite party_a data once Party A is sealed.
        redir = RedirectResponse(url=f"/step/{session.current_step}", status_code=303)
        _set_cookie_if_new(redir, session, is_new)
        return redir
    session.active_role = "party_a"
    session.party_a_draft = PartyInputs(**PARTY_A_AUTOFILL)
    session.current_step = 4
    redir = RedirectResponse(url="/step/4", status_code=303)
    _set_cookie_if_new(redir, session, is_new)
    return redir


# ---------------------------------------------------------------------------
# Screen 9 — firewall transition (seal + idempotent GET + advance)
# ---------------------------------------------------------------------------


@router.post("/step/9/seal")
async def step_9_seal(request: Request):
    session, is_new = _session_from_request(request)
    # Copy draft → sealed, clear draft, transition role.
    session.sealed_party_a = session.party_a_draft.model_copy()
    session.party_a_draft = PartyInputs()
    session.active_role = "party_b"
    session.current_step = 10
    redir = RedirectResponse(url="/step/10", status_code=303)
    _set_cookie_if_new(redir, session, is_new)
    return redir


@router.get("/step/9", response_class=HTMLResponse)
async def step_9_get(request: Request):
    session, is_new = _session_from_request(request)
    templates = request.app.state.templates
    rendered = templates.TemplateResponse(
        request,
        "step_09_firewall_transition.html",
        {
            "current_step": 9, "total_steps": 14,
            "active_role": session.active_role,
        },
    )
    _set_cookie_if_new(rendered, session, is_new)
    return rendered


@router.post("/step/9/advance")
async def step_9_advance(request: Request):
    session, is_new = _session_from_request(request)
    session.current_step = 10
    redir = RedirectResponse(url="/step/10", status_code=303)
    _set_cookie_if_new(redir, session, is_new)
    return redir


# ---------------------------------------------------------------------------
# Screen 10 — Party B intro (after seal)
# ---------------------------------------------------------------------------


@router.get("/step/10", response_class=HTMLResponse)
async def step_10_get(request: Request):
    session, is_new = _session_from_request(request)
    if session.active_role not in ("party_b", "sealed"):
        redir = RedirectResponse(url=f"/step/{session.current_step}", status_code=303)
        _set_cookie_if_new(redir, session, is_new)
        return redir
    # Template intentionally renders no sealed_party_a data — firewall test
    # asserts this at commit level, not just at design intent.
    templates = request.app.state.templates
    rendered = templates.TemplateResponse(
        request,
        "step_10_party_b_intro.html",
        {
            "current_step": 10, "total_steps": 14,
            "active_role": session.active_role,
        },
    )
    _set_cookie_if_new(rendered, session, is_new)
    return rendered


@router.post("/step/10/advance")
async def step_10_advance(request: Request):
    session, is_new = _session_from_request(request)
    session.current_step = 11
    redir = RedirectResponse(url="/step/11", status_code=303)
    _set_cookie_if_new(redir, session, is_new)
    return redir


# ---------------------------------------------------------------------------
# Screen 11 — Party B payment + other issues (combined form)
# ---------------------------------------------------------------------------


def _render_party_b_payment(request: Request, session: WizardSession):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        "step_11_party_b_payment_and_other.html",
        {
            "current_step": 11, "total_steps": 14,
            "active_role": session.active_role, "draft": session.party_b_draft,
        },
    )


@router.get("/step/11", response_class=HTMLResponse)
async def step_11_get(request: Request):
    session, is_new = _session_from_request(request)
    if session.active_role != "party_b":
        redir = RedirectResponse(url=f"/step/{session.current_step}", status_code=303)
        _set_cookie_if_new(redir, session, is_new)
        return redir
    rendered = _render_party_b_payment(request, session)
    _set_cookie_if_new(rendered, session, is_new)
    return rendered


@router.post("/step/11")
async def step_11_post(
    request: Request,
    preferred_payment_pounds: str = Form(...),
    walkaway_payment_pounds: str = Form(...),
    payment_rationale: str = Form(""),
    timeline_preference: str = Form(...),
    interest_preference: str = Form(...),
    written_release_preference: str = Form(...),
    worth_timeline_pounds: str = Form("0"),
    worth_interest_pounds: str = Form("0"),
    worth_release_pounds: str = Form("0"),
):
    session, is_new = _session_from_request(request)
    try:
        d = session.party_b_draft
        d.preferred_payment_pence = int(float(preferred_payment_pounds) * 100)
        d.walkaway_payment_pence = int(float(walkaway_payment_pounds) * 100)
        d.payment_rationale = payment_rationale.strip() or None
        d.timeline_preference = timeline_preference
        d.interest_preference = interest_preference
        d.written_release_preference = written_release_preference
        d.worth_timeline_pence = int(float(worth_timeline_pounds) * 100)
        d.worth_interest_pence = int(float(worth_interest_pounds) * 100)
        d.worth_release_pence = int(float(worth_release_pounds) * 100)
    except ValueError:
        rendered = _render_party_b_payment(request, session)
        _set_cookie_if_new(rendered, session, is_new)
        return rendered
    session.current_step = 12
    redir = RedirectResponse(url="/step/12", status_code=303)
    _set_cookie_if_new(redir, session, is_new)
    return redir


# ---------------------------------------------------------------------------
# Screen 12 — Party B BATNA
# ---------------------------------------------------------------------------


def _render_party_b_batna(request: Request, session: WizardSession, error: str | None = None, status: int = 200):
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request,
        "step_12_party_b_batna.html",
        {
            "current_step": 12, "total_steps": 14,
            "active_role": session.active_role, "draft": session.party_b_draft,
            "error": error,
        },
        status_code=status,
    )


@router.get("/step/12", response_class=HTMLResponse)
async def step_12_get(request: Request):
    session, is_new = _session_from_request(request)
    if session.active_role != "party_b":
        redir = RedirectResponse(url=f"/step/{session.current_step}", status_code=303)
        _set_cookie_if_new(redir, session, is_new)
        return redir
    rendered = _render_party_b_batna(request, session)
    _set_cookie_if_new(rendered, session, is_new)
    return rendered


@router.post("/step/12")
async def step_12_post(
    request: Request,
    batna_escalation: str = Form(...),
    batna_cost_pounds: str = Form(...),
    batna_duration_months: str = Form(...),
    batna_p_success: str = Form(...),
    batna_p_collection: str = Form(...),
):
    session, is_new = _session_from_request(request)
    try:
        p_s = float(batna_p_success)
        p_c = float(batna_p_collection)
        if not (0.0 <= p_s <= 1.0 and 0.0 <= p_c <= 1.0):
            raise ValueError("probability out of range")
        d = session.party_b_draft
        d.batna_escalation = batna_escalation
        d.batna_cost_pence = int(float(batna_cost_pounds) * 100)
        d.batna_duration_months = int(float(batna_duration_months))
        d.batna_p_success = p_s
        d.batna_p_collection = p_c
    except ValueError:
        rendered = _render_party_b_batna(request, session, error="Invalid BATNA input.", status=400)
        _set_cookie_if_new(rendered, session, is_new)
        return rendered
    session.current_step = 13
    redir = RedirectResponse(url="/step/13", status_code=303)
    _set_cookie_if_new(redir, session, is_new)
    return redir


# ---------------------------------------------------------------------------
# Screen 13 — Party B review (seal/confirm POST lives in mediate.py, Chunk 5)
# ---------------------------------------------------------------------------


@router.get("/step/13", response_class=HTMLResponse)
async def step_13_get(request: Request):
    session, is_new = _session_from_request(request)
    if session.active_role != "party_b":
        redir = RedirectResponse(url=f"/step/{session.current_step}", status_code=303)
        _set_cookie_if_new(redir, session, is_new)
        return redir
    templates = request.app.state.templates
    rendered = templates.TemplateResponse(
        request,
        "step_13_party_b_review_and_seal.html",
        {
            "current_step": 13, "total_steps": 14,
            "active_role": session.active_role, "draft": session.party_b_draft,
        },
    )
    _set_cookie_if_new(rendered, session, is_new)
    return rendered


# ---------------------------------------------------------------------------
# Party B autofill endpoint
# ---------------------------------------------------------------------------


@router.post("/autofill/party_b")
async def autofill_party_b(request: Request):
    session, is_new = _session_from_request(request)
    if session.active_role != "party_b":
        # Only valid post-seal; before seal, return to current step.
        redir = RedirectResponse(url=f"/step/{session.current_step}", status_code=303)
        _set_cookie_if_new(redir, session, is_new)
        return redir
    session.party_b_draft = PartyInputs(**PARTY_B_AUTOFILL)
    session.current_step = 11
    redir = RedirectResponse(url="/step/11", status_code=303)
    _set_cookie_if_new(redir, session, is_new)
    return redir
