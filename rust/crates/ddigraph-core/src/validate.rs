//! The validating automaton (experimental): checks a document against its
//! flavor's XSD in the pass that reads it, with the tables
//! `scripts/generate_rust_tables.py` compiles from the metamodel's content
//! models ([`Schema`]).
//!
//! It keeps one entry per open element: how the element is checked and, for
//! element content, the states of its content model. A content model runs
//! as an automaton over the particle tree whose states are stacks of frames,
//! one per particle open at that point, each with its count of iterations,
//! so a bounded `maxOccurs` costs a counter, not copies of the particle. The
//! states it keeps are those every reading of the children so far may be in,
//! so it needs no lookahead and no backtracking. Its memory is the depth of
//! the document, and the IDs it has seen, which must be unique.
//!
//! It stops at the first error ([`Verdict::Invalid`], with that error's line
//! and message). Where the tables cannot say what the XSD wants, it skips
//! the element, goes on, and ends with [`Verdict::Unsupported`] and the
//! first reason, unless it finds an error later:
//!
//! * `xsi:type` and `xsi:nil`, which it does not follow;
//! * an element of a schema the model does not read (XHTML), or a
//!   declaration or type the model does not keep, as another namespace
//!   declares its name first;
//! * `xml:id`, or an attribute the internal subset declares of type ID,
//!   whose IDs libxml2 counts from the parse;
//! * a value of `base64Binary`, or a facet it does not check: a pattern
//!   with Unicode classes, or a bound on a date;
//! * a content model whose states grow past [`MAX_STATES`].
//!
//! lxml's `XMLSchema` stays the reference: `ddigraph.validation.validate`
//! with `engine="rust"` falls back to it on an unsupported verdict.

use std::borrow::Cow;
use std::cell::RefCell;
use std::collections::{HashMap, HashSet};
use std::sync::OnceLock;

use crate::datatypes::{self, Check, Family, normalize};
use crate::pattern::Pattern;
use crate::tables::{
    Builtin, CDI_SCHEMA, CODEBOOK_SCHEMA, Content, LIFECYCLE_SCHEMA, Namespaces, Process, Schema,
    SimpleKind, Term, Ty, WhiteSpace,
};
use crate::xml::{Event, Start};

/// The namespace of `xsi:type` and its kin.
const XSI: &str = "http://www.w3.org/2001/XMLSchema-instance";
/// The namespace of `xml:lang` and its kin.
const XML: &str = "http://www.w3.org/XML/1998/namespace";
/// The most states a content model may be in at once before the validator
/// gives up on it.
pub const MAX_STATES: usize = 64;
/// The version that ends the namespaces of the DDI-L tables.
const OWN_VERSION: &str = "3_3";

/// What a validation found.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Verdict {
    /// The document is valid.
    Valid,
    /// It is not: the line and message of the first error.
    Invalid {
        /// The line of the start tag of the element at fault, from 1. Past
        /// line 65,535, lxml takes a nearby node's line instead (see
        /// `tree.rs`), so the two can differ.
        line: u64,
        /// What is wrong.
        message: String,
    },
    /// The validator cannot say: the line and reason of the first thing it
    /// could not check.
    Unsupported {
        /// The line, from 1; 0 for the document as a whole.
        line: u64,
        /// Why.
        reason: String,
    },
}

/// Return the tables of a flavor the validator checks: `codebook`,
/// `lifecycle` (DDI-L 3.3) and `cdi`.
pub fn schema(flavor: &str) -> Option<&'static Schema> {
    match flavor {
        "codebook" => Some(&CODEBOOK_SCHEMA),
        "lifecycle" => Some(&LIFECYCLE_SCHEMA),
        "cdi" => Some(&CDI_SCHEMA),
        _ => None,
    }
}

/// A particle open in a state of a content model.
#[derive(Clone, Copy, Debug, Eq, Hash, Ord, PartialEq, PartialOrd)]
struct Frame {
    /// The particle.
    particle: u32,
    /// For an element or a wildcard, how many times it matched; for a
    /// group, how many iterations it completed.
    count: u32,
    /// For a group, the child its iteration is in.
    child: u32,
    /// For an all group, the children its iteration has done.
    seen: u64,
}

/// A state of a content model: the frames open, outermost first. Empty
/// before the first child.
type State = Vec<Frame>;

/// What a child element matched in a content model.
#[derive(Clone, Copy, Debug)]
enum Matched {
    /// An element particle, as the decl of the element.
    Decl(u32),
    /// A wildcard.
    Wildcard(u32),
}

/// An element's name, as the content models match it.
struct Name<'a> {
    /// Its namespace, empty for none.
    ns: &'a str,
    /// Its namespace's place in the tables, if they name it.
    place: Option<u16>,
    /// Its local name.
    local: &'a str,
}

/// How an open element is checked.
#[derive(Debug)]
enum Kind {
    /// Against a complex type, in the content model states.
    Complex { ty: u32, states: Vec<State> },
    /// Its text, against a simple type.
    Simple(u32),
    /// As `xs:anyType`: children with a global declaration are checked.
    Lax,
    /// Not at all, nor what it holds.
    Skip,
}

/// An open element.
#[derive(Debug)]
struct Open {
    kind: Kind,
    /// Its text, for simple content.
    text: String,
    /// Whether a text event came, even an empty CDATA section, which libxml2
    /// keeps as a text node: then the element's default does not apply.
    has_text: bool,
    /// The line of its start tag.
    line: u64,
    /// Its decl, for its value constraints and its name in messages.
    decl: Option<u32>,
}

/// The validator of one document. Give it each event the reader gives
/// ([`Validator::event`]), then take the [`Validator::verdict`].
#[derive(Debug)]
pub struct Validator {
    schema: &'static Schema,
    prepared: &'static Prepared,
    /// The version of the document's namespaces, when it is one of the
    /// tables' other versions (DDI-L 3.1 or 3.2): its namespaces are read
    /// as the tables' own (3.3) ones.
    alias: Option<&'static str>,
    open: Vec<Open>,
    error: Option<(u64, String)>,
    unsupported: Option<(u64, String)>,
    ids: HashSet<String>,
    patterns: HashMap<&'static str, Option<Pattern>>,
}

/// How messages name an element or an attribute: `{ns}name`, or `name`. It
/// is written only when a message is.
#[derive(Clone, Copy, Debug)]
struct Who<'a>(&'a str, &'a str);

impl std::fmt::Display for Who<'_> {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        if self.0.is_empty() {
            f.write_str(self.1)
        } else {
            write!(f, "{{{}}}{}", self.0, self.1)
        }
    }
}

/// Return whether a wildcard's namespaces hold `ns`.
fn allows(namespaces: &Namespaces, ns: &str) -> bool {
    match namespaces {
        Namespaces::Any => true,
        Namespaces::Other(other) => !ns.is_empty() && ns != *other,
        Namespaces::List(list) => list.binary_search(&ns).is_ok(),
    }
}

/// Return the count a frame keeps: with no `maxOccurs`, only whether the
/// count reached `minOccurs` matters, so it stops there.
fn capped(count: u32, min: u32, max: u32) -> u32 {
    if max == u32::MAX {
        count.min(min.max(1))
    } else {
        count
    }
}

