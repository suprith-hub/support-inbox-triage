"""Sort one day of support emails into a review queue for the support team.

Reads data/client-inbox.json and writes output/queue.csv, one row per email.
Nothing is sent. A draft reply is only a suggestion for a person to approve.

Run it:  python3 src/triage.py
"""
import csv
import json
import re
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INBOX_FILE = ROOT / "data" / "client-inbox.json"
QUEUE_FILE = ROOT / "output" / "queue.csv"

URGENT = "URGENT"
DRAFT = "APPROVE DRAFT"
PERSON = "NEEDS A PERSON"
OUTSIDER = "NOT A CUSTOMER"
QUEUES = [URGENT, DRAFT, PERSON, OUTSIDER]  # rows are written in this order

COLUMNS = ["queue", "id", "received", "ticket", "status", "visit_date", "slot",
           "reason", "draft_reply", "decision", "note", "subject", "message"]

TICKET_NUMBER = r"\bSR[ -]*(\d+)"

# 12 digits, often written 4-4-4, like an Aadhaar number.
ID_NUMBER = r"\b\d{4}[ -]*\d{4}[ -]*\d{4}\b"

# These decide who handles an email and how fast. They are checked from top to bottom
# and the first match wins, so danger comes first.
# Some customers write in Hinglish: "dhua" is smoke and "aag" is fire.
WORD_RULES = [
    (r"\b(burn\w*|smok\w*|spark\w*|shock\w*|explo\w*|injur\w*|fire|smell\w*|dhua\w*|aag)\b", URGENT,
     "Possible safety risk. Call the customer now."),
    (r"\b(consumer (forum|court)|legal|lawyer|police)\b", URGENT,
     "Threatens to take this further. A senior person should call."),
    (r"\b(rude|misbehav\w*|behaviou?r|cash|bribe)\b", URGENT,
     "Complaint about how a technician behaved or asked for money."),
    (r"\b(cancel\w*|reschedul\w*|postpon\w*|prepon\w*)\b", URGENT,
     "Wants to cancel or move a visit. Change it before a technician goes out."),
    (ID_NUMBER, PERSON,
     "Contains an ID number, hidden here. Do not copy it into a reply or another tool."),
    (r"\b(refund\w*|money back)\b", PERSON,
     "Refund question. The export has no orders or refunds, so check the order system."),
]

# Only used when an email has no ticket number, so a customer is not filed here by mistake.
OUTSIDER_WORDS = r"\b(arrange payment|partnership)\b"

# An email gets a draft only if every word in it is on this list. One unexpected word, such as
# "broke" or "change", means it says more than "when is my visit?", so a person handles it.
# The last line is Hinglish, for example "kab hoga" (when will it happen).
VISIT_WORDS = set("""
    hi hello dear team sir madam please kindly thanks thank you regards
    i me my it is the of for from to or not any again can could will need let know tell share
    what which when date day time tomorrow slot status update confirm confirmed
    service request ticket number technician visit come coming happen schedule scheduled booked
    take leave work
    mera ka hai kab hoga aayega batao
""".split())


def ticket_numbers(text):
    """Find ticket numbers. 'sr 40133' becomes 'SR-40133'. The digits are never changed."""
    return sorted({"SR-" + digits for digits in re.findall(TICKET_NUMBER, text, re.IGNORECASE)})


def hide_id_numbers(text):
    return re.sub(ID_NUMBER, "[ID number hidden]", text)


def draft_reply(ticket):
    """Write a reply using only facts from the ticket export."""
    day = date.fromisoformat(ticket["visit_date"]).strftime("%A %d %B")
    hours = ticket["slot"].replace("-", " and ")
    return (f"Hello, your {ticket['product']} service ({ticket['ticket']}) is booked for {day}, "
            f"between {hours}. Regards, Kelvin Home Appliances Customer Support")


