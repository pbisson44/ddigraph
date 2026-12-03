//! The DDI Codebook 2.x frontend: what `ddigraph.ir.codebook` does.
//!
//! An element is a node when its tag has a label in the tables, when its tag
//! ends in `construct` (a `ControlConstruct`), or else when it has an `ID`
//! and is not the root: a `DDIGenericIdentifiable`. A node with an `ID` is
//! scoped to the dataset; one without is derived from its parent: the
//! nearest enclosing node that is not generic, or the Dataset node. The
//! Dataset node stands for the root.
//!
//! The file is read at each element's end event, as lxml's `iterparse` gives
//! them, once the tree holds the whole 32 KB read that ended it, as lxml's
//! tree does: a node is read with every node inside it, parents first; a
//! generic element takes its place in document order before what is inside
//! it, but is read at its own end, as nothing hangs off it. What is read is
//! freed as the lxml frontend frees it, so the lines lxml gives past line
//! 65,535 are the engine's too. References are resolved by the labels they
//! join ([`Stream::settle_by_labels`]).

use std::collections::{HashMap, HashSet};
use std::path::Path;

use crate::model::{Map, Relationship, Text, Value, is_py_space, language_tag};
use crate::stream::{Allowed, Reference, Stream, Verdict};
use crate::tables::{CODEBOOK, Held, LABELS, NODE_PROPERTIES, RELATIONSHIPS, Source};
use crate::tree::Tree;
use crate::urn::{self, Identity};
use crate::validate;
use crate::xml::{self, Document, Event, Events, Oversized, Reader};
use crate::{Error, Options, Parsed};

/// The spec flavor of a Codebook file's nodes.
const FLAVOR: &str = "codebook";

/// The label of an element whose tag ends in `construct` and has no label.
const CONSTRUCT: &str = "ControlConstruct";

/// A node, as the nodes inside it and its references see it (`codebook._End`
/// and `codebook._Parent`): its key, label and identity, and its claim.
#[derive(Clone, Debug)]
struct Node {
    key: String,
    label: &'static str,
    identity: Identity,
    claim: usize,
}

