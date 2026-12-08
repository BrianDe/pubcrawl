// Matched by stable venue ID. The packed street graph stops at public roads.
// Never snap Heathrow venues across the boundary or draw connectors through grounds.
const airport = {
 n4525422451:[2,0,'Follow signs to Departures and check-in. The Queen’s Arms is at one end of the hall.'],
 n4527208488:[2,1,'Stay in the main departures lounge at the A gates and look for Fuller’s London’s Pride.'],
 n12248433670:[5,1,'From the A gates, follow signs for Lounges South and take the lift or escalator to Galleries Club South.','Lounge eligibility required.'],
 n12357784357:[4,1,'On level 2, follow signs for gates 10a and 10b. Plaza Premium Lounge is opposite.','Lounge admission required.'],
 n13813243152:[2,1,'Follow signs through the passenger tunnel to the B gates. Opposite B46, go up one level to United Club.','Lounge eligibility required.'],
 w358385140:[4,1,'Follow signs to gate 20 for Star Light.'],
 w358388633:[4,1,'Look for the seafood bar in the departures lounge. Check the current terminal directory.','Current trading status unconfirmed.'],
 w394223353:[3,1,'Head to the main departures lounge and follow the restaurant signs for The Curator.'],
 w394223359:[3,1,'Look for the seafood bar in the main departures lounge. Check the current terminal directory.','Current trading status unconfirmed.'],
 w438299680:[5,1,'Stay in the A-gate building and head to level 2 by gate A17 for Fortnum’s Bar.'],
 w438299710:[5,0,'Go to the public Departures and check-in hall. Look for The Globe before security.'],
 w438299712:[5,1,'Stay in the A-gate building. Follow signs to gate A5 for The Crown Rivers.'],
 w976570913:[2,0,'From Terminal 2 follow hotel signs along the covered walkway to Hilton Garden Inn. Ask reception for the bar.'],
 w1461185486:[5,1,'In the A-gate building, follow signs to Lounges South and ask at reception for the Concorde Room.','Specific Concorde Room eligibility required.'],
 'fhrs-939969':[5,1,'Follow B-gate signs to satellite T5B only if your itinerary permits. Ask staff for unit FB2.','Operator unconfirmed. Check the return route before leaving T5A.'],
 'fhrs-1569010':[4,0,'Follow signs to Departures and check-in. Look for Co-Pilots in the public hall.'],
 'fhrs-519357':[5,1,'Go to World Duty Free in the main departures lounge. Ask staff for the Diageo counter at unit DCL15.','Counter availability unconfirmed.'],
 'fhrs-739965':[5,1,'Stay in the A-gate building and follow signs to gate A19 for Pilots Bar & Kitchen.'],
 'fhrs-1486350':[3,0,'Follow signs to Departures and check-in. Look for The Oceanic on the public side.'],
 'fhrs-1949567':[2,1,'In the main terminal, go to the lower level and follow signs to gate A21 for The Sir Frank Whittle.']
};
const roads = {
 'fhrs-443335':[94504,.084621,51.596940,'Fencepiece Road at Addison Road','Look for the Oakfield entrance on Fencepiece Road. If admitted, follow club signs to the Jack Carter Pavilion.'],
 'fhrs-1298392':[233406,.090736,51.595331,'Forest Road by Oakfield Playing Fields','Look for the Forest Road entrance. Confirm access and the pavilion location with the venue.'],
 'fhrs-1574187':[44370,-.300801,51.442060,'Sudbrook Lane at Hazel Lane','Use the Sudbrook Lane entrance if admitted. Follow the club drive to the clubhouse.']
};
const chessington = {
 n317421622:'Look for The Star on Leatherhead Road, KT22 0DP.',
 w1322622415:'Look for The Shy Horse at 423 Leatherhead Road, KT9 2NQ.',
 'fhrs-1386380':'Suggested meeting point at The Star on Leatherhead Road. Arrange entry and onward directions with the club. Do not enter the grounds without permission.'
};
const maps='https://www.heathrow.com/at-the-airport/airport-maps';
const transfers='https://www.heathrow.com/content/heathrow/main/gb/en/at-the-airport/airport-maps/travel-between-terminals.html';
export function applyAccess(venues){
 for(const p of venues){
  const id=p.id;
  if(airport[id]){
   const [terminal,airside,hint,condition='']=airport[id];
   const zone=airside?'After security. Eligible passengers only.':'Before security.';
   p.accessNote=['Terminal '+terminal+'.',zone,condition].filter(Boolean).join(' ');
   p.access={terminal,airside,hint};
   // Registry postcode centroids may fall in the wrong terminal. These
   // markers are approximate. Indoor directions use the terminal and gate.
   if(id==='fhrs-1949567')Object.assign(p,{lon:-.4486,lat:51.4692});
   if(id==='fhrs-739965')Object.assign(p,{lon:-.4878,lat:51.4704});
   const correction={n12357784357:'Plaza Premium Lounge',w1461185486:'The Concorde Room'}[id];
   if(correction){p.aliases=[...(p.aliases||[]),p.name];p.name=correction}
   if(!p.address||p.address.startsWith('Near '))p.address='Heathrow Terminal '+terminal;
  }else if(roads[id]){
   const [node,lon,lat,road,hint]=roads[id];
   p.access={node,lon,lat,road,hint};
   p.accessNote='Route to '+road+'. Check entry before visiting.';
  }else if(chessington[id]){
   p.access={external:true,hint:chessington[id]};
   p.accessNote='Walking directions in Google Maps.';
   if(id==='fhrs-1386380'){
    Object.assign(p.access,{lon:-.327641,lat:51.326856,road:'The Star on Leatherhead Road'});
    p.accessNote+=' Directions end at The Star. Club permission required.';
   }
  }else continue;
  p.routable=true;
  p.restricted=true; // Deliberate selections only, never automatic stops.
 }
}
function locationFor(p){
 if(p.access?.terminal)return 'Heathrow Airport Terminal '+p.access.terminal+', London, UK';
 const point=p.access?.road?p.access:p;
 return point.lat+','+point.lon;
}
function googleLink(a,b,mode){
 return [mode==='walking'?'Walking directions in Google Maps':'Public transport in Google Maps',
  'https://www.google.com/maps/dir/?'+new URLSearchParams({
   api:1,origin:locationFor(a),destination:locationFor(b),travelmode:mode
  })];
}
function airportLeg(a,b){
 const x=a.access||{},y=b.access||{},links=[['Heathrow terminal maps',maps]],notes=[];
 const same=x.terminal===y.terminal;
 if(x.terminal){
  notes.push('Start at '+a.name+'. '+a.accessNote);
  if(x.airside&&(!same||!y.airside))
   notes.push('There is no public walking route out of the departures lounge. Confirm with airline staff whether you can leave or transfer. Re-entry is not guaranteed.');
  if(a.id==='w976570913')notes.push('Take the covered walkway back to Terminal 2.');
 }else notes.push('Start at '+(x.road||a.name)+'.');
 if(!x.terminal||!y.terminal){
  notes.push('Use public transport '+(x.terminal?'from':'to')+' Terminal '+(x.terminal||y.terminal)+'. There is no mapped street walk for this leg.');
  links.push(googleLink(a,b,'transit'));
 }else if(!same){
  links.push(['Heathrow terminal transfers',transfers]);
  if(x.terminal+y.terminal===5)notes.push('On the public side, follow the signed pedestrian subway to Terminal '+y.terminal+'.');
  else notes.push('A terminal transfer is required. Check Heathrow’s transfer guide for transport to Terminal '+y.terminal+'.');
  if(x.airside&&y.airside)notes.push('Connecting passengers should follow Flight Connections and airline instructions.');
 }
 if(y.terminal){
  notes.push(b.name+'. '+b.accessNote);
  if(y.airside&&(!same||!x.airside))notes.push('Continue only with access to departures for this terminal.');
  notes.push(y.hint,'Indoor pins are approximate. Use Heathrow’s map for the walking path.');
 }else notes.push('Finish at '+(y.road||b.name)+'. '+(y.hint||b.address||b.area));
 return {to:b.id,meters:0,points:[],guide:true,links,text:notes.join(' ')};
}
export async function accessLeg(a,b,graph){
 if(a.access?.terminal||b.access?.terminal)return airportLeg(a,b);
 const name=p=>p.access?.road||p.name;
 const endNote=b.access?.hint||'';
 if(a.access?.external||b.access?.external){
  const same=locationFor(a)===locationFor(b);
  const detail=same?'Both stops use the same public meeting point.':
   'The local street map has a gap here. Open walking directions below for a pedestrian route from '+name(a)+' to '+name(b)+'.';
  return {to:b.id,meters:0,points:[],guide:true,links:same?[]:[googleLink(a,b,'walking')],
   text:[a.access?.road?'Begin at '+name(a)+'.':'',detail,endNote].filter(Boolean).join(' ')};
 }
 graph??=await loadStreetGraph();
 // Verify every stored access node against the coordinates on graph refresh.
 for(const p of [a,b])if(p.access){
  const {node,lon,lat}=p.access,[x,y]=graph.point(node);
  if(x!==lon||y!==lat)throw new Error('Unmapped endpoint');
  graph.snaps[p.id]=node;
 }
 const leg=streetLeg(graph,{...a,name:name(a)},{...b,name:name(b)});
 leg.text=[a.access?'Start on the public road at '+name(a)+'.':'',leg.text,endNote].filter(Boolean).join(' ');
 return leg;
}
