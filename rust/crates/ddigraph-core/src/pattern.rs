//! XSD regular expressions, for the `pattern` facet of a simple type.
//!
//! An XSD pattern matches the whole value: it has no anchors, and `^` and
//! `$` are plain characters. [`Pattern::new`] compiles the parts the DDI
//! schemas use: characters and escapes (`\n`, `\r`, `\t`, `\\`, `\|`,
//! `\.`, `\-`, `\^`, `\?`, `\*`, `\+`, `\{`, `\}`, `\(`, `\)`, `\[`, `\]`),
//! `.`, character classes with ranges, negation and subtraction
//! (`[\i-[:]]`), the escapes `\s`, `\S`, `\i`, `\I`, `\c` and `\C`, groups,
//! alternation and the quantifiers `?`, `*`, `+` and `{n,m}`. It refuses
//! (None) what it does not know, such as the Unicode classes `\p{...}`,
//! `\d` and `\w`: the validator then says it cannot check the value.
//!
//! A pattern runs as a Thompson automaton ([`Pattern::matches`]), so its time
//! is linear in the value, whatever the pattern: no input can make it
//! backtrack without end.

use std::collections::HashMap;

use crate::appendix_b::{is_letter, is_name_char};

/// The most instructions a pattern may compile to: counted repetitions are
/// written out, so `(a{1,1000}){1,1000}` would be a million.
const MAX_PROGRAM: usize = 20_000;

/// A set of characters.
#[derive(Clone, Debug)]
enum Set {
    /// Any character but a line feed or a carriage return (`.`).
    Dot,
    /// White space: space, tab, line feed and carriage return (`\s`).
    Space,
    /// A character a name may start with, or a colon (`\i`), as XML 1.0's
    /// fourth edition has them ([`crate::appendix_b`]).
    NameStart,
    /// A character a name may hold (`\c`), as the fourth edition has them.
    NameChar,
    /// These ranges, both ends in.
    Ranges(Vec<(char, char)>),
    /// Any character the set holds not.
    Not(Box<Set>),
    /// The characters of any of these.
    Any(Vec<Set>),
    /// The characters of the first, but those of the second.
    Minus(Box<Set>, Box<Set>),
}

impl Set {
    fn contains(&self, c: char) -> bool {
        match self {
            Set::Dot => c != '\n' && c != '\r',
            Set::Space => matches!(c, ' ' | '\t' | '\n' | '\r'),
            Set::NameStart => c == ':' || c == '_' || is_letter(c),
            Set::NameChar => c == ':' || is_name_char(c),
            Set::Ranges(ranges) => ranges.iter().any(|&(low, high)| low <= c && c <= high),
            Set::Not(set) => !set.contains(c),
            Set::Any(sets) => sets.iter().any(|set| set.contains(c)),
            Set::Minus(set, minus) => set.contains(c) && !minus.contains(c),
        }
    }
}

/// A regular expression, as parsed.
#[derive(Clone, Debug)]
enum Node {
    /// One character of the set.
    One(Set),
    /// Each in turn.
    Concat(Vec<Node>),
    /// Any one of them.
    Alternate(Vec<Node>),
    /// The node, `min` to `max` times; None for no maximum.
    Repeat(Box<Node>, u32, Option<u32>),
}

/// An instruction of the automaton.
#[derive(Debug)]
enum Op {
    /// Read one character of the set.
    One(Set),
    /// Go on at both places.
    Split(usize, usize),
    /// Go on at this place.
    Jump(usize),
    /// The whole value is matched, if it ends here.
    Match,
}

/// A compiled pattern, with the states of its automaton it met so far.
#[derive(Debug)]
pub struct Pattern {
    program: Vec<Op>,
    /// The sets of threads met, as a deterministic automaton built as values
    /// come ([`Pattern::matches`]): each is (its threads, sorted; whether
    /// one of them matches).
    states: Vec<(Vec<usize>, bool)>,
    /// Each set's place in `states`.
    places: HashMap<Vec<usize>, u32>,
    /// The state each state goes to on each ASCII character, [`DEAD`] for
    /// none and [`UNKNOWN`] for not computed yet, by state.
    ascii: Vec<[u32; 128]>,
    /// The same for the other characters.
    moves: HashMap<(u32, char), u32>,
    /// The step at which each instruction was last added to a set.
    added: Vec<usize>,
    /// How many threads `states` holds.
    kept: usize,
    /// The state before any character, once computed.
    first: Option<u32>,
    /// How many sets were computed, to mark `added`.
    step: usize,
}

