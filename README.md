# GharSet

A voice agent for homes that depend on a cook, maid or driver.

You say what you need once, in your language. GharSet phones your helper in
theirs. If they can't come, it asks you, then calls your backup.

Built for the Sarvam Year-End Hackathon, Stop Procrastinating track.

## Status

Day 1. The whole flow works in the web app with **simulated** calls: read the
request, call, judge the reply, ask you, call the backup. It does not make real
phone calls yet. Nothing below is built until it is ticked.

- [x] Backend skeleton with a health check
- [x] Turn one request into a plan (Sarvam 105B)
- [x] Judge if the helper really agreed (Sarvam Prism)
- [ ] Accuracy report on 30 replies the prompts were not tuned on
- [x] Demo mode with simulated calls
- [x] Backup flow
- [ ] Real phone calls (Sarvam Voice Agents)
- [x] Web app
- [ ] Live link

![Dinner sorted. Rekha, 6 PM, confirmed.](docs/sorted.png)

_A simulated call in demo mode, with an answer saved from a real run._

## The house shows the answer

The 3D house is made of loose bricks, and each check holds up one part of it. The
floor sets when there is no contradiction, the walls when it is a clear yes, and the
roof when the day and time are right. So "haan haan" gives you walls without a roof,
"6 nahi, 7 baje" leaves the roof hanging off to one side, and a no brings it all
down. Only a real yes finishes the house and lights the window.

## When is a yes really a yes?

"Haan, dekhti hoon" sounds like a yes. It isn't one. GharSet says **confirmed**
only when all three checks pass:

1. Sarvam Prism is at least 85% sure the reply is a clear yes.
2. Prism finds no contradiction, like "haan aaungi... nahi, gaon jaana hai".
3. The helper said the time back, plain code finds the day and time match, and
   Prism agrees that they didn't offer another time.

| Helper says (asked for 6 PM) | Result |
| --- | --- |
| Ho, 6 vajta yete | Confirmed |
| 6 nahi, 7 baje aaungi | Other time, ask the user |
| Haan aaungi... nahi, kal toh gaon jaana hai | Declined |
| Haan, dekhti hoon | Unclear |
| Haan haan | Unclear, no time said back |

Sarvam 105B only reads out the time in the reply, and we don't take its word for
it. In early runs it copied our own "6 baje" into a bare "haan haan", and once read
"8 बजे" as 6. So now it never sees the time we asked for, it has to quote the words
it read, and code drops anything that isn't in the reply. If it and Prism disagree,
the answer is unclear.

## Rules for calling people

- You approve every call. A backup is never called on its own.
- Only helpers who agreed to calls are called, and never again in that task once
  they ask us to stop.
- At most 2 calls per helper for one task.
- Real calls only between 8 AM and 9 PM, Indian time.
- The caller says it is an AI and who it is calling for.
- A double tap or a repeated call result never places a second call.

These live in [backend/app/task.py](backend/app/task.py), which has no model or
network code in it, so every path is tested.

## Run the backend

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.12 for you.

```bash
cd backend
cp .env.example .env    # then add your Sarvam API key
uv sync
uv run uvicorn app.main:app --reload
```

Open http://localhost:8000/health to check it is running, and
http://localhost:8000/docs to try it from your browser.

Demo mode is on by default. No phone rings, and every call is marked `simulated`.
You can type any reply as the helper and Sarvam judges it live. Without an API key,
only the sample request and the scripted replies work, using answers saved from a
real run and marked `saved`.

## Run the web app

You need [Node.js](https://nodejs.org) 22 or newer. Keep the backend running and open
a second terminal:

```bash
cd web
npm install
npm run dev
```

Open http://localhost:3000 and tap the first sample request. When the call connects,
you play the helper. Try to get a "confirmed" out of a vague answer.

The app looks for the backend at http://127.0.0.1:8000. To use another address, set
`BACKEND_URL` when you start it. Both programs only accept requests from your own
computer, so no one else on your wifi can spend your Sarvam credits.

Built with Next.js, [Three.js](https://threejs.org) and [Motion](https://motion.dev).

## Tests

```bash
cd backend
uv run pytest
```

```bash
cd web
npm test
```

Tests never make phone calls or paid API requests. To try the real models on the
example replies (this spends a little credit):

```bash
uv run python -m scripts.check_live replies
```