/// The next ordinal of a derived identity, by the claim of its parent (None
/// for the Dataset), its role and its content hash.
type Ordinals = HashMap<(Option<usize>, &'static str, String), u64>;

/// The next ordinal of an ordered link, by the claim of its start and its type.
type Positions = HashMap<(usize, &'static str), u64>;

/// What reading a Codebook file needs, and what it keeps as it reads.
struct Codebook {
    /// The file's path, as Python writes it in messages.
    path: String,
    dataset_id: String,
    dataset_key: String,
    /// The relationship types whose edges carry an ordinal.
    ordered: HashSet<&'static str>,
    /// The relationship type from a node of each label to the Dataset.
    to_dataset: HashMap<&'static str, &'static str>,
    /// The relationship type from the Dataset to a node of each label.
    from_dataset: HashMap<&'static str, &'static str>,
    /// The place in document order of each generic element around the one
    /// read now, by its place in the tree: it comes first, but is read at its
    /// own end.
    places: HashMap<usize, u64>,
    /// The ordinals of derived identities whose parent is the Dataset.
    top_ordinals: Ordinals,
}

/// Return the labels a spec end names, as `codebook._spec_ends` does.
fn spec_ends(ends: &[&'static str]) -> Vec<&'static str> {
    let codebook = LABELS
        .iter()
        .find(|(flavor, _)| *flavor == FLAVOR)
        .map_or(&[][..], |(_, labels)| labels);
    let mut found = Vec::new();
    for end in ends {
        let (flavor, label) = end.split_once('.').unwrap_or((end, ""));
        match flavor {
            "system" => found.push(label),
            FLAVOR if label.is_empty() => found.extend(codebook.iter().copied()),
            FLAVOR => found.push(label),
            _ => {}
        }
    }
    found
}

/// Return every (type, start label, end label) the spec allows a Codebook
/// edge, `IN_DATASET` aside (`codebook._ALLOWED`).
fn allowed() -> Vec<(&'static str, &'static str, &'static str)> {
    let mut triples = Vec::new();
    for rel in RELATIONSHIPS.iter().filter(|rel| rel.name != "IN_DATASET") {
        for start in spec_ends(rel.start) {
            for end in spec_ends(rel.end) {
                triples.push((rel.name, start, end));
            }
        }
    }
    triples
}

/// Read a DDI Codebook file as IR chunks.
///
/// # Errors
///
/// The errors of the XML reader, and [`Error::Refused`] for an identity with
/// an empty component or, under `Resolve::Fail`, a reference that is not
/// resolved.
/// With `check`, the validator reads each event too.
pub fn read(
    data: Vec<u8>,
    path: &Path,
    options: &Options,
    check: Option<&validate::Shared>,
) -> Result<Parsed, Error> {
    let native = path.to_string_lossy().into_owned();
    let source = if cfg!(windows) {
        native.replace('\\', "/")
    } else {
        native.clone()
    };
    let mut stream = Stream::new(&source, FLAVOR, options)?;
    let triples = allowed();
    let pick = |at: usize, other: usize| -> HashMap<&'static str, &'static str> {
        let pairs = triples.iter().map(|triple| [triple.0, triple.1, triple.2]);
        pairs
            .filter(|triple| triple[at] == "Dataset")
            .map(|triple| (triple[other], triple[0]))
            .collect()
    };
    let mut codebook = Codebook {
        path: native,
        dataset_id: options.dataset_id.clone(),
        dataset_key: stream.dataset_key().to_string(),
        ordered: RELATIONSHIPS
            .iter()
            .filter(|rel| rel.ordered)
            .map(|rel| rel.name)
            .collect(),
        to_dataset: pick(2, 1),
        from_dataset: pick(1, 2),
        places: HashMap::new(),
        top_ordinals: HashMap::new(),
    };
    stream.settle_by_labels(Allowed::new(triples));
    let document = xml::decode(&codebook.path, data)?;
    // What stops the reading is raised once the kept elements read before it are.
    let error = codebook
        .elements(&mut stream, &document, options.huge_tree, check)
        .err();
    drop(document);
    stream.finish(error)
}

/// Return the label of a tag, lowercased, that has one in the tables.
fn tag_label(tag: &str) -> Option<&'static str> {
    let labels = CODEBOOK.labels;
    labels
        .binary_search_by(|entry| entry.0.cmp(tag))
        .ok()
        .map(|at| labels[at].1)
}

/// Return the label of an element's node, or None when it is not a node (`codebook._label`).
fn label(tree: &Tree, at: usize) -> Option<&'static str> {
    let tag = tree.elements[at].name.to_lowercase();
    if let Some(label) = tag_label(&tag) {
        return Some(label);
    }
    if tag.ends_with("construct") {
        return Some(CONSTRUCT);
    }
    let generic = tree.get(at, "ID").is_some() && tree.elements[at].parent.is_some();
    generic.then_some(CODEBOOK.generic)
}

/// Return whether a node of `label` is the parent of the nodes inside it.
fn is_parent(label: Option<&str>) -> bool {
    label.is_some_and(|label| label != CODEBOOK.generic)
}

/// Return the ancestors of an element, the nearest first.
fn ancestors(tree: &Tree, at: usize) -> Vec<usize> {
    let mut found = Vec::new();
    let mut parent = tree.elements[at].parent;
    while let Some(at) = parent {
        found.push(at);
        parent = tree.elements[at].parent;
    }
    found
}

/// Return an attribute's value, if it is not empty, as Python reads `get(...) or ...`.
fn truthy<'t>(tree: &'t Tree, at: usize, name: &str) -> Option<&'t str> {
    tree.get(at, name).filter(|value| !value.is_empty())
}

/// Return an element's `ID`, or else its `id`, if either is not empty.
fn local_id(tree: &Tree, at: usize) -> Option<&str> {
    truthy(tree, at, "ID").or_else(|| truthy(tree, at, "id"))
}

