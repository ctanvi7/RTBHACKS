# Pipeline audit

Previously a text review could trigger delivery before file generation, the UI could manufacture exports and all roles could repeat on revision. Server delivery now requires a validated stored release. Demo timing and generated dialogue belong only to the simulated path.

## Reproduce

After setup in README, run these from the repository root.

```sh
npm test
npm run build
python -m unittest discover -v
TRACE_DIR=../proof python -m tests.mission
```

The last command uses a temporary database and an explicit test operator approval. Keep the resulting audit private. Set MISSION_MODE=openai alongside both server variables to run a billable provider test.

## Observed fundraiser run

Six local Fetch.ai identities exchanged 21 messages. Events 1–8 cover submission, planning and approval. Ivy selected a team quiz, acoustic showcase and bake stall. Events 14–19 show concurrent Mia and Finn assignments and acknowledgements. Olivia produced the schedule. Max used four upstream files and Nova passed 13 checks on five inputs. Events 39–40 record system packaging and release. The client downloaded each file and verified its digest. The planned allocation is ₹25,000 for 200 guests. Costs are estimates. The date, venue and beneficiary still need confirmation.

16 Python and 11 Node tests passed. Browser checks included approval, delivery, ZIP download, replay, persistence across service restart and the sandboxed registration button. A blocked submit handler was replaced with local validation. No registration or payment is collected.

## Limits

The local catalogue is curated, with no live vendor research. Planning supports the six event roles. Skill gaps use roster coverage. OpenAI credentials were absent. Real provider planning, role guidance, QA, revisions and provider errors remain unverified. Tests use fixtures for model responses, targeted revisions, throttling, invalid output and timeouts. External Agentverse messaging is outside this local implementation. The static site serves the simulated demo. The 3D bundle still triggers a Vite chunk warning.

## Submission verification

The final pass ran the production build, standalone TypeScript check, TypeScript unused-code lint, Ruff F checks, 11 Node tests, 16 Python tests and the standalone fundraiser driver. The compressed GLB decoded with 32 meshes. The landing screen rendered the furnished winter office and both entry buttons at 1366×768 and 390×844. The mobile composition leaves a substantial space between the buttons and the office.

The local integration suite tested owner isolation, approval, skill gaps, targeted corrections, cross-project memory, immutable releases and replay. Browser runs exercised the founder decision, registration interaction, ZIP download and budget amendment. Revisions now preserve earned XP. Blocked projects offer a fresh planning action. Credential discovery reads server environment variables and hides unavailable OpenAI mode.

Hardware-accelerated animation performance, touch gestures on a physical phone, clean installation on Windows and live OpenAI calls remain unverified. The security review covered local access boundaries, artifact integrity, preview isolation and secret handling. Production multi-tenant security and dependency vulnerability scanning were outside the verification performed. See [the four-minute demo](DEMO.md).

## Sponsor readiness and general projects

The local event mission delivered with 21 messages and 40 events. Separate website and startup-launch missions retrieved live Wikipedia search results for solar energy and delivered verified ZIPs. These categories build static pages, structured plans, copy, allocations and QA results. Both use the existing six-role dependency graph. Arbitrary software builds, variable-size teams and Living Document amendments for non-event projects remain incomplete.

The installed OpenAI runner was tested through its actual strict Responses transport with a controlled HTTP response. Live planning, specialist guidance, provider retries, model review and delivery remain unverified because OPENAI_API_KEY and OPENAI_MODEL were absent. Structured provider failures are covered by fixtures.

AgentChatProtocol command handling passed an integration test through the scheduler to ZIP retrieval. Agentverse registration, ASI:One discovery and external delivery remain unverified. No linked mailbox or authorised sender identity was configured. Luxor failure handling and cleanup were tested with a CLI fixture. No Luxor CLI or LUXOR_API_KEY was present for a remote VM test. The workstation displays recorded operations and delivered files. It does not stream a remote desktop.

The protected FastAPI entrypoint passed authentication, cross-company isolation and origin checks using a local test client. A Dockerfile serves the frontend and API together behind TLS with a persistent volume. No Python hosting account or public backend endpoint was provisioned. The existing hosted site serves demo mode. The container image and real reverse proxy remain unverified. See [integration setup](SPONSORS.md).

This pass exercised the official SDK transport against a controlled response and added sponsor-boundary tests alongside the existing Python and Node suites. Browser screenshots at desktop and phone sizes confirmed the office renders after the mobile framing adjustment. Max and Nova's computer targets are connected in the WebGL and software renderers. Lighting and character animation retain the previously tested implementation.

## Submission-readiness follow-up

Added secret-safe configuration diagnostics, explicit OpenAI and Luxor smoke probes, documented sponsor variables and Windows setup, and adjusted Luxor subprocess environment and cleanup error handling. These follow-up changes were source-reviewed, not executed against live services. All external provider, hosting and Shelled evidence blockers above remain open.


## V4 Luxor Sandbox execution

The V4 adapter uses the official Luxor Python SDK (luxor-ai 1.9.1) rather than shelling out to an assumed CLI interface. It runs the generated static HTML artifact in a disposable, five-minute VM with one vCPU, 1 GiB memory, and inbound/outbound networking disabled. The SDK transfers the artifact and test harness, executes a local HTTP and inline-JavaScript interaction smoke test, and returns stdout, stderr, exit status, and duration. The SDK context manager terminates the session.

Quality Court records the sandbox evidence in qa.json and the mission log. A real failed or timed-out execution targets the HTML-producing specialist for the existing bounded revision cycle. unavailable and not_executed remain explicit non-verification states. Only a real passed sandbox result sets execution_verified=true.

**Live sponsor evidence is pending.** The CI runner installed the pinned Luxor SDK, but no Luxor Workspace API key was configured and TINY_LUXOR_ENABLED remained disabled. No live sandbox ID, output, or passing execution is claimed here. The new unit tests use a controlled SDK fixture to test success, non-zero exit, command timeout, readiness failure, missing credentials, disabled execution, and Quality Court evidence handling. Those tests are not a substitute for a real Luxor run.

The current scheduler generates static HTML pages and a fixed inline registration-preview script. It does not yet generate a general-purpose student expense-tracker application or arbitrary Python/JavaScript projects. The Luxor integration tests the generated HTML artifact that the existing product actually produces; the suggested expense-tracker mission remains a broader product capability, not a verified end-to-end scenario.

For live verification, configure LUXOR_API_KEY with an lx_ Workspace key (or legacy tk_ key), set TINY_LUXOR_ENABLED=1 in a trusted backend environment, install requirements.txt, run python -m backend.doctor --probe luxor --allow-cost, then execute a real mission and retain its actual audit, sandbox ID, output, and test results. Never include keys or private environment details in sponsor evidence.


## V4 regression verification

The final V4 branch CI run 50788839478 completed successfully: 11 Node tests passed, the TypeScript production build passed, all 33 Python tests passed, and backend configuration diagnostics passed. The diagnostics confirmed the SDK was installed in CI but Luxor execution was disabled and no Workspace API key was configured. See https://github.com/ctanvi7/RTBHACKS/actions/runs/50788839478. Therefore this CI run verifies the adapter and Quality Court behavior using SDK fixtures; it is not a live Luxor Sandbox run.

The npm install step also reported one high-severity dependency advisory. It was not changed as part of this isolated sandbox integration and should be reviewed separately.
