'use strict';
const $ = id => document.getElementById(id);
const iconPaths = {
 share:'<path d="M12 15V3m-4 4 4-4 4 4M7 10H4v11h16V10h-3"/>',
 pint:'<path d="M5 4h12l-1.3 15.5c-.1.9-.7 1.5-1.5 1.5H8c-.9 0-1.4-.6-1.5-1.5L5 4Z"/><path d="M5.4 8h11M9 11l.6 6.5M17 7h1.4c3.6 0 3.6 6 .3 7.4l-2.4.7"/>',
 pin:'<path d="M19 10c0 5-7 11-7 11s-7-6-7-11a7 7 0 1 1 14 0Z"/><circle cx="12" cy="10" r="2.2"/>',
 route:'<circle cx="5" cy="6" r="2"/><circle cx="19" cy="18" r="2"/><path d="M7 6h8a3 3 0 0 1 0 6H9a3 3 0 0 0 0 6h8"/>',
 down:'<path d="m6 9 6 6 6-6"/>',swap:'<path d="M8 20V4L4 8m4-4 4 4m4-4v16l4-4m-4 4-4-4"/>',
 walk:'<circle cx="14" cy="4" r="1.8"/><path d="m6 13 2-4 4-1.3 3 4.8 4 .5M12 8l-2 7 4 3 1.5 4M10 15l-4 7"/>',
 arrow:'<path d="M4 12h15m-6-6 6 6-6 6"/>',bookmark:'<path d="M6 3h12v18l-6-4-6 4z"/>',
 plus:'<path d="M12 5v14M5 12h14"/>',minus:'<path d="M5 12h14"/>',fit:'<path d="M9 4H4v5m11-5h5v5M4 15v5h5m6 0h5v-5"/>',
 locate:'<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3"/>',
 close:'<path d="m6 6 12 12m0-12L6 18"/>',check:'<path d="m4 12 5 5L20 6"/>',trash:'<path d="M4 6h16m-13 0 1 15h8l1-15M9 6V3h6v3"/>'
};
function icon(name){return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'+iconPaths[name]+'</svg>'}
document.querySelectorAll('[data-icon]').forEach(el=>el.innerHTML=icon(el.dataset.icon));
const originalIds=new Set(PUB_CITY.curatedIds);
const pubs=new Map(PUB_CITY.pubs.map(p=>[p.id,p]));
const edges=new Map([...pubs.keys()].map(id=>[id,[]]));
function connect(a,b,meters,forward,reverse,points,original){
 edges.get(a).push({to:b,text:forward,meters,points,original});
 edges.get(b).push({to:a,text:reverse,meters,points:[...points].reverse(),original});
}
for(const e of PUB_CITY.curatedLegs)connect(...e,true);
for(const e of PUB_CITY.legs)connect(...e,false);
// Some cities store suggested connections separately from their street geometry.
for(const [a,b,meters] of PUB_CITY.links || []){
 edges.get(a).push({to:b,meters});
 edges.get(b).push({to:a,meters});
}
function findRoute(from,to){
 // Keep the original curated walks when both endpoints belong to the first edition.
 if(pubs.get(from)?.routable===false||pubs.get(to)?.routable===false)throw new Error('Unmapped endpoint');
 const original=originalIds.has(from)&&originalIds.has(to);
 const costs=new Map([[from,0]]), previous=new Map(), frontier=new WalkingQueue();
 frontier.push(from,0);
 while(frontier.items.length){
  const {id:closest,cost:lowest}=frontier.pop();
  if(lowest!==costs.get(closest))continue;
  if(closest===to)break;
  for(const leg of edges.get(closest)){
   if(original&&!leg.original)continue;
   if(leg.to!==to&&(pubs.get(leg.to).unavailable||pubs.get(leg.to).restricted))continue;
   const next=lowest+leg.meters;
   if(next>=(costs.get(leg.to)??Infinity))continue;
   costs.set(leg.to,next);previous.set(leg.to,{id:closest,leg});frontier.push(leg.to,next);
  }
 }
 if(!costs.has(to))throw new Error('Disconnected endpoints');
 const ids=[to],legs=[];
 let current=to;
 while(current!==from){const link=previous.get(current);ids.unshift(link.id);legs.unshift(link.leg);current=link.id}
 return {ids,legs,meters:costs.get(to)};
}
function routeLink(walk,base){
 const url=new URL(base);
 url.search='';url.hash='';
 if(PUB_CITY.id!=='london')url.searchParams.set('city',PUB_CITY.id);
 url.searchParams.set('from',walk.ids[0]);url.searchParams.set('to',walk.ids.at(-1));
 if(walk.maxPubs)url.searchParams.set('max',walk.maxPubs);
 if(walk.custom)url.searchParams.set('edit','1');
 if(walk.ids.length>2)url.searchParams.set('via',walk.ids.slice(1,-1).join('.'));
 return url.href;
}
function parseLimit(value){
 const n=Number(value);
 return Number.isInteger(n)&&n>=2&&n<=pubs.size?n:null;
}
function limitedStops(walk,limit){
 if(!limit||walk.ids.length<=limit)return walk.ids;
 // Spread the optional stops through the walk by distance, preserving their order.
 const distances=[0];
 for(const leg of walk.legs)distances.push(distances.at(-1)+leg.meters);
 const ids=[walk.ids[0]];
 let previous=0;
 for(let i=1;i<limit-1;i++){
  const target=walk.meters*i/(limit-1);
  const last=walk.ids.length-(limit-i);
  let best=previous+1;
  while(best<last&&Math.abs(distances[best+1]-target)<Math.abs(distances[best]-target))best++;
  ids.push(walk.ids[best]);previous=best;
 }
 return [...ids,walk.ids.at(-1)];
}

 // Optimise the order on the same pedestrian network used for directions.
 // Distances are the graph's pedestrian-preference costs, not straight lines.
 function stopCosts(graph,ids,source){
  const start=graph.snaps[ids[source]];
  if(start===undefined)throw new Error('Unmapped endpoint');
  const targets=new Set(ids.map(id=>graph.snaps[id]));
  if(targets.has(undefined))throw new Error('Unmapped endpoint');
  const costs=new Float64Array(graph.nodes.length).fill(Infinity);
  const queue=new WalkingQueue();costs[start]=0;queue.push(start,0);
  while(queue.items.length&&targets.size){
   const {id,cost}=queue.pop();
   if(cost!==costs[id])continue;
   targets.delete(id);
   for(const [next,weight] of (graph.neighbours?graph.neighbours(id):graph.adjacent[id])){
    const candidate=cost+weight;
    if(candidate>=costs[next])continue;
    costs[next]=candidate;queue.push(next,candidate);
   }
  }
  if(targets.size)throw new Error('Disconnected endpoints');
  return ids.map(id=>costs[graph.snaps[id]]);
 }
 function bestStopOrder(cost){
  const n=cost.length,last=n-1,m=n-2;
  const original=Array.from({length:n},(_,i)=>i);
  if(m<2)return original;
  const total=order=>order.slice(1).reduce((sum,v,i)=>sum+cost[order[i]][v],0);
  if(m<=10){
   // Held-Karp: exact fixed-endpoint optimum for normal sized crawls.
   const count=1<<m,dp=new Float64Array(count*m).fill(Infinity);
   const prev=new Int16Array(count*m).fill(-1);
   for(let j=0;j<m;j++)dp[(1<<j)*m+j]=cost[0][j+1];
   for(let mask=1;mask<count;mask++){
    for(let j=0;j<m;j++){
     if(!(mask&(1<<j)))continue;
     const old=mask^(1<<j);
     if(!old)continue;
     for(let k=0;k<m;k++){
      if(!(old&(1<<k)))continue;
      const candidate=dp[old*m+k]+cost[k+1][j+1],i=mask*m+j;
      if(candidate<dp[i]){dp[i]=candidate;prev[i]=k}
     }
    }
   }
   let mask=count-1,best=Infinity,end=-1;
   for(let j=0;j<m;j++){
    const candidate=dp[mask*m+j]+cost[j+1][last];
    if(candidate<best){best=candidate;end=j}
   }
   if(end<0||best>=total(original))return original;
   const middle=[];
   while(end>=0){
    middle.push(end+1);
    const next=prev[mask*m+end];mask^=1<<end;end=next;
   }
   return [0,...middle.reverse(),last];
  }
  // Larger walks: nearest-neighbour in both directions, then 2-opt.
  function greedy(reverse){
   const start=reverse?last:0,finish=reverse?0:last,order=[start];
   const left=new Set(original.slice(1,-1));
   while(left.size){
    let best=-1,lowest=Infinity;
    for(const id of left){
     const d=cost[order.at(-1)][id];
     if(d<lowest){best=id;lowest=d}
    }
    left.delete(best);order.push(best);
   }
   order.push(finish);return reverse?order.reverse():order;
  }
  function improve(order){
   order=[...order];
   // The street graph is undirected, so reversing a segment changes only its boundary costs.
   for(let pass=0;pass<n*n;pass++){
    let gain=0,lo=-1,hi=-1;
    for(let i=1;i<last;i++)for(let j=i+1;j<last;j++){
     const a=order[i-1],b=order[i],c=order[j],d=order[j+1];
     const saving=cost[a][b]+cost[c][d]-cost[a][c]-cost[b][d];
     if(saving>gain){gain=saving;lo=i;hi=j}
    }
    if(lo<0)break;
    order.splice(lo,hi-lo+1,...order.slice(lo,hi+1).reverse());
   }
   return order;
  }
  let best=original;
  for(const candidate of [original,greedy(false),greedy(true)]){
   const order=improve(candidate);
   if(total(order)<total(best))best=order;
  }
  return best;
 }
 async function optimiseStops(ids,graph){
  if(ids.length<=3)return [...ids];
  const ordered=[...ids];
  // Bound work for exceptionally long itineraries: improve overlapping blocks.
  // The boundaries and all selected pubs are retained.
  for(let offset=0;offset<ordered.length-2;offset+=35){
   const block=ordered.slice(offset,offset+36);
   if(block.length<=3)break;
   const matrix=Array.from({length:block.length},()=>new Float64Array(block.length));
   for(let i=0;i<block.length-1;i++){
    const costs=stopCosts(graph,block,i);
    for(let j=i+1;j<block.length;j++)matrix[i][j]=matrix[j][i]=costs[j];
    // Let the browser paint the planning status and respond between searches.
    await new Promise(resolve=>setTimeout(resolve,0));
   }
   const order=bestStopOrder(matrix);
   ordered.splice(offset,block.length,...order.map(i=>block[i]));
  }
  return ordered;
 }
 const hasAccess=ids=>ids.some(id=>pubs.get(id)?.access);
 async function optimisedWalk(ids,maxPubs){
  // Unknown transfer costs cannot be used in distance optimisation.
  if(hasAccess(ids))return walkThrough(ids,maxPubs);
  const graph=await loadStreetGraph();
  const order=await optimiseStops(ids,graph);
  return walkThrough(order,maxPubs,graph);
 }

async function walkThrough(ids,maxPubs,graph=null){
 const legs=[];
 for(let i=1;i<ids.length;i++){
  const a=ids[i-1],b=ids[i];
  if(pubs.get(a).access||pubs.get(b).access){
   legs.push(await PUB_CITY.accessLeg(pubs.get(a),pubs.get(b),graph));continue;
  }
  const existing=edges.get(a).find(e=>e.to===b);
  legs.push(graph?streetLeg(graph,pubs.get(a),pubs.get(b)):(existing?.points?existing:streetLeg(await loadStreetGraph(),pubs.get(a),pubs.get(b))));
 }
 return {ids,legs,meters:legs.reduce((sum,leg)=>sum+leg.meters,0),maxPubs};
}
async function planWalk(from,to,maxPubs,via,custom){
 if(Array.isArray(via)){
  const ids=[from,...via,to];
  const valid=ids.length<=pubs.size&&new Set(ids).size===ids.length&&ids.every(id=>pubs.has(id));
  const legacyPath=valid&&ids.slice(1).every((id,i)=>edges.get(ids[i]).some(leg=>leg.to===id));
  const allowed=maxPubs?ids.length<=maxPubs:legacyPath||hasAccess(ids);
  if(valid&&(custom||allowed)){
   const graph=custom&&!hasAccess(ids)?await loadStreetGraph():null;
   const exact=await walkThrough(ids,maxPubs,graph);
   if(!maxPubs||ids.length<=maxPubs)return {...exact,custom};
   return {...await walkThrough(limitedStops(exact,maxPubs),maxPubs,graph),custom};
  }
 }
 if(hasAccess([from,to]))return walkThrough([from,to],maxPubs);
 const base=findRoute(from,to);
 const ids=limitedStops(base,maxPubs);
 return ids===base.ids&&!PUB_CITY.links?{...base,maxPubs}:walkThrough(ids,maxPubs);
}
const options=[...pubs.values()].filter(pub=>!pub.unavailable).sort((a,b)=>a.name.replace(/^The /i,'').localeCompare(b.name.replace(/^The /i,''))||a.area.localeCompare(b.area));
const normal=text=>text.toLowerCase().replace(/ß/g,'ss').normalize('NFKD').replace(/[\u0300-\u036f’‘']/g,'').replace(/&/g,' and ').replace(/[^a-z0-9]+/g,' ').trim();
const neighbourhoods=p=>[p.area,...(p.alsoIn||[]),p.borough].filter(Boolean);
const venueTypes={hotel:'Hotel bar',restaurant:['dublin','nyc','helsinki'].includes(PUB_CITY.id)?'Licensed restaurant or café':'Restaurant bar',pub:'Pub',bar:'Bar',taproom:'Taproom or brewpub',nightclub:'Nightclub',biergarten:'Beer garden',winery:'Winery',distillery:'Distillery',venue:'Entertainment venue',licensed:'Licensed food and drink venue'};
if(['london','newcastle'].includes(PUB_CITY.id))venueTypes.licensed='Other pub, bar or club';
if(['nyc','london','helsinki','berlin','newcastle','cambridge'].includes(PUB_CITY.id)){
 const found=new Set(options.flatMap(p=>p.types||[]));
 $('venueType').replaceChildren(new Option('All venues',''),...Object.entries(venueTypes)
  .filter(([id])=>found.has(id)).map(([id,label])=>new Option(label,id)));
}
function venueDetails(p){
 return [p.unavailable,p.hotel,p.area,p.borough!==p.area?p.borough:'',p.address!==p.area?p.address:'',p.accessNote||(p.routable===false?'Walking directions unavailable':'')].filter(Boolean).join(' · ');
}
const searchText=new Map(options.map(p=>[p.id,normal([p.name,p.hotel,p.access?.terminal?"T"+p.access.terminal+" Terminal "+p.access.terminal:"",...(p.aliases||[]),...(p.types||[]).map(t=>venueTypes[t]),...neighbourhoods(p),p.address,PUB_CITY.id==='london'?p.address?.match(/\b[A-Z]{1,2}\d[\dA-Z]?\s*\d[A-Z]{2}\b/i)?.[0].replace(/\s/g,''):''].join(' '))]));
const areas=[...new Set(options.flatMap(neighbourhoods))].sort();
if(['london','berlin'].includes(PUB_CITY.id)){
 const boroughs=new Set(options.map(p=>p.borough));
 for(const [label,values] of [[PUB_CITY.id==='berlin'?'Boroughs':'Boroughs and the City',areas.filter(a=>boroughs.has(a))],['Neighbourhoods',areas.filter(a=>!boroughs.has(a))]]){
  const group=document.createElement('optgroup');group.label=label;
  for(const a of values)group.append(new Option(a,a));
  $('areaFilter').append(group);
 }
}else for(const area of areas)$('areaFilter').add(new Option(area,area));
// Keep old saved entries intact. Repair only the copy opened in the planner.
const removedIds=new Set(PUB_CITY.removedIds||[]);
const hasRemoved=ids=>ids.some(id=>removedIds.has(id));
const knownStop=id=>pubs.has(id)||removedIds.has(id);
function openChangedWalk(ids,limit){
 $('from').value=pubs.has(ids[0])?ids[0]:'';
 $('to').value=pubs.has(ids.at(-1))?ids.at(-1):'';
 customVia=ids.slice(1,-1).filter(id=>pubs.has(id));
 $('maxPubs').value=limit??'';
 if($('from').value&&$('to').value)note('Removed Heathrow stops were skipped. The other stops stay in order.');
 updateRoute();
}
const requestedWalk=new URLSearchParams(location.search);
const startPub=requestedWalk.get('from'),endPub=requestedWalk.get('to');
const hasWalk=pubs.has(startPub)&&pubs.has(endPub)&&startPub!==endPub;
$('from').value=hasWalk?startPub:PUB_CITY.defaultFrom;$('to').value=hasWalk?endPub:PUB_CITY.defaultTo;
const sharedLimit=hasWalk?parseLimit(requestedWalk.get('max')):null;
$('maxPubs').max=String(options.length);
$('maxPubs').value=sharedLimit??(!hasWalk&&PUB_CITY.defaultMaxPubs?PUB_CITY.defaultMaxPubs:'');
$('coverage').textContent='Find your way through '+PUB_CITY.name+', one pub at a time. Choose from '+options.length.toLocaleString() +(['dublin','nyc','helsinki','berlin','newcastle','cambridge'].includes(PUB_CITY.id)?' drinking establishments.':PUB_CITY.id==='seattle'?' pubs, taprooms and bars.':' pubs.');
if(PUB_CITY.id==='london')$('coverage').textContent='Explore '+options.length.toLocaleString()+' venue listings across Greater London. Check opening hours and entry before you go.';
let picking='from',pageSize=60,showNearby=false;
let customVia=null;

function changeEndpoint(side,id){
 if(route?.custom&&!editing){
  const from=side==='from'?id:route.ids[0],to=side==='to'?id:route.ids.at(-1);
  return editStops([from,...route.ids.slice(1,-1).filter(stop=>stop!==from&&stop!==to),to]);
 }
 $(side).value=id;
 if(customVia)customVia=customVia.filter(stop=>stop!==id);
 updateRoute();
}
async function editStops(ids){
 if(!route||editing)return;
 const revision=++planRevision;
 const limit=route.maxPubs;
 editing=true;
 $('retryRoute').hidden=true;
 planningStatus(hasAccess(ids)?'Updating directions…':'Optimising your walk…');
 try{
  const next=await optimisedWalk(ids,limit);
  if(revision!==planRevision)return;
  $('from').value=next.ids[0];
  $('to').value=next.ids.at(-1);
  customVia=next.ids.slice(1,-1);
  route={...next,custom:true};
  selected=null;$('popup').hidden=true;
  editing=false;syncSelectors();renderRoute();
  note(hasAccess(ids)?'Stops kept in order for access directions.':'Walk optimised · '+next.ids.length+' pubs.');
 }catch(error){
  if(revision!==planRevision)return;
  editing=false;
  planningStatus(walkingError(error)||'Could not update the walk. Your previous route is still available.',true);
  $('retryRoute').textContent='Retry edit';
  $('retryRoute').hidden=Boolean(walkingError(error));$('retryRoute').onclick=()=>editStops(ids);
 }
}
function mayAddStop(){
 if(!route||editing)return false;
 if(route.maxPubs&&route.ids.length>=route.maxPubs){
  note('Your walk has reached its '+route.maxPubs+'-pub limit. Remove a pub or raise Maximum pubs.');
  return false;
 }
 return true;
}
function insertStop(id,position='auto'){
 if(!mayAddStop()||route.ids.includes(id))return;
 const ids=[...route.ids];
 const index=position==='start'?0:position==='end'?ids.length:ids.length-1;
 ids.splice(index,0,id);
 editStops(ids);
}
function removeStop(id){
 if(route&&route.ids.length>2)editStops(route.ids.filter(stop=>stop!==id));
}
$('addStop').onclick=()=>{if(mayAddStop())openPicker('insert')};
function syncSelectors(){
 for(const id of ['from','to']){
  const venue=pubs.get($(id).value)??{name:'Choose a replacement pub'};
  $(id).textContent=venue.name;$(id).setAttribute('aria-label',(id==='from'?'Starting pub':'Destination pub')+', '+venue.name);
 }
}
function renderResults(){
 let query=normal($('pubQuery').value);
 if(PUB_CITY.id==='seattle')query=query.replace(/\bbell town\b/g,'belltown').replace(/\bcapital hill\b/g,'capitol hill').replace(/\bfreemont\b/g,'fremont');
 const words=query.split(' ').filter(Boolean);
 const area=$('areaFilter').value,other=$(picking==='from'?'to':'from').value;
 const excluded=new Set(picking==='insert'?route.ids:[other]);
 const type=$('venueType').value;
 const matches=options.filter(p=>(!type||p.types?.includes(type))&&!excluded.has(p.id)&&(!area||neighbourhoods(p).includes(area))&&words.every(word=>searchText.get(p.id).includes(word)));
 const noun='venue';
 $('matchCount').textContent=matches.length?matches.length+' '+noun+(matches.length===1?'':'s'):'No matches. Try another name or change the filters.';
 const list=$('pubResults');list.replaceChildren();
 for(const p of matches.slice(0,pageSize)){
  const b=document.createElement('button');b.className='pub-result';b.value=p.id;
  const name=document.createElement('strong'),info=document.createElement('small');
  name.textContent=p.name;info.textContent=venueDetails(p);
  b.append(name,info);
  if(p.routable===false)b.disabled=true;
  b.onclick=()=>{
   $('picker').close();
   if(picking==='insert')insertStop(p.id,$('stopPosition').value);
   else changeEndpoint(picking,p.id);
  };
  list.append(b);
 }
 if(matches.length>pageSize){const more=document.createElement('button');more.className='more-pubs';more.textContent='Show more venues';more.onclick=()=>{const prior=pageSize;pageSize+=60;renderResults();$('pubResults').children[prior]?.focus()};list.append(more)}
}
function openPicker(id){
 picking=id;
 $('positionField').hidden=id!=='insert';
 if(id==='insert'){
  $('pickerTitle').textContent='Add a pub';
  const position=$('stopPosition');
  position.replaceChildren(new Option(hasAccess(route.ids)?'Before the destination':'Automatic — optimise walking route','auto'),new Option('Make this the starting pub','start'),new Option('Make this the destination','end'));
  position.value='auto';
 }else $('pickerTitle').textContent=id==='from'?'Choose your starting pub':'Choose your destination pub';
 $('pubQuery').value='';$('areaFilter').value='';$('venueType').value='';pageSize=60;renderResults();$('picker').showModal();$('pubQuery').focus();
}
for(const id of ['from','to'])$(id).onclick=()=>openPicker(id);
$('picker').querySelector('.dialog-close').onclick=()=>$('picker').close();
$('picker').onclick=e=>{if(e.target===$('picker')){const r=$('picker').getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)$('picker').close()}};
$('pubQuery').oninput=$('areaFilter').onchange=$('venueType').onchange=()=>{pageSize=60;renderResults();$('pubResults').scrollTop=0};
let route,step=null,selected=null,noticeTimer,view;
const key=PUB_CITY.savedKey;
let saved=[];
function savedEntry(walk){
 return {ids:[...walk.ids],meters:walk.meters,maxPubs:walk.maxPubs||null,custom:!!walk.custom};
}
function readSaved(value){
 if(Array.isArray(value)){
  const [from,to]=value;
  if(value.length===2&&hasRemoved(value))return readSaved({ids:value,meters:0});
  return value.length===2&&from!==to&&pubs.has(from)&&pubs.has(to)?savedEntry(findRoute(from,to)):null;
 }
 if(!Array.isArray(value?.ids)||value.ids.length<2||value.ids.length>pubs.size||!value.ids.every(knownStop)||
    new Set(value.ids).size!==value.ids.length||!Number.isFinite(value.meters)||value.meters<0)return null;
 const limit=parseLimit(value.maxPubs);
 if(value.maxPubs!=null&&(!limit||value.ids.length>limit))return null;
 return {ids:value.ids,meters:value.meters,maxPubs:limit,custom:value.custom===true};
}
try{
 const data=JSON.parse(localStorage.getItem(key)||'[]');
 if(Array.isArray(data))saved=data.map(readSaved).filter(Boolean);
}catch{}
function savedIndex(walk){
 return saved.findIndex(item=>item.maxPubs===walk.maxPubs&&item.ids.length===walk.ids.length&&
   item.ids.every((id,index)=>walk.ids[index]===id));
}
function note(msg){clearTimeout(noticeTimer);$('notice').textContent=msg;noticeTimer=setTimeout(()=>$('notice').textContent='',5000)}
function persist(){try{localStorage.setItem(key,JSON.stringify(saved));return true}catch{note('Your browser could not save this walk on this device.');return false}}
function distance(m){
 if(['seattle','nyc'].includes(PUB_CITY.id))return m<161?Math.round(m*3.28084/10)*10+' ft':(m/1609.344).toFixed(1)+' mi';
 return m<1000?Math.round(m/10)*10+' m':(m/1000).toFixed(1)+' km';
}
const minutes=m=>Math.max(1,Math.round(m/75));
function saveUI(){
 const isSaved=route&&savedIndex(route)>=0;
 $('save').innerHTML='<i>'+icon(isSaved?'check':'bookmark')+'</i>'+(isSaved?'Walk saved':'Save walk');
 $('save').setAttribute('aria-pressed',String(isSaved));$('saveCount').textContent=saved.length?'('+saved.length+')':'';
}
let planRevision=0,editing=false;
function planningStatus(message,isError=false){
 $('routeStatus').textContent=message;$('routeStatus').classList.toggle('error',isError);
 for(const id of ['start','save','shareWalk','addStop'])$(id).disabled=!route||editing;
 for(const b of $('stops').querySelectorAll('.stop-remove'))b.disabled=editing;
}
function walkingError(error){
 if(!['london','nyc'].includes(PUB_CITY.id))return '';
 if(error?.message==='Unmapped endpoint')return 'Walking directions are unavailable for one of these venues. Choose another stop.';
 if(error?.message==='Disconnected endpoints')return 'No continuous walking route connects these stops. A ferry or other transit may be needed.';
 return '';
}
async function updateRoute(via=null){
 const revision=++planRevision;
 editing=false;
 step=null;selected=null;$('popup').hidden=true;
 route=null;syncSelectors();renderWalking();saveUI();
 $('retryRoute').hidden=true;$('retryRoute').textContent='Retry route';
 $('stats').replaceChildren();$('stops').replaceChildren();$('itCount').textContent='';
 $('markers').replaceChildren();$('trail').removeAttribute('d');$('halo').removeAttribute('d');
 if(!$('from').value||!$('to').value){
  planningStatus('This walk included a removed Heathrow venue. Choose a replacement for each missing endpoint.',true);
  if(map.clientWidth)fitCity();
  return;
 }
 const field=$('maxPubs'),limit=parseLimit(field.value);
 if(!field.validity.valid||(field.value!==''&&!limit)){
  field.setAttribute('aria-invalid','true');planningStatus('Enter a whole number from 2 to '+options.length+', or leave the limit blank.',true);return;
 }
 field.removeAttribute('aria-invalid');planningStatus('Planning your walk…');
 try{
  const next=await planWalk($('from').value,$('to').value,limit,customVia??via,customVia!==null);
  if(revision!==planRevision)return;
  route=next;
 }catch(error){
  if(revision!==planRevision)return;
  const reason=walkingError(error);
  if(reason){planningStatus(reason,true);return}
  planningStatus('The walking map could not be loaded. Try again to plan this route.',true);
  $('retryRoute').hidden=false;$('retryRoute').onclick=()=>updateRoute(via);return;
 }
 renderRoute();
}
function addGuideLinks(el,links=[]){
 for(const [label,href] of links){
  const a=document.createElement('a');
  a.textContent=label;a.href=href;a.target='_blank';a.rel='noopener noreferrer';
  a.className='guide-link';el.append(a);
 }
}
function summaryStats(walk){
 const mapped=distance(walk.meters)+' · '+minutes(walk.meters)+' min';
 if(!hasAccess(walk.ids))return mapped;
 return walk.meters?mapped+' (mapped streets only)':'See access directions';
}
function renderRoute(){
 const access=hasAccess(route.ids),unmeasured=access&&!route.meters;
 const airport=route.ids.some(id=>pubs.get(id).access?.terminal);
 planningStatus(access?(airport?'Check terminal and passenger access below. ':'Check venue access below. ')+
  (unmeasured?'No measured street route.':'Distance and time cover mapped streets only.'):'');
 $('stats').innerHTML=[[route.ids.length,'pubs'],[unmeasured?'—':distance(route.meters),'distance'],[unmeasured?'—':minutes(route.meters)+' min','walking']].map(([a,b])=>'<div class="stat"><strong>'+a+'</strong><small>'+b+'</small></div>').join('');
 $('itCount').textContent=route.ids.length+' pub landmarks';
 $('stops').replaceChildren(...route.ids.map((id,i)=>{
  const p=pubs.get(id),n=i+1,card=document.createElement('article');card.className='stop';
  const caption=i===0?'Starting pub':i===route.ids.length-1?'Destination':'Waypoint';
  card.innerHTML='<div class="stop-top"><span class="stop-num">'+String(n).padStart(2,'0')+'</span><span class="mini">'+caption.toUpperCase()+'</span></div><h3></h3><p></p><details><summary></summary><p></p></details>';
  card.querySelector('h3').textContent=p.name;card.querySelector('p').textContent=[p.unavailable,p.hotel,p.area,p.access?p.accessNote:''].filter(Boolean).join(' · ');
  const leg=route.legs[i-1],details=card.querySelector('details p');
  card.querySelector('summary').textContent=i?(leg.guide?'Access directions':'Walking directions'):'Starting point';
  details.textContent=[leg?leg.text+(leg.guide?'':' ('+distance(leg.meters)+')'):[p.address||p.area,p.access?.hint].filter(Boolean).join('. '),p.entrance].filter(Boolean).join(' ');
  addGuideLinks(details,leg?.links);
  if(leg?.guide||p.access)card.querySelector('details').open=true;
  if(route.ids.length>2){
   const remove=document.createElement('button');
   remove.className='stop-remove edit-control';
   remove.type='button';
   remove.setAttribute('aria-label','Remove '+p.name+' from walk');
   remove.innerHTML='<i>'+icon('minus')+'</i> Remove';
   remove.onclick=()=>removeStop(id);
   card.querySelector('.stop-top').append(remove);
  }
  return card;
 }));
 saveUI();renderWalking();fitRoute();
}

$('maxPubs').oninput=()=>updateRoute();
$('swap').onclick=()=>{
 const reverseVia=route?.ids.slice(1,-1).reverse();
 if(customVia)customVia=[...customVia].reverse();
 const a=$('from').value;$('from').value=$('to').value;$('to').value=a;updateRoute(reverseVia);
};
$('save').onclick=()=>{
 const i=savedIndex(route),before=saved.slice();
 if(i===-1)saved.unshift(savedEntry(route));else saved.splice(i,1);
 if(!persist())saved=before;else note(i===-1?'Walk saved to this device.':'Walk removed from saved walks.');saveUI();
};
function openTab(isSaved){
 $('planner').hidden=isSaved;$('saved').hidden=!isSaved;syncLocationWatch();
 for(const [el,active] of [[$('plannerTab'),!isSaved],[$('savedTab'),isSaved]]){el.classList.toggle('current',active);if(active)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current')}
 if(isSaved)drawSaved();else requestAnimationFrame(fitRoute);
 window.scrollTo(0,0);
}
$('plannerTab').onclick=()=>openTab(false);$('savedTab').onclick=()=>openTab(true);
function drawSaved(){
 if(!saved.length){$('savedList').innerHTML='<div class="empty"><h2>No saved walks yet</h2><p>Choose two pubs in the route planner, then tap Save walk.</p><button class="primary">Plan a walk</button></div>';$('savedList').querySelector('button').onclick=()=>openTab(false);return}
 $('savedList').replaceChildren(...saved.map((r,i)=>{
  const a=r.ids[0],b=r.ids.at(-1),card=document.createElement('article');card.className='saved-card';card.innerHTML='<div><h2></h2><small></small></div><button class="primary">Open walk</button><button class="remove" aria-label="Remove saved walk"><i>'+icon('trash')+'</i></button>';
  const changed=hasRemoved(r.ids),label=id=>pubs.get(id)?.name??'Removed venue';
  card.querySelector('h2').textContent=label(a)+' → '+label(b);
  card.querySelector('small').textContent=changed?'A Heathrow venue was removed. Open to review the remaining stops.':r.ids.length+' pubs · '+summaryStats(r)+(r.maxPubs?' · Max '+r.maxPubs+' pubs':'');
  card.querySelector('.primary').onclick=()=>{
   if(changed){openTab(false);openChangedWalk(r.ids,r.maxPubs);return}
   $('from').value=a;$('to').value=b;$('maxPubs').value=r.maxPubs??'';customVia=r.custom?r.ids.slice(1,-1):null;openTab(false);updateRoute(r.ids.slice(1,-1))};
  card.querySelector('.remove').onclick=()=>{const before=saved.slice();saved.splice(i,1);if(!persist())saved=before;drawSaved();saveUI()};return card;
 }));
}
function renderWalking(){
 const active=step!==null;
 $('walking').hidden=!active;$('planning').hidden=active;
 document.querySelector('.panel-head h2').textContent=active?'On your walk':'Your walk';
 if(!active)return;
 const done=step>=route.legs.length,p=pubs.get(route.ids[done?route.ids.length-1:step+1]);
 $('walking').innerHTML='<div class="mini"></div><h3></h3><div class="leg-meta"></div><p></p><div id="gpsText"></div><button class="primary"></button><button class="secondary back"></button><button class="secondary exit">End walk</button>';
 const el=$('walking');el.querySelector('.mini').textContent=done&&p.access?'END OF DIRECTIONS':done?'DESTINATION REACHED':'LEG '+(step+1)+' OF '+route.legs.length;
 el.querySelector('h3').textContent=done&&p.access?'Route complete':done?'You’ve arrived.':p.name;
 el.querySelector('.leg-meta').textContent=done?p.name:'From '+pubs.get(route.ids[step]).name+' · '+(route.legs[step].guide?'Access directions':distance(route.legs[step].meters));
 el.querySelector('p').textContent=done&&hasAccess(route.ids)?'End of directions.':done?'You’ve walked from '+pubs.get(route.ids[0]).name+' to '+p.name+'.':route.legs[step].text;
 if(!done)addGuideLinks(el.querySelector('p'),route.legs[step].links);
 const next=el.querySelector('.primary');next.textContent=done?'Back to planner':p.access?'Finish this leg':'I’m at this pub';next.onclick=()=>{if(done){endWalk();return}step++;renderWalking();fitRoute()};
 const prev=el.querySelector('.back');prev.hidden=step===0;prev.textContent='Previous leg';prev.onclick=()=>{step--;renderWalking();fitRoute()};
 el.querySelector('.exit').hidden=done;el.querySelector('.exit').onclick=endWalk;updateGPS();
}
function endWalk(){step=null;selected=null;$('popup').hidden=true;renderWalking();fitRoute()}
$('start').onclick=()=>{step=0;selected=null;$('popup').hidden=true;renderWalking();fitRoute()};
const toMap=p=>p.access?.road?projectPub(p.access.lon,p.access.lat):projectPub(p.lon,p.lat);
function routePoints(){
 if(step!==null&&step<route.legs.length)return route.legs[step].points.map(p=>projectPub(...p));
 return route.legs.flatMap(l=>l.points.map(p=>projectPub(...p)));
}
function visibleIds(){return step!==null&&step<route.legs.length?route.ids.slice(step,step+2):route.ids}
const map=$('map');
const venueCoordinates=new Map(options.map(p=>[p.id,toMap(p)]));
$('nearby').onclick=()=>{showNearby=!showNearby;$('nearby').setAttribute('aria-pressed',String(showNearby));selected=null;$('popup').hidden=true;drawMap()};
function bounded(cx,cy,widthScale){
 const w=map.clientWidth,h=map.clientHeight;
 const scale=Math.min(Math.max(widthScale,.15),Math.max(PUB_MAP.width/w,PUB_MAP.height/h));
 const vw=w*scale,vh=h*scale;
 return {x:vw>PUB_MAP.width?(PUB_MAP.width-vw)/2:Math.max(0,Math.min(PUB_MAP.width-vw,cx-vw/2)),y:vh>PUB_MAP.height?(PUB_MAP.height-vh)/2:Math.max(0,Math.min(PUB_MAP.height-vh,cy-vh/2)),w:vw,h:vh,scale};
}
function fitRoute(){
 if(!route||!map.clientWidth)return;
 const pts=[...routePoints(),...visibleIds().map(id=>toMap(pubs.get(id)))];
 let x=Infinity,y=Infinity,right=-Infinity,bottom=-Infinity;
 for(const [px,py] of pts){
  x=Math.min(x,px);y=Math.min(y,py);right=Math.max(right,px);bottom=Math.max(bottom,py);
 }
 const dx=right-x,dy=bottom-y;
 const scale=Math.max(dx/Math.max(80,map.clientWidth-130),dy/Math.max(70,map.clientHeight-122),PUB_CITY.inset ? .44 : .76);
 view=bounded(x+dx/2,y+dy/2,scale);drawMap();
}
// Keep the full atlas one tap away without changing the itinerary.
const cityView=$('cityView');
const cityLabel='All '+PUB_CITY.name;
cityView.textContent=cityLabel;
cityView.hidden=false;
function wholeCity(){
 return view && view.w>=PUB_MAP.width-.01 && view.h>=PUB_MAP.height-.01;
}
function fitCity(){
 view=bounded(PUB_MAP.width/2,PUB_MAP.height/2,Infinity);
 drawMap();
}
cityView.onclick=()=>{
 followLocation=false;selected=null;$('popup').hidden=true;
 if(wholeCity()&&route)fitRoute();
 else {
  showNearby=false;$('nearby').setAttribute('aria-pressed','false');
  fitCity();
 }
};

// Prefer boroughs where available and neighbourhoods elsewhere. Anchor
// each label on an actual venue so zooming in lands among nearby pubs.
const areaGroups=new Map();
for(const pub of options){
 const name=pub.borough||pub.area;
 if(!name)continue;
 if(!areaGroups.has(name))areaGroups.set(name,[]);
 areaGroups.get(name).push(venueCoordinates.get(pub.id));
}
const areaCentres=Array.from(areaGroups,([name,points])=>{
 const x=points.reduce((n,p)=>n+p[0],0)/points.length;
 const y=points.reduce((n,p)=>n+p[1],0)/points.length;
 const distance=p=>(p[0]-x)**2+(p[1]-y)**2;
 const centre=points.reduce((a,b)=>distance(a)<distance(b)?a:b);
 const candidates=[centre];
 // NYC boroughs cover large areas. Allow a second label position inside
 // the same borough if the centre is obscured by the route or controls.
 if(PUB_CITY.id==='nyc'){
  const cells=new Set();
  for(const p of points.slice().sort((a,b)=>distance(a)-distance(b))){
   const cell=Math.floor(p[0]/400)+','+Math.floor(p[1]/400);
   if(!cells.has(cell)&&p!==centre)candidates.push(p);
   cells.add(cell);
  }
 }
 return {name,candidates,count:points.length};
}).sort((a,b)=>PUB_CITY.id==='london'?a.name.length-b.name.length:b.count-a.count);
function areaPins(labels){
 const w=map.clientWidth,h=map.clientHeight,pins=[];
 const occupied=[[0,0,264,55],[w-56,0,w,70],[w-54,h-173,w,h],[0,h-69,cityView.offsetWidth+21,h]];
 for(const {px,py} of labels)occupied.push([px-19,py-40,px+19,py+4]);
 for(const {name,candidates} of areaCentres){
  const half=12+name.length*4;
  const point=candidates.find(([x,y])=>{
   const px=(x-view.x)/view.scale,py=(y-view.y)/view.scale;
   const left=px-half,right=px+half,top=py-19,bottom=py+19;
   if(left<3||right>w-3||top<3||bottom>h-18)return false;
   if(occupied.some(([l,t,r,b])=>left<r&&right>l&&top<b&&bottom>t))return false;
   occupied.push([left,top,right,bottom]);return true;
  });
  if(!point)continue;
  const [x,y]=point,px=(x-view.x)/view.scale,py=(y-view.y)/view.scale;
  const button=document.createElement('button');
  button.className='borough-pin';button.textContent=name;
  button.setAttribute('aria-label','Zoom to pubs in '+name);
  button.style.left=px+'px';button.style.top=py+'px';
  button.onclick=()=>{
   followLocation=false;selected=null;$('popup').hidden=true;
   showNearby=true;$('nearby').setAttribute('aria-pressed','true');
   view=bounded(x,y,2);drawMap();map.focus({preventScroll:true});
  };
  pins.push(button);
 }
 return pins;
}
function showPub(id){
 selected=id;const p=pubs.get(id),box=$('popup');
 box.replaceChildren();box.hidden=false;
 const title=document.createElement('b'),address=document.createElement('small'),close=document.createElement('button');
 title.textContent=p.name;address.textContent=venueDetails(p);
 close.className='close-popup';close.innerHTML=icon('close');close.setAttribute('aria-label','Close pub details');
 close.onclick=()=>{selected=null;box.hidden=true;drawMap()};
 box.append(title,address,close);
 if(step===null&&!p.unavailable&&p.routable!==false){
  const actions=document.createElement('div');actions.className='popup-actions';
  for(const [side,label] of [['from','Start here'],['to','Walk here']]){
   if(id===$('from').value||id===$('to').value)continue;
   const select=document.createElement('button');select.textContent=label;
   select.onclick=()=>{changeEndpoint(side,id)};actions.append(select);
  }
  const onRoute=route.ids.includes(id);
  if(!onRoute||route.ids.length>2){
   const edit=document.createElement('button');
   edit.textContent=onRoute?'Remove from walk':'Add to walk';
   edit.onclick=()=>onRoute?removeStop(id):insertStop(id);
   actions.prepend(edit);
  }
  if(actions.childElementCount)box.append(actions);
 }
 drawMap();close.focus({preventScroll:true});
}
function nearbyPins(routeIds){
 const pins=[],occupied=new Set();
 // Keep an overview readable while making more pubs available as the walker zooms in.
 for(const p of options){
  if(routeIds.includes(p.id))continue;
  const [x,y]=venueCoordinates.get(p.id),px=(x-view.x)/view.scale,py=(y-view.y)/view.scale;
  if(px<8||py<8||px>map.clientWidth-8||py>map.clientHeight-8)continue;
  const key=Math.floor(px/35)+','+Math.floor(py/35);
  if(occupied.has(key))continue;
  occupied.add(key);const b=document.createElement('button');b.className='nearby-pin';
  b.setAttribute('aria-label','Show '+p.name+' in '+p.area);b.title=p.name;
  b.style.left=px+'px';b.style.top=py+'px';b.innerHTML=icon('pint');b.onclick=()=>showPub(p.id);pins.push(b);
 }
 return pins;
}
function drawMap(){
 if(!view)return;
 $('mapCanvas').setAttribute('viewBox',[view.x,view.y,view.w,view.h].join(' '));
 renderPubMapTiles($('baseMap'),view,map.clientWidth);
 drawLocation();
 const whole=wholeCity(),overview=whole||view.scale>9;
 const caption=whole&&route?'Fit route':cityLabel;
 if(cityView.textContent!==caption)cityView.textContent=caption;
 if(!route)return;
 // Begin a new path per leg. Never bridge an unmapped transfer with a straight line.
 const shown=step!==null&&step<route.legs.length?[route.legs[step]]:route.legs;
 const d=shown.map(leg=>leg.points.map((point,i)=>{
  const [x,y]=projectPub(...point);return (i?'L':'M')+x.toFixed(2)+' '+y.toFixed(2);
 }).join(' ')).join(' ');
 $('halo').setAttribute('d',d);$('trail').setAttribute('d',d);
 const ids=visibleIds(),labels=[];
 const pins=ids.map((id,i)=>{
  const p=pubs.get(id),[x,y]=toMap(p);
  const b=document.createElement('button');b.className='marker'+(i===ids.length-1?' last':'')+(selected===id?' selected':'');
  const px=(x-view.x)/view.scale,py=(y-view.y)/view.scale;
  b.style.left=px+'px';b.style.top=py+'px';b.setAttribute('aria-label','Show '+p.name);
  b.innerHTML='<span class="pin-shape"><i>'+icon('pint')+'</i></span>';
  b.onclick=()=>showPub(id);
  labels.push({b,i,px,py,text:p.name.replace(/^The /,'')});return b;
 });
 const boxes=[];const mapWidth=map.clientWidth;
 // Endpoints get first choice of label position in crowded parts of the map.
 for(const item of [labels[0],labels.at(-1),...labels.slice(1,-1)]){
  if(overview||item.px<0||item.px>mapWidth)continue;
  const width=item.text.length*6.25+16,left=Math.max(4,Math.min(mapWidth-width-4,item.px-width/2));
  const ys=[item.py+8,item.py-60];
  for(const top of ys){
   const box={left,right:left+width,top,bottom:top+20};
   if(top<5||box.bottom>map.clientHeight-12||boxes.some(q=>q.left<box.right+4&&q.right>box.left-4&&q.top<box.bottom+3&&q.bottom>box.top-3))continue;
   if(labels.some(q=>q!==item&&q.px+17>left&&q.px-17<box.right&&q.py>top&&q.py-34<box.bottom))continue;
   const label=document.createElement('span');label.className='pin-label';label.textContent=item.text;label.style.left='calc(50% + '+(left+width/2-item.px)+'px)';label.style.top='calc(100% + '+(top-item.py)+'px)';item.b.append(label);boxes.push(box);break;
  }
 }
 $('markers').replaceChildren(...(showNearby?nearbyPins(ids):overview?areaPins(labels):[]),...pins);
}
function zoom(factor){if(!view)return;view=bounded(view.x+view.w/2,view.y+view.h/2,view.scale*factor);drawMap()}
$('plus').onclick=()=>zoom(.72);$('minus').onclick=()=>zoom(1/.72);$('fit').onclick=()=>{followLocation=false;fitRoute()};
// Rebase when a finger lands or lifts so pan and pinch share the same view.
const mapPointers=new Map();
let gesture=null, mapFrame=null;
function pointerGeometry(){
 const [a,b=a]=mapPointers.values();
 const rect=map.getBoundingClientRect();
 return {
  x:(a.x+b.x)/2-rect.left, y:(a.y+b.y)/2-rect.top,
  span:Math.max(1,Math.hypot(a.x-b.x,a.y-b.y))
 };
}
function rebaseGesture(){
 gesture=mapPointers.size ? {...pointerGeometry(),view} : null;
}
map.onpointerdown=e=>{
 if(!view||e.button!==0)return;
 const pin=e.target.closest('button');
 if(pin&&e.pointerType==='mouse')return;
 mapPointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
 // Leave a single contact on a pin clickable. Capture both on the stable
 // map element before a pinch redraw replaces the pin buttons.
 if(mapPointers.size===1&&pin)pin.setPointerCapture(e.pointerId);
 else for(const id of mapPointers.keys())map.setPointerCapture(id);
 rebaseGesture();
};
map.onpointermove=e=>{
 if(!mapPointers.has(e.pointerId))return;
 mapPointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
 const p=pointerGeometry(),g=gesture,v=g.view;
 if(!map.hasPointerCapture(e.pointerId)){
  if(Math.hypot(p.x-g.x,p.y-g.y)<6)return;
  map.setPointerCapture(e.pointerId);
 }
 followLocation=false;
 // Keep the same map point under the moving midpoint, even at zoom limits.
 const scale=bounded(0,0,v.scale*g.span/p.span).scale;
 const cx=v.x+g.x*v.scale+(map.clientWidth/2-p.x)*scale;
 const cy=v.y+g.y*v.scale+(map.clientHeight/2-p.y)*scale;
 view=bounded(cx,cy,scale);
 if(mapFrame===null)mapFrame=requestAnimationFrame(()=>{mapFrame=null;drawMap()});
};
function endMapPointer(e){
 if(mapPointers.delete(e.pointerId))rebaseGesture();
}
map.onpointerup=map.onpointercancel=endMapPointer;
// A pin can lose capture to the map, or be removed by a location refresh.
document.addEventListener('lostpointercapture',e=>{
 if(!map.hasPointerCapture(e.pointerId))endMapPointer(e);
});
map.onkeydown=e=>{if(e.target!==map)return;const shifts={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};if(shifts[e.key]&&view){e.preventDefault();followLocation=false;const [x,y]=shifts[e.key];view=bounded(view.x+view.w*(.5+.15*x),view.y+view.h*(.5+.15*y),view.scale);drawMap()}};
// A fix belongs only to this visible page. Saved walks and share URLs use pub IDs.
let position=null,watchId=null,watchGeneration=0,locationEnabled=false,followLocation=false;
function inAtlas(point){
 return point&&point.x>=0&&point.y>=0&&point.x<=PUB_MAP.width&&point.y<=PUB_MAP.height;
}
function drawLocation(){
 const visible=Boolean(view&&inAtlas(position));
 const marker=$('gpsMarker');marker.hidden=!visible;
 if(!visible){
  marker.style.removeProperty('left');marker.style.removeProperty('top');
  $('gpsAccuracy').style.removeProperty('width');$('gpsAccuracy').style.removeProperty('height');return;
 }
 marker.style.left=(position.x-view.x)/view.scale+'px';
 marker.style.top=(position.y-view.y)/view.scale+'px';
 const metresPerUnit=PUB_MAP.metersPerUnit*Math.cos(position.lat*Math.PI/180);
 const diameter=2*position.accuracy/(metresPerUnit*view.scale);
 const ring=$('gpsAccuracy');
 ring.hidden=!Number.isFinite(diameter)||diameter<=0;
 if(!ring.hidden){ring.style.width=diameter+'px';ring.style.height=diameter+'px'}
}
function updateGPS(){
 const el=$('gpsText');if(!el)return;
 el.textContent='';
 if(!inAtlas(position)||!route||step===null||step>=route.legs.length)return;
 if(pubs.get(route.ids[step+1]).access)return;
 const p=pubs.get(route.ids[step+1]),meters=Math.hypot((p.lat-position.lat)*PUB_CITY.metresPerLat,(p.lon-position.lon)*PUB_CITY.metresPerLon);
 el.textContent=meters<35?'Your location is close to this pub.':distance(meters)+' to the next pub as the crow flies.';el.className='leg-meta';
}
function clearFix(){
 position=null;$('gpsReading').textContent='';$('centreGPS').hidden=true;drawLocation();updateGPS();
}
function pauseLocation(){
 watchGeneration++;
 if(watchId!==null)navigator.geolocation.clearWatch(watchId);
 watchId=null;clearFix();
}
function disableLocation(){
 if(!locationEnabled)return;
 locationEnabled=false;followLocation=false;pauseLocation();
 $('locate').setAttribute('aria-pressed','false');$('gpsPanel').hidden=true;$('gpsStatus').textContent='';
 if(route)fitRoute();
}
function centreOnPosition(){
 if(!inAtlas(position)||!map.clientWidth)return;
 view=bounded(position.x,position.y,view?.scale||1);
 drawMap();
}
function syncLocationWatch(){
 if(!locationEnabled)return;
 if(document.hidden||$('planner').hidden){pauseLocation();return}
 if(watchId!==null)return;
 const generation=++watchGeneration;
 $('gpsStatus').textContent='Finding your location…';
 const current=()=>locationEnabled&&generation===watchGeneration&&!document.hidden&&!$('planner').hidden;
 function onFix({coords}){
  if(!current())return;
  const {latitude:lat,longitude:lon,accuracy}=coords;
  if(!Number.isFinite(lat)||!Number.isFinite(lon))return;
  const [x,y]=projectPub(lon,lat);
  position={lat,lon,x,y,accuracy};
  const inside=inAtlas(position);
  $('gpsStatus').textContent=inside?'Your live location':'Your location is outside the '+PUB_CITY.name+' map';
  const accuracyText=Number.isFinite(accuracy)?' · Accuracy ±'+Math.round(accuracy)+' m':'';
  $('gpsReading').textContent=lat.toFixed(5)+', '+lon.toFixed(5)+accuracyText;
  $('centreGPS').hidden=!inside;
  if(inside&&followLocation)centreOnPosition();else drawLocation();
  updateGPS();
 }
 function onError(error){
  if(!current())return;
  if(error.code===1){disableLocation();note('Location access is off. Allow it in your browser to show the blue dot.');return}
  clearFix();$('gpsStatus').textContent='Waiting for a location fix…';
 }
 try{
  watchId=navigator.geolocation.watchPosition(onFix,onError,{enableHighAccuracy:true,timeout:20000,maximumAge:0});
 }catch{
  disableLocation();note('Location is unavailable in this browser.');
 }
}
$('locate').onclick=()=>{
 if(locationEnabled){disableLocation();return}
 if(!navigator.geolocation){note('Location is unavailable in this browser.');return}
 locationEnabled=true;followLocation=true;$('locate').setAttribute('aria-pressed','true');$('gpsPanel').hidden=false;
 // Switch to location-independent tile loading before any position can move the map.
 prepareLocalMapTiles().then(()=>{if(locationEnabled&&!document.hidden&&!$('planner').hidden)drawMap()});
 syncLocationWatch();
};
$('centreGPS').onclick=()=>{followLocation=true;centreOnPosition()};
document.addEventListener('visibilitychange',syncLocationWatch);
window.addEventListener('pagehide',disableLocation);
new ResizeObserver(()=>{
 if(!map.clientWidth)return;
 if(followLocation&&inAtlas(position))centreOnPosition();
 else if(wholeCity())fitCity();else fitRoute();
}).observe(map);
const shareDialog=$('shareDialog');
$('shareWalk').onclick=()=>{
 const url=routeLink(route,document.querySelector('link[rel=canonical]').href);
 const image=$('routeQr');
 try{
  const qr=qrcode(0,'M');
  qr.addData(url,'Byte');qr.make();
  image.src=qr.createDataURL(6,24);image.hidden=false;
  $('shareHint').textContent='Scan to open the same pub-by-pub route.';
 }catch{
  image.hidden=true;image.removeAttribute('src');
  $('shareHint').textContent='This walk is too long for a QR code. Share the route link below.';
 }
 $('routeLink').value=url;
 $('shareRouteName').textContent=pubs.get(route.ids[0]).name+' → '+pubs.get(route.ids.at(-1)).name;
 $('shareStats').textContent=route.ids.length+' pubs · '+summaryStats(route);
 $('shareStatus').textContent='';
 $('sendRoute').hidden=typeof navigator.share!=='function';
 shareDialog.showModal();
};
$('closeShare').onclick=()=>shareDialog.close();
shareDialog.addEventListener('click',event=>{
 if(event.target!==shareDialog)return;
 const rect=shareDialog.getBoundingClientRect();
 if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)shareDialog.close();
});
$('copyRoute').onclick=async()=>{
 const link=$('routeLink');
 try{
  await navigator.clipboard.writeText(link.value);
  $('shareStatus').textContent='Route link copied.';
 }catch{
  link.focus();link.select();link.setSelectionRange(0,link.value.length);
  $('shareStatus').textContent='The route link is selected. Use Copy to share it.';
 }
};
$('sendRoute').onclick=async()=>{
 try{
  await navigator.share({title:'Pubways · '+$('shareRouteName').textContent,url:$('routeLink').value});
 }catch(error){
  if(error.name!=='AbortError')$('shareStatus').textContent='Use Copy link to share this walk.';
 }
};
const sharedVia=requestedWalk.get('via');
const sharedStops=sharedVia?sharedVia.split('.'):null;
if(hasWalk&&requestedWalk.get('edit')==='1')customVia=sharedStops??[];
const sharedIds=[startPub,...(sharedStops??[]),endPub];
if(hasRemoved(sharedIds)&&sharedIds.every(knownStop)&&new Set(sharedIds).size===sharedIds.length)
 openChangedWalk(sharedIds,parseLimit(requestedWalk.get('max')));
else updateRoute(hasWalk?sharedStops:PUB_CITY.defaultVia);
