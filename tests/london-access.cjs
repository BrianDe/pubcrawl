// Exercise the planner, street graph, and reconstruction of explicit stops.
const assert=require('node:assert/strict'), fs=require('node:fs'),vm=require('node:vm');
const read=file=>fs.readFileSync(__dirname+'/../dist/'+file);
async function test(){
 const {applyAccess,accessLeg}=await import('../dist/london/access.js');
 const {pubs,links,removedIds}=JSON.parse(read('london/atlas.json'));
 const special=pubs.filter(p=>p.routable===false);
 assert.equal(special.length,26);
 assert.deepEqual(removedIds,require('../scripts/london/removed.json'));
 assert.equal(removedIds.length,4);
 assert(pubs.every(p=>!removedIds.includes(p.id)));
 assert(links.every(([a,b])=>!removedIds.includes(a)&&!removedIds.includes(b)));
 applyAccess(pubs);
 assert(!pubs.some(p=>p.name.includes('(former site)')));
 assert.equal(special.filter(p=>p.access.terminal).length,20);
 assert.equal(special.filter(p=>p.access.node).length,3);
 assert.equal(special.filter(p=>p.access.external).length,3);
 global.PUB_CITY={pubs,links,removedIds,curatedIds:[],curatedLegs:[],legs:[],metresPerLat:111240,
   metresPerLon:69285,assetRoot:'london/',streetFile:'network.json',accessLeg};
 global.fetch=async file=>new Response(read(file));
 vm.runInThisContext(read('walking.js').toString());
 const app=read('app.js').toString();
 vm.runInThisContext(app.slice(app.indexOf('const originalIds'),app.indexOf('const options=')));
 const g=await loadStreetGraph();
 for(const p of special){
  assert(p.restricted&&p.routable&&p.access.hint&&!/directions unavailable/i.test(p.accessNote));
  const score=q=>Math.hypot(q.lat-p.lat,(q.lon-p.lon)*.62);
  const other=pubs.filter(q=>!q.restricted&&!q.unavailable&&q.id in g.snaps)
   .reduce((a,b)=>score(a)<score(b)?a:b);
  for(const [a,b] of [[p,other],[other,p]]){
   const r=await planWalk(a.id,b.id,null,null,false),leg=r.legs[0];
   assert.deepEqual(r.ids,[a.id,b.id]);assert.equal(leg.to,b.id);
   if(p.access.node){
    assert(r.meters>0&&leg.points.length>1);
    assert.deepEqual(p===b?leg.points.at(-1):leg.points[0],[p.access.lon,p.access.lat]);
   }else{
    assert(leg.guide&&leg.points.length===0&&r.meters===0);
    const dir=new URL(leg.links.at(-1)[1]);
    assert.equal(dir.searchParams.get('travelmode'),p.access.terminal?'transit':'walking');
   }
  }
 }
 const queen='n4525422451',oceanic='fhrs-1486350',whittle='fhrs-1949567',globe='w438299710';
 const itinerary=[queen,oceanic,globe,whittle];
 const fields={from:{},to:{},maxPubs:{}};
 const ctx={PUB_CITY,pubs:new Map(pubs.map(p=>[p.id,p])),parseLimit,$:id=>fields[id],
  note(){},updateRoute(){}};
 vm.runInNewContext(app.slice(app.indexOf('const removedIds='),app.indexOf('const requestedWalk='))+
   app.slice(app.indexOf('function readSaved('),app.indexOf('try{\n const data=JSON.parse(localStorage')),ctx);
 const old=[queen,removedIds[0],oceanic,globe];
 const saved=ctx.readSaved({ids:old,meters:0,custom:true});
 ctx.openChangedWalk(saved.ids);
 assert.deepEqual(saved.ids,old);assert.deepEqual(ctx.customVia,[oceanic]);
 assert.equal(fields.from.value,queen);assert.equal(fields.to.value,globe);
 ctx.openChangedWalk([removedIds[1],queen,removedIds[2]]);
 assert.deepEqual(ctx.customVia,[queen]);
 assert.equal(fields.from.value,'');assert.equal(fields.to.value,'');
 const result=await planWalk(queen,whittle,null,itinerary.slice(1,-1),true);
 assert.deepEqual(result.ids,itinerary);
 assert.match(result.legs[0].text,/pedestrian subway/);
 assert.match(result.legs[1].text,/terminal transfer is required/);
 assert.match(result.legs[2].text,/Eligible passengers only/);
 assert.match((await planWalk(whittle,queen)).legs[0].text,/Re-entry is not guaranteed/);
 assert.deepEqual((await optimisedWalk(itinerary)).ids,itinerary);
 console.log('26 venue approaches and departures, terminal transfers and explicit itineraries passed.');
}
test().catch(error=>{console.error(error);process.exitCode=1});
