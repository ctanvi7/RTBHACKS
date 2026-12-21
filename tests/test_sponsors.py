import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from backend import main, projects
from backend.mailbox import dispatch
from tests.mission import BRIEF


class ChatClient:
    def __init__(self, client):
        self.client = client

    async def get(self, *a, **k):
        return self.client.get(*a, **k)

    async def post(self, *a, **k):
        return self.client.post(*a, **k)


class SponsorBoundary(unittest.IsolatedAsyncioTestCase):
    async def test_chat_to_release(self):
        with TemporaryDirectory() as tmp:
            eng = create_engine("sqlite:///" + tmp + "/test.db")
            try:
                with (
                    patch.object(main, "engine", eng),
                    TestClient(main.app) as client,
                ):
                    client.get("/api/v1/status")
                    chat = ChatClient(client)
                    for category in ("event", "website", "launch"):
                        with patch.object(
                            projects,
                            "research",
                            AsyncMock(
                                return_value=[
                                    dict(
                                        title="Solar energy",
                                        url="https://en.wikipedia.org/wiki/Solar_energy",
                                    )
                                ]
                            ),
                        ):
                            job = json.loads(
                                await dispatch(
                                    chat, "plan " + json.dumps({**BRIEF, "category": category})
                                )
                            )
                            key = job["project"]
                            await dispatch(
                                chat, "approve " + key + " " + job["approval_digest"]
                            )
                            client.get("/api/v1/projects/" + key + "/stream")
                            status = json.loads(await dispatch(chat, "status " + key))
                            self.assertEqual(status["state"], "Delivered")
                            self.assertIn(
                                "sha256", json.loads(await dispatch(chat, "bundle " + key))
                            )
                            if category != "event":
                                self.assertIn("sources.json", status["files"])
                            else:
                                self.assertIn("budget.xlsx", status["files"])
            finally:
                eng.dispose()

    def test_sdk_contracts(self):
        from agents.agent_output import AgentOutputSchema
        from backend.team import SCHEMAS

        for schema in SCHEMAS:
            contract = AgentOutputSchema(schema).json_schema()
            self.assertFalse(contract["additionalProperties"])

    def test_public_identity_boundary(self):
        import hashlib, os

        config = dict(
            TINY_PUBLIC_ORIGIN="https://testserver",
            TINY_COMPANY_TOKEN_HASHES=json.dumps(
                {
                    "a": hashlib.sha256(b"a-secret").hexdigest(),
                    "b": hashlib.sha256(b"b-secret").hexdigest(),
                }
            ),
            DATABASE_URL="sqlite:///test.db",
        )
        # Construct the public ASGI wrapper in a separate interpreter so middleware
        # installation cannot affect the local app or its lifespan in other tests.
        import subprocess, sys

        code = """from fastapi.testclient import TestClient
from backend.public import app
with TestClient(app,base_url='https://testserver') as c:
 assert c.get('/api/v1/status').status_code==401
 assert c.get('/api/v1/status',auth=('a','a-secret')).status_code==200
 assert c.put('/api/v1/brain',auth=('a','a-secret'),json={'version':0,'notes':'private'}).status_code==403
 assert c.put('/api/v1/brain',auth=('a','a-secret'),headers={'origin':'https://testserver'},json={'version':0,'notes':'private'}).status_code==200
 assert c.get('/api/v1/brain',auth=('b','b-secret')).json()['notes']==''
"""
        with TemporaryDirectory() as tmp:
            config["DATABASE_URL"] = "sqlite:///" + tmp + "/test.db"
            subprocess.run(
                [sys.executable, "-c", code],
                env={**os.environ, **config},
                check=True,
                capture_output=True,
                timeout=45,
            )

    async def test_sandbox_provider_failure_closes_session(self):
        import os, subprocess
        from backend import workstation

        calls = []

        def fail_exec(command, **kwargs):
            calls.append(command[2])
            self.assertNotIn("OPENAI_API_KEY", kwargs["env"])
            return subprocess.CompletedProcess(
                command, 1 if command[2] == "exec" else 0, b"sandbox-test-123\n" if command[2] == "create" else b"", b""
            )

        with (
            patch.dict(
                os.environ, LUXOR_API_KEY="test", OPENAI_API_KEY="never-forward"
            ),
            patch.object(workstation.shutil, "which", return_value="/luxor"),
            patch.object(workstation.subprocess, "run", fail_exec),
        ):
            with self.assertRaisesRegex(workstation.Problem, "luxor_exec_failed"):
                await workstation.verify(2, b"<h1>Test</h1>", lambda *_: None)
        self.assertEqual(calls, ["create", "exec", "terminate"])

    async def test_real_agents_sdk_responses_transport(self):
        """Use the installed OpenAI runner and a controlled HTTP Responses endpoint."""
        import os, httpx, openai
        from backend.team import generate
        from backend.contracts import Advice

        calls = []

        async def respond(request):
            body = json.loads(request.content)
            calls.append(body)
            return httpx.Response(
                200,
                json={
                    "id": "resp_test",
                    "created_at": 1,
                    "model": "fixture",
                    "object": "response",
                    "status": "completed",
                    "output": [
                        {
                            "id": "msg_test",
                            "type": "message",
                            "role": "assistant",
                            "status": "completed",
                            "content": [
                                {
                                    "type": "output_text",
                                    "text": json.dumps(
                                        {"text": "Prioritise volunteer scheduling."}
                                    ),
                                    "annotations": [],
                                }
                            ],
                        }
                    ],
                },
            )

        original = openai.AsyncOpenAI

        def client(**kwargs):
            return original(
                api_key="test-only",
                http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)),
                **kwargs,
            )

        with (
            patch.dict(os.environ, OPENAI_MODEL="fixture"),
            patch.object(openai, "AsyncOpenAI", side_effect=client),
        ):
            result = await generate("Olivia", 0, json.dumps({"brief": BRIEF}))
        self.assertIsInstance(result, Advice)
        self.assertTrue(calls[0]["text"]["format"]["strict"])

