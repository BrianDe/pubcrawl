"""Render the offline NYC basemap. See map-sources.md for the input datasets."""
import argparse
import json
import math
import multiprocessing
from collections import defaultdict
from pathlib import Path

from osgeo import gdal, ogr, osr
from PIL import Image, ImageDraw, ImageFont

WEST, NORTH, UNIT, TILE, COUNT = -74.27, 40.925, 4, 2048, 8
RADIUS = 6378137
ORIGIN = (RADIUS * math.radians(WEST), RADIUS * math.asinh(math.tan(math.radians(NORTH))))
LAND, WATER, PARK, CONTEXT = '#eeeada', '#accbc9', '#ccdab9', '#dfdfd3'
FONT_DIR = Path('/usr/share/fonts/truetype/dejavu')
layers = defaultdict(list)
labels = defaultdict(list)


def pixels(x, y, *unused):
    return ((x - ORIGIN[0]) / UNIT, (ORIGIN[1] - y) / UNIT)


def wgs_pixels(lon, lat):
    return pixels(RADIUS * math.radians(lon), RADIUS * math.asinh(math.tan(math.radians(lat))))


def tile_keys(bounds):
    left, top, right, bottom = bounds
    for y in range(max(0, math.floor(top / TILE)), min(COUNT, math.floor(bottom / TILE) + 1)):
        for x in range(max(0, math.floor(left / TILE)), min(COUNT, math.floor(right / TILE) + 1)):
            yield x, y


