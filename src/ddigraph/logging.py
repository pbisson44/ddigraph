"""Logging helpers."""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping, MutableMapping
from typing import Any

from .config import Settings

DEFAULT_FORMAT = "%(asctime)s %(levelname)s [%(name)s] %(message)s"

#: Attributes every ``LogRecord`` has, plus the two a formatter adds. Any
#: other attribute on a record came from the ``extra=`` of the logging call.
STANDARD_RECORD_ATTRIBUTES: frozenset[str] = frozenset(
    vars(logging.LogRecord("", logging.INFO, "", 0, "", None, None))
) | {"message", "asctime"}

#: Prefix given to an ``extra=`` key that would overwrite a standard record
#: attribute, which ``logging.Logger.makeRecord`` refuses with a ``KeyError``.
RESERVED_KEY_PREFIX = "extra_"


class ContextAdapter(logging.LoggerAdapter[logging.Logger]):
    """A logger adapter that keeps the ``extra=`` fields of each call.

    ``logging.LoggerAdapter.process`` replaces the ``extra`` of every call
    with the adapter's own, so the call's fields never reached a record.
    Python 3.13 added ``merge_extra`` for this, but 3.12 does not have it.
    Here the call's fields are merged over the adapter's, and the call wins.
    """

    def process(
        self, msg: Any, kwargs: MutableMapping[str, Any]
    ) -> tuple[Any, MutableMapping[str, Any]]:
        """Merge the call's ``extra`` over the adapter's.

        A key that names a standard record attribute, such as ``message``,
        gets :data:`RESERVED_KEY_PREFIX` in front of it, so the field is kept
        and the call does not raise.

        Args:
            msg: The log message, passed through unchanged.
            kwargs: The keyword arguments of the logging call.

        Returns:
            ``msg`` and ``kwargs`` with the merged ``extra``.
        """
        merged = {**(self.extra or {}), **(kwargs.get("extra") or {})}
        kwargs["extra"] = {
            (RESERVED_KEY_PREFIX + key if key in STANDARD_RECORD_ATTRIBUTES else key): value
            for key, value in merged.items()
        }
        return msg, kwargs


class ExtrasFormatter(logging.Formatter):
    """A formatter that prints a record's extra fields after its message.

    The fields follow the message as ``key=value`` pairs, sorted by key. A
    value with a space, a quote, an ``=`` or a character that does not print
    in it, or an empty one, is written as a JSON string, so each record
    stays on one line.
    """

    def formatMessage(self, record: logging.LogRecord) -> str:
        """Format the record as usual, then append its extra fields.

        Args:
            record: The record to format.

        Returns:
            The formatted line, before any traceback.
        """
        text = super().formatMessage(record)
        fields = vars(record)
        pairs = [
            f"{key}={_render(fields[key])}"
            for key in sorted(fields)
            if key not in STANDARD_RECORD_ATTRIBUTES
        ]
        return " ".join([text, *pairs])


def _render(value: object) -> str:
    """Return ``value`` as it appears after ``key=`` in a log line."""
    text = value if isinstance(value, str) else str(value)
    if text and all(char.isprintable() and char not in ' "=' for char in text):
        return text
    quoted = json.dumps(text, ensure_ascii=False)
    # JSON leaves some line separators and control characters as they are,
    # such as U+2028; escaping everything outside ASCII catches them.
    return quoted if quoted.isprintable() else json.dumps(text)


def configure_logging(settings: Settings | None = None) -> None:
    """Configure application logging.

    The root logger gets one stream handler with an :class:`ExtrasFormatter`,
    so the ``extra=`` fields of each call appear in the output. As with
    ``logging.basicConfig``, nothing changes when the root logger already
    has a handler.

    Args:
        settings: Optional runtime settings that provide the log level;
            defaults to ``Settings()`` when omitted.
    """
    effective_settings = settings or Settings()
    level = logging.getLevelName(effective_settings.log_level)
    handler = logging.StreamHandler()
    handler.setFormatter(ExtrasFormatter(DEFAULT_FORMAT))
    logging.basicConfig(level=level, handlers=[handler])
    logging.getLogger(__name__).debug(
        "Logging configured",
        extra={"level": level},
    )


def get_logger(name: str, extra: Mapping[str, object] | None = None) -> ContextAdapter:
    """Return a module-scoped logger with optional contextual fields.

    Args:
        name: Logger name, typically the module ``__name__``.
        extra: Optional contextual key/value pairs to attach to each emitted
            log record. The ``extra=`` of a single call is merged over them.

    Returns:
        A :class:`ContextAdapter` for the requested logger name.
    """
    base = logging.getLogger(name)
    return ContextAdapter(base, extra or {})


__all__ = [
    "DEFAULT_FORMAT",
    "ContextAdapter",
    "ExtrasFormatter",
    "configure_logging",
    "get_logger",
]
