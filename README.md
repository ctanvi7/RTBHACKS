# TinyCorp · One person. An entire company.

[Open the browser demo](https://tinycorp-winter-hq-7.rnkfbr6tdd.chatgpt.site) · Simulated tasks only.

Run a small event-planning team from a snowy miniature office. A founder can turn an event brief into a coordinated programme, budget, brand kit and registration draft. This first release focuses on the Christmas college fundraiser.

## Try it

Select **Explore demo**, review the 200-guest ₹25,000 brief, choose **Review plan**, then **Approve & start**. If you removed a required employee, hire them from the plan. Follow activity in the office, inspect Quality Court, then open **Deliverables** and choose **bundle.zip**. **Replay** steps through recorded outputs. Open Projects to switch missions.

Demo mode uses local templates with a short delay between stages for visibility. Costs are illustrative. The registration form is a preview and stores nothing. Browser storage belongs to the current browser profile. Avoid entering sensitive information.

## Run the real agents

Use Node 24 and Python 3.12. Run one process on a trusted machine.

```sh
npm ci
npm run build
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn backend.local:app --host 127.0.0.1 --port 8000
```

On Windows use .venv\Scripts\activate in Command Prompt. Open http://127.0.0.1:8000, choose Explore demo to open the example brief, then switch Execution mode to Local tools before reviewing the plan. Six local Fetch.ai uAgents execute deterministic campus planning tools. Review the proposed plan before approving. Use Replay to download the audit and Deliverables for verified files.

For optional Gemini planning, role guidance and review, set GEMINI_API_KEY and GEMINI_MODEL on the server before starting it (use an active model ID from AI Studio). Alternatively configure OPENAI_API_KEY and OPENAI_MODEL. Gemini takes precedence when both Gemini variables are set. Select AI provider in the execution mode. The legacy wire value is openai. Run python -m backend.doctor --probe gemini --allow-cost to test structured inference. Planning and execution can incur charges. TINY_AGENT_SEED optionally maintains stable local identities. Keep all secrets outside the frontend and git.

The anonymous owner cookie and SQLite database are for trusted loopback use. Do not expose the API publicly. The hosted static demo cannot run Python.

See [architecture](ARCHITECTURE.md), [verification](IMPLEMENTATION_STATUS.md) and [asset credits](ASSET_CREDITS.md).

## Office workstations

Use the Founder room to resolve decisions, Brain to approve reusable guidance, Team to inspect hiring gaps, Court to inspect review attempts, Vault to compare and revise deliveries, and Plan to replay recorded work. On a new mission, select the campaign colour checkpoint to let finance, research and scheduling finish while design waits. In Vault, change budget or attendance and preview the affected files before approving. Past releases remain downloadable. Company knowledge and file-level reviews use the local server.

[Four-minute fundraiser walkthrough](DEMO.md)

[Provider configuration and authenticated hosting](SPONSORS.md)
