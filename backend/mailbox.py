"""Agentverse ingress for the existing authenticated ElfWorks scheduler."""

import asyncio
import base64
import hashlib
import hmac
import json
import os
from urllib.parse import quote, urlsplit
from uuid import UUID

import httpx
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    TextContent,
    chat_protocol_spec,
)

from .fetch_specialist import parse_request, record_success, specialist_result


MAX_REQUEST_CHARS = 6000
MAX_WAIT_SECONDS = 30


def scheduler_client_config():
    """Return same-origin company authentication for the private scheduler API."""
    origin = os.getenv("TINY_PUBLIC_ORIGIN", "").strip()
    base_url = os.getenv("TINY_BASE_URL", origin).strip()
    company = os.getenv("TINY_MAILBOX_COMPANY", "").strip()
    token = os.getenv("TINY_MAILBOX_TOKEN", "")
    if (
        not origin.startswith("https://")
        or urlsplit(origin).path not in ("", "/")
        or base_url.rstrip("/") != origin.rstrip("/")
    ):
        raise RuntimeError(
            "Set TINY_BASE_URL to the HTTPS TINY_PUBLIC_ORIGIN used by the public app"
        )
    if not company or not token:
        raise RuntimeError(
            "Set TINY_MAILBOX_COMPANY and TINY_MAILBOX_TOKEN to the existing company login"
        )
    try:
        accounts = json.loads(os.getenv("TINY_COMPANY_TOKEN_HASHES", "{}"))
    except json.JSONDecodeError as exc:
        raise RuntimeError("TINY_COMPANY_TOKEN_HASHES must be valid JSON") from exc
    expected = accounts.get(company) if isinstance(accounts, dict) else None
    actual = hashlib.sha256(token.encode()).hexdigest()
    if not isinstance(expected, str) or not hmac.compare_digest(expected, actual):
        raise RuntimeError(
            "Mailbox company token does not match TINY_COMPANY_TOKEN_HASHES"
        )
    encoded = base64.b64encode(f"{company}:{token}".encode()).decode("ascii")
    return origin.rstrip("/"), {
        "Authorization": f"Basic {encoded}",
        "Origin": origin.rstrip("/"),
    }


def artifact_references(key, release):
    artifacts = []
    for name, sha in sorted(release.items()):
        if not isinstance(name, str) or not isinstance(sha, str) or len(sha) != 64:
            continue
        artifacts.append(
            {
                "name": name,
                "sha256": sha,
                "ref": (
                    f"elfworks://missions/{key}/artifacts/"
                    f"{quote(name, safe='')}?sha256={sha}"
                ),
            }
        )
    return artifacts


async def mission_status(client, key, job):
    state = job.get("state", "Unknown")
    artifacts = []
    if state == "Delivered" and job.get("files"):
        audit = await client.get(f"/api/v1/projects/{key}/audit")
        audit.raise_for_status()
        artifacts = artifact_references(key, audit.json().get("release", {}))

    if state == "Delivered":
        next_action = f"Retrieve the deliverables with: bundle {key}"
    elif state == "Running":
        next_action = f"Check progress with: wait {key} 20 or status {key}"
    elif state == "Waiting":
        next_action = "Founder action is required in the ElfWorks office."
    else:
        next_action = f"Check the mission again with: status {key}"

    return {
        "mission_id": key,
        "state": state,
        "progress": {
            "completed_specialists": len(job.get("done", [])),
            "active_specialists": len(job.get("active", [])),
            "total_specialists": 6,
        },
        "results": job.get("results", {}),
        "review": job.get("review"),
        "files": job.get("files", []),
        "artifacts": artifacts,
        "bundle_command": f"bundle {key}" if state == "Delivered" else None,
        "next_action": next_action,
    }


