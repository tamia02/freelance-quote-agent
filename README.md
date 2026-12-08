**Workflow:** A freelancer replies to client requests and quotes work, while catching scope creep.
**Input:** Client requests as email, WhatsApp chat, web form, voice-note transcript or PDF brief, in English, Hindi and Hinglish.
**Action:** An agent loop (plan, act, observe) with tools: it reads the request, matches the rate card with a confidence score (Superlinked SIE embeddings plus keywords), retries when unsure, then quotes, asks a question, or holds for the freelancer, and queues a reminder. Each draft reply is written in the client's language (English, Hindi or Hinglish) and passes a guard step. Nothing is sent and no money commitment is made without human approval.
**Proof:** `SIE_API_KEY=... python3 agent.py` runs 15 synthetic cases and writes `output.json`, recorded on 8 Dec 2026 with SIE live: embeddings (`snowflake-arctic-embed-l-v2.0`), speech-to-text (`whisper-large-v3-turbo`, on the C4 Hindi voice note, an audio file made with a text-to-speech tool) and a safety guard (`Qwen3Guard-Gen-4B`) on every outgoing draft. C1 email quote, C2 WhatsApp scope creep held, C3 unclear form asks a question, C4 Hindi voice note transcribed and quoted, C5 PDF with a 25% discount held, C6 to C15 Indian freelance situations (GST, payment terms, Devanagari digits and Hindi number words, client history, rush, an ambiguous request, a prompt-injection PDF). `python3 tests/test_agent.py` checks them (offline without a key; with a key it also runs the SIE path). Each case has a `trace` (plan, tool and observation at every step) and a `followups` reminder.
# Freelance Quote Agent
Live demo (replays the recorded SIE run of all 15 cases, no API key in the page): https://tamia02.github.io/freelance-quote-agent/
Demo video: https://drive.google.com/file/d/10YgQfz9-13FQY4kPlUuYYSGhcoy__GuV/view | Deck: https://drive.google.com/file/d/15mk9YkGC-Z7wRL50lAMQO027UjtRYIMt/view

Built for Superlinked Infer-a-thon, Track 1. Team: Vaslix (solo).
## How it works (agent loop)
`agentic.py` runs plan, act, observe for each request, up to 10 steps (at most 7 are used on the 15 cases). The planner is a transparent rule-based policy: no LLM and no paid service. At each step it writes down why (`plan`), calls one tool, and records what it saw (`observation`). Tools:
1. `read_request`: normalises email, WhatsApp, form, voice-note (transcript) and PDF-brief input in English, Hindi and Hinglish. The voice step reads a supplied transcript; speech-to-text is a next step. PDFs are read with a small stdlib reader.
2. `match_rate_card`: scores each rate-card item (0 to 1) with SIE embeddings plus keywords. A revision of something already in the signed scope is quoted alone (C4: LOGO-REV, not LOGO plus LOGO-REV).
3. `retry_match`: if confidence is below 0.6, re-scores sentence by sentence before giving up. This is the observe-and-replan step.
4. `check_history` (`data/client_history.json`): looks the client up by exact name. An overdue invoice or any past scope dispute makes the rules hold. It adds a `history` step to every trace, including "no history on file".
5. `apply_rules` (`data/rate_card.json`), in this order. Hold: text that tries to instruct the agent (prompt injection, ignored); client history flag; out-of-scope work asked for free; discount above 10% (asked as a number or implied by a budget more than 10% below the price); payment terms that are pay-after-delivery, no advance, or an advance below ours. Then ask below 0.6 confidence, otherwise quote. A quote above the auto-quote limit, or a rush quote, also needs approval.
   - Prices are ex-GST. If the client mentions GST the quote adds 18%: "plus GST" or no qualifier is quoted as price plus GST shown separately; "including GST" is quoted as an all-in total and the client's budget is compared with the GST-inclusive price. The auto-quote limit is checked on the amount the client pays, including GST and rush.
   - Rush words (urgent, ASAP, by tomorrow, kal tak, jaldi) add a 25% surcharge and need approval. The reply does not promise a date.
   - Payment terms in a quote: 50% advance below INR 15000, 40/30/30 milestones at or above it.
   - Numbers: Devanagari digits and Hindi/Hinglish number words ("do hazaar", "dhai hazaar", "dedh lakh") are converted before budgets and discounts are read (`signals.py`).
