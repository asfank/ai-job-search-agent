"""End-to-end synthetic mock ATS demo, including a genuine local HTTP form submission."""
from __future__ import annotations
import argparse
from contextlib import contextmanager
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
from urllib.parse import urljoin, urlencode
from urllib.request import Request, urlopen
from html.parser import HTMLParser
from threading import Thread

from .engine import job_key
from .runtime import BrowserAdapter, Ledger, Hold, origin, run_once


@contextmanager
def mock_ats():
    submissions = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def page(self, html, code=200):
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode())
        def do_GET(self):
            extra = '<label>Unanswered question<input name="unknown" required></label>' if self.path == "/blocked" else ""
            self.page(f"""<!DOCTYPE html><title>Mock hiring portal</title>
                <h1>Example Implementation Consultant</h1>
                <form id="application" method="post" action="/submit" enctype="multipart/form-data">
                <label>First name<input name="first_name" required></label>
                <label>Email<input type="email" name="email" required></label>
                <label>Resume<input type="file" name="resume" required></label>{extra}
                <button type="submit">Submit application</button></form>""")
        def do_POST(self):
            if self.path != "/submit":
                self.page("Not found", 404)
                return
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size < 1_000_000:
                self.page("Invalid request", 400)
                return
            body = self.rfile.read(size)
            # Validate the synthetic demo values and upload; never store raw answers.
            from urllib.parse import unquote_plus
            normalized = unquote_plus(body.decode(errors="replace")).encode()
            if not all(value in normalized for value in (b"Taylor", b"example@example.invalid", b"synthetic resume")):
                self.page("Invalid demo fields", 400)
                return
            submissions.append("mock-receipt")
            self.page('<h1 id="receipt">Application received</h1>')
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", submissions
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def fixture(base, resume, path="/apply"):
    url = base + path
    job = {"employer": "ExampleFlow", "title": "Implementation Consultant",
           "requisition_id": "DEMO-1" if path == "/apply" else "DEMO-2",
           "official_url": url, "application_url": url, "official_verified": True,
           "open": True, "employment": "permanent full-time", "work_mode": "remote",
           "eligible_countries": ["Exampleland"], "role_family": "implementation",
           "application_route": "official_form", "route_verified": True,
           "description": "Implementation, workflow design, Python"}
    policy = {"country": "Exampleland", "currency": "USD",
              "role_families": ["implementation"], "experience_years": 2}
    profile = {"skills": ["Python", "workflow design"],
               "answers": {"first_name": "Taylor", "email": "example@example.invalid", "resume": str(resume)}}
    plan = {"kind": "browser", "application_url": url, "automation_permitted": True,
            "form_selector": "#application", "submit_selector": 'button[type="submit"]',
            "receipt_selector": "#receipt", "receipt_text": "Application received",
            "fields": {'input[name="first_name"]': {"answer": "first_name"},
                       'input[name="email"]': {"answer": "email"},
                       'input[name="resume"]': {"answer": "resume", "type": "file"}}}
    return job, policy, profile, plan


class DemoTransport:
    """Dependency-free local fixture adapter; never operates against real websites."""
    def submit(self, job, plan, profile, before_click):
        url = plan["application_url"]
        if origin(url, local=True)[1] != "127.0.0.1":
            raise Hold("Demo transport is loopback-only")
        class Required(HTMLParser):
            def __init__(self):
                super().__init__()
                self.names = set()
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == "input" and "required" in attrs:
                    self.names.add(attrs.get("name"))
        with urlopen(url, timeout=5) as response:
            html = response.read().decode()
        parser = Required()
        parser.feed(html)
        if parser.names != {"first_name", "email", "resume"}:
            raise Hold("Demo form contains an unanswered required question")
        answers = profile["answers"]
        payload = urlencode({"first_name": answers["first_name"], "email": answers["email"],
                             "resume": Path(answers["resume"]).read_text()}).encode()
        before_click()
        with urlopen(Request(urljoin(url, "/submit"), data=payload), timeout=5) as response:
            if b"Application received" not in response.read():
                raise Hold("Mock receipt not found")
        return "APPLIED_PORTAL", "Synthetic local ATS returned a positive receipt"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true", help="Use real Playwright browser instead of local HTTP fixture adapter")
    parser.add_argument("--executable", help="Optional path to installed Chromium")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp, mock_ats() as (base, requests):
        resume = Path(tmp) / "resume.txt"
        resume.write_text("synthetic resume")
        job, policy, profile, plan = fixture(base, resume)
        blocked, _, _, blocked_plan = fixture(base, resume, "/blocked")
        ledger = Ledger(Path(tmp) / "ledger.sqlite")
        plans = {job_key(job): plan, job_key(blocked): blocked_plan}
        browser = BrowserAdapter(headless=True, executable=args.executable, local=True) if args.browser else DemoTransport()
        options = dict(live=True, approvals=list(plans), browser=browser)
        results = run_once([job, blocked], policy, profile, plans, ledger, **options)
        assert len(requests) == 1 and results[0]["status"] == "APPLIED_PORTAL" and results[1]["status"] == "HOLD", results
        rerun = run_once([job], policy, profile, plans, ledger, **options)
        assert rerun[0]["status"] == "DUPLICATE" and len(requests) == 1, rerun
        print(json.dumps({"mode": "synthetic local ATS (browser)" if args.browser else "synthetic local ATS (HTTP fixture)", "results": results,
                          "rerun": rerun, "local_http_submissions": len(requests),
                          "external_submissions": 0}, indent=2))


if __name__ == "__main__":
    main()
