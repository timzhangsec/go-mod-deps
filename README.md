# go-mod-deps

A small tool to trace every path in `go mod graph` output that leads to one
package, and render that sub-graph as a text tree, JSON, DOT, PNG, or SVG.

`go mod graph` prints every declared module-to-module edge, which is hard
to read when you only care about one package. Given a `module@version`
from the graph, `gomoddeps.py` extracts the sub-graph of everything that
(transitively) depends on it — useful when:

- checking what a version bump, replacement, or removal of an indirect
  dependency would affect, beyond the single shortest chain that
  `go mod why` reports;
- showing a team all the paths that pull in a package you want to upgrade
  or drop;
- quickly filtering `go mod graph` output into a sub-graph JSON/DOT/SVG
  for ad-hoc script processing.

## Limitations

This tool only reshapes `go mod graph` output; it does not add information
that is not already there:

- The module graph includes test-only dependencies and versions that
  minimal version selection may have superseded, so it is **not** a list
  of the packages actually compiled into a binary. Do not use it as an
  SBOM or as vulnerability-reachability evidence — it will over-report.
  For those jobs use `govulncheck` for vulnerabilities and an SBOM
  generator such as Syft or cyclonedx-gomod (built from the binary or
  `go list -m all`). For the shortest "why is this package here" chain,
  use `go mod why -m`.
- Without a package argument the tool renders the whole graph. That is
  only human-readable for small graphs; for large projects (the Prometheus
  example below has 890 modules) use the single-package sub-graph instead.
- The package argument must match a `module@version` string in the graph
  exactly.

## Requirements

