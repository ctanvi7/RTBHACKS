"""Single-worker local server. Expose only to a trusted local user."""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from secrets import token_urlsafe
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session

from .team import Team


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"
    key: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner: Mapped[str] = mapped_column(String(64), index=True)
    brief: Mapped[dict] = mapped_column(JSON)
    state: Mapped[str]
    log: Mapped[list] = mapped_column(JSON)


class Brief(BaseModel):
    title: str = Field(min_length=1, max_length=75)
    goal: str = Field(min_length=1, max_length=3000)
    notes: str = Field(max_length=1000)
    people: int = Field(gt=0, le=10000000)
    budget: int = Field(gt=0, le=10000000)


class Command(BaseModel):
    state: Literal["Running", "Paused", "Cancelled"]


engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///./tinycorp.db"))
running = {}
deps = [[], [0], [1, 3, 4], [1], [1], [0, 1, 2, 3, 4]]


def ready(done, graph=deps):
    pending = set(range(len(graph))) - set(done)
    batch = sorted(i for i in pending if set(graph[i]) <= set(done))
    if pending and not batch:
        raise ValueError("Cycle or missing dependency")
    return batch


def allocation(brief):
    budget = brief["budget"]
    numbers = [budget*n//100 for n in (20, 32, 16, 12, 8)]
    numbers.append(budget-sum(numbers))
    return dict(zip(["Venue & utilities", "Refreshments", "Activity materials",
                     "Sound & equipment", "Promotion", "Contingency"], numbers))


def event(info, i=-1):
    return dict(id=i, time=datetime.now(timezone.utc).isoformat(), info=info)


def owner(req):
    cookie = req.cookies.get("tc_session")
    if not cookie:
        raise HTTPException(401)
    return hashlib.sha256(cookie.encode()).hexdigest()


def load(key, session, user):
    job = session.get(Project, key)
    if not job or job.owner != user:
        raise HTTPException(404)
    return job


async def execute(key, team):
    try:
        while True:
            with Session(engine) as db:
                job = db.get(Project, key)
                if job.state != "Running":
                    return
                brief, log = job.brief, job.log
            done = {e["id"]: e["info"] for e in log if e["id"] >= 0}
            batch = ready(done)
            amounts = allocation(brief)
            if min(amounts.values()) <= 0 or amounts["Refreshments"] < brief["people"]:
                raise ValueError("Insufficient budget")
            async def produce(i):
                result = await team.ask(i, dict(brief=brief, allocation=amounts,
                    plan=log[0]["info"], inputs={str(n):done[n] for n in deps[i]},
                    revision=[e["info"] for e in log if e["id"] == -2]))
                body = result.text
                if i == 4:
                    body = " · ".join(f"{k} ₹{v}" for k,v in amounts.items())+"\n"+body
                return event(body, i if i != 5 or result.approved else -2)
            outputs = await asyncio.gather(*(produce(i) for i in batch))
            with Session(engine) as db:
                job = db.get(Project, key)
                if job.state != "Running":
                    return
                if outputs[0]["id"] == -2:
                    if any(e["id"] == -2 for e in log):
                        job.state = "Blocked"
                    else:
                        log = [{**e, "id":-3, "info":"Superseded · "+e["info"]}
                               if e["id"] >= 0 else e for e in log]
                elif batch == [5]:
                    job.state = "Delivered"
                    outputs.append(event("Released to delivery room"))
                job.log = log + outputs
                db.commit()
                if job.state != "Running":
                    return
    except Exception:
        with Session(engine) as db:
            job = db.get(Project,key)
            if job.state == "Running":
                job.state = "Blocked"
                job.log = job.log + [event("Execution blocked. Check provider availability and budget, then revise.")]
                db.commit()
    finally:
        running.pop(key, None)


def launch(key, team):
    if key not in running:
        running[key] = asyncio.create_task(execute(key, team))


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    app.state.team = Team() if os.getenv("OPENAI_API_KEY") and os.getenv("OPENAI_MODEL") else None
    app.state.plans = 0
    yield
    for task in list(running.values()):
        task.cancel()


app = FastAPI(lifespan=lifespan)


@app.get("/api/v1/status")
async def status(req:Request, response:Response):
    if not req.cookies.get("tc_session"):
        response.set_cookie("tc_session",token_urlsafe(32),httponly=True,samesite="strict",
                            max_age=30*86400,secure=req.url.scheme=="https")
    response.headers["Cache-Control"]="no-store"
    return {"enabled": bool(app.state.team)}


@app.post("/api/v1/projects")
async def plan(brief:Brief, req:Request):
    user = owner(req)
    if not app.state.team:
        raise HTTPException(503)
    if app.state.plans >= 30:
        raise HTTPException(429)
    app.state.plans += 1
    try:
        output = await app.state.team.ask(6,brief.model_dump())
    except Exception:
        raise HTTPException(502,"Planner unavailable") from None
    key, log = str(uuid4()), [event(output.text)]
    with Session(engine) as db:
        db.add(Project(key=key,owner=user,brief=brief.model_dump(),log=log,state="Approval"))
        db.commit()
    return dict(key=key,log=log)


@app.post("/api/v1/projects/{key}")
async def control(key:str, cmd:Command, req:Request):
    allowed = {"Approval":["Running","Cancelled"], "Running":["Paused","Cancelled"],
               "Paused":["Running","Cancelled"],"Blocked":["Cancelled"]}
    with Session(engine) as db:
        job=load(key,db,owner(req))
        if cmd.state not in allowed.get(job.state,[]):
            raise HTTPException(409)
        if cmd.state=="Running" and not app.state.team:
            raise HTTPException(503)
        job.state=cmd.state
        job.log=job.log+[event("Founder · "+cmd.state)]
        db.commit()
    if cmd.state=="Running":
        launch(key,app.state.team)
    return {"state":cmd.state}


@app.get("/api/v1/projects/{key}/stream")
async def stream(key:str, req:Request):
    user=owner(req)
    with Session(engine) as db:
        if load(key,db,user).state=="Running" and app.state.team:
            launch(key,app.state.team)
    async def snapshots():
        previous=None
        while True:
            with Session(engine) as db:
                job=load(key,db,user)
                data=json.dumps(dict(log=job.log,state=job.state))
                state=job.state
            if data!=previous:
                yield "data: "+data+"\n\n"
                previous=data
            if state!="Running" or not app.state.team:
                return
            await asyncio.sleep(.35)
    return StreamingResponse(snapshots(),media_type="text/event-stream",headers={"Cache-Control":"no-store"})
