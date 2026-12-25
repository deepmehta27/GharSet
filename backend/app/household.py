"""The demo home. Every name here is made up."""

from pydantic import BaseModel


class Helper(BaseModel):
    id: str
    household_id: str
    name: str
    role: str
    language: str
    # 1 is called first. 2 is the backup, and so on.
    backup_order: int


DEMO_HELPERS = [
    Helper(
        id="h1", household_id="demo", name="Sunita", role="cook", language="Marathi", backup_order=1
    ),
    Helper(
        id="h2", household_id="demo", name="Rekha", role="cook", language="Hindi", backup_order=2
    ),
    Helper(
        id="h3",
        household_id="demo",
        name="Lakshmi",
        role="maid",
        language="Kannada",
        backup_order=1,
    ),
    Helper(
        id="h4", household_id="demo", name="Ramesh", role="driver", language="Hindi", backup_order=1
    ),
]


def find_helper(helpers: list[Helper], name: str | None, role: str | None) -> Helper | None:
    """Match by name first. Without a name, take the first helper with that role."""
    if name:
        wanted = name.strip().lower()
        return next((h for h in helpers if h.name.lower() == wanted), None)
    same_role = [h for h in helpers if h.role == role]
    return min(same_role, key=lambda h: h.backup_order, default=None)
