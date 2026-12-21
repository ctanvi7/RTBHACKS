"""Optional Agentverse ingress for the existing trusted loopback scheduler.

Preserves the existing ElfWorks CEO Agentverse identity and public fast
specialist tools while routing authorised AgentChatProtocol v0.3.0 mission
requests into the real ElfWorks six-agent scheduler with deduplication,
validation, artifact references and asynchronous completion updates.
"""

import asyncio
import base64
from collections import OrderedDict
from datetime import UTC, datetime
import hashlib
import hmac
import json
import logging
import os
import re
import sqlite3
import time
from urllib.parse import urlparse
from uuid import UUID, uuid4

import httpx
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    MetadataContent,
    StartSessionContent,
    TextContent,
    chat_protocol_spec,
)

from .fetch_specialist import parse_request, record_success, specialist_result

logger = logging.getLogger("elfworks.mailbox")

CEO_ADDRESS = "agent1qdmldfj5rvzugdsq0a9yhx52jezhryzznnuvr2cay43vh8axwrea5fmx4wm"
DEFAULT_SCHEDULER_URL = "http://127.0.0.1:8000"
MAX_REQUEST_CHARS = 6000
MAX_INLINE_BUNDLE_BYTES = 256 * 1024
DEDUP_MAX_ENTRIES = 2048
DEDUP_TTL_SECONDS = 3600
IDEMPOTENCY_TTL_SECONDS = 120
WATCH_POLL_SECONDS = 2.0
WATCH_TIMEOUT_SECONDS = 180.0
TERMINAL_STATES = frozenset({"Delivered", "Blocked", "Cancelled"})
SCHEDULER_VERBS = frozenset(
    {"plan", "mission", "approve", "pause", "cancel", "status", "artifacts", "files", "bundle"}
)
_NUMBER = r"[0-9][0-9,]{0,13}"
_USAGE = (
    "ElfWorks CEO · multi-agent AI company\n"
    "Public tools: 'budget 25000 200' or 'fundraiser 25000 200'.\n"
    "Authorised mission commands:\n"
    "• mission <your mission brief> (or send a plain launch/website/event request)\n"
    "• plan {\"mode\":\"tools\",\"category\":\"launch\",\"title\":\"...\",\"goal\":\"...\",\"people\":100,\"budget\":50000}\n"
    "• approve PROJECT_UUID APPROVAL_DIGEST\n"
    "• status PROJECT_UUID | artifacts PROJECT_UUID | bundle PROJECT_UUID\n"
    "• pause PROJECT_UUID APPROVAL_DIGEST | cancel PROJECT_UUID APPROVAL_DIGEST"
)


def scheduler_cookie(seed: str, sender: str) -> str:
    """Derive an isolated scheduler session cookie for each authorised sender."""
    return hmac.new(
        seed.encode(), ("scheduler-session/" + sender).encode(), hashlib.sha256
    ).hexdigest()


def _has_control_chars(text: str) -> bool:
    return any(ord(c) < 32 and c not in "\n\r\t" for c in text)


def _validate_scheduler_url(url: str) -> str:
    cleaned = url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("TINY_SCHEDULER_URL must be a valid http(s) URL")
    return cleaned


def load_config(env: dict[str, str] | None = None) -> dict:
    """Load and validate mailbox configuration without exposing secret values."""
    source = os.environ if env is None else env
    seed = (source.get("TINY_MAILBOX_SEED") or source.get("AGENT_SEED") or "").strip()
    if len(seed) < 32:
        raise ValueError(
            "Configure a strong persistent seed (TINY_MAILBOX_SEED or AGENT_SEED, >= 32 chars)"
        )
    allowed = {
        s.strip() for s in source.get("TINY_MAILBOX_SENDERS", "").split(",") if s.strip()
    }
    if not all(s.startswith("agent1") for s in allowed):
        raise ValueError("All TINY_MAILBOX_SENDERS entries must be valid agent1 addresses")
    expected_address = source.get("TINY_MAILBOX_EXPECTED_ADDRESS", "").strip()
    if expected_address and not expected_address.startswith("agent1"):
        raise ValueError("TINY_MAILBOX_EXPECTED_ADDRESS must start with agent1")
    scheduler_url = _validate_scheduler_url(
        source.get("TINY_SCHEDULER_URL", DEFAULT_SCHEDULER_URL)
    )
    state_db = source.get("TINY_MAILBOX_STATE_DB", "").strip() or None
    return {
        "seed": seed,
        "allowed": allowed,
        "expected_address": expected_address or None,
        "scheduler_url": scheduler_url,
        "state_db": state_db,
    }