/// The state no thread survives into.
const DEAD: u32 = u32::MAX;

/// A move not computed yet.
const UNKNOWN: u32 = u32::MAX - 1;

/// The most threads, in all its states, and moves a pattern keeps before it
/// starts again from none: a few megabytes.
const MAX_KEPT: usize = 1 << 18;

/// The parser of a pattern's text.
struct Parser<'a> {
    chars: std::iter::Peekable<std::str::Chars<'a>>,
}

impl Parser<'_> {
    /// Parse a branch list: `a|b|...`, up to a `)` or the end.
    fn alternation(&mut self, depth: u32) -> Option<Node> {
        if depth > 64 {
            return None;
        }
        let mut branches = vec![self.concat(depth)?];
        while self.chars.peek() == Some(&'|') {
            self.chars.next();
            branches.push(self.concat(depth)?);
        }
        Some(if branches.len() == 1 {
            branches.pop()?
        } else {
            Node::Alternate(branches)
        })
    }

    /// Parse a branch: pieces, up to a `|`, a `)` or the end.
    fn concat(&mut self, depth: u32) -> Option<Node> {
        let mut pieces = Vec::new();
        while let Some(&c) = self.chars.peek() {
            if c == '|' || c == ')' {
                break;
            }
            let atom = self.atom(depth)?;
            pieces.push(self.quantified(atom)?);
        }
        Some(Node::Concat(pieces))
    }

    /// Parse an atom: a character, a class, an escape or a group.
    fn atom(&mut self, depth: u32) -> Option<Node> {
        let c = self.chars.next()?;
        Some(match c {
            '(' => {
                let inner = self.alternation(depth + 1)?;
                (self.chars.next()? == ')').then_some(inner)?
            }
            '[' => Node::One(self.class(depth)?),
            '.' => Node::One(Set::Dot),
            '\\' => Node::One(self.escape()?),
            '?' | '*' | '+' | '{' | '}' | ']' => return None,
            c => Node::One(Set::Ranges(vec![(c, c)])),
        })
    }

    /// Parse the quantifier after an atom, if any.
    fn quantified(&mut self, atom: Node) -> Option<Node> {
        let (min, max) = match self.chars.peek() {
            Some('?') => (0, Some(1)),
            Some('*') => (0, None),
            Some('+') => (1, None),
            Some('{') => {
                self.chars.next();
                let min = self.number()?;
                let max = match self.chars.next()? {
                    '}' => return Some(Node::Repeat(Box::new(atom), min, Some(min))),
                    ',' if self.chars.peek() == Some(&'}') => None,
                    ',' => Some(self.number()?),
                    _ => return None,
                };
                if self.chars.next()? != '}' || max.is_some_and(|max| max < min) {
                    return None;
                }
                return Some(Node::Repeat(Box::new(atom), min, max));
            }
            _ => return Some(atom),
        };
        self.chars.next();
        Some(Node::Repeat(Box::new(atom), min, max))
    }

    /// Parse a decimal number, of at most six digits.
    fn number(&mut self) -> Option<u32> {
        let mut digits = String::new();
        while let Some(&c) = self.chars.peek() {
            if !c.is_ascii_digit() || digits.len() >= 6 {
                break;
            }
            digits.push(c);
            self.chars.next();
        }
        digits.parse().ok()
    }

    /// Parse an escape, after its backslash.
    fn escape(&mut self) -> Option<Set> {
        let c = self.chars.next()?;
        let one = |c| Some(Set::Ranges(vec![(c, c)]));
        match c {
            'n' => one('\n'),
            'r' => one('\r'),
            't' => one('\t'),
            '\\' | '|' | '.' | '-' | '^' | '?' | '*' | '+' | '{' | '}' | '(' | ')' | '[' | ']' => {
                one(c)
            }
            's' => Some(Set::Space),
            'S' => Some(Set::Not(Box::new(Set::Space))),
            'i' => Some(Set::NameStart),
            'I' => Some(Set::Not(Box::new(Set::NameStart))),
            'c' => Some(Set::NameChar),
            'C' => Some(Set::Not(Box::new(Set::NameChar))),
            // \d, \w and \p{...} need Unicode's categories.
            _ => None,
        }
    }

    /// Parse a character class, after its `[`, up to and with its `]`.
    fn class(&mut self, depth: u32) -> Option<Set> {
        if depth > 64 {
            return None;
        }
        let negated = self.chars.peek() == Some(&'^');
        if negated {
            self.chars.next();
        }
        let mut sets = Vec::new();
        let mut ranges = Vec::new();
        let mut first = true;
        loop {
            let c = self.chars.next()?;
            match c {
                ']' if !first => break,
                '-' if self.chars.peek() == Some(&'[') => {
                    self.chars.next();
                    let minus = self.class(depth + 1)?;
                    if self.chars.next()? != ']' {
                        return None;
                    }
                    let set = Self::union(sets, ranges);
                    let set = Set::Minus(Box::new(set), Box::new(minus));
                    return Some(if negated {
                        Set::Not(Box::new(set))
                    } else {
                        set
                    });
                }
                '\\' => {
                    let set = self.escape()?;
                    match set {
                        Set::Ranges(one) if self.chars.peek() == Some(&'-') => {
                            let low = one.first()?.0;
                            ranges.push(self.range_end(low)?);
                        }
                        set => sets.push(set),
                    }
                }
                '[' => return None,
                c => {
                    if self.chars.peek() == Some(&'-') {
                        ranges.push(self.range_end(c)?);
                    } else {
                        ranges.push((c, c));
                    }
                }
            }
            first = false;
        }
        let set = Self::union(sets, ranges);
        Some(if negated {
            Set::Not(Box::new(set))
        } else {
            set
        })
    }

    /// Read the end of a range that starts at `low`, at its `-`; a `-`
    /// before the class's `]` or a subtraction is a character of its own.
    fn range_end(&mut self, low: char) -> Option<(char, char)> {
        let mut ahead = self.chars.clone();
        ahead.next();
        match ahead.peek() {
            Some(']') | Some('[') => Some((low, low)),
            _ => {
                self.chars.next();
                let high = match self.chars.next()? {
                    '\\' => match self.escape()? {
                        Set::Ranges(one) => one.first()?.0,
                        _ => return None,
                    },
                    '[' => return None,
                    c => c,
                };
                (low <= high).then_some((low, high))
            }
        }
    }

    fn union(mut sets: Vec<Set>, ranges: Vec<(char, char)>) -> Set {
        if !ranges.is_empty() {
            sets.push(Set::Ranges(ranges));
        }
        if sets.len() == 1 {
            sets.pop().unwrap_or(Set::Any(Vec::new()))
        } else {
            Set::Any(sets)
        }
    }
}