- Python 3
- [`pydot`](https://pypi.org/project/pydot/) (see `requirements.txt`)
- [Graphviz](https://graphviz.org/) — only needed for `-t png` / `-t svg`
  output (e.g. `brew install graphviz` or `apt install graphviz`)

## Install

```sh
make install
# or: python3 -m pip install -r requirements.txt
```

## Usage

Input is either a file holding `go mod graph` output (`-i`) or standard
input. Output goes to standard output unless `-o` names a file. `-o` is
required for `-t png` and `-t svg`.

```sh
# Save the graph of a Go project
go mod graph > graph.txt

# Sub-graph for one package (the main use case): flat tree, JSON, or picture
python3 gomoddeps.py github.com/foo/bar@v1.2.3 -i graph.txt
python3 gomoddeps.py github.com/foo/bar@v1.2.3 -i graph.txt -t json -o subset.json
python3 gomoddeps.py github.com/foo/bar@v1.2.3 -i graph.txt -t png -o subset.png

# Whole graph (only practical for small graphs; see Limitations)
python3 gomoddeps.py -i graph.txt
go mod graph | python3 gomoddeps.py -t json -o deps.json
go mod graph | python3 gomoddeps.py -t svg -o deps.svg
```

| Argument | Description |
| --- | --- |
| `packagename` (optional) | Package (`module@version`, as it appears in `go mod graph` output) to search for; restricts output to its transitive dependents |
| `-i`, `--inputfile` | File created by the `go mod graph` command; reads standard input if omitted |
| `-t`, `--type` | Output type: `txt` (default), `json`, `dot`, `png`, `svg` |
| `-o`, `--outputfile` | Output file name; required for `png` and `svg` |
| `-v`, `--verbose` | Print extra progress information |
| `--version` | Print the version and exit |

On error — the input file does not exist, the requested package is not in
the graph, or `png`/`svg` output has no `-o` file — the tool prints a
message to standard error and exits with a non-zero status, so shell
scripts can detect the failure.

## Examples

`examples/prometheus/go.mod` is a snapshot of the upstream Prometheus
`go.mod` (main branch), kept as a large real-world fixture for manual
testing (890 modules / 2,478 graph edges when snapshotted). This needs Go,
Graphviz and network access:

```sh
make example
# another package from the graph, or your own project
make example PKG=github.com/foo/bar@v1.2.3 GOMOD=/path/to/go.mod
```

It runs `go mod graph` on a copy of `go.mod` and writes to `build/`:

- `graph.txt`: the raw `go mod graph` output
- `package.dot`, `package.svg`: the sub-graph of paths leading to `PKG`
  (the useful output at this size)
- `all.dot`, `all.svg`: the whole graph — generated, but with 890 modules /
  2,478 edges it is not human-readable

## Makefile

```sh
make install   # install Python dependencies
make test      # run the unit tests
make example   # go.mod -> graph -> dot and svg (see Examples)
make push MSG="Fix subgraph output"   # commit all changes and push
make clean     # remove __pycache__ and build/
```

## Example outputs

Generated from `examples/prometheus/go.mod` via `make example` for
`github.com/prometheus/common@v0.74.0`.

### Dependency tree

```text
├─ github.com/prometheus/prometheus
│  └─ dependencies
│     ├─ github.com/prometheus/common@v0.74.0
│     └─ github.com/prometheus/exporter-toolkit@v0.21.0
│
├─ github.com/prometheus/common@v0.74.0
│  └─ dependents
│     ├─ github.com/prometheus/prometheus
│     └─ github.com/prometheus/exporter-toolkit@v0.21.0
│
└─ github.com/prometheus/exporter-toolkit@v0.21.0
   ├─ dependents
   │  └─ github.com/prometheus/prometheus
   │
   └─ dependencies
      └─ github.com/prometheus/common@v0.74.0
```

### Dependency tree in JSON

```json
{
    "github.com/prometheus/prometheus": {
        "dependencies": [
            "github.com/prometheus/common@v0.74.0",
            "github.com/prometheus/exporter-toolkit@v0.21.0"
        ]
    },
    "github.com/prometheus/common@v0.74.0": {
        "dependents": [
            "github.com/prometheus/prometheus",
            "github.com/prometheus/exporter-toolkit@v0.21.0"
        ]
    },
    "github.com/prometheus/exporter-toolkit@v0.21.0": {
        "dependents": [
            "github.com/prometheus/prometheus"
        ],
        "dependencies": [
            "github.com/prometheus/common@v0.74.0"
        ]
    }
}
```

### Dependency tree in DOT

```dot
digraph gomodgraph_subset {
bgcolor=azure;
node [shape=box, style=rounded];
"github.com/prometheus/prometheus" -> "github.com/prometheus/common@v0.74.0";
"github.com/prometheus/exporter-toolkit@v0.21.0" -> "github.com/prometheus/common@v0.74.0";
"github.com/prometheus/prometheus" -> "github.com/prometheus/exporter-toolkit@v0.21.0";
}
```

### Subset diagram (`package.svg`)

![Prometheus common subset diagram](./images/prometheus_package.svg)

### Full dependency graph (`all.svg`, for scale only)

Generated from the same Prometheus graph (2,478 edges). At this size the
full graph is not human-readable — use the single-package sub-graph above.

![Prometheus full dependency graph](./images/prometheus_all.svg)

### CLI help

```text
usage: gomoddeps [-h] [-i INPUTFILE] [-t {txt,json,dot,png,svg}]
                 [-o OUTPUTFILE] [-v] [--version]
                 [packagename]

Convert <go mod graph> output to a flat dependency tree, json, dot, png, svg
file, and find all dependency paths to the input package.

positional arguments:
  packagename           the package you want to search, it must exists in <go
                        mod graph> output

options:
  -h, --help            show this help message and exit
  -i INPUTFILE, --inputfile INPUTFILE
                        the file that created by <go mod graph> command
  -t {txt,json,dot,png,svg}, --type {txt,json,dot,png,svg}
                        output file type
  -o OUTPUTFILE, --outputfile OUTPUTFILE
  -v, --verbose
  --version             show program's version number and exit
```
