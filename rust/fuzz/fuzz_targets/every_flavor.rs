//! Fuzz every frontend of the engine with the same bytes.

#![no_main]

use libfuzzer_sys::fuzz_target;

fuzz_target!(|data: &[u8]| ddigraph_core_fuzz::parse_as(data, &ddigraph_core_fuzz::FLAVORS));
