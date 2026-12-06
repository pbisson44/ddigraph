"""The SPARQL compiler: a query over the graph the RDF and Oxigraph lenses write.

It follows :mod:`ddigraph.lens.rdf`'s mapping:

* a node is a subject with a ``ddigraph:key``, and a label its project
  class (``rdf:type``);
* a relationship is the lens's ``rdf:Statement`` under
  ``urn:ddigraph:relationship:``, so an edge pattern matches each
  relationship once, as the other engines do, and a reach follows the plain
  triples of the project predicate;
* a property is its predicate (:func:`ddigraph.lens.rdf.predicate`), and
  ``label`` and ``description`` are read under both of the predicates the
  lens may put them under. A text property has one literal per language
  there; the query reads the primary one, as the other engines do: the
  plain literal if there is one, or else the one whose tag sorts first,
  without regard to case. The lists that hold its other languages have no
  predicate: one exists when the text has a second literal. Nor do the
  lists of a node's user IDs: they exist when the node has a
  ``ddigraph:userId``;
* a membership is a ``ddigraph:Membership``.

SPARQL has no parameters, so each literal is written into the text, with
every character that could end or change it escaped.

A missing property is an unbound variable, and SPARQL's error is the
unknown of SQL; but ``rdflib`` gives an error for ``error && false``,
where SPARQL gives false. So each filter is written as two tests that
never fail, "it is true" and "it is false", and the query keeps the rows
where the first holds.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

from ddigraph.ir.model import (
    TRANSLATION_LANGS_SUFFIX,
    TRANSLATIONS_SUFFIX,
    USER_ID_TYPES,
    USER_IDS,
)
from ddigraph.lens.rdf import (
    DATASET as MEMBERSHIP_DATASET,
    KEY,
    MEMBER,
    STATEMENT_PREFIX,
    USER_ID,
    predicate,
)
from ddigraph.query.model import (
    And,
    Compare,
    Count,
    EdgePattern,
    Exists,
    Filter,
    In,
    Key,
    Lang,
    Missing,
    NodePattern,
    Not,
    Or,
    Prop,
    Query,
    Scalar,
    Term,
)
from ddigraph.rdf import vocabulary
from ddigraph.schema._generated.model import LABELS

#: A label whose nodes take the SKOS labelling predicates.
_SKOS_LABEL = next(
    label for labels in LABELS.values() for label in labels if vocabulary.is_skos_typed(label)
)

#: The prefixes a query may use: the vocabulary's, and ``rdf``.
_PREFIXES = {**vocabulary.PREFIXES, "rdf": vocabulary.RDF}

#: A filter's operator -> SPARQL's.
_OPERATORS = {"==": "=", "!=": "!=", "<": "<", "<=": "<=", ">": ">", ">=": ">="}

#: A local name a prefixed name can show as it is.
_LOCAL = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")


def to_sparql(query: Query) -> str:
    """Return a query as SPARQL text, for the RDF and Oxigraph lenses' graphs.

    A text property is returned as two columns, ``STR`` of it and its
    ``LANG``, which is empty when it has none. When every returned term is a
    property, a last column ``(1 AS ?_row)`` follows: ``rdflib`` drops a row
    whose every column is unbound. A reach edge is a test that a
    walk of each length of its range joins the two nodes: ``p``, ``p/p``...,
    over the plain triples.

    Args:
        query: The query.

    Returns:
        The text.
    """
    names = _Names()
    lines: list[str] = []
    for item in query.match:
        if isinstance(item, NodePattern):
            node = f"?{item.var}"
            key = names.key(item.var)
            lines.append(f"{node} {names.iri(KEY)} {key} .")
            if item.label:
                lines.append(f"{node} a {names.iri(vocabulary.project_class_iri(item.label))} .")
            if query.dataset_id is not None:
                membership = (
                    f"?_m_{item.var} {names.iri(MEMBER)} {node} ; "
                    f"{names.iri(MEMBERSHIP_DATASET)} {_string(query.dataset_id)}"
                )
                dataset_key = _string(query.dataset_key() or "")
                lines.append(f"FILTER({key} = {dataset_key} || EXISTS {{ {membership} }})")
        elif item.hops is None:
            statement = names.edge()
            lines.append(
                f"{statement} {names.iri(vocabulary.RDF + 'subject')} ?{item.start} ; "
                f"{names.iri(vocabulary.RDF + 'predicate')} {_predicate(item, names)} ; "
                f"{names.iri(vocabulary.RDF + 'object')} ?{item.end} ."
            )
            lines.append(f"FILTER(STRSTARTS(STR({statement}), {_string(STATEMENT_PREFIX)}))")
        else:
            lines.append(_walks(item, names))
    lines.extend(_optional(query, names))
    if query.where is not None:
        lines.append(f"FILTER({_true(query.where, query, names)})")

    selected = " ".join(_selected(term, query, names) for term in query.returns)
    if not any(isinstance(term, (Key, Count)) for term in query.returns):
        selected += " (1 AS ?_row)"  # rdflib drops a row whose every column is unbound
    text = [f"PREFIX {prefix}: <{iri}>" for prefix, iri in sorted(names.prefixes.items())]
    text.append(f"SELECT {'DISTINCT ' if query.distinct else ''}{selected}")
    text.append("WHERE {")
    text.extend(f"  {line}" for line in lines)
    text.append("}")
    if query.order_by:
        text.append("ORDER BY " + " ".join(_order(query, names)))
    if query.limit is not None:
        text.append(f"LIMIT {query.limit}")
    return "\n".join(text)


def _optional(query: Query, names: _Names) -> Iterator[str]:
    """Yield an ``OPTIONAL`` that binds each property the query reads, the first time."""
    for term in [*query.returns, *_terms(query.where)]:
        if isinstance(term, Prop) and (
            _translated(term.name) is not None or term.name in (USER_IDS, USER_ID_TYPES)
        ):
            continue  # read with EXISTS: see _known
        if isinstance(term, (Prop, Lang)) and (term.var, term.name) not in names.properties:
            name = names.prop(term)
            path = "|".join(names.iri(iri) for iri in _predicates(term.name))
            if isinstance(term, Lang) or query.kind(term) == "text":
                yield f"OPTIONAL {{ {_primary(term.var, path, name)} }}"
            else:
                yield f"OPTIONAL {{ ?{term.var} {path} {name} }}"


def _order(query: Query, names: _Names) -> Iterator[str]:
    """Yield the keys of the query's ``ORDER BY``: a missing value last, a text by its language."""
    for order in query.order_by:
        direction = "DESC" if order.descending else "ASC"
        column = names.column(order.term, query)
        if not isinstance(order.term, (Key, Count)):
            yield f"ASC(!BOUND({column}))"
        yield f"{direction}({column})"
        if query.kind(order.term) == "text":
            language = names.column(order.term, query, lang=True)
            yield f'{direction}(LCASE(COALESCE({language}, "")))'
            yield f'{direction}(COALESCE({language}, ""))'


