"""The demo home. Every name here is made up."""

from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel


class Language(StrEnum):
    """What we can call people in. Every one has its lines, its voices and its answers."""

    HINDI = "Hindi"
    MARATHI = "Marathi"
    KANNADA = "Kannada"
    TAMIL = "Tamil"
    TELUGU = "Telugu"
    BENGALI = "Bengali"
    GUJARATI = "Gujarati"
    MALAYALAM = "Malayalam"
    PUNJABI = "Punjabi"
    ODIA = "Odia"


# What the user can speak. The results are told in this language.
ENGLISH = "English"
LISTENERS = [*Language, ENGLISH]


class Helper(BaseModel):
    id: str
    household_id: str
    name: str
    role: str
    language: Language
    # 1 is called first. 2 is the backup, and so on.
    backup_order: int
    # No one is ever called without this.
    agreed_to_calls: bool = False
    # A real person, whose phone really rings.
    real: bool = False


@dataclass(frozen=True)
class Home:
    id: str
    # Who we say we are calling for.
    owner: str
    helpers: list[Helper]


# Some languages say "I will come" differently for a man.
MEN = {"h4"}
DEMO_HOUSEHOLD = "demo"
DEMO_OWNER = "Asha"
DEMO_HELPERS = [
    Helper(id=id, household_id=DEMO_HOUSEHOLD, agreed_to_calls=True, **details)
    for id, details in {
        "h1": {"name": "Sunita", "role": "cook", "language": "Marathi", "backup_order": 1},
        "h2": {"name": "Rekha", "role": "cook", "language": "Hindi", "backup_order": 2},
        "h3": {"name": "Lakshmi", "role": "maid", "language": "Kannada", "backup_order": 1},
        "h4": {"name": "Ramesh", "role": "driver", "language": "Hindi", "backup_order": 1},
    }.items()
]
DEMO_HOME = Home(id=DEMO_HOUSEHOLD, owner=DEMO_OWNER, helpers=DEMO_HELPERS)


# The names in Devanagari, because requests come in both scripts.
IN_DEVANAGARI = {"h1": "सुनीता", "h2": "रेखा", "h3": "लक्ष्मी", "h4": "रमेश"}


def is_named(helper: Helper, text: str) -> bool:
    return helper.name.lower() in text.lower() or IN_DEVANAGARI.get(helper.id, helper.name) in text


def find_helper(helpers: list[Helper], name: str | None, role: str | None) -> Helper | None:
    """Match by name first. Without a name, take the first helper with that role."""
    if name:
        wanted = name.strip().lower()
        return next((h for h in helpers if h.name.lower() == wanted), None)
    same_role = [h for h in helpers if h.role == role]
    return min(same_role, key=lambda h: h.backup_order, default=None)
