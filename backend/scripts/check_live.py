"""Try the real Sarvam models on a few examples. This spends credits, so it is never
part of the automated tests.

    uv run python -m scripts.check_live plans
    uv run python -m scripts.check_live replies
    uv run python -m scripts.check_live replies "Haan haan"     (only the ones you name)
    uv run python -m scripts.check_live languages
    uv run python -m scripts.check_live languages Tamil Odia    (only the ones you name)
"""

import asyncio
import json
import sys
from collections import Counter
from datetime import datetime, time, timedelta
from pathlib import Path

from app.demo import HOUSE_REQUEST, SAMPLE_REQUEST
from app.household import DEMO_HELPERS, DEMO_OWNER
from app.phrases import opening_line
from app.plan import make_plans
from app.sarvam import SarvamError, get_sarvam
from app.verdict import judge_reply
from app.when import now_ist, resolve_day

EVALS = Path(__file__).resolve().parent.parent / "evals"

REQUESTS = [
    SAMPLE_REQUEST,
    "कल सुबह 8 बजे ड्राइवर को बोलो एयरपोर्ट जाना है",
    "Ask Rekha to come on Sunday at 11 in the morning, 10 people for lunch",
    "Lakshmi ko parso 7 baje bulao",
    "Cook ko bolna guests aa rahe hain",
    # More than one helper
    HOUSE_REQUEST,
    "कल सुबह लक्ष्मी 9 बजे आए और रमेश 11 बजे एयरपोर्ट जाए",
    "Sunday lunch for 10. Rekha at 10 AM, Sunita at 9 AM, Lakshmi at 8 AM, Ramesh at 12:30 PM",
    "Sunita aur Lakshmi dono ko kal shaam 5 baje bulao",
    "Sunita kal 6 baje dinner banaye, Ramesh ko bhi bol dena station jaana hai",
]


async def plans(only: list[str]) -> None:
    sarvam = get_sarvam()
    requests = only or REQUESTS
    results = await asyncio.gather(
        *(make_plans(sarvam, text, DEMO_HELPERS, now_ist()) for text in requests)
    )
    for text, plans in zip(requests, results, strict=True):
        print(f"\n> {text}\n  notes={plans.notes}")
        for plan in plans.jobs:
            helper = plan.helper.name if plan.helper else None
            print(f"  - who={helper} day={plan.day} arrive_at={plan.arrive_at}")
            print(f"    occasion={plan.occasion} people={plan.people} message={plan.message}")
            print(f"    assumed={plan.assumptions} ask={plan.questions}")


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


async def languages(only: list[str]) -> None:
    """A language only goes into the app if its clear yes is confirmed and its vague yes is not."""
    sarvam = get_sarvam()
    data = json.loads((EVALS / "replies_languages.json").read_text())
    today = now_ist().date()
    planned = datetime.combine(today + timedelta(days=1), time(18))
    rows = [row for row in data["replies"] if not only or row["language"] in only]
    a_few = asyncio.Semaphore(6)

    async def judge(row: dict):
        question = opening_line(row["language"], "Sunita", DEMO_OWNER, planned, today)
        async with a_few:
            return await judge_reply(sarvam, question, row["reply"], planned, today)

    results = await asyncio.gather(*(judge(row) for row in rows))
    right, total = Counter(), Counter()
    for row, verdict in zip(rows, results, strict=True):
        ok = verdict.outcome == row["expected"] and not verdict.asked_not_to_call
        right[row["language"]] += ok
        total[row["language"]] += 1
        scores = " ".join(f"{k}={v:.4f}" for k, v in verdict.probabilities.items())
        print(f"{'OK   ' if ok else 'WRONG'} {row['language']}: {row['reply']}")
        print(f"      got={verdict.outcome} expected={row['expected']} | {scores}")
        print(f"      {verdict.reason} | {[c.detail for c in verdict.checks[1:]]}")
    print("\n" + ", ".join(f"{name} {right[name]} of {total[name]}" for name in total))


if __name__ == "__main__":
    task = {"plans": plans, "replies": replies, "languages": languages}[sys.argv[1]]
    try:
        asyncio.run(task(sys.argv[2:]))
    except SarvamError as error:
        sys.exit(f"Stopped: {error}")
    print(f"{get_sarvam().requests} requests, about Rs {get_sarvam().rupees:.4f}")
