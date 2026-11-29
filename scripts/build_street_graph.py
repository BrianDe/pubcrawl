"""Build a static walking network from the app's landmarks and a Greater London OSM extract.

Usage: python build_street_graph.py <checkout> <greater-london.osm.pbf> <output.json>
Requires Node.js plus the Python dependencies used by scripts/generate_network.py.
Coordinates are [longitude, latitude] in millionths of a degree. Each edge is bidirectional
and stores [fromVertex, toVertex, pedestrianCostCentimetres, streetNameIndex]. 'snaps' maps
pub IDs to vertices on the public network. For walk lengths, measure the geometry in metres.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.sparse.csgraph import dijkstra


def venues_from_checkout(checkout):
    script = """
const path = require('node:path');
global.window = {};
for (const filename of ['places.js', 'expanded.js']) {
  require(path.join(process.argv[1], 'dist', filename));
}
process.stdout.write(JSON.stringify([...window.PUBS, ...window.EXTRA_PUBS]));
"""
    raw = subprocess.check_output(["node", "-e", script, str(checkout)], text=True)
    pubs = json.loads(raw)
    if len(set(p["id"] for p in pubs)) != len(pubs):
        raise ValueError("Duplicate venue IDs")
    return pubs


def build(checkout, pbf, output):
    sys.path.insert(0, str(checkout / "scripts"))
    from generate_network import DEGREES, attach_pubs, graph, read_graph

    pubs = venues_from_checkout(checkout)
    xy, full_edges = read_graph(str(pbf))
    included, snaps, xy, _ = attach_pubs(pubs, xy, full_edges)
    if len(included) != len(pubs):
        raise ValueError("Some app venues could not be snapped to the pedestrian network")
    matrix = graph(full_edges, xy)
    # Use the exact integer costs the browser will use, including in paths with very short edges.
    matrix.data = np.maximum(1, np.rint(matrix.data * 100))
    roots = np.unique(snaps)
    retained = set()
    all_distances = np.empty((len(roots), len(roots)), dtype=np.int64)
    for root_index, root in enumerate(roots):
        distance, predecessor = dijkstra(matrix, indices=root, return_predecessors=True)
        if not np.isfinite(distance[roots]).all():
            raise ValueError("Disconnected pub access points")
        all_distances[root_index] = distance[roots].astype(np.int64)
        # Add each branch of this shortest-path tree only once, stopping at a branch
        # already followed to the source. Every retained edge is a mapped walking segment.
        traced = {int(root)}
        for other in roots[root_index + 1:]:
            n = int(other)
            while n not in traced:
                parent = int(predecessor[n])
                if parent < 0:
                    raise ValueError("Missing predecessor in a connected component")
                retained.add((min(n, parent), max(n, parent)))
                traced.add(n)
                n = parent

    vertices = sorted({v for edge in retained for v in edge}.union(roots))
    lookup = {v: i for i, v in enumerate(vertices)}
    coords = np.rint(xy[vertices] / DEGREES * 1_000_000).astype(np.int64).tolist()
    names = [""] + sorted({full_edges[p][1] for p in retained} - {""})
    name_index = {s: i for i, s in enumerate(names)}
    edges = []
    for a, b in sorted(retained):
        factor, name = full_edges[a, b]
        length = max(0.01, float(np.linalg.norm(xy[a]-xy[b])))
        cost = max(1, int(round(length * factor * 100)))
        edges.append([lookup[a], lookup[b], cost, name_index[name]])

    # Check the trimmed graph preserves exact pedestrian-preference cost for all pub pairs.
    from scipy.sparse import coo_matrix
    edge_array = np.asarray(edges, dtype=np.int64)
    starts, ends, costs = edge_array[:, 0], edge_array[:, 1], edge_array[:, 2]
    reduced = coo_matrix((np.r_[costs, costs], (np.r_[starts, ends], np.r_[ends, starts])),
                         shape=(len(vertices), len(vertices))).tocsr()
    mapped_roots = np.asarray([lookup[r] for r in roots])
    for i, r in enumerate(mapped_roots):
        assert np.array_equal(dijkstra(reduced, indices=r)[mapped_roots], all_distances[i]), "Trimming changed an optimal route"
    result = {
        "scale": 1_000_000, "nodes": coords, "edges": edges, "names": names,
        "snaps": {p["id"]: lookup[n] for p, n in zip(included, snaps)}
    }
    output.write_text(json.dumps(result, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"{len(included)} pubs, {len(roots)} distinct access nodes, {len(vertices)} route vertices, "
          f"{len(edges)} edges, {len(names)} street names, {output.stat().st_size:,} bytes. "
          "All shortest-path costs match the untrimmed network.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("pbf", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.checkout.resolve(), args.pbf, args.output)
