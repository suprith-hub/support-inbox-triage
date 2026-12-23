# Support inbox triage

Sorts one day of Kelvin Home Appliances' support emails into a queue for the three people who answer them, and drafts replies to the simple ones. Nothing is sent. A person approves every reply.

Live page: https://suprith-hub.github.io/support-inbox-triage/

## Run it

```
python3 src/triage.py
python3 tests/test_triage.py
python3 src/web.py
```

The first command sorts the inbox and the second runs the tests. The third writes the queue as a read-only page, [docs/index.html](docs/index.html), with phone and ID numbers hidden. It needs Python 3 (tested on 3.9) and nothing else. There is no model and no API key.

## What I built

All 24 emails are in [output/queue.csv](output/queue.csv), urgent ones first, each with the reason it landed there.

| Queue | Emails |
|---|---|
| Urgent | m01, m03, m07, m11, m13, m15, m20 |
| Approve draft | m05, m09, m12, m17, m19, m22, m24 |
| Needs a person | m02, m04, m08, m10, m14, m18, m21, m23 |
| Not a customer | m06, m16 |

It uses fixed rules. An email gets a draft only if it names one ticket with an upcoming visit, and every word in it is one you'd expect in a question about that visit. Everything else goes to a person.

The tests cover the mistakes that would hurt most: giving a customer the wrong visit, drafting a reply to an email a person should handle, and wiping the team's decisions. For example, m14 gives the ticket number SR-4011, which is one digit away from three real tickets, so the program refuses to guess.

Known limits: an email signed with a name goes to a person, so real mail would get fewer drafts than this sample. m24 is in Hinglish but its draft is in English. The danger words are a short, hand-picked list.

I stopped before connecting it to a live mailbox or ticket system.

## Note to the client

Hello,

You asked for automatic replies to every email by Monday. I've built the step before that: a tool that sorts your inbox and drafts the simple replies for your team to approve. It sends nothing itself.

Of the 24 emails you sent, it marked 7 as urgent, drafted replies to 7, passed 8 to a person, and set aside 2 that aren't from customers. If nobody has called these three customers yet, please start with them:

- the one whose microwave smelled of burning plastic
- the one whose washing machine is leaking after a third visit, and who mentions the consumer forum (SR-39877)
- the one who says a technician was rude and asked for ₹500 extra in cash (SR-40093)

I'd hold off on automatic replies for now, for three reasons:

- We can't tell who is asking. The emails don't show the sender, and the ticket list has no customer names. A reply could tell a stranger when a technician is due at someone's home.
- The dates can go stale. The ticket list was taken at 7 am, and a visit can move during the day.
- Most emails need more than a date. They are about refunds, safety, complaints or tickets with no visit booked.

You also suggested sending everything to an AI model. One email contains an Aadhaar number, so I'd remove details like that first. This version uses no AI model, so your customers' emails don't go to any outside service.

By Monday, your team could be using this queue on each day's export, with a person approving every reply. To go further, I need four things from you:

- the sender's address on each email, and the customer's contact details on each ticket
- live access to the ticket system
- a full week of emails, because you mentioned 1,800 a week and this file has 24 from one day
- how you'd like us to answer refunds, new installations and visits with no date yet

After that, your team would approve drafts for about four weeks. If almost none need changes, we can switch on automatic replies for visit dates only.

Suprith

## Running it on 1,800 emails a week

Check the volume first. 1,800 a week is about 260 to 360 a day, but the "one day" inbox has 24 emails, so every percentage below needs a full week of real mail to confirm it.

Real mail would need:

- a read-only connection to the mailbox, which also brings the sender's address that the sample lacks
- live ticket lookups instead of a 07:00 export, and a check that the sender is the customer on the ticket
- drafts saved in the mailbox or helpdesk, because one spreadsheet won't hold up with three people and 300 emails a day
- a model for the emails the rules can't read, with ID and phone numbers removed first

| Per week | Estimate | How it was worked out |
|---|---|---|
| The rules | Close to zero | 1,800 emails take 0.14 seconds on a laptop |
| A model reading every email | $1 to $25 | 2,000 tokens in and 1,000 out per email: $1.26 with GPT-6 Luna, $25.20 with GPT-6.2 Sol |
| The team's time today | Up to 120 hours | 3 people × 40 hours, or about 4 minutes an email |
| Time saved by drafts | About 26 hours | 7 of 24 emails get a draft, so about 525 a week, at 1 minute to approve instead of 4 |

The token counts, the 40-hour week and the 1-minute approval are guesses to test. Prices are from [OpenAI's pricing page](https://developers.openai.com/api/docs/pricing) on 23 December 2026. Connecting the mailbox and ticket system is extra. A model is cheap next to the team's time, so choose one on how often it is wrong, not on price.

## How the team would review, correct and trust it

Review: work down the queue from the top. Before sending a draft, check that the sender is the customer on the ticket, that the date still matches the live system, and that the email asks nothing else.

Correct: mark each draft sent, edited or rejected in the `decision` column and say why in `note`. The program won't overwrite a queue that has either filled in. Every mistake becomes a test before the rule is changed.

Trust: every row shows its reason and the ticket details behind it. Each week, count the drafts sent unchanged, the wrong dates sent (should be zero), and the urgent emails found in other queues by reading 50 random ones. Automatic sending comes last, and only for visit dates, after about four weeks with at least 98% of drafts unchanged and no wrong dates.

## How I used the coding agent

I used Claude, not Codex. It made the starter kit, proposed a plan that I approved, wrote the code and the tests, drafted this README and the client note, checked the 24 results against the emails and the export, and quizzed me on how the code works. Its first rule for drafting replies let risky emails through in testing, so that was thrown out for a strict list of allowed words.

## What I'd change with more time

I'd use a model to read the emails the rules can't, such as longer ones or ones in Hinglish. Dates would still come only from the ticket, and a person would still approve every reply. It needs sender addresses and live ticket data from the client first.