def label(rank, name, point, angle=0):
    x, y = point
    if name:
        labels[int(x // TILE), int(y // TILE)].append((rank, name, x, y, angle))


def dataset(source, name=None):
    ds = ogr.Open(str(source))
    layer = ds.GetLayerByName(name) if name else ds.GetLayer()
    source_crs = layer.GetSpatialRef().Clone()
    target_crs = osr.SpatialReference()
    target_crs.ImportFromEPSG(3857)
    for crs in (source_crs, target_crs):
        crs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return ds, layer, osr.CoordinateTransformation(source_crs, target_crs)


def load_polygons(path, kind):
    ds, layer, project = dataset(path)
    for feature in layer:
        geom = feature.GetGeometryRef()
        if not geom:
            continue
        if kind == 'county' and feature['GEOID'] in {'36005', '36047', '36061', '36081', '36085'}:
            continue
        if kind == 'water' and feature['feat_code'] == '2650':  # Beach areas
            continue
        if kind == 'park' and (feature['retired'] or feature['typecategory'] in
                                {'Buildings/Institutions', 'Operations', 'Lot', 'Waterfront Facility'}):
            continue
        geom = geom.Clone()
        geom.Transform(project)
        geom = geom.SimplifyPreserveTopology(2.5)
        if kind == 'area':
            if feature['ntatype'] == '0':
                label(0, feature['ntaname'].replace('-', ' – '), pixels(*geom.PointOnSurface().GetPoint()))
            continue
        if kind == 'park' and float(feature['acres'] or 0) > 25:
            label(1, feature['signname'], pixels(*geom.PointOnSurface().GetPoint()))
        for poly in (list(geom) if geom.GetGeometryName() == 'MULTIPOLYGON' else [geom]):
            if poly.GetGeometryName() != 'POLYGON':
                continue
            rings = [[pixels(*p) for p in ring.GetPoints()] for ring in poly]
            if not rings or len(rings[0]) < 3:
                continue
            minx, maxx, miny, maxy = poly.GetEnvelope()
            bounds = (*pixels(minx, maxy), *pixels(maxx, miny))
            priority = {'county': 0, 'borough': 1, 'park': 2, 'water': 3}[kind]
            for key in tile_keys(bounds):
                layers[key].append((priority, rings))


def street_label(name):
    words = {'Street': 'St', 'Avenue': 'Ave', 'Boulevard': 'Blvd', 'Road': 'Rd', 'Parkway': 'Pkwy',
             'Place': 'Pl', 'North': 'N', 'South': 'S', 'East': 'E', 'West': 'W', 'Drive': 'Dr'}
    return ' '.join(words.get(word, word) for word in name.title().split())


def load_roads(path):
    ds, layer, project = dataset(path, 'lion')
    layer.SetAttributeFilter("FeatureTyp IN ('0','6','C','A') AND SegmentTyp <> 'G'")
    wanted = {'FeatureTyp', 'SegmentTyp', 'Street', 'RW_TYPE', 'StreetWidth_Min', 'Number_Travel_Lanes'}
    layer.SetIgnoredFields([field.GetName() for field in layer.schema if field.GetName() not in wanted])
    indices = {name: layer.GetLayerDefn().GetFieldIndex(name) for name in wanted}
    for feature in layer:
        geom = feature.GetGeometryRef()
        if not geom:
            continue
        name = feature.GetField(indices['Street']) or ''
        try:
            roadtype = int(feature.GetField(indices['RW_TYPE']))
        except (ValueError, TypeError):
            roadtype = 0
        if roadtype in {12, 14}:
            continue
        width = feature.GetField(indices['StreetWidth_Min']) or 0
        lanes = int((feature.GetField(indices['Number_Travel_Lanes']) or '').strip() or '0')
        major = (roadtype in {2, 3, 4} or lanes >= 3 or width >= 65 or name == 'BROADWAY')
        minor = feature.GetField(indices['FeatureTyp']) == 'A' or roadtype in {6, 10, 13}
        rank = 4 if minor else (6 if major else 5)
        geom = geom.GetLinearGeometry()
        geom.Transform(project)
        for line in (list(geom) if geom.GetGeometryName() == 'MULTILINESTRING' else [geom]):
            pts = [pixels(*p) for p in line.GetPoints()]
            if len(pts) < 2:
                continue
            minx, maxx, miny, maxy = line.GetEnvelope()
            for key in tile_keys((*pixels(minx, maxy), *pixels(maxx, miny))):
                layers[key].append((rank, pts))
            if not minor and name and name not in {'UNNAMED STREET', 'DRIVEWAY', 'PEDESTRIAN PATH', 'ALLEY'}:
                x0, y0 = pts[0]
                x1, y1 = pts[-1]
                length = math.hypot(x1 - x0, y1 - y0)
                if length > 22:
                    angle = (math.degrees(math.atan2(y1-y0, x1-x0)) + 90) % 180 - 90
                    label(2 if major else 3, street_label(name), ((x0+x1)/2, (y0+y1)/2), angle)


def draw_tile(key):
    x, y = key
    ox, oy = x*TILE, y*TILE
    image = Image.new('RGB', (TILE,TILE), WATER)
    draw = ImageDraw.Draw(image)
    def local(points):
        return [(round(a-ox), round(b-oy)) for a, b in points]
    styles = {4: (1, '#d0cbb9'), 5: (3, '#faf7ec'), 6: (4, '#f6e5b7')}
    for rank, shape in sorted(layers[key], key=lambda pair:pair[0]):
        if rank < 4:
            fill = [CONTEXT, LAND, PARK, WATER][rank]
            draw.polygon(local(shape[0]), fill=fill)
            for ring in shape[1:]:
                draw.polygon(local(ring), fill=WATER if rank < 2 else LAND)
        else:
            width, color = styles[rank]
            draw.line(local(shape), fill=color, width=width)
    fonts = [ImageFont.truetype(str(FONT_DIR / f), size) for f,size in
             [('DejaVuSans-Bold.ttf', 17), ('DejaVuSans-Oblique.ttf', 14), ('DejaVuSans.ttf', 13), ('DejaVuSans.ttf', 12)]]
    occupied = set()
    repeats = set()
    for rank, name, wx, wy, angle in sorted(labels[key], key=lambda item: item[0]):
        if rank > 1 and (name, int(wx/420), int(wy/420)) in repeats:
            continue
        cx, cy = int(wx-ox), int(wy-oy)
        font = fonts[rank]
        width = math.ceil(font.getlength(name)) + 6
        if width > TILE/3:
            continue
        height = font.size + 9
        rad = math.radians(angle)
        dx = (abs(width*math.cos(rad)) + abs(height*math.sin(rad)))/2
        dy = (abs(width*math.sin(rad)) + abs(height*math.cos(rad)))/2
        if cx-dx < 2 or cy-dy < 2 or cx+dx > TILE-2 or cy+dy > TILE-2:
            continue
        cells = {(a,b) for a in range(int((cx-dx-5)//42), int((cx+dx+5)//42)+1)
                       for b in range(int((cy-dy-3)//24), int((cy+dy+3)//24)+1)}
        if cells & occupied:
            continue
        occupied |= cells
        repeats.add((name, int(wx/420), int(wy/420)))
        glyph = Image.new('RGBA', (width, height))
        color = ['#405851', '#55734c', '#756c58', '#787263'][rank]
        ImageDraw.Draw(glyph).text((width/2,height/2), name, font=font, anchor='mm',
                                   fill=color, stroke_width=1, stroke_fill=LAND)
        rotated = glyph.rotate(-angle, Image.Resampling.BICUBIC, expand=True)
        image.paste(rotated, (cx-rotated.width//2, cy-rotated.height//2), rotated)
    image.save(OUT / 'tiles' / f'{x}-{y}.webp', quality=78, method=3)
    thumb = image.resize((256,256), Image.Resampling.LANCZOS)
    return x,y,thumb.tobytes()


def generate(source, lion, out, workers):
    global OUT
    OUT = out
    (out / 'tiles').mkdir(parents=True, exist_ok=True)
    config = dict(width=TILE*COUNT, height=TILE*COUNT, tileSize=TILE, columns=COUNT, rows=COUNT,
                  westMercator=ORIGIN[0], northMercator=ORIGIN[1], metersPerUnit=UNIT, tileExtension='webp')
    (out / 'config.json').write_text(json.dumps(config, indent=2) + '\n')
    for kind, fname in [('county','surround'),('borough','boroughs'),('park','parks'),('water','hydro'),('area','nta')]:
        load_polygons(source/(fname+'.geojson'),kind)
    load_roads(lion)
    print('Loaded map features. Rendering tiles.', flush=True)
    overview = Image.new('RGB', (256*COUNT,256*COUNT))
    keys = [(x,y) for y in range(COUNT) for x in range(COUNT)]
    with multiprocessing.get_context('fork').Pool(workers) as pool:
        for x,y,data in pool.imap_unordered(draw_tile,keys):
            overview.paste(Image.frombytes('RGB',(256,256),data),(256*x,256*y))
    draw = ImageDraw.Draw(overview)
    borough = ImageFont.truetype(str(FONT_DIR/'DejaVuSerif-Bold.ttf'),24)
    water = ImageFont.truetype(str(FONT_DIR/'DejaVuSerif-Italic.ttf'),16)
    for name, lon, lat, is_land in [
        ('Manhattan',-73.966,40.782,True), ('Brooklyn',-73.945,40.649,True),
        ('Queens',-73.818,40.728,True), ('The Bronx',-73.866,40.856,True),
        ('Staten Island',-74.146,40.578,True), ('Upper Bay',-74.054,40.651,False),
        ('Jamaica Bay',-73.857,40.609,False), ('Lower Bay',-74.066,40.535,False),
    ]:
        x,y = wgs_pixels(lon,lat)
        draw.text((x/8,y/8),name,anchor='mm',font=borough if is_land else water,
                  fill='#53624f' if is_land else '#567a7c',stroke_width=2,stroke_fill=LAND if is_land else WATER)
    overview.save(out/'map-overview.webp',quality=84,method=4)


if __name__ == '__main__':
    gdal.UseExceptions()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('geometry_directory', type=Path)
    parser.add_argument('lion_gdb', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    generate(args.geometry_directory, args.lion_gdb, args.output, args.workers)
