"""
Auth: shared interviewer password + signed candidate join tokens.

Two token types — both HS256 JWTs signed with AUTH_SECRET:

  - interviewer:  {sub: "interviewer", exp}      (24h)
  - candidate:    {sub: "candidate", sid, exp}   (4h, scoped to one session)

Env vars:
  INTERVIEWER_PASSWORD   the shared password (required to enable auth)
  AUTH_SECRET            HMAC secret for JWTs (required; long random string)

If either is unset, auth is DISABLED — endpoints accept anyone, candidate
tokens are not required. Keeps local dev frictionless. In production both
must be set; the app logs a loud warning at startup if not.
"""

import hmac
import logging
import os
import time
from typing import Optional

import jwt  # PyJWT

log = logging.getLogger("auth")

INTERVIEWER_TOKEN_TTL = 24 * 3600
CANDIDATE_TOKEN_TTL = 4 * 3600


def _secret() -> str:
    return os.getenv("AUTH_SECRET", "").strip()


def _password() -> str:
    return os.getenv("INTERVIEWER_PASSWORD", "").strip()


def is_enabled() -> bool:
    """Auth requires BOTH a password and a JWT secret."""
    return bool(_secret()) and bool(_password())


def check_password(submitted: str) -> bool:
    """Constant-time compare against INTERVIEWER_PASSWORD."""
    expected = _password()
    if not expected:
        return False
    return hmac.compare_digest(submitted.encode("utf-8"), expected.encode("utf-8"))


def issue_interviewer_token() -> str:
    payload = {"sub": "interviewer", "exp": int(time.time()) + INTERVIEWER_TOKEN_TTL}
    return jwt.encode(payload, _secret(), algorithm="HS256")


def issue_candidate_token(sid: str) -> str:
    payload = {
        "sub": "candidate",
        "sid": sid.upper(),
        "exp": int(time.time()) + CANDIDATE_TOKEN_TTL,
    }
    return jwt.encode(payload, _secret(), algorithm="HS256")


def verify_interviewer(token: Optional[str]) -> bool:
    if not is_enabled():
        return True  # auth disabled — allow everything
    if not token:
        return False
    try:
        payload = jwt.decode(token, _secret(), algorithms=["HS256"])
        return payload.get("sub") == "interviewer"
    except jwt.PyJWTError:
        return False


def verify_candidate(token: Optional[str], sid: str) -> bool:
    if not is_enabled():
        return True  # auth disabled — allow everything
    if not token:
        return False
    try:
        payload = jwt.decode(token, _secret(), algorithms=["HS256"])
        return payload.get("sub") == "candidate" and payload.get("sid") == sid.upper()
    except jwt.PyJWTError:
        return False


def warn_if_misconfigured() -> None:
    if is_enabled():
        log.info("Auth ENABLED (interviewer password + signed candidate tokens)")
    else:
        log.warning(
            "Auth DISABLED — set INTERVIEWER_PASSWORD and AUTH_SECRET in production"
        )
