import asyncio
from itertools import combinations

import pytest
from fastapi.testclient import TestClient

from app import main, photo
from app.config import get_settings
from app.main import app
from app.photo import ONE_READER, TOO_LONG, VERY_DIFFERENT, compare, read_list, tidy
from app.phrases import PHRASES
from app.sarvam import Sarvam, SarvamError, get_sarvam
from app.task import TaskError

JPEG = b"\xff\xd8\xff a photo"
HEADERS = {"Content-Type": "image/jpeg"}
LIST = "Kal\nSunita 6 baje, dinner\nLakshmi 4 baje, safai"


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr("app.sarvam.ASK_AGAIN_SECONDS", 0)


@pytest.fixture
def client(settings, monkeypatch):
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    app.dependency_overrides = {get_settings: lambda: settings, get_sarvam: lambda: Sarvam(None)}
    with TestClient(app) as client:
        yield client
    app.dependency_overrides = {}


async def test_two_readers_that_agree(fake_sarvam):
    steps = ("pending", "running", "completed")
    sarvam, client = fake_sarvam(page=[("paragraph", LIST)], page_steps=steps, copy=LIST)
    read = await read_list(sarvam, JPEG)
    assert (read.text, read.doubts) == (LIST, [])
    [sent] = client.page_requests
    assert (sent["content_type"], sent["auto_orient"]) == ("handwritten", True)
    assert sent["idempotency_key"]
    assert [request["model"] for request in client.chat_requests] == ["gemma4"]
    # One page, and 1000 tokens in and 100 out.
    assert sarvam.rupees == pytest.approx(0.5 + 0.035 + 0.009)


async def test_another_number_is_asked_about(fake_sarvam):
    """Gemma really read this 4 as a 5."""
    copy = LIST.replace("4", "५")
    sarvam, _ = fake_sarvam(page=[("paragraph", LIST)], copy=copy)
    read = await read_list(sarvam, JPEG)
    assert read.text == LIST
    assert read.doubts == ["“Lakshmi 4 baje, safai”: is that 4 or 5?"]


@pytest.mark.parametrize(
    ("page", "copy"),
    [
        ("Ramesh 7:30", "Ramesh 7.30"),
        ("रमेश ७:३० बजे", "रमेश 7:30 बजे"),
        ("Sunita 06:00", "sunita - 6"),
        ("SUNITA 6 P.M.", "sunita 6 pm"),
        ("Kal Sunita\n6 baje", "Kal\nSunita\n6 baje"),
        ("Sunita 6baje, station drop", "Sunita 6 baje stationdrop"),
        ("1. Sunita 6 baje\n2) Ramesh 7 baje", "Sunita 6 baje\nRamesh 7 baje"),
        # Another way to write the same letters, with and without the dot or an invisible joiner.
        ("साढ़े 6 बजे", "साढे 6 बजे"),
        ("तिसऱ्या दिवशी", "तिसर्या दिवशी"),
        ("रात्रि 9", "रात्\u200dरि 9"),
        ("Sunita 6 baje", "Sunitha 6 baje"),
    ],
)
def test_another_way_to_write_it_is_no_question(page, copy):
    assert compare(tidy(page), tidy(copy)) == []


