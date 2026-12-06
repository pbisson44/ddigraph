//! `ddigraph-sandbox`: the ddigraph Rust engine as a WebAssembly guest.
//!
//! Built for `wasm32-wasip1`, it is run by `ddigraph.sandbox.parse` under
//! wasmtime with no preopened directory, no network, no environment and no
//! arguments, so it can read nothing but the bytes it is given. It reads one
//! request from stdin, calls [`ddigraph_core::parse_bytes`], and writes one
//! response to stdout. It opens no file and no socket.
//!
//! The request is a MessagePack map keyed by field name, then the file's
//! bytes; the response is one MessagePack map:
//!
//! * The request: `path` (str, the name that messages and provenance carry),
//!   `flavor` (str), `dataset_id` (str), `dataset_name` (str or nil),
//!   `chunk_size` (uint, up to 2^64 - 1), `resolve` (str: `exact`,
//!   `latest-declared` or `fail`), `huge_tree` (bool) and `size` (uint, the
//!   file's length in bytes); then the file's `size` bytes.
//! * The response, on success: `kind` = `"Parsed"`, `chunks` (an array of
//!   bin, each a `GraphChunk` as `msgspec` encodes it) and `report` (bin, the
//!   `ParseReport`), what the `ddigraph_core` Python module returns.
//! * The response, on an error: `kind` = `"Error"`, `error` (str, the
//!   [`ddigraph_core::Error`] variant: `Io`, `Xml`, `Limit`, `Refused` or
//!   `Unsupported`, or `Request` for a request it cannot read) and `message`
//!   (str, the error's text, as the Python module gives it).

use std::io::{self, BufWriter, Read, Write};
use std::path::Path;

use ddigraph_core::{Error, Options, Resolve};
use serde::{Deserialize, Serialize};
use serde_bytes::ByteBuf;

/// One parse: what `ddigraph_core.parse` takes, and the file's length.
#[derive(Deserialize)]
#[cfg_attr(test, derive(Serialize))]
struct Request {
    /// The file's name, for messages and provenance.
    path: String,
    /// The flavor to read it as.
    flavor: String,
    /// The dataset the nodes belong to.
    dataset_id: String,
    /// A readable name for the Dataset node.
    dataset_name: Option<String>,
    /// Nodes per chunk. 64 bits, as the Python module takes it: the guest's
    /// `usize` has only 32.
    chunk_size: u64,
    /// How versioned references are resolved.
    resolve: String,
    /// Lift the size limits.
    huge_tree: bool,
    /// The file's length: its bytes follow the request.
    size: usize,
}

/// What the guest writes to stdout.
#[derive(Serialize)]
#[cfg_attr(test, derive(Debug, Deserialize, PartialEq))]
#[serde(tag = "kind")]
enum Response {
    /// The chunks and the report.
    Parsed {
        /// Each chunk's MessagePack.
        chunks: Vec<ByteBuf>,
        /// The report's MessagePack.
        report: ByteBuf,
    },
    /// Why the parse stopped.
    Error {
        /// The [`Error`] variant, or `Request`.
        error: String,
        /// The error's text.
        message: String,
    },
}

fn main() -> io::Result<()> {
    let response = respond(io::stdin().lock());
    let mut out = BufWriter::new(io::stdout().lock());
    rmp_serde::encode::write_named(&mut out, &response).map_err(io::Error::other)?;
    out.flush()
}

/// Read the request and the file's bytes from `input`, and parse them.
fn respond(mut input: impl Read) -> Response {
    let request: Request = match rmp_serde::from_read(&mut input) {
        Ok(request) => request,
        Err(error) => return failure("Request", error.to_string()),
    };
    // Allocated in full first: past the memory cap, the allocator aborts the
    // guest, which the host reports as the cap. A growing read would fail
    // with an I/O error instead.
    let mut data = vec![0; request.size];
    if let Err(error) = input.read_exact(&mut data) {
        return failure("Request", error.to_string());
    }
    parse(request, data)
}

fn parse(request: Request, data: Vec<u8>) -> Response {
    let Some(resolve) = Resolve::from_name(&request.resolve) else {
        // As the Python module says it.
        return failure("Request", format!("Unknown resolve {:?}", request.resolve));
    };
    let options = Options {
        dataset_id: request.dataset_id,
        dataset_name: request.dataset_name,
        // A chunk larger than the guest can address holds every node.
        chunk_size: usize::try_from(request.chunk_size).unwrap_or(usize::MAX),
        resolve,
        huge_tree: request.huge_tree,
        // Not applied by the engine.
        memory_limit: 0,
    };
    let path = Path::new(&request.path);
    match ddigraph_core::parse_bytes(data, path, &request.flavor, &options) {
        Ok(parsed) => Response::Parsed {
            chunks: parsed.chunks.into_iter().map(ByteBuf::from).collect(),
            report: ByteBuf::from(parsed.report),
        },
        Err(error) => failure(kind(&error), error.to_string()),
    }
}

