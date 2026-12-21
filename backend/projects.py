"""Website and launch work products share the existing role scheduler."""

from html import escape
import re
from urllib.parse import quote
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import httpx
from .contracts import Artifact, canonical, digest, Plan, Task, REQUIRED, Problem

CAPABILITIES = {
    "website": [
        "Define acceptance criteria",
        "Research implementation references",
        "Build a static project page",
        "Write interface copy",
        "Estimate delivery resources",
        "Validate the website",
    ],
    "launch": [
        "Set launch milestones",
        "Research the market topic",
        "Build a launch landing page",
        "Write positioning and campaign copy",
        "Allocate launch resources",
        "Review launch collateral",
    ],
}
NAMES = [
    "plan.json",
    "sources.json",
    "index.html",
    "copy.json",
    "allocation.json",
    "qa.json",
]


def plan(b):
    return Plan(
        summary=b["goal"],
        tasks=[
            Task(
                role=i,
                objective=f"{skill} for {b['title']}"[:400],
                needs=sorted(REQUIRED[i]),
            )
            for i, skill in enumerate(CAPABILITIES[b["category"]])
        ],
    )


async def research(title):
    # Full-text search handles descriptive briefs better than title autocomplete.
    words = re.findall(r"[\w-]+", title)
    queries = list(dict.fromkeys([title, " ".join(words[-3:]), " ".join(words[-2:])]))
    async with httpx.AsyncClient(
        timeout=8, headers={"User-Agent": "ElfWorks/1.0 (https://elfworks.onrender.com) research tool"}
    ) as client:
        had_response = False
        for query in queries:
            if not query.strip():
                continue
            try:
                response = await client.get(
                    "https://en.wikipedia.org/w/api.php",
                    params=dict(action="query", list="search", srsearch=query,
                                srlimit=3, format="json", srnamespace=0),
                )
                response.raise_for_status()
                hits = response.json().get("query", {}).get("search", [])
                had_response = True
                sources = [
                    dict(title=hit["title"],
                         url="https://en.wikipedia.org/wiki/" + quote(hit["title"].replace(" ", "_"), safe=""),
                         query=query)
                    for hit in hits if isinstance(hit.get("title"), str)
                ]
                if sources:
                    return sources
            except (httpx.HTTPError, ValueError):
                continue
        raise Problem("research_no_results" if had_response else "research_unavailable")


async def execute(role, payload, inputs, read, advice, review):
    b = payload["brief"]
    goal = b["goal"]
    title = b["title"]
    summary = advice or payload["assignment"]["objective"]
    data = dict(goal=goal, guidance=summary)
    if role == 1:
        data["sources"] = await research(b.get("research_topic") or title)
    if role == 0:
        data["acceptance"] = [
            goal,
            "Public page opens with the approved title",
            "Source references included",
        ]
    if role == 4:
        weights = [50, 30] if b["category"] == "website" else [40, 35]
        a, c = [b["budget"] * w // 100 for w in weights]
        data["allocation"] = dict(
            production=a, distribution=c, reserve=b["budget"] - a - c
        )
    if role == 3:
        data["headline"] = advice or title
    if role == 2:
        links = "".join(
            f'<li><a href="{escape(s["url"], quote=True)}">{escape(s["title"])}</a></li>'
            for s in inputs[1].data["sources"]
        )
        raw = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title><style>body{{background:#112c31;color:#fff5da;max-width:55rem;margin:12vh auto;padding:2rem;font:1.2rem/1.6 system-ui}}a{{color:#efcc87}}</style><h1>{escape(title)}</h1><h2>{escape(inputs[3].data["headline"])}</h2><p>{escape(advice or goal)}</p><h3>References</h3><ul>{links}</ul></html>""".encode()
    elif role == 5:
        checks = [
            dict(role=i, check=name, passed=ok)
            for i, name, ok in [
                (
                    2,
                    "Page title",
                    f"<title>{escape(title)}</title>".encode() in read(inputs[2]),
                ),
                (
                    4,
                    "Allocation reconciles",
                    sum(inputs[4].data["allocation"].values()) == b["budget"],
                ),
                (1, "Research references present", bool(inputs[1].data["sources"])),
            ]
        ]
        issues = [
            dict(target=c["role"], correction="Correct " + c["check"])
            for c in checks
            if not c["passed"]
        ]
        execution = inputs[2].data.get(
            "sandbox_execution", {"status": "not_executed"}
        )
        execution_status = execution.get("status", "not_executed")
        if execution_status in ("passed", "failed", "timed_out"):
            checks.append(
                dict(
                    role=2,
                    check="Luxor sandbox execution",
                    passed=execution_status == "passed",
                    status=execution_status,
                )
            )
        else:
            checks.append(
                dict(
                    role=2,
                    check="Luxor sandbox execution",
                    passed=None,
                    status=execution_status,
                )
            )
        if execution_status in ("failed", "timed_out"):
            issues.append(
                dict(
                    target=2,
                    correction="Fix the generated HTML and pass the Luxor sandbox execution tests.",
                )
            )
        if review:
            issues.extend(x.model_dump() for x in review.issues)
        passed = sum(x["passed"] is True for x in checks)
        summary = (
            f"{passed}/{len(checks)} checks passed · Luxor execution {execution_status}"
        )
        data = dict(
            checks=checks,
            issues=issues,
            review=review.findings if review else None,
            sandbox_execution=execution,
            execution_verified=execution_status == "passed",
        )
        raw = canonical(data)
    else:
        raw = canonical(data)
    return Artifact(name=NAMES[role], sha=digest(raw), summary=summary, data=data), raw


def package(outputs, read):
    if outputs[5].data["issues"]:
        raise Problem("qa_unresolved")
    files = {v.name: read(v) for v in outputs.values()}
    if set(files) != set(NAMES):
        raise Problem("missing_input")
    files["manifest.json"] = canonical({k: digest(v) for k, v in files.items()})
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        for k, v in files.items():
            z.writestr(k, v)
    files["bundle.zip"] = buf.getvalue()
    return files
