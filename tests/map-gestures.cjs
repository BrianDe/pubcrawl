// Run with node tests/map-gestures.cjs. Exercise the same handlers as the planner.
const assert = require('node:assert/strict');
const source = require('node:fs').readFileSync(__dirname+'/../dist/app.js','utf8');
const capture = new Map();
const pin = {setPointerCapture(id){capture.set(id,this)}};
const map = {...pin,clientWidth:400,clientHeight:500,
 getBoundingClientRect:()=>({left:20,top:60}),
 hasPointerCapture(id){return capture.get(id)===this}
};
const ctx = {map, PUB_MAP:{width:4000,height:5000}, followLocation:true,
 document:{addEventListener(name,fn){ctx[name]=fn}},
 requestAnimationFrame(fn){assert.ok(!ctx.frame);ctx.frame=fn;return 1},
 drawMap(){ctx.rendered=ctx.view}
};
require('node:vm').runInNewContext(
 source.slice(source.indexOf('function bounded('),source.indexOf('function fitRoute('))+
 source.slice(source.indexOf('const mapPointers='),source.indexOf('map.onkeydown=')),ctx);
ctx.view=ctx.bounded(2000,2500,1);
const event=(pointerId,x,y,button=null)=>({pointerId,button:0,pointerType:'touch',
 clientX:x+20,clientY:y+60,target:{closest:()=>button}});
const point=(x,y)=>[ctx.view.x+x*ctx.view.scale,ctx.view.y+y*ctx.view.scale];
const anchor=point(150,100);
map.onpointerdown(event(1,100,100,pin));
map.onpointermove(event(1,101,100));
assert.equal(capture.get(1),pin); // A tap with slight jitter keeps the button.
map.onpointerup(event(1));
map.onpointerdown(event(1,100,100,pin));
map.onpointerdown(event(2,200,100));
ctx.lostpointercapture(event(1)); // Pin handed capture to the map.
map.onpointermove(event(1,60,120));
map.onpointermove(event(2,260,120));
assert.equal(ctx.view.scale,0.5);
assert.deepEqual(point(160,120),anchor);
assert.equal(ctx.followLocation,false);
ctx.frame();ctx.frame=null;
assert.equal(ctx.rendered,ctx.view);
map.onpointermove(event(2,110,120));
assert.equal(ctx.view.scale,2);
assert.deepEqual(point(85,120),anchor);
map.onpointermove(event(2,60,120));
assert.equal(ctx.view.scale,10);
map.onpointermove(event(2,1060,120));
assert.equal(ctx.view.scale,0.15);
map.onpointermove(event(2,260,120));
map.onpointerup(event(2));
const x=ctx.view.x;
map.onpointermove(event(1,80,120));
assert.equal(ctx.view.x,x-10);
map.onpointercancel(event(1));
const stopped=ctx.view;
map.onpointermove(event(1,100,100));
assert.equal(ctx.view,stopped);
map.onpointerdown(event(3,40,40));
capture.delete(3);
ctx.lostpointercapture(event(3));
map.onpointermove(event(3,60,40));
assert.equal(ctx.view,stopped);
console.log('Map gesture checks passed');
