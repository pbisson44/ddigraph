//! The XSD built-in datatypes, as libxml2 checks a value's lexical form.
//!
//! libxml2 collapses the white space of a value of any type but `string`
//! and `normalizedString` before it reads it, with one quirk this module
//! keeps: an attribute or element whose type is a date, time or duration
//! type itself, not one derived from it, is read as it is written, and only
//! `time`, `gMonth`, `gMonthDay`, `gDay` and `duration` may then start with
//! white space ([`check`] with `raw`). A value of a type derived from one,
//! of a union or of a list is collapsed first.
//!
//! Numbers have no size limit, but a duration's parts must fit in 64 bits,
//! as in libxml2.

use std::borrow::Cow;
use std::cmp::Ordering;

use crate::appendix_b::{is_letter, is_name_char};
use crate::tables::{Builtin, WhiteSpace};
use crate::xml::is_uri;

/// What a check of a value found.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Check {
    /// The value is of the type.
    Valid,
    /// It is not.
    Invalid,
    /// The validator does not know: a type or a facet it does not check.
    Unknown,
}

impl Check {
    /// Return `Valid` when `valid`, else `Invalid`.
    pub fn of(valid: bool) -> Check {
        if valid { Check::Valid } else { Check::Invalid }
    }
}

/// What kind of value a type's values are, which says how its facets read them.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Family {
    /// Text: a length counts characters, values compare as text.
    Text,
    /// A decimal number, `integer` and its kin included.
    Decimal,
    /// A floating-point number.
    Float,
    /// `true`, `false`, `1` or `0`.
    Boolean,
    /// Octets in hexadecimal: a length counts octets.
    Hex,
    /// A date, a time or a duration.
    Date,
    /// A list (`NMTOKENS`, `IDREFS`): a length counts items.
    List,
}

/// Return the family of a built-in type.
pub fn family(builtin: Builtin) -> Family {
    use Builtin::*;
    match builtin {
        Decimal | Integer | NonNegativeInteger | PositiveInteger | NonPositiveInteger
        | NegativeInteger | Long | Int | Short | Byte | UnsignedLong | UnsignedInt
        | UnsignedShort | UnsignedByte => Family::Decimal,
        Float | Double => Family::Float,
        Boolean => Family::Boolean,
        HexBinary | Base64Binary => Family::Hex,
        Duration | DateTime | Date | Time | GYear | GYearMonth | GMonth | GMonthDay | GDay => {
            Family::Date
        }
        NmTokens | IdRefs => Family::List,
        AnySimple | String | NormalizedString | Token | Language | Name | NcName | NmToken | Id
        | IdRef | AnyUri => Family::Text,
    }
}

/// Return the white space a built-in type keeps.
pub fn white_space(builtin: Builtin) -> WhiteSpace {
    match builtin {
        Builtin::String | Builtin::AnySimple => WhiteSpace::Preserve,
        Builtin::NormalizedString => WhiteSpace::Replace,
        _ => WhiteSpace::Collapse,
    }
}

/// Return whether `c` is XML white space.
pub fn is_space(c: char) -> bool {
    matches!(c, ' ' | '\t' | '\n' | '\r')
}

/// Return `value` with its white space as `white_space` keeps it.
pub fn normalize(value: &str, white_space: WhiteSpace) -> Cow<'_, str> {
    match white_space {
        WhiteSpace::Preserve => Cow::Borrowed(value),
        WhiteSpace::Replace if !value.contains(['\t', '\n', '\r']) => Cow::Borrowed(value),
        WhiteSpace::Replace => Cow::Owned(value.replace(['\t', '\n', '\r'], " ")),
        WhiteSpace::Collapse => {
            let parts: Vec<&str> = value
                .split(is_space)
                .filter(|part| !part.is_empty())
                .collect();
            if parts.len() == 1 && parts[0].len() == value.len() {
                Cow::Borrowed(value)
            } else {
                Cow::Owned(parts.join(" "))
            }
        }
    }
}

