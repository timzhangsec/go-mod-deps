import argparse
import contextlib
import os
import sys
from queue import Queue
import json
import pydot

# Add go mod graph file to graph
def add_to_graph(graph, line):
    x = line.strip().split(" ")
    if len(x) < 2:
        return
    # dependencies
    if x[0] not in graph:
        graph[x[0]] = {}
    if "dependencies" not in graph[x[0]]:
        graph[x[0]]["dependencies"] = []
    graph[x[0]]["dependencies"].append(x[1])
    # remove duplicate
    # graph[x[0]]["dependencies"] = list(set(graph[x[0]]["dependencies"]))

    # dependents
    if x[1] not in graph:
        graph[x[1]] = {}
    if "dependents" not in graph[x[1]]:
        graph[x[1]]["dependents"] = []
    graph[x[1]]["dependents"].append(x[0])


def print_graph_flat(graph):
    root_symbol1 = ""
    root_symbol2 = ""
    child_symbol1 = ""
    child_symbol2 = ""
    last_key = next(reversed(graph), None)
    for x in graph:
        if x != last_key:
            root_symbol1 = "├─ "
            root_symbol2 = "│  "
        else:  # Last one
            root_symbol1 = "└─ "
            root_symbol2 = "   "
        print(root_symbol1 + x)

        if "dependencies" in graph[x]:
            child_symbol1 = "├─ "
            child_symbol2 = "│  "
        else:  # Last one
            child_symbol1 = "└─ "
            child_symbol2 = "   "

        if "dependents" in graph[x]:
            print(root_symbol2 + child_symbol1 + "dependents")
            for i in range(len(graph[x]["dependents"]) - 1):
                print(root_symbol2 + child_symbol2 + "├─ " + graph[x]["dependents"][i])
            print(root_symbol2 + child_symbol2 + "└─ " + graph[x]["dependents"][len(graph[x]["dependents"]) - 1])
            if "dependencies" in graph[x]:
                print(root_symbol2 + child_symbol2)

        if "dependencies" in graph[x]:
            print(root_symbol2 + "└─ dependencies")
            for i in range(len(graph[x]["dependencies"]) - 1):
                print(root_symbol2 + "   " + "├─ " + graph[x]["dependencies"][i])
            print(root_symbol2 + "   " + "└─ " + graph[x]["dependencies"][len(graph[x]["dependencies"]) - 1])
        print(root_symbol2)


def add_to_dotgraph(dg, line):
    x = line.strip().split(" ")
    if len(x) < 2:
        return
    dg.add_edge(pydot.Edge(x[0], x[1]))


def bfs(node, graph, dotgraph):
    vSet = set()  # visited nodes set
    if node is None:
        return
    queue = Queue()
    nodeSet = set()
    queue.put(node)
    nodeSet.add(node)
    while not queue.empty():
        cur = queue.get()  # Get one element
        vSet.add(cur)
        if "dependents" not in graph[cur]:  # Continue if cur has no dependents
            continue
        for next in graph[cur]["dependents"]:  # Visit its adjacent nodes
            add_to_dotgraph(dotgraph, next + " " + cur)
            if next not in nodeSet:  # If the adjacent nodes are not in queue the add it
                nodeSet.add(next)
                queue.put(next)
    return vSet