/// Return the elements an ElementPath finds from the element at `at`, in
/// any namespace, as lxml's `iterfind` gives them.
fn find(tree: &Tree, at: usize, steps: &[(&str, bool)]) -> Vec<usize> {
    let mut found = vec![at];
    for &(name, descendant) in steps {
        let mut next = Vec::new();
        for at in found {
            if descendant {
                let inside = tree.descendants(at).into_iter().skip(1);
                next.extend(inside.filter(|&inner| tree.elements[inner].name == name));
            } else {
                let children = tree.elements[at].children();
                next.extend(children.filter(|&child| tree.elements[child].name == name));
            }
        }
        found = next;
    }
    found
}

/// Return the first value `sources` find, with the element it came from (`codebook._first`).
fn first(tree: &Tree, at: usize, sources: &[Source]) -> Option<(String, usize)> {
    for source in sources {
        match source {
            Source::Tag => return Some((tree.elements[at].name.clone(), at)),
            Source::Attribute(name) => {
                if let Some(value) = truthy(tree, at, name) {
                    return Some((value.to_string(), at));
                }
            }
            Source::Text => {
                if let Some(text) = tree.text_of(Some(at)) {
                    return Some((text.to_string(), at));
                }
            }
            Source::Path(steps) => {
                for target in find(tree, at, steps) {
                    if let Some(text) = tree.text_of(Some(target)) {
                        return Some((text.to_string(), target));
                    }
                }
            }
        }
    }
    None
}

/// Return the text of the element or the first element inside it named
/// `name` that has text (`parsing.get_child_text`, recursive).
fn inner_text<'t>(tree: &'t Tree, at: usize, name: &str) -> Option<&'t str> {
    tree.descendants(at)
        .into_iter()
        .filter(|&inner| tree.elements[inner].name == name)
        .find_map(|inner| tree.text_of(Some(inner)))
}

/// Return the value of a reference element (`parsing.extract_reference_value`).
fn reference_value(tree: &Tree, at: usize) -> Option<String> {
    if let Some(urn) = inner_text(tree, at, "URN") {
        return Some(urn.to_string());
    }
    let parts: Vec<&str> = ["Agency", "ID", "Version"]
        .iter()
        .filter_map(|name| inner_text(tree, at, name))
        .collect();
    if !parts.is_empty() {
        return Some(parts.join(":"));
    }
    tree.text_of(Some(at)).map(str::to_string)
}

/// Return the value of the element and of every element inside it whose
/// name `matches`, when it has one (`codebook._reference_values`).
fn reference_values(tree: &Tree, at: usize, matches: impl Fn(&str) -> bool) -> Vec<String> {
    tree.descendants(at)
        .into_iter()
        .filter(|&inner| matches(&tree.elements[inner].name))
        .filter_map(|inner| reference_value(tree, inner))
        .collect()
}

/// Return the IDs of an `IDREFS` attribute, split as Python's `str.split` does.
fn split(value: Option<&str>) -> Vec<String> {
    value
        .unwrap_or("")
        .split(is_py_space)
        .filter(|id| !id.is_empty())
        .map(str::to_string)
        .collect()
}

/// Return attribute `name`, or else `other`, of each element at `path` (`codebook._attributes`).
fn attributes(tree: &Tree, at: usize, path: &str, name: &str, other: &str) -> Vec<String> {
    find(tree, at, &[(path, true)])
        .into_iter()
        .filter_map(|target| truthy(tree, target, name).or_else(|| truthy(tree, target, other)))
        .map(str::to_string)
        .collect()
}

