import asyncio
import unittest
from backend.team import Output, Team


async def echo(role, task, payload):
    return Output(text=role + payload, approved=True)


class Messaging(unittest.IsolatedAsyncioTestCase):
    async def test_local_handoff(self):
        team = Team(echo)
        a, b = await asyncio.gather(team.ask(3, "market"), team.ask(4, "budget"))
        self.assertIn("Mia", a.text)
        self.assertIn("Finn", b.text)
        self.assertFalse(team.pending)
