# Newcastle upon Tyne walking atlas

The catalogue covers the Newcastle upon Tyne local authority (E08000021). Ward names and boundaries come from the [ONS December 2025 UK ward boundaries, generalised](https://www.data.gov.uk/dataset/11d2f1bc-0db2-4c4e-9d89-bafdd3032d45/wards-december-2025-boundaries-uk-bgc). Contains National Statistics data and OS data © Crown copyright and database right. Used under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

Venue locations, the basemap and pedestrian routes derive from the [Geofabrik Tyne and Wear extract](https://download.geofabrik.de/europe/united-kingdom/england/tyne-and-wear.html), with OSM data through 8 December 2026. The map and derived database contain [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) data under the [Open Database Licence](https://opendatacommons.org/licenses/odbl/1-0/).

The [Food Standards Agency’s Newcastle upon Tyne extract](https://ratings.food.gov.uk/OpenDataFiles/FHRS416en-GB.xml) dated 9 December 2026 supplements the mapped pubs, bars, taprooms, nightclubs and explicitly tagged restaurant and hotel bars. Contains public sector information licensed under the Open Government Licence v3.0. The reviewed snapshot in `fsa-venues.json` uses FSA establishment numbers for register entries and mapped IDs for renamed premises. Trading-name and closure checks also used the [Newcastle pub news archive](https://www.pubsnewcastle.co.uk/pubnews.htm). The register describes food businesses and does not establish alcohol licensing or opening hours. Reviewed exclusions cover known closures, duplicates, restricted-access venues and airside facilities.

The build assigns venues by ward polygon, merges nearby matching names, prefers mapped venue coordinates and keeps stops within 90 metres of the connected pedestrian network. Source data can lag a change of operator or closure.

To rebuild with Python, osmium, NumPy, SciPy, Shapely 2 and Pillow installed:

```sh
curl -fL 'https://download.geofabrik.de/europe/united-kingdom/england/tyne-and-wear-latest.osm.pbf' -o /tmp/tyne.osm.pbf
curl -fLG 'https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/WD_DEC_2025_UK_BGC/FeatureServer/0/query' --data-urlencode "where=LAD25CD='E08000021'" --data-urlencode 'outFields=WD25CD,WD25NM,LAD25CD,LAD25NM' --data 'returnGeometry=true&outSR=4326&f=geojson' -o /tmp/tyne-wards.geojson
python scripts/newcastle/build.py venues-and-routes /tmp/tyne.osm.pbf /tmp/tyne-wards.geojson dist/newcastle
python scripts/newcastle/build.py map /tmp/tyne.osm.pbf /tmp/tyne-wards.geojson dist/newcastle
```
