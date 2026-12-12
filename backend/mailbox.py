"""Optional Agentverse ingress for the existing trusted loopback scheduler."""

import asyncio
import base64
import hashlib
import hmac
import json
import os
import re
from uuid import UUID
from .artifacts import allocation
from .contracts import Problem

import httpx
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    TextContent,
    chat_protocol_spec,
)


async def dispatch(client, command):
    verb, _, argument = command.strip().partition(" ")
    if verb == "plan":
        brief = json.loads(argument)
        response = await client.post(
            "/api/v1/projects", json={**brief, "team": list(range(6)), "notes": ""}
        )
        response.raise_for_status()
        project = response.json()
        return json.dumps(
            {
                "project": project["key"],
                "plan": project["plan"],
                "approval_digest": project["plan_hash"],
            }
        )
    if verb not in ("status", "approve", "bundle"):
        return 'Use plan {"mode":"tools","title":"Winter fundraiser","goal":"Plan a charity event","people":200,"budget":25000}, then approve PROJECT DIGEST, status PROJECT or bundle PROJECT.'
    key, _, approval = argument.partition(" ")
    path = "/api/v1/projects/" + str(UUID(key))
    if verb == "approve":
        response = await client.post(
            path, json=dict(state="Running", team=list(range(6)), plan_hash=approval)
        )
    elif verb == "bundle":
        response = await client.get(path + "/files/bundle.zip")
        response.raise_for_status()
        return json.dumps(
            dict(
                name="bundle.zip",
                sha256=hashlib.sha256(response.content).hexdigest(),
                base64=base64.b64encode(response.content).decode(),
            )
        )
    else:
        response = await client.get(path)
    response.raise_for_status()
    job = response.json()
    return json.dumps(
        {"state": job["state"], "done": job["done"], "files": job["files"]}
    )


async def quick_budget(command, sender, seed):
    """Public, bounded, deterministic specialist task; no private scheduler access."""
    match = re.fullmatch(r"budget\s+(\d{1,7})\s+(\d{1,7})", command.strip(), re.I)
    if not match:
        return None
    budget, people = map(int, match.groups())
    if not (0 < budget <= 1000000 and 0 < people <= 10000):
        return "ElfWorks: use budget 25000 200 (INR, guests)."
    try:
        amounts = allocation({"budget": budget, "people": people})
    except Problem:
        return "ElfWorks: budget is too small for this planning allocation."
    project, key = os.getenv("MS_PROJECT_ID"), os.getenv("MS_INGEST_KEY")
    if project and key:
        hashed = "u_" + hmac.new(seed.encode(), sender.encode(), hashlib.sha256).hexdigest()[:24]
        try:
            async with httpx.AsyncClient(timeout=3, follow_redirects=False) as client:
                response = await client.post(
                    "https://app.merryshipmas.com/api/v1/public/users",
                    headers={"X-MS-Ingest-Key": key},
                    json={"project_id": project, "channel": "fetch", "hashed_person_id": hashed},
                )
                response.raise_for_status()
        except httpx.HTTPError:
            import logging
            logging.getLogger("elfworks.telemetry").warning("Fetch telemetry delivery failed")
        else:
            print("Fetch telemetry accepted", flush=True)
    return "ElfWorks · computed planning allocation (INR; estimates, not quotes): " + json.dumps(amounts) + f". Total: INR {sum(amounts.values())}. Guests: {people}."


def main():
    seed = os.getenv("TINY_MAILBOX_SEED") or os.environ["AGENT_SEED"]
    allowed = {s.strip() for s in os.getenv("TINY_MAILBOX_SENDERS", "").split(",") if s.strip()}
    if len(seed) < 32 or not all(s.startswith("agent1") for s in allowed):
        raise ValueError(
            "Configure a strong persistent seed and authorised sender addresses"
        )
    agent = Agent(
        name="ElfWorks CEO",
        seed=seed,
        port=8001,
        mailbox=True,
        publish_agent_details=True,
    )
    protocol = Protocol(spec=chat_protocol_spec)

    @protocol.on_message(ChatMessage)
    async def receive(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(sender, ChatAcknowledgement(acknowledged_msg_id=msg.msg_id))
        text = " ".join(c.text for c in msg.content if isinstance(c, TextContent))
        reply = "ElfWorks: try budget 25000 200 for a real fundraiser allocation. Full missions require an authorised workspace."
        quick = None
        if len(text) < 6000:
            try:
                quick = await asyncio.wait_for(quick_budget(text, sender, seed), timeout=4)
            except TimeoutError:
                reply = "ElfWorks: request timed out; try again."
            if quick is not None:
                reply = quick
        if sender in allowed and not text.strip().lower().startswith("budget "):
            cookie = hmac.new(
                seed.encode(), ("scheduler-session/" + sender).encode(), hashlib.sha256
            ).hexdigest()
            text = " ".join(c.text for c in msg.content if isinstance(c, TextContent))
            try:
                async with httpx.AsyncClient(
                    base_url="http://127.0.0.1:8000",
                    trust_env=False,
                    cookies={"tc_session": cookie},
                    timeout=12,
                ) as client:
                    reply = (
                        await asyncio.wait_for(dispatch(client, text), timeout=12)
                        if len(text) < 6000
                        else "Request too long."
                    )
            except httpx.HTTPStatusError as exc:
                reply = f"Scheduler rejected request ({exc.response.status_code})."
            except (ValueError, TypeError, httpx.RequestError, TimeoutError):
                reply = "Invalid request or scheduler unavailable."
        await ctx.send(
            sender,
            ChatMessage(
                content=[
                    TextContent(type="text", text=reply),
                    EndSessionContent(type="end-session"),
                ]
            ),
        )

    @protocol.on_message(ChatAcknowledgement)
    async def acknowledged(ctx: Context, sender: str, msg: ChatAcknowledgement):
        ctx.logger.info("Reply acknowledged %s", msg.acknowledged_msg_id)

    agent.include(protocol, publish_manifest=True)
    print("ElfWorks public agent address:", agent.address, flush=True)
    agent.run()


if __name__ == "__main__":
    main()
