"""Isolated real SQLite API checks for the initial mission approval gate."""
import os
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from backend import main
from tests.mission import BRIEF, ROOT


class PreflightAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.engine = create_engine("sqlite:///" + cls.tmp.name + "/preflight.db")
        cls.engine_patch = patch.object(main, "engine", cls.engine)
        cls.engine_patch.start()
        cls.env = patch.dict(os.environ, OPENAI_API_KEY="", GEMINI_API_KEY="")
        cls.env.start()
        cls.client = TestClient(main.app).__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.env.stop()
        cls.engine_patch.stop()
        cls.engine.dispose()
        cls.tmp.cleanup()

    def setUp(self):
        self.client.cookies.clear()
        self.client.get("/api/v1/status")
        main.app.state.ai = False

    def plan(self, **overrides):
        response = self.client.post(ROOT, json={**BRIEF, **overrides})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def approve(self, job, **overrides):
        command = dict(state="Running", plan_hash=job["plan_hash"], team=BRIEF["team"])
        return self.client.post(ROOT + "/" + job["key"], json={**command, **overrides})

    def test_report_persisted(self):
        job = self.plan()
        report = job["intelligence"]
        self.assertEqual(report["status"], "ready")
        self.assertEqual(len(report["report_digest"]), 64)
        with Session(main.engine) as db:
            self.assertEqual(db.get(main.Project, job["key"]).brief["run"]["intelligence"], report)
        self.assertEqual(self.client.get(ROOT + "/" + job["key"]).json()["intelligence"], report)
        self.assertEqual(self.client.get(ROOT + "/" + job["key"] + "/audit").json()["intelligence"], report)

    def test_blocked_rejects_even_complete_roster(self):
        job = self.plan(team=[0, 1, 2, 3, 5])
        self.assertEqual(job["intelligence"]["status"], "blocked")
        with patch.object(main, "launch") as launch:
            self.assertEqual(self.approve(job).status_code, 409)
            self.assertEqual(self.approve(job, intelligence_ack=job["intelligence"]["report_digest"]).status_code, 409)
            self.assertEqual(self.approve(job, team=[0,1,2,3,5]).status_code, 409)
            launch.assert_not_called()
        self.assertEqual(self.client.get(ROOT + "/" + job["key"]).json()["state"], "Approval")
        contradiction = self.plan(goal="Minimum budget ₹30,000; maximum budget ₹25,000.")
        self.assertEqual(contradiction["intelligence"]["status"], "blocked")
        with patch.object(main, "launch") as launch:
            self.assertEqual(self.approve(contradiction).status_code, 409)
            launch.assert_not_called()

    def test_warning_and_stale_acknowledgement(self):
        job = self.plan(budget=5000, goal="Organise a student fundraiser for 200 guests.")
        report = job["intelligence"]
        self.assertEqual(report["status"], "review", report)
        refreshed = self.plan(budget=6000, goal="Organise a student fundraiser for 200 guests.")
        self.assertEqual(refreshed["intelligence"]["status"], "review")
        self.assertNotEqual(report["report_digest"], refreshed["intelligence"]["report_digest"])
        with patch.object(main, "launch") as launch:
            self.assertEqual(self.approve(refreshed).status_code, 409)
            self.assertEqual(self.approve(refreshed, intelligence_ack=report["report_digest"]).status_code, 409)
            self.assertEqual(self.approve(refreshed, intelligence_ack=refreshed["intelligence"]["report_digest"], plan_hash=job["plan_hash"]).status_code, 409)
            launch.assert_not_called()
            self.assertEqual(self.approve(refreshed, intelligence_ack=refreshed["intelligence"]["report_digest"]).status_code, 200)
            launch.assert_called_once()
        with Session(main.engine) as db:
            persisted = db.get(main.Project, refreshed["key"])
            self.assertEqual(persisted.brief["run"]["intelligence_ack"], refreshed["intelligence"]["report_digest"])
            self.assertEqual(persisted.state, "Running")

    def test_plan_hash_still_required_and_legacy_compatible(self):
        job = self.plan()
        with patch.object(main, "launch") as launch:
            self.assertEqual(self.approve(job, plan_hash="stale").status_code, 409)
            launch.assert_not_called()
        with Session(main.engine) as db:
            row = db.get(main.Project, job["key"])
            run = {k:v for k,v in row.brief["run"].items() if k != "intelligence"}
            row.brief = {**row.brief, "run": run}
            db.commit()
        with patch.object(main, "launch") as launch:
            self.assertEqual(self.approve(job).status_code, 200)
            launch.assert_called_once()

    def test_invalid_budget_schema(self):
        self.assertEqual(self.client.post(ROOT, json={**BRIEF, "budget": 0}).status_code, 422)

    def test_normal_execution(self):
        job = self.plan()
        self.assertEqual(job["intelligence"]["status"], "ready")
        self.assertEqual(self.approve(job).status_code, 200)
        self.client.get(ROOT + "/" + job["key"] + "/stream")
        audit = self.client.get(ROOT + "/" + job["key"] + "/audit").json()
        self.assertEqual(audit["state"], "Delivered")
        self.assertEqual(audit["done"], list(range(6)))
        self.assertIn("bundle.zip", audit["files"])
