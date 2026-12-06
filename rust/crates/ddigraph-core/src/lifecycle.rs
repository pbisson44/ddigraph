//! The DDI-Lifecycle frontend, for 3.x FragmentInstance files and the
//! experimental 4.0: what `ddigraph.ir.lifecycle` reads with a version's
//! tables (and `ddigraph.ir.lifecycle4` with 4.0's).
//!
//! Each item is a DDI URN, made of its `Agency`, `ID` and `Version`, or of
//! its DDI URN when it lacks one of them. An item is the element in a
//! `Fragment` (DDI-L 3) or a child of the `ItemContainer` root (4.0). So is
//! an element nested in an item that the spec has a label for and that has
//! an identity of its own, such as a `Code` in its `CodeList`: it is a node
//! too, and its parent `CONTAINS` it, in document order. A reference belongs
//! to the nearest node that holds it, and its tag gives its relationship
//! type; one that is not resolved ends at a stub labelled by its
//! `TypeOfObject`, or, with none, by its tag. A `TopLevelReference` is a
//! `HAS_ENTRY_POINT` edge from the Dataset node, and so is every Instrument
//! and StudyUnit. In 4.0, an element that is a copy of the object it names
//! is not looked into.

use std::collections::{HashMap, HashSet};
use std::path::Path;
use std::rc::Rc;

use crate::model::{Map, Relationship, Text, Value, language_tag, split_texts, user_id_properties};
use crate::stream::{Reference, Stream, Verdict};
use crate::tables::{LABELS, LIFECYCLE_NAMES, LifecycleTables, NODE_PROPERTIES, RELATIONSHIPS};
use crate::tree::Tree;
use crate::urn::Identity;
use crate::validate;
use crate::xml::{self, Document, Event, Events, Reader};
use crate::{Error, Options, Parsed};

/// An element waiting to be written: its place, its identity, the claim and
/// key of its parent, and its position among the parent's nested nodes.
type Pending = (usize, Identity, Option<(usize, String)>, Option<u64>);

/// What reading a file with one version's tables needs.
struct Lifecycle<'t> {
    tables: &'t LifecycleTables,
    /// The labels of the flavor.
    labels: HashSet<&'static str>,
    /// The relationship types between two nodes of the flavor.
    types: HashSet<&'static str>,
    /// The relationship types whose edges carry an ordinal.
    ordered: HashSet<&'static str>,
    /// The file's path, as Python writes it in messages.
    path: String,
    /// The key of the stream's Dataset node.
    dataset_key: String,
}

/// Read a DDI-Lifecycle file with `tables` as IR chunks.
///
/// # Errors
///
/// The errors of the XML reader, and [`Error::Refused`] for a root that is
/// not the version's (`FragmentInstance`, or `ItemContainer` for 4.0); an
/// item with no label in the spec; an item, a nested node or a reference of
/// a kept element with no identity; a reference of a kept element with no
/// relationship type in the spec, or that names the Dataset node's
/// identity; or a reference that is not resolved under `Resolve::Fail`.
///
/// With `check`, the validator reads each event too.
pub fn read(
    tables: &LifecycleTables,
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
    let flavor = [tables.flavor];
    let mut stream = Stream::new(&source, tables.flavor, options)?;
    let lifecycle = Lifecycle {
        tables,
        labels: LABELS
            .iter()
            .filter(|(name, _)| *name == tables.flavor)
            .flat_map(|(_, labels)| labels.iter().copied())
            .collect(),
        types: RELATIONSHIPS
            .iter()
            .filter(|rel| rel.start == flavor && rel.end == flavor)
            .map(|rel| rel.name)
            .collect(),
        ordered: RELATIONSHIPS
            .iter()
            .filter(|rel| rel.ordered)
            .map(|rel| rel.name)
            .collect(),
        path: native,
        dataset_key: stream.dataset_key().to_string(),
    };
    let document = xml::decode(&lifecycle.path, data)?;
    // What stops the reading is raised once the kept elements read before it are.
    let error = lifecycle
        .items(&mut stream, &document, options.huge_tree, check)
        .err();
    drop(document);
    stream.finish(error)
}

