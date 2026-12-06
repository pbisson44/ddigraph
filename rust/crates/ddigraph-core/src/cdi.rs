//! The DDI-CDI frontend, for 1.0 and the experimental 1.1: what
//! `ddigraph.ir.cdi.read` does with a version's tables.
//!
//! The objects are the elements whose ancestors are all containers
//! (`Wrapper` or `DDICDIModels`), or else a root that is no container. An
//! object with a `ddiIdentifier` is a DDI URN; one with a `nonDdiIdentifier`
//! value, a `uri`, or an `Identifier` of the earlier dialect is scoped to the
//! dataset; one with no identifier has no node. Each association child, a
//! tag with `_` in it, is a reference of the type the tables give it.

use std::collections::HashMap;
use std::path::Path;
use std::rc::Rc;

use crate::model::{Map, Text, Value, language_tag};
use crate::stream::{Reference, Stream, Verdict};
use crate::tables::{CdiTables, RELATIONSHIPS};
use crate::tree::Tree;
use crate::urn::Identity;
use crate::validate;
use crate::xml::{self, Document, Event, Events, Reader};
use crate::{Error, Options, Parsed};

/// Roots whose children are the objects.
const CONTAINERS: [&str; 2] = ["Wrapper", "DDICDIModels"];

/// The label of a class with no label of its own; its class is its `entity_type`.
const GENERIC: &str = "CDIGenericEntity";

/// What reading a file with one version's tables needs.
struct Cdi<'t> {
    tables: &'t CdiTables,
    /// The relationship types of the flavor's associations.
    types: Vec<&'static str>,
    /// The relationship types whose edges carry an ordinal.
    ordered: Vec<&'static str>,
    /// The file's path, as Python writes it in messages.
    path: String,
    dataset_id: String,
}

/// Read a DDI-CDI file with `tables` as IR chunks.
///
/// # Errors
///
/// [`Error::Io`] if the file cannot be read; the errors of the XML reader;
/// and [`Error::Refused`] for an object with an identifier that is of no
/// CDI class, a kept object's association with no relationship type in the
/// spec, a reference to the Dataset node's identity, a DDI identifier or
/// reference that lacks one of its three parts, or a reference that is not
/// resolved under `Resolve::Fail`.
///
/// With `check`, the validator reads each event too.
pub fn read(
    tables: &CdiTables,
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
    let cdi = Cdi {
        tables,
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
        dataset_id: options.dataset_id.clone(),
    };
    let mut stream = Stream::new(&source, tables.flavor, options)?;
    let document = xml::decode(&cdi.path, data)?;
    // What stops the reading is raised once the kept objects read before it are.
    let error = cdi
        .objects(&mut stream, &document, options.huge_tree, check)
        .err();
    drop(document);
    stream.finish(error)
}

