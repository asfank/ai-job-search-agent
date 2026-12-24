"""Application workflow: approved actions, browser/email adapters and durable receipts.

Run module with --help. No candidate data is stored in source control.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime, timezone
from email.message import EmailMessage
from html import unescape
import json
import mimetypes
import os
from pathlib import Path
import re
import smtplib
import sqlite3
import ssl
import time
from urllib.parse import urlsplit, urljoin
from urllib.request import urlopen
from uuid import uuid4

from .engine import State, build_queue, job_key, norm


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def now():
    return datetime.now(timezone.utc).isoformat()


class Hold(Exception):
    """A missing fact or unsupported action; safe to continue with another job."""


class Ledger:
    """Local transactional application ledger; atomic claims prevent double submission."""

    def __init__(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(self.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS actions (
                id TEXT PRIMARY KEY, job_key TEXT NOT NULL, kind TEXT NOT NULL,
                status TEXT NOT NULL, evidence TEXT NOT NULL, updated TEXT NOT NULL)""")

    def connect(self):
        return sqlite3.connect(self.path, timeout=15)

    def prior(self):
        with closing(self.connect()) as db:
            return [{"key": k, "status": s, "evidence": e}
                    for k, s, e in db.execute(
                        "SELECT job_key,status,evidence FROM actions WHERE kind='application'")]

    def claim(self, key, kind="application"):
        # Commit BEFORE the irreversible click/send. A crash never causes an automatic retry.
        ident = f"{kind}:{key}"
        with closing(self.connect()) as db, db:
            try:
                db.execute("INSERT INTO actions VALUES (?,?,?,?,?,?)",
                           (ident, key, kind, "ATTEMPTED_UNCONFIRMED",
                            "Action reserved; reconcile if receipt is absent", now()))
            except sqlite3.IntegrityError:
                raise Hold("Previous action exists; reconcile before retry") from None
        return ident

    def confirm(self, ident, status, evidence):
        if not evidence.strip():
            raise ValueError("Positive receipt evidence is required")
        with closing(self.connect()) as db, db:
            updated = db.execute("UPDATE actions SET status=?,evidence=?,updated=? WHERE id=? AND status=?",
                                 (status, evidence, now(), ident, "ATTEMPTED_UNCONFIRMED"))
            if updated.rowcount != 1:
                raise ValueError("Unknown or already-confirmed action")

    def report(self):
        with closing(self.connect()) as db:
            return [{"job_key": k, "kind": kind, "status": s, "evidence": e, "updated": ts}
                    for k, kind, s, e, ts in db.execute(
                        "SELECT job_key,kind,status,evidence,updated FROM actions ORDER BY updated")]


def discover_greenhouse(board, employer, *, opener=urlopen):
    """Use Greenhouse's public GET API; only official/open facts are asserted.

    Employment, remote eligibility, route permission and pay need independent review.
    Public listing content is untrusted data, never treated as instructions.
    """
    if not re.fullmatch(r"[A-Za-z0-9_-]+", board):
        raise ValueError("Invalid board token")
    source = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"
    with opener(source, timeout=20) as response:
        raw = response.read(5_000_001)
    if len(raw) > 5_000_000:
        raise ValueError("Board response too large")
    result = []
    for job in json.loads(raw).get("jobs", []):
        url = job.get("absolute_url", "")
        if not url.startswith("https://") or not job.get("id"):
            continue
        content = unescape(re.sub(r"<[^>]+>", " ", unescape(job.get("content") or "")))
        result.append({
            "employer": employer, "title": job.get("title", ""),
            "requisition_id": str(job["id"]), "official_url": url,
            "official_verified": True, "open": True, "discovered_at": now(),
            "source_url": source, "description": " ".join(content.split()),
            "location_text": (job.get("location") or {}).get("name", ""),
            "application_url": url, "route_verified": False,
            "employment": "", "work_mode": "unknown", "eligible_countries": [],
            "role_family": "", "application_route": ""
        })
    return result


