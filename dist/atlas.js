const cityPicker = document.getElementById('cityPicker');
const cityId = [...cityPicker.options].find(option =>
  option.value === new URLSearchParams(location.search).get('city'))?.value || 'london';
cityPicker.value = cityId;
const city = cityPicker.selectedOptions[0].textContent;
cityPicker.addEventListener('change', () => {
  const url = new URL(location.href);
  url.search = '';
  url.hash = '';
  if (cityPicker.value !== 'london') url.searchParams.set('city', cityPicker.value);
  location.assign(url);
});
cityPicker.disabled = false;
window.addEventListener('pageshow', () => { cityPicker.value = cityId; });

document.title = 'Pubways · ' + city + ' walking atlas';
document.documentElement.lang = {seattle: 'en-US', nyc: 'en-US', dublin: 'en-IE', london: 'en-GB', helsinki: 'en-FI', berlin: 'en-DE', newcastle: 'en-GB', cambridge: 'en-GB'}[cityId];
document.querySelector('.brand').href = cityId === 'london' ? './' : './?city=' + cityId;
document.querySelector('.pub-art').src = cityId === 'seattle' ? 'seattle/engraving.webp' : 'pub-engraving.webp';
document.getElementById('savedIntro').textContent = city + ' walks you’ve kept on this device.';
{
  document.getElementById('venueTypeField').hidden = false;
  document.querySelector('label[for="pubQuery"]').textContent = 'Search venues';
}
if (cityId === 'seattle') {
  const credit = document.createElement('a');
  credit.href = 'https://openmaptiles.org/';
  credit.textContent = 'OpenMapTiles';
  credit.target = '_blank';
  credit.rel = 'noopener';
  document.querySelector('.attribution').append(' · ', credit);
  document.querySelector('label[for="areaFilter"]').textContent = 'Neighborhood';
  document.querySelector('#areaFilter option').textContent = 'All neighborhoods';
  document.getElementById('pubQuery').placeholder = 'Venue, hotel, street or neighborhood';
}
if (cityId === 'nyc') {
  document.querySelector('label[for="areaFilter"]').textContent = 'Borough or neighborhood';
  document.querySelector('#areaFilter option').textContent = 'All areas';
  document.getElementById('pubQuery').placeholder = 'Venue, street, neighborhood or borough';
  const attribution = document.querySelector('.attribution');
  attribution.replaceChildren();
  for (const [label, url] of [
    ['NY State Liquor Authority', 'https://data.ny.gov/d/9s3h-dpkz'],
    ['City of New York', 'https://opendata.cityofnewyork.us/'],
    ['US Census', 'https://www.census.gov/geographies.html'],
    ['© OpenStreetMap contributors', 'https://www.openstreetmap.org/copyright']
  ]) {
    const link = document.createElement('a');
    link.href = url;
    link.textContent = label;
    link.target = '_blank';
    link.rel = 'noopener';
    if (attribution.childElementCount) attribution.append(' · ');
    attribution.append(link);
  }
}
if (cityId === 'newcastle' || cityId === 'cambridge') {
  const source = document.querySelector('.attribution a:last-child');
  source.href = 'https://ratings.food.gov.uk/open-data';
  source.textContent = 'Food Standards Agency';
  const boundary = source.cloneNode(false);
  boundary.href = 'https://www.data.gov.uk/dataset/11d2f1bc-0db2-4c4e-9d89-bafdd3032d45/wards-december-2025-boundaries-uk-bgc';
  boundary.textContent = 'Wards: ONS / OS © Crown copyright';
  source.parentElement.append(' · ', boundary);
  document.querySelector('label[for="areaFilter"]').textContent = 'Ward';
  document.querySelector('#areaFilter option').textContent = 'All wards';
  document.getElementById('pubQuery').placeholder = 'Venue, street, postcode or ward';
}
if (cityId === 'berlin') {
  const credit = document.querySelector('.attribution a:last-child');
  credit.href = 'https://download.geofabrik.de/europe/germany/berlin.html';
  credit.textContent = 'Geofabrik';
  document.querySelector('label[for="areaFilter"]').textContent = 'Borough or neighbourhood';
  document.querySelector('#areaFilter option').textContent = 'All areas';
  document.getElementById('pubQuery').placeholder = 'Venue, street, neighbourhood or borough';
}
if (cityId === 'helsinki') {
  const credit = document.querySelector('.attribution a:last-child');
  credit.href = 'https://kartta.hel.fi/';
  credit.textContent = 'Helsinki districts';
  for (const [label, url] of [
    ['City of Helsinki Service Map', 'https://servicemap.hel.fi/'],
    ['Finnish alcohol licence register', 'https://avoindata.suomi.fi/data/fi/dataset/alkoholielinkeinorekisteri']
  ]) {
    const link = credit.cloneNode(false);
    link.href = url;
    link.textContent = label;
    credit.parentElement.append(' · ', link);
  }
  document.querySelector('label[for="areaFilter"]').textContent = 'District';
  document.querySelector('#areaFilter option').textContent = 'All districts';
  document.getElementById('pubQuery').placeholder = 'Venue, street or district';
}
if (cityId === 'dublin') {
  const credit = document.querySelector('.attribution a:last-child');
  credit.href = 'https://www.revenue.ie/en/corporate/information-about-revenue/statistics/excise/licences/liquor-licences.aspx';
  credit.textContent = 'Revenue licence register';
  document.getElementById('pubQuery').placeholder = 'Venue, street or neighbourhood';
  const filter = document.getElementById('venueType');
  filter.replaceChildren(...Object.entries({
    '': 'All venues', pub: 'Pubs', bar: 'Bars', hotel: 'Hotel bars', restaurant: 'Licensed restaurants & cafés',
    taproom: 'Taprooms & brewpubs', nightclub: 'Nightclubs', biergarten: 'Beer gardens'
  }).map(([value,label]) => new Option(label,value)));
}

