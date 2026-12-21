import copy
import json
import unittest
from pathlib import Path
from backend.intelligence import analyze, approval_error
from backend.contracts import REQUIRED


BRIEF = dict(title="Campus fundraiser", goal="Plan a fundraiser", people=200, budget=25000,
             notes="", team=list(range(6)), mode="tools", category="event", review_brand=False, research_topic="")
PLAN = dict(summary="A campus fundraiser plan", tasks=[
    dict(role=i, needs=sorted(edges), objective=f"Complete task {i}") for i, edges in enumerate(REQUIRED)])


def cases():
    yield "ready", BRIEF, PLAN, "ready", "BUDGET_EVIDENCE_LIMIT"
    yield "missing title", {**BRIEF, "title": ""}, PLAN, "blocked", "MISSING_TITLE"
    yield "missing agent", {**BRIEF, "team": [0,1,2,3,5]}, PLAN, "blocked", "MISSING_REQUIRED_AGENTS"
    yield "low budget", {**BRIEF, "budget": 5000}, PLAN, "review", "LOW_BUDGET"
    yield "invalid budget", {**BRIEF, "budget": 0}, PLAN, "blocked", "INVALID_BUDGET"
    yield "boolean budget", {**BRIEF, "budget": True}, PLAN, "blocked", "INVALID_BUDGET"
    yield "contradiction", {**BRIEF, "goal": "Minimum budget ₹30,000; maximum budget ₹25,000."}, PLAN, "blocked", "CONTRADICTORY_BUDGET_BOUNDS"
    # Shelled Omni parser regression cases, including conservative non-blocking.
    for label, goal, status in [
        ("terminal minimum", "Plan the event. Minimum budget: ₹30,000.", "blocked"),
        ("explicit terminal maximum", "Minimum budget INR 20000; maximum budget INR 15000.", "blocked"),
        ("Indian grouping", "Budget at least INR 1,00,000.", "blocked"),
        ("negated bound", "Do not impose a minimum budget INR 30000.", "ready"),
        ("hypothetical bound", "Hypothetical minimum budget INR 30000.", "ready"),
        ("decimal bound", "Minimum budget INR 30000.50.", "ready"),
        ("malformed grouping", "Minimum budget INR 30,00,0.", "ready"),
        ("trailing commentary", "Minimum budget INR 30000 if sponsor funding arrives.", "ready"),
        ("currency unspecified", "Minimum budget 30000.", "ready"),
    ]:
        yield label, {**BRIEF, "goal": goal}, PLAN, status, "CONTRADICTORY_BUDGET_BOUNDS" if status == "blocked" else "BUDGET_EVIDENCE_LIMIT"
    yield "large event", {**BRIEF, "people": 1000, "budget": 100000}, PLAN, "review", "LARGE_EVENT_COORDINATION"
    yield "checkpoint", {**BRIEF, "review_brand": True}, PLAN, "ready", "FOUNDER_CHECKPOINT"
    for label, role, deps, code in [
        ("missing input",2,[1,3,4],"MISSING_REQUIRED_DEPENDENCY"),
        ("unknown dep",2,[0,1,3,9],"UNKNOWN_DEPENDENCY"),
        ("self edge",1,[1],"INVALID_DEPENDENCY_EDGE"),
        ("cycle",1,[0],"CYCLIC_DEPENDENCIES"),
        ("duplicate edge",0,[1,1],"INVALID_DEPENDENCY_EDGE"),
    ]:
        plan = copy.deepcopy(PLAN)
        plan["tasks"][role]["needs"] = deps
        yield label, BRIEF, plan, "blocked", code


class IntelligenceTest(unittest.TestCase):
    def test_cases(self):
        for name, brief, plan, status, code in cases():
            with self.subTest(name=name):
                r = analyze(brief, plan)
                self.assertEqual(r["status"], status)
                self.assertIn(code, [f["code"] for f in r["findings"]])
                self.assertTrue(r["checked_at"])
                for f in r["findings"]:
                    self.assertTrue({"code","category","severity","title","explanation","evidence","correction","affected_agents","affected_tasks"} <= f.keys())

    def test_digest_and_approval(self):
        a = analyze({**BRIEF,"budget":5000}, PLAN)
        b = analyze({**BRIEF,"budget":6000}, PLAN)
        self.assertNotEqual(a["input_digest"], b["input_digest"])
        self.assertNotEqual(a["report_digest"], b["report_digest"])
        self.assertEqual(a["report_digest"], analyze({**BRIEF,"budget":5000}, PLAN)["report_digest"])
        self.assertIsNotNone(approval_error(a,a,None))
        self.assertIsNotNone(approval_error(b,b,a["report_digest"]))
        self.assertIsNone(approval_error(a,a,a["report_digest"]))
        self.assertIsNotNone(approval_error(a,b,a["report_digest"]))
        blocked = analyze({**BRIEF,"budget":0}, PLAN)
        self.assertIsNotNone(approval_error(blocked,blocked,blocked["report_digest"]))
        self.assertIsNone(approval_error(None,b,None))

    def test_shared_fixtures(self):
        for f in json.loads((Path(__file__).parent / "preflight-fixtures.json").read_text()):
            with self.subTest(name=f["name"]):
                result = analyze(f["brief"], f["plan"])
                result.pop("checked_at")
                self.assertEqual(result, f["expected"])


if __name__ == "__main__":
    unittest.main()
