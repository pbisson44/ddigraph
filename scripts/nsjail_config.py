#!/usr/bin/env python3
"""Write an nsjail config that reads one DDI file with ddigraph_core, in a jail.

nsjail (https://nsjail.dev) runs a program in Linux namespaces with resource
limits. The config this script writes runs ``python -I -c CODE``, where CODE
reads the file with ``ddigraph_core.parse`` and writes ``[chunks, report]`` to
stdout as one MessagePack array. In the jail:

* the file, the interpreter's installation, the package folders of
  ddigraph_core and msgspec (not the rest of their site-packages),
  ``/dev/urandom`` and the system libraries are bound read-only, at the same
  paths, and nothing else of the file system is there;
* the network is a namespace of its own, without even a loopback interface;
* no environment variable is passed;
* rlimits cap the address space, the CPU time and the size of a file written
  (stdout too, when it is a file), and nsjail stops the run at a time limit.

nsjail needs user namespaces, which some containers do not allow. Usage::

    python scripts/nsjail_config.py study.xml --flavor cdi --dataset-id study -o jail.cfg
    nsjail --config jail.cfg > study.msgpack

``msgspec.msgpack.decode(data, type=tuple[list[bytes], bytes])`` reads the
output back: what ``ddigraph_core.parse`` returns.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path, PurePath, PurePosixPath

#: The system libraries the interpreter loads. Not every system has each one.
SYSTEM = ("/lib", "/lib64", "/usr/lib", "/usr/lib64", "/etc/ld.so.cache")

#: Where an interpreter built without the getrandom call reads the random
#: numbers it needs to start. Every Linux has it.
RANDOM = "/dev/urandom"

#: What the jailed interpreter runs, formatted with ``repr`` of each value.
CODE = (
    "import sys; sys.path[:0] = {folders!r}; "
    "import ddigraph_core, msgspec; "
    "chunks, report = ddigraph_core.parse({path!r}, {flavor!r}, dataset_id={dataset_id!r}, "
    "dataset_name={dataset_name!r}, chunk_size={chunk_size!r}, resolve={resolve!r}, "
    "huge_tree={huge_tree!r}, memory_limit={memory_limit!r}); "
    "sys.stdout.buffer.write(msgspec.msgpack.encode([chunks, report]))"
)


def config(
    path: Path,
    *,
    flavor: str,
    dataset_id: str,
    dataset_name: str | None = None,
    chunk_size: int = 200,
    resolve: str = "exact",
    huge_tree: bool = False,
    memory_mb: int = 1024,
    cpu_seconds: int = 60,
    output_mb: int = 1024,
    time_limit: int = 120,
) -> str:
    """Return the nsjail config, in protobuf text format, that reads ``path``.

    Args:
        path: The DDI file. The jail sees it at its absolute path.
        flavor: The flavor to read it as.
        dataset_id: The dataset the nodes belong to.
        dataset_name: A readable name for the Dataset node.
        chunk_size: Nodes per chunk.
        resolve: How versioned references are resolved.
        huge_tree: Lift the engine's size limits.
        memory_mb: The address space the interpreter may use, in MiB.
        cpu_seconds: The CPU time it may use.
        output_mb: The largest file it may write, stdout included, in MiB.
        time_limit: The seconds after which nsjail stops it.

    Raises:
        FileNotFoundError: If ``path`` does not exist.
        ImportError: If ddigraph_core or msgspec is not installed.
    """
    file = path.resolve(strict=True)
    python = Path(sys.executable).resolve()
    modules = [_module("ddigraph_core"), _module("msgspec")]
    code = CODE.format(
        folders=[str(module.parent) for module in dict.fromkeys(modules)],
        path=str(file),
        flavor=flavor,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        resolve=resolve,
        huge_tree=huge_tree,
        memory_limit=memory_mb * 2**20,
    )
    lines = [
        "# Written by scripts/nsjail_config.py: read one DDI file with ddigraph_core.",
        'name: "ddigraph-core"',
        "mode: ONCE",
        'hostname: "ddigraph"',
        'cwd: "/"',
        f"time_limit: {time_limit}",
        "clone_newnet: true",
        "iface_no_lo: true",
        "keep_env: false",
        "rlimit_as_type: VALUE",
        f"rlimit_as: {memory_mb}",
        "rlimit_cpu_type: VALUE",
        f"rlimit_cpu: {cpu_seconds}",
        "rlimit_fsize_type: VALUE",
        f"rlimit_fsize: {output_mb}",
    ]
    bound: list[Path] = []
    for folder in [file, Path(sys.base_prefix).resolve(), python.parent, *modules]:
        if not any(folder.is_relative_to(other) for other in bound):
            bound.append(folder)
            lines += _mount(folder, mandatory=True)
    # Linux paths, whatever system writes the config.
    lines += _mount(PurePosixPath(RANDOM), mandatory=True)
    for library in SYSTEM:
        lines += _mount(PurePosixPath(library), mandatory=False)
    lines += [
        "exec_bin {",
        f"  path: {_quote(str(python))}",
        '  arg: "-I"',
        '  arg: "-c"',
        f"  arg: {_quote(code)}",
        "}",
    ]
    return "\n".join(lines) + "\n"


def _module(module: str) -> Path:
    """Return what the jail binds of ``module``: its package folder, or its file.

    Its parent is the folder ``sys.path`` must hold.

    Raises:
        ImportError: If it does not import: not installed, or ddigraph-core's
            stand-in, which has no compiled engine.
    """
    try:
        spec = importlib.import_module(module).__spec__
    except ImportError as exc:
        raise ImportError(f"{module} is not installed, so the jail cannot read with it") from exc
    if spec is None or spec.origin is None:
        raise ImportError(f"{module} is not installed, so the jail cannot read with it")
    origin = Path(spec.origin).resolve()
    return origin.parent if spec.submodule_search_locations else origin


def _mount(path: PurePath, *, mandatory: bool) -> list[str]:
    """Return the config lines that bind ``path`` read-only at the same path."""
    lines = ["mount {", f"  src: {_quote(str(path))}", f"  dst: {_quote(str(path))}"]
    lines += ["  is_bind: true", "  rw: false"]
    if not mandatory:
        lines.append("  mandatory: false")
    return [*lines, "}"]


def _quote(text: str) -> str:
    """Return ``text`` as a protobuf text-format string, escaped as C escapes it."""
    escaped = "".join(
        f"\\{char}" if char in '"\\' else f"\\{ord(char):03o}" if ord(char) < 32 else char
        for char in text
    )
    return f'"{escaped}"'


def main(argv: list[str] | None = None) -> int:
    """Write the config to ``--output``, or to stdout."""
    parser = argparse.ArgumentParser(
        description="Write an nsjail config that reads one DDI file with ddigraph_core."
    )
    parser.add_argument("path", type=Path, help="the DDI file to read")
    parser.add_argument("--flavor", required=True, help="the flavor to read it as, such as cdi")
    parser.add_argument("--dataset-id", required=True, help="the dataset the nodes belong to")
    parser.add_argument("--dataset-name", help="a readable name for the Dataset node")
    parser.add_argument("--chunk-size", type=int, default=200, help="nodes per chunk")
    parser.add_argument("--resolve", choices=["exact", "latest-declared", "fail"], default="exact")
    parser.add_argument("--huge-tree", action="store_true", help="lift the size limits")
    parser.add_argument("--memory-mb", type=int, default=1024, help="address space, in MiB")
    parser.add_argument("--cpu-seconds", type=int, default=60, help="CPU time")
    parser.add_argument("--output-mb", type=int, default=1024, help="largest output, in MiB")
    parser.add_argument("--time-limit", type=int, default=120, help="seconds before nsjail stops")
    parser.add_argument("-o", "--output", type=Path, help="where to write it (default: stdout)")
    args = parser.parse_args(argv)
    try:
        text = config(
            args.path,
            flavor=args.flavor,
            dataset_id=args.dataset_id,
            dataset_name=args.dataset_name,
            chunk_size=args.chunk_size,
            resolve=args.resolve,
            huge_tree=args.huge_tree,
            memory_mb=args.memory_mb,
            cpu_seconds=args.cpu_seconds,
            output_mb=args.output_mb,
            time_limit=args.time_limit,
        )
    except (ImportError, OSError) as exc:
        parser.error(str(exc))
    if args.output is None:
        sys.stdout.write(text)
    else:
        args.output.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
