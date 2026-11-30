const cityPicker = document.getElementById('cityPicker');
const seattle = new URLSearchParams(location.search).get('city') === 'seattle';
const city = seattle ? 'Seattle' : 'London';
cityPicker.value = city.toLowerCase();
cityPicker.addEventListener('change', () => {
  const url = new URL(location.href);
  url.search = '';
  url.hash = '';
  if (cityPicker.value === 'seattle') url.searchParams.set('city', 'seattle');
  location.assign(url);
});
window.addEventListener('pageshow', () => { cityPicker.value = city.toLowerCase(); });

document.title = 'Pubways · ' + city + ' walking atlas';
document.documentElement.lang = seattle ? 'en-US' : 'en-GB';
document.querySelector('.brand').href = seattle ? './?city=seattle' : './';
document.querySelector('.pub-art').src = seattle ? 'seattle/engraving.webp' : 'pub-engraving.webp';
document.getElementById('savedIntro').textContent = city + ' walks you’ve kept on this device.';
if (seattle) {
  const credit = document.createElement('a');
  credit.href = 'https://openmaptiles.org/';
  credit.textContent = 'OpenMapTiles';
  credit.target = '_blank';
  credit.rel = 'noopener';
  document.querySelector('.attribution').append(' · ', credit);
  document.querySelector('label[for="areaFilter"]').textContent = 'Neighborhood';
  document.querySelector('#areaFilter option').textContent = 'All neighborhoods';
  document.getElementById('venueTypeField').hidden = false;
  document.querySelector('label[for="pubQuery"]').textContent = 'Search venues';
  document.getElementById('pubQuery').placeholder = 'Venue, hotel, street or neighborhood';
}

async function readAtlasFile(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error('Atlas file unavailable');
  return response.json();
}

async function loadCity() {
  if (seattle) {
    const [atlas, map] = await Promise.all([
      readAtlasFile('seattle/atlas.json'), readAtlasFile('seattle/config.json')
    ]);
    return {
      id: 'seattle', name: city, assetRoot: 'seattle/', map, pubs: atlas.pubs, legs: atlas.legs,
      curatedIds: [], curatedLegs: [], defaultFrom: 'sea-the-diller-room', defaultTo: 'sea-the-5-point-cafe',
      metresPerLon: 75200, metresPerLat: 111180, savedKey: 'pubways.saved.seattle.v1'
    };
  }
  await Promise.all([import('./places.js'), import('./paths.js'), import('./expanded.js')]);
  return {
    id: 'london', name: city, assetRoot: '', pubs: [...window.PUBS, ...window.EXTRA_PUBS],
    legs: window.EXTRA_LEGS, curatedIds: window.PUBS.map(pub => pub.id),
    curatedLegs: window.LEGS.map(e => [e.a, e.b, e.meters, e.forward, e.reverse, window.WALK_PATHS[e.a + ':' + e.b]]),
    defaultFrom: 'anchor', defaultTo: 'tap', metresPerLon: 69285, metresPerLat: 111240,
    savedKey: 'pubways.saved.v1',
    map: {width: 14209.33914638, height: 7104.66957319, tileSize: 1014.95279617, columns: 14, rows: 7, firstTileColumn: -3,
      westMercator: -26905.83395638202, northMercator: 6716674.5494750077, metersPerUnit: 2.409949422637}
  };
}

try {
  window.PUB_CITY = await loadCity();
  window.PUB_MAP = window.PUB_CITY.map;
  await import('./app.js');
} catch {
  document.getElementById('coverage').textContent = 'The ' + city + ' atlas could not be loaded.';
  const retry = document.getElementById('retryRoute');
  retry.hidden = false;
  retry.textContent = 'Reload atlas';
  retry.onclick = () => location.reload();
}
