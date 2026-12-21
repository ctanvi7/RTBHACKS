"""Conservative, deterministic pre-execution checks; not artifact QA."""
import json
import math
import re
from datetime import UTC, datetime
from hashlib import sha256

from .contracts import REQUIRED, ROLES

MAX = 10_000_000
# Shelled Omni generated the whole-clause extraction; require explicit INR
# currency and preserve existing unambiguous minimum/maximum wording.
AMOUNT = r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})"
BOUND_RE = re.compile(
    rf"^\s*(?:(?:minimum\s+budget(?:\s+of)?|budget(?:\s+of)?\s+(?:at\s+least|no\s+less\s+than)|budget\s+minimum)"
    rf"\s*:?\s*(?:INR|₹)\s*(?P<lower_amount>{AMOUNT})|"
    rf"(?:maximum\s+budget(?:\s+of)?|budget(?:\s+of)?\s+(?:at\s+most|no\s+more\s+than)|budget\s+maximum)"
    rf"\s*:?\s*(?:INR|₹)\s*(?P<upper_amount>{AMOUNT}))\s*\.?\s*$",
    re.IGNORECASE,
)


def _parse_amount(value: str) -> int | None:
    digits = value.replace(",", "").lstrip("0") or "0"
    if len(digits) > 8:
        return None
    amount = int(digits)
    return amount if amount <= MAX else None


def explicit_budget_bounds(goal: str) -> tuple[list[int], list[int]]:
    """Extract only complete explicit INR budget clauses, not prose fragments."""
    lowers, uppers = [], []
    clauses = re.split(r"\n|;|(?<=\.)\s+", goal)
    for clause in clauses:
        match = BOUND_RE.fullmatch(clause)
        if not match:
            continue
        for name, target in (("lower_amount", lowers), ("upper_amount", uppers)):
            if match.group(name) is not None:
                amount = _parse_amount(match.group(name))
                if amount is not None:
                    target.append(amount)
    return lowers, uppers


def safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return {"$nonfinite": "NaN" if math.isnan(value) else "Infinity" if value > 0 else "-Infinity"}
    if isinstance(value, dict):
        return {k: safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [safe(v) for v in value]
    return value


def digest(value):
    return sha256(json.dumps(safe(value), ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def positive(value):
    return type(value) is int and 0 < value <= MAX


def text(value):
    return isinstance(value, str) and bool(value.strip())


def ids(values):
    return sorted({v for v in values if type(v) is int})


def analyze(brief: dict, plan: dict) -> dict:
    findings = []

    def add(code, category, severity, title, explanation, evidence, correction, agents=(), tasks=()):
        findings.append(dict(code=code, category=category, severity=severity, title=title,
            explanation=explanation, evidence=evidence, correction=correction,
            affected_agents=ids(agents), affected_tasks=ids(tasks)))

    for field in ("title", "goal"):
        if not text(brief.get(field)):
            add("MISSING_" + field.upper(), "mission", "blocking", "Missing mission " + field,
                "The mission cannot be planned without this field.", [field + " is empty or missing."],
                "Enter a mission " + field + ".", [0])
    people, budget = brief.get("people"), brief.get("budget")
    event = brief.get("category", "event") == "event"
    if not positive(people):
        add("INVALID_PEOPLE", "mission", "blocking", "Invalid attendance",
            "Attendance must be a positive integer within the supported range.",
            ["people must be an integer from 1 to 10000000."], "Enter a valid attendance count.", [0, 4])
    if not positive(budget):
        add("INVALID_BUDGET", "budget", "blocking", "Invalid budget",
            "Budget must be a positive integer in INR within the supported range.",
            ["budget must be an integer from 1 to 10000000."], "Enter a valid positive INR budget.", [4], [4])
    elif (event and positive(people) and budget < 50 * people) or (not event and budget < 1000):
        add("LOW_BUDGET", "budget", "warning", "Review the budget",
            "This is a review heuristic, not a supplier quote or a claim of financial infeasibility.",
            [f"Budget: INR {budget}."] + ([f"Attendance: {people}.", "Review threshold: INR 50 per person."]
                if event else ["Review threshold: INR 1000 total."]),
            "Confirm cost estimates, reduce scope, or acknowledge this uncertainty.", [4], [4])

    goal = brief.get("goal") if isinstance(brief.get("goal"), str) else ""
    lower, upper = explicit_budget_bounds(goal)
    caps = upper + ([budget] if positive(budget) else [])
    if lower and caps and max(lower) > min(caps):
        add("CONTRADICTORY_BUDGET_BOUNDS", "contradiction", "blocking", "Contradictory budget limits",
            "The explicitly stated minimum exceeds an explicit or structured budget cap.",
            [f"Required minimum: INR {max(lower)}.", f"Applicable maximum: INR {min(caps)}."],
            "Make the minimum and maximum consistent, then replan.", [0, 4], [4])

    team = brief.get("team")
    roster = ids(team) if isinstance(team, list) else []
    missing = sorted(set(range(6)) - set(roster))
    if missing:
        add("MISSING_REQUIRED_AGENTS", "readiness", "blocking", "Required specialists missing",
            "The existing scheduler requires all six core roles before execution.",
            ["Missing: " + ", ".join(ROLES[i] for i in missing) + "."],
            "Hire the missing specialists and review a fresh plan.", missing, missing)
    if not isinstance(team, list) or any(type(i) is not int or not 0 <= i < 13 for i in team) or len(roster) != len(team):
        add("INVALID_ROSTER", "readiness", "blocking", "Invalid team roster",
            "The roster contains duplicate or unknown employee IDs.",
            ["Employee IDs must be unique integers from 0 through 12."],
            "Correct the roster and review a fresh plan.", roster)

    if not text(plan.get("summary")):
        add("MISSING_PLAN_SUMMARY", "mission", "blocking", "Missing plan summary",
            "A founder must be able to review the proposed work.",
            ["plan.summary is empty or missing."], "Generate a new plan.", [0])

    by_role, duplicates, invalid = {}, [], False
    tasks = plan.get("tasks")
    if isinstance(tasks, list):
        for task in tasks:
            if not isinstance(task, dict) or type(task.get("role")) is not int or not 0 <= task["role"] < 6:
                invalid = True
                continue
            role = task["role"]
            if role in by_role:
                duplicates.append(role)
            else:
                by_role[role] = task
    else:
        invalid = True
    absent = sorted(set(range(6)) - set(by_role))
    if invalid or duplicates or absent:
        add("INVALID_TASK_ROLES", "dependencies", "blocking", "Invalid task assignments",
            "The plan must contain exactly one task for each core role.",
            ["Missing roles: " + ",".join(map(str, absent)), "Duplicate roles: " + ",".join(map(str, ids(duplicates))),
             "Malformed or unknown roles: " + ("yes" if invalid else "no")],
            "Generate one valid assignment for each required role.", absent + duplicates, absent + duplicates)

    graph = {}
    for role in sorted(by_role):
        task = by_role[role]
        needs = task.get("needs")
        if not text(task.get("objective")):
            add("MISSING_TASK_OBJECTIVE", "mission", "blocking", "Missing task objective",
                "The assigned specialist has no defined objective.", [f"Task {role} has an empty objective."],
                "Specify the task objective.", [role], [role])
        if not isinstance(needs, list) or any(type(i) is not int or i not in by_role for i in needs):
            add("UNKNOWN_DEPENDENCY", "dependencies", "blocking", "Unknown task dependency",
                "A dependency is missing from the task list or has an invalid ID.",
                [f"Task {role} must reference existing numeric task IDs."], "Replace invalid references with existing task IDs.", [role], [role])
            continue
        graph[role] = set(needs)
        if len(graph[role]) != len(needs) or role in graph[role]:
            add("INVALID_DEPENDENCY_EDGE", "dependencies", "blocking", "Duplicate or self dependency",
                "A task cannot depend on itself or contain duplicate edges.", [f"Task {role} dependency IDs: " + ",".join(map(str, needs))],
                "Remove duplicated or self-referencing edges.", [role], [role])
        required = sorted(REQUIRED[role] - graph[role])
        if required:
            add("MISSING_REQUIRED_DEPENDENCY", "dependencies", "blocking", "Missing required handoff",
                "The existing execution tool requires these task outputs.", [f"Task {role} is missing dependencies " + ",".join(map(str, required))],
                "Include the required task outputs before this task.", [role] + required, [role] + required)
    if len(graph) == len(by_role) and graph:
        done = set()
        while ready := {i for i, needs in graph.items() if i not in done and needs <= done}:
            done.update(ready)
        pending = sorted(set(graph) - done)
        if pending:
            add("CYCLIC_DEPENDENCIES", "dependencies", "blocking", "Dependency graph cannot complete",
                "The remaining task dependency graph contains a cycle.", ["Unreachable task IDs: " + ",".join(map(str, pending))],
                "Remove cyclic dependencies and regenerate the plan.", pending, pending)
    if event and positive(people) and people >= 1000:
        add("LARGE_EVENT_COORDINATION", "operations", "warning", "Large event coordination",
            "The specified attendance is at least 1,000; capacity and staffing need confirmation.",
            [f"Attendance: {people}."], "Confirm venue capacity, staffing, and contingency arrangements.", [0], [0])
    if brief.get("review_brand") is True:
        add("FOUNDER_CHECKPOINT", "operations", "info", "Founder decision checkpoint",
            "The mission requests a brand checkpoint, so some work may wait for the founder.",
            ["review_brand is true."], "Respond to the existing Founder Inbox decision when requested.", [3], [3])
    if positive(budget):
        add("BUDGET_EVIDENCE_LIMIT", "budget", "info", "Cost evidence not verified",
            "The preflight checks supplied budget and constraints; it does not verify supplier pricing.",
            [f"Budget: INR {budget}."], "Validate real-world prices before spending.", [4], [4])
    counts = {s: sum(f["severity"] == s for f in findings) for s in ("blocking", "warning", "info")}
    status = "blocked" if counts["blocking"] else "review" if counts["warning"] else "ready"
    summary = f"{counts['blocking']} blocking, {counts['warning']} warning, {counts['info']} informational."
    input_digest = digest({"brief": brief, "plan": plan})
    body = dict(input_digest=input_digest, status=status, summary=summary, findings=findings)
    return dict(**body, checked_at=datetime.now(UTC).isoformat(), report_digest=digest(body))


def approval_error(report, current, acknowledgement):
    """Return a rejection reason, or None. Absent reports are legacy projects."""
    if report is None:
        return None
    if report.get("status") == "blocked":
        return "Mission preflight blocked. Correct the findings and review a fresh plan."
    if current["report_digest"] != report.get("report_digest"):
        return "Stale mission preflight report. Review a fresh plan."
    if report.get("status") == "review" and acknowledgement != report["report_digest"]:
        return "Explicit acknowledgement of current preflight warnings is required."
    if report.get("status") not in ("ready", "review"):
        return "Invalid mission preflight report. Review a fresh plan."
    return None
