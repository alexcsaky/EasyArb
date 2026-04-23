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


def _session_from_request(request: Request, response: Response) -> WizardSession:
    """Look up or create the session for this request, setting the cookie on
    the response if a new session was minted."""
    sid = request.cookies.get(COOKIE_NAME)
    session = get_or_create(sid)
    if sid != session.session_id:
        response.set_cookie(
            COOKIE_NAME, session.session_id, httponly=True, samesite="lax"
        )
    return session