/// Check a value of a built-in type.
///
/// `raw` says the value is an attribute's or element's own, whose type is
/// this built-in type itself: a date, time or duration is then read as it
/// is written. Otherwise the value is collapsed first, as for any type that
/// collapses its white space.
pub fn check(builtin: Builtin, value: &str, raw: bool) -> Check {
    use Builtin::*;
    let value: Cow<'_, str> = if raw && family(builtin) == Family::Date {
        if matches!(builtin, Time | GMonth | GMonthDay | GDay | Duration) {
            Cow::Borrowed(value.trim_start_matches(is_space))
        } else {
            Cow::Borrowed(value)
        }
    } else {
        normalize(value, white_space(builtin))
    };
    let value = value.as_ref();
    match builtin {
        AnySimple | String | NormalizedString | Token => Check::Valid,
        Language => Check::of(is_language(value)),
        Name => Check::of(is_name(value)),
        NcName | Id | IdRef => Check::of(is_ncname(value)),
        NmToken => Check::of(is_nmtoken(value)),
        NmTokens => Check::of(
            value
                .split(' ')
                .filter(|item| !item.is_empty())
                .all(is_nmtoken),
        ),
        IdRefs => Check::of(
            value
                .split(' ')
                .filter(|item| !item.is_empty())
                .all(is_ncname),
        ),
        AnyUri => Check::of(is_any_uri(value)),
        Boolean => Check::of(matches!(value, "true" | "false" | "1" | "0")),
        Decimal => Check::of(parse_decimal(value).is_some()),
        Float | Double => Check::of(is_float(value)),
        HexBinary => {
            Check::of(value.len() % 2 == 0 && value.bytes().all(|b| b.is_ascii_hexdigit()))
        }
        Base64Binary => Check::Unknown,
        Duration => Check::of(is_duration(value)),
        DateTime | Date | Time | GYear | GYearMonth | GMonth | GMonthDay | GDay => {
            Check::of(is_date(builtin, value))
        }
        Integer | NonNegativeInteger | PositiveInteger | NonPositiveInteger | NegativeInteger
        | Long | Int | Short | Byte | UnsignedLong | UnsignedInt | UnsignedShort | UnsignedByte => {
            Check::of(is_integer(builtin, value))
        }
    }
}

/// Return whether `value` is a name token: name characters, colons too.
///
/// The names of the XSD types, unlike those of the document, have the
/// characters of XML 1.0's fourth edition ([`crate::appendix_b`]).
fn is_nmtoken(value: &str) -> bool {
    !value.is_empty() && value.chars().all(|c| c == ':' || is_name_char(c))
}

/// Return whether `value` is an `NCName`: a letter or `_`, then name
/// characters.
fn is_ncname(value: &str) -> bool {
    let mut chars = value.chars();
    chars.next().is_some_and(|c| c == '_' || is_letter(c)) && chars.all(is_name_char)
}

/// Return whether `value` is a `Name`: an `NCName`, colons allowed.
fn is_name(value: &str) -> bool {
    let mut chars = value.chars();
    chars
        .next()
        .is_some_and(|c| c == ':' || c == '_' || is_letter(c))
        && chars.all(|c| c == ':' || is_name_char(c))
}

/// Return whether `value` is a language tag, as libxml2 checks one:
/// `[a-zA-Z]{1,8}(-[a-zA-Z0-9]{1,8})*`.
fn is_language(value: &str) -> bool {
    let mut parts = value.split('-');
    let first = parts.next().unwrap_or("");
    let fits = |part: &str, digits: bool| {
        (1..=8).contains(&part.len())
            && part
                .bytes()
                .all(|b| b.is_ascii_alphabetic() || (digits && b.is_ascii_digit()))
    };
    fits(first, false) && parts.all(|part| fits(part, true))
}

