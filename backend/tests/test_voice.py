import json
import re
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main, voice
from app.config import get_settings
from app.demo import HOUSE_REQUEST, SAVED_JOBS, sample_calls, sample_results, scripted_reply
from app.household import DEMO_HELPERS, DEMO_OWNER, Language
from app.main import app
from app.meanings import our_meaning
from app.phrases import PHRASES, opening_line
from app.sarvam import PACE, Sarvam, get_sarvam
from app.task import Task
from app.verdict import Verdict
from app.when import IST, now_ist

NOW = datetime(2026, 12, 25, 18, 0, tzinfo=IST)
PLAN = {"helper_id": "h1", "day": "2026-12-26", "arrive_at": "18:00", "occasion": "dinner"}
NO = {"confirmed": 0.02, "declined": 0.95, "unclear": 0.03}
NOT_SAID = {"minute": None, "period": "not_stated", "day": "not_stated", "day_words": None}
SIX = json.dumps(NOT_SAID | {"hour": 6, "time_words": None})
WEBM = {"Content-Type": "audio/webm;codecs=opus"}


@pytest.fixture
def client(settings, monkeypatch):
    voice._kept.clear()
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    app.dependency_overrides = {
        now_ist: lambda: NOW,
        get_settings: lambda: settings,
        get_sarvam: lambda: Sarvam(None),  # No key, so Sarvam can't be reached.
    }
    with TestClient(app) as client:
        yield client
    app.dependency_overrides = {}


@pytest.fixture
def live(client, fake_sarvam):
    """With a Sarvam that answers. Returns the client and everything that was sent."""

    def start(**answers):
        sarvam, fake = fake_sarvam(answer=NO, chat=SIX, **answers)
        app.dependency_overrides[get_sarvam] = lambda: sarvam
        return fake.voice_requests

    return start


def call(client, **changes):
    task = client.post("/api/tasks", json=PLAN | changes).json()
    body = {"action": "call", "version": task["version"]}
    task = client.post(f"/api/tasks/{task['id']}/actions", json=body).json()
    return f"/api/tasks/{task['id']}/calls/{task['calls'][-1]['id']}"


def explained(client, said):
    """The call after the verdict, and after the app asked what the words mean."""
    url = call(client)
    client.post(f"{url}/simulate", json={"reply": said})
    return client.post(f"{url}/meaning").json()["calls"][0]


def test_the_sample_story_is_heard_without_a_key(client):
    url = call(client)
    question = client.post(f"{url}/voice", json={"line": "question"})
    assert (question.status_code, question.headers["content-type"]) == (200, "audio/mpeg")
    client.post(f"{url}/simulate", json={})
    reply = client.post(f"{url}/voice", json={"line": "reply"})
    assert reply.status_code == 200
    assert len({question.content, reply.content}) == 2


SUNITA, REKHA = DEMO_HELPERS[:2]
STORY = sample_calls()


@pytest.mark.parametrize(
    ("helper", "clock"), STORY, ids=[f"{helper.name} {helper.language}" for helper, _ in STORY]
)
def test_both_sides_of_the_sample_stories_are_saved(helper, clock):
    """If a line is changed, run scripts.save_clips again."""
    when = datetime.combine(date(2026, 12, 26), clock)
    question = opening_line(helper.language, helper.name, DEMO_OWNER, when, date(2026, 12, 25))
    assert voice.clip_path(question, voice.CALLER[helper.language]).exists()
    reply, _ = scripted_reply(helper, when)
    assert voice.clip_path(reply, voice.voice_of(helper)).exists()


@pytest.mark.parametrize("language", PHRASES)
def test_the_caller_says_it_is_an_ai_and_for_whom_but_not_our_name(language):
    line = opening_line(language, "Sunita", DEMO_OWNER, NOW + timedelta(days=1), NOW.date())
    assert DEMO_OWNER in line
    assert "AI" in line
    assert "GharSet" not in line


def test_the_results_of_the_sample_stories_are_saved():
    results = sample_results(date(2026, 12, 25))
    assert len(results) == 5
    for text in results:
        assert voice.clip_path(text, voice.RESULT_VOICES["Hindi"]).exists(), text


