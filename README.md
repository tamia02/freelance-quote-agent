**Workflow:** A freelancer replies to client requests and quotes work, while catching scope creep.
**Input:** Client requests as email, WhatsApp chat, web form, voice-note transcript or PDF brief, in English, Hindi and Hinglish.
**Action:** Extracts the ask, matches it to a rate card with a confidence score, then quotes, asks a question, or holds for the freelancer. Replies pass a guard step. Nothing is sent and no money commitment is made without human approval.
**Proof:** `python3 agent.py` runs 5 synthetic cases and writes `output.json`: 1 messy multi-match (C4, a Hindi voice note), 1 unclear ask that triggers a question (C3), 2 cases held by a rule (C2 WhatsApp scope creep, C5 PDF brief with a discount over 10%). `python3 tests/test_agent.py` checks them.

# Freelance Quote Agent

Built for Superlinked Infer-a-thon, Track 1. Team: Vaslix (solo).

## How it works
1. `extract`: normalises email, WhatsApp, form, voice-note (transcript) and PDF-brief input (5 formats) in English, Hindi and Hinglish to text. The voice step reads a supplied transcript; a speech-to-text model is a pluggable next step. PDFs are read with a small stdlib reader (or `pdftotext` if installed).
2. `match`: scores each rate-card item (0 to 1). Below 0.6 the agent asks instead of guessing.
3. Rules (`data/rate_card.json`): out-of-scope work asked for free is held; discounts above 10% are held; totals above the auto-quote limit need approval.
4. `guard`: checks the outgoing draft for promises or money commitments.
5. Output: structured JSON per case (`output.json`).

## Superlinked SIE
`embedder.py` is a swappable layer. With `SIE_API_KEY` set it uses `SIEEmbedder`; without it a local keyword scorer is used so the demo runs anywhere. Status: SIE console access is pending, so the SIE call is not wired yet.

## Data
All clients are synthetic. No real client data.

## Run
```
python3 agent.py
python3 tests/test_agent.py
```

## Licence
MIT. Republishing by Superlinked as an example: pending the author's confirmation.
