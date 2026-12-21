# ElfWorks · One person. An entire company.

**[Open the live ElfWorks workspace](https://elfworks.onrender.com/)** · [ASI:One specialist agent](https://asi1.ai/ai/agent1qdmldfj5rvzugdsq0a9yhx52jezhryzznnuvr2cay43vh8axwrea5fmx4wm) · [Static Vercel preview](https://elfworks-rho.vercel.app/)

ElfWorks helps solo founders and student teams turn a brief into a coordinated launch kit: research references, a plan, campaign copy, a calculated budget, a website prototype and quality-assurance files. The 3D office makes task ownership, dependencies, founder approval and recorded activity visible.

## Try the working workflow

1. Open the live workspace and choose **Build your company**. Add a company name and goal.
2. For reliable execution, select **Local tools · Fetch.ai agents, no LLM** and choose Startup launch, Static website or Event planning.
3. Try: “Plan a stationery subscription business for 200 Bengaluru students with a ₹25,000 budget, launch plan and landing page.”
4. Review and approve the plan, then open **Deliverables** to inspect the generated files and download the ZIP.
5. For an event mission, use Living Documents to preview the consequences of budget or attendance changes before approving a revision.

## What is verified

A public Render test on 21 December 2026 completed a new CampusCrate startup mission in local tools mode: six of six tasks delivered, eight file entries (including the ZIP), and three of three file checks passed. The generated landing-page preview contained the test name and brief. The local tools use deterministic workflows rather than an LLM; the demo mode is simulated.

**AI provider mode, external ASI:One task execution and remote Luxor execution require separate live verification.** The direct ASI:One agent profile is discoverable; the specialist budget command to try after sign-in is `budget 25000 200`. Do not interpret code support or a profile link as proof of a successful external run.

For event planning, costs are estimates; a registration form is a prototype and does not collect payments or registrations. Avoid submitting personal or sensitive data to the public guest workspace.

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

The anonymous owner cookie and SQLite database are for trusted loopback use. Do not expose the API publicly. The hosted static demo cannot run Python. Optional Luxor Sandbox execution uses the official SDK when TINY_LUXOR_ENABLED=1 and a host-only LUXOR_API_KEY is configured; otherwise the mission records not_executed or unavailable rather than claiming a sandbox pass.

See [architecture](ARCHITECTURE.md), [verification](IMPLEMENTATION_STATUS.md) and [asset credits](ASSET_CREDITS.md).

## Office workstations

Use the Founder room to resolve decisions, Brain to approve reusable guidance, Team to inspect hiring gaps, Court to inspect review attempts, Vault to compare and revise deliveries, and Plan to replay recorded work. On a new mission, select the campaign colour checkpoint to let finance, research and scheduling finish while design waits. In Vault, change budget or attendance and preview the affected files before approving. Past releases remain downloadable. Company knowledge and file-level reviews use the local server.

[Four-minute fundraiser walkthrough](DEMO.md)

[Provider configuration and authenticated hosting](SPONSORS.md)
