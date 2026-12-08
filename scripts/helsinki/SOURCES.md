# Helsinki walking atlas

Venue names, map features and walkable streets come from the [BBBike Helsinki OpenStreetMap extract](https://download.bbbike.org/osm/bbbike/Helsinki/). The snapshot used here is dated 5 December 2026. The venue atlas, map and routing data contain [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) data under the [Open Database Licence](https://opendatacommons.org/licenses/odbl/1-0/).

The City of Helsinki's [Kaupunginosajako district boundaries](https://kartta.hel.fi/ws/geoserver/avoindata/ows?service=WFS&request=GetCapabilities), retrieved on 8 December 2026, supply district names and keep Helsinki venues distinct from neighbouring municipalities.

The catalogue includes mapped, named pubs, bars, beer gardens and nightclubs, plus restaurants and hotels explicitly tagged as having a bar. Venues must lie in a city district within the extract window and within 90 metres of the connected walking network. Ferry-only islands and venues without a suitable pedestrian connection are outside this walking atlas. Map data can lag changes to venues and public access.

To rebuild, install osmium, NumPy, SciPy, Shapely 2 and Pillow. From the repository root run:

```sh
curl -fL 'https://download.bbbike.org/osm/bbbike/Helsinki/Helsinki.osm.pbf' -o /tmp/helsinki.osm.pbf
curl -fL 'https://kartta.hel.fi/ws/geoserver/avoindata/ows?service=WFS&version=1.0.0&request=GetFeature&typeName=avoindata:Kaupunginosajako&outputFormat=application%2Fjson&srsName=EPSG:4326' -o /tmp/helsinki-districts.json
python scripts/helsinki/build.py venues-and-routes /tmp/helsinki.osm.pbf /tmp/helsinki-districts.json dist/helsinki
python scripts/helsinki/build.py map /tmp/helsinki.osm.pbf /tmp/helsinki-districts.json dist/helsinki
```
