'use strict';
// The graph is loaded only when two itinerary stops need a new pedestrian leg.
let streetGraphRequest;
function loadStreetGraph(){
 if(!streetGraphRequest){
  streetGraphRequest=fetch(PUB_CITY.assetRoot+(PUB_CITY.streetFile || 'streets.json')).then(async response=>{
   if(!response.ok)throw new Error('Street map unavailable');
   let graph;
   if(PUB_CITY.streetFile?.endsWith('.gz')){
    const blob=await response.blob();
    const header=new Uint8Array(await blob.slice(0,2).arrayBuffer());
    const stream=header[0]===31&&header[1]===139?blob.stream().pipeThrough(new DecompressionStream('gzip')):blob.stream();
    graph=await new Response(stream).json();
   }else graph=await response.json();
   const adjacent=Array.from({length:graph.nodes.length},()=>[]);
   for(const [a,b,cost,name] of graph.edges){
    adjacent[a].push([b,cost,name]);
    adjacent[b].push([a,cost,name]);
   }
   return {nodes:graph.nodes,names:graph.names,snaps:graph.snaps,scale:graph.scale,adjacent};
  }).catch(error=>{streetGraphRequest=null;throw error});
 }
 return streetGraphRequest;
}

// A binary min-heap keeps shortest-path searches responsive for long walks.
class WalkingQueue{
 items=[];
 push(id,cost){
  const q=this.items;
  let i=q.length;
  while(i>0){
   const parent=(i-1)>>1;
   if(q[parent].cost<=cost)break;
   q[i]=q[parent];i=parent;
  }
  q[i]={id,cost};
 }
 pop(){
  const q=this.items,first=q[0],last=q.pop();
  if(q.length){
   let i=0;
   while(2*i+1<q.length){
    let child=2*i+1;
    if(child+1<q.length&&q[child+1].cost<q[child].cost)child++;
    if(last.cost<=q[child].cost)break;
    q[i]=q[child];i=child;
   }
   q[i]=last;
  }
  return first;
 }
}
function streetLeg(graph,a,b){
 const {nodes,scale,adjacent,snaps,names}=graph,start=snaps[a.id],end=snaps[b.id];
 if(start===undefined||end===undefined)throw new Error('Unmapped endpoint');
 const costs=new Float64Array(nodes.length).fill(Infinity);
 const previous=new Int32Array(nodes.length).fill(-1),street=new Int32Array(nodes.length);
 const queue=new WalkingQueue();costs[start]=0;queue.push(start,0);
 while(queue.items.length){
  const {id,cost}=queue.pop();
  if(id===end)break;
  if(cost!==costs[id])continue;
  for(const [next,weight,name] of adjacent[id]){
   const candidate=cost+weight;
   if(candidate>=costs[next])continue;
   costs[next]=candidate;previous[next]=id;street[next]=name;queue.push(next,candidate);
  }
 }
 if(!Number.isFinite(costs[end]))throw new Error('Disconnected endpoints');
 const path=[];
 for(let id=end;id!==-1;id=previous[id])path.push(id);
 path.reverse();
 const points=path.map(id=>[nodes[id][0]/scale,nodes[id][1]/scale]);
 let meters=0;
 const sections=[];
 for(let i=1;i<points.length;i++){
  const length=Math.hypot((points[i][0]-points[i-1][0])*PUB_CITY.metresPerLon,(points[i][1]-points[i-1][1])*PUB_CITY.metresPerLat);
  meters+=length;
  const name=names[street[path[i]]];
  if(!name)continue;
  if(sections.at(-1)?.name===name)sections.at(-1).length+=length;
  else sections.push({name,length,index:i});
 }
 if(meters===0){
  const point=points[0];
  return {to:b.id,text:'Both stops share a mapped street access point. Find '+b.name+' at '+(b.hotel||b.address||b.area)+'.',meters:0,points:[point,point]};
 }
 const mainStreets=sections.filter(s=>s.length>12).sort((x,y)=>y.length-x.length).slice(0,4).sort((x,y)=>x.index-y.index);
 const via=mainStreets.length?' via '+mainStreets.map(s=>s.name).join(', then '):' along the marked path';
 return {to:b.id,text:'Walk from '+a.name+' to '+b.name+via+'.',meters:Math.round(meters),points};
}
