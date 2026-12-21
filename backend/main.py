"""Single-process, loopback service for a trusted development machine."""

import asyncio
import json
import os
from collections import deque
from contextlib import asynccontextmanager
from hashlib import sha256
from secrets import token_urlsafe
from time import monotonic
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import Field
from sqlalchemy import JSON, ForeignKey, LargeBinary, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from .artifacts import MIMES, package
from .contracts import (
    ROLES,
    TOOLS,
    Artifact,
    Brief,
    Plan,
    Problem,
    Strict,
    canonical,
    digest,
    ready,
    utc,
)
from .team import Team
from .intelligence import analyze, approval_error
from .projects import CAPABILITIES, NAMES
from .contracts import FILES
from .workflow import (
    Decision,
    Knowledge,
    Edit,
    context,
    recall,
    requirements,
    request,
    invalidate,
    revise,
    change_set,
)


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"
    key: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner: Mapped[str] = mapped_column(String(64), index=True)
    brief: Mapped[dict] = mapped_column(JSON)
    state: Mapped[str]
    log: Mapped[list] = mapped_column(JSON)


class Brain(Base):
    __tablename__ = "brains"
    owner: Mapped[str] = mapped_column(String(64), primary_key=True)
    notes: Mapped[str]
    version: Mapped[int]


class Entry(Base):
    __tablename__ = "approved_knowledge"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner: Mapped[str] = mapped_column(index=True)
    data: Mapped[dict] = mapped_column(JSON)


def entries(db, user):
    return [
        dict(**e.data, id=e.id)
        for e in db.scalars(select(Entry).where(Entry.owner == user).order_by(Entry.id))
    ]


def approve(db, user, category, text, topic="", project=""):
    db.add(
        Entry(
            owner=user,
            data=dict(
                category=category, text=text, topic=topic, project=project, at=utc()
            ),
        )
    )


class File(Base):
    __tablename__ = "artifacts"
    project: Mapped[str] = mapped_column(ForeignKey("projects.key"), primary_key=True)
    sha: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str]
    body: Mapped[bytes] = mapped_column(LargeBinary)


class Message(Base):
    __tablename__ = "messages"
    project: Mapped[str] = mapped_column(ForeignKey("projects.key"), index=True)
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    seq: Mapped[int]
    packet: Mapped[dict] = mapped_column(JSON)


class Command(Strict):
    state: Literal["Running", "Paused", "Cancelled"]
    team: list[int] = Field(max_length=13)
    plan_hash: str
    intelligence_ack: str | None = None


class Note(Strict):
    notes: str = Field(max_length=1000)
    version: int


engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///./tinycorp.db"))
running = {}
signals = {}


def owner(req):
    if getattr(req.state, "company", None):
        return req.state.company
    cookie = req.cookies.get("tc_session")
    if not cookie:
        raise HTTPException(401)
    return sha256(cookie.encode()).hexdigest()


def load(key, db, user):
    job = db.get(Project, key)
    if not job or job.owner != user:
        raise HTTPException(404)
    if "run" not in job.brief:
        raise HTTPException(
            409, "Legacy project. Create a fresh plan for verified execution."
        )
    return job


def record(job, kind, info, role=None, **detail):
    row = dict(
        seq=len(job.log) + 1,
        kind=kind,
        time=utc(),
        info=info,
        id=role if kind == "result" else -1,
        role=role,
        actor=ROLES[role % 6]
        if role is not None
        else ("Founder" if kind in {"approved", "submitted"} else "System"),
        **detail,
    )
    job.log = [*job.log, row]
    if job.key in signals:
        signals[job.key].set()


def notify(key, i):
    def emit(kind, data):
        with Session(engine) as db:
            job = db.get(Project, key)
            if job.state not in ("Planning", "Running"):
                return
            if kind == "message":
                category = job.brief.get("category", "event")
                skill = (
                    TOOLS[i]
                    if category == "event"
                    else (CAPABILITIES[category] + ["plan_project"])[i]
                )
                mid = data["message_id"]
                if db.get(Message, mid):
                    return
                db.add(Message(id=mid, project=key, seq=len(job.log) + 1, packet=data))
                record(
                    job,
                    kind,
                    f"{data['kind']} · {skill} · {data['correlation'][:8]}",
                    i,
                    message_id=mid,
                    correlation=data["correlation"],
                    sender=data["sender"],
                    recipient=data["recipient"],
                    action=data["kind"],
                )
            else:
                record(
                    job,
                    kind,
                    kind + " · " + json.dumps(data, ensure_ascii=False),
                    i,
                    detail=data,
                )
            db.commit()

    return emit


