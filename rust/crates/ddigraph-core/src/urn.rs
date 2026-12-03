//! Identity, as `ddigraph.urn` writes it: the three kinds, their text forms,
//! their BLAKE3-128 keys, the content hash of a [`Derived`](Identity::Derived)
//! identity, and the order of DDI versions.

use std::collections::BTreeMap;

use serde::Serialize;

use crate::Error;
use crate::model::Value;

/// The name of the key scheme: BLAKE3, 128 bits, text form version 1.
pub const KEY_SCHEME: &str = "b3-128/1";

/// A node's identity (`ddigraph.urn.Identity`).
///
/// It serializes as `msgspec` encodes the tagged Python Structs: a map whose
/// `type` field names the kind.
#[derive(Clone, Debug, Eq, Hash, PartialEq, Serialize)]
#[serde(tag = "type", rename_all = "lowercase")]
pub enum Identity {
    /// A DDI URN: `urn:ddi:{agency}:{id}:{version}`.
    Urn {
        /// The maintaining agency.
        agency: String,
        /// The object's ID within the agency.
        id: String,
        /// The object's version, as written in the source.
        version: String,
    },
    /// An ID unique within one dataset: `urn:ddigraph:scoped:{dataset}:{local_id}`.
    Scoped {
        /// The dataset ID the load was given.
        dataset: String,
        /// The element's ID in its source file.
        local_id: String,
    },
    /// An element without an ID of its own:
    /// `urn:ddigraph:derived:{parent_key}:{role}:{content_hash}:{ordinal}`.
    Derived {
        /// The key of the element's parent node.
        parent_key: String,
        /// The element's role under its parent.
        role: String,
        /// [`content_hash`] of the element's own properties.
        content_hash: String,
        /// Counts siblings with the same parent, role and content, from 0.
        ordinal: u64,
    },
}

impl Identity {
    /// Return the identity's text form, as `ddigraph.urn.text` writes it.
    ///
    /// # Errors
    ///
    /// [`Error::Refused`] if a component is empty.
    pub fn text(&self) -> Result<String, Error> {
        Ok(match self {
            Self::Urn {
                agency,
                id,
                version,
            } => format!(
                "urn:ddi:{}:{}:{}",
                encode(agency)?,
                encode(id)?,
                encode(version)?
            ),
            Self::Scoped { dataset, local_id } => format!(
                "urn:ddigraph:scoped:{}:{}",
                encode(dataset)?,
                encode(local_id)?
            ),
            Self::Derived {
                parent_key,
                role,
                content_hash,
                ordinal,
            } => format!(
                "urn:ddigraph:derived:{}:{}:{}:{ordinal}",
                encode(parent_key)?,
                encode(role)?,
                encode(content_hash)?
            ),
        })
    }

    /// Return the node key of the identity: [`key`] of its [`text`](Self::text).
    ///
    /// # Errors
    ///
    /// [`Error::Refused`] if a component is empty.
    pub fn key(&self) -> Result<String, Error> {
        Ok(key(&self.text()?))
    }
}

/// Percent-encode one component as `urllib.parse.quote(component, safe="")`:
/// every byte of its UTF-8 outside `A-Z a-z 0-9 - . _ ~` becomes `%XX`.
fn encode(component: &str) -> Result<String, Error> {
    if component.is_empty() {
        return Err(Error::Refused(
            "An identity component cannot be empty".to_string(),
        ));
    }
    let mut encoded = String::with_capacity(component.len());
    for byte in component.bytes() {
        if byte.is_ascii_alphanumeric() || matches!(byte, b'-' | b'.' | b'_' | b'~') {
            encoded.push(char::from(byte));
        } else {
            encoded.push_str(&format!("%{byte:02X}"));
        }
    }
    Ok(encoded)
}

/// The key of an identity's text form: BLAKE3-128, as 32 lowercase hex characters.
pub fn key(text: &str) -> String {
    blake3::hash(text.as_bytes()).to_hex()[..32].to_string()
}

/// Return a stable hash of an element's own content, as `ddigraph.urn.content_hash` does.
///
/// It hashes the canonical MessagePack of the properties: one map, without
/// the empty lists, its keys sorted by UTF-8 bytes; a [`Text`](Value::Text)
/// is the map `{"lang": ..., "value": ...}`; a list keeps its order; an
/// integer takes its smallest form and a float is always float64.
pub fn content_hash(properties: &[(String, Value)]) -> String {
    let kept: BTreeMap<&str, &Value> = properties
        .iter()
        .filter(|(_, value)| !matches!(value, Value::List(items) if items.is_empty()))
        .map(|(name, value)| (name.as_str(), value))
        .collect();
    let encoded = crate::stream::encode(&kept);
    blake3::hash(&encoded).to_hex()[..32].to_string()
}

