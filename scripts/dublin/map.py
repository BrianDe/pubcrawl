"""Render the local Dublin basemap from the same OSM extract as the walking graph."""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import osmium
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import from_wkb
from shapely.geometry import LineString, box
from shapely.ops import polygonize, unary_union


RADIUS, UNIT, TILE = 6378137, 3., 2048
LAND, WATER, GREEN = '#eeeada', '#afcfcb', '#cbd7b9'
ROADS = {'motorway':6,'trunk':6,'primary':5,'secondary':5,'tertiary':4,'residential':3,'unclassified':3,
         'living_street':3,'pedestrian':2,'footway':1,'path':1,'steps':1,'service':1,'cycleway':1}


def run(pbf, directory, bounds, unit=UNIT):
    west,south,east,north=bounds
    merc_w=RADIUS*math.radians(west-.007)
    merc_n=RADIUS*math.asinh(math.tan(math.radians(north+.005)))
    def project(lon,lat):
        return ((RADIUS*math.radians(lon)-merc_w)/unit,
                (merc_n-RADIUS*math.asinh(math.tan(math.radians(lat))))/unit)
    out=Path(directory); (out/'tiles').mkdir(parents=True, exist_ok=True)
    w,h=project(east+.007,south-.005)
    cols,rows=math.ceil(w/TILE), math.ceil(h/TILE)
    write=dict(width=cols*TILE,height=rows*TILE,tileSize=TILE,columns=cols,rows=rows,
               westMercator=merc_w,northMercator=merc_n,metersPerUnit=unit,tileExtension='webp')
    (out/'config.json').write_text(json.dumps(write, indent=2)+'\n')
    layers=defaultdict(list); coasts=[]; streets=[]; places=[]
    def add(kind,points,holes=()):
        xs,ys=zip(*points)
        for y in range(max(0,int(min(ys)//TILE)),min(rows,int(max(ys)//TILE)+1)):
            for x in range(max(0,int(min(xs)//TILE)),min(cols,int(max(xs)//TILE)+1)):
                layers[x,y].append((kind,points,holes))
    factory=osmium.geom.WKBFactory()
    source=osmium.FileProcessor(pbf).with_locations().with_areas().with_filter(
        osmium.filter.KeyFilter('place','highway','waterway','natural','leisure','landuse','building'))
    for obj in source:
        t=obj.tags
        if obj.is_node() and t.get('place') in {'suburb','quarter','neighbourhood','town','village'} and t.get('name'):
            places.append((t.get('name:en') or t['name'],*project(obj.location.lon,obj.location.lat)))
        elif obj.is_way():
            road=ROADS.get(t.get('highway','')); stream=t.get('waterway') in {'river','canal','stream'}
            coast=t.get('natural')=='coastline'
            if not (road or stream or coast) or t.get('area')=='yes': continue
            pts=[project(n.lon,n.lat) for n in obj.nodes if n.location.valid()]
            if len(pts)<2: continue
            if coast: coasts.append(LineString(pts))
            elif stream: add(2,pts)
            else:
                add(4+road,pts)
                if road>=3 and t.get('name') and len(pts)>1:
                    line=LineString(pts)
                    if line.length>60:
                        p=line.interpolate(.5,normalized=True)
                        a=line.interpolate(max(0,line.length/2-12)); b=line.interpolate(min(line.length,line.length/2+12))
                        angle=math.degrees(math.atan2(b.y-a.y,b.x-a.x))
                        streets.append((road, t['name'],p.x,p.y, (angle+90)%180-90))
        elif obj.is_area():
            if t.get('natural')=='water' or t.get('waterway')=='riverbank': kind=1
            elif t.get('leisure') in {'park','garden','golf_course','pitch'} or t.get('landuse') in {'forest','grass','recreation_ground','meadow','village_green','cemetery'} or t.get('natural') in {'wood','heath','scrub'}:kind=0
            elif t.get('building') and t.get('name') and not t.get('natural'): kind=3
            else:continue
            try: geom=from_wkb(bytes.fromhex(factory.create_multipolygon(obj)))
            except (RuntimeError,ValueError):continue
            for polygon in geom.geoms:
                points=[project(x,y) for x,y in polygon.exterior.coords]
                holes=[[project(x,y) for x,y in ring.coords] for ring in polygon.interiors]
                add(kind,points,holes)
    # Classify the two sides of mapped coastlines. OSM puts land on the left
    # of directed coastlines (the sign flips in screen coordinates).
    bounds=box(0,0,cols*TILE,rows*TILE)
    pieces=[g.intersection(bounds) for g in coasts if g.intersects(bounds)]
    sea=[]
    for p in polygonize(unary_union([bounds.boundary,*pieces])):
        touching=[g for g in coasts if p.boundary.intersection(g).length>3]
        if not touching: continue
        g=max(touching,key=lambda line:p.boundary.intersection(line).length)
        test=p.boundary.intersection(g)
        line=max(getattr(test,'geoms',[test]),key=lambda v:v.length)
        mid=g.project(line.interpolate(.5,normalized=True)); a=g.interpolate(max(0,mid-.3)); b=g.interpolate(min(g.length,mid+.3))
        dx,dy=b.x-a.x,b.y-a.y; norm=math.hypot(dx,dy)
        if not norm:continue
        from shapely.geometry import Point
        if p.covers(Point((a.x+b.x)/2-dy/norm*.1,(a.y+b.y)/2+dx/norm*.1)):
            sea.append(p)
    for p in sea:
        add(-1,list(p.exterior.coords),[list(r.coords) for r in p.interiors])
    fontpath='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    font=ImageFont.truetype(fontpath,13); big=ImageFont.truetype(fontpath,18)
    overview=Image.new('RGB',(cols*192,rows*192),LAND)
    for y in range(rows):
        for x in range(cols):
            im=Image.new('RGB',(TILE,TILE),LAND); draw=ImageDraw.Draw(im); ox,oy=x*TILE,y*TILE
            def relative(pts):return [(round(a-ox),round(b-oy)) for a,b in pts]
            for kind,points,holes in sorted(layers[x,y],key=lambda el:.5 if el[0]==-1 else el[0]):
                pts=relative(points)
                if kind in {-1,0,1,3}:
                    draw.polygon(pts,fill={-1:WATER,0:GREEN,1:WATER,3:'#dcd7c6'}[kind])
                    for hole in holes: draw.polygon(relative(hole), fill=LAND)
                elif kind==2:draw.line(pts,fill=WATER,width=2)
                else:
                    size=kind-4
                    draw.line(pts,fill='#d4cebd' if size<3 else '#c7c0aa',width=size+2)
                    draw.line(pts,fill='#f7f4e8' if size<5 else '#f5e4b5',width=size)
            taken=set()
            for name,px,py in places:
                a,b=px-ox,py-oy
                if 0<a<TILE and 0<b<TILE and (int(a//110),int(b//48)) not in taken:
                    draw.text((a,b),name,anchor='mm',font=big,fill='#586650',stroke_width=2,stroke_fill=LAND)
                    taken.add((int(a//110),int(b//48)))
            for _,name,px,py,angle in sorted(streets,reverse=True):
                a,b=px-ox,py-oy
                if not 50<a<TILE-50 or not 20<b<TILE-20:continue
                cell=(int(a//110),int(b//48))
                if cell in taken:continue
                taken.add(cell)
                label=Image.new('RGBA',(math.ceil(font.getlength(name))+8,22))
                ImageDraw.Draw(label).text((label.width/2,11),name,font=font,anchor='mm',fill='#6e6959',stroke_width=1,stroke_fill=LAND)
                label=label.rotate(-angle,resample=Image.Resampling.BICUBIC,expand=True)
                im.paste(label,(int(a-label.width/2),int(b-label.height/2)),label)
            im.save(out/'tiles'/f'{x}-{y}.webp',quality=82,method=4)
            overview.paste(im.resize((192,192),Image.Resampling.LANCZOS),(192*x,192*y))
    overview.save(out/'map-overview.webp',quality=86)
    print(cols,rows,'map tiles and overview',flush=True)


if __name__=='__main__':
    from venues import WEST, SOUTH, EAST, NORTH
    run(*sys.argv[1:], (WEST, SOUTH, EAST, NORTH))
