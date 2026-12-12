import asyncio
import json
import os
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from backend import main
from backend.artifacts import local_plan
from backend.contracts import Advice, Issue, Review
from tests.mission import exercise, ROOT, BRIEF


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.engine = create_engine("sqlite:///" + cls.tmp.name + "/demo.db")
        cls.patch = patch.object(main, "engine", cls.engine)
        cls.patch.start()
        cls.env = patch.dict(os.environ, OPENAI_API_KEY="")
        cls.env.start()
        cls.client = TestClient(main.app).__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.env.stop()
        cls.patch.stop()
        cls.engine.dispose()
        cls.tmp.cleanup()

    def setUp(self):
        self.client.cookies.clear()
        self.client.get("/api/v1/status")
        main.app.state.ai = False

    def plan(self):
        response = self.client.post(ROOT, json=BRIEF)
        self.assertTrue(response.is_success, response.text)
        job = response.json()
        return ROOT + "/" + job["key"], dict(
            plan_hash=job["plan_hash"], team=BRIEF["team"], state="Running"
        )

    def test_integration(self):
        path, audit = exercise(self.client)
        self.assertEqual(
            self.client.get("/api/v1/brain").json()["notes"], BRIEF["notes"]
        )
        self.assertEqual(len(audit["messages"]), 21)
        for i in range(7):
            messages = [m for m in audit["messages"] if m["task"] == i]
            self.assertEqual(len({m["correlation"] for m in messages}), 1)
            self.assertEqual(messages[0]["sender"], messages[2]["recipient"])
            self.assertEqual(messages[0]["recipient"], messages[1]["sender"])
            self.assertEqual(messages[1]["kind"], "ack")
        rows = [e for e in audit["log"] if e["kind"] == "result"]
        outputs = {r["role"]: r["sha"] for r in rows}
        for r in rows:
            self.assertEqual(
                r["inputs"],
                {
                    str(n): outputs[n]
                    for n in audit["plan"]["tasks"][r["role"]]["needs"]
                },
            )
        # Read a fresh DB session, then corrupt a stored file in the isolated test database.
        with Session(main.engine) as db:
            f = db.get(main.File, (audit["key"], audit["release"]["budget.xlsx"]))
            f.body = b"broken"
            db.commit()
        self.assertEqual(self.client.get(path + "/files/budget.xlsx").status_code, 409)
        self.client.cookies.clear()
        self.client.get("/api/v1/status")
        for suffix in ["/files/report.docx", "/audit", "/stream", ""]:
            self.assertEqual(self.client.get(path + suffix).status_code, 404)
        self.assertEqual(self.client.get("/api/v1/brain").json()["version"], 0)

    def test_approval_pause_cancel(self):
        path, cmd = self.plan()
        self.assertEqual(
            self.client.post(path, json={**cmd, "plan_hash": "other"}).status_code, 409
        )
        self.assertEqual(
            self.client.post(path, json={**cmd, "state": "Paused"}).status_code, 409
        )
        self.assertEqual(self.client.get(path).json()["done"], [])

        async def slow(*a, **k):
            await asyncio.Event().wait()

        with patch.object(main.app.state.team, "ask", slow):
            for state in ["Running", "Paused", "Running", "Cancelled"]:
                self.assertEqual(
                    self.client.post(path, json={**cmd, "state": state}).json()[
                        "state"
                    ],
                    state,
                )
        self.assertEqual(self.client.get(path).json()["done"], [])
        self.assertEqual(self.client.get(path + "/files/index.html").status_code, 404)
        self.assertEqual(self.client.post(path, json=cmd).status_code, 409)

    def test_rejection(self):
        for changes, status in [
            ({"title": " "}, 422),
            ({"budget": 1}, 422),
            ({"mode": "openai"}, 503),
            ({"people": 0}, 422),
        ]:
            self.assertEqual(
                self.client.post(ROOT, json={**BRIEF, **changes}).status_code, status
            )
        path, cmd = self.plan()
        self.assertEqual(
            self.client.post(path, json={**cmd, "team": [0]}).status_code, 409
        )

    def test_failed_packaging(self):
        path, cmd = self.plan()
        with patch(
            "backend.main.package", side_effect=ValueError("private information")
        ):
            self.client.post(path, json=cmd)
            self.client.get(path + "/stream")
        data = self.client.get(path + "/audit").json()
        self.assertEqual(data["state"], "Blocked")
        self.assertFalse(data["release"])
        self.assertNotIn("private information", json.dumps(data))

    def test_revision_and_concurrency_with_provider_fixture(self):
        arrivals = set()
        gate = asyncio.Event()
        visits = []

        async def provider(role, i, body):
            visits.append(i)
            payload = json.loads(body)
            if i == 6:
                return local_plan(payload["brief"])
            if i in (3, 4):
                arrivals.add(i)
                if arrivals == {3, 4}:
                    gate.set()
                await asyncio.wait_for(gate.wait(), 3)
            if i == 5:
                issues = (
                    [Issue(target=3, correction="Change the tagline to mention giving")]
                    if visits.count(5) == 1
                    else []
                )
                return Review(findings="Fixture content comparison", issues=issues)
            if i == 3 and visits.count(3) > 1:
                self.assertIn("giving", payload["revision"][0])
            return Advice(
                text="Campus giving" if payload["revision"] else "Student showcase"
            )

        main.app.state.ai = True
        with patch.object(main.app.state.team, "provider", provider):
            _, audit = exercise(self.client, "openai")
        self.assertEqual([visits.count(i) for i in range(6)], [1, 1, 2, 2, 1, 2])
        self.assertEqual(
            [r["invalidated"] for r in audit["log"] if r["kind"] == "revision"],
            [[2, 3, 5]],
        )

    def test_revision_bound(self):
        async def provider(role, i, body):
            if i == 6:
                return local_plan(json.loads(body)["brief"])
            if i == 5:
                return Review(
                    findings="Needs correction",
                    issues=[Issue(target=2, correction="Correct text")],
                )
            return Advice(text="Fixture only")

        main.app.state.ai = True
        with patch.object(main.app.state.team, "provider", provider):
            job = self.client.post(ROOT, json={**BRIEF, "mode": "openai"}).json()
            path = ROOT + "/" + job["key"]
            self.client.post(
                path,
                json=dict(
                    plan_hash=job["plan_hash"], team=BRIEF["team"], state="Running"
                ),
            )
            self.client.get(path + "/stream")
            result = self.client.get(path).json()
            self.assertEqual(result["state"], "Blocked")
            self.assertEqual(
                len([e for e in result["log"] if e["kind"] == "revision"]), 3
            )
            self.assertEqual(result["files"], [])
