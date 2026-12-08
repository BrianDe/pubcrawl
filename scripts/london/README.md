# Greater London

The planner merges the original Pubways records with named OpenStreetMap venues and Food Standards Agency food hygiene records from all 32 boroughs and the City of London. It includes pubs, bars, clubs and other venues with evidence of drinks service. Venue type, access and neighbourhood can be inferred. A listing does not establish current trading status, licensing or public entry. Some positions are approximate. Existing IDs are retained for shared and saved walks.

The data includes © OpenStreetMap contributors (https://www.openstreetmap.org/copyright). The London map and routing data derive from OpenStreetMap and are available under the Open Database Licence. Contains public sector information licensed under the Open Government Licence v3.0, including Food Standards Agency data (https://ratings.food.gov.uk/open-data).

To rebuild, use a Greater London OSM PBF, a WGS84 borough FeatureCollection with name properties at INPUT/borough.json and the 33 local authority XML exports at INPUT/fsa. Run these from the repository root with Python, osmium, numpy, scipy, shapely, Pillow and Node installed. Substitute the input paths.

```sh
python scripts/london/extract.py LONDON.pbf INPUT/osm.json
python scripts/london/addresses.py LONDON.pbf INPUT/addresses.json
python scripts/london/venues.py INPUT
python scripts/london/network.py extract LONDON.pbf INPUT
python scripts/london/network.py build INPUT dist/london
python scripts/london/map.py LONDON.pbf dist/london
```

Refresh the atlas and network version strings and script cache keys on release. Keep every gzip part named in network.json. Some venues cannot be connected to the public pedestrian network and remain visible without routing.

## Venue approaches

The raw graph still records exclusions for places outside the connected network.
The London loader applies reviewed exceptions by venue ID from
`dist/london/access.js`. Road pins mark the approach instead of the building.
Check the Sudbrook Lane, Fencepiece Road and Forest Road access nodes after
each rebuild. Their coordinates must still match the street network exactly.
The Chessington links send only the two selected endpoints when opened.
Heathrow pins are approximate. Do not connect them to perimeter roads or add
indoor or transfer distances to the measured walking total.

Review terminal locations against [Heathrow maps](https://www.heathrow.com/at-the-airport/airport-maps),
[Heathrow dining](https://www.heathrow.com/at-the-airport/restaurants-a-z)
and operator directories. Check former locations against
[CAMRA's West Middlesex listings](https://www.london.camra.org.uk/viewnode.php?id=136396),
[Three Bells update](https://www.london.camra.org.uk/viewnode.php?id=67312),
[Market Gardener listing](https://camra.org.uk/pubs/market-gardener-heathrow-airport-164142)
and the [Big Smoke closure report](https://thatsup.co.uk/london/restaurant/big-smoke-taphouse-kitchen-heathrow).
Access and trading status can change. Run `node tests/london-access.cjs` after
rebuilding and refresh the access module's cache key along with the other scripts.
