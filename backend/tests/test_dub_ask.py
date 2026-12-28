"""The dubbing job costs real money, so its price, its limit and "never twice" are tested."""

import base64
import io
import wave
from types import SimpleNamespace as Some

import httpx
import pytest
from sarvamai.types.dubbing_start_data import DubbingStartData

from scripts import dub_ask
from scripts.dub_ask import ASK, folder_of, price_of, run, seconds_of


def recording(seconds: float) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(8000)
        sound.writeframes(b"\0\0" * int(8000 * seconds))
    return out.getvalue()


class FakeStudio:
    def __init__(self, seconds: float = 14.2, statuses=("in_progress", "completed")):
        self.seconds, self.statuses = seconds, list(statuses)
        self.did: list[str] = []
        self.asked_for: dict = {}
        self.missing: set = set()
        self.breaks = False
        self.dubbing = self
        self.text_to_speech = Some(convert=self.convert)

    def convert(self, **_):
        self.did.append("speak")
        return Some(audios=[base64.b64encode(recording(self.seconds)).decode()])

    def create(self, **options):
        self.did.append("create")
        self.asked_for = options
        return Some(data=Some(job_id="j1", upload_url="https://storage/up"))

    def upload(self, url, path):
        self.did.append("upload")
        assert path.read_bytes()

    def start(self, job_id):
        self.did.append("start")
        if self.breaks:
            raise httpx.ReadTimeout("lost")
        # Exactly what the SDK does with the real answer.
        DubbingStartData.model_validate({"project_id": job_id, "task_submitted": True})

    def get(self, url, headers=None, **_):
        """What Sarvam sends to plain requests, with `project_id` like the real one."""
        if url.startswith("https://storage/"):
            assert headers is None  # The key is not for the storage.
            return self.reply(url, content=url.encode())
        assert headers == {"api-subscription-key": "fake-key"}
        if url == "https://api.sarvam.ai/dubbing/jobs/j1/live-status":
            status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
            return self.reply(url, json={"data": {"project_id": "j1", "status": status}})
        assert url == "https://api.sarvam.ai/dubbing/jobs/j1/export-status"
        files = [
            {"target_language": code, "export_type": kind, "status": "completed"}
            | {"download_url": f"https://storage/{code}/{kind}"}
            for code in ("mr-IN", "kn-IN")
            for kind in ("audio", "srt")
            if (code, kind) not in self.missing
        ]
        return self.reply(url, json={"data": {"exports": files}})

    def reply(self, url, **body):
        return httpx.Response(200, request=httpx.Request("GET", url), **body)


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(dub_ask.time, "sleep", lambda _: None)


@pytest.fixture
def dub(monkeypatch, tmp_path):
    def start(studio, answer):
        monkeypatch.setattr(dub_ask.httpx, "get", studio.get)
        run(studio, "fake-key", tmp_path, answer)

    return start


def yes(_):
    return "yes"


def never(_):
    raise AssertionError("It asked, although there is nothing to decide")


def test_a_changed_text_never_gets_the_old_recordings():
    assert folder_of(ASK) == folder_of(ASK)
    assert folder_of(ASK) != folder_of(ASK.replace("रिकॉर्ड", ""))
    assert folder_of(ASK).parent == dub_ask.OUT  # Ignored by git


def test_they_hear_what_they_agree_to():
    for word in ("AI", "रिकॉर्ड", "लिखी", "मना करना भी ठीक है"):
        assert word in ASK


def test_the_price_is_the_one_on_the_bill():
    assert seconds_of(recording(14.2)) == 15
    assert price_of(15) == 20


def test_after_a_yes_we_get_both_languages(dub, tmp_path):
    studio = FakeStudio()
    dub(studio, yes)
    assert studio.did == ["speak", "create", "upload", "start"]
    assert studio.asked_for["target_language_codes"] == ["mr-IN", "kn-IN"]
    assert studio.asked_for["editor_flow"] is False  # Twice the price
    assert (tmp_path / "marathi.wav").read_text() == "https://storage/mr-IN/audio"
    assert (tmp_path / "kannada.srt").read_text() == "https://storage/kn-IN/srt"


@pytest.mark.parametrize("answer", ["", "no", "y"])
def test_without_a_yes_nothing_is_paid(dub, tmp_path, answer):
    studio = FakeStudio()
    dub(studio, lambda _: answer)
    assert studio.did == ["speak"]


def test_a_long_text_is_refused_without_asking(dub, tmp_path, capsys):
    studio = FakeStudio(seconds=16.1)
    dub(studio, never)
    assert studio.did == ["speak"]
    assert "₹22.67" in capsys.readouterr().out


def test_a_job_that_was_started_is_never_paid_twice(dub, tmp_path):
    studio = FakeStudio()
    studio.breaks = True
    with pytest.raises(httpx.ReadTimeout):
        dub(studio, yes)
    studio.breaks, studio.did = False, []
    dub(studio, never)
    assert studio.did == []
    assert (tmp_path / "marathi.wav").exists()


def test_a_job_that_never_started_is_started(dub, tmp_path):
    (tmp_path / "job.txt").write_text("j1")
    studio = FakeStudio(statuses=("not_started", "completed"))
    dub(studio, never)
    assert studio.did == ["start"]


def test_one_language_can_fail(dub, tmp_path, capsys):
    studio = FakeStudio(statuses=("partial_failure",))
    studio.missing = {("kn-IN", "audio"), ("kn-IN", "srt")}
    dub(studio, yes)
    assert "No audio in kannada." in capsys.readouterr().out
    assert (tmp_path / "marathi.wav").exists()


def test_a_failed_job_says_so(dub, tmp_path, capsys):
    dub(FakeStudio(statuses=("failed",)), yes)
    assert "delete" in capsys.readouterr().out
