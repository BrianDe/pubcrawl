"""Build Newcastle upon Tyne's venue catalogue, offline map and walking routes."""
import argparse
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import unicodedata

import numpy as np
import osmium
from shapely import from_wkb
from shapely.geometry import Point, shape
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from berlin.build import venue_types
from dublin import map as basemap, network

BOUNDS = (-1.780, 54.956, -1.526, 55.084)
SCALE = np.array([64000., 111325.])
HERE = Path(__file__).resolve().parent


def normalized(value):
    name = unicodedata.normalize('NFKD', value.casefold().replace('&', ' and '))
    name = re.sub(r'^the\s+', '', name)
    return ''.join(c for c in name if c.isalnum())


def distance(a, b):
    return math.hypot((a['lon'] - b['lon']) * SCALE[0], (a['lat'] - b['lat']) * SCALE[1])


def osm_venues(pbf, prefix='ncl-'):
    factory = osmium.geom.WKBFactory()
    source = osmium.FileProcessor(pbf).with_locations().with_areas().with_filter(
        osmium.filter.KeyFilter('amenity', 'bar', 'taproom'))
    for obj in source:
        t = obj.tags
        name = t.get('name')
        if not name or t.get('access') in {'private', 'members', 'permit', 'no'}:
            continue
        if t.get('opening_hours') in {'closed', 'off'} or any(t.get(k) == 'yes' for k in
                ('disused', 'abandoned', 'closed', 'construction')):
            continue
        types = venue_types(t)
        if not types:
            continue
        if obj.is_node():
            point = Point(obj.location.lon, obj.location.lat)
            key = f'n{obj.id}'
        elif obj.is_area():
            point = from_wkb(bytes.fromhex(factory.create_multipolygon(obj))).representative_point()
            key = ('w' if obj.from_way() else 'r') + str(obj.orig_id())
        else:
            continue
        street = ' '.join(filter(None, [t.get('addr:housenumber'), t.get('addr:street')]))
        aliases = sorted({s.strip() for keyname in ('alt_name', 'short_name', 'name:en')
                          for s in t.get(keyname, '').split(';')} - {'', name})
        yield dict(id=prefix + key, name=name, aliases=aliases, types=types, lat=round(point.y, 6),
                   lon=round(point.x, 6), address=', '.join(filter(None, [street, t.get('addr:postcode')])))


def catalogue(pbf, ward_path):
    wards = json.loads(ward_path.read_text())['features']
    assert len(wards) == 26 and all(f['properties']['LAD25CD'] == 'E08000021' for f in wards)
    regions = STRtree([shape(f['geometry']) for f in wards])
    names = [f['properties']['WD25NM'] for f in wards]
    pubs = []
    reviewed = json.loads((HERE / 'fsa-venues.json').read_text())
    exclusions = set(reviewed['excludeOsm'])
    mapped = sorted((p for p in osm_venues(pbf) if p['id'] not in exclusions),
                    key=lambda p: (not p['address'], p['id']))
    for pub in [*mapped, *reviewed['venues']]:
        hits = regions.query(Point(pub['lon'], pub['lat']), predicate='intersects')
        if not len(hits):
            continue
        pub['area'] = names[hits[0]]
        keys = {normalized(s) for s in [pub['name'], *pub.get('aliases', [])]}
        matching = [p for p in pubs if distance(p, pub) < 160 and
                    any(normalized(s) in keys for s in [p['name'], *p.get('aliases', [])])]
        if matching:
            existing = min(matching, key=lambda p: distance(p, pub))
            if pub['address'] and (not existing['address'] or pub['id'].startswith('ncl-fsa-')):
                existing['address'] = pub['address']
            aliases = sorted(set([*existing.get('aliases', []), pub['name'], *pub.get('aliases', [])]) - {existing['name']})
            if aliases:
                existing['aliases'] = aliases
            continue
        if not pub.get('aliases'):
            pub.pop('aliases', None)
        pubs.append(pub)
    return pubs


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('part', choices=['map', 'venues-and-routes'])
    parser.add_argument('pbf')
    parser.add_argument('wards', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.part == 'map':
        basemap.run(args.pbf, args.output, BOUNDS, unit=2.7)
    else:
        with tempfile.TemporaryDirectory() as temp:
            venues = Path(temp) / 'venues.json'
            venues.write_text(json.dumps(catalogue(args.pbf, args.wards), ensure_ascii=False))
            network.run(args.pbf, venues, args.output, BOUNDS, SCALE)