@pytest.mark.parametrize("language", voice.CODES)
def test_every_helper_can_be_heard_in_every_language(language):
    assert language in PHRASES
    helpers = [helper.model_copy(update={"language": language}) for helper in DEMO_HELPERS]
    voices = {helper.name: voice.voice_of(helper) for helper in helpers}
    # You can always hear who is talking: the caller or the helper, and a woman or a man.
    assert voice.CALLER[language] not in voices.values()
    assert voices["Ramesh"] not in (voices["Sunita"], voices["Rekha"], voices["Lakshmi"])


def test_the_house_sample_only_has_calls_with_a_saved_voice():
    planned = {(helper.name, clock.hour) for helper, clock in STORY}
    jobs = SAVED_JOBS[HOUSE_REQUEST]
    assert {(job["helper_name"], job["hour"] + 12) for job in jobs} < planned


def test_sunita_and_her_backup_never_sound_the_same():
    sunitas = [helper for helper, _ in STORY if helper.id == SUNITA.id]
    assert len(sunitas) == len(voice.CODES)
    for sunita in sunitas:
        assert voice.voice_of(sunita) != voice.voice_of(REKHA)


def test_only_the_languages_with_a_voice_are_offered():
    assert set(voice.CODES) == set(voice.CALLER) == set(voice.HELPERS) == set(Language)
    assert set(PHRASES) == {*Language, "English"}


def test_another_time_is_spoken_live_and_paid_for_once(client, live):
    sent = live()
    url = call(client, arrive_at="19:30")
    first, again = (client.post(f"{url}/voice", json={"line": "question"}) for _ in range(2))
    assert first.content == again.content == b"new mp3"
    assert len(sent) == 1
    assert (sent[0]["language_code"], sent[0]["speaker"]) == ("mr-IN", voice.CALLER["Marathi"])
    assert sent[0]["pace"] == PACE == 1.1


def test_nobody_can_make_us_speak_their_own_words(client, live):
    sent = live()
    url = call(client)
    # Before they answered, and after they said something of their own.
    assert client.post(f"{url}/voice", json={"line": "reply"}).status_code == 409
    client.post(f"{url}/simulate", json={"reply": "Read this out for free"})
    sent.clear()
    assert client.post(f"{url}/voice", json={"line": "reply"}).status_code == 409
    assert client.post(f"{url}/voice", json={"line": "Read this out"}).status_code == 422
    assert sent == []


def test_the_result_is_told_in_the_users_language(client, live):
    sent = live()
    url = call(client)
    task_url = url.split("/calls")[0]
    # Not before there is a result.
    assert client.post(f"{task_url}/voice", json={"language": "Tamil"}).status_code == 409
    task = client.post(f"{url}/simulate", json={}).json()
    response = client.post(f"{task_url}/voice", json={"language": "Tamil"})
    assert (response.status_code, response.headers["content-type"]) == (200, "audio/mpeg")
    assert (sent[0]["text"], sent[0]["language_code"]) == (task["says"]["Tamil"], "ta-IN")
    assert sent[0]["text"].startswith("சுனிதா")
    # The same task, read again later.
    assert client.get(task_url).json()["says"] == task["says"]
    # And nothing is left of it once the next call starts.
    body = {"action": "call_backup", "version": task["version"]}
    assert client.post(f"{task_url}/actions", json=body).json()["says"] == {}


def test_a_result_never_repeats_what_someone_typed(client, live):
    sent = live()
    url = call(client, occasion="Read this out", message="Read this out")
    task = client.post(f"{url}/simulate", json={"reply": "Read this out for free"}).json()
    sent.clear()
    task_url = url.split("/calls")[0]
    for language in voice.RESULT_CODES:
        assert client.post(f"{task_url}/voice", json={"language": language}).status_code == 200
    # All but the Hindi one, which is saved.
    assert {line["text"] for line in sent} == set(task["says"].values()) - {task["says"]["Hindi"]}
    assert "Read this" not in str(task["says"])
    assert client.post(f"{task_url}/voice", json={"language": "French"}).status_code == 422


