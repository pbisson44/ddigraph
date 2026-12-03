//! The IR types of `ddigraph.ir.model`, as `msgspec` decodes them.
//!
//! Each type serializes (with `rmp_serde::to_vec_named`) to the MessagePack
//! that `msgspec` decodes into the Python Struct of the same name: a map of
//! its fields. Properties keep the order they were set in.

use serde::Serialize;
use serde::ser::{SerializeMap, Serializer};

use crate::urn::Identity;

/// A string with its language, such as an `xml:lang` label.
///
/// The fields are in this order so that [`crate::urn::content_hash`], which
/// encodes it as a map with sorted keys, writes `lang` before `value`.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Text {
    /// Its BCP 47 language tag, or None when the source gives none.
    pub lang: Option<String>,
    /// The text.
    pub value: String,
}

/// A property value: a scalar, or a list of scalars of one type.
#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(untagged)]
pub enum Value {
    /// A string.
    Str(String),
    /// An integer.
    Int(i64),
    /// A finite float.
    Float(f64),
    /// A boolean.
    Bool(bool),
    /// A language-tagged string.
    Text(Text),
    /// A list of scalars, in order.
    List(Vec<Value>),
}

/// Named values, in the order they were set; they serialize as a map.
#[derive(Clone, Debug, PartialEq)]
pub struct Map<V>(pub Vec<(String, V)>);

impl<V> Default for Map<V> {
    fn default() -> Self {
        Self(Vec::new())
    }
}

impl<V> Map<V> {
    /// Set `name` to `value`: in place when it is set already, as a Python
    /// `dict` does, or else at the end.
    pub fn set(&mut self, name: &str, value: V) {
        match self.0.iter_mut().find(|(found, _)| found == name) {
            Some(entry) => entry.1 = value,
            None => self.0.push((name.to_string(), value)),
        }
    }
}

impl<V: Serialize> Serialize for Map<V> {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let mut map = serializer.serialize_map(Some(self.0.len()))?;
        for (name, value) in &self.0 {
            map.serialize_entry(name, value)?;
        }
        map.end()
    }
}

/// Where a node came from.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Provenance {
    /// The file path read, with forward slashes on every OS.
    pub source: String,
    /// The flavor it was read as.
    pub flavor: String,
    /// The source line of the element, when the parser knows it.
    pub line: Option<u64>,
}

/// A graph node.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Node {
    /// The key of the node's identity.
    pub key: String,
    /// The node's type, such as `CDIConcept`.
    pub label: String,
    /// The node's identity.
    pub identity: Identity,
    /// The properties the mapping spec gives this label.
    pub properties: Map<Value>,
    /// Where the node came from, when known.
    pub provenance: Option<Provenance>,
    /// For a stub of a reference that is not resolved, the reason.
    pub unresolved: Option<String>,
}

/// A directed graph relationship.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Relationship {
    /// The relationship type, such as `HAS_CATEGORY`.
    #[serde(rename = "type")]
    pub rel_type: String,
    /// The key of the start node.
    pub start: String,
    /// The key of the end node.
    pub end: String,
    /// The relationship's own properties.
    pub properties: Map<Value>,
    /// The position of an ordered reference, from 0.
    pub ordinal: Option<u64>,
    /// How the end was resolved, for a reference.
    pub resolution: Option<String>,
}

/// A batch of nodes and relationships from one stream.
#[derive(Clone, Debug, Default, PartialEq, Serialize)]
pub struct GraphChunk {
    /// The nodes.
    pub nodes: Vec<Node>,
    /// Relationships whose ends are in this chunk or an earlier one.
    pub relationships: Vec<Relationship>,
}

/// Two elements of one stream that claimed the same key; the first was kept.
#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Conflict {
    /// The key both claimed.
    pub key: String,
    /// The label of the node kept.
    pub label: String,
    /// Where the kept element came from.
    pub kept: Option<Provenance>,
    /// Where the dropped one came from.
    pub dropped: Option<Provenance>,
}