def skill_match(job, profile):
    """Transparent keyword fit; no invented qualifications or automated answers."""
    description = norm(job.get("title", "") + " " + job.get("description", ""))
    skills = sorted({norm(s) for s in profile.get("skills", []) if norm(s)})
    matches = [s for s in skills if re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", description)]
    return {"matched_skills": matches, "profile_skills": len(skills),
            "score": round(100 * len(matches) / len(skills)) if skills else 0}


def origin(url, *, local=False):
    p = urlsplit(url)
    if p.username or p.password or not p.hostname:
        raise Hold("Invalid destination")
    if p.scheme != "https" and not (local and p.scheme == "http" and p.hostname == "127.0.0.1"):
        raise Hold("Destination must be HTTPS (loopback HTTP only in demo)")
    return (p.scheme, p.hostname, p.port or (443 if p.scheme == "https" else 80))


def checked_file(value):
    file = Path(value).expanduser()
    if not file.is_file() or file.suffix.lower() not in {".pdf", ".docx", ".txt"}:
        raise Hold("Missing or unsupported resume attachment")
    if file.stat().st_size > 10 * 1024 * 1024:
        raise Hold("Resume attachment exceeds 10 MiB")
    return file.resolve()


def approved_plan(job, plan, profile):
    """Exact destination and candidate-approved values; nothing inferred from a page."""
    if not plan or plan.get("automation_permitted") is not True:
        raise Hold("No reviewed, permitted action plan")
    if plan.get("application_url") != job.get("application_url"):
        raise Hold("Action destination does not match verified job")
    if plan.get("kind") not in {"browser", "email"}:
        raise Hold("Unsupported action adapter")
    expected = "official_form" if plan["kind"] == "browser" else "official_email"
    if job.get("application_route") != expected:
        raise Hold("Adapter differs from verified application route")
    if not isinstance(profile.get("answers"), dict):
        raise Hold("Local candidate answers are missing")
    return plan


class BrowserAdapter:
    """For explicitly reviewed single-page forms; never guesses questions or bypasses gates."""

    def __init__(self, *, headless=False, executable=None, local=False):
        self.headless = headless
        self.executable = executable
        self.local = local

    def submit(self, job, plan, profile, before_click):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise Hold("Install optional Playwright dependency and Chromium") from None
        url = plan["application_url"]
        destination = origin(url, local=self.local)
        fields = plan.get("fields", {})
        # The configuration identifies form and exact selectors after candidate review.
        if not fields or not plan.get("form_selector") or not plan.get("submit_selector") or not plan.get("receipt_selector") or not plan.get("receipt_text"):
            raise Hold("Missing reviewed field/submit/receipt selectors")
        # Never echo candidate values or page contents into logs.
        answers = profile["answers"]
        values = {}
        for selector, field in fields.items():
            key = field.get("answer")
            value = answers.get(key)
            kind = field.get("type", "text")
            if kind not in {"text", "select", "file"} or not isinstance(value, str) or not value.strip():
                raise Hold("Missing or unsupported candidate-approved answer")
            values[selector] = (kind, checked_file(value) if kind == "file" else value)

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=self.headless, executable_path=self.executable)
            try:
                ctx = browser.new_context(accept_downloads=False, service_workers="block")
                # Do not transmit applicant details to another origin, including via redirects.
                # Some ATS providers require multiple origins; those forms must be handed off.
                def guard(route):
                    try:
                        allowed = origin(route.request.url, local=self.local) == destination
                    except (Hold, ValueError):
                        allowed = False
                    if allowed:
                        route.continue_()
                    else:
                        route.abort()
                ctx.route("**/*", guard)
                page = ctx.new_page()
                page.set_default_timeout(7000)
                page.goto(url, wait_until="domcontentloaded", timeout=20000)
                if origin(page.url, local=self.local) != destination:
                    raise Hold("Unexpected redirect")
                form = page.locator(plan["form_selector"])
                if form.count() != 1 or not form.is_visible():
                    raise Hold("Reviewed form not found")
                action = form.get_attribute("action") or page.url
                if origin(urljoin(page.url, action), local=self.local) != destination:
                    raise Hold("Cross-origin form action")
                challenge = page.locator("input[type=password], iframe[src*=captcha], iframe[src*=recaptcha], [data-sitekey]")
                if challenge.count():
                    raise Hold("Authentication or verification detected")
                if page.locator(plan["receipt_selector"]).count():
                    raise Hold("Receipt selector already present before submission")
                # Identify mapped visible controls before filling anything.
                mapped = []
                for selector, (kind, value) in values.items():
                    loc = form.locator(selector)
                    if loc.count() != 1 or not loc.is_enabled():
                        raise Hold("Reviewed field missing, ambiguous or disabled")
                    if not loc.is_visible() and kind != "file":
                        raise Hold("Reviewed field not visible")
                    info = loc.evaluate("(el) => ({tag: el.tagName, type: el.type, name: el.name})")
                    if kind == "file" and info["type"] != "file":
                        raise Hold("Unexpected resume field")
                    if kind == "select" and info["tag"] != "SELECT":
                        raise Hold("Unexpected selection field")
                    if kind == "text" and (info["tag"] not in {"INPUT", "TEXTAREA"} or info["type"] not in {"text", "email", "tel", "url", "number", "textarea"}):
                        raise Hold("Unexpected text field; no passwords, agreements or assessments")
                    mapped.append(loc.element_handle())
                # Stop for all unmapped enabled required controls, including acknowledgements.
                required = form.locator("input[required],select[required],textarea[required],input[aria-required=true],select[aria-required=true],textarea[aria-required=true]")
                for loc in required.all():
                    if loc.is_enabled() and not any(loc.evaluate("(el, other) => el === other", item) for item in mapped):
                        raise Hold("Form contains an unanswered required question or acknowledgement")
                if form.locator("input[type=checkbox],input[type=radio]").count():
                    raise Hold("Checkbox/radio questions or agreements require manual review")
                submit = form.locator(plan["submit_selector"])
                if submit.count() != 1 or not submit.is_visible() or not submit.is_enabled():
                    raise Hold("Reviewed submission control unavailable")
                for selector, (kind, value) in values.items():
                    loc = form.locator(selector)
                    if kind == "text":
                        loc.fill(value)
                    elif kind == "select":
                        loc.select_option(label=value)
                    else:
                        loc.set_input_files(str(value))
                # Browser validation also catches invalid values.
                if not form.evaluate("(el) => el.checkValidity()"):
                    raise Hold("Form validation failed; review required")
                before_click()
                submit.click()
                receipt = page.locator(plan["receipt_selector"])
                receipt.wait_for(state="visible", timeout=15000)
                if origin(page.url, local=self.local) != destination or plan["receipt_text"].casefold() not in receipt.inner_text().casefold():
                    raise Hold("No matching positive receipt; reconcile manually")
                return "APPLIED_PORTAL", f"Matched configured positive receipt at reviewed origin: {destination[1]}"
            finally:
                browser.close()


