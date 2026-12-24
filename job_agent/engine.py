"""Pure, deterministic job qualification and deduplication.

This module does not scrape websites, submit applications, or send messages.
Its inputs are structured facts gathered by a human or authorized search agent.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Any
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
import re

class State(str, Enum):
    READY = "READY"
    HOLD = "HOLD"
    EXCLUDE = "EXCLUDE"
    DUPLICATE = "DUPLICATE"

_FINAL_OR_IN_FLIGHT = {"APPLIED_PORTAL", "APPLIED_EMAIL", "APPLIED_USER",
                       "ATTEMPTED_UNCONFIRMED", "ASSESSMENT_PENDING",
                       "REJECTED", "WITHDRAWN", "CLOSED"}
_TRACKING = {"gclid", "fbclid", "gh_src", "source", "ref", "tracking_id"}

def norm(value: Any) -> str:
    """Case-fold and collapse whitespace; do not conflate unrelated employers."""
    return " ".join(str(value or "").casefold().strip().split())

def canonical_url(value: str) -> str:
    """Strip common attribution parameters; keep meaningful job identifiers."""
    parts = urlsplit(value or "")
    pairs = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if k.casefold() not in _TRACKING and not k.casefold().startswith("utm_")]
    return urlunsplit((parts.scheme.casefold(), parts.netloc.casefold(),
                       parts.path.rstrip("/"), urlencode(sorted(pairs)), ""))

def job_key(job: dict[str, Any]) -> str:
    employer = norm(job.get("employer"))
    req = norm(job.get("requisition_id"))
    if employer and req:
        return f"{employer}|req:{req}"
    url = canonical_url(job.get("official_url", ""))
    if employer and url:
        return f"{employer}|url:{url}"
    raise ValueError("A stable employer/requisition or employer/official URL is required")

def _as_date(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None

def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        v = float(value)
        return v if 0 <= v < float("inf") else None
    except (ValueError, TypeError):
        return None

@dataclass(frozen=True)
class Decision:
    key: str
    employer: str
    title: str
    state: State
    reasons: tuple[str, ...]
    priority: int
    application_url: str
    evidence_url: str

    def as_dict(self) -> dict[str, Any]:
        return {"key": self.key, "employer": self.employer, "title": self.title,
                "state": self.state.value, "reasons": list(self.reasons),
                "priority": self.priority, "application_url": self.application_url,
                "evidence_url": self.evidence_url}

def evaluate(job: dict[str, Any], policy: dict[str, Any],
             prior: dict[str, str], today: date) -> Decision:
    """Apply the configured gates. A READY decision is not a submission."""
    key = job_key(job)
    employer, title = str(job.get("employer", "")), str(job.get("title", ""))
    app, evidence = job.get("application_url", ""), job.get("official_url", "")
    def result(state: State, reasons: list[str], priority: int = 0) -> Decision:
        return Decision(key, employer, title, state, tuple(reasons), priority, app, evidence)
    if prior.get(key, "").upper() in _FINAL_OR_IN_FLIGHT:
        return result(State.DUPLICATE, [f"Prior record: {prior[key]}"])
    excluded, held, notes = [], [], []
    excluded_employers = {norm(x) for x in policy.get("excluded_employers", [])}
    if norm(employer) in excluded_employers or norm(job.get("parent_company")) in excluded_employers or job.get("known_conflict") is True:
        excluded.append("Known employer/client conflict")
    elif job.get("possible_conflict") is True:
        held.append("Potential client conflict requires clearance")
    if job.get("open") is False:
        excluded.append("Employer reports opening closed")
    elif job.get("open") is not True:
        held.append("Current opening not verified")
    deadline = _as_date(job.get("deadline"))
    if deadline and deadline < today:
        excluded.append("Published deadline passed")
    if job.get("official_verified") is not True or not evidence:
        held.append("Official vacancy evidence missing")
    employment = norm(job.get("employment"))
    if employment in {"contract", "fixed-term", "part-time", "freelance", "internship", "gig", "unpaid"}:
        excluded.append("Non-permanent or non-salaried engagement")
    elif employment != "permanent full-time":
        held.append("Permanent full-time employment not confirmed")
    if job.get("fee_required") is True:
        excluded.append("Application fee or deposit")
    location = norm(job.get("work_mode"))
    if location == "remote":
        countries = {norm(v) for v in job.get("eligible_countries", [])}
        if not countries and job.get("global_eligible") is not True:
            held.append("Remote country eligibility unverified")
        elif norm(policy["country"]) not in countries and job.get("global_eligible") is not True:
            excluded.append("Country not eligible for remote hire")
    elif location in {"", "unknown"}:
        held.append("Work mode not verified")
    elif norm(employer) not in {norm(x) for x in policy.get("onsite_exceptions", [])}:
        excluded.append("Not remote; no approved exception")
    equipment = norm(job.get("equipment"))
    if equipment == "byod-only" and policy.get("company_laptop_required"):
        excluded.append("Confirmed BYOD-only")
    elif equipment in {"", "unknown"} and policy.get("company_laptop_required"):
        notes.append("Verify employer-provided equipment later")
    fixed_max = _number(job.get("fixed_salary_max"))
    fixed_min = _number(policy.get("fixed_salary_floor"))
    if norm(job.get("salary_currency")) == norm(policy.get("currency")) and fixed_max is not None and fixed_min is not None:
        if fixed_max < fixed_min:
            excluded.append("Verified fixed salary ceiling below minimum")
    else:
        notes.append("Fixed salary not verified; clarify later")
    role = norm(job.get("role_family"))
    priorities = [norm(v) for v in policy.get("role_families", [])]
    if not role:
        held.append("Role family not classified")
    elif role not in priorities:
        excluded.append("Role family outside approved scope")
    exp = _number(job.get("minimum_experience_years"))
    candidate_exp = _number(policy.get("experience_years"))
    if exp is not None and candidate_exp is not None and exp > candidate_exp:
        if job.get("stretch_allowed") is True:
            notes.append("Stretch: use truthful candidate experience")
        else:
            held.append("Experience exceeds verified profile; flexibility unconfirmed")
    if job.get("hard_requirement_mismatch") is True:
        excluded.append("Mandatory qualification mismatch")
    route = norm(job.get("application_route"))
    if route not in {"official_form", "official_email"} or job.get("route_verified") is not True or not app:
        held.append("No verified permitted application route")
    if job.get("requires_login") is True:
        held.append("Login or account creation required")
    if job.get("requires_human_verification") is True:
        held.append("Human verification required")
    unknowns = job.get("unanswered_required_questions", [])
    if unknowns:
        held.append("Unanswered required questions: " + "; ".join(map(str, unknowns)))
    if excluded:
        return result(State.EXCLUDE, excluded + held + notes)
    if held:
        return result(State.HOLD, held + notes)
    rank = 100 - 8 * priorities.index(role)
    if deadline and 0 <= (deadline - today).days <= 3:
        rank += 20
    posted = _as_date(job.get("posted_date"))
    if posted and 0 <= (today - posted).days <= 3:
        rank += 10
    rank -= 5 if exp is not None and candidate_exp is not None and exp > candidate_exp else 0
    return result(State.READY, ["Eligible for reviewed application route"] + notes, rank)

def build_queue(jobs: list[dict[str, Any]], policy: dict[str, Any],
                ledger: list[dict[str, Any]], today: date) -> list[Decision]:
    """Keep one lead per canonical key and never re-queue confirmed/in-flight applications."""
    prior = {}
    for row in ledger:
        key = row.get("key") or job_key(row)
        status = str(row.get("status", "")).upper()
        if prior.get(key) not in _FINAL_OR_IN_FLIGHT or status in _FINAL_OR_IN_FLIGHT:
            prior[key] = status
    seen: set[str] = set()
    out = []
    for job in jobs:
        d = evaluate(job, policy, prior, today)
        if d.key in seen:
            out.append(Decision(d.key, d.employer, d.title, State.DUPLICATE,
                                ("Same canonical requisition already in current input",), 0,
                                d.application_url, d.evidence_url))
        else:
            seen.add(d.key)
            out.append(d)
    ordering = {State.READY: 0, State.HOLD: 1, State.EXCLUDE: 2, State.DUPLICATE: 3}
    return sorted(out, key=lambda d: (ordering[d.state], -d.priority, norm(d.employer), norm(d.title)))

def validate_ledger_record(record: dict[str, Any]) -> None:
    """Enforce minimum evidence when an application status is recorded."""
    status = str(record.get("status", "")).upper()
    evidence = str(record.get("evidence", "")).strip()
    if status in {"APPLIED_PORTAL", "APPLIED_EMAIL", "APPLIED_USER", "ASSESSMENT_PENDING"} and not evidence:
        raise ValueError("Application/assessment status requires explicit receipt, Sent proof, or candidate confirmation")
    if not record.get("key"):
        job_key(record)