async function readAtlasFile(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error('Atlas file unavailable');
  return response.json();
}

async function loadCity() {
  if (cityId !== 'london') {
    const root = cityId + '/';
    const [atlas, map] = await Promise.all([readAtlasFile(root + (cityId === 'helsinki' ? 'atlas.json?v=hel2' : 'atlas.json')), readAtlasFile(root + 'config.json')]);
    const details = {
      cambridge: {defaultFrom: 'cam-w149032866', defaultTo: 'cam-w137992313',
        defaultVia: ['cam-n2538127975', 'cam-n20921876'], defaultMaxPubs: 4,
        metresPerLon: 68370, metresPerLat: 111270, streetFile: 'streets.json.gz'},
      newcastle: {defaultFrom: 'ncl-w1151916342', defaultTo: 'ncl-w132013219',
        defaultVia: ['ncl-n1829204104', 'ncl-w132013222'], defaultMaxPubs: 4,
        metresPerLon: 64000, metresPerLat: 111325, streetFile: 'streets.json.gz'},
      berlin: {defaultFrom: 'ber-n4866118021', defaultTo: 'ber-n1746938767',
        defaultVia: ['ber-n3390615493', 'ber-n5884458286'], defaultMaxPubs: 4,
        metresPerLon: 67900, metresPerLat: 111275, streetFile: 'network.json'},
      helsinki: {defaultFrom: 'hel-n1376356016', defaultTo: 'hel-n5368320181',
        defaultVia: ['hel-n1369465658', 'hel-n3423321083'], defaultMaxPubs: 4,
        metresPerLon: 55500, metresPerLat: 111415, streetFile: 'streets.json.gz?v=hel2'},
      dublin: {defaultFrom: 'dub-n10013398691', defaultTo: 'dub-w271055200', metresPerLon: 66540, metresPerLat: 111295,
        streetFile: 'streets.json.gz'},
      seattle: {defaultFrom: 'sea-the-diller-room', defaultTo: 'sea-the-5-point-cafe', metresPerLon: 75200, metresPerLat: 111180},
      nyc: {defaultFrom: 'sla-0138-21-123999', defaultTo: 'sla-0340-22-107833', metresPerLon: 84450, metresPerLat: 111050, defaultMaxPubs: 6,
        defaultVia: ['sla-0240-23-141152', 'sla-0340-26-147656'],
        streetFile: 'streets.json.gz'}
    }[cityId];
    return {
      id: cityId, name: city, assetRoot: root, map, pubs: atlas.pubs, legs: atlas.legs || [], links: atlas.links,
      curatedIds: [], curatedLegs: [], savedKey: 'pubways.saved.' + cityId + '.v1', ...details
    };
  }
  document.querySelector('label[for="areaFilter"]').textContent = 'Borough or area';
  document.querySelector('#areaFilter option').textContent = 'All areas';
  document.getElementById('pubQuery').placeholder = 'Name, street, postcode or area';
  const credit = document.createElement('a');
  credit.href = 'https://ratings.food.gov.uk/open-data';
  credit.target = '_blank';
  credit.rel = 'noopener';
  credit.textContent = 'Food Standards Agency';
  document.querySelector('.attribution').append(' · ', credit);
  const [atlas, map] = await Promise.all([
    readAtlasFile('london/atlas.json?v=ldn2'), readAtlasFile('london/config.json'),
    import('./places.js'), import('./paths.js'), import('./expanded.js')
  ]);
  const {applyAccess, accessLeg} = await import('./london/access.js?v=e8780932224c');
  applyAccess(atlas.pubs);
  return {
    accessLeg, removedIds: atlas.removedIds, id: 'london', name: city, assetRoot: 'london/', pubs: atlas.pubs, links: atlas.links,
    streetFile: 'network.json?v=ldn1', map,
    legs: window.EXTRA_LEGS, curatedIds: window.PUBS.map(pub => pub.id),
    curatedLegs: window.LEGS.map(e => [e.a, e.b, e.meters, e.forward, e.reverse, window.WALK_PATHS[e.a + ':' + e.b]]),
    defaultFrom: 'anchor', defaultTo: 'tap', metresPerLon: 69285, metresPerLat: 111240,
    savedKey: 'pubways.saved.v1',
    inset: {width: 14209.33914638, height: 7104.66957319, tileSize: 1014.95279617, columns: 14, rows: 7, firstTileColumn: -3,
      westMercator: -26905.83395638202, northMercator: 6716674.5494750077, metersPerUnit: 2.409949422637}
  };
}

try {
  window.PUB_CITY = await loadCity();
  window.PUB_MAP = window.PUB_CITY.map;
  await import('./app.js?v=0092a229f03a');
} catch {
  document.getElementById('coverage').textContent = 'The ' + city + ' atlas could not be loaded.';
  const retry = document.getElementById('retryRoute');
  retry.hidden = false;
  retry.textContent = 'Reload atlas';
  retry.onclick = () => location.reload();
}
