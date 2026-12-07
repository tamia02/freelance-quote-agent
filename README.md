**Workflow:** A freelancer replies to client requests and quotes work, while catching scope creep.
**Input:** Client requests as email, WhatsApp chat, web form, voice-note transcript or PDF brief, in English, Hindi and Hinglish.
**Action:** Extracts the ask, matches it to a rate card with a confidence score (Superlinked SIE embeddings plus keywords), then quotes, asks a question, or holds for the freelancer. Replies pass a guard step. Nothing is sent and no money commitment is made without human approval.
**Proof:** `SIE_API_KEY=... python3 agent.py` runs 5 synthetic cases and writes `output.json` (`"embedder": "sie:Snowflake/snowflake-arctic-embed-l-v2.0"`): C1 email quote, C2 WhatsApp scope creep held, C3 unclear web form asks a question, C4 Hindi voice note matched to the revision item, C5 PDF brief with a 25% discount held. `python3 tests/test_agent.py` checks them.
# Freelance Quote Agent
Built for Superlinked Infer-a-thon, Track 1. Team: Vaslix (solo).
## How it works
1. `extract`: normalises email, WhatsApp, form, voice-note (transcript) and PDF-brief input (5 formats) in English, Hindi and Hinglish to text. The voice step reads a supplied transcript; a speech-to-text model is a pluggable next step. PDFs are read with a small stdlib reader (or `pdftotext` if installed).
2. `match`: scores each rate-card item (0 to 1). Below 0.6 the agent asks instead of guessing.
3. Rules (`data/rate_card.json`): out-of-scope work asked for free is held; discounts above 10% are held; totals above the auto-quote limit need approval.
4. `guard`: checks the outgoing draft for promises or money commitments.
5. Output: structured JSON per case (`output.json`).
## Superlinked SIE
`embedder.py` calls SIE Serverless (`POST https://api.superlinked.com/v1/encode/Snowflake%2Fsnowflake-arctic-embed-l-v2.0`, dense output, multilingual model) to embed each client message and each rate-card item. Score = 0.6 x keyword score + 0.4 x rescaled cosine similarity. Only the embedding capability of SIE is used; no other SIE models. Set `SIE_API_KEY` to use it. Without a key the same code falls back to the keyword scorer so the demo and tests run anywhere. The submitted `output.json` was produced with SIE (added 7 Dec, after the first submission, which had no SIE).
## Data
All clients are synthetic. No real client data.
## Run
```
SIE_API_KEY=your-key python3 agent.py
python3 tests/test_agent.py
```
## Licence
MIT. Republishing by Superlinked as an example: pending the author's confirmation.
