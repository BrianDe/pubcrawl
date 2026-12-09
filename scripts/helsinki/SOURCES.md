# Helsinki walking atlas

Venue names, map features and walkable streets come from the [BBBike Helsinki OpenStreetMap extract](https://download.bbbike.org/osm/bbbike/Helsinki/). The snapshot used here is dated 5 December 2026. The venue atlas, map and routing data contain [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) data under the [Open Database Licence](https://opendatacommons.org/licenses/odbl/1-0/).

The City of Helsinki's [Kaupunginosajako district boundaries](https://kartta.hel.fi/ws/geoserver/avoindata/ows?service=WFS&request=GetCapabilities), retrieved on 8 December 2026, supply district names and keep Helsinki venues distinct from neighbouring municipalities.

The catalogue also uses two sources retrieved on 9 December 2026.

- The [City of Helsinki Service Map](https://servicemap.hel.fi/) supplies [Helsinki bars and pubs, service 869](https://api.hel.fi/servicemap/v2/unit/?service=869&municipality=helsinki). Its data is licensed under [CC BY 4.0](https://www.hel.fi/palvelukarttaws/restpages/index_en.html).
- The Finnish Supervisory Agency (Lupa- ja valvontavirasto) publishes the [Alkoholielinkeinorekisteri](https://avoindata.suomi.fi/data/fi/dataset/alkoholielinkeinorekisteri) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The active on-premises licences dated 7 December 2026 were matched by trading name and street address to mapped visitor venues.

The reviewed matches are recorded in `reviewed-venues.json` with their city unit ID, licence number, or both. Names, coordinates and classifications have been reconciled across sources. Distinct branches keep separate stops. The catalogue includes pubs, bars, beer gardens, nightclubs, hotel bars and licensed restaurants and cafés. It covers city districts inside the map window and venues within 90 metres of the connected walking network. Ferry-only islands and venues without a suitable pedestrian connection are outside this walking atlas. Venue listings can lag changes in trading names and public access.

To rebuild, install osmium, NumPy, SciPy, Shapely 2 and Pillow. From the repository root run:

```sh
curl -fL 'https://download.bbbike.org/osm/bbbike/Helsinki/Helsinki.osm.pbf' -o /tmp/helsinki.osm.pbf
curl -fL 'https://kartta.hel.fi/ws/geoserver/avoindata/ows?service=WFS&version=1.0.0&request=GetFeature&typeName=avoindata:Kaupunginosajako&outputFormat=application%2Fjson&srsName=EPSG:4326' -o /tmp/helsinki-districts.json
python scripts/helsinki/build.py venues-and-routes /tmp/helsinki.osm.pbf /tmp/helsinki-districts.json dist/helsinki
python scripts/helsinki/build.py map /tmp/helsinki.osm.pbf /tmp/helsinki-districts.json dist/helsinki
```
