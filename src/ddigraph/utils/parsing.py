"""Shared XML parsing utilities: the hardened parser setup and small readers.

Every parse of a DDI file goes through :func:`secure_iterparse` or
:func:`secure_parse`, and the IR frontends (:mod:`ddigraph.ir`) read
elements with the helpers here.
"""

from __future__ import annotations

import re
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path
from typing import IO, Any, cast

from lxml import etree  # type: ignore[import-untyped,unused-ignore]

from ddigraph.logging import get_logger

logger = get_logger(__name__)

#: Parser options every parse of user input gets. Entities in element text
#: stay unexpanded, no DTD is read, and nothing is fetched over the network,
#: so a file cannot read local files (XXE) or call out to a server. libxml2
#: still expands an entity the file declares itself when it is used in an
#: attribute value, within its amplification limit.
_HARDENED_OPTIONS: dict[str, bool] = {
    "resolve_entities": False,
    "load_dtd": False,
    "no_network": True,
}

#: Where to point a user whose file hit one of libxml2's safety limits.
_HUGE_TREE_HINT = (
    "libxml2 stops at a text node over 10 MB, a tree deeper than 256 levels or a "
    "name over 50,000 characters, which guards against decompression-bomb style "
    "input. If you trust the file, set DDIGRAPH_XML_HUGE_TREE=true (the "
    "xml_huge_tree setting, or huge_tree=True for the Python functions that take "
    "it) and run again."
)

#: The same, once ``huge_tree`` is on: there is nothing more to lift.
_HARD_LIMIT_HINT = (
    "The xml_huge_tree setting is already on, and libxml2 does not go past this "
    "limit even then, so the file cannot be read as it is."
)

#: The error codes of libxml2's safety limits: a resource limit (text size,
#: depth, entity amplification), and a name over 50,000 characters.
_LIMIT_CODES = frozenset({etree.ErrorTypes.ERR_RESOURCE_LIMIT, etree.ErrorTypes.ERR_NAME_TOO_LONG})

#: How libxml2 2.11 and older, which the lxml wheels for Windows bundle, word
#: the same limits. They have no resource-limit code: each limit comes with
#: a generic one, such as out of memory or an unfinished attribute. "Huge
#: input lookup" halts the parse: a recovering one then yields nothing.
_LIMIT_MESSAGES = (
    "Huge input lookup",
    "huge text node",
    "Excessive depth in document",
    "AttValue length too long",
    "CData section too big",
    "Comment too big",
    "entity value too long",
    "Maximum entity amplification",
    "entity reference loop",
)

#: The words libxml2 uses for an entity bomb, which ``huge_tree`` never lifts.
_ENTITY_BOMB = ("amplification", "entity reference loop")


def _is_limit(code: int, message: str) -> bool:
    """Return whether a libxml2 error is one of its safety limits, in any version."""
    return code in _LIMIT_CODES or any(text in message for text in _LIMIT_MESSAGES)


#: libxml2 logs the first 100 errors of a parse and drops the rest, a safety
#: limit reached after them included. Warnings have a cap of their own.
_MAX_REPORTED_ERRORS = 100

#: How many levels deep libxml2 2.12 and later build a tree, without and
#: with ``huge_tree``. An element one level deeper stops the parse.
_MAX_DEPTH = 256
_MAX_HUGE_DEPTH = 2048

#: libxml2's largest text node, in bytes, without and with ``huge_tree``.
_MAX_TEXT_BYTES = 10_000_000
_MAX_HUGE_TEXT_BYTES = 1_000_000_000

#: How many events pass between two counts of a parse's errors. Reading
#: ``error_log`` copies it, so it is not read at every event.
_ERROR_COUNT_EVERY = 1000


class XMLLimitError(ValueError):
    """Raised when libxml2 stops at a safety limit, or stops early without a reason."""


