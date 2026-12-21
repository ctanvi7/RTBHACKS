"""Genuine, isolated HTML execution and verification through Luxor Sandbox."""

import asyncio
import hashlib
import json
import logging
import os
from time import time
from uuid import uuid4

from .contracts import Problem

_LOG = logging.getLogger(__name__)
MAX_ARTIFACT_BYTES = 64_000
MAX_OUTPUT_BYTES = 8_192

HTML_TEST = r'''import hashlib, http.server, json, pathlib, threading, urllib.request
from html.parser import HTMLParser

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.title, self.heading = set(), [], []
        self.viewport = False
        self.external_scripts, self.form_actions = [], []
        self.in_title = self.in_heading = False
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.add(tag)
        if tag == "title": self.in_title = True
        if tag == "h1": self.in_heading = True
        if tag == "meta" and attrs.get("name", "").lower() == "viewport":
            self.viewport = bool(attrs.get("content"))
        if tag == "script" and attrs.get("src"): self.external_scripts.append(attrs["src"])
        if tag == "form" and attrs.get("action"): self.form_actions.append(attrs["action"])
    def handle_endtag(self, tag):
        if tag == "title": self.in_title = False
        if tag == "h1": self.in_heading = False
    def handle_data(self, data):
        if self.in_title: self.title.append(data)
        if self.in_heading: self.heading.append(data)

checks = []
def require(condition, name):
    checks.append({"name": name, "passed": bool(condition)})
    if not condition: raise AssertionError(name)

expected = json.loads(pathlib.Path("expected.json").read_text(encoding="utf-8"))
payload = pathlib.Path("index.html").read_bytes()

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(pathlib.Path.cwd()), **kwargs)
    def log_message(self, *_args): pass

server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
try:
    thread.start()
    with urllib.request.urlopen("http://127.0.0.1:%d/index.html" % server.server_port, timeout=5) as response:
        served = response.read()
        require(response.status == 200, "http_status_200")
    require(served == payload, "served_bytes_match_uploaded_artifact")
    page = Page()
    page.feed(served.decode("utf-8"))
    require({"html", "body"} <= page.tags, "html_document_structure")
    require("".join(page.title).strip() == expected["title"], "document_title")
    require("".join(page.heading).strip() == expected["title"], "primary_heading")
    require(page.viewport, "responsive_viewport")
    require(not page.external_scripts, "no_external_script_dependencies")
    require(not page.form_actions, "no_external_form_submission")
    require(hashlib.sha256(served).hexdigest() == expected["sha256"], "served_artifact_sha256")
finally:
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)
print(json.dumps({"checks": checks}, separators=(",", ":")))
'''


def reserve_public_vm():
    """Bound public VM creation attempts across guest users."""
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
            text("INSERT INTO luxor_usage VALUES (:day,1) ON CONFLICT(day) DO UPDATE SET calls=luxor_usage.calls+1 RETURNING calls"),
            {"day": day},
        ).scalar_one()
    if used > limit:
        raise Problem("luxor_daily_limit")


def _clip(value, limit):
    return str(value or "")[:limit]


