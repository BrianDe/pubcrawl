# Dublin atlas

Venue positions, public walking ways, the basemap and neighbourhood names are derived from © OpenStreetMap contributors, under the [Open Database Licence](https://www.openstreetmap.org/copyright). This edition uses the [BBBike Dublin extract](https://download.bbbike.org/osm/bbbike/Dublin/) dated 28 November 2026. The compiled Dublin venue and walking databases are available in `dist/dublin` under ODbL 1.0.

Additional on-premise licence classifications and premises names are derived from Ireland's [Revenue Commissioners register of renewed liquor licences](https://www.revenue.ie/en/corporate/information-about-revenue/statistics/excise/licences/liquor-licences.aspx), 3 November 2026 edition, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Licence references identify the matched register entries. The atlas selects, normalises, geocodes and deduplicates these public records.

Coverage includes Dublin city and surrounding suburbs within the bounds in `venues.py`. A named pub, bar, nightclub, beer garden or an explicit on-premise alcohol or licensing signal is required. Restaurant entries can require a meal. Hotel licence matches identify the hotel premises. Tags and register records can lag openings, changes of name and closures. Opening hours are not verified. Area filters use tagged addresses, mapped quarter boundaries and nearby Dublin postal districts. Remaining neighbourhood assignments are estimated from nearby mapped places.

Build from the checkout root using Python, pyosmium (the `osmium` package), NumPy, SciPy, Shapely, Pillow and xlrd.

```sh
python scripts/dublin/venues.py Dublin.osm.pbf liquor-licences.xls /tmp/dublin-venues.json
python scripts/dublin/network.py Dublin.osm.pbf /tmp/dublin-venues.json dist/dublin
python scripts/dublin/map.py Dublin.osm.pbf dist/dublin
```

Venue IDs use the OSM object type and ID, or a licence reference for an address-only match. Every included venue has an access point on the same connected walking network. Suggested venue connections and edited itineraries both follow the mapped pedestrian graph. All map and route files are bundled with the app.
