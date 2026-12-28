"""The message that asks a helper if an AI may call them, in Hindi and dubbed into two languages.

    uv run python -m scripts.dub_ask

Bulbul speaks the Hindi one, and the Dubbing API of Content Studio keeps that voice in the others.
It shows the price and only goes on after a "yes". A job that was started is never paid for twice:
if this stops halfway, run it again and it waits for the same job. Every text has its own folder, so
a changed one never gets the old recordings.
"""

import base64
import hashlib
import io
import math
import time
import wave
from pathlib import Path

import httpx
from pydantic import ValidationError
from sarvamai import SarvamAI
from sarvamai.environment import SarvamAIEnvironment

from app.config import BACKEND_DIR, get_settings
from app.sarvam import SPEAKING_MODEL
from app.voice import CALLER, CODES

# To agree, they have to know that it is a machine, that the call is recorded and written
# down, and that no is fine.
ASK = (
    "नमस्ते। मैं एक AI असिस्टेंट हूं, इंसान नहीं। क्या मैं आपको फोन करके पूछ सकती हूं कि आप काम पर कब आएंगे? "
    "फोन की बातचीत रिकॉर्ड होगी और लिखी जाएगी। मना करना भी ठीक है। अपना जवाब उन्हें दीजिए, जिन्होंने यह भेजा है।"
)
INTO = ["Marathi", "Kannada"]
RUPEES_PER_MINUTE = 40  # For each language
MOST_RUPEES = 22

OUT = BACKEND_DIR / "dubbed"
LOOK_AGAIN_SECONDS = 10
LONGEST_WAIT_SECONDS = 30 * 60
JOBS = f"{SarvamAIEnvironment.PRODUCTION.creative}/jobs"


def folder_of(text: str) -> Path:
    """Named after the exact words."""
    return OUT / hashlib.sha256(text.encode()).hexdigest()[:8]


def seconds_of(recording: bytes) -> int:
    """Rounded up, like on the bill."""
    with wave.open(io.BytesIO(recording)) as sound:
        return math.ceil(sound.getnframes() / sound.getframerate())


def price_of(seconds: int) -> float:
    return seconds * len(INTO) * RUPEES_PER_MINUTE / 60


def speak(client: SarvamAI, path: Path) -> None:
    if path.exists():
        return
    spoken = client.text_to_speech.convert(
        model=SPEAKING_MODEL,
        text=ASK,
        language_code=CODES["Hindi"],
        speaker=CALLER["Hindi"],
        output_audio_codec="wav",
    )
    path.write_bytes(base64.b64decode(spoken.audios[0]))


def start(client: SarvamAI, source: Path, job: Path) -> None:
    created = client.dubbing.create(
        source_language_code=CODES["Hindi"],
        target_language_codes=[CODES[language] for language in INTO],
        export_options=["audio", "srt"],
        voice_cloning=True,
        num_speakers=1,
        register="common-indic",
        # `true` would cost twice as much.
        editor_flow=False,
        job_name="gharset-ask",
    )
    client.dubbing.upload(created.data.upload_url, source)
    # Written down first. If the answer to `start` gets lost, it may be running and paid for.
    job.write_text(created.data.job_id)
    begin(client, created.data.job_id)


def begin(client: SarvamAI, job_id: str) -> None:
    """Starting the same job twice doesn't cost more."""
    try:
        client.dubbing.start(job_id=job_id)
    except ValidationError:
        # Sarvam said yes, but calls the job `project_id`, and version 0.1.52 of the SDK can't read
        # that. A real no is another kind of error.
        pass


def look(key: str, job_id: str, what: str) -> dict:
    """Read the answer ourselves, for the same reason."""
    answer = httpx.get(
        f"{JOBS}/{job_id}/{what}",
        headers={"api-subscription-key": key},
        params={"limit": 100},
        timeout=30,
    )
    return answer.raise_for_status().json()["data"]


def collect(client: SarvamAI, key: str, job_id: str, out: Path) -> list[str]:
    """Wait for the files and save them. Returns what went wrong."""
    names = {CODES[language]: language.lower() for language in INTO}
    wanted = {(code, kind) for code in names for kind in ("audio", "srt")}
    until = time.monotonic() + LONGEST_WAIT_SECONDS
    while time.monotonic() < until:
        now = look(key, job_id, "live-status")
        status = now["status"]
        print(f"{status}, {now.get('progress')}%")
        if status in ("failed", "deleted"):
            why = now.get("error_message") or f"The job is {status}."
            return [why, f"To pay for a new one, delete {out / 'job.txt'} and run this again."]
        if status == "not_started":
            # We broke off right before the start.
            begin(client, job_id)
        if status in ("completed", "partial_failure"):
            exports = look(key, job_id, "export-status").get("exports") or []
            done = {(e["target_language"], e["export_type"]): e for e in exports}
            settled = {file for file, e in done.items() if e["status"] in ("completed", "failed")}
            if wanted <= settled or status == "partial_failure":
                break
        time.sleep(LOOK_AGAIN_SECONDS)
    else:
        return ["It takes longer than usual. Run this again later, it costs nothing more."]
    problems = []
    for code, kind in sorted(wanted):
        export = done.get((code, kind))
        if not export or export["status"] != "completed" or not export.get("download_url"):
            problems.append(f"No {kind} in {names[code]}.")
            continue
        # A signed address of the storage. It never gets our key.
        answer = httpx.get(export["download_url"], timeout=120, follow_redirects=True)
        answer.raise_for_status()
        (out / f"{names[code]}.{'wav' if kind == 'audio' else 'srt'}").write_bytes(answer.content)
    return problems


def run(client: SarvamAI, key: str, out: Path, answer=input) -> None:
    out.mkdir(parents=True, exist_ok=True)
    source, job = out / "hindi.wav", out / "job.txt"
    if not job.exists():
        speak(client, source)
        seconds = seconds_of(source.read_bytes())
        price = price_of(seconds)
        print(f"{seconds} seconds into {' and '.join(INTO)}: ₹{price:.2f}, maybe plus tax.")
        if price > MOST_RUPEES:
            return print(
                f"That is more than ₹{MOST_RUPEES}, so I stop here. Make the text shorter."
            )
        if answer("Type yes to spend that: ").strip().casefold() != "yes":
            return print("Nothing was dubbed.")
        start(client, source, job)
    problems = collect(client, key, job.read_text().strip(), out)
    print("\n".join(problems) or f"Done. The files are in {out}")


if __name__ == "__main__":
    key = get_settings().sarvam_api_key.get_secret_value()
    if key:
        run(SarvamAI(api_subscription_key=key), key, folder_of(ASK))
    else:
        print("Set SARVAM_API_KEY in backend/.env first.")
