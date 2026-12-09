"""Build the Helsinki venue catalogue, pedestrian routes and offline map."""
import argparse
import json
from pathlib import Path
import re
import sys
import tempfile
import unicodedata

import numpy as np
import osmium
from shapely.geometry import Point, Polygon, shape
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dublin import map as basemap, network

BOUNDS = (24.815, 60.135, 25.24, 60.300)
SCALE = np.array([55500., 111415.])


def venue_types(tags):
    kind = tags.get('amenity')
    if kind in {'bar', 'pub', 'nightclub', 'biergarten'}:
        types = [kind]
    elif tags.get('bar') == 'yes' and (kind == 'restaurant' or tags.get('tourism') == 'hotel'):
        types = ['hotel' if tags.get('tourism') == 'hotel' else 'restaurant']
    else:
        return []
    if tags.get('microbrewery') == 'yes' or re.search(r'\b(taproom|brewpub)\b', tags['name'], re.I):
        types.append('taproom')
    return types


def venues(pbf, districts_path):
    districts = json.loads(districts_path.read_text())['features']
    index = STRtree([shape(f['geometry']) for f in districts])
    names = [f['properties']['nimi_fi'].title() for f in districts]
    west, south, east, north = BOUNDS
    records = []
    source = osmium.FileProcessor(str(pbf)).with_locations().with_filter(osmium.filter.KeyFilter('amenity','bar'))
    for obj in source:
        tags = obj.tags
        if not tags.get('name') or tags.get('access') in {'private','no','members','permit'}:
            continue
        if any(tags.get(k) == 'yes' for k in ('disused','abandoned','closed','construction')) or tags.get('opening_hours') in {'closed','off'}:
            continue
        types = venue_types(tags)
        if not types:
            continue
        if obj.is_node():
            point = Point(obj.location.lon, obj.location.lat)
        elif obj.is_way() and obj.is_closed():
            ring = [(n.lon,n.lat) for n in obj.nodes if n.location.valid()]
            if len(ring) < 4:
                continue
            point = Polygon(ring).representative_point()
        else:
            continue
        if not west <= point.x <= east or not south <= point.y <= north:
            continue
        hits = index.query(point, predicate='intersects')
        if len(hits) == 0:
            continue
        name = tags['name']
        aliases = sorted({name_part.strip() for k in ('name:fi','name:sv','name:en','alt_name','short_name')
                          for name_part in tags.get(k,'').split(';')} - {'',name})
        address = ' '.join(filter(None, [tags.get('addr:street'),tags.get('addr:housenumber')]))
        record = dict(id=f'hel-{obj.type_str()}{obj.id}',name=name,area=names[hits[0]],types=types,
                      lon=round(point.x,6),lat=round(point.y,6),address=address)
        if aliases:
            record['aliases'] = aliases
        records.append(record)
    kept = []
    for rec in sorted(records, key=lambda r:(not r['address'],r['id'])):
        if not any(old['name'].casefold() == rec['name'].casefold() and
                   np.hypot((old['lon']-rec['lon'])*SCALE[0], (old['lat']-rec['lat'])*SCALE[1]) < 50 for old in kept):
            kept.append(rec)
    return add_reviewed_venues(kept, index, names)


def name_keys(record):
    def normalized(value):
        letters = unicodedata.normalize('NFKD', value.casefold())
        return ''.join(c for c in letters if c.isalnum())
    return {normalized(n) for n in [record['name'], *record.get('aliases', [])]}


def add_reviewed_venues(records, districts, district_names):
    # Retain existing stop IDs for shared routes when sources describe the same business.
    known_ids = {r['id'] for r in records}
    known_names = [(name_keys(r), r) for r in records]
    reviewed = json.loads(Path(__file__).with_name('reviewed-venues.json').read_text())
    for row in reviewed:
        if row['id'] in known_ids:
            continue
        keys = name_keys(row)
        point = Point(row['lon'], row['lat'])
        west, south, east, north = BOUNDS
        if not (west <= point.x <= east and south <= point.y <= north):
            continue
        hits = districts.query(point, predicate='intersects')
        if not len(hits):
            continue
        if any(keys & old_keys and np.hypot((point.x - old['lon']) * SCALE[0],
                                            (point.y - old['lat']) * SCALE[1]) < 75
               for old_keys, old in known_names):
            continue
        record = {key: row[key] for key in ('id', 'name', 'types', 'lon', 'lat', 'address')}
        if row.get('aliases'):
            record['aliases'] = row['aliases']
        record['area'] = district_names[hits[0]]
        records.append(record)
        known_ids.add(record['id'])
        known_names.append((keys, record))
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('part', choices=['venues-and-routes','map'])
    parser.add_argument('extract', type=Path)
    parser.add_argument('districts', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.part == 'map':
        basemap.run(str(args.extract),args.output,BOUNDS)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            inputs = Path(tmp)/'venues.json'
            inputs.write_text(json.dumps(venues(args.extract,args.districts),ensure_ascii=False))
            network.run(str(args.extract),inputs,args.output,BOUNDS,SCALE)