/// Return the IDs an element refers to (`codebook._references`): the
/// relationship type, the label its end must have, and the IDs in document
/// order; None when the label refers to nothing by ID.
fn references(
    tree: &Tree,
    at: usize,
    label: &str,
) -> Option<(&'static str, &'static str, Vec<String>)> {
    let first_value = |sources: &[Source]| first(tree, at, sources).map(|(value, _)| value);
    match label {
        "Variable" => {
            let locations = find(tree, at, &[("location", false)]);
            let fileid = [Source::Attribute("fileid"), Source::Attribute("FILEID")];
            let ids = locations
                .into_iter()
                .filter_map(|location| first(tree, location, &fileid).map(|(value, _)| value))
                .collect();
            Some(("IN_FILE", "DataFile", ids))
        }
        "VarGroup" => {
            let mut ids = split(tree.get(at, "var"));
            ids.extend(attributes(tree, at, "varRef", "IDREF", "idref"));
            ids.extend(attributes(tree, at, "var", "ID", "id"));
            Some(("GROUPS", "Variable", ids))
        }
        "CategoryGroup" => {
            let mut ids = split(tree.get(at, "catgry"));
            ids.extend(attributes(tree, at, "catgryRef", "IDREF", "idref"));
            ids.extend(attributes(tree, at, "CategoryRef", "IDREF", "idref"));
            ids.extend(attributes(tree, at, "catgry", "ID", "id"));
            ids.extend(attributes(tree, at, "Category", "ID", "id"));
            Some(("GROUPS", "Category", ids))
        }
        "NCubeGroup" => {
            let mut ids = split(tree.get(at, "nCube"));
            for name in ["nCubeRef", "ncubeRef"] {
                let texts = find(tree, at, &[(name, true)])
                    .into_iter()
                    .filter_map(|target| tree.text_of(Some(target)).map(str::to_string));
                ids.extend(texts);
            }
            Some(("GROUPS", "NCube", ids))
        }
        _ if CODEBOOK.questions.contains(&label) => {
            let suffix = |name: &str| name.ends_with("ControlConstructReference");
            let ids = reference_values(tree, at, suffix);
            Some(("USES_CONSTRUCT", CONSTRUCT, ids))
        }
        "CollectionInstrument" => {
            let ids = match first_value(&[Source::Path(&[("ControlConstructReference", true)])]) {
                Some(value) => vec![value],
                None => {
                    let named = |name: &str| name == "ControlConstructReference";
                    reference_values(tree, at, named)
                        .into_iter()
                        .take(1)
                        .collect()
                }
            };
            Some(("USES_CONSTRUCT", CONSTRUCT, ids))
        }
        "RepresentedVariable" => {
            let concept = [
                Source::Attribute("concept"),
                Source::Path(&[("conceptRef", false)]),
            ];
            let ids = first_value(&concept).into_iter().collect();
            Some(("USES_CONCEPT", "Concept", ids))
        }
        _ => None,
    }
}

/// Return the values of a list property for an element of `label` (`codebook._LISTS`).
fn list(tree: &Tree, at: usize, label: &str, name: &str) -> Vec<String> {
    let texts = |wanted: &str| {
        tree.descendants(at)
            .into_iter()
            .filter(|&inner| tree.elements[inner].name == wanted)
            .filter_map(|inner| tree.text_of(Some(inner)).map(str::to_string))
            .collect()
    };
    match name {
        "external_references" => {
            let question = CODEBOOK.questions.contains(&label);
            reference_values(tree, at, |tag| {
                tag.ends_with("Reference")
                    && !(question && tag.ends_with("ControlConstructReference"))
            })
        }
        "external_instrument_locations" => texts("ExternalInstrumentLocation"),
        "fielded_languages" => texts("FieldedLanguages"),
        "development_results_references" => {
            reference_values(tree, at, |tag| tag == "DevelopmentResultsReference")
        }
        _ => Vec::new(),
    }
}

/// Return whether a label owns a property in the spec.
fn owns(label: &str, name: &str) -> bool {
    NODE_PROPERTIES
        .binary_search_by(|entry| (entry.0, entry.1).cmp(&(FLAVOR, label)))
        .is_ok_and(|at| {
            NODE_PROPERTIES[at]
                .2
                .iter()
                .any(|property| property.0 == name)
        })
}

