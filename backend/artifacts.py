"""Restricted role tools. All file names are fixed and untrusted text is data."""

import json
import re
from datetime import datetime, timedelta
from html import escape
from io import BytesIO
from itertools import combinations
from math import ceil
from xml.etree import ElementTree as XML
from zipfile import ZIP_DEFLATED, ZipFile

from docx import Document
from docx.shared import Pt, RGBColor
from lxml import html
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from .contracts import FILES, Artifact, Issue, Plan, Problem, Task, canonical, digest

SOURCE = "https://www.cancerresearchuk.org/get-involved/do-your-own-fundraising/fundraising-ideas"
# Original campus adaptations of the cited formats. Costs and capacities are planning assumptions.
OPTIONS = [
    (
        "Team quiz",
        "Form teams of up to five. Use donated prizes and a volunteer host.",
        5,
        1,
        ("college", "student", "quiz", "team"),
    ),
    (
        "Acoustic showcase",
        "Invite campus performers for short sets. Confirm sound equipment and rehearsal slots.",
        3,
        3,
        ("music", "college", "christmas", "concert"),
    ),
    (
        "Card workshop",
        "Prepare paper and stamps for a festive card-making session. Offer a materials-free drawing option.",
        15,
        2,
        ("craft", "christmas", "creative", "holiday"),
    ),
    (
        "Bake stall",
        "Seek donated baked goods. Confirm campus food rules and ingredient labelling first.",
        10,
        4,
        ("food", "bake", "cake", "stall"),
    ),
]
LABELS = [
    "Venue & utilities",
    "Refreshments",
    "Activity materials",
    "Sound & equipment",
    "Promotion",
    "Contingency",
]
MIMES = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "html": "text/html; charset=utf-8",
    "svg": "image/svg+xml",
    "json": "application/json",
    "zip": "application/zip",
}