def secure_parser(*, huge_tree: bool = False, **kwargs: Any) -> etree.XMLParser:
    """Return an ``XMLParser`` that is safe to use on untrusted input.

    Entities in element text are not expanded, no DTD is loaded and the
    network is never used. libxml2 still expands an entity the document
    declares itself when an attribute value uses it, within its
    amplification limit. These options cannot be overridden: passing one
    of them in ``kwargs`` raises ``TypeError``.

    Args:
        huge_tree: Lift libxml2's size limits (very long text, very deep
            trees). Only for files you trust.
        **kwargs: Other ``lxml.etree.XMLParser`` options, e.g. ``recover``.

    Returns:
        The parser.
    """
    # ``cast``: the lxml stubs' overloads cannot be matched with ``**kwargs``.
    parser: etree.XMLParser = cast(Any, etree.XMLParser)(
        **kwargs, **_HARDENED_OPTIONS, huge_tree=huge_tree
    )
    return parser


#: How much of the source :class:`XMLEventReader` gives the parser at a time,
#: the same as lxml's ``iterparse``.
_READ_SIZE = 32768


class XMLEventReader:
    """Parse events from an XML file, as ``lxml.etree.iterparse`` gives them, on any lxml.

    :func:`secure_iterparse` returns one. It gives the source to an
    ``lxml.etree.XMLPullParser`` 32 KiB at a time, and yields the events that
    each part produced. It differs from lxml 6.2's ``iterparse`` in two ways:

    * When the parser raises, the events it produced before the error come
      first, then the error, as in lxml 6.1. lxml 6.2's ``iterparse`` drops
      the events of the part that raised, so a small file with a syntax error
      seemed to have no root element, and the elements before the error were
      never read. If the parser raises at the end of the input, its events
      are dropped: lxml 6.2 then closes every open element, and a strict
      parse must not get end events for elements the file never closed.
    * :attr:`input_ended` says whether the events come from the end of the
      input. lxml 6.2 then closes every element still open, even after
      libxml2 stopped partway through the file, so :func:`checked_events`
      looks there for an element libxml2 stopped at.

    Attributes:
        root: The root element, once the parse has ended.
        input_ended: Whether all of the input has been read. The events
            yielded after that come from closing the parser.
    """

    def __init__(
        self,
        source: str | Path | IO[bytes],
        *,
        events: tuple[str, ...] = ("end",),
        huge_tree: bool = False,
        **kwargs: Any,
    ) -> None:
        """Set up the parser; nothing is read until the first event is asked for.

        Args:
            source: File path or binary file object to parse.
            events: The events to report, as for ``iterparse``.
            huge_tree: Lift libxml2's size limits. Only for files you trust.
            **kwargs: Other ``XMLPullParser`` options, e.g. ``recover``.

        Raises:
            TypeError: If ``kwargs`` sets one of the hardened options.
        """
        # ``cast``: the lxml stubs' overloads cannot be matched with ``**kwargs``.
        self._parser: Any = cast(Any, etree.XMLPullParser)(
            events=events, **kwargs, **_HARDENED_OPTIONS, huge_tree=huge_tree
        )
        # A file the reader opens is closed by _read when the parse ends, or by close().
        self._source: IO[bytes]
        if isinstance(source, (str, Path)):
            self._source, self._owns_source = open(source, "rb"), True
        else:
            self._source, self._owns_source = source, False
        self._events = self._read()
        self.root: Any = None
        self.input_ended = False

    @property
    def error_log(self) -> Any:
        """The errors and warnings libxml2 logged so far, as ``iterparse.error_log``."""
        return self._parser.feed_error_log

    def __iter__(self) -> Iterator[tuple[str, Any]]:
        """Return the iterator of events that ``next()`` also takes from.

        A ``for`` loop then runs on the generator itself, with no Python
        call per event in between.
        """
        return self._events

    def __next__(self) -> tuple[str, Any]:
        """Return the next ``(event, element)`` pair.

        Raises:
            StopIteration: When the parse has ended.
            lxml.etree.XMLSyntaxError: If the file is not well-formed XML, or
                hits a safety limit, after the events before the error.
        """
        return next(self._events)

    def close(self) -> None:
        """Stop reading, and close the file if the reader opened it."""
        self._events.close()
        if self._owns_source:
            self._source.close()

    def _read(self) -> Generator[tuple[str, Any], None, None]:
        """Feed the source to the parser and yield its events, those before an error first."""
        try:
            while data := self._source.read(_READ_SIZE):
                try:
                    self._parser.feed(data)
                except Exception:
                    yield from self._parser.read_events()
                    raise
                yield from self._parser.read_events()
            self.input_ended = True
            self.root = self._parser.close()
            yield from self._parser.read_events()
        finally:
            if self._owns_source:
                self._source.close()


