# Cambridge walking atlas

The atlas covers the Cambridge City local authority (E07000008). Its 14 ward boundaries come from the [Office for National Statistics](https://www.data.gov.uk/dataset/11d2f1bc-0db2-4c4e-9d89-bafdd3032d45/wards-december-2025-boundaries-uk-bgc). Contains National Statistics and OS data © Crown copyright and database right, licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

The offline map, mapped venues and pedestrian network use the [Geofabrik Cambridgeshire extract](https://download.geofabrik.de/europe/united-kingdom/england/cambridgeshire.html), with [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) data through 11 December 2026 under the Open Database Licence. Additional venue locations and addresses in `fsa-venues.json` come from the [Food Standards Agency Cambridge City extract](https://ratings.food.gov.uk/api/open-data-files/FHRS027en-GB.xml), 11 December 2026, under the Open Government Licence v3.0. The register covers food businesses. Its entries do not certify opening hours or a premises licence. [Cambridge & District CAMRA](https://pubs.cambridge-camra.org.uk/) and the [City Council licensing papers](https://democracy.cambridge.gov.uk/documents/g4926/Public%20reports%20pack%2011th-May-2026%2010.00%20Licensing%20Hearing%20Panel%20Licensing%202003%20Act%20Sub%20Committee.pdf) informed trading-name and closure checks.

Rebuild with Python, osmium, NumPy, SciPy, Shapely 2 and Pillow.

```sh
curl -fL https://download.geofabrik.de/europe/united-kingdom/england/cambridgeshire-latest.osm.pbf -o /tmp/cambridge-region.pbf
curl -fLG 'https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/WD_DEC_2025_UK_BGC/FeatureServer/0/query' --data-urlencode "where=LAD25CD='E07000008'" --data-urlencode 'outFields=WD25CD,WD25NM,LAD25CD,LAD25NM' --data 'returnGeometry=true&outSR=4326&f=geojson' -o /tmp/cambridge-wards.json
python scripts/cambridge/build.py venues-and-routes /tmp/cambridge-region.pbf /tmp/cambridge-wards.json dist/cambridge
python scripts/cambridge/build.py map /tmp/cambridge-region.pbf /tmp/cambridge-wards.json dist/cambridge
```
