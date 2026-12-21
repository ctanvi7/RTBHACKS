"""Run fixed artifact verification commands through the official Luxor CLI."""

import asyncio
import base64
import hashlib
import os
import re
import shlex
import shutil
import subprocess
from uuid import uuid4
from time import time
from pathlib import Path
import logging
from tempfile import TemporaryDirectory
from .contracts import Problem


def reserve_public_vm():
    """Bound public VM creation attempts across users in the current database."""
    if os.getenv("TINY_PUBLIC_GUEST_ACCESS") != "1":
        return
    from sqlalchemy import text
    from .main import engine

    limit = max(0, min(20, int(os.getenv("TINY_LUXOR_DAILY_LIMIT", "4"))))
    day = int(time()) // 86400
    with engine.begin() as db:
        db.execute(text("CREATE TABLE IF NOT EXISTS luxor_usage(day INTEGER PRIMARY KEY, calls INTEGER NOT NULL)"))
        db.execute(text("DELETE FROM luxor_usage WHERE day < :day"), {"day": day})
        used = db.execute(
            text("INSERT INTO luxor_usage VALUES (:day, 1) ON CONFLICT(day) DO UPDATE SET calls=luxor_usage.calls+1 RETURNING calls"),
            {"day": day},
        ).scalar_one()
    if used > limit:
        raise Problem("luxor_daily_limit")


