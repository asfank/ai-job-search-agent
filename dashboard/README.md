# Job Agent Studio

[Open the interactive public dashboard](https://job-agent-studio.plaidlark512.chatgpt.site)

A browser-local synthetic demonstration of discovery, skill matching, question review, simulated submissions and follow-ups, receipts, scheduling and audit exports. It contains no real candidate or employer data and does not interact with real career portals or inboxes.

## Run locally

From dashboard/, run `python -m http.server 8000` and open the local address. Run `npm test` for the nine browser-independent workflow tests. The actual optional live adapters and authorization contract are in the root Python project.
