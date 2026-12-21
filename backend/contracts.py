"""Shared typed contracts. A role's numeric ID is its stable UI slot."""

import json
from datetime import UTC, datetime
from hashlib import sha256
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

ROLES = ["Olivia", "Ivy", "Max", "Mia", "Finn", "Nova"]
TOOLS = [
    "build_schedule",
    "rank_fundraisers",
    "render_registration",
    "draw_brand",
    "allocate_budget",
    "inspect_artifacts",
    "plan_event",
]
# The model can add constraints, but cannot bypass tool input requirements.
REQUIRED = [{1}, set(), {0, 1, 3, 4}, set(), {1}, {0, 1, 2, 3, 4}]
FILES = [
    "schedule.json",
    "research.json",
    "index.html",
    "brand.svg",
    "budget.xlsx",
    "qa.json",
]
Mode = Literal["tools", "openai"]


def utc():
    return datetime.now(UTC).isoformat()


def digest(data: bytes):
    return sha256(data).hexdigest()


def canonical(data):
    return json.dumps(
        data, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)


class Brief(Strict):
    title: str = Field(min_length=1, max_length=75)
    goal: str = Field(min_length=1, max_length=3000)
    people: int = Field(gt=0, le=10000000)
    budget: int = Field(gt=0, le=10000000)
    notes: str = Field(max_length=1000)
    team: list[int] = Field(max_length=13)
    mode: Mode
    category: Literal["event", "website", "launch"] = "event"
    research_topic: str = Field(default="", max_length=100)
    review_brand: bool = False

    @model_validator(mode="after")
    def safe(self):
        import re
        words = re.findall(r"[^\W\d_]+", self.goal.lower())
        if len(self.goal.strip()) < 12 or len(set(words)) < 3:
            raise ValueError("Enter a meaningful brief with at least three distinct words")
        if self.category == "event":
            values = [self.budget * n // 100 for n in (20, 32, 16, 12, 8)]
            values.append(self.budget - sum(values))
            if min(values) <= 0 or values[1] < self.people:
                raise ValueError("Budget is too small for the event allocation and guest count")
        if any(
            ord(c) < 32 and c not in "\n\r\t"
            for c in self.title + self.goal + self.notes
        ):
            raise ValueError("Invalid characters")
        if len(set(self.team)) != len(self.team) or not set(self.team) <= set(
            range(13)
        ):
            raise ValueError("Unknown or duplicate employee")
        return self


def ready(done, graph):
    ids = set(range(len(graph)))
    if not set(done) <= ids or any(not set(edges) <= ids for edges in graph):
        raise ValueError("Missing dependency")
    remaining = ids - set(done)
    batch = sorted(i for i in remaining if set(graph[i]) <= set(done))
    if remaining and not batch:
        raise ValueError("Cycle in plan")
    return batch


class Task(Strict):
    role: int
    objective: str = Field(min_length=5, max_length=400)
    needs: list[int]


class Plan(Strict):
    summary: str = Field(min_length=5, max_length=1400)
    tasks: list[Task]

    @model_validator(mode="after")
    def validate_graph(self):
        if sorted(t.role for t in self.tasks) != list(range(6)):
            raise ValueError("One assignment per required skill")
        self.tasks.sort(key=lambda t: t.role)
        for t in self.tasks:
            if not REQUIRED[t.role] <= set(t.needs) or len(set(t.needs)) != len(
                t.needs
            ):
                raise ValueError("Missing required input or duplicate edge")
        self.order()
        return self

    def order(self):
        ordered = []
        graph = [t.needs for t in self.tasks]
        while batch := ready(ordered, graph):
            ordered.extend(batch)
        return ordered


class Advice(Strict):
    text: str = Field(min_length=3, max_length=1700)


class Issue(Strict):
    target: int = Field(ge=0, le=4)
    correction: str = Field(min_length=5, max_length=600)


class Review(Strict):
    findings: str = Field(min_length=3, max_length=1600)
    issues: list[Issue] = Field(max_length=5)


class Artifact(Strict):
    name: str
    sha: str
    summary: str
    data: dict


class Packet(Strict):
    message_id: str = Field(default_factory=lambda: uuid4().hex)
    project: str
    task: int = Field(ge=0, le=6)
    sender: str
    recipient: str
    kind: Literal[
        "plan",
        "assign",
        "revise",
        "review",
        "ack",
        "artifact",
        "decision",
        "failure",
        "planned",
    ]
    at: str = Field(default_factory=utc)
    correlation: str
    payload: dict


class Problem(Exception):
    def __init__(self, code, delay=None):
        self.code = code
        self.delay = delay
        super().__init__(code)
