# Workflow specification

Four logical tasks coordinate through an evidence ledger: vacancy discovery plus application preparation, public recruiter discovery, inbox reply monitor and daily audit. These are prompt configurations, not independent deployed agents. The schedule JSON is declarative and does not trigger work.

1. Reconcile job IDs, receipts, confirmations and blockers.
2. Discover qualified jobs through official listings, public ATS and permitted alert sources.
3. Verify availability, current application route, employment, country, compensation, requirements, equipment and conflicts.
4. Screen structured facts against the configurable policy.
5. Prepare truthful candidate-approved answers and resume.
6. Execute only an authorized external application; this is not implemented by the Python engine.
7. Verify positive receipt or sent-email evidence; distinguish uncertain attempts.
8. Monitor replies and reconcile the ledger.

## Data contract

Key: normalized employer and requisition ID, or employer and canonical official URL. READY requires positive official listing and current-opening evidence, approved employment/location and role, a legitimate verified route and no known blocker. Optional facts include fixed salary cap, ISO dates, experience, equipment and unknown questions. Record actual source and timestamps during intake; verification flags alone are not independently validated by this code.

## Application evidence states

- APPLIED_PORTAL: employer submission receipt.
- APPLIED_EMAIL: verified authorized email and attachment.
- APPLIED_USER: candidate confirmation, not a verified employer receipt.
- ATTEMPTED_UNCONFIRMED: action attempted with uncertain result; prevent repeat.
- ASSESSMENT_PENDING: assessment next step, not completion.
- REJECTED / WITHDRAWN / CLOSED: evidence-backed terminal states; newer requisitions can be evaluated independently.

Production extensions require transactional storage, stale-evidence expiration, duplicate conflict resolution, alias matching, audit logs, secure credential handling, permissions and a reviewed action adapter. The prototype intentionally avoids live external execution.
