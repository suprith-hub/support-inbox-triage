"""Show the review queue as a read-only web page. It sends nothing and saves nothing.

Run it:  python3 src/web.py   then open http://localhost:8000
"""
import json
import os
import re
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import triage

# Ten digits, often written 5-5, with or without +91. The page is public, so these are hidden.
PHONE_NUMBER = r"(\+91[ -]*)?\b\d{5}[ -]*\d{5}\b"

STYLE = """
body { font: 16px/1.5 system-ui, sans-serif; max-width: 760px; margin: auto; padding: 24px 16px;
       color: #1d2530; background: #f6f7f9; }
article { background: white; border: 1px solid #d9dee5; border-radius: 8px; padding: 4px 16px;
          margin: 12px 0; overflow-wrap: anywhere; }
h2 { margin-top: 36px; }
h3 { font-size: 1rem; }
.draft { background: #eaf5ee; padding: 10px; border-radius: 6px; }
"""


def show(text):
    """Hide phone numbers, and stop text in an email from being treated as HTML."""
    return escape(re.sub(PHONE_NUMBER, "[phone number hidden]", text))


def build_page(rows):
    parts = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta name="robots" content="noindex">',
        f"<title>Support inbox triage</title><style>{STYLE}</style></head><body>",
        "<h1>Support inbox triage</h1>",
        f"<p>A take-home demo that sorts {len(rows)} sample emails. This page is read-only. "
        "Nothing is sent, and a person approves every reply.</p>",
    ]
    for queue in triage.QUEUES:
        emails = [row for row in rows if row["queue"] == queue]
        parts.append(f"<h2>{queue.capitalize()} ({len(emails)})</h2>")
        for row in emails:
            parts.append(f"<article><h3>{row['id']}: {show(row['subject'])}</h3>")
            parts.append(f"<p>{show(row['message'])}</p>")
            parts.append(f"<p><b>Why it is here:</b> {show(row['reason'])}</p>")
            if row["draft_reply"]:
                parts.append(f"<p class='draft'><b>Draft reply:</b> {show(row['draft_reply'])}</p>")
            parts.append("</article>")
    parts.append("</body></html>")
    return "\n".join(parts)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        """Answer the home page only, so no file in the project can be downloaded."""
        found = self.path.split("?")[0] == "/"
        body = PAGE if found else b"Not found"
        self.send_response(200 if found else 404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    data = json.loads(triage.INBOX_FILE.read_text(encoding="utf-8"))
    PAGE = build_page(triage.build_queue(data)).encode("utf-8")
    port = int(os.environ.get("PORT", 8000))  # Railway chooses the port
    print(f"Open http://localhost:{port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