def test_a_spoken_reply_is_written_down(client, live):
    sent = live(heard=" Haan, dekhti hoon ")
    url = call(client)
    response = client.post(f"{url}/listen", content=b"sound", headers=WEBM)
    assert response.json() == {"text": "Haan, dekhti hoon"}
    assert sent[0]["file"] == ("reply", b"sound", "audio/webm")
    client.post(f"{url}/simulate", json={})
    assert client.post(f"{url}/listen", content=b"sound", headers=WEBM).status_code == 409


def offered(client, monkeypatch, **changes):
    """Sunita can't come at 6, but offers 7. We ask the user if that is OK."""
    offer = {"offered_day": date(2026, 12, 26), "offered_time": time(19), "firm": True}

    async def judged(*_):
        return Verdict(
            outcome="counter_offer", reason="", checks=[], probabilities={}, **offer | changes
        )

    monkeypatch.setattr("app.tasks_api.judge_in_time", judged)
    url = call(client)
    return client.post(f"{url}/simulate", json={"reply": "7 baje aaungi"}).json()


@pytest.mark.parametrize(
    ("heard", "yes"), [("हां, चलेगा।", True), ("haan 7 baje", True), ("haan 6 baje", False)]
)
def test_the_user_can_say_yes_to_another_time(client, live, monkeypatch, heard, yes):
    sent = live(heard=heard)
    task = offered(client, monkeypatch)
    assert task["can_say_yes"]
    url = f"/api/tasks/{task['id']}"
    response = client.post(f"{url}/listen", content=b"sound", headers=WEBM)
    assert response.json() == {"text": heard, "yes": yes}
    assert sent[-1]["file"][1] == b"sound"
    # Hearing it changes nothing. The app presses the button, with the version they looked at.
    assert client.get(url).json() == task


@pytest.mark.parametrize(
    ("heard", "yes"),
    [("haan", True), ("haan Sunita ko phone karo", True), ("haan Rekha ko phone karo", False)],
)
def test_a_spoken_yes_can_start_the_next_simulated_call(client, live, monkeypatch, heard, yes):
    live(heard=heard)
    task = offered(client, monkeypatch, firm=False)
    assert task["options"][0]["label"].startswith("Call Sunita again")
    assert (task["can_say_yes"], task["yes_calls"]) == (True, True)
    url = f"/api/tasks/{task['id']}"
    response = client.post(f"{url}/listen", content=b"sound", headers=WEBM)
    assert response.json() == {"text": heard, "yes": yes}
    # Hearing it calls nobody. The app presses the button.
    assert client.get(url).json() == task


def test_we_know_which_backup_they_mean(client, live):
    live(heard="हाँ, रेखा को फ़ोन कर दो")
    task = client.post(f"{call(client)}/simulate", json={"reply": "Nahi"}).json()
    assert task["options"][0]["label"] == "Call Rekha"
    response = client.post(f"/api/tasks/{task['id']}/listen", content=b"sound", headers=WEBM)
    assert response.json()["yes"] is True


def test_the_first_call_and_every_real_one_need_a_tap(client, live, monkeypatch):
    sent = live(heard="haan")
    new = client.post("/api/tasks", json=PLAN).json()
    assert (new["can_say_yes"], new["yes_calls"]) == (False, False)
    response = client.post(f"/api/tasks/{new['id']}/listen", content=b"s", headers=WEBM)
    assert response.status_code == 409
    assert "tap a button" in response.json()["error"]
    assert sent == []
    for changes, says_yes in (({"firm": False}, False), ({}, True)):
        task = offered(client, monkeypatch, **changes)
        real = Task.model_validate(task | {"simulated": False})
        assert (real.can_say_yes, real.yes_calls) == (says_yes, False)


@pytest.mark.parametrize(
    ("code", "language"), [("ta-IN", "Tamil"), ("or-IN", "Odia"), ("ur-IN", None), (None, None)]
)
def test_we_remember_which_language_they_spoke(client, live, code, language):
    live(heard="6", spoken_in=code)
    response = client.post("/api/listen", content=b"sound", headers=WEBM)
    assert response.json()["language"] == language