def _extract_amount(text: str) -> int | None:
    matches = re.findall(
        rf"(?:₹\s*|\bINR\s*|\bbudget\s*(?:of|is|:|=)?\s*(?:₹\s*|INR\s*)?)({_NUMBER})(?![\d.,])",
        text,
        re.I,
    )
    values = {int(x.replace(",", "")) for x in matches if int(x.replace(",", "")) > 0}
    return next(iter(values)) if len(values) == 1 else None


def _extract_people(text: str) -> int | None:
    matches = re.findall(
        rf"(?:\bfor\s+)?({_NUMBER})\s+(?:guests?|students?|attendees?|participants?|people|users?|customers?)\b",
        text,
        re.I,
    )
    values = {int(x.replace(",", "")) for x in matches if int(x.replace(",", "")) > 0}
    return next(iter(values)) if len(values) == 1 else None


def _infer_category(text: str) -> str:
    low = text.casefold()
    if re.search(r"\b(fundrais(?:er|ing)|charity\s+event|concert|festival|conference|meetup|workshop|gala|party|campus\s+event)\b", low):
        return "event"
    if re.search(r"\b(launch|startup|product|application|app|saas|business|roadmap|market\s+analysis|go[- ]to[- ]market|campaign)\b", low):
        return "launch"
    if re.search(r"\b(website|landing\s+page|web\s+page|portfolio|site)\b", low):
        return "website"
    return "launch"


def _derive_title(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text.strip())
    match = re.search(
        r"\b(?:for|about|called|named)\s+(?:a|an|the)\s+([^,.;:\n]{3,70})",
        cleaned,
        re.I,
    )
    candidate = match.group(1).strip() if match else cleaned.split(".")[0].split(",")[0].strip()
    candidate = re.sub(r"\s+(?:with|including|using|under|for\s+\d+).*$", "", candidate, flags=re.I).strip()
    candidate = (candidate or "ElfWorks mission")[:75]
    return candidate[0].upper() + candidate[1:]


def is_mission_prompt(text: str) -> bool:
    """Detect natural-language mission requests meant for the six-agent scheduler."""
    cleaned = text.strip()
    if len(cleaned) < 12 or _has_control_chars(cleaned):
        return False
    verb = cleaned.split(None, 1)[0].casefold()
    if verb in SCHEDULER_VERBS or verb in {"help", "hi", "hello", "hey", "budget", "fundraiser"}:
        return False
    words = re.findall(r"[^\W\d_]+", cleaned.lower())
    if len(set(words)) < 3:
        return False
    return bool(
        re.search(
            r"\b(create|plan|build|launch|design|prepare|develop|make|organi[sz]e|produce|draft)\b",
            cleaned,
            re.I,
        )
        and re.search(
            r"\b(plan|launch|roadmap|market|budget|website|landing\s+page|app|application|product|startup|business|fundrais(?:er|ing)|event|campaign|strategy|project|site)\b",
            cleaned,
            re.I,
        )
    )


