"""The gate of the Rust engine's validating automaton: its verdicts against lxml's.

The validating automaton (``ddigraph_core.validate``, experimental) checks a
DDI file against its XSD in the pass that reads it. lxml's ``XMLSchema``
(``ddigraph.validation.validate``) is the reference: this module compares
the two over the fixtures and over generated documents, half of them made
invalid.

A generated document is valid by construction, as far as the automaton's
tables say: it is drawn from the content models
``scripts/generate_rust_tables.py`` compiles, with values drawn from each
simple type. lxml decides whether it is valid. An invalid one is a valid one
with one mutation of a kind a content model or a simple type forbids:

* a child dropped (``drop_child``), a child repeated (``repeat_child``), two
  children swapped (``swap_children``), an unknown element
  (``unknown_element``);
* an attribute dropped (``drop_attribute``), an undeclared attribute
  (``unknown_attribute``), a value outside its enumeration
  (``outside_enumeration``), and a value that is not of its built-in type
  (``wrong_value``).

A mutation lxml still finds valid is tried again, up to ten times.

DDI-L documents are 3.3, 3.2 or 3.1, whose XSDs are 3.3's but for their
namespaces. For each document the gate checks:

* **the verdict**: where the automaton answers, valid or invalid, it must be
  lxml's; it may answer unsupported, with a reason, which is counted;
* **the first error**: how often its line is lxml's first error's (a
  measurement, not a check);
* **the IR**: on each valid document, the validating parse gives the chunks
  the engine gives without validating, and conform's check of the engine
  against lxml finds no difference.

``pytest -m slow tests/test_validate_rust_gate.py`` runs it on 5,000
documents; so does ``python tests/test_validate_rust_gate.py --documents
5000``, which prints the numbers (``--json`` for JSON). It needs
``ddigraph-core``, and skips without it.
"""

from __future__ import annotations

import argparse
import collections
import copy
import json
import random
import re
import sys
import tempfile
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_SCRIPTS = _ROOT / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

pytest.importorskip("yaml")

import generate_rust_tables as tables  # noqa: E402
from lxml import etree  # noqa: E402

FIXTURES = _ROOT / "tests" / "fixtures"

#: The flavors the automaton checks, and the root element each generated document has.
ROOTS = {
    "codebook": ("ddi:codebook:2_6", "codeBook"),
    "lifecycle": ("ddi:instance:3_3", "FragmentInstance"),
    "cdi": ("http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/", "DDICDIModels"),
}

#: The kinds of mutation, in the order they are tried: the eight the gate calls for,
#: then an ID used twice and a fixed value changed.
MUTATIONS = (
    "drop_child",
    "repeat_child",
    "swap_children",
    "unknown_element",
    "drop_attribute",
    "unknown_attribute",
    "outside_enumeration",
    "wrong_value",
    "duplicate_id",
    "fixed_value",
)

#: The namespace of ``xml:lang``.
XML_NS = "http://www.w3.org/XML/1998/namespace"

#: The namespace of XHTML, whose schema the model does not read.
XHTML_NS = "http://www.w3.org/1999/xhtml"

#: The namespace of ``xsi:schemaLocation``.
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"

#: An infinite size: a particle or type the generator must not draw.
INF = float("inf")

#: Values that no built-in type of their name allows.
_WRONG = {
    "boolean": "maybe",
    "date": "2020-13-45",
    "dateTime": "2020-01-01 10:00",
    "gYear": "20",
    "gYearMonth": "2020-1",
    "time": "25:61:00",
    "duration": "P1.5Y",
    "decimal": "1.2.3",
    "integer": "1.5",
    "nonNegativeInteger": "-7",
    "positiveInteger": "0",
    "int": "99999999999",
    "long": "x",
    "float": "one",
    "double": "two",
    "anyURI": "%zz",
    "language": "en_US",
    "ID": "1 bad",
    "IDREF": "1bad",
    "IDREFS": "1 2",
    "NCName": "a:b",
    "Name": "1a",
    "NMTOKEN": "a b",
    "NMTOKENS": "a,b",
}