def _execute_html(raw: bytes, title: str) -> dict:
    evidence = {
        "provider": "luxor", "status": "unavailable", "artifact": "index.html",
        "artifact_sha256": hashlib.sha256(raw).hexdigest(),
        "execution": "python3 test_page.py", "checks": [], "stdout": "", "stderr": "",
        "cleanup_status": "not_started",
        "network": {"inbound": False, "outbound": False},
        "resources": {"cpu_cores": 1, "memory_mb": 1024, "max_duration_seconds": 300},
    }
    try:
        from luxor_ai import CommandTimeoutError, Sandbox
    except ImportError:
        evidence["reason"] = "luxor_sdk_missing"
        return evidence

    sandbox = None
    try:
        # The key is read by the host SDK and is never passed to the guest.
        with Sandbox.create(
            name="elfworks-" + uuid4().hex[:12],
            cpu_cores=1,
            memory_mb=1024,
            max_duration=300,
            allow_inbound=False,
            allow_outbound=False,
            wait=False,
            timeout=30,
            metadata={"application": "elfworks", "purpose": "quality-check"},
            tags=["elfworks", "quality-check"],
        ) as sandbox:
            evidence["sandbox_id"] = sandbox.id
            evidence["network"]["mode"] = sandbox.network_mode
            try:
                sandbox.wait_ready(timeout=60)
            except Exception as exc:
                evidence["reason"] = "sandbox_readiness_" + type(exc).__name__
            else:
                sandbox.fs.write_bytes("index.html", raw)
                sandbox.fs.write_text("expected.json", json.dumps({
                    "title": title, "sha256": evidence["artifact_sha256"]
                }, separators=(",", ":")))
                sandbox.fs.write_text("test_page.py", HTML_TEST)
                uploaded = sandbox.fs.read_bytes("index.html")
                transfer_ok = hashlib.sha256(uploaded).hexdigest() == evidence["artifact_sha256"]
                evidence["checks"].append({"name": "uploaded_artifact_sha256", "passed": transfer_ok})
                if not transfer_ok:
                    evidence["status"] = "failed"
                    evidence["reason"] = "artifact_transfer_integrity_failed"
                else:
                    try:
                        result = sandbox.exec(
                            "python3", "test_page.py", timeout=30,
                            max_output_bytes=MAX_OUTPUT_BYTES,
                        )
                    except CommandTimeoutError:
                        evidence["status"] = "timed_out"
                        evidence["reason"] = "sandbox_command_timeout"
                    else:
                        evidence["exit_code"] = result.exit_code
                        evidence["duration_ms"] = result.duration_ms
                        evidence["stdout"] = _clip(result.stdout_text, 4096)
                        evidence["stderr"] = _clip(result.stderr_text, 2000)
                        if result.timed_out:
                            evidence["status"] = "timed_out"
                            evidence["reason"] = "sandbox_command_timeout"
                        else:
                            report_valid = False
                            try:
                                report = json.loads(result.stdout_text.strip().splitlines()[-1])
                                report_checks = report.get("checks", [])
                                evidence["checks"].extend(report_checks)
                                report_valid = bool(report_checks) and all(c.get("passed") is True for c in report_checks)
                            except (ValueError, IndexError, AttributeError):
                                evidence["checks"].append({"name": "sandbox_test_report", "passed": False})
                            evidence["status"] = "passed" if result.ok and report_valid else "failed"
                            if evidence["status"] == "failed":
                                evidence["reason"] = "sandbox_tests_failed"
    except Exception as exc:
        evidence["status"] = "unavailable"
        evidence["reason"] = type(exc).__name__
        evidence["cleanup_status"] = "failed" if sandbox else "not_created"
        _LOG.warning("Luxor sandbox unavailable (%s)", type(exc).__name__)
    else:
        evidence["cleanup_status"] = "terminated"
    return evidence


async def verify(role, raw, emit, title=""):
    """Run the generated page in a disposable, network-isolated Luxor VM."""
    artifact_sha = hashlib.sha256(raw).hexdigest()
    if os.getenv("TINY_LUXOR_ENABLED") != "1":
        evidence = {"provider": "luxor", "status": "not_executed", "artifact": "index.html",
                    "artifact_sha256": artifact_sha, "reason": "TINY_LUXOR_ENABLED_not_set",
                    "cleanup_status": "not_started", "checks": []}
    elif not os.getenv("LUXOR_API_KEY", "").strip():
        evidence = {"provider": "luxor", "status": "unavailable", "artifact": "index.html",
                    "artifact_sha256": artifact_sha, "reason": "luxor_credentials_missing",
                    "cleanup_status": "not_started", "checks": []}
    elif not os.getenv("LUXOR_API_KEY", "").startswith(("lx_", "tk_")):
        evidence = {"provider": "luxor", "status": "unavailable", "artifact": "index.html",
                    "artifact_sha256": artifact_sha, "reason": "luxor_workspace_key_format_invalid",
                    "cleanup_status": "not_started", "checks": []}
    elif len(raw) > MAX_ARTIFACT_BYTES:
        evidence = {"provider": "luxor", "status": "unavailable", "artifact": "index.html",
                    "artifact_sha256": artifact_sha, "reason": "artifact_exceeds_sandbox_transfer_limit",
                    "cleanup_status": "not_started", "checks": []}
    else:
        try:
            await asyncio.to_thread(reserve_public_vm)
            evidence = await asyncio.to_thread(_execute_html, raw, title)
        except Problem as exc:
            evidence = {"provider": "luxor", "status": "unavailable", "artifact": "index.html",
                        "artifact_sha256": artifact_sha, "reason": exc.code,
                        "cleanup_status": "not_started", "checks": []}
        except Exception as exc:
            evidence = {"provider": "luxor", "status": "unavailable", "artifact": "index.html",
                        "artifact_sha256": artifact_sha, "reason": type(exc).__name__,
                        "cleanup_status": "unknown", "checks": []}

    emit("workstation", {
        "role": role, "operation": "sandbox_execution", "status": evidence["status"],
        "sandbox_id": evidence.get("sandbox_id"), "exit_code": evidence.get("exit_code"),
        "duration_ms": evidence.get("duration_ms"), "checks": evidence.get("checks", []),
        "cleanup_status": evidence.get("cleanup_status"), "reason": evidence.get("reason"),
    })
    return evidence
