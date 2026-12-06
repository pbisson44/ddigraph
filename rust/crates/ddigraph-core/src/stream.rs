//! From what a frontend reads to the chunks of its stream, as
//! `ddigraph.ir._stream.Stream` makes them, in memory.
//!
//! A frontend reads its file once, and decides nothing while it reads. For
//! each element that is a node it makes a claim: the node, its place in
//! document order, and the node it is read through, if it is nested in one.
//! It holds the references the node makes, writes its other edges, and fails
//! it for an error in what it holds, each tagged with the claim. Then
//! [`Stream::finish`]:
//!
//! 1. Decides each claim, in document order. An element is *kept* when it is
//!    read and no element read before it was kept with its key; a
//!    [`Conflict`] when it is read but an earlier kept one has its key; and
//!    *skipped* when the node it is read through was not kept, since what a
//!    dropped element holds goes with it.
//! 2. Goes through what was written, in order: each kept node goes out, a
//!    failure of a kept element is raised, and each reference and edge whose
//!    element is what it needs (kept, or read for the link from a parent to
//!    its child) is kept. The error the frontend stopped at, if any, is
//!    raised once all of it is gone through, so the kept elements' errors
//!    read before it come first.
//! 3. Resolves the references: exactly, to the latest version declared, or
//!    failing on the first that is not resolved, never across agencies. A
//!    reference with no end gets a stub; the first reference to it in
//!    document order gives its label and line.
//!
//! The stream is the Dataset node, the kept nodes in document order, the
//! stubs, the edges written as they are in document order, then the
//! references' edges and the edges written once, sorted by start, type,
//! ordinal and end, each written once (a reference wins over an edge that is
//! the same), cut into chunks of `chunk_size` nodes or relationships.

use std::collections::HashMap;

use crate::model::{
    Conflict, GraphChunk, Map, Node, ParseReport, Provenance, Relationship, Text, Value,
};
use crate::urn::{self, Identity, VersionPart};
use crate::{Error, Options, Parsed, Resolve};

/// The local ID of a stream's Dataset node (`ddigraph.ir.model.DATASET_LOCAL_ID`).
pub const DATASET_LOCAL_ID: &str = ":dataset";

/// What an element was decided to be, in order: what its edges may need of it.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum Verdict {
    /// The node it is read through was not kept.
    Skipped,
    /// It was read, and an earlier element had its key: a conflict.
    Read,
    /// It was read, and kept.
    Kept,
}

/// A reference, resolved once the file is read.
#[derive(Debug)]
pub struct Reference {
    /// The relationship type.
    pub rel_type: String,
    /// The key of the node it starts at.
    pub start: String,
    /// Its position, for an ordered type.
    pub ordinal: Option<u64>,
    /// The identity it names.
    pub target: Identity,
    /// The label of a stub for it.
    pub label: String,
    /// The line of the referring element.
    pub line: u64,
    /// The referring element's tag, for messages.
    pub tag: String,
}

/// An element that is a node: the node, where it is, and what it is read through.
struct Claim {
    /// The node, until it goes out.
    node: Option<Node>,
    /// Its place in document order, which decides who keeps a key.
    seq: u64,
    /// The claim of the node it is read through, or None.
    parent: Option<usize>,
}

/// What a frontend writes, in order, each but a node tagged with its
/// element's claim, or None for the Dataset node's.
enum Item {
    /// A node: its claim.
    Node(usize),
    /// A reference, with the key of its end.
    Reference {
        owner: Option<usize>,
        need: Verdict,
        reference: Reference,
        end: String,
    },
    /// An edge between nodes the file has: written as it is, or once with
    /// the references.
    Edge {
        owner: Option<usize>,
        need: Verdict,
        relationship: Relationship,
        once: bool,
    },
    /// An error in an element, raised only if the element is kept.
    Failure {
        owner: Option<usize>,
        message: String,
    },
}

