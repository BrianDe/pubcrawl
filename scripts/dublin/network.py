"""Build the Dublin street graph and the nearby-venue links used to suggest a crawl."""
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import osmium
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra, minimum_spanning_tree
from scipy.spatial import cKDTree, Delaunay

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from generate_network import WalkingWays, FOOT, STREETS


def write_json(path, obj):
    path.write_text(json.dumps(obj, separators=(',', ':'), ensure_ascii=False))


def run(pbf, input_file, directory, bounds, scale):
    west, south, east, north = bounds
    out = Path(directory)
    out.mkdir(parents=True, exist_ok=True)
    streets = WalkingWays()
    source = osmium.FileProcessor(pbf).with_locations().with_filter(osmium.filter.KeyFilter('highway','foot','barrier','access','locked'))
    for obj in source:
        if obj.is_node():
            # The existing London node handler also checks London bounds; screen barriers here.
            t = obj.tags
            if t.get('foot', t.get('access','')) in {'no','private','permit','customers','delivery','agricultural','forestry','destination','use_sidepath'} or t.get('locked')=='yes' or t.get('barrier') in {'wall','fence','block','retaining_wall','debris'}:
                streets.forbidden.add(obj.id)
        elif obj.is_way() and obj.tags.get('highway') in FOOT|STREETS|{'cycleway'}:
            for n in obj.nodes:
                if not n.location.valid(): continue
                lon, lat = n.lon, n.lat
                if west-.007<lon<east+.007 and south-.005<lat<north+.005:
                    streets.nodes[n.ref] = (lon, lat)
            streets.way(obj)
    ids = sorted({n for edge in streets.segments for n in edge})
    index = {v:i for i,v in enumerate(ids)}
    coords = np.array([streets.nodes[v] for v in ids])
    pairs = np.array([(index[a],index[b]) for a,b in streets.segments], dtype=np.int32)
    factors = np.array([factor for factor,name in streets.segments.values()])
    lengths = np.linalg.norm((coords[pairs[:,0]]-coords[pairs[:,1]])*scale, axis=1)
    weights = np.maximum(1,np.rint(lengths*factors*100))
    names = [''] + sorted({name for factor,name in streets.segments.values()}-{''})
    name_index = {n:i for i,n in enumerate(names)}
    label = np.array([name_index[n] for f,n in streets.segments.values()])
    del streets, ids, index
    a,b = pairs.T
    matrix = coo_matrix((np.tile(weights,2), (np.r_[a,b],np.r_[b,a])), shape=(len(coords),len(coords))).tocsr()
    _, comp = connected_components(matrix)
    main = np.flatnonzero(comp==np.argmax(np.bincount(comp)))
    tree = cKDTree(coords[main]*scale)
    pubs, snaps, excluded = [], [], []
    for pub in json.loads(Path(input_file).read_text()):
        distance, nearest = tree.query(np.array([pub['lon'],pub['lat']])*scale)
        if distance>90:
            excluded.append((pub['name'], round(distance)))
            continue
        pubs.append(pub)
        snaps.append(main[nearest])
    snaps = np.asarray(snaps)
    print('Venues',len(pubs),'unreachable',excluded,'street vertices',len(coords),flush=True)
    # Store the union of actual shortest paths. Tracing each shortest-path tree once
    # keeps both the downloadable graph and later mobile route edits small.
    retained = set()
    costs = np.zeros((len(snaps), len(snaps)))
    for i,start in enumerate(snaps):
        d, previous = dijkstra(matrix, indices=start, return_predecessors=True)
        costs[i] = d[snaps]
        traced = {int(start)}
        for node in snaps[i+1:]:
            node = int(node)
            while node not in traced:
                parent = int(previous[node])
                if parent<0: raise ValueError('Disconnected venue')
                retained.add((min(node,parent), max(node,parent)))
                traced.add(node)
                node = parent
        if i%200==0: print('Routed',i,'of',len(snaps),flush=True)
    vertices = sorted(set(snaps).union(n for edge in retained for n in edge))
    local = {n:i for i,n in enumerate(vertices)}
    segments = [[local[a],local[b],int(w),int(name)] for (a,b),w,name in zip(pairs,weights,label) if (a,b) in retained]
    graph = dict(nodes=np.rint(coords[vertices]*1e6).astype(int).tolist(), scale=1000000,
                 names=names, edges=segments, snaps={p['id']:local[n] for p,n in zip(pubs,snaps)})
    raw = json.dumps(graph,separators=(',',':'),ensure_ascii=False).encode()
    (out/'streets.json.gz').write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
    # Connect the local walking neighbours, fill gaps between neighbourhoods,
    # and retain a spanning tree. Distances and ordering use the walking network.
    links = set()
    def link(i,j):
        if i!=j: links.add(tuple(sorted((int(i),int(j)))))
    for i,row in enumerate(costs):
        for j in np.argsort(row,kind='stable')[:7]: link(i,j)
    xy = np.asarray([[p['lon'],p['lat']] for p in pubs])*scale
    for face in Delaunay(xy).simplices:
        for i,j in zip(face,np.roll(face,1)):
            if costs[i,j]<210000 and costs[i,j]<max(40000,np.linalg.norm(xy[i]-xy[j])*250): link(i,j)
    nonzero_costs = np.maximum(costs,1)
    for i,j in zip(*minimum_spanning_tree(nonzero_costs).nonzero()): link(i,j)
    legs = [[pubs[i]['id'],pubs[j]['id'],max(1,round(costs[i,j]/100))] for i,j in sorted(links)]
    write_json(out/'atlas.json',dict(pubs=pubs,links=legs))
    print(len(vertices),'retained nodes',len(segments),'edges',len(links),'venue links',flush=True)


if __name__=='__main__':
    from venues import WEST, SOUTH, EAST, NORTH, SCALE
    run(*sys.argv[1:], (WEST, SOUTH, EAST, NORTH), SCALE)
