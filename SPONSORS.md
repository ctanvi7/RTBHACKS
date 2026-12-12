# Sponsor integration and hosting

## OpenAI

Set OPENAI_API_KEY and OPENAI_MODEL in the server environment. Run the event mission driver from the repository root with MISSION_MODE=openai and TRACE_DIR pointing to a new directory. The driver exercises approval, specialist work, QA and release checks. Inspect trace.json and the ZIP. The default event preset runs without a brand checkpoint. Provider errors propagate to the scheduler. Model output must match its Pydantic schema.

## Agentverse

Run the ordinary loopback service on port 8000. Set TINY_MAILBOX_SEED to a persistent random secret of at least 32 characters and TINY_MAILBOX_SENDERS to the comma-separated authorised agent addresses. Run the bridge in a separate process.

```sh
python -m backend.mailbox
```

Connect the running agent's mailbox to your Agentverse account through its inspector link and configure its public profile for discovery. It publishes the official AgentChatProtocol manifest. The bridge uses its own stable CEO ingress identity and submits projects to the existing six-agent team. It acknowledges messages, isolates each authorised sender's session, and accepts the following text commands.

```text
plan {"category":"event","mode":"tools","title":"Christmas for a Cause","goal":"Plan a campus fundraiser","people":200,"budget":25000}
approve PROJECT_UUID APPROVAL_DIGEST
status PROJECT_UUID
bundle PROJECT_UUID
```

The final response contains the verified ZIP in base64 and its SHA-256. External mailbox delivery size limits remain untested. Keep the digest and address from a real ASI:One conversation before claiming discovery.

## Luxor

Install the official Luxor CLI on the Python host. Configure LUXOR_API_KEY and TINY_LUXOR_ENABLED=1 to opt into billable VM use. This adapter invokes the CLI, which accesses the Sandbox service. Max writes and packages the static page. Nova installs pinned Playwright inside her VM and renders the page with Chromium. Both retrieve and compare artifact bytes. The five-minute VM lifetime bounds orphaned sessions and cleanup also runs on errors. Select Max or Nova's desk for recorded workstation activity. The page preview uses the delivered HTML. The public container does not include the optional CLI.

## Authenticated web deployment

Build the supplied Dockerfile. Mount a writable volume at /data for UID 10001. Use one process behind a TLS reverse proxy that preserves Host and sets the HTTPS scheme. Restrict port 8000 to the proxy and configure Uvicorn's FORWARDED_ALLOW_IPS with only that proxy address. Set TINY_PUBLIC_ORIGIN to the exact HTTPS origin, with no trailing slash. Set TINY_COMPANY_TOKEN_HASHES to a JSON mapping of company usernames to SHA-256 digests of unique high-entropy random access tokens. Issue tokens privately. Browser HTTP Basic authentication supplies the company identity. Token hashes stay on the server. Keep API and frontend on this same origin. Production middleware checks write origins and persists hourly per-company POST counts. Rotate tokens by replacing the configured hash and restarting the service. The mailbox bridge targets a separate trusted loopback instance.

## Sources

- [OpenAI Agents SDK structured output](https://openai.github.io/openai-agents-python/ref/agent_output/)
- [Fetch.ai ASI:One chat protocol and mailbox registration](https://innovationlab.fetch.ai/resources/docs/examples/chat-protocol/asi-compatible-uagents)
- [Luxor Sandbox recipes](https://luxor.ai/docs/sandbox/recipes)

## Windows setup and verification

From the repository root in Command Prompt, after installing Node 24 and Python 3.12:

```bat
npm ci
npm run build
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env
python -m backend.doctor
```

Only copy the example if .env does not already exist. Edit .env locally. Never commit it. Doctor reports configuration presence, not provider availability. Explicitly opt into potentially billable probes:

```bat
python -m backend.doctor --probe openai --allow-cost
python -m backend.doctor --probe luxor --allow-cost
python -m uvicorn backend.local:app --host 127.0.0.1 --port 8000 --env-file .env
```

To run the mailbox with .env loaded, use a separate activated terminal:

```bat
python -c "from dotenv import load_dotenv; load_dotenv(); from backend.mailbox import main; main()"
```

Connect its inspector mailbox in Agentverse, authorise your actual sender address, and run plan, approve, status and bundle from ASI:One. A local protocol test does not prove external discovery. Keep screenshots and the release digest as evidence; do not share tokens or private traces.

Run the full mission locally after a successful OpenAI probe:

```bat
set MISSION_MODE=openai
set TRACE_DIR=../openai-proof
python -c "from dotenv import load_dotenv; load_dotenv(); import runpy; runpy.run_module('tests.mission',run_name='__main__')"
```

Shelled development evidence must come from an actual Shelled session, not from this repository's existing feature list.
