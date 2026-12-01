"""Build Pubways walking assets from the NYC DCP LION roadbed geodatabase.

Usage: /usr/bin/python3 scripts/nyc/network.py lion/lion.gdb venues.json dist/nyc
Requires GDAL's Python bindings, pyproj, NumPy, and SciPy.
"""
import argparse
from collections import defaultdict
import gzip
import json
import math
import re
from pathlib import Path

import numpy as np
from osgeo import ogr
from pyproj import Transformer
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree


# LION distances and simplify tolerance are in New York State Plane US feet.
METRES_PER_FOOT = 1200 / 3937
SCALE = 1_000_000
TO_LOCAL = Transformer.from_crs(4326, 2263, always_xy=True)
TO_GEO = Transformer.from_crs(2263, 4326, always_xy=True)


def load_roads(database):
    ogr.UseExceptions()
    source = ogr.Open(str(database))
    streets = source.GetLayerByName('lion')
    fields = {field: streets.GetLayerDefn().GetFieldIndex(field) for field in (
        'Street', 'NodeIDFrom', 'NodeIDTo', 'NodeLevelF', 'NodeLevelT', 'RW_TYPE', 'TrafDir'
    )}
    coords, names, junctions, edges = [], {}, {}, {}
    # Use physical street features: no paper streets, railways, private streets,
    # car-only roadways, ferry lines, or generic representations of divided roads.
    streets.SetAttributeFilter(
        "Status = '2' AND FeatureTyp IN ('0','A','C','W') "
        "AND (NonPed IS NULL OR NonPed <> 'V') AND RB_Layer IN ('B','R','N')"
    )

    def vertex(xy):
        coords.append(xy[:2])
        return len(coords)-1

    def junction(feature, end, xy):
        # Some NYC bridges and streets occupy the same horizontal node at
        # distinct levels. Only join node/level pairs supplied by the City.
        key = (feature.GetFieldAsString(fields['NodeID'+end]), feature.GetFieldAsString(fields['NodeLevel'+end[0]]))
        if key not in junctions:
            junctions[key] = vertex(xy)
        return junctions[key]

    for f in streets:
        rw_type = (f.GetFieldAsString(fields['RW_TYPE']) or '').strip()
        pedestrian = f.GetFieldAsString(fields['TrafDir']) == 'P'
        if rw_type not in {'1','3','4','5','6','7','10'} and not (pedestrian and rw_type == '9'):
            continue
        geom = f.GetGeometryRef()
        if geom.GetGeometryCount() == 1:
            geom = geom.GetGeometryRef(0)
        if geom.GetGeometryName() not in {'LINESTRING','COMPOUNDCURVE','CIRCULARSTRING'}:
            continue
        line = geom.GetLinearGeometry().Simplify(6.0)
        points = line.GetPoints()
        if len(points) < 2:
            continue
        name = (f.GetFieldAsString(fields['Street']) or '').strip().title()
        label = names.setdefault(name,len(names))
        start = junction(f, 'From', points[0])
        end = junction(f, 'To', points[-1])
        nodes = [start, *(vertex(p) for p in points[1:-1]), end]
        for a, b in zip(nodes,nodes[1:]):
            if a != b:
                edges[tuple(sorted((a,b)))] = label
    if not edges:
        raise ValueError('No walkable LION roadbeds found')
    return np.array(coords), list(names), edges


def sparse_graph(coords, pairs):
    a, b = pairs.T
    lengths = np.maximum(1, np.rint(np.linalg.norm(coords[a]-coords[b],axis=1)*METRES_PER_FOOT*100))
    weights = lengths.astype(np.int32)
    graph = coo_matrix((np.tile(weights,2),(np.r_[a,b],np.r_[b,a])), shape=(len(coords),len(coords))).tocsr()
    return graph, weights


def street_key(text):
    # Match address-fronting streets in NYC's numbered and hyphenated grids.
    text = re.sub(r'(?<=\d)(?:st|nd|rd|th)\b', '', text.lower())
    words = re.findall(r'[a-z0-9]+', text)
    abbreviations = {'avenue':'ave', 'street':'st', 'boulevard':'blvd', 'place':'pl',
                     'road':'rd', 'drive':'dr', 'east':'e', 'west':'w', 'north':'n', 'south':'s'}
    return ' '.join(abbreviations.get(word,word) for word in words)