def secure_iterparse(
    source: str | Path | IO[bytes], *, huge_tree: bool = False, **kwargs: Any
) -> XMLEventReader:
    """Return an event reader, like ``lxml.etree.iterparse``, that is safe on untrusted input.

    The same options as :func:`secure_parser` are always set, and cannot be
    overridden. The reader yields the events parsed before an error, then the
    error, whatever the lxml version: see :class:`XMLEventReader`.

    Args:
        source: File path or binary file object to parse.
        huge_tree: Lift libxml2's size limits. Only for files you trust.
        **kwargs: Other ``iterparse`` options, e.g. ``events`` or ``recover``.

    Returns:
        The event reader.

    Raises:
        TypeError: If ``kwargs`` sets one of the hardened options.
    """
    return XMLEventReader(source, huge_tree=huge_tree, **kwargs)


def secure_parse(source: str | Path, *, huge_tree: bool = False) -> etree._ElementTree:
    """Parse a whole document with :func:`secure_parser`.

    Args:
        source: Path of the file to parse.
        huge_tree: Lift libxml2's size limits. Only for files you trust.

    Returns:
        The parsed document.

    Raises:
        XMLLimitError: If the parser stopped at a safety limit.
        lxml.etree.XMLSyntaxError: If the document is not well-formed.
    """
    try:
        # libxml2 gunzips a file it opens by name, so a small upload could
        # expand into a huge tree. Python opens the file instead.
        with open(source, "rb") as stream:
            return etree.parse(stream, secure_parser(huge_tree=huge_tree))
    except etree.XMLSyntaxError as exc:
        if _is_limit(exc.code, exc.msg):
            raise _limit_error(source, exc.lineno or 0, exc.msg, huge_tree=huge_tree) from exc
        raise


def _limit_error(source: object, line: int, message: str, *, huge_tree: bool) -> XMLLimitError:
    """Build the error raised when the parser stopped at a safety limit.

    libxml2 reports entity amplification (a "billion laughs" file) with the
    same error code as its size limits, but ``huge_tree`` does not lift it,
    so that case gets no hint about the setting. A parse that had
    ``huge_tree`` on already gets a hint that says so. libxml2 ends some
    messages with a period, so none is added after those.
    """
    return XMLLimitError(
        f"{source}: the XML parser stopped at line {line}: {message.strip().removesuffix('.')}. "
        f"{_limit_hint(message, huge_tree=huge_tree)}"
    )


def _limit_hint(message: str, *, huge_tree: bool) -> str:
    """Return what a user can do about a safety limit (see :func:`_limit_error`)."""
    if any(word in message for word in _ENTITY_BOMB):
        return "The file's entities expand far beyond its own size, so it is not read."
    return _HARD_LIMIT_HINT if huge_tree else _HUGE_TREE_HINT


def raise_for_limits(error_log: Any, source: object, *, huge_tree: bool = False) -> None:
    """Raise if a recovering parse stopped at one of libxml2's safety limits.

    With ``recover=True`` libxml2 does not raise when it hits a limit: it
    logs the error and stops (or, for a long text node, reads on), so
    everything after that point would be lost without a word.

    Args:
        error_log: The parser's ``error_log``.
        source: The file parsed, for the message.
        huge_tree: Whether the parse lifted the limits, for the message.

    Raises:
        XMLLimitError: If the log holds a safety-limit error.
    """
    for entry in error_log:
        if _is_limit(entry.type, entry.message):
            raise _limit_error(source, entry.line, entry.message, huge_tree=huge_tree)