/// A child of a choice and an element it may start with: (namespace, name, child).
type Branch = (u16, &'static str, u32);

/// What the validator derives once from a schema's particles.
#[derive(Debug)]
struct Prepared {
    /// Whether each particle may match nothing.
    nullable: Vec<bool>,
    /// Whether one iteration of each particle's term may match nothing.
    term_nullable: Vec<bool>,
    /// The elements each particle may start with, as (namespace, name),
    /// sorted; None when a wildcard may start it.
    starts: Vec<Option<Vec<(u16, &'static str)>>>,
    /// For a choice with no wildcard, which child each element may start, as
    /// (namespace, name, child), sorted; a choice of many elements, as
    /// DDI-CDI's containers are, then takes one search, not one per child.
    branches: Vec<Option<Vec<Branch>>>,
}

impl Prepared {
    fn new(schema: &'static Schema) -> Self {
        // A particle's children come before it in the tables.
        let count = schema.particles.len();
        let mut nullable = vec![false; count];
        let mut term_nullable = vec![false; count];
        let mut starts: Vec<Option<Vec<(u16, &'static str)>>> = Vec::with_capacity(count);
        for (at, particle) in schema.particles.iter().enumerate() {
            let children = |start: u32, length: u32| {
                &schema.children[start as usize..(start + length) as usize]
            };
            let union = |children: &[u32], starts: &[Option<Vec<(u16, &'static str)>>]| {
                let mut found = Vec::new();
                for &child in children {
                    found.extend(starts[child as usize].as_ref()?.iter().copied());
                }
                found.sort_unstable();
                found.dedup();
                Some(found)
            };
            let (nothing, first) = match particle.term {
                Term::Element(decl) => {
                    let (start, length) = schema.decls[decl as usize].members;
                    let members = &schema.members[start as usize..(start + length) as usize];
                    let names = members.iter().map(|&member| {
                        let member = &schema.decls[member as usize];
                        (member.ns, member.name)
                    });
                    (false, Some(names.collect()))
                }
                Term::Any(_) => (false, None),
                Term::Sequence(start, length) => {
                    let children = children(start, length);
                    let leading = children
                        .iter()
                        .position(|&child| !nullable[child as usize])
                        .map_or(children, |last| &children[..=last]);
                    let all = children.iter().all(|&child| nullable[child as usize]);
                    (all, union(leading, &starts))
                }
                Term::All(start, length) => {
                    let children = children(start, length);
                    let all = children.iter().all(|&child| nullable[child as usize]);
                    (all, union(children, &starts))
                }
                Term::Choice(start, length) => {
                    let children = children(start, length);
                    let any = length == 0 || children.iter().any(|&child| nullable[child as usize]);
                    (any, union(children, &starts))
                }
            };
            term_nullable[at] = nothing;
            nullable[at] = particle.min == 0 || nothing;
            starts.push(first);
        }
        let branches = schema
            .particles
            .iter()
            .map(|particle| {
                let Term::Choice(start, length) = particle.term else {
                    return None;
                };
                let mut found = Vec::new();
                for (child, &inner) in schema.children[start as usize..(start + length) as usize]
                    .iter()
                    .enumerate()
                {
                    let names = starts[inner as usize].as_ref()?;
                    found.extend(names.iter().map(|&(ns, name)| (ns, name, child as u32)));
                }
                found.sort_unstable();
                Some(found)
            })
            .collect();
        Self {
            nullable,
            term_nullable,
            starts,
            branches,
        }
    }
}

/// Return what the validator derives from a schema, derived once a process.
fn prepared(schema: &'static Schema) -> &'static Prepared {
    static CODEBOOK: OnceLock<Prepared> = OnceLock::new();
    static LIFECYCLE: OnceLock<Prepared> = OnceLock::new();
    static CDI: OnceLock<Prepared> = OnceLock::new();
    let cell = match schema.flavor {
        "codebook" => &CODEBOOK,
        "lifecycle" => &LIFECYCLE,
        _ => &CDI,
    };
    cell.get_or_init(|| Prepared::new(schema))
}

/// The content models of a schema, as automata.
struct Machine<'a> {
    schema: &'static Schema,
    prepared: &'a Prepared,
    /// The particle the content model is.
    root: u32,
}

impl Machine<'_> {
    fn nullable(&self, particle: u32) -> bool {
        self.prepared.nullable[particle as usize]
    }

    /// Return whether `name` may be the first element `particle` matches.
    fn may_start(&self, particle: u32, name: &Name<'_>) -> bool {
        match &self.prepared.starts[particle as usize] {
            None => true,
            Some(starts) => name
                .place
                .is_some_and(|place| starts.binary_search(&(place, name.local)).is_ok()),
        }
    }

    fn children(&self, start: u32, count: u32) -> &'static [u32] {
        let start = start as usize;
        &self.schema.children[start..start + count as usize]
    }

    /// Return what an element or wildcard particle matches `name` as, if it does.
    fn matches(&self, particle: u32, name: &Name<'_>) -> Option<Matched> {
        match self.schema.particles[particle as usize].term {
            Term::Element(decl) => {
                let place = name.place?;
                let (start, count) = self.schema.decls[decl as usize].members;
                let members = &self.schema.members[start as usize..start as usize + count as usize];
                members
                    .binary_search_by(|&member| {
                        let member = &self.schema.decls[member as usize];
                        (member.ns, member.name).cmp(&(place, name.local))
                    })
                    .ok()
                    .map(|at| Matched::Decl(members[at]))
            }
            Term::Any(wildcard) => allows(
                &self.schema.wildcards[wildcard as usize].namespaces,
                name.ns,
            )
            .then_some(Matched::Wildcard(wildcard)),
            _ => None,
        }
    }

    /// Add to `out` each state in which `name` is the first element an
    /// iteration of `particle` matches, after `count` iterations, inside
    /// the frames of `path`.
    fn first(
        &self,
        particle: u32,
        count: u32,
        path: &mut State,
        name: &Name<'_>,
        out: &mut Vec<(State, Matched)>,
    ) {
        if !self.may_start(particle, name) {
            return;
        }
        let at = &self.schema.particles[particle as usize];
        let frame = Frame {
            particle,
            count,
            child: 0,
            seen: 0,
        };
        match at.term {
            Term::Element(_) | Term::Any(_) => {
                if let Some(matched) = self.matches(particle, name) {
                    let mut state = path.clone();
                    state.push(Frame {
                        count: capped(count + 1, at.min, at.max),
                        ..frame
                    });
                    out.push((state, matched));
                }
            }
            Term::Sequence(start, length) => {
                for (child, &inner) in self.children(start, length).iter().enumerate() {
                    path.push(Frame {
                        child: child as u32,
                        ..frame
                    });
                    self.first(inner, 0, path, name, out);
                    path.pop();
                    if !self.nullable(inner) {
                        break;
                    }
                }
            }
            Term::Choice(start, length) | Term::All(start, length) => {
                let children = self.children(start, length);
                if let (Some(branches), Some(place)) =
                    (&self.prepared.branches[particle as usize], name.place)
                {
                    let from = branches
                        .partition_point(|&(ns, local, _)| (ns, local) < (place, name.local));
                    for &(ns, local, child) in &branches[from..] {
                        if (ns, local) != (place, name.local) {
                            break;
                        }
                        path.push(Frame { child, ..frame });
                        self.first(children[child as usize], 0, path, name, out);
                        path.pop();
                    }
                    return;
                }
                for (child, &inner) in children.iter().enumerate() {
                    path.push(Frame {
                        child: child as u32,
                        ..frame
                    });
                    self.first(inner, 0, path, name, out);
                    path.pop();
                }
            }
        }
    }

    /// Add to `out` each state that follows `state` when `name` comes next.
    fn next(&self, state: &State, name: &Name<'_>, out: &mut Vec<(State, Matched)>) {
        let Some(&top) = state.last() else {
            self.first(self.root, 0, &mut Vec::new(), name, out);
            return;
        };
        let leaf = &self.schema.particles[top.particle as usize];
        if top.count < leaf.max
            && let Some(matched) = self.matches(top.particle, name)
        {
            let mut again = state.clone();
            if let Some(last) = again.last_mut() {
                last.count = capped(top.count + 1, leaf.min, leaf.max);
            }
            out.push((again, matched));
        }
        if top.count >= leaf.min {
            let mut stack = state[..state.len() - 1].to_vec();
            self.up(&mut stack, name, out);
        }
    }

    /// The child the frame on top of `stack` is in has completed: add the
    /// states in which `name` comes after it. `stack` is as it was after.
    fn up(&self, stack: &mut State, name: &Name<'_>, out: &mut Vec<(State, Matched)>) {
        let Some(frame) = stack.pop() else {
            return;
        };
        let group = &self.schema.particles[frame.particle as usize];
        match group.term {
            Term::Sequence(start, length) => {
                let children = self.children(start, length);
                let mut rest_nullable = true;
                for (child, &inner) in children.iter().enumerate().skip(frame.child as usize + 1) {
                    stack.push(Frame {
                        child: child as u32,
                        ..frame
                    });
                    self.first(inner, 0, stack, name, out);
                    stack.pop();
                    if !self.nullable(inner) {
                        rest_nullable = false;
                        break;
                    }
                }
                if rest_nullable {
                    self.done(stack, frame.particle, frame.count + 1, name, out);
                }
            }
            Term::Choice(..) => self.done(stack, frame.particle, frame.count + 1, name, out),
            Term::All(start, length) => {
                let children = self.children(start, length);
                let seen = frame.seen | (1 << frame.child);
                for (child, &inner) in children.iter().enumerate() {
                    if seen & (1 << child) == 0 {
                        stack.push(Frame {
                            child: child as u32,
                            seen,
                            ..frame
                        });
                        self.first(inner, 0, stack, name, out);
                        stack.pop();
                    }
                }
                let complete = children
                    .iter()
                    .enumerate()
                    .all(|(child, &inner)| seen & (1 << child) != 0 || self.nullable(inner));
                if complete {
                    self.done(stack, frame.particle, frame.count + 1, name, out);
                }
            }
            Term::Element(_) | Term::Any(_) => {}
        }
        stack.push(frame);
    }

    /// The group `particle`, whose frame is off `stack`, has completed
    /// `count` iterations: add the states in which `name` starts another,
    /// or comes after it.
    fn done(
        &self,
        stack: &mut State,
        particle: u32,
        count: u32,
        name: &Name<'_>,
        out: &mut Vec<(State, Matched)>,
    ) {
        let group = &self.schema.particles[particle as usize];
        if count < group.max {
            self.first(
                particle,
                capped(count, group.min, group.max),
                stack,
                name,
                out,
            );
        }
        if count >= group.min || self.prepared.term_nullable[particle as usize] {
            self.up(stack, name, out);
        }
    }

    /// Return whether the content model may end in `state`.
    fn accepts(&self, state: &State) -> bool {
        let Some(&top) = state.last() else {
            return self.nullable(self.root);
        };
        if top.count < self.schema.particles[top.particle as usize].min {
            return false;
        }
        state[..state.len() - 1].iter().rev().all(|frame| {
            let group = &self.schema.particles[frame.particle as usize];
            let complete = match group.term {
                Term::Sequence(start, length) => self
                    .children(start, length)
                    .iter()
                    .skip(frame.child as usize + 1)
                    .all(|&inner| self.nullable(inner)),
                Term::All(start, length) => {
                    let seen = frame.seen | (1 << frame.child);
                    self.children(start, length)
                        .iter()
                        .enumerate()
                        .all(|(child, &inner)| seen & (1 << child) != 0 || self.nullable(inner))
                }
                _ => true,
            };
            complete
                && (frame.count + 1 >= group.min
                    || self.prepared.term_nullable[frame.particle as usize])
        })
    }
}

/// The result of checking a value.
struct Value<'v> {
    check: Check,
    /// The value as its type normalizes it.
    normalized: Cow<'v, str>,
}

impl Validator {
    /// Start the validation of a document against `schema`.
    pub fn new(schema: &'static Schema) -> Self {
        Self {
            schema,
            prepared: prepared(schema),
            alias: None,
            open: Vec::new(),
            error: None,
            unsupported: None,
            ids: HashSet::new(),
            patterns: HashMap::new(),
        }
    }

    /// Take one event of the reader.
    pub fn event(&mut self, event: &Event) {
        if self.error.is_some() {
            return;
        }
        match event {
            Event::Start(start) => self.start(start),
            Event::End => self.end(),
            Event::Text(text, _) => self.text(text),
            Event::Node(Some(_)) => {}
            Event::Node(None) => {
                let line = self.open.last().map_or(0, |open| open.line);
                self.fail(
                    line,
                    "An entity reference is not expanded: ddigraph does not expand entities in \
                     element text, so the document is not checked against the schema"
                        .to_string(),
                );
            }
        }
    }

    /// Take note that the internal subset declares an element, an attribute
    /// list or a notation: libxml2 checks those declarations, and counts the
    /// values of an attribute of type ID with the schema's IDs, which the
    /// validator does not.
    pub fn declared(&mut self, line: u64) {
        self.cannot(
            line,
            "a DTD that declares elements, attributes or notations, which libxml2 checks \
             and the validator does not"
                .to_string(),
        );
    }

    /// Return the verdict on the events so far.
    pub fn verdict(self) -> Verdict {
        match (self.error, self.unsupported) {
            (Some((line, message)), _) => Verdict::Invalid { line, message },
            (None, Some((line, reason))) => Verdict::Unsupported { line, reason },
            (None, None) => Verdict::Valid,
        }
    }

    fn fail(&mut self, line: u64, message: String) {
        if self.error.is_none() {
            self.error = Some((line, message));
        }
    }

    fn cannot(&mut self, line: u64, reason: String) {
        if self.unsupported.is_none() {
            self.unsupported = Some((line, reason));
        }
    }

    /// Return the place of a namespace in the tables, if they name it.
    fn place(&self, ns: &str) -> Option<u16> {
        self.schema
            .namespaces
            .binary_search(&ns)
            .ok()
            .and_then(|at| u16::try_from(at).ok())
    }

    /// Return the decl of a global element.
    fn global(&self, name: &Name<'_>) -> Option<u32> {
        let place = name.place?;
        self.schema
            .globals
            .binary_search_by(|&(ns, local, _)| (ns, local).cmp(&(place, name.local)))
            .ok()
            .map(|at| self.schema.globals[at].2)
    }

    fn push(&mut self, kind: Kind, line: u64, decl: Option<u32>) {
        self.open.push(Open {
            kind,
            text: String::new(),
            has_text: false,
            line,
            decl,
        });
    }

    /// Return how messages name the element of a decl.
    fn who(&self, decl: Option<u32>) -> Who<'static> {
        decl.map_or(Who("", ""), |decl| {
            let decl = &self.schema.decls[decl as usize];
            Who(self.schema.namespaces[decl.ns as usize], decl.name)
        })
    }

    /// Return how messages name the innermost open element.
    fn parent(&self) -> Who<'static> {
        self.who(self.open.last().and_then(|open| open.decl))
    }

    fn start(&mut self, start: &Start) {
        let line = start.line;
        let Some(names) = start.names.as_deref() else {
            self.cannot(line, "the reader gave no namespaces".to_string());
            self.push(Kind::Skip, line, None);
            return;
        };
        if self.open.is_empty() && self.other_version(&names.element, line) {
            self.push(Kind::Skip, line, None);
            return;
        }
        let ns = self.aliased(&names.element);
        let name = Name {
            ns: &ns,
            place: self.place(&ns),
            local: &start.name,
        };
        let who = Who(&names.element, &start.name);
        if self.open.is_empty() {
            match self.global(&name) {
                Some(decl) => self.element(start, decl),
                None => self.fail(
                    line,
                    format!(
                        "Element '{}': No matching global declaration available for the \
                         validation root.",
                        who
                    ),
                ),
            }
            return;
        }
        let matched = match self.open.last_mut().map(|open| &mut open.kind) {
            Some(Kind::Skip) | None => {
                self.push(Kind::Skip, line, None);
                return;
            }
            Some(Kind::Lax) => None,
            Some(Kind::Simple(_)) => {
                self.no_child("the type definition is simple");
                return;
            }
            Some(Kind::Complex { ty, states }) => {
                let ty = *ty;
                match self.schema.types[ty as usize].content {
                    Content::Elements(root) | Content::Mixed(root) => {
                        let states = std::mem::take(states);
                        let machine = Machine {
                            schema: self.schema,
                            prepared: self.prepared,
                            root,
                        };
                        let mut out = Vec::new();
                        for state in &states {
                            machine.next(state, &name, &mut out);
                        }
                        let matched = out.first().map(|(_, matched)| *matched);
                        let mut next: Vec<State> =
                            out.into_iter().map(|(state, _)| state).collect();
                        next.sort_unstable();
                        next.dedup();
                        let too_many = next.len() > MAX_STATES;
                        if let Some(Open {
                            kind: Kind::Complex { states, .. },
                            ..
                        }) = self.open.last_mut()
                        {
                            *states = next;
                        }
                        if too_many {
                            let parent = self.parent();
                            self.cannot(
                                line,
                                format!("the content model of {parent} is ambiguous"),
                            );
                            if let Some(open) = self.open.last_mut() {
                                open.kind = Kind::Skip;
                            }
                            self.push(Kind::Skip, line, None);
                            return;
                        }
                        match matched {
                            Some(matched) => Some(matched),
                            None => {
                                self.fail(
                                    line,
                                    format!("Element '{}': This element is not expected.", who),
                                );
                                return;
                            }
                        }
                    }
                    Content::Empty => {
                        self.no_child("the content type is empty");
                        return;
                    }
                    Content::Simple(_) => {
                        self.no_child("the content type is a simple type definition");
                        return;
                    }
                    Content::Unread => {
                        self.push(Kind::Skip, line, None);
                        return;
                    }
                }
            }
        };
        let process = match matched {
            Some(Matched::Decl(decl)) => return self.element(start, decl),
            Some(Matched::Wildcard(wildcard)) => self.schema.wildcards[wildcard as usize].process,
            None => Process::Lax,
        };
        if self.schema.unread.binary_search(&name.ns).is_ok() || process == Process::Unread {
            self.cannot(
                line,
                format!("{} is of a schema the model does not read", who),
            );
            self.push(Kind::Skip, line, None);
            return;
        }
        match (process, self.global(&name)) {
            (Process::Skip, _) => self.push(Kind::Skip, line, None),
            (_, Some(decl)) => self.element(start, decl),
            (Process::Strict, None) => self.fail(
                line,
                format!(
                    "Element '{}': No matching global element declaration available, but \
                     demanded by the strict wildcard.",
                    who
                ),
            ),
            (_, None) => {
                self.lax_attributes(start, line, who);
                self.push(Kind::Lax, line, None);
            }
        }
    }

    /// Fail on a child of the innermost open element, which may hold none.
    /// libxml2 reports it on that element, and on its line.
    fn no_child(&mut self, because: &str) {
        let line = self.open.last().map_or(0, |open| open.line);
        let parent = self.parent();
        self.fail(
            line,
            format!("Element '{parent}': Element content is not allowed, because {because}."),
        );
    }

    /// Read the version the root's namespace ends with, for DDI-L: the
    /// tables are 3.3's, and also 3.1's and 3.2's but for the version in
    /// their namespaces (`versions`). Return whether it is another one,
    /// which the tables do not hold, and say so.
    fn other_version(&mut self, ns: &str, line: u64) -> bool {
        let version = ns.rsplit(':').next().unwrap_or("");
        if self.schema.flavor != "lifecycle"
            || !ns.starts_with("ddi:")
            || !version.starts_with("3_")
            || version == OWN_VERSION
        {
            return false;
        }
        match self.schema.versions.iter().find(|&&known| known == version) {
            Some(&known) => {
                self.alias = Some(known);
                false
            }
            None => {
                self.cannot(
                    line,
                    format!("the validator holds DDI-L 3.1 to 3.3, not {version}"),
                );
                true
            }
        }
    }

    /// Return a namespace as the tables name it: in a DDI-L 3.1 or 3.2
    /// document, `ddi:...:3_1` is `ddi:...:3_3`, and a 3.3 namespace is
    /// none the tables know.
    fn aliased<'n>(&self, ns: &'n str) -> Cow<'n, str> {
        let Some(alias) = self.alias else {
            return Cow::Borrowed(ns);
        };
        if !ns.starts_with("ddi:") {
            return Cow::Borrowed(ns);
        }
        if ns.ends_with(OWN_VERSION) && ns[..ns.len() - OWN_VERSION.len()].ends_with(':') {
            return Cow::Borrowed("\u{0}not in this version");
        }
        match ns.strip_suffix(alias) {
            Some(stem) if stem.ends_with(':') => Cow::Owned(format!("{stem}{OWN_VERSION}")),
            _ => Cow::Borrowed(ns),
        }
    }

    /// Start an element of `decl`.
    fn element(&mut self, start: &Start, decl_at: u32) {
        let line = start.line;
        let who = self.who(Some(decl_at));
        let names = start.names.as_deref();
        let xsi = names.is_some_and(|names| {
            names
                .attributes
                .iter()
                .zip(&start.attributes)
                .any(|(ns, (attribute, _))| {
                    ns == XSI && matches!(attribute.rsplit(':').next(), Some("type" | "nil"))
                })
        });
        if xsi {
            self.cannot(
                line,
                format!("{who} has xsi:type or xsi:nil, which the validator does not follow"),
            );
            self.push(Kind::Skip, line, None);
            return;
        }
        let decl = &self.schema.decls[decl_at as usize];
        if decl.abstract_ {
            self.fail(
                line,
                format!("Element '{who}': The element declaration is abstract."),
            );
            return;
        }
        match decl.ty {
            Ty::Unread => {
                self.cannot(
                    line,
                    format!("{who} has a declaration the model does not hold"),
                );
                self.push(Kind::Skip, line, None);
            }
            Ty::Any => {
                self.lax_attributes(start, line, who);
                self.push(Kind::Lax, line, Some(decl_at));
            }
            Ty::Simple(simple) => {
                self.simple_attributes(start, line, who);
                self.push(Kind::Simple(simple), line, Some(decl_at));
            }
            Ty::Complex(ty) => {
                let complex = &self.schema.types[ty as usize];
                if complex.abstract_ {
                    self.fail(
                        line,
                        format!("Element '{who}': The type definition is abstract."),
                    );
                    return;
                }
                if let Content::Unread = complex.content {
                    self.cannot(line, format!("the content of {who} is not in the model"));
                    self.push(Kind::Skip, line, None);
                    return;
                }
                self.attributes(start, line, who, ty);
                self.push(
                    Kind::Complex {
                        ty,
                        states: vec![Vec::new()],
                    },
                    line,
                    Some(decl_at),
                );
            }
        }
    }

    /// Return the element's own attributes, as (namespace, local name, value).
    fn own_attributes(start: &Start) -> Vec<(&str, &str, &str)> {
        let Some(names) = start.names.as_deref() else {
            return Vec::new();
        };
        start
            .attributes
            .iter()
            .take(names.own)
            .zip(&names.attributes)
            .map(|((attribute, value), ns)| {
                let local = attribute.rsplit(':').next().unwrap_or(attribute);
                (ns.as_str(), local, value.as_str())
            })
            .collect()
    }

    /// Check the attributes of an element of a complex type.
    fn attributes(&mut self, start: &Start, line: u64, who: Who<'_>, ty: u32) {
        let complex = &self.schema.types[ty as usize];
        let (first, count) = complex.uses;
        let uses = &self.schema.uses[first as usize..(first + count) as usize];
        let mut present = vec![false; uses.len()];
        for (ns, local, value) in Self::own_attributes(start) {
            if self.error.is_some() {
                return;
            }
            if ns == XSI && matches!(local, "schemaLocation" | "noNamespaceSchemaLocation") {
                continue;
            }
            if ns == XML && local == "id" {
                self.cannot(
                    line,
                    "xml:id, whose IDs the validator does not count".to_string(),
                );
                continue;
            }
            let attribute = Who(ns, local);
            let found = self.place(ns).and_then(|place| {
                uses.binary_search_by(|found| (found.ns, found.name).cmp(&(place, local)))
                    .ok()
            });
            if let Some(at) = found {
                present[at] = true;
                let found = &uses[at];
                self.attribute_value(line, who, attribute, value, found.ty, found.fixed);
                continue;
            }
            let wildcard = complex
                .wildcard
                .map(|at| &self.schema.wildcards[at as usize])
                .filter(|wildcard| allows(&wildcard.namespaces, ns));
            let Some(wildcard) = wildcard else {
                self.fail(
                    line,
                    format!(
                        "Element '{who}', attribute '{attribute}': The attribute \
                         '{attribute}' is not allowed."
                    ),
                );
                return;
            };
            match (wildcard.process, self.global_attribute(ns, local)) {
                (Process::Skip, _) => {}
                (Process::Unread, _) => {
                    self.cannot(
                        line,
                        format!("{attribute} is of a schema the model does not read"),
                    );
                }
                (_, Some(simple)) => {
                    self.attribute_value(line, who, attribute, value, simple, None)
                }
                (Process::Strict, None) => self.fail(
                    line,
                    format!(
                        "Element '{who}', attribute '{attribute}': No matching global \
                         attribute declaration available, but demanded by the strict wildcard."
                    ),
                ),
                (Process::Lax, None) => {}
            }
        }
        for (found, present) in uses.iter().zip(present) {
            if found.required && !present {
                let attribute = Who(self.schema.namespaces[found.ns as usize], found.name);
                self.fail(
                    line,
                    format!(
                        "Element '{who}': The attribute '{attribute}' is required but missing."
                    ),
                );
                return;
            }
        }
    }

    /// Check the attributes of an element of `xs:anyType`: those with a global
    /// declaration (`xml:lang`...).
    fn lax_attributes(&mut self, start: &Start, line: u64, who: Who<'_>) {
        for (ns, local, value) in Self::own_attributes(start) {
            if ns == XML && local == "id" {
                self.cannot(
                    line,
                    "xml:id, whose IDs the validator does not count".to_string(),
                );
                continue;
            }
            if let Some(simple) = self.global_attribute(ns, local) {
                let attribute = Who(ns, local);
                self.attribute_value(line, who, attribute, value, simple, None);
            }
        }
    }

    /// Check the attributes of an element of a simple type: it may have none
    /// but `xsi:schemaLocation` and its kin.
    fn simple_attributes(&mut self, start: &Start, line: u64, who: Who<'_>) {
        for (ns, local, _) in Self::own_attributes(start) {
            if ns == XSI && matches!(local, "schemaLocation" | "noNamespaceSchemaLocation") {
                continue;
            }
            let attribute = Who(ns, local);
            self.fail(
                line,
                format!(
                    "Element '{who}', attribute '{attribute}': The attribute '{attribute}' is \
                     not allowed."
                ),
            );
            return;
        }
    }

    /// Return the simple type of a global attribute.
    fn global_attribute(&self, ns: &str, local: &str) -> Option<u32> {
        let place = self.place(ns)?;
        self.schema
            .global_attributes
            .binary_search_by(|&(found, name, _)| (found, name).cmp(&(place, local)))
            .ok()
            .map(|at| self.schema.global_attributes[at].2)
    }

    /// Check an attribute's value, its fixed value and, for an ID, that it is unique.
    fn attribute_value(
        &mut self,
        line: u64,
        who: Who<'_>,
        attribute: Who<'_>,
        value: &str,
        simple: u32,
        fixed: Option<&str>,
    ) {
        let checked = self.value(simple, value, true);
        match checked.check {
            Check::Invalid => self.fail(
                line,
                format!(
                    "Element '{who}', attribute '{attribute}': '{value}' is not a valid value \
                     of its type."
                ),
            ),
            Check::Unknown => self.cannot(
                line,
                format!("{who}/@{attribute}: a type or facet the validator does not check"),
            ),
            Check::Valid => {
                if let Some(fixed) = fixed
                    && !self.same(simple, &checked.normalized, fixed)
                {
                    self.fail(
                        line,
                        format!(
                            "Element '{who}', attribute '{attribute}': The value '{value}' \
                             does not match the fixed value constraint '{fixed}'."
                        ),
                    );
                } else if self.is_id(simple) && !self.ids.insert(checked.normalized.into_owned()) {
                    self.fail(
                        line,
                        format!(
                            "Element '{who}', attribute '{attribute}': '{value}' is not a \
                             valid value of the atomic type 'xs:ID'."
                        ),
                    );
                }
            }
        }
    }

    fn text(&mut self, text: &str) {
        let Some(open) = self.open.last_mut() else {
            return;
        };
        match &open.kind {
            Kind::Skip | Kind::Lax => {}
            Kind::Simple(_) => {
                open.text.push_str(text);
                open.has_text = true;
            }
            Kind::Complex { ty, .. } => match self.schema.types[*ty as usize].content {
                Content::Elements(_) if !text.chars().all(datatypes::is_space) => {
                    let line = open.line;
                    let name = self.parent();
                    self.fail(
                        line,
                        format!(
                            "Element '{name}': Character content other than whitespace is not \
                             allowed because the content type is 'element-only'."
                        ),
                    );
                }
                Content::Empty if !text.is_empty() => {
                    let line = open.line;
                    let name = self.parent();
                    self.fail(
                        line,
                        format!(
                            "Element '{name}': Character content is not allowed, because the \
                             content type is empty."
                        ),
                    );
                }
                Content::Simple(_) => open.text.push_str(text),
                _ => {}
            },
        }
    }

    fn end(&mut self) {
        let Some(open) = self.open.pop() else {
            return;
        };
        match open.kind {
            Kind::Complex { ty, ref states } => match self.schema.types[ty as usize].content {
                Content::Elements(root) | Content::Mixed(root) => {
                    let machine = Machine {
                        schema: self.schema,
                        prepared: self.prepared,
                        root,
                    };
                    if !states.iter().any(|state| machine.accepts(state)) {
                        let name = self.who(open.decl);
                        self.fail(
                            open.line,
                            format!("Element '{name}': Missing child element(s)."),
                        );
                    }
                }
                Content::Simple(simple) => self.element_value(&open, simple),
                Content::Empty | Content::Unread => {}
            },
            Kind::Simple(simple) => self.element_value(&open, simple),
            Kind::Lax | Kind::Skip => {}
        }
    }

    /// Check the text of an element of simple content, with its default and fixed value.
    fn element_value(&mut self, open: &Open, simple: u32) {
        let decl = open.decl.map(|decl| &self.schema.decls[decl as usize]);
        let constraint = decl.and_then(|decl| decl.default.or(decl.fixed));
        let value = match constraint {
            Some(constraint) if !open.has_text => constraint,
            _ => open.text.as_str(),
        };
        let checked = self.value(simple, value, true);
        let name = self.who(open.decl);
        match checked.check {
            Check::Invalid => self.fail(
                open.line,
                format!("Element '{name}': '{value}' is not a valid value of its type."),
            ),
            Check::Unknown => self.cannot(
                open.line,
                format!("{name}: a type or facet the validator does not check"),
            ),
            Check::Valid => {
                // libxml2 compares an element's text as written, not its value.
                if let Some(fixed) = decl.and_then(|decl| decl.fixed)
                    && value != fixed
                {
                    self.fail(
                        open.line,
                        format!(
                            "Element '{name}': The value '{value}' does not match the fixed \
                             value constraint '{fixed}'."
                        ),
                    );
                }
            }
        }
    }

    // -- simple types -------------------------------------------------------------

    /// Return the white space a simple type keeps.
    fn white_space(&self, simple: u32) -> WhiteSpace {
        let at = &self.schema.simples[simple as usize];
        match at.kind {
            SimpleKind::Builtin(builtin) => datatypes::white_space(builtin),
            SimpleKind::Restrict(base) => at.white_space.unwrap_or_else(|| self.white_space(base)),
            SimpleKind::List(_) => WhiteSpace::Collapse,
            SimpleKind::Union(_) | SimpleKind::Unread => WhiteSpace::Preserve,
        }
    }

    /// Return the family of a simple type's values, if it has one.
    fn family(&self, simple: u32) -> Option<Family> {
        match self.schema.simples[simple as usize].kind {
            SimpleKind::Builtin(builtin) => Some(datatypes::family(builtin)),
            SimpleKind::Restrict(base) => self.family(base),
            SimpleKind::List(_) => Some(Family::List),
            SimpleKind::Union(_) => Some(Family::Text),
            SimpleKind::Unread => None,
        }
    }

    /// Return the built-in type a simple type is or restricts, if any.
    fn builtin(&self, simple: u32) -> Option<Builtin> {
        match self.schema.simples[simple as usize].kind {
            SimpleKind::Builtin(builtin) => Some(builtin),
            SimpleKind::Restrict(base) => self.builtin(base),
            _ => None,
        }
    }

    /// Return whether a simple type is `xs:ID` or derived from it.
    fn is_id(&self, simple: u32) -> bool {
        self.builtin(simple) == Some(Builtin::Id)
    }

    /// Return whether two values of a simple type are the same value.
    fn same(&self, simple: u32, value: &str, other: &str) -> bool {
        let other = normalize(other, self.white_space(simple));
        match self.family(simple) {
            Some(Family::Boolean) => {
                let truth = |text: &str| matches!(text, "true" | "1");
                truth(value) == truth(&other)
            }
            Some(Family::Decimal) => {
                match (
                    datatypes::parse_decimal(value),
                    datatypes::parse_decimal(&other),
                ) {
                    (Some(left), Some(right)) => left == right,
                    _ => value == other,
                }
            }
            _ => value == other,
        }
    }

    /// Check a value of a simple type. `raw` says it is an attribute's or an
    /// element's own value, not one a derived type normalized.
    fn value<'v>(&mut self, simple: u32, value: &'v str, raw: bool) -> Value<'v> {
        let at = &self.schema.simples[simple as usize];
        match at.kind {
            SimpleKind::Builtin(builtin) => Value {
                check: datatypes::check(builtin, value, raw),
                normalized: normalize(value, datatypes::white_space(builtin)),
            },
            SimpleKind::Unread => Value {
                check: Check::Unknown,
                normalized: Cow::Borrowed(value),
            },
            SimpleKind::List(item) => {
                let normalized = normalize(value, WhiteSpace::Collapse);
                let mut check = Check::Valid;
                for part in normalized.split(' ').filter(|part| !part.is_empty()) {
                    match self.value(item, part, false).check {
                        Check::Invalid => {
                            check = Check::Invalid;
                            break;
                        }
                        Check::Unknown => check = Check::Unknown,
                        Check::Valid => {}
                    }
                }
                Value { check, normalized }
            }
            SimpleKind::Union(members) => {
                let mut unknown = false;
                for &member in members {
                    let found = self.value(member, value, false);
                    match found.check {
                        Check::Valid => return found,
                        Check::Unknown => unknown = true,
                        Check::Invalid => {}
                    }
                }
                Value {
                    check: if unknown {
                        Check::Unknown
                    } else {
                        Check::Invalid
                    },
                    normalized: Cow::Borrowed(value),
                }
            }
            SimpleKind::Restrict(base) => {
                let normalized = normalize(value, self.white_space(simple));
                let base_check = self.value(base, &normalized, false).check;
                if base_check == Check::Invalid {
                    return Value {
                        check: Check::Invalid,
                        normalized,
                    };
                }
                let facets = self.facets(simple, &normalized);
                let check = match (base_check, facets) {
                    (_, Check::Invalid) => Check::Invalid,
                    (Check::Unknown, _) | (_, Check::Unknown) => Check::Unknown,
                    _ => Check::Valid,
                };
                Value { check, normalized }
            }
        }
    }

    /// Check a normalized value against the facets of one restriction.
    fn facets(&mut self, simple: u32, value: &str) -> Check {
        let at = &self.schema.simples[simple as usize];
        let Some(family) = self.family(simple) else {
            return Check::Unknown;
        };
        let single = self.builtin(simple) == Some(Builtin::Float);
        let mut unknown = false;
        if !at.patterns.is_empty() {
            let mut matched = false;
            for &pattern in at.patterns {
                let compiled = self
                    .patterns
                    .entry(pattern)
                    .or_insert_with(|| Pattern::new(pattern));
                match compiled {
                    Some(compiled) => matched |= compiled.matches(value),
                    None => unknown = true,
                }
            }
            if !matched && !unknown {
                return Check::Invalid;
            }
        }
        if !at.enumeration.is_empty() {
            let found = at.enumeration.iter().any(|&allowed| match family {
                Family::Decimal => match (
                    datatypes::parse_decimal(value),
                    datatypes::parse_decimal(allowed),
                ) {
                    (Some(left), Some(right)) => left == right,
                    _ => value == allowed,
                },
                Family::Float => {
                    datatypes::parse_float(value, single) == datatypes::parse_float(allowed, single)
                }
                Family::Boolean => matches!(value, "true" | "1") == matches!(allowed, "true" | "1"),
                _ => value == allowed,
            });
            if !found {
                if matches!(family, Family::Date | Family::Hex | Family::List) {
                    unknown = true;
                } else {
                    return Check::Invalid;
                }
            }
        }
        let length = match family {
            Family::Text => Some(value.chars().count()),
            Family::Hex => Some(value.len() / 2),
            Family::List => Some(value.split(' ').filter(|part| !part.is_empty()).count()),
            _ => None,
        };
        if let Some(length) = length {
            let fits = at.length.is_none_or(|wanted| length == wanted as usize)
                && at.min_length.is_none_or(|min| length >= min as usize)
                && at.max_length.is_none_or(|max| length <= max as usize);
            if !fits {
                return Check::Invalid;
            }
        }
        let bounds = [
            at.min_inclusive,
            at.max_inclusive,
            at.min_exclusive,
            at.max_exclusive,
        ];
        if bounds.iter().any(Option::is_some) {
            match family {
                Family::Decimal => {
                    let Some(number) = datatypes::parse_decimal(value) else {
                        return Check::Invalid;
                    };
                    for (at, bound) in bounds.iter().enumerate() {
                        let Some(bound) = bound.and_then(datatypes::parse_decimal) else {
                            continue;
                        };
                        let within = match at {
                            0 => number >= bound,
                            1 => number <= bound,
                            2 => number > bound,
                            _ => number < bound,
                        };
                        if !within {
                            return Check::Invalid;
                        }
                    }
                }
                Family::Float => {
                    let Some(number) = datatypes::parse_float(value, single) else {
                        return Check::Invalid;
                    };
                    for (at, bound) in bounds.iter().enumerate() {
                        let Some(bound) =
                            bound.and_then(|bound| datatypes::parse_float(bound, single))
                        else {
                            continue;
                        };
                        // libxml2 orders NaN above every number.
                        let order = number
                            .partial_cmp(&bound)
                            .unwrap_or_else(|| number.is_nan().cmp(&bound.is_nan()));
                        let within = match at {
                            0 => order.is_ge(),
                            1 => order.is_le(),
                            2 => order.is_gt(),
                            _ => order.is_lt(),
                        };
                        if !within {
                            return Check::Invalid;
                        }
                    }
                }
                _ => unknown = true,
            }
        }
        if at.total_digits.is_some() || at.fraction_digits.is_some() {
            match datatypes::parse_decimal(value) {
                Some(number) if family == Family::Decimal => {
                    let total = number.integer.len() + number.fraction.len();
                    let fits = at.total_digits.is_none_or(|max| total <= max as usize)
                        && at
                            .fraction_digits
                            .is_none_or(|max| number.fraction.len() <= max as usize);
                    if !fits {
                        return Check::Invalid;
                    }
                }
                _ => unknown = true,
            }
        }
        if unknown {
            Check::Unknown
        } else {
            Check::Valid
        }
    }
}

