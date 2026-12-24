from datetime import date
import unittest
from job_agent.engine import State, build_queue, canonical_url, evaluate, job_key, validate_ledger_record

POLICY = {"country": "Canada", "currency": "CAD", "fixed_salary_floor": 52000,
          "experience_years": 3.5, "company_laptop_required": False, "role_families": ["implementation", "data_quality"],
          "excluded_employers": ["Restricted"], "onsite_exceptions": []}
JOB = {"employer": "Demo", "title": "Implementation Associate", "requisition_id": "1",
       "official_url": "https://demo.example/job/1", "application_url": "https://demo.example/apply/1",
       "official_verified": True, "open": True, "employment": "permanent full-time", "work_mode": "remote",
       "eligible_countries": ["Canada"], "equipment": "provided", "role_family": "implementation",
       "minimum_experience_years": 1, "application_route": "official_form", "route_verified": True}
TODAY = date(2026, 12, 24)

class TestScreening(unittest.TestCase):
    def decide(self, **changes):
        return evaluate(JOB | changes, POLICY, {}, TODAY)
    def test_unknown_salary_is_not_blocker(self):
        d = self.decide()
        self.assertEqual(d.state, State.READY)
        self.assertTrue(any("salary not verified" in r.lower() for r in d.reasons))
    def test_low_fixed_ceiling(self):
        self.assertEqual(self.decide(salary_currency="CAD", fixed_salary_max=41000).state, State.EXCLUDE)
    def test_foreign_only(self):
        self.assertEqual(self.decide(eligible_countries=["US"]).state, State.EXCLUDE)
    def test_remote_unspecified_country(self):
        self.assertEqual(self.decide(eligible_countries=[]).state, State.HOLD)
    def test_verified_global_eligibility(self):
        self.assertEqual(self.decide(eligible_countries=[], global_eligible=True).state, State.READY)
    def test_contract(self):
        self.assertEqual(self.decide(employment="contract").state, State.EXCLUDE)
    def test_unknown_employment(self):
        self.assertEqual(self.decide(employment="full-time").state, State.HOLD)
    def test_unknown_equipment(self):
        self.assertEqual(self.decide(equipment="unknown").state, State.READY)
    def test_byod(self):
        self.assertEqual(evaluate(JOB | {"equipment": "byod-only"}, POLICY | {"company_laptop_required": True}, {}, TODAY).state, State.EXCLUDE)
        self.assertEqual(self.decide(equipment="byod-only").state, State.READY)
    def test_conflict(self):
        self.assertEqual(self.decide(employer="Restricted").state, State.EXCLUDE)
        self.assertEqual(self.decide(possible_conflict=True).state, State.HOLD)
    def test_missing_evidence(self):
        self.assertEqual(self.decide(official_verified=False).state, State.HOLD)
    def test_explicit_hard_requirement(self):
        self.assertEqual(self.decide(hard_requirement_mismatch=True).state, State.EXCLUDE)
    def test_experience_stretch(self):
        self.assertEqual(self.decide(minimum_experience_years=5).state, State.HOLD)
        self.assertEqual(self.decide(minimum_experience_years=5, stretch_allowed=True).state, State.READY)
    def test_handoff(self):
        self.assertEqual(self.decide(requires_human_verification=True).state, State.HOLD)
        self.assertEqual(self.decide(requires_login=True).state, State.HOLD)
        self.assertEqual(self.decide(unanswered_required_questions=["question"]).state, State.HOLD)
    def test_deadline(self):
        self.assertEqual(self.decide(deadline="2026-12-23").state, State.EXCLUDE)
        self.assertGreater(self.decide(deadline="2026-12-25").priority, self.decide().priority)
    def test_fee(self):
        self.assertEqual(self.decide(fee_required=True).state, State.EXCLUDE)
    def test_no_verified_route(self):
        self.assertEqual(self.decide(route_verified=False).state, State.HOLD)
    def test_duplicate_confirmation_and_uncertain_attempt(self):
        for s in ("APPLIED_PORTAL","APPLIED_EMAIL","APPLIED_USER","ATTEMPTED_UNCONFIRMED"):
            d = evaluate(JOB, POLICY, {job_key(JOB):s}, TODAY)
            self.assertEqual(d.state, State.DUPLICATE)
    def test_same_requisition(self):
        ds = build_queue([JOB, JOB | {"title":"Repost"}], POLICY, [], TODAY)
        self.assertEqual([d.state for d in ds], [State.READY, State.DUPLICATE])
    def test_tracking_url(self):
        self.assertEqual(canonical_url("https://demo.example/jobs?id=12&utm_source=a#x"), "https://demo.example/jobs?id=12")
    def test_ledger_evidence(self):
        with self.assertRaises(ValueError):
            validate_ledger_record({"key":"demo|req:1","status":"APPLIED_PORTAL"})
        validate_ledger_record({"key":"demo|req:1","status":"APPLIED_USER","evidence":"Candidate confirmed"})
    def test_role_scope(self):
        self.assertEqual(self.decide(role_family="pure_development").state, State.EXCLUDE)

if __name__ == "__main__":
    unittest.main()