def checked_events(context: Any, source: object, *, huge_tree: bool = False) -> Iterator[Any]:
    """Yield an iterparse context's events, failing loudly at a safety limit.

    A strict parse raises ``XMLSyntaxError`` at a limit, and a recovering one
    logs it; both become :class:`XMLLimitError`, which says how to lift the
    limit. Other syntax errors are raised unchanged.

    libxml2 logs only the first 100 errors of a parse. After them a
    recovering parse goes past its limits without a report: it can stop
    early, keep a text node or an attribute value past its size limit, or
    drop a CDATA section or a name that is too long. So these checks do not
    rely on the log:

    * A parse that libxml2 stopped at its depth limit raises. Past 100
      errors the stop is not logged, and lxml 6.2 then closes every open
      element when the input ends, as if the file had closed them. So an
      element as deep as the limit (256 levels, or 2,048 with
      ``huge_tree``), closed once the input has ended
      (:attr:`XMLEventReader.input_ended`) in a parse that logged 100
      errors, shows that the parse stopped there. A stop at another limit
      past 100 errors leaves no trace. Without ``huge_tree`` those 100
      errors raise anyway; with it, the warning below is all there is. The
      check needs the context to report ``end`` events.
    * Each element's attribute values and text, and each tail once the next
      node has begun, are held to libxml2's text limit (10 MB, or 1 GB with
      ``huge_tree``). This stops a parse before the consumer gets the
      element.
    * A document whose DTD declares an entity with markup in its text
      raises at the first event. libxml2 leaves the entity unexpanded in the
      tree, but still reports the elements in its text as events, as if
      the document held them.
    * A parse that logged 100 errors raises, unless ``huge_tree`` is on:
      past them, the limits cannot be checked. The errors are counted every
      1,000 events and when the parse ends, so the consumer may already
      have had the elements before the error. With ``huge_tree`` on, the
      file is trusted, so a warning is logged at the end instead.
    * The log is searched for safety limits at the same times. libxml2 2.11
      and older (in the lxml wheels for Windows) drop an over-long value
      themselves and only log it, so there the error comes from the log.

    Args:
        context: An iterparse context from :func:`secure_iterparse`.
        source: The file parsed, for the message.
        huge_tree: The value the context was opened with.

    Yields:
        Each ``(event, element)`` pair.

    Raises:
        XMLLimitError: If the parser stopped at a safety limit, stopped
            before the end of the document, kept an attribute value or a
            text node past its size limit, or, without ``huge_tree``, logged
            100 errors.
        ValueError: If the DTD declares an entity with markup in its text.
    """
    max_text = _MAX_HUGE_TEXT_BYTES if huge_tree else _MAX_TEXT_BYTES
    max_depth = _MAX_HUGE_DEPTH if huge_tree else _MAX_DEPTH
    # An element at libxml2's depth limit, closed once the input ended: the
    # parse may have stopped there.
    stopped_at: Any = None
    try:
        for count, (event, elem) in enumerate(context, start=1):
            if count == 1:
                _refuse_markup_entities(elem, source)
            _check_attribute_size(elem, source, max_text, huge_tree=huge_tree)
            if event == "end":
                _check_text_size(elem, source, max_text, huge_tree=huge_tree)
                if (
                    stopped_at is None
                    and getattr(context, "input_ended", False)
                    and _depth(elem, max_depth) >= max_depth - 1
                ):
                    stopped_at = elem
            if count % _ERROR_COUNT_EVERY == 0:
                # libxml2 2.11 drops an over-long value and only logs it, so
                # look for limits as the parse goes, not only at its end.
                error_log = context.error_log
                raise_for_limits(error_log, source, huge_tree=huge_tree)
                if not huge_tree:
                    _check_error_count(error_log, source, huge_tree=huge_tree)
            yield event, elem
    except etree.XMLSyntaxError as exc:
        if _is_limit(exc.code, exc.msg):
            raise _limit_error(source, exc.lineno or 0, exc.msg, huge_tree=huge_tree) from exc
        raise
    error_log = context.error_log
    raise_for_limits(error_log, source, huge_tree=huge_tree)
    # Below 100 errors, a stop at the limit is in the log, and raised above.
    if stopped_at is not None and len(_logged_errors(error_log)) >= _MAX_REPORTED_ERRORS:
        raise XMLLimitError(
            f"{source}: the XML parser stopped at line {stopped_at.sourceline or 0}, before "
            f"the end of the document, without saying why: libxml2 reports only the first "
            f"{_MAX_REPORTED_ERRORS} errors of a file. The element there is {max_depth} "
            f"levels deep, libxml2's depth limit. {_limit_hint('', huge_tree=huge_tree)}"
        )
    _check_error_count(error_log, source, huge_tree=huge_tree)