/// The validator a reader feeds while a frontend reads the document.
pub type Shared = RefCell<Validator>;

#[cfg(test)]
mod tests {
    use super::*;
    use crate::xml::{Document, Events, Reader};

    fn verdict(flavor: &str, text: &str) -> Verdict {
        let document = Document::new(text.to_string());
        let check = RefCell::new(Validator::new(schema(flavor).expect(flavor)));
        let mut reader = Reader::new("f.xml", &document, false, Events::End);
        reader.check(&check);
        while reader.next().expect("well-formed").is_some() {}
        check.into_inner().verdict()
    }

    const CODEBOOK: &str = "ddi:codebook:2_6";

    fn codebook(body: &str) -> String {
        format!(
            "<codeBook xmlns=\"{CODEBOOK}\">\n<stdyDscr>\n<citation>\n<titlStmt>\n\
             <titl>T</titl>\n</titlStmt>\n</citation>\n</stdyDscr>\n{body}</codeBook>"
        )
    }

    #[test]
    fn a_small_codebook_is_valid() {
        assert_eq!(verdict("codebook", &codebook("")), Verdict::Valid);
        let data = "<dataDscr>\n<var ID=\"V1\" name=\"x\">\n<labl>X</labl>\n</var>\n\
                    <var ID=\"V2\" name=\"y\"/>\n</dataDscr>\n";
        assert_eq!(verdict("codebook", &codebook(data)), Verdict::Valid);
    }

