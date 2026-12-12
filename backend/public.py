"""Same-origin production entrypoint behind a trusted TLS reverse proxy."""

import base64
import hashlib
import json
import os
import secrets
from pathlib import Path
from time import time
from sqlalchemy import text
from . import main
from urllib.parse import urlsplit
from fastapi.responses import JSONResponse, HTMLResponse
from .local import app

origin = os.environ["TINY_PUBLIC_ORIGIN"]
guest_access = os.getenv("TINY_PUBLIC_GUEST_ACCESS") == "1"
accounts = json.loads(os.getenv("TINY_COMPANY_TOKEN_HASHES", "{}"))
if (
    urlsplit(origin).scheme != "https"
    or (not guest_access and not accounts)
    or not all(isinstance(v, str) and len(v) == 64 for v in accounts.values())
):
    raise RuntimeError(
        "Set the HTTPS origin and SHA-256 hashes of random company tokens"
    )
if not os.getenv("DATABASE_URL"):
    raise RuntimeError("Configure a persistent database volume")


@app.middleware("http")
async def authenticate(req, call_next):
    if req.url.scheme != "https" or req.headers.get("host") != urlsplit(origin).netloc:
        return JSONResponse({"detail": "HTTPS origin required"}, status_code=403)
    if (
        req.method not in ("GET", "HEAD", "OPTIONS")
        and req.headers.get("origin") != origin
    ):
        return JSONResponse({"detail": "Invalid origin"}, status_code=403)
    try:
        scheme, encoded = req.headers.get("authorization", "").split(" ", 1)
        company, token = base64.b64decode(encoded, validate=True).decode().split(":", 1)
        authorised = (
            scheme.lower() == "basic"
            and company in accounts
            and secrets.compare_digest(
                accounts[company], hashlib.sha256(token.encode()).hexdigest()
            )
        )
    except (ValueError, UnicodeError):
        authorised = False
    if not authorised and not guest_access:
        return JSONResponse(
            {"detail": "Company login required"},
            401,
            headers={"WWW-Authenticate": 'Basic realm="TinyCorp"'},
        )
    if authorised:
        req.state.company = hashlib.sha256(("company/" + company).encode()).hexdigest()
    else:
        # Issue an unpredictable, browser-specific session; never share a guest owner.
        cookie = req.cookies.get("tc_session", "")
        if len(cookie) != 43 or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in cookie):
            cookie = secrets.token_urlsafe(32)
            new_guest_cookie = cookie
        else:
            new_guest_cookie = None
        req.state.company = hashlib.sha256(("guest/" + cookie).encode()).hexdigest()
    if req.method in ("POST", "PUT", "PATCH", "DELETE"):

        window = int(time()) // 3600
        with main.engine.begin() as db:
            db.execute(
                text(
                    "CREATE TABLE IF NOT EXISTS public_usage(company TEXT, window INTEGER, calls INTEGER, PRIMARY KEY(company,window))"
                )
            )
            db.execute(
                text("DELETE FROM public_usage WHERE window < :window"),
                {"window": window},
            )
            used = db.execute(
                text(
                    "INSERT INTO public_usage VALUES (:company,:window,1) ON CONFLICT(company,window) DO UPDATE SET calls=public_usage.calls+1 RETURNING calls"
                ),
                {"company": req.state.company, "window": window},
            ).scalar_one()
            if not authorised:
                total = db.execute(
                    text("INSERT INTO public_usage VALUES (:company,:window,1) ON CONFLICT(company,window) DO UPDATE SET calls=public_usage.calls+1 RETURNING calls"),
                    {"company": "guest-global", "window": window},
                ).scalar_one()
            else:
                total = 0
        if used > (120 if authorised else 30) or total > 120:
            return JSONResponse(
                {"detail": "Company hourly request limit reached"},
                429,
                headers={"Retry-After": str(3600 - int(time()) % 3600)},
            )
    if req.method == "GET" and req.url.path in ("/", "/index.html"):
        page = Path("dist/index.html").read_text()
        response = HTMLResponse(
            page.replace(
                "<head>",
                '<head><meta name="tinycorp-company" content="'
                + req.state.company
                + '">',
                1,
            )
        )
    else:
        response = await call_next(req)
    if not authorised and new_guest_cookie:
        response.set_cookie("tc_session", new_guest_cookie, httponly=True, secure=True, samesite="strict", max_age=30 * 86400)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Strict-Transport-Security"] = "max-age=31536000"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response