def allocation(b):
    values = [b["budget"] * n // 100 for n in (20, 32, 16, 12, 8)]
    values.append(b["budget"] - sum(values))
    if min(values) <= 0 or values[1] < b["people"]:
        raise Problem("budget_too_small")
    return dict(zip(LABELS, values))


def memory(b, *kinds):
    return " ".join(e["text"] for e in b.get("knowledge", []) if e["category"] in kinds)


def catalogue(b):
    tokens = set(
        re.findall(
            r"\w+",
            (
                b["goal"]
                + " "
                + b["notes"]
                + " "
                + memory(b, "research", "objective", "preference")
            ).lower(),
        )
    )
    cap = allocation(b)[LABELS[2]]
    choices = []
    for option in OPTIONS:
        name, tip, unit, risk, tags = option
        score = 10 * len(tokens.intersection(tags)) - risk
        choices.append(
            dict(activity=name, method=tip, materials=unit * b["people"], score=score)
        )
    candidates = [
        group
        for count in (3, 2, 1)
        for group in combinations(choices, count)
        if sum(r["materials"] for r in group) <= cap
    ]
    if not candidates:
        raise Problem("materials_shortfall")
    pick = max(candidates, key=lambda g: (len(g), sum(r["score"] for r in g)))
    return dict(
        source=SOURCE,
        method="Curated activity formats, ranked against the brief and materials cap. Costs are campus estimates, not supplier quotes.",
        options=choices,
        selected=list(pick),
    )


def local_plan(b):
    counts = len(catalogue(b)["selected"])
    # Templates specify capability contracts. The constraint solver selects
    # feasible activities, resourcing and handoffs from the actual brief.
    notes = (b["notes"] + " " + memory(b, "preference")).casefold()
    seasonal = any(
        t in (b["title"] + " " + b["goal"]).casefold()
        for t in ["winter", "christmas", "holiday"]
    )
    entries = [
        (
            1,
            [],
            f"Select {counts} activities within ₹{allocation(b)[LABELS[2]]} in materials.",
        ),
        (4, [1], f"Reconcile direct costs and reserves for {b['people']} guests."),
        (
            3,
            [1] if seasonal else [],
            "Create a legible campaign mark and palette for the registration page.",
        ),
        (
            0,
            [1, 4] if "budget first" in notes else [1],
            "Schedule check-in, selected activities and closeout with named volunteer roles.",
        ),
        (
            2,
            [0, 1, 3, 4],
            "Compile the approved programme, visual identity and capacity into a registration preview.",
        ),
        (
            5,
            [0, 1, 2, 3, 4],
            "Open the workbook, verify the programme and inspect the page and brand before release.",
        ),
    ]
    return Plan(
        summary=f"{b['title']} · {b['people']} places · maximum ₹{b['budget']}. Provisional campus venue and 15:00 opening. Confirm date, beneficiary, cost estimates and permissions before advertising.",
        tasks=[
            Task(role=i, needs=needs, objective=objective)
            for i, needs, objective in entries
        ],
    )


def schedule(b, research):
    start = datetime(2000, 1, 1, 14, 0)
    rows = []

    def slot(label, minutes, lead):
        nonlocal start
        end = start + timedelta(minutes=minutes)
        rows.append(
            dict(
                start=start.strftime("%H:%M"),
                end=end.strftime("%H:%M"),
                activity=label,
                lead=lead,
            )
        )
        start = end

    slot("Set up venue and test equipment", 60, "Operations")
    slot("Check-in and welcome", 25, f"Registration · {ceil(b['people'] / 50)} desks")
    for item in research["selected"]:
        slot(item["activity"], 35, "Student volunteers")
    slot("Thank participants and acknowledge the beneficiary", 10, "Event lead")
    slot("Reconcile collections and clear venue", 30, "Finance and operations")
    return dict(people=b["people"], slots=rows)


def workbook(b, research):
    amounts = allocation(b)
    wb = Workbook()
    ws = wb.active
    ws.title = "Budget"
    ws.append(["Allocation", "INR", "Basis"])
    used = sum(t["materials"] for t in research["selected"])
    for (label, n), detail in zip(
        amounts.items(),
        [
            "Room booking and utilities",
            f"{b['people']} guests at up to ₹{amounts[LABELS[1]] / b['people']:.2f} each",
            f"Includes ₹{used} estimated materials",
            "PA system and technical support",
            "Print and digital promotion",
            "Hold for overruns",
        ],
    ):
        ws.append([label, n, detail])
    ws.append(["Total", sum(amounts.values()), "Computed from approved allocation"])
    ws.append(["Budget ceiling", b["budget"]])
    ws.append(["Guests", b["people"]])
    ws.append(["Cost per person", round(b["budget"] / b["people"], 2)])
    ws.append(["Unallocated", "=B9-SUM(B2:B7)", "Updates when allocations are edited"])
    ws.append(
        [
            "Scenario per guest",
            "=ROUNDUP(B8*1.2/B10,0)",
            "Illustrative contribution for a 20% surplus at full turnout",
        ]
    )
    ws.append(["Estimated receipts", "=B10*B13", "Scenario only"])
    ws.append(["Estimated surplus", "=B14-SUM(B2:B7)", "Before any additional charges"])
    details = wb.create_sheet("Materials")
    details.append(["Activity", "INR", "Assumption"])
    for item in research["selected"]:
        details.append([item["activity"], item["materials"], item["method"]])
    details.append(
        [
            "Shared supplies",
            amounts[LABELS[2]] - used,
            "Signs, stationery and unallocated materials",
        ]
    )
    for sheet in wb:
        sheet.freeze_panes = "B2"
        for col, width in zip("ABC", [32, 20, 75]):
            sheet.column_dimensions[col].width = width
        for row in sheet:
            for cell in row:
                header = cell.row == 1 or (cell.row == 8 and sheet == ws)
                cell.font = Font(
                    name="Calibri", bold=header, color="FFFFFF" if header else "173E36"
                )
                cell.fill = PatternFill(
                    "solid",
                    fgColor="173E36"
                    if header
                    else ("EEF4EF" if cell.row % 2 == 0 else "FFFAF0"),
                )
                cell.alignment = Alignment(wrap_text=True, vertical="center")
                sheet.row_dimensions[cell.row].height = 36
    f = BytesIO()
    wb.save(f)
    return f.getvalue(), dict(
        amounts=amounts, total=sum(amounts.values()), people=b["people"], materials=used
    )


def branding(b, advice):
    winter = any(
        t in (b["title"] + " " + b["goal"]).lower()
        for t in ["christmas", "winter", "holiday"]
    )
    palette = b.get("palette") or next(
        (
            e["text"]
            for e in sorted(b.get("knowledge", []), key=lambda x: x["at"], reverse=True)
            if e["category"] in ("brand", "decision")
            and re.search(r"midnight|evergreen", e["text"], re.I)
        ),
        "",
    )
    if "midnight" in palette.lower():
        winter = False
    elif "evergreen" in palette.lower():
        winter = True
    primary, accent = ("#173e36", "#edc27e") if winter else ("#183958", "#a3e6d0")
    motto = (
        advice.splitlines()[0][:70]
        if advice
        else ("Season of giving" if winter else "Gather for good")
    )
    if match := re.search(r"tagline\s*[:=]\s*([^\n]{1,70})", memory(b, "brand"), re.I):
        motto = match.group(1)
    name = escape(b["title"])
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 320" role="img"><title>{name}</title>
    <rect width="960" height="320" fill="{primary}" rx="32"/>
    <path fill="{accent}" d="M480 22 L494 62 536 76 494 90 480 130 466 90 424 76 466 62Z"/>
    <g text-anchor="middle" font-family="Georgia,serif"><text x="480" y="199" fill="#fff8e9" font-size="{min(52, 1280 // len(b["title"]))}">{name}</text>
    <text x="480" y="256" fill="{accent}" font-size="{min(25, 1250 // max(1, len(motto)))}">{escape(motto)}</text></g></svg>"""
    return svg.encode(), dict(
        primary=primary, accent=accent, tagline=motto, title=b["title"]
    )


SCRIPT = """document.querySelector('button').addEventListener('click',function(){const input=document.querySelector('input');if(!input.reportValidity())return;input.value='';document.querySelector('output').textContent='Preview complete. No registration or payment was recorded.'})"""


def registration(b, inputs, advice):
    import base64
    import hashlib

    brand = inputs[3].data
    times = inputs[0].data["slots"]
    body = "".join(
        f"<li><b>{s['start']} – {s['end']}</b> {escape(s['activity'])}</li>"
        for s in times
    )
    title = escape(b["title"])
    stamp = base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode()
    copy = (
        advice
        or "Join our campus community for "
        + " · ".join(i["activity"] for i in inputs[1].data["selected"])
        + "."
    )
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{stamp}'; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">
    <meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>
    <style>*{{box-sizing:border-box}}body{{background:{brand["primary"]};color:#fff8e9;font:17px/1.6 system-ui;margin:auto;max-width:760px;padding:5vw;overflow-wrap:anywhere}}
    h1{{font:clamp(34px,7vw,68px)/1 Georgia;color:{brand["accent"]}}}li{{list-style:none;padding:8px 0;border-top:1px solid #ffffff35}}ul{{padding:0}}b{{display:inline-block;min-width:140px}}input,button{{padding:13px;margin:.25em 0;border:0;border-radius:8px;max-width:100%}}button{{cursor:pointer;background:{brand["accent"]}}}output{{display:block}}</style></head>
    <body><small>{escape(brand["tagline"])} · {inputs[4].data["people"]} places</small><h1>{title}</h1><p>{escape(copy)}</p>
    <h2>Proposed programme</h2><ul>{body}</ul><p>Campus venue, date and beneficiary to be confirmed.</p>
    <h2>Registration preview</h2><p>Try a sample name. This preview sends and stores nothing.</p>
    <div><label>Sample name <input autocomplete="off" required maxlength="60" pattern=".*\\S.*"></label> <button type="button">Try registration</button></div><output aria-live="polite"></output>
    <script>{SCRIPT}</script></body></html>"""
    return page.encode(), dict(
        title=b["title"], people=b["people"], copy=copy, tagline=brand["tagline"]
    )


def inspect(b, inputs, read):
    issues = []
    checks = []

    def check(role, ok, desc):
        checks.append(dict(role=role, passed=bool(ok), check=desc))
        if not ok:
            issues.append(Issue(target=role, correction="Correct " + desc))

    for i, a in inputs.items():
        check(
            i,
            digest(read(a)) == a.sha and a.name == FILES[i],
            a.name + " fingerprint and role",
        )
    research = json.loads(read(inputs[1]))
    slots = json.loads(read(inputs[0]))["slots"]
    check(
        1,
        bool(research["selected"]) and research["source"] == SOURCE,
        "catalogue evidence and activity selection",
    )
    check(
        0,
        all(s["start"] < s["end"] for s in slots)
        and all(a["end"] == c["start"] for a, c in zip(slots, slots[1:]))
        and [s["activity"] for s in slots[2:-2]]
        == [a["activity"] for a in research["selected"]],
        "contiguous programme and selected activities",
    )
    book = load_workbook(BytesIO(read(inputs[4])))
    ws = book["Budget"]
    amounts = {ws.cell(j, 1).value: ws.cell(j, 2).value for j in range(2, 8)}
    check(
        4,
        amounts == allocation(b)
        and sum(amounts.values()) == ws["B8"].value <= b["budget"]
        and ws["B10"].value == b["people"],
        "workbook totals, ceiling and attendance",
    )
    check(
        4,
        sum(cell.value for cell in book["Materials"]["B"][1:]) == amounts[LABELS[2]]
        and all(cell.value >= 0 for cell in book["Materials"]["B"][1:]),
        "materials subtotal",
    )
    mark = XML.fromstring(read(inputs[3]))
    check(
        3,
        mark.findtext("{http://www.w3.org/2000/svg}title") == b["title"],
        "brand title",
    )
    if b.get("palette") or memory(b, "brand", "decision"):
        expected = branding(b, "")[1]
        check(
            3,
            expected["primary"] in read(inputs[3]).decode()
            and inputs[3].data["primary"] == expected["primary"],
            "approved brand palette",
        )
    page = html.fromstring(read(inputs[2]).decode())
    check(
        2,
        page.findtext(".//h1") == b["title"]
        and f"{b['people']} places" in page.text_content()
        and inputs[3].data["tagline"] in page.text_content(),
        "registration title, attendance and brand",
    )
    check(
        2,
        all(
            s["start"] in page.text_content() and s["activity"] in page.text_content()
            for s in slots
        ),
        "page programme",
    )
    check(
        2,
        page.xpath("//script/text()") == [SCRIPT]
        and not page.xpath("//*[@src or @action or @href]")
        and len(page.xpath("//input[@required]")) == 1,
        "local-only form and trusted script",
    )
    execution = inputs[2].data.get("sandbox_execution", {"status": "not_executed"})
    execution_status = execution.get("status", "not_executed")
    if execution_status in ("passed", "failed", "timed_out"):
        checks.append(
            dict(
                role=2,
                passed=execution_status == "passed",
                check="Luxor sandbox execution",
                status=execution_status,
            )
        )
    else:
        checks.append(
            dict(
                role=2,
                passed=None,
                check="Luxor sandbox execution",
                status=execution_status,
            )
        )
    if execution_status in ("failed", "timed_out"):
        issues.append(
            Issue(
                target=2,
                correction="Fix the generated HTML and pass the Luxor sandbox execution tests.",
            )
        )
    return issues, checks


def tool(role, b, inputs, read, advice="", review=None):
    if role == 0:
        data = schedule(b, inputs[1].data)
        summary = "\n".join(
            f"{s['start']}–{s['end']} {s['activity']} · {s['lead']}"
            for s in data["slots"]
        )
        raw = canonical(data)
    elif role == 1:
        data = catalogue(b)
        raw = canonical(data)
        summary = (
            "\n".join(i["activity"] + " · " + i["method"] for i in data["selected"])
            + "\n"
            + SOURCE
        )
    elif role == 2:
        raw, data = registration(b, inputs, advice)
        summary = data["copy"]
    elif role == 3:
        raw, data = branding(b, advice)
        summary = f"{data['tagline']} · {data['primary']} · {data['accent']}"
    elif role == 4:
        raw, data = workbook(b, inputs[1].data)
        summary = (
            "\n".join(f"{k} · ₹{v:,}" for k, v in data["amounts"].items())
            + f"\nTotal ₹{data['total']:,}"
        )
    elif role == 5:
        issues, checks = inspect(b, inputs, read)
        if review:
            issues.extend(review.issues)
        execution = inputs[2].data.get(
            "sandbox_execution", {"status": "not_executed"}
        )
        passed = sum(c["passed"] is True for c in checks)
        execution_status = execution.get("status", "not_executed")
        summary = (
            f"{passed}/{len(checks)} checks passed · "
            f"Luxor execution {execution_status}"
        )
        if review:
            summary += "\n" + review.findings
        for issue in issues:
            summary += f"\nRole {issue.target} · {issue.correction}"
        data = dict(
            checks=checks,
            issues=[i.model_dump() for i in issues],
            review=review.findings if review else None,
            sandbox_execution=execution,
            execution_verified=execution_status == "passed",
        )
        raw = canonical(data)
    else:
        raise Problem("role_denied")
    if advice and role not in (2, 3):
        summary += "\n" + advice
    return Artifact(name=FILES[role], sha=digest(raw), summary=summary, data=data), raw


def package(b, outputs, read):
    if b.get("category", "event") != "event":
        from .projects import package as build_release

        return build_release(outputs, read)
    files = {a.name: read(a) for a in outputs.values()}
    if set(files) != set(FILES) or any(
        digest(files[a.name]) != a.sha for a in outputs.values()
    ):
        raise Problem("artifact_integrity")
    if (
        inspect(b, {i: outputs[i] for i in range(5)}, read)[0]
        or json.loads(files["qa.json"])["issues"]
    ):
        raise Problem("qa_unresolved")
    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)
    doc.styles["Heading 1"].font.color.rgb = RGBColor.from_string("173E36")
    doc.add_paragraph("TINYCORP     /     EVENT OPERATIONS")
    doc.add_heading(b["title"], 0)
    doc.add_paragraph(
        f"{b['people']} guests   •   ₹{b['budget']:,} spending limit   •   Planning estimates"
    )
    doc.add_paragraph(
        "Original request (the guest count and limit above supersede earlier figures)"
    )
    doc.add_paragraph(b["goal"])
    for i, h in [
        (1, "Activity selection"),
        (0, "Run of show"),
        (4, "Budget"),
        (3, "Identity"),
        (2, "Registration copy"),
        (5, "Quality review"),
    ]:
        if i == 4:
            doc.add_page_break()
        doc.add_heading(h, 1)
        doc.add_paragraph(outputs[i].summary)
    doc.add_heading("Before launch", 1)
    doc.add_paragraph(
        "Confirm the date, accessible venue, beneficiary, authorisations, supplier quotes and collection process. Confirm volunteers and test sound. The sample form has no live data collection."
    )
    buf = BytesIO()
    doc.save(buf)
    files["report.docx"] = buf.getvalue()
    text = "\n".join(p.text for p in Document(BytesIO(files["report.docx"])).paragraphs)
    if not all(
        v in text
        for v in (
            b["title"],
            f"₹{b['budget']:,}",
            *[o.summary for o in outputs.values()],
        )
    ):
        raise Problem("report_integrity")
    files["manifest.json"] = canonical(
        {name: digest(raw) for name, raw in files.items()}
    )
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        for name, raw in files.items():
            z.writestr(name, raw)
    with ZipFile(buf) as z:
        if z.testzip() or any(z.read(n) != data for n, data in files.items()):
            raise Problem("zip_integrity")
    files["bundle.zip"] = buf.getvalue()
    return files