    #[test]
    fn each_kind_of_error_is_found_on_its_line() {
        let cases = [
            (
                "<dataDscr>\n<var ID=\"V1\" name=\"a\"/>\n<var ID=\"V1\" name=\"b\"/>\n</dataDscr>\n",
                11,
                "xs:ID",
            ),
            (
                "<dataDscr>\n<var name=\"a\" bogus=\"1\"/>\n</dataDscr>\n",
                10,
                "is not allowed",
            ),
            ("<dataDscr>\n<nope/>\n</dataDscr>\n", 10, "not expected"),
            (
                "<dataDscr>\n<var name=\"a\" intrvl=\"middle\"/>\n</dataDscr>\n",
                10,
                "not a valid value",
            ),
            (
                "<dataDscr>\n<var name=\"a\" ID=\"1x\"/>\n</dataDscr>\n",
                10,
                "not a valid value",
            ),
            (
                "<dataDscr>\n<var/>\n</dataDscr>\n",
                10,
                "required but missing",
            ),
            (
                "<dataDscr>text<var name=\"a\"/>\n</dataDscr>\n",
                9,
                "element-only",
            ),
        ];
        for (body, line, message) in cases {
            let found = verdict("codebook", &codebook(body));
            let Verdict::Invalid {
                line: at,
                message: text,
            } = &found
            else {
                panic!("{body}: {found:?}");
            };
            assert_eq!(*at, line, "{body}: {text}");
            assert!(text.contains(message), "{body}: {text}");
        }
        let missing = verdict("codebook", &format!("<codeBook xmlns=\"{CODEBOOK}\"/>"));
        assert!(
            matches!(missing, Verdict::Invalid { line: 1, ref message } if message.contains("Missing"))
        );
        let root = verdict("codebook", "<codeBook/>");
        assert!(
            matches!(root, Verdict::Invalid { ref message, .. } if message.contains("validation root"))
        );
    }

