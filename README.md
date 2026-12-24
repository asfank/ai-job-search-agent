# AI Job Search Agent

**Evidence-first workflow orchestration for job discovery and application triage**

A configurable Python prototype for turning unstructured vacancy information into an evidence-backed application queue. It demonstrates requirements analysis, reliable workflow design, rule-based decision making and responsible AI orchestration.

> **Project scope:** A local, deterministic Python decision engine with reusable agent prompt templates and synthetic sample records. Discovery and action execution are external workflow stages; this repository does not scrape job sites, submit real applications, send email, or operate a live scheduler.

## At a glance

| Component | Implementation |
|---|---|
| Decision engine | Python 3.10+, standard library only |
| Test coverage | 22 unit tests covering eligibility, deduplication, evidence, and handoff |
| Demo | Six synthetic vacancy records with four outcome states |
| Orchestration | Five reusable prompts and a documented evidence contract |

## Capabilities
- Configurable location, employment, role, fixed-salary, equipment and conflict filters.
- Verified official opening and application-route evidence gates.
- Canonical employer/requisition deduplication, including prior unconfirmed attempts.
- Ranking by role preference, recent posting and impending deadline.
- Explicit READY, HOLD, EXCLUDE and DUPLICATE classifications with reasons.
- JSON evidence ledger and reproducible command-line report.
- Five reusable prompts documenting role discovery, application preparation, hiring-contact research, reply monitoring and campaign review.
- Human handoff for uncertainty, security checks, required questions and restricted assessments.

## Architecture

```mermaid
flowchart TD
 A[Employer listings and authorized job alerts] --> B[Evidence collection]
 B --> C[Structured job facts]
 D[Candidate policy] --> E[Python screening engine]
 F[Application evidence ledger] --> E
 C --> E
 E --> G{Decision}
 G -->|Eligible| H[READY: ranked queue]
 G -->|Uncertain| I[HOLD: missing fact or handoff]
 G -->|Ineligible| J[EXCLUDE: reason]
 G -->|Prior record| K[DUPLICATE: suppress repeat]
 H --> L[External authorized application]
 L --> M[Verify receipt or Sent evidence]
 M --> F
 M --> N[Reply monitoring and daily review]
```

The Python implementation covers the middle stage: decision logic and report generation. Search, submission and email actions are documented external stages, not implemented here.

## Quick start

Python 3.10+ is sufficient. No dependencies or credentials are required.

```bash
python -m unittest discover -s tests -v
python -m job_agent --jobs examples/jobs.json --policy examples/policy.json --ledger examples/ledger.json --as-of 2026-12-24 --output reports/demo_queue.json
```

Expected synthetic demo summary:

```text
Screened 6 job records: READY=2, HOLD=1, EXCLUDE=1, DUPLICATE=2
```

All example records are synthetic. Employer names, eligibility rules, compensation values and URLs are illustrative only.

## Decision rules

| State | Meaning |
|---|---|
| READY | Meets known constraints; verified application route. Unknown pay/equipment may be clarified later if policy allows. |
| HOLD | Missing evidence, potential conflict, security/login, unanswered questions, or experience flexibility unverified. |
| EXCLUDE | Confirmed mismatch, closed role, low fixed-pay ceiling, unsuitable role/location or engagement, or fee. |
| DUPLICATE | Same canonical requisition or prior application/attempt/status; suppress repeat. |

Salary values are annual fixed amounts in the configured currency. Currency conversion is not implemented. Verification flags must be supported by actual external evidence; the engine does not independently validate websites. A READY record is not an application receipt.

## Repository map

| Path | Purpose |
|---|---|
| job_agent/engine.py | Screening, prioritization, canonical IDs and evidence validation |
| job_agent/__main__.py | CLI and report generation |
| tests/test_engine.py | Unit tests |
| examples/ | Fictional data and sample policy |
| prompts/ | Sanitized prompt templates |
| workflows/architecture.md | Orchestration and evidence contract |
| workflows/task_schedules.json | Illustrative recurrence, not an active scheduler |

## Design principles

- Truthful, evidence-based outputs and no invented candidate experience.
- Data minimization: only structured evidence and configurable policy are required; use synthetic data for demonstrations.
- Human control: do not bypass security, accept employment terms, pay fees or perform candidate-only assessments.
- Auditable outcomes: maintain role IDs, explicit status evidence, and actionable blockers.
- Bounded automation: actual counts rather than claims of exhaustive coverage.

## Roadmap

Potential extensions: authorized official ATS connectors; structured provenance validation; encrypted transactional ledger; an approval-gated action adapter; dashboard. These are proposed features, not shipped capabilities.

## Project context

This portfolio project demonstrates functional requirements interpretation, validation, Python automation and agent prompt orchestration. The implementation is intentionally small, dependency-free and inspectable.
