# Four-minute Christmas fundraiser demo

Before presenting, follow the single-process setup in README. Open the local office at http://127.0.0.1:8000 in a fresh browser profile. Leave all six employees hired. The local tools walkthrough needs no API credentials.

| Time | Action | What to show |
|---|---|---|
| 0:00–0:35 | Click **Explore demo**. Choose **Local tools** in Execution mode. Keep the Christmas brief, 200 guests and ₹25,000. Tick the campaign colours checkpoint. | The brief requests an event schedule, budget, branding and registration page. |
| 0:35–1:10 | Click **Review plan**. Point out Finn’s dependency on Ivy’s research, then **Approve & start**. | Approval authorises this plan. Research, finance and scheduling can complete while design waits. |
| 1:10–1:50 | Open **Founder Inbox** and choose **Midnight**. Open **Quality Court** when delivery finishes. | Show which tasks waited and the actual file checks in Nova’s latest review. |
| 1:50–2:40 | Open **Deliverables**. Show the page preview, try a sample name, then download **bundle.zip**. Open the workbook and event report. | The budget reconciles to ₹25,000. The registration preview collects no data. |
| 2:40–3:25 | In **Living documents**, change Budget to 25500, leave Guests at 200, select **Preview impact**, then **Approve revisions**. Reopen delivery and expand v2. | Compare the two releases. This edit rebuilds finance, QA and packaging. The original schedule, branding, research and page hashes still match. |
| 3:25–4:00 | Open **Replay**. Jump to an approval or tool event, then advance to release. | The timeline uses recorded activity. Replay runs without provider calls. |

If only the public site is available, use the labelled simulated walkthrough. For a reproducible backend trace after installation, run the fundraiser driver from the repository root.

```sh
TRACE_DIR=../fundraiser-proof python -m tests.mission
```

On PowerShell, set `$env:TRACE_DIR='../fundraiser-proof'` first, then run `python -m tests.mission`. The driver uses a temporary database and writes the files and trace to the selected directory.