def snapshot(job):
    spec = job.brief["run"]
    done = spec["done"]
    active = set()
    for e in job.log:
        if e["kind"] == "message" and e["action"] == "ack":
            active.add(e["role"])
        if e["kind"] in ("result", "revision"):
            active.discard(e["role"])
        if e["kind"] in ("control", "error"):
            active.clear()
    return dict(
        category=job.brief.get("category", "event"),
        people=job.brief["people"],
        budget=job.brief["budget"],
        decision=spec.get("decision")
        if job.state in ("Waiting", "Running", "Paused")
        else None,
        knowledge=spec.get("knowledge", []),
        gaps=spec.get("gaps", []),
        stale=spec.get("stale", []),
        reviews=spec.get("reviews", []),
        versions=spec.get("versions", []),
        key=job.key,
        mode=job.brief["mode"],
        state=job.state,
        log=job.log,
        plan=spec.get("plan"),
        plan_hash=spec.get("hash", ""),
        intelligence=spec.get("intelligence"),
        missing=spec["missing"],
        done=sorted(map(int, done)),
        active=sorted(active) if job.state == "Running" else [],
        results={k: v["summary"] for k, v in done.items()},
        files=list(spec.get("release", {})),
        review=spec.get("review"),
        brain_version=spec["brain_version"],
    )


def keep(db, key, name, raw):
    sha = digest(raw)
    if not db.get(File, (key, sha)):
        db.add(File(project=key, sha=sha, body=raw, name=name))
    return sha


def retrieve(key, sha, name):
    with Session(engine) as db:
        f = db.get(File, (key, sha))
        if not f or f.name != name or digest(f.body) != sha:
            raise Problem("artifact_integrity")
        return f.body


def refs(spec):
    return {int(k): Artifact.model_validate(v) for k, v in spec["done"].items()}


def block(key, exc):
    code = exc.code if isinstance(exc, Problem) else "execution_error"
    with Session(engine) as db:
        job = db.get(Project, key)
        if job and job.state in ("Running", "Planning"):
            job.state = "Blocked"
            record(job, "error", code, code=code)
            db.commit()
    return code


