//! The XML reader: well-formed XML only, with the safety limits the lxml
//! engine applies (`ddigraph.utils.parsing`).
//!
//! It reads the document as libxml2 builds lxml's tree, for what a frontend
//! reads of it: each element's local name, the `xml:lang` in force at it and
//! the line of its start tag's `>`, and the text between nodes, with
//! character references and the predefined entities expanded and line ends
//! normalized. A comment, a processing instruction and a reference to a
//! declared entity are [`Event::Node`]s: like lxml's children, they end the
//! text an element starts with. Each text and each comment or instruction
//! comes with the line it ends on, which is the line libxml2 gives its node:
//! [`crate::tree`] finds lxml's `sourceline` from these lines. Entities are never
//! expanded in text, and nothing is fetched: no external DTD, no external
//! entity. An entity a DTD declares is expanded in attribute values only, as
//! libxml2 does. The internal subset's declarations are checked, and its
//! attribute defaults hold as libxml2 holds them without a DTD loaded: a
//! defaulted namespace declaration binds its prefix, and a defaulted
//! `xml:lang` is the element's.
//!
//! Like lxml, it refuses a DTD that declares an entity with markup in its
//! text ([`Error::Refused`]), and stops with [`Error::Limit`] at libxml2's
//! limits: a text node, an attribute value, a comment or a CDATA section
//! over 10 MB (1 GB with `huge_tree`), a name over 50,000 bytes (10 MB), a
//! tree or a content model deeper than 256 levels (2,048), entities nested
//! more than 19 deep (39), and entities that expand past 1 MB to more than 5
//! times the bytes read, in the document or in the text of an entity, or
//! refer to themselves. `huge_tree` lifts none of the last three. And it
//! follows libxml2's input buffer, which lxml feeds 32 KB at a time and which
//! holds at most 10 MB (1 GB) before the parser at the end of a read: a
//! piece of markup that libxml2 must have whole, with the bytes it kept
//! before it, passes that limit. libxml2 checks it once it has parsed the
//! whole read, so the read's events come before that error.
//!
//! libxml2 parses a whole read before lxml gives the frontend its events,
//! and lxml searches libxml2's log for a safety limit at every 1,000th
//! event the frontend gets ([`Events`]), and after the root's start tag for
//! DDI-L ([`Reader::search`]). So a limit later in that read stops the
//! reading there, before what the frontend would meet first: at these
//! events the reader parses ahead to the read's end. Some limits libxml2
//! logs and reads past, dropping what passed them: a name too long in an
//! attribute, an entity reference or a processing instruction, a CDATA
//! section, an entity's text or an attribute's default too long, and
//! entities nested too deep in an attribute value. lxml raises the first of
//! them at its next search, at the end of the document, or in place of a
//! later limit, and so does the reader. An attribute value over the limit
//! that libxml2 keeps as it is, lxml refuses at its element's first event:
//! the reader hands it over then ([`Oversized`]), for the frontend to refuse
//! with the element's line.
//!
//! libxml2 hands character data over as it parses it, once it has 300 bytes
//! of it, up to the end of a read, and the text node takes the line of the
//! part it got last. So the reader gives text in parts, one for each read
//! that cuts it, each with the read that holds it ([`Reader::last_read`]).
//! A read ends where libxml2 takes it to: before a last byte 0x0D, which
//! `xmlParseChunk` holds back for the next read, and, but in UTF-8, whose
//! bytes libxml2 reads as they are, before a character the read cuts.
//!
//! Any other error is [`Error::Xml`]: where lxml would recover from a syntax
//! error, the reader stops. So it also refuses what lxml reads past unless it
//! parses strictly: a colon in a processing instruction's target or an
//! entity's name, a namespace name that is no URI, and an entity whose text
//! is no well-formed content where it is read.

use std::collections::{HashMap, HashSet, VecDeque};
use std::rc::Rc;

use quick_xml::events::Event as XmlEvent;

use crate::Error;

/// The namespace the `xml` prefix is bound to.
const XML_NAMESPACE: &str = "http://www.w3.org/XML/1998/namespace";
/// The namespace of `xmlns` attributes, which no prefix may be bound to.
const XMLNS_NAMESPACE: &str = "http://www.w3.org/2000/xmlns/";

/// libxml2's largest text node, attribute value, comment or piece of markup, in bytes.
const MAX_TEXT: usize = 10_000_000;
/// How many bytes of a file lxml's `iterparse` reads, and feeds libxml2's
/// push parser, at a time.
const READ_SIZE: usize = 32_768;
/// How many events a frontend gets between two of lxml's searches of
/// libxml2's log for a safety limit (`parsing._ERROR_COUNT_EVERY`).
const SEARCH_EVERY: u64 = 1_000;
/// How far libxml2's push parser lets its buffer run behind it before it
/// shrinks it, as a read's parse begins.
const SHRINK_AFTER: usize = 4_096;
/// What libxml2 keeps of its buffer behind the parser when it shrinks it (`LINE_LEN`).
const KEPT_BEHIND: usize = 80;
/// The character data libxml2's push parser waits for when it has no end to
/// it (`XML_PARSER_BIG_BUFFER_SIZE`).
const CHAR_DATA_WAIT: usize = 300;
/// The same with `huge_tree`.
const MAX_HUGE_TEXT: usize = 1_000_000_000;
/// libxml2's longest name, in bytes.
const MAX_NAME: usize = 50_000;
/// The same with `huge_tree`.
const MAX_HUGE_NAME: usize = 10_000_000;
/// libxml2's deepest tree.
const MAX_DEPTH: usize = 256;
/// The same with `huge_tree`.
const MAX_HUGE_DEPTH: usize = 2048;
/// libxml2's deepest nesting of groups in an element's content model.
const MAX_GROUPS: usize = 256;
/// The same with `huge_tree`.
const MAX_HUGE_GROUPS: usize = 2048;
/// libxml2's deepest nesting of entities, counting the document.
const MAX_NESTING: usize = 20;
/// The same with `huge_tree`.
const MAX_HUGE_NESTING: usize = 40;
/// The bytes entities may expand to before the amplification limit applies.
const ALLOWED_EXPANSION: u64 = 1_000_000;
/// What libxml2 adds to the expanded size for each entity reference.
const ENTITY_COST: u64 = 20;
/// How many times the bytes read entities may expand to, past [`ALLOWED_EXPANSION`].
const MAX_AMPLIFICATION: u64 = 5;

/// What a user can do about a limit `huge_tree` lifts (`parsing._HUGE_TREE_HINT`).
const HUGE_TREE_HINT: &str = "libxml2 stops at a text node over 10 MB, a tree deeper than 256 \
    levels or a name over 50,000 characters, which guards against decompression-bomb style \
    input. If you trust the file, set DDIGRAPH_XML_HUGE_TREE=true (the xml_huge_tree setting, \
    or huge_tree=True for the Python functions that take it) and run again.";
/// The same once `huge_tree` is on (`parsing._HARD_LIMIT_HINT`).
const HARD_LIMIT_HINT: &str = "The xml_huge_tree setting is already on, and libxml2 does not go \
    past this limit even then, so the file cannot be read as it is.";
/// libxml2's message for an entity bomb.
const AMPLIFICATION: &str =
    "Maximum entity amplification factor exceeded, see xmlCtxtSetMaxAmplification.";
/// libxml2's message when its input buffer passes its limit.
const BUFFER_LIMIT: &str =
    "Resource limit exceeded: Buffer size limit exceeded, try XML_PARSE_HUGE";
/// libxml2's message when a text node passes its limit.
const TEXT_LIMIT: &str = "Resource limit exceeded: Text node too long, try XML_PARSE_HUGE";
/// libxml2's message for a name too long.
const NAME_LIMIT: &str = "Name too long: Name";
/// libxml2's message for an attribute value it must copy past its limit.
const ATTRIBUTE_LIMIT: &str = "Resource limit exceeded: AttValue length too long";
/// libxml2's message for entities nested too deep.
const NESTING_LIMIT: &str = "Maximum entity nesting depth exceeded";
/// How many bytes short of the limit libxml2 gives up a CDATA section or a
/// processing instruction: its buffer must hold 5 more than it copied.
const BUFFER_SPARE: usize = 5;
/// How many bytes an attribute value's copy must have to spare for libxml2
/// to add a character a reference stands for (`xmlSBufAddChar`).
const CHAR_SPARE: usize = 4;
/// The hint for an entity bomb, which `huge_tree` never lifts.
const BOMB_HINT: &str = "The file's entities expand far beyond its own size, so it is not read.";

/// The events a frontend asks lxml's `iterparse` for, which
/// `parsing.checked_events` counts to search libxml2's log at every 1,000th.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Events {
    /// `events=("end",)`, as the DDI-L frontends ask.
    End,
    /// `events=("start", "end")`, as the DDI-CDI frontend asks.
    StartEnd,
}

/// What the reader gives a frontend.
#[derive(Debug, PartialEq)]
pub enum Event {
    /// An element starts.
    Start(Start),
    /// The element started last ends.
    End,
    /// Character data, of the text node the reader is in, and the line it
    /// ends on.
    Text(String, u64),
    /// A comment, a processing instruction or an entity reference: a node
    /// that is not an element, and ends the text node before it. A comment
    /// or an instruction comes with the line it ends on; an entity
    /// reference, which has no line in lxml, with None.
    Node(Option<u64>),
}

/// An element's start tag.
#[derive(Debug, PartialEq)]
pub struct Start {
    /// The element's local name, without its prefix.
    pub name: String,
    /// The `xml:lang` the element has, if any: its own, or else the default
    /// or fixed value the DTD declares for it, as lxml's `get` reads it.
    /// Shared, as the elements that inherit it share it.
    pub lang: Option<Rc<str>>,
    /// Its attributes as lxml's `get` finds them, as (name as written,
    /// value): its own, namespace declarations aside, then the default or
    /// fixed values the DTD declares for the others.
    pub attributes: Vec<(String, String)>,
    /// The line of the start tag's `>`, from 1: the line libxml2 gives the element.
    pub line: u64,
    /// Its first attribute over libxml2's limit, which lxml refuses.
    pub oversized: Option<Oversized>,
    /// The namespaces of its name and attributes, when a validator reads
    /// along ([`Reader::check`]).
    pub names: Option<Box<Names>>,
}

/// The namespaces of an element's name and attributes, for the validator.
#[derive(Debug, PartialEq)]
pub struct Names {
    /// The element's namespace, empty for none.
    pub element: String,
    /// How many of [`Start::attributes`] the tag has: those after them are
    /// defaults the DTD gives, which libxml2 does not add to the tree.
    pub own: usize,
    /// The namespace of each of the tag's attributes, empty for none.
    pub attributes: Vec<String>,
}

/// How libxml2's push parser waits at a piece of the document.
#[derive(Clone, Copy, Debug)]
enum Piece {
    /// Markup, which it parses only once it has the whole of it.
    Markup,
    /// Character data, which it reads as it comes, unless it has less than
    /// [`CHAR_DATA_WAIT`] bytes of it and no end.
    Text,
    /// White space outside the root, which it reads as it comes.
    Blanks,
}

/// Where the reader is, around the root element.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Root {
    Before,
    Inside,
    After,
}

/// An entity a DTD declares.
#[derive(Debug)]
struct Entity {
    name: String,
    /// Its replacement text, or None for an external entity.
    content: Option<String>,
    /// Whether it is an unparsed (`NDATA`) entity.
    unparsed: bool,
}

/// The values an attribute type allows, which libxml2 checks a default
/// value against (`xmlValidateAttributeValueInternal`). It normalizes the
/// spaces of a value of any type but CDATA.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Kind {
    /// CDATA: any text.
    Text,
    /// ID, IDREF, ENTITY or a notation type: a name.
    Name,
    /// IDREFS or ENTITIES: names.
    Names,
    /// NMTOKEN: a name token.
    Token,
    /// NMTOKENS or an enumeration: name tokens.
    Tokens,
}

impl Kind {
    /// Return whether the type allows `value`, its spaces normalized. Like
    /// libxml2, it lets name tokens start with blanks, but not one name token.
    fn allows(self, value: &str) -> bool {
        let token =
            |token: &str| !token.is_empty() && token.chars().all(|c| c == ':' || is_name_char(c));
        match self {
            Kind::Text => true,
            Kind::Name => is_name(value),
            Kind::Names => value.split(' ').all(is_name),
            Kind::Token => token(value),
            Kind::Tokens => value
                .trim_start_matches([' ', '\t', '\n', '\r'])
                .split(' ')
                .all(token),
        }
    }
}

/// An attribute an attribute-list declaration declares.
#[derive(Debug)]
struct Declared {
    /// Its name as written.
    name: String,
    /// Its default or fixed value, if it has one.
    value: Option<String>,
    /// Its type.
    kind: Kind,
}

/// libxml2's copy of an attribute value (`xmlSBuf`), measured as
/// [`Reader::attribute_value`] reads the value: libxml2 adds each part of
/// it, and refuses, and logs, a part that would pass its limit.
#[derive(Debug)]
struct ValueCopy {
    /// The bytes the copy holds.
    size: usize,
    /// Its limit.
    max: usize,
    /// Where the part libxml2 has read but not added yet starts in the value.
    end: usize,
    /// Whether it added a part: a value it never copied, libxml2 reads in
    /// its input, from the last part it has read.
    started: bool,
    /// Whether it refused a part.
    over: bool,
}

impl ValueCopy {
    /// Add to the copy what `value` holds past its last part, as a part
    /// that must leave `spare` bytes, or else its own length, to spare.
    fn add(&mut self, value: &str, spare: usize) {
        let length = value.len() - self.end;
        self.end = value.len();
        if length == 0 {
            return;
        }
        if self.max - self.size < spare.max(length) {
            self.over = true;
        } else {
            self.started = true;
            self.size += length;
        }
    }
}

/// What the internal subset declares.
#[derive(Debug, Default)]
struct Dtd {
    /// The entities, the first declaration of each, in the order declared.
    entities: Vec<Entity>,
    /// The general entities, by name: their place in `entities`.
    general: HashMap<String, usize>,
    /// The parameter entities, by name.
    parameter: HashMap<String, usize>,
    /// The attributes declared for each element, by the element's name as
    /// written. libxml2 keeps the first declaration of an attribute.
    attributes: HashMap<String, Vec<Declared>>,
    /// Whether the DOCTYPE names an external subset.
    external_subset: bool,
    /// Whether the internal subset refers to a parameter entity.
    parameter_references: bool,
    /// Whether it declares an element, an attribute list or a notation.
    /// libxml2 checks those as it reads them, and adds the values of an
    /// attribute of type ID to the IDs the XSD validator counts; the
    /// validator does neither, so it leaves such a file to lxml.
    declarations: bool,
}

/// A document's text, and where each of lxml's reads of its file ends in it.
#[derive(Debug)]
pub struct Document {
    /// The text, decoded.
    pub text: String,
    /// Where each read of [`READ_SIZE`] bytes ends in libxml2's buffer, the
    /// last at the text's end. The buffer is checked at each.
    reads: Vec<usize>,
    /// How many bytes libxml2's buffer holds before the text: the byte order
    /// mark of a UTF-8 file, which it keeps as it is.
    ahead: usize,
    /// Where libxml2's buffer starts first: past the encoding name of an
    /// 8-bit file, where it drops what it has read to decode the rest.
    base: usize,
}

#[cfg(test)]
impl Document {
    /// Return the document of a UTF-8 file with no byte order mark.
    pub fn new(text: String) -> Self {
        let mut reads = read_ends(text.as_bytes());
        reads.push(text.len());
        Self {
            text,
            reads,
            ahead: 0,
            base: 0,
        }
    }
}

/// Return the bytes a character takes in UTF-16.
fn utf16_width(c: char) -> usize {
    2 * c.len_utf16()
}

/// Return the byte a character takes in an 8-bit encoding.
fn byte_width(_: char) -> usize {
    1
}

/// Return where each of lxml's reads of a file's `bytes` but the last ends,
/// as libxml2 takes it: a read of [`READ_SIZE`] bytes whose last byte is
/// 0x0D (a `\r` in UTF-8) ends before it, as `xmlParseChunk` holds it back
/// for the next read.
fn read_ends(bytes: &[u8]) -> Vec<usize> {
    (1..)
        .map(|count| count * READ_SIZE)
        .take_while(|&end| end < bytes.len())
        .map(|end| end - usize::from(bytes[end - 1] == 0x0D))
        .collect()
}

/// Return where each read that `ends` at a byte of the file ends in its
/// decoded `text`, which starts at byte `start` of the file and whose
/// characters take `width` bytes each in it: before the first character the
/// read does not hold whole, as libxml2 decodes only those. The last read
/// ends at the text's end.
fn reads(text: &str, start: usize, ends: &[usize], width: fn(char) -> usize) -> Vec<usize> {
    let mut reads = Vec::with_capacity(ends.len() + 1);
    let mut chars = text.char_indices().peekable();
    let mut byte = start;
    for &end in ends {
        while let Some(&(_, c)) = chars.peek()
            && byte + width(c) <= end
        {
            byte += width(c);
            chars.next();
        }
        reads.push(chars.peek().map_or(text.len(), |&(at, _)| at));
    }
    reads.push(text.len());
    reads
}

/// Return the document: its bytes decoded as libxml2 decodes them.
///
/// A byte order mark, or else the first bytes, tell UTF-16 apart; an 8-bit
/// document is in the encoding its declaration names, UTF-8 by default. The
/// reader decodes UTF-8, US-ASCII, ISO-8859-1 to ISO-8859-16, windows-874,
/// windows-1250 to windows-1254, windows-1256, windows-1257, KOI8-R and
/// IBM866, under their usual names, as libxml2 decodes them with
/// iconv. It refuses any other encoding, although lxml may read it.
///
/// # Errors
///
/// [`Error::Xml`] for an encoding the reader does not know, or bytes that
/// are not in the document's encoding.
pub fn decode(path: &str, bytes: Vec<u8>) -> Result<Document, Error> {
    let ends = read_ends(&bytes);
    let decoded = decode_text(path, bytes)?;
    let reads = match decoded.width {
        // libxml2 reads a UTF-8 file's bytes as they are: its reads end at
        // the very bytes they end at, which may cut a character.
        None => ends
            .iter()
            .copied()
            .chain([decoded.text.len() + decoded.ahead])
            .collect(),
        Some(width) => {
            let mut reads = reads(&decoded.text, decoded.start, &ends, width);
            for read in &mut reads {
                *read += decoded.ahead;
            }
            reads
        }
    };
    Ok(Document {
        text: decoded.text,
        reads,
        ahead: decoded.ahead,
        base: decoded.base,
    })
}

/// A file decoded.
struct Decoded {
    /// Its text.
    text: String,
    /// Where the text starts in the file, past a byte order mark.
    start: usize,
    /// The bytes each character takes in the file, or None for UTF-8, whose
    /// bytes libxml2 reads as they are.
    width: Option<fn(char) -> usize>,
    /// What libxml2's buffer holds before the text (see [`Document`]).
    ahead: usize,
    /// Where libxml2's buffer starts first (see [`Document`]).
    base: usize,
}

/// Decode a file's bytes, as [`decode`] says.
fn decode_text(path: &str, mut bytes: Vec<u8>) -> Result<Decoded, Error> {
    let invalid = |bytes: &[u8], offset: usize| Error::Xml {
        path: path.to_string(),
        line: 1 + bytes[..offset]
            .iter()
            .filter(|&&byte| byte == b'\n')
            .count() as u64,
        column: 1,
        message: "Invalid bytes in character encoding".to_string(),
    };
    let utf8 = |bytes: Vec<u8>, start: usize| -> Result<Decoded, Error> {
        let text = String::from_utf8(bytes).map_err(|error| {
            let offset = error.utf8_error().valid_up_to();
            invalid(error.as_bytes(), offset)
        })?;
        Ok(Decoded {
            text,
            start,
            width: None,
            ahead: start,
            base: 0,
        })
    };
    let utf16 = |data: &[u8], little: bool, start: usize| -> Result<Decoded, Error> {
        let units = data.chunks(2).map(|pair| match (pair, little) {
            ([low, high], true) => u16::from_le_bytes([*low, *high]),
            ([high, low], false) => u16::from_be_bytes([*high, *low]),
            _ => 0xFFFF,
        });
        let text = char::decode_utf16(units)
            .map(|unit| unit.map_err(|_| invalid(data, 0)))
            .collect::<Result<String, Error>>()?;
        Ok(Decoded {
            text,
            start,
            width: Some(utf16_width),
            ahead: 0,
            base: 0,
        })
    };
    let unsupported = |label: &str| Error::Xml {
        path: path.to_string(),
        line: 1,
        column: 1,
        message: format!("Unsupported encoding: {label}"),
    };
    match bytes.as_slice() {
        [0xFF, 0xFE, 0x00, 0x00, ..]
        | [0x00, 0x00, 0xFE, 0xFF, ..]
        | [0x3C, 0x00, 0x00, 0x00, ..]
        | [0x00, 0x00, 0x00, 0x3C, ..] => return Err(unsupported("UTF-32")),
        [0xEF, 0xBB, 0xBF, ..] => {
            bytes.drain(..3);
            return utf8(bytes, 3);
        }
        [0xFF, 0xFE, rest @ ..] => return utf16(rest, true, 2),
        [0xFE, 0xFF, rest @ ..] => return utf16(rest, false, 2),
        [0x3C, 0x00, 0x3F, 0x00, ..] => return utf16(&bytes, true, 0),
        [0x00, 0x3C, 0x00, 0x3F, ..] => return utf16(&bytes, false, 0),
        _ => {}
    }
    let (label, base) = declared_encoding(&bytes).unwrap_or_else(|| ("UTF-8".to_string(), 0));
    let high = match known_name(&label.to_ascii_uppercase()) {
        "UTF-8" | "UTF8" => return utf8(bytes, 0),
        "UTF-16" | "UTF16" => {
            return Err(Error::Xml {
                path: path.to_string(),
                line: 1,
                column: 1,
                message: "Document labelled UTF-16 but has UTF-8 content".to_string(),
            });
        }
        "ISO-8859-1" | "ISO_8859-1" | "ISO8859-1" | "LATIN1" | "L1" => (0x80..=0xFF_u8)
            .map(|byte| Some(char::from(byte)))
            .collect(),
        "US-ASCII" | "ASCII" => vec![None; 128],
        upper => single_byte(upper).ok_or_else(|| unsupported(&label))?,
    };
    let text = bytes
        .iter()
        .enumerate()
        .map(|(offset, &byte)| {
            match byte {
                0..0x80 => Some(char::from(byte)),
                _ => high[usize::from(byte - 0x80)],
            }
            .ok_or_else(|| invalid(&bytes, offset))
        })
        .collect::<Result<String, Error>>()?;
    Ok(Decoded {
        text,
        start: 0,
        width: Some(byte_width),
        ahead: 0,
        base,
    })
}