/// Return whether `value` is a URI reference as libxml2 reads an `anyURI`:
/// it replaces each character no URI holds (a control character, a space,
/// any character past ASCII, and `<>"{}|\^`'`) with `_`, then parses it as
/// RFC 3986 does. An empty value is one.
fn is_any_uri(value: &str) -> bool {
    if value.is_empty() {
        return true;
    }
    let escaped: std::string::String = value
        .chars()
        .map(|c| {
            if (c as u32) < 32 || (c as u32) >= 127 || " <>\"{}|\\^`'".contains(c) {
                '_'
            } else {
                c
            }
        })
        .collect();
    is_uri(&escaped)
}

/// A decimal number: its sign, and its digits before and after its point,
/// with no leading zero before it and no trailing zero after it. Zero is
/// zero, whatever its sign.
#[derive(Debug, Eq)]
pub struct Decimal {
    /// Whether it is below zero.
    pub negative: bool,
    /// The digits before the point, without leading zeros.
    pub integer: std::string::String,
    /// The digits after it, without trailing zeros.
    pub fraction: std::string::String,
}

impl Decimal {
    fn is_zero(&self) -> bool {
        self.integer.is_empty() && self.fraction.is_empty()
    }
}

impl Ord for Decimal {
    fn cmp(&self, other: &Self) -> Ordering {
        let sign = |d: &Decimal| match (d.is_zero(), d.negative) {
            (true, _) => 0,
            (false, true) => -1,
            (false, false) => 1,
        };
        let (left, right) = (sign(self), sign(other));
        if left != right || left == 0 {
            return left.cmp(&right);
        }
        let magnitude = self
            .integer
            .len()
            .cmp(&other.integer.len())
            .then_with(|| self.integer.cmp(&other.integer))
            .then_with(|| self.fraction.cmp(&other.fraction));
        if left < 0 {
            magnitude.reverse()
        } else {
            magnitude
        }
    }
}

impl PartialEq for Decimal {
    fn eq(&self, other: &Self) -> bool {
        self.cmp(other) == Ordering::Equal
    }
}

