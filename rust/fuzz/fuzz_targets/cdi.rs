//! Fuzz the DDI-CDI frontend: DDI-CDI 1.0 and the experimental 1.1.

#![no_main]

use libfuzzer_sys::fuzz_target;

fuzz_target!(|data: &[u8]| ddigraph_core_fuzz::parse_as(data, &["cdi", "cdi11"]));
