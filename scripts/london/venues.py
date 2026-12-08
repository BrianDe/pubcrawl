"""Merge the London atlas, OSM features and the 33 London FHRS council lists."""
import sys, json, re, math, unicodedata, html
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from xml.etree import ElementTree as XML
from shapely.geometry import Point,shape
from shapely import STRtree
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from build_street_graph import venues_from_checkout

root=Path(sys.argv[1])
boroughs=json.loads((root/'borough.json').read_text())['features']
boundaries=STRtree([shape(f['geometry']) for f in boroughs])
def borough(x,y):
    ids=boundaries.query(Point(x,y),predicate='intersects')
    return boroughs[ids[0]]['properties']['name'] if len(ids) else None

osm=json.loads((root/'osm.json').read_text())
districts=defaultdict(list)
def xy(x,y):return x*69285,y*111240
for key,x,y,t in osm:
    if t.get('place') in ('suburb','town','quarter','village') and not re.search(r'estate|district|london borough',t['name'],re.I):
        districts[borough(x,y)].append((xy(x,y),t['name']))
trees={b:cKDTree([p for p,_ in rows]) for b,rows in districts.items()}
def area(x,y,b):
    if b in trees:
        d,i=trees[b].query(xy(x,y))
        if d<1950:return districts[b][i][1]
    return b

def norm(n):
    s=unicodedata.normalize('NFKD',n.lower()).encode('ascii','ignore').decode()
    return re.sub('[^a-z0-9]','',re.sub(r'\b(the|and|limited|ltd|public house|ph|plc)\b','',s))
pc=re.compile(r'\b[A-Z]{1,2}\d[\dA-Z]?\s*\d[A-Z]{2}\b',re.I)
def postcode(p):
    m=pc.search(p.get('address',''))
    return norm(m[0]) if m else ''
def clean(n):
    n=re.sub(r'\s+(ltd\.?|limited|p\.?h\.?|public house)$','',html.unescape(n).strip(),flags=re.I)
    return n.title() if n.isupper() and len(n)>5 else n
def types(n,default):
    if re.search(r'\b(tap ?room|brewpub|brew house|brewhouse)\b',n,re.I):return ['taproom']
    if re.search(r'\bnight ?club\b',n,re.I):return ['nightclub']
    if re.search(r'\bhotel\b',n,re.I) and default!='pub':return ['hotel','bar']
    if default in ('pub','licensed') and re.search(r'\b(bar|cocktails?)\b',n,re.I):return ['bar']
    if default=='licensed' and re.search(r'\b(pub|micropub|arms|tavern|inn|free house|wetherspoons?)\b',n,re.I):return ['pub']
    if default=='licensed' and re.search(r'\b(enoteca|lounge|wine)\b',n,re.I):return ['bar']
    return [default]
