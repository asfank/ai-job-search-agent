# Job Agent Studio

[Open the interactive public dashboard](https://job-agent-studio.plaidlark512.chatgpt.site)

The dashboard is a browser-local demonstration of the application's decision and execution model. It lets a reviewer discover fictional listings, inspect a synthetic profile's skills match, resolve sample questions, simulate submission and follow-up, review receipts and export an audit log.

The public demo contains no real job data, credentials, resumes or private candidate settings. It does not call career portals, send email or run the Python runtime. The scheduler runs simulated cycles only while the browser is open.

## Run locally

Serve this directory with a local static server (from the dashboard directory):

```bash
python -m http.server 8000
```

Open the displayed local address. To run the nine browser-independent workflow tests:

```bash
npm test
```

The actual optional browser/SMTP application adapters and authorization contract live in the root Python project. The demo and Python runtime are intentionally separate.
