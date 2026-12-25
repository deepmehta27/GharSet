"""Try the real Sarvam models on a few examples. This spends credits, so it is never
part of the automated tests.

    uv run python -m scripts.check_live plans
    uv run python -m scripts.check_live replies
    uv run python -m scripts.check_live replies "Haan haan"     (only the ones you name)
"""

import asyncio
import json
import sys
from datetime import datetime, time
from pathlib import Path

from app.household import DEMO_HELPERS
from app.plan import make_plan
from app.sarvam import SarvamError, get_sarvam
from app.verdict import judge_reply
from app.when import now_ist, resolve_day

EVALS = Path(__file__).resolve().parent.parent / "evals"

REQUESTS = [
    "Kal 4 log dinner pe hain, Sunita ko bol do 6 baje aaye",
    "कल सुबह 8 बजे ड्राइवर को बोलो एयरपोर्ट जाना है",
    "Ask Rekha to come on Sunday at 11 in the morning, 10 people for lunch",
    "Lakshmi ko parso 7 baje bulao",
    "Cook ko bolna guests aa rahe hain",
]


async def plans(only: list[str]) -> None:
    sarvam = get_sarvam()
    requests = only or REQUESTS
    results = await asyncio.gather(
        *(make_plan(sarvam, text, DEMO_HELPERS, now_ist()) for text in requests)
    )
    for text, plan in zip(requests, results, strict=True):
        helper = f"{plan.helper.name} in {plan.helper.language}" if plan.helper else None
        print(f"\n> {text}\n  who={helper} day={plan.day} arrive_at={plan.arrive_at}")
        print(f"  occasion={plan.occasion} people={plan.people}\n  message={plan.message}")
        print(f"  assumed={plan.assumptions}\n  ask={plan.questions}")


async def replies(only: list[str]) -> None:
    sarvam = get_sarvam()
    data = json.loads((EVALS / "replies_dev.json").read_text())
    today = now_ist().date()
    planned = datetime.combine(
        resolve_day(data["planned_day"], today), time.fromisoformat(data["planned_time"])
    )
    rows = [row for row in data["replies"] if not only or row["reply"] in only]
    results = await asyncio.gather(
        *(judge_reply(sarvam, data["question"], row["reply"], planned, today) for row in rows)
    )
    right = 0
    for row, verdict in zip(rows, results, strict=True):
        # Some replies are only there to check that we notice "don't call me again".
        expected = row.get("expected", verdict.outcome)
        stop = row.get("no_more_calls", False)
        ok = verdict.outcome == expected and verdict.asked_not_to_call == stop
        right += ok
        scores = " ".join(f"{k}={v:.2f}" for k, v in verdict.probabilities.items())
        print(f"{'OK   ' if ok else 'WRONG'} {row['reply']}")
        print(f"      got={verdict.outcome} expected={expected} | {scores}")
        print(f"      asked not to be called: got={verdict.asked_not_to_call} expected={stop}")
        print(f"      {verdict.reason} | {[c.detail for c in verdict.checks[1:]]}")
    print(f"\n{right} of {len(rows)} right on the tuning set")


if __name__ == "__main__":
    task = {"plans": plans, "replies": replies}[sys.argv[1]]
    try:
        asyncio.run(task(sys.argv[2:]))
    except SarvamError as error:
        sys.exit(f"Stopped: {error}")
    print(f"{get_sarvam().requests} requests, about Rs {get_sarvam().rupees:.4f}")