class EmailAdapter:
    """Send an exact candidate-approved message using the user's authenticated SMTP account."""

    def __init__(self, settings, *, smtp_factory=smtplib.SMTP_SSL):
        self.settings, self.smtp_factory = settings, smtp_factory

    def submit(self, job, plan, profile, before_send):
        recipient = plan.get("recipient", "")
        if plan.get("kind") != "email" or plan.get("recipient_verified") is not True:
            raise Hold("Verified recruiting inbox required")
        if plan.get("application_url") != f"mailto:{recipient}":
            raise Hold("Email address differs from verified route")
        return self.send(plan, profile, before_send)

    def send(self, plan, profile, before_send):
        recipient = plan.get("recipient", "")
        if plan.get("recipient_verified") is not True or not re.fullmatch(r"[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+", recipient):
            raise Hold("Verified single recipient required")
        username = os.environ.get("JOB_AGENT_SMTP_USER")
        password = os.environ.get("JOB_AGENT_SMTP_PASSWORD")
        if not username or not password or not self.settings.get("host"):
            raise Hold("Local SMTP configuration missing")
        subject, body = plan.get("subject"), plan.get("body")
        if not isinstance(subject, str) or not subject.strip() or not isinstance(body, str) or not body.strip():
            raise Hold("Reviewed subject and message body required")
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = username, recipient, subject
        msg["Message-ID"] = f"<{uuid4().hex}@job-agent.local>"
        msg.set_content(body)
        if plan.get("attach_resume", True):
            file = checked_file(profile["answers"].get("resume", ""))
            mime = (mimetypes.guess_type(file.name)[0] or "application/octet-stream").split("/")
            msg.add_attachment(file.read_bytes(), maintype=mime[0], subtype=mime[1], filename=file.name)
        with self.smtp_factory(self.settings["host"], self.settings.get("port", 465),
                               timeout=20, context=ssl.create_default_context()) as smtp:
            smtp.login(username, password)
            before_send()
            refused = smtp.send_message(msg)
            if refused:
                raise Hold("SMTP rejected a recipient; reconcile manually")
        return "APPLIED_EMAIL", f"SMTP accepted message {msg['Message-ID']}; delivery not independently confirmed"


@dataclass
class RunResult:
    key: str
    title: str
    status: str
    reason: str
    fit: dict


