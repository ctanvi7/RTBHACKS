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

    def finish(self, path):
        self.client.get(path + "/stream")
        return self.client.get(path + "/audit").json()

    def test_inbox_and_memory(self):
        c = self.client
        url = "/api/v1/knowledge"
        for category, topic, text in [
            ("brand", "", "Tagline: Together for good"),
            ("objective", "college", "Support student clubs"),
            ("preference", "marathon", "budget first"),
        ]:
            self.assertEqual(
                c.post(
                    url, json=dict(category=category, text=text, topic=topic)
                ).status_code,
                200,
            )
        j = c.post(ROOT, json={**BRIEF, "review_brand": True}).json()
        path = ROOT + "/" + j["key"]
        self.assertEqual(
            [e["category"] for e in j["knowledge"]], ["brand", "objective"]
        )
        cmd = dict(plan_hash=j["plan_hash"], team=BRIEF["team"], state="Running")
        c.post(path, json=cmd)
        first = self.finish(path)
        self.assertEqual(first["state"], "Waiting")
        self.assertEqual(first["done"], [0, 1, 4])
        self.assertEqual(first["decision"]["affected"], [2, 3, 5])
        self.assertEqual(
            c.post(url, json=dict(category="research", project=j["key"])).status_code,
            409,
        )
        action = dict(plan_hash=j["plan_hash"], choice="midnight")
        self.assertEqual(
            c.post(path + "/decision", json={**action, "plan_hash": "bad"}).status_code,
            409,
        )
        self.assertEqual(c.post(path + "/decision", json=action).status_code, 200)
        self.assertEqual(c.post(path + "/decision", json=action).status_code, 409)
        result = self.finish(path)
        self.assertEqual(result["state"], "Delivered")
        self.assertEqual(len(result["messages"]), 21)
        for file in ("brand.svg", "index.html"):
            body = c.get(path + "/files/" + file).text
            self.assertIn("#183958", body)
            self.assertIn("Together for good", body)
        self.assertEqual(
            c.post(
                url, json=dict(category="research", project=j["key"], topic="charity")
            ).status_code,
            200,
        )
        path, cmd = self.plan()
        c.post(path, json=cmd)
        second = self.finish(path)
        messages = {
            m["task"]: m["payload"]["brief"]["knowledge"]
            for m in second["messages"]
            if m["kind"] == "assign"
        }
        self.assertIn("research", [e["category"] for e in messages[1]])
        self.assertNotIn("research", [e["category"] for e in messages[3]])
        self.assertIn("decision", [e["category"] for e in messages[2]])
        self.assertIn("#183958", c.get(path + "/files/index.html").text)
        c.cookies.clear()
        c.get("/api/v1/status")
        self.assertEqual(c.get(url).json(), [])

    def test_hiring(self):
        c = self.client
        j = c.post(ROOT, json={**BRIEF, "team": [0, 1, 2, 3, 5, 6]}).json()
        self.assertEqual(j["missing"], [4])
        gap = j["gaps"][0]
        self.assertEqual(
            (gap["hire"], gap["output"], gap["blocks"]), ("Finn", "budget.xlsx", [2, 5])
        )
        self.assertTrue(gap["requested"])
        path = ROOT + "/" + j["key"]
        cmd = dict(plan_hash=j["plan_hash"], state="Running", team=[0, 1, 2, 3, 5, 6])
        self.assertEqual(c.post(path, json=cmd).status_code, 409)
        cmd["team"].append(4)
        self.assertEqual(c.post(path, json=cmd).status_code, 409)
        updated = c.post(ROOT, json={**BRIEF, "team": cmd["team"]}).json()
        self.assertEqual(updated["intelligence"]["status"], "ready")
        path = ROOT + "/" + updated["key"]
        cmd["plan_hash"] = updated["plan_hash"]
        self.assertTrue(c.post(path, json=cmd).is_success)
        self.assertEqual(self.finish(path)["state"], "Delivered")

    def test_living_and_replay(self):
        c = self.client
        path, cmd = self.plan()
        c.post(path, json=cmd)
        original = self.finish(path)
        url = path + "/changes"
        args = dict(plan_hash=cmd["plan_hash"], people=200, budget=25500)
        self.assertEqual(c.post(url, json=args).json()["stale"], [4, 5])
        self.assertEqual(c.get(path).json()["state"], "Delivered")
        self.assertEqual(
            c.post(url, json={**args, "budget": 2, "apply": True}).status_code, 422
        )
        self.assertEqual(
            c.post(url, json={**args, "apply": True}).json()["done"], [0, 1, 2, 3]
        )
        new = self.finish(path)
        self.assertEqual(new["state"], "Delivered")
        self.assertEqual(len(new["messages"]) - len(original["messages"]), 6)
        self.assertEqual(new["log"][: len(original["log"])], original["log"])
        self.assertEqual(c.post(url, json={**args, "apply": True}).status_code, 409)
        old = c.get(path + "/files/bundle.zip?version=1")
        self.assertEqual(main.digest(old.content), original["release"]["bundle.zip"])
        self.assertEqual(c.get(path + "/files/bundle.zip?version=0").status_code, 404)
        for name in ("brand.svg", "research.json", "schedule.json", "index.html"):
            self.assertEqual(new["release"][name], original["release"][name])
        self.assertNotEqual(
            new["release"]["budget.xlsx"], original["release"]["budget.xlsx"]
        )
        with patch.object(
            main.app.state.team, "ask", side_effect=AssertionError
        ) as ask:
            self.assertEqual(self.finish(path), new)
            ask.assert_not_called()
        args.update(people=300, plan_hash=new["plan_hash"], apply=True)
        self.assertEqual(c.post(url, json=args).json()["done"], [3])
        last = self.finish(path)
        self.assertEqual(len(last["versions"]), 3)
        self.assertIn("300 places", c.get(path + "/files/index.html").text)

    def test_deterministic_correction(self):
        from backend import team

        real = team.tool
        faulty = True

        def defect(role, *a):
            nonlocal faulty
            artifact, raw = real(role, *a)
            if role == 3 and faulty:
                faulty = False
                raw = raw.replace(b"Christmas for a Cause", b"Wrong title")
                artifact.sha = main.digest(raw)
            return artifact, raw

        with patch.object(team, "tool", defect):
            path, cmd = self.plan()
            self.client.post(path, json=cmd)
            j = self.finish(path)
        self.assertEqual(j["state"], "Delivered")
        self.assertEqual(
            j["reviews"][0]["issues"],
            [dict(target=3, correction="Correct brand title")],
        )
        self.assertFalse(j["reviews"][1]["issues"])
        self.assertEqual(
            [e["invalidated"] for e in j["log"] if e["kind"] == "revision"], [[2, 3, 5]]
        )
