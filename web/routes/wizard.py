"""Wizard route handlers: screens 1-13, autofill endpoints, seal endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Form, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError as _ValidationError

from web.state import (
    DisputeContext,
    WizardSession,
    get_or_create,
    new_session_id,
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
