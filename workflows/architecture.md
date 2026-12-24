# Workflow specification (v2)

Discovery, evidence screening, candidate-approved form mapping and execution are now connected by a local runtime. The Python screening CLI remains available separately.

1. Fetch public listings from a configured official Greenhouse job board.
2. Review current employer evidence, eligibility, employment, country, qualifications and route.
3. Screen structured facts against candidate policy; compute transparent keyword fit.
4. Prepare a candidate-approved plan for the exact verified job; hold unknowns.
5. In explicit live mode with per-requisition approval, run a compatible browser form or reviewed SMTP message.
6. Atomically reserve the action in SQLite before pressing submit/sending; record positive configured receipt or SMTP acceptance.
7. Suppress confirmed and uncertain duplicate attempts. Review missing outcomes.
8. Send one reviewed, approved follow-up after a confirmed application. Re-run from updated reviewed inputs at configured intervals.

The discovery adapter does not infer eligibility from title alone. The prompt templates are optional research guidance, not deployed external agents. The schedule JSON is illustrative; use the runtime interval flag or an OS scheduler.

## Evidence states
- READY / READY_FOR_REVIEW: qualified and prepared, not submitted.
- HOLD / EXCLUDE / DUPLICATE: explicit triage outcomes.
- APPLIED_PORTAL: positive configured portal receipt.
- APPLIED_EMAIL: SMTP acceptance (not delivery or reply).
- ATTEMPTED_UNCONFIRMED: reserved or attempted without confirmed receipt; never automatically retry.
- FOLLOW_UP_SENT: SMTP accepted reviewed follow-up.
- APPLIED_USER: externally recorded candidate confirmation.

See [live setup](live-configuration.md) for the exact permission and data contract.
