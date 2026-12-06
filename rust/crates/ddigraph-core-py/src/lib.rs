//! `ddigraph_core`: the Python module of the ddigraph Rust engine.
//!
//! `ddigraph.ir._rust` is its only caller: it decodes what [`parse`] gives
//! back into the IR types.

use std::io;
use std::path::Path;

use ddigraph_core::{Error, Options, Resolve, Verdict};
use pyo3::create_exception;
use pyo3::exceptions::{PyOSError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyTuple};

create_exception!(
    ddigraph_core,
    UnsupportedFlavorError,
    PyValueError,
    "ddigraph_core does not know this flavor name; ddigraph.ir.parse refuses such a name first."
);

/// Read a DDI file as the lxml engine does; return the chunks and the report.
///
/// Each chunk is the MessagePack of a `GraphChunk`, the report that of a
/// `ParseReport`. The GIL is released while the file is read. Each
/// [`Error`] becomes the Python error the lxml engine raises:
///
/// - `Io`: the `OSError` that `open` raises, such as `FileNotFoundError`
///   ([`os_error`]).
/// - `Limit`: a `ValueError` whose message starts with `XMLLimitError: `,
///   which the caller turns into an `XMLLimitError`.
/// - `Unsupported`: an `UnsupportedFlavorError`, a `ValueError`.
/// - `Xml` and `Refused`: a `ValueError`.
///
/// With `validate`, the experimental validating automaton checks the file
/// against its XSD in the same pass, and a third item, the verdict as
/// [`validate`] gives it, follows the report. The chunks are the same.
#[pyfunction]
#[pyo3(signature = (path, flavor, *, dataset_id, dataset_name, chunk_size, resolve, huge_tree, memory_limit, validate=false))]
#[allow(clippy::too_many_arguments)]
fn parse<'py>(
    py: Python<'py>,
    path: &str,
    flavor: &str,
    dataset_id: String,
    dataset_name: Option<String>,
    chunk_size: usize,
    resolve: &str,
    huge_tree: bool,
    memory_limit: u64,
    validate: bool,
) -> PyResult<Bound<'py, PyTuple>> {
    let resolve = Resolve::from_name(resolve)
        .ok_or_else(|| PyValueError::new_err(format!("Unknown resolve {resolve:?}")))?;
    let options = Options {
        dataset_id,
        dataset_name,
        chunk_size,
        resolve,
        huge_tree,
        memory_limit,
    };
    let (parsed, verdict) = py
        .detach(|| {
            if validate {
                ddigraph_core::parse_validated(Path::new(path), flavor, &options)
                    .map(|(parsed, verdict)| (parsed, Some(verdict)))
            } else {
                ddigraph_core::parse(Path::new(path), flavor, &options).map(|parsed| (parsed, None))
            }
        })
        .map_err(|error| py_error(py, path, error))?;
    let chunks: Vec<Bound<'py, PyBytes>> = parsed
        .chunks
        .iter()
        .map(|chunk| PyBytes::new(py, chunk))
        .collect();
    let report = PyBytes::new(py, &parsed.report);
    match verdict {
        Some(verdict) => (chunks, report, verdict_tuple(&verdict)).into_pyobject(py),
        None => (chunks, report).into_pyobject(py),
    }
}

/// Validate a DDI file against its XSD in one pass, without the IR
/// (experimental). Return `("valid", 0, "")`, `("invalid", line, message)`
/// for the first error, or `("unsupported", line, reason)` when the
/// automaton cannot decide; lxml's `XMLSchema` stays the reference. The GIL
/// is released while the file is read, and errors are those of [`parse`].
#[pyfunction]
#[pyo3(signature = (path, flavor, *, huge_tree=false))]
fn validate(
    py: Python<'_>,
    path: &str,
    flavor: &str,
    huge_tree: bool,
) -> PyResult<(String, u64, String)> {
    let verdict = py
        .detach(|| ddigraph_core::validate(Path::new(path), flavor, huge_tree))
        .map_err(|error| py_error(py, path, error))?;
    Ok(verdict_tuple(&verdict))
}

/// Return a verdict as Python gets it: (status, line, message).
fn verdict_tuple(verdict: &Verdict) -> (String, u64, String) {
    match verdict {
        Verdict::Valid => ("valid".to_string(), 0, String::new()),
        Verdict::Invalid { line, message } => ("invalid".to_string(), *line, message.clone()),
        Verdict::Unsupported { line, reason } => ("unsupported".to_string(), *line, reason.clone()),
    }
}

/// Return the Python error for an engine [`Error`].
fn py_error(py: Python<'_>, path: &str, error: Error) -> PyErr {
    match error {
        Error::Io(error) => os_error(py, path, &error),
        Error::Limit(message) => PyValueError::new_err(format!("XMLLimitError: {message}")),
        error @ Error::Unsupported(_) => UnsupportedFlavorError::new_err(error.to_string()),
        other => PyValueError::new_err(other.to_string()),
    }
}

/// Return the `OSError` that `open` raises for `error` on `path`: the
/// subclass of its errno, with its errno, its strerror and the file name.
/// An error with no errno is the subclass of its kind.
fn os_error(py: Python<'_>, path: &str, error: &io::Error) -> PyErr {
    let Some(code) = error.raw_os_error() else {
        return PyErr::from(io::Error::new(error.kind(), format!("{path}: {error}")));
    };
    let strerror = py
        .import("os")
        .and_then(|os| os.call_method1("strerror", (code,)))
        .and_then(|strerror| strerror.extract::<String>());
    match strerror {
        Ok(strerror) => PyOSError::new_err((code, strerror, path.to_string())),
        Err(error) => error,
    }
}

/// The key of an identity's text form, as `ddigraph.urn.key` gives it.
#[pyfunction]
fn key(text: &str) -> String {
    ddigraph_core::urn::key(text)
}

/// The `ddigraph_core` module. It runs without the GIL on a free-threaded
/// Python: it holds no state but its exception type, which PyO3 creates
/// once, safely, and [`parse`] reads the file with the GIL released. PyO3
/// has assumed this by default since 0.28; it is stated here as a decision.
#[pymodule(gil_used = false)]
#[pyo3(name = "ddigraph_core")]
fn ddigraph_core_module(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    m.add(
        "UnsupportedFlavorError",
        m.py().get_type::<UnsupportedFlavorError>(),
    )?;
    m.add_function(wrap_pyfunction!(parse, m)?)?;
    m.add_function(wrap_pyfunction!(validate, m)?)?;
    m.add_function(wrap_pyfunction!(key, m)?)?;
    Ok(())
}