def parse_mission_brief(text: str) -> tuple[dict, list[str]]:
    """Convert natural-language mission text into a Brief payload and defaults list."""
    goal = text.strip()
    if len(goal) < 12 or len(goal) > 3000:
        raise ValueError("Mission brief must be between 12 and 3000 characters.")
    if _has_control_chars(goal):
        raise ValueError("Mission brief contains invalid control characters.")
    words = re.findall(r"[^\W\d_]+", goal.lower())
    if len(set(words)) < 3:
        raise ValueError("Mission brief needs at least three distinct words.")
    category = _infer_category(goal)
    defaults_used: list[str] = []
    budget = _extract_amount(goal)
    if budget is None:
        budget = 25000 if category == "event" else 50000
        defaults_used.append("budget")
    people = _extract_people(goal)
    if people is None:
        people = 200 if category == "event" else 100
        defaults_used.append("people")
    title = _derive_title(goal)
    brief = {
        "title": title,
        "goal": goal,
        "category": category,
        "mode": "tools",
        "people": people,
        "budget": budget,
        "research_topic": title[:100],
        "notes": "",
        "team": list(range(6)),
    }
    return brief, defaults_used


class RequestDeduplicator:
    """Prevents duplicate execution for repeated message IDs or mission prompts."""

    def __init__(
        self,
        *,
        db_path: str | None = None,
        max_entries: int = DEDUP_MAX_ENTRIES,
        msg_ttl: float = DEDUP_TTL_SECONDS,
        idempotency_ttl: float = IDEMPOTENCY_TTL_SECONDS,
        clock=time.time,
    ):
        self.max_entries = max_entries
        self.msg_ttl = msg_ttl
        self.idempotency_ttl = idempotency_ttl
        self._clock = clock
        self._messages: OrderedDict[tuple[str, str], float] = OrderedDict()
        self._missions: OrderedDict[tuple[str, str], tuple[float, str]] = OrderedDict()
        self._conn: sqlite3.Connection | None = None
        if db_path:
            self._conn = sqlite3.connect(db_path)
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS seen_messages ("
                "sender TEXT NOT NULL, msg_id TEXT NOT NULL, seen_at REAL NOT NULL, "
                "PRIMARY KEY (sender, msg_id))"
            )
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS mission_idempotency ("
                "sender TEXT NOT NULL, fingerprint TEXT NOT NULL, "
                "created_at REAL NOT NULL, response_json TEXT NOT NULL, "
                "PRIMARY KEY (sender, fingerprint))"
            )
            self._conn.commit()

    def _prune(self, now: float) -> None:
        while self._messages:
            key, seen_at = next(iter(self._messages.items()))
            if len(self._messages) <= self.max_entries and now - seen_at < self.msg_ttl:
                break
            self._messages.popitem(last=False)
        while self._missions:
            key, (created_at, _) = next(iter(self._missions.items()))
            if len(self._missions) <= self.max_entries and now - created_at < self.idempotency_ttl:
                break
            self._missions.popitem(last=False)

    def claim_message(self, sender: str, msg_id: str) -> bool:
        """Return True on first receipt of (sender, msg_id), False if duplicate."""
        now = self._clock()
        self._prune(now)
        key = (sender, str(msg_id))
        if self._conn is not None:
            self._conn.execute(
                "DELETE FROM seen_messages WHERE seen_at <= ?", (now - self.msg_ttl,)
            )
            row = self._conn.execute(
                "SELECT 1 FROM seen_messages WHERE sender = ? AND msg_id = ?", key
            ).fetchone()
            if row is not None:
                return False
            self._conn.execute(
                "INSERT INTO seen_messages (sender, msg_id, seen_at) VALUES (?, ?, ?)",
                (sender, str(msg_id), now),
            )
            self._conn.commit()
            return True
        if key in self._messages and now - self._messages[key] < self.msg_ttl:
            return False
        self._messages[key] = now
        self._messages.move_to_end(key)
        self._prune(now)
        return True

    @staticmethod
    def fingerprint(text: str) -> str:
        normalized = re.sub(r"\s+", " ", text.strip()).casefold()
        return hashlib.sha256(normalized.encode()).hexdigest()

    def get_mission(self, sender: str, text: str) -> str | None:
        """Return cached mission JSON response if an identical request arrived recently."""
        now = self._clock()
        fp = self.fingerprint(text)
        if self._conn is not None:
            self._conn.execute(
                "DELETE FROM mission_idempotency WHERE created_at <= ?",
                (now - self.idempotency_ttl,),
            )
            row = self._conn.execute(
                "SELECT response_json FROM mission_idempotency "
                "WHERE sender = ? AND fingerprint = ?",
                (sender, fp),
            ).fetchone()
            self._conn.commit()
            return row[0] if row else None
        key = (sender, fp)
        entry = self._missions.get(key)
        if entry and now - entry[0] < self.idempotency_ttl:
            return entry[1]
        if entry:
            self._missions.pop(key, None)
        return None

    def record_mission(self, sender: str, text: str, response_json: str) -> None:
        now = self._clock()
        fp = self.fingerprint(text)
        if self._conn is not None:
            self._conn.execute(
                "INSERT OR REPLACE INTO mission_idempotency "
                "(sender, fingerprint, created_at, response_json) VALUES (?, ?, ?, ?)",
                (sender, fp, now, response_json),
            )
            self._conn.commit()
            return
        key = (sender, fp)
        self._missions[key] = (now, response_json)
        self._missions.move_to_end(key)
        self._prune(now)

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None


