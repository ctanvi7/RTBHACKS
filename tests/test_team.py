import asyncio
import unittest
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace

from backend.team import call_model
from backend.artifacts import local_plan, allocation, registration
from backend.contracts import Plan, Advice, Problem, ready
from tests.mission import BRIEF


class Validation(unittest.TestCase):
    def test_graph(self):
        for graph in ([[1], [0]], [[2]]):
            with self.assertRaises(ValueError):
                ready([], graph)
        for role, needs in [
            (0, [0, 1]),
            (1, [0]),
            (1, [9]),
            (2, [0]),
            (5, [0, 1, 2, 3, 4, 4]),
        ]:
            spec = local_plan(BRIEF).model_dump()
            spec["tasks"][role]["needs"] = needs
            with self.assertRaises(ValueError):
                Plan.model_validate(spec)

    def test_budget(self):
        for n in [25000, 25001, 99991]:
            self.assertEqual(sum(allocation({**BRIEF, "budget": n}).values()), n)

    def test_preview_escape(self):
        text = "</p><script>alert(1)</script>"
        raw, _ = registration(
            {**BRIEF, "title": text},
            {
                0: SimpleNamespace(data={"slots": []}),
                3: SimpleNamespace(
                    data=dict(primary="#173e36", accent="#edc27e", tagline=text)
                ),
                4: SimpleNamespace(data={"people": 200}),
            },
            text,
        )
        self.assertNotIn(text.encode(), raw)
        self.assertIn(b"form-action 'none'", raw)


class Provider(unittest.IsolatedAsyncioTestCase):
    async def test_throttle(self):
        exc = Exception("internal details")
        exc.status_code = 429
        exc.response = SimpleNamespace(headers={"retry-after": "3"})
        provider = AsyncMock(side_effect=[exc, Advice(text="Retry worked")])
        with patch("backend.team.asyncio.sleep", new_callable=AsyncMock) as wait:
            await call_model(provider, 1, {}, lambda *a: None)
            wait.assert_awaited_once_with(3)
        exc.response.headers = {"retry-after": "150"}
        with self.assertRaisesRegex(Problem, "rate_limited"):
            await call_model(AsyncMock(side_effect=exc), 1, {}, lambda *a: None)

    async def test_invalid_response(self):
        with self.assertRaisesRegex(Problem, "invalid_model_output"):
            await call_model(
                AsyncMock(return_value={"text": "bad"}), 6, {}, lambda *a: None
            )

    async def test_timeout(self):
        async def hang(*args):
            await asyncio.Event().wait()

        with patch("backend.team.asyncio.sleep", new_callable=AsyncMock) as wait:
            with self.assertRaisesRegex(Problem, "provider_timeout"):
                await call_model(hang, 2, {}, lambda *a: None, timeout=0.005)
            self.assertEqual(wait.await_count, 2)