@cache
def compiler(flavor: str) -> tables.Compiler:
    """Return the compiled tables of a flavor, as the Rust engine has them."""
    return tables.Compiler(flavor)


# --- XSD patterns, to draw a value that matches one --------------------------------------


def _sample_pattern(pattern: str, rng: random.Random) -> str:
    """Return a string that matches an XSD pattern of the parts the DDI schemas use."""
    position = 0
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    pool = letters + "0123456789.-_:@*$ "

    def escape() -> list[str]:
        nonlocal position
        c = pattern[position]
        position += 1
        if c == "i":
            return list(letters + "_")
        if c == "c":
            return list(letters + "0123456789.-_")
        if c == "s":
            return [" "]
        return [{"n": "\n", "r": "\r", "t": "\t"}.get(c, c)]

    def klass() -> list[str]:
        nonlocal position
        negated = pattern[position] == "^"
        if negated:
            position += 1
        chars: set[str] = set()
        first = True
        while pattern[position] != "]" or first:
            first = False
            c = pattern[position]
            if c == "-" and pattern[position + 1] == "[":
                position += 2
                minus = set(klass())
                chars -= minus
                continue
            position += 1
            found = escape() if c == "\\" else [c]
            if len(found) == 1 and pattern[position] == "-" and pattern[position + 1] not in "][":
                position += 1
                end = pattern[position]
                position += 1
                if end == "\\":
                    end = escape()[0]
                found = [chr(code) for code in range(ord(found[0]), ord(end) + 1)]
            chars.update(found)
        position += 1
        if negated:
            return [c for c in pool if c not in chars]
        return sorted(chars)

    def atom() -> Any:
        nonlocal position
        c = pattern[position]
        position += 1
        if c == "(":
            inner = alternation()
            position += 1
            return inner
        if c == "[":
            return ("set", klass())
        if c == ".":
            return ("set", list(letters))
        if c == "\\":
            return ("set", escape())
        return ("set", [c])

    def piece() -> Any:
        nonlocal position
        node = atom()
        low, high = 1, 1
        if position < len(pattern) and pattern[position] in "?*+":
            low, high = {"?": (0, 1), "*": (0, 3), "+": (1, 3)}[pattern[position]]
            position += 1
        elif position < len(pattern) and pattern[position] == "{":
            end = pattern.index("}", position)
            low_text, _, high_text = pattern[position + 1 : end].partition(",")
            low = int(low_text)
            high = int(high_text) if high_text else low + 3
            if "," not in pattern[position + 1 : end]:
                high = low
            position = end + 1
        return ("repeat", node, low, min(high, low + 3))

    def concat() -> Any:
        pieces = []
        while position < len(pattern) and pattern[position] not in "|)":
            pieces.append(piece())
        return ("concat", pieces)

    def alternation() -> Any:
        nonlocal position
        branches = [concat()]
        while position < len(pattern) and pattern[position] == "|":
            position += 1
            branches.append(concat())
        return ("alternate", branches)

    def draw(node: Any) -> str:
        kind = node[0]
        if kind == "set":
            return rng.choice(node[1]) if node[1] else "a"
        if kind == "concat":
            return "".join(draw(part) for part in node[1])
        if kind == "alternate":
            return draw(rng.choice(node[1]))
        _, inner, low, high = node
        return "".join(draw(inner) for _ in range(rng.randint(low, high)))

    return draw(alternation())


# --- The generator ------------------------------------------------------------------------


@dataclass
class Site:
    """A value the generator wrote, and where.

    Attributes:
        element: The element's place in document order.
        name: The attribute, as written; empty for the element's text.
        spec: Its simple type.
        required: Whether it is required.
        fixed: Its fixed value, if any.
    """

    element: int
    name: str
    spec: Any
    required: bool
    fixed: str | None = None


@dataclass
class Generated:
    """A document and the sites of its attributes."""

    text: str
    sites: list[Site] = field(default_factory=list)