    #[test]
    fn what_the_tables_cannot_say_is_unsupported() {
        let xhtml = "<dataDscr>\n<var name=\"a\">\n<txt><p xmlns=\"http://www.w3.org/1999/xhtml\">x</p></txt>\n\
                     </var>\n</dataDscr>\n";
        assert!(matches!(
            verdict("codebook", &codebook(xhtml)),
            Verdict::Unsupported { line: 11, .. }
        ));
        let typed = "<dataDscr xmlns:xsi=\"http://www.w3.org/2001/XMLSchema-instance\" \
                     xsi:type=\"dataDscrType\"/>\n";
        assert!(matches!(
            verdict("codebook", &codebook(typed)),
            Verdict::Unsupported { .. }
        ));
        // An error after what it cannot check still counts.
        let both = format!("{xhtml}<dataDscr>\n<nope/>\n</dataDscr>\n");
        assert!(matches!(
            verdict("codebook", &codebook(&both)),
            Verdict::Invalid { line: 15, .. }
        ));
    }

    #[test]
    fn an_id_has_the_letters_of_the_fourth_edition() {
        for (id, valid) in [
            ("v\u{1C9}", false),
            ("a\u{2070}", false),
            ("a\u{10000}", false),
            ("a\u{E9}", true),
        ] {
            let body = format!("<dataDscr>\n<var ID=\"{id}\" name=\"n\"/>\n</dataDscr>\n");
            let found = verdict("codebook", &codebook(&body));
            if valid {
                assert_eq!(found, Verdict::Valid, "{id}");
            } else {
                assert!(
                    matches!(found, Verdict::Invalid { line: 10, ref message } if message.contains("'ID'")),
                    "{id}: {found:?}"
                );
            }
        }
        let token = codebook("").replace("<titl>", "<titl xml-lang=\"a\u{2070}\">");
        assert!(matches!(
            verdict("codebook", &token),
            Verdict::Invalid { line: 5, .. }
        ));
    }

