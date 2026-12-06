//! Fuzz the DDI-Lifecycle frontend: 3.x FragmentInstance files and the
//! experimental 4.0.

#![no_main]

use libfuzzer_sys::fuzz_target;

fuzz_target!(|data: &[u8]| ddigraph_core_fuzz::parse_as(data, &["lifecycle", "lifecycle4"]));