async def execute(key, team):
    """Persist each completion independently. No release before file-level QA."""
    tasks = {}

    def read(item):
        return retrieve(key, item.sha, item.name)

    try:
        while True:
            with Session(engine) as db:
                job = db.get(Project, key)
                if job.state != "Running":
                    return
                brief = dict(job.brief)
                spec = brief.pop("run")
                plan = Plan.model_validate(spec["plan"])
                done = refs(spec)
            graph = [t.needs for t in plan.tasks]
            if len(done) == 6:
                notify(key, None)(
                    "tool",
                    dict(
                        tool="validate_and_package",
                        inputs=[a.sha for a in done.values()],
                    ),
                )
                files = await asyncio.to_thread(package, brief, done, read)
                with Session(engine) as db:
                    job = db.get(Project, key)
                    if job.state != "Running":
                        return
                    spec["release"] = {
                        name: keep(db, key, name, data) for name, data in files.items()
                    }
                    spec["versions"] = [
                        *spec.get("versions", []),
                        dict(
                            files=spec["release"],
                            budget=brief["budget"],
                            people=brief["people"],
                            at=utc(),
                        ),
                    ]
                    spec["stale"] = []
                    job.brief = {**brief, "run": spec}
                    job.state = "Delivered"
                    record(
                        job,
                        "release",
                        "Validated project artifacts and stored the release.",
                        files=spec["release"],
                    )
                    db.commit()
                return
            for i in sorted(ready(done, graph), key=lambda i: (i not in (3, 4), i)):
                if i in tasks or (i == 3 and spec.get("decision")):
                    continue
                if len(tasks) >= 2:
                    break
                task = plan.tasks[i]
                payload = dict(
                    brief=context(brief, spec, i),
                    roster=spec["roster"],
                    plan=plan.summary,
                    assignment=task.model_dump(),
                    inputs={str(k): done[k].model_dump() for k in task.needs},
                    revision=spec["corrections"].get(str(i), []),
                )
                tasks[i] = asyncio.create_task(
                    team.ask(key, i, payload, notify(key, i), read)
                )
            if not tasks:
                if spec.get("decision"):
                    with Session(engine) as db:
                        job = db.get(Project, key)
                        job.state = "Waiting"
                        record(
                            job,
                            "waiting",
                            "Independent work finished. Awaiting founder choice.",
                        )
                        db.commit()
                    return
                raise Problem("scheduler_stalled")
            completed, _ = await asyncio.wait(
                tasks.values(), return_when=asyncio.FIRST_COMPLETED
            )
            errors = []
            for i in list(tasks):
                if tasks[i] not in completed:
                    continue
                try:
                    artifact, raw = tasks.pop(i).result()
                except Exception as exc:
                    errors.append(exc)
                    continue
                with Session(engine) as db:
                    job = db.get(Project, key)
                    if job.state != "Running":
                        return
                    spec = job.brief["run"].copy()
                    spec["done"] = dict(spec["done"])
                    keep(db, key, artifact.name, raw)
                    if i == 5:
                        spec["review"] = artifact.summary
                        spec["reviews"] = [
                            *spec.get("reviews", []),
                            dict(
                                **artifact.data,
                                sha=artifact.sha,
                                at=utc(),
                                attempt=spec["revisions"] + 1,
                            ),
                        ]
                    if i == 5 and artifact.data["issues"]:
                        issues = artifact.data["issues"]
                        invalid = invalidate(graph, [v["target"] for v in issues])
                        record(
                            job,
                            "revision",
                            artifact.summary,
                            5,
                            sha=artifact.sha,
                            invalidated=sorted(invalid),
                            issues=issues,
                        )
                        if spec["revisions"] >= 2:
                            job.state = "Blocked"
                            record(
                                job,
                                "error",
                                "QA needs founder intervention. No files released.",
                                code="qa_unresolved",
                            )
                        else:
                            spec["stale"] = sorted(invalid)
                            spec["revisions"] += 1
                            spec["corrections"] = {}
                            for issue in issues:
                                spec["corrections"].setdefault(
                                    str(issue["target"]), []
                                ).append(issue["correction"])
                            for n in invalid:
                                spec["done"].pop(str(n), None)
                    else:
                        spec["stale"] = [n for n in spec.get("stale", []) if n != i]
                        spec["done"][str(i)] = artifact.model_dump()
                        record(
                            job,
                            "result",
                            artifact.summary,
                            i,
                            sha=artifact.sha,
                            file=artifact.name,
                            inputs={str(n): done[n].sha for n in graph[i]},
                        )
                    job.brief = {**brief, "run": spec}
                    db.commit()
            if errors:
                raise errors[0]
    except Exception as exc:
        block(key, exc)
    finally:
        for t in tasks.values():
            t.cancel()
        if tasks:
            await asyncio.gather(*tasks.values(), return_exceptions=True)
        if running.get(key) is asyncio.current_task():
            running.pop(key, None)


def launch(key, team):
    if key not in running:
        running[key] = asyncio.create_task(execute(key, team))


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    app.state.ai = bool((os.getenv("GEMINI_API_KEY") and os.getenv("GEMINI_MODEL")) or (os.getenv("OPENAI_API_KEY") and os.getenv("OPENAI_MODEL")))
    app.state.team = Team(secret=os.getenv("TINY_AGENT_SEED"))
    app.state.calls = deque()
    with Session(engine) as db:
        for job in db.scalars(
            select(Project).where(Project.state.in_(["Running", "Planning"]))
        ):
            if "run" not in job.brief:
                continue
            job.state = "Paused" if job.state == "Running" else "Blocked"
            record(job, "control", "Service restarted. Founder attention required.")
        db.commit()
    try:
        yield
    finally:
        pending = list(running.values())
        for t in pending:
            t.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        await app.state.team.close()
        running.clear()
        signals.clear()


app = FastAPI(lifespan=lifespan)


