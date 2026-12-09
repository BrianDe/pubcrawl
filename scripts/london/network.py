"""Build the Greater London street graph and the nearby-venue links used to suggest a crawl."""
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import osmium
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra, minimum_spanning_tree
from scipy.spatial import cKDTree, Delaunay

WEST,SOUTH,EAST,NORTH=-.52,51.28,.34,51.70
SCALE=np.array([69285.,111240.])
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from generate_network import WalkingWays, FOOT, STREETS


def write_json(path, obj):
    path.write_text(json.dumps(obj, separators=(',', ':'), ensure_ascii=False))


def extract(pbf, directory, bounds=(WEST,SOUTH,EAST,NORTH), scale=SCALE):
    west,south,east,north=bounds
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
    np.savez(out/"graph",coords=coords,pairs=pairs,weights=weights,names=names,label=label,main=main)

def build(directory, output):
    root=Path(directory)
    old=json.loads(Path('dist/streets.json').read_text())
    pubs=json.loads((root/'pubs.json').read_text())
    removed=json.loads(Path(__file__).with_name('removed.json').read_text())
    pubs=[pub for pub in pubs if pub['id'] not in removed]
    build_graph(root,output,pubs,old,removed,SCALE,125)


def build_graph(directory, output, pubs, old, removed, scale, snap_limit):
    from collections import defaultdict
    import hashlib
    root,out=Path(directory),Path(output)
    f=np.load(root/'graph.npz')
    coords,pairs,weights,names,label,main=[f[k] for k in ('coords','pairs','weights','names','label','main')]
    xy=coords*scale
    n=len(coords)
    active=np.zeros(n,bool);active[main]=True
    mask=active[pairs[:,0]]
    edges=np.column_stack((pairs,weights,label)).astype(np.int32)[mask]
    tree=cKDTree(xy[main])
    snaps={}
    groups=defaultdict(list)
    for p in pubs:
        id=p['id']
        loc=[p['lon'],p['lat']]
        if id in old['snaps']:
            loc=np.array(old['nodes'][old['snaps'][id]])/old['scale']
        d,i=tree.query(loc*scale)
        if d>snap_limit or p.get('routable')==False:
            assert id not in old['snaps'],(id,d)
            p.update(routable=False)
            if 'walking directions unavailable' not in p.get('accessNote','').lower():
                p['accessNote']='Walking directions unavailable'
            continue
        snaps[id]=int(main[i])
        groups[snaps[id]].append(p)
    named=edges[edges[:,3]!=0]
    nearby_roads=cKDTree((xy[named[:,0]]+xy[named[:,1]])*.5)
    for p in pubs:
        if not p.get('address') or p['address'].isdigit():
            d,j=nearby_roads.query(np.array([p['lon'],p['lat']])*scale)
            if d<95:p['address']='Near '+names[named[j,3]]
    fixed=np.zeros(n,bool);fixed[list(groups)]=True
    # Peel unused dead ends. Retain every venue attachment.
    for _ in range(32):
        deg=np.bincount(edges[:,:2].ravel(),minlength=n)
        keep=(deg!=1)|fixed
        if keep.all():break
        edges=edges[keep[edges[:,0]]&keep[edges[:,1]]]
    # Collapse almost collinear pairs with the same street name. Sum both costs.
    # Each pass only removes independent nodes, with <1 m local deviation.
    priority=np.random.default_rng(17).permutation(n)
    for _ in range(15):
        u,v,w,street=edges.T
        deg=np.bincount(edges[:,:2].ravel(),minlength=n)
        eligible=(deg==2)&~fixed
        order=np.argsort(edges[:,:2].ravel(),kind='stable')
        at=np.cumsum(deg)-2
        mid=np.flatnonzero(eligible)
        l,r=order[at[mid]]//2,order[at[mid]+1]//2
        a=u[l]+v[l]-mid;b=u[r]+v[r]-mid
        vec=xy[b]-xy[a];offset=xy[mid]-xy[a]
        f=np.clip((offset*vec).sum(axis=1)/np.maximum((vec*vec).sum(axis=1),.0001),0,1)
        ok=(np.linalg.norm(offset-vec*f[:,None],axis=1)<1)&(street[l]==street[r])&(a!=b)
        eligible[mid]=ok
        ok &= (~eligible[a]|(priority[mid]>priority[a])) & (~eligible[b]|(priority[mid]>priority[b]))
        if not np.any(ok):break
        a,b,l,r=[z[ok] for z in (a,b,l,r)]
        edges[l,0]=a;edges[l,1]=b;edges[l,2]+=w[r]
        keep=np.ones(len(edges),bool);keep[r]=False
        edges=edges[keep]
    verts=np.unique(edges[:,:2])
    rev=np.full(n,-1,np.int32);rev[verts]=np.arange(len(verts))
    assert min(rev[list(groups)])>=0
    snaps={k:int(rev[v]) for k,v in snaps.items()}
    groups={int(rev[v]):rows for v,rows in groups.items()}
    edges[:,:2]=np.sort(rev[edges[:,:2]],axis=1)
    edges=edges[np.lexsort((edges[:,2],edges[:,1],edges[:,0]))]
    edges=edges[np.r_[True,np.any(np.diff(edges[:,:2],axis=0)!=0,axis=1)]]
    a,b,c,_=edges.T
    matrix=coo_matrix((np.tile(c,2),(np.r_[a,b],np.r_[b,a])),shape=(len(verts),)*2).tocsr()
    # Neighbouring pedestrian Voronoi cells share a real street edge. Restricted
    # and retired venues may be endpoints but must not cut public routes in two.
    public={v:next((p['id'] for p in rows if not p.get('restricted') and not p.get('unavailable')),None)
            for v,rows in groups.items()}
    seeds=[v for v,s in public.items() if s]
    dist,_,source=dijkstra(matrix,indices=seeds,min_only=True,return_predecessors=True)
    assert np.isfinite(dist).all()
    links={}
    def connect(s,t,w):
        if s==t:return
        k=tuple(sorted((s,t)))
        links[k]=min(links.get(k,1e9),max(1,round(w/100)))
    for i in np.flatnonzero(source[a]!=source[b]):
        x,y=a[i],b[i]
        connect(public[source[x]],public[source[y]],dist[x]+c[i]+dist[y])
    for v,rows in groups.items():
        for p in rows:connect(p['id'],public[source[v]],dist[v])
    # Store typed, column-major arrays in bounded gzip files. Avoid millions of
    # JavaScript array objects when visitors open the city graph on a phone.
    points=np.rint(coords[verts]*1e6).astype(np.int32)
    data=np.concatenate((points.T.ravel(),edges.T.ravel())).astype('<i4')
    parts=[]
    for i in range(0,len(data),1200000):
        chunk=gzip.compress(data[i:i+1200000].tobytes(),compresslevel=6,mtime=0)
        key='streets-'+hashlib.sha256(chunk).hexdigest()[:12]+'.gz'
        (out/key).write_bytes(chunk)
        parts.append(key)
    graph=dict(nodes=len(verts),edges=len(edges),names=names.tolist(),snaps=snaps,parts=parts)
    write_json(out/'network.json',graph)
    write_json(out/'atlas.json',dict(pubs=pubs,removedIds=removed,links=[[*k,w] for k,w in sorted(links.items())]))
    print(len(verts),len(edges),len(links),len(snaps),len(pubs))
if __name__=='__main__':
    {'extract':extract,'build':build}[sys.argv[1]](*sys.argv[2:])
