"""Prefer mapped quarter boundaries and address districts to proximity in central Dublin."""
import re

import numpy as np
import osmium
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, Point


def apply_districts(pbf, venues, scale):
    polygons = []
    post_points, districts = [], []
    venue_areas = {}
    for obj in osmium.FileProcessor(pbf).with_locations().with_filter(osmium.filter.KeyFilter('place','addr:postcode','addr:suburb','addr:neighbourhood')):
        t=obj.tags
        area=t.get('addr:suburb') or t.get('addr:neighbourhood')
        if area and t.get('name'):venue_areas[f'dub-{obj.type_str()}{obj.id}']=area
        if obj.is_way() and obj.is_closed() and t.get('place') in {'neighbourhood','quarter','suburb','town','village'} and t.get('name'):
            xy=[(n.lon,n.lat) for n in obj.nodes if n.location.valid()]
            if len(xy)>=4:polygons.append((t.get('name:en') or t['name'],Polygon(xy)))
        match=re.match(r'^D(\d\d|6W)',t.get('addr:postcode','').upper().replace(' ',''))
        if match and obj.is_node():
            post_points.append((obj.location.lon,obj.location.lat))
            number=match[1].lstrip('0')
            districts.append('Dublin '+number)
    tree=cKDTree(np.asarray(post_points)*scale)
    bounded_names={name for name,_ in polygons}
    for venue in venues:
        pt=[venue['lon'],venue['lat']]
        distance,nearest=tree.query(np.asarray(pt)*scale)
        district=districts[nearest] if distance<250 else ''
        boundaries=[(p.area,n) for n,p in polygons if p.covers(Point(pt))]
        if venue['id'] in venue_areas:area=venue_areas[venue['id']]
        elif boundaries:area=min(boundaries)[1]
        elif venue['area'] in bounded_names or district in {'Dublin 1','Dublin 2'}:
            area=district or 'Dublin'
        else:area=venue['area']
        venue['area']=area
        if district and district!=area:venue['alsoIn']=[district]
