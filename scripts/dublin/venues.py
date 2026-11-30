"""Extract named on-premise venues and match licensed dining rooms and hotel bars."""
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import numpy as np
import osmium
import xlrd
from scipy.spatial import cKDTree
from shapely.geometry import Polygon

WEST, SOUTH, EAST, NORTH = -6.52, 53.210, -6.034, 53.503
SCALE = np.array([66540., 111295.])
CATEGORIES = {'pub': 'pub', 'bar': 'bar', 'nightclub': 'nightclub', 'biergarten': 'biergarten'}


def normal(text):
    folded = unicodedata.normalize('NFKD', text.lower().replace('&', ' and '))
    return ' '.join(re.findall(r'[a-z0-9]+', ''.join(c for c in folded if not unicodedata.combining(c)).replace("'", '').replace('’', '')))


def key(text):
    return normal(text).removeprefix('the ').replace(' ', '')


def location(obj):
    if obj.is_node():
        return (obj.location.lon, obj.location.lat)
    if obj.is_way() and obj.is_closed():
        coords = [(n.lon, n.lat) for n in obj.nodes if n.location.valid()]
        if len(coords) >= 4:
            p = Polygon(coords).representative_point()
            return (p.x, p.y)
    return None


def licences(path):
    sheet = xlrd.open_workbook(path).sheet_by_index(0)
    by_name = defaultdict(list)
    for i in range(2, sheet.nrows):
        ref, desc, _, name, _, *address, county = [str(c).strip() for c in sheet.row_values(i)]
        if 'DUBLIN' not in county or name in {'NA', ''}:
            continue
        if desc not in {"Wine Retailer's On Licence", "Special Restaurant Licence", "Publican's Licence (7-Day Ordinary)"} and '(Public Bar)' not in desc:
            continue
        by_name[key(name)].append((ref, normal(' '.join(address))))
    return by_name


def run(pbf, xls, out):
    by_name = licences(xls)
    places, records = [], []
    source = osmium.FileProcessor(pbf).with_locations().with_filter(
        osmium.filter.KeyFilter('place', 'amenity', 'tourism', 'bar', 'craft', 'microbrewery'))
    for obj in source:
        t = dict(obj.tags)
        name = t.get('name:en') or t.get('name')
        if not name:
            continue
        point = location(obj)
        if not point:
            continue
        lon, lat = point
        if not WEST <= lon <= EAST or not SOUTH <= lat <= NORTH:
            continue
        if obj.is_node() and t.get('place') in {'neighbourhood', 'suburb', 'quarter', 'village', 'town'}:
            places.append((name, point))
        if t.get('access') in {'private', 'no', 'members', 'permit'} or t.get('disused')=='yes' or t.get('closed')=='yes' or t.get('closed:amenity') or t.get('opening_hours') in {'closed','off'}:
            continue
        # Terminal concourses and airside outlets cannot be reached on a street walk.
        if -6.258 < lon < -6.237 and 53.419 < lat < 53.433:
            continue
        amenity = t.get('amenity', '')
        hotel = t.get('tourism') == 'hotel'
        types = [CATEGORIES[amenity]] if amenity in CATEGORIES else []
        drink = any(t.get(tag,'').lower() not in {'', 'no', 'none', 'byo', 'bring_your_own'}
                    for tag in ('drink:beer','drink:wine','drink:cocktail','drink:alcohol','wine','alcohol','brewery'))
        named_bar = re.search(r'\b(bar|taproom|taphouse|brewpub|biergarten)\b', name, re.I)
        evidence = None
        if hotel or amenity in {'restaurant', 'cafe', 'food_court'}:
            entries = {item for alias in (name, t.get('name',''), t.get('alt_name','')) for item in by_name[key(alias)]}
            street = normal(t.get('addr:street',''))
            # Multiple branches need an address match; short/generic names need it too.
            matched = [r for r in entries if street and street in r[1]]
            if len(matched)==1 or (len(entries)==1 and len(key(name))>=7 and not street):
                evidence = (matched or list(entries))[0][0]
            if t.get('bar')=='yes' or evidence or (not hotel and (drink or named_bar)):
                types.append('hotel' if hotel else 'restaurant')
        if not types and named_bar and t.get('craft')=='brewery':
            types.append('bar')
        if not types:
            continue
        if t.get('microbrewery')=='yes' or re.search(r'\b(taproom|brewpub|tap room)\b', name, re.I):
            types.append('taproom')
        street = t.get('addr:street', '')
        address = ' '.join(filter(None,[t.get('addr:housenumber'),street]))
        aliases = {a.strip() for field in ('name','name:ga','alt_name','short_name') for a in t.get(field,'').split(';')} - {'',name}
        venue = dict(id=f'dub-{obj.type_str()}{obj.id}', name=name, lat=round(lat,6), lon=round(lon,6),
                     area=t.get('addr:suburb') or t.get('addr:neighbourhood'), address=address, types=types)
        if aliases: venue['aliases']=sorted(aliases)
        if evidence: venue['licenceRef']=evidence
        records.append(venue)
    tree = cKDTree(np.asarray([point for _,point in places])*SCALE)
    kept = []
    for v in sorted(records, key=lambda v:(not v['address'],v['id'])):
        if not v['area']:
            _, i = tree.query([v['lon']*SCALE[0],v['lat']*SCALE[1]])
            v['area'] = places[i][0]
        same = next((old for old in kept if key(v['name'])==key(old['name']) and
                     np.hypot((v['lon']-old['lon'])*SCALE[0],(v['lat']-old['lat'])*SCALE[1])<85),None)
        if same:
            same['types']=sorted(set(same['types']+v['types']))
        else: kept.append(v)
    from licensed_addresses import augment
    augment(pbf,xls,kept,places,normal,key,location,(WEST,SOUTH,EAST,NORTH),SCALE)
    from districts import apply_districts
    apply_districts(pbf,kept,SCALE)
    Path(out).write_text(json.dumps(kept, ensure_ascii=False))
    print(len(kept), 'distinct venues', flush=True)


if __name__=='__main__':
    run(*sys.argv[1:])