class _Names:
    """The names a compiled query uses: its variables, and the prefixes of its IRIs."""

    def __init__(self) -> None:
        self.properties: dict[tuple[str, str], str] = {}
        self.prefixes: dict[str, str] = {}
        self.edges = 0
        self.locals = 0

    def key(self, var: str) -> str:
        """Return the variable of a node's key."""
        return f"?_k_{var}"

    def edge(self) -> str:
        """Return the variable of the next relationship statement."""
        self.edges += 1
        return f"?_e{self.edges - 1}"

    def local(self) -> str:
        """Return a new variable that only an EXISTS test uses."""
        self.locals += 1
        return f"?_x{self.locals - 1}"

    def prop(self, term: Prop | Lang) -> str:
        """Return the variable of a node's property, naming it on first use."""
        found = (term.var, term.name)
        if found not in self.properties:
            self.properties[found] = f"?_p{len(self.properties)}"
        return self.properties[found]

    def column(self, term: Term, query: Query, *, lang: bool = False) -> str:
        """Return the variable that holds a returned term's column."""
        if isinstance(term, Count):
            return "?_count"
        if isinstance(term, Key):
            return self.key(term.var)
        name = self.prop(term)
        if query.kind(term) == "text":
            return f"?_{'l' if lang else 't'}{name[3:]}"
        return name

    def iri(self, iri: str) -> str:
        """Return an IRI as a prefixed name when a prefix of the vocabulary covers it."""
        for prefix, namespace in _PREFIXES.items():
            local = iri[len(namespace) :]
            if iri.startswith(namespace) and _LOCAL.fullmatch(local):
                self.prefixes[prefix] = namespace
                return f"{prefix}:{local}"
        return f"<{iri}>"


def _predicates(name: str) -> list[str]:
    """Return the predicates a node's property may be under, one or two (SKOS labelling)."""
    return list(dict.fromkeys([predicate(name), predicate(name, _SKOS_LABEL)]))


def _primary(var: str, path: str, name: str) -> str:
    """Return the pattern that binds ``name`` to the primary literal of a text property.

    No other literal of the property comes before it: one with no language
    comes first, then the others by tag, without regard to case
    (:func:`ddigraph.ir.model.language_order`).
    """
    other = f"?_o{name[3:]}"
    before = (
        f'LANG({name}) != "" && (LANG({other}) = "" || LCASE(LANG({other})) < LCASE(LANG({name})))'
    )
    return (
        f"?{var} {path} {name} . FILTER NOT EXISTS {{ ?{var} {path} {other} . FILTER({before}) }}"
    )


def _translated(name: str) -> str | None:
    """Return the text property whose other languages a list holds, or None for any other."""
    for suffix in (TRANSLATIONS_SUFFIX, TRANSLATION_LANGS_SUFFIX):
        if name.endswith(suffix):
            return name.removesuffix(suffix)
    return None


def _predicate(item: EdgePattern, names: _Names) -> str:
    return names.iri(vocabulary.project_predicate_iri(item.type))


