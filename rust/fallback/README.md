# ddigraph-core (stand-in)

This wheel stands in for [ddigraph](https://github.com/pbisson44/ddigraph)'s
Rust engine on a platform with no compiled `ddigraph-core` wheel. It holds no
code ddigraph runs: ddigraph sees that the engine is missing and reads every
file with lxml, so installing ddigraph never compiles Rust.

Compiled wheels exist for Linux (x86_64, aarch64), macOS (x86_64, arm64) and
Windows (x64), for CPython 3.12 and later; pip prefers them wherever they fit.