class Generator:
    """Draws valid documents of one flavor from the automaton's tables."""

    def __init__(self, flavor: str, rng: random.Random) -> None:
        self.flavor = flavor
        self.rng = rng
        self.c = compiler(flavor)
        #: For each wildcard, the namespace of an element the generator may
        #: write for it, unknown to the schemas: None when there is none.
        self.foreign: dict[int, str | None] = {}
        for text, at in self.c.wildcard_index.items():
            process, *tokens = text.split()
            usable = process in {"lax", "skip"}
            if usable and (tokens == ["##any"] or tokens[0].startswith("##other=")):
                self.foreign[at] = "urn:x-generated"
            elif usable and "##local" in tokens:
                self.foreign[at] = ""
            elif process == "unread" and tokens == [XHTML_NS]:
                self.foreign[at] = XHTML_NS
            else:
                self.foreign[at] = None
        namespaces = sorted({decl.ns for decl in self.c.decls} - {"", XML_NS})
        self.prefixes = {ns: f"n{at}" for at, ns in enumerate(namespaces)}
        self.prefixes[XML_NS] = "xml"
        self.type_size: dict[int, float] = {}
        self.particle_size: dict[int, float] = {}
        self._sizes()
        self.ids = 0
        self.count = 0
        self.budget = 0
        self.lines: list[str] = []
        self.out = Generated(text="")

    # -- sizes, so a document stays small and always ends ------------------------------

    def _decl_size(self, at: int) -> float:
        ty = self.c.decls[at].ty or "Ty::Unread"
        if ty == "Ty::Unread":
            return INF
        if ty.startswith("Ty::Complex("):
            return 1 + self.type_size.get(int(ty[12:-1]), INF)
        return 1

    def _member_sizes(self, decl: int) -> list[tuple[float, int]]:
        start, count = self.c.decls[decl].members
        return [
            (self._decl_size(member), member) for member in self.c.members[start : start + count]
        ]

    def _sizes(self) -> None:
        changed = True
        while changed:
            changed = False
            for at, (kind, first, second, low, _high) in enumerate(self.c.particles):
                if kind == "element":
                    sizes = [size for size, _ in self._member_sizes(first)]
                    size = low * min(sizes, default=INF) if low else 0
                elif kind == "any":
                    size = 0 if low == 0 else low * 1.0 if self.foreign[first] is not None else INF
                else:
                    children = self.c.children[first : first + second]
                    parts = [self.particle_size.get(child, INF) for child in children]
                    if kind == "choice":
                        each = min(parts, default=0)
                    else:
                        each = sum(parts)
                    size = low * each if low else 0
                if size < self.particle_size.get(at, INF):
                    self.particle_size[at] = size
                    changed = True
            for at, row in enumerate(self.c.types):
                kind, argument = row.content
                if kind in {"elements", "mixed"}:
                    size = self.particle_size.get(argument, INF)
                elif kind == "unread":
                    size = INF
                else:
                    size = 0
                if size < self.type_size.get(at, INF):
                    self.type_size[at] = size
                    changed = True

    # -- values --------------------------------------------------------------------------

    def value(self, spec: Any) -> str:
        """Return a value of a simple type."""
        rng = self.rng
        if isinstance(spec, str) and spec.startswith("#"):
            return self.value(self.c.named[spec[1:]])
        if isinstance(spec, str):
            return self.builtin(spec.removeprefix("xs:"))
        if "list" in spec:
            return " ".join(self.value(spec["list"]) for _ in range(rng.randint(1, 3)))
        if "union" in spec:
            return self.value(rng.choice(spec["union"]))
        if "enumeration" in spec:
            return str(rng.choice(spec["enumeration"]))
        if "enum" in spec:
            values = list(self.c.model.enums[spec["enum"]].permissible_values)
            return str(rng.choice(values))
        if "pattern" in spec:
            text = _sample_pattern(rng.choice(spec["pattern"]), rng)
        elif any(bound in spec for bound in ("minInclusive", "maxInclusive")):
            low = float(spec.get("minInclusive", spec.get("minExclusive", "-1000")))
            high = float(spec.get("maxInclusive", spec.get("maxExclusive", "1000")))
            return f"{rng.uniform(low, high):.3f}".rstrip("0").rstrip(".") or "0"
        else:
            text = self.value(spec["base"])
        if "maxLength" in spec:
            text = text[: spec["maxLength"]]
        if "length" in spec:
            text = (text + "x" * spec["length"])[: spec["length"]]
        if "minLength" in spec and len(text) < spec["minLength"]:
            text += "x" * (spec["minLength"] - len(text))
        return text

    def builtin(self, name: str) -> str:
        """Return a value of an XSD built-in type."""
        rng = self.rng
        integers = {
            "integer": (-500, 500),
            "nonNegativeInteger": (0, 500),
            "positiveInteger": (1, 500),
            "nonPositiveInteger": (-500, 0),
            "negativeInteger": (-500, -1),
            "long": (-5000, 5000),
            "int": (-5000, 5000),
            "short": (-300, 300),
            "byte": (-100, 100),
            "unsignedLong": (0, 5000),
            "unsignedInt": (0, 5000),
            "unsignedShort": (0, 5000),
            "unsignedByte": (0, 200),
        }
        if name in integers:
            return str(rng.randint(*integers[name]))
        choices = {
            "boolean": ["true", "false", "1", "0"],
            "decimal": ["12.5", "-3", "0.25", "7"],
            "float": ["1.5", "-2E3", "INF", "0"],
            "double": ["2.75", "1e-3", "-INF", "5"],
            "duration": ["P1Y2M", "PT3H", "P10D"],
            "dateTime": ["2020-05-17T10:20:30", "1999-12-31T23:59:59Z"],
            "date": ["2021-02-28", "2016-02-29"],
            "time": ["12:30:00", "08:15:00Z"],
            "gYear": ["2019", "1984"],
            "gYearMonth": ["2019-07"],
            "gMonth": ["--03"],
            "gMonthDay": ["--03-15"],
            "gDay": ["---09"],
            "anyURI": ["http://example.org/a", "urn:x:1", "a/b"],
            "language": ["en", "fr", "en-CA"],
            "hexBinary": ["0FA1"],
            "NMTOKENS": ["a b", "x"],
            "IDREFS": ["r1 r2", "r3"],
            "string": ["alpha", "beta gamma", "Δelta", "x1", "Survey of 2020"],
            "token": ["alpha", "beta gamma"],
            "normalizedString": ["alpha beta"],
            "anySimpleType": ["any"],
        }
        if name in choices:
            return rng.choice(choices[name])
        if name == "ID":
            self.ids += 1
            return f"id{self.ids}"
        if name in {"Name", "NCName", "NMTOKEN", "IDREF"}:
            return rng.choice(["n1", "name", "v_2", "a.b"])
        return "x"

    # -- elements ------------------------------------------------------------------------

    def document(self) -> Generated:
        """Return a document whose root is the flavor's container."""
        self.ids = 0
        self.count = 0
        self.lines = []
        self.out = Generated(text="")
        ns, name = ROOTS[self.flavor]
        decl = self.c.globals[(ns, name)]
        self.budget = self.rng.choice([15, 40, 80, 160])
        self.element(decl, 0, root=True)
        self.out.text = "".join(self.lines)
        if self.flavor == "lifecycle":
            # The tables are DDI-L 3.3's, and 3.1's and 3.2's but for their namespaces.
            version = self.rng.choice(["3_3", "3_3", "3_2", "3_1"])
            self.out.text = re.sub(
                r'(xmlns:n\d+="ddi:[a-z_]+:)3_3"', rf'\g<1>{version}"', self.out.text
            )
        return self.out

    def _qname(self, ns: str, local: str) -> str:
        return f"{self.prefixes[ns]}:{local}" if ns else local

    def element(self, decl_at: int, depth: int, root: bool = False) -> None:
        """Write an element of a decl."""
        decl = self.c.decls[decl_at]
        index = self.count
        self.count += 1
        qname = self._qname(decl.ns, decl.name)
        attributes: list[str] = []
        if root:
            attributes += [
                f'xmlns:{prefix}="{ns}"' for ns, prefix in self.prefixes.items() if ns != XML_NS
            ]
        ty = decl.ty or "Ty::Unread"
        if ty.startswith("Ty::Simple("):
            spec = self.c.simple_specs[int(ty[11:-1])]
            text = decl.fixed or self.value(spec)
            self.out.sites.append(Site(index, "", spec, True, decl.fixed))
            self.lines.append(
                f"<{qname}{''.join(' ' + a for a in attributes)}>{_escape(text)}</{qname}>"
            )
            return
        if ty == "Ty::Any" or not ty.startswith("Ty::Complex("):
            self.lines.append(f"<{qname}{''.join(' ' + a for a in attributes)}/>")
            return
        row = self.c.types[int(ty[12:-1])]
        for (ans, local), (simple, required, fixed) in sorted(row.attributes.items()):
            if not required and self.rng.random() > 0.3:
                continue
            spec = self.c.simple_specs[simple]
            value = fixed if fixed is not None else self.value(spec)
            name = self._qname(ans, local)
            attributes.append(f'{name}="{_escape(value, True)}"')
            self.out.sites.append(Site(index, name, spec, required, fixed))
        start = f"<{qname}{''.join(' ' + a for a in attributes)}"
        kind, argument = row.content
        if kind == "simple":
            spec = self.c.simple_specs[argument]
            text = decl.fixed or self.value(spec)
            self.out.sites.append(Site(index, "", spec, True, decl.fixed))
            self.lines.append(f"{start}>{_escape(text)}</{qname}>")
            return
        if kind == "empty" or kind == "unread":
            self.lines.append(f"{start}/>")
            return
        self.lines.append(f"{start}>")
        mixed = kind == "mixed"
        if mixed and self.rng.random() < 0.5:
            self.lines.append("some text")
        before = len(self.lines)
        self.particle(argument, depth + 1, mixed)
        if len(self.lines) > before:
            self.lines.append("\n")
        self.lines.append(f"</{qname}>")

    def particle(self, at: int, depth: int, mixed: bool) -> None:
        """Write what one particle matches."""
        kind, first, second, low, high = self.c.particles[at]
        tight = depth > 8 or self.count > self.budget
        if self.particle_size.get(at, INF) == INF and low == 0:
            return
        top = low if tight else min(high, low + self.rng.choice([0, 1, 1, 2, 3]))
        if top > low and self.particle_size.get(at, INF) == INF:
            top = low
        for _ in range(top):
            if kind == "element":
                options = [
                    (size, member) for size, member in self._member_sizes(first) if size < INF
                ]
                if not options:
                    return
                if tight:
                    member = min(options)[1]
                else:
                    member = self.rng.choice(options)[1]
                self.lines.append("\n")
                self.element(member, depth)
                if mixed and self.rng.random() < 0.3:
                    self.lines.append("text")
            elif kind == "any":
                namespace = self.foreign[first]
                if namespace is None or (namespace == XHTML_NS and self.rng.random() > 0.2):
                    return
                self.count += 1  # an element, as the sites count them
                if namespace == XHTML_NS:
                    self.lines.append(f'\n<h:p xmlns:h="{XHTML_NS}">x</h:p>')
                elif namespace:
                    self.lines.append(f'\n<ext:other xmlns:ext="{namespace}">x</ext:other>')
                else:
                    self.lines.append("\n<other>x</other>")
            else:
                children = self.c.children[first : first + second]
                if kind == "choice":
                    branches = [
                        child for child in children if self.particle_size.get(child, INF) < INF
                    ]
                    if not branches:
                        return
                    if tight:
                        chosen = min(branches, key=lambda child: self.particle_size[child])
                    else:
                        chosen = self.rng.choice(branches)
                    self.particle(chosen, depth, mixed)
                else:
                    for child in children:
                        self.particle(child, depth, mixed)