/// One part of a version, as `ddigraph.urn.version_key` orders it: a number
/// is `(0, its length without leading zeros, its digits)`, any other part
/// `(1, 0, the part)`.
pub type VersionPart<'a> = (u8, usize, &'a str);

/// Return a sort key that orders DDI versions by value (`ddigraph.urn.version_key`).
///
/// The version splits on `.` and `-`. A part of ASCII digits is a number,
/// compared by value however long it is; any other part is text, compared
/// by code point; at one position a number sorts before text.
pub fn version_key(version: &str) -> Vec<VersionPart<'_>> {
    version
        .split(['.', '-'])
        .map(|part| {
            if !part.is_empty() && part.bytes().all(|byte| byte.is_ascii_digit()) {
                let digits = part.trim_start_matches('0');
                (0, digits.len(), digits)
            } else {
                (1, 0, part)
            }
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use serde_json::Value as Json;

    use super::*;
    use crate::model::Text;

    fn golden() -> Json {
        let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../tests/fixtures/urn_golden.json");
        serde_json::from_str(&std::fs::read_to_string(path).expect("the golden file"))
            .expect("JSON")
    }

    fn string(value: &Json, name: &str) -> String {
        value[name].as_str().expect(name).to_string()
    }

    fn identity(value: &Json) -> Identity {
        match value["type"].as_str() {
            Some("urn") => Identity::Urn {
                agency: string(value, "agency"),
                id: string(value, "id"),
                version: string(value, "version"),
            },
            Some("scoped") => Identity::Scoped {
                dataset: string(value, "dataset"),
                local_id: string(value, "local_id"),
            },
            Some("derived") => Identity::Derived {
                parent_key: string(value, "parent_key"),
                role: string(value, "role"),
                content_hash: string(value, "content_hash"),
                ordinal: value["ordinal"].as_u64().expect("ordinal"),
            },
            other => panic!("not an identity type: {other:?}"),
        }
    }

    fn property(value: &Json) -> Value {
        match value {
            Json::String(text) => Value::Str(text.clone()),
            Json::Bool(flag) => Value::Bool(*flag),
            Json::Number(number) => match number.as_i64() {
                Some(integer) => Value::Int(integer),
                None => Value::Float(number.as_f64().expect("a float")),
            },
            Json::Array(items) => Value::List(items.iter().map(property).collect()),
            Json::Object(_) => Value::Text(Text {
                value: string(value, "value"),
                lang: value["lang"].as_str().map(str::to_string),
            }),
            Json::Null => panic!("a null property is dropped before it is hashed"),
        }
    }

    #[test]
    fn every_identity_has_its_golden_text_form_and_key() {
        let golden = golden();
        let vectors = golden["identities"].as_array().expect("identities");
        assert!(vectors.len() > 40);
        for vector in vectors {
            let found = identity(&vector["identity"]);
            assert_eq!(found.text().expect("text"), string(vector, "text"));
            assert_eq!(found.key().expect("key"), string(vector, "key"));
            assert_eq!(key(&string(vector, "text")), string(vector, "key"));
        }
        assert_eq!(golden["key_scheme"], KEY_SCHEME);
    }

    #[test]
    fn an_empty_component_is_refused() {
        let empty = Identity::Scoped {
            dataset: "d".to_string(),
            local_id: String::new(),
        };
        assert!(matches!(empty.text(), Err(Error::Refused(_))));
    }

    #[test]
    fn every_content_hash_has_its_golden_encoding() {
        let golden = golden();
        let vectors = golden["content_hash"]["vectors"]
            .as_array()
            .expect("vectors");
        assert!(vectors.len() > 10);
        for vector in vectors {
            let properties: Vec<(String, Value)> = vector["properties"]
                .as_object()
                .expect("properties")
                .iter()
                .filter(|(_, value)| !value.is_null())
                .map(|(name, value)| (name.clone(), property(value)))
                .collect();
            assert_eq!(
                content_hash(&properties),
                string(vector, "content_hash"),
                "{properties:?}"
            );
        }
    }

    #[test]
    fn versions_sort_in_their_golden_groups() {
        let golden = golden();
        let groups: Vec<Vec<String>> = golden["version_order"]["groups"]
            .as_array()
            .expect("groups")
            .iter()
            .map(|group| {
                group
                    .as_array()
                    .expect("a group")
                    .iter()
                    .map(|version| version.as_str().expect("a version").to_string())
                    .collect()
            })
            .collect();
        for (at, group) in groups.iter().enumerate() {
            for version in group {
                assert_eq!(version_key(version), version_key(&group[0]), "{version}");
                if let Some(next) = groups.get(at + 1) {
                    assert!(version_key(version) < version_key(&next[0]), "{version}");
                }
            }
        }
    }
}