/// What a frontend found while it parsed, beyond the chunks.
#[derive(Clone, Debug, Default, PartialEq, Serialize)]
pub struct ParseReport {
    /// Elements dropped because an earlier one had their key.
    pub conflicts: Vec<Conflict>,
    /// References read.
    pub references: u64,
    /// References whose end was found.
    pub resolved: u64,
    /// References not resolved, counted by reason, in the order the reasons are first met.
    pub unresolved: Map<u64>,
}

/// The longest language tag a source may give, as `ddigraph.ir.model` has
/// it: each text holds its language, so a longer one would be copied into
/// each text it is in force for.
const LONGEST_LANGUAGE_TAG: usize = 255;

/// Return a source's language as the IR holds it (`ddigraph.ir.model.language_tag`).
///
/// The value is stripped and `_` becomes `-`; the result is kept only if it
/// has the syntax of `xs:language` and at most 255 characters.
pub fn language_tag(value: Option<&str>) -> Option<String> {
    let tag = py_strip(value.unwrap_or(""));
    if tag.len() > LONGEST_LANGUAGE_TAG {
        return None;
    }
    let tag = tag.replace('_', "-");
    let mut parts = tag.split('-');
    let first = parts.next().unwrap_or("");
    let valid = (1..=8).contains(&first.len())
        && first.bytes().all(|byte| byte.is_ascii_alphabetic())
        && parts.all(|part| {
            (1..=8).contains(&part.len()) && part.bytes().all(|byte| byte.is_ascii_alphanumeric())
        });
    valid.then_some(tag)
}

/// Return a text property and its translations, as a frontend writes them
/// (`ddigraph.ir.model.split_texts`): the first text of each language of
/// `texts`, which are in document order, two tags that differ only in case
/// being one language. `name` holds the primary text: the one with no
/// language if there is one, or else the one whose tag sorts first, without
/// regard to case. `{name}_translations` and `{name}_translation_langs`
/// hold the others and their tags, in that order, when there are some.
pub fn split_texts(name: &str, texts: Vec<Text>) -> Vec<(String, Value)> {
    let order = |text: &Text| {
        (
            text.lang.is_some(),
            text.lang.as_deref().unwrap_or("").to_ascii_lowercase(),
        )
    };
    let mut kept: Vec<Text> = Vec::new();
    for text in texts {
        let lang = text.lang.as_deref().map(str::to_ascii_lowercase);
        let seen = kept
            .iter()
            .any(|found| found.lang.as_deref().map(str::to_ascii_lowercase) == lang);
        if !seen {
            kept.push(text);
        }
    }
    kept.sort_by_key(order);
    let mut kept = kept.into_iter();
    let Some(primary) = kept.next() else {
        return Vec::new();
    };
    let mut found = vec![(name.to_string(), Value::Text(primary))];
    let (values, langs): (Vec<Value>, Vec<Value>) = kept
        .map(|text| {
            (
                Value::Str(text.value),
                Value::Str(text.lang.unwrap_or_default()),
            )
        })
        .unzip();
    if !values.is_empty() {
        found.push((format!("{name}_translations"), Value::List(values)));
        found.push((format!("{name}_translation_langs"), Value::List(langs)));
    }
    found
}

/// Return `user_ids` and `user_id_types` for some `(type, value)` pairs
/// (`ddigraph.ir.model.user_id_properties`): two lists in step, sorted by
/// type then value, each pair once, and nothing when there is no pair.
pub fn user_id_properties(pairs: Vec<(String, String)>) -> Vec<(String, Value)> {
    let mut pairs = pairs;
    pairs.sort();
    pairs.dedup();
    if pairs.is_empty() {
        return Vec::new();
    }
    let (types, values): (Vec<Value>, Vec<Value>) = pairs
        .into_iter()
        .map(|(kind, value)| (Value::Str(kind), Value::Str(value)))
        .unzip();
    vec![
        ("user_ids".to_string(), Value::List(values)),
        ("user_id_types".to_string(), Value::List(types)),
    ]
}

/// Return whether Python's `str.isspace()` is true for `c`.
pub fn is_py_space(c: char) -> bool {
    c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c)
}

