"""What the caller says, in the helper's language. It always says it is an AI and who it is
calling for, and it asks for the time back so that a plain "haan" is rarely all we get."""

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class Phrases:
    ask: str
    near_days: tuple[str, str, str]
    weekdays: tuple[str, str, str, str, str, str, str]
    # Morning, afternoon, evening, night.
    periods: tuple[str, str, str, str]


PHRASES = {
    "Hindi": Phrases(
        ask=(
            "नमस्ते {name} जी। मैं GharSet हूं, {owner} जी की AI असिस्टेंट। "
            "क्या {day} {period} {time} बजे आपका आना हो पाएगा? जवाब में समय भी बता दीजिए।"
        ),
        near_days=("आज", "कल", "परसों"),
        weekdays=("सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"),
        periods=("सुबह", "दोपहर", "शाम", "रात"),
    ),
    "Marathi": Phrases(
        ask=(
            "नमस्कार {name}. मी GharSet, {owner} यांची AI असिस्टंट बोलतेय. "
            "तुम्हाला {day} {period} {time} वाजता यायला जमेल का? उत्तरात वेळही सांगा."
        ),
        near_days=("आज", "उद्या", "परवा"),
        weekdays=("सोमवारी", "मंगळवारी", "बुधवारी", "गुरुवारी", "शुक्रवारी", "शनिवारी", "रविवारी"),
        periods=("सकाळी", "दुपारी", "संध्याकाळी", "रात्री"),
    ),
    "Kannada": Phrases(
        ask=(
            "ನಮಸ್ಕಾರ {name}. ನಾನು GharSet, {owner} ಅವರ AI ಅಸಿಸ್ಟೆಂಟ್. "
            "ನಿಮಗೆ {day} {period} {time} ಗಂಟೆಗೆ ಬರೋಕೆ ಆಗುತ್ತಾ? ಉತ್ತರದಲ್ಲಿ ಸಮಯವನ್ನೂ ಹೇಳಿ."
        ),
        near_days=("ಇವತ್ತು", "ನಾಳೆ", "ನಾಡಿದ್ದು"),
        weekdays=("ಸೋಮವಾರ", "ಮಂಗಳವಾರ", "ಬುಧವಾರ", "ಗುರುವಾರ", "ಶುಕ್ರವಾರ", "ಶನಿವಾರ", "ಭಾನುವಾರ"),
        periods=("ಬೆಳಿಗ್ಗೆ", "ಮಧ್ಯಾಹ್ನ", "ಸಂಜೆ", "ರಾತ್ರಿ"),
    ),
    "English": Phrases(
        ask=(
            "Hello {name}. I'm GharSet, {owner}'s AI assistant. "
            "Can you come {day} at {time} {period}? Please say the time in your answer."
        ),
        near_days=("today", "tomorrow", "the day after tomorrow"),
        weekdays=(
            "on Monday",
            "on Tuesday",
            "on Wednesday",
            "on Thursday",
            "on Friday",
            "on Saturday",
            "on Sunday",
        ),
        periods=("in the morning", "in the afternoon", "in the evening", "at night"),
    ),
}


def say_clock(when: datetime) -> str:
    """18:30 becomes "6:30". Each language adds its own word around it."""
    hour = when.hour % 12 or 12
    return f"{hour}:{when.minute:02}" if when.minute else str(hour)


def opening_line(language: str, name: str, owner: str, when: datetime, today: date) -> str:
    words = PHRASES[language]
    days_ahead = (when.date() - today).days
    day = words.near_days[days_ahead] if days_ahead < 3 else words.weekdays[when.weekday()]
    if 4 <= when.hour < 12:
        period = 0
    elif 12 <= when.hour < 16:
        period = 1
    else:
        period = 2 if 16 <= when.hour < 20 else 3
    return words.ask.format(
        name=name, owner=owner, day=day, period=words.periods[period], time=say_clock(when)
    )
