import json
import os
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from backend import main
from backend.team import Team, Output


class Workflow(unittest.TestCase):
    def test_invalid_graph(self):
        for graph in ([[1],[0]], [[2]]):
            with self.assertRaises(ValueError):
                main.ready([], graph)

    def test_fundraiser(self):
        visits = []
        async def provider(role, task, payload):
            visits.append(task)
            if task == 2:
                self.assertEqual(set(json.loads(payload)["inputs"]), {"1","3","4"})
            return Output(text=role+" output",approved=task != 5 or visits.count(5)>1)

        with TemporaryDirectory() as tmp, patch.object(main,"engine",create_engine("sqlite:///"+tmp+"/demo.db")), patch.dict(os.environ, OPENAI_API_KEY=""):
            with TestClient(main.app) as client:
                async def setup():
                    main.app.state.team=Team(provider)
                client.portal.call(setup)
                root="/api/v1/projects"
                client.get("/api/v1/status")
                data=dict(title="Christmas",goal="Plan fundraiser",people=200,budget=25000,notes="")
                self.assertEqual(client.post(root,json={**data,"budget":-1}).status_code,422)
                path=root+"/"+client.post(root,json=data).json()["key"]
                self.assertEqual(visits,[6])
                self.assertEqual(client.post(path,json={"state":"Paused"}).status_code,409)
                client.post(path,json={"state":"Running"})
                response=client.get(path+"/stream")
                job=json.loads(response.text.strip().split("data: ")[-1])
                self.assertEqual(job["state"],"Delivered")
                self.assertEqual(visits.count(5),2)
                self.assertEqual(len([e for e in job["log"] if e["id"]>=0]),6)
                client.cookies.clear()
                client.get("/api/v1/status")
                self.assertEqual(client.get(path+"/stream").status_code,404)