impl Codebook {
    /// Read the document, element by element, and write each node to `stream`.
    fn elements(
        &mut self,
        stream: &mut Stream,
        document: &Document,
        huge_tree: bool,
        check: Option<&validate::Shared>,
    ) -> Result<(), Error> {
        let path = self.path.clone();
        let mut reader = Reader::new(&path, document, huge_tree, Events::End);
        if let Some(check) = check {
            reader.check(check);
        }
        let mut tree = Tree::default();
        // The elements that ended in the read the tree holds now, and the
        // attribute over libxml2's limit lxml refuses at each, if any.
        let mut ended: Vec<(usize, Option<Oversized>)> = Vec::new();
        let mut read = 0;
        loop {
            let event = match reader.next() {
                Ok(event) => event,
                Err(error) => {
                    self.ended(stream, &mut tree, &mut ended)?;
                    return Err(error);
                }
            };
            if event.is_none() || reader.last_read() != read {
                // lxml's tree holds the whole read before the frontend reads
                // the elements that ended in it.
                self.ended(stream, &mut tree, &mut ended)?;
                read = reader.last_read();
            }
            match event {
                None => return Ok(()),
                Some(Event::End) => {
                    let at = tree.end();
                    ended.push((at, reader.take_oversized()));
                }
                Some(event) => tree.add(event),
            }
        }
    }

    /// Read the elements that ended in the read the tree holds, in order.
    fn ended(
        &mut self,
        stream: &mut Stream,
        tree: &mut Tree,
        ended: &mut Vec<(usize, Option<Oversized>)>,
    ) -> Result<(), Error> {
        for (at, oversized) in std::mem::take(ended) {
            if let Some(oversized) = oversized {
                return Err(oversized.error(&self.path, tree.line(at)));
            }
            self.end(stream, tree, at)?;
        }
        Ok(())
    }

    /// Read an element at its end event, unless an enclosing node will (`codebook._Stream.end`).
    fn end(&mut self, stream: &mut Stream, tree: &mut Tree, at: usize) -> Result<(), Error> {
        let Some(own) = label(tree, at) else {
            return Ok(());
        };
        let around = ancestors(tree, at);
        if around
            .iter()
            .any(|&ancestor| is_parent(label(tree, ancestor)))
        {
            return Ok(());
        }
        // Every labelled ancestor is a generic element: it comes first, but is
        // read at its own end, after this one. The outermost comes first.
        let mut in_generic = false;
        for &ancestor in around.iter().rev() {
            if label(tree, ancestor) != Some(CODEBOOK.generic) {
                continue;
            }
            in_generic = true;
            if local_id(tree, ancestor).is_some() && !self.places.contains_key(&ancestor) {
                self.places.insert(ancestor, stream.place());
            }
        }
        if own == CODEBOOK.generic {
            // Nothing hangs off a generic node, and what is inside it is read.
            let place = self.places.remove(&at);
            let (mut ordinals, mut positions) = (Ordinals::new(), Positions::new());
            self.element(
                stream,
                tree,
                at,
                own,
                None,
                &mut ordinals,
                &mut positions,
                place,
            )?;
            return Ok(());
        }
        self.walk(stream, tree, at, own)?;
        // Free what is read. A generic ancestor reads its text at its own end
        // event, so inside one only the nodes already read go.
        tree.remove_before(at, |tree, node| {
            !in_generic || node.is_some_and(|child| label(tree, child).is_some())
        });
        tree.clear_element(at);
        Ok(())
    }

