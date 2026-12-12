"""Run fixed artifact verification commands through the official Luxor CLI."""

import asyncio
import base64
import hashlib
import os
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
    name = "elfworks-" + uuid4().hex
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
        result = await asyncio.to_thread(
            subprocess.run,
            [cli, "sandbox", *args],
            capture_output=True,
            timeout=timeout,
            env=env,
        )
        if result.returncode:
            raise Problem("luxor_" + args[0] + "_failed")
        return result.stdout.decode().strip()

    primary_error = None
    try:
        await call(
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
        )
        emit("workstation", dict(session=name, operation="created", role=role))
        filename = "index.html" if role == 2 else "qa.json"
        command = f"cd /tmp && echo {base64.b64encode(raw).decode()} | base64 -d > {filename} && sha256sum {filename}"
        output = await call(
            "exec", "--session", name, "--timeout", "30s", "-c", command
        )
        if role == 2:
            # Ship the generated standalone HTML as a static build inside the VM.
            build = await call(
                "exec",
                "--session",
                name,
                "--timeout",
                "30s",
                "-c",
                "mkdir -p /tmp/dist && cp /tmp/index.html /tmp/dist/index.html && wc -c /tmp/dist/index.html",
            )
            emit(
                "workstation", dict(session=name, operation="build", stdout=build[:400])
            )
        elif page is not None:
            if len(page) > 64000:
                raise Problem("workstation_file_limit")
            # Pin the browser tool. Both dependency installation and the browser run inside the VM.
            script = (
                "cd /tmp && echo "
                + base64.b64encode(page).decode()
                + " | base64 -d > index.html && npm install --no-audit --no-fund --ignore-scripts playwright@1.56.1 && npx playwright install chromium && node -e "
                + shlex.quote(
                    """(async()=>{const b=await require('playwright').chromium.launch({args:['--no-sandbox']});const p=await b.newPage();await p.goto('file:///tmp/index.html');if(!(await p.locator('h1').innerText()).trim())throw Error('missing heading');console.log('Browser rendered the project heading');await b.close()})().catch(()=>process.exit(1))"""
                )
            )
            logs = await call(
                "exec",
                "--session",
                name,
                "--timeout",
                "100s",
                "-c",
                script,
                timeout=110,
            )
            emit(
                "workstation",
                dict(session=name, operation="browser_check", stdout=logs[-500:]),
            )
        with TemporaryDirectory() as directory:
            target = Path(directory) / filename
            await call(
                "read",
                "--session",
                name,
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
                session=name, file=filename, operation="sha256sum", stdout=output[:400]
            ),
        )
    except BaseException as exc:
        primary_error = exc
        raise
    finally:
        try:
            await call("terminate", "--session", name, timeout=30)
        except Exception:
            emit("workstation", dict(session=name, operation="cleanup_failed"))
            logging.getLogger(__name__).warning("Luxor cleanup failed; VM lifetime limit applies")
            if primary_error is None:
                raise Problem("luxor_cleanup_failed") from None
        else:
            emit("workstation", dict(session=name, operation="terminated"))
