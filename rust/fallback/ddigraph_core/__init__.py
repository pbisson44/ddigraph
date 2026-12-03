"""Stand-in for ddigraph's Rust engine, on a platform with no compiled wheel.

ddigraph reads every file with lxml instead.
"""

raise ModuleNotFoundError(
    "ddigraph-core has no compiled engine for this platform",
    name="ddigraph_core",
)