    #[test]
    fn a_dtd_that_declares_elements_attributes_or_notations_is_unsupported() {
        let body = codebook("<dataDscr>\n<var ID=\"v1\" name=\"v1\"/>\n</dataDscr>\n");
        let declared = |subset: &str| {
            verdict(
                "codebook",
                &format!("<!DOCTYPE codeBook [{subset}]>\n{body}"),
            )
        };
        for subset in [
            "<!ATTLIST var name ID #IMPLIED>",
            "<!ATTLIST var name CDATA #IMPLIED>",
            "<!ELEMENT var ANY>",
            "<!NOTATION n SYSTEM 'a'>",
        ] {
            assert!(
                matches!(declared(subset), Verdict::Unsupported { line: 1, .. }),
                "{subset}"
            );
        }
        assert_eq!(declared("<!ENTITY e 'x'>"), Verdict::Valid);
    }

    #[test]
    fn ddi_l_3_1_and_3_2_are_read_as_3_3_but_for_their_namespaces() {
        for version in ["3_1", "3_2", "3_3"] {
            let found = verdict(
                "lifecycle",
                &format!("<FragmentInstance xmlns=\"ddi:instance:{version}\"/>"),
            );
            assert_eq!(found, Verdict::Valid, "{version}");
        }
        // A 3.3 element in a 3.1 document is none the 3.1 XSD declares.
        let mixed = "<FragmentInstance xmlns=\"ddi:instance:3_1\"><TopLevelReference \
                     xmlns=\"ddi:instance:3_3\"/></FragmentInstance>";
        assert!(matches!(
            verdict("lifecycle", mixed),
            Verdict::Invalid { .. }
        ));
        let found = verdict(
            "lifecycle",
            "<FragmentInstance xmlns=\"ddi:instance:3_0\"/>",
        );
        assert!(
            matches!(found, Verdict::Unsupported { line: 1, .. }),
            "{found:?}"
        );
    }