/// Return the name [`decode_text`] knows of the encoding an upper-case
/// label names, for another name libxml2 and iconv give it.
fn known_name(label: &str) -> &str {
    match label {
        "ANSI_X3.4-1968" | "ANSI_X3.4-1986" | "ISO646-US" | "ISO-IR-6" | "IBM367" | "CP367"
        | "US" | "CSASCII" => "US-ASCII",
        "ISO-LATIN-1" | "ISO-IR-100" | "IBM819" | "CP819" | "CSISOLATIN1" => "ISO-8859-1",
        "LATIN2" | "L2" | "ISO-IR-101" | "CSISOLATIN2" => "ISO-8859-2",
        "LATIN3" | "L3" | "ISO-IR-109" | "CSISOLATIN3" => "ISO-8859-3",
        "LATIN4" | "L4" | "ISO-IR-110" | "CSISOLATIN4" => "ISO-8859-4",
        "CYRILLIC" | "ISO-IR-144" | "CSISOLATINCYRILLIC" => "ISO-8859-5",
        "ARABIC" | "ECMA-114" | "ASMO-708" | "ISO-IR-127" | "CSISOLATINARABIC" => "ISO-8859-6",
        "GREEK" | "GREEK8" | "ECMA-118" | "ELOT_928" | "ISO-IR-126" | "CSISOLATINGREEK" => {
            "ISO-8859-7"
        }
        "HEBREW" | "ISO-IR-138" | "CSISOLATINHEBREW" => "ISO-8859-8",
        "LATIN5" | "L5" | "ISO-IR-148" | "CSISOLATIN5" => "ISO-8859-9",
        "LATIN6" | "L6" | "ISO-IR-157" | "CSISOLATIN6" => "ISO-8859-10",
        "LATIN7" | "L7" | "ISO-IR-179" => "ISO-8859-13",
        "LATIN8" | "L8" | "ISO-IR-199" | "ISO-CELTIC" => "ISO-8859-14",
        "LATIN-9" | "ISO-IR-203" => "ISO-8859-15",
        "LATIN10" | "L10" | "ISO-IR-226" => "ISO-8859-16",
        "MS-EE" => "WINDOWS-1250",
        "MS-CYRL" => "WINDOWS-1251",
        "MS-ANSI" => "WINDOWS-1252",
        "MS-GREEK" => "WINDOWS-1253",
        "MS-TURK" => "WINDOWS-1254",
        "MS-ARAB" => "WINDOWS-1256",
        "WINBALTRIM" => "WINDOWS-1257",
        "CSKOI8R" => "KOI8-R",
        "CSIBM866" => "IBM866",
        label => label,
    }
}

/// Return the characters of bytes 0x80 to 0xFF in the single-byte encoding
/// an upper-case label names, as libxml2 decodes it with iconv, or None for
/// an encoding the reader does not decode; a byte the encoding leaves
/// undefined is None.
///
/// The characters are those of the WHATWG encoding with the same bytes 0xA0
/// to 0xFF. In ISO 8859, bytes 0x80 to 0x9F are the C1 controls; in the
/// others, a byte WHATWG maps to a C1 control is undefined.
fn single_byte(label: &str) -> Option<Vec<Option<char>>> {
    use encoding_rs::{
        IBM866, ISO_8859_2, ISO_8859_3, ISO_8859_4, ISO_8859_5, ISO_8859_6, ISO_8859_7, ISO_8859_8,
        ISO_8859_10, ISO_8859_13, ISO_8859_14, ISO_8859_15, ISO_8859_16, KOI8_R, WINDOWS_874,
        WINDOWS_1250, WINDOWS_1251, WINDOWS_1252, WINDOWS_1253, WINDOWS_1254, WINDOWS_1256,
        WINDOWS_1257,
    };
    let iso = ["ISO-8859-", "ISO_8859-", "ISO8859-"]
        .iter()
        .find_map(|prefix| label.strip_prefix(prefix));
    let windows = ["WINDOWS-", "CP"]
        .iter()
        .find_map(|prefix| label.strip_prefix(prefix));
    let encoding = match (iso, windows, label) {
        (Some("2"), _, _) => ISO_8859_2,
        (Some("3"), _, _) => ISO_8859_3,
        (Some("4"), _, _) => ISO_8859_4,
        (Some("5"), _, _) => ISO_8859_5,
        (Some("6"), _, _) => ISO_8859_6,
        (Some("7"), _, _) => ISO_8859_7,
        (Some("8"), _, _) => ISO_8859_8,
        (Some("9"), _, _) => WINDOWS_1254,
        (Some("10"), _, _) => ISO_8859_10,
        (Some("11"), _, _) => WINDOWS_874,
        (Some("13"), _, _) => ISO_8859_13,
        (Some("14"), _, _) => ISO_8859_14,
        (Some("15"), _, _) => ISO_8859_15,
        (Some("16"), _, _) => ISO_8859_16,
        (_, Some("874"), _) => WINDOWS_874,
        (_, Some("1250"), _) => WINDOWS_1250,
        (_, Some("1251"), _) => WINDOWS_1251,
        (_, Some("1252"), _) => WINDOWS_1252,
        (_, Some("1253"), _) => WINDOWS_1253,
        (_, Some("1254"), _) => WINDOWS_1254,
        (_, Some("1256"), _) => WINDOWS_1256,
        (_, Some("1257"), _) => WINDOWS_1257,
        (_, _, "CP866" | "IBM866") => IBM866,
        (_, _, "KOI8-R") => KOI8_R,
        _ => return None,
    };
    let table = (0x80..=0xFF_u8)
        .map(|byte| {
            if iso.is_some() && byte < 0xA0 {
                return Some(char::from(byte));
            }
            let bytes = [byte];
            let (text, undefined) = encoding.decode_without_bom_handling(&bytes);
            let c = text.chars().next().filter(|_| !undefined)?;
            (!('\u{80}'..='\u{9F}').contains(&c)).then_some(c)
        })
        .collect();
    Some(table)
}

/// Return the encoding an 8-bit document's XML declaration names, if any,
/// and where its name ends (past its closing quote).
fn declared_encoding(bytes: &[u8]) -> Option<(String, usize)> {
    let head = bytes.strip_prefix(b"<?xml")?;
    let end = head.windows(2).position(|pair| pair == b"?>")?;
    let head: String = head[..end].iter().map(|&byte| char::from(byte)).collect();
    let (_, after) = head.split_once("encoding")?;
    let after = after.trim_start_matches(is_space).strip_prefix('=')?;
    let after = after.trim_start_matches(is_space);
    let quote = after
        .chars()
        .next()
        .filter(|quote| matches!(quote, '"' | '\''))?;
    let value = &after[1..];
    let name = &value[..value.find(quote)?];
    // Every character of the head is one byte of the file.
    let past = 5 + head.len() - value.len() + name.len() + 1;
    Some((name.to_string(), past))
}

/// Return where the first `wanted` that no quote holds is in `text`, as
/// libxml2's push parser looks for the end of a piece of markup.
fn outside_quotes(text: &str, wanted: char) -> Option<usize> {
    let mut quote = None;
    for (at, c) in text.char_indices() {
        match quote {
            Some(open) if c == open => quote = None,
            Some(_) => {}
            None if c == '"' || c == '\'' => quote = Some(c),
            None if c == wanted => return Some(at),
            None => {}
        }
    }
    None
}

/// Return whether `uri` is a URI reference as libxml2's `xmlParseURI` reads
/// one (RFC 3986), as a namespace name must be: an absolute URI, or else a
/// relative reference, of ASCII characters only.
pub(crate) fn is_uri(uri: &str) -> bool {
    let uri = uri.as_bytes();
    let whole = |end: Option<usize>| end == Some(uri.len());
    whole(absolute_uri(uri)) || whole(relative_reference(uri))
}

/// Return the byte at `at`, or 0 past the end, as C reads a string.
fn byte(uri: &[u8], at: usize) -> u8 {
    uri.get(at).copied().unwrap_or(0)
}

/// Return how many bytes a percent-encoded octet, an unreserved
/// character or a sub-delimiter takes at `at`, and with `extra` one of
/// those too; None for anything else.
fn uri_char(uri: &[u8], at: usize, extra: &[u8]) -> Option<usize> {
    let c = byte(uri, at);
    if c == b'%' {
        let hex = |at| byte(uri, at).is_ascii_hexdigit();
        return (hex(at + 1) && hex(at + 2)).then_some(3);
    }
    let found = c.is_ascii_alphanumeric() || b"-._~!$&'()*+,;=".contains(&c) || extra.contains(&c);
    (c != 0 && found).then_some(1)
}

/// Return how many bytes a `pchar` takes at `at`, if one is there.
fn pchar(uri: &[u8], at: usize) -> Option<usize> {
    uri_char(uri, at, b":@")
}

/// Read a path segment from `at`, without `forbid` (`xmlParse3986Segment`);
/// an empty one only if `empty`.
fn segment(uri: &[u8], mut at: usize, forbid: u8, empty: bool) -> Option<usize> {
    match pchar(uri, at) {
        Some(size) if byte(uri, at) != forbid => at += size,
        _ => return empty.then_some(at),
    }
    // libxml2 on Windows takes a drive letter's colon as part of a segment.
    if cfg!(windows) && forbid == b':' && byte(uri, at) == b':' {
        at += 1;
    }
    while let Some(size) = pchar(uri, at)
        && byte(uri, at) != forbid
    {
        at += size;
    }
    Some(at)
}

/// Read `/`-led segments from `at`, each perhaps empty.
fn segments(uri: &[u8], mut at: usize) -> usize {
    while byte(uri, at) == b'/' {
        at = segment(uri, at + 1, 0, true).unwrap_or(at + 1);
    }
    at
}

/// Read an authority from `at`: user information, a host and a port.
fn authority(uri: &[u8], at: usize) -> Option<usize> {
    let mut user = at;
    while let Some(size) = uri_char(uri, user, b":") {
        user += size;
    }
    let mut at = if byte(uri, user) == b'@' {
        user + 1
    } else {
        at
    };
    if byte(uri, at) == b'[' {
        while byte(uri, at) != b']' && byte(uri, at) != 0 {
            at += 1;
        }
        if byte(uri, at) != b']' {
            return None;
        }
        at += 1;
    } else {
        while let Some(size) = uri_char(uri, at, b"") {
            at += size;
        }
    }
    if byte(uri, at) == b':' {
        at += 1;
        let digits = uri[at.min(uri.len())..]
            .iter()
            .take_while(|c| c.is_ascii_digit())
            .count();
        let port = std::str::from_utf8(&uri[at..at + digits]).ok()?;
        if digits == 0 || port.parse::<i32>().is_err() {
            return None;
        }
        at += digits;
    }
    Some(at)
}

/// Read a query and a fragment from `at`, if they are there.
fn query_and_fragment(uri: &[u8], mut at: usize) -> usize {
    if byte(uri, at) == b'?' {
        at += 1;
        while let Some(size) =
            pchar(uri, at).or_else(|| b"/?".contains(&byte(uri, at)).then_some(1))
        {
            at += size;
        }
    }
    if byte(uri, at) == b'#' {
        at += 1;
        while let Some(size) =
            pchar(uri, at).or_else(|| b"/?[]".contains(&byte(uri, at)).then_some(1))
        {
            at += size;
        }
    }
    at
}

/// Read an absolute URI (`xmlParse3986URI`); return where it ends.
fn absolute_uri(uri: &[u8]) -> Option<usize> {
    if !byte(uri, 0).is_ascii_alphabetic() {
        return None;
    }
    // libxml2 on Windows takes no drive letter for a scheme.
    if cfg!(windows) && byte(uri, 1) == b':' {
        return None;
    }
    let mut at = 1;
    while byte(uri, at).is_ascii_alphanumeric() || b"+-.".contains(&byte(uri, at)) {
        at += 1;
    }
    if byte(uri, at) != b':' {
        return None;
    }
    at += 1;
    at = if byte(uri, at) == b'/' && byte(uri, at + 1) == b'/' {
        segments(uri, authority(uri, at + 2)?)
    } else if byte(uri, at) == b'/' {
        segments(uri, segment(uri, at + 1, 0, false).unwrap_or(at + 1))
    } else if pchar(uri, at).is_some() {
        segments(uri, segment(uri, at, 0, false)?)
    } else {
        at
    };
    Some(query_and_fragment(uri, at))
}

/// Read a relative reference (`xmlParse3986RelativeRef`); return where it ends.
fn relative_reference(uri: &[u8]) -> Option<usize> {
    let at = if byte(uri, 0) == b'/' && byte(uri, 1) == b'/' {
        segments(uri, authority(uri, 2)?)
    } else if byte(uri, 0) == b'/' {
        segments(uri, segment(uri, 1, 0, false).unwrap_or(1))
    } else if pchar(uri, 0).is_some() {
        segments(uri, segment(uri, 0, b':', false)?)
    } else {
        0
    };
    Some(query_and_fragment(uri, at))
}

/// Return whether `c` is XML white space.
fn is_space(c: char) -> bool {
    matches!(c, ' ' | '\t' | '\n' | '\r')
}

/// Return whether `c` is a character XML 1.0 allows in a document.
fn is_char(c: char) -> bool {
    matches!(c, '\t' | '\n' | '\r' | ' '..='\u{D7FF}' | '\u{E000}'..='\u{FFFD}' | '\u{10000}'..)
}

/// Return whether `c` may start a name (XML 1.0, fifth edition), the colon aside.
fn is_name_start(c: char) -> bool {
    matches!(c,
        'A'..='Z' | '_' | 'a'..='z' | '\u{C0}'..='\u{D6}' | '\u{D8}'..='\u{F6}'
        | '\u{F8}'..='\u{2FF}' | '\u{370}'..='\u{37D}' | '\u{37F}'..='\u{1FFF}'
        | '\u{200C}'..='\u{200D}' | '\u{2070}'..='\u{218F}' | '\u{2C00}'..='\u{2FEF}'
        | '\u{3001}'..='\u{D7FF}' | '\u{F900}'..='\u{FDCF}' | '\u{FDF0}'..='\u{FFFD}'
        | '\u{10000}'..='\u{EFFFF}')
}

/// Return whether `c` may be in a name, after its first character, the colon aside.
fn is_name_char(c: char) -> bool {
    is_name_start(c)
        || matches!(c, '-' | '.' | '0'..='9' | '\u{B7}' | '\u{300}'..='\u{36F}' | '\u{203F}'..='\u{2040}')
}

/// Return whether `name` is a name without a colon (an `NCName`).
fn is_ncname(name: &str) -> bool {
    let mut chars = name.chars();
    chars.next().is_some_and(is_name_start) && chars.all(is_name_char)
}

/// Return whether `name` is a name, colons allowed.
fn is_name(name: &str) -> bool {
    let mut chars = name.chars();
    chars.next().is_some_and(|c| c == ':' || is_name_start(c))
        && chars.all(|c| c == ':' || is_name_char(c))
}

/// Return the prefix a namespace declaration binds (`""` for the default
/// namespace), or None for an attribute that is not one.
fn bound_prefix(attribute: &str) -> Option<&str> {
    if attribute == "xmlns" {
        Some("")
    } else {
        attribute.strip_prefix("xmlns:")
    }
}

/// Return the character a predefined entity stands for.
fn predefined(name: &str) -> Option<char> {
    match name {
        "lt" => Some('<'),
        "gt" => Some('>'),
        "amp" => Some('&'),
        "apos" => Some('\''),
        "quot" => Some('"'),
        _ => None,
    }
}

/// Return the character of a character reference's body (`#65`, `#x41`), if it is one XML allows.
fn char_reference(body: &str) -> Option<char> {
    let number = match body.strip_prefix("#x") {
        Some(hex) if !hex.is_empty() && hex.bytes().all(|byte| byte.is_ascii_hexdigit()) => {
            u32::from_str_radix(hex, 16).ok()?
        }
        Some(_) => return None,
        None => {
            let decimal = body.strip_prefix('#')?;
            if decimal.is_empty() || !decimal.bytes().all(|byte| byte.is_ascii_digit()) {
                return None;
            }
            decimal.parse().ok()?
        }
    };
    char::from_u32(number).filter(|&c| is_char(c))
}

/// Normalize line ends as XML 1.0 does: `\r\n` and a lone `\r` become `\n`.
fn normalize_eols(text: &str) -> String {
    text.replace("\r\n", "\n").replace('\r', "\n")
}

/// Drop the leading and trailing spaces of a default value and collapse
/// each run of them to one, as libxml2 does for a type other than CDATA.
fn collapse_spaces(value: &str) -> String {
    value
        .split(' ')
        .filter(|part| !part.is_empty())
        .collect::<Vec<_>>()
        .join(" ")
}

/// A position in a piece of the document, for the DTD parser.
struct Cursor<'a> {
    text: &'a str,
    pos: usize,
    /// Where `text` starts in the document.
    base: usize,
}

impl<'a> Cursor<'a> {
    fn rest(&self) -> &'a str {
        &self.text[self.pos..]
    }

    fn offset(&self) -> usize {
        self.base + self.pos
    }

    fn eat(&mut self, prefix: &str) -> bool {
        let found = self.rest().starts_with(prefix);
        if found {
            self.pos += prefix.len();
        }
        found
    }

    /// Skip white space; return whether there was any.
    fn skip_space(&mut self) -> bool {
        let rest = self.rest();
        let skipped = rest.len() - rest.trim_start_matches(is_space).len();
        self.pos += skipped;
        skipped > 0
    }

    /// Take a quoted string, without its quotes; None when none starts here,
    /// or it is not closed.
    fn quoted(&mut self) -> Option<&'a str> {
        let rest = self.rest();
        let quote = rest.chars().next().filter(|c| matches!(c, '"' | '\''))?;
        let end = rest[1..].find(quote)?;
        self.pos += end + 2;
        Some(&rest[1..=end])
    }

    /// Take characters up to one `stop` accepts, or the end.
    fn take_until(&mut self, stop: impl Fn(char) -> bool) -> &'a str {
        let rest = self.rest();
        let end = rest.find(stop).unwrap_or(rest.len());
        self.pos += end;
        &rest[..end]
    }

    /// Take the characters a name may hold, colons included (an `Nmtoken`, or none).
    fn name_chars(&mut self) -> &'a str {
        self.take_until(|c| c != ':' && !is_name_char(c))
    }

    /// Skip an occurrence indicator of a content model, if one is here.
    fn eat_occurrence(&mut self) {
        let _ = self.eat("?") || self.eat("*") || self.eat("+");
    }
}

/// An attribute value over libxml2's limit of a text node, which libxml2
/// keeps as it is and lxml refuses at the element's first event that the
/// frontend asks for (`parsing._check_attribute_size`).
#[derive(Clone, Debug, PartialEq)]
pub struct Oversized {
    /// The attribute's name as lxml names it: its local name, or a namespace
    /// declaration's (`xmlns:p`).
    pub name: String,
    /// The size of its value, in bytes of UTF-8.
    pub size: usize,
    /// Whether `huge_tree` lifted the limit.
    pub huge: bool,
    /// The line of the element's start tag.
    pub line: u64,
}

impl Oversized {
    /// Return lxml's error for the attribute, of the element of the file at
    /// `path` that is on `line` as lxml's `sourceline` gives it.
    pub fn error(&self, path: &str, line: u64) -> Error {
        let (limit, hint) = if self.huge {
            (MAX_HUGE_TEXT, HARD_LIMIT_HINT)
        } else {
            (MAX_TEXT, HUGE_TREE_HINT)
        };
        Error::Limit(format!(
            "{path}: the element at line {line} has an attribute {} of {} bytes, past \
             libxml2's limit of {}. {hint}",
            self.name,
            grouped(self.size),
            grouped(limit)
        ))
    }
}