async def verify(role, raw, emit, page=None):
    if not os.getenv("LUXOR_API_KEY"):
        raise Problem("luxor_credentials")
    cli = shutil.which("luxor")
    if not cli:
        raise Problem("luxor_cli_missing")
    if len(raw) > 64000:
        raise Problem("workstation_file_limit")
    await asyncio.to_thread(reserve_public_vm)
    name = "elfworks-" + uuid4().hex[:16]
    session_id = None
    # Preserve the CLI runtime search path, but never forward other API keys.
    env = {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": str(Path.home()),
        "LUXOR_API_KEY": os.environ["LUXOR_API_KEY"],
    }
    for key in ("USERPROFILE", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "APPDATA", "LOCALAPPDATA", "PATHEXT"):
        if key in os.environ:
            env[key] = os.environ[key]

    async def call(*args, timeout=90):
        operation = args[0]
        started = time()
        try:
            result = await asyncio.to_thread(
                subprocess.run,
                [cli, "sandbox", *args],
                capture_output=True,
                timeout=timeout,
                env=env,
            )
        except subprocess.TimeoutExpired as exc:
            emit(
                "workstation",
                dict(
                    session=session_id,
                    operation=operation,
                    status="timeout",
                    timeout_seconds=timeout,
                    stdout=(exc.stdout or b"").decode(errors="replace")[-2000:],
                    stderr=(exc.stderr or b"").decode(errors="replace")[-2000:],
                ),
            )
            raise Problem("luxor_" + operation + "_timeout") from None
        stdout = result.stdout.decode(errors="replace")
        stderr = result.stderr.decode(errors="replace")
        emit(
            "workstation",
            dict(
                session=session_id,
                operation=operation,
                status="passed" if result.returncode == 0 else "failed",
                exit_code=result.returncode,
                duration_seconds=round(time() - started, 3),
                stdout=stdout[-2000:],
                stderr=stderr[-2000:],
            ),
        )
        if result.returncode:
            raise Problem("luxor_" + operation + "_failed")
        return stdout.strip()

    primary_error = None
    try:
        creation = await call(
            "create",
            "--name",
            name,
            "--cpu",
            "1",
            "--memory-mb",
            "1024",
            "--disk-size-gb",
            "10",
            "--max-duration",
            "5m",
            "--allow-inbound=false",
            "--allow-outbound=false",
            "--wait-timeout",
            "60s",
        )
        # The official CLI prints the server-assigned session identifier when ready.
        # Names are friendly labels; subsequent CLI calls must use the returned ID.
        for line in reversed(creation.splitlines()):
            candidate = re.fullmatch(r"(?:Session ID:\s*)?([A-Za-z0-9_-]{6,128})", line.strip(), re.I)
            if candidate:
                session_id = candidate.group(1)
                break
        if not session_id:
            raise Problem("luxor_session_id_missing")
        emit("workstation", dict(session=session_id, operation="created", role=role))
        filename = "index.html" if role == 2 else "qa.json"
        command = f"cd /tmp && echo {base64.b64encode(raw).decode()} | base64 -d > {filename} && sha256sum {filename}"
        output = await call(
            "exec", "--session", session_id, "--timeout", "30s", "-c", command
        )
        html_to_check = None
        if role == 2:
            # Ship the generated standalone HTML as a static build inside the VM.
            build = await call(
                "exec",
                "--session",
                session_id,
                "--timeout",
                "30s",
                "-c",
                "mkdir -p /tmp/dist && cp /tmp/index.html /tmp/dist/index.html && wc -c /tmp/dist/index.html",
            )
            emit(
                "workstation", dict(session=session_id, operation="build_summary", stdout=build[:400])
            )
            html_to_check = raw
        elif page is not None:
            if len(page) > 64000:
                raise Problem("workstation_file_limit")
            html_to_check = page

        if html_to_check is not None:
            # Test the delivered HTML over HTTP inside the isolated guest.
            # This verifies HTTP serving and document structure, not browser rendering.
            smoke_script = """import functools
import http.server
import pathlib
import threading
import urllib.request
from html.parser import HTMLParser

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = set()
        self.viewport = False
    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        if tag == 'meta' and dict(attrs).get('name') == 'viewport':
            self.viewport = True

path = pathlib.Path('/tmp/index.html')
expected = path.read_bytes()
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory='/tmp')
with http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/index.html' % server.server_port, timeout=5) as response:
            assert response.status == 200, 'unexpected HTTP status'
            actual = response.read()
            assert actual == expected, 'served bytes mismatch'
        parser = Page()
        parser.feed(actual.decode('utf-8'))
        assert {'html', 'title', 'h1'} <= parser.tags, 'missing page structure'
        assert parser.viewport, 'missing responsive viewport metadata'
        print('PASS: HTTP 200, exact delivered HTML, title, h1 and responsive viewport')
    finally:
        server.shutdown()
"""
            script = (
                "cd /tmp && echo "
                + base64.b64encode(html_to_check).decode()
                + " | base64 -d > index.html && python3 -c "
                + shlex.quote(smoke_script)
            )
            logs = await call(
                "exec",
                "--session",
                session_id,
                "--timeout",
                "30s",
                "-c",
                script,
                timeout=40,
            )
            if "PASS: HTTP 200" not in logs:
                raise Problem("luxor_http_check")
            emit(
                "workstation",
                dict(session=session_id, operation="http_check_summary", stdout=logs[-500:]),
            )
        with TemporaryDirectory() as directory:
            target = Path(directory) / filename
            await call(
                "read",
                "--session",
                session_id,
                "--path",
                "/tmp/" + filename,
                "--out",
                str(target),
            )
            if target.read_bytes() != raw:
                raise Problem("luxor_retrieval_mismatch")
        expected = hashlib.sha256(raw).hexdigest()
        if expected not in output.split():
            raise Problem("luxor_integrity")
        emit(
            "workstation",
            dict(
                session=session_id, file=filename, operation="sha256sum", stdout=output[:400]
            ),
        )
    except BaseException as exc:
        primary_error = exc
        raise
    finally:
        if session_id:
            try:
                await call("terminate", "--session", session_id, timeout=30)
            except Exception:
                emit("workstation", dict(session=session_id, operation="cleanup_failed"))
                logging.getLogger(__name__).warning("Luxor cleanup failed; VM lifetime limit applies")
                if primary_error is None:
                    raise Problem("luxor_cleanup_failed") from None
            else:
                emit("workstation", dict(session=session_id, operation="terminated"))
        elif primary_error is not None:
            # A create request may have reached the provider before failure.
            # Without a returned identifier, never guess another session's ID.
            logging.getLogger(__name__).warning("Luxor create did not return an ID; bounded VM lifetime applies")

