"""Build NYC routable drinking-venue records from public registers and mapped POIs."""
import argparse
import csv
import json
import math
import re
import subprocess
import tempfile
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from osgeo import gdal, ogr

ogr.UseExceptions()

BOROS = {'New York': 'Manhattan', 'Kings': 'Brooklyn', 'Bronx': 'Bronx',
         'Queens': 'Queens', 'Richmond': 'Staten Island'}
LICENSES = {
    'Restaurant': 'restaurant', 'Summer Restaurant': 'restaurant',
    'Food & Beverage Business': 'licensed', 'Summer Food & beverage business': 'licensed',
    'Winter Food & Beverage Business': 'licensed', 'Hotel': 'hotel', 'Cabaret': 'nightclub',
    'Night Club': 'nightclub', 'Restaurant Brewer': 'taproom', 'Concert Hall': 'venue',
    'Legitimate theatre': 'venue', 'Legitimate Theatre': 'venue', 'Winter Legitimate Theatre': 'venue',
    'Golf Venue': 'venue',
}
OSM_BARS = {'bar', 'pub', 'nightclub', 'biergarten'}
ALCOHOL_MANUFACTURING = re.compile(r'Brewer|Winery|Distill|Cidery|Craft Status', re.I)
NAMED_BAR = re.compile(r'\b(?:bar|tavern|pub|saloon|taproom|taphouse|biergarten|ale house|beer hall|cocktail lounge)\b', re.I)
AIRPORT = re.compile(r'\b(?:LAGUARDIA AIRPORT|JFK (?:INTL|INTERNATIONAL|AIRPORT|TERMINAL)|JOHN F KENNEDY (?:INT|AIRPORT))', re.I)
CORP = re.compile(r'\b(?:INCORPORATED|INC|CORPORATION|CORP|LLC|LIMITED LIABILITY COMPANY|LTD)\.?\s*$', re.I)
STREETS = {'street':'st', 'avenue':'ave', 'av':'ave','boulevard':'blvd','road':'rd','drive':'dr','lane':'ln',
           'place':'pl','parkway':'pkwy','pky':'pkwy','court':'ct','terrace':'ter','highway':'hwy','square':'sq',
           'east':'e','west':'w','north':'n','south':'s','saint':'st','fort':'ft','first':'1','second':'2','third':'3',
           'fourth':'4','fifth':'5','sixth':'6','seventh':'7','eighth':'8','ninth':'9','tenth':'10'}
FIELDS = ('name,amenity,craft,tourism,drink:beer,drink:wine,bar,addr:housenumber,addr:street,access,'
          'opening_hours,disused,closed,alt_name,short_name,old_name,brewery,shop')
OSM_FILTER = ("name IS NOT NULL AND (amenity IN ('bar','pub','nightclub','biergarten') OR bar='yes' OR "
              "craft IN ('distillery','brewery','winery') OR (amenity IN ('restaurant','cafe') AND "
              "(drink_beer IS NOT NULL OR drink_wine IS NOT NULL)))")


def norm(value):
    value = unicodedata.normalize('NFKD', value.casefold().replace('&',' and '))
    return ' '.join(re.findall(r'[a-z0-9]+', ''.join(c for c in value if not unicodedata.combining(c)).replace("'","").replace('’','')))


def name_key(value):
    return norm(CORP.sub('',value)).removeprefix('the ').replace(' ','')


def addr_key(value):
    value = re.split(r'\s*(?:,|\s+(?:STE|SUITE|APT|UNIT|STORE #|GROUND FLOOR)\b)',value, maxsplit=1,flags=re.I)[0]
    words = re.sub(r'(?<=\d)(?:st|nd|rd|th)\b','',norm(value)).split()
    return ' '.join(STREETS.get(w,w) for w in words)