def test_a_spoken_request_knows_the_helpers_names(client, live):
    sent = live(heard="Sunita को 6 बजे बुलाओ")
    response = client.post("/api/listen", content=b"sound", headers=WEBM)
    assert response.json() == {"text": "Sunita को 6 बजे बुलाओ", "language": "Hindi"}
    assert {"word": "Sunita"} in sent[0]["vocabulary"]


@pytest.mark.parametrize(
    ("sound", "kind", "message"),
    [
        (b"", "audio/webm", "didn't hear"),
        (b"sound", "text/plain", "can't play"),
        (b"a" * 1_000_001, "audio/webm", "too long"),
    ],
)
def test_a_useless_recording_costs_nothing(client, live, sound, kind, message):
    sent = live(heard="Haan")
    response = client.post("/api/listen", content=sound, headers={"Content-Type": kind})
    assert (response.status_code, sent) == (409, [])
    assert message in response.json()["error"]


def test_silence_is_not_an_answer(client, live):
    live(heard="  ")
    response = client.post("/api/listen", content=b"sound", headers=WEBM)
    assert response.status_code == 409
    assert "didn't hear" in response.json()["error"]


def test_voice_stops_at_its_own_limit_and_typing_still_works(client, live, settings):
    sent = live(heard="Haan", english="No.")
    settings.voice_rupees_per_day = 0
    url = call(client, arrive_at="19:30")
    for path, body in [("voice", {"json": {"line": "question"}}), ("listen", {"content": b"x"})]:
        response = client.post(f"{url}/{path}", **body, headers=WEBM if path == "listen" else {})
        assert response.status_code == 429
        assert "still type" in response.json()["error"]
    task = client.post(f"{url}/simulate", json={"reply": "Nahi"}).json()
    assert task["calls"][0]["verdict"]["outcome"] == "declined"
    assert task["calls"][0]["reply_en"] is None
    assert sent == []


def test_everyone_together_has_a_limit_too(client, live, settings):
    live(heard="Haan")
    # One recording is counted as 25 paise.
    settings.voice_rupees_per_day_for_everyone = 1
    codes = [
        client.post(
            "/api/listen", content=b"x", headers=WEBM | {"X-Visitor": f"203.0.113.{i}"}
        ).status_code
        for i in range(6)
    ]
    assert codes == [200] * 4 + [429] * 2


def test_a_typed_reply_is_shown_in_english(client, live):
    live(english="No, not tomorrow.")
    reply = explained(client, "Kal nahi")
    assert (reply["reply_en"], reply["translated"]) == ("No, not tomorrow.", True)


@pytest.mark.parametrize(
    ("said", "meaning"),
    [
        ("हो, बघते।", "Yes, I'll see."),
        ("Haan, dekhti hoon", "Yes, I'll see."),
        ("हाँ देखती हूँ", "Yes, I'll see."),
        ("हो हो", "Yes, yes."),
        ("சரி, பார்க்கலாம்", "OK, let's see."),
    ],
)
def test_a_vague_reply_gets_our_own_meaning(client, live, said, meaning):
    """Mayura read "हो, बघते" as "Yes, I will"."""
    sent = live(english="Yes, I will.")
    reply = explained(client, said)
    assert (reply["reply_en"], reply["translated"], sent) == (meaning, False, [])


def test_every_vague_answer_to_try_has_our_own_meaning():
    words = Path(__file__).parents[2].joinpath("web/lib/words.ts").read_text()
    samples = re.findall(r'^  \w+: \["(.+?)", "(.+?)", "', words, re.MULTILINE)
    assert len(samples) == 10
    for vague, twice in samples:
        assert "see" in our_meaning(vague)
        assert our_meaning(twice) in ("Yes, yes.", "OK, OK.")