    /// Return the line of an invalid verdict, or 0 for a valid one.
    fn line(found: &Verdict) -> u64 {
        match found {
            Verdict::Valid => 0,
            Verdict::Invalid { line, .. } => *line,
            Verdict::Unsupported { .. } => panic!("{found:?}"),
        }
    }

    #[test]
    fn an_element_s_fixed_value_is_compared_as_written() {
        // DiscreteCategory is a boolean fixed to "true": libxml2 compares the text.
        for (value, valid) in [("true", true), ("", true), ("1", false), (" true ", false)] {
            let found = verdict(
                "lifecycle",
                &format!(
                    "<r:DataExistence xmlns:r=\"ddi:reusable:3_3\">\n\
                     <r:DiscreteCategory>{value}</r:DiscreteCategory>\n</r:DataExistence>"
                ),
            );
            assert_eq!(
                line(&found),
                if valid { 0 } else { 2 },
                "{value:?}: {found:?}"
            );
        }
    }

    #[test]
    fn an_empty_element_takes_its_default_value() {
        let sequence = "<d:ItemSequenceType xmlns:d=\"ddi:datacollection:3_3\"/>";
        assert_eq!(verdict("lifecycle", sequence), Verdict::Valid);
        let lines = |end: &str| {
            format!(
                "<r:LineParameter xmlns:r=\"ddi:reusable:3_3\">\n<r:StartLine/>\n\
                 <r:StartOffset></r:StartOffset>\n{end}</r:LineParameter>"
            )
        };
        assert_eq!(verdict("lifecycle", &lines("")), Verdict::Valid);
        // EndLine has no default.
        assert_eq!(line(&verdict("lifecycle", &lines("<r:EndLine/>\n"))), 4);
        // An empty CDATA section is text to libxml2, so the default does not apply.
        let cdata = "<r:LineParameter xmlns:r=\"ddi:reusable:3_3\">\n\
                     <r:StartLine><![CDATA[]]></r:StartLine>\n\
                     <r:StartOffset>0</r:StartOffset>\n</r:LineParameter>";
        assert_eq!(line(&verdict("lifecycle", cdata)), 2);
    }

