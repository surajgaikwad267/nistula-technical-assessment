# Part 3 — Thinking Questions

## Scenario
It is 3am. A guest at Villa B1 sends a WhatsApp message:
*"There is no hot water and we have guests arriving for breakfast in 4 hours. This is unacceptable. I want a refund for tonight."*

---

## Question A — The Immediate Response

**Message I would send at 3am:**

> Hi [Guest Name], I'm really sorry about this — I completely understand how stressful this is, especially with people coming over in a few hours.
>
> I've flagged this as urgent and our caretaker is being contacted right now to come and fix the hot water tonight.
>
> I'll update you within 15 minutes. Your concern about tonight's charge has been noted and we will sort it out.
>
> — The Nistula Team

**Why I wrote it this way:**

First thing I wanted to avoid was sounding like a corporate auto-reply. The guest is stressed at 3am — they need to feel heard, not handled. So the message starts with a genuine apology, not "we have received your complaint."

Second, I didn't promise a refund on WhatsApp at 3am. That's a business decision that needs a human in the morning. But I also didn't ignore it — I acknowledged it so the guest knows it won't be forgotten.

Third, I gave a 15-minute update promise. This does two things — it reassures the guest, and it creates real internal pressure to actually follow up.

---

## Question B — The System Design

The message is just the first step. Here is what the platform should do behind the scenes:

The complaint gets classified automatically and the action is set to `escalate` — meaning no AI reply goes out without a human approving it first.

At the same time, the caretaker for Villa B1 gets a WhatsApp message and SMS with the guest's name, the issue, and a clear "respond by" time. Not a vague notification — a specific ask.

A ticket is created internally tagged as `urgent`, `hot_water`, `villa-b1` and linked to the guest's booking. The property manager also gets a push notification with the ticket link so they are aware even if the caretaker handles it.

A 30-minute timer starts. If nobody has acknowledged the ticket in 30 minutes — no caretaker response, no manager update — two things happen automatically. The next person on the on-call list gets notified. And the guest gets a follow-up message saying we are still on it and will update them in 15 minutes.

Everything is logged with timestamps — who was notified, when they responded, what action was taken. This matters for post-incident review and also if the guest escalates further.

---

## Question C — The Learning

Third time in two months means this is no longer a one-off — it's a pattern. The system should catch this automatically.

After every complaint, the system stores a structured tag for the issue type — in this case `hot_water`. A simple background check runs after each complaint: has this property had 2 or more complaints of the same type in the last 60 days? If yes, raise a maintenance flag and notify the property manager. No manual tracking needed.

To actually prevent a fourth complaint, here is what I would build:

After the second hot water complaint, the system should automatically create a maintenance ticket for the caretaker to inspect and service the geyser before the next check-in. Not after the third complaint — after the second. That's when the pattern is clear.

I would also add a physical checklist step to the caretaker's pre-arrival routine — run hot water in all bathrooms for 2 minutes and confirm it is working. This gets logged in the system so there is a record, not just a verbal confirmation.

Two hours before every check-in, an automated message goes to the guest saying all amenities have been checked and are ready. This catches issues before guests arrive instead of at 3am.

Over time I would build a simple property health dashboard that shows recurring issues per property. Any property with 3 or more complaints of any type in 90 days triggers a full audit. This surfaces deeper problems — old geyser, bad plumbing, wiring — before they become a reputation issue on Airbnb or Booking.com.

The shift I am trying to make is from fixing problems after guests complain to catching them before guests arrive.
