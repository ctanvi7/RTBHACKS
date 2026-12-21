import json
import os
import sys
import types
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from backend import artifacts, workstation
from tests.mission import BRIEF


class FakeFilesystem:
    def __init__(self):
        self.files = {}

    def write_bytes(self, path, data):
        self.files[path] = bytes(data)

    def write_text(self, path, data):
        self.files[path] = data.encode()

    def read_bytes(self, path):
        return self.files[path]


class FakeSandbox:
    create_options = None
    result = None
    readiness_error = None
    last = None

    def __init__(self):
        self.id = "luxor-session-test"
        self.network_mode = "FULL"
        self.fs = FakeFilesystem()
        self.closed = False

    @classmethod
    def create(cls, **kwargs):
        cls.create_options = kwargs
        cls.last = cls()
        return cls.last

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.closed = True

    def wait_ready(self, timeout=180):
        if self.readiness_error:
            raise self.readiness_error

    def exec(self, *argv, **kwargs):
        if self.result:
            if isinstance(self.result, BaseException):
                raise self.result
            return self.result
        return SimpleNamespace(
            ok=True,
            timed_out=False,
            exit_code=0,
            duration_ms=41,
            stdout_text=json.dumps(
                {
                    "checks": [
                        {"name": "http_status_200", "passed": True},
                        {"name": "responsive_viewport", "passed": True},
                    ]
                }
            ),
            stderr_text="",
        )


def sdk_module():
    class CommandTimeoutError(Exception):
        pass

    class WaitReadyFailedError(Exception):
        pass

    return types.SimpleNamespace(
        Sandbox=FakeSandbox,
        CommandTimeoutError=CommandTimeoutError,
        WaitReadyFailedError=WaitReadyFailedError,
    )


class LuxorAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        FakeSandbox.create_options = None
        FakeSandbox.result = None
        FakeSandbox.readiness_error = None
        FakeSandbox.last = None
        self.env = patch.dict(
            os.environ,
            {"TINY_LUXOR_ENABLED": "1", "LUXOR_API_KEY": "lx_test_workspace_key"},
            clear=True,
        )
        self.env.start()
        self.sdk = sdk_module()
        self.sdk_patch = patch.dict(sys.modules, {"luxor_ai": self.sdk})
        self.sdk_patch.start()
        self.reserve_patch = patch.object(workstation, "reserve_public_vm")
        self.reserve_patch.start()

    async def asyncTearDown(self):
        self.reserve_patch.stop()
        self.sdk_patch.stop()
        self.env.stop()

    async def test_success_transfers_executes_and_cleans_up(self):
        events = []
        raw = b"<!doctype html><title>Demo</title><h1>Demo</h1>"
        evidence = await workstation.verify(2, raw, lambda *e: events.append(e), "Demo")

        self.assertEqual(evidence["status"], "passed")
        self.assertEqual(evidence["sandbox_id"], "luxor-session-test")
        self.assertEqual(evidence["cleanup_status"], "terminated")
        self.assertTrue(FakeSandbox.last.closed)
        self.assertEqual(FakeSandbox.last.fs.read_bytes("index.html"), raw)
        self.assertFalse(FakeSandbox.create_options["allow_inbound"])
        self.assertFalse(FakeSandbox.create_options["allow_outbound"])
        self.assertEqual(FakeSandbox.create_options["max_duration"], 300)
        self.assertNotIn("LUXOR_API_KEY", FakeSandbox.create_options.get("env", {}))
        self.assertEqual(events[0][1]["status"], "passed")

    async def test_nonzero_exit_is_failed(self):
        FakeSandbox.result = SimpleNamespace(
            ok=False,
            timed_out=False,
            exit_code=2,
            duration_ms=12,
            stdout_text="",
            stderr_text="unit test failed",
        )
        evidence = await workstation.verify(2, b"<h1>Demo</h1>", lambda *_: None, "Demo")
        self.assertEqual(evidence["status"], "failed")
        self.assertEqual(evidence["exit_code"], 2)
        self.assertIn("unit test failed", evidence["stderr"])
        self.assertTrue(FakeSandbox.last.closed)

    async def test_sdk_timeout_is_timed_out(self):
        FakeSandbox.result = SimpleNamespace(
            ok=False,
            timed_out=True,
            exit_code=-1,
            duration_ms=30000,
            stdout_text="",
            stderr_text="",
        )
        evidence = await workstation.verify(2, b"<h1>Demo</h1>", lambda *_: None, "Demo")
        self.assertEqual(evidence["status"], "timed_out")
        self.assertTrue(FakeSandbox.last.closed)

    async def test_command_timeout_exception_is_timed_out(self):
        FakeSandbox.result = self.sdk.CommandTimeoutError("timed out")
        evidence = await workstation.verify(2, b"<h1>Demo</h1>", lambda *_: None, "Demo")
        self.assertEqual(evidence["status"], "timed_out")
        self.assertTrue(FakeSandbox.last.closed)

    async def test_readiness_failure_is_unavailable_and_session_is_closed(self):
        FakeSandbox.readiness_error = self.sdk.WaitReadyFailedError("not ready")
        evidence = await workstation.verify(2, b"<h1>Demo</h1>", lambda *_: None, "Demo")
        self.assertEqual(evidence["status"], "unavailable")
        self.assertIn("sandbox_readiness", evidence["reason"])
        self.assertEqual(evidence["cleanup_status"], "terminated")
        self.assertTrue(FakeSandbox.last.closed)

    async def test_missing_credentials_are_unavailable(self):
        with patch.dict(os.environ, {"TINY_LUXOR_ENABLED": "1"}, clear=True):
            evidence = await workstation.verify(2, b"<h1>Demo</h1>", lambda *_: None, "Demo")
        self.assertEqual(evidence["status"], "unavailable")
        self.assertEqual(evidence["reason"], "luxor_credentials_missing")
        self.assertIsNone(FakeSandbox.create_options)

    async def test_disabled_is_not_executed(self):
        with patch.dict(os.environ, {"TINY_LUXOR_ENABLED": "0"}, clear=True):
            evidence = await workstation.verify(2, b"<h1>Demo</h1>", lambda *_: None, "Demo")
        self.assertEqual(evidence["status"], "not_executed")
        self.assertEqual(evidence["reason"], "TINY_LUXOR_ENABLED_not_set")

    def _event_inputs(self, sandbox_status):
        stored = {}

        def read(item):
            return stored[item.sha]

        def make(role, inputs):
            artifact, raw = artifacts.tool(role, BRIEF, inputs, read)
            stored[artifact.sha] = raw
            return artifact

        research = make(1, {})
        schedule = make(0, {1: research})
        brand = make(3, {})
        budget = make(4, {1: research})
        page = make(2, {0: schedule, 1: research, 3: brand, 4: budget})
        page.data["sandbox_execution"] = {
            "provider": "luxor",
            "status": sandbox_status,
            "sandbox_id": "luxor-session-test" if sandbox_status == "passed" else None,
            "checks": [],
        }
        return {0: schedule, 1: research, 2: page, 3: brand, 4: budget}, read

    def test_quality_court_uses_failed_execution_as_revision_evidence(self):
        inputs, read = self._event_inputs("failed")
        qa, raw = artifacts.tool(5, BRIEF, inputs, read)
        self.assertTrue(any(i["target"] == 2 for i in qa.data["issues"]))
        self.assertFalse(qa.data["execution_verified"])
        self.assertEqual(qa.data["sandbox_execution"]["status"], "failed")
        self.assertEqual(json.loads(raw)["sandbox_execution"]["status"], "failed")

    def test_quality_court_does_not_claim_unavailable_execution_passed(self):
        inputs, read = self._event_inputs("unavailable")
        qa, _raw = artifacts.tool(5, BRIEF, inputs, read)
        self.assertFalse(qa.data["execution_verified"])
        self.assertFalse(any(i["target"] == 2 for i in qa.data["issues"]))
        check = next(c for c in qa.data["checks"] if c["check"] == "Luxor sandbox execution")
        self.assertIsNone(check["passed"])
        self.assertEqual(check["status"], "unavailable")

    def test_quality_court_marks_real_pass_as_verified(self):
        inputs, read = self._event_inputs("passed")
        qa, _raw = artifacts.tool(5, BRIEF, inputs, read)
        self.assertTrue(qa.data["execution_verified"])
        check = next(c for c in qa.data["checks"] if c["check"] == "Luxor sandbox execution")
        self.assertTrue(check["passed"])


if __name__ == "__main__":
    unittest.main()
