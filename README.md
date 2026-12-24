# AI Job Search Agent

**A configurable, evidence-first job discovery and application automation workflow.**

Discover openings, assess fit, prepare candidate-approved answers, execute reviewed application plans, and record positive receipts in a persistent ledger. The default is dry-run. Optional live adapters support compatible single-page career forms via Playwright and reviewed recruiting emails via authenticated SMTP.

## Interactive dashboard

**[Launch Job Agent Studio](https://job-agent-studio.plaidlark512.chatgpt.site)** — try the complete simulated workflow without signing in. Explore fictional job discovery, skill matching, application status, pending questions, follow-ups, a local scheduler and an audit log. The dashboard is a browser-local simulation, not connected to the live Python adapters. See [dashboard source and local setup](dashboard/README.md).

## What's implemented

| Stage | Capability |
|---|---|
| Discover | Read public Greenhouse job listings through its official Job Board API |
| Qualify | Country, work mode, role, fixed pay, experience, conflict, duplicate and evidence gates |
| Match | Transparent candidate-skill keyword matching with a match explanation |
| Prepare | Exact, reviewed mappings from candidate answers to application fields; resume attachment |
| Apply | Optional browser form submission or email to a verified recruiting inbox |
| Verify | Positive configured portal receipt or SMTP acceptance; ambiguous attempts held for reconciliation |
| Follow up | Send a reviewed email for a confirmed application through the SMTP adapter |
| Repeat | Local interval runner re-reads reviewed inputs; SQLite reservations suppress repeat submissions |

**Live mode is opt-in and limited to reviewed requisitions and permitted routes.** It does not universally solve arbitrary forms, logins, CAPTCHA, agreements, assessments, unverified requirements, or multi-origin career sites. Newly discovered jobs need eligibility and route evidence before execution. The project is an application automation prototype, not a hosted service.

## Recruiter demo — no accounts, credentials, or external submissions

Python 3.10+:

```bash
python -m unittest discover -s tests -v
python -m job_agent.demo
```

The demo starts a loopback-only mock ATS, submits one synthetic application over HTTP, validates a positive receipt, holds an application with an unanswered question, and blocks the duplicate on rerun. It uses fictional data and closes the local server afterward.

```text
APPLIED_PORTAL  Synthetic local ATS returned a positive receipt
HOLD            Demo form contains an unanswered required question
DUPLICATE       Prior record: APPLIED_PORTAL
local_http_submissions: 1
external_submissions: 0
```

For an actual browser-backed version of the same mock portal:

```bash
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python -m job_agent.demo --browser
JOB_AGENT_BROWSER_TEST=1 python -m unittest discover -s tests -v
```

The default suite includes the original screening tests, runtime tests, a local HTTP integration test, and a mocked SMTP test. The Chromium integration is opt-in because it requires a browser installation.

## System design

```mermaid
flowchart LR
 A[Official public job board] --> B[Listing intake]
 B --> C[Eligibility and fit screening]
 P[Local policy and reviewed facts] --> C
 C --> D{Ready and approved?}
 D -->|Missing evidence| H[Review queue]
 D -->|Yes| E[Browser or SMTP adapter]
 F[Local candidate answers and action plan] --> E
 E --> G[Atomic SQLite reservation]
 G --> I[Execute approved action]
 I --> J{Positive receipt?}
 J -->|Yes| K[Confirmed status]
 J -->|No| L[Unconfirmed; reconcile]
 K --> M[Approved follow-up]
 K --> C
 L --> C
```

## Live workflow

1. **Discover:** Use an employer's public Greenhouse board token and employer name. Output is a list of observed listings, not automatically verified candidate eligibility.

   ```bash
   python -m job_agent.runtime discover --board BOARD_TOKEN --employer "Employer Name" --output data/discovered.json
   ```

2. **Review:** Copy applicable listings into `data/jobs.json`. Confirm employment, country, role, route, open status and employer automation permission; use `examples/jobs.json` for the schema. Keep the facts current, and recheck each job before granting live approval. Configure the policy, candidate answers and exact action plan under ignored `data/`. See [configuration](workflows/live-configuration.md).

3. **Dry run:** Inspect eligibility, match reasons and the READY_FOR_REVIEW/HOLD queue. Dry-run never opens forms, sends emails or creates an application reservation.

   ```bash
   python -m job_agent.runtime run --jobs data/jobs.json --policy data/policy.json --profile data/profile.json --plans data/plans.json --ledger data/ledger.sqlite --report data/report.json
   ```

4. **Execute** after reviewing authorization for the exact requisition. Repeat `--approve` for each approved job; add `--smtp data/smtp.json` only for email applications. Browser mode opens a real browser by default.

   ```bash
   python -m job_agent.runtime run --jobs data/jobs.json --policy data/policy.json --profile data/profile.json --plans data/plans.json --ledger data/ledger.sqlite --live --approve 'exampleflow|req:demo-1'
   ```

   Add `--interval-minutes 30` to repeat while the local process runs. The existing approvals and latest input files govern each cycle; this is not background hosting or automatic discovery of new approvals.

5. Inspect ledger evidence. Reconcile any ATTEMPTED_UNCONFIRMED records manually before taking a further action.

## Safety and data handling

- Candidate answers are manually supplied, not fabricated by an LLM. The prompt templates remain optional human/AI research guidance.
- Browser mode requires explicit reviewed selectors for a single form and success receipt. It rejects uncertain destinations, unmapped required fields, password/challenge indicators, and checkbox/radio questions. Other sites may require manual steps even when not detected automatically.
- The browser context permits only the reviewed origin. Cross-origin forms/assets, login and verification are not bypassed. Inspect the target form and its terms before enabling automation.
- A reservation is recorded **before** pressing submit or sending email. A crash, network failure or uncertain outcome is never silently retried.
- SMTP server acceptance is not a recruiter confirmation or proof of final delivery.
- No live candidate details, resumes, credentials or real job records are included. Keep local files under ignored `data/`; SQLite stores minimal job/status evidence and is not encrypted.
- No claims of universal ATS compatibility or real employer submissions in the test environment.

## Repository

| Path | Purpose |
|---|---|
| `job_agent/engine.py` | Decision rules, canonical keys and ranking |
| `job_agent/runtime.py` | Discovery, approval gating, browser and mail adapters, durable ledger, recurrence |
| `job_agent/demo.py` | Local synthetic mock ATS and complete workflow demonstration |
| `tests/` | Screening, safety, receipt, duplicate, email and local integration tests |
| `dashboard/` | Interactive synthetic dashboard and nine workflow tests |
| `examples/` | Fictional inputs and schemas |
| `workflows/live-configuration.md` | Local setup and explicit action contract |
| `prompts/` | Reusable prompts for research, preparation and follow-up review |

The original deterministic screening CLI remains available:

```bash
python -m job_agent --jobs examples/jobs.json --policy examples/policy.json --ledger examples/ledger.json --as-of 2026-12-24
```

## Integrations

- [Greenhouse Job Board API](https://docs.greenhouse.io/job-board): official public listing GET; employer-authenticated POST is not used.
- [Playwright for Python](https://playwright.dev/python/docs/locators): optional browser adapter.
- Python standard library: SQLite, SMTP over TLS, JSON and local mock HTTP server.

## Project context

This project connects business requirements, reliable workflow orchestration, explicit human control, technical integration and auditable outcomes. It demonstrates both the decision and action stages instead of equating job recommendations with completed applications.