def _depth(elem: Any, limit: int) -> int:
    """Return how many ancestors an element has, counting no further than ``limit``."""
    depth = 0
    parent = elem.getparent()
    while parent is not None and depth < limit:
        depth += 1
        parent = parent.getparent()
    return depth


def _logged_errors(error_log: Any) -> list[Any]:
    """Return the errors in a parser's log, leaving out its warnings."""
    return [entry for entry in error_log if entry.level > etree.ErrorLevels.WARNING]


def _check_error_count(error_log: Any, source: object, *, huge_tree: bool) -> None:
    """Raise, or warn with ``huge_tree``, if a parse logged as many errors as libxml2 keeps.

    Only errors count: warnings have a cap of their own, and a warning past
    it hides nothing.

    Raises:
        XMLLimitError: If the log holds 100 errors and ``huge_tree`` is off.
    """
    errors = _logged_errors(error_log)
    if len(errors) < _MAX_REPORTED_ERRORS:
        return
    if not huge_tree:
        first = errors[0]
        raise XMLLimitError(
            f"{source}: the XML parser found at least {_MAX_REPORTED_ERRORS} syntax errors, "
            f"the first at line {first.line}: {first.message.strip()}. libxml2 reports only "
            f"the first {_MAX_REPORTED_ERRORS} errors of a file. Past them it can go over a "
            "safety limit without a report, so ddigraph stopped reading the file. What was "
            "read before this point may already have been written. Fix the syntax errors, "
            "or, if you trust the file, set DDIGRAPH_XML_HUGE_TREE=true (the xml_huge_tree "
            "setting, or huge_tree=True for the Python functions that take it) and run again."
        )
    logger.warning(
        "The XML parser reported the first %d errors in %s and recovered from any later "
        "ones without a report, a safety limit included. What those parts of the file "
        "held may be missing.",
        _MAX_REPORTED_ERRORS,
        source,
        extra={"path": str(source), "errors": len(errors)},
    )


def _refuse_markup_entities(elem: Any, source: object) -> None:
    """Raise if the document's DTD declares an entity whose text holds markup.

    Raises:
        ValueError: Naming the first such entity.
    """
    dtd = elem.getroottree().docinfo.internalDTD
    if dtd is None:
        return
    for entity in dtd.iterentities():
        if "<" in (entity.content or ""):
            raise ValueError(
                f"{source}: the DTD declares the entity &{entity.name}; with XML markup in "
                "its text. ddigraph does not expand entities in element content, so it "
                f"cannot read this file. Replace each &{entity.name}; with its text."
            )


def _check_attribute_size(elem: Any, source: object, max_bytes: int, *, huge_tree: bool) -> None:
    """Raise if one of an element's attribute values is past ``max_bytes``.

    A recovering parse keeps an attribute value past libxml2's limit, and
    reports it only in the error log, which is read too late. The same goes
    for a namespace URI, which is not an attribute in lxml.

    Raises:
        XMLLimitError: Naming the line of the element.
    """
    parent = elem.getparent()
    inherited = parent.nsmap if parent is not None else {}
    declared = [
        (f"xmlns:{prefix}" if prefix else "xmlns", uri)
        for prefix, uri in elem.nsmap.items()
        if inherited.get(prefix) != uri
    ]
    for name, value in [*elem.attrib.items(), *declared]:
        # A character is at most 4 bytes in UTF-8, so a short value needs no encoding.
        if len(value) * 4 <= max_bytes:
            continue
        size = len(value.encode("utf-8"))
        if size > max_bytes:
            raise XMLLimitError(
                f"{source}: the element at line {elem.sourceline or 0} has an attribute "
                f"{strip_namespace(name)} of {size:,} bytes, past libxml2's limit of "
                f"{max_bytes:,}. {_limit_hint('', huge_tree=huge_tree)}"
            )