6. `guard_reply`: two layers. (a) `guard_rules.py`, a rule-based phrase check (not a model) that blocks promises or money commitments in the draft, in English, Hindi and Hinglish: guarantees, "pakka"/"promise"/"vaada", free-work wordings ("free mein kar denge", "बिना पैसे", "no extra charge"), refund and money-back wording, delivery promises ("kal tak de denge", "कल तक दे देंगे", "within 24 hours"), and confirmation claims (booking confirmed, payment received, an approved discount). Matching is normalised for case and for the nukta in Devanagari. (b) With a key, the draft also goes to the SIE safety model Qwen3Guard-Gen-4B (`sie_tools.py`, `/v1/chat/completions`, temperature 0). It blocks drafts it calls Unsafe or answers in a form we cannot read. It screens for harm (abuse, illegal acts); it does not know our money rules, so the promise and commitment checks stay in layer (a). If the SIE call fails, the rule result stands and the failure is written in the trace.
7. `hold_for_approval`: puts held drafts in the freelancer's approval queue. Nothing is sent.
8. `schedule_followup`: queues a reminder for the freelancer (48h after a quote, 24h after a question, 4h after a hold). Reminders are data in `output.json`; no scheduler runs and nothing is sent.
Limits: the loop is deterministic, not a language-model planner. The `retry_match` step did not change any of the 5 demo cases.
Replies: `agent.py` picks a fixed template per decision (quote, ask, scope-creep hold, discount hold, neutral hold for history and injection, payment-terms hold) in the client's language (`reply_language` in `output.json`). Item names come from the rate card in English, Hindi or Hinglish. Each case also keeps an English version (`draft_reply_en`) so the freelancer can read what will be sent.
## Superlinked SIE
Three SIE capabilities are used, all through SIE Serverless with `SIE_API_KEY` (read from the environment, never stored in the repo):
1. Embeddings: `embedder.py` calls `POST /v1/encode/Snowflake%2Fsnowflake-arctic-embed-l-v2.0` (dense, multilingual) for each client message and each rate-card item (name, keywords and a few Hindi/Hinglish aliases from `data/rate_card.json`). Score = 0.6 x keyword score + 0.4 x rescaled cosine similarity.
2. Speech-to-text: C4 reads `data/voice/c4.ogg` (synthetic Hindi speech made with a text-to-speech tool, not a real client) through `POST /v1/extract/openai%2Fwhisper-large-v3-turbo`. `output.json` keeps both the transcript SIE returned and the reference text. In the recorded run they differ by one word (SIE heard लोगों for लोगो); the keyword list contains both forms, so the match is unchanged.
3. Safety guard: Qwen3Guard-Gen-4B as described in step 6.
Without a key the same code falls back to the keyword scorer, the supplied transcript in `data/voice/c4.json` and the rule guard, so the demo and tests run anywhere. The recorded run in `output.json` was made on 8 Dec 2026 with all three. Earlier versions (6 and 7 Dec) used embeddings only. Not used: SIE extract (NER), classify, OCR, document-to-markdown, reranking.
## What already exists
Closest products I found: Bonsai (https://www.hellobonsai.com/proposals) and HoneyBook (https://www.honeybook.com/blog/bonsai-alternatives). Their public pages describe proposals, contracts, invoices and client portals for freelancers. I did not find on those pages intake from Hinglish WhatsApp chats or voice notes, or a hold of out-of-scope requests against a signed scope. This is a read of public pages, not a full product audit, so they may do more than I list. This project does not replace them: it has no contracts, invoicing or payments, and it is a small synthetic demo.

## Known gaps against the Track 1 brief
- Replies: they come from fixed templates, not generated text. Only English, Hindi and Hinglish are covered, and the Hindi and Hinglish wording has not been checked by a native reviewer.
- Voice: one case (C4), one synthetic Hindi clip; SIE transcribes it. Real phone-quality, noisy or Marathi audio has not been tried.
- Planner: a fixed rule-based policy, not a language-model planner.
- SIE: embeddings, speech-to-text and the safety guard are used (see above). The `aliases` in the rate card were added after C6, C10 and C4 scored below the confidence threshold with SIE; they are tuned on our own synthetic cases, so treat the scores as a demo, not a benchmark.
- Guard: the SIE model checks for harm, not for promises. The promise and commitment check is a phrase list, so it can miss other wordings, and it blocks any draft containing "refund", even a refusal, so a human decides. The SIE guard was only seen returning Safe on our own templates; we did not test it on adversarial drafts beyond one extortion sentence.
- Injection check: also a phrase list. A differently worded instruction in a client PDF can get past it. The client's text is still never executed as an instruction, and nothing is sent without approval.
- History: matched on the exact client name from a small synthetic JSON file; no real invoicing data. Only overdue invoices and scope disputes cause a hold.
- Numbers and GST: GST is a flat 18% on the whole quote; no HSN/SAC codes, reverse charge or invoicing. Number words cover the common ones only. Quantities (for example "3 reels") are not read; each rate-card item is priced once.
- Real systems: nothing is connected to a real inbox, WhatsApp or payment system.

## Data
All clients are synthetic. No real client data.
## Run
```
SIE_API_KEY=your-key python3 agent.py                 # writes output.json
python3 agent.py --out output_offline.json            # no key: keyword scorer, supplied transcript, rule guard; leaves output.json alone
python3 build_demo.py                                 # refresh the data inside index.html from both files
python3 tests/test_agent.py                           # 16 tests, offline
```
## Licence
MIT.

Superlinked has permission to republish this project as an example.
