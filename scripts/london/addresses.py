"""Collect mapped postcode points and street numbers to locate council records."""
import json,osmium,sys
rows=[]
for o in osmium.FileProcessor(sys.argv[1]).with_locations().with_filter(osmium.filter.KeyFilter("addr:postcode")):
    if o.is_node():x,y=o.location.lon,o.location.lat
    elif o.is_way():
        coords=[(p.lon,p.lat) for p in o.nodes if p.location.valid()]
        if not coords:continue
        x,y=(sum(a)/len(coords) for a in zip(*coords))
    else:continue
    t=o.tags
    rows.append([t["addr:postcode"],t.get("addr:housenumber",""),t.get("addr:street",""),round(x,6),round(y,6)])
json.dump(rows,open(sys.argv[2],"w"))
