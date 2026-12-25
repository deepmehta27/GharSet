# GharSet

A voice agent for homes that depend on a cook, maid or driver.

You say what you need once, in your language. GharSet phones your helper in
theirs. If they can't come, it asks you, then calls your backup.

Built for the Sarvam Year-End Hackathon, Stop Procrastinating track.

## Status

Day 1. The two decisions at the heart of GharSet work: reading a request, and
judging a reply. It does not make phone calls yet. Nothing below is built until
it is ticked.

- [x] Backend skeleton with a health check
- [x] Turn one request into a plan (Sarvam 105B)
- [x] Judge if the helper really agreed (Sarvam Prism)
- [ ] Accuracy report on 30 replies the prompts were not tuned on
- [ ] Demo mode with simulated calls
- [ ] Real phone calls (Sarvam Voice Agents)
- [ ] Backup flow
- [ ] Web app

## When is a yes really a yes?

"Haan, dekhti hoon" sounds like a yes. It isn't one. GharSet says **confirmed**
only when all three checks pass:

1. Sarvam Prism is at least 85% sure the reply is a clear yes.
2. Prism finds no contradiction, like "haan aaungi... nahi, gaon jaana hai".
3. The helper said the time back, and plain code finds the day and time match.

| Helper says (asked for 6 PM) | Result |
| --- | --- |
| Ho, 6 vajta yete | Confirmed |
| 6 nahi, 7 baje aaungi | Other time, ask the user |
| Haan aaungi... nahi, kal toh gaon jaana hai | Declined |
| Haan, dekhti hoon | Unclear |
| Haan haan | Unclear, no time said back |

Sarvam 105B only reads out the time in the reply. It is never shown the time we
asked for, because in an early run it copied that time into a bare "haan haan"
and we got a false "confirmed".

## Run the backend

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.12 for you.

```bash
cd backend
cp .env.example .env    # then add your Sarvam API key
uv sync
uv run uvicorn app.main:app --reload
```

Open http://localhost:8000/health to check it is running, and
http://localhost:8000/docs to try the plan and the verdict from your browser.

## Tests

```bash
cd backend
uv run pytest
```

Tests never make phone calls or paid API requests. To try the real models on the
example replies (this spends a little credit):

```bash
uv run python -m scripts.check_live replies
```