def _escape(text: str, attribute: bool = False) -> str:
    """Return text escaped for XML content or a double-quoted attribute."""
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if attribute:
        text = text.replace('"', "&quot;").replace("\n", "&#10;").replace("\r", "&#13;")
        text = text.replace("\t", "&#9;")
    return text.replace("\r", "&#13;")


# --- Mutations ------------------------------------------------------------------------------


def mutate(generated: Generated, text: str, kind: str, rng: random.Random) -> str | None:
    """Return the document ``text`` with one mutation of ``kind``, or None if none applies.

    ``text`` is the generated document's, perhaps decorated: it has the same elements.
    """
    root = etree.fromstring(text.encode())
    elements = list(root.iter(etree.Element))
    with_children = [element for element in elements if len(element)]
    if kind == "drop_child" and with_children:
        parent = rng.choice(with_children)
        parent.remove(rng.choice(list(parent)))
    elif kind == "repeat_child" and with_children:
        parent = rng.choice(with_children)
        child = rng.choice(list(parent))
        twin = copy.deepcopy(child)
        for at, node in enumerate(twin.iter(etree.Element)):
            if node.get("ID") is not None:
                node.set("ID", f"twin{at}x{rng.randrange(10**6)}")
        child.addnext(twin)
    elif kind == "swap_children":
        pairs = [
            (element[at], element[at + 1])
            for element in with_children
            for at in range(len(element) - 1)
            if element[at].tag != element[at + 1].tag
        ]
        if not pairs:
            return None
        first, second = rng.choice(pairs)
        first.addprevious(second)
    elif kind == "unknown_element":
        parent = rng.choice(elements)
        namespace = etree.QName(parent).namespace
        tag = f"{{{namespace}}}notDeclared" if namespace else "notDeclared"
        parent.insert(rng.randint(0, len(parent)), etree.Element(tag))
    elif kind in {"drop_attribute", "outside_enumeration", "wrong_value", "fixed_value"}:
        attributes = [site for site in generated.sites if site.name]
        if kind == "drop_attribute":
            sites = [site for site in attributes if site.required] or attributes
        elif kind == "outside_enumeration":
            sites = [site for site in generated.sites if _enumerated(site.spec)]
        elif kind == "fixed_value":
            sites = [site for site in generated.sites if site.fixed is not None]
        else:
            sites = [site for site in generated.sites if _builtin(site.spec) in _WRONG]
        if not sites:
            return None
        site = rng.choice(sites)
        element = elements[site.element]
        name = site.name
        if name.startswith("xml:"):
            name = f"{{{XML_NS}}}{name[4:]}"
        value = {
            "outside_enumeration": "notInTheEnumeration",
            "fixed_value": "0" if site.fixed == "true" else "other",
        }.get(kind) or _WRONG.get(_builtin(site.spec) or "", "")
        if kind == "drop_attribute":
            element.attrib.pop(name, None)
        elif name:
            element.set(name, value)
        elif len(element) == 0:
            element.text = value
        else:
            return None
    elif kind == "duplicate_id":
        with_id = [element for element in elements if element.get("ID") is not None]
        if len(with_id) < 2:
            return None
        first, second = rng.sample(with_id, 2)
        second.set("ID", first.get("ID", ""))
    elif kind == "unknown_attribute":
        rng.choice(elements).set("notDeclared", "1")
    else:
        return None
    return etree.tostring(root, encoding="unicode")


