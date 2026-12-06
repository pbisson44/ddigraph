//! The elements of one part of a document, as lxml's tree holds them, for a
//! frontend to read: each element's local name, the `xml:lang` in force at
//! it, its text (lxml's `text`: what comes before its first child node), its
//! parent and children, and its line as lxml's `sourceline` gives it.
//!
//! libxml2 keeps a node's line in 16 bits: from line 65,535 on, it keeps
//! 65,535. `sourceline` (`xmlGetLineNo`, with big lines) then looks for the
//! line elsewhere, at most four steps away: in an element's first child
//! node, or else in its next or its previous sibling. A text node keeps its
//! line in full: the line its last characters ended on. [`Tree::line`]
//! follows the same steps, through the nodes the tree holds so far, as lxml
//! does when the frontend asks for a line.
//!
//! lxml's tree holds more by then: libxml2 has parsed the rest of the read.
//! The Codebook frontend holds the whole document, and gives the tree each
//! read before it reads the elements that ended in it ([`Tree::add`]), so its
//! lines are lxml's. The DDI-CDI and DDI-L frontends hold one part of the
//! document at a time, and [`Tree::line_after_read`] gives it the rest of the
//! read for an error's line. Two rare cases differ for them: the root of the
//! tree with no child node, whose line lxml may take from a sibling, and an
//! element with no text that holds a freed `Fragment`: freeing it drops the
//! nodes before it, and lxml's `clear` drops its tail too if libxml2 had
//! parsed it. The Codebook frontend frees the tree as lxml's `clear` and
//! `remove` do ([`Tree::clear_element`], [`Tree::remove_before`]), and a
//! removed element's place goes to the next one, so the tree stays small.

use std::rc::Rc;

use crate::model::py_strip;
use crate::xml::{Event, Reader, Start};

/// The line libxml2 keeps for a node on this line or any later one.
const BIG_LINE: u64 = 65_535;

/// How many nodes `xmlGetLineNo` looks at, the first one included, before it gives up.
const LINE_STEPS: u32 = 5;

/// A child node of an element, as far as its line goes.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Child {
    /// An element: its place in the tree.
    Element(usize),
    /// A text node, and the line its last characters ended on.
    Text(u64),
    /// A comment or a processing instruction, and the line it ends on.
    Mark(u64),
    /// An entity reference, which has no line of its own.
    Reference,
}

/// An element, as lxml's tree holds it.
#[derive(Debug, Default)]
pub struct Element {
    /// Its local name.
    pub name: String,
    /// The `xml:lang` in force: its own, or its nearest ancestor's, shared.
    pub lang: Option<Rc<str>>,
    /// Its attributes as lxml's `get` finds them: its own, but namespace
    /// declarations, and the defaults the DTD gives, as (name as written, value).
    pub attributes: Vec<(String, String)>,
    /// Its text: what comes before its first child node (lxml's `text`).
    pub text: String,
    /// Its parent's place in the tree, or None for the tree's root.
    pub parent: Option<usize>,
    /// The line of its start tag's `>`: the line libxml2 gives it.
    start: u64,
    /// Every child node, in order, with a gap of removed ones (`gone`).
    nodes: Vec<Child>,
    /// Its place among its parent's nodes.
    position: usize,
    /// Whether no child node has come yet, so its text goes on.
    open: bool,
    /// How many of its first nodes the last [`Tree::remove_before`] kept,
    /// which it keeps again.
    kept: usize,
    /// How many nodes after those are removed and not yet moved out: the
    /// nodes after them keep their places until they are more than half of
    /// `nodes` ([`Tree::compact`]), so a removal costs no time per node
    /// after it, which the Codebook frontend holds up to a whole read of.
    gone: usize,
}

impl Element {
    /// Its child nodes, in order, the removed ones aside.
    fn live(&self) -> impl DoubleEndedIterator<Item = Child> + '_ {
        let (kept, after) = self.nodes.split_at(self.kept);
        kept.iter().chain(&after[self.gone..]).copied()
    }

    /// Its child elements, in order: their places in the tree.
    pub fn children(&self) -> impl DoubleEndedIterator<Item = usize> + '_ {
        self.live().filter_map(|node| match node {
            Child::Element(at) => Some(at),
            _ => None,
        })
    }
}

/// A node of the tree, as `xmlGetLineNo` steps through them: its parent and
/// its place among the parent's nodes, or the root (None, 0).
type Place = (Option<usize>, usize);

