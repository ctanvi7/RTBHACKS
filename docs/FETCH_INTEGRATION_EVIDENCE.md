# Fetch.ai & ASI:One Integration Evidence

> Branch: `v4/fetch-integration` (base commit `7e9b14d` from `elfworks-final-hardening`)
> Prior Fetch.ai commits preserved: [`99f1631`](https://github.com/ctanvi7/RTBHACKS/commit/99f1631ac70a93e0cc8eef77bf190e4163d18083), [`19549b6`](https://github.com/ctanvi7/RTBHACKS/commit/19549b6c616d638919f742f28aae679853646080)
> No secrets, seeds, tokens, cookies, or private user data are included in this document.

## 1. Existing CEO Agent Identity & Live Agentverse Verification

Verified directly against the public Agentverse Almanac and Search APIs on `2026-12-21T10:53:22Z`:

| Field | Verified value |
| :--- | :--- |
| Agent name | `ElfWorks CEO` |
| Address (preserved) | `agent1qdmldfj5rvzugdsq0a9yhx52jezhryzznnuvr2cay43vh8axwrea5fmx4wm` |
| Public Agentverse profile | https://agentverse.ai/agents/details/agent1qdmldfj5rvzugdsq0a9yhx52jezhryzznnuvr2cay43vh8axwrea5fmx4wm/profile (HTTP `200`) |
| Public ASI:One profile | https://asi1.ai/ai/agent1qdmldfj5rvzugdsq0a9yhx52jezhryzznnuvr2cay43vh8axwrea5fmx4wm (returned HTTP `429` to automated `curl`) |
| Almanac status | `active` |
| Connection type | `mailbox` (`https://agentverse.ai/v2/agents/mailbox/submit`) |
| Almanac expiry | `2027-01-11T10:39:27.270825Z` |
| Registered protocols | `AgentChatProtocol` v0.3.0 (`proto:30a801ed3a83f9a0ff0a9f1e6fe958cb91da1fc2218b153df7b6cbf87bd33d62`), `Default` v0.1.0 (`proto:b5165e616e3f21427502f7ec0e79754ff5a76c0b13ac89e335e92ae854b1ff90`) |
| Unresponsive | `false` |
| Existing recorded interactions | `total_interactions: 2`, `recent_interactions: 2` (prior to this branch) |
| Profile metadata gaps | `description: ""`, `readme: ""`, `starter_prompts: null` (manual Agentverse dashboard action required) |

### Live Render workspace status (`https://elfworks.onrender.com/api/v1/status`)

Verified HTTP `200` on `2026-12-21`:

- `enabled`: `true`, `tools`: `true`
- Local specialist Fetch.ai addresses reported by the live backend:
  - Olivia: `agent1qt0dal5zgv7vzh43f5ja7lan4l3sey8a00vd6fpzh0ayv93f89clkmh38mg`
  - Ivy: `agent1qfaze97eqtd4tqka9ght9ymdmddl65tutvfgsycsd5t3s7fyl69u76feaam`
  - Max: `agent1q0a7uchehwwvwy30989q57ksg5uytyh6c0yhpk537r879um5rsaxgw3cwqd`
  - Mia: `agent1qg8uz392q427hswmsnq2ms7hkkqld44xryfdes3v9vzamvur78ayjx5x5zs`
  - Finn: `agent1qtx9mltv7rqavye5gf06rm3vwnawh9zcnnss9kgnqa2w7zmjmenfqzng55g`
  - Nova: `agent1qgdepgs8l2874xsfqd7fekxxk5rf3wyakhu89kh8kqn2e0yseecujuk5rff`

## 2. Official Protocol Verification

Verified against both the live Almanac manifest endpoint and the pinned `uagents==0.26.1` SDK (`uagents_core.contrib.protocols.chat`):

- Protocol: `AgentChatProtocol` `0.3.0` (`proto:30a801ed3a83f9a0ff0a9f1e6fe958cb91da1fc2218b153df7b6cbf87bd33d62`)
- `ChatMessage` fields: `timestamp`, `msg_id`, `content`
- `ChatAcknowledgement` fields: `timestamp`, `acknowledged_msg_id`, `metadata`
- Content blocks used: `TextContent`, `MetadataContent`, `StartSessionContent`, `EndSessionContent`

## 3. End-to-End Mission Verification (Local Handler + Real Scheduler + Live Research)

> **Important scope note:** Because `TINY_MAILBOX_SEED` / `AGENT_SEED` and `TINY_MAILBOX_SENDERS` are not present in this development environment, this run exercised `backend.mailbox.handle_chat_message` with a synthetic authorised sender and test seed against the real FastAPI scheduler, six local Fetch.ai uAgents, and live Wikipedia research API. **A fresh live Agentverse mailbox / ASI:One round-trip remains blocked until those credentials are configured on the running mailbox host.**

### Incoming request

- Protocol message ID: `dbe2417c-de9e-4e8a-b1d2-6a3c98a221e0`
- Text: `"Create a launch plan for a student productivity application, including a market analysis, development roadmap and budget."`
- Started at: `2026-12-21T11:05:40.230215+00:00`
- Finished at: `2026-12-21T11:05:42.725172+00:00`

### Scheduler execution result

- Mission ID: `0f160d46-2528-467d-8438-b2807daac26c`
- Inferred category: `launch`
- Title: `Student productivity application`
- Mode: `tools` (deterministic local 6-agent Fetch.ai execution + live Wikipedia search API; **did not use Gemini** — `parse_mission_brief` defaults to `mode: "tools"` and no `GEMINI_API_KEY`/`GEMINI_MODEL` was present in this environment)
- Budget / people (provisional defaults flagged in response): `50000` / `100` (`defaults_used: ["budget", "people"]`)
- Approval digest: `31ef4ee83b9ffd9fe4d6376a6cd54a49b99ce5a7600d6859421774fc7dbd3ddc`
- Initial state on `approve`: `Running`
- Final state via async watcher: `Delivered`
- Completed specialists: `[0, 1, 2, 3, 4, 5]` (6/6)
- Internal uAgents messages recorded: `21`
- Protocol `ChatAcknowledgement` replies sent: `3` (for mission request, approve, and artifacts commands)
- Live Wikipedia market research hits (`sources.json`):
  - `Student` — https://en.wikipedia.org/wiki/Student
  - `Application software` — https://en.wikipedia.org/wiki/Application_software
  - `Pomodoro Technique` — https://en.wikipedia.org/wiki/Pomodoro_Technique

### Generated artifacts (SHA-256)

| Artifact | SHA-256 |
| :--- | :--- |
| `allocation.json` | `4e9f4d54183fe048b582a2be42a471acafccfc053474d69049a117e3d039fafd` |
| `bundle.zip` | `d3fab17c12b43fca5b4f6308699d57c1fd5a46e8894f8f427c110b33279e7bd3` |
| `copy.json` | `32272b5bc5d9e860b0ccc2fef0f38f94141dd301d20d43bd0f2ed6f22e2863b4` |
| `index.html` | `3cf091cf34ede80498ca42d6df86ab1a0c31fa980f56c6080e07b7ff36d16c8a` |
| `manifest.json` | `be47523f9530c0f9e810832480b9519be59f14199157b8ae6c2ac52792938b19` |
| `plan.json` | `e687a0166eb4d66ff8044499efb9c61b5ee888db2639b35289e18eaf648025fb` |
| `qa.json` | `a14e7ca9ca9886e19a303096c8e7204b89dc07e1210b096e6b070cb959efd597` |
| `sources.json` | `fa3f1e89ee6745f166b80d20d248f10a87e4947bb86c55a28aea86d1146affc9` |

### Asynchronous watcher completion message

```text
ElfWorks mission 0f160d46-2528-467d-8438-b2807daac26c delivered (6/6 specialists completed).
Verified artifacts (SHA-256):
• allocation.json: 4e9f4d54183fe048…
• bundle.zip: d3fab17c12b43fca…
• copy.json: 32272b5bc5d9e860…
• index.html: 3cf091cf34ede804…
• manifest.json: be47523f9530c0f9…
• plan.json: e687a0166eb4d66f…
• qa.json: a14e7ca9ca9886e1…
• sources.json: fa3f1e89ee6745f1…
QA summary: 3/3 file checks passed
Use 'artifacts 0f160d46-2528-467d-8438-b2807daac26c' for full digests or 'bundle 0f160d46-2528-467d-8438-b2807daac26c' to fetch the ZIP.
```

## 4. Automated Test Results

- `npm ci && npm run build`: **passed** (`dist/` built cleanly in `39.95s`; Vite chunk-size warning unchanged).
- `python -m unittest discover -s tests -v`: **36/36 passed** (`65.895s`, exit code `0`).
  - `test_api.py`, `test_doctor.py`, `test_team.py`, `test_sponsors.py`, and `test_fetch_integration.py` (13/13) all passed.
  - Resolved the two prior environment issues minimally: built `dist/` (unblocking `test_public_identity_boundary`) and added `eng.dispose()` in `tests/test_sponsors.py::test_chat_to_release` (preventing Windows SQLite `WinError 32` cleanup failure).

## 5. Render Mailbox Worker & Live ASI:One Configuration

- **Render setup (`Dockerfile` + `backend/serve.py`)**:
  - No `render.yaml` exists in the repository, so live Render dashboard env vars cannot be verified from source.
  - `Dockerfile` runs `python -m backend.serve`, which launches `python -m backend.mailbox` only when `TINY_MAILBOX_ENABLED=1` and `TINY_MAILBOX_SEED` (or `AGENT_SEED`) is set.
  - `backend/serve.py` line 12 forces `TINY_MAILBOX_SENDERS=""`, so on Render **only public `budget`/`fundraiser` specialist tools** are reachable via the mailbox subprocess; private mission routing (`mission`, `plan`, `approve`, `status`, `artifacts`, `bundle`) is intentionally disabled there.
- **Required env vars for live ASI:One execution (names only)**:
  - Render/public specialist mailbox: `TINY_MAILBOX_ENABLED=1`, `TINY_MAILBOX_SEED` (or `AGENT_SEED`), optional `TINY_MAILBOX_EXPECTED_ADDRESS`, `MS_PROJECT_ID`, `MS_INGEST_KEY`
  - Separate trusted loopback worker for full authorised mission routing: `TINY_MAILBOX_SEED` (or `AGENT_SEED`), `TINY_MAILBOX_SENDERS`, optional `TINY_MAILBOX_EXPECTED_ADDRESS`, `TINY_SCHEDULER_URL`, `TINY_MAILBOX_STATE_DB` (plus `GEMINI_API_KEY` and `GEMINI_MODEL` only if using `mode: "openai"`)
- **Manual steps required**:
  1. Confirm on Render whether `TINY_MAILBOX_ENABLED=1` and `TINY_MAILBOX_SEED` (or `AGENT_SEED`) are configured for `agent1qdmldfj5rvzugdsq0a9yhx52jezhryzznnuvr2cay43vh8axwrea5fmx4wm`.
  2. Populate empty `description`, `readme`, and `starter_prompts` in the Agentverse profile dashboard for ASI:One discovery.
  3. To execute full missions via ASI:One, run a trusted loopback scheduler + `python -m backend.mailbox` with `TINY_MAILBOX_SEED` and `TINY_MAILBOX_SENDERS` set to authorised `agent1...` sender addresses (keep `TINY_MAILBOX_EXPECTED_ADDRESS=agent1qdmldfj5rvzugdsq0a9yhx52jezhryzznnuvr2cay43vh8axwrea5fmx4wm`).
  4. Send one live ASI:One mission prompt, approve the returned `PROJECT_UUID APPROVAL_DIGEST`, confirm the async `Delivered` update, and append the live digest/timestamp/screenshots here.
