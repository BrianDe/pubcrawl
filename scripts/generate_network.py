"""Generate the bundled pub network from a Greater London OSM PBF and a venue JSON list.
Usage: python generate_network.py input.osm.pbf venues.json output.js
Dependencies: osmium, numpy and scipy. Each new venue has osmNew=true. Include the original
ten venues without that flag so their hand-written routes and saved endpoints stay available.
"""
import collections
import json
import math
import sys
from pathlib import Path

import numpy as np
import osmium
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra, minimum_spanning_tree
from scipy.spatial import cKDTree, Delaunay

WEST, SOUTH, EAST, NORTH = -0.2320, 51.4480, 0.0510, 51.5309
DEGREES = np.array([69285., 111240.])
FOOT = {'footway','pedestrian','steps','path','living_street'}
STREETS = {'residential','unclassified','tertiary','tertiary_link','secondary','secondary_link','primary','primary_link','service','road','track'}
DENIED = {'no','private','customers','delivery','agricultural','forestry','permit','destination','use_sidepath'}
ALLOWED = {'yes','designated','permissive','official'}

# This ground-floor promenade is reached from Peninsula Square and serves The O2's
# public bars and restaurants. Arena seating, backstage passages and station tunnels
# are separate ways and are excluded by the default indoor-access rule.
O2_ENTERTAINMENT_AVENUE = 1240494086