/// The elements of one part of a document; the first is its root.
#[derive(Debug, Default)]
pub struct Tree {
    /// The elements, by place; the root is the first. The place of an
    /// element that was removed is reused.
    pub elements: Vec<Element>,
    /// The elements open now, innermost last.
    open: Vec<usize>,
    /// The places of removed elements, for the next ones to take.
    free: Vec<usize>,
}

impl Tree {
    /// Return whether an element of the tree is open: its root has started and not ended.
    pub fn is_open(&self) -> bool {
        !self.open.is_empty()
    }

    /// Start an element: a child of the open element, or the root of an
    /// empty tree, which then has the `xml:lang` of `inherited` unless it
    /// has its own. Return its place.
    pub fn start(&mut self, start: Start, inherited: Option<Rc<str>>) -> usize {
        let at = self.free.pop().unwrap_or(self.elements.len());
        let parent = self.open.last().copied();
        let (lang, position) = match parent {
            Some(parent) => {
                let element = &mut self.elements[parent];
                element.open = false;
                element.nodes.push(Child::Element(at));
                let lang = start.lang.or_else(|| element.lang.clone());
                (lang, element.nodes.len() - 1)
            }
            None => (start.lang.or(inherited), 0),
        };
        let element = Element {
            name: start.name,
            lang,
            attributes: start.attributes,
            text: String::new(),
            parent,
            start: start.line,
            nodes: Vec::new(),
            position,
            open: true,
            kept: 0,
            gone: 0,
        };
        match self.elements.get_mut(at) {
            Some(slot) => *slot = element,
            None => self.elements.push(element),
        }
        self.open.push(at);
        at
    }

    /// End the open element; return its place. The tree's root ended when
    /// no element is open after it.
    pub fn end(&mut self) -> usize {
        self.open.pop().expect("an element is open")
    }

    /// Add an event of the reader to the tree, the root's start aside.
    pub fn add(&mut self, event: Event) {
        match event {
            Event::Start(start) => {
                self.start(start, None);
            }
            Event::End => {
                self.end();
            }
            Event::Text(text, line) => self.text(&text, line),
            Event::Node(line) => self.node(line),
        }
    }

    /// Give the tree the reader's events up to the end of the read that
    /// holds the last event it gave, while the tree's root is open, as
    /// lxml's tree holds them; then return the line of the element at `at`.
    /// The events are the tree's only: the caller stops reading.
    pub fn line_after_read(&mut self, reader: &mut Reader<'_>, at: usize) -> u64 {
        while self.is_open() {
            match reader.next_in_read() {
                Ok(Some(event)) => self.add(event),
                _ => break,
            }
        }
        self.line(at)
    }

    /// Add character data that ends on `line` to the open element.
    pub fn text(&mut self, text: &str, line: u64) {
        let Some(&at) = self.open.last() else { return };
        let element = &mut self.elements[at];
        if element.open {
            element.text.push_str(text);
        }
        // Character data joins the text node before it, whose line is then
        // the line of its last characters.
        match element.nodes.last_mut() {
            Some(Child::Text(last)) => *last = line,
            _ => element.nodes.push(Child::Text(line)),
        }
    }

    /// Add a node that is no element to the open element: a comment or a
    /// processing instruction that ends on `line`, or an entity reference.
    pub fn node(&mut self, line: Option<u64>) {
        let Some(&at) = self.open.last() else { return };
        let element = &mut self.elements[at];
        element.open = false;
        element
            .nodes
            .push(line.map_or(Child::Reference, Child::Mark));
    }

    /// Free an element once it is read, as the lxml frontends free it: empty
    /// it (lxml's `clear`), and drop the nodes before it in its parent, but
    /// the parent's text (`del parent[0]`, while it has a previous sibling).
    pub fn free(&mut self, at: usize) {
        let element = &mut self.elements[at];
        element.text.clear();
        element.nodes.clear();
        (element.kept, element.gone) = (0, 0);
        let (Some(parent_at), position) = (element.parent, element.position) else {
            return;
        };
        // The DDI-L frontend frees elements, and removes none: no node is gone.
        let parent = &mut self.elements[parent_at];
        let text = position > 0 && matches!(parent.nodes.first(), Some(Child::Text(_)));
        parent.nodes.drain(usize::from(text)..position);
        (parent.kept, parent.gone) = (0, 0);
        self.renumber(Some(parent_at), 0);
    }