@app.middleware("http")
async def private_responses(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response


@app.get("/api/v1/status")
async def status(req: Request, response: Response):
    if not req.cookies.get("tc_session"):
        response.set_cookie(
            "tc_session",
            token_urlsafe(32),
            httponly=True,
            samesite="strict",
            max_age=30 * 86400,
            secure=req.url.scheme == "https",
        )
    response.headers["Cache-Control"] = "no-store"
    return dict(
        enabled=app.state.ai,
        tools=True,
        agents={name: a.address for name, a in zip(ROLES, app.state.team.agents)},
    )


@app.get("/api/v1/brain")
async def brain(req: Request):
    with Session(engine) as db:
        b = db.get(Brain, owner(req))
        return (
            dict(notes=b.notes, version=b.version) if b else dict(notes="", version=0)
        )


@app.put("/api/v1/brain")
async def remember(note: Note, req: Request):
    user = owner(req)
    with Session(engine) as db:
        b = db.get(Brain, user)
        if (b.version if b else 0) != note.version:
            raise HTTPException(409, "Refresh before replacing company knowledge")
        db.merge(Brain(owner=user, notes=note.notes, version=note.version + 1))
        db.commit()
        return dict(notes=note.notes, version=note.version + 1)


@app.post("/api/v1/projects")
async def plan(brief: Brief, req: Request):
    user = owner(req)
    if brief.mode == "openai" and not app.state.ai:
        raise HTTPException(503, "AI provider credentials missing")
    now = monotonic()
    queue = app.state.calls
    while queue and queue[0] < now - 3600:
        queue.popleft()
    if len(queue) >= 30:
        raise HTTPException(
            429,
            "Hourly planning limit",
            headers={"Retry-After": str(int(3601 - now + queue[0]))},
        )
    queue.append(now)
    key = str(uuid4())
    with Session(engine) as db:
        memory = db.get(Brain, user)
        data = brief.model_dump()
        if memory and memory.notes != brief.notes:
            raise HTTPException(409, "Save Company Brain or refresh before planning")
        spec = dict(
            knowledge=recall(data, entries(db, user)),
            done={},
            revisions=0,
            corrections={},
            missing=sorted(set(range(6)) - set(brief.team)),
            brain_version=memory.version if memory else 0,
        )
        job = Project(
            key=key, owner=user, brief={**data, "run": spec}, log=[], state="Planning"
        )
        record(
            job,
            "submitted",
            brief.goal,
            mode=brief.mode,
            brain_version=spec["brain_version"],
        )
        db.add(job)
        db.commit()
    try:
        result = await app.state.team.ask(
            key, 6, dict(brief=context(data, spec, 6)), notify(key, 6), None,
            timeout=35 if brief.mode == "openai" else 30,
        )
    except Exception as exc:
        code = block(key, exc)
        raise HTTPException(
            {
                "rate_limited": 429,
                "provider_timeout": 504,
                "agent_timeout": 504,
                "provider_credentials": 503,
                "provider_model_unavailable": 503,
                "provider_request_rejected": 502,
                "budget_too_small": 422,
                "materials_shortfall": 422,
            }.get(code, 502),
            code,
        ) from None
    with Session(engine) as db:
        job = load(key, db, user)
        spec["plan"] = result.model_dump()
        spec["gaps"] = requirements(result, brief.team, brief.goal)
        if brief.category != "event":
            for gap in spec["gaps"]:
                gap["output"] = NAMES[gap["role"]]
        spec["missing"] = [gap["role"] for gap in spec["gaps"]]
        spec["hash"] = digest(canonical([data, spec["plan"], spec["knowledge"]]))
        spec["intelligence"] = analyze(data, spec["plan"])
        job.brief = {**data, "run": spec}
        job.state = "Approval"
        record(
            job,
            "approval_request",
            result.summary,
            0,
            missing=spec["missing"],
            plan_hash=spec["hash"],
        )
        db.commit()
        return snapshot(job)


@app.post("/api/v1/projects/{key}")
async def control(key: str, cmd: Command, req: Request):
    allowed = {
        "Approval": ["Running", "Cancelled"],
        "Running": ["Paused", "Cancelled"],
        "Paused": ["Running", "Cancelled"],
        "Blocked": ["Cancelled"],
        "Waiting": ["Cancelled"],
    }
    with Session(engine) as db:
        job = load(key, db, owner(req))
        if cmd.state not in allowed.get(job.state, []):
            raise HTTPException(409, "Invalid transition")
        spec = job.brief["run"]
        if cmd.plan_hash != spec.get("hash", ""):
            raise HTTPException(409, "Stale plan")
        if cmd.state == "Running":
            if not set(range(6)) <= set(cmd.team) or not set(cmd.team) <= set(
                range(13)
            ):
                raise HTTPException(409, "Missing required employees")
            if job.brief["mode"] == "openai" and not app.state.ai:
                raise HTTPException(503, "AI provider credentials missing")
            if job.state == "Approval":
                report = spec.get("intelligence")
                if report is not None:
                    if len(set(cmd.team)) != len(cmd.team) or set(cmd.team) != set(job.brief["team"]):
                        raise HTTPException(409, "Team changed. Review a fresh mission plan.")
                    current = analyze({k: v for k, v in job.brief.items() if k != "run"}, spec["plan"])
                    reason = approval_error(report, current, cmd.intelligence_ack)
                    if reason:
                        raise HTTPException(409, reason)
                    if report["status"] == "review":
                        spec = {**spec, "intelligence_ack": report["report_digest"]}
                record(
                    job,
                    "approved",
                    "Founder approved this plan",
                    plan_hash=cmd.plan_hash,
                    roster=cmd.team,
                    actor_id=job.owner[:10],
                    intelligence_ack=spec.get("intelligence_ack"),
                )
                if job.brief.get("review_brand"):
                    decision = request(Plan.model_validate(spec["plan"]))
                    spec = {**spec, "decision": decision}
                    record(
                        job,
                        "decision_request",
                        decision["question"],
                        3,
                        affected=decision["affected"],
                    )
            spec = {**spec, "missing": [], "roster": cmd.team}
            job.brief = {**job.brief, "run": spec}
        job.state = cmd.state
        record(job, "control", "Founder · " + cmd.state)
        db.commit()
        response = snapshot(job)
    if cmd.state == "Running":
        launch(key, app.state.team)
    else:
        task = running.pop(key, None)
        if task:
            task.cancel()
    return response


@app.get("/api/v1/projects/{key}")
async def project(key: str, req: Request):
    with Session(engine) as db:
        return snapshot(load(key, db, owner(req)))


@app.get("/api/v1/projects/{key}/audit")
async def audit(key: str, req: Request):
    with Session(engine) as db:
        job = load(key, db, owner(req))
        messages = [
            m.packet
            for m in db.scalars(
                select(Message).where(Message.project == key).order_by(Message.seq)
            )
        ]
        return dict(
            **snapshot(job),
            messages=messages,
            release=job.brief["run"].get("release", {}),
        )


@app.get("/api/v1/projects/{key}/files/{name}")
async def download(key: str, name: str, req: Request, version: int | None = None):
    with Session(engine) as db:
        job = load(key, db, owner(req))
        sha = job.brief["run"].get("release", {}).get(name)
        if version is not None:
            versions = job.brief["run"].get("versions", [])
            if not 1 <= version <= len(versions):
                raise HTTPException(404)
            sha = versions[version - 1]["files"].get(name)
        elif job.state != "Delivered":
            raise HTTPException(404)
        if not sha:
            raise HTTPException(404)
    try:
        raw = retrieve(key, sha, name)
    except Problem:
        raise HTTPException(409, "File integrity check failed") from None
    headers = {
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f'attachment; filename="{name}"',
        "X-Artifact-SHA256": sha,
        "Content-Security-Policy": "sandbox; default-src 'none'",
    }
    return Response(raw, media_type=MIMES[name.rsplit(".", 1)[-1]], headers=headers)


@app.get("/api/v1/projects/{key}/stream")
async def stream(key: str, req: Request):
    user = owner(req)
    with Session(engine) as db:
        load(key, db, user)

    async def snapshots():
        signal = signals.setdefault(key, asyncio.Event())
        previous = -1
        while True:
            signal.clear()
            with Session(engine) as db:
                data = snapshot(load(key, db, user))
            seq = len(data["log"])
            if seq != previous:
                yield "data: " + json.dumps(data) + "\n\n"
                previous = seq
            if data["state"] not in ("Running", "Planning"):
                return
            try:
                await asyncio.wait_for(signal.wait(), 12)
            except TimeoutError:
                yield ": keep-alive\n\n"

    return StreamingResponse(
        snapshots(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@app.get("/api/v1/knowledge")
async def history(req: Request):
    with Session(engine) as db:
        return entries(db, owner(req))


@app.post("/api/v1/knowledge")
async def knowledge(item: Knowledge, req: Request):
    user = owner(req)
    with Session(engine) as db:
        text = item.text
        if item.category == "research":
            job = load(item.project, db, user)
            spec = job.brief["run"]
            if job.brief.get("category", "event") != "event":
                raise HTTPException(
                    409, "Only reviewed activity research can be imported"
                )
            if job.state != "Delivered" or spec["done"]["5"]["data"]["issues"]:
                raise HTTPException(409, "Research requires a passing review")
            try:
                evidence = json.loads(
                    retrieve(job.key, spec["release"]["research.json"], "research.json")
                )
            except Problem:
                raise HTTPException(409, "Research integrity failure") from None
            text = (
                ", ".join(r["activity"] for r in evidence["selected"])
                + " · "
                + evidence["source"]
            )
        elif (
            not text
            or item.project
            or any(ord(c) < 32 and c not in "\n\r\t" for c in text)
        ):
            raise HTTPException(422, "Enter an approved guideline")
        approve(db, user, item.category, text, item.topic, item.project)
        db.commit()
        return entries(db, user)


@app.post("/api/v1/projects/{key}/decision")
async def decide(key: str, decision: Decision, req: Request):
    with Session(engine) as db:
        job = load(key, db, owner(req))
        spec = job.brief["run"]
        if (
            job.state not in ("Waiting", "Running", "Paused")
            or not spec.get("decision")
            or spec["hash"] != decision.plan_hash
        ):
            raise HTTPException(409, "Decision expired or already answered")
        spec = {**spec, "decision": None, "palette": decision.choice}
        job.brief = {**job.brief, "run": spec}
        approve(db, job.owner, "decision", decision.choice, project=key)
        record(
            job,
            "approved",
            "Campaign identity · " + decision.choice,
            plan_hash=spec["hash"],
        )
        if job.state == "Waiting":
            job.state = "Running"
        db.commit()
        response = snapshot(job)
    if response["state"] == "Running":
        launch(key, app.state.team)
    return response


@app.post("/api/v1/projects/{key}/changes")
async def changes(key: str, edit: Edit, req: Request):
    with Session(engine) as db:
        job = load(key, db, owner(req))
        brief = dict(job.brief)
        if brief.get("category", "event") != "event":
            raise HTTPException(409, "Constraint amendments currently support events")
        spec = brief.pop("run")
        if job.state != "Delivered" or edit.plan_hash != spec["hash"]:
            raise HTTPException(409, "Refresh the latest delivery before editing")
        try:
            revised, stale = change_set(brief, spec, edit)
        except Problem as exc:
            raise HTTPException(422, exc.code) from None
        if not stale:
            raise HTTPException(422, "Change the budget or attendance first")
        files = [FILES[i] for i in stale] + [
            "report.docx",
            "manifest.json",
            "bundle.zip",
        ]
        if not edit.apply:
            return dict(stale=stale, files=files)
        if brief["mode"] == "openai" and not app.state.ai:
            raise HTTPException(503, "AI provider credentials missing")
        if "versions" not in spec:
            spec = {
                **spec,
                "versions": [
                    dict(
                        files=spec["release"],
                        people=brief["people"],
                        budget=brief["budget"],
                        at=job.log[-1]["time"],
                    )
                ],
            }
        spec = revise(revised, spec, stale)
        job.brief = {**revised, "run": spec}
        job.state = "Running"
        info = (
            f"Approved {edit.people} guests and ₹{edit.budget}. Rebuild "
            + ", ".join(files)
        )
        record(job, "approved", info, invalidated=stale, plan_hash=spec["hash"])
        approve(db, job.owner, "amendment", info, topic=brief["title"], project=key)
        db.commit()
        response = snapshot(job)
    launch(key, app.state.team)
    return response


@app.delete("/api/v1/knowledge/{entry_id}")
async def forget(entry_id: int, req: Request):
    user = owner(req)
    with Session(engine) as db:
        item = db.get(Entry, entry_id)
        if not item or item.owner != user:
            raise HTTPException(404)
        db.delete(item)
        db.commit()
        return entries(db, user)