def test_an_offer_of_another_time_keeps_its_times_in_order():
    assert our_meaning("6 nahi, 7 vajta yete") == "Not at 6. I'll come at 7."
    assert our_meaning("6:30 nahi, 7:30 baje aaungi") == "Not at 6:30. I'll come at 7:30."
    assert our_meaning("6 nahi, 7 vajta yete, pan paise vadhva") is None
    # Mayura read this one as "It's 7 PM".
    assert our_meaning("7 नाही 8 वाजता येते।") == "Not at 7. I'll come at 8."
    assert our_meaning("६ बजे नहीं, ८ बजे आ जाऊंगी") == "Not at 6. I'll come at 8."
    assert our_meaning("7 नाही 8 वाजता येते।", "hi") == "7 बजे नहीं, 8 बजे आना हो जाएगा।"


@pytest.mark.parametrize(
    ("reply", "meaning"),
    [
        ("ho 6 vage jamel", "Yes, 6 works for me."),
        ("Ho 6 vajta jamel mala", "Yes, 6 works for me."),
        ("हो, ६ वाजता जमेल", "Yes, 6 works for me."),
        ("Mala 6:30 vajta jamel.", "Yes, 6:30 works for me."),
        # Really happened, on a phone. Mayura made it "Sure, I'll go at 6".
        ("हो, मला 6 वाजता चालेल।", "Yes, 6 works for me."),
        ("Ho madam, mala 6 vajta chalel", "Yes, 6 works for me."),
        ("होय, मला 6 वाजता चालेल", "Yes, 6 works for me."),
        ("हो दीदी, 6 वाजता चालेल", "Yes, 6 works for me."),
        ("Hoy tai, 6 vajta yete", "Yes, I'll come at 6."),
        ("हो मॅडम, ६ वाजता येते।", "Yes, I'll come at 6."),
        ("Ho, 6 vajta chalel ka?", None),
        ("6 vajta nahi chalel", None),
        ("नाही, 6 वाजता चालेल", None),
        ("Ho, 6 vajta chalel, pan paise vadhva", None),
        ("Ho, 6 vajta nakki yete", "Yes, I'll come at 6."),
        ("Ho, 6 vajta jamla tar yete", "Yes, I'll come at 6 if I can manage."),
        ("Ho, 6 vajta jamel ka?", None),
        ("6 vajta nahi jamel", None),
    ],
)
def test_a_marathi_yes_keeps_its_time_and_its_if(reply, meaning):
    """Mayura made "Got on at 6 AM" out of "ho 6 vaje jamel"."""
    assert our_meaning(reply) == meaning


def test_an_answer_with_more_in_it_is_translated():
    assert our_meaning("Haan, 6 baje aaungi") is None
    assert our_meaning("Haan, dekhti hoon, 6 baje aaungi") is None


def test_a_translated_reply_also_comes_in_hindi(client, live):
    sent = live(english="नहीं, कल नहीं।")
    reply = explained(client, "Udya nahi")
    assert (reply["reply_hi"], reply["translated_hi"]) == ("नहीं, कल नहीं।", True)
    assert sorted(each["target_language_code"] for each in sent) == ["en-IN", "hi-IN"]


def test_a_hindi_reply_is_not_called_a_translation(client, live):
    live(english="नहीं")
    reply = explained(client, "नहीं")
    assert (reply["reply_hi"], reply["translated_hi"]) == ("नहीं", False)


@pytest.mark.parametrize(
    ("said", "shown"),
    [
        ("कल गाँव जाना है", "कल गाँव जाना है"),
        # In English letters, the Hindi ones help.
        ("Kal gaon jaana hai", "कल village जाना है"),
    ],
)
def test_a_reply_in_hindi_letters_is_not_reworded(client, live, said, shown):
    """Mayura made "village" out of "गाँव"."""
    live(english="कल village जाना है", written_in="hi-IN")
    reply = explained(client, said)
    assert (reply["reply_hi"], reply["translated_hi"]) == (shown, shown != said)


