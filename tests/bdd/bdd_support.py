"""What the Gherkin steps share: the fixtures folder, and a step's outcome.

It is a module of its own, not ``conftest``, so a test module can import it
whatever other ``conftest`` modules the suite has loaded.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


@dataclass
class Outcome:
    """What a step's call returned, or the error it raised."""

    value: Any = None
    error: Exception | None = None


def attempt(call: Callable[[], Any]) -> Outcome:
    """Run ``call``, and keep a ``ValueError`` as the outcome instead of raising it."""
    try:
        return Outcome(value=call())
    except ValueError as error:
        return Outcome(error=error)
