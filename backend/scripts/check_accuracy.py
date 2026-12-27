"""Judge the test replies on a running GharSet and write down every answer. This spends
credits, so it is never part of the automated tests.

    python3 -m scripts.check_accuracy https://gharset.vercel.app

Each reply goes through the same steps as a simulated call in the app: Sunita is called in that
language for tomorrow at 6 PM, and the reply is judged.
"""

import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

EVALS = Path(__file__).resolve().parent.parent / "evals"
IST = timezone(timedelta(hours=5, minutes=30))
# The public site allows 20 live requests a minute.
PAUSE_SECONDS = 4


def send(url: str, body: dict | None = None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=90) as answer:
        return json.load(answer)


def judge(api: str, helper: str, day: str, row: dict) -> dict:
    task_id = uuid.uuid4().hex
    plan = {"id": task_id, "helper_id": helper, "language": row["language"], "day": day}
    task = send(f"{api}/tasks", plan | {"arrive_at": "18:00", "occasion": "dinner", "people": 4})
    step = {"action": "call", "version": task["version"]}
    task = send(f"{api}/tasks/{task_id}/actions", step)
    call = task["calls"][-1]["id"]
    task = send(f"{api}/tasks/{task_id}/calls/{call}/simulate", {"reply": row["reply"]})
    return task["calls"][-1]


def main(site: str) -> None:
    api = site.rstrip("/") + "/api"
    test = json.loads((EVALS / "replies_test.json").read_text())
    helper = next(h["id"] for h in send(f"{api}/helpers") if h["name"] == "Sunita")
    now = datetime.now(IST)
    day = str(now.date() + timedelta(days=1))
    results = []
    for number, row in enumerate(test["replies"], 1):
        try:
            verdict = judge(api, helper, day, row)["verdict"]
            got, reason = verdict["outcome"], verdict["reason"]
        except (urllib.error.URLError, TimeoutError, KeyError, TypeError) as error:
            got, reason = "error", str(error)
        results.append(row | {"number": number, "got": got, "reason": reason})
        print(
            number, row["language"], f"expected={row['expected']} got={got} | {reason}", flush=True
        )
        time.sleep(PAUSE_SECONDS)
    run = {"site": site, "run_at": now.isoformat(timespec="minutes"), "results": results}
    (EVALS / "results_test.json").write_text(json.dumps(run, ensure_ascii=False, indent=1) + "\n")
    print(sum(r["got"] == r["expected"] for r in results), "of", len(results), "as labelled")


if __name__ == "__main__":
    main(sys.argv[1])
