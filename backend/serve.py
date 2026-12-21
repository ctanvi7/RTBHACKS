"""Run the public web service with an optional, explicitly authorised mailbox worker."""

import os
import subprocess
import sys
from urllib.parse import urlsplit

import uvicorn


def mailbox_environment():
    if os.getenv("TINY_MAILBOX_ENABLED") != "1":
        return None

    seed = os.getenv("TINY_MAILBOX_SEED") or os.getenv("AGENT_SEED", "")
    senders = [
        sender.strip()
        for sender in os.getenv("TINY_MAILBOX_SENDERS", "").split(",")
        if sender.strip()
    ]
    origin = os.getenv("TINY_PUBLIC_ORIGIN", "").strip()
    company = os.getenv("TINY_MAILBOX_COMPANY", "").strip()
    token = os.getenv("TINY_MAILBOX_TOKEN", "")

    missing = []
    if len(seed) < 32:
        missing.append("a stable TINY_MAILBOX_SEED or AGENT_SEED")
    if not senders or not all(sender.startswith("agent1") for sender in senders):
        missing.append("an explicit TINY_MAILBOX_SENDERS Agentverse allowlist")
    if not company or not token:
        missing.append("TINY_MAILBOX_COMPANY and TINY_MAILBOX_TOKEN")
    if urlsplit(origin).scheme != "https" or not urlsplit(origin).netloc:
        missing.append("an HTTPS TINY_PUBLIC_ORIGIN")

    if missing:
        print(
            "Agentverse mailbox not started; missing/invalid configuration: "
            + ", ".join(missing),
            flush=True,
        )
        return None

    env = dict(os.environ, PYTHONUNBUFFERED="1")
    # The public middleware requires the exact HTTPS origin and Origin header.
    env["TINY_BASE_URL"] = origin.rstrip("/")
    env["TINY_MAILBOX_SENDERS"] = ",".join(senders)
    return env


def main():
    child = None
    env = mailbox_environment()
    if env is not None:
        child = subprocess.Popen(
            [sys.executable, "-m", "backend.mailbox"],
            env=env,
        )
    try:
        uvicorn.run(
            "backend.public:app",
            host="0.0.0.0",
            port=int(os.getenv("PORT", "8000")),
        )
    finally:
        if child is not None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    main()
