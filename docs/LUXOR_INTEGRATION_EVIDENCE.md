# Luxor Sandbox integration evidence

## Implementation

- Repository: https://github.com/ctanvi7/RTBHACKS
- Development branch: v4/luxor-integration
- Base branch: elfworks-final-hardening
- Base commit: 7e9b14de5c1767f27740bcec7193202cbdb05731
- Adapter: backend/workstation.py
- Scheduler integration: backend/team.py
- Quality Court: backend/artifacts.py and backend/projects.py
- Tests: tests/test_workstation.py

The adapter uses the official Python SDK, pinned as luxor-ai 1.9.1. It creates a disposable five-minute VM with one vCPU, 1 GiB memory, inbound networking disabled, and outbound networking disabled. The Workspace API key remains in the backend process and is not passed to the guest.

For each generated index.html, the backend transfers the exact artifact, expected title/hash metadata, and a test harness using the SDK filesystem API. The VM serves the page on loopback and verifies HTTP 200, exact served bytes, title, heading, responsive viewport metadata, and absence of external script and form submission dependencies. Node.js 24 executes the page's inline registration-preview JavaScript against a controlled DOM stub, checking the invalid-input and valid-input paths. The adapter records the real sandbox ID, exit code, stdout, stderr, duration, individual checks, network mode, and cleanup status.

Quality Court consumes the execution evidence attached to the HTML artifact. A genuine failed or timed-out result creates a targeted role-2 correction and enters the existing bounded revision cycle. unavailable and not_executed remain explicit non-verification states. Only a real passed result sets execution_verified=true.

## Verification status

**Live sponsor evidence is pending.** No Luxor Workspace API key is available to this development session, and no live Luxor VM has been created from this environment. No sandbox ID, output, or successful external execution is claimed here.

GitHub Actions run 50788839478 completed successfully on the final branch head. It reports 11/11 frontend tests passed, the TypeScript production build passed, 33/33 Python tests passed, and configuration diagnostics completed. See https://github.com/ctanvi7/RTBHACKS/actions/runs/50788839478. The Luxor SDK is installed in CI, but the diagnostics report TINY_LUXOR_ENABLED=false and no LUXOR_API_KEY. The new unit tests use a controlled SDK fixture to test success, non-zero exit, command timeout, readiness failure, missing credentials, disabled execution, cleanup, and Quality Court evidence handling. These mocked tests are not live Luxor evidence.

## Current product scope

The current scheduler generates event registration HTML and static website/launch HTML with a fixed inline script for the event registration preview. It does not yet generate a general-purpose student expense-tracker application or arbitrary Python/JavaScript projects. The Luxor integration tests the generated HTML artifact that the existing product actually produces; the suggested expense-tracker mission is not yet a supported end-to-end product scenario.

## Required live verification

1. Configure LUXOR_API_KEY with a Workspace key beginning lx_ (legacy tk_ keys are also supported).
2. Set TINY_LUXOR_ENABLED=1 in the trusted backend environment.
3. Install dependencies from requirements.txt.
4. Run python -m backend.doctor --probe luxor --allow-cost.
5. Run an actual ElfWorks mission and capture its mission audit, Luxor sandbox ID, exit status, stdout, stderr, test results, Quality Court QA artifact, and released artifact hashes.
6. Add only genuine, non-secret output to this document after the live run.

Never include API keys, environment dumps, private sandbox credentials, or user data in this document.