@pytest.mark.parametrize(
    ("page", "copy", "doubts"),
    [
        ("Ramesh 7:30", "Ramesh 7:50", ["“Ramesh 7:30”: is that 7:30 or 7:50?"]),
        ("Ramesh 7:30", "Ramesh 7", ["“Ramesh 7:30”: is that 7:30 or 7?"]),
        (
            "Sunita 6 baje 4 log",
            "Sunita 8 baje 9 log",
            [
                "“Sunita 6 baje 4 log”: is that 6 or 8?",
                "“Sunita 6 baje 4 log”: is that 4 or 9?",
            ],
        ),
        ("Sunita 6 baje", "Sunita baje", ["“Sunita 6 baje”: does it say “6”?"]),
        ("Kal Sunita\n6 baje", "Kal\nSunita\n8 baje", ["“6 baje”: is that 6 or 8?"]),
        (
            "Call 9999900000",
            "Call 9999900001",
            ["“Call 9999900000”: is that 9999900000 or 9999900001?"],
        ),
        # Half an hour, also if only the second reader saw it.
        ("सुनीता साढ़े 6 बजे", "सुनीता 6 बजे", ["“सुनीता साढ़े 6 बजे”: does it say “साढ़े”?"]),
        (
            "Sunita 6 baje",
            "Sunita saadhe 6 baje",
            ["“Sunita saadhe 6 baje”: does it say “saadhe”?"],
        ),
        ("Sunita 6½ baje", "Sunita 6 baje", ["“Sunita 6½ baje”: does it say “½”?"]),
        # This is no numbering, and no other space.
        ("6. Sunita", "8. Sunita", ["“6. Sunita”: is that 6 or 8?"]),
        (
            "Sunita 1 1",
            "Sunita 11",
            ["“Sunita 1 1”: does it say “1 1”?", "“Sunita 11”: does it say “11”?"],
        ),
        (
            "Sunita saathbaje",
            "Sunita aathbaje",
            ["“Sunita saathbaje”: is that saathbaje or aathbaje?"],
        ),
        ("साडेसहा वाजता", "साडेसात वाजता", ["“साडेसहा वाजता”: is that साडेसहा or साडेसात?"]),
        # Another day, another part of the day, and a time in words.
        (
            "Sunita kal 6 baje",
            "Sunita parso 6 baje",
            ["“Sunita kal 6 baje”: is that kal or parso?"],
        ),
        ("காலை 6 மணி", "மாலை 6 மணி", ["“காலை 6 மணி”: is that காலை or மாலை?"]),
        ("Sunita saat baje", "Sunita aath baje", ["“Sunita saat baje”: is that saat or aath?"]),
        ("Kal Sunita 6\nRamesh 7", "Kal Sunita 6", ["“Ramesh 7”: does it say “Ramesh 7”?"]),
        ("Kal 4 aur 4", "Kal aur", ["“Kal 4 aur 4”: does it say “4”?"]),
        ("Sunita 6 baje", "A cat on a red sofa", [VERY_DIFFERENT]),
        # Five questions are too many.
        ("kal 1 a 2 b 3 c 4 d 5 baje", "kal 6 a 7 b 8 c 9 d 0 baje", [VERY_DIFFERENT]),
    ],
)
def test_what_the_user_is_asked_to_check(page, copy, doubts):
    assert compare(tidy(page), tidy(copy)) == doubts


@pytest.mark.parametrize("language", PHRASES)
def test_two_days_or_parts_of_the_day_are_never_the_same(language):
    words = PHRASES[language]
    for group in (words.near_days, words.weekdays, words.periods):
        for one, other in combinations(sorted(set(group)), 2):
            assert compare([f"Sunita {one} 6"], [f"Sunita {other} 6"]), (one, other)


@pytest.mark.parametrize(
    "broken",
    [
        {"page": [("paragraph", "half a page")], "page_steps": ("failed",), "copy": LIST},
        {"page": [("paragraph", "half a page")], "page_steps": ("rejected",), "copy": LIST},
        {"page": [], "copy": LIST},
        {"page": [("paragraph", LIST)], "copy": "-"},
    ],
)
async def test_one_reader_is_enough_but_we_say_so(fake_sarvam, broken):
    sarvam, _ = fake_sarvam(**broken)
    read = await read_list(sarvam, JPEG)
    assert (read.text, read.doubts) == (LIST, [ONE_READER])


async def test_a_slow_reader_does_not_hold_up_the_other(fake_sarvam, monkeypatch):
    monkeypatch.setattr(photo, "READ_SECONDS", 0.02)
    sarvam, _ = fake_sarvam(copy=LIST)

    async def slow(_):
        await asyncio.sleep(5)

    monkeypatch.setattr(sarvam, "read_page", slow)
    assert (await read_list(sarvam, JPEG)).doubts == [ONE_READER]
    monkeypatch.setattr(sarvam, "copy_photo", slow)
    with pytest.raises(SarvamError, match="too long"):
        await read_list(sarvam, JPEG)