/// The name of `error`'s variant.
fn kind(error: &Error) -> &'static str {
    match error {
        Error::Io(_) => "Io",
        Error::Xml { .. } => "Xml",
        Error::Limit(_) => "Limit",
        Error::Refused(_) => "Refused",
        Error::Unsupported(_) => "Unsupported",
    }
}

fn failure(error: &str, message: String) -> Response {
    Response::Error {
        error: error.to_string(),
        message,
    }
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use super::*;

    fn fixture(name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../tests/fixtures")
            .join(name)
    }

    /// A request for `data`, and its bytes.
    fn request(data: Vec<u8>, flavor: &str, resolve: &str) -> (Request, Vec<u8>) {
        let request = Request {
            path: "study.xml".to_string(),
            flavor: flavor.to_string(),
            dataset_id: "d".to_string(),
            dataset_name: Some("Study".to_string()),
            chunk_size: 2,
            resolve: resolve.to_string(),
            huge_tree: false,
            size: data.len(),
        };
        (request, data)
    }

    /// The response the guest writes for `request` and `data`, read back.
    fn run((request, data): (Request, Vec<u8>)) -> Response {
        let mut input = rmp_serde::to_vec_named(&request).unwrap();
        input.extend(data);
        let output = rmp_serde::to_vec_named(&respond(&input[..])).unwrap();
        rmp_serde::from_slice(&output).unwrap()
    }

    fn error(response: Response) -> (String, String) {
        match response {
            Response::Error { error, message } => (error, message),
            parsed => panic!("expected an error, got {parsed:?}"),
        }
    }

    #[test]
    fn a_file_is_parsed_as_the_engine_parses_it() {
        let data = std::fs::read(fixture("cdi_sample.xml")).unwrap();
        let options = Options {
            dataset_id: "d".to_string(),
            dataset_name: Some("Study".to_string()),
            chunk_size: 2,
            resolve: Resolve::LatestDeclared,
            huge_tree: false,
            memory_limit: 0,
        };
        let expected =
            ddigraph_core::parse_bytes(data.clone(), Path::new("study.xml"), "cdi", &options)
                .unwrap();

        let found = run(request(data, "cdi", "latest-declared"));

        assert!(expected.chunks.len() > 1);
        assert_eq!(
            found,
            Response::Parsed {
                chunks: expected.chunks.into_iter().map(ByteBuf::from).collect(),
                report: ByteBuf::from(expected.report),
            }
        );
    }

    #[test]
    fn each_error_names_its_kind() {
        let syntax = b"<Wrapper><a></Wrapper>".to_vec();
        let deep = format!(
            "<Wrapper>{}{}</Wrapper>",
            "<x>".repeat(300),
            "</x>".repeat(300)
        );
        let unresolved = std::fs::read(fixture("ir_cdi_valid.xml")).unwrap();

        let (kind, message) = error(run(request(syntax, "cdi", "exact")));
        assert_eq!(kind, "Xml");
        assert!(message.starts_with("study.xml:1:"), "{message}");
        assert_eq!(
            error(run(request(deep.into_bytes(), "cdi", "exact"))).0,
            "Limit"
        );
        assert_eq!(error(run(request(unresolved, "cdi", "fail"))).0, "Refused");
        assert_eq!(
            error(run(request(Vec::new(), "rdf", "exact"))),
            (
                "Unsupported".to_string(),
                "unknown flavor \"rdf\"; the rust engine reads codebook, lifecycle, lifecycle4, \
                 cdi and cdi11"
                    .to_string()
            )
        );
    }

    #[test]
    fn a_request_it_cannot_read_is_a_request_error() {
        let (mut short, data) = request(b"<Wrapper/>".to_vec(), "cdi", "exact");
        short.size += 1;

        assert_eq!(error(respond(&b"not MessagePack"[..])).0, "Request");
        assert_eq!(error(run((short, data))).0, "Request");
        assert_eq!(
            error(run(request(Vec::new(), "cdi", "newest"))),
            (
                "Request".to_string(),
                "Unknown resolve \"newest\"".to_string()
            )
        );
    }
}
