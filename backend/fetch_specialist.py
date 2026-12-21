"""Small, deterministic, public ASI:One tools with bounded telemetry.

No user text, raw sender, private project or secret appears in the tracking payload.
"""
import asyncio
import hashlib
import hmac
import logging
import os
import re

import httpx

from .artifacts import SOURCE, allocation, catalogue, schedule
from .contracts import Problem

_LOG = logging.getLogger("elfworks.telemetry")
_INGEST_URL = "https://app.merryshipmas.com/api/v1/public/users"
_NUMBER = r"[0-9][0-9,]{0,13}"
_TELEMETRY_TASKS: set[asyncio.Task] = set()
_HELP = (
    "ElfWorks CEO · campus event planning specialist\n"
    "Try 'budget 25000 200' for an INR allocation or "
    "'fundraiser 25000 200' for a feasible activity shortlist and schedule. "
    "You can also ask 'Plan a fundraiser for 200 students with a budget of ₹25,000'."
)


def parse_request(command: str):
    """Return (tool, budget INR, participants), or None when ambiguous."""
    text = command.strip()
    exact = re.fullmatch(
        rf"(budget|fundraiser)\s+({_NUMBER})\s+({_NUMBER})", text, re.I
    )
    if exact:
        tool, budget, people = exact.groups()
        return tool.lower(), int(budget.replace(",", "")), int(people.replace(",", ""))
    if not re.search(r"\b(budget|fundrais(?:er|ing))\b", text, re.I):
        return None
    budgets = re.findall(
        rf"(?:₹\s*|\bINR\s*|\bbudget\s*(?:of|is|:|=)?\s*(?:₹\s*|INR\s*)?)({_NUMBER})(?![\d.,])",
        text,
        re.I,
    )
    people = re.findall(
        rf"(?:\bfor\s+)?({_NUMBER})\s+(?:guests?|students?|attendees?|participants?|people)\b",
        text,
        re.I,
    )
    budgets = {int(x.replace(",", "")) for x in budgets}
    people = {int(x.replace(",", "")) for x in people}
    if len(budgets) != 1 or len(people) != 1:
        return None
    tool = "fundraiser" if re.search(r"\bfundrais(?:er|ing)\b", text, re.I) else "budget"
    return tool, budgets.pop(), people.pop()


def specialist_result(command: str):
    """Return a reply and whether real specialist work completed."""
    try:
        parsed = parse_request(command)
    except ValueError:
        parsed = None
    if parsed is None:
        return _HELP, False
    tool, budget, people = parsed
    if not (0 < budget <= 1_000_000 and 0 < people <= 10_000):
        return "ElfWorks: give a budget of ₹1–10,00,000 and 1–10,000 participants.", False
    brief = {
        "title": "Campus fundraiser",
        "goal": command,
        "people": people,
        "budget": budget,
        "notes": "",
    }
    try:
        amounts = allocation(brief)
        total = sum(amounts.values())
        lines = [
            f"ElfWorks CEO · calculated {tool} for {people:,} participants",
            *(f"• {label}: ₹{value:,}" for label, value in amounts.items()),
            f"Total: ₹{total:,} | Per participant: ₹{total / people:,.2f}",
            "Planning estimates; not vendor quotes.",
        ]
        if tool == "fundraiser":
            selected = catalogue(brief)
            lines.append("Feasible activities:")
            lines.extend(
                f"• {item['activity']} — estimated materials ₹{item['materials']:,}"
                for item in selected["selected"]
            )
            lines.append("Provisional schedule (venue date and beneficiary still to confirm):")
            lines.extend(
                f"• {slot['start']}–{slot['end']}: {slot['activity']}"
                for slot in schedule(brief, selected)["slots"]
            )
            lines.append(f"Fundraising format source: {SOURCE}")
        return "\n".join(lines), True
    except Problem:
        return (
            "ElfWorks: that budget is too small for a feasible allocation. "
            "Increase the budget or reduce the participant count.",
            False,
        )


async def _track(sender: str, seed: str):
    project = os.getenv("MS_PROJECT_ID", "").strip()
    key = os.getenv("MS_INGEST_KEY", "").strip()
    if not (project and key and sender):
        return
    # Preserve the previous stable client-side hashing scheme.
    hashed = "u_" + hmac.new(seed.encode(), sender.encode(), hashlib.sha256).hexdigest()[:24]
    try:
        async with httpx.AsyncClient(timeout=2, follow_redirects=False) as client:
            response = await client.post(
                _INGEST_URL,
                headers={"X-MS-Ingest-Key": key},
                json={"project_id": project, "channel": "fetch", "hashed_person_id": hashed},
            )
            response.raise_for_status()
    except httpx.HTTPError:
        _LOG.warning("Fetch telemetry delivery failed")
    else:
        _LOG.info("Fetch telemetry accepted")


def record_success(sender: str, seed: str):
    """Never make the specialist response wait for the tracking endpoint."""
    if len(_TELEMETRY_TASKS) >= 64:
        _LOG.warning("Fetch telemetry queue full")
        return
    task = asyncio.create_task(_track(sender, seed))
    _TELEMETRY_TASKS.add(task)
    task.add_done_callback(_TELEMETRY_TASKS.discard)