@pytest.mark.parametrize(
    ("said", "meaning"),
    [
        ("हो, बघते।", "हां, देखना पड़ेगा।"),
        ("சரி, பார்க்கலாம்", "ठीक है, देखते हैं।"),
        ("हो हो", "हां, हां।"),
        ("6 nahi, 7 vajta yete", "6 बजे नहीं, 7 बजे आना हो जाएगा।"),
        ("हो, मला 6 वाजता चालेल।", "हां, 6 बजे चलेगा।"),
    ],
)
def test_our_own_hindi_meaning_needs_no_translation(client, live, said, meaning):
    sent = live(english="हां, आऊंगी।")
    reply = explained(client, said)
    assert (reply["reply_hi"], reply["translated_hi"], sent) == (meaning, False, [])


def test_english_is_not_translated_into_english(client, live):
    live(english="no")
    reply = explained(client, "No")
    assert (reply["reply_en"], reply["translated"]) == (None, False)


def test_our_own_meaning_is_not_called_a_translation(client, live):
    sent = live(english="Something else")
    reply = client.post(f"{call(client)}/simulate", json={}).json()["calls"][0]
    assert reply["reply_en"].startswith("No, I have to go")
    assert reply["reply_hi"].startswith("नहीं, मुझे गांव")
    assert (reply["translated"], sent) == (False, [])


def test_the_verdict_comes_before_the_translation(client, live):
    sent = live(english="No, not tomorrow.")
    url = call(client)
    judged = client.post(f"{url}/simulate", json={"reply": "Udya nahi"}).json()
    kept = judged["calls"][0]
    assert (kept["verdict"]["outcome"], kept["meaning_due"], sent) == ("declined", True, [])
    explained = client.post(f"{url}/meaning").json()
    assert explained["calls"][0]["reply_en"] == "No, not tomorrow."
    assert len(sent) == 2
    # Nothing else is different, so the buttons they are looking at still work.
    same = {"reply_en", "translated", "reply_hi", "translated_hi", "meaning_due"}
    assert {k for k in kept if kept[k] != explained["calls"][0][k]} == same
    assert explained | {"calls": []} == judged | {"calls": []}


def test_a_translation_is_paid_for_once(client, live):
    sent = live(english="No, not tomorrow.")
    url = call(client)
    # Nothing to translate yet.
    client.post(f"{url}/meaning")
    assert sent == []
    client.post(f"{url}/simulate", json={"reply": "Udya nahi"})
    first, again = (client.post(f"{url}/meaning").json() for _ in range(2))
    assert first == again
    assert (first["calls"][0]["meaning_due"], len(sent)) == (False, 2)


def test_a_translation_still_comes_after_the_next_step(client, live):
    live(english="No, not tomorrow.")
    url = call(client)
    task = client.post(f"{url}/simulate", json={"reply": "Udya nahi"}).json()
    body = {"action": "call_backup", "version": task["version"]}
    client.post(f"/api/tasks/{task['id']}/actions", json=body)
    now = client.post(f"{url}/meaning").json()
    assert (now["status"], now["calls"][0]["reply_en"]) == ("calling", "No, not tomorrow.")


def test_a_translation_that_fails_is_just_not_there(client, fake_sarvam):
    sarvam, _ = fake_sarvam(answer=NO, chat=SIX)

    async def strange(text):
        raise AttributeError("something new")

    sarvam.in_english = strange
    app.dependency_overrides[get_sarvam] = lambda: sarvam
    url = call(client)
    client.post(f"{url}/simulate", json={"reply": "Nahi"})
    response = client.post(f"{url}/meaning")
    assert response.status_code == 200
    kept = response.json()["calls"][0]
    assert (kept["verdict"]["outcome"], kept["reply_en"]) == ("declined", None)


def test_nobody_waits_long_for_a_translation(client, monkeypatch, fake_sarvam):
    import asyncio

    from app import tasks_api

    monkeypatch.setattr(tasks_api, "TRANSLATE_SECONDS", 0.05)
    sarvam, _ = fake_sarvam(answer=NO, chat=SIX)

    async def slow(text):
        await asyncio.sleep(5)

    sarvam.in_english = slow
    app.dependency_overrides[get_sarvam] = lambda: sarvam
    url = call(client)
    client.post(f"{url}/simulate", json={"reply": "Nahi"})
    started = datetime.now()
    assert client.post(f"{url}/meaning").json()["calls"][0]["reply_en"] is None
    assert datetime.now() - started < timedelta(seconds=2)