def _is_http_status_error(exc: Exception) -> bool:
    return isinstance(exc, httpx.HTTPStatusError) or (
        type(exc).__name__ == "HTTPStatusError"
        and getattr(getattr(exc, "response", None), "status_code", None) is not None
    )


def format_http_error(exc: Exception) -> str:
    """Return a concise, secret-free error message for scheduler HTTP failures."""
    code = exc.response.status_code
    mapping = {
        401: "Scheduler authentication failed (401).",
        403: "Scheduler denied this request (403).",
        404: "Mission or artifact not found (404).",
        409: "Scheduler rejected the state transition or stale plan digest (409).",
        422: "Invalid mission brief or infeasible budget/constraints (422).",
        429: "Scheduler rate limit reached (429). Retry shortly.",
        502: "Upstream planning provider rejected the request (502).",
        503: "AI provider credentials are unavailable on the scheduler (503). Use mode 'tools' or configure server credentials.",
        504: "Scheduler planning timed out (504). Retry shortly.",
    }
    return mapping.get(code, f"Scheduler rejected request ({code}).")


def _parse_project_uuid(raw: str) -> str:
    token = raw.strip()
    if not token:
        raise ValueError("Missing project ID.")
    return str(UUID(token))


async def _create_mission(
    client,
    brief: dict,
    *,
    defaults_used: list[str] | None = None,
) -> str:
    payload = {"notes": "", "team": list(range(6)), **brief}
    response = await client.post("/api/v1/projects", json=payload)
    response.raise_for_status()
    project = response.json()
    key = project["key"]
    plan_hash = project["plan_hash"]
    result = {
        "project": key,
        "state": project.get("state", "Approval"),
        "category": project.get("category", payload.get("category", "event")),
        "title": payload.get("title", ""),
        "mode": project.get("mode", payload.get("mode", "tools")),
        "budget": project.get("budget", payload.get("budget")),
        "people": project.get("people", payload.get("people")),
        "plan": project["plan"],
        "approval_digest": plan_hash,
        "next_action": f"approve {key} {plan_hash}",
    }
    if defaults_used:
        result["defaults_used"] = defaults_used
    return json.dumps(result)


