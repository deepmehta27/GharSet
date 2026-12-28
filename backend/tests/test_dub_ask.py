"""The dubbing job costs real money, so its price, its limit and "never twice" are tested."""

import base64
import io
import wave
from types import SimpleNamespace as Some

import httpx
import pytest

from scripts import dub_ask
from scripts.dub_ask import price_of, run, seconds_of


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

    def get_live_status(self, job_id):
        assert job_id == "j1"
        status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
        return Some(data=Some(status=status, progress=50, error_message=None))

    def get_export_status(self, job_id, limit):
        files = [
            Some(
                target_language=code,
                export_type=kind,
                status="completed",
                download_url=f"https://storage/{code}/{kind}",
            )
            for code in ("mr-IN", "kn-IN")
            for kind in ("audio", "srt")
            if (code, kind) not in self.missing
        ]
        return Some(data=Some(exports=files))


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(dub_ask.time, "sleep", lambda _: None)

    def download(url, **_):
        return httpx.Response(200, content=url.encode(), request=httpx.Request("GET", url))

    monkeypatch.setattr(dub_ask.httpx, "get", download)


def yes(_):
    return "yes"


def never(_):
    raise AssertionError("It asked, although there is nothing to decide")


def test_the_price_is_the_one_on_the_bill():
    assert seconds_of(recording(14.2)) == 15
    assert price_of(15) == 20


def test_after_a_yes_we_get_both_languages(tmp_path):
    studio = FakeStudio()
    run(studio, tmp_path, yes)
    assert studio.did == ["speak", "create", "upload", "start"]
    assert studio.asked_for["target_language_codes"] == ["mr-IN", "kn-IN"]
    assert studio.asked_for["editor_flow"] is False  # Twice the price
    assert (tmp_path / "marathi.wav").read_text() == "https://storage/mr-IN/audio"
    assert (tmp_path / "kannada.srt").read_text() == "https://storage/kn-IN/srt"


@pytest.mark.parametrize("answer", ["", "no", "y"])
def test_without_a_yes_nothing_is_paid(tmp_path, answer):
    studio = FakeStudio()
    run(studio, tmp_path, lambda _: answer)
    assert studio.did == ["speak"]


def test_a_long_text_is_refused_without_asking(tmp_path, capsys):
    studio = FakeStudio(seconds=16.1)
    run(studio, tmp_path, never)
    assert studio.did == ["speak"]
    assert "₹22.67" in capsys.readouterr().out


def test_a_job_that_was_started_is_never_paid_twice(tmp_path):
    studio = FakeStudio()
    studio.breaks = True
    with pytest.raises(httpx.ReadTimeout):
        run(studio, tmp_path, yes)
    studio.breaks, studio.did = False, []
    run(studio, tmp_path, never)
    assert studio.did == []
    assert (tmp_path / "marathi.wav").exists()


def test_a_job_that_never_started_is_started(tmp_path):
    (tmp_path / "job.txt").write_text("j1")
    studio = FakeStudio(statuses=("not_started", "completed"))
    run(studio, tmp_path, never)
    assert studio.did == ["start"]


def test_one_language_can_fail(tmp_path, capsys):
    studio = FakeStudio(statuses=("partial_failure",))
    studio.missing = {("kn-IN", "audio"), ("kn-IN", "srt")}
    run(studio, tmp_path, yes)
    assert "No audio in kannada." in capsys.readouterr().out
    assert (tmp_path / "marathi.wav").exists()


def test_a_failed_job_says_so(tmp_path, capsys):
    run(FakeStudio(statuses=("failed",)), tmp_path, yes)
    assert "delete" in capsys.readouterr().out