async def dispatch(client, command):
    verb, _, argument = command.strip().partition(" ")
    if verb == "plan":
        brief = json.loads(argument)
        if not isinstance(brief, dict):
            raise ValueError("Mission brief must be a JSON object")
        response = await client.post(
            "/api/v1/projects",
            json={**brief, "team": list(range(6)), "notes": ""},
        )
        response.raise_for_status()
        project = response.json()
        key = str(UUID(project["key"]))
        return json.dumps(
            {
                "mission_id": key,
                "project": key,
                "request": {
                    "title": brief.get("title"),
                    "goal": brief.get("goal"),
                    "category": brief.get("category"),
                    "mode": brief.get("mode"),
                },
                "state": project.get("state"),
                "plan": project["plan"],
                "approval_digest": project["plan_hash"],
                "next_action": f"Approve this plan with: approve {key} {project['plan_hash']}",
            }
        )

    if verb not in ("status", "approve", "wait", "bundle"):
        return (
            'Use plan {"mode":"tools","title":"Winter fundraiser",'
            '"goal":"Plan a charity event","people":200,"budget":25000}, '
            "then approve PROJECT DIGEST, wait PROJECT 20, status PROJECT "
            "or bundle PROJECT."
        )

    key_text, _, remainder = argument.partition(" ")
    key = str(UUID(key_text))
    path = f"/api/v1/projects/{key}"

    if verb == "approve":
        if not remainder:
            return f"Approval digest required. Use: approve {key} DIGEST"
        response = await client.post(
            path,
            json=dict(state="Running", team=list(range(6)), plan_hash=remainder),
        )
        response.raise_for_status()
        job = response.json()
        return json.dumps(await mission_status(client, key, job))

    if verb == "bundle":
        audit = await client.get(path + "/audit")
        audit.raise_for_status()
        audit_data = audit.json()
        if audit_data.get("state") != "Delivered":
            return json.dumps(
                {
                    "mission_id": key,
                    "state": audit_data.get("state"),
                    "detail": "Artifacts are available only after Quality Court releases the mission.",
                }
            )
        response = await client.get(path + "/files/bundle.zip")
        response.raise_for_status()
        return json.dumps(
            {
                "mission_id": key,
                "name": "bundle.zip",
                "sha256": hashlib.sha256(response.content).hexdigest(),
                "artifacts": artifact_references(key, audit_data.get("release", {})),
                "base64": base64.b64encode(response.content).decode(),
            }
        )

    if verb == "wait":
        try:
            seconds = int(remainder.strip() or "20")
        except ValueError as exc:
            raise ValueError("Wait duration must be an integer from 1 to 30 seconds") from exc
        seconds = max(1, min(seconds, MAX_WAIT_SECONDS))
        deadline = asyncio.get_running_loop().time() + seconds
        while True:
            response = await client.get(path)
            response.raise_for_status()
            job = response.json()
            if job.get("state") != "Running":
                break
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                break
            await asyncio.sleep(min(2, remaining))
        return json.dumps(await mission_status(client, key, job))

    response = await client.get(path)
    response.raise_for_status()
    return json.dumps(await mission_status(client, key, response.json()))


async def quick_budget(command, sender, seed):
    """Public, bounded specialist tasks; never touches private scheduler data."""
    if parse_request(command) is None:
        return None
    reply, worked = specialist_result(command)
    if worked:
        record_success(sender, seed)
    return reply


def main():
    seed = os.getenv("TINY_MAILBOX_SEED") or os.getenv("AGENT_SEED", "")
    allowed = {
        sender.strip()
        for sender in os.getenv("TINY_MAILBOX_SENDERS", "").split(",")
        if sender.strip()
    }
    if len(seed) < 32 or not allowed or not all(
        sender.startswith("agent1") for sender in allowed
    ):
        raise ValueError(
            "Configure a strong persistent seed and an explicit Agentverse sender allowlist"
        )
    base_url, headers = scheduler_client_config()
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
        request_text = " ".join(
            content.text for content in msg.content if isinstance(content, TextContent)
        )
        request_hash = hashlib.sha256(request_text.encode()).hexdigest()
        ctx.logger.info(
            f"ACP request sender={sender} chars={len(request_text)} sha256={request_hash}"
        )

        reply = specialist_result("help")[0]
        quick = None
        if len(request_text) <= MAX_REQUEST_CHARS:
            try:
                quick = await asyncio.wait_for(
                    quick_budget(request_text, sender, seed), timeout=4
                )
            except TimeoutError:
                reply = "ElfWorks: specialist request timed out; please try again."

            if quick is not None:
                reply = quick
            elif sender not in allowed:
                reply = (
                    "ElfWorks CEO: full mission planning is restricted to authorised "
                    "Agentverse senders. Ask the company administrator to add your "
                    "agent address to TINY_MAILBOX_SENDERS."
                )
            else:
                try:
                    async with httpx.AsyncClient(
                        base_url=base_url,
                        headers=headers,
                        trust_env=False,
                        timeout=httpx.Timeout(48.0, connect=5.0),
                    ) as client:
                        reply = await asyncio.wait_for(
                            dispatch(client, request_text), timeout=50
                        )
                except httpx.HTTPStatusError as exc:
                    detail = exc.response.text[:240]
                    reply = (
                        f"Scheduler rejected request ({exc.response.status_code}): "
                        f"{detail}"
                    )
                except (ValueError, TypeError, httpx.RequestError, TimeoutError):
                    reply = (
                        "Invalid request, scheduler timeout, or scheduler unavailable. "
                        "For a plan timeout, check the ElfWorks office before submitting "
                        "the same mission again."
                    )
        else:
            reply = f"Request too long; limit is {MAX_REQUEST_CHARS} characters."

        try:
            response_data = json.loads(reply)
            mission_id = response_data.get("mission_id") or response_data.get("project")
            state = response_data.get("state")
        except (TypeError, json.JSONDecodeError):
            mission_id, state = None, None
        response_hash = hashlib.sha256(reply.encode()).hexdigest()
        ctx.logger.info(
            f"ACP response sender={sender} mission_id={mission_id} "
            f"state={state} sha256={response_hash}"
        )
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
    print("ElfWorks CEO Agentverse address:", agent.address, flush=True)
    agent.run()


if __name__ == "__main__":
    main()