impl Cdi<'_> {
    /// Read the document, and write each object to `stream`.
    fn objects(
        &self,
        stream: &mut Stream,
        document: &Document,
        huge_tree: bool,
        check: Option<&validate::Shared>,
    ) -> Result<(), Error> {
        let mut reader = Reader::new(&self.path, document, huge_tree, Events::StartEnd);
        if let Some(check) = check {
            reader.check(check);
        }
        // The `xml:lang` in force at each open container.
        let mut containers: Vec<Option<Rc<str>>> = Vec::new();
        // The object being read.
        let mut object = Tree::default();
        while let Some(event) = reader.next()? {
            match event {
                Event::Start(start) => {
                    let at = if object.is_open() {
                        object.start(start, None)
                    } else if CONTAINERS.contains(&start.name.as_str()) {
                        // An attribute over the limit is refused with the
                        // container's start tag line when the reader goes on.
                        let lang = start.lang.or_else(|| containers.last().cloned().flatten());
                        containers.push(lang);
                        continue;
                    } else {
                        object.start(start, containers.last().cloned().flatten())
                    };
                    if let Some(oversized) = reader.take_oversized() {
                        // lxml refuses it at the start event, its tree holding the whole read.
                        let line = object.line_after_read(&mut reader, at);
                        return Err(oversized.error(&self.path, line));
                    }
                }
                Event::End => {
                    if !object.is_open() {
                        containers.pop();
                    } else {
                        object.end();
                        if !object.is_open() {
                            self.object(stream, &object)?;
                            object.clear();
                        }
                    }
                }
                Event::Text(text, line) => object.text(&text, line),
                Event::Node(line) => object.node(line),
            }
        }
        Ok(())
    }

    /// Return the label of a class, or None for a tag that is no class.
    fn label(&self, tag: &str) -> Option<&'static str> {
        match self
            .tables
            .classes
            .binary_search_by(|entry| entry.0.cmp(tag))
        {
            Ok(at) => Some(self.tables.classes[at].1),
            Err(_)
                if self.tables.entities.binary_search(&tag).is_ok()
                    || CONTAINERS.contains(&tag) =>
            {
                Some(GENERIC)
            }
            Err(_) => None,
        }
    }

    /// Write an object and hold its associations, as `cdi._read` does.
    ///
    /// An error in an association fails the object: it is raised only if
    /// the object is kept, as a dropped object's associations are not read.
    fn object(&self, stream: &mut Stream, tree: &Tree) -> Result<(), Error> {
        let root = &tree.elements[0];
        let Some(identity) = self.identity(tree)? else {
            return Ok(());
        };
        let Some(label) = self.label(&root.name) else {
            return Err(Error::Refused(format!(
                "{}:{}: <{}> is not a DDI-CDI class the mapping spec has a label for",
                self.path,
                tree.line(0),
                root.name
            )));
        };
        let mut properties = self.properties(tree, &identity, label);
        match self
            .tables
            .classes
            .binary_search_by(|entry| entry.0.cmp(&root.name))
        {
            Ok(at) => {
                for (name, value) in self.tables.classes[at].2 {
                    properties.set(name, Value::Str(value.to_string()));
                }
            }
            Err(_) => properties.set("entity_type", Value::Str(root.name.clone())),
        }
        let (key, proc) = stream.claim(label, identity, properties, Some(tree.line(0)), None)?;
        let mut positions: HashMap<&str, u64> = HashMap::new();
        for at in root.children() {
            let association = &tree.elements[at].name;
            if !association.contains('_') {
                continue;
            }
            let rel_type = self
                .tables
                .associations
                .binary_search_by(|entry| entry.0.cmp(association))
                .map_or("", |found| self.tables.associations[found].1);
            if !self.types.contains(&rel_type) {
                let message = format!(
                    "{}:{}: <{association}> is an association the mapping spec has no \
                     relationship type for",
                    self.path,
                    tree.line(at)
                );
                stream.fail(Some(proc), message);
                return Ok(());
            }
            let target = match self.target(tree, at) {
                Ok(Some(target)) => target,
                Ok(None) => continue,
                Err(error) => {
                    stream.fail(Some(proc), error.to_string());
                    return Ok(());
                }
            };
            let ordinal = self.ordered.contains(&rel_type).then(|| {
                let position = positions.entry(rel_type).or_insert(0);
                *position += 1;
                *position - 1
            });
            let valid_type = tree.child_text(Some(at), &["validType"]).unwrap_or("");
            let last = association.rsplit('_').next().unwrap_or("");
            let stub = self
                .label(valid_type)
                .or_else(|| self.label(last))
                .unwrap_or(GENERIC);
            let reference = Reference {
                rel_type: rel_type.to_string(),
                start: key.clone(),
                ordinal,
                target,
                label: stub.to_string(),
                line: tree.line(at),
                tag: association.clone(),
            };
            stream.hold(Some(proc), Verdict::Kept, reference)?;
        }
        Ok(())
    }

    /// Read an `InternationalRegistrationDataIdentifier` as a URN (`cdi._ddi_urn`).
    fn ddi_urn(&self, tree: &Tree, at: Option<usize>) -> Result<Option<Identity>, Error> {
        let Some(at) = at else { return Ok(None) };
        let part = |name| tree.child_text(Some(at), &[name]);
        let parts = (
            part("registrationAuthorityIdentifier"),
            part("dataIdentifier"),
            part("versionIdentifier"),
        );
        let (Some(agency), Some(id), Some(version)) = parts else {
            return Err(Error::Refused(format!(
                "{}:{}: <{}> needs a registrationAuthorityIdentifier, a dataIdentifier and a \
                 versionIdentifier",
                self.path,
                tree.line(at),
                tree.elements[at].name
            )));
        };
        Ok(Some(Identity::Urn {
            agency: agency.to_string(),
            id: id.to_string(),
            version: version.to_string(),
        }))
    }

    /// Read the earlier dialect's `Identifier`: its `StringValue`, or its own text.
    fn string_value(tree: &Tree, at: Option<usize>) -> Option<&str> {
        tree.child_text(at, &["StringValue"])
            .or_else(|| tree.text_of(at))
    }

    /// Return a scoped identity, for a value the source gives.
    fn scoped(&self, value: Option<&str>) -> Option<Identity> {
        value.map(|local_id| Identity::Scoped {
            dataset: self.dataset_id.clone(),
            local_id: local_id.to_string(),
        })
    }

    /// Return an object's identity, or None when it has no identifier (`cdi._identity`).
    fn identity(&self, tree: &Tree) -> Result<Option<Identity>, Error> {
        let identifier = tree.child(Some(0), "identifier");
        if let Some(found) = self.ddi_urn(tree, tree.child(identifier, "ddiIdentifier"))? {
            return Ok(Some(found));
        }
        let value = tree
            .child_text(tree.child(identifier, "nonDdiIdentifier"), &["value"])
            .or_else(|| tree.child_text(identifier, &["uri"]))
            .or_else(|| Self::string_value(tree, tree.child(Some(0), "Identifier")));
        Ok(self.scoped(value))
    }

    /// Return the identity an association refers to, or None (`cdi._target`).
    fn target(&self, tree: &Tree, at: usize) -> Result<Option<Identity>, Error> {
        if let Some(reference) = tree.child(Some(at), "ddiReference") {
            return self.ddi_urn(tree, Some(reference));
        }
        Ok(self.scoped(Self::string_value(tree, tree.child(Some(at), "Identifier"))))
    }

    /// Return the properties the spec owns for an object's node (`cdi._properties`).
    fn properties(&self, tree: &Tree, identity: &Identity, label: &str) -> Map<Value> {
        let root = Some(0);
        let mut found = Map::default();
        let text = |value: &str| Value::Str(value.to_string());
        match identity {
            Identity::Urn {
                agency,
                id,
                version,
            } => {
                found.set("ddi_id", text(id));
                found.set("agency", text(agency));
                found.set("version", text(version));
                found.set(
                    "urn",
                    Value::Str(format!("urn:ddi:{agency}:{id}:{version}")),
                );
            }
            Identity::Scoped { dataset, local_id } => {
                found.set("ddi_id", text(local_id));
                found.set("dataset_id", text(dataset));
            }
            Identity::Derived { .. } => {}
        }
        let name = tree
            .child_text(tree.child(root, "name"), &["name"])
            .or_else(|| tree.child_text(root, &["ObjectName"]));
        if let Some(name) = name {
            // A name names the object, whatever language it is in.
            let value = name.to_string();
            found.set("name", Value::Text(Text { lang: None, value }));
        }
        let displayed = international(tree, tree.child(root, "displayLabel"))
            .or_else(|| plain(tree, "LabelForDisplay"));
        if let Some(displayed) = displayed {
            found.set("label", Value::Text(displayed));
        }
        let description = international(tree, tree.child(root, "description"))
            .or_else(|| plain(tree, "Description"));
        if let Some(description) = description {
            found.set("description", Value::Text(description));
        }
        if label == "CDICode" {
            if let Some(value) = tree.child_text(root, &["Notation", "value"]) {
                found.set("value", text(value));
            }
        } else if tree.elements[0].name == "Notation" {
            // The XSD dialect's Code uses a Notation object, which holds the value.
            if let Some(value) = tree.child_text(tree.child(root, "content"), &["content"]) {
                found.set("value", text(value));
            }
        } else if label == "CDIClassificationItem"
            && let Some(code) = tree.child_text(root, &["Notation", "value"])
        {
            found.set("code", text(code));
        }
        found
    }
}