    /// Return the value of an element's attribute, as lxml's `get` finds it.
    pub fn get(&self, at: usize, name: &str) -> Option<&str> {
        self.elements[at]
            .attributes
            .iter()
            .find(|(found, _)| found == name)
            .map(|(_, value)| value.as_str())
    }

    /// Empty an element as lxml's `clear` does: its text, its attributes,
    /// its child nodes and its tail go. After [`Tree::remove_before`], the
    /// element takes its tail's place, and its own place is removed, so the
    /// nodes after it keep theirs.
    pub fn clear_element(&mut self, at: usize) {
        let children: Vec<usize> = self.elements[at].children().collect();
        let element = &mut self.elements[at];
        element.text.clear();
        element.attributes.clear();
        element.nodes.clear();
        (element.kept, element.gone) = (0, 0);
        for child in children {
            self.drop_element(child);
        }
        let (Some(parent), position) = (self.elements[at].parent, self.elements[at].position)
        else {
            return;
        };
        let element = &mut self.elements[parent];
        if !matches!(element.nodes.get(position + 1), Some(Child::Text(_))) {
            return;
        }
        if element.kept + element.gone == position {
            element.nodes[position + 1] = Child::Element(at);
            element.gone += 1;
            self.elements[at].position = position + 1;
            self.compact(parent);
        } else {
            element.nodes.remove(position + 1);
            self.renumber(Some(parent), position + 1);
        }
    }

    /// Remove the nodes before the element at `at` among its parent's that
    /// `remove` accepts, each with its tail, as lxml's `remove` does. `remove`
    /// is given an element's place, or None for a comment, a processing
    /// instruction or an entity reference. It must keep again what it kept
    /// before among the same parent's nodes, which are not looked at again;
    /// the nodes after the element keep their places: so a parent's nodes
    /// cost linear time in all.
    pub fn remove_before(
        &mut self,
        at: usize,
        mut remove: impl FnMut(&Self, Option<usize>) -> bool,
    ) {
        let Some(parent) = self.elements[at].parent else {
            return;
        };
        let position = self.elements[at].position;
        let (first, gone) = (self.elements[parent].kept, self.elements[parent].gone);
        let mut kept = first;
        let mut removed = Vec::new();
        // A text node is the tail of the node before it, or the parent's text.
        let mut dropping = false;
        for from in first + gone..position {
            let node = self.elements[parent].nodes[from];
            let gone = match node {
                Child::Text(_) => dropping,
                Child::Element(child) => remove(self, Some(child)),
                Child::Mark(_) | Child::Reference => remove(self, None),
            };
            dropping = gone;
            if gone {
                if let Child::Element(child) = node {
                    removed.push(child);
                }
            } else {
                // What is kept joins the nodes kept before, in order.
                self.elements[parent].nodes[kept] = node;
                if let Child::Element(child) = node {
                    self.elements[child].position = kept;
                }
                kept += 1;
            }
        }
        let element = &mut self.elements[parent];
        (element.kept, element.gone) = (kept, position - kept);
        for child in removed {
            self.drop_element(child);
        }
        self.compact(parent);
    }

    /// Move out the removed nodes of an element once they are more than half
    /// of its nodes; each node after them is then moved for at least as many
    /// that were removed, so this costs linear time in all.
    fn compact(&mut self, at: usize) {
        let element = &mut self.elements[at];
        if element.gone * 2 <= element.nodes.len() {
            return;
        }
        let kept = element.kept;
        element.nodes.drain(kept..kept + element.gone);
        element.gone = 0;
        self.renumber(Some(at), kept);
    }

    /// Free the place of a removed element and of every element inside it.
    fn drop_element(&mut self, at: usize) {
        let mut stack = vec![at];
        while let Some(at) = stack.pop() {
            let element = std::mem::take(&mut self.elements[at]);
            stack.extend(element.children());
            self.free.push(at);
        }
    }

    /// Note the place of each child element among the nodes of `parent`,
    /// from the node at `from` on, when none of them is removed.
    fn renumber(&mut self, parent: Option<usize>, from: usize) {
        let Some(parent) = parent else { return };
        let moved: Vec<(usize, usize)> = self.elements[parent]
            .nodes
            .iter()
            .enumerate()
            .skip(from)
            .filter_map(|(position, node)| match node {
                Child::Element(child) => Some((*child, position)),
                _ => None,
            })
            .collect();
        for (child, position) in moved {
            self.elements[child].position = position;
        }
    }

