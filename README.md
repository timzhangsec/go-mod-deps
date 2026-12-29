# go-mod-deps

Convert `go mod graph` output into a flat dependency tree, JSON, DOT, PNG,
or SVG, and optionally narrow the result to the sub-graph of every package
that (transitively) depends on one given package.

The `go mod graph` output shows the full dependency relationships of a Go
project, but it is hard to read and hard to feed into downstream pipelines.
`gomoddeps.py` makes it usable in three ways:

- a flat, human-readable dependency tree for quick inspection;
- JSON for scripts and SBOM / supply-chain pipelines — when a package turns
  out to be vulnerable or unmaintained, look up its `dependents` to find
  everything that should be upgraded;
- DOT/PNG/SVG pictures to see the whole graph, or just the paths leading
  to one package of interest.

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

# Flat dependency tree (default output)
python3 gomoddeps.py -i graph.txt

# JSON to stdout, or to a file for downstream pipelines
go mod graph | python3 gomoddeps.py -t json
go mod graph | python3 gomoddeps.py -t json -o deps.json

# Only the sub-graph of packages that depend on one package
python3 gomoddeps.py github.com/foo/bar@v1.2.3 -i graph.txt -t json -o subset.json

# Pictures
go mod graph | python3 gomoddeps.py -t dot -o deps.dot
go mod graph | python3 gomoddeps.py -t png -o deps.png
go mod graph | python3 gomoddeps.py -t svg -o deps.svg
python3 gomoddeps.py github.com/foo/bar@v1.2.3 -i graph.txt -t png -o subset.png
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
message to standard error and exits with a non-zero status, so it is safe
to use in scripts and CI pipelines.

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
- `all.dot`, `all.svg`: the whole graph
- `package.dot`, `package.svg`: only the paths leading to `PKG`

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

### Full dependency graph (`all.svg`)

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