def display(text):
    text=' '.join(text.split()).strip(' ,;')
    if text.isupper():
        text=re.sub(r"(?<=[’'])S\b","s",text.title())
        text=re.sub(r'\b(?:Nyc|Lgbtq|Bbq|Usa|Jfk|Llc|Amc|Rbf|Kfc)\b',lambda m:m[0].upper(),text)
        text=re.sub(r'\bMc([a-z])',lambda m:'Mc'+m[1].upper(),text)
    return re.sub(r"(?<=\d)(?:Th|Nd|St|Rd)\b",lambda m:m[0].lower(),text)


def dist(a,b):
    return math.hypot((a[0]-b[0])*84300,(a[1]-b[1])*111100)


def unique(xs):
    return list(dict.fromkeys(x for x in xs if x))


# Representative points on terminal footprints from the November 28, 2026 BBBike OSM extract.
TERMINALS = {
    'JFK': {'':(-73.779373,40.642948),'1':(-73.790489,40.642665),'4':(-73.782137,40.640704),
            '5':(-73.776055,40.646280),'7':(-73.782780,40.649638),'8':(-73.791360,40.647773)},
    'LGA': {'':(-73.873364,40.775714),'A':(-73.885159,40.773516),'B':(-73.872075,40.772898),
            'C':(-73.864113,40.770110)},
}
# Two mapped names at documented former addresses or names. Keep current state record and coordinates.
RELOCATED = {'osm-n13191522480':'sla-0340-25-103429','osm-n1942321062':'sla-0340-25-125842'}


def airport_site(row):
    text=' '.join(row[k] for k in ('Actual Address Of Premises','Additional Address Information','AKA Address')).upper()
    code='JFK' if re.search(r"\b(JFK|J F K|JOHN F\.? KENNEDY)\b",text) else 'LGA' if re.search(r"\b(LA ?GUARDIA|LGA)\b",text) else None
    term=re.search(r"\bTERM(?:INAL)?[ ,#-]+(?:NO\.? )?(ONE|[A-C1-8])\b",text)
    if not code and row['Zip Code'][:5] in ('11430','11371'):code='JFK' if row['Zip Code'][:5]=='11430' else 'LGA'
    if not code or (not term and not re.search(r'AIRP|ARPT|AIRPT|CONC|MARINE|TERMINAL',text)):return None
    key=term[1].replace('ONE','1') if term else ''
    return TERMINALS[code].get(key,TERMINALS[code]['']),('terminal' if key in TERMINALS[code] and key else 'airport')


def parse_point(raw):
    match=re.fullmatch(r'POINT\s*\(([-\d.]+) ([-\d.]+)\)', raw)
    return tuple(map(float,match.groups())) if match else None


class Areas:
    def __init__(self,path):
        self.cells=defaultdict(list)
        for feat in json.loads(path.read_text())['features']:
            g=ogr.CreateGeometryFromJson(json.dumps(feat['geometry']))
            west,east,south,north=g.GetEnvelope()
            rec=(feat['properties']['boroname'],feat['properties']['ntaname'],g)
            for x in range(int((west+180)*100),int((east+180)*100)+1):
                for y in range(int(south*100),int(north*100)+1): self.cells[x,y].append(rec)

    def area(self,point,boro=None):
        if not point:return None
        lng,lat=point
        p=ogr.Geometry(ogr.wkbPoint)
        p.AddPoint_2D(lng,lat)
        for b,a,g in self.cells.get((int((lng+180)*100),int(lat*100)),()):
            if (not boro or boro==b) and g.Contains(p):return b,a
        return None


def city_inspections(path):
    lookup=defaultdict(dict)
    for x in json.loads(path.read_text()):
        b=x.get('boro','')
        a=addr_key(x.get('building','')+' '+x.get('street',''))
        n=x.get('dba','').strip()
        if b in BOROS.values() and a and n and n!='N/A':
            try:p=(float(x['longitude']),float(x['latitude']))
            except (KeyError,ValueError):p=None
            lookup[b,a][name_key(n)] = (n,p)
    return lookup