/// Read an `InternationalString`: its first `languageSpecificString`, with its language.
fn international(tree: &Tree, at: Option<usize>) -> Option<Text> {
    let string = tree.child(at, "languageSpecificString");
    let content = tree.child_text(string, &["content"])?;
    Some(Text {
        lang: language_tag(tree.child_text(string, &["language"])),
        value: content.to_string(),
    })
}

/// Read the earlier dialect's text child `name` of the object, with its `xml:lang`.
fn plain(tree: &Tree, name: &str) -> Option<Text> {
    let at = tree.child(Some(0), name)?;
    Some(Text {
        lang: language_tag(tree.elements[at].lang.as_deref()),
        value: tree.text_of(Some(at))?.to_string(),
    })
}

#[cfg(test)]
mod tests {
    use crate::tables::{CDI, CDI11};

    #[test]
    fn the_tables_are_sorted_where_they_are_searched() {
        for tables in [&CDI, &CDI11] {
            assert!(tables.classes.windows(2).all(|pair| pair[0].0 < pair[1].0));
            assert!(tables.entities.windows(2).all(|pair| pair[0] < pair[1]));
            assert!(
                tables
                    .associations
                    .windows(2)
                    .all(|pair| pair[0].0 < pair[1].0)
            );
        }
    }
}
