"""Geocode additional on-premise licences only when a numbered mapped address is unambiguous."""
import re
from collections import defaultdict

import numpy as np
import osmium
import xlrd
from scipy.spatial import cKDTree


def augment(pbf,xls,pubs,places,normal,key,location,bounds,scale):
    west,south,east,north=bounds
    sheet=xlrd.open_workbook(xls).sheet_by_index(0)
    rows=[]
    for i in range(2,sheet.nrows):
        ref,desc,_,name,_,*addr,county=[str(v).strip() for v in sheet.row_values(i)]
        if 'DUBLIN' not in county or name in {'','NA'}:continue
        if desc=="Publican's Licence (7-Day Ordinary)":category='pub'
        elif '(Public Bar)' in desc:category='hotel'
        elif desc in {"Wine Retailer's On Licence",'Special Restaurant Licence'}:category='restaurant'
        else:continue
        # Public venues only. Shops, concessions and ticketed venues may also have a wine licence.
        if re.search(r'\b(booze2go|museum|eden one|cinema|theatre|airport|airside|stadium|arena|lounge access|supermarket|wines|off licence|spar|centra|dunnes|tesco|lidl|aldi|golf club|sports club|limited|ltd)\b',normal(name)):continue
        addresses=[]
        for line in addr:
            match=re.fullmatch(r'\s*(\d+[a-z]?)\s*,?\s+(.+?)\s*[,\.]?\s*',line,re.I)
            if match:
                number,street=match.groups()
                addresses.append((number.lower(),normal(street)))
        if addresses:rows.append((ref,name,category,addresses,normal(" ".join(addr))))
    wanted={a for _,_,_,addresses,_ in rows for a in addresses}
    candidates=defaultdict(list)
    for obj in osmium.FileProcessor(pbf).with_locations().with_filter(osmium.filter.KeyFilter('addr:housenumber')):
        t=obj.tags
        street=t.get('addr:street','')
        address=(t.get('addr:housenumber','').lower(),normal(street))
        if address not in wanted:continue
        pt=location(obj)
        if pt and west<=pt[0]<=east and south<=pt[1]<=north:
            candidates[address].append((np.asarray(pt),street))
    tree=cKDTree(np.asarray([p for _,p in places])*scale)
    existing_refs={v.get('licenceRef') for v in pubs}
    osm_count=len(pubs)
    for ref,name,category,addresses,licence_address in rows:
        if ref in existing_refs:continue
        choices=[c for a in addresses for c in candidates.get(a,())]
        if not choices:continue
        point,street=choices[0]
        if any(np.linalg.norm((p-point)*scale)>35 for p,_ in choices):continue
        nearby=[v for v in pubs if abs(v['lon']-point[0])<.002 and abs(v['lat']-point[1])<.001 and
                np.linalg.norm((np.array([v['lon'],v['lat']])-point)*scale)<75]
        # A different trading name at the same premises may be a rename or another
        # bar inside a hotel. Avoid manufacturing two crawl stops for one frontage.
        number=next(a[0] for a in addresses if candidates.get(a))
        full_addr=number.upper()+' '+street
        if any(key(name)==key(v['name']) or normal(full_addr)==normal(v['address']) or
               np.linalg.norm((np.asarray([v['lon'],v['lat']])-point)*scale)<12 for v in nearby):continue
        _,i=tree.query(point*scale)
        if normal(street) in {'main street','church street','castle street','church road','high street','georges street','lower main street'}:
            local_names = [normal(places[j][0]) for j in tree.query_ball_point(point*scale,1600)]
            if not any(local in licence_address for local in local_names):continue
        clean_name = re.sub(r'^T/A\s+', '', name).title().replace("'S", "'s")
        pubs.append(dict(id='dub-lic-'+ref.lower(),name=clean_name,types=[category],area=places[i][0],
                         address=full_addr,lat=round(point[1],6),lon=round(point[0],6),licenceRef=ref))
    print(len(pubs)-osm_count,'additional venues identified by licensed premises address',flush=True)
