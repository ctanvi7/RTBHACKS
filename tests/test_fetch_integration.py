"""Focused tests for Fetch.ai / AgentChatProtocol integration with ElfWorks."""

import asyncio
import json
import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    MetadataContent,
    StartSessionContent,
    TextContent,
    chat_protocol_spec,
)

from backend import mailbox, main, projects
from backend.team import LocalAgent
from tests.mission import BRIEF


STUDENT_APP_PROMPT = (
    "Create a launch plan for a student productivity application, "
    "including a market analysis, development roadmap and budget."
)
AUTHORIZED_SENDER = "agent1qauthorizedsender0000000000000000000000000000000000000000"
PUBLIC_SENDER = "agent1qunauthorizedsender00000000000000000000000000000000000000"
TEST_SEED = "elfworks-test-mailbox-seed-value-minimum-32-chars-ok"


class _AsyncTestClient:
    """Async context manager adapter around FastAPI TestClient."""

    def __init__(self, client: TestClient):
        self.client = client

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, *args, **kwargs):
        return self.client.get(*args, **kwargs)

    async def post(self, *args, **kwargs):
        return self.client.post(*args, **kwargs)


def _chat_msg(text: str | None = None, *, msg_id=None, start=False, end=False) -> ChatMessage:
    content = []
    if start:
        content.append(StartSessionContent(type="start-session"))
    if text is not None:
        content.append(TextContent(type="text", text=text))
    if end:
        content.append(EndSessionContent(type="end-session"))
    return ChatMessage(
        msg_id=msg_id or uuid4(),
        content=content,
    )


class ProtocolAndConfigTests(unittest.TestCase):
    def test_ceo_identity_deterministic_and_config_validation(self):
        with self.assertRaises(ValueError):
            mailbox.load_config({"TINY_MAILBOX_SEED": "short"})
        with self.assertRaises(ValueError):
            mailbox.load_config(
                {"TINY_MAILBOX_SEED": TEST_SEED, "TINY_MAILBOX_SENDERS": "not-an-agent"}
            )
        with self.assertRaises(ValueError):
            mailbox.load_config(
                {"TINY_MAILBOX_SEED": TEST_SEED, "TINY_SCHEDULER_URL": "ftp://bad"}
            )
        cfg = mailbox.load_config(
            {
                "AGENT_SEED": TEST_SEED,
                "TINY_MAILBOX_SENDERS": AUTHORIZED_SENDER,
            }
        )
        self.assertEqual(cfg["seed"], TEST_SEED)
        self.assertEqual(cfg["allowed"], {AUTHORIZED_SENDER})
        self.assertEqual(cfg["scheduler_url"], "http://127.0.0.1:8000")

        # Same seed deterministically derives the same Agentverse address.
        loop = asyncio.new_event_loop()
        try:
            a1 = LocalAgent(name="ElfWorks CEO", seed=TEST_SEED, loop=loop, enable_agent_inspector=False, publish_agent_details=False)
            a2 = LocalAgent(name="ElfWorks CEO", seed=TEST_SEED, loop=loop, enable_agent_inspector=False, publish_agent_details=False)
        finally:
            loop.close()
        self.assertEqual(a1.address, a2.address)
        self.assertTrue(a1.address.startswith("agent1"))
        self.assertEqual(chat_protocol_spec.name, "AgentChatProtocol")
        self.assertEqual(chat_protocol_spec.version, "0.3.0")

    def test_parse_mission_brief_for_student_app_prompt(self):
        brief, defaults = mailbox.parse_mission_brief(STUDENT_APP_PROMPT)
        self.assertEqual(brief["category"], "launch")
        self.assertEqual(brief["mode"], "tools")
        self.assertEqual(brief["title"], "Student productivity application")
        self.assertEqual(brief["goal"], STUDENT_APP_PROMPT)
        self.assertEqual(sorted(defaults), ["budget", "people"])
        self.assertEqual(brief["team"], list(range(6)))

    def test_parse_mission_brief_extracts_explicit_budget_and_people(self):
        brief, defaults = mailbox.parse_mission_brief(
            "Organise a campus fundraiser for 250 students with a budget of ₹30,000"
        )
        self.assertEqual(brief["category"], "event")
        self.assertEqual(brief["budget"], 30000)
        self.assertEqual(brief["people"], 250)
        self.assertEqual(defaults, [])

    def test_parse_mission_brief_rejects_invalid_inputs(self):
        for bad in ("hi", "too short", "valid brief\x00bad control", "a a a a a a a a a a"):
            with self.assertRaises(ValueError):
                mailbox.parse_mission_brief(bad)

    def test_deduplicator_message_and_idempotency_sqlite(self):
        now = [1000.0]
        with TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "dedup.db")
            dedup = mailbox.RequestDeduplicator(
                db_path=db_path, msg_ttl=60, idempotency_ttl=60, clock=lambda: now[0]
            )
            mid = str(uuid4())
            self.assertTrue(dedup.claim_message(AUTHORIZED_SENDER, mid))
            self.assertFalse(dedup.claim_message(AUTHORIZED_SENDER, mid))
            # Different sender with same msg_id is isolated.
            self.assertTrue(dedup.claim_message(PUBLIC_SENDER, mid))
            dedup.record_mission(AUTHORIZED_SENDER, STUDENT_APP_PROMPT, '{"project":"abc"}')
            dedup.close()

            # Survives restart via SQLite persistence.
            dedup2 = mailbox.RequestDeduplicator(
                db_path=db_path, msg_ttl=60, idempotency_ttl=60, clock=lambda: now[0]
            )
            self.assertFalse(dedup2.claim_message(AUTHORIZED_SENDER, mid))
            self.assertEqual(
                dedup2.get_mission(AUTHORIZED_SENDER, "  " + STUDENT_APP_PROMPT.lower()),
                '{"project":"abc"}',
            )
            # Expires after TTL.
            now[0] += 61
            self.assertTrue(dedup2.claim_message(AUTHORIZED_SENDER, mid))
            self.assertIsNone(dedup2.get_mission(AUTHORIZED_SENDER, STUDENT_APP_PROMPT))
            dedup2.close()


class MailboxIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = TemporaryDirectory()
        self.engine = create_engine("sqlite:///" + self.tmp.name + "/fetch.db")
        self.engine_patch = patch.object(main, "engine", self.engine)
        self.engine_patch.start()
        self.client_ctx = TestClient(main.app)
        self.client = self.client_ctx.__enter__()
        self.client.get("/api/v1/status")
        self.sent: list[tuple[str, object]] = []
        self.dedup = mailbox.RequestDeduplicator()
        self.watchers: dict[tuple[str, str], asyncio.Task] = {}

    async def asyncTearDown(self):
        for task in list(self.watchers.values()):
            task.cancel()
        if self.watchers:
            await asyncio.gather(*self.watchers.values(), return_exceptions=True)
        self.dedup.close()
        self.client_ctx.__exit__(None, None, None)
        self.engine_patch.stop()
        self.engine.dispose()
        self.tmp.cleanup()

    async def _send(self, recipient, payload):
        self.sent.append((recipient, payload))

    async def _handle(self, sender, msg, **kwargs):
        return await mailbox.handle_chat_message(
            send_fn=self._send,
            sender=sender,
            msg=msg,
            seed=TEST_SEED,
            allowed={AUTHORIZED_SENDER},
            dedup=self.dedup,
            client_factory=lambda _s: _AsyncTestClient(self.client),
            watchers=self.watchers,
            poll_interval=0.05,
            watch_timeout=10.0,
            **kwargs,
        )

    async def test_external_mission_routes_to_scheduler_and_pushes_completion(self):
        fake_sources = [
            {
                "title": "Productivity software",
                "url": "https://en.wikipedia.org/wiki/Productivity_software",
                "query": "Student productivity application",
            }
        ]
        with patch.object(projects, "research", AsyncMock(return_value=fake_sources)):
            # 1. StartSessionContent keeps session open and acknowledges immediately.
            await self._handle(AUTHORIZED_SENDER, _chat_msg(start=True))
            self.assertIsInstance(self.sent[0][1], ChatAcknowledgement)
            reply_start = self.sent[1][1]
            self.assertIsInstance(reply_start, ChatMessage)
            self.assertFalse(
                any(isinstance(c, EndSessionContent) for c in reply_start.content)
            )

            # 2. Natural-language mission request creates a real mission in Approval state.
            self.sent.clear()
            raw_plan = await self._handle(AUTHORIZED_SENDER, _chat_msg(STUDENT_APP_PROMPT))
            self.assertIsInstance(self.sent[0][1], ChatAcknowledgement)
            plan_msg = self.sent[1][1]
            self.assertFalse(
                any(isinstance(c, EndSessionContent) for c in plan_msg.content)
            )
            meta_blocks = [c for c in plan_msg.content if isinstance(c, MetadataContent)]
            self.assertEqual(len(meta_blocks), 1)
            plan_data = json.loads(raw_plan)
            key = plan_data["project"]
            digest = plan_data["approval_digest"]
            self.assertEqual(plan_data["state"], "Approval")
            self.assertEqual(plan_data["category"], "launch")
            self.assertEqual(meta_blocks[0].metadata["project"], key)
            self.assertEqual(meta_blocks[0].metadata["state"], "Approval")
            self.assertEqual(len(plan_data["plan"]["tasks"]), 6)

            # 3. Approve runs asynchronously and watcher pushes Delivered + SHA-256 artifacts.
            self.sent.clear()
            raw_approve = await self._handle(
                AUTHORIZED_SENDER, _chat_msg(f"approve {key} {digest}")
            )
            approved = json.loads(raw_approve)
            self.assertEqual(approved["state"], "Running")
            self.assertIn((AUTHORIZED_SENDER, key), self.watchers)
            watcher_task = self.watchers[(AUTHORIZED_SENDER, key)]
            await asyncio.wait_for(watcher_task, timeout=10)
            # Last sent message is the asynchronous completion notification.
            final_msg = self.sent[-1][1]
            self.assertIsInstance(final_msg, ChatMessage)
            final_text = " ".join(
                c.text for c in final_msg.content if isinstance(c, TextContent)
            )
            self.assertIn(key, final_text)
            self.assertIn("delivered (6/6 specialists completed)", final_text)
            self.assertIn("bundle.zip", final_text)
            self.assertTrue(
                any(isinstance(c, EndSessionContent) for c in final_msg.content)
            )
            final_meta = next(
                c.metadata for c in final_msg.content if isinstance(c, MetadataContent)
            )
            self.assertEqual(final_meta["state"], "Delivered")
            self.assertEqual(len(final_meta["bundle_sha256"]), 64)

            # 4. Artifact references command returns verified SHA-256 digests.
            raw_artifacts = await self._handle(
                AUTHORIZED_SENDER, _chat_msg(f"artifacts {key}")
            )
            artifacts_data = json.loads(raw_artifacts)
            self.assertEqual(artifacts_data["state"], "Delivered")
            self.assertEqual(artifacts_data["messages_count"], 21)
            names = {item["name"] for item in artifacts_data["artifacts"]}
            self.assertTrue({"plan.json", "sources.json", "index.html", "allocation.json", "qa.json", "manifest.json", "bundle.zip"} <= names)

            # 5. Bundle command returns base64 + SHA-256 when within inline limit.
            raw_bundle = await self._handle(AUTHORIZED_SENDER, _chat_msg(f"bundle {key}"))
            bundle_data = json.loads(raw_bundle)
            self.assertEqual(bundle_data["sha256"], final_meta["bundle_sha256"])
            self.assertIn("base64", bundle_data)

    async def test_duplicate_msg_id_and_idempotent_mission_submission(self):
        mid = uuid4()
        first = json.loads(
            await self._handle(AUTHORIZED_SENDER, _chat_msg(STUDENT_APP_PROMPT, msg_id=mid))
        )
        count_after_first = len(self.sent)
        # Same msg_id redelivered -> ack only, no second reply or mission.
        dup = await self._handle(AUTHORIZED_SENDER, _chat_msg(STUDENT_APP_PROMPT, msg_id=mid))
        self.assertIsNone(dup)
        self.assertEqual(len(self.sent), count_after_first + 1)
        self.assertIsInstance(self.sent[-1][1], ChatAcknowledgement)

        # New msg_id with identical mission prompt -> idempotency cache returns same mission ID.
        second = json.loads(
            await self._handle(AUTHORIZED_SENDER, _chat_msg(STUDENT_APP_PROMPT, msg_id=uuid4()))
        )
        self.assertEqual(second["project"], first["project"])
        self.assertTrue(second.get("duplicate_request"))

    async def test_explicit_mission_verb_bypasses_quick_budget_for_authorized_sender(self):
        raw = await self._handle(
            AUTHORIZED_SENDER,
            _chat_msg("mission Plan a campus fundraiser for 200 students with a budget of ₹25,000"),
        )
        data = json.loads(raw)
        self.assertEqual(data["category"], "event")
        self.assertEqual(data["budget"], 25000)
        self.assertEqual(data["people"], 200)
        self.assertIn("approval_digest", data)

    async def test_public_specialist_and_unauthorized_scheduler_rejection(self):
        # Public sender still gets fast deterministic budget calculation.
        pub = await self._handle(PUBLIC_SENDER, _chat_msg("budget 25000 200"))
        self.assertIn("calculated budget for 200 participants", pub)
        # Unauthorized sender trying scheduler command is clearly rejected.
        denied = await self._handle(PUBLIC_SENDER, _chat_msg("status " + str(uuid4())))
        self.assertIn("not authorised", denied)

    async def test_invalid_requests_and_scheduler_errors(self):
        for cmd, expected in [
            ("plan {not-json", "Invalid request:"),
            ("plan []", "Invalid request:"),
            ("status not-a-uuid", "Invalid request:"),
            ("approve " + str(uuid4()), "Missing approval digest"),
            ("mission hi", "Invalid request:"),
            ("x" * 6001, "too long"),
            ("plan bad\x00input", "control characters"),
        ]:
            reply = await self._handle(AUTHORIZED_SENDER, _chat_msg(cmd))
            self.assertIn(expected, reply, f"cmd={cmd!r} reply={reply!r}")

        # Provider / scheduler unavailable returns clean message without leaking internals.
        resp_503 = httpx.Response(503, json={"detail": "secret-internal"})
        exc_503 = httpx.HTTPStatusError("unavailable", request=httpx.Request("POST", "http://127.0.0.1:8000/api/v1/projects"), response=resp_503)
        msg_503 = mailbox.format_http_error(exc_503)
        self.assertIn("503", msg_503)
        self.assertNotIn("secret-internal", msg_503)

    async def test_oversized_bundle_omits_inline_base64(self):
        key = str(uuid4())
        big_bytes = b"Z" * (mailbox.MAX_INLINE_BUNDLE_BYTES + 10)

        class _BigClient:
            async def get(self, _url):
                return httpx.Response(
                    200,
                    content=big_bytes,
                    request=httpx.Request("GET", "http://127.0.0.1:8000/x"),
                )

        data = json.loads(await mailbox.dispatch(_BigClient(), "bundle " + key))
        self.assertTrue(data["base64_omitted"])
        self.assertNotIn("base64", data)
        self.assertEqual(data["size_bytes"], len(big_bytes))
        self.assertEqual(len(data["sha256"]), 64)

    async def test_local_plan_and_end_session_only_noop(self):
        # EndSessionContent with no text sends only acknowledgement.
        await self._handle(AUTHORIZED_SENDER, _chat_msg(end=True))
        self.assertEqual(len(self.sent), 1)
        self.assertIsInstance(self.sent[0][1], ChatAcknowledgement)

        # Structured plan JSON with event brief works and rejects stale digest on approve.
        self.sent.clear()
        job = json.loads(
            await self._handle(AUTHORIZED_SENDER, _chat_msg("plan " + json.dumps(BRIEF)))
        )
        stale = await self._handle(
            AUTHORIZED_SENDER, _chat_msg(f"approve {job['project']} wrong-digest")
        )
        self.assertIn("409", stale)

    async def test_pause_and_cancel_commands(self):
        job = json.loads(
            await self._handle(AUTHORIZED_SENDER, _chat_msg("plan " + json.dumps(BRIEF)))
        )
        cancelled = json.loads(
            await self._handle(
                AUTHORIZED_SENDER,
                _chat_msg(f"cancel {job['project']} {job['approval_digest']}"),
            )
        )
        self.assertEqual(cancelled["state"], "Cancelled")


if __name__ == "__main__":
    unittest.main()
