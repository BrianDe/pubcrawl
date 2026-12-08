window.projectPub = function(lon, lat) {
  const rad = Math.PI / 180;
  return [(6378137 * lon * rad - PUB_MAP.westMercator) / PUB_MAP.metersPerUnit,
          (PUB_MAP.northMercator - 6378137 * Math.asinh(Math.tan(lat * rad))) / PUB_MAP.metersPerUnit];
};

// Once a visitor enables location, map movement only selects local image blobs.
// Load the same atlas for every visitor, even if an individual tile fails.
let localTileImages=null;
let atlasLoad;
function tileURL(x,y){
  const column = x + (PUB_MAP.firstTileColumn ?? 0);
  const row = y + (PUB_MAP.firstTileRow ?? 0);
  return PUB_CITY.assetRoot+'tiles/'+column+'-'+row+'.'+(PUB_MAP.tileExtension || 'svg');
}
function prepareLocalMapTiles(){
  if(atlasLoad)return atlasLoad;
  localTileImages=new Map();
  const loads=[];
  for(let y=0;y<PUB_MAP.rows;y++){
    for(let x=0;x<PUB_MAP.columns;x++){
      const key=x+'-'+y;
      const load=fetch(tileURL(x,y),{cache:'force-cache'}).then(async response=>{
        if(response.ok){
          const svg=await response.blob();
          localTileImages.set(key,URL.createObjectURL(new Blob([svg],{type:PUB_MAP.tileExtension==='webp'?'image/webp':'image/svg+xml'})));
        }
      });
      loads.push(load);
    }
  }
  atlasLoad=Promise.allSettled(loads);
  return atlasLoad;
}

window.renderPubMapTiles = function(group, view, pixelWidth) {
  if (!group || !view || !(pixelWidth > 0) || !(view.w > 0)) return;
  const {width,height,tileSize,columns,rows} = window.PUB_MAP;
  const image = (href,x,y,w,h) => {
    const node = document.createElementNS('http://www.w3.org/2000/svg','image');
    for (const [key,value] of Object.entries({href,x,y,width:w,height:h,preserveAspectRatio:'none'}))
      node.setAttribute(key,value);
    return node;
  };
  if (!group.firstElementChild) {
    group.append(image(PUB_CITY.assetRoot+'map-overview.webp',0,0,width,height));
  }
  const xmin = Math.max(0, Math.floor(view.x / tileSize));
  const xmax = Math.min(columns - 1, Math.floor((view.x + view.w - 0.01) / tileSize));
  const ymin = Math.max(0, Math.floor(view.y / tileSize));
  const ymax = Math.min(rows - 1, Math.floor((view.y + view.h - 0.01) / tileSize));
  const desired = new Set();
  if (view.w / pixelWidth <= 3.0 && (xmax - xmin + 1) * (ymax - ymin + 1) <= 12) {
    for (let y = ymin; y <= ymax; y++)
      for (let x = xmin; x <= xmax; x++) desired.add(x + '-' + y);
  }
  for (const node of group.querySelectorAll('[data-tile]')) {
    if (desired.has(node.dataset.tile) && (!localTileImages || node.getAttribute('href')===localTileImages.get(node.dataset.tile))) desired.delete(node.dataset.tile);
    else node.remove();
  }
  for (const key of desired) {
    const [x,y] = key.split('-').map(Number);
    const href=localTileImages ? localTileImages.get(key) : tileURL(x,y);
    if(!href)continue;
    const node = image(href,x * tileSize,y * tileSize,tileSize,tileSize);
    node.dataset.tile = key;
    group.insertBefore(node,group.querySelector('[data-inset]'));
  }
  // Retain the original detailed street tiles where they cover the view.
  // GPS mode must use only the preloaded, location-independent atlas.
  const inset=PUB_CITY.inset;
  if (!inset) return;
  const detail=new Map();
  if (!localTileImages && view.w/pixelWidth <= 1.1) {
    const ox=(inset.westMercator-PUB_MAP.westMercator)/PUB_MAP.metersPerUnit;
    const oy=(PUB_MAP.northMercator-inset.northMercator)/PUB_MAP.metersPerUnit;
    const size=inset.tileSize*inset.metersPerUnit/PUB_MAP.metersPerUnit;
    for(let y=0;y<inset.rows;y++) for(let x=0;x<inset.columns;x++){
      const px=ox+x*size,py=oy+y*size;
      if(px>view.x+view.w||py>view.y+view.h||px+size<view.x||py+size<view.y)continue;
      detail.set('tiles/'+(x+inset.firstTileColumn)+'-'+y+'.svg',[px,py,size,size]);
    }
  }
  for (const node of group.querySelectorAll('[data-inset]')) {
    if (!detail.delete(node.getAttribute('href'))) node.remove();
  }
  for(const [url,position] of detail){
    const node=image(url,...position);
    node.dataset.inset='1';
    group.append(node);
  }
};
