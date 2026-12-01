# New York City venues and walking routes

The December 1, 2026 edition contains 13,616 distinct establishments in 225 NYC Neighborhood Tabulation Areas. The five borough totals are 6,455 in Manhattan, 3,439 in Brooklyn, 2,700 in Queens, 632 in the Bronx and 390 on Staten Island.

| Source | Use |
| --- | --- |
| New York State Liquor Authority [current active licenses](https://data.ny.gov/d/9s3h-dpkz) | Active restaurant, public food and beverage, hotel, entertainment and other on-premises licenses. Primary venue IDs start with `sla-`. |
| New York State Liquor Authority [current pending licenses](https://data.ny.gov/d/f8i8-k2gm) | Classifies 470 **active temporary permits** by matching the legal entity, premises address and ZIP to an on-premises application. A pending application by itself never creates a venue. |
| NYC Department of Health and Mental Hygiene [restaurant inspection results](https://data.cityofnewyork.us/d/43nn-pn8j) | Public trading names and premises coordinates matched to license addresses. An inspection by itself never creates a venue. |
| NYC Department of City Planning [2020 Neighborhood Tabulation Areas](https://data.cityofnewyork.us/d/9nt8-h7nd) | Confirms city and borough boundaries for map points and supplies filterable area names. |
| [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via the [BBBike New York extract](https://download.bbbike.org/osm/bbbike/NewYork/) dated November 28, 2026 | Named bars, pubs, nightclubs, beer gardens, explicitly alcohol-serving food venues, and premises or trading-name matches. Airport and terminal footprints supply approximate locations where license records identify only the terminal. OSM venue IDs encode node, way or relation. |
| NYC Department of City Planning [LION 26D](https://www.nyc.gov/content/planning/pages/resources/datasets/lion) | Public physical roadbeds, alleys, paths and pedestrian bridge crossings used by the walking router. |

The compiled venue database in `dist/nyc/atlas.json` includes OpenStreetMap content and is available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The app bundles the atlas and walking network locally.

## Coverage

12,139 distinct venues come from the license register. Another 1,477 come from mapped establishments. A further 2,124 mapped records were reconciled with a venue already in the atlas. A state restaurant license identifies an establishment licensed to serve alcohol, including dining rooms without a separate bar. Generic food-and-beverage licenses have their own category. The catalog uses public trading names where available and falls back to the registered operator. Hotel licenses can cover several rooms, and a room gets its own entry when an independent public name can be identified. Retail-only stores, wholesalers, private membership clubs, catering-only businesses and unnamed additional counters are outside the selection.

The state file contains records with missing coordinates and occasional county errors, including records for addresses elsewhere in the state. After matching and geocoding, 60 candidate records lacked a verified NYC location. The 126 airport entries are available to browse. Of these, 94 use approximate terminal or airport positions and carry an explicit note. The public walking graph excludes vehicle-only, private and paper streets and ferry links. Venues more than 170 metres from a suitable mapped street remain available to browse.

The sources can lag openings, closures, changes of operator and changes of name. A license does not establish opening hours, public access at the time of a visit or whether a theater, hotel, rooftop or airport venue admits walk-ins.

## Regeneration

Download the files into an empty input directory to regenerate from fresh data. The inspection request groups multiple inspections for the same establishment. The sources in this edition returned fewer than 65,000 distinct rows and fewer than 500 neighborhood polygons. Increase these limits or paginate if future releases exceed them.

```sh
curl -fL 'https://data.ny.gov/api/views/9s3h-dpkz/rows.csv?accessType=DOWNLOAD' -o sla.csv
curl -fL 'https://data.ny.gov/api/views/f8i8-k2gm/rows.csv?accessType=DOWNLOAD' -o pending.csv
curl -fLG 'https://data.cityofnewyork.us/resource/43nn-pn8j.json' \
  --data-urlencode '$select=camis,dba,boro,building,street,zipcode,latitude,longitude' \
  --data-urlencode '$group=camis,dba,boro,building,street,zipcode,latitude,longitude' \
  --data-urlencode '$limit=65000' -o inspection.json
curl -fL 'https://data.cityofnewyork.us/resource/9nt8-h7nd.geojson?$limit=500' -o nta.geojson
curl -fL 'https://download.bbbike.org/osm/bbbike/NewYork/NewYork.osm.pbf' -o newyork.osm.pbf
```

Run these commands from the checkout root with GDAL (Python bindings and ogr2ogr), pyproj, NumPy and SciPy installed. The venue builder caches an OSM GeoPackage in the input directory. Use a fresh directory when replacing the OSM snapshot. Download and unzip the LION geodatabase from the basemap reference.

```sh
/usr/bin/python3 scripts/nyc/venues.py /path/to/inputs /tmp/nyc-venues.json
/usr/bin/python3 scripts/nyc/network.py /path/to/lion/lion.gdb /tmp/nyc-venues.json dist/nyc
```

Basemap inputs and rendering instructions are in [map-sources.md](map-sources.md).