def run_once(jobs, policy, profile, plans, ledger, *, approvals=(), live=False,
             browser=None, email=None, prior=(), today=None, max_actions=5):
    decisions = build_queue(jobs, policy, list(prior) + ledger.prior(), today or date.today())
    job_by_key = {}
    for job in jobs:
        job_by_key.setdefault(job_key(job), job)
    out = []
    attempts = 0
    for decision in decisions:
        j = job_by_key[decision.key]
        fit = skill_match(j, profile)
        def emit(status, reason):
            out.append(RunResult(decision.key, decision.title, status, reason, fit).__dict__)
        if decision.state != State.READY:
            emit(decision.state.value, "; ".join(decision.reasons))
            continue
        try:
            plan = approved_plan(j, plans.get(decision.key), profile)
        except Hold as exc:
            emit("HOLD", str(exc))
            continue
        if not live or decision.key not in approvals:
            emit("READY_FOR_REVIEW", "Dry run or explicit requisition approval absent")
            continue
        if attempts >= max_actions:
            emit("READY_FOR_REVIEW", "Action limit reached")
            continue
        adapter = browser if plan["kind"] == "browser" else email
        if adapter is None:
            emit("HOLD", "Adapter not configured")
            continue
        ident = None
        def before_action():
            nonlocal ident, attempts
            ident = ledger.claim(decision.key)
            attempts += 1
        try:
            status, evidence = adapter.submit(j, plan, profile, before_action)
            if ident is None:
                raise RuntimeError("Adapter did not reserve action")
            ledger.confirm(ident, status, evidence)
            emit(status, evidence)
        except Hold as exc:
            emit("ATTEMPTED_UNCONFIRMED" if ident else "HOLD", str(exc))
        except Exception as exc:
            # Do not include external exception messages containing secrets or form answers.
            emit("ATTEMPTED_UNCONFIRMED" if ident else "HOLD", f"Adapter stopped: {type(exc).__name__}")
    return out


def main():
    parser = argparse.ArgumentParser(description="Run reviewed job applications or discover official listings")
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("discover", help="Read publicly listed jobs from Greenhouse")
    d.add_argument("--board", required=True)
    d.add_argument("--employer", required=True)
    d.add_argument("--output", required=True)
    run = sub.add_parser("run", help="Screen, prepare and optionally execute reviewed applications")
    for name in ("jobs", "policy", "profile", "plans", "ledger"):
        run.add_argument("--" + name, required=True)
    run.add_argument("--prior")
    run.add_argument("--live", action="store_true", help="Enable live execution; each key also requires --approve")
    run.add_argument("--approve", action="append", default=[], help="Exact canonical job key (repeatable)")
    run.add_argument("--smtp")
    run.add_argument("--headless", action="store_true")
    run.add_argument("--interval-minutes", type=int, default=0, help="Repeat until interrupted; minimum one minute")
    run.add_argument("--max-actions", type=int, default=5)
    run.add_argument("--report", help="Local JSON run report (avoid committing)")
    follow = sub.add_parser("follow-up", help="Send a reviewed follow-up after confirmed application")
    follow.add_argument("--ledger", required=True)
    follow.add_argument("--profile", required=True)
    follow.add_argument("--smtp", required=True)
    follow.add_argument("--plan", required=True, help="One reviewed email plan with job_key")
    follow.add_argument("--approve", required=True, help="Exact job key")
    follow.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.command == "discover":
        jobs = discover_greenhouse(args.board, args.employer)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(jobs, indent=2), encoding="utf-8")
        print(f"Discovered {len(jobs)} official listings; candidate eligibility still requires review")
        return
    ledger = Ledger(args.ledger)
    if args.command == "follow-up":
        plan = read_json(args.plan)
        key = plan.get("job_key")
        if key != args.approve or plan.get("automation_permitted") is not True or not any(
            row["key"] == key and row["status"] in {"APPLIED_PORTAL", "APPLIED_EMAIL", "APPLIED_USER"} for row in ledger.prior()
        ):
            parser.error("Follow-up needs explicit job approval, reviewed permission and confirmed application")
        if not args.live:
            print("Follow-up prepared; no message sent")
            return
        ident = None
        def claim():
            nonlocal ident
            ident = ledger.claim(key, "follow_up")
        try:
            _, evidence = EmailAdapter(read_json(args.smtp)).send(plan | {"attach_resume": False}, read_json(args.profile), claim)
            ledger.confirm(ident, "FOLLOW_UP_SENT", evidence)
            print("Follow-up accepted by SMTP")
        except Exception as exc:
            print("Follow-up needs reconciliation" if ident else f"Follow-up held: {type(exc).__name__}")
        return
    if args.interval_minutes < 0 or args.max_actions < 1:
        parser.error("Interval must be nonnegative and max-actions positive")
    if args.live and not args.approve:
        parser.error("Live mode requires at least one exact --approve key")
    while True:
        report = run_once(read_json(args.jobs), read_json(args.policy), read_json(args.profile),
                          read_json(args.plans), ledger, live=args.live, approvals=args.approve,
                          browser=BrowserAdapter(headless=args.headless),
                          email=EmailAdapter(read_json(args.smtp)) if args.smtp else None,
                          prior=read_json(args.prior) if args.prior else (),
                          max_actions=args.max_actions)
        print(json.dumps(report, indent=2))
        if args.report:
            path = Path(args.report)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"results": report, "ledger": ledger.report()}, indent=2), encoding="utf-8")
        if not args.interval_minutes:
            break
        try:
            time.sleep(60 * args.interval_minutes)
        except KeyboardInterrupt:
            break


if __name__ == "__main__":
    main()