def create_subgraph(graph, vset):
    subgraph = {}
    for x in graph:
        if x not in vset:
            continue
        subgraph[x] = {}
        if "dependents" in graph[x]:
            for d in graph[x]["dependents"]:
                if d not in vset:
                    continue
                if "dependents" not in subgraph[x]:
                    subgraph[x]["dependents"] = []
                subgraph[x]["dependents"].append(d)
        if "dependencies" in graph[x]:
            for d in graph[x]["dependencies"]:
                if d not in vset:
                    continue
                if "dependencies" not in subgraph[x]:
                    subgraph[x]["dependencies"] = []
                subgraph[x]["dependencies"].append(d)
    return subgraph


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        prog='gomoddeps',
        description='Convert <go mod graph> output to a flat dependency tree, json, dot, png, svg file, and find all dependency paths to the input package.',
        epilog='See <https://github.com/zhangxd926/go-mod-deps> for the full manual.')

    parser.add_argument('packagename', nargs='?',
                        help="the package you want to search, it must exists in <go mod graph> output")  # positional argument
    parser.add_argument('-i', '--inputfile',
                        help="the file that created by <go mod graph> command")  # option that takes a value
    parser.add_argument('-t', '--type', choices=['txt', 'json', 'dot', 'png', 'svg'],
                        help="output file type")  # option that takes a value
    parser.add_argument('-o', '--outputfile')  # option that takes a value
    parser.add_argument('-v', '--verbose', action='store_true')  # on/off flag
    parser.add_argument('--version', action='version', version='%(prog)s 0.1')

    args = parser.parse_args()
    if args.verbose:
        print("packagename:", args.packagename, "inputfile:", args.inputfile, "filetype:", args.type, "outputfile:",
              args.outputfile, "verbose:",
              args.verbose)

    gGraph = {}
    dotgraph = pydot.Dot('gomodgraph', graph_type='digraph', bgcolor='azure')
    dotgraph.set_node_defaults(shape="box", style="rounded")
    if args.inputfile is not None:
        if os.path.isfile(args.inputfile):
            if args.verbose:
                print("Reading file:", args.inputfile)
            with open(args.inputfile) as fp:
                Lines = fp.readlines()
                for line in Lines:
                    add_to_graph(gGraph, line)
                    add_to_dotgraph(dotgraph, line)
        else:
            sys.stderr.write(args.inputfile + " doesn't exist!\n")
            sys.exit(1)
    else:  # read stdin
        for line in sys.stdin:
            # print(line.strip())
            if 'q' == line.rstrip():
                break
            add_to_graph(gGraph, line)
            add_to_dotgraph(dotgraph, line)
    if args.verbose:
        print("Graph length:", len(gGraph))

    # No package provided: use the whole graph. Otherwise: the sub-graph of
    # every package that (transitively) depends on the requested package.
    if args.packagename is None:
        out_graph = gGraph
        out_dotgraph = dotgraph
    else:
        if args.packagename not in gGraph:
            sys.stderr.write(args.packagename + " doesn't exist!\n")
            sys.exit(1)
        out_dotgraph = pydot.Dot('gomodgraph_subset', graph_type='digraph', bgcolor='azure')
        out_dotgraph.set_node_defaults(shape="box", style="rounded")
        visited = bfs(args.packagename, gGraph, out_dotgraph)
        out_graph = create_subgraph(gGraph, visited)
        if args.verbose:
            print("Number of nodes that access the input package:", len(visited))

    if args.type == "json":
        json_object = json.dumps(out_graph, indent=4, allow_nan=False)
        if args.outputfile is None:
            print(json_object)
        else:
            with open(args.outputfile, 'w') as f:
                print(json_object, file=f)
    elif args.type == "dot":
        dot_text = out_dotgraph.to_string()
        if args.outputfile is None:
            print(dot_text)
        else:
            with open(args.outputfile, 'w') as f:
                print(dot_text, file=f)
    elif args.type == "png":
        if args.outputfile is None:
            sys.stderr.write("Please provide the png output file name!\n")
            sys.exit(1)
        print("Creating png file ...")
        out_dotgraph.write_png(args.outputfile)
        print("Done!")
    elif args.type == "svg":
        if args.outputfile is None:
            sys.stderr.write("Please provide the svg output file name!\n")
            sys.exit(1)
        print("Creating svg file ...")
        out_dotgraph.write_svg(args.outputfile)
        print("Done!")
    else:
        if args.outputfile is None:
            print_graph_flat(out_graph)
        else:
            with open(args.outputfile, 'w') as f, contextlib.redirect_stdout(f):
                print_graph_flat(out_graph)
