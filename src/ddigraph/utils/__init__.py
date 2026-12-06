"""Utility modules for ddigraph."""

from ddigraph.utils.chunking import chunked, window
from ddigraph.utils.parsing import (
    close_iterparse_context,
    extract_reference_value,
    extract_references_by_suffix,
    get_all_child_text,
    get_child_text,
    get_text,
    strip_namespace,
)

__all__ = [
    "chunked",
    "close_iterparse_context",
    "extract_reference_value",
    "extract_references_by_suffix",
    "get_all_child_text",
    "get_child_text",
    "get_text",
    "strip_namespace",
    "window",
]
