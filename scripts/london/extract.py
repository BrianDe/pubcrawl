"""Read named OSM drinking places, including bars mapped as polygons."""
import sys,json,osmium
from shapely import from_wkb
def run(pbf,out):
    factory=osmium.geom.WKBFactory()
    tags=osmium.filter.KeyFilter('amenity','tourism','place','craft','microbrewery','taproom','bar')
    features=[]
    for o in osmium.FileProcessor(pbf).with_locations().with_areas(tags).with_filter(tags):
        t=o.tags
        if not t.get('name') or (not t.get('place') and not t.get('bar') and not t.get('taproom') and
            t.get('amenity') not in ('pub','bar','nightclub','biergarten','cafe','restaurant','social_club','music_venue') and
            t.get('tourism')!='hotel' and t.get('craft')!='brewery'): continue
        if o.is_node(): x,y=o.location.lon,o.location.lat; key='n'+str(o.id)
        elif o.is_area():
            try: p=from_wkb(bytes.fromhex(factory.create_multipolygon(o))).representative_point()
            except (RuntimeError,ValueError): continue
            x,y=p.x,p.y;key=('w' if o.from_way() else 'r')+str(o.orig_id())
        else:continue
        features.append([key,round(x,6),round(y,6),dict(t)])
    json.dump(features,open(out,'w'))
if __name__=='__main__':run(*sys.argv[1:])