def _check_text_size(elem: Any, source: object, max_bytes: int, *, huge_tree: bool) -> None:
    """Raise if an element's text, or a tail now complete, is past ``max_bytes``.

    At an element's end event its own text is complete, and so are the tail
    of the node before it and the tail of its last child.

    Raises:
        XMLLimitError: Naming the line of the element.
    """
    previous = elem.getprevious()
    last_child = elem[-1] if len(elem) else None
    for text in (
        elem.text,
        previous.tail if previous is not None else None,
        last_child.tail if last_child is not None else None,
    ):
        # A character is at most 4 bytes in UTF-8, so short text needs no encoding.
        if not text or len(text) * 4 <= max_bytes:
            continue
        size = len(text.encode("utf-8"))
        if size > max_bytes:
            raise XMLLimitError(
                f"{source}: the element at line {elem.sourceline or 0} holds a text node of "
                f"{size:,} bytes, past libxml2's limit of {max_bytes:,}. "
                f"{_limit_hint('', huge_tree=huge_tree)}"
            )


def strip_namespace(tag: str | bytes | bytearray | Any) -> str:
    """Remove XML namespace prefix from a tag.

    Args:
        tag: XML tag possibly containing a namespace in Clark notation {ns}local.
             Also accepts lxml QName objects.

    Returns:
        The local name portion of the tag without namespace.

    Examples:
        >>> strip_namespace("{http://example.org}Element")
        'Element'
        >>> strip_namespace("Element")
        'Element'
    """
    if isinstance(tag, bytes):
        tag_value = tag.decode()
    elif isinstance(tag, bytearray):
        tag_value = bytes(tag).decode()
    else:
        tag_value = str(tag)

    if tag_value.startswith("{"):
        return tag_value.split("}", 1)[1]
    return tag_value


# A name step in an ElementPath expression: a tag at the start or after ``/``.
_PATH_STEP = re.compile(r"(^|/)([A-Za-z_][\w.-]*)")


@lru_cache(maxsize=256)
def any_namespace(path: str) -> str:
    """Make every name step of an ElementPath match in any namespace.

    lxml's ``{*}tag`` matches ``tag`` in any namespace *or none*, so a path
    written against the synthetic, namespace-free fixtures keeps working on
    real DDI-Codebook, which declares ``ddi:codebook:2_5``. A bare
    ``find("qstn")`` silently matches nothing there.

    Examples:
        >>> any_namespace(".//titl")
        './/{*}titl'
        >>> any_namespace("catgry//labl")
        '{*}catgry//{*}labl'
    """
    return _PATH_STEP.sub(r"\1{*}\2", path)


def get_text(elem: etree._Element | None) -> str | None:
    """Get stripped text content from an element.

    Args:
        elem: XML element to extract text from.

    Returns:
        Stripped text content or None if empty/missing.
    """
    if elem is None:
        return None

    text = elem.text
    if isinstance(text, str):
        stripped = text.strip()
        if stripped:
            return stripped
    return None


def get_child_text(
    elem: etree._Element | None,
    *local_names: str,
    recursive: bool = False,
) -> str | None:
    """Get text from the first matching child element.

    Args:
        elem: Parent element to search within.
        local_names: Local tag names to match (without namespace).
        recursive: If True, search all descendants; if False, only direct children.

    Returns:
        Text content from the first matching element, or None.
    """
    if elem is None:
        return None

    iterator = elem.iter() if recursive else elem
    for child in iterator:
        if strip_namespace(child.tag) in local_names:
            text = get_text(child)
            if text:
                return text
    return None


