//! What the cargo-fuzz targets share: read the fuzzer's bytes as DDI files.
//!
//! A panic, a hang or a run out of memory is a bug of the engine. A result
//! or an error is fine: the engine must refuse what it cannot read, never
//! crash on it.

use std::path::Path;

use ddigraph_core::{Options, Resolve};

/// Every flavor the engine knows, as `ddigraph.ir.parse` names them.
pub const FLAVORS: [&str; 5] = ["codebook", "lifecycle", "lifecycle4", "cdi", "cdi11"];

/// The resolve modes of `ddigraph.ir.Resolve`.
const RESOLVES: [Resolve; 3] = [Resolve::Exact, Resolve::LatestDeclared, Resolve::Fail];

/// Parse `data` as each of `flavors`, under each resolve mode, at one node
/// per chunk, with the default safety limits; any result or error is fine.
pub fn parse_as(data: &[u8], flavors: &[&str]) {
    for flavor in flavors {
        for resolve in RESOLVES {
            let options = Options {
                dataset_id: "fuzz".to_string(),
                dataset_name: None,
                chunk_size: 1,
                resolve,
                huge_tree: false,
                memory_limit: 256 << 20,
            };
            let _ =
                ddigraph_core::parse_bytes(data.to_vec(), Path::new("fuzz.xml"), flavor, &options);
        }
    }
}