/// Return an element's or a reference's identity: its Agency, ID and
/// Version, or else its DDI URN (`lifecycle._identity`).
fn identity(tree: &Tree, at: usize) -> Option<Identity> {
    let part = |name| tree.child_text(Some(at), &[name]);
    if let (Some(agency), Some(id), Some(version)) = (part("Agency"), part("ID"), part("Version")) {
        return Some(Identity::Urn {
            agency: agency.to_string(),
            id: id.to_string(),
            version: version.to_string(),
        });
    }
    // A canonical DDI URN: urn:ddi:{agency}:{id}:{version}. Neither the agency
    // nor the version holds a colon; the ID may.
    let text = part("URN")?;
    let head: String = text.chars().take(8).collect();
    if head.to_lowercase() != "urn:ddi:" {
        return None;
    }
    let rest = &text[head.len()..];
    let (agency, rest) = rest.split_once(':').unwrap_or((rest, ""));
    let (id, version) = rest.rsplit_once(':').unwrap_or(("", rest));
    (!agency.is_empty() && !id.is_empty() && !version.is_empty()).then(|| Identity::Urn {
        agency: agency.to_string(),
        id: id.to_string(),
        version: version.to_string(),
    })
}

/// Return the kind of the first of `elements` whose name `kinds` maps (`lifecycle._kind`).
fn kind(
    tree: &Tree,
    elements: impl IntoIterator<Item = usize>,
    kinds: &[(&str, &'static str)],
) -> Option<&'static str> {
    elements.into_iter().find_map(|at| {
        kinds
            .iter()
            .find(|(tag, _)| *tag == tree.elements[at].name)
            .map(|(_, kind)| *kind)
    })
}

impl Lifecycle<'_> {
    /// Read the document, and write each item and what it holds to `stream`.
    fn items(
        &self,
        stream: &mut Stream,
        document: &Document,
        huge_tree: bool,
        check: Option<&validate::Shared>,
    ) -> Result<(), Error> {
        let mut reader = Reader::new(&self.path, document, huge_tree, Events::End);
        if let Some(check) = check {
            reader.check(check);
        }
        let mut depth = 0_usize;
        // The root's `xml:lang`, which its children inherit.
        let mut root_lang: Option<Rc<str>> = None;
        // The child of the root being read.
        let mut unit = Tree::default();
        while let Some(event) = reader.next()? {
            match event {
                Event::Start(start) => {
                    depth += 1;
                    if depth == 1 {
                        // `lifecycle.chunks` reads the root first: it refuses an
                        // attribute over the limit, then stops at a limit
                        // libxml2 met in the same read.
                        if let Some(oversized) = &start.oversized {
                            return Err(oversized.error(&self.path, oversized.line));
                        }
                        reader.search()?;
                        self.check_root(&start.name)?;
                        root_lang = start.lang;
                    } else {
                        unit.start(start, root_lang.clone());
                    }
                }
                Event::End => {
                    depth -= 1;
                    if depth == 0 {
                        continue;
                    }
                    let at = unit.end();
                    if let Some(oversized) = reader.take_oversized() {
                        // lxml refuses it at the end event, its tree holding the whole read.
                        let line = unit.line_after_read(&mut reader, at);
                        return Err(oversized.error(&self.path, line));
                    }
                    let name = unit.elements[at].name.as_str();
                    if depth == 1 && name == "TopLevelReference" {
                        let start = self.dataset_key.clone();
                        self.hold(stream, &unit, at, None, start, "HAS_ENTRY_POINT", None)?;
                    } else if name == "Fragment" && self.tables.fragments {
                        let content = unit.elements[at]
                            .children()
                            .find(|&child| unit.elements[child].name != "Fragment");
                        if let Some(content) = content {
                            self.item(stream, &unit, content)?;
                        }
                        // What is read is freed, as the lxml frontend frees it.
                        unit.free(at);
                    } else if depth == 1 && !self.tables.fragments {
                        self.item(stream, &unit, at)?;
                    }
                    if depth == 1 {
                        unit.clear();
                    }
                }
                Event::Text(text, line) => unit.text(&text, line),
                Event::Node(line) => unit.node(line),
            }
        }
        Ok(())
    }

    /// Refuse a root that is not the version's, as `lifecycle.chunks` does.
    fn check_root(&self, name: &str) -> Result<(), Error> {
        let message = if self.tables.fragments {
            (name != "FragmentInstance").then(|| {
                format!(
                    "{}: only FragmentInstance documents can be loaded; this file's root \
                     element is <{name}>. Save the DDI-L content as a FragmentInstance and \
                     load that file.",
                    self.path
                )
            })
        } else {
            (name != "ItemContainer").then(|| {
                format!(
                    "{}: a DDI-Lifecycle 4.0 file holds its items in an ItemContainer; this \
                     file's root element is <{name}>.",
                    self.path
                )
            })
        };
        message.map_or(Ok(()), |message| Err(Error::Refused(message)))
    }

    /// Write an item and the nodes nested in it, in document order, as
    /// `lifecycle._read` does.
    ///
    /// Every nested node is written: one whose key is already used is
    /// dropped with what it holds once the file is read, but its parent
    /// still `CONTAINS` the node kept under that key.
    fn item(&self, stream: &mut Stream, tree: &Tree, item: usize) -> Result<(), Error> {
        let name = &tree.elements[item].name;
        if !self.labels.contains(name.as_str()) {
            return Err(Error::Refused(format!(
                "{}:{}: <{name}> is not a DDI-L element the mapping spec has a label for",
                self.path,
                tree.line(item)
            )));
        }
        let Some(identity) = identity(tree, item) else {
            return Err(self.anonymous(tree, item));
        };
        // A stack, not recursion, so a deep document cannot exhaust the call stack.
        let mut pending: Vec<Pending> = vec![(item, identity, None, None)];
        while let Some((at, identity, parent, ordinal)) = pending.pop() {
            let label = tree.elements[at].name.as_str();
            let (references, nested) = self.split(tree, at);
            let properties = self.properties(label, tree, at, &identity, &references);
            let (key, proc) = stream.claim(
                label,
                identity,
                properties,
                Some(tree.line(at)),
                parent.as_ref().map(|(proc, _)| *proc),
            )?;
            if let Some((_, parent_key)) = parent {
                // Written when the child is read but dropped too: its key is the kept node's.
                let contains = relationship("CONTAINS", parent_key, key.clone(), ordinal);
                stream.edge(Some(proc), Verdict::Read, contains, false);
            }
            if LIFECYCLE_NAMES.entry_points.contains(&label) {
                let entry = relationship(
                    "HAS_ENTRY_POINT",
                    self.dataset_key.clone(),
                    key.clone(),
                    None,
                );
                stream.edge(Some(proc), Verdict::Kept, entry, true);
            }
            let mut positions: HashMap<&str, u64> = HashMap::new();
            for &reference in &references {
                let held = self
                    .relationship_type(tree, reference)
                    .and_then(|rel_type| {
                        let ordinal = self.ordered.contains(rel_type).then(|| {
                            let position = positions.entry(rel_type).or_insert(0);
                            *position += 1;
                            *position - 1
                        });
                        let start = key.clone();
                        self.hold(
                            stream,
                            tree,
                            reference,
                            Some(proc),
                            start,
                            rel_type,
                            ordinal,
                        )
                    });
                if let Err(error) = held {
                    // Raised only if the element is kept, as a dropped one is not read.
                    stream.fail(Some(proc), error.to_string());
                    break;
                }
            }
            pending.extend(nested.into_iter().enumerate().rev().map(
                |(position, (child, identity))| {
                    (
                        child,
                        identity,
                        Some((proc, key.clone())),
                        Some(position as u64),
                    )
                },
            ));
        }
        Ok(())
    }

    /// Return the error of an element or a reference with no identity.
    fn anonymous(&self, tree: &Tree, at: usize) -> Error {
        Error::Refused(format!(
            "{}:{}: <{}> has no Agency, ID and Version, and no DDI URN",
            self.path,
            tree.line(at),
            tree.elements[at].name
        ))
    }

    /// Return whether an element is a reference: a `*Reference`, or a tag of
    /// the tables, with a `TypeOfObject`; or, in DDI-L 3, a tag of the
    /// tables with none but with an identity (`lifecycle._is_reference`). In
    /// 4.0, such an element is a copy of the object.
    fn is_reference(&self, tree: &Tree, at: usize) -> bool {
        let tag = tree.elements[at].name.as_str();
        let known = self.reference_type(tag).is_some();
        if tree.child(Some(at), "TypeOfObject").is_some() {
            return tag.ends_with("Reference") || known;
        }
        known && !self.tables.copies && identity(tree, at).is_some()
    }

    /// Return the relationship type the tables give a reference element's tag.
    fn reference_type(&self, tag: &str) -> Option<&'static str> {
        let references = self.tables.references;
        references
            .binary_search_by(|entry| entry.0.cmp(tag))
            .ok()
            .map(|at| references[at].1)
    }

    /// Return the references a node's element makes and the nodes nested in
    /// it, each with its identity (`lifecycle._split`). Neither a reference
    /// nor a nested node is looked into, nor, in 4.0, a copy of an object.
    fn split(&self, tree: &Tree, at: usize) -> (Vec<usize>, Vec<(usize, Identity)>) {
        let mut references = Vec::new();
        let mut nested = Vec::new();
        let mut stack: Vec<usize> = tree.elements[at].children().rev().collect();
        while let Some(child) = stack.pop() {
            if self.is_reference(tree, child) {
                references.push(child);
                continue;
            }
            let tag = tree.elements[child].name.as_str();
            let found = identity(tree, child);
            // A 4.0 element typed as the object it names is that object's copy.
            let copy = tag.ends_with("Reference")
                || tag.ends_with("_IdentifiableType")
                || LIFECYCLE_NAMES.location_value_copies.contains(&tag);
            if self.tables.copies && copy && found.is_some() {
                continue;
            }
            if self.labels.contains(tag)
                && let Some(found) = found
            {
                nested.push((child, found));
                continue;
            }
            stack.extend(tree.elements[child].children().rev());
        }
        (references, nested)
    }

    /// Return the relationship type of a reference (`lifecycle._relationship_type`).
    fn relationship_type(&self, tree: &Tree, reference: usize) -> Result<&'static str, Error> {
        let tag = tree.elements[reference].name.as_str();
        let parent = tree.elements[reference].parent;
        if tag == "ThenConstructReference"
            && parent.is_some_and(|parent| tree.elements[parent].name == "ElseIf")
        {
            return Ok("ELSE_IF");
        }
        match self.reference_type(tag) {
            Some(rel_type) if self.types.contains(rel_type) => Ok(rel_type),
            _ => Err(Error::Refused(format!(
                "{}:{}: <{tag}> is a reference the mapping spec has no relationship type for",
                self.path,
                tree.line(reference)
            ))),
        }
    }

    /// Hold a reference from the node `start`, which the element `owner`
    /// makes; a stub for it has the label its `TypeOfObject` names or, with
    /// none, its tag, if the flavor has it (`lifecycle._hold`).
    #[allow(clippy::too_many_arguments)]
    fn hold(
        &self,
        stream: &mut Stream,
        tree: &Tree,
        reference: usize,
        owner: Option<usize>,
        start: String,
        rel_type: &str,
        ordinal: Option<u64>,
    ) -> Result<(), Error> {
        let Some(target) = identity(tree, reference) else {
            return Err(self.anonymous(tree, reference));
        };
        let tag = tree.elements[reference].name.as_str();
        // The XSD asks for a TypeOfObject: with none, the tag names the label.
        let label = tree
            .child_text(Some(reference), &["TypeOfObject"])
            .unwrap_or_else(|| tag.strip_suffix("Reference").unwrap_or(tag));
        let label = if self.labels.contains(label) {
            label
        } else {
            LIFECYCLE_NAMES.unknown_type
        };
        let reference = Reference {
            rel_type: rel_type.to_string(),
            start,
            ordinal,
            target,
            label: label.to_string(),
            line: tree.line(reference),
            tag: tree.elements[reference].name.clone(),
        };
        stream.hold(owner, Verdict::Kept, reference)
    }

    /// Return the texts of the children named one of `names`, with their
    /// languages, in document order: each `String` or `Content` with text,
    /// or the child's own text when it has none (`lifecycle._texts`).
    fn texts(tree: &Tree, at: usize, names: &[&str]) -> Vec<Text> {
        let text = |at: usize| {
            tree.text_of(Some(at)).map(|value| Text {
                lang: language_tag(tree.elements[at].lang.as_deref()),
                value: value.to_string(),
            })
        };
        let mut found = Vec::new();
        for child in tree.elements[at].children() {
            if !names.contains(&tree.elements[child].name.as_str()) {
                continue;
            }
            let holders = tree.elements[child].children().filter(|&holder| {
                LIFECYCLE_NAMES
                    .holders
                    .contains(&tree.elements[holder].name.as_str())
            });
            let texts: Vec<Text> = holders.filter_map(text).collect();
            if texts.is_empty() {
                found.extend(text(child));
            } else {
                found.extend(texts);
            }
        }
        found
    }

    /// Return the elements a node's element holds itself, in document
    /// order: neither a reference nor a nested node is looked into, nor, in
    /// 4.0, a copy of an object, as in [`Self::split`] (`lifecycle._own`).
    fn own(&self, tree: &Tree, at: usize) -> Vec<usize> {
        let mut found = Vec::new();
        let mut stack: Vec<usize> = tree.elements[at].children().rev().collect();
        while let Some(child) = stack.pop() {
            if self.is_reference(tree, child) {
                continue;
            }
            let tag = tree.elements[child].name.as_str();
            let identified = identity(tree, child).is_some();
            let copy = tag.ends_with("Reference")
                || tag.ends_with("_IdentifiableType")
                || LIFECYCLE_NAMES.location_value_copies.contains(&tag);
            if identified && ((self.tables.copies && copy) || self.labels.contains(tag)) {
                continue;
            }
            found.push(child);
            stack.extend(tree.elements[child].children().rev());
        }
        found
    }

    /// Return the texts [`Self::texts`] finds in each element the node
    /// holds named one of `containers` (`lifecycle._inner_texts`).
    fn inner_texts(
        &self,
        tree: &Tree,
        at: usize,
        containers: &[&str],
        names: &[&str],
    ) -> Vec<Text> {
        self.own(tree, at)
            .into_iter()
            .filter(|&inner| containers.contains(&tree.elements[inner].name.as_str()))
            .flat_map(|inner| Self::texts(tree, inner, names))
            .collect()
    }

    /// Return a construct's condition: the first text of an `Expression`,
    /// `Code`, `Command` or `CommandContent` (DDI-L 3.3's) in a `container`
    /// (`lifecycle._condition`).
    fn condition<'t>(tree: &'t Tree, at: usize, container: &str) -> Option<&'t str> {
        let parts = ["Expression", "Code", "Command", "CommandContent"];
        tree.descendants(at)
            .into_iter()
            .filter(|&inner| tree.elements[inner].name == container)
            .find_map(|inner| {
                tree.descendants(inner)
                    .into_iter()
                    .filter(|&part| parts.contains(&tree.elements[part].name.as_str()))
                    .find_map(|part| tree.text_of(Some(part)))
            })
    }

    /// Return the properties the spec owns for a node (`lifecycle._properties`).
    fn properties(
        &self,
        label: &str,
        tree: &Tree,
        at: usize,
        identity: &Identity,
        references: &[usize],
    ) -> Map<Value> {
        let mut found = Map::default();
        let string = |value: &str| Value::Str(value.to_string());
        if let Identity::Urn {
            agency,
            id,
            version,
        } = identity
        {
            found.set("ddi_id", string(id));
            found.set("agency", string(agency));
            found.set("version", string(version));
            found.set(
                "urn",
                Value::Str(format!("urn:ddi:{agency}:{id}:{version}")),
            );
        }
        let names = &LIFECYCLE_NAMES;
        let own_name = format!("{label}Name");
        let name = if label == "Instrument" {
            Self::texts(tree, at, &["InstrumentName"])
        } else if names.construct_named.contains(&label) {
            Self::texts(tree, at, &["ConstructName", "Name"])
        } else if names.name_only.contains(&label) {
            Self::texts(tree, at, &["Name"])
        } else {
            Self::texts(tree, at, &[&own_name, "Name"])
        };
        // The item's own r:UserID children, as (type, value): `lifecycle._user_ids`.
        let user_ids = tree.elements[at]
            .children()
            .filter(|&child| tree.elements[child].name == "UserID")
            .filter_map(|child| {
                let value = tree.text_of(Some(child))?;
                let kind = tree.get(child, "typeOfUserID").unwrap_or("");
                Some((kind.to_string(), value.to_string()))
            })
            .collect();
        let texts = [
            split_texts("name", name),
            split_texts("label", Self::texts(tree, at, &["Label"])),
            split_texts("description", Self::texts(tree, at, &["Description"])),
            user_id_properties(user_ids),
        ];
        for (name, value) in texts.into_iter().flatten() {
            found.set(&name, value);
        }
        let count = |name: &str, counted: usize| {
            i64::try_from(counted)
                .ok()
                .filter(|&counted| counted > 0)
                .map(|counted| (name.to_string(), Value::Int(counted)))
        };
        let named = |name: &'static str| move |&inner: &usize| tree.elements[inner].name == name;
        let condition = names.conditions.iter().find(|(owner, _)| *owner == label);
        let extra: Vec<(String, Value)> = match label {
            "Category" => split_texts(
                "category_label",
                Self::texts(tree, at, &["CategoryName", "Label"]),
            ),
            "Code" => tree
                .child_text(Some(at), &["Value"])
                .map(|value| ("value".to_string(), Value::Str(value.to_string())))
                .into_iter()
                .collect(),
            "CodeList" => {
                let codes = tree.descendants(at).into_iter().filter(named("Code"));
                let valued =
                    codes.filter(|&code| tree.child_text(Some(code), &["Value"]).is_some());
                count("code_count", valued.count()).into_iter().collect()
            }
            "CategoryScheme" => {
                let categories = tree.descendants(at).into_iter().filter(named("Category"));
                count("category_count", categories.count())
                    .into_iter()
                    .collect()
            }
            "QuestionItem" => {
                let containers = ["QuestionText", "LiteralText"];
                let texts = self.inner_texts(tree, at, &containers, &["Text", "String"]);
                let children = tree.elements[at].children();
                let response = kind(tree, children, names.response_domains)
                    .map(|kind| ("response_type".to_string(), string(kind)));
                split_texts("question_text", texts)
                    .into_iter()
                    .chain(response)
                    .collect()
            }
            "QuestionGrid" => kind(tree, tree.descendants(at), names.response_domains)
                .map(|kind| ("response_type".to_string(), string(kind)))
                .into_iter()
                .collect(),
            "MeasurementItem" => {
                let containers = ["MeasurementText", "LiteralText"];
                let texts = self.inner_texts(tree, at, &containers, &["Text", "String"]);
                split_texts("measurement_text", texts)
            }
            _ if condition.is_some() => {
                let container = condition.map_or("", |(_, container)| container);
                Self::condition(tree, at, container)
                    .map(|text| ("condition".to_string(), string(text)))
                    .into_iter()
                    .collect()
            }
            "Sequence" => {
                let constructs = references.iter().filter(|&&reference| {
                    tree.child_text(Some(reference), &["TypeOfObject"])
                        .is_some_and(|kind| names.constructs.contains(&kind))
                });
                count("construct_count", constructs.count())
                    .into_iter()
                    .collect()
            }
            "Variable" => tree
                .child(Some(at), "VariableRepresentation")
                .and_then(|representation| {
                    let children = tree.elements[representation].children();
                    kind(tree, children, names.representations)
                })
                .map(|kind| ("representation_type".to_string(), string(kind)))
                .into_iter()
                .collect(),
            "StudyUnit" | "ResourcePackage" => {
                split_texts("title", self.inner_texts(tree, at, &["Title"], &["String"]))
            }
            _ => Vec::new(),
        };
        for (name, value) in extra {
            found.set(&name, value);
        }
        // A node keeps only the properties the spec owns for its label.
        let flavor = self.tables.flavor;
        let owned = NODE_PROPERTIES
            .binary_search_by(|entry| (entry.0, entry.1).cmp(&(flavor, label)))
            .map_or(&[][..], |entry| NODE_PROPERTIES[entry].2);
        Map(found
            .0
            .into_iter()
            .filter(|(name, _)| owned.iter().any(|property| property.0 == name))
            .collect())
    }
}

/// Return an edge of `rel_type` with no properties and no resolution.
fn relationship(rel_type: &str, start: String, end: String, ordinal: Option<u64>) -> Relationship {
    Relationship {
        rel_type: rel_type.to_string(),
        start,
        end,
        properties: Map::default(),
        ordinal,
        resolution: None,
    }
}

#[cfg(test)]
mod tests {
    use crate::tables::{LIFECYCLE, LIFECYCLE_NAMES, LIFECYCLE4, NODE_PROPERTIES};

    #[test]
    fn the_tables_are_sorted_where_they_are_searched() {
        for tables in [&LIFECYCLE, &LIFECYCLE4] {
            assert!(
                tables
                    .references
                    .windows(2)
                    .all(|pair| pair[0].0 < pair[1].0)
            );
        }
        assert!(
            NODE_PROPERTIES
                .windows(2)
                .all(|pair| (pair[0].0, pair[0].1) < (pair[1].0, pair[1].1))
        );
        assert_eq!(LIFECYCLE_NAMES.unknown_type, "Identifiable");
    }
}