/// The relationships the spec allows, as (type, start label, end label),
/// that a stream resolves Codebook references by.
#[derive(Debug, Default)]
pub struct Allowed(Vec<(&'static str, &'static str, &'static str)>);

impl Allowed {
    /// Return the triples, each once, sorted to be searched.
    pub fn new(mut triples: Vec<(&'static str, &'static str, &'static str)>) -> Self {
        triples.sort_unstable();
        triples.dedup();
        Self(triples)
    }

    /// Return whether the spec allows `rel_type` from `start` to `end`.
    pub fn allows(&self, rel_type: &str, start: &str, end: &str) -> bool {
        self.0
            .binary_search_by(|&(a, b, c)| (a, b, c).cmp(&(rel_type, start, end)))
            .is_ok()
    }
}

/// The nodes, references and edges of one stream, as a frontend reads them.
pub struct Stream {
    source: String,
    flavor: String,
    resolve: Resolve,
    chunk_size: usize,
    dataset_key: String,
    claims: Vec<Claim>,
    items: Vec<Item>,
    places: u64,
    /// The relationships the spec allows, when references are resolved by
    /// the labels they join (Codebook); None to resolve them by version.
    allowed: Option<Allowed>,
}

/// Return where a node, or a reference to it, sorts (`_stream.end_order`): a
/// DDI URN by agency, ID and version value, any other identity by its key.
fn end_order<'a>(
    identity: &'a Identity,
    key: &'a str,
) -> (u8, &'a str, &'a str, Vec<VersionPart<'a>>, &'a str) {
    match identity {
        Identity::Urn {
            agency,
            id,
            version,
        } => (1, agency, id, urn::version_key(version), version),
        _ => (0, key, "", Vec::new(), ""),
    }
}

impl Stream {
    /// Start the stream of the file at `source` (its path with forward
    /// slashes), with its Dataset node.
    ///
    /// # Errors
    ///
    /// [`Error::Refused`] for an empty `dataset_id`.
    pub fn new(source: &str, flavor: &str, options: &Options) -> Result<Self, Error> {
        let identity = Identity::Scoped {
            dataset: options.dataset_id.clone(),
            local_id: DATASET_LOCAL_ID.to_string(),
        };
        let mut properties = Map::default();
        properties.set("dataset_id", Value::Str(options.dataset_id.clone()));
        properties.set("key_scheme", Value::Str(urn::KEY_SCHEME.to_string()));
        if let Some(name) = options
            .dataset_name
            .as_deref()
            .filter(|name| !name.is_empty())
        {
            let value = name.to_string();
            properties.set("name", Value::Text(Text { lang: None, value }));
        }
        let mut stream = Self {
            source: source.to_string(),
            flavor: flavor.to_string(),
            resolve: options.resolve,
            chunk_size: options.chunk_size,
            dataset_key: identity.key()?,
            claims: Vec::new(),
            items: Vec::new(),
            places: 0,
            allowed: None,
        };
        stream.claim("Dataset", identity, properties, None, None)?;
        Ok(stream)
    }

    /// Resolve the references by the labels they join, as the Codebook
    /// frontend's stream does (`codebook._Stream.settle`): one whose type
    /// `allowed` lacks from its start's label to its end's is `wrong_label`,
    /// counted and given no edge. Its end's label is the kept node's, or
    /// else its stub's, which the first reference to it gives. A reference
    /// may then name the Dataset node's identity, as no Codebook ID can.
    pub fn settle_by_labels(&mut self, allowed: Allowed) {
        self.allowed = Some(allowed);
    }

    /// Return the next place in document order, for a claim made later.
    pub fn place(&mut self) -> u64 {
        self.places += 1;
        self.places - 1
    }

    /// Return the key of the Dataset node.
    pub fn dataset_key(&self) -> &str {
        &self.dataset_key
    }

    fn provenance(&self, line: Option<u64>) -> Provenance {
        Provenance {
            source: self.source.clone(),
            flavor: self.flavor.clone(),
            line,
        }
    }

    /// Write a node, which is kept unless an earlier element claimed its key.
    ///
    /// `parent` is the claim of the node it is read through, or None: it is
    /// skipped unless that one is kept. It takes the next place in document
    /// order. Return the node's key, and the claim that its references,
    /// edges and failures name.
    ///
    /// # Errors
    ///
    /// [`Error::Refused`] if the identity has an empty component.
    pub fn claim(
        &mut self,
        label: &str,
        identity: Identity,
        properties: Map<Value>,
        line: Option<u64>,
        parent: Option<usize>,
    ) -> Result<(String, usize), Error> {
        self.claim_at(label, identity, properties, line, parent, None)
    }

    /// Write a node as [`Stream::claim`] does, at `seq`, a place taken with
    /// [`Stream::place`] before; at the next place when None.
    ///
    /// # Errors
    ///
    /// [`Error::Refused`] if the identity has an empty component.
    pub fn claim_at(
        &mut self,
        label: &str,
        identity: Identity,
        properties: Map<Value>,
        line: Option<u64>,
        parent: Option<usize>,
        seq: Option<u64>,
    ) -> Result<(String, usize), Error> {
        let key = identity.key()?;
        let at = self.claims.len();
        let seq = match seq {
            Some(seq) => seq,
            None => self.place(),
        };
        self.claims.push(Claim {
            node: Some(Node {
                key: key.clone(),
                label: label.to_string(),
                identity,
                properties,
                provenance: Some(self.provenance(line)),
                unresolved: None,
            }),
            seq,
            parent,
        });
        self.items.push(Item::Node(at));
        Ok((key, at))
    }

    /// Hold a reference until the file is read; it counts if its element,
    /// `owner`, turns out to be `need`.
    ///
    /// One that names the Dataset node's identity is a [`Stream::fail`] of
    /// its element instead.
    ///
    /// # Errors
    ///
    /// [`Error::Refused`] if its target has an empty component.
    pub fn hold(
        &mut self,
        owner: Option<usize>,
        need: Verdict,
        reference: Reference,
    ) -> Result<(), Error> {
        let end = reference.target.key()?;
        if self.allowed.is_none() && end == self.dataset_key {
            let message = format!(
                "{}:{}: <{}> refers to {DATASET_LOCAL_ID}, the identity ddigraph keeps for \
                 the Dataset node",
                self.source, reference.line, reference.tag
            );
            self.fail(owner, message);
            return Ok(());
        }
        self.items.push(Item::Reference {
            owner,
            need,
            reference,
            end,
        });
        Ok(())
    }

    /// Write an edge if its element, `owner`, turns out to be `need`: as it
    /// is, or with `once`, once with the references, after them, and only
    /// if no reference is the same edge.
    pub fn edge(
        &mut self,
        owner: Option<usize>,
        need: Verdict,
        relationship: Relationship,
        once: bool,
    ) {
        self.items.push(Item::Edge {
            owner,
            need,
            relationship,
            once,
        });
    }

    /// Fail the stream with [`Error::Refused`] when it is finished, if
    /// `owner` is kept; one of the Dataset node (None) always fails it.
    pub fn fail(&mut self, owner: Option<usize>, message: String) {
        self.items.push(Item::Failure { owner, message });
    }

    /// Decide each claim, in document order; return the verdicts, and the
    /// conflicts in the order the claims were made.
    fn decide(&self) -> (Vec<Verdict>, Vec<Conflict>) {
        let mut order: Vec<usize> = (0..self.claims.len()).collect();
        order.sort_by_key(|&at| self.claims[at].seq);
        let mut verdicts = vec![Verdict::Skipped; self.claims.len()];
        // The claim that keeps each key.
        let mut held: HashMap<&str, usize> = HashMap::new();
        let mut conflicts: Vec<(usize, Conflict)> = Vec::new();
        for at in order {
            let claim = &self.claims[at];
            let node = claim.node.as_ref().expect("a claim holds its node");
            let read = claim
                .parent
                .is_none_or(|parent| verdicts[parent] == Verdict::Kept);
            if !read {
                continue;
            }
            match held.get(node.key.as_str()) {
                None => {
                    held.insert(&node.key, at);
                    verdicts[at] = Verdict::Kept;
                }
                Some(&holder) => {
                    let kept = self.claims[holder]
                        .node
                        .as_ref()
                        .expect("a claim holds its node");
                    let line = |node: &Node| node.provenance.as_ref().and_then(|found| found.line);
                    let conflict = Conflict {
                        key: node.key.clone(),
                        label: kept.label.clone(),
                        kept: Some(self.provenance(line(kept))),
                        dropped: Some(self.provenance(line(node))),
                    };
                    conflicts.push((at, conflict));
                    verdicts[at] = Verdict::Read;
                }
            }
        }
        conflicts.sort_by_key(|(at, _)| *at);
        (
            verdicts,
            conflicts.into_iter().map(|(_, found)| found).collect(),
        )
    }

    /// Find the kept node a reference ends at, and how; or why there is none.
    ///
    /// `kept` holds the kept nodes by key, and `versions` those with a DDI
    /// URN by agency and ID.
    fn find<'n>(
        &self,
        reference: &Reference,
        end: &str,
        kept: &HashMap<&str, &'n Node>,
        versions: &HashMap<(&str, &str), Vec<&'n Node>>,
    ) -> (Option<&'n Node>, &'static str) {
        let exact = kept.get(end).copied();
        let Identity::Urn {
            agency,
            id,
            version,
        } = &reference.target
        else {
            return (
                exact,
                if exact.is_some() {
                    "exact"
                } else {
                    "not_in_file"
                },
            );
        };
        let run = versions.get(&(agency.as_str(), id.as_str()));
        if self.resolve == Resolve::LatestDeclared {
            let highest = run.and_then(|nodes| {
                nodes.iter().copied().max_by(|a, b| {
                    let (a, b) = (urn_version(a), urn_version(b));
                    urn::version_key(a)
                        .cmp(&urn::version_key(b))
                        .then_with(|| a.cmp(b))
                })
            });
            return match highest {
                Some(node) if urn_version(node) == version => (Some(node), "exact"),
                Some(node) => (Some(node), "latest-declared"),
                None => (None, "not_in_file"),
            };
        }
        match (exact, run) {
            (Some(node), _) => (Some(node), "exact"),
            (None, Some(_)) => (None, "version_not_in_file"),
            (None, None) => (None, "not_in_file"),
        }
    }

    /// Finish the stream: decide each claim, resolve the references, and
    /// return the chunks and the report, encoded. `error` is what the
    /// frontend stopped at, if anything: it is returned once every kept
    /// element read before it is gone through.
    ///
    /// # Errors
    ///
    /// [`Error::Refused`] for a failure of a kept element, the first in
    /// document order; else `error`; else [`Error::Refused`] if `resolve` is
    /// `fail` and a reference is not resolved: the first in document order.
    pub fn finish(mut self, error: Option<Error>) -> Result<Parsed, Error> {
        let (verdicts, conflicts) = self.decide();
        let counts = |owner: &Option<usize>, need: Verdict| {
            owner.is_none_or(|owner| verdicts[owner] >= need)
        };
        let mut nodes: Vec<Node> = Vec::new();
        let mut references: Vec<(Reference, String)> = Vec::new();
        let mut direct: Vec<Relationship> = Vec::new();
        let mut later: Vec<Relationship> = Vec::new();
        for item in std::mem::take(&mut self.items) {
            match item {
                Item::Node(at) => {
                    let node = self.claims[at].node.take();
                    if verdicts[at] == Verdict::Kept {
                        nodes.extend(node);
                    }
                }
                Item::Failure { owner, message } => {
                    if counts(&owner, Verdict::Kept) {
                        return Err(Error::Refused(message));
                    }
                }
                Item::Reference {
                    owner,
                    need,
                    reference,
                    end,
                } => {
                    if counts(&owner, need) {
                        references.push((reference, end));
                    }
                }
                Item::Edge {
                    owner,
                    need,
                    relationship,
                    once,
                } => {
                    if counts(&owner, need) {
                        if once {
                            later.push(relationship);
                        } else {
                            direct.push(relationship);
                        }
                    }
                }
            }
        }
        if let Some(error) = error {
            return Err(error);
        }
        let mut report = ParseReport {
            conflicts,
            ..ParseReport::default()
        };
        let kept: HashMap<&str, &Node> =
            nodes.iter().map(|node| (node.key.as_str(), node)).collect();
        let mut versions: HashMap<(&str, &str), Vec<&Node>> = HashMap::new();
        for node in &nodes {
            if let Identity::Urn { agency, id, .. } = &node.identity {
                versions.entry((agency, id)).or_default().push(node);
            }
        }
        let mut stubs: Vec<Node> = Vec::new();
        // The label of each stub, by key: the first reference to it gives it.
        let mut stubbed: HashMap<&str, &str> = HashMap::new();
        let mut edges: Vec<Relationship> = Vec::new();
        for (reference, end) in &references {
            report.references += 1;
            let (node, how) = self.find(reference, end, &kept, &versions);
            if node.is_none() && !stubbed.contains_key(end.as_str()) {
                stubbed.insert(end, &reference.label);
                if self.resolve != Resolve::Fail {
                    stubs.push(Node {
                        key: end.clone(),
                        label: reference.label.clone(),
                        identity: reference.target.clone(),
                        properties: Map::default(),
                        provenance: Some(self.provenance(Some(reference.line))),
                        unresolved: Some(how.to_string()),
                    });
                }
            }
            let reason = match &self.allowed {
                Some(allowed) => {
                    let start = kept.get(reference.start.as_str()).map_or("", |n| &n.label);
                    let label = node.map_or_else(|| stubbed[end.as_str()], |n| &n.label);
                    if allowed.allows(&reference.rel_type, start, label) {
                        node.is_none().then_some(how)
                    } else {
                        Some("wrong_label")
                    }
                }
                None => node.is_none().then_some(how),
            };
            if let Some(reason) = reason {
                if self.resolve == Resolve::Fail {
                    return Err(Error::Refused(
                        self.unresolved(reference, node, &kept, reason)?,
                    ));
                }
                let count = report
                    .unresolved
                    .0
                    .iter()
                    .find(|(found, _)| found == reason)
                    .map_or(0, |found| found.1);
                report.unresolved.set(reason, count + 1);
            } else {
                report.resolved += 1;
            }
            if reason == Some("wrong_label") {
                continue;
            }
            edges.push(Relationship {
                rel_type: reference.rel_type.clone(),
                start: reference.start.clone(),
                end: node.map_or_else(|| end.clone(), |node| node.key.clone()),
                properties: Map::default(),
                ordinal: reference.ordinal,
                resolution: Some(if node.is_some() { how } else { "exact" }.to_string()),
            });
        }
        drop(kept);
        drop(versions);
        stubs.sort_by(|a, b| end_order(&a.identity, &a.key).cmp(&end_order(&b.identity, &b.key)));
        // The edges written once come after the references' edges, and a
        // stable sort keeps that order, and document order, among equal
        // edges; the first of each is written.
        edges.extend(later);
        edges.sort_by(|a, b| {
            (&a.start, &a.rel_type, a.ordinal, &a.end).cmp(&(
                &b.start,
                &b.rel_type,
                b.ordinal,
                &b.end,
            ))
        });
        edges.dedup_by(|b, a| {
            (&a.start, &a.rel_type, &a.end, a.ordinal) == (&b.start, &b.rel_type, &b.end, b.ordinal)
        });
        Ok(Parsed {
            chunks: chunks(
                self.chunk_size,
                nodes.into_iter().chain(stubs),
                direct.into_iter().chain(edges),
            ),
            report: encode(&report),
        })
    }
}

impl Stream {
    /// Return the message `Resolve::Fail` raises for a reference that is
    /// not resolved for `reason`: by version, or by the labels it joins
    /// (`codebook._Stream.settle`).
    ///
    /// # Errors
    ///
    /// [`Error::Refused`] if its target has an empty component.
    fn unresolved(
        &self,
        reference: &Reference,
        node: Option<&Node>,
        kept: &HashMap<&str, &Node>,
        reason: &str,
    ) -> Result<String, Error> {
        let rel_type = &reference.rel_type;
        Ok(match (&self.allowed, reason) {
            (None, _) => format!(
                "{}:{}: <{}> refers to {}, which is not in the file ({reason})",
                self.source,
                reference.line,
                reference.tag,
                reference.target.text()?
            ),
            (Some(_), "wrong_label") => {
                let start = kept.get(reference.start.as_str()).map_or("", |n| &n.label);
                let to = node.map_or(String::new(), |node| format!(" to {}", node.label));
                format!(
                    "{}: a {rel_type} reference from {start}{to} is not resolved (wrong_label)",
                    self.source
                )
            }
            (Some(_), _) => format!(
                "{}: a {rel_type} reference to {} is not resolved ({reason})",
                self.source,
                reference.target.text()?
            ),
        })
    }
}

/// Cut the nodes, then the relationships, into chunks of `size` nodes or
/// relationships, as `Stream._chunks` does; return each chunk encoded.
fn chunks(
    size: usize,
    nodes: impl Iterator<Item = Node>,
    edges: impl Iterator<Item = Relationship>,
) -> Vec<Vec<u8>> {
    let mut encoded = Vec::new();
    let mut chunk = GraphChunk::default();
    let full = |chunk: &GraphChunk| chunk.nodes.len() >= size || chunk.relationships.len() >= size;
    for node in nodes {
        chunk.nodes.push(node);
        if full(&chunk) {
            encoded.push(encode(&std::mem::take(&mut chunk)));
        }
    }
    for edge in edges {
        chunk.relationships.push(edge);
        if full(&chunk) {
            encoded.push(encode(&std::mem::take(&mut chunk)));
        }
    }
    if !chunk.nodes.is_empty() || !chunk.relationships.is_empty() {
        encoded.push(encode(&chunk));
    }
    encoded
}

/// Return the version of a node with a DDI URN.
fn urn_version(node: &Node) -> &str {
    match &node.identity {
        Identity::Urn { version, .. } => version,
        _ => "",
    }
}

/// Encode a value as `msgspec` decodes it: structs as maps of their fields.
pub(crate) fn encode<T: serde::Serialize>(value: &T) -> Vec<u8> {
    let mut out = Encoded(Vec::new());
    rmp_serde::encode::write_named(&mut out, value).expect("the IR types always encode");
    out.0
}

/// The bytes of an encoding. std's `Write for Vec` gives an error when it
/// cannot allocate, which would panic here; this one aborts with the line
/// `memory allocation of N bytes failed`, as every other allocation of the
/// engine does, which the sandbox reads as its memory cap.
struct Encoded(Vec<u8>);

impl std::io::Write for Encoded {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        self.0.extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn options(resolve: Resolve) -> Options {
        Options {
            dataset_id: "d".to_string(),
            dataset_name: None,
            chunk_size: 100,
            resolve,
            huge_tree: false,
            memory_limit: 1,
        }
    }

    fn urn(id: &str) -> Identity {
        Identity::Urn {
            agency: "a".to_string(),
            id: id.to_string(),
            version: "1".to_string(),
        }
    }

    fn decode(parsed: &Parsed) -> Vec<serde_json::Value> {
        parsed
            .chunks
            .iter()
            .map(|chunk| rmp_serde::from_slice(chunk).expect("decode"))
            .collect()
    }

    fn labels(chunks: &[serde_json::Value]) -> Vec<String> {
        chunks
            .iter()
            .flat_map(|chunk| chunk["nodes"].as_array().expect("nodes").clone())
            .map(|node| node["label"].as_str().expect("label").to_string())
            .collect()
    }

    #[test]
    fn a_nested_claim_is_read_only_through_a_kept_parent() {
        let mut stream = Stream::new("f.xml", "lifecycle", &options(Resolve::Exact)).expect("new");
        let (_, first) = stream
            .claim("List", urn("l"), Map::default(), Some(1), None)
            .expect("claim");
        stream
            .claim("Code", urn("c"), Map::default(), Some(2), Some(first))
            .expect("claim");
        // A second list with the same key is a conflict, so its code is skipped,
        // and the failure in it is not raised.
        let (_, second) = stream
            .claim("List", urn("l"), Map::default(), Some(3), None)
            .expect("claim");
        let (_, skipped) = stream
            .claim("Code", urn("x"), Map::default(), Some(4), Some(second))
            .expect("claim");
        stream.fail(Some(skipped), "not raised".to_string());
        // A key first claimed by a skipped element goes to the next one read.
        stream
            .claim("Code", urn("x"), Map::default(), Some(5), None)
            .expect("claim");
        let parsed = stream.finish(None).expect("finish");
        let chunks = decode(&parsed);
        assert_eq!(labels(&chunks), ["Dataset", "List", "Code", "Code"]);
        let report: serde_json::Value = rmp_serde::from_slice(&parsed.report).expect("report");
        assert_eq!(report["conflicts"].as_array().expect("conflicts").len(), 1);
        assert_eq!(report["conflicts"][0]["dropped"]["line"], 3);
    }

    #[test]
    fn a_kept_element_s_failure_comes_before_the_frontend_s_error() {
        let mut stream = Stream::new("f.xml", "lifecycle", &options(Resolve::Exact)).expect("new");
        let (_, kept) = stream
            .claim("List", urn("l"), Map::default(), Some(1), None)
            .expect("claim");
        stream.fail(Some(kept), "first".to_string());
        let error = Error::Refused("second".to_string());
        let Err(Error::Refused(message)) = stream.finish(Some(error)) else {
            panic!("not refused")
        };
        assert_eq!(message, "first");
    }

    #[test]
    fn a_reference_wins_over_the_same_edge_written_once_and_direct_edges_come_first() {
        let mut stream = Stream::new("f.xml", "lifecycle", &options(Resolve::Exact)).expect("new");
        let (key, at) = stream
            .claim("List", urn("l"), Map::default(), Some(1), None)
            .expect("claim");
        let dataset = stream.dataset_key().to_string();
        let entry = Relationship {
            rel_type: "HAS_ENTRY_POINT".to_string(),
            start: dataset.clone(),
            end: key.clone(),
            properties: Map::default(),
            ordinal: None,
            resolution: None,
        };
        stream.edge(Some(at), Verdict::Kept, entry, true);
        let reference = Reference {
            rel_type: "HAS_ENTRY_POINT".to_string(),
            start: dataset,
            ordinal: None,
            target: urn("l"),
            label: "List".to_string(),
            line: 1,
            tag: "TopLevelReference".to_string(),
        };
        stream.hold(None, Verdict::Kept, reference).expect("hold");
        let contains = Relationship {
            rel_type: "CONTAINS".to_string(),
            start: key.clone(),
            end: key,
            properties: Map::default(),
            ordinal: Some(0),
            resolution: None,
        };
        stream.edge(Some(at), Verdict::Read, contains, false);
        let chunks = decode(&stream.finish(None).expect("finish"));
        let relationships = chunks[0]["relationships"]
            .as_array()
            .expect("relationships");
        assert_eq!(relationships.len(), 2);
        assert_eq!(relationships[0]["type"], "CONTAINS");
        assert_eq!(relationships[1]["resolution"], "exact");
    }

    fn scoped(id: &str) -> Identity {
        Identity::Scoped {
            dataset: "d".to_string(),
            local_id: id.to_string(),
        }
    }

    fn reference(start: &str, rel_type: &str, id: &str, label: &str) -> Reference {
        Reference {
            rel_type: rel_type.to_string(),
            start: start.to_string(),
            ordinal: None,
            target: scoped(id),
            label: label.to_string(),
            line: 1,
            tag: String::new(),
        }
    }

    /// A Codebook stream: a group, a variable and a category, and references from the group.
    fn by_labels(resolve: Resolve) -> Stream {
        let mut stream = Stream::new("f.xml", "codebook", &options(resolve)).expect("new");
        stream.settle_by_labels(Allowed::new(vec![("GROUPS", "VarGroup", "Variable")]));
        let (group, at) = stream
            .claim("VarGroup", scoped("g"), Map::default(), Some(1), None)
            .expect("claim");
        for (label, id) in [("Variable", "v"), ("Category", "c")] {
            stream
                .claim(label, scoped(id), Map::default(), Some(2), None)
                .expect("claim");
        }
        for (id, label) in [
            ("v", "Variable"),
            ("c", "Variable"),
            ("gone", "Category"),
            ("gone", "Variable"),
        ] {
            let held = reference(&group, "GROUPS", id, label);
            stream.hold(Some(at), Verdict::Kept, held).expect("hold");
        }
        // A reference may name the Dataset node's identity, as no Codebook ID can.
        let dataset = reference(&group, "GROUPS", DATASET_LOCAL_ID, "Variable");
        stream.hold(Some(at), Verdict::Kept, dataset).expect("hold");
        stream
    }

    #[test]
    fn references_are_settled_by_the_labels_they_join() {
        let parsed = by_labels(Resolve::Exact).finish(None).expect("finish");
        let chunks = decode(&parsed);
        // The stub takes the label of the first reference to it.
        assert_eq!(
            labels(&chunks),
            ["Dataset", "VarGroup", "Variable", "Category", "Category"]
        );
        let relationships = chunks[0]["relationships"]
            .as_array()
            .expect("relationships");
        // Only the reference the spec allows has an edge; the one to the
        // Dataset node joins labels the spec does not.
        assert_eq!(relationships.len(), 1);
        let report: serde_json::Value = rmp_serde::from_slice(&parsed.report).expect("report");
        assert_eq!(report["references"], 5);
        assert_eq!(report["resolved"], 1);
        assert_eq!(report["unresolved"], serde_json::json!({"wrong_label": 4}));
    }

    #[test]
    fn a_reference_settled_by_labels_fails_with_the_codebook_message() {
        let Err(Error::Refused(message)) = by_labels(Resolve::Fail).finish(None) else {
            panic!("not refused")
        };
        assert_eq!(
            message,
            "f.xml: a GROUPS reference from VarGroup to Category is not resolved (wrong_label)"
        );
    }

    #[test]
    fn a_claim_takes_the_place_it_was_given() {
        let mut stream = Stream::new("f.xml", "codebook", &options(Resolve::Exact)).expect("new");
        let place = stream.place();
        stream
            .claim("Variable", scoped("k"), Map::default(), Some(2), None)
            .expect("claim");
        // Claimed later, but first in document order: it keeps the key.
        stream
            .claim_at(
                "Category",
                scoped("k"),
                Map::default(),
                Some(1),
                None,
                Some(place),
            )
            .expect("claim");
        let parsed = stream.finish(None).expect("finish");
        assert_eq!(labels(&decode(&parsed)), ["Dataset", "Category"]);
        let report: serde_json::Value = rmp_serde::from_slice(&parsed.report).expect("report");
        assert_eq!(report["conflicts"][0]["label"], "Category");
    }
}