def decorate(text: str, rng: random.Random) -> str:
    """Return the document with what a content model does not see.

    That is comments, processing instructions, CDATA sections, white space
    around attribute values and ``xsi:schemaLocation``.
    """
    root = etree.fromstring(text.encode())
    for element in list(root.iter(etree.Element)):
        roll = rng.random()
        if roll < 0.04:
            element.insert(0, etree.Comment(" a comment "))
        elif roll < 0.06:
            element.append(etree.ProcessingInstruction("app", "data"))
        if element.text and not len(element) and "]]>" not in element.text and roll > 0.93:
            element.text = etree.CDATA(element.text)
        for name, value in list(element.attrib.items()):
            if rng.random() < 0.04:
                element.set(name, rng.choice([" ", "\t", "  "]) + value + rng.choice(["", " "]))
    if rng.random() < 0.3:
        namespace = etree.QName(root).namespace or ""
        root.set(f"{{{XSI_NS}}}schemaLocation", f"{namespace} schema.xsd")
    return etree.tostring(root, encoding="unicode")


def _enumerated(spec: Any) -> bool:
    return isinstance(spec, dict) and ("enumeration" in spec or "enum" in spec)


def _builtin(spec: Any) -> str | None:
    """Return the built-in type a simple type is, if it is one."""
    if isinstance(spec, str) and spec.startswith("xs:"):
        return spec[3:]
    return None