class WalkingWays(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.nodes = {}
        self.segments = {}
        self.forbidden = set()

    def node(self, n):
        lon, lat = n.location.lon, n.location.lat
        if not (WEST <= lon <= EAST and SOUTH <= lat <= NORTH):
            return
        tags = n.tags
        if tags.get('foot',tags.get('access','')) in DENIED or tags.get('locked')=='yes' or tags.get('barrier') in {'wall','fence','block','retaining_wall','debris'}:
            self.forbidden.add(n.id)
        self.nodes[n.id] = (lon,lat)

    def way(self, way):
        tags = way.tags
        highway = tags.get('highway','')
        if highway not in FOOT|STREETS and not (highway=='cycleway' and tags.get('foot') in ALLOWED):
            return
        if tags.get('foot',tags.get('access','')) in DENIED or tags.get('area')=='yes':
            return
        if tags.get('indoor')=='yes' and way.id!=O2_ENTERTAINMENT_AVENUE:
            return
        if tags.get('foot:conditional') or tags.get('access:conditional') or tags.get('oneway:foot') in {'yes','-1'} or tags.get('conveying') in {'forward','backward'}:
            return
        if tags.get('service') in {'driveway','parking_aisle','drive-through'} or tags.get('sidewalk')=='separate' or tags.get('construction') not in {None,'no'}:
            return
        if highway.startswith(('primary','secondary')) and tags.get('sidewalk') in {'no','none'}:
            return
        factor = 1 if highway in FOOT else 1.08
        if highway.startswith(('primary','secondary','tertiary')): factor = 1.3
        if highway=='steps': factor = 1.35
        name = tags.get('name') or tags.get('bridge:name') or ''
        if way.id==O2_ENTERTAINMENT_AVENUE:
            name='Entertainment Avenue'
        previous = None
        for n in way.nodes:
            current = n.ref
            if current not in self.nodes or current in self.forbidden:
                previous = None
                continue
            if previous is not None and previous!=current:
                edge = tuple(sorted((previous,current)))
                if edge not in self.segments or self.segments[edge][0]>factor:
                    self.segments[edge]=(factor,name)
            previous = current

def graph(edges, xy):
    # The CSR constructor sums duplicate entries, so keep precisely one record per pair.
    rows, cols, weights = [], [], []
    for (u,v),(factor,name) in edges.items():
        cost=max(.01,float(np.linalg.norm(xy[u]-xy[v])))*factor
        rows.extend((u,v)); cols.extend((v,u)); weights.extend((cost,cost))
    return coo_matrix((weights,(rows,cols)),shape=(len(xy),len(xy))).tocsr()

def read_graph(path):
    osm=WalkingWays()
    osm.apply_file(path)
    active=sorted({n for line in osm.segments for n in line})
    index={n:i for i,n in enumerate(active)}
    coords=np.array([osm.nodes[n] for n in active])
    edges={(index[a],index[b]):data for (a,b),data in osm.segments.items()}
    xy=coords*DEGREES
    _, labels=connected_components(graph(edges,xy))
    largest=np.argmax(np.bincount(labels))
    edges={pair:data for pair,data in edges.items() if labels[pair[0]]==largest}
    print('Walkable network:',len(edges),'segments',flush=True)
    return xy, edges

def attach_pubs(pubs,xy,edges):
    # Search samples along each segment, then project a pub's entrance exactly onto that segment.
    segments=list(edges)
    samples=[]; owners=[]
    for i,(u,v) in enumerate(segments):
        a,b=xy[u],xy[v]
        n=max(1,math.ceil(np.linalg.norm(b-a)/12))
        for k in range(n+1):
            samples.append(a+(b-a)*k/n);owners.append(i)
    tree=cKDTree(samples)
    cuts=collections.defaultdict(list); xy_list=list(xy)
    points=[];pub_nodes=[];keep=[];exclusions=[]
    for pub in pubs:
        point=np.array(pub.get('walkingAccess',[pub['lon'],pub['lat']]))*DEGREES
        _, near=tree.query(point,k=36)
        choices=[]
        for i in sorted({owners[j] for j in near}):
            u,v=segments[i];a,b=xy[u],xy[v];vec=b-a
            t=float(np.clip(np.dot(point-a,vec)/max(.00001,np.dot(vec,vec)),0,1))
            q=a+t*vec;metres=np.linalg.norm(q-point)
            factor,name=edges[u,v]
            score=metres+max(0,factor-1)*10
            choices.append((score,metres,i,t,q))
        _,offset,i,t,q=min(choices,key=lambda c:c[0])
        if offset>65:
            exclusions.append((pub['id'],pub['name'],round(offset)));continue
        u,v=segments[i]
        if np.linalg.norm(q-xy[u])<.55: n=u
        elif np.linalg.norm(q-xy[v])<.55: n=v
        else:
            n=len(xy_list);xy_list.append(q);cuts[u,v].append((t,n))
        pub_nodes.append(n);points.append(point);keep.append(pub)
    for (u,v),inside in cuts.items():
        attrs=edges.pop((u,v))
        sequence=[u]+[n for t,n in sorted(inside)]+[v]
        for l,r in zip(sequence,sequence[1:]):
            edges[tuple(sorted((l,r)))]=attrs
    print('Snap exclusions:',exclusions,flush=True)
    return keep,np.array(pub_nodes),np.array(xy_list),np.array(points)

def select_legs(points,costs):
    # Link nearby pubs by walking cost, keep useful cross-neighbourhood and bridge links,
    # and guarantee connectivity across the coverage area.
    selected=set()
    def add(a,b):
        if a!=b:selected.add(tuple(sorted((int(a),int(b)))))
    for i,row in enumerate(costs):
        for j in np.argsort(row)[:8]:add(i,j)
    for face in Delaunay(points).simplices:
        for a,b in zip(face,np.roll(face,1)):
            if costs[a,b]<=max(400,np.linalg.norm(points[a]-points[b])*2.8) and costs[a,b]<2100:add(a,b)
    # Bridgehead pairs provide crossings even when both banks contain many close pubs.
    bridges=[
        ((-.1236,51.5008),(-.1179,51.5002)),((-.124,51.5073),(-.1196,51.5053)),
        ((-.1207,51.5106),(-.114,51.5068)),((-.1049,51.5117),(-.1041,51.5093)),
        ((-.0989,51.5112),(-.0993,51.5082)),((-.0952,51.5108),(-.0945,51.5078)),
        ((-.0875,51.5099),(-.088,51.5067)),((-.0747,51.5084),(-.076,51.5036)),
        ((-.1232,51.4956),(-.1193,51.4943))]
    tree=cKDTree(points)
    for a,b in bridges:
        _,near_a=tree.query(np.array(a)*DEGREES,k=3)
        _,near_b=tree.query(np.array(b)*DEGREES,k=3)
        for u in near_a:
            v=min(near_b,key=lambda v:costs[u,v])
            if costs[u,v]<2200:add(u,v)
    for a,b in zip(*minimum_spanning_tree(costs).nonzero()):add(a,b)
    return selected

def directions(a,b,points,road_names):
    delta=points[-1]-points[0]
    bearing=math.atan2(delta[0],delta[1])
    heading=['north','north-east','east','south-east','south','south-west','west','north-west'][round(bearing/(math.pi/4))%8]
    # Describe continuous named sections. Keep the map line as the detailed path through small passages.
    groups=[]
    for name,metres in road_names:
        if not name:continue
        if groups and groups[-1][0]==name:groups[-1][1]+=metres
        else:groups.append([name,metres])
    indices=sorted(sorted(range(len(groups)),key=lambda i:-groups[i][1])[:3])
    names=[groups[i][0] for i in indices if groups[i][1]>10]
    if names:
        via=' via '+', then '.join(names)
    else:via=' along the marked path'
    return 'Walk '+heading+' from '+a['name']+' to '+b['name']+via+'.'

def build(pbf,venue_file,output):
    venues=json.loads(Path(venue_file).read_text())
    xy,edges=read_graph(pbf)
    pubs,snaps,xy,locations=attach_pubs(venues,xy,edges)
    matrix=graph(edges,xy)
    costs=np.empty((len(pubs),len(pubs)))
    for i,snap in enumerate(snaps):
        costs[i]=dijkstra(matrix,indices=snap)[snaps]
    if not np.isfinite(costs).all():raise ValueError('Disconnected walking nodes')
    pairs=select_legs(locations,costs)
    original={p['id'] for p in venues if not p.get('osmNew')}
    data=[]; grouped=collections.defaultdict(list)
    for a,b in sorted(pairs):grouped[a].append(b)
    for i,targets in grouped.items():
        _,prev=dijkstra(matrix,indices=snaps[i],return_predecessors=True)
        for j in targets:
            a,b=pubs[i],pubs[j]
            if a['id'] in original and b['id'] in original:continue
            node=snaps[j]; path=[node]
            while node!=snaps[i]:
                node=prev[node]
                if node<0:raise ValueError('Missing path')
                path.append(node)
            path.reverse()
            points=xy[path];metrics=np.linalg.norm(np.diff(points,axis=0),axis=1)
            if sum(metrics)<1:continue
            names=[(edges[tuple(sorted((u,v)))][1],dist) for (u,v),dist in zip(zip(path,path[1:]),metrics)]
            # Five decimal places place the path within one metre; discard consecutive duplicate vertices.
            coords=np.round(points/DEGREES,5)
            line=[coords[0].tolist()]+[q.tolist() for p,q in zip(coords,coords[1:]) if np.any(p!=q)]
            if len(line)<2:continue
            data.append([a['id'],b['id'],max(1,round(sum(metrics))),directions(a,b,points,names),directions(b,a,points[::-1],names[::-1]),line])
    new_pubs=[{k:v for k,v in p.items() if k!='osmNew'} for p in pubs if p['id'] not in original]
    def compact(obj):return json.dumps(obj,ensure_ascii=False,separators=(',',':'))
    Path(output).write_text('// Pub landmarks and pedestrian geometry © OpenStreetMap contributors (ODbL).\nwindow.EXTRA_PUBS='+compact(new_pubs)+';\nwindow.EXTRA_LEGS='+compact(data)+';\n')
    print('Generated',len(new_pubs),'additional pubs and',len(data),'two-way links.',flush=True)

if __name__=='__main__':build(*sys.argv[1:])
