# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

One user for now: the treasurer of a university registered student organization (RSO), who built the tool and knows the workflow well. Their work is reading receipts, checking purchases against funding rules, retyping the same details into university forms, and looking for fundraising and conference funding. They do it between classes and right after purchases, often on a phone.

Accounts for other officers are a possible later phase (Phase 7) and not decided. Design for one expert user, but don't hard-code things that would block adding users later.

## Product Purpose

Treasurer Agent automates the repetitive parts of being a student organization treasurer, and a person approves anything that gets submitted. Success means a receipt photo becomes a filled-out, ready-to-submit Request for Check with almost no retyping, and nothing involving money goes out without the treasurer's own click.

Target end-to-end flow, possible both on the website and through a chat app:

1. The treasurer sends a receipt photo (uploaded on the website, or sent in Telegram or Discord).
2. The agent reads it and replies with what it found.
3. The treasurer tells it to proceed.
4. The agent fills out the Request for Check form on Student Central and sends back what it filled in plus the link.
5. The treasurer reviews it and submits it manually.

## Positioning

Each step that matters is enforced in code, not left to the model: Python does the math, citations are limited to pages the agent actually opened, research must open a page before it answers, and the treasurer makes the final submission on Student Central. The agent prepares and shows its work; the treasurer decides.

## Operating Context

- **Website (Next.js, password-protected):** process a receipt, view saved receipts beside their photos (edit or delete them), ask research questions with live streamed steps and thinking, request checks for up to 5 saved receipts, and save payee, mailing address and organization details once.
- **Chat app (planned):** Telegram or Discord as an equal way in for the same receipt-to-check-request flow, and for answering the agent's questions when it's unsure.
- **Laptop worker:** a local Playwright worker fills the Request for Check form in a browser session the treasurer already logged into (single sign-on with multi-factor authentication), uploads the receipt photos, and stops at the review page. Request statuses (Pending, Approved, Denied) are copied back from Student Central.
- **Devices:** the website must be phone-first. The whole web flow, from upload to check request, has to work well on a phone, since some days the treasurer won't use chat or a laptop. Desktop must work too.

## Capabilities and Constraints

- Working: receipt extraction (Gemini Flash-Lite) with math and duplicate checks in Python; saved receipts with editing and deleting; funding research (Gemini Flash plus Firecrawl) with streamed steps and citation checks; check requests filled by the laptop worker, with status sync.
- Planned: approving receipts, item-code lookup, CSV export, policy Q&A over RSO policy documents (RAG), chat-app intake and human-in-the-loop questions, LangSmith tracing, event questions on check requests (the worker answers "No" for now).
- Fields can be "unreadable" (null) rather than guessed; flagged-for-review states are a core part of the product, not an edge case.
- Duplicates are flagged, not blocked. Duplicate check requests are refused.
- Model calls can fail over or come back as 503s that say whether the model is busy or out of quota; the UI shows that message.
- University credentials never touch the app.
- **Open decision:** which chat app to use (Telegram is in the readme's plan; Discord is being considered).

Terminology: receipt, saved receipt, flagged for review, check request, Request for Check Form, Student Central, payee, RSO.

## Brand Commitments

- Name: Treasurer Agent.
- **Keep it anonymous:** the public repo, committed copy and screenshots must not name the university or the student organization. "Student Central" (the portal's name) and "RSO" are already in use as generic terms.
- Voice (from the readme and UI copy): plain, concrete and first-person-practical. Say what happened and why, with no hype.

## Evidence on Hand

- `readme.md` and `LEARNING.md`: architecture, design decisions with measured results (model timings, fallback behavior), and the build log.
- `evals/synthetic/`: fake receipts that are safe to show. `evals/receipts/` holds real labeled receipts and is gitignored; never use them in public screenshots or copy.
- No users besides the treasurer, no testimonials, no adoption numbers. Don't invent any.

## Product Principles

1. **A person approves every submission.** The agent prepares; the treasurer submits. Every flow ends at a review step that shows exactly what will be sent.
2. **Show the work.** Surface what the agent read, checked, flagged and cited, so trust comes from evidence, not confidence.
3. **Unreadable beats invented.** Make uncertainty visible and easy to fix; a flag is better than a silent guess.
4. **Works from a phone.** Every core job, from capture to check request, has to be doable on a phone.
5. **The same flow everywhere.** The website and the chat app are two ways into one receipt-to-check-request process, with the same steps and the same checks.