/// Write a number with a comma between groups of three digits, as Python's `{:,}` does.
fn grouped(number: usize) -> String {
    let digits = number.to_string();
    let mut grouped = String::with_capacity(digits.len() + digits.len() / 3);
    for (at, digit) in digits.chars().enumerate() {
        if at > 0 && (digits.len() - at).is_multiple_of(3) {
            grouped.push(',');
        }
        grouped.push(digit);
    }
    grouped
}

/// Return the largest character boundary of `text` at or before `offset`.
fn floor_boundary(text: &str, offset: usize) -> usize {
    let mut at = offset.min(text.len());
    while !text.is_char_boundary(at) {
        at -= 1;
    }
    at
}

/// Return how many line ends `text` holds.
fn lines(text: &str) -> u64 {
    text.bytes().filter(|&byte| byte == b'\n').count() as u64
}

/// Return where, in a part of a text node's character data that libxml2
/// parses in one read, it hands over the characters that bring the text
/// node past `room` more bytes, as libxml2 2.14's `xmlParseCharDataInternal`
/// does: its fast path hands over ASCII up to each `\r\n`, and from a
/// character it cannot read so, its complex path hands over 300 bytes at a
/// time. The bytes counted are those of the text, line ends normalized.
fn handed_past(raw: &str, room: usize) -> usize {
    let bytes = raw.as_bytes();
    let fast = |byte: u8| byte < 0x80 && byte != b'\r';
    let (mut handed, mut from, mut at) = (0, 0, 0);
    loop {
        while at < bytes.len() && fast(bytes[at]) {
            at += 1;
        }
        handed += at - from;
        if handed > room {
            return at;
        }
        from = at;
        if bytes.get(at) == Some(&b'\r') && bytes.get(at + 1) == Some(&b'\n') {
            // The `\r` goes, and the `\n` starts the next characters.
            from = at + 1;
            at += 2;
            if at < bytes.len() && fast(bytes[at]) {
                continue;
            }
        }
        break;
    }
    let mut block = 0;
    let mut chars = raw[from..].char_indices().peekable();
    while let Some((offset, c)) = chars.next() {
        let mut end = from + offset + c.len_utf8();
        block += if c == '\r' {
            if chars.next_if(|&(_, next)| next == '\n').is_some() {
                end += 1;
            }
            1
        } else {
            c.len_utf8()
        };
        if block >= CHAR_DATA_WAIT {
            handed += block;
            block = 0;
            if handed > room {
                return end;
            }
        }
    }
    raw.len()
}

/// The reader. [`Reader::next`] gives the document's events in order.
pub struct Reader<'a> {
    path: &'a str,
    input: &'a str,
    /// Where each of lxml's reads of the file ends in libxml2's buffer.
    reads: &'a [usize],
    /// How many bytes libxml2's buffer holds before `input`.
    ahead: usize,
    /// How many of them libxml2 has parsed.
    read: usize,
    /// Where libxml2's buffer starts.
    base: usize,
    /// Where the last read left the parser.
    stopped: usize,
    xml: quick_xml::Reader<&'a [u8]>,
    huge: bool,
    max_text: usize,
    max_name: usize,
    max_depth: usize,
    max_nesting: usize,
    /// The line of `seen`, from 1.
    line: u64,
    /// How far the characters were checked and the lines counted.
    seen: usize,
    root: Root,
    doctype: bool,
    standalone: bool,
    dtd: Dtd,
    /// The namespace bindings in scope, innermost last, as (prefix, URI).
    namespaces: Vec<(String, String)>,
    /// For each open element, how many bindings were in scope before it,
    /// and its attribute over libxml2's limit, if any.
    open: Vec<(usize, Option<Oversized>)>,
    /// The bytes of the text node the reader is in.
    run: usize,
    /// The bytes entity references expanded to so far, as libxml2 counts them.
    expanded: u64,
    /// The expanded size of each entity measured, and how deep its entities nest.
    sizes: HashMap<String, (u64, usize)>,
    /// The entities being measured, to find a loop.
    measuring: Vec<String>,
    /// For each entity found to nest too deep, the fewest entities being
    /// measured when it was: from there on, it always nests too deep.
    too_deep: HashMap<String, usize>,
    /// The entities whose text was checked, as libxml2 does at their first reference.
    checked: HashSet<String>,
    /// The entities checked for an attribute value that keeps its references,
    /// as an attribute's default does: libxml2 checks each once.
    validated: HashSet<String>,
    /// Whether the attribute value read now is a default the DTD gives:
    /// libxml2 counts each entity reference in it as an entity's expansion.
    in_default: bool,
    /// The entities whose own expansion was checked, or never will be: libxml2
    /// checks it as their first reference in content parses them, unless an
    /// attribute value outside the DTD expanded them first.
    amplified: HashSet<String>,
    /// The events the frontend asks for, which lxml counts.
    events: Events,
    /// How many of them the frontend got.
    counted: u64,
    /// The read that holds the last event the frontend got.
    last: usize,
    /// Events parsed ahead of the frontend, with the read that holds each.
    queued: VecDeque<(Event, usize)>,
    /// What stopped the parse ahead of the frontend, and the read that holds it.
    stop: Option<(Error, usize)>,
    /// The events of the piece parsed last, with the read that holds each:
    /// each part of a text libxml2 handed over in a read of its own.
    parts: VecDeque<(Event, usize)>,
    /// What stopped the parse after `parts`, and the read that holds it.
    held: Option<(Error, usize)>,
    /// The read that holds the error the piece parsed now stopped at, when it
    /// is not the read that completes the piece: one whose end passed a limit.
    failed: Option<usize>,
    /// Where libxml2 stopped in the text parsed now at the end of each read
    /// that cut it, having handed over what came before, and that read.
    handed: Vec<(usize, usize)>,
    /// The first limit libxml2 logged and read past, and the read that holds
    /// it: lxml raises it at its next search, at the end, or in place of a
    /// later limit.
    logged: Option<(Error, usize)>,
    /// For each element end parsed ahead of the frontend that asks for ends
    /// only, in order, the element's attribute over the limit, if any.
    ended: VecDeque<Option<Oversized>>,
    /// The attribute over the limit of the element whose first event the
    /// frontend got last, until it takes it ([`Reader::take_oversized`]).
    oversized: Option<Oversized>,
    /// The validator that reads each event the frontend gets, if any.
    check: Option<&'a crate::validate::Shared>,
}

impl<'a> Reader<'a> {
    /// Read `document`, the text of the file at `path` (for messages), for
    /// a frontend that asks lxml for `events`.
    pub fn new(path: &'a str, document: &'a Document, huge_tree: bool, events: Events) -> Self {
        let input = document.text.as_str();
        let mut xml = quick_xml::Reader::from_str(input);
        let config = xml.config_mut();
        config.check_comments = true;
        config.expand_empty_elements = true;
        Self {
            path,
            input,
            reads: &document.reads,
            ahead: document.ahead,
            read: 0,
            base: document.base,
            stopped: 0,
            xml,
            huge: huge_tree,
            max_text: if huge_tree { MAX_HUGE_TEXT } else { MAX_TEXT },
            max_name: if huge_tree { MAX_HUGE_NAME } else { MAX_NAME },
            max_depth: if huge_tree { MAX_HUGE_DEPTH } else { MAX_DEPTH },
            max_nesting: if huge_tree {
                MAX_HUGE_NESTING
            } else {
                MAX_NESTING
            },
            line: 1,
            seen: 0,
            root: Root::Before,
            doctype: false,
            standalone: false,
            dtd: Dtd::default(),
            namespaces: Vec::new(),
            open: Vec::new(),
            run: 0,
            expanded: 0,
            sizes: HashMap::new(),
            measuring: Vec::new(),
            too_deep: HashMap::new(),
            checked: HashSet::new(),
            validated: HashSet::new(),
            in_default: false,
            amplified: HashSet::new(),
            events,
            counted: 0,
            last: 0,
            queued: VecDeque::new(),
            stop: None,
            parts: VecDeque::new(),
            held: None,
            failed: None,
            handed: Vec::new(),
            logged: None,
            ended: VecDeque::new(),
            oversized: None,
            check: None,
        }
    }

    /// Have `check` validate each event the frontend gets, as it gets it:
    /// each start tag then holds the namespaces of its names ([`Names`]).
    pub fn check(&mut self, check: &'a crate::validate::Shared) {
        self.check = Some(check);
    }

    /// Return the next event, or None at the end of the document.
    ///
    /// With an element's first event the frontend asks for, the reader hands
    /// over the element's attribute over libxml2's limit, if it has one, for
    /// the frontend to take ([`Reader::take_oversized`]) and refuse with the
    /// element's line; lxml refuses it then, before it searches its log.
    ///
    /// # Errors
    ///
    /// See the module: [`Error::Xml`], [`Error::Limit`] or [`Error::Refused`];
    /// and [`Error::Limit`] for an attribute the frontend did not take, with
    /// the line of the element's start tag.
    pub fn next(&mut self) -> Result<Option<Event>, Error> {
        if let Some(oversized) = self.oversized.take() {
            return Err(oversized.error(self.path, oversized.line));
        }
        let (event, read) = match self.queued.pop_front() {
            Some(queued) => queued,
            None => match self.stop.take() {
                Some((error, _)) => return Err(self.raised(error)),
                None => match self.parse() {
                    Ok(Some(found)) => found,
                    Ok(None) => {
                        return match self.logged.take() {
                            Some((error, _)) => Err(error),
                            None => Ok(None),
                        };
                    }
                    Err((error, _)) => return Err(self.raised(error)),
                },
            },
        };
        self.last = read;
        let (counted, oversized) = match &event {
            Event::Start(start) if self.events == Events::StartEnd => {
                (true, start.oversized.clone())
            }
            Event::End if self.events == Events::End => (true, self.ended.pop_front().flatten()),
            Event::Start(_) | Event::Text(..) | Event::Node(_) => (false, None),
            Event::End => (true, None),
        };
        if counted {
            self.counted += 1;
            if oversized.is_some() {
                self.oversized = oversized;
            } else if self.counted.is_multiple_of(SEARCH_EVERY) {
                self.search()?;
            }
        }
        if let Some(check) = self.check {
            check.borrow_mut().event(&event);
        }
        Ok(Some(event))
    }

    /// Take the attribute over libxml2's limit handed over with the last
    /// event, if any: the frontend refuses it, as lxml does.
    pub fn take_oversized(&mut self) -> Option<Oversized> {
        self.oversized.take()
    }

    /// Return the read that holds the last event the frontend got: the read
    /// whose parse gave lxml's tree that event.
    pub fn last_read(&self) -> usize {
        self.last
    }

    /// Return the next event if libxml2 parsed it in the read that holds the
    /// last event the frontend got, as [`Reader::next`] does; else None,
    /// and the event waits for the next call to [`Reader::next`].
    ///
    /// # Errors
    ///
    /// As [`Reader::next`].
    pub fn next_in_read(&mut self) -> Result<Option<Event>, Error> {
        if self.queued.is_empty() && self.stop.is_none() {
            match self.parse() {
                Ok(Some(found)) => self.queued.push_back(found),
                Ok(None) => return Ok(None),
                Err(stop) => self.stop = Some(stop),
            }
        }
        match self.queued.front() {
            Some(&(_, read)) if read == self.last => self.next(),
            _ => Ok(None),
        }
    }

    /// Stop at a safety limit libxml2 meets later in the read that holds the
    /// last event the frontend got, or at a limit it logged before. lxml fed
    /// libxml2 that whole read before it gave the event, so its search of
    /// libxml2's log finds the limit then. The reader searches at every
    /// 1,000th event lxml counts; the DDI-L frontends also search after the
    /// root's start tag, as `detect.root_element` does with `recover` on,
    /// the default.
    ///
    /// # Errors
    ///
    /// [`Error::Limit`] for that limit.
    pub fn search(&mut self) -> Result<(), Error> {
        while self.stop.is_none()
            && self
                .queued
                .back()
                .is_none_or(|&(_, read)| read <= self.last)
        {
            match self.parse() {
                Ok(Some(found)) => self.queued.push_back(found),
                Ok(None) => break,
                Err(stop) => self.stop = Some(stop),
            }
        }
        if let Some((_, read)) = &self.logged
            && *read <= self.last
        {
            let (error, _) = self.logged.take().expect("a limit is logged");
            return Err(error);
        }
        match self.stop.take() {
            Some((error @ Error::Limit(_), read)) if read == self.last => Err(error),
            stop => {
                self.stop = stop;
                Ok(())
            }
        }
    }

    /// Return the error lxml raises for `error`: the limit libxml2 logged
    /// first, in place of a later one.
    fn raised(&mut self, error: Error) -> Error {
        match (error, self.logged.take()) {
            (Error::Limit(_), Some((logged, _))) => logged,
            (error, logged) => {
                self.logged = logged;
                error
            }
        }
    }

    /// Note a limit libxml2 logs at `offset` and reads past, as `message`
    /// words it; only the first counts.
    fn log(&mut self, offset: usize, message: &str) {
        if self.logged.is_none() {
            self.logged = Some((self.limit(offset, message), self.parsed_read()));
        }
    }

    /// Return the read that holds the end of the piece parsed last: libxml2
    /// parses a piece, and logs a limit it passes, in the read that completes it.
    fn parsed_read(&self) -> usize {
        let end = self.xml.buffer_position() as usize + self.ahead;
        self.reads.partition_point(|&read| read < end)
    }

    /// Parse the next event, with the read that holds it, or None at the end
    /// of the document.
    fn parse(&mut self) -> Result<Option<(Event, usize)>, (Error, usize)> {
        loop {
            if let Some(part) = self.parts.pop_front() {
                return Ok(Some(part));
            }
            if let Some(held) = self.held.take() {
                return Err(held);
            }
            match self.parse_piece() {
                Ok(true) => {}
                Ok(false) => return Ok(None),
                Err(error) => {
                    let read = self.failed.take().unwrap_or_else(|| self.parsed_read());
                    if self.parts.is_empty() {
                        return Err((error, read));
                    }
                    self.held = Some((error, read));
                }
            }
        }
    }

    /// Queue an event of the piece parsed now, in the read that completes it.
    fn give(&mut self, event: Event) -> Result<bool, Error> {
        self.parts.push_back((event, self.read));
        Ok(true)
    }

    /// Parse the next piece of the document that gives events, and queue
    /// them; return false at the end of the document.
    fn parse_piece(&mut self) -> Result<bool, Error> {
        loop {
            let before = self.xml.buffer_position() as usize;
            if before == 0 && self.input.starts_with('\u{feff}') {
                // A second byte order mark: libxml2 finds no `<` to start with.
                return Err(self.syntax(0, "Start tag expected, '<' not found"));
            }
            let event = match self.xml.read_event() {
                Ok(event) => event,
                Err(error) => {
                    let at = (self.xml.error_position() as usize).min(self.input.len());
                    return Err(self.syntax(at, &error.to_string()));
                }
            };
            let after = self.xml.buffer_position() as usize;
            self.advance(after)?;
            let inside = self.root == Root::Inside;
            match event {
                XmlEvent::Start(start) => {
                    let start = self.start(&start, before, after)?;
                    return self.give(start);
                }
                XmlEvent::End(_) => {
                    self.reach(before, after, Piece::Markup)?;
                    let (scope, oversized) = self.open.pop().unwrap_or((0, None));
                    self.namespaces.truncate(scope);
                    if self.events == Events::End {
                        self.ended.push_back(oversized);
                    }
                    if self.open.is_empty() {
                        self.root = Root::After;
                    }
                    self.run = 0;
                    return self.give(Event::End);
                }
                XmlEvent::Empty(_) => unreachable!("empty elements are expanded"),
                XmlEvent::Text(_) => {
                    if !inside {
                        self.reach(before, after, Piece::Blanks)?;
                        if !self.input[before..after].chars().all(is_space) {
                            return Err(self.outside(before));
                        }
                        continue;
                    }
                    // libxml2 hands over character data as it parses it, in
                    // as many parts as reads it takes; the last waits for its end.
                    let reached = self.reach(before, after, Piece::Text);
                    if reached.is_ok()
                        && let Some(at) = self.input[before..after].find("]]>")
                    {
                        return Err(
                            self.syntax(before + at, "Sequence ']]>' not allowed in content")
                        );
                    }
                    self.hand_over_parts(before, after, reached.is_ok())?;
                    reached?;
                    return Ok(true);
                }
                XmlEvent::CData(data) => {
                    if !inside {
                        return Err(self.outside(before));
                    }
                    if data.len() + BUFFER_SPARE > self.max_text {
                        // libxml2 stops reading it there, and reads on; the
                        // buffer limit stops it at the end of the read.
                        let content = &self.input[before + 9..after - 3];
                        let gives_up = content
                            .char_indices()
                            .find(|&(at, _)| at + BUFFER_SPARE >= self.max_text)
                            .map_or(content.len(), |(at, _)| at);
                        let past = content[gives_up..]
                            .char_indices()
                            .nth(2)
                            .map_or(content.len(), |(at, _)| gives_up + at);
                        self.log(before + 9 + past, "CData section too big found");
                        self.reach(before, after, Piece::Markup)?;
                        continue;
                    }
                    self.reach(before, after, Piece::Markup)?;
                    let text = data.xml10_content().into_owned();
                    self.grow(text.len(), after)?;
                    return self.give(Event::Text(text, self.line));
                }
                XmlEvent::GeneralRef(reference) => {
                    if !inside {
                        return Err(self.outside(before));
                    }
                    self.reach(before, after, Piece::Markup)?;
                    let body = reference.into_inner();
                    if let Some(event) = self.reference(&body, before, after)? {
                        return self.give(event);
                    }
                }
                XmlEvent::Comment(comment) => {
                    if comment.ends_with('-') {
                        return Err(self.syntax(before, "Double hyphen within comment"));
                    }
                    if comment.len() > self.max_text {
                        return Err(self.limit(before, "Comment too big found"));
                    }
                    self.reach(before, after, Piece::Markup)?;
                    if inside {
                        self.run = 0;
                        return self.give(Event::Node(Some(self.line)));
                    }
                }
                XmlEvent::PI(pi) => {
                    // libxml2 stops at its buffer limit first, but it finds an
                    // instruction at the very start of the file too long first.
                    if before != 0 {
                        self.reach(before, after, Piece::Markup)?;
                    }
                    if !inside
                        && let Some(at) =
                            self.gives_up(&self.input[before + 2..after - 2], before + 2)
                        && (before != 0 || self.blanks(at) + self.ahead > self.max_text)
                    {
                        // libxml2 gives the instruction up there, skips white
                        // space, and parses no further: its buffer passes the
                        // limit at the read's end. At the very start of the
                        // file it may stop just short of the limit and read
                        // the file as empty, a rare case the engine leaves.
                        return Err(self.limit(self.blanks(at), BUFFER_LIMIT));
                    }
                    let length = (before == 0).then(|| pi.content().len());
                    let kept = self.processing_instruction(pi.target(), length, before)?;
                    if before == 0 {
                        self.reach(before, after, Piece::Markup)?;
                    }
                    if inside && kept {
                        self.run = 0;
                        return self.give(Event::Node(Some(self.line)));
                    }
                }
                XmlEvent::Decl(_) => {
                    if before != 0 {
                        return Err(self.syntax(
                            before,
                            "XML declaration allowed only at the start of the document",
                        ));
                    }
                    self.reach(before, after, Piece::Markup)?;
                    self.declaration(&self.input[before..after])?;
                }
                XmlEvent::DocType(_) => {
                    if self.root != Root::Before || self.doctype {
                        return Err(self.outside(before));
                    }
                    self.doctype = true;
                    // libxml2 parses the DOCTYPE up to its internal subset once
                    // it has a `>` that no quote holds, then the whole subset
                    // at once, and checks its buffer after.
                    let span = &self.input[before..after];
                    let subset = outside_quotes(span, '[').map_or(after, |at| before + at);
                    let first = outside_quotes(&self.input[before + 1..], '>')
                        .map_or(self.input.len(), |at| before + at + 2);
                    self.reach(before, first, Piece::Markup)?;
                    self.doctype_declaration(span, before)?;
                    self.reach(subset, after, Piece::Markup)?;
                }
                XmlEvent::Eof => {
                    return match self.root {
                        Root::After => {
                            while let Some(&end) = self.reads.get(self.read) {
                                self.end_read(end)?;
                            }
                            Ok(false)
                        }
                        Root::Before => {
                            Err(self.syntax(after, "Start tag expected, '<' not found"))
                        }
                        Root::Inside => Err(self.syntax(after, "Premature end of data in tag")),
                    };
                }
            }
        }
    }

