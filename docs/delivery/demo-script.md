# CalPilot Demo Script

Target duration: 3–5 minutes. **Recording status: PENDING_OWNER_ACTION.**
This script is preparation; no recording or upload is claimed.

## Preparation

Start the [isolated reviewer deployment](final-verification.md#reviewer-reproduction)
and open localhost:13000 in a fresh browser profile/private window. This creates a
separate synthetic workspace without deleting existing cookies, sessions or volumes.
Confirm MOCK MODE, backend/provider connected and an enabled composer. Use a desktop
window around 1600 × 1050; hide unrelated tabs, notifications and personal browser UI.

Mock Mode uses deterministic supported phrases and a Redis synthetic scheduler, not
OpenAI or Cal.com. No API keys or paid calls are needed. Read through the prompts once
before recording. Use a future weekday; next Monday is supported, and synthetic
availability is UTC weekdays 09:00–17:00. Do not show .env, shell history, private
bookings, developer network exports or credentials. Record the actual product.

## Recording sequence

| Time | Action and exact prompt | Suggested narration and expected behavior |
| --- | --- | --- |
| 0:00–0:20 | Show workspace and Mock banner; type directly into the homepage composer. | "CalPilot is a Python conversational scheduling assistant. This demonstration uses synthetic scheduling and a deterministic Mock language provider; it makes no external calls." |
| 0:20–0:45 | `Book a 30 minute meeting next Monday afternoon in UTC` | "The assistant gathers missing details before preparing a change." Expect attendee name/email clarification. |
| 0:45–1:05 | `name is Synthetic Founder, founder@example.com` | Show actual synthetic slots and explanations. "Requested afternoon is a hard window. Slot ranking uses provider-returned options." Select one visible slot. |
| 1:05–1:25 | Inspect current preview; click **Confirm booking** once. | "Selection is not approval. This immutable preview binds the meeting details, session and expiration; only this approval permits execution." Wait for verified accepted status. |
| 1:25–1:45 | `List my meetings next week` | Show the actual synthetic booking card. Select that future date in Agenda to show the same meeting. "CalPilot lists Cal.com booking records, not a full external calendar mirror." |
| 1:45–2:10 | `Summarize my schedule next Monday in UTC` | Show one meeting, 30 scheduled/occupied minutes and the limitation text. "This arithmetic uses known bookings. Unallocated time is not verified availability." This is the advanced feature. |
| 2:10–2:45 | `Move it one hour later` | Review the intended booking and new time. If offered alternatives, select an actual slot. Click **Confirm reschedule** separately. "Context follows the verified replacement booking after the move." Wait for verified result and original/new times. |
| 2:45–3:15 | `Actually, cancel it` | Review the latest booking; click **Confirm cancellation** separately. Wait for verified cancelled status. "Three different changes required three independent approvals." |
| 3:15–3:40 | Toggle Developer Mode; optionally send `List my meetings next week`. | Show actual tool/status/timing events. "These are execution events, not hidden reasoning or model token streaming. Mock Mode does not invent model token usage." |
| 3:40–4:15 | Briefly show README architecture/evaluation or stay on product. | "One LangGraph Agent proposes typed intent; deterministic services and a PostgreSQL Action Controller govern writes. Redis holds runtime/checkpoints. The observed strict extraction result is 44 of 50, with documented model limitations." |

Keep pauses for visible results. Do not click historical previews. The primary attendee
and all additional guest fields must match the intended synthetic meeting before approval.
A fresh workspace produces the expected one-meeting summary; existing Mock meetings can
change the arithmetic. Optional read-only plan example: `Show my meetings today and tomorrow`.
Omit it if the recording would exceed five minutes.

## Safe recovery during recording

If clarification differs, read and answer the actual requested field instead of repeating
the original request. If a slot is no longer available, choose a newly returned slot and
review the new preview. If a preview expires or changes, regenerate it and approve the
new exact action; never reuse stale buttons.

For a browser disconnect, reload history and inspect durable state before continuing.
For UNKNOWN, stop writes and use the read-only status/reconciliation control. Do not
force success, silently retry or hide uncertainty. Pause recording and explain the
boundary if needed. In Mock Mode, a separate fresh browser profile can restart the
walkthrough without deleting owner data; do not imply the earlier run succeeded.

Save the final 3–5 minute recording outside Git. Review the entire video for private
content, legibility, audible narration and visible Mock labeling. Only after the owner
records and reviews it should the submission checklist contain an actual recording
link. Do not commit large videos or browser trace artifacts.

## Optional Live recording variant

This variant is **PENDING_OWNER_ACTION**, not part of the credential-free demo.
Use the [owner-operated Live acceptance procedure](final-verification.md#owner-operated-live-browser-acceptance)
with fresh paid-inference authorization, the configured model, LiveCalProvider and
normal React deployment. Use one owner-controlled designated test meeting and actual
future availability. Replace synthetic details privately and state that real provider
notifications may occur.

Combine recording with the authorized live verification lifecycle instead of creating
extra meetings for presentation. The owner manually reviews and approves booking,
rescheduling and cancellation separately. Never automate those clicks, pipe approval
or perform hidden cleanup. On UNKNOWN, stop and reconcile with reads. Preserve the
latest verified replacement identity privately. Verify final cancellation.

Do not publicly show real attendee emails, account/event/booking/action identifiers or
private conversations. Frame the recording to exclude them or obtain an appropriate
owner-controlled recording identity and permission; do not expose a preview merely to
satisfy a script. If safe capture cannot be arranged, submit the clearly labelled Mock
video and retain sanitized live verification as separate evidence. Do not call the Mock
recording a live OpenAI/Cal.com demonstration.
