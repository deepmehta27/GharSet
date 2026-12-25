"""Text that people type."""

from typing import Annotated

from pydantic import BeforeValidator


def _clean(value: object) -> object:
    """Drop what no one can see and Postgres can't store: null characters, and half an emoji that
    is left when a long text was cut in the middle of it."""
    if not isinstance(value, str):
        return value
    return value.replace("\0", "").encode("utf-8", "ignore").decode("utf-8")


Text = Annotated[str, BeforeValidator(_clean)]