    /// Queue the parts of the text from `before` to `after` that libxml2
    /// handed over: one for each read that cut it, and the last, if the text
    /// is `complete`, in the read that completes it. Each has the line it
    /// ends on, which libxml2 gives the text node as it hands it over.
    ///
    /// # Errors
    ///
    /// [`Error::Limit`] at the part that brings the text node past its limit,
    /// the parts before it queued.
    fn hand_over_parts(
        &mut self,
        before: usize,
        after: usize,
        complete: bool,
    ) -> Result<(), Error> {
        let mut stops = std::mem::take(&mut self.handed);
        if complete {
            stops.push((after, self.read));
        }
        let mut line = self.line - lines(&self.input[before..after]);
        let mut start = before;
        for (stop, read) in stops {
            if stop <= start {
                continue;
            }
            let raw = &self.input[start..stop];
            let first = line;
            line += lines(raw);
            let text = normalize_eols(raw);
            self.grow_text(raw, text.len(), first, read)?;
            self.parts.push_back((Event::Text(text, line), read));
            start = stop;
        }
        Ok(())
    }

    /// Add a part of a text node that libxml2 hands over in `read`, `bytes`
    /// long once normalized, to the text node; refuse one past the limit,
    /// with the line libxml2 stops on in it. `first` is its first line.
    fn grow_text(&mut self, raw: &str, bytes: usize, first: u64, read: usize) -> Result<(), Error> {
        let room = self.max_text.saturating_sub(self.run);
        self.run += bytes;
        if self.run <= self.max_text {
            return Ok(());
        }
        let at = handed_past(raw, room);
        self.failed = Some(read);
        Err(self.limit_line(first + lines(&raw[..at]), TEXT_LIMIT))
    }

    /// Check the characters up to `offset`, and count the lines.
    fn advance(&mut self, offset: usize) -> Result<(), Error> {
        let span = &self.input[self.seen..offset];
        for (at, c) in span.char_indices() {
            if c == '\n' {
                self.line += 1;
            } else if !is_char(c) {
                let at = self.seen + at;
                return Err(self.syntax(at, &format!("invalid Char value {}", c as u32)));
            }
        }
        self.seen = offset;
        Ok(())
    }

    /// Return the line and column of `offset`, or of the character it is in.
    fn position(&self, offset: usize) -> (u64, u64) {
        let before = &self.input[..floor_boundary(self.input, offset)];
        let line = 1 + lines(before);
        let line_start = before.rfind('\n').map_or(0, |at| at + 1);
        (line, 1 + before[line_start..].chars().count() as u64)
    }

    /// Return a syntax error at `offset`.
    fn syntax(&self, offset: usize, message: &str) -> Error {
        let (line, column) = self.position(offset);
        Error::Xml {
            path: self.path.to_string(),
            line,
            column,
            message: message.to_string(),
        }
    }

    /// Return the syntax error of content outside the root element.
    fn outside(&self, offset: usize) -> Error {
        match self.root {
            Root::After => self.syntax(offset, "Extra content at the end of the document"),
            _ => self.syntax(offset, "Start tag expected, '<' not found"),
        }
    }

    /// Return a safety-limit error at `offset`, worded as `parsing._limit_error` words it.
    fn limit(&self, offset: usize, message: &str) -> Error {
        self.limit_line(self.position(offset).0, message)
    }

    /// Return a safety-limit error on `line`, worded as `parsing._limit_error` words it.
    ///
    /// libxml2 ends some messages with a period, so none is added after those.
    fn limit_line(&self, line: u64, message: &str) -> Error {
        let message = message.trim();
        let message = message.strip_suffix('.').unwrap_or(message);
        let hint = if message.contains("amplification") || message.contains("entity reference loop")
        {
            BOMB_HINT
        } else if self.huge {
            HARD_LIMIT_HINT
        } else {
            HUGE_TREE_HINT
        };
        Error::Limit(format!(
            "{}: the XML parser stopped at line {line}: {message}. {hint}",
            self.path
        ))
    }

    /// Follow libxml2's push parser, as lxml feeds it [`READ_SIZE`] bytes at
    /// a time, over a piece of the document: it waits at `wait` until it has
    /// the bytes up to `complete` (markup), or up to the character after it
    /// (text, which ends where markup starts). It reads character data as it
    /// comes, though, once it has [`CHAR_DATA_WAIT`] bytes of it, up to the
    /// end of the read: [`Reader::hand_over_parts`] gives what it handed over.
    /// At the end of each read, libxml2 refuses a buffer that holds more than
    /// its limit before the parser, the bytes it kept before the piece
    /// included, so a piece under the limit may pass it.
    fn reach(&mut self, wait: usize, complete: usize, piece: Piece) -> Result<(), Error> {
        // In libxml2's buffer, which may hold bytes before the text.
        let (wait, complete) = (wait + self.ahead, complete + self.ahead);
        let ends = |end: usize| match piece {
            Piece::Text => end <= complete,
            Piece::Markup | Piece::Blanks => end < complete,
        };
        while let Some(&end) = self.reads.get(self.read)
            && ends(end)
        {
            let at = wait.max(self.stopped);
            let stopped = match piece {
                Piece::Markup => wait,
                Piece::Text if end.saturating_sub(at) < CHAR_DATA_WAIT => at,
                Piece::Text => {
                    let stop = self.text_stop(end).max(at);
                    if stop > at {
                        self.handed.push((stop - self.ahead, self.read));
                    }
                    stop
                }
                Piece::Blanks => end,
            };
            self.end_read(stopped)?;
        }
        Ok(())
    }

    /// Return where libxml2 stops in character data at the end of a read
    /// that ends at `end`: before a character the read cut, and before a
    /// `]` that ends it, which may start a `]]>`.
    fn text_stop(&self, end: usize) -> usize {
        let at = end - self.ahead;
        let stop = if at > 0 && self.input.as_bytes().get(at - 1) == Some(&b']') {
            at - 1
        } else {
            floor_boundary(self.input, at)
        };
        stop + self.ahead
    }

    /// End one of lxml's reads, which left the parser at `stopped`, as
    /// libxml2 does: it shrank its buffer as the read's parse began, and
    /// refuses one that now holds more than its limit before the parser.
    fn end_read(&mut self, stopped: usize) -> Result<(), Error> {
        self.base = self.shrunk();
        self.stopped = stopped;
        self.read += 1;
        if stopped.saturating_sub(self.base) > self.max_text {
            self.failed = Some(self.read - 1);
            return Err(self.limit(stopped.saturating_sub(self.ahead), BUFFER_LIMIT));
        }
        Ok(())
    }

    /// Return where libxml2's buffer starts once the next read's parse
    /// begins: it drops what is far behind where the last read left the parser.
    fn shrunk(&self) -> usize {
        if self.stopped.saturating_sub(self.base) > SHRINK_AFTER {
            self.stopped - KEPT_BEHIND
        } else {
            self.base
        }
    }

    /// Add `bytes` to the text node the reader is in, and refuse one past the limit.
    fn grow(&mut self, bytes: usize, offset: usize) -> Result<(), Error> {
        self.run += bytes;
        if self.run > self.max_text {
            return Err(self.limit(offset, TEXT_LIMIT));
        }
        Ok(())
    }

    /// Check a name against libxml2's length limit, and its syntax.
    fn check_name(&self, name: &str, ncname: bool, offset: usize, what: &str) -> Result<(), Error> {
        if name.len() > self.max_name {
            return Err(self.limit(offset, NAME_LIMIT));
        }
        let valid = if ncname {
            is_ncname(name)
        } else {
            is_name(name)
        };
        if !valid {
            return Err(self.syntax(offset, &format!("{what}: invalid name {name:?}")));
        }
        Ok(())
    }