def _walks(item: EdgePattern, names: _Names) -> str:
    """Return a test that a walk of each length of a reach's range joins its ends."""
    assert item.hops is not None
    low, high = item.hops
    step = _predicate(item, names)
    paths = [
        f"{{ ?{item.start} {'/'.join([step] * n)} ?{item.end} }}" for n in range(low, high + 1)
    ]
    return f"FILTER EXISTS {{ {' UNION '.join(paths)} }}"


def _terms(where: Filter | None) -> list[Prop | Lang]:
    """Return the properties and languages a filter reads, in order."""
    if where is None:
        return []
    if isinstance(where, (And, Or)):
        return [term for item in where.items for term in _terms(item)]
    if isinstance(where, Not):
        return _terms(where.item)
    return [where.term]


def _selected(term: Term, query: Query, names: _Names) -> str:
    """Return a returned term's columns in the SELECT clause."""
    if isinstance(term, Count):
        return "(COUNT(*) AS ?_count)"
    column = names.column(term, query)
    if isinstance(term, Key) or query.kind(term) != "text":
        return column
    value = names.prop(term)
    return f"(STR({value}) AS {column}) (LANG({value}) AS {names.column(term, query, lang=True)})"


def _true(where: Filter, query: Query, names: _Names) -> str:
    """Return a test, which never fails, that a filter is true."""
    if isinstance(where, (And, Or)):
        joiner = " && " if isinstance(where, And) else " || "
        return "(" + joiner.join(_true(item, query, names) for item in where.items) + ")"
    if isinstance(where, Not):
        return _false(where.item, query, names)
    known = _known(where.term, names)
    if isinstance(where, Exists):
        return known
    if isinstance(where, Missing):
        return f"!{known}"
    return f"({known} && COALESCE({_comparison(where, query, names)}, false))"


def _false(where: Filter, query: Query, names: _Names) -> str:
    """Return a test, which never fails, that a filter is false."""
    if isinstance(where, (And, Or)):
        joiner = " || " if isinstance(where, And) else " && "
        return "(" + joiner.join(_false(item, query, names) for item in where.items) + ")"
    if isinstance(where, Not):
        return _true(where.item, query, names)
    known = _known(where.term, names)
    if isinstance(where, Exists):
        return f"!{known}"
    if isinstance(where, Missing):
        return known
    return f"({known} && COALESCE(!({_comparison(where, query, names)}), false))"


def _known(term: Prop | Lang, names: _Names) -> str:
    """Return a test, which never fails, that a property or a language is there.

    A text's translations are there when the text has a second literal, and
    a node's user IDs when it links one.
    """
    if isinstance(term, Prop) and term.name in (USER_IDS, USER_ID_TYPES):
        return f"EXISTS {{ ?{term.var} {names.iri(USER_ID)} {names.local()} }}"
    text = _translated(term.name)
    if isinstance(term, Prop) and text is not None:
        path = "|".join(names.iri(iri) for iri in _predicates(text))
        one, other = names.local(), names.local()
        return (
            f"EXISTS {{ ?{term.var} {path} {one} , {other} . FILTER(!sameTerm({one}, {other})) }}"
        )
    value = names.prop(term)
    if isinstance(term, Lang):
        return f'(COALESCE(LANG({value}), "") != "")'
    return f"BOUND({value})"


def _comparison(where: Compare | In, query: Query, names: _Names) -> str:
    """Return the comparison of a filter, for a node that has the property or language."""
    value = names.prop(where.term)
    if isinstance(where.term, Lang):
        value = f"LCASE(LANG({value}))"
    elif query.kind(where.term) == "text":
        value = f"STR({value})"
    if isinstance(where, In):
        listed = ", ".join(_literal(where.term, item) for item in where.values)
        return f"{value} IN ({listed})"
    return f"{value} {_OPERATORS[where.op]} {_literal(where.term, where.value)}"


def _literal(term: Prop | Lang, literal: Scalar) -> str:
    """Return a literal as SPARQL text: a language in lower case.

    An int is typed, as Oxigraph reads the bare -9223372036854775808 as an error.
    """
    if isinstance(literal, bool):
        return "true" if literal else "false"
    if isinstance(literal, int):
        return f'"{literal}"^^<{vocabulary.XSD}integer>'
    if isinstance(literal, float):
        return f'"{literal!r}"^^<{vocabulary.XSD}double>'
    return _string(literal.lower() if isinstance(term, Lang) else literal)


def _string(value: str) -> str:
    r"""Return a string as a SPARQL string literal.

    ``"``, ``\``, line ends and tabs are escaped. A ``u`` or ``U`` right after
    a ``\`` is written ``\U00000075`` or ``\U00000055``: a parser that reads
    ``\u`` escapes before it reads the text, as SPARQL 1.1 allows, would
    otherwise read the escaped ``\`` and that letter as the start of one. The
    escape has eight digits, the most one may have, so no hex digit after it
    can be read as part of it (``rdflib`` would read ``u`` and the next
    four as one).
    """
    escaped = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t"}
    out = []
    for at, char in enumerate(value):
        if char in "uU" and at and value[at - 1] == "\\":
            out.append(f"\\U{ord(char):08X}")
        else:
            out.append(escaped.get(char, char))
    return '"' + "".join(out) + '"'


__all__ = ["to_sparql"]