async def dispatch(client, command: str) -> str:
    """Route an authorised command into the ElfWorks FastAPI scheduler."""
    stripped = command.strip()
    if not stripped or _has_control_chars(stripped):
        return _USAGE
    verb_raw, _, argument = stripped.partition(" ")
    verb = verb_raw.casefold()
    argument = argument.strip()

    if verb == "help":
        return _USAGE

    if verb == "plan":
        try:
            brief = json.loads(argument)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid plan JSON.") from exc
        if not isinstance(brief, dict):
            raise ValueError("Plan payload must be a JSON object.")
        return await _create_mission(client, brief)

    if verb == "mission":
        brief, defaults_used = parse_mission_brief(argument)
        return await _create_mission(client, brief, defaults_used=defaults_used)

    if verb not in ("status", "approve", "pause", "cancel", "artifacts", "files", "bundle"):
        if is_mission_prompt(stripped):
            brief, defaults_used = parse_mission_brief(stripped)
            return await _create_mission(client, brief, defaults_used=defaults_used)
        return _USAGE

    key_part, _, approval = argument.partition(" ")
    key = _parse_project_uuid(key_part)
    approval = approval.strip()
    path = "/api/v1/projects/" + key

    if verb in ("approve", "pause", "cancel"):
        if not approval:
            raise ValueError(f"Missing approval digest. Use: {verb} PROJECT DIGEST")
        target_state = {"approve": "Running", "pause": "Paused", "cancel": "Cancelled"}[verb]
        response = await client.post(
            path,
            json=dict(state=target_state, team=list(range(6)), plan_hash=approval),
        )
        response.raise_for_status()
        job = response.json()
        return json.dumps(
            {
                "project": key,
                "state": job["state"],
                "done": job["done"],
                "files": job["files"],
                "plan_hash": job.get("plan_hash", approval),
            }
        )

    if verb in ("artifacts", "files"):
        response = await client.get(path + "/audit")
        response.raise_for_status()
        audit = response.json()
        release = audit.get("release", {})
        return json.dumps(
            {
                "project": key,
                "state": audit["state"],
                "done": audit["done"],
                "artifacts": [
                    {"name": name, "sha256": sha} for name, sha in sorted(release.items())
                ],
                "messages_count": len(audit.get("messages", [])),
                "bundle_sha256": release.get("bundle.zip"),
            }
        )

    if verb == "bundle":
        response = await client.get(path + "/files/bundle.zip")
        response.raise_for_status()
        raw = response.content
        sha = hashlib.sha256(raw).hexdigest()
        if len(raw) <= MAX_INLINE_BUNDLE_BYTES:
            return json.dumps(
                {
                    "project": key,
                    "name": "bundle.zip",
                    "sha256": sha,
                    "size_bytes": len(raw),
                    "base64": base64.b64encode(raw).decode(),
                }
            )
        return json.dumps(
            {
                "project": key,
                "name": "bundle.zip",
                "sha256": sha,
                "size_bytes": len(raw),
                "base64_omitted": True,
                "reason": (
                    f"Bundle ({len(raw)} bytes) exceeds inline mailbox limit "
                    f"({MAX_INLINE_BUNDLE_BYTES} bytes). Use 'artifacts {key}' "
                    "for verified file digests or download from the ElfWorks workspace."
                ),
            }
        )

    response = await client.get(path)
    response.raise_for_status()
    job = response.json()
    return json.dumps(
        {
            "project": key,
            "state": job["state"],
            "done": job["done"],
            "files": job["files"],
            "results": job.get("results", {}),
            "review": job.get("review"),
            "plan_hash": job.get("plan_hash", ""),
        }
    )


def _extract_metadata(reply: str) -> dict[str, str]:
    try:
        parsed = json.loads(reply)
    except (json.JSONDecodeError, TypeError):
        return {}
    if not isinstance(parsed, dict):
        return {}
    meta: dict[str, str] = {}
    for key, label in (
        ("project", "project"),
        ("state", "state"),
        ("approval_digest", "plan_hash"),
        ("sha256", "bundle_sha256"),
        ("bundle_sha256", "bundle_sha256"),
    ):
        value = parsed.get(key)
        if isinstance(value, str) and value:
            meta[label] = value
    return meta


