# Live configuration

Use the project on your own device with a local Python environment. All files below belong in the ignored `data/` directory. The sample values are synthetic and cannot be used to apply to a real employer.

## Inputs

Create `data/jobs.json` from reviewed discovery records using the schema in `examples/jobs.json`. The `official_verified`, `open`, `route_verified` and other fields must represent actual reviewed facts, not assumptions. Copy and configure `examples/policy.json` as `data/policy.json`.

Example `data/profile.json` (answers are saved only on your device):

```json
{
  "skills": ["workflow design", "Python"],
  "answers": {
    "first_name": "Taylor",
    "email": "example@example.invalid",
    "resume": "data/synthetic-resume.txt",
    "cover_letter": "Candidate-reviewed text."
  }
}
```

Example `data/plans.json`. Use the exact canonical key printed by the dry run. This is an example mapping, not a selector set for any real ATS.

```json
{
  "exampleflow|req:demo-1": {
    "kind": "browser",
    "application_url": "https://example.invalid/apply/demo-1",
    "automation_permitted": false,
    "form_selector": "#application",
    "fields": {
      "input[name=first_name]": {"answer": "first_name"},
      "input[name=email]": {"answer": "email"},
      "input[name=resume]": {"answer": "resume", "type": "file"},
      "textarea[name=cover_letter]": {"answer": "cover_letter", "type": "text"}
    },
    "submit_selector": "button[type=submit]",
    "receipt_selector": "#application-confirmation",
    "receipt_text": "Application received"
  }
}
```

Only set automation_permitted to true when the candidate has independently reviewed the exact role, form, destination, employer site terms, and truthful answers. Choose a unique positive success selector that appears only *after* submission. Supported fields: text, select by visible label, or file (local PDF, DOCX, TXT). Required questions, accounts, agreements, unsupported controls and gated forms go to manual review. The adapter does not automatically discover selector mappings or answer legal/assessment questions.

For reviewed email applications, set the job application route to official_email and destination to the exact mailto address. Use a plan such as:

```json
{
  "exampleflow|req:demo-1": {
    "kind": "email",
    "application_url": "mailto:jobs@example.invalid",
    "automation_permitted": false,
    "recipient_verified": false,
    "recipient": "jobs@example.invalid",
    "subject": "Application for Example Role",
    "body": "Candidate-reviewed application message.",
    "attach_resume": true
  }
}
```

Store the email host and port in `data/smtp.json` (for example `{"host":"smtp.example.invalid","port":465}`). Set `JOB_AGENT_SMTP_USER` and `JOB_AGENT_SMTP_PASSWORD` using the local shell's secure environment configuration; never commit credentials. The SMTP account must support authenticated SMTP with implicit TLS. Use a verified recruiting inbox, not guessed or scraped personal contact details.

## Follow-up after a confirmed application

Create `data/follow-up.json` with job_key, automation_permitted, recipient_verified, recipient, subject and body. The adapter verifies the original application is confirmed in the local ledger and suppresses repeated follow-ups.

```bash
python -m job_agent.runtime follow-up --ledger data/ledger.sqlite --profile data/profile.json --smtp data/smtp.json --plan data/follow-up.json --approve 'exampleflow|req:demo-1'
```

Add `--live` only to send the reviewed email. No attachment by default for follow-up.

## Recurrence and reconciliation

Use the discover subcommand periodically (e.g. OS scheduler) to refresh the public board. The interval runner re-reads reviewed job, profile, policy and action-plan files. It does not automatically grant new approvals or revalidate all employer facts. Review new listings, remove stale or revoked approvals and stop the process when unattended execution is not appropriate. A manually reviewed receipt or clarification may be recorded in an input prior ledger; the SQLite application and follow-up reservations remain conservative and are not automatically cleared.

Only a positive configured receipt or SMTP acceptance becomes a confirmed action. An uncertain action cannot safely be retried without independent verification. The ledger is plaintext, so use restrictive local file permissions and do not share it.