async def test_an_unexpected_answer_does_not_stop_the_other_reader(
    fake_sarvam, monkeypatch, caplog
):
    sarvam, _ = fake_sarvam(page=[("paragraph", LIST)], copy=LIST)

    async def broken(_):
        raise IndexError("their list")

    monkeypatch.setattr(sarvam, "copy_photo", broken)
    read = await read_list(sarvam, JPEG)
    assert (read.text, read.doubts) == (LIST, [ONE_READER])
    # We see that it happened, but nothing of what was on the photo.
    assert "IndexError" in caplog.text
    assert "their list" not in caplog.text
    monkeypatch.setattr(sarvam, "read_page", broken)
    with pytest.raises(SarvamError, match="could not read"):
        await read_list(sarvam, JPEG)


async def test_a_photo_without_writing(fake_sarvam):
    """Document AI describes a picture in its own words. Those are not on the paper."""
    cat = [("image", "A cat on a sofa at 6"), ("photograph", "A sofa")]
    sarvam, _ = fake_sarvam(page=cat, copy="-")
    with pytest.raises(TaskError, match="can't find any writing"):
        await read_list(sarvam, JPEG)


def test_a_table_becomes_lines():
    table = "<table><tr><td>Sunita</td><td>6 baje</td></tr><tr><td>Mai &amp; Co</td></tr></table>"
    assert tidy(f"# Kal\n---\n\n{table}") == ["# Kal", "Sunita 6 baje", "Mai & Co"]


async def test_a_long_list_is_cut_between_two_lines(fake_sarvam):
    long = "\n".join(["Sunita 6 baje aaye aur khana banaye"] * 20)
    sarvam, _ = fake_sarvam(page=[("paragraph", long)], copy=long)
    read = await read_list(sarvam, JPEG)
    assert read.doubts == [TOO_LONG]
    assert 350 < len(read.text) <= 400
    assert set(read.text.splitlines()) == {"Sunita 6 baje aaye aur khana banaye"}

    one_line = "Sunita 6 baje " * 40
    sarvam, _ = fake_sarvam(page=[("paragraph", one_line)], copy=one_line)
    assert len((await read_list(sarvam, JPEG)).text) == 400


def test_a_photo_that_is_sent_in(client, fake_sarvam):
    sarvam, _ = fake_sarvam(page=[("paragraph", LIST)], copy=LIST)
    app.dependency_overrides[get_sarvam] = lambda: sarvam
    response = client.post("/api/photo", content=JPEG, headers=HEADERS)
    assert (response.status_code, response.json()) == (200, {"text": LIST, "doubts": []})


@pytest.mark.parametrize(
    ("content", "kind", "message"),
    [
        (JPEG + b"x" * 1_500_000, "image/jpeg", "too big"),
        (JPEG, "image/png", "can't open"),
        (b"<svg onload=...>", "image/jpeg", "can't open"),
        (b"", "image/jpeg", "can't open"),
    ],
)
def test_other_things_never_reach_sarvam(client, fake_sarvam, content, kind, message):
    sarvam, fake = fake_sarvam()
    app.dependency_overrides[get_sarvam] = lambda: sarvam
    response = client.post("/api/photo", content=content, headers={"Content-Type": kind})
    assert response.status_code == 409
    assert message in response.json()["error"]
    assert (fake.page_requests, fake.chat_requests) == ([], [])


def test_photos_have_their_own_limits(client, settings, fake_sarvam):
    settings.photos_per_day, settings.photos_per_day_for_everyone = 2, 3
    fakes = []

    def send(visitor):
        sarvam, fake = fake_sarvam(page=[("paragraph", LIST)], copy=LIST)
        fakes.append(fake)
        app.dependency_overrides[get_sarvam] = lambda: sarvam
        headers = HEADERS | {"X-Visitor": f"203.0.113.{visitor}"}
        return client.post("/api/photo", content=JPEG, headers=headers)

    assert [send(1).status_code for _ in range(3)] == [200, 200, 429]
    assert [send(2).status_code, send(3).status_code] == [200, 429]
    assert "still type" in send(3).json()["error"]
    assert sum(len(fake.page_requests) for fake in fakes) == 3


def test_without_a_key_we_say_so(client):
    response = client.post("/api/photo", content=JPEG, headers=HEADERS)
    assert response.status_code == 503
    assert "key" in response.json()["error"]