def venue_access(coords, edges, pubs, names):
    """Attach each mappable venue to the closest point on a walkable street."""
    pairs = np.array(list(edges),dtype=np.int32)
    matrix,_ = sparse_graph(coords,pairs)
    _, components = connected_components(matrix)
    counts = np.bincount(components)
    print('Street component sizes:', sorted(counts.tolist(), reverse=True)[:15], flush=True)
    # Avoid snapping to a detached footpath where a connected street passes the
    # building. Include independently mapped islands with their own street grids.
    candidates = pairs[counts[components[pairs[:,0]]] >= 16]
    street_keys = [street_key(name) for name in names]
    road_keys = [street_keys[edges[tuple(pair)]] for pair in candidates]
    starts = coords[candidates[:,0]]
    vecs = coords[candidates[:,1]]-starts
    sq = np.einsum('ij,ij->i',vecs,vecs)
    samples, owners = [], []
    for i,(a,vec,squared) in enumerate(zip(starts,vecs,sq)):
        n=max(1, math.ceil(math.sqrt(squared)*METRES_PER_FOOT / 35))
        for j in range(n):
            samples.append(a + vec*((j+.5)/n))
            owners.append(i)
    tree=cKDTree(samples)
    owners=np.array(owners)
    cuts=defaultdict(list)
    unsnapped=[]
    for pub in pubs:
        if pub.get('routable') is False:
            continue
        point=np.array(TO_LOCAL.transform(pub['lon'],pub['lat']))
        _, near=tree.query(point,k=24)
        ix=np.unique(owners[near])
        fraction=np.clip(np.einsum('ij,ij->i',point-starts[ix],vecs[ix])/np.maximum(.00001,sq[ix]),0,1)
        delta=starts[ix]+vecs[ix]*fraction[:,None]-point
        dist=np.linalg.norm(delta,axis=1)*METRES_PER_FOOT
        small=counts[components[candidates[ix,0]]] < 1000
        # A rooftop coordinate can fall just behind a venue's street entrance.
        # When neighbouring streets are close, prefer the address frontage.
        address = ' ' + street_key(re.sub(r'^\s*\d+(?:-\d+)?[A-Za-z]?\s+', '', pub.get('address',''))) + ' '
        frontage = np.array([bool(road_keys[j]) and ' '+road_keys[j]+' ' in address for j in ix])
        pick=np.argmin(dist + small*30 - frontage*15 + (dist>170)*1000)
        if dist[pick]>170:
            pub['routable']=False
            unsnapped.append((pub['id'],pub['name'],round(dist[pick])))
            continue
        i=ix[pick]
        cuts[tuple(candidates[i])].append((fraction[pick],pub['id']))
    out=coords.tolist()
    snaps={}
    for (a,b),sections in cuts.items():
        label=edges.pop((a,b))
        prev=a
        for t,venue_id in sorted(sections):
            xy=coords[a]+(coords[b]-coords[a])*t
            if np.linalg.norm(xy-out[prev])<4:
                node=prev
            elif np.linalg.norm(xy-coords[b])<4:
                node=b
            else:
                node=len(out)
                out.append(xy.tolist())
            if prev!=node:
                edges[min(prev,node),max(prev,node)]=label
            snaps[venue_id]=int(node)
            prev=node
        if prev!=b:
            edges[min(prev,b),max(prev,b)]=label
    return np.asarray(out),snaps,unsnapped


def nearby_links(matrix, weights, pairs, snaps):
    # A multi-source shortest-path search partitions each walkable landmass
    # among its venues. Neighbouring territories meet along actual streets,
    # retaining connectivity without an expensive all-pairs distance matrix.
    venues=defaultdict(list)
    for venue_id,node in snaps.items():
        venues[node].append(venue_id)
    distances,_,owners=dijkstra(matrix,indices=sorted(venues),min_only=True,return_predecessors=True)
    a,b=pairs.T
    boundaries=(owners[a]>=0)&(owners[b]>=0)&(owners[a]!=owners[b])
    links={}
    for x,y,w in zip(a[boundaries],b[boundaries],weights[boundaries]):
        key=tuple(sorted((owners[x],owners[y])))
        cost=max(1,round((distances[x]+w+distances[y])/100))
        if key not in links or cost<links[key]:
            links[key]=cost
    results=[[venues[a][0],venues[b][0],w] for (a,b),w in sorted(links.items())]
    for group in venues.values():
        results.extend([group[0],venue_id,1] for venue_id in group[1:])
    return results


def encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()


def build(database,venue_file,output):
    pubs=json.loads(venue_file.read_text())
    for p in pubs:
        if 'lng' in p:
            p['lon']=p.pop('lng')
        if 'area' not in p:
            p['area']=p['borough']
    coords,names,edges=load_roads(database)
    coords,snaps,unsnapped=venue_access(coords,edges,pubs,names)
    pairs=np.array(list(edges),dtype=np.int32)
    graph, weights=sparse_graph(coords,pairs)
    links=nearby_links(graph,weights,pairs,snaps)
    # A detached path can have a valid street snap yet serve only one venue.
    # Keep that venue searchable while withholding a route it cannot complete.
    routable_ids = {entry for a,b,_ in links for entry in (a,b)}
    for pub in pubs:
        if pub['id'] not in routable_ids:
            pub['routable']=False
            snaps.pop(pub['id'],None)
    x,y=TO_GEO.transform(*coords.T)
    nodes=np.rint(np.column_stack((x,y))*SCALE).astype(int).tolist()
    weights_and_labels=np.column_stack((pairs,weights,list(edges.values()))).tolist()
    streets=dict(nodes=nodes,names=names,edges=weights_and_labels,snaps=snaps,scale=SCALE)
    output.mkdir(parents=True,exist_ok=True)
    (output/'streets.json.gz').write_bytes(gzip.compress(encode(streets),compresslevel=9,mtime=0))
    (output/'atlas.json').write_bytes(encode(dict(pubs=pubs,links=links)))
    print(f'{len(pubs)} venues, {len(nodes)} nodes, {len(edges)} walking edges, {len(links)} venue links')
    print('Unmapped venues (>170 m from a connected street):',unsnapped)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('venue_file',type=Path)
    parser.add_argument('output',type=Path)
    build(**vars(parser.parse_args()))
