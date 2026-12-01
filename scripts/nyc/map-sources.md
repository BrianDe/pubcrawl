# New York City basemap

The WebP overview and 64 detail tiles bundle municipal cartography at a fixed Web Mercator scale. The map covers all five boroughs, with neighboring land in a muted shade. The geographic input files were retrieved on December 1, 2026.

| Input filename | Source |
| --- | --- |
| `lion.gdb` | NYC Department of City Planning [LION 26D](https://s-media.nyc.gov/agencies/dcp/assets/files/zip/data-tools/bytes/lion/nyclion_26d.zip) |
| `boroughs.geojson` | NYC Department of City Planning [Borough Boundaries](https://data.cityofnewyork.us/resource/gthc-hcne.geojson?$limit=10) |
| `nta.geojson` | NYC Department of City Planning [2020 Neighborhood Tabulation Areas](https://data.cityofnewyork.us/resource/9nt8-h7nd.geojson?$limit=500) |
| `parks.geojson` | NYC Parks [Parks Properties](https://data.cityofnewyork.us/resource/enfh-gkve.geojson?$limit=10000) |
| `hydro.geojson` | NYC Office of Technology and Innovation [Planimetric Database, Hydrography](https://data.cityofnewyork.us/resource/pjs3-c3z5.geojson?$limit=30000) |
| `surround.geojson` | US Census Bureau [2023 county cartographic boundaries, 1:500,000](https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_county_500k.zip) |

Download the inputs above and unzip LION. Prepare the neighboring land polygons from the national counties archive with GDAL.

```sh
ogr2ogr -f GeoJSON surround.geojson /vsizip/path/to/cb_2023_us_county_500k.zip \
  -spat -74.33 40.46 -73.65 40.95 -clipsrc -74.33 40.46 -73.65 40.95 \
  -where "GEOID NOT IN ('36005','36047','36061','36081','36085')" -select GEOID,NAME
```

Regenerate from the checkout root on Linux with Python, GDAL's Python bindings, Pillow with WebP support, and DejaVu fonts.

```sh
python3 scripts/nyc/map.py /path/to/map-inputs /path/to/lion.gdb dist/nyc
```