impl Pattern {
    /// Compile an XSD pattern, or return None for one it does not know.
    pub fn new(text: &str) -> Option<Pattern> {
        let mut parser = Parser {
            chars: text.chars().peekable(),
        };
        let node = parser.alternation(0)?;
        if parser.chars.next().is_some() {
            return None;
        }
        let mut program = Vec::new();
        compile(&node, &mut program)?;
        program.push(Op::Match);
        let added = vec![usize::MAX; program.len()];
        Some(Pattern {
            program,
            states: Vec::new(),
            places: HashMap::new(),
            ascii: Vec::new(),
            moves: HashMap::new(),
            added,
            kept: 0,
            first: None,
            step: 0,
        })
    }

    /// Return whether the pattern matches the whole of `value`.
    ///
    /// The automaton runs its threads in step, a set of them for each
    /// character, so its time is linear in the value. Each set is kept as a
    /// state, with the state each character takes it to, so a value like
    /// one seen before costs a lookup per character.
    pub fn matches(&mut self, value: &str) -> bool {
        if self.kept > MAX_KEPT || self.moves.len() > MAX_KEPT {
            self.states.clear();
            self.places.clear();
            self.ascii.clear();
            self.moves.clear();
            self.kept = 0;
            self.first = None;
        }
        let mut state = self.start();
        for c in value.chars() {
            let known = if c.is_ascii() {
                self.ascii[state as usize][c as usize]
            } else {
                self.moves.get(&(state, c)).copied().unwrap_or(UNKNOWN)
            };
            state = if known == UNKNOWN {
                let next = self.advance(state, c);
                if c.is_ascii() {
                    self.ascii[state as usize][c as usize] = next;
                } else {
                    self.moves.insert((state, c), next);
                }
                next
            } else {
                known
            };
            if state == DEAD {
                return false;
            }
        }
        self.states[state as usize].1
    }