def _should_end_session(reply: str, *, is_public: bool, is_greeting: bool) -> bool:
    if is_greeting:
        return False
    if is_public:
        return True
    try:
        parsed = json.loads(reply)
    except (json.JSONDecodeError, TypeError):
        return True
    if not isinstance(parsed, dict):
        return True
    state = parsed.get("state")
    if state in ("Approval", "Running", "Paused", "Waiting", "Planning"):
        return False
    return True


def build_reply_message(
    text: str,
    *,
    metadata: dict[str, str] | None = None,
    end_session: bool = False,
) -> ChatMessage:
    """Build an AgentChatProtocol v0.3.0 ChatMessage with explicit fields."""
    content = [TextContent(type="text", text=text)]
    if metadata:
        safe_meta = {str(k): str(v) for k, v in metadata.items() if v}
        if safe_meta:
            content.append(MetadataContent(type="metadata", metadata=safe_meta))
    if end_session:
        content.append(EndSessionContent(type="end-session"))
    return ChatMessage(timestamp=datetime.now(UTC), msg_id=uuid4(), content=content)


def build_ack(msg_id: UUID) -> ChatAcknowledgement:
    return ChatAcknowledgement(timestamp=datetime.now(UTC), acknowledged_msg_id=msg_id)


def _format_watch_update(key: str, job: dict, audit: dict | None = None) -> tuple[str, dict[str, str], bool]:
    state = job.get("state", "Unknown")
    done = job.get("done", [])
    meta: dict[str, str] = {"project": key, "state": state}
    if state == "Delivered":
        release = (audit or {}).get("release", {})
        if release.get("bundle.zip"):
            meta["bundle_sha256"] = release["bundle.zip"]
        lines = [
            f"ElfWorks mission {key} delivered ({len(done)}/6 specialists completed).",
        ]
        if release:
            lines.append("Verified artifacts (SHA-256):")
            for name, sha in sorted(release.items()):
                lines.append(f"• {name}: {sha[:16]}…")
        elif job.get("files"):
            lines.append("Artifacts: " + ", ".join(job["files"]))
        if job.get("review"):
            lines.append(f"QA summary: {job['review'].splitlines()[0]}")
        lines.append(f"Use 'artifacts {key}' for full digests or 'bundle {key}' to fetch the ZIP.")
        return "\n".join(lines), meta, True
    if state == "Waiting":
        return (
            f"ElfWorks mission {key} is waiting for a founder decision in the workspace "
            f"({len(done)}/6 specialists completed).",
            meta,
            False,
        )
    if state == "Blocked":
        reason = "execution_error"
        for event in reversed(job.get("log", [])):
            if event.get("kind") == "error":
                reason = event.get("code") or event.get("info") or reason
                break
        meta["error_code"] = str(reason)
        return (
            f"ElfWorks mission {key} stopped ({state}: {reason}). "
            f"Completed {len(done)}/6 specialists. No files were released.",
            meta,
            True,
        )
    if state == "Cancelled":
        return (
            f"ElfWorks mission {key} was cancelled ({len(done)}/6 specialists completed).",
            meta,
            True,
        )
    return (
        f"ElfWorks mission {key} status: {state} ({len(done)}/6 specialists completed).",
        meta,
        False,
    )


