# GharSet

A voice agent for homes that depend on a cook, maid or driver.

You say what you need once, in your language. GharSet phones your helper in
theirs. If they can't come, it asks you, then calls your backup.

Built for the Sarvam Year-End Hackathon, Stop Procrastinating track.

## Status

Day 1. Only the backend skeleton exists so far. Nothing below is built until it
is ticked.

- [x] Backend skeleton with a health check
- [ ] Turn one request into a plan (Sarvam 105B)
- [ ] Judge if the helper really agreed (Sarvam Prism)
- [ ] Demo mode with simulated calls
- [ ] Real phone calls (Sarvam Voice Agents)
- [ ] Backup flow
- [ ] Web app

## Run the backend

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.12 for you.

```bash
cd backend
cp .env.example .env    # then add your Sarvam API key
uv sync
uv run uvicorn app.main:app --reload
```

Open http://localhost:8000/health to check it is running.

## Tests

```bash
cd backend
uv run pytest
```

Tests never make phone calls or paid API requests.