    /// Return the state before any character.
    fn start(&mut self) -> u32 {
        if let Some(first) = self.first {
            return first;
        }
        let mut threads = Vec::new();
        self.step += 1;
        self.add(0, &mut threads);
        let first = self.intern(threads);
        self.first = Some(first);
        first
    }

    /// Return the state `state` goes to on `c`.
    fn advance(&mut self, state: u32, c: char) -> u32 {
        let current = self.states[state as usize].0.clone();
        let mut threads = Vec::new();
        self.step += 1;
        for at in current {
            if let Op::One(set) = &self.program[at]
                && set.contains(c)
            {
                self.add(at + 1, &mut threads);
            }
        }
        if threads.is_empty() {
            return DEAD;
        }
        self.intern(threads)
    }

    /// Return the place of a set of threads, keeping it if it is new.
    fn intern(&mut self, mut threads: Vec<usize>) -> u32 {
        threads.sort_unstable();
        if let Some(&place) = self.places.get(&threads) {
            return place;
        }
        let matched = threads
            .iter()
            .any(|&at| matches!(self.program[at], Op::Match));
        let place = u32::try_from(self.states.len()).unwrap_or(UNKNOWN - 1);
        self.kept += threads.len() + 128;
        self.places.insert(threads.clone(), place);
        self.states.push((threads, matched));
        self.ascii.push([UNKNOWN; 128]);
        place
    }

    /// Add the thread at `at` to `threads`, following its jumps and splits.
    fn add(&mut self, at: usize, threads: &mut Vec<usize>) {
        let mut pending = vec![at];
        while let Some(at) = pending.pop() {
            if self.added[at] == self.step {
                continue;
            }
            self.added[at] = self.step;
            match self.program[at] {
                Op::Jump(to) => pending.push(to),
                Op::Split(first, second) => {
                    pending.push(second);
                    pending.push(first);
                }
                _ => threads.push(at),
            }
        }
    }
}

/// Write the instructions of `node` at the end of `program`; None when it
/// would be over [`MAX_PROGRAM`].
fn compile(node: &Node, program: &mut Vec<Op>) -> Option<()> {
    if program.len() > MAX_PROGRAM {
        return None;
    }
    match node {
        Node::One(set) => program.push(Op::One(set.clone())),
        Node::Concat(nodes) => {
            for node in nodes {
                compile(node, program)?;
            }
        }
        Node::Alternate(branches) => {
            let mut jumps = Vec::new();
            for (at, branch) in branches.iter().enumerate() {
                if at + 1 < branches.len() {
                    let split = program.len();
                    program.push(Op::Split(split + 1, 0));
                    compile(branch, program)?;
                    jumps.push(program.len());
                    program.push(Op::Jump(0));
                    let after = program.len();
                    program[split] = Op::Split(split + 1, after);
                } else {
                    compile(branch, program)?;
                }
            }
            let end = program.len();
            for jump in jumps {
                program[jump] = Op::Jump(end);
            }
        }
        Node::Repeat(inner, min, max) => {
            for _ in 0..*min {
                compile(inner, program)?;
            }
            match max {
                None => {
                    // L: split(body, out); body; jump L
                    let split = program.len();
                    program.push(Op::Split(split + 1, 0));
                    compile(inner, program)?;
                    program.push(Op::Jump(split));
                    let after = program.len();
                    program[split] = Op::Split(split + 1, after);
                }
                Some(max) => {
                    let mut splits = Vec::new();
                    for _ in *min..*max {
                        splits.push(program.len());
                        program.push(Op::Split(0, 0));
                        compile(inner, program)?;
                    }
                    let end = program.len();
                    for split in splits {
                        program[split] = Op::Split(split + 1, end);
                    }
                }
            }
        }
    }
    (program.len() <= MAX_PROGRAM).then_some(())
}