    /// Read a node and every node inside it, parents first, in document
    /// order (`codebook._Stream.walk`).
    fn walk(
        &mut self,
        stream: &mut Stream,
        tree: &Tree,
        root: usize,
        own: &'static str,
    ) -> Result<(), Error> {
        let mut ordinals = Ordinals::new();
        let mut positions = Positions::new();
        let mut stack: Vec<(usize, Option<&'static str>, Option<Node>)> =
            vec![(root, Some(own), None)];
        while let Some((at, found, mut parent)) = stack.pop() {
            if let Some(found) = found {
                let node = self.element(
                    stream,
                    tree,
                    at,
                    found,
                    parent.as_ref(),
                    &mut ordinals,
                    &mut positions,
                    None,
                )?;
                if is_parent(Some(found)) {
                    parent = Some(node);
                }
            }
            for child in tree.elements[at].children().rev() {
                stack.push((child, label(tree, child), parent.clone()));
            }
        }
        Ok(())
    }

    /// Write one element's node and its links (`codebook._Stream.element`).
    /// The ordinal of a derived identity counts in `ordinals`, or across the
    /// file when its parent is the Dataset.
    #[allow(clippy::too_many_arguments)]
    fn element(
        &mut self,
        stream: &mut Stream,
        tree: &Tree,
        at: usize,
        own: &'static str,
        parent: Option<&Node>,
        ordinals: &mut Ordinals,
        positions: &mut Positions,
        place: Option<u64>,
    ) -> Result<Node, Error> {
        let properties = self.properties(tree, at, own);
        let identity = match local_id(tree, at) {
            Some(local_id) => Identity::Scoped {
                dataset: self.dataset_id.clone(),
                local_id: local_id.to_string(),
            },
            None => {
                let role = CODEBOOK
                    .roles
                    .binary_search_by(|entry| entry.0.cmp(own))
                    .map_or("", |found| CODEBOOK.roles[found].1);
                let content_hash = urn::content_hash(&properties.0);
                // Counted per parent element, not per key: only the kept
                // element of a key has children that are kept.
                let slot = (parent.map(|node| node.claim), role, content_hash.clone());
                let counts = match parent {
                    None => &mut self.top_ordinals,
                    Some(_) => ordinals,
                };
                let ordinal = counts.entry(slot).or_insert(0);
                *ordinal += 1;
                Identity::Derived {
                    parent_key: parent.map_or_else(|| self.dataset_key.clone(), |p| p.key.clone()),
                    role: role.to_string(),
                    content_hash,
                    ordinal: *ordinal - 1,
                }
            }
        };
        let line = tree.line(at);
        let owner = parent.map(|node| node.claim);
        let (key, claim) =
            stream.claim_at(own, identity.clone(), properties, Some(line), owner, place)?;
        let node = Node {
            key: key.clone(),
            label: own,
            identity,
            claim,
        };
        if let Some(parent) = parent
            && let Ok(found) = CODEBOOK
                .contains
                .binary_search_by(|entry| (entry.0, entry.1).cmp(&(parent.label, own)))
        {
            let (_, _, rel_type, outward) = CODEBOOK.contains[found];
            let position = self.ordered.contains(rel_type).then(|| {
                let position = positions.entry((parent.claim, rel_type)).or_insert(0);
                *position += 1;
                *position - 1
            });
            if outward {
                // The parent's link: it ends at the node kept, even if this is a conflict.
                refer(
                    stream,
                    claim,
                    Verdict::Read,
                    rel_type,
                    parent,
                    &node,
                    position,
                    line,
                )?;
            } else {
                refer(
                    stream,
                    claim,
                    Verdict::Kept,
                    rel_type,
                    &node,
                    parent,
                    position,
                    line,
                )?;
            }
        }
        if let Some(rel_type) = self.to_dataset.get(own) {
            let edge = relationship(rel_type, key.clone(), self.dataset_key.clone());
            stream.edge(Some(claim), Verdict::Kept, edge, false);
        }
        if let Some(rel_type) = self.from_dataset.get(own) {
            let edge = relationship(rel_type, self.dataset_key.clone(), key);
            stream.edge(Some(claim), Verdict::Kept, edge, false);
        }
        if let Some((rel_type, end_label, ids)) = references(tree, at, own) {
            for (index, id) in ids.into_iter().enumerate() {
                let end = Node {
                    key: String::new(),
                    label: end_label,
                    identity: Identity::Scoped {
                        dataset: self.dataset_id.clone(),
                        local_id: id,
                    },
                    claim,
                };
                let ordinal = self.ordered.contains(rel_type).then_some(index as u64);
                refer(
                    stream,
                    claim,
                    Verdict::Kept,
                    rel_type,
                    &node,
                    &end,
                    ordinal,
                    line,
                )?;
            }
        }
        Ok(node)
    }

    /// Return the properties the spec owns for `own` that the element gives
    /// (`codebook._properties`).
    fn properties(&self, tree: &Tree, at: usize, own: &str) -> Map<Value> {
        let mut found = Map::default();
        found.set("dataset_id", Value::Str(self.dataset_id.clone()));
        if let Some(local_id) = local_id(tree, at) {
            found.set("ddi_id", Value::Str(local_id.to_string()));
        }
        let recipe = CODEBOOK
            .recipes
            .binary_search_by(|entry| entry.0.cmp(own))
            .map_or(&[][..], |entry| CODEBOOK.recipes[entry].1);
        for &(name, held, sources) in recipe {
            let Some((value, source)) = first(tree, at, sources) else {
                continue;
            };
            let value = match held {
                Held::Str => Value::Str(value),
                Held::Text => {
                    let lang = language_tag(tree.elements[source].lang.as_deref());
                    Value::Text(Text { lang, value })
                }
                Held::Untagged => Value::Text(Text { lang: None, value }),
            };
            found.set(name, value);
        }
        for name in CODEBOOK.lists {
            if owns(own, name) {
                let values = list(tree, at, own, name);
                if !values.is_empty() {
                    found.set(
                        name,
                        Value::List(values.into_iter().map(Value::Str).collect()),
                    );
                }
            }
        }
        if own == CODEBOOK.generic {
            let tag = tree.elements[at].name.to_lowercase();
            found.set("element_tag", Value::Str(tag));
        }
        found
    }
}

/// Hold a reference from `start` to `end`, which the element of claim
/// `owner` makes, if it turns out to be `need` (`codebook._Stream.refer`).
#[allow(clippy::too_many_arguments)]
fn refer(
    stream: &mut Stream,
    owner: usize,
    need: Verdict,
    rel_type: &str,
    start: &Node,
    end: &Node,
    ordinal: Option<u64>,
    line: u64,
) -> Result<(), Error> {
    let reference = Reference {
        rel_type: rel_type.to_string(),
        start: start.key.clone(),
        ordinal,
        target: end.identity.clone(),
        label: end.label.to_string(),
        line,
        tag: String::new(),
    };
    stream.hold(Some(owner), need, reference)
}

/// Return an edge of `rel_type` with no properties, ordinal or resolution.
fn relationship(rel_type: &str, start: String, end: String) -> Relationship {
    Relationship {
        rel_type: rel_type.to_string(),
        start,
        end,
        properties: Map::default(),
        ordinal: None,
        resolution: None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_tables_are_sorted_where_they_are_searched() {
        let sorted = |keys: Vec<&str>| keys.windows(2).all(|pair| pair[0] < pair[1]);
        assert!(sorted(
            CODEBOOK.labels.iter().map(|entry| entry.0).collect()
        ));
        assert!(sorted(
            CODEBOOK.recipes.iter().map(|entry| entry.0).collect()
        ));
        assert!(sorted(CODEBOOK.roles.iter().map(|entry| entry.0).collect()));
        assert!(
            CODEBOOK
                .contains
                .windows(2)
                .all(|pair| (pair[0].0, pair[0].1) < (pair[1].0, pair[1].1))
        );
    }

    #[test]
    fn the_spec_gives_each_label_one_link_to_or_from_the_dataset() {
        let triples = allowed();
        assert!(triples.contains(&("GROUPS", "VarGroup", "Variable")));
        assert!(triples.contains(&("GOVERNED_BY", "Dataset", "AccessPolicy")));
        assert!(!triples.iter().any(|triple| triple.0 == "IN_DATASET"));
    }
}