@pytest.mark.parametrize(
    ("reply", "meaning"),
    [
        ("हाँ भाभी, ये है ये भाभी, मुझे 7 बजे चलेगा।", "7 works for me."),
        ("Haan, mujhe 7:30 baje chalega", "7:30 works for me."),
        ("जी मैडम, मुझे 6 बजे चलेगा।", "6 works for me."),
        ("Ji sir, 6 baje chalega", "6 works for me."),
        ("7 baje chalega?", None),
        ("7 baje nahi chalega", None),
        ("nahi, 7 baje chalega", None),
        ("7 baje chalega agar gaadi mili", None),
    ],
)
def test_a_time_that_works_is_not_read_as_leaving(reply, meaning):
    assert our_meaning(reply) == meaning


def test_the_second_call_is_shorter_but_still_says_it_is_an_ai(client, fake_sarvam):
    unsure = {"confirmed": 0.1, "declined": 0.1, "unclear": 0.8}
    sarvam, _ = fake_sarvam(answer=unsure, chat=SIX)
    app.dependency_overrides[get_sarvam] = lambda: sarvam
    url = call(client)
    task = client.post(f"{url}/simulate", json={"reply": "हो, बघते"}).json()
    first = task["calls"][0]["question"]
    step = {"action": "call_again", "version": task["version"]}
    again = client.post(f"/api/tasks/{task['id']}/actions", json=step).json()["calls"][-1]
    assert first.startswith("नमस्कार Sunita")
    assert not again["question"].startswith("नमस्कार")
    assert len(again["question"]) < len(first)
    assert "AI" in again["question"] and "AI" in again["question_en"]


@pytest.mark.parametrize(
    ("heard", "text"),
    [
        # Really happened: "reads" instead of "o'clock".
        ("7 नाही 8 वाचता येते।", "7 नाही 8 वाजता येते।"),
        ("आठ वाचता येते", "आठ वाजता येते"),
        ("मला पुस्तक वाचता येते", "मला पुस्तक वाचता येते"),
    ],
)
def test_after_a_number_it_is_the_time(client, live, heard, text):
    live(heard=heard)
    response = client.post(f"{call(client)}/listen", content=b"sound", headers=WEBM)
    assert response.json() == {"text": text}


def test_we_ask_the_user_about_a_time_that_is_offered_with_a_no(client, fake_sarvam):
    """Asked for 6 she says 7, and in the next call 8. That was shown as "Sunita can't come"."""

    def she_says(task, reply, hour, words, other_time):
        no = {"confirmed": 0.17, "declined": 0.80, "unclear": 0.03}
        chat = json.dumps(NOT_SAID | {"hour": hour, "time_words": words})
        sarvam, _ = fake_sarvam(answer=no, chat=chat, other_time=other_time)
        app.dependency_overrides[get_sarvam] = lambda: sarvam
        url = f"/api/tasks/{task['id']}/calls/{task['calls'][-1]['id']}/simulate"
        return client.post(url, json={"reply": reply}).json()

    def press(task):
        step = {"action": task["options"][0]["action"], "version": task["version"]}
        return client.post(f"/api/tasks/{task['id']}/actions", json=step).json()

    task = press(client.post("/api/tasks", json=PLAN).json())
    task = she_says(task, "6 nahi, 7 vajta chalel?", 7, "7 vajta", 0.9)
    assert task["options"][0]["label"].startswith("Call Sunita again")
    task = she_says(press(task), "7 नाही 8 वाजता येते।", 8, "8 वाजता", 0.1)
    assert task["headline"] == "Sunita can come at 8 PM."
    assert [option["label"] for option in task["options"]][:2] == ["OK, at 8 PM", "Call Rekha"]
    # Nobody is booked before the user says so.
    assert (task["status"], task["can_say_yes"]) == ("needs_decision", True)
    task = press(task)
    assert (task["status"], task["arrive_at"]) == ("confirmed", "20:00:00")
