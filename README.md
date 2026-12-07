**Workflow:** A freelancer replies to client requests and quotes work, while catching scope creep.
**Input:** Client requests as email, WhatsApp chat, web form, voice-note transcript or PDF brief, in English, Hindi and Hinglish.
**Action:** An agent loop (plan, act, observe) with tools: it reads the request, matches the rate card with a confidence score (Superlinked SIE embeddings plus keywords), retries when unsure, then quotes, asks a question, or holds for the freelancer, and queues a reminder. Each draft reply is written in the client's language (English, Hindi or Hinglish) and passes a guard step. Nothing is sent and no money commitment is made without human approval.
**Proof:** `SIE_API_KEY=... python3 agent.py` runs 5 synthetic cases and writes `output.json` (`"embedder": "sie:Snowflake/snowflake-arctic-embed-l-v2.0"`): C1 email quote, C2 WhatsApp scope creep held, C3 unclear web form asks a question, C4 Hindi voice note matched to the revision item with a Hindi reply, C2 gets a Hinglish reply, C5 PDF brief with a 25% discount held. `python3 tests/test_agent.py` checks them. Each case in `output.json` has a `trace` (the agent's plan, tool and observation at every step) and a `followups` reminder.
# Freelance Quote Agent
Live demo (replays a recorded SIE run, no API key in the page): https://tamia02.github.io/freelance-quote-agent/
Demo video: https://drive.google.com/file/d/10YgQfz9-13FQY4kPlUuYYSGhcoy__GuV/view | Deck: https://drive.google.com/file/d/15mk9YkGC-Z7wRL50lAMQO027UjtRYIMt/view

Built for Superlinked Infer-a-thon, Track 1. Team: Vaslix (solo).
## How it works (agent loop)
`agentic.py` runs plan, act, observe for each request, up to 10 steps. The planner is a transparent rule-based policy: no LLM and no paid service. At each step it writes down why (`plan`), calls one tool, and records what it saw (`observation`). Tools:
1. `read_request`: normalises email, WhatsApp, form, voice-note (transcript) and PDF-brief input in English, Hindi and Hinglish. The voice step reads a supplied transcript; speech-to-text is a next step. PDFs are read with a small stdlib reader.
2. `match_rate_card`: scores each rate-card item (0 to 1) with SIE embeddings plus keywords.
3. `retry_match`: if confidence is below 0.6, re-scores sentence by sentence before giving up. This is the observe-and-replan step.
4. `apply_rules` (`data/rate_card.json`): out-of-scope work asked for free is held; discounts above 10% are held; totals above the auto-quote limit need approval; below 0.6 confidence it asks instead of guessing.
5. `guard_reply`: a rule-based phrase check (not a model) that blocks promises or money commitments in the draft. It covers English, Hindi and Hinglish wording.
6. `hold_for_approval`: puts held drafts in the freelancer's approval queue. Nothing is sent.
7. `schedule_followup`: queues a reminder for the freelancer (48h after a quote, 24h after a question, 4h after a hold). Reminders are data in `output.json`; no scheduler runs and nothing is sent.
Limits: the loop is deterministic, not a language-model planner. The `retry_match` step did not change any of the 5 demo cases.
Replies: `agent.py` picks a fixed template per decision (quote, ask, scope-creep hold, discount hold) in the client's language (`reply_language` in `output.json`). Item names come from the rate card in English, Hindi or Hinglish. Each case also keeps an English version (`draft_reply_en`) so the freelancer can read what will be sent.
## Superlinked SIE
`embedder.py` calls SIE Serverless (`POST https://api.superlinked.com/v1/encode/Snowflake%2Fsnowflake-arctic-embed-l-v2.0`, dense output, multilingual model) to embed each client message and each rate-card item. Score = 0.6 x keyword score + 0.4 x rescaled cosine similarity. Only the embedding capability of SIE is used; no other SIE models. Set `SIE_API_KEY` to use it. Without a key the same code falls back to the keyword scorer so the demo and tests run anywhere. The submitted `output.json` was produced with SIE (added 7 Dec, after the first submission, which had no SIE).
## What already exists
Closest products I found: Bonsai (https://www.hellobonsai.com/proposals) and HoneyBook (https://www.honeybook.com/blog/bonsai-alternatives). Their public pages describe proposals, contracts, invoices and client portals for freelancers. I did not find on those pages intake from Hinglish WhatsApp chats or voice notes, or a hold of out-of-scope requests against a signed scope. This is a read of public pages, not a full product audit, so they may do more than I list. This project does not replace them: it has no contracts, invoicing or payments, and it is a small synthetic demo.

## Known gaps against the Track 1 brief
- Replies: they come from fixed templates, not generated text. Only English, Hindi and Hinglish are covered, and the Hindi and Hinglish wording has not been checked by a native reviewer.
- Voice: the agent reads a supplied transcript (C4). No speech-to-text runs.
- Guard: a phrase list in English, Hindi and Hinglish, not a guard model. It can miss promises worded in other ways.
- History: decisions use the signed scope and the rate card. Past payments or client history are not used.
- SIE: only the embedding capability is used.
- Real systems: nothing is connected to a real inbox, WhatsApp or payment system.

## Data
All clients are synthetic. No real client data.
## Run
```
SIE_API_KEY=your-key python3 agent.py
python3 tests/test_agent.py
```
## Licence
MIT. Republishing by Superlinked as an example: pending the author's confirmation.