def get_all_child_text(
    elem: etree._Element | None,
    *local_names: str,
    recursive: bool = False,
) -> list[str]:
    """Get text from all matching child elements.

    Args:
        elem: Parent element to search within.
        local_names: Local tag names to match.
        recursive: If True, search all descendants.

    Returns:
        List of text values from all matching elements.
    """
    values: list[str] = []
    if elem is None:
        return values

    iterator = elem.iter() if recursive else elem
    for child in iterator:
        if strip_namespace(child.tag) in local_names:
            text = get_text(child)
            if text:
                values.append(text)
    return values


def extract_reference_value(elem: etree._Element | None) -> str | None:
    """Extract a reference value from a DDI reference element.

    Handles both URN-based and component-based (Agency:ID:Version) references.

    Args:
        elem: Reference element to extract value from.

    Returns:
        Reference string (URN or qualified ID) or None.
    """
    if elem is None:
        return None

    # Prefer URN if available
    urn = get_child_text(elem, "URN", recursive=True)
    if urn:
        return urn

    # Build from components
    agency = get_child_text(elem, "Agency", recursive=True)
    identifier = get_child_text(elem, "ID", recursive=True)
    version = get_child_text(elem, "Version", recursive=True)

    components = [v for v in (agency, identifier, version) if v]
    if components:
        return ":".join(components)

    # Fall back to direct text
    return get_text(elem)


def extract_references_by_suffix(
    elem: etree._Element | None,
    suffix: str,
) -> list[str]:
    """Collect reference values from elements whose tag ends with a suffix.

    Args:
        elem: Parent element to search within.
        suffix: Tag suffix to match (e.g., "Reference").

    Returns:
        List of extracted reference values.
    """
    values: list[str] = []
    if elem is None:
        return values

    for target in elem.iter():
        if strip_namespace(target.tag).endswith(suffix):
            ref = extract_reference_value(target)
            if ref:
                values.append(ref)
    return values


#: False while :func:`recovered_errors_unlogged` is active.
_LOG_RECOVERED: ContextVar[bool] = ContextVar("log_recovered", default=True)


@contextmanager
def recovered_errors_unlogged() -> Iterator[None]:
    """Keep :func:`log_recovered_errors` quiet while the block runs.

    For a read of a file that is read again, which logs the errors.
    """
    token = _LOG_RECOVERED.set(False)
    try:
        yield
    finally:
        _LOG_RECOVERED.reset(token)


def log_recovered_errors(context: Any, dataset_id: str) -> None:
    """Log each XML syntax error a recovering parse read past, once, as a warning.

    Call it when the parse has read the whole file: the error log is
    complete then. It logs nothing inside :func:`recovered_errors_unlogged`.

    Args:
        context: An iterparse context from :func:`secure_iterparse`, opened
            with ``recover=True``.
        dataset_id: The dataset the file is read into, for the log record.
    """
    if not _LOG_RECOVERED.get():
        return
    for error in context.error_log:
        logger.warning(
            "Recovered DDI XML parse error",
            extra={
                "dataset_id": dataset_id,
                "line": error.line,
                "column": error.column,
                "parse_error": error.message,
            },
        )


def close_iterparse_context(context: Any) -> None:
    """Close an lxml iterparse context if the method is available.

    Older lxml versions may not expose a ``close()`` method on the iterator
    returned by ``iterparse``.  This helper avoids duplicating the hasattr /
    getattr guard across every frontend.

    Args:
        context: The iterparse iterator to close.
    """
    close_fn = getattr(context, "close", None)
    if close_fn is not None:
        close_fn()


__all__ = [
    "XMLEventReader",
    "XMLLimitError",
    "any_namespace",
    "checked_events",
    "close_iterparse_context",
    "extract_reference_value",
    "extract_references_by_suffix",
    "get_all_child_text",
    "get_child_text",
    "get_text",
    "log_recovered_errors",
    "raise_for_limits",
    "recovered_errors_unlogged",
    "secure_iterparse",
    "secure_parse",
    "secure_parser",
    "strip_namespace",
]