def make(stable_id,name,point,area,address,kind,aliases):
    borough,neighborhood=area
    v=dict(id=stable_id,name=display(name),lng=round(point[0],6),lat=round(point[1],6),
                area=neighborhood,borough=borough,alsoIn=[borough] if borough!=neighborhood else [],
                address=display(address),kind=kind,types=[kind],aliases=unique(display(n) for n in aliases if name_key(n)!=name_key(name)))


    if neighborhood in ('John F. Kennedy International Airport','LaGuardia Airport') or AIRPORT.search(address):
        v['routable']=False
        v['accessNote']='Airport terminal access may require a boarding pass.'
    return v


def extract_osm(pbf,db):
    config_path=Path(gdal.FindFile('gdal','osmconf.ini'))
    with tempfile.TemporaryDirectory() as td:
        config=Path(td)/'osmconf.ini'
        config.write_text(re.sub('^attributes=.*','attributes='+FIELDS,config_path.read_text(),flags=re.M))
        subprocess.run(['ogr2ogr','-oo','CONFIG_FILE='+str(config),'-oo','INTERLEAVED_READING=YES','-f','GPKG',
                        str(db),str(pbf),'points','multipolygons','-where',OSM_FILTER],check=True)


def map_rows(db,areas):
    src=ogr.Open(str(db))
    for layername in ['points','multipolygons']:
        for feat in src.GetLayerByName(layername):
            t=feat.items()
            if t['access'] in ('private','no','members','permit') or t['disused']=='yes' or t['closed']=='yes' or t['opening_hours'] in ('off','closed'):
                continue
            p=feat.GetGeometryRef().PointOnSurface()
            xy=(p.GetX(),p.GetY())
            area=areas.area(xy)
            if not area:continue
            amenity=t['amenity']
            if amenity in OSM_BARS:kind=amenity
            elif t['bar']=='yes' and t['tourism']=='hotel':kind='hotel'
            elif t['bar']=='yes':kind='restaurant' if amenity in ('restaurant','cafe') else 'bar'
            elif amenity in ('restaurant','cafe') and any(t.get(key) not in (None,'','no','none','byo') for key in ('drink_wine','drink_beer')):kind='restaurant'
            elif t['craft'] in ('brewery','distillery','winery') and re.search(r'\b(taproom|brewpub|tasting room|bar)\b',t['name'],re.I):
                kind={'brewery':'taproom','distillery':'distillery','winery':'winery'}[t['craft']]
            else:continue
            if layername=='points':code='n'+t['osm_id']
            elif t.get('osm_way_id'):code='w'+t['osm_way_id']
            else:code='r'+t['osm_id']
            address=' '.join(v for v in (t['addr_housenumber'],t['addr_street']) if v)
            aliases=[s for k in ['alt_name','short_name'] for s in (t[k] or '').split(';') if s]
            yield make('osm-'+code,t['name'],xy,area,address,kind,aliases)


