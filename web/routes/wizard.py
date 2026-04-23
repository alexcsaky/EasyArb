"""Wizard route handlers: screens 1-13, autofill endpoints, seal endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse

from web.state import (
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