impl PartialOrd for Decimal {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

/// Read a decimal number: a sign, digits and a point, at least one digit
/// (`(\+|-)?([0-9]+(\.[0-9]*)?|\.[0-9]+)`).
pub fn parse_decimal(value: &str) -> Option<Decimal> {
    let (negative, rest) = match value.as_bytes().first() {
        Some(b'-') => (true, &value[1..]),
        Some(b'+') => (false, &value[1..]),
        _ => (false, value),
    };
    let (integer, fraction) = rest.split_once('.').unwrap_or((rest, ""));
    let digits = |part: &str| part.bytes().all(|b| b.is_ascii_digit());
    if !digits(integer) || !digits(fraction) || (integer.is_empty() && fraction.is_empty()) {
        return None;
    }
    Some(Decimal {
        negative,
        integer: integer.trim_start_matches('0').to_string(),
        fraction: fraction.trim_end_matches('0').to_string(),
    })
}

/// Return whether `value` is an integer of the type, in its range.
fn is_integer(builtin: Builtin, value: &str) -> bool {
    use Builtin::*;
    let (negative, digits) = match value.as_bytes().first() {
        Some(b'-') => (true, &value[1..]),
        Some(b'+') => (false, &value[1..]),
        _ => (false, value),
    };
    if digits.is_empty() || !digits.bytes().all(|b| b.is_ascii_digit()) {
        return false;
    }
    let digits = digits.trim_start_matches('0');
    let zero = digits.is_empty();
    // The largest magnitude of each bounded type, below zero and above it.
    let (below, above): (Option<&str>, Option<&str>) = match builtin {
        Long => (Some("9223372036854775808"), Some("9223372036854775807")),
        Int => (Some("2147483648"), Some("2147483647")),
        Short => (Some("32768"), Some("32767")),
        Byte => (Some("128"), Some("127")),
        UnsignedLong => (Some("0"), Some("18446744073709551615")),
        UnsignedInt => (Some("0"), Some("4294967295")),
        UnsignedShort => (Some("0"), Some("65535")),
        UnsignedByte => (Some("0"), Some("255")),
        NonNegativeInteger => (Some("0"), None),
        PositiveInteger => (Some(""), None),
        NonPositiveInteger => (None, Some("0")),
        NegativeInteger => (None, Some("")),
        _ => (None, None),
    };
    let within = |limit: Option<&str>| {
        limit.is_none_or(|limit| {
            let limit = limit.trim_start_matches('0');
            digits
                .len()
                .cmp(&limit.len())
                .then_with(|| digits.cmp(limit))
                != Ordering::Greater
        })
    };
    match builtin {
        PositiveInteger => !negative && !zero,
        NegativeInteger => negative && !zero,
        _ if negative => within(below),
        _ => within(above),
    }
}

/// Return whether `value` is a float or a double, as libxml2 reads one: `NaN`,
/// `INF` or `-INF`, or digits with a point and an exponent whose digits may
/// be missing (`1e` is one).
fn is_float(value: &str) -> bool {
    if value == "NaN" || value == "INF" || value == "-INF" {
        return true;
    }
    let bytes = value.as_bytes();
    let mut at = 0;
    if matches!(bytes.first(), Some(b'-' | b'+')) {
        at = 1;
    }
    let digits = |at: &mut usize| {
        let start = *at;
        while bytes.get(*at).is_some_and(u8::is_ascii_digit) {
            *at += 1;
        }
        *at - start
    };
    let mut count = digits(&mut at);
    if bytes.get(at) == Some(&b'.') {
        at += 1;
        count += digits(&mut at);
    }
    if count == 0 {
        return false;
    }
    if matches!(bytes.get(at), Some(b'e' | b'E')) {
        at += 1;
        if matches!(bytes.get(at), Some(b'-' | b'+')) {
            at += 1;
        }
        digits(&mut at);
    }
    at == bytes.len()
}

/// Parse a float or a double as a number, for its facets. libxml2 holds a
/// float in single precision, so with `single` it is read as one.
pub fn parse_float(value: &str, single: bool) -> Option<f64> {
    match value {
        "NaN" => Some(f64::NAN),
        "INF" => Some(f64::INFINITY),
        "-INF" => Some(f64::NEG_INFINITY),
        _ => {
            // libxml2 reads `1e` and `1e+` as 1.
            let text = match value.find(['e', 'E']) {
                Some(at) if !value[at + 1..].bytes().any(|b| b.is_ascii_digit()) => &value[..at],
                _ => value,
            };
            if single {
                text.parse::<f32>().ok().map(f64::from)
            } else {
                text.parse().ok()
            }
        }
    }
}

/// Read `count` digits at the start of `text`, as a number.
fn number(text: &str, count: usize) -> Option<(u32, &str)> {
    let head = text.get(..count)?;
    if !head.bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    Some((head.parse().ok()?, &text[count..]))
}

/// Read a year: an optional `-`, then four digits or more, with no leading
/// zero past four, and not zero. Return whether it is a leap year, and the rest.
fn year(text: &str) -> Option<(bool, &str)> {
    let digits_at = usize::from(text.starts_with('-'));
    let digits = text[digits_at..]
        .bytes()
        .take_while(u8::is_ascii_digit)
        .count();
    let year = &text[digits_at..digits_at + digits];
    if digits < 4 || (digits > 4 && year.starts_with('0')) || digits > 18 {
        return None;
    }
    let value: i64 = year.parse().ok()?;
    if value == 0 {
        return None;
    }
    let value = if digits_at == 1 { -value } else { value };
    // libxml2 counts a negative year as the proleptic Gregorian year it names.
    let leap = (value % 4 == 0 && value % 100 != 0) || value % 400 == 0;
    Some((leap, &text[digits_at + digits..]))
}

/// Return the days a month has; February 29 needs a leap year, or none known.
fn days(month: u32, leap: Option<bool>) -> u32 {
    match month {
        2 if leap == Some(false) => 28,
        2 => 29,
        4 | 6 | 9 | 11 => 30,
        _ => 31,
    }
}

/// Read a month: two digits, 1 to 12.
fn month(text: &str) -> Option<(u32, &str)> {
    let (month, rest) = number(text, 2)?;
    (1..=12).contains(&month).then_some((month, rest))
}

/// Read a day of `month`: two digits, 1 to the days the month has.
fn day(text: &str, month: u32, leap: Option<bool>) -> Option<&str> {
    let (day, rest) = number(text, 2)?;
    (day >= 1 && day <= days(month, leap)).then_some(rest)
}

/// Read a time of day: `hh:mm:ss`, with a fraction of a second if a point
/// and digits follow. 24:00:00 is one.
fn time(text: &str) -> Option<&str> {
    let (hour, rest) = number(text, 2)?;
    let rest = rest.strip_prefix(':')?;
    let (minute, rest) = number(rest, 2)?;
    let rest = rest.strip_prefix(':')?;
    let (second, mut rest) = number(rest, 2)?;
    let mut fraction = false;
    if let Some(after) = rest.strip_prefix('.') {
        let digits = after.bytes().take_while(u8::is_ascii_digit).count();
        if digits == 0 {
            return None;
        }
        fraction = after[..digits].bytes().any(|b| b != b'0');
        rest = &after[digits..];
    }
    let midnight = hour == 24 && minute == 0 && second == 0 && !fraction;
    (midnight || (hour < 24 && minute < 60 && second < 60)).then_some(rest)
}

/// Read a time zone, if any: `Z`, or a sign and `hh:mm` up to 14:00.
fn zone(text: &str) -> Option<&str> {
    if text.is_empty() {
        return Some(text);
    }
    if let Some(rest) = text.strip_prefix('Z') {
        return Some(rest);
    }
    let rest = text.strip_prefix(['+', '-'])?;
    let (hours, rest) = number(rest, 2)?;
    let rest = rest.strip_prefix(':')?;
    let (minutes, rest) = number(rest, 2)?;
    (minutes < 60 && hours * 60 + minutes <= 14 * 60).then_some(rest)
}

/// Return whether `value` is a date, time or partial date of the type.
fn is_date(builtin: Builtin, value: &str) -> bool {
    use Builtin::*;
    let rest = match builtin {
        DateTime | Date | GYearMonth | GYear => (|| {
            let (leap, rest) = year(value)?;
            if builtin == GYear {
                return Some(rest);
            }
            let (month, rest) = month(rest.strip_prefix('-')?)?;
            if builtin == GYearMonth {
                return Some(rest);
            }
            let rest = day(rest.strip_prefix('-')?, month, Some(leap))?;
            if builtin == Date {
                return Some(rest);
            }
            time(rest.strip_prefix('T')?)
        })(),
        Time => time(value),
        GMonth => value
            .strip_prefix("--")
            .and_then(month)
            .map(|(_, rest)| rest),
        GMonthDay => (|| {
            let (month, rest) = month(value.strip_prefix("--")?)?;
            day(rest.strip_prefix('-')?, month, None)
        })(),
        GDay => (|| {
            let (day, rest) = number(value.strip_prefix("---")?, 2)?;
            (1..=31).contains(&day).then_some(rest)
        })(),
        _ => None,
    };
    rest.and_then(zone).is_some_and(str::is_empty)
}

/// Return whether `value` is a duration: `-?P`, then years, months and days,
/// and after a `T` hours, minutes and seconds, each a number and its letter,
/// in that order, at least one, and only seconds with a fraction.
fn is_duration(value: &str) -> bool {
    let rest = value.strip_prefix('-').unwrap_or(value);
    let Some(mut rest) = rest.strip_prefix('P') else {
        return false;
    };
    if rest.is_empty() {
        return false;
    }
    const LETTERS: [u8; 6] = *b"YMDHMS";
    let mut seq = 0;
    while !rest.is_empty() {
        if seq >= LETTERS.len() {
            return false;
        }
        if let Some(after) = rest.strip_prefix('T') {
            if seq > 3 {
                return false;
            }
            rest = after;
            seq = 3;
        } else if seq == 3 {
            return false;
        }
        let digits = rest.bytes().take_while(u8::is_ascii_digit).count();
        let mut has_digits = digits > 0;
        if digits > 0 && rest[..digits].parse::<i64>().is_err() {
            return false;
        }
        let years = seq == 0 && digits > 0;
        if years
            && rest[..digits]
                .parse::<i64>()
                .is_ok_and(|years| years > i64::MAX / 12)
        {
            return false;
        }
        rest = &rest[digits..];
        let mut fraction = false;
        if let Some(after) = rest.strip_prefix('.') {
            fraction = true;
            let digits = after.bytes().take_while(u8::is_ascii_digit).count();
            has_digits |= digits > 0;
            rest = &after[digits..];
        }
        loop {
            let Some(&letter) = rest.as_bytes().first() else {
                return false;
            };
            if letter == LETTERS[seq] {
                break;
            }
            seq += 1;
            if seq == 3 || seq == LETTERS.len() {
                return false;
            }
        }
        rest = &rest[1..];
        if !has_digits || (fraction && seq != 5) {
            return false;
        }
        seq += 1;
    }
    true
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::tables::Builtin;

    /// (type, value, whether lxml finds it valid as an attribute of that type),
    /// from `XMLSchema` with libxml2 2.14.
    const CASES: &[(Builtin, &str, bool)] = &[
        (Builtin::DateTime, "2020-01-01T00:00:00", true),
        (Builtin::DateTime, "2020-01-01T24:00:00", true),
        (Builtin::DateTime, "2020-01-01T24:00:01", false),
        (Builtin::DateTime, "2020-01-01T23:59:60", false),
        (Builtin::DateTime, "2020-02-29T00:00:00", true),
        (Builtin::DateTime, "2019-02-29T00:00:00", false),
        (Builtin::DateTime, "1900-02-29T00:00:00", false),
        (Builtin::DateTime, "2000-02-29T00:00:00", true),
        (Builtin::DateTime, "0000-01-01T00:00:00", false),
        (Builtin::DateTime, "-0001-01-01T00:00:00", true),
        (Builtin::DateTime, "10000-01-01T00:00:00", true),
        (Builtin::DateTime, "01000-01-01T00:00:00", false),
        (Builtin::DateTime, "2020-01-01T00:00:00Z", true),
        (Builtin::DateTime, "2020-01-01T00:00:00+14:00", true),
        (Builtin::DateTime, "2020-01-01T00:00:00-14:00", true),
        (Builtin::DateTime, "2020-01-01T00:00:00+14:01", false),
        (Builtin::DateTime, "2020-01-01T00:00:00+13:60", false),
        (Builtin::DateTime, "2020-01-01T00:00:00+1400", false),
        (Builtin::DateTime, "2020-01-01T00:00:00.5", true),
        (Builtin::DateTime, "2020-01-01T00:00:00.", false),
        (Builtin::DateTime, "2020-01-01T00:00:00.123456789012", true),
        (Builtin::DateTime, "2020-1-01T00:00:00", false),
        (Builtin::DateTime, "2020-01-01T0:00:00", false),
        (Builtin::DateTime, "2020-01-01", false),
        (Builtin::DateTime, "2020-01-01T00:00", false),
        (Builtin::DateTime, "2020-13-01T00:00:00", false),
        (Builtin::DateTime, "2020-04-31T00:00:00", false),
        (Builtin::DateTime, "2020-01-01t00:00:00", false),
        (Builtin::DateTime, " 2020-01-01T00:00:00 ", false),
        (Builtin::Date, "2020-01-01Z", true),
        (Builtin::Date, "2020-01-01+01:00", true),
        (Builtin::Date, "2020-02-30", false),
        (Builtin::Date, "-2020-01-01", true),
        (Builtin::Date, "20200-01-01", true),
        (Builtin::Date, "2020-01", false),
        (Builtin::Time, "24:00:00", true),
        (Builtin::Time, "23:59:60", false),
        (Builtin::Time, "12:00:00Z", true),
        (Builtin::Time, "12:00", false),
        (Builtin::Time, "25:00:00", false),
        (Builtin::Time, "12:00:00+15:00", false),
        (Builtin::Time, " 12:00:00", true),
        (Builtin::Time, "12:00:00 ", false),
        (Builtin::GYear, "2020", true),
        (Builtin::GYear, "0000", false),
        (Builtin::GYear, "-2020", true),
        (Builtin::GYear, "02020", false),
        (Builtin::GYear, "202", false),
        (Builtin::GYear, "2020+05:00", true),
        (Builtin::GYear, "+2020", false),
        (Builtin::GYear, " 2020", false),
        (Builtin::GYearMonth, "2020-13", false),
        (Builtin::GYearMonth, "2020-01Z", true),
        (Builtin::GMonth, "--01", true),
        (Builtin::GMonth, "--01--", false),
        (Builtin::GMonth, " --01", true),
        (Builtin::GMonthDay, "--02-29", true),
        (Builtin::GMonthDay, "--04-31", false),
        (Builtin::GDay, "---31", true),
        (Builtin::GDay, "---32", false),
        (Builtin::Duration, "P1Y2M3DT4H5M6S", true),
        (Builtin::Duration, "-P1D", true),
        (Builtin::Duration, "P", false),
        (Builtin::Duration, "PT", false),
        (Builtin::Duration, "P1YT", false),
        (Builtin::Duration, "PT1.S", true),
        (Builtin::Duration, "PT.5S", true),
        (Builtin::Duration, "P1.5Y", false),
        (Builtin::Duration, "P1D2Y", false),
        (Builtin::Duration, "PT1M1H", false),
        (Builtin::Duration, "P1W", false),
        (Builtin::Duration, "P99999999999999999999Y", false),
        (Builtin::Duration, " P1Y", true),
        (Builtin::Duration, " P1Y ", false),
        (Builtin::Decimal, ".5", true),
        (Builtin::Decimal, "5.", true),
        (Builtin::Decimal, ".", false),
        (Builtin::Decimal, " 1 ", true),
        (Builtin::Decimal, "+", false),
        (Builtin::Decimal, "00.", true),
        (Builtin::Decimal, "1e5", false),
        (Builtin::Decimal, "+-1", false),
        (Builtin::Decimal, "", false),
        (Builtin::Integer, "-0", true),
        (Builtin::NonNegativeInteger, "-0", true),
        (Builtin::NonNegativeInteger, "-1", false),
        (Builtin::PositiveInteger, "+0", false),
        (Builtin::NonPositiveInteger, "+0", true),
        (Builtin::NegativeInteger, "-0", false),
        (Builtin::Integer, "1.0", false),
        (Builtin::Integer, "1234567890123456789012345", true),
        (Builtin::Long, "9223372036854775807", true),
        (Builtin::Long, "9223372036854775808", false),
        (Builtin::Long, "-9223372036854775808", true),
        (Builtin::Long, "-9223372036854775809", false),
        (Builtin::Byte, "-128", true),
        (Builtin::Byte, "128", false),
        (Builtin::UnsignedLong, "18446744073709551615", true),
        (Builtin::UnsignedLong, "18446744073709551616", false),
        (Builtin::UnsignedLong, "-0", true),
        (Builtin::UnsignedLong, "-1", false),
        (Builtin::Float, "1e", true),
        (Builtin::Float, "1e+", true),
        (Builtin::Float, "+INF", false),
        (Builtin::Float, "-NaN", false),
        (Builtin::Float, "nan", false),
        (Builtin::Float, ".", false),
        (Builtin::Double, " 1.5 ", true),
        (Builtin::Double, "1.5e3.2", false),
        (Builtin::Double, "+-1", false),
        (Builtin::Double, "1e400", true),
        (Builtin::Double, "1 2", false),
        (Builtin::Boolean, " true ", true),
        (Builtin::Boolean, "TRUE", false),
        (Builtin::Boolean, "10", false),
        (Builtin::AnyUri, "a b", true),
        (Builtin::AnyUri, "%%", false),
        (Builtin::AnyUri, "%2", false),
        (Builtin::AnyUri, "http://[x", false),
        (Builtin::AnyUri, "http://[::1]/", true),
        (Builtin::AnyUri, "1a:b", false),
        (Builtin::AnyUri, "#a#b", false),
        (Builtin::AnyUri, "?a?b", true),
        (Builtin::AnyUri, "//host:x/p", false),
        (Builtin::AnyUri, "a[b", false),
        (Builtin::AnyUri, "", true),
        (Builtin::AnyUri, "\u{e9}", true),
        (Builtin::AnyUri, "\\", true),
        (Builtin::AnyUri, "{x}", true),
        (Builtin::AnyUri, "http://h:99999999999999999999/", false),
        (Builtin::AnyUri, "a@b:c", false),
        (Builtin::AnyUri, "./a:b", true),
        (Builtin::AnyUri, "::", false),
        (Builtin::AnyUri, "a:", true),
        (Builtin::Language, "en-US-x", true),
        (Builtin::Language, "en_US", false),
        (Builtin::Language, "", false),
        (Builtin::Language, "toolonglang", false),
        (Builtin::Language, "en-1", true),
        (Builtin::Language, "1en", false),
        (Builtin::Language, "en--us", false),
        (Builtin::Language, " en ", true),
        (Builtin::Name, ":a", true),
        (Builtin::NcName, ":a", false),
        (Builtin::NmToken, "1a", true),
        (Builtin::Id, "1a", false),
        (Builtin::IdRef, "a.b", true),
        (Builtin::Name, "a b", false),
        (Builtin::NmToken, "", false),
        (Builtin::NmTokens, "  ", true),
        (Builtin::IdRefs, "a  b", true),
        (Builtin::IdRefs, "1 2", false),
        (Builtin::NmTokens, "1 2", true),
        (Builtin::HexBinary, "", true),
        (Builtin::HexBinary, "0", false),
        (Builtin::HexBinary, "0g", false),
        (Builtin::HexBinary, " 0F ", true),
        // The name types have the letters of XML 1.0's fourth edition.
        (Builtin::Id, "a\u{E9}", true),
        (Builtin::Id, "\u{E9}a", true),
        (Builtin::Id, "_a\u{B7}\u{300}\u{660}", true),
        (Builtin::Id, "v\u{1C9}", false),
        (Builtin::Id, "a\u{2070}", false),
        (Builtin::Id, "a\u{10000}", false),
        (Builtin::IdRef, "\u{37F}", false),
        (Builtin::NcName, "a\u{203F}", false),
        (Builtin::Name, ":\u{E9}:", true),
        (Builtin::Name, "a\u{1C9}", false),
        (Builtin::NmToken, "\u{300}a", true),
        (Builtin::NmToken, "a\u{2070}", false),
        (Builtin::NmTokens, "a \u{10000}", false),
        (Builtin::IdRefs, "a b\u{1C9}", false),
    ];

    #[test]
    fn each_value_is_checked_as_libxml2_checks_it() {
        for &(builtin, value, valid) in CASES {
            assert_eq!(
                check(builtin, value, true),
                Check::of(valid),
                "{builtin:?} {value:?}"
            );
        }
    }

    #[test]
    fn a_derived_type_collapses_a_date_first() {
        assert_eq!(
            check(Builtin::DateTime, " 2020-01-01T00:00:00 ", false),
            Check::Valid
        );
        assert_eq!(check(Builtin::Duration, " P1Y ", false), Check::Valid);
    }

    #[test]
    fn decimals_compare_by_value() {
        let d = |text| parse_decimal(text).unwrap();
        assert_eq!(d("1.0"), d("1"));
        assert_eq!(d("-0"), d("0.0"));
        assert!(d("-1") < d("0"));
        assert!(d("90.0000001") > d("90"));
        assert!(d("-90.5") < d("-90"));
        assert!(d("10") > d("9.99"));
        assert_eq!(d("0").cmp(&d("-0")), std::cmp::Ordering::Equal);
    }
}
