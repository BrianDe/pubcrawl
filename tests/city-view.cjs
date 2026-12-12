// Exercise the actual overview controls against all published atlases.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const read=f=>fs.readFileSync(__dirname+'/../dist/'+f,'utf8');
const app=read('app.js'),projection=read('projection.js');
const button=()=>({style:{},offsetWidth:100,setAttribute(){}});
for(const [id,name] of Object.entries({london:'London',nyc:'New York City',dublin:'Dublin',seattle:'Seattle',helsinki:'Helsinki',berlin:'Berlin',newcastle:'Newcastle upon Tyne',cambridge:'Cambridge'})){
 const map={focus(){}},elements={cityView:button(),nearby:button(),popup:button()};
 const c={map,PUB_CITY:{id,name},PUB_MAP:JSON.parse(read(id+'/config.json')),
  options:JSON.parse(read(id+'/atlas.json')).pubs.filter(p=>!p.unavailable),
  route:{},document:{createElement:button},$:id=>elements[id],
  fitRoute(){c.view=c.bounded(3000,4000,1);c.drawMap()},
  window:{}};
 vm.runInNewContext(projection.slice(0,projection.indexOf('// Once'))+
 'const venueCoordinates=new Map(options.map(p=>[p.id,window.projectPub(p.lon,p.lat)]));'+
 app.slice(app.indexOf('function bounded('),app.indexOf('function fitRoute('))+
 app.slice(app.indexOf('const cityView='),app.indexOf('function showPub('))+
 'function drawMap(){'+app.slice(app.indexOf(' const whole=wholeCity()'),app.indexOf(' // Begin a new path'))+'}',c);
 assert.equal(elements.cityView.hidden,false);
 for(const [clientWidth,clientHeight] of [[320,325],[375,400],[800,450]]){
  Object.assign(map,{clientWidth,clientHeight});c.fitRoute();
  assert.equal(elements.cityView.textContent,'All '+name);
  elements.cityView.onclick();
  assert(c.wholeCity());
  assert.equal(elements.cityView.textContent,'Fit route');
  for(const p of c.options){
   const [x,y]=c.window.projectPub(p.lon,p.lat),v=c.view;
   assert(x>=v.x&&x<=v.x+v.w&&y>=v.y&&y<=v.y+v.h,p.name);
  }
  const pins=c.areaPins([{px:clientWidth/2,py:clientHeight*.4}]);
  assert(pins.length&&pins.every(pin=>pin.textContent));
  console.log(name,clientWidth,pins.length,'area labels');
  pins[0].onclick();
  assert(c.showNearby&&!c.wholeCity());
  elements.cityView.onclick();
  assert(!c.showNearby&&c.wholeCity());
  elements.cityView.onclick();
  assert.equal(c.view.scale,1);
 }
}