/// Return `text` without the leading and trailing characters Python's
/// `str.strip()` removes: those `str.isspace()` is true for.
pub fn py_strip(text: &str) -> &str {
    text.trim_matches(is_py_space)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn text(value: &str, lang: Option<&str>) -> Text {
        Text {
            lang: lang.map(str::to_string),
            value: value.to_string(),
        }
    }

    fn strs(values: &[&str]) -> Value {
        Value::List(
            values
                .iter()
                .map(|value| Value::Str(value.to_string()))
                .collect(),
        )
    }

    #[test]
    fn the_primary_text_has_no_language_or_the_tag_that_sorts_first() {
        let texts = vec![text("Oui", Some("fr")), text("Yes", Some("en"))];
        assert_eq!(
            split_texts("label", texts),
            [
                ("label".to_string(), Value::Text(text("Yes", Some("en")))),
                ("label_translations".to_string(), strs(&["Oui"])),
                ("label_translation_langs".to_string(), strs(&["fr"])),
            ]
        );
        let texts = vec![text("Yes", Some("en")), text("Plain", None)];
        assert_eq!(
            split_texts("label", texts)[0].1,
            Value::Text(text("Plain", None))
        );
    }

    #[test]
    fn each_language_keeps_its_first_text() {
        let texts = vec![
            text("One", Some("en")),
            text("Two", Some("EN")),
            text("Un", None),
            text("Deux", None),
        ];
        assert_eq!(
            split_texts("name", texts),
            [
                ("name".to_string(), Value::Text(text("Un", None))),
                ("name_translations".to_string(), strs(&["One"])),
                ("name_translation_langs".to_string(), strs(&["en"])),
            ]
        );
        assert_eq!(split_texts("name", Vec::new()), []);
        assert_eq!(split_texts("name", vec![text("One", Some("en"))]).len(), 1);
    }

    #[test]
    fn a_language_tag_is_kept_only_with_the_syntax_of_xs_language() {
        assert_eq!(language_tag(Some(" en_US ")), Some("en-US".to_string()));
        assert_eq!(language_tag(Some("zh-Hant")), Some("zh-Hant".to_string()));
        assert_eq!(language_tag(Some("en-")), None);
        assert_eq!(language_tag(Some("")), None);
        assert_eq!(language_tag(Some("toolonglang")), None);
        assert_eq!(language_tag(Some("1en")), None);
        assert_eq!(language_tag(Some("en US")), None);
        assert_eq!(language_tag(None), None);
        let longest = format!("a{}-x", "-abcdefgh".repeat(28));
        assert_eq!(longest.len(), 255);
        assert_eq!(language_tag(Some(&longest)), Some(longest.clone()));
        assert_eq!(language_tag(Some(&format!("{longest}y"))), None);
    }

    #[test]
    fn strip_removes_what_python_strips() {
        assert_eq!(py_strip("\u{a0}\u{1f} x \u{3000}\u{85}"), "x");
        assert_eq!(py_strip("\u{200b}x"), "\u{200b}x");
    }

    #[test]
    fn user_ids_are_sorted_by_type_then_value_each_once() {
        let pair = |kind: &str, value: &str| (kind.to_string(), value.to_string());
        let pairs = vec![
            pair("SSME", "CL5"),
            pair("IMDB", "100"),
            pair("", "x"),
            pair("IMDB", "100"),
        ];
        assert_eq!(
            user_id_properties(pairs),
            vec![
                ("user_ids".to_string(), strs(&["x", "100", "CL5"])),
                ("user_id_types".to_string(), strs(&["", "IMDB", "SSME"])),
            ]
        );
        assert_eq!(user_id_properties(Vec::new()), Vec::new());
    }

    #[test]
    fn a_map_sets_a_name_in_place() {
        let mut map = Map::default();
        map.set("a", 1);
        map.set("b", 2);
        map.set("a", 3);
        assert_eq!(map.0, vec![("a".to_string(), 3), ("b".to_string(), 2)]);
    }
}