badbar=re.compile(r'\b(hand roll|crussh|shake|wimpy|puccino|laksa|espresso|cappuccino|gnocchi|salt beef|hummus|matcha|refreshment|buffet|sandwhich|sandwitch|gelato|salad|sandwich|snack|juice|milk|sushi|dessert|smoothie|coffee|noodle|bagel|fish|oyster|grill kebab|poke|chocolate|shisha|pasta|ice cream|bubble|protein|nail|beauty|candy|fruit|deli|yoghurt|breakfast|noodles|brow|bake|oxygen|tea|waffle|cereal|sandwiches|ramen|energy|doughnut|cookie|no alcohol|alcohol free|kitchen only|school|nursery|off licence)\b',re.I)
barname=re.compile(r'\b(be at one|wetherspoons?|brewdog|flight club|all bar one|slug (?:and|&) lettuce|simmons bar|pub|micropub|bar|tavern|tap ?room|brewpub|cocktails?|wine lounge|alehouse|beer garden|bierkeller|night ?club)\b',re.I)
restricted=re.compile(r'\b(members?|private|legion|association|theatre|stadium|bowls|rugby|members|club|cabaret|casino|bannatyne|social club|golf club|football club|tennis club|cricket club|rugby club|bowls club|sports club|working men|conservative club|rfc|masonic|clubhouse|yacht club|rowing club|lawn tennis|bowling club|university|students? union)\b',re.I)
grid=defaultdict(list)
venues={}
def cell(x,y):return tuple(int(v//300) for v in xy(x,y))
def add(p):
    grid[cell(p['lon'],p['lat'])].append(p)
    venues[p['id']]=p
def nearby(p):
    x,y=p['lon'],p['lat'];u,v=cell(x,y)
    for i in range(u-1,u+2):
        for j in range(v-1,v+2):
            for q in grid[i,j]:
                d=math.dist(xy(x,y),xy(q['lon'],q['lat']))
                if d<280:yield d,q
def merge(p):
    name=norm(p['name'])
    match=venues.get(p['id'])
    best=0
    if not match:
        for d,q in nearby(p):
            same=postcode(p) and postcode(p)==postcode(q)
            if d>150 and not same:continue
            if d>65 and postcode(p) and postcode(q) and not same and p['name']==q['name']:continue
            for other in [q['name'],*q.get('aliases',[])]:
                a=norm(other)
                if not a or not name:continue
                if name==a:score=1
                elif d<100 or same:
                    score=SequenceMatcher(None,a,name).ratio()
                    if min(len(a),len(name))>=5 and (a in name or name in a) and (same or d<65):
                        score=max(score,.91)
                    if score<(.80 if same or d<35 else .89):continue
                else:continue
                if score-d/1800>best:best=score-d/1800;match=q
    if match:
        if norm(match['name'])!=name and p['name'] not in match.get('aliases',[]):
            match.setdefault('aliases',[]).append(p['name'])
        if p.get('hotel'):match['hotel']=p['hotel']
        if 'types' not in match or p.get('hotel'):match['types']=p['types']
        if not match.get('address') or match['address']==match.get('area'):match['address']=p.get('address','')
        if not postcode(match) and postcode(p):
            match['address']=', '.join(filter(None,[match.get('address'),pc.search(p['address'])[0]]))
        if not match.get('accessNote') and p.get('restricted'):
            match.update(restricted=True, accessNote=p['accessNote'])
        return
    add(p)

for p in venues_from_checkout(Path.cwd()):
    p['borough']=borough(p['lon'],p['lat'])
    add(p)

def make(key,x,y,name,address,kind):
    b=borough(x,y)
    if not b:return None
    p=dict(id=key,lon=round(x,6),lat=round(y,6),name=name,address=address,borough=b,area=area(x,y,b),types=kind)
    if restricted.search(name) and 'flight club' not in name.lower():
        p.update(restricted=True,accessNote='Check entry or membership requirements')
    if b=='Hillingdon' and x<-.414 and 51.454<y<51.476:p['area']='Heathrow'
    if (x<-.414 and 51.454<y<51.476 and b=='Hillingdon') or re.search(r'airside|departures lounge',address,re.I):
        p.update(routable=False,accessNote='Airport access restrictions · walking directions unavailable')
    return p

hotels={'w95199889':['American Bar','Beaufort Bar'],'w26707058':['Connaught Bar','Coburg Bar','The Red Room'],
        'w26707112':["Claridge’s Bar",'The Fumoir'],'r9261429':['Artesian'],'w26706806':['The Rivoli Bar'],
        'w26706894':['Vesper Bar'],'r1967702':['Scarfes Bar'],'n2843902493':['GŎNG'],
        'r5485995':['Velvet by Salvatore Calabrese'],'w28967337':['Lyaness','12th Knot']}
for key,x,y,t in osm:
    name=t['name'];a=t.get('amenity','')
    address=', '.join(filter(None,[' '.join(filter(None,[t.get('addr:housenumber'),t.get('addr:street')])),t.get('addr:postcode')]))
    if key in hotels:
        address={'w26707058':'Carlos Place, W1K 2AL','n2843902493':'The Shard, 31 St Thomas Street, SE1 9QU','w28967337':'20 Upper Ground, SE1 9PD'}.get(key,address)
        for bar in hotels[key]:
            p=make('hotel-'+norm(bar),x,y,bar,address,['hotel','bar'])
            if p and bar=='GŎNG':p['area']='London Bridge'
            if p:p['hotel']=name;merge(p)
        continue
    if t.get('disused')=='yes' or t.get('opening_hours') in ('off','closed') or t.get('alcohol')=='no':continue
    evidence=any(t.get(k) in ('yes','only','served') for k in ('bar','alcohol','taproom','drink:beer','drink:wine','cocktails','real_ale','drink:cocktail'))
    named=barname.search(name) and not badbar.search(name)
    if a in ('pub','bar','nightclub','biergarten'):kind=types(name,a)
    elif (evidence or named) and not t.get('place'):
        kind=types(name,'hotel' if t.get('tourism')=='hotel' else 'taproom' if t.get('craft')=='brewery' else 'restaurant' if a in ('restaurant','cafe') else 'venue')
    else:continue
    if t.get('microbrewery')=='yes' and 'taproom' not in kind:kind.append('taproom')
    p=make(key,x,y,name,address,kind)
    if not p:continue
    if t.get('alt_name'):p['aliases']=t['alt_name'].split(';')
    if t.get('access') in ('private','members','permit','no'):
        p.update(restricted=True,accessNote='Check entry or membership requirements')
    merge(p)

post=defaultdict(list)
sites=defaultdict(list)
for code,num,street,x,y in json.loads((root/'addresses.json').read_text()):
    if not code:continue
    post[norm(code)].append((x,y))
    if num and street:sites[norm(code)].append((norm(num+street),x,y))
rows=[]
files=sorted((root/'fsa').glob('*.xml'))
assert len(files)==33
for f in files:
    for e in XML.parse(f).iter('EstablishmentDetail'):
        val=lambda s:(e.findtext(s) or '').strip()
        n=clean(val('BusinessName'));kind=val('BusinessType');code=val('PostCode')
        try:x,y=float(val('Geocode/Longitude')),float(val('Geocode/Latitude'))
        except ValueError:x=y=None
        if x is not None and code:post[norm(code)].append((x,y))
        dedicated=kind=='Pub/bar/nightclub'
        if not dedicated and not (kind.startswith(('Restaurant','Hotel','Other catering')) and barname.search(n) and not badbar.search(n)):continue
        if not n or re.search(r'\b(kitchen only|merkur slots|larry king|staff only|barber|off licence|hospital|nursery|school|closed|dormant|concession|catering at)\b',n,re.I):continue
        lines=[val('AddressLine'+str(i)) for i in range(1,5)]
        address=', '.join(dict.fromkeys(s for s in lines+[code] if s and norm(s)!=norm(n) and s.lower()!='london'))
        typ=types(n,'licensed' if dedicated else 'hotel' if kind.startswith('Hotel') else 'restaurant')
        rows.append(('fhrs-'+val('FHRSID'),x,y,n,address,typ,code))
for key,x,y,n,address,typ,code in rows:
    exact=[(a,b) for street,a,b in sites[norm(code)] if any(
        norm(line)==street for line in address.split(', ')) and
        (x is None or math.dist(xy(a,b),xy(x,y))<200)]
    if exact:x,y=exact[0]
    approximate=x is None
    if approximate:
        loc=post[norm(code)]
        if not loc:continue
        x,y=np.median(loc,axis=0)
        if max(math.dist(xy(x,y),xy(*v)) for v in loc)>110:continue
    if n in ("London's Pride (airside)", "The Globe (Landside departure level T5)","The Star Light") and x<-.414:continue
    p=make(key,x,y,n,address,typ)
    if p:
        if approximate:p.setdefault('accessNote','Approximate postcode location')
        merge(p)
for p in venues.values():
    if 'types' not in p:p['types']=types(p['name'],'pub')
    if 'licensed' in p['types'] and not p['id'].startswith('fhrs-'):p['types']=types(p['name'],'pub')
json.dump(list(venues.values()),open(root/'pubs.json','w'),ensure_ascii=False)
print(len(venues),'venues including legacy IDs')

