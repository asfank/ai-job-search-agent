import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from job_agent.demo import DemoTransport, fixture, mock_ats
from job_agent.engine import job_key
from job_agent.runtime import (BrowserAdapter, EmailAdapter, Hold, Ledger,
                               discover_greenhouse, run_once, skill_match)


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.resume = self.root / "resume.txt"
        self.resume.write_text("synthetic resume")
        self.job, self.policy, self.profile, self.plan = fixture("https://demo.example", self.resume)
        self.key = job_key(self.job)
        self.ledger = Ledger(self.root / "ledger.db")

    def run_agent(self, **kwargs):
        return run_once([self.job], self.policy, self.profile, {self.key: self.plan},
                        self.ledger, **kwargs)[0]

    def test_discovery_is_conservative(self):
        payload = {"jobs": [{"id": 17, "title": "Analyst", "absolute_url": "https://example.invalid/17",
                             "content": "&lt;p&gt;Skills: SQL&lt;/p&gt;", "location": {"name": "Remote"}}]}
        seen = []
        def opener(url, timeout):
            seen.append(url)
            return io.BytesIO(json.dumps(payload).encode())
        row = discover_greenhouse("demo", "Demo", opener=opener)[0]
        self.assertEqual(row["requisition_id"], "17")
        self.assertEqual(row["description"], "Skills: SQL")
        self.assertFalse(row["route_verified"])
        self.assertIn("boards-api.greenhouse.io", seen[0])
        with self.assertRaises(ValueError):
            discover_greenhouse("../other", "Demo", opener=opener)

    def test_fit_derived_from_profile(self):
        self.assertEqual(skill_match(self.job, self.profile)["score"], 100)
        self.assertNotIn("unlisted", skill_match(self.job, self.profile)["matched_skills"])

    def test_dry_run_does_not_reserve(self):
        self.assertEqual(self.run_agent()["status"], "READY_FOR_REVIEW")
        self.assertEqual(self.ledger.report(), [])

    def test_live_requires_explicit_key(self):
        self.assertEqual(self.run_agent(live=True)["status"], "READY_FOR_REVIEW")

    def test_changed_destination_is_held(self):
        self.plan["application_url"] = "https://other.invalid"
        self.assertEqual(self.run_agent()["status"], "HOLD")

    def test_unreviewed_route_is_held(self):
        self.plan["automation_permitted"] = False
        self.assertEqual(self.run_agent()["status"], "HOLD")

    def test_atomic_reservation(self):
        ident = self.ledger.claim(self.key)
        with self.assertRaises(Hold):
            self.ledger.claim(self.key)
        self.assertEqual(self.ledger.prior()[0]["status"], "ATTEMPTED_UNCONFIRMED")
        self.ledger.confirm(ident, "APPLIED_PORTAL", "Positive receipt")
        self.assertEqual(self.ledger.prior()[0]["status"], "APPLIED_PORTAL")
        self.assertEqual(self.run_agent()["status"], "DUPLICATE")

    def test_uncertain_attempt_is_not_retried(self):
        class Adapter:
            def submit(self, job, plan, profile, before):
                before()
                raise TimeoutError("receipt not seen")
        result = self.run_agent(live=True, approvals=[self.key], browser=Adapter())
        self.assertEqual(result["status"], "ATTEMPTED_UNCONFIRMED")
        self.assertEqual(self.run_agent()["status"], "DUPLICATE")

    def test_receipt_is_required(self):
        ident = self.ledger.claim(self.key)
        with self.assertRaises(ValueError):
            self.ledger.confirm(ident, "APPLIED_PORTAL", "")

    def test_email_approved_message_and_attachment(self):
        sent = []
        class SMTP:
            def __init__(self, *a, **kw): pass
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def login(self, username, password): pass
            def send_message(self, msg):
                sent.append(msg)
                return {}
        plan = {"kind": "email", "recipient_verified": True, "recipient": "jobs@example.invalid",
                "application_url": "mailto:jobs@example.invalid", "subject": "Reviewed application",
                "body": "Synthetic application text"}
        self.plan = plan | {"automation_permitted": True}
        self.job.update({"application_url": plan["application_url"], "application_route": "official_email"})
        with patch.dict(os.environ, {"JOB_AGENT_SMTP_USER": "example@example.invalid", "JOB_AGENT_SMTP_PASSWORD": "test-only"}):
            result = self.run_agent(live=True, approvals=[self.key], email=EmailAdapter({"host": "smtp.example.invalid"}, smtp_factory=SMTP))
        self.assertEqual(result["status"], "APPLIED_EMAIL")
        self.assertEqual(len(sent), 1)
        self.assertEqual(str(sent[0]["To"]), "jobs@example.invalid")
        self.assertEqual(len(list(sent[0].iter_attachments())), 1)

    def test_local_http_submission_and_handoff(self):
        self.exercise_local(DemoTransport())

    @unittest.skipUnless(os.environ.get("JOB_AGENT_BROWSER_TEST") == "1", "Optional real browser integration")
    def test_local_browser_submission_and_handoff(self):
        self.exercise_local(BrowserAdapter(headless=True, executable=os.environ.get("JOB_AGENT_CHROMIUM"), local=True))

    def exercise_local(self, adapter):
        with mock_ats() as (url, requests):
            job, policy, profile, plan = fixture(url, self.resume)
            blocked, _, _, blocked_plan = fixture(url, self.resume, "/blocked")
            plans = {job_key(job): plan, job_key(blocked): blocked_plan}
            results = run_once([job, blocked], policy, profile, plans, self.ledger, live=True,
                               approvals=list(plans), browser=adapter)
            self.assertEqual([r["status"] for r in results], ["APPLIED_PORTAL", "HOLD"], results)
            self.assertEqual(len(requests), 1)
            rerun = run_once([job], policy, profile, plans, self.ledger, live=True,
                             approvals=list(plans), browser=adapter)
            self.assertEqual(rerun[0]["status"], "DUPLICATE")
            self.assertEqual(len(requests), 1)


if __name__ == "__main__":
    unittest.main()
