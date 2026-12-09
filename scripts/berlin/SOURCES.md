# Berlin walking atlas

Venues, borough and neighbourhood boundaries, map tiles and walking routes derive from the 8 December 2026 [Geofabrik Berlin extract](https://download.geofabrik.de/europe/germany/berlin.html). The derived datasets are available under the [Open Database Licence](https://opendatacommons.org/licenses/odbl/1-0/). [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

The catalogue covers named, mapped pubs, bars, beer gardens and nightclubs within Berlin’s 12 boroughs. It also includes explicitly tagged taprooms, restaurant bars, brewpubs and hotel bars. Listings outside the mapped walking network remain searchable with a directions-unavailable label. Map coverage and opening status depend on contributor updates.

Rebuild from the repository root with Python, osmium, NumPy, SciPy, Shapely 2 and Pillow installed.

```sh
curl -fL https://download.geofabrik.de/europe/germany/berlin/berlin-latest.osm.pbf -o /tmp/berlin.osm.pbf
for part in venues extract network map; do
    python scripts/berlin/build.py "$part" /tmp/berlin.osm.pbf /tmp/berlin-build dist/berlin || exit 1
done
```
