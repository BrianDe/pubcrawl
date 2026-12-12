"""Build Cambridge's venue catalogue, walking graph and map from county OSM data."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

import numpy as np
from shapely.geometry import Point, shape
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dublin import map as basemap, network
from newcastle.build import normalized, osm_venues

BOUNDS = (0.068, 52.157, 0.185, 52.238)
SCALE = np.array([68370., 111270.])


def catalogue(pbf, ward_file):
    wards = json.loads(ward_file.read_text())['features']
    if len(wards) != 14 or any(w['properties']['LAD25CD'] != 'E07000008' for w in wards):
        raise ValueError('Expected the 14 Cambridge wards')
    regions = STRtree([shape(w['geometry']) for w in wards])
    pubs = []
    mapped = sorted(osm_venues(pbf, 'cam-'), key=lambda p: (not p['address'], p['id']))
    additions = json.loads(Path(__file__).with_name('fsa-venues.json').read_text())
    for pub in [*mapped, *additions]:
        if pub['id'] in {'cam-w159704089', 'cam-n3710865309'}:  # Closed or members only
            continue
        if pub['id'] == 'cam-n262797752':
            pub['aliases'].append(pub['name'])
            pub['name'] = 'King Street Brew House'
        point = Point(pub['lon'], pub['lat'])
        hits = regions.query(point, predicate='intersects')
        if not len(hits):
            continue
        if any(normalized(p['name']) == normalized(pub['name']) and
               np.hypot((p['lon'] - point.x) * SCALE[0], (p['lat'] - point.y) * SCALE[1]) < 75
               for p in pubs):
            continue
        pub['area'] = wards[hits[0]]['properties']['WD25NM']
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
        basemap.run(args.pbf, args.output, BOUNDS, unit=1.9)
    else:
        with tempfile.TemporaryDirectory() as temp:
            venues = Path(temp) / 'venues.json'
            venues.write_text(json.dumps(catalogue(args.pbf, args.wards), ensure_ascii=False))
            network.run(args.pbf, venues, args.output, BOUNDS, SCALE)
