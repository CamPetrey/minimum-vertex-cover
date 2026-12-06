"""Independent, certified test graphs and optional open PACE instances."""

from dataclasses import dataclass
import json
from pathlib import Path
from random import Random

from course.common.graph import Graph
from course.common.graph_io import read_graph

from .training import exact_targets, synthetic_graphs


@dataclass(frozen=True)
class Case:
    name: str
    group: str
    family: str
    graph: Graph
    reference: int
    reference_kind: str = "optimum"


def _bipartite(size: int, seed: int, degree: int) -> tuple[Graph, int]:
    rng = Random(seed)
    vertices = list(range(size))
    rng.shuffle(vertices)
    k = rng.randrange(size // 3, size // 2 + 1)
    left, right = vertices[:k], vertices[k:]
    # The left side covers every edge; the first k edges form a matching.
    edges = set(zip(left, right))
    for vertex in right:
        edges.update((neighbor, vertex) for neighbor in rng.sample(left, degree))
    return Graph.from_edges(size, edges), k


def _connected_cliques(size: int, seed: int, degree: int) -> tuple[Graph, int]:
    rng = Random(seed)
    vertices = list(range(size))
    rng.shuffle(vertices)
    edges = set()
    cover = []
    block_index = {}
    previous_representative = None
    offset = 0
    blocks = 0
    while offset < size:
        block_size = min(rng.randrange(3, 8), size - offset)
        block = vertices[offset:offset + block_size]
        blocks += 1
        block_index.update((vertex, blocks) for vertex in block)
        for i, u in enumerate(block):
            for v in block[i + 1:]:
                edges.add(tuple(sorted((u, v))))
        cover.extend(block[:-1])
        representative = block[0]
        if previous_representative is not None:
            edges.add(tuple(sorted((previous_representative, representative))))
        previous_representative = representative
        offset += block_size
    # Every extra edge touches the planted cover. The vertex-disjoint cliques
    # certify that every cover must still include at least size - blocks vertices.
    for u in cover:
        for v in rng.sample(vertices, degree):
            if block_index[u] != block_index[v]:
                edges.add(tuple(sorted((u, v))))
    return Graph.from_edges(size, edges), size - blocks


def known_cases(seed: int, *, repetitions: int) -> list[Case]:
    cases = []
    for band, (low, high) in enumerate(((10, 14), (15, 19), (23, 27))):
        graphs = synthetic_graphs(6, low, high, seed=seed + band)
        for index, graph in enumerate(graphs):
            optimum, _ = exact_targets(graph)
            family = ("tree", "bipartite", "general random")[index % 3]
            cases.append(Case(f"small-{band}-{index}", "small", family, graph, optimum))
    families = (("planted bipartite", _bipartite), ("connected cliques", _connected_cliques))
    for group, sizes in (("medium", (120, 240, 360)), ("large", (600, 1800, 5000))):
        for size in sizes:
            for name, create in families:
                for repeat in range(repetitions):
                    degree = 4 + 8 * repeat + sizes.index(size)
                    graph, optimum = create(size, seed + size + repeat, degree)
                    cases.append(Case(f"{group}-{size}-{name}-{repeat}", group, name, graph, optimum))
    return cases


def open_cases(benchmark_root: Path) -> list[Case]:
    manifest = json.loads((benchmark_root / "manifest.json").read_text(encoding="utf-8"))
    selected = {"pace2019_vc_085", "pace2019_vc_169", "pace2019_vc_175", "pace2019_vc_195"}
    cases = []
    for item in manifest["suites"]["challenge_open"]:
        if item["id"] not in selected:
            continue
        path = benchmark_root / item["file"]
        if not path.is_file():
            continue
        graph = read_graph(path)
        matched = set()
        for u, v in graph.edges:
            if u not in matched and v not in matched:
                matched.update((u, v))
        cases.append(Case(item["id"], "open", "PACE 2019", graph, len(matched) // 2,
                          "greedy matching lower bound"))
    return cases
