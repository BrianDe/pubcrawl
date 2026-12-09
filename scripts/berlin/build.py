"""Build the Berlin catalogue, walking graph and offline basemap from a Geofabrik PBF."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import re
import sys

import numpy as np
import osmium
from shapely import from_wkb
from shapely.geometry import Point
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dublin import map as basemap
from london import network

BOUNDS = (13.085, 52.338, 13.762, 52.676)
SCALE = np.array([67900., 111275.])
BOROUGHS = {
    'Charlottenburg-Wilmersdorf', 'Friedrichshain-Kreuzberg', 'Lichtenberg',
    'Marzahn-Hellersdorf', 'Mitte', 'Neukölln', 'Pankow', 'Reinickendorf',
    'Spandau', 'Steglitz-Zehlendorf', 'Tempelhof-Schöneberg', 'Treptow-Köpenick',
}


def venue_types(tags):
    kind = tags.get('amenity')
    if kind in {'bar', 'pub', 'nightclub', 'biergarten'}:
        types = [kind]
    elif tags.get('tourism') == 'hotel' and tags.get('bar') == 'yes':
        types = ['hotel']
    elif kind == 'restaurant' and (tags.get('bar') == 'yes' or tags.get('microbrewery') == 'yes'):
        types = ['restaurant']
    elif tags.get('taproom') == 'yes':
        types = ['taproom']
    else:
        return []
    if 'taproom' not in types and (tags.get('microbrewery') == 'yes' or tags.get('taproom') == 'yes'
                                   or re.search(r'\b(taproom|brewpub)\b', tags['name'], re.I)):
        types.append('taproom')
    return types


def catalogue(pbf):
    geometry = osmium.geom.WKBFactory()
    source = osmium.FileProcessor(pbf).with_locations().with_areas().with_filter(
        osmium.filter.KeyFilter('amenity', 'bar', 'taproom', 'boundary'))
    boundaries = defaultdict(list)
    candidates = []
    for obj in source:
        tags = obj.tags
        name = tags.get('name')
        if not name:
            continue
        level = tags.get('admin_level')
        if obj.is_area() and tags.get('boundary') == 'administrative' and (
                (level == '9' and name in BOROUGHS) or level == '10'):
            region = from_wkb(bytes.fromhex(geometry.create_multipolygon(obj)))
            boundaries[level].append((name, region))
            continue
        types = venue_types(tags)
        if not types or tags.get('access') in {'private', 'no', 'members', 'permit'}:
            continue
        if any(tags.get(k) == 'yes' for k in ('disused', 'abandoned', 'closed', 'construction')):
            continue
        if tags.get('opening_hours') in {'closed', 'off'}:
            continue
        if obj.is_node():
            point = Point(obj.location.lon, obj.location.lat)
            key = f'n{obj.id}'
        elif obj.is_area():
            point = from_wkb(bytes.fromhex(geometry.create_multipolygon(obj))).representative_point()
            key = ('w' if obj.from_way() else 'r') + str(obj.orig_id())
        else:
            continue
        aliases = {part.strip() for k in ('alt_name', 'name:en', 'short_name', 'name:de')
                   for part in tags.get(k, '').split(';')} - {'', name}
        address = ' '.join(filter(None, [tags.get('addr:street'), tags.get('addr:housenumber')]))
        record = dict(id='ber-' + key, name=name, types=types, lon=round(point.x, 6),
                      lat=round(point.y, 6), address=address)
        if aliases:
            record['aliases'] = sorted(aliases)
        candidates.append((point, record))

    assert {name for name, _ in boundaries['9']} == BOROUGHS, 'Incomplete borough boundaries'
    indexes = {level: STRtree([polygon for _, polygon in rows]) for level, rows in boundaries.items()}
    by_name = defaultdict(list)
    records = []
    for point, record in sorted(candidates, key=lambda item: (not item[1]['address'], item[1]['id'])):
        boroughs = indexes['9'].query(point, predicate='intersects')
        if not len(boroughs):
            continue
        record['borough'] = boundaries['9'][boroughs[0]][0]
        areas = indexes['10'].query(point, predicate='intersects')
        record['area'] = boundaries['10'][areas[0]][0] if len(areas) else record['borough']
        nearby = by_name[record['name'].casefold()]
        if any(math.hypot((x-point.x)*SCALE[0], (y-point.y)*SCALE[1]) < 50 for x, y in nearby):
            continue
        nearby.append((point.x, point.y))
        records.append(record)
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('part', choices=['venues', 'extract', 'network', 'map'])
    parser.add_argument('pbf')
    parser.add_argument('work', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    listing = args.work / 'pubs.json'
    if args.part == 'venues':
        listing.write_text(json.dumps(catalogue(args.pbf), ensure_ascii=False))
    elif args.part == 'extract':
        network.extract(args.pbf, args.work, BOUNDS, SCALE)
    elif args.part == 'network':
        network.build_graph(args.work, args.output, json.loads(listing.read_text()), {'snaps': {}}, [], SCALE, 90)
    else:
        basemap.run(args.pbf, args.output, BOUNDS, unit=4.5)