def read_venues(folder,output):
    areas=Areas(folder/'nta.geojson')
    inspection=city_inspections(folder/'inspection.json')
    rows=[]
    for r in csv.DictReader((folder/'sla.csv').open()):
        point=parse_point(r['Georeference'])
        area=areas.area(point)
        if area or r['Premises County'] in BOROS:
            # A few licenses have the wrong county. The address location determines the borough.
            r['borough']=area[0] if area else BOROS[r['Premises County']]
            rows.append(r)
    pending=defaultdict(list)
    for p in csv.DictReader((folder/'pending.csv').open()):
        ident=(p['Zip Code'][:5],addr_key(p['Actual Address Of Premises']),name_key(p['LegalName']))
        pending[ident].append(p)
    by_addr=defaultdict(set)
    for r in rows:
        p=parse_point(r['Georeference'])
        if p:by_addr[r['borough'],addr_key(r['Actual Address Of Premises'])].add(p)
    stats=Counter()
    venues=[]
    name_index=defaultdict(list)
    addr_index=defaultdict(list)
    local_index=defaultdict(list)
    def cell(v):
        return int((v['lng']+180)*1500),int(v['lat']*2000)

    def record(v):
        venues.append(v)
        local_index[cell(v)].append(v)
        for n in [v['name']]+v['aliases']:name_index[v['borough'],name_key(n)].append(v)
        if v['address']:addr_index[v['borough'],addr_key(v['address'])].append(v)

    def matching(v):
        candidates=[]
        keys=set(name_key(n) for n in [v['name']]+v['aliases'])-{''}
        for k in keys:candidates.extend(name_index[v['borough'],k])
        addr=addr_key(v['address'])
        for w in addr_index[v['borough'],addr]:
            wk=[name_key(n) for n in [w['name']]+w['aliases']]
            if any(min(len(k),len(other))>=6 and (k in other or other in k) for k in keys for other in wk):
                candidates.append(w)
        # Mapped names often drop a descriptive suffix such as 'Tavern' or 'Bar & Grill'.
        def base(n):
            n=re.sub(r"\b(?:bar and grill|bar & grill|tavern|restaurant|bar|pub|brewing company|brewery)\s*$","",n,flags=re.I)
            return name_key(n)
        bx,by=cell(v)
        basekey=base(v['name'])
        if len(basekey)>=5:
            for i in range(bx-1,bx+2):
                for j in range(by-1,by+2):
                    for w in local_index[i,j]:
                        if base(w['name'])==basekey and dist((v['lng'],v['lat']),(w['lng'],w['lat']))<=35:
                            candidates.append(w)
        ranked=sorted(((dist((v['lng'],v['lat']),(w['lng'],w['lat'])),i,w) for i,w in enumerate(candidates)),key=lambda row:row[:2])
        if ranked and (ranked[0][0]<65 or (addr and addr==addr_key(ranked[0][2]['address']) and ranked[0][0]<250)):return ranked[0][2]
        return None

    def merge(v,w):
        w['types']=unique(w['types']+v['types'])
        w['aliases']=unique(w['aliases']+[n for n in [v['name']]+v['aliases'] if name_key(n)!=name_key(w['name'])])
        for n in [v['name']]+v['aliases']:name_index[v['borough'],name_key(n)].append(w)

    permit_by_id={r['License Permit ID']:r for r in rows}
    for r in sorted(rows,key=lambda r:(r['Description'].startswith('Additional'),r['Description']=='Temporary retail',r['License Permit ID'])):
        lic=r['Description']
        kind=LICENSES.get(lic)
        name=r['DBA'].strip()
        legal=r['LegalName'].strip()
        address=r['Actual Address Of Premises'].strip()
        boro=r['borough']
        key=(boro,addr_key(address))
        inspection_at=inspection[key]
        public=inspection_at.get(name_key(name)) or inspection_at.get(name_key(legal))
        if not public and lic!='Temporary retail' and len(inspection_at)==1:public=next(iter(inspection_at.values()))
        if lic=='Temporary retail':
            applications=pending.get((r['Zip Code'][:5],key[1],name_key(legal)),[])
            classes={p['Description'] for p in applications}
            approved_kinds=unique(LICENSES[p['Description']] for p in applications if p['Description'] in LICENSES)
            if approved_kinds:
                kind=next((k for k in approved_kinds if k!='licensed'),approved_kinds[0])
                names=unique(p['DBA'] for p in applications if p['Description'] in LICENSES)
                if not name and len(names)==1:name=names[0]
                stats['classified active temporary permit']+=1
            elif classes:
                continue
        if not kind and lic=='Temporary retail' and public and (NAMED_BAR.search(name+' '+legal) or re.search(r'\b(restaurant|pizzeria|ramen|sushi|bistro|taqueria|steakhouse|brasserie)\b',name+' '+legal,re.I)):
            kind='restaurant'
        if not kind and ALCOHOL_MANUFACTURING.search(lic) and (public or NAMED_BAR.search(name+' '+legal)):
            kind='distillery' if 'distill' in lic.lower() else 'winery' if lic=='Winery' else 'taproom'
        if not kind and lic.startswith('Additional') and name:
            # An additional license can denote an unnamed counter, floor, or room.
            # Require an independently named food-service business or a specific trading name.
            parent=permit_by_id.get(r['Parent License ID'],{})
            independent=inspection_at.get(name_key(name))
            distinct=(name_key(name) not in {name_key(parent.get('DBA','')),name_key(legal)})
            generic=re.search(r'additional|addl? bar|floor|flr|beer.*wine|full liquor|add bar|^[{(]|\blevel\b|ground |mezzanine|side of|\b(rear|front|portable|terrace|lobby|basement|cellar|courtyard|kiosk|foyer|concession|station|gate|corridor|stand|balcony|patio|aisle|penthouse|deck|outdoor|rooftop|indoor|garden|pool|terminal|section|clubhouse|liquor|suite|counter|manager|mgt|mgr|hospitality|llc|inc|corp|corp\.)\b|[#/;]|\bbar ?\d|^the bar$|^bar$|^main |^bar |^downtown bar$|^north |^south |^east |^west |^lounge$|^grand lounge$|^club lounge$',name,re.I)
            if distinct and (independent or (not generic and NAMED_BAR.search(name))):
                kind='bar'
        if not kind:continue
        point=parse_point(r['Georeference'])
        area=areas.area(point,boro)
        if not area and public and public[1] and areas.area(public[1],boro):
            point=public[1];area=areas.area(point,boro);stats['health coordinate']+=1
        if not area and len(by_addr[key])==1:
            point=next(iter(by_addr[key]));area=areas.area(point,boro)
        airport=airport_site(r)
        approximation=None
        if airport and (not area or area[1] not in ('John F. Kennedy International Airport','LaGuardia Airport')):
            point,approximation=airport;area=areas.area(point);stats['airport area pin']+=1
        if not area:
            stats['no borough-verified coordinate']+=1;continue
        if not name and public:
            name=public[0];stats['health name']+=1
        if not name:name=CORP.sub('',legal).strip(' ,.') or legal
        if not name:continue
        if kind=='licensed' and NAMED_BAR.search(name):kind='pub' if re.search(r'\b(pub|tavern|ale house)\b',name,re.I) else 'bar'
        aliases=[s.strip() for s in re.split(r'\s*;\s*|\s+/\s+',r['DBA']) if s.strip()] if r['DBA'] else []
        if not r['DBA'] and legal:aliases.append(legal)
        v=make('sla-'+r['License Permit ID'],name,point,area,address,kind,aliases)
        if approximation:
            v['accessNote']+=' Map position is approximate for the '+approximation+'.'
        if kind=='restaurant' and NAMED_BAR.search(name) and not re.search(r'\b(salad|juice|sushi|ramen|noodle|oyster|seafood|dessert|chocolate|gelato|yogurt|ice cream|poke|raw) bar\b',name,re.I):
            v['types'].append('pub' if re.search(r'\b(pub|tavern|ale house)\b',name,re.I) else 'bar')
        w=matching(v)
        if w:merge(v,w);stats['merged state']+=1
        else:record(v);stats['state venues']+=1
    db=folder/'osm.gpkg'
    if not db.exists():extract_osm(folder/'newyork.osm.pbf',db)
    state_by_id={v['id']:v for v in venues}
    for v in map_rows(db,areas):
        current=state_by_id.get(RELOCATED.get(v['id']))
        if current:
            merge(v,current)
            stats['merged OSM']+=1
            continue
        w=matching(v)
        if w:
            merge(v,w)
            if len(v['name'])<len(w['name'])+10 and (len(v['name'])>3 or name_key(v['name'])==name_key(w['name'])):
                oldname=w['name'];w['name']=v['name']
                w['aliases']=unique([n for n in w['aliases']+[oldname] if n!=w['name']])
            w['kind']=v['kind']
            stats['merged OSM']+=1
        else:record(v);stats['new OSM']+=1
    output.write_text(json.dumps(sorted(venues,key=lambda v:v['id']),ensure_ascii=False,separators=(',',':')))
    print(dict(stats));print('By borough:',dict(Counter(v['borough'] for v in venues)));print('By type:',dict(Counter(v['kind'] for v in venues)))
    print('Total:',len(venues))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('inputs',type=Path);ap.add_argument('output',type=Path)
    args=ap.parse_args()
    read_venues(args.inputs,args.output)