async def watch_project(
    send_fn,
    sender: str,
    key: str,
    *,
    client_factory,
    poll_interval: float = WATCH_POLL_SECONDS,
    timeout: float = WATCH_TIMEOUT_SECONDS,
) -> dict | None:
    """Poll an executing mission and push completion/waiting/failure updates."""
    deadline = time.monotonic() + timeout
    last_state = None
    try:
        async with client_factory() as client:
            while time.monotonic() < deadline:
                response = await client.get("/api/v1/projects/" + key)
                response.raise_for_status()
                job = response.json()
                state = job.get("state")
                if state in TERMINAL_STATES or state == "Waiting":
                    audit = None
                    if state == "Delivered":
                        audit_resp = await client.get("/api/v1/projects/" + key + "/audit")
                        if audit_resp.is_success:
                            audit = audit_resp.json()
                    text, meta, end_session = _format_watch_update(key, job, audit)
                    await send_fn(
                        sender,
                        build_reply_message(text, metadata=meta, end_session=end_session),
                    )
                    return job
                last_state = state
                await asyncio.sleep(poll_interval)
    except asyncio.CancelledError:
        raise
    except (httpx.HTTPError, ValueError, KeyError):
        logger.warning("Watcher failed for mission %s", key)
        await send_fn(
            sender,
            build_reply_message(
                f"ElfWorks could not finish tracking mission {key}. Check with 'status {key}'.",
                metadata={"project": key, "state": last_state or "Unknown"},
                end_session=False,
            ),
        )
        return None
    await send_fn(
        sender,
        build_reply_message(
            f"ElfWorks mission {key} is still {last_state or 'Running'}. Check with 'status {key}'.",
            metadata={"project": key, "state": last_state or "Running"},
            end_session=False,
        ),
    )
    return None


async def quick_budget(command, sender, seed):
    """Public, bounded specialist tasks; never touches private scheduler data."""
    if parse_request(command) is None:
        return None
    reply, worked = await asyncio.to_thread(specialist_result, command)
    if worked:
        record_success(sender, seed)
    return reply