    /// Split a qualified name into its prefix and local name, checking both.
    fn qname<'n>(
        &self,
        name: &'n str,
        offset: usize,
        what: &str,
    ) -> Result<(Option<&'n str>, &'n str), Error> {
        let parts: Vec<&str> = name.split(':').collect();
        for part in &parts {
            if part.len() > self.max_name {
                return Err(self.limit(offset, "Name too long: NCName"));
            }
        }
        match parts.as_slice() {
            [local] if is_ncname(local) => Ok((None, local)),
            [prefix, local] if is_ncname(prefix) && is_ncname(local) => Ok((Some(prefix), local)),
            [first, ..] if parts.len() > 1 && is_ncname(first) => {
                Err(self.syntax(offset, &format!("Failed to parse QName '{name}'")))
            }
            _ => Err(self.syntax(offset, &format!("{what}: invalid name {name:?}"))),
        }
    }

    /// Read a start tag.
    fn start(
        &mut self,
        tag: &quick_xml::events::BytesStart<'_>,
        before: usize,
        after: usize,
    ) -> Result<Event, Error> {
        if self.root == Root::After {
            return Err(self.outside(before));
        }
        if self.open.len() >= self.max_depth {
            let message = format!(
                "Excessive depth in document: {}, use XML_PARSE_HUGE option",
                self.max_depth
            );
            return Err(self.limit(before, &message));
        }
        self.reach(before, after, Piece::Markup)?;
        let name = tag.name();
        let name: &str = name.as_ref();
        let (prefix, local) = self.qname(name, before, "StartTag")?;
        let raw = tag.attributes_raw();
        let attributes = self.attributes(raw, name, before, before + 1 + name.len())?;
        // lxml checks the attributes, then the namespace declarations that
        // change what a prefix is bound to.
        let changed = |(attribute, value): &&(String, String)| {
            bound_prefix(attribute).is_some_and(|prefix| self.namespace(prefix) != Some(value))
        };
        let oversized = attributes
            .iter()
            .filter(|(attribute, _)| bound_prefix(attribute).is_none())
            .chain(attributes.iter().filter(changed))
            .find(|(_, value)| value.len() > self.max_text)
            .map(|(attribute, value)| Oversized {
                name: match bound_prefix(attribute) {
                    Some(_) => attribute.clone(),
                    None => attribute.rsplit(':').next().unwrap_or("").to_string(),
                },
                size: value.len(),
                huge: self.huge,
                line: self.line,
            });
        let scope = self.namespaces.len();
        for (attribute, value) in &attributes {
            let Some(declared) = bound_prefix(attribute) else {
                continue;
            };
            let message = if declared == "xmlns" {
                Some("redefinition of the xmlns prefix is forbidden")
            } else if value == XMLNS_NAMESPACE {
                Some("reuse of the xmlns namespace name is forbidden")
            } else if declared == "xml" && value != XML_NAMESPACE {
                Some("xml namespace prefix mapped to wrong URI")
            } else if declared != "xml" && value == XML_NAMESPACE {
                Some("xml namespace URI mapped to wrong prefix")
            } else if !declared.is_empty() && value.is_empty() {
                Some("Empty XML namespace is not allowed")
            } else if !value.is_empty() && !is_uri(value) {
                Some("the namespace name is not a valid URI")
            } else {
                None
            };
            if let Some(message) = message {
                self.namespaces.truncate(scope);
                return Err(self.syntax(before, message));
            }
            self.namespaces.push((declared.to_string(), value.clone()));
        }
        // The attributes the DTD gives a value the tag does not: libxml2 binds
        // their namespaces, unchecked, and the others are read through the DTD.
        let defaults: Vec<(String, String)> = self
            .dtd
            .attributes
            .get(name)
            .into_iter()
            .flatten()
            .filter_map(|declared| Some((declared.name.clone(), declared.value.clone()?)))
            .filter(|(attribute, _)| !attributes.iter().any(|(found, _)| found == attribute))
            .collect();
        // libxml2 counts each of them, and each namespace declaration the DTD
        // gives, as an entity's expansion: its name without the colon and its
        // value, where it stops at the tag's end.
        let sizes: Vec<usize> = self
            .dtd
            .attributes
            .get(name)
            .into_iter()
            .flatten()
            .filter_map(|declared| Some((&declared.name, declared.value.as_ref()?)))
            .filter(|(attribute, _)| {
                bound_prefix(attribute).is_some()
                    || !attributes.iter().any(|(found, _)| found == *attribute)
            })
            .map(|(attribute, value)| {
                attribute.len() - usize::from(attribute.contains(':')) + value.len()
            })
            .collect();
        let slash = self.input[..after].ends_with("/>");
        let end = after - 1 - usize::from(slash);
        for size in sizes {
            self.amplify(size as u64, end)?;
        }
        for (attribute, value) in &defaults {
            if let Some(declared) = bound_prefix(attribute) {
                self.namespaces.push((declared.to_string(), value.clone()));
            }
        }
        let result = self.element_names(prefix, local, &attributes, &defaults, before);
        if let Err(error) = result {
            self.namespaces.truncate(scope);
            return Err(error);
        }
        if self.root == Root::Before {
            self.refuse_markup_entities()?;
            self.root = Root::Inside;
        }
        self.open.push((scope, oversized.clone()));
        self.run = 0;
        // lxml's `get` reads a default through its declaration, which drops a
        // value its type does not allow.
        let declared = self.dtd.attributes.get(name).map_or(&[][..], Vec::as_slice);
        let allowed = |(attribute, value): &(String, String)| {
            declared
                .iter()
                .any(|found| found.name == *attribute && found.kind.allows(value))
        };
        let own = attributes
            .iter()
            .filter(|(attribute, _)| bound_prefix(attribute).is_none())
            .count();
        let attributes: Vec<(String, String)> = attributes
            .into_iter()
            .chain(defaults.into_iter().filter(allowed))
            .filter(|(attribute, _)| bound_prefix(attribute).is_none())
            .collect();
        let lang = attributes
            .iter()
            .find(|(attribute, _)| attribute == "xml:lang")
            .map(|(_, value)| Rc::from(value.as_str()));
        let names = self.check.map(|_| {
            let attributes: Vec<String> = attributes
                .iter()
                .take(own)
                .map(|(attribute, _)| match attribute.split_once(':') {
                    Some((prefix, _)) => self.namespace(prefix).unwrap_or("").to_string(),
                    None => String::new(),
                })
                .collect();
            Box::new(Names {
                element: self
                    .namespace(prefix.unwrap_or(""))
                    .unwrap_or("")
                    .to_string(),
                own,
                attributes,
            })
        });
        Ok(Event::Start(Start {
            name: local.to_string(),
            lang,
            attributes,
            line: self.line,
            oversized,
            names,
        }))
    }

    /// Return the namespace a prefix is bound to.
    fn namespace(&self, prefix: &str) -> Option<&str> {
        if prefix == "xml" {
            return Some(XML_NAMESPACE);
        }
        self.namespaces
            .iter()
            .rev()
            .find(|(bound, _)| bound == prefix)
            .map(|(_, uri)| uri.as_str())
    }

    /// Check that the element's and its attributes' prefixes are bound, and
    /// that no two attributes have the same namespace and local name, the
    /// attributes the DTD gives a default (`defaults`) included.
    fn element_names(
        &self,
        prefix: Option<&str>,
        local: &str,
        attributes: &[(String, String)],
        defaults: &[(String, String)],
        offset: usize,
    ) -> Result<(), Error> {
        // A DTD's default may bind a prefix to no namespace, which leaves an
        // element's prefix unbound.
        if let Some(prefix) = prefix
            && self.namespace(prefix).is_none_or(str::is_empty)
        {
            return Err(self.syntax(
                offset,
                &format!("Namespace prefix {prefix} on {local} is not defined"),
            ));
        }
        let mut expanded: Vec<(&str, &str)> = Vec::new();
        for (attribute, _) in attributes.iter().chain(defaults) {
            let Some((prefix, name)) = attribute.split_once(':') else {
                continue;
            };
            if prefix == "xmlns" {
                continue;
            }
            let Some(uri) = self.namespace(prefix) else {
                let message =
                    format!("Namespace prefix {prefix} for {name} on {local} is not defined");
                return Err(self.syntax(offset, &message));
            };
            if expanded.contains(&(uri, name)) {
                let message = format!("Namespaced Attribute {name} in '{uri}' redefined");
                return Err(self.syntax(offset, &message));
            }
            expanded.push((uri, name));
        }
        Ok(())
    }

    /// Parse the attributes of a start tag of the element `element`, its
    /// name as written: (qualified name, value) pairs. `raw` starts at `at`
    /// in the document, and errors name `offset`.
    ///
    /// libxml2 logs a name too long, and a value whose copy passes its limit
    /// ([`Reader::attribute_value`]), and drops the attribute, but for a copy
    /// it never started; it keeps a longer value it reads as it is.
    fn attributes(
        &mut self,
        raw: &str,
        element: &str,
        offset: usize,
        at: usize,
    ) -> Result<Vec<(String, String)>, Error> {
        let mut attributes: Vec<(String, String)> = Vec::new();
        let mut cursor = Cursor {
            text: raw,
            pos: 0,
            base: at,
        };
        loop {
            let spaced = cursor.skip_space();
            if cursor.rest().is_empty() {
                return Ok(attributes);
            }
            if !spaced {
                return Err(self.syntax(offset, "attributes construct error"));
            }
            let name = cursor.take_until(|c| is_space(c) || c == '=');
            let name_end = cursor.offset();
            let long = name.split(':').any(|part| part.len() > self.max_name);
            if !long {
                self.qname(name, offset, "error parsing attribute name")?;
            }
            cursor.skip_space();
            if !cursor.eat("=") {
                return Err(self.syntax(
                    offset,
                    &format!("Specification mandates value for attribute {name}"),
                ));
            }
            cursor.skip_space();
            let Some(value) = cursor.quoted() else {
                return Err(self.syntax(offset, "AttValue: \" or ' expected"));
            };
            if long {
                self.log(name_end, "Name too long: NCName");
                continue;
            }
            if attributes.iter().any(|(found, _)| found == name) {
                return Err(self.syntax(offset, &format!("Attribute {name} redefined")));
            }
            let normalize = self
                .dtd
                .attributes
                .get(element)
                .into_iter()
                .flatten()
                .any(|declared| declared.name == name && declared.kind != Kind::Text);
            let namespace = bound_prefix(name).is_some();
            // Where the value starts in the document: past its opening quote.
            let start = cursor.offset() - 1 - value.len();
            let (parsed, mut copy) =
                self.attribute_value(value, offset, start, false, normalize, namespace)?;
            // libxml2 copies a value without entity substitution, a namespace
            // declaration's aside. That copy is never longer than the value as
            // written.
            if !namespace {
                copy.over = false;
                if value.len() + CHAR_SPARE > self.max_text {
                    copy = self
                        .attribute_value(value, offset, start, true, normalize, false)?
                        .1;
                }
            }
            if copy.over {
                // libxml2 logs the limit and drops the attribute; one it never
                // started to copy, it keeps as it reads it in its input.
                self.log(cursor.offset() - 1, ATTRIBUTE_LIMIT);
                if copy.started {
                    continue;
                }
            }
            attributes.push((name.to_string(), parsed));
        }
    }

    /// Return an attribute's value, white space normalized and references
    /// expanded, and libxml2's copy of it (`xmlParseAttValueInternal`).
    ///
    /// libxml2 reads a value as it is, or copies it to normalize white space
    /// or replace a reference, and drops an attribute whose copy passes its
    /// limit. A value it never started to copy, it reads in its input: the
    /// part it read last. With `keep`, as it copies a value without entity
    /// substitution, it checks each entity reference but keeps it, and keeps
    /// an `&` as `&#38;`. With `normalize`, for a type other than CDATA, it
    /// drops the leading and trailing spaces and collapses each run of them,
    /// but not the spaces of an entity's text. A reference to a declared
    /// entity ends a run of spaces, even an empty one, but in a `namespace`
    /// declaration, whose entities libxml2 always expands. `offset` places
    /// its errors, and `start` is where the value starts in the document.
    fn attribute_value(
        &mut self,
        raw: &str,
        offset: usize,
        start: usize,
        keep: bool,
        normalize: bool,
        namespace: bool,
    ) -> Result<(String, ValueCopy), Error> {
        let source = raw;
        let raw = normalize_eols(source);
        // Each "\r\n" became one "\n": where each such "\n" ends in `raw`.
        let joined: Vec<usize> = source
            .match_indices("\r\n")
            .enumerate()
            .map(|(n, (at, _))| at - n + 1)
            .collect();
        let mut value = String::with_capacity(raw.len());
        let mut copy = ValueCopy {
            size: 0,
            max: self.max_text,
            end: 0,
            started: false,
            over: false,
        };
        // Whether libxml2 is in white space it normalizes.
        let mut in_space = true;
        let special: &[char] = if normalize {
            &['<', '&', '\t', '\n', ' ']
        } else {
            &['<', '&', '\t', '\n']
        };
        let mut rest = raw.as_str();
        while let Some(at) = rest.find(special) {
            if at > 0 {
                value.push_str(&rest[..at]);
                in_space = false;
            }
            if rest[at..].starts_with('<') {
                return Err(self.syntax(offset, "Unescaped '<' not allowed in attributes values"));
            }
            if !rest[at..].starts_with('&') {
                let space = rest[at..].starts_with(' ');
                rest = &rest[at + 1..];
                if normalize && in_space {
                    copy.add(&value, 0);
                } else if space {
                    value.push(' ');
                } else {
                    // A tab or line end, which libxml2 copies as a space.
                    copy.add(&value, 0);
                    value.push(' ');
                    copy.add(&value, 0);
                }
                in_space = true;
                continue;
            }
            copy.add(&value, 0);
            let Some(end) = rest[at..].find(';') else {
                return Err(self.syntax(offset, "EntityRef: expecting ';'"));
            };
            let body = &rest[at + 1..at + end];
            rest = &rest[at + end + 1..];
            // How far libxml2 has read the document at the end of this
            // reference, which bounds the expansion so far.
            let read = raw.len() - rest.len();
            let reached = start + read + joined.partition_point(|&end| end <= read);
            if body.starts_with('#') {
                let Some(c) = char_reference(body) else {
                    return Err(
                        self.syntax(offset, &format!("invalid character reference &{body};"))
                    );
                };
                // libxml2 adds any other character with 4 bytes to spare.
                let mut spare = 0;
                match c {
                    '&' if keep => value.push_str("&#38;"),
                    ' ' if normalize && in_space => {}
                    ' ' => value.push(' '),
                    c => {
                        value.push(c);
                        spare = CHAR_SPARE;
                    }
                }
                copy.add(&value, spare);
                in_space = c == ' ';
                continue;
            }
            if body.len() > self.max_name {
                // libxml2 logs the name too long, and drops the reference.
                self.log(offset, NAME_LIMIT);
                continue;
            }
            self.check_name(body, false, offset, "xmlParseEntityRef")?;
            match predefined(body) {
                Some('&') if keep => value.push_str("&#38;"),
                Some(c) => value.push(c),
                None => self.entity_in_attribute(body, &mut value, offset, reached, keep)?,
            }
            let declared = !namespace && self.dtd.general.contains_key(body);
            if value.len() > copy.end || declared {
                in_space = false;
            }
            copy.add(&value, 0);
        }
        value.push_str(rest);
        if copy.started {
            copy.add(&value, 0);
        } else {
            value.drain(..copy.end);
        }
        if normalize && in_space && value.ends_with(' ') {
            value.pop();
        }
        Ok((value, copy))
    }

    /// Append to an attribute value what the reference to the entity `name` stands for.
    ///
    /// `reached` is where the reference ends in the document: libxml2 checks
    /// the expansion against the bytes it has read up to there.
    fn entity_in_attribute(
        &mut self,
        name: &str,
        value: &mut String,
        offset: usize,
        reached: usize,
        keep: bool,
    ) -> Result<(), Error> {
        match self.dtd.general.get(name).map(|&at| &self.dtd.entities[at]) {
            Some(entity) if entity.content.is_some() => {
                let Some((size, _)) = self.nested(name, offset)? else {
                    // libxml2 logs entities nested too deep in an attribute
                    // value, and reads on.
                    self.log(offset, NESTING_LIMIT);
                    return Ok(());
                };
                if keep {
                    if self.in_default {
                        self.amplify(0, reached)?;
                    }
                    self.validate(name, offset)?;
                    value.push_str(&format!("&{name};"));
                } else {
                    self.amplify(size, reached)?;
                    self.expand(name, value, offset)?;
                    self.checked_in_attribute(name);
                }
                Ok(())
            }
            Some(_) => Err(self.external_in_attribute(name, offset)),
            None => self.undeclared(name, offset),
        }
    }

    /// Return the error of an attribute value that refers to an external or unparsed entity.
    fn external_in_attribute(&self, name: &str, offset: usize) -> Error {
        let unparsed = self
            .dtd
            .general
            .get(name)
            .is_some_and(|&at| self.dtd.entities[at].unparsed);
        if unparsed {
            self.syntax(
                offset,
                &format!("Entity reference to unparsed entity {name}"),
            )
        } else {
            self.syntax(
                offset,
                &format!("Attribute references external entity '{name}'"),
            )
        }
    }

    /// Refuse a reference to an undeclared entity where XML makes it an error.
    ///
    /// It is one unless the DOCTYPE has an external subset, or the internal
    /// subset refers to a parameter entity, and the document is not standalone.
    fn undeclared(&self, name: &str, offset: usize) -> Result<(), Error> {
        if self.standalone || !(self.dtd.external_subset || self.dtd.parameter_references) {
            return Err(self.syntax(offset, &format!("Entity '{name}' not defined")));
        }
        Ok(())
    }

    /// Append the replacement text of the internal entity `name` to an
    /// attribute value, its references expanded. Its size was measured, so
    /// it has no loop and is not too big.
    fn expand(&self, name: &str, value: &mut String, offset: usize) -> Result<(), Error> {
        let content = self.content(name);
        self.check_replacement(content, offset, false)?;
        let mut rest = content;
        while let Some(at) = rest.find(['<', '&']) {
            value.push_str(&rest[..at]);
            if rest[at..].starts_with('<') {
                let message = format!("'<' in entity '{name}' is not allowed in attributes values");
                return Err(self.syntax(offset, &message));
            }
            let end = rest[at..].find(';').unwrap_or(rest.len() - at);
            let body = &rest[at + 1..at + end];
            rest = &rest[(at + end + 1).min(rest.len())..];
            if let Some(c) = char_reference(body).or_else(|| predefined(body)) {
                value.push(c);
                continue;
            }
            match self.dtd.general.get(body).map(|&at| &self.dtd.entities[at]) {
                Some(entity) if entity.content.is_some() => self.expand(body, value, offset)?,
                Some(_) => return Err(self.external_in_attribute(body, offset)),
                None => self.undeclared(body, offset)?,
            }
        }
        value.push_str(rest);
        Ok(())
    }

    /// Check the internal entity `name` as [`Reader::expand`] does, without
    /// expanding it, and each entity it refers to once: an attribute value
    /// that keeps its references costs no more than the entities' text.
    fn validate(&mut self, name: &str, offset: usize) -> Result<(), Error> {
        if !self.validated.insert(name.to_string()) {
            return Ok(());
        }
        let content = self.content(name).to_string();
        self.check_replacement(&content, offset, false)?;
        let mut rest = content.as_str();
        while let Some(at) = rest.find(['<', '&']) {
            if rest[at..].starts_with('<') {
                let message = format!("'<' in entity '{name}' is not allowed in attributes values");
                return Err(self.syntax(offset, &message));
            }
            let end = rest[at..].find(';').unwrap_or(rest.len() - at);
            let body = &rest[at + 1..at + end];
            rest = &rest[(at + end + 1).min(rest.len())..];
            if char_reference(body).or_else(|| predefined(body)).is_some() {
                continue;
            }
            match self.dtd.general.get(body).map(|&at| &self.dtd.entities[at]) {
                Some(entity) if entity.content.is_some() => self.validate(body, offset)?,
                Some(_) => return Err(self.external_in_attribute(body, offset)),
                None => self.undeclared(body, offset)?,
            }
        }
        Ok(())
    }

    /// Return the replacement text of a declared internal general entity.
    fn content(&self, name: &str) -> &str {
        self.dtd
            .general
            .get(name)
            .and_then(|&at| self.dtd.entities[at].content.as_deref())
            .unwrap_or("")
    }

    /// Return the references in an entity's replacement text: the body of
    /// each, and where in the text it ends.
    fn references(content: &str) -> Vec<(&str, usize)> {
        let mut found = Vec::new();
        let mut start = 0;
        while let Some(at) = content[start..].find('&').map(|at| start + at) {
            let end = content[at..]
                .find(';')
                .map_or(content.len(), |end| at + end);
            start = (end + 1).min(content.len());
            found.push((&content[at + 1..end], start));
        }
        found
    }

    /// Return the size the internal entity `name` expands to, as libxml2
    /// counts it, and how deep its entities nest, itself included.
    ///
    /// # Errors
    ///
    /// [`Error::Limit`] for an entity that refers to itself, or whose
    /// entities nest too deep.
    fn measure(&mut self, name: &str, offset: usize) -> Result<(u64, usize), Error> {
        match self.nested(name, offset)? {
            Some(measured) => Ok(measured),
            None => Err(self.limit(offset, NESTING_LIMIT)),
        }
    }

    /// Return what [`Reader::measure`] does, or None for entities that nest
    /// too deep.
    ///
    /// # Errors
    ///
    /// [`Error::Limit`] for an entity that refers to itself.
    fn nested(&mut self, name: &str, offset: usize) -> Result<Option<(u64, usize)>, Error> {
        if self.measuring.iter().any(|found| found == name) {
            return Err(self.limit(offset, "Detected an entity reference loop"));
        }
        if self
            .too_deep
            .get(name)
            .is_some_and(|&depth| self.measuring.len() >= depth)
        {
            return Ok(None);
        }
        let measured = match self.sizes.get(name) {
            Some(&measured) => measured,
            None if self.measuring.len() + 1 >= self.max_nesting => return Ok(None),
            None => {
                let content = self.content(name).to_string();
                self.measuring.push(name.to_string());
                let mut found = Some((content.len() as u64, 1));
                for (body, _) in Self::references(&content) {
                    // An external entity, which is never read, costs what a reference does.
                    let internal =
                        match self.dtd.general.get(body).map(|&at| &self.dtd.entities[at]) {
                            Some(entity) => entity.content.is_some(),
                            None => continue,
                        };
                    let Some((size, height)) = found else { break };
                    if !internal {
                        found = Some((size.saturating_add(ENTITY_COST), height));
                        continue;
                    }
                    found = match self.nested(body, offset) {
                        Ok(Some((nested, below))) => Some((
                            size.saturating_add(nested).saturating_add(ENTITY_COST),
                            height.max(below + 1),
                        )),
                        Ok(None) => None,
                        Err(error) => {
                            self.measuring.pop();
                            return Err(error);
                        }
                    };
                }
                self.measuring.pop();
                let Some(measured) = found else {
                    self.too_deep.insert(name.to_string(), self.measuring.len());
                    return Ok(None);
                };
                self.sizes.insert(name.to_string(), measured);
                measured
            }
        };
        // The document counts as one level.
        if self.measuring.len() + measured.1 >= self.max_nesting {
            return Ok(None);
        }
        Ok(Some(measured))
    }

    /// Count an entity reference's expansion, and refuse an entity bomb.
    fn amplify(&mut self, size: u64, offset: usize) -> Result<(), Error> {
        self.expanded = self
            .expanded
            .saturating_add(size)
            .saturating_add(ENTITY_COST);
        if self.expanded > ALLOWED_EXPANSION && self.expanded / MAX_AMPLIFICATION > offset as u64 {
            return Err(self.limit(offset, AMPLIFICATION));
        }
        Ok(())
    }

    /// Check an internal entity's own expansion, as libxml2 does when its
    /// first reference in content reads its text: past [`ALLOWED_EXPANSION`]
    /// bytes, what the entities it refers to expand to may be at most
    /// [`MAX_AMPLIFICATION`] times the bytes of its text read up to each.
    /// Wherever the reference is, so a bomb late in a file is refused too.
    fn amplify_entity(&mut self, name: &str, offset: usize) -> Result<(), Error> {
        if !self.amplified.insert(name.to_string()) {
            return Ok(());
        }
        let content = self.content(name).to_string();
        let mut expanded: u64 = 0;
        for (body, end) in Self::references(&content) {
            let size = match self.dtd.general.get(body).map(|&at| &self.dtd.entities[at]) {
                Some(entity) if entity.content.is_some() => {
                    self.amplify_entity(body, offset)?;
                    self.measure(body, offset)?.0
                }
                Some(entity) if !entity.unparsed => 0,
                _ => continue,
            };
            expanded = expanded.saturating_add(size).saturating_add(ENTITY_COST);
            if expanded > ALLOWED_EXPANSION && expanded / MAX_AMPLIFICATION > end as u64 {
                return Err(self.limit(offset, AMPLIFICATION));
            }
        }
        Ok(())
    }

    /// Note that an attribute value outside the DTD expanded an entity, and
    /// the entities it refers to: libxml2 then never checks their own expansion.
    fn checked_in_attribute(&mut self, name: &str) {
        if !self.amplified.insert(name.to_string()) {
            return;
        }
        let content = self.content(name).to_string();
        for (body, _) in Self::references(&content) {
            let internal = self
                .dtd
                .general
                .get(body)
                .is_some_and(|&at| self.dtd.entities[at].content.is_some());
            if internal {
                self.checked_in_attribute(body);
            }
        }
    }

    /// Refuse an entity's replacement text that is no well-formed content, as
    /// libxml2 finds when it reads it: an `&` that starts no reference, a
    /// character reference to no character, or, in content, `]]>`.
    fn check_replacement(
        &self,
        content: &str,
        offset: usize,
        in_content: bool,
    ) -> Result<(), Error> {
        if in_content && content.contains("]]>") {
            return Err(self.syntax(offset, "Sequence ']]>' not allowed in content"));
        }
        let mut start = 0;
        while let Some(at) = content[start..].find('&').map(|at| start + at) {
            let end = content[at..].find(';').map(|end| at + end);
            let body = &content[at + 1..end.unwrap_or(content.len())];
            let valid = match body.strip_prefix('#') {
                Some(_) => char_reference(body).is_some(),
                None => is_name(body),
            };
            let Some(end) = end.filter(|_| valid) else {
                let message = format!("the entity text holds a malformed reference &{body}");
                return Err(self.syntax(offset, &message));
            };
            start = end + 1;
        }
        Ok(())
    }

    /// Check what an internal entity's text refers to, as libxml2 does at its
    /// first reference in content: an unparsed entity, or an undeclared one
    /// where that is an error, is refused.
    fn check_text(&mut self, name: &str, offset: usize) -> Result<(), Error> {
        if !self.checked.insert(name.to_string()) {
            return Ok(());
        }
        let content = self.content(name).to_string();
        self.check_replacement(&content, offset, true)?;
        for (body, _) in Self::references(&content) {
            if body.starts_with('#') || predefined(body).is_some() {
                continue;
            }
            match self.dtd.general.get(body).map(|&at| &self.dtd.entities[at]) {
                Some(entity) if entity.unparsed => {
                    return Err(self.syntax(
                        offset,
                        &format!("Entity reference to unparsed entity {body}"),
                    ));
                }
                Some(entity) if entity.content.is_some() => self.check_text(body, offset)?,
                Some(_) => {}
                None => self.undeclared(body, offset)?,
            }
        }
        Ok(())
    }

    /// Read a reference in content: a character, or an entity reference
    /// node; None for one libxml2 drops.
    fn reference(
        &mut self,
        body: &str,
        before: usize,
        after: usize,
    ) -> Result<Option<Event>, Error> {
        if body.starts_with('#') {
            let Some(c) = char_reference(body) else {
                return Err(self.syntax(before, &format!("invalid character reference &{body};")));
            };
            self.grow(c.len_utf8(), after)?;
            return Ok(Some(Event::Text(c.to_string(), self.line)));
        }
        if body.is_empty() {
            return Err(self.syntax(before, "xmlParseEntityRef: no name"));
        }
        if body.len() > self.max_name {
            // libxml2 logs the name too long, and drops the reference.
            self.log(before, NAME_LIMIT);
            return Ok(None);
        }
        self.check_name(body, false, before, "xmlParseEntityRef")?;
        if let Some(c) = predefined(body) {
            self.grow(1, after)?;
            return Ok(Some(Event::Text(c.to_string(), self.line)));
        }
        match self.dtd.general.get(body).map(|&at| &self.dtd.entities[at]) {
            Some(entity) if entity.unparsed => {
                return Err(self.syntax(
                    before,
                    &format!("Entity reference to unparsed entity {body}"),
                ));
            }
            Some(entity) if entity.content.is_some() => {
                let (size, _) = self.measure(body, after)?;
                self.check_text(body, after)?;
                self.amplify_entity(body, after)?;
                self.amplify(size, after)?;
            }
            // An external entity is never read, but costs what a reference does.
            Some(_) => self.amplify(0, after)?,
            None => self.undeclared(body, before)?,
        }
        self.run = 0;
        Ok(Some(Event::Node(None)))
    }

    /// Check a processing instruction's target, and its `length` where
    /// libxml2 checks it; return false for one libxml2 drops, logging a
    /// target too long.
    fn processing_instruction(
        &mut self,
        target: &str,
        length: Option<usize>,
        offset: usize,
    ) -> Result<bool, Error> {
        if target.is_empty() {
            return Err(self.syntax(offset, "xmlParsePI : no target name"));
        }
        if target.len() > self.max_name {
            self.log(offset, NAME_LIMIT);
            return Ok(false);
        }
        self.check_name(target, false, offset, "ParsePI")?;
        if target == "xml" {
            return Err(self.syntax(
                offset,
                "XML declaration allowed only at the start of the document",
            ));
        }
        if target.eq_ignore_ascii_case("xml") {
            return Err(self.syntax(offset, "Invalid PI name"));
        }
        if target.contains(':') {
            let message = format!("colons are forbidden from PI names '{target}'");
            return Err(self.syntax(offset, &message));
        }
        if length.is_some_and(|length| length > self.max_text) {
            return Err(self.syntax(offset, &format!("PI {target} too big found")));
        }
        Ok(true)
    }

    /// Return where the white space from `at` ends.
    fn blanks(&self, at: usize) -> usize {
        at + self.input[at..].len() - self.input[at..].trim_start_matches(is_space).len()
    }

    /// Return where libxml2 gives up a processing instruction whose text,
    /// its target and data from `at`, is too long for its buffer, if it is.
    fn gives_up(&self, pi: &str, at: usize) -> Option<usize> {
        let target = pi.find(is_space).unwrap_or(pi.len());
        let data = pi[target..].trim_start_matches(is_space);
        let start = at + pi.len() - data.len();
        data.char_indices()
            .find(|&(offset, _)| offset + BUFFER_SPARE >= self.max_text)
            .map(|(offset, _)| start + offset)
    }

    /// Check the XML declaration, and note whether the document is standalone.
    fn declaration(&mut self, span: &str) -> Result<(), Error> {
        let inner = span
            .strip_prefix("<?xml")
            .and_then(|rest| rest.strip_suffix("?>"))
            .unwrap_or("");
        let attributes = self.attributes(inner.trim_end_matches(is_space), "", 0, 5)?;
        let names: Vec<&str> = attributes.iter().map(|(name, _)| name.as_str()).collect();
        let allowed = [
            &["version"][..],
            &["version", "encoding"],
            &["version", "standalone"],
            &["version", "encoding", "standalone"],
        ];
        if !allowed.contains(&names.as_slice()) {
            return Err(self.syntax(0, "Malformed declaration expecting version"));
        }
        for (name, value) in &attributes {
            let valid = match name.as_str() {
                "version" => value.strip_prefix("1.").is_some_and(|minor| {
                    !minor.is_empty() && minor.bytes().all(|byte| byte.is_ascii_digit())
                }),
                "encoding" => {
                    let mut chars = value.chars();
                    chars.next().is_some_and(|c| c.is_ascii_alphabetic())
                        && chars.all(|c| c.is_ascii_alphanumeric() || matches!(c, '.' | '_' | '-'))
                }
                _ => matches!(value.as_str(), "yes" | "no"),
            };
            if !valid {
                return Err(self.syntax(0, &format!("Invalid XML declaration: {name}=\"{value}\"")));
            }
            if name == "standalone" {
                self.standalone = value == "yes";
            }
        }
        Ok(())
    }

    /// Read the DOCTYPE: its external ID, which is not fetched, and the
    /// entities its internal subset declares.
    fn doctype_declaration(&mut self, span: &'a str, offset: usize) -> Result<(), Error> {
        let mut cursor = Cursor {
            text: span,
            pos: 0,
            base: offset,
        };
        if !cursor.eat("<!DOCTYPE") {
            return Err(self.syntax(offset, "StartTag: invalid element name"));
        }
        if !cursor.skip_space() {
            return Err(self.syntax(cursor.offset(), "Space required after 'DOCTYPE'"));
        }
        let name = cursor.take_until(|c| is_space(c) || matches!(c, '[' | '>'));
        self.check_name(name, false, cursor.offset(), "xmlParseDocTypeDecl")?;
        let spaced = cursor.skip_space();
        if spaced && (cursor.rest().starts_with("SYSTEM") || cursor.rest().starts_with("PUBLIC")) {
            self.external_id(&mut cursor, false)?;
            self.dtd.external_subset = true;
            cursor.skip_space();
        }
        if cursor.eat("[") {
            self.internal_subset(&mut cursor)?;
            cursor.skip_space();
        }
        if cursor.rest() != ">" {
            return Err(self.syntax(cursor.offset(), "DOCTYPE improperly terminated"));
        }
        if self.dtd.declarations
            && let Some(check) = self.check
        {
            check.borrow_mut().declared(self.line);
        }
        Ok(())
    }

    /// Read an external ID: `SYSTEM` and a literal, or `PUBLIC` and two.
    ///
    /// With `public_alone`, as in a notation, `PUBLIC` may have one literal.
    fn external_id(&self, cursor: &mut Cursor<'_>, public_alone: bool) -> Result<(), Error> {
        let public = cursor.eat("PUBLIC");
        if !public && !cursor.eat("SYSTEM") {
            return Err(self.syntax(cursor.offset(), "SYSTEM or PUBLIC expected"));
        }
        if !cursor.skip_space() {
            return Err(self.syntax(cursor.offset(), "Space required after 'SYSTEM' or 'PUBLIC'"));
        }
        if public {
            let id = self.literal(cursor, "Public ID")?;
            let pubid = |c: char| {
                c.is_ascii_alphanumeric()
                    || matches!(c, ' ' | '\r' | '\n')
                    || "-'()+,./:=?;!*#@$_%".contains(c)
            };
            if !id.chars().all(pubid) {
                return Err(self.syntax(
                    cursor.offset(),
                    "Unfinished System or Public ID \" or ' expected",
                ));
            }
            let spaced = cursor.skip_space();
            if public_alone && !cursor.rest().starts_with(['"', '\'']) {
                return Ok(());
            }
            if !spaced {
                return Err(self.syntax(
                    cursor.offset(),
                    "Space required after the Public Identifier",
                ));
            }
        }
        self.literal(cursor, "SystemLiteral")?;
        Ok(())
    }

    /// Read a quoted system or public literal; `what` names it in the error
    /// of one too long.
    fn literal<'c>(&self, cursor: &mut Cursor<'c>, what: &str) -> Result<&'c str, Error> {
        let start = cursor.offset();
        let Some(value) = cursor.quoted() else {
            return Err(self.syntax(start, "Unfinished System or Public ID \" or ' expected"));
        };
        if value.len() > self.max_name {
            return Err(self.limit(start, &format!("Name too long: {what}")));
        }
        Ok(value)
    }

    /// Read the internal subset, up to its `]`.
    fn internal_subset(&mut self, cursor: &mut Cursor<'_>) -> Result<(), Error> {
        loop {
            cursor.skip_space();
            let start = cursor.offset();
            if cursor.eat("]") {
                return Ok(());
            }
            if cursor.eat("<!ENTITY") {
                self.entity_declaration(cursor)?;
            } else if cursor.eat("<!ELEMENT") {
                self.element_declaration(cursor)?;
                self.dtd.declarations = true;
            } else if cursor.eat("<!ATTLIST") {
                self.attribute_list_declaration(cursor)?;
                self.dtd.declarations = true;
            } else if cursor.eat("<!NOTATION") {
                self.notation_declaration(cursor)?;
                self.dtd.declarations = true;
            } else if cursor.eat("<!--") {
                let Some(end) = cursor.rest().find("-->") else {
                    return Err(self.syntax(start, "Comment not terminated"));
                };
                let comment = &cursor.rest()[..end];
                if comment.contains("--") || comment.ends_with('-') {
                    return Err(self.syntax(start, "Double hyphen within comment"));
                }
                if comment.len() > self.max_text {
                    return Err(self.limit(start, "Comment too big found"));
                }
                cursor.pos += end + 3;
            } else if cursor.eat("<?") {
                let Some(end) = cursor.rest().find("?>") else {
                    return Err(self.syntax(start, "PI not terminated"));
                };
                let pi = &cursor.rest()[..end];
                cursor.pos += end + 2;
                if let Some(at) = self.gives_up(pi, start + 2) {
                    // libxml2 then ends the subset where it is, and moves one
                    // character on, past white space and a `]`.
                    let mut at = self.blanks(at);
                    if self.input[at..].starts_with(']') {
                        at = self.blanks(at + 1);
                    }
                    let next = self.input[at..].chars().next().map_or(0, char::len_utf8);
                    return Err(self.limit(self.blanks(at + next), BUFFER_LIMIT));
                }
                let target = pi.split(is_space).next().unwrap_or("");
                self.processing_instruction(target, None, start)?;
            } else if cursor.eat("%") {
                let name = cursor.take_until(|c| c == ';');
                self.check_name(name, false, start, "PEReference")?;
                if !cursor.eat(";") {
                    return Err(self.syntax(start, "PEReference: expecting ';'"));
                }
                self.dtd.parameter_references = true;
                // An internal parameter entity with markup is refused at the
                // root; one without is only white space between declarations.
                let content = self
                    .dtd
                    .parameter
                    .get(name)
                    .and_then(|&at| self.dtd.entities[at].content.as_deref());
                if let Some(content) = content
                    && !content.contains('<')
                    && !content.chars().all(is_space)
                {
                    return Err(self.syntax(start, "Content error in the internal subset"));
                }
            } else {
                return Err(self.syntax(start, "Content error in the internal subset"));
            }
        }
    }

    /// Read a name in a declaration.
    fn declared_name<'c>(&self, cursor: &mut Cursor<'c>, what: &str) -> Result<&'c str, Error> {
        let at = cursor.offset();
        let name = cursor.name_chars();
        self.check_name(name, false, at, what)?;
        Ok(name)
    }

    /// Read the end of a declaration: white space, then its `>`.
    fn declaration_end(&self, cursor: &mut Cursor<'_>, message: &str) -> Result<(), Error> {
        cursor.skip_space();
        if !cursor.eat(">") {
            return Err(self.syntax(cursor.offset(), message));
        }
        Ok(())
    }

    /// Check an element type declaration, after its `<!ELEMENT`.
    fn element_declaration(&self, cursor: &mut Cursor<'_>) -> Result<(), Error> {
        if !cursor.skip_space() {
            return Err(self.syntax(cursor.offset(), "Space required after 'ELEMENT'"));
        }
        self.declared_name(cursor, "xmlParseElementDecl")?;
        if !cursor.skip_space() {
            return Err(self.syntax(cursor.offset(), "Space required after the element name"));
        }
        if !(cursor.eat("EMPTY") || cursor.eat("ANY")) {
            if !cursor.eat("(") {
                return Err(self.syntax(
                    cursor.offset(),
                    "xmlParseElementDecl: 'EMPTY', 'ANY' or '(' expected",
                ));
            }
            cursor.skip_space();
            if cursor.eat("#PCDATA") {
                self.mixed_content(cursor)?;
            } else {
                self.children_content(cursor)?;
            }
        }
        self.declaration_end(cursor, "xmlParseElementDecl: expected '>' at the end")
    }

    /// Check a mixed content model, after its `(#PCDATA`.
    fn mixed_content(&self, cursor: &mut Cursor<'_>) -> Result<(), Error> {
        cursor.skip_space();
        if cursor.eat(")") {
            cursor.eat("*");
            return Ok(());
        }
        while cursor.eat("|") {
            cursor.skip_space();
            self.declared_name(cursor, "xmlParseElementMixedContentDecl")?;
            cursor.skip_space();
        }
        if !cursor.eat(")*") {
            return Err(self.syntax(cursor.offset(), "MixedContentDecl : '|' or ')*' expected"));
        }
        Ok(())
    }

    /// Check a children content model, after its first `(`: groups of names
    /// that one separator joins, nested at most 256 deep (2,048 with `huge_tree`).
    fn children_content(&self, cursor: &mut Cursor<'_>) -> Result<(), Error> {
        let max_depth = if self.huge {
            MAX_HUGE_GROUPS
        } else {
            MAX_GROUPS
        };
        // The separator of each open group, once it has one.
        let mut groups: Vec<Option<char>> = vec![None];
        loop {
            cursor.skip_space();
            if cursor.eat("(") {
                if groups.len() == max_depth {
                    let message = format!(
                        "xmlParseElementChildrenContentDecl : depth {} too deep, use \
                         XML_PARSE_HUGE",
                        max_depth + 1
                    );
                    return Err(self.limit(cursor.offset(), &message));
                }
                groups.push(None);
                continue;
            }
            self.declared_name(cursor, "ContentDecl : Name or '(' expected")?;
            cursor.eat_occurrence();
            cursor.skip_space();
            while cursor.eat(")") {
                cursor.eat_occurrence();
                groups.pop();
                if groups.is_empty() {
                    return Ok(());
                }
                cursor.skip_space();
            }
            let separator = cursor
                .rest()
                .chars()
                .next()
                .filter(|c| matches!(c, ',' | '|'));
            let Some(separator) = separator else {
                return Err(self.syntax(cursor.offset(), "ContentDecl : ',' '|' or ')' expected"));
            };
            let open = groups.last_mut().expect("a group is open");
            if let Some(expected) = *open
                && expected != separator
            {
                let message = format!("xmlParseElementChildrenContentDecl : '{expected}' expected");
                return Err(self.syntax(cursor.offset(), &message));
            }
            *open = Some(separator);
            cursor.pos += 1;
        }
    }

    /// Check a notation declaration, after its `<!NOTATION`.
    fn notation_declaration(&self, cursor: &mut Cursor<'_>) -> Result<(), Error> {
        if !cursor.skip_space() {
            return Err(self.syntax(cursor.offset(), "Space required after '<!NOTATION'"));
        }
        let at = cursor.offset();
        let name = self.declared_name(cursor, "NOTATION: Name expected here")?;
        if name.contains(':') {
            let message = format!("colons are forbidden from notation names '{name}'");
            return Err(self.syntax(at, &message));
        }
        if !cursor.skip_space() {
            return Err(self.syntax(cursor.offset(), "Space required after the NOTATION name'"));
        }
        self.external_id(cursor, true)?;
        self.declaration_end(cursor, "'>' required to close NOTATION declaration")
    }

    /// Read an attribute-list declaration, after its `<!ATTLIST`, and keep
    /// the first declaration of each attribute.
    fn attribute_list_declaration(&mut self, cursor: &mut Cursor<'_>) -> Result<(), Error> {
        if !cursor.skip_space() {
            return Err(self.syntax(cursor.offset(), "Space required after '<!ATTLIST'"));
        }
        let element = self
            .declared_name(cursor, "ATTLIST: no name for Element")?
            .to_string();
        cursor.skip_space();
        while !cursor.eat(">") {
            let attribute = self
                .declared_name(cursor, "ATTLIST: no name for Attribute")?
                .to_string();
            if !cursor.skip_space() {
                return Err(self.syntax(cursor.offset(), "Space required after the attribute name"));
            }
            let kind = self.attribute_type(cursor)?;
            if !cursor.skip_space() {
                return Err(self.syntax(cursor.offset(), "Space required after the attribute type"));
            }
            let mut value = self.default_declaration(cursor)?;
            if kind != Kind::Text {
                value = value.map(|value| collapse_spaces(&value));
            }
            if !cursor.skip_space() && !cursor.rest().starts_with('>') {
                return Err(self.syntax(
                    cursor.offset(),
                    "Space required after the attribute default value",
                ));
            }
            let declared = self.dtd.attributes.entry(element.clone()).or_default();
            if !declared.iter().any(|found| found.name == attribute) {
                declared.push(Declared {
                    name: attribute,
                    value,
                    kind,
                });
            }
        }
        Ok(())
    }

    /// Read an attribute type: a keyword, a notation type or an enumeration.
    fn attribute_type(&self, cursor: &mut Cursor<'_>) -> Result<Kind, Error> {
        let keywords = [
            ("CDATA", Kind::Text),
            ("IDREFS", Kind::Names),
            ("IDREF", Kind::Name),
            ("ID", Kind::Name),
            ("ENTITY", Kind::Name),
            ("ENTITIES", Kind::Names),
            ("NMTOKENS", Kind::Tokens),
            ("NMTOKEN", Kind::Token),
        ];
        if let Some(&(_, kind)) = keywords.iter().find(|(keyword, _)| cursor.eat(keyword)) {
            return Ok(kind);
        }
        let notation = cursor.eat("NOTATION");
        if notation && !cursor.skip_space() {
            return Err(self.syntax(cursor.offset(), "Space required after 'NOTATION'"));
        }
        if !cursor.eat("(") {
            return Err(self.syntax(cursor.offset(), "'(' required to start ATTLIST enumeration"));
        }
        loop {
            cursor.skip_space();
            if notation {
                self.declared_name(cursor, "Name expected in NOTATION declaration")?;
            } else {
                let at = cursor.offset();
                let token = cursor.name_chars();
                if token.len() > self.max_name {
                    return Err(self.limit(at, "Name too long: NmToken"));
                }
                if token.is_empty() {
                    return Err(self.syntax(at, "NmToken expected in ATTLIST enumeration"));
                }
            }
            cursor.skip_space();
            if cursor.eat(")") {
                return Ok(if notation { Kind::Name } else { Kind::Tokens });
            }
            if !cursor.eat("|") {
                return Err(self.syntax(
                    cursor.offset(),
                    "')' required to finish ATTLIST enumeration",
                ));
            }
        }
    }

    /// Read an attribute's default declaration: its default or fixed value, if it has one.
    fn default_declaration(&mut self, cursor: &mut Cursor<'_>) -> Result<Option<String>, Error> {
        if cursor.eat("#REQUIRED") || cursor.eat("#IMPLIED") {
            return Ok(None);
        }
        if cursor.eat("#FIXED") && !cursor.skip_space() {
            return Err(self.syntax(cursor.offset(), "Space required after '#FIXED'"));
        }
        let at = cursor.offset();
        let Some(raw) = cursor.quoted() else {
            return Err(self.syntax(at, "AttValue: \" or ' expected"));
        };
        self.in_default = true;
        let read = self.attribute_value(raw, at, at + 1, true, false, false);
        self.in_default = false;
        let (value, copy) = read?;
        if copy.over || value.len() > self.max_text {
            // libxml2 always copies a default, logs one too long, and keeps none.
            self.log(cursor.offset() - 1, ATTRIBUTE_LIMIT);
            return Ok(None);
        }
        Ok(Some(value))
    }

    /// Read an entity declaration, after its `<!ENTITY`.
    fn entity_declaration(&mut self, cursor: &mut Cursor<'_>) -> Result<(), Error> {
        if !cursor.skip_space() {
            return Err(self.syntax(cursor.offset(), "Space required after '<!ENTITY'"));
        }
        let parameter = cursor.eat("%");
        if parameter && !cursor.skip_space() {
            return Err(self.syntax(cursor.offset(), "Space required after '%'"));
        }
        let name = cursor.take_until(|c| is_space(c) || matches!(c, '"' | '\'' | '>'));
        if name.len() > self.max_name {
            return Err(self.limit(cursor.offset(), "Name too long: Name"));
        }
        self.check_name(name, false, cursor.offset(), "xmlParseEntityDecl")?;
        if name.contains(':') {
            let message = format!("colons are forbidden from entities names '{name}'");
            return Err(self.syntax(cursor.offset(), &message));
        }
        if !cursor.skip_space() {
            return Err(self.syntax(cursor.offset(), "Space required after the entity name"));
        }
        let (content, unparsed) = if cursor.rest().starts_with(['"', '\'']) {
            let Some(value) = self.entity_value(cursor)? else {
                // libxml2 logs a value too long, and declares no entity.
                return self.declaration_end(
                    cursor,
                    &format!("xmlParseEntityDecl: entity {name} not terminated"),
                );
            };
            (Some(value), false)
        } else {
            self.external_id(cursor, false)?;
            let spaced = cursor.skip_space();
            let mut unparsed = false;
            if !parameter && spaced && cursor.eat("NDATA") {
                if !cursor.skip_space() {
                    return Err(self.syntax(cursor.offset(), "Space required after 'NDATA'"));
                }
                let notation = cursor.take_until(|c| is_space(c) || c == '>');
                self.check_name(notation, false, cursor.offset(), "NDATA")?;
                unparsed = true;
            }
            (None, unparsed)
        };
        cursor.skip_space();
        if !cursor.eat(">") {
            return Err(self.syntax(
                cursor.offset(),
                &format!("xmlParseEntityDecl: entity {name} not terminated"),
            ));
        }
        // libxml2 keeps the first declaration of a name, and never redefines a predefined entity.
        let table = if parameter {
            &self.dtd.parameter
        } else {
            &self.dtd.general
        };
        if table.contains_key(name) || (!parameter && predefined(name).is_some()) {
            return Ok(());
        }
        let at = self.dtd.entities.len();
        self.dtd.entities.push(Entity {
            name: name.to_string(),
            content,
            unparsed,
        });
        let table = if parameter {
            &mut self.dtd.parameter
        } else {
            &mut self.dtd.general
        };
        table.insert(name.to_string(), at);
        Ok(())
    }

    /// Read an entity's quoted value: its replacement text, with character
    /// references expanded and entity references kept.
    fn entity_value(&mut self, cursor: &mut Cursor<'_>) -> Result<Option<String>, Error> {
        let start = cursor.offset();
        let Some(raw) = cursor.quoted() else {
            return Err(self.syntax(start, "EntityValue: \" or ' expected"));
        };
        let raw = normalize_eols(raw);
        let mut value = String::with_capacity(raw.len());
        let mut rest = raw.as_str();
        while let Some(at) = rest.find(['%', '&']) {
            value.push_str(&rest[..at]);
            if rest[at..].starts_with('%') {
                return Err(self.syntax(start, "PEReferences forbidden in internal subset"));
            }
            let end = rest[at..].find(';');
            let body = end.map_or("", |end| &rest[at + 1..at + end]);
            if body.starts_with('#') {
                let Some(c) = char_reference(body) else {
                    return Err(
                        self.syntax(start, &format!("invalid character reference &{body};"))
                    );
                };
                value.push(c);
            } else if is_name(body) {
                value.push('&');
                value.push_str(body);
                value.push(';');
            } else {
                return Err(self.syntax(
                    start,
                    "EntityValue: '&' forbidden except for entities references",
                ));
            }
            rest = &rest[at + body.len() + 2..];
        }
        value.push_str(rest);
        if value.len() > self.max_text {
            self.log(
                cursor.offset() - 1,
                "Resource limit exceeded: entity length too long",
            );
            return Ok(None);
        }
        Ok(Some(value))
    }

    /// Refuse a DTD that declares an entity with markup in its text, as
    /// `parsing._refuse_markup_entities` does at the first element.
    fn refuse_markup_entities(&self) -> Result<(), Error> {
        match self.dtd.entities.iter().find(|entity| {
            entity
                .content
                .as_deref()
                .is_some_and(|text| text.contains('<'))
        }) {
            Some(entity) => Err(Error::Refused(format!(
                "{}: the DTD declares the entity &{name}; with XML markup in its text. ddigraph \
                 does not expand entities in element content, so it cannot read this file. \
                 Replace each &{name}; with its text.",
                self.path,
                name = entity.name
            ))),
            None => Ok(()),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Read a document; return its events, or its error.
    fn read(document: &str) -> Result<Vec<Event>, Error> {
        read_with(document, false)
    }

    fn read_with(document: &str, huge_tree: bool) -> Result<Vec<Event>, Error> {
        let document = Document::new(document.to_string());
        let mut reader = Reader::new("f.xml", &document, huge_tree, Events::End);
        let mut events = Vec::new();
        while let Some(event) = reader.next()? {
            events.push(event);
        }
        Ok(events)
    }

    fn start(name: &str, lang: Option<&str>, line: u64) -> Event {
        Event::Start(Start {
            name: name.to_string(),
            lang: lang.map(Rc::from),
            attributes: lang
                .map(|lang| ("xml:lang".to_string(), lang.to_string()))
                .into_iter()
                .collect(),
            line,
            oversized: None,
            names: None,
        })
    }

    fn text(value: &str, line: u64) -> Event {
        Event::Text(value.to_string(), line)
    }

    fn is_xml(result: Result<Vec<Event>, Error>) -> bool {
        matches!(result, Err(Error::Xml { .. }))
    }

    fn is_limit(result: Result<Vec<Event>, Error>) -> bool {
        matches!(result, Err(Error::Limit(_)))
    }

    #[test]
    fn a_start_tag_is_on_the_line_of_its_closing_bracket() {
        let events = read("<a\n x=\"1\"\n>\n<p:b xmlns:p=\"u\"\n\n/>\r\n</a>").expect("read");
        let a = Event::Start(Start {
            name: "a".to_string(),
            lang: None,
            attributes: vec![("x".to_string(), "1".to_string())],
            line: 3,
            oversized: None,
            names: None,
        });
        assert_eq!(
            events,
            [
                a,
                text("\n", 4),
                start("b", None, 6),
                Event::End,
                text("\n", 7),
                Event::End
            ]
        );
        // A lone carriage return ends a line in the text, not in the count.
        let events = read("<a>\r<b/>\r\n<c/></a>").expect("read");
        assert_eq!(events[1], text("\n", 1));
        assert_eq!(events[4], text("\n", 2));
        assert_eq!(events[5], start("c", None, 2));
    }

    #[test]
    fn comments_instructions_and_entities_are_nodes_and_cdata_is_text() {
        let events = read(
            "<!DOCTYPE a [<!ENTITY e \"x\">]><a>t<!--c\n-->u<?p\nd?>v<![CDATA[\nw]]>&e;&amp;&#65;</a>",
        )
        .expect("read");
        assert_eq!(
            events,
            [
                start("a", None, 1),
                text("t", 1),
                Event::Node(Some(2)),
                text("u", 2),
                Event::Node(Some(3)),
                text("v", 3),
                text("\nw", 4),
                Event::Node(None),
                text("&", 4),
                text("A", 4),
                Event::End,
            ]
        );
    }

    #[test]
    fn xml_lang_is_read_with_entities_expanded_and_white_space_normalized() {
        let events = read("<!DOCTYPE a [<!ENTITY e \"f&#10;r\">]><a xml:lang=\"&e;\"><b xml:lang=\" e\tn\r\n\"/></a>")
            .expect("read");
        assert_eq!(events[0], start("a", Some("f\nr"), 1));
        assert_eq!(events[1], start("b", Some(" e n "), 2));
    }

    #[test]
    fn an_undeclared_entity_is_an_error_without_an_external_subset() {
        assert!(is_xml(read("<a>&u;</a>")));
        assert!(is_xml(read("<!DOCTYPE a [<!ENTITY e \"x\">]><a>&u;</a>")));
        assert!(is_xml(read(
            "<?xml version=\"1.0\" standalone=\"yes\"?><!DOCTYPE a SYSTEM \"x\"><a>&u;</a>"
        )));
        assert_eq!(
            read("<!DOCTYPE a SYSTEM \"x.dtd\"><a>&u;</a>").expect("read")[1],
            Event::Node(None)
        );
        assert_eq!(
            read("<!DOCTYPE a [%p;]><a>&u;</a>").expect("read")[1],
            Event::Node(None)
        );
        let events = read("<!DOCTYPE a SYSTEM \"x\"><a xml:lang=\"e&u;n\"/>").expect("read");
        assert_eq!(events[0], start("a", Some("en"), 1));
    }

    #[test]
    fn an_entity_with_markup_is_refused_at_the_root() {
        for dtd in [
            "<!ENTITY e \"<x/>\">",
            "<!ENTITY e \"&#60;x/>\">",
            "<!ENTITY % e \"<!ENTITY x 'y'>\">",
        ] {
            let result = read(&format!("<!DOCTYPE a [{dtd}]><a/>"));
            let Err(Error::Refused(message)) = result else {
                panic!("{dtd}: {result:?}")
            };
            assert!(
                message.contains("declares the entity &e; with XML markup"),
                "{message}"
            );
        }
        // A predefined entity is never redefined, and a character reference stays one.
        assert!(
            read("<!DOCTYPE a [<!ENTITY lt \"&#60;\"><!ENTITY e \"a&#38;#60;b\">]><a/>").is_ok()
        );
    }

    #[test]
    fn external_entities_and_dtds_are_never_fetched() {
        let events = read("<!DOCTYPE a SYSTEM \"file:///etc/passwd\" [<!ENTITY x SYSTEM \"file:///etc/passwd\">]><a>&x;</a>")
            .expect("read");
        assert_eq!(events, [start("a", None, 1), Event::Node(None), Event::End]);
        assert!(is_xml(read(
            "<!DOCTYPE a [<!ENTITY x SYSTEM \"y\">]><a b=\"&x;\"/>"
        )));
        assert!(is_xml(read(
            "<!DOCTYPE a [<!NOTATION n SYSTEM \"x\"><!ENTITY x SYSTEM \"y\" NDATA n>]><a>&x;</a>"
        )));
    }

    fn billion_laughs() -> String {
        let mut dtd = String::from("<!ENTITY lol \"lol\">");
        for level in 1..10 {
            let previous = if level == 1 {
                "lol".to_string()
            } else {
                format!("lol{}", level - 1)
            };
            dtd.push_str(&format!(
                "<!ENTITY lol{level} \"{}\">",
                format!("&{previous};").repeat(10)
            ));
        }
        format!("<!DOCTYPE a [{dtd}]>")
    }

    #[test]
    fn an_entity_bomb_is_refused_even_with_huge_tree() {
        for huge_tree in [false, true] {
            for body in ["<a>&lol9;</a>", "<a b=\"&lol9;\"/>"] {
                let result = read_with(&format!("{}{body}", billion_laughs()), huge_tree);
                let Err(Error::Limit(message)) = result else {
                    panic!("{result:?}")
                };
                assert!(message.contains("expand far beyond"), "{message}");
            }
        }
        assert!(read(&format!("{}<a b=\"&lol3;\">&lol3;</a>", billion_laughs())).is_ok());
        let looped = "<!DOCTYPE a [<!ENTITY x \"&y;\"><!ENTITY y \"&x;\">]>";
        assert!(is_limit(read(&format!("{looped}<a>&x;</a>"))));
        assert!(read(&format!("{looped}<a/>")).is_ok());
    }

    #[test]
    fn entities_nest_at_most_19_deep_or_39_with_huge_tree() {
        let chain = |depth: usize| {
            let dtd: String = (0..depth)
                .map(|at| format!("<!ENTITY e{at} \"x&e{};\">", at + 1))
                .collect();
            format!("<!DOCTYPE a [{dtd}<!ENTITY e{depth} \"end\">]><a b=\"&e0;\">&e0;</a>")
        };
        assert!(read(&chain(18)).is_ok());
        assert!(is_limit(read(&chain(19))));
        assert!(read_with(&chain(38), true).is_ok());
        assert!(is_limit(read_with(&chain(39), true)));
    }

    #[test]
    fn the_tree_is_at_most_256_deep_or_2048_with_huge_tree() {
        let deep = |depth: usize| "<a>".repeat(depth) + &"</a>".repeat(depth);
        assert!(read(&deep(256)).is_ok());
        let Err(Error::Limit(message)) = read(&deep(257)) else {
            panic!("not refused")
        };
        assert!(message.contains("DDIGRAPH_XML_HUGE_TREE"), "{message}");
        assert!(read_with(&deep(2048), true).is_ok());
        let Err(Error::Limit(message)) = read_with(&deep(2049), true) else {
            panic!("not refused")
        };
        assert!(message.contains("already on"), "{message}");
    }

    #[test]
    fn a_name_is_at_most_50000_bytes_unless_huge_tree() {
        assert!(read(&format!("<{}/>", "a".repeat(50_000))).is_ok());
        assert!(is_limit(read(&format!("<{}/>", "a".repeat(50_001)))));
        assert!(is_limit(read(&format!("<{}/>", "\u{e9}".repeat(25_001)))));
        assert!(read_with(&format!("<{}/>", "a".repeat(50_001)), true).is_ok());
        assert!(is_limit(read(&format!(
            "<a {}=\"1\"/>",
            "b".repeat(50_001)
        ))));
        assert!(is_limit(read(&format!(
            "<!DOCTYPE a [<!ENTITY {} \"x\">]><a/>",
            "e".repeat(50_001)
        ))));
    }

    #[test]
    fn text_attributes_comments_and_markup_are_at_most_10_mb() {
        let big = "x".repeat(MAX_TEXT + 1);
        let half = "x".repeat(MAX_TEXT / 2);
        assert!(read(&format!("<a>{}</a>", &big[1..])).is_ok());
        for document in [
            format!("<a>{big}</a>"),
            format!("<a>{half}&#65;{half}</a>"),
            format!("<a>{half}<![CDATA[y]]>{half}</a>"),
            format!("<a><b/>{big}</a>"),
            format!("<a b=\"{big}\"/>"),
            format!("<a xmlns:p=\"{big}\"/>"),
            format!("<a b=\"{half}\" c=\"{half}y\"/>"),
            format!("<a><!--{big}--></a>"),
            format!("<a><![CDATA[{big}]]></a>"),
            format!("<!DOCTYPE a [<!ENTITY e \"{big}\">]><a/>"),
        ] {
            assert!(is_limit(read(&document)), "{}", &document[..40]);
        }
        // A processing instruction stops at the buffer limit, but at the very
        // start of the file libxml2 finds it too long, a syntax error.
        for document in [
            format!("<a><?p {big}?></a>"),
            format!("<a/><?p {big}?>"),
            format!("<!DOCTYPE a [<?p {big}?>]><a/>"),
            format!(" <?p {big}?><a/>"),
            format!("<?xml version=\"1.0\"?><?p {big}?><a/>"),
        ] {
            assert!(is_limit(read(&document)), "{}", &document[..20]);
        }
        assert!(is_xml(read(&format!("<?p {big}?><a/>"))));
        assert!(read_with(&format!("<a b=\"{big}\">{big}</a>"), true).is_ok());
    }

    #[test]
    fn a_limit_message_ends_each_sentence_once() {
        let document = Document::new(String::new());
        let reader = Reader::new("f.xml", &document, false, Events::End);
        let Error::Limit(text) = reader.limit_line(3, AMPLIFICATION) else {
            panic!("not a limit error");
        };
        assert!(
            text.contains("xmlCtxtSetMaxAmplification. The file's"),
            "{text}"
        );
        assert!(!text.contains(".."), "{text}");
    }

    #[test]
    fn what_libxml2_refuses_is_a_syntax_error() {
        for document in [
            "",
            "  ",
            "x<a/>",
            "<a/>x",
            "<a/><b/>",
            "<a>",
            "<a></b>",
            "<1a/>",
            "< a/>",
            "<a\u{d7}b/>",
            "<a>\u{1}</a>",
            "<a>\u{ffff}</a>",
            "<a>]]></a>",
            "<a><!-- a -- b --></a>",
            "<a><!-- x ---></a>",
            "<a><?xml x?></a>",
            "<a><?XmL x?></a>",
            "<a>&#0;</a>",
            "<a>&#xD800;</a>",
            "<a>&#X41;</a>",
            "<a>a & b</a>",
            "<a>&;</a>",
            "<?xml version=\"2.0\"?><a/>",
            "<?xml version=\"1.0\" standalone=\"maybe\"?><a/>",
            "<?xml encoding=\"UTF-8\"?><a/>",
            "<?xml encoding=\"UTF-8\" version=\"1.0\"?><a/>",
            "<a x=\"1\"y=\"2\"/>",
            "<a x=1/>",
            "<a x/>",
            "<a x=\"1\" x=\"2\"/>",
            "<a x=\"<\"/>",
            "<a/><!DOCTYPE a>",
            "<!DOCTYPE a><!DOCTYPE a><a/>",
            "<!doctype a><a/>",
            "<!DOCTYPEa><a/>",
            "<a:b:c xmlns:a=\"u\"/>",
            "<a><p:b/></a>",
            "<a p:x=\"1\"/>",
            "<a xmlns:p=\"\"/>",
            "<a xmlns:xml=\"urn:x\"/>",
            "<a xmlns:p=\"u\" xmlns:q=\"u\" p:x=\"1\" q:x=\"2\"/>",
            "<a xmlns=\"u\" xmlns=\"v\"/>",
            "<xmlns:a/>",
            "<a xmlns=\"http://www.w3.org/XML/1998/namespace\"/>",
            "<a xmlns:p=\"http://www.w3.org/2000/xmlns/\"/>",
            "<a xmlns:xmlns=\"u\"/>",
            "<a b:=\"1\"/>",
            "<:a/>",
            "<a/></a>",
            "<![CDATA[x]]><a/>",
            "&#65;<a/>",
            "<a><? x?></a>",
            "<a><?pi\"x\"?></a>",
            "<!DOCTYPE a [<!ENTITY e \"x & y\">]><a/>",
            "<!DOCTYPE a [<!ENTITY % p \"x\"><!ENTITY e \"%p;\">]><a/>",
            "<!DOCTYPE a [<!ENTITY e\"x\">]><a/>",
            "<!DOCTYPE a [<!ENTITY e \"&#0;\">]><a/>",
            "<!DOCTYPE a [<!ENTITY % p \"junk\"> %p;]><a/>",
            "<!DOCTYPE a PUBLIC \"p\"><a/>",
            "<!DOCTYPE a PUBLIC \"p{\" \"s\"><a/>",
            "<!DOCTYPE a [<!ENTITY o \"x&zz;y\">]><a>&o;</a>",
            "<!DOCTYPE a [<!ENTITY o \"x&zz;y\">]><a b=\"&o;\"/>",
            "<!DOCTYPE a [<!ELEMENT>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a(b)>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a b>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a EMPTYX>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a ()>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a (b,)>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a (b ?)>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a (b|c,d)>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a (b) *>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a (#PCDATA|b)>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a (#PCDATA,b)*>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a (#PCDATA)+>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a (b|#PCDATA)*>]><a/>",
            "<!DOCTYPE a [<!NOTATION x>]><a/>",
            "<!DOCTYPE a [<!NOTATION x >]><a/>",
            "<!DOCTYPE a [<!NOTATION a:b SYSTEM \"x\">]><a/>",
            "<!DOCTYPE a [<!NOTATION n SYSTEM \"x\" junk>]><a/>",
            "<!DOCTYPE a [<!ATTLIST>]><a/>",
            "<!DOCTYPE a [<!ATTLISTa>]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x>]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x CDATA>]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x CDATAX \"y\">]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x #IMPLIED>]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x CDATA #implied>]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x CDATA #FIXED\"y\">]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x CDATA \"y\"z CDATA #IMPLIED>]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x (b c) #IMPLIED>]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x (b|) #IMPLIED>]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x NOTATION(n) #IMPLIED>]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x NOTATION (1n) #IMPLIED>]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x CDATA \"<\">]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x CDATA \"&u;\">]><a/>",
            "<!DOCTYPE a [<!ENTITY e SYSTEM \"f\"><!ATTLIST a x CDATA \"&e;\">]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x CDATA \"&e;\"><!ENTITY e \"y\">]><a/>",
            "<!DOCTYPE a [<!ATTLIST b q:x CDATA \"1\">]><a><b/></a>",
            "<!DOCTYPE a [<!ATTLIST b q:x CDATA \"1\">]><a xmlns:q=\"u\"><b xmlns:p=\"u\" p:x=\"2\"/></a>",
            "<!DOCTYPE a [<!ATTLIST b xmlns:p CDATA \"\">]><a xmlns:p=\"u\"><b><p:c/></b></a>",
        ] {
            assert!(is_xml(read(document)), "{document:?}: {:?}", read(document));
        }
    }

    #[test]
    fn what_libxml2_reads_is_read() {
        for document in [
            "<\u{e9}t\u{e9}/>",
            "<a></a  >",
            "<a>\u{85}</a>",
            "<a xmlns:xml=\"http://www.w3.org/XML/1998/namespace\"/>",
            "<a xmlns=\"foo\"/>",
            "<xml:a/>",
            "<?xml version=\"1.1\"?><a/>",
            "<?xml version='1.0' encoding='utf-8'?><a/>",
            "<a><?pi?></a>",
            "<!DOCTYPE a [<?pi x?><!-- c --><!ATTLIST a>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a EMPTY><!ELEMENT b ANY><!ELEMENT c ( #PCDATA )>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a (#PCDATA)*><!ELEMENT b (#PCDATA | c | d )*>]><a/>",
            "<!DOCTYPE a [<!ELEMENT a (b?,(c|d)*,e+)><!ELEMENT b ( (c) )?><!ELEMENT c (b:c\n|\td)>]><a/>",
            "<!DOCTYPE a [<!NOTATION n SYSTEM \"x\"><!NOTATION m PUBLIC \"p\"><!NOTATION o PUBLIC \"p\" \"s\" >]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x CDATA \"y>]\" y ID #IMPLIED z (b|-c|1) 'b'>]><a/>",
            "<!DOCTYPE a [<!ATTLIST a\nx IDREFS #REQUIRED y NMTOKENS #FIXED \"z\" w NOTATION ( n | m ) #IMPLIED\n>]><a/>",
            "<!DOCTYPE a [<!ATTLIST a x CDATA \"%p;\"><!ATTLIST a x ENTITY #IMPLIED>]><a/>",
            "<!DOCTYPE a [<!ATTLIST b xmlns:q CDATA \"u\" q:x CDATA \"1\">]><a><b/></a>",
            "<!DOCTYPE a [<!ENTITY % p \"  \"> %p;]><a/>",
            "<!DOCTYPE a [<!ENTITY o \"x&zz;y\">]><a/>",
            "<!DOCTYPE a [<!ENTITY e \"one\"><!ENTITY e \"<two/>\">]><a b=\"&e;\"/>",
            "<!DOCTYPE a [<!ENTITY lt \"&#60;\"><!ENTITY amp \"x\">]><a>&lt;&amp;</a>",
            "<!DOCTYPE a SYSTEM \"x\" [<!ENTITY e \"x&u;y\">]><a b=\"&e;\"/>",
            "<a/><!--c--><?p?>\n",
        ] {
            assert!(read(document).is_ok(), "{document:?}: {:?}", read(document));
        }
    }

    #[test]
    fn libxml2_s_buffer_holds_at_most_10_mb_of_any_markup() {
        let big = " ".repeat(MAX_TEXT);
        for document in [
            format!("<a>x</a{big}>"),
            format!("<?xml version=\"1.0\"{big}?><a/>"),
            format!("<!DOCTYPE a [{big}]><a/>"),
            format!("<!DOCTYPE a{big}[]><a/>"),
            format!("<!DOCTYPE a SYSTEM \"x\"{big}><a/>"),
            // The whole internal subset is parsed at once.
            format!(
                "<!DOCTYPE a [<!ENTITY b \"{half}\"><!ENTITY c \"{half}\">]><a/>",
                half = "x".repeat(MAX_TEXT / 2)
            ),
        ] {
            assert!(is_limit(read(&document)), "{}", &document[..30]);
        }
        assert!(read_with(&format!("<a>x</a{big}>"), true).is_ok());
    }

    #[test]
    fn the_buffer_counts_what_it_kept_before_a_piece_and_read_after_it() {
        // The values are lxml's own. Past the first reads, libxml2 keeps 80
        // bytes before the piece the parser waits at, and adds the bytes of
        // the read it parses after the piece.
        let filler = "<b>f</b>\n".repeat(5_000);
        let end_tag = |size: usize| format!("<a>{filler}<c>x</c{}></a>", " ".repeat(size - 4));
        assert!(read(&end_tag(MAX_TEXT - 84)).is_ok());
        assert!(is_limit(read(&end_tag(MAX_TEXT - 83))));
        // At the start of the file, the buffer starts at the piece.
        let declaration = |size: usize| format!("<?xml version=\"1.0\"{}?><a/>", " ".repeat(size));
        assert!(read(&declaration(MAX_TEXT - 25)).is_ok());
        assert!(is_limit(read(&declaration(MAX_TEXT - 24))));
        let more = |size: usize| {
            format!(
                "<a>{filler}<c>x</c{}>{}</a>",
                " ".repeat(size),
                "<d/>".repeat(8_000)
            )
        };
        assert!(read(&more(MAX_TEXT - 18_003)).is_ok());
        assert!(is_limit(read(&more(MAX_TEXT - 18_002))));
    }

    #[test]
    fn a_nested_entity_bomb_is_refused_wherever_it_is() {
        let dtd = format!(
            "<!DOCTYPE a [<!ENTITY n \"{}\"><!ENTITY e \"{}\">]>",
            "x".repeat(150_000),
            "&n;".repeat(10)
        );
        let late = "y".repeat(2_000_000);
        for body in ["&e;".to_string(), format!("{late}&e;")] {
            let result = read(&format!("{dtd}<a>{body}</a>"));
            let Err(Error::Limit(message)) = result else {
                panic!("{result:?}")
            };
            assert!(message.contains("expand far beyond"), "{message}");
        }
        // An attribute value outside the DTD expands it unchecked, and so
        // does a later reference in content.
        assert!(read(&format!("{dtd}<a><b>{late}</b><c d=\"&e;\">&e;</c></a>")).is_ok());
        // An external entity costs what a reference does.
        let external = "<!DOCTYPE a [<!ENTITY x SYSTEM \"x\">]>";
        assert!(read(&format!("{external}<a>{}</a>", "&x;".repeat(40_000))).is_ok());
        assert!(is_limit(read(&format!(
            "{external}<a>{}</a>",
            "&x;".repeat(60_000)
        ))));
    }

    #[test]
    fn what_libxml2_s_namespaces_refuse_is_a_syntax_error() {
        for document in [
            "<a><?p:q x?></a>",
            "<!DOCTYPE a [<?p:q x?>]><a/>",
            "<!DOCTYPE a [<!ENTITY p:q \"x\">]><a/>",
            "<!DOCTYPE a [<!ENTITY % p:q \"x\">]><a/>",
        ] {
            assert!(is_xml(read(document)), "{document:?}");
        }
        for uri in [
            "a b",
            "%zz",
            "a%4",
            "\u{e9}",
            "http://[::1",
            "http://h:",
            "http://h:12a",
            "http://h:99999999999",
            "1:x",
            ":x",
            "a#b#c",
            "a{b}",
            "a|b",
            "a\\b",
            "a[b]",
            "?[x]",
            "//[x]y",
            "x_y:p",
        ] {
            for document in [
                format!("<a xmlns:p=\"{uri}\"/>"),
                format!("<a xmlns=\"{uri}\"/>"),
            ] {
                assert!(is_xml(read(&document)), "{document:?}");
            }
        }
        for uri in [
            "%41",
            "http://[::1]/",
            "http://u@h:80/p?q=1&amp;r#f",
            "urn:x",
            "x:",
            "?a",
            "#[x]",
            "//host",
            "./a",
            "../a",
            "x:///",
            "/",
            "a:b:c",
            "a/b:c",
            "mailto:a@b",
            "x+y-z.w:p",
            "ddi:instance:3_3",
        ] {
            let document = format!("<a xmlns=\"{uri}\" xmlns:p=\"{uri}\"/>");
            assert!(read(&document).is_ok(), "{document:?}");
        }
    }

    #[test]
    fn an_entity_s_text_must_be_well_formed_where_it_is_read() {
        for (text, reference) in [
            ("&#38;#0;", "<a>&e;</a>"),
            ("&#38;x", "<a>&e;</a>"),
            ("&#38;x y;", "<a>&e;</a>"),
            ("&#38;;", "<a>&e;</a>"),
            ("x]]>y", "<a>&e;</a>"),
            ("x]]&#62;y", "<a>&e;</a>"),
            ("&#38;#0;", "<a b=\"&e;\"/>"),
            ("&#38;x", "<a b=\"&e;\"/>"),
        ] {
            for subset in ["", " SYSTEM \"x.dtd\""] {
                let document = format!("<!DOCTYPE a{subset} [<!ENTITY e \"{text}\">]>{reference}");
                assert!(is_xml(read(&document)), "{document:?}");
            }
        }
        // An attribute value may hold `]]>`, and a text that is never read is not checked.
        assert!(read("<!DOCTYPE a [<!ENTITY e \"x]]>y\">]><a b=\"&e;\"/>").is_ok());
        assert!(read("<!DOCTYPE a [<!ENTITY e \"&#38;#0;\">]><a/>").is_ok());
        assert!(
            read("<!DOCTYPE a [<!ENTITY e \"&#38;#65;&#38;amp;\">]><a b=\"&e;\">&e;</a>").is_ok()
        );
    }

    #[test]
    fn a_content_model_nests_at_most_256_groups_or_2048_with_huge_tree() {
        let nested = |depth: usize| {
            format!(
                "<!DOCTYPE a [<!ELEMENT a {}b{}>]><a/>",
                "(".repeat(depth),
                ")".repeat(depth)
            )
        };
        assert!(read(&nested(256)).is_ok());
        assert!(is_limit(read(&nested(257))));
        assert!(read_with(&nested(2048), true).is_ok());
        assert!(is_limit(read_with(&nested(2049), true)));
    }

    #[test]
    fn the_dtd_gives_defaulted_namespaces_and_languages() {
        let langs = |document: &str| -> Vec<Option<String>> {
            read(document)
                .expect("read")
                .into_iter()
                .filter_map(|event| match event {
                    Event::Start(start) => Some(start.lang.as_deref().map(str::to_string)),
                    _ => None,
                })
                .collect()
        };
        let lang = |value: &str| Some(value.to_string());
        assert_eq!(
            langs(
                "<!DOCTYPE a [<!ATTLIST b xml:lang CDATA \"fr\">]><a><b/><b xml:lang=\"en\"/></a>"
            ),
            [None, lang("fr"), lang("en")]
        );
        // The first declaration holds, a fixed value is a default, and a
        // declaration without one gives none.
        assert_eq!(
            langs(
                "<!DOCTYPE a [<!ATTLIST a xml:lang CDATA #FIXED \"fr\" xml:lang CDATA \"de\">\
                 <!ATTLIST b xml:lang CDATA #IMPLIED><!ATTLIST b xml:lang CDATA \"it\">]><a><b/></a>"
            ),
            [lang("fr"), None]
        );
        // The element's name as written, prefix and all, chooses its defaults.
        assert_eq!(
            langs(
                "<!DOCTYPE a [<!ATTLIST p:b xml:lang CDATA \"fr\">]>\
                 <a xmlns:p=\"u\" xmlns:q=\"u\"><p:b/><q:b/><b/></a>"
            ),
            [None, lang("fr"), None, None]
        );
        // libxml2 keeps entity references, and an ampersand as a reference.
        assert_eq!(
            langs(
                "<!DOCTYPE a SYSTEM \"x\" [<!ENTITY e \"fr\">\
                 <!ATTLIST a xml:lang CDATA \"&e;&#102;\t&amp;&#38;&lt;&u;\">]><a/>"
            ),
            [lang("&e;f &#38;&#38;<")]
        );
        // A defaulted namespace declaration binds its prefix, below the
        // element's own, and an empty one leaves an element's prefix unbound.
        assert!(
            read("<!DOCTYPE a [<!ATTLIST b xmlns:p CDATA \"u\">]><a><b><p:c/></b></a>").is_ok()
        );
        assert!(read("<!DOCTYPE a [<!ATTLIST p:b xmlns:p CDATA \"u\">]><a><p:b/></a>").is_ok());
        assert!(is_xml(read(
            "<!DOCTYPE a [<!ATTLIST b xmlns:p CDATA \"u\">]><a><p:b/></a>"
        )));
        assert!(
            read(
                "<!DOCTYPE a [<!ATTLIST b xmlns:p CDATA \"\">]><a xmlns:p=\"u\"><b p:x=\"1\"/></a>"
            )
            .is_ok()
        );
    }

    #[test]
    fn a_document_is_decoded_as_libxml2_decodes_it() {
        let decode = |bytes: &[u8]| decode("f.xml", bytes.to_vec()).map(|found| found.text);
        assert_eq!(decode(b"\xEF\xBB\xBF<a/>").expect("utf-8"), "<a/>");
        let utf16: Vec<u8> = "\u{feff}<a>\u{e9}</a>"
            .encode_utf16()
            .flat_map(u16::to_le_bytes)
            .collect();
        assert_eq!(decode(&utf16).expect("utf-16"), "<a>\u{e9}</a>");
        let utf16: Vec<u8> = "<?xml version=\"1.0\"?><a/>"
            .encode_utf16()
            .flat_map(u16::to_be_bytes)
            .collect();
        assert_eq!(
            decode(&utf16).expect("utf-16"),
            "<?xml version=\"1.0\"?><a/>"
        );
        let latin1 = b"<?xml version=\"1.0\" encoding=\"ISO-8859-1\"?><a>\x80\xe9</a>";
        assert!(
            decode(latin1)
                .expect("latin-1")
                .ends_with("<a>\u{80}\u{e9}</a>")
        );
        let cp1252 = b"<?xml version=\"1.0\" encoding=\"windows-1252\"?><a>\x80</a>";
        assert!(decode(cp1252).expect("cp1252").ends_with("<a>\u{20ac}</a>"));
        let latin5 = b"<?xml version=\"1.0\" encoding=\"ISO-8859-9\"?><a>\x80\xd0</a>";
        assert!(
            decode(latin5)
                .expect("latin-5")
                .ends_with("<a>\u{80}\u{11e}</a>")
        );
        let thai = b"<?xml version=\"1.0\" encoding=\"iso8859-11\"?><a>\x85\xa1</a>";
        assert!(
            decode(thai)
                .expect("8859-11")
                .ends_with("<a>\u{85}\u{e01}</a>")
        );
        // A byte the encoding leaves undefined is refused.
        for (label, byte) in [
            ("windows-1252", 0x81),
            ("CP874", 0x81),
            ("ISO-8859-11", 0xdb),
        ] {
            let document = [
                format!("<?xml version=\"1.0\" encoding=\"{label}\"?><a>").as_bytes(),
                &[byte],
                b"</a>",
            ]
            .concat();
            assert!(decode(&document).is_err(), "{label}");
        }
        for label in [
            "LATIN-1",
            "windows-1255",
            "windows-1258",
            "Shift_JIS",
            "UTF-7",
            "TIS-620",
        ] {
            let document = format!("<?xml version=\"1.0\" encoding=\"{label}\"?><a/>");
            let Err(Error::Xml { message, .. }) = decode(document.as_bytes()) else {
                panic!("{label}: not refused")
            };
            assert_eq!(message, format!("Unsupported encoding: {label}"));
        }
        assert!(decode(b"<?xml version=\"1.0\" encoding=\"US-ASCII\"?><a>\xe9</a>").is_err());
        assert!(decode(b"<?xml version=\"1.0\" encoding=\"foo-bar\"?><a/>").is_err());
        assert!(decode(b"<?xml version=\"1.0\" encoding=\"UTF-16\"?><a/>").is_err());
        assert!(decode(b"<a>\xff</a>").is_err());
        let bom = b"\xEF\xBB\xBF<?xml version=\"1.0\" encoding=\"ISO-8859-1\"?><a>\xc3\xa9</a>";
        assert!(decode(bom).expect("bom").ends_with("<a>\u{e9}</a>"));
    }

    /// Read a document as a frontend asking for `events` reads it, searching
    /// after the root's start tag if `at_root`; return the ends it got before
    /// the error, and the error.
    fn ends_before_the_error(document: &str, events: Events, at_root: bool) -> (usize, Error) {
        let document = Document::new(document.to_string());
        let mut reader = Reader::new("f.xml", &document, false, events);
        let mut ends = 0;
        loop {
            match reader.next() {
                Ok(Some(Event::Start(_))) if at_root && ends == 0 => {
                    if let Err(error) = reader.search() {
                        return (ends, error);
                    }
                }
                Ok(Some(Event::End)) => ends += 1,
                Ok(Some(_)) => {}
                Ok(None) => panic!("no error"),
                Err(error) => return (ends, error),
            }
        }
    }

    fn deep() -> String {
        format!("{}{}", "<a>".repeat(300), "</a>".repeat(300))
    }

    #[test]
    fn a_limit_in_the_read_of_a_1000th_event_stops_the_reading_there() {
        let document = format!("<r>{}{}</r>", "<x/>".repeat(1_100), deep());
        let (ends, error) = ends_before_the_error(&document, Events::End, false);
        assert_eq!(ends, 999);
        assert!(matches!(error, Error::Limit(message) if message.contains("Excessive depth")));
        // Starts count too: the 1,000th event is the root's and 499 elements' after it.
        let (ends, _) = ends_before_the_error(&document, Events::StartEnd, false);
        assert_eq!(ends, 499);
        // A limit in a later read is met where it is.
        let document = format!(
            "<r>{}{}{}</r>",
            "<x/>".repeat(1_100),
            " ".repeat(40_000),
            deep()
        );
        let (ends, error) = ends_before_the_error(&document, Events::End, false);
        assert_eq!(ends, 1_100);
        assert!(matches!(error, Error::Limit(_)));
    }

    #[test]
    fn a_search_finds_a_limit_libxml2_parsed_in_the_same_read() {
        // The 256th <a> is 257 deep: in the root's read if it ends at 32,768,
        // and then the search stops the reading before the end of <y/>.
        let at = |spaces: usize| format!("<r><y/>{}{}</r>", " ".repeat(spaces), deep());
        let (ends, error) = ends_before_the_error(&at(31_993), Events::End, true);
        assert_eq!(ends, 0);
        assert!(matches!(error, Error::Limit(_)));
        let (ends, error) = ends_before_the_error(&at(31_994), Events::End, true);
        assert_eq!(ends, 1);
        assert!(matches!(error, Error::Limit(_)));
        // What the search parses ahead comes in order, the error last.
        let document = format!("<r>{}<y>t</y><!--c-->{}</r>", " ".repeat(31_998), deep());
        let document = Document::new(document);
        let mut reader = Reader::new("f.xml", &document, false, Events::End);
        assert!(matches!(reader.next(), Ok(Some(Event::Start(_)))));
        assert!(reader.search().is_ok());
        assert_eq!(reader.next().ok(), Some(Some(text(&" ".repeat(31_998), 1))));
        assert!(matches!(reader.next(), Ok(Some(Event::Start(_)))));
        assert_eq!(reader.next().ok(), Some(Some(text("t", 1))));
        assert_eq!(reader.next().ok(), Some(Some(Event::End)));
        assert_eq!(reader.next().ok(), Some(Some(Event::Node(Some(1)))));
        let mut found = reader.next();
        while let Ok(Some(_)) = found {
            found = reader.next();
        }
        assert!(matches!(found, Err(Error::Limit(_))));
    }

    #[test]
    fn a_search_past_the_end_of_the_document_finds_nothing() {
        let document = Document::new("<r><x/></r>".to_string());
        let mut reader = Reader::new("f.xml", &document, false, Events::End);
        assert!(matches!(reader.next(), Ok(Some(Event::Start(_)))));
        assert!(reader.search().is_ok());
        assert!(reader.search().is_ok());
        let mut events = 1;
        while reader.next().expect("read").is_some() {
            events += 1;
        }
        assert_eq!(events, 4);
    }

    /// Read every event a frontend asking for `events` gets, with the read
    /// that holds each, and the error it stops at, if any.
    fn events_and_reads(
        document: &Document,
        events: Events,
    ) -> (Vec<(Event, usize)>, Option<Error>) {
        let mut reader = Reader::new("f.xml", document, false, events);
        let mut found = Vec::new();
        loop {
            match reader.next() {
                Ok(Some(event)) => found.push((event, reader.last_read())),
                Ok(None) => return (found, None),
                Err(error) => return (found, Some(error)),
            }
        }
    }

    fn message(error: Option<Error>) -> String {
        match error {
            Some(Error::Limit(message)) => message,
            other => panic!("not a limit: {other:?}"),
        }
    }

    #[test]
    fn a_read_ends_before_a_last_byte_0x0d_and_a_character_it_cuts() {
        // A carriage return that ends a read waits for the next one.
        let text = format!("{}\r\n{}", "a".repeat(READ_SIZE - 1), "b".repeat(READ_SIZE));
        assert_eq!(read_ends(text.as_bytes()), [READ_SIZE - 1, 2 * READ_SIZE]);
        // A UTF-8 file's reads end at their very bytes, inside a character too.
        let text = format!("<a>{}\u{e9}</a>", "x".repeat(READ_SIZE - 4));
        let document = decode("f.xml", text.into_bytes()).expect("decode");
        assert_eq!(document.reads[0], READ_SIZE);
        // In UTF-16, a read ends before the character it cuts or whose last
        // byte is 0x0D, which libxml2 holds back.
        let encode = |text: &str, little: bool| -> Vec<u8> {
            let bom: &[u8] = if little { b"\xFF\xFE" } else { b"\xFE\xFF" };
            let units = text.encode_utf16().flat_map(|unit| {
                if little {
                    unit.to_le_bytes()
                } else {
                    unit.to_be_bytes()
                }
            });
            bom.iter().copied().chain(units).collect()
        };
        let chars = (READ_SIZE - 2) / 2;
        for (last, little, held) in [
            ('\r', false, true),
            ('\r', true, false),
            ('\u{10d}', false, true),
            ('\u{d15}', true, true),
            ('\u{d15}', false, false),
            ('\u{1f600}', true, true),
        ] {
            // The last character starts in the read's last two bytes.
            let fill = chars - 1;
            let text = format!(
                "<a>{}{last}</a>{}",
                "x".repeat(fill - 3),
                " ".repeat(READ_SIZE)
            );
            let document = decode("f.xml", encode(&text, little)).expect("decode");
            let whole = text.find("</a>").expect("end tag");
            let expected = if held || last == '\u{1f600}' {
                whole - last.len_utf8()
            } else {
                whole
            };
            assert_eq!(document.reads[0], expected, "{last:?} little={little}");
        }
    }

    #[test]
    fn text_is_handed_over_in_parts_as_libxml2_reads_it() {
        // 40,000 bytes of text: libxml2 hands over the first read's part, with
        // the line it ends on, and the rest in the read that ends the text.
        let text = format!("<a>{}\n{}</a>", "x".repeat(32_000), "y".repeat(8_000));
        let document = Document::new(text);
        let (events, error) = events_and_reads(&document, Events::End);
        assert!(error.is_none());
        let parts: Vec<(usize, u64, usize)> = events
            .iter()
            .filter_map(|(event, read)| match event {
                Event::Text(text, line) => Some((text.len(), *line, *read)),
                _ => None,
            })
            .collect();
        assert_eq!(
            parts,
            [(READ_SIZE - 3, 2, 0), (40_001 - READ_SIZE + 3, 2, 1)]
        );
        // A UTF-16LE carriage return that ends a read is read alone: lxml gives
        // two line ends.
        let head = "<a>";
        let fill = (READ_SIZE - 2) / 2 - 1 - head.len();
        let text = format!("{head}{}\r\nb</a>", "x".repeat(fill));
        let bytes: Vec<u8> = b"\xFF\xFE"
            .iter()
            .copied()
            .chain(text.encode_utf16().flat_map(u16::to_le_bytes))
            .collect();
        let document = decode("f.xml", bytes).expect("decode");
        let (events, _) = events_and_reads(&document, Events::End);
        let joined: String = events
            .iter()
            .filter_map(|(event, _)| match event {
                Event::Text(text, _) => Some(text.as_str()),
                _ => None,
            })
            .collect();
        assert!(
            joined.ends_with("x\n\nb"),
            "{:?}",
            &joined[joined.len() - 5..]
        );
        // Under 300 bytes, libxml2 waits for the end of the text.
        let text = format!("{}<a>{}</a>", " ".repeat(READ_SIZE - 300), "z".repeat(400));
        let (events, _) = events_and_reads(&Document::new(text), Events::End);
        assert_eq!(
            events
                .iter()
                .filter(|(event, _)| matches!(event, Event::Text(..)))
                .count(),
            1
        );
    }

    #[test]
    fn a_part_stops_before_a_bracket_that_ends_a_read() {
        // libxml2 waits for what follows a `]`, which may start a `]]>`.
        let text = format!("<a>{}]{}</a>", "x".repeat(READ_SIZE - 4), "y".repeat(400));
        let (events, error) = events_and_reads(&Document::new(text), Events::End);
        assert!(error.is_none());
        let parts: Vec<(&str, usize)> = events
            .iter()
            .filter_map(|(event, read)| match event {
                Event::Text(text, _) => Some((&text[text.len() - 1..], *read)),
                _ => None,
            })
            .collect();
        assert_eq!(parts, [("x", 0), ("y", 1)]);
    }

    #[test]
    fn libxml2_hands_text_over_on_its_fast_path_then_300_bytes_at_a_time() {
        // ASCII goes up to each \r\n, the \r dropped.
        assert_eq!(handed_past("abc\r\ndef", 2), 3);
        assert_eq!(handed_past("abc\r\ndef", 3), 8);
        // From a character the fast path cannot read, 300 bytes at a time.
        let text = format!("ab{}", "\u{e9}\n".repeat(400));
        assert_eq!(handed_past(&text, 1), 2);
        assert_eq!(handed_past(&text, 2), 2 + 300);
        assert_eq!(handed_past(&text, 302), 2 + 600);
        assert_eq!(handed_past(&text, 2 + 1_200), text.len());
    }

    #[test]
    fn the_buffer_limit_comes_after_the_events_of_its_read() {
        let document = Document::new(format!(
            "<r><a>x</a{}><b/><c/></r>",
            " ".repeat(MAX_TEXT + 10_000)
        ));
        let (events, error) = events_and_reads(&document, Events::End);
        let ends = events
            .iter()
            .filter(|(event, _)| *event == Event::End)
            .count();
        assert_eq!(ends, 4);
        let message = message(error);
        assert!(
            message.contains(
                "line 1: Resource limit exceeded: Buffer size limit exceeded, try XML_PARSE_HUGE."
            ),
            "{message}"
        );
        // A search in that read finds it.
        let document = Document::new(format!("<r><a>x</a{}><b/></r>", " ".repeat(MAX_TEXT + 10)));
        let mut reader = Reader::new("f.xml", &document, false, Events::End);
        while reader
            .next()
            .expect("read")
            .is_some_and(|event| event != Event::End)
        {}
        assert!(matches!(reader.search(), Err(Error::Limit(_))));
    }

    #[test]
    fn a_limit_libxml2_logs_is_raised_at_a_search_at_the_end_or_for_a_later_limit() {
        let long = format!("<r><a {}=\"1\"/><b/></r>", "n".repeat(MAX_NAME + 1));
        let (events, error) = events_and_reads(&Document::new(long.clone()), Events::End);
        assert_eq!(events.len(), 6);
        assert!(message(error).contains("Name too long: NCName"));
        // A search finds it in the read that logged it, not before.
        let document = Document::new(long);
        let mut reader = Reader::new("f.xml", &document, false, Events::End);
        assert!(matches!(reader.next(), Ok(Some(Event::Start(_)))));
        assert!(reader.search().is_ok());
        while reader.next().expect("read") != Some(Event::End) {}
        assert!(matches!(reader.search(), Err(Error::Limit(_))));
        // The first limit logged stands for a later one that stops the parse.
        let document = Document::new(format!(
            "<r><a>&{};</a>{}</r>",
            "e".repeat(MAX_NAME + 1),
            "<x>".repeat(300)
        ));
        let (_, error) = events_and_reads(&document, Events::End);
        assert!(message(error).contains("Name too long: Name"));
    }

    #[test]
    fn an_attribute_over_the_limit_comes_with_its_element_s_first_event() {
        let big = "x".repeat(MAX_TEXT + 1);
        let document = Document::new(format!("<r>\n<a b=\"{big}\"><c/></a></r>"));
        for events in [Events::End, Events::StartEnd] {
            let mut reader = Reader::new("f.xml", &document, false, events);
            let mut handed = None;
            while let Some(event) = reader.next().expect("read") {
                if let Some(oversized) = reader.take_oversized() {
                    handed = Some((event, oversized));
                    break;
                }
            }
            let (event, oversized) = handed.expect("handed over");
            if events == Events::End {
                assert_eq!(event, Event::End);
            } else {
                assert!(matches!(event, Event::Start(Start { ref name, .. }) if name == "a"));
            }
            assert_eq!((oversized.name.as_str(), oversized.line), ("b", 2));
            let Error::Limit(message) = oversized.error("f.xml", 7) else {
                panic!("not a limit")
            };
            assert!(message.starts_with(
                "f.xml: the element at line 7 has an attribute b of 10,000,001 bytes, past \
                 libxml2's limit of 10,000,000."
            ));
        }
        // Not taken, it is raised as the reader goes on, with the start tag's line.
        let mut reader = Reader::new("f.xml", &document, false, Events::StartEnd);
        while let Ok(Some(event)) = reader.next() {
            if matches!(event, Event::Start(Start { ref name, .. }) if name == "a") {
                break;
            }
        }
        let Err(Error::Limit(message)) = reader.next() else {
            panic!("not raised")
        };
        assert!(
            message.contains("the element at line 2 has an attribute b"),
            "{message}"
        );
    }
}