    /// Remove every element, to read the next part of the document.
    pub fn clear(&mut self) {
        self.elements.clear();
        self.open.clear();
        self.free.clear();
    }

    /// Return the element's line, as lxml's `sourceline` gives it.
    pub fn line(&self, at: usize) -> u64 {
        let element = &self.elements[at];
        let line = self.line_at((element.parent, element.position), 0);
        u64::try_from(line).unwrap_or(element.start)
    }

    /// Return the node at `place`.
    fn node_at(&self, (parent, position): Place) -> Child {
        match parent {
            Some(parent) => self.elements[parent].nodes[position],
            None => Child::Element(0),
        }
    }

    /// Return the node after the one at `place`, among its parent's nodes.
    fn next(&self, (parent, position): Place) -> Option<Place> {
        let element = &self.elements[parent?];
        let next = if position + 1 == element.kept {
            element.kept + element.gone
        } else {
            position + 1
        };
        (next < element.nodes.len()).then_some((parent, next))
    }

    /// Return the node before the one at `place`, among its parent's nodes.
    fn previous(&self, (parent, position): Place) -> Option<Place> {
        let element = &self.elements[parent?];
        let after = if position == element.kept + element.gone {
            element.kept
        } else {
            position
        };
        after.checked_sub(1).map(|previous| (parent, previous))
    }

    /// Return the line of the node at `place` as `xmlGetLineNoInternal`
    /// finds it, `step` nodes into its search; -1 when it finds none.
    fn line_at(&self, place: Place, step: u32) -> i64 {
        if step >= LINE_STEPS {
            return -1;
        }
        let node = self.node_at(place);
        let line = match node {
            Child::Element(at) => self.elements[at].start,
            Child::Text(line) | Child::Mark(line) => line,
            Child::Reference => {
                // An entity reference asks the node before it, or else its parent.
                return match self.previous(place) {
                    Some(previous) if self.node_at(previous) != Child::Reference => {
                        self.line_at(previous, step + 1)
                    }
                    _ => match place.0 {
                        Some(parent) => {
                            let element = &self.elements[parent];
                            self.line_at((element.parent, element.position), step + 1)
                        }
                        None => -1,
                    },
                };
            }
        };
        let stored = i64::try_from(line.min(BIG_LINE)).unwrap_or(-1);
        if line < BIG_LINE {
            return stored;
        }
        let found = match node {
            Child::Text(line) => i64::try_from(line).unwrap_or(-1),
            Child::Element(at) if self.elements[at].live().next().is_some() => {
                let element = &self.elements[at];
                let first = if element.kept > 0 { 0 } else { element.gone };
                self.line_at((Some(at), first), step + 1)
            }
            _ => match self.next(place).or_else(|| self.previous(place)) {
                Some(sibling) => self.line_at(sibling, step + 1),
                None => -1,
            },
        };
        if found == -1 || found == stored {
            stored
        } else {
            found
        }
    }

    /// Return an element's stripped text, if any (`parsing.get_text`).
    pub fn text_of(&self, at: Option<usize>) -> Option<&str> {
        let found = py_strip(&self.elements[at?].text);
        (!found.is_empty()).then_some(found)
    }

    /// Return the first child element named `name` (`cdi._child`).
    pub fn child(&self, at: Option<usize>, name: &str) -> Option<usize> {
        self.elements[at?]
            .children()
            .find(|&child| self.elements[child].name == name)
    }

    /// Return the text of the first child named one of `names` that has
    /// text (`parsing.get_child_text`).
    pub fn child_text(&self, at: Option<usize>, names: &[&str]) -> Option<&str> {
        self.elements[at?]
            .children()
            .filter(|&child| names.contains(&self.elements[child].name.as_str()))
            .find_map(|child| self.text_of(Some(child)))
    }