def _is_mission_creation_command(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    verb = stripped.split(None, 1)[0].casefold()
    if verb in ("plan", "mission"):
        return True
    return is_mission_prompt(stripped)


def _is_explicit_scheduler_verb(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    return stripped.split(None, 1)[0].casefold() in SCHEDULER_VERBS


async def handle_chat_message(
    *,
    send_fn,
    sender: str,
    msg: ChatMessage,
    seed: str,
    allowed: set[str],
    dedup: RequestDeduplicator,
    client_factory,
    watchers: dict[tuple[str, str], asyncio.Task],
    poll_interval: float = WATCH_POLL_SECONDS,
    watch_timeout: float = WATCH_TIMEOUT_SECONDS,
) -> str | None:
    """Process one incoming AgentChatProtocol ChatMessage end-to-end."""
    await send_fn(sender, build_ack(msg.msg_id))

    if not dedup.claim_message(sender, str(msg.msg_id)):
        logger.info("Duplicate ChatMessage ignored (msg_id=%s)", msg.msg_id)
        return None

    has_start = any(isinstance(c, StartSessionContent) for c in msg.content)
    has_end = any(isinstance(c, EndSessionContent) for c in msg.content)
    text = " ".join(c.text for c in msg.content if isinstance(c, TextContent)).strip()

    if not text:
        if has_start:
            await send_fn(
                sender,
                build_reply_message(
                    _USAGE,
                    metadata={"agent": "ElfWorks CEO"},
                    end_session=False,
                ),
            )
            return _USAGE
        if has_end:
            return None
        await send_fn(
            sender,
            build_reply_message(_USAGE, end_session=True),
        )
        return _USAGE

    if len(text) >= MAX_REQUEST_CHARS:
        reply = "ElfWorks: request too long (maximum 6,000 characters)."
        await send_fn(sender, build_reply_message(reply, end_session=True))
        return reply

    if _has_control_chars(text):
        reply = "ElfWorks: request contains invalid control characters."
        await send_fn(sender, build_reply_message(reply, end_session=True))
        return reply

    reply = _USAGE
    is_public = False
    quick = None
    if not _is_explicit_scheduler_verb(text):
        try:
            quick = await asyncio.wait_for(quick_budget(text, sender, seed), timeout=4)
        except TimeoutError:
            reply = "ElfWorks: request timed out; try again."
            await send_fn(sender, build_reply_message(reply, end_session=True))
            return reply

    if quick is not None:
        reply = quick
        is_public = True
    elif sender not in allowed:
        if _is_explicit_scheduler_verb(text):
            reply = (
                "ElfWorks: this sender is not authorised for private mission execution. "
                "Public tools available: 'budget 25000 200' or 'fundraiser 25000 200'."
            )
            is_public = True
    else:
        is_create = _is_mission_creation_command(text)
        cached = dedup.get_mission(sender, text) if is_create else None
        if cached is not None:
            parsed_cached = json.loads(cached)
            parsed_cached["duplicate_request"] = True
            reply = json.dumps(parsed_cached)
        else:
            try:
                async with client_factory(sender) as client:
                    reply = await asyncio.wait_for(dispatch(client, text), timeout=35)
            except ValueError as exc:
                reply = f"Invalid request: {exc}"
            except Exception as exc:
                if _is_http_status_error(exc):
                    reply = format_http_error(exc)
                elif isinstance(exc, (TypeError, httpx.RequestError, TimeoutError)):
                    reply = "Invalid request or scheduler unavailable."
                else:
                    raise
            else:
                if is_create:
                    try:
                        created = json.loads(reply)
                    except (json.JSONDecodeError, TypeError):
                        created = None
                    if isinstance(created, dict) and created.get("project"):
                        dedup.record_mission(sender, text, reply)

    metadata = _extract_metadata(reply)
    end_session = _should_end_session(reply, is_public=is_public, is_greeting=False)
    await send_fn(
        sender,
        build_reply_message(reply, metadata=metadata, end_session=end_session),
    )

    if sender in allowed and not is_public and metadata.get("state") == "Running":
        project_key = metadata.get("project", "")
        watch_key = (sender, project_key)
        existing = watchers.get(watch_key)
        if project_key and (existing is None or existing.done()):
            task = asyncio.create_task(
                watch_project(
                    send_fn,
                    sender,
                    project_key,
                    client_factory=lambda: client_factory(sender),
                    poll_interval=poll_interval,
                    timeout=watch_timeout,
                )
            )
            watchers[watch_key] = task
            task.add_done_callback(lambda _t, k=watch_key: watchers.pop(k, None))

    return reply


def main():
    config = load_config()
    seed = config["seed"]
    allowed = config["allowed"]
    scheduler_url = config["scheduler_url"]
    expected_address = config["expected_address"]
    dedup = RequestDeduplicator(db_path=config["state_db"])
    watchers: dict[tuple[str, str], asyncio.Task] = {}

    agent = Agent(
        name="ElfWorks CEO",
        seed=seed,
        port=8001,
        mailbox=True,
        publish_agent_details=True,
    )
    if expected_address and agent.address != expected_address:
        raise ValueError(
            f"Derived address {agent.address} does not match expected {expected_address}"
        )
    if agent.address != CEO_ADDRESS:
        logger.warning(
            "Derived address %s differs from documented CEO address %s",
            agent.address,
            CEO_ADDRESS,
        )

    protocol = Protocol(spec=chat_protocol_spec)

    def make_client(sender: str) -> httpx.AsyncClient:
        cookie = scheduler_cookie(seed, sender)
        return httpx.AsyncClient(
            base_url=scheduler_url,
            trust_env=False,
            cookies={"tc_session": cookie},
            timeout=35,
        )

    @protocol.on_message(ChatMessage)
    async def receive(ctx: Context, sender: str, msg: ChatMessage):
        await handle_chat_message(
            send_fn=ctx.send,
            sender=sender,
            msg=msg,
            seed=seed,
            allowed=allowed,
            dedup=dedup,
            client_factory=make_client,
            watchers=watchers,
        )

    @protocol.on_message(ChatAcknowledgement)
    async def acknowledged(ctx: Context, sender: str, msg: ChatAcknowledgement):
        ctx.logger.info("Reply acknowledged %s", msg.acknowledged_msg_id)

    agent.include(protocol, publish_manifest=True)
    print("ElfWorks public agent address:", agent.address, flush=True)
    try:
        agent.run()
    finally:
        dedup.close()


if __name__ == "__main__":
    main()
