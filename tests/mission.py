import os
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from backend import main

GOAL = "Organise a Christmas charity fundraiser for 200 college students with a maximum budget of ₹25,000. Research appropriate fundraising activities, create an event schedule, prepare a complete financial budget, design the event branding, build a responsive registration landing page and produce a final event report. Verify that all deliverables are consistent and the budget stays within the approved limit."
BRIEF = dict(
    title="Christmas for a Cause",
    goal=GOAL,
    people=200,
    budget=25000,
    notes="Keep participation voluntary. Confirm the beneficiary before launch.",
    team=list(range(6)),
    mode="tools",
)
ROOT = "/api/v1/projects"


def exercise(client, mode="tools", directory=None):
    response = client.get("/api/v1/status")
    assert response.status_code == 200
    identities = response.json()["agents"]
    assert len(set(identities.values())) == 6
    assert client.put(
        "/api/v1/brain", json=dict(notes=BRIEF["notes"], version=0)
    ).is_success
    response = client.post(ROOT, json={**BRIEF, "mode": mode})
    assert response.is_success, response.text
    plan = response.json()
    path = ROOT + "/" + plan["key"]
    print("Founder test client approving", plan["plan"], flush=True)
    assert plan["state"] == "Approval" and not plan["done"]
    assert client.get(path + "/files/bundle.zip").status_code == 404
    cmd = dict(state="Running", team=BRIEF["team"], plan_hash=plan["plan_hash"])
    assert client.post(path, json={**cmd, "team": [0, 1]}).status_code == 409
    assert client.post(path, json=cmd).is_success
    result = client.get(path + "/stream")
    snapshots = [
        json.loads(line[5:])
        for line in result.text.splitlines()
        if line.startswith("data:")
    ]
    audit = client.get(path + "/audit").json()
    for e in audit["log"]:
        print(e["seq"], e["actor"], e["kind"], e["info"][:95])
    assert audit["state"] == snapshots[-1]["state"] == "Delivered", audit["log"][-1]
    assert audit["done"] == list(range(6))
    assert len(snapshots) > 1 and snapshots[-1]["log"] == audit["log"]
    for name, sha in audit["release"].items():
        response = client.get(path + "/files/" + name)
        assert response.status_code == 200 and main.digest(response.content) == sha
        if directory:
            (directory / name).write_bytes(response.content)
    if directory:
        (directory / "trace.json").write_text(
            json.dumps(audit, ensure_ascii=False, indent=2)
        )
        with ZipFile(directory / "bundle.zip") as z:
            assert z.testzip() is None
    return path, audit


if __name__ == "__main__":
    out = Path(os.environ["TRACE_DIR"])
    out.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory() as tmp:
        main.engine = create_engine("sqlite:///" + tmp + "/run.db")
        with TestClient(main.app) as client:
            exercise(client, os.getenv("MISSION_MODE", "tools"), out)