#[cfg(test)]
mod tests {
    use super::Pattern;

    fn matches(pattern: &str, value: &str) -> bool {
        let mut compiled = Pattern::new(pattern).expect(pattern);
        let found = compiled.matches(value);
        // A second run reads the states the first one kept.
        assert_eq!(compiled.matches(value), found, "{pattern} {value:?}");
        found
    }

    #[test]
    fn the_ddi_patterns_match_as_libxml2_matches_them() {
        let agency = r"[a-zA-Z0-9\-]{1,63}(\.[a-zA-Z0-9\-]{1,63})*";
        assert!(matches(agency, "example.org"));
        assert!(matches(agency, "a-b"));
        assert!(!matches(agency, "a..b"));
        assert!(!matches(agency, ""));
        assert!(!matches(agency, &"a".repeat(64)));
        assert!(matches(agency, &"a".repeat(63)));
        // `$-_` is a range, and `A-Zz-z` holds `z` but not `a`.
        let id = r"[A-Za-z0-9\*@$\-_]+(\.[A-Zz-z0-9*@$-_]+)?";
        assert!(matches(id, "a-b.Z9"));
        assert!(matches(id, "x.A"));
        assert!(!matches(id, "x.a"));
        assert!(matches(id, "x.@"));
        let version = r"[0-9]+(\.[0-9]+)*";
        assert!(matches(version, "1.0.2"));
        assert!(!matches(version, "1."));
        let attribute = r"@(([\i-[:]][\c-[:]]*:)?[\i-[:]][\c-[:]]*|\*|[\i-[:]][\c-[:]]*:\*)";
        assert!(matches(attribute, "@a:b"));
        assert!(matches(attribute, "@*"));
        assert!(matches(attribute, "@p:*"));
        assert!(!matches(attribute, "@:a"));
        assert!(!matches(attribute, "a"));
        // `\i` and `\c` have the letters of XML 1.0's fourth edition, as in libxml2.
        assert!(matches(attribute, "@\u{E9}a\u{B7}\u{300}"));
        for value in [
            "@a\u{1C9}",
            "@\u{1C9}a",
            "@a\u{2070}",
            "@a\u{203F}",
            "@a\u{10000}",
        ] {
            assert!(!matches(attribute, value), "{value}");
        }
        let email = r"([\.a-zA-Z0-9_\-])+@([a-zA-Z0-9_\-])+(([a-zA-Z0-9_\-])*\.([a-zA-Z0-9_\-])+)+";
        assert!(matches(email, "a.b@example.org"));
        assert!(!matches(email, "a@example"));
        assert!(matches(r"(.|\r|\n)*x(.|\r|\n)*", "a\nxb"));
        assert!(!matches(".*", "a\n"));
    }

    #[test]
    fn a_hostile_value_takes_linear_time() {
        let email = r"([\.a-zA-Z0-9_\-])+@([a-zA-Z0-9_\-])+(([a-zA-Z0-9_\-])*\.([a-zA-Z0-9_\-])+)+";
        let value = format!("a@{}!", "a.".repeat(20_000));
        assert!(!matches(email, &value));
    }

    #[test]
    fn what_it_does_not_know_is_refused() {
        for pattern in [
            r"\d+",
            r"\p{L}",
            "a{2,1}",
            "(a",
            "a)",
            "[a",
            "*a",
            r"\w",
            "a{1,9999999}",
        ] {
            assert!(Pattern::new(pattern).is_none(), "{pattern}");
        }
        assert!(Pattern::new("(a{1,1000}){1,1000}").is_none());
    }

    #[test]
    fn classes_negate_and_subtract() {
        assert!(matches("[^a]", "b"));
        assert!(!matches("[^a]", "a"));
        assert!(matches("[a-z-[aeiou]]+", "bcd"));
        assert!(!matches("[a-z-[aeiou]]+", "bad"));
        assert!(matches("[-a]", "-"));
        assert!(matches("[a-]", "-"));
        assert!(matches(r"\s\S", " x"));
        assert!(matches("a{2}b{1,}c{0,1}", "aabbb"));
        assert!(!matches("a{2}", "aaa"));
        assert!(matches("^$", "^$"));
        assert!(matches("", ""));
        assert!(matches("a|", ""));
    }
}
