"""Founder policies and projections for the six event tools."""

import re
from typing import Literal
from pydantic import Field
from .contracts import Strict, FILES, ROLES, canonical, digest
from .artifacts import catalogue, local_plan


class Knowledge(Strict):
    category: Literal["brand", "objective", "preference", "research"]
    text: str = Field(default="", max_length=400)
    topic: str = Field(default="", max_length=60)
    project: str = Field(default="", max_length=36)


class Decision(Strict):
    plan_hash: str
    choice: Literal["evergreen", "midnight"]


class Edit(Strict):
    plan_hash: str
    budget: int = Field(gt=0, le=10000000)
    people: int = Field(gt=0, le=10000000)
    apply: bool = False


def invalidate(graph, targets):
    stale = set(targets)
    while True:
        expanded = stale | {i for i, d in enumerate(graph) if set(d) & stale}
        if stale == expanded:
            return stale
        stale = expanded


def requirements(plan, team, goal):
    skills = [
        "schedule|programme|agenda",
        "research|activities|ideas",
        "website|page|registration",
        "branding|brand|logo|design",
        "budget|cost|financial",
        "verify|review|quality",
    ]
    gaps = []
    for task in plan.tasks:
        i = task.role
        if i in team:
            continue
        term = re.search(r"\b(" + skills[i] + r")\b", goal, re.I)
        gaps.append(
            dict(
                role=i,
                hire=ROLES[i],
                output=FILES[i],
                reason=task.objective,
                requested=term.group() if term else "",
                blocks=sorted(invalidate([t.needs for t in plan.tasks], [i]) - {i}),
            )
        )
    return gaps


def recall(b, entries):
    tokens = set(re.findall(r"\w+", (b["goal"] + " " + b["title"]).casefold()))
    selected = []
    for kind in ("brand", "objective", "preference", "decision", "research"):
        match = next(
            (
                e
                for e in reversed(entries)
                if e["category"] == kind
                and (
                    not e["topic"]
                    or tokens.intersection(re.findall(r"\w+", e["topic"].casefold()))
                )
            ),
            None,
        )
        if match:
            selected.append(match)
    return selected


def context(brief, spec, role):
    # Stable approved snapshot, even when a later project changes company policy.
    memory = [
        e
        for e in spec.get("knowledge", [])
        if role in (5, 6)
        or e["category"] in ("objective", "preference")
        or (e["category"] in ("brand", "decision") and role in (2, 3))
        or (e["category"] == "research" and role in (0, 1, 4))
    ]
    return {**brief, "knowledge": memory, "palette": spec.get("palette", "")}


def request(plan):
    return dict(
        question="Which identity should Mia use for the campaign and registration page?",
        options={
            "evergreen": "Evergreen · forest green and gold",
            "midnight": "Midnight · navy and mint",
        },
        affected=sorted(invalidate([t.needs for t in plan.tasks], [3])),
    )


def change_set(brief, spec, edit):
    revised = {**brief, "people": edit.people, "budget": edit.budget}
    if revised == brief:
        return revised, []
    evidence = catalogue(context(revised, spec, 1))
    changed = evidence != spec["done"]["1"]["data"]
    if brief["mode"] == "openai":
        # Model advice can use every declared input. Follow all approved edges.
        affected = invalidate(
            [t["needs"] for t in spec["plan"]["tasks"]],
            {1, 4} if changed or edit.people != brief["people"] else {4},
        )
    else:
        # Brand uses title and palette. HTML reads only headcount from finance.
        affected = {4, 5}
        if changed:
            affected.update([0, 1, 2])
        if edit.people != brief["people"]:
            affected.update([0, 2])
    return revised, sorted(affected)


def revise(brief, spec, stale):
    plan = spec["plan"]
    if brief["mode"] == "tools":
        fresh = local_plan(context(brief, spec, 6)).model_dump()
        plan = {
            **plan,
            "summary": fresh["summary"],
            "tasks": [
                {**t, "objective": fresh["tasks"][t["role"]]["objective"]}
                for t in plan["tasks"]
            ],
        }
    else:
        plan = {
            **plan,
            "summary": f"Approved amendment · {brief['people']} guests · ₹{brief['budget']}. Supersedes prior numeric requirements.",
            "tasks": [
                {**t, "objective": "Apply revised constraints to " + FILES[t["role"]]}
                if t["role"] in stale
                else t
                for t in plan["tasks"]
            ],
        }
    return {
        **spec,
        "plan": plan,
        "hash": digest(canonical([spec["hash"], brief, plan])),
        "done": {k: v for k, v in spec["done"].items() if int(k) not in stale},
        "release": {},
        "review": None,
        "corrections": {},
        "revisions": 0,
        "stale": stale,
    }