# --- The gate -------------------------------------------------------------------------------


@dataclass
class Report:
    """What the gate found."""

    documents: int = 0
    by_flavor: collections.Counter[str] = field(default_factory=collections.Counter)
    lxml_valid: int = 0
    lxml_invalid: int = 0
    agree: int = 0
    disagree: list[dict[str, Any]] = field(default_factory=list)
    unsupported: collections.Counter[str] = field(default_factory=collections.Counter)
    invalid_answered: int = 0
    same_first_line: int = 0
    mutations: collections.Counter[str] = field(default_factory=collections.Counter)
    ir_checked: int = 0
    ir_differences: list[str] = field(default_factory=list)
    seconds: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "documents": self.documents,
            "by_flavor": dict(self.by_flavor),
            "lxml_valid": self.lxml_valid,
            "lxml_invalid": self.lxml_invalid,
            "agree": self.agree,
            "disagree": self.disagree,
            "unsupported": dict(self.unsupported),
            "invalid_answered": self.invalid_answered,
            "same_first_line": self.same_first_line,
            "mutations": dict(self.mutations),
            "ir_checked": self.ir_checked,
            "ir_differences": self.ir_differences,
            "seconds": round(self.seconds, 1),
        }


def documents(count: int, seed: int, folder: Path) -> Iterator[tuple[Path, str, str]]:
    """Write ``count`` generated documents, half of them mutated; yield (path, flavor, how).

    The flavors take turns; ``how`` is ``generated`` or the mutation's kind.
    """
    from ddigraph.validation import validate

    rng = random.Random(seed)
    flavors = list(ROOTS)
    generators = {
        flavor: Generator(flavor, random.Random(seed + at)) for at, flavor in enumerate(flavors)
    }
    for number in range(count):
        flavor = flavors[number % len(flavors)]
        generated = generators[flavor].document()
        path = folder / f"{flavor}-{number:05d}.xml"
        how = "generated"
        text = generated.text
        if rng.random() < 0.5:
            text, how = decorate(text, rng), "decorated"
        if number % 2:
            # The invalid half: a mutation lxml finds invalid.
            for attempt in range(10):
                kind = MUTATIONS[(number // 2 + attempt) % len(MUTATIONS)]
                mutated = mutate(generated, text, kind, rng)
                if mutated is None:
                    continue
                path.write_text(mutated, encoding="utf-8")
                if not validate(path, flavor=flavor).valid:
                    text, how = mutated, kind
                    break
        elif rng.random() < 0.5:
            # A mutation lxml still finds valid, as dropping an optional child is.
            kind = rng.choice(MUTATIONS[:4])
            mutated = mutate(generated, text, kind, rng)
            if mutated is not None:
                path.write_text(mutated, encoding="utf-8")
                if validate(path, flavor=flavor).valid:
                    text, how = mutated, f"harmless {kind}"
        path.write_text(text, encoding="utf-8")
        yield path, flavor, how


def check(paths: Iterator[tuple[Path, str, str]], *, ir: bool = True) -> Report:
    """Compare the automaton's verdicts with lxml's on each document."""
    from ddigraph.conform import _engine_diff, _engine_read
    from ddigraph.ir._rust import core
    from ddigraph.validation import validate

    report = Report()
    started = time.perf_counter()
    for path, flavor, how in paths:
        report.documents += 1
        report.by_flavor[flavor] += 1
        expected = validate(path, flavor=flavor)
        status, line, message = core().validate(str(path), flavor)
        if expected.valid:
            report.lxml_valid += 1
        else:
            report.lxml_invalid += 1
        report.mutations[f"{how} ({'valid' if expected.valid else 'invalid'})"] += 1
        if status == "unsupported":
            report.unsupported[_reason(message)] += 1
        elif (status == "valid") == expected.valid:
            report.agree += 1
            if status == "invalid":
                report.invalid_answered += 1
                if expected.issues and expected.issues[0].line == line:
                    report.same_first_line += 1
        else:
            report.disagree.append(
                {
                    "path": path.name,
                    "how": how,
                    "lxml": str(expected.issues[0]) if expected.issues else "valid",
                    "rust": f"{status} line {line}: {message}",
                }
            )
        if ir and expected.valid:
            report.ir_checked += 1
            report.ir_differences += _ir_differences(path, flavor, _engine_read, _engine_diff)
    report.seconds = time.perf_counter() - started
    return report


def _reason(message: str) -> str:
    """Return an unsupported reason without the element it names."""
    words = message.split(" ")
    return " ".join(word if "{" not in word else "<element>" for word in words)


def _ir_differences(path: Path, flavor: str, read: Any, differ: Any) -> list[str]:
    """List how the validating parse and the lxml engine's IR differ from the engine's."""
    from ddigraph.ir._rust import core

    ddigraph_core = core()
    options = {
        "dataset_id": path.stem,
        "dataset_name": None,
        "chunk_size": 200,
        "resolve": "exact",
        "huge_tree": False,
        "memory_limit": 256 * 1024 * 1024,
    }
    found: list[str] = []
    try:
        plain = ddigraph_core.parse(str(path), flavor, **options)
        checked = ddigraph_core.parse(str(path), flavor, validate=True, **options)
        if (list(plain[0]), plain[1]) != (list(checked[0]), checked[1]):
            found.append(f"{path.name}: the validating parse gives other chunks")
    except ValueError as exc:
        try:
            ddigraph_core.parse(str(path), flavor, validate=True, **options)
            found.append(f"{path.name}: only the plain parse raised {exc}")
        except ValueError as other:
            if str(other) != str(exc):
                found.append(f"{path.name}: the parses raised {exc} and {other}")
    expected = read("lxml", path, flavor, "exact", 200)
    actual = read("rust", path, flavor, "exact", 200)
    found += [f"{path.name}: {difference}" for difference in differ(expected, actual, 200)]
    return found


def corpus() -> Iterator[tuple[Path, str, str]]:
    """Yield the fixtures the automaton has a flavor for."""
    from ddigraph.ir.detect import detect_ddi_format

    for path in sorted(FIXTURES.rglob("*.xml")):
        try:
            flavor = detect_ddi_format(str(path))
        except ValueError:
            continue
        if flavor in ROOTS:
            yield path, flavor, "fixture"


def run(count: int, seed: int = 2026, *, ir: bool = True) -> Report:
    """Run the gate on the fixtures and ``count`` generated documents."""
    with tempfile.TemporaryDirectory() as folder:

        def every() -> Iterator[tuple[Path, str, str]]:
            yield from corpus()
            yield from documents(count, seed, Path(folder))

        return check(every(), ir=ir)


@pytest.mark.slow
def test_the_automaton_agrees_with_lxml_on_5000_documents() -> None:
    pytest.importorskip("ddigraph_core")
    report = run(5000)
    assert report.disagree == []
    assert report.ir_differences == []
    assert report.lxml_invalid >= 2000


def main(argv: list[str] | None = None) -> int:
    """Run the gate and print its numbers."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--documents", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--no-ir", action="store_true", help="skip the IR checks")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = run(args.documents, args.seed, ir=not args.no_ir)
    found = report.as_dict()
    if args.json:
        print(json.dumps(found, indent=2))
    else:
        for key, value in found.items():
            if key == "disagree":
                print(f"disagree: {len(value)}")
                for each in value[:20]:
                    print(f"  {each}")
            elif key == "ir_differences":
                print(f"ir_differences: {len(value)}")
                for each in value[:20]:
                    print(f"  {each}")
            else:
                print(f"{key}: {value}")
    return 1 if report.disagree or report.ir_differences else 0


if __name__ == "__main__":
    raise SystemExit(main())
