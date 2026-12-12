# TinyCorp · One person. An entire company.

[Open the private browser demo](https://tinycorp-winter-hq-7.rnkfbr6tdd.chatgpt.site) · Owner sign-in required.

Run a small event-planning team from a snowy miniature office. A founder can turn an event brief into a coordinated programme, budget, brand kit and registration draft. This first release focuses on the Christmas college fundraiser.

## Try it

Select **Explore demo**, review the 200-guest ₹25,000 brief, choose **Review plan**, then **Approve & start**. If you removed a required employee, hire them from the plan. Follow activity in the office, inspect Quality Court, then open **Deliverables** and choose **bundle.zip**. **Replay** steps through recorded outputs. Open Projects to switch missions.

Demo mode uses local templates with a short delay between stages for visibility. Costs are illustrative. The registration form is a preview and stores nothing. Browser storage belongs to the current browser profile. Avoid entering sensitive information.

## Develop

Use Node 24 and Python 3.12. From the repository root run:

```sh
npm ci
npm test
npm run build
npm run dev
```

Open the printed Vite address. The frontend works independently. Deploy the generated dist directory to a static host for demo mode. Hash routing works without rewrite rules.

## Optional local AI service

Use a fresh environment and one Uvicorn worker. Copy .env.example to .env and set OPENAI_API_KEY and an OPENAI_MODEL that supports structured outputs. Keep these server-side. From the project root in a second terminal:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover
python -m uvicorn backend.main:app --env-file .env --host 127.0.0.1 --port 8000
```

On Windows use .venv\\Scripts\\activate in Command Prompt. Reload Vite, open New mission and switch to server AI. Planning and approved execution can incur provider charges. Vite proxies /api to the local service. Swagger is at http://127.0.0.1:8000/docs. SQLAlchemy creates tinycorp.db on startup. The six uAgents start with the configured service. No Agentverse account is required.

This service is for a trusted single-user development machine. Do not expose it publicly. Its anonymous cookie, in-process limits and local SQLite storage are insufficient for a multi-user deployment. The hosted static demo has no Python process or API key.

See [architecture](ARCHITECTURE.md), [implementation status](IMPLEMENTATION_STATUS.md) and [asset credits](ASSET_CREDITS.md).
