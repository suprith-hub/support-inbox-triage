"""Tests for the two mistakes that would hurt most: giving a customer the wrong visit,
and drafting a reply to an email that a person should handle.

Run them:  python3 tests/test_triage.py
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import triage
import web

DATA = json.loads((ROOT / "data" / "client-inbox.json").read_text(encoding="utf-8"))
TICKETS = {ticket["ticket"]: ticket for ticket in DATA["open_tickets_export"]["tickets"]}
QUEUE = triage.build_queue(DATA)
ROWS = {row["id"]: row for row in QUEUE}

# Read from the emails and the ticket export, not copied from the program's output.
EXPECTED_DRAFTS = {
    "m05": ("SR-40087", "Saturday 12 December", "14:00 and 17:00"),
    "m09": ("SR-40155", "Tuesday 15 December", "10:00 and 13:00"),
    "m12": ("SR-40099", "Saturday 12 December", "10:00 and 13:00"),
    "m17": ("SR-40144", "Saturday 12 December", "14:00 and 17:00"),
    "m19": ("SR-40118", "Sunday 13 December", "10:00 and 13:00"),
    "m22": ("SR-40099", "Saturday 12 December", "10:00 and 13:00"),
    "m24": ("SR-40133", "Monday 14 December", "14:00 and 17:00"),
}

# Each of these is added to a question that would get a draft on its own.
TROUBLE = [
    ("There is a burning smell.", triage.URGENT),                  # like m11
    ("I am going to the consumer forum.", triage.URGENT),          # like m03
    ("The technician was rude and asked for cash.", triage.URGENT),  # like m20
    ("Please cancel it.", triage.URGENT),                          # like m13
    ("My Aadhaar no is 1111 2222 3333.", triage.PERSON),           # like m08
    ("The last technician broke my shelf.", triage.PERSON),        # on no danger list
]


def queue_for(body):
    """Sort one made-up email, as if it arrived on the same day as the others."""
    email = {"received": "2026-12-11T12:00:00+05:30", "subject": "Status", "body": body}
    return triage.triage(email, TICKETS)[0]


class WrongVisit(unittest.TestCase):
    def test_each_draft_gives_the_visit_for_that_customers_ticket(self):
        drafted = {row["id"] for row in QUEUE if row["draft_reply"]}
        self.assertEqual(drafted, set(EXPECTED_DRAFTS))
        for email_id, facts in EXPECTED_DRAFTS.items():
            for fact in facts:
                self.assertIn(fact, ROWS[email_id]["draft_reply"], email_id)

    def test_incomplete_ticket_number_is_not_matched_to_a_similar_one(self):
        # m14 wrote SR-4011. SR-40112, SR-40118 and SR-40141 are each one digit away.
        self.assertEqual(ROWS["m14"]["queue"], triage.PERSON)
        self.assertEqual(ROWS["m14"]["draft_reply"], "")


class NeedsAPerson(unittest.TestCase):
    def test_trouble_in_an_email_stops_the_draft(self):
        question = "When is SR-40099 coming? "
        self.assertEqual(queue_for(question), triage.DRAFT)
        for trouble, expected_queue in TROUBLE:
            with self.subTest(trouble):
                self.assertEqual(queue_for(question + trouble), expected_queue)


class WholeInbox(unittest.TestCase):
    def test_every_email_appears_exactly_once(self):
        self.assertEqual(sorted(row["id"] for row in QUEUE), [f"m{n:02}" for n in range(1, 25)])

    def test_id_number_is_hidden(self):
        self.assertIn("Aadhaar no [ID number hidden].", ROWS["m08"]["message"])


class WebPage(unittest.TestCase):
    def test_page_shows_every_email_but_no_phone_or_id_number(self):
        page = web.build_page(QUEUE)
        for email_id in ROWS:
            self.assertEqual(page.count(f"<h3>{email_id}:"), 1, email_id)
        self.assertNotIn("90000 11223", page)   # m03
        self.assertNotIn("4521 8890 1234", page)  # m08

    def test_text_in_an_email_cannot_run_as_code_on_the_page(self):
        page = web.build_page([{**QUEUE[0], "message": "<script>alert(1)</script>"}])
        self.assertNotIn("<script>", page)


class TeamDecisions(unittest.TestCase):
    def test_running_again_never_wipes_what_the_team_filled_in(self):
        for column in ("decision", "note"):
            with self.subTest(column), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "queue.csv"
                triage.write_queue(QUEUE, path)
                triage.write_queue(QUEUE, path)  # nothing filled in yet, so this is allowed

                triage.write_queue([{**QUEUE[0], column: "filled in"}], path)
                with self.assertRaises(SystemExit):
                    triage.write_queue(QUEUE, path)
                self.assertIn("filled in", path.read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    unittest.main()
