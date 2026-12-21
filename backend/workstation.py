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

HTML_TEST = r'''import hashlib
import http.server
import json
import pathlib
import subprocess
import threading
import urllib.request
from html.parser import HTMLParser


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = set()
        self.title = []
        self.heading = []
        self.viewport = False
        self.external_scripts = []
        self.form_actions = []
        self._in_title = False
        self._in_heading = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.add(tag)
        if tag == "title":
            self._in_title = True
        elif tag == "h1":
            self._in_heading = True
        elif tag == "meta" and attrs.get("name", "").lower() == "viewport":
            self.viewport = bool(attrs.get("content"))
        elif tag == "script" and attrs.get("src"):
            self.external_scripts.append(attrs["src"])
        elif tag == "form" and attrs.get("action"):
            self.form_actions.append(attrs["action"])

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "h1":
            self._in_heading = False

    def handle_data(self, data):
        if self._in_title:
            self.title.append(data)
        if self._in_heading:
            self.heading.append(data)


def require(condition, name):
    checks.append({"name": name, "passed": bool(condition)})
    if not condition:
        raise AssertionError(name)


checks = []
expected = json.loads(pathlib.Path("expected.json").read_text(encoding="utf-8"))
payload = pathlib.Path("index.html").read_bytes()


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(pathlib.Path.cwd()), **kwargs)

    def log_message(self, *_args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
try:
    thread.start()
    url = "http://127.0.0.1:%d/index.html" % server.server_port
    with urllib.request.urlopen(url, timeout=5) as response:
        served = response.read()
        require(response.status == 200, "http_status_200")
    require(served == payload, "served_bytes_match_uploaded_artifact")
    parser = Page()
    parser.feed(served.decode("utf-8"))
    require("html" in parser.tags and "body" in parser.tags, "html_document_structure")
    require("".join(parser.title).strip() == expected["title"], "document_title")
    require("".join(parser.heading).strip() == expected["title"], "primary_heading")
    require(parser.viewport, "responsive_viewport")
    require(not parser.external_scripts, "no_external_script_dependencies")
    require(not parser.form_actions, "no_external_form_submission")

    try:
        node = subprocess.run(
            ["node", "test_page.mjs"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        try:
            node_report = json.loads(node.stdout.strip().splitlines()[-1])
            checks.extend(node_report.get("checks", []))
        except (ValueError, IndexError):
            checks.append({"name": "inline_javascript_test_report", "passed": False})
        if node.returncode != 0:
            checks.append({"name": "inline_javascript_exit_code", "passed": False})
    except subprocess.TimeoutExpired:
        checks.append({"name": "inline_javascript_timeout", "passed": False})
    except FileNotFoundError:
        checks.append({"name": "node_runtime_available", "passed": False})
finally:
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)

print(json.dumps({"checks": checks}, separators=(",", ":")))
if not all(check.get("passed") is True for check in checks):
    raise SystemExit(1)
'''

NODE_TEST = r'''import fs from "node:fs";
import vm from "node:vm";

const html = fs.readFileSync("index.html", "utf8");
const scripts = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi)]
  .filter((match) => !/\bsrc\s*=/i.test(match[1]))
  .map((match) => match[2])
  .filter((script) => script.trim());
const checks = [];
const check = (name, passed) => checks.push({ name, passed: Boolean(passed) });

if (scripts.length === 0) {
  check("no_inline_javascript_required_for_static_page", true);
} else {
  const input = {
    value: "",
    valid: false,
    reportValidity() { return this.valid; },
  };
  const output = { textContent: "" };
  const button = {
    handler: null,
    addEventListener(event, handler) {
      if (event === "click") this.handler = handler;
    },
  };
  const document = {
    querySelector(selector) {
      if (selector === "button") return button;
      if (selector === "input") return input;
      if (selector === "output") return output;
      return null;
    },
  };

  try {
    vm.runInNewContext(scripts.join("\n"), { document }, { timeout: 1000 });
    check("inline_click_handler_registered", typeof button.handler === "function");
    if (button.handler) {
      input.value = "invalid";
      input.valid = false;
      button.handler();
      check(
        "invalid_input_is_preserved",
        input.value === "invalid" && output.textContent === "",
      );

      input.value = "Student";
      input.valid = true;
      button.handler();
      check("valid_input_is_cleared", input.value === "");
      check(
        "preview_confirmation_is_written",
        output.textContent === "Preview complete. No registration or payment was recorded.",
      );
    }
  } catch (error) {
    check("inline_javascript_executes", false);
  }
}

console.log(JSON.stringify({ checks }));
if (checks.some((item) => !item.passed)) process.exitCode = 1;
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
        "execution": "python3 test_page.py + node test_page.mjs", "checks": [], "stdout": "", "stderr": "",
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
                sandbox.fs.write_text("test_page.mjs", NODE_TEST)
                sandbox.fs.write_text("test_page.mjs", NODE_TEST)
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
        if sandbox:
            try:
                sandbox.close_if_open()
            except Exception:
                evidence["cleanup_status"] = "failed"
            else:
                evidence["cleanup_status"] = "terminated"
        else:
            evidence["cleanup_status"] = "not_created"
        if evidence["status"] not in ("passed", "failed", "timed_out"):
            evidence["status"] = "unavailable"
            evidence["reason"] = type(exc).__name__
        else:
            evidence["cleanup_error"] = type(exc).__name__
        _LOG.warning("Luxor sandbox operation failed (%s)", type(exc).__name__)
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
