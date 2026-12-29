import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pydot

import gomoddeps

SCRIPT = Path(__file__).parent / "gomoddeps.py"
# A depends on B, B depends on C, D depends on B.
CHAIN = "A B\nB C\nD B\n"


def build_graph():
    graph = {}
    for line in CHAIN.splitlines():
        gomoddeps.add_to_graph(graph, line)
    return graph


class GraphTest(unittest.TestCase):
    def test_add_to_graph_records_both_directions(self):
        graph = build_graph()
        self.assertEqual(graph["B"]["dependencies"], ["C"])
        self.assertEqual(graph["B"]["dependents"], ["A", "D"])

    def test_create_subgraph_keeps_dependencies_of_intermediate_nodes(self):
        graph = build_graph()
        dot = pydot.Dot(graph_type="digraph")
        vset = gomoddeps.bfs("C", graph, dot)
        subgraph = gomoddeps.create_subgraph(graph, vset)
        # B is a middle node: it must keep both dependents and dependencies.
        self.assertEqual(subgraph["B"]["dependents"], ["A", "D"])
        self.assertEqual(subgraph["B"]["dependencies"], ["C"])


class CliTest(unittest.TestCase):
    def run_cli(self, *args, stdin=""):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            input=stdin, capture_output=True, text=True, timeout=30,
        )

    def test_missing_input_file_exits_nonzero(self):
        result = self.run_cli("-i", "/nonexistent/go.mod.graph", "-t", "json")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("doesn't exist", result.stderr)

    def test_unknown_package_exits_nonzero(self):
        result = self.run_cli("nope@v1", stdin=CHAIN)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("doesn't exist", result.stderr)

    def test_png_without_output_file_exits_nonzero(self):
        result = self.run_cli("-t", "png", stdin=CHAIN)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("png output file", result.stderr)

    def test_json_written_to_output_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "deps.json"
            result = self.run_cli("-t", "json", "-o", str(out), stdin=CHAIN)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(out.read_text())
        self.assertEqual(data["B"]["dependents"], ["A", "D"])

    def test_subgraph_json_keeps_intermediate_dependencies(self):
        result = self.run_cli("C", "-t", "json", stdin=CHAIN)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["B"]["dependencies"], ["C"])


if __name__ == "__main__":
    unittest.main()