def triage(email, tickets):
    """Decide what happens to one email. Returns its queue, the reason and a draft reply."""
    text = email["subject"] + " " + email["body"]

    # 1. Words that mean a person must handle it, whatever else the email says.
    for pattern, queue, reason in WORD_RULES:
        if re.search(pattern, text, re.IGNORECASE):
            return queue, reason, ""

    # 2. Without exactly one ticket number there is nothing certain to look up.
    numbers = ticket_numbers(text)
    if not numbers and re.search(OUTSIDER_WORDS, text, re.IGNORECASE):
        return OUTSIDER, "Looks like a supplier or a salesperson. Pass invoices to accounts.", ""
    if len(numbers) != 1:
        return PERSON, "No single ticket number, so there is nothing certain to look up.", ""

    # 3. The number must match a ticket exactly, and that ticket must have a visit booked.
    ticket = tickets.get(numbers[0])
    if ticket is None:
        return PERSON, (f"{numbers[0]} is not in the export. Look it up or ask the customer "
                        "for the full number. Do not guess a similar one."), ""
    if ticket["status"] != "scheduled":
        return PERSON, f"The ticket is '{ticket['status']}', so there is no visit date to give.", ""

    # 4. A visit due today needs a phone call, not a reply repeating the slot.
    visit_day = date.fromisoformat(ticket["visit_date"])
    email_day = datetime.fromisoformat(email["received"]).date()
    if visit_day <= email_day:
        return URGENT, "The visit is today or overdue. Get an arrival time and call the customer.", ""

    # 5. A draft needs an email that asks about the visit and says nothing else.
    rest = re.sub(TICKET_NUMBER, " ", text, flags=re.IGNORECASE).lower()
    if any(word not in VISIT_WORDS for word in re.findall(r"\w+", rest)):
        return PERSON, "A visit is booked, but the email says more than 'when is my visit?'.", ""
    return DRAFT, ("Before sending, check that the sender owns this ticket and that the slot "
                   "has not changed since the export."), draft_reply(ticket)


def build_queue(data):
    """Make one row per email, with the most urgent queue first."""
    tickets = {ticket["ticket"]: ticket for ticket in data["open_tickets_export"]["tickets"]}
    rows = []
    for email in data["inbox"]:
        queue, reason, draft = triage(email, tickets)
        numbers = ticket_numbers(email["subject"] + " " + email["body"])
        ticket = tickets.get(numbers[0], {}) if len(numbers) == 1 else {}
        rows.append({
            "queue": queue,
            "id": email["id"],
            "received": email["received"][:16].replace("T", " "),
            "ticket": " ".join(numbers),
            "status": ticket.get("status"),
            "visit_date": ticket.get("visit_date"),
            "slot": ticket.get("slot"),
            "reason": reason,
            "draft_reply": draft,
            "decision": "",  # left blank for the team: sent, edited or rejected
            "note": "",      # left blank for the team: why
            "subject": hide_id_numbers(email["subject"]),
            "message": hide_id_numbers(email["body"]),
        })

    # Several emails about one ticket need one answer, so point them at each other.
    for row in rows:
        others = [other["id"] for other in rows
                  if other["ticket"] == row["ticket"] and other["id"] != row["id"]]
        if row["ticket"] and others:
            row["reason"] += f" Same ticket as {' and '.join(others)}, so reply once."

    return sorted(rows, key=lambda row: QUEUES.index(row["queue"]))


def write_queue(rows, path):
    """Write the queue file, but never over decisions the team has filled in."""
    if path.exists():
        # errors="replace" because a spreadsheet may have saved the file in another encoding.
        with open(path, newline="", encoding="utf-8-sig", errors="replace") as file:
            if any(row.get("decision") or row.get("note") for row in csv.DictReader(file)):
                raise SystemExit(f"Stopped: {path.name} already has decisions in it. "
                                 "Rename that file, then run this again.")

    # utf-8-sig makes Excel show characters such as the rupee sign correctly.
    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main():
    rows = build_queue(json.loads(INBOX_FILE.read_text(encoding="utf-8")))
    write_queue(rows, QUEUE_FILE)

    print(f"Sorted {len(rows)} emails into {QUEUE_FILE.relative_to(ROOT)}. Nothing was sent.\n")
    for queue in QUEUES:
        ids = [row["id"] for row in rows if row["queue"] == queue]
        print(f"{queue:15}{len(ids):3}  {' '.join(ids)}")


if __name__ == "__main__":
    main()
