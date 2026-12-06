"""Tell which DDI flavor a file is, from its root element, and check a dataset ID.

:func:`detect_ddi_format` reads only the root element, so it is cheap on a
file of any size; :func:`ddigraph.ir.parse` uses it when no flavor is given.
"""

from __future__ import annotations

from pathlib import Path

from lxml import etree  # type: ignore[import-untyped,unused-ignore]

from ddigraph.utils.parsing import (
    checked_events,
    close_iterparse_context,
    raise_for_limits,
    secure_iterparse,
    strip_namespace,
)

#: Flavors :func:`detect_ddi_format` never returns: DDI-Lifecycle 4.0 and
#: DDI-CDI 1.1 are not final, and a DDI-CDI 1.1 file keeps the 1.0 namespace,
#: so a file is read as one of them only when the caller names it.
EXPERIMENTAL_FLAVORS = ("lifecycle4", "cdi11")

#: The root elements :func:`detect_ddi_format` recognises, for its error message.
SUPPORTED_ROOTS = (
    "codeBook (DDI-Codebook), FragmentInstance or DDIInstance (DDI-Lifecycle), "
    "and DDI-CDI (a Wrapper root or one in a DDI-CDI namespace)"
)


def root_element(
    path: Path | str, *, huge_tree: bool = False, recover: bool = False
) -> tuple[str, str]:
    """Read only the root element of an XML file.

    Args:
        path: The XML file.
        huge_tree: Lift libxml2's size limits, for files you trust.
        recover: Read past a syntax error the parser can recover from, such
            as a bare ``&`` in one of the root's attributes.

    Returns:
        ``(local name, tag)``, the tag in Clark notation (``{ns}local``).

    Raises:
        ValueError: If the file is empty or has no root element.
        ddigraph.utils.parsing.XMLLimitError: If the root's start tag is past
            a size limit that ``huge_tree`` lifts, such as a name over 50,000
            characters.
    """
    with open(path, "rb") as f:
        context = secure_iterparse(f, events=("start",), recover=recover, huge_tree=huge_tree)
        try:
            for _event, elem in checked_events(context, path, huge_tree=huge_tree):
                if recover:
                    # A recovering parse only logs a limit it hit in the start tag.
                    raise_for_limits(context.error_log, path, huge_tree=huge_tree)
                return strip_namespace(elem.tag), str(elem.tag)
        except etree.XMLSyntaxError as exc:
            if Path(path).stat().st_size == 0:
                raise ValueError(f"{path} is empty: there is no DDI document to read") from exc
            raise ValueError(f"{path} has no XML root element: {exc.msg}") from exc
        finally:
            close_iterparse_context(context)
    raise ValueError(f"{path} has no XML root element")  # pragma: no cover - lxml raises first


def detect_ddi_format(path: Path | str, *, huge_tree: bool = False) -> str:
    """Detect whether a DDI file is Codebook, Lifecycle, or CDI format.

    Only the root element is read.

    Args:
        path: Path to the DDI XML file.
        huge_tree: Lift libxml2's size limits, for files you trust
            (``Settings.xml_huge_tree``).

    Returns:
        One of ``"codebook"``, ``"lifecycle"``, or ``"cdi"`` based on the
        root element and namespace. A ``DDIInstance`` root is DDI-L, so it
        is ``"lifecycle"``, although only a ``FragmentInstance`` can be
        loaded.

    Raises:
        ValueError: If the file is empty, has no root element, or has a
            root element that is none of :data:`SUPPORTED_ROOTS`.
        ddigraph.utils.parsing.XMLLimitError: If the root's start tag is past
            a size limit, such as a name over 50,000 characters, that
            ``huge_tree`` lifts. It is a ``ValueError`` too.
    """
    root_tag, tag = root_element(path, huge_tree=huge_tree)
    # DDI-CDI uses a <Wrapper> root or a ddi-cdi namespace.
    if root_tag == "Wrapper" or "ddi-cdi" in (etree.QName(tag).namespace or "").lower():
        return "cdi"
    if root_tag in ("FragmentInstance", "DDIInstance"):
        return "lifecycle"
    if root_tag in ("codeBook", "codebook"):
        return "codebook"
    raise ValueError(
        f"Cannot tell which DDI flavor {path} is: its root element is <{root_tag}>. "
        f"ddigraph reads {SUPPORTED_ROOTS}."
    )


def normalize_dataset_id(dataset_id: str) -> str:
    """Strip whitespace and ensure dataset identifiers are non-empty.

    Args:
        dataset_id: User-provided dataset identifier, possibly padded with
            whitespace.

    Returns:
        A trimmed, non-empty dataset identifier.

    Raises:
        ValueError: If the identifier is empty after stripping whitespace.
    """
    normalized = dataset_id.strip()
    if not normalized:
        raise ValueError("dataset_id must be a non-empty string")
    return normalized


__all__ = [
    "EXPERIMENTAL_FLAVORS",
    "SUPPORTED_ROOTS",
    "detect_ddi_format",
    "normalize_dataset_id",
    "root_element",
]