    #[test]
    fn a_float_s_bounds_are_checked_in_single_precision() {
        // CommonalityWeight is an xs:float from 0 to 1.
        for (value, valid) in [
            ("1", true),
            ("1.00000001", true),
            ("-1e-46", true),
            ("1.0000001", false),
            ("INF", false),
            ("NaN", false),
        ] {
            let found = verdict(
                "lifecycle",
                &format!(
                    "<cm:Correspondence xmlns:cm=\"ddi:comparative:3_3\">\n\
                     <cm:CommonalityWeight>{value}</cm:CommonalityWeight>\n</cm:Correspondence>"
                ),
            );
            assert_eq!(
                line(&found),
                if valid { 0 } else { 2 },
                "{value}: {found:?}"
            );
        }
    }

    #[test]
    fn a_child_of_an_element_that_holds_none_is_reported_on_that_element() {
        for (text, because) in [
            (
                "<r:Agency xmlns:r=\"ddi:reusable:3_3\">a\n\n<r:URN/>\n</r:Agency>",
                "simple",
            ),
            (
                "<r:UserID xmlns:r=\"ddi:reusable:3_3\" typeOfUserID=\"t\">a\n\n<r:URN/>\n</r:UserID>",
                "a simple type definition",
            ),
            (
                "<r:ResponseCardinality xmlns:r=\"ddi:reusable:3_3\"><!--\n\n--><r:URN/>\
                 </r:ResponseCardinality>",
                "empty",
            ),
        ] {
            let found = verdict("lifecycle", text);
            assert!(
                matches!(&found, Verdict::Invalid { line: 1, message } if message.ends_with(&format!("{because}."))),
                "{text}: {found:?}"
            );
        }
    }

    #[test]
    fn a_bounded_choice_counts_its_iterations() {
        // ReferenceType: ((URN|(Agency,ID,Version)){1,2},TypeOfObject,...).
        let reference = |inner: &str| {
            format!(
                "<FragmentInstance xmlns=\"ddi:instance:3_3\" xmlns:r=\"ddi:reusable:3_3\">\
                 <TopLevelReference>{inner}<r:TypeOfObject>StudyUnit</r:TypeOfObject>\
                 </TopLevelReference></FragmentInstance>"
            )
        };
        let urn = "<r:URN>urn:ddi:a.b:id:1</r:URN>";
        let triple = "<r:Agency>a.b</r:Agency><r:ID>id</r:ID><r:Version>1</r:Version>";
        assert_eq!(verdict("lifecycle", &reference(urn)), Verdict::Valid);
        assert_eq!(
            verdict("lifecycle", &reference(&format!("{urn}{triple}"))),
            Verdict::Valid
        );
        let three = format!("{urn}{triple}{urn}");
        assert!(matches!(
            verdict("lifecycle", &reference(&three)),
            Verdict::Invalid { .. }
        ));
        assert!(matches!(
            verdict("lifecycle", &reference("")),
            Verdict::Invalid { .. }
        ));
    }
}