    /// Return the element and every element inside it, in document order (lxml's `iter`).
    pub fn descendants(&self, at: usize) -> Vec<usize> {
        let mut found = Vec::new();
        let mut stack = vec![at];
        while let Some(at) = stack.pop() {
            found.push(at);
            stack.extend(self.elements[at].children().rev());
        }
        found
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::xml::{Document, Events, Reader};

    /// Read a document into a tree of its root; return the tree.
    fn tree(document: &str) -> Tree {
        let document = Document::new(document.to_string());
        let mut reader = Reader::new("f.xml", &document, false, Events::End);
        let mut tree = Tree::default();
        while let Some(event) = reader.next().expect("read") {
            match event {
                Event::Start(start) if !tree.is_open() => {
                    tree.start(start, Some(Rc::from("xx")));
                }
                event => tree.add(event),
            }
        }
        tree
    }

    /// Return the line of each element, by name.
    fn lines(document: &str) -> Vec<(String, u64)> {
        let tree = tree(document);
        (0..tree.elements.len())
            .map(|at| (tree.elements[at].name.clone(), tree.line(at)))
            .collect()
    }

    fn pad(document: &str) -> String {
        format!("<r>{}{document}</r>", "\n".repeat(70_000))
    }

    fn named(found: &[(String, u64)], name: &str) -> u64 {
        found.iter().find(|(found, _)| found == name).expect(name).1
    }

    #[test]
    fn a_line_before_65535_is_the_start_tag_line() {
        let found = lines("<a>\n<b\n/>x<c>y</c></a>");
        assert_eq!(found[0], ("a".to_string(), 1));
        assert_eq!(found[1], ("b".to_string(), 3));
        assert_eq!(found[2], ("c".to_string(), 3));
    }

    #[test]
    fn a_line_past_65535_is_found_as_lxml_finds_it() {
        // The values are lxml's own, with libxml2 2.14.
        let cases = [
            ("<a>\n  <b>x</b>\n</a>", [("a", 70_002), ("b", 70_002)]),
            ("<a><b>x</b></a>", [("a", 70_001), ("b", 70_001)]),
            ("<a>\n\n\n<b/></a>", [("a", 70_004), ("b", 70_004)]),
            (
                "<a><!-- c -->\n<b>x</b></a>",
                [("a", 70_002), ("b", 70_002)],
            ),
            ("<a><?p x?><b>y</b></a>", [("a", 70_001), ("b", 70_001)]),
            (
                "<a><![CDATA[\nx\n]]>\n<b/></a>",
                [("a", 70_004), ("b", 70_004)],
            ),
            ("<a>x&#65;\ny<b/></a>", [("a", 70_002), ("b", 70_002)]),
            ("<a>x\r\ny\r\n<b/></a>", [("a", 70_003), ("b", 70_003)]),
            ("<a/>\n<b/>\n", [("a", 70_002), ("b", 70_003)]),
            ("<a></a>", [("a", 70_001), ("r", 1)]),
        ];
        for (document, expected) in cases {
            let found = lines(&pad(document));
            for (name, line) in expected {
                assert_eq!(named(&found, name), line, "{document:?}: {name}");
            }
        }
    }

    #[test]
    fn a_search_that_finds_no_line_gives_65535() {
        // Two empty elements send the search to each other, then it stops.
        let found = lines(&pad("<q><a/><b/></q>"));
        assert_eq!(named(&found, "a"), 65_535);
        // An entity reference sends it to the element that holds it.
        let found = lines(&format!(
            "<!DOCTYPE r [<!ENTITY e \"x\">]>{}",
            pad("<a>&e;<b>t</b></a>")
        ));
        assert_eq!(named(&found, "a"), 65_535);
        assert_eq!(named(&found, "b"), 70_001);
        let found = lines(&format!(
            "<!DOCTYPE r [<!ENTITY e \"x\">]>{}",
            pad("<a><b>t</b>&e;</a>")
        ));
        assert_eq!(named(&found, "a"), 70_001);
        // A line of exactly 65535 is one libxml2 cannot tell from a later one.
        let found = lines(&format!("<r>{}<a>\n<b/></a></r>", "\n".repeat(65_533)));
        assert_eq!(named(&found, "a"), 65_534);
        assert_eq!(named(&found, "b"), 65_535);
    }

    #[test]
    fn the_root_inherits_a_language_and_its_children_inherit_the_root_s() {
        let tree = tree("<a><b xml:lang=\"fr\"><c/></b><d/></a>");
        let langs: Vec<Option<&str>> = tree
            .elements
            .iter()
            .map(|element| element.lang.as_deref())
            .collect();
        assert_eq!(langs, [Some("xx"), Some("fr"), Some("fr"), Some("xx")]);
        assert_eq!(tree.descendants(0), [0, 1, 2, 3]);
        assert_eq!(tree.child(Some(0), "d"), Some(3));
    }

    #[test]
    fn text_is_what_comes_before_the_first_child_node() {
        let tree = tree("<a> one <!--c--> two <b> three </b></a>");
        assert_eq!(tree.text_of(Some(0)), Some("one"));
        assert_eq!(tree.child_text(Some(0), &["b"]), Some("three"));
        assert_eq!(tree.child_text(Some(0), &["c"]), None);
    }

    #[test]
    fn clear_and_remove_change_the_tree_as_lxml_s_do() {
        let mut tree = tree("<r>t0<!--c-->t1<a x=\"1\">ta<b/>tb</a>tail<c/>tc<d/></r>");
        let named = |tree: &Tree, name: &str| {
            (0..tree.elements.len())
                .find(|&at| tree.elements[at].name == name)
                .expect(name)
        };
        let (a, b, d) = (named(&tree, "a"), named(&tree, "b"), named(&tree, "d"));
        assert_eq!(tree.get(a, "x"), Some("1"));
        // lxml's clear: the text, the attributes, the children and the tail go.
        tree.clear_element(a);
        assert_eq!(tree.get(a, "x"), None);
        assert!(tree.elements[a].children().next().is_none() && tree.elements[a].text.is_empty());
        assert_eq!(tree.elements[0].nodes.len(), 7);
        // Removing the nodes before `d` takes their tails, and keeps the root's text.
        let place = tree.elements[d].position;
        tree.remove_before(d, |tree, node| {
            node.is_none_or(|at| tree.elements[at].name != "c")
        });
        assert_eq!(
            tree.elements[0].live().collect::<Vec<_>>(),
            [
                Child::Text(1),
                Child::Element(named(&tree, "c")),
                Child::Text(1),
                Child::Element(d)
            ]
        );
        assert!(tree.elements[0].children().eq([named(&tree, "c"), d]));
        assert_eq!(tree.elements[d].position, place);
        assert_eq!(tree.previous((Some(0), place)), Some((Some(0), 2)));
        // The places of removed elements go to the next ones.
        let mut free = tree.free.clone();
        free.sort_unstable();
        assert_eq!(free, [a.min(b), a.max(b)]);
    }

    #[test]
    fn what_a_removal_kept_is_not_looked_at_again() {
        // As the Codebook frontend frees what it read in a generic element: each
        // `v` read removes the one read before it, and keeps comments and `x`.
        let mut tree = tree(&format!("<r>t{}</r>", "<!--c--><x/><v/>".repeat(1_000)));
        let mut looked = 0;
        while let Some(v) = (0..tree.elements.len()).find(|&at| tree.elements[at].name == "v") {
            tree.remove_before(v, |tree, node| {
                looked += 1;
                node.is_some_and(|at| tree.elements[at].name == "read")
            });
            tree.elements[v].name = "read".to_string();
        }
        assert!(looked < 4 * 1_000, "{looked} nodes looked at");
        let root = &tree.elements[0];
        assert_eq!(root.live().count(), 1 + 2 * 1_000 + 1);
        let children: Vec<usize> = root.children().collect();
        assert_eq!(children.len(), 1_001);
        assert!(
            children[..1_000]
                .iter()
                .all(|&at| tree.elements[at].name == "x")
        );
        assert_eq!(
            tree.elements[children[1_000]].position,
            root.nodes.len() - 1
        );
    }

    #[test]
    fn the_nodes_after_a_removal_keep_their_places() {
        // As the Codebook frontend frees each element of a read it holds: the
        // elements after it must not move each time, or a read of small
        // elements costs time in the square of their number.
        let count = 1_000;
        let mut tree = tree(&format!("<r>{}</r>", "<v/>\n".repeat(count)));
        let places = |tree: &Tree| -> Vec<usize> {
            (1..=count).map(|at| tree.elements[at].position).collect()
        };
        let mut moved = 0;
        for at in 1..=count {
            let before = places(&tree);
            tree.remove_before(at, |_, _| true);
            tree.clear_element(at);
            let after = places(&tree);
            moved += (at..count).filter(|&n| before[n] != after[n]).count();
        }
        assert!(moved < 4 * count, "{moved} moves");
        assert!(tree.elements[0].live().eq([Child::Element(count)]));
        assert!(tree.elements[0].nodes.len() < 4);
    }

    #[test]
    fn a_removed_sibling_no_longer_gives_a_line() {
        let mut tree = tree(&format!(
            "<r><p>{}</p><a>t</a><b/></r>",
            "\n".repeat(70_000)
        ));
        let b = (0..tree.elements.len())
            .find(|&at| tree.elements[at].name == "b")
            .expect("b");
        assert_eq!(tree.line(b), 70_001);
        tree.remove_before(b, |_, _| true);
        assert_eq!(tree.line(b), 65_535);
    }
}
