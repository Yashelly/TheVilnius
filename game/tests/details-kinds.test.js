import test from 'node:test';
import assert from 'node:assert/strict';
import {buildDetails, hasContent, streetFactsFor, shortLines} from '../src/hud/details-kinds.js';
import {sourceLine, dateText, ordinal, floorsText, footnotes, seriesAt, rankText, numberSources, mergedSourceText, markGap, THIN_SPACE, keepAddress} from '../src/hud/fact-text.js';
import {poolFor, chooseCity, newRotation} from '../src/hud/city-pool.js';
import {createFacts} from '../src/hud/facts.js';
import {createTransitLookup, matchPlatform, clockText} from '../src/hud/transit-lookup.js';

test('wall art credits survive the full building record and only link to secure sources', () => {
  const mural = {artist: 'Millo', year: 2015, sources: ['map', 'https://example.org/art']};
  const get = () => buildDetails({type: 'building', title: 'Test', record: {properties: {wall_art_record: mural}}});
  assert.match(get().stories[0].text, /Millo \(2015\)/);
  assert.equal(get().links[0].url, mural.sources[1]);
  mural.sources[1] = 'javascript:void(0)';
  assert.deepEqual(get().links, []);
});

const SOURCES = {gtfs: {name: 'JUDU timetable (GTFS)'}, osm: {name: 'OpenStreetMap (Geofabrik extract)'}, 'rc-addresses': {name: 'Address Register, Centre of Registers'}, districts: {name: 'Vilnius elderships (municipal district polygons)'}, wikidata: {name: 'Wikidata Query Service'}};
const f = (value, status = 'Observed', source = 'osm', date = '2026-12-04', extra = {}) => ({value, status, source, date, ...extra});
const CITY = {
  city: {
    addresses: f(82380, 'Derived', ['rc-addresses'], '2026-12-01'), streets_with_addresses: f(2848, 'Derived', ['rc-addresses'], '2026-12-01'),
    platforms: f(1522, 'Derived', 'gtfs'), stop_names: f(763, 'Derived', 'gtfs'), trips: f(12047, 'Derived', 'gtfs'), routes: f({bus: 99, trolleybus: 16}, 'Derived', 'gtfs'),
    busiest_platform: f({name: 'Žaliasis tiltas', departures: 1148, routes: 24, stop: '5245'}, 'Derived', 'gtfs'), busiest_stop_name: f({name: 'Sietyno st.', departures: 2202}, 'Derived', 'gtfs'),
    most_addresses_street: f({name: 'Kryžiokų g.', addresses: 477}, 'Derived', ['rc-addresses'], '2026-12-01'),
    single_address_streets: f(43, 'Derived', ['rc-addresses'], '2026-12-01'),
    vehicles_out: f({trolleybus: {step_min: 5, counts: Array.from({length: 313}, (_, i) => (i === 169 ? 89 : 10))}, bus: {step_min: 5, counts: Array.from({length: 313}, () => 305)}}, 'Derived', 'gtfs'),
    peak_vehicles: f({trolleybus: {at: '16:30', vehicles: 151}, bus: {at: '08:00', vehicles: 360}}, 'Derived', 'gtfs'),
    longest_route: f({bus: {ref: '87', length_m: 25227, stops: 39}, trolleybus: {ref: '18', length_m: 15319, stops: 30}}, 'Derived', 'gtfs'),
    shortest_route: f({bus: {ref: '201', length_m: 4271, stops: 8}, trolleybus: {ref: '21', length_m: 5436, stops: 11}}, 'Derived', 'gtfs'),
    buildings_on_map: f(6134, 'Derived', 'scene', '2026-12-04', {scope: 'map'}),
    tallest_on_map: f({address: 'Konstitucijos pr. 7', floors: 33}, 'Derived', 'scene', '2026-12-04', {scope: 'map'}),
  },
  districts: {Lazdynai: {platforms: f(60, 'Derived', 'gtfs', '2026-12-04', {rank: {position: 8, of: 21}}), addresses: f(1235, 'Derived', ['rc-addresses', 'districts'], '2026-12-01', {rank: {position: 12, of: 21, set: 'districts', by: 'addresses', leader: {name: 'Verkiai', value: 16679}}})}, Verkiai: {addresses: f(16679, 'Derived', ['rc-addresses'])}, Viršuliškės: {addresses: f(266, 'Derived', ['rc-addresses'])}},
};
const sel = (type, props, extra = {}) => ({type, family: extra.family ?? type, title: extra.title ?? 'Name', subtitle: extra.subtitle ?? '', detail: extra.detail ?? '', id: extra.id ?? 'x',
  feature: {id: extra.id ?? 'x', properties: props}, sources: SOURCES, cityName: 'Vilnius', city: CITY, rotation: newRotation(), seconds: 14 * 3600 + 300, serviceDate: '2026-12-04', ...extra});
const ids = m => m.lines.map(l => l.id);

test('every view has a city line labelled with the city name, and a thing with nothing else still opens', () => {
  const m = buildDetails(sel('monument', {kind: 'memorial'}, {title: 'A monument'}));
  assert.equal(m.lines.length, 0);
  assert.match(m.city.label, /^In Vilnius$/);
  assert.ok(hasContent(m));
  for (const type of ['fountain', 'water', 'bridge', 'street', 'building']) assert.ok(hasContent(buildDetails(sel(type, {}))), `${type} is never empty`);
  assert.equal(hasContent(buildDetails({...sel('building', {}), city: null})), false, 'no facts, nothing to say: no empty view');
});

test('the structure: at most four lines about the thing and its place, at most two of them about the place, one city line', () => {
  const thing = {
    state: f('abandoned'), inside: f(['Cafe', 'Pharmacy']), floors: f({floors: 5, like: 125, of: 321, purpose: 'Multi-apartment', district: 'Lazdynai'}),
    street: f({name: 'Architektų g.', key: 'rc-1'}, 'Observed', 'rc-addresses', '2026-12-01'), nearest_stop: f({name: 'Riešutų st.', distance_m: 145, routes: {bus: ['7', '20']}}, 'Derived', 'gtfs'), district: f({name: 'Lazdynai'}, 'Derived', 'districts'),
    address: f('Architektų g. 2', 'Observed', 'rc-addresses', '2026-12-01'),
  };
  const along = {routes: f({bus: ['1', '2', '3', '4', '5']}, 'Derived', 'gtfs'), stops: f(12, 'Derived', 'gtfs')};
  const m = buildDetails(sel('building', {building_type: 'apartments'}, {thing, street: {addresses: f(169, 'Derived', 'rc-addresses', '2026-12-01', {rank: {position: 20, of: 2869, set: 'streets with addresses'}}), length_m: f(3564, 'Derived', 'osm'), ...along}}));
  assert.ok(m.lines.length + m.place.length <= 4);
  assert.ok(m.place.length <= 2);
  assert.equal(m.address, 'Architektų g. 2');
  assert.ok(m.addressMark > 0, 'the address carries a mark');
  assert.deepEqual(ids(m), ['state', 'inside', 'floors']);
  assert.equal(m.lines.find(l => l.id === 'floors').text, '5 floors, like 125 of the 321 multi-apartment buildings in Lazdynai');
  assert.equal(m.place.length, 1, 'a richer thing keeps fewer place lines');
  assert.match(m.place[0].text, /^Architektų g\. · 3\.6 km long · 5 bus routes, 12 stops$/, 'a building\'s street line: length and what runs along it');
  assert.ok(!/addresses/.test(m.place[0].text), 'no address count in a building\'s view');
  assert.ok(m.city && m.city.text);
});

test('an anonymous block with no thing lines gets two place lines and an inherited address reads "part of"', () => {
  const thing = {address: f('Šeškinės g. 22', 'Derived', 'rc-addresses', '2026-12-01', {via: 'building-x'}), street: f({name: 'Šeškinės g.', key: 'k'}), nearest_stop: f({name: 'Poliklinika', distance_m: 174, routes: {bus: ['1']}}, 'Derived', 'gtfs'), district: f({name: 'Šeškinė'}, 'Derived', 'districts')};
  const m = buildDetails(sel('building', {}, {thing}));
  assert.equal(m.address, 'part of Šeškinės g. 22');
  // The street line would only repeat the street of the address: it is left out, and the district takes its place.
  assert.deepEqual(m.place.map(l => l.id), ['stop', 'district']);
  assert.ok(m.suppressed.some(x => x.id === 'street'));
  const longer = buildDetails(sel('building', {}, {thing, street: {length_m: f(1700, 'Derived', 'osm', '2026-12-03')}}));
  assert.equal(longer.place.find(l => l.id === 'street').text, 'Šeškinės g. · 1.7 km long', 'a street line that says more than the address stays');
  assert.deepEqual(buildDetails(sel('building', {}, {thing: {beside: f({address: 'Siesikų g. 21', distance_m: 7}, 'Derived', 'osm')}})).address, 'beside Siesikų g. 21');
});

test('floors need a yardstick; heights only when observed; filler never shows', () => {
  const bare = buildDetails(sel('building', {height_m: 15, height_status: 'Estimated', roof_shape: 'gabled', footprint_area_m2: 500, building_type: 'apartments'}, {thing: {floors: f({floors: 4})}}));
  assert.ok(!ids(bare).includes('floors') && !ids(bare).includes('height'));
  assert.deepEqual(bare.suppressed.map(s => s.id).sort(), ['floors', 'height']);
  const published = buildDetails(sel('building', {height_m: 33, height_status: 'Observed'}, {thing: {}}));
  assert.equal(published.lines.find(l => l.id === 'height').text, '33 m');
  const church = buildDetails(sel('building', {building_type: 'church'}, {thing: {floors: f({floors: 1, like: 3, of: 9, purpose: 'Religious', district: 'X'}), religion: f('christian'), denomination: f('new_apostolic')}}));
  assert.ok(!ids(church).includes('floors'));
  assert.equal(church.lines.find(l => l.id === 'tradition').text, 'Christian, New apostolic');
});

test('a church: tradition, style and architect, and the date wording for an old building; Wikipedia is a link only', () => {
  const m = buildDetails(sel('building', {building_type: 'cathedral'}, {thing: {religion: f('christian'), style: f([{label: 'Classicism'}], 'Observed', 'wikidata', '2026-12-10', {record: 'Q1'}), architect: f([{label: 'Laurynas Gucevičius'}], 'Observed', 'wikidata', '2026-12-10', {record: 'Q1'}),
    inception: f({year: 1387}, 'Observed', 'wikidata'), wikipedia: f({en: 'https://en.wikipedia.org/wiki/Vilnius_Cathedral', lt: 'https://lt.wikipedia.org/wiki/Vilniaus_katedra'}, 'Observed', 'wikidata')}}));
  assert.equal(m.lines.find(l => l.id === 'by').text, 'Classicism, by Laurynas Gucevičius');
  assert.equal(m.lines.find(l => l.id === 'built').text, 'has stood here since 1387');
  assert.deepEqual(m.links.map(l => l.label), ['Wikipedia', 'Wikipedija']);
  assert.ok(!JSON.stringify(m).match(/article text|extract/i));
  assert.ok(m.sources.some(s => /Wikidata Q1/.test(s.text)));
});

test('footnotes: identical sources share one mark, in order of first appearance; lines of one publisher and date merge past four', () => {
  const t = {state: f('abandoned', 'Observed', 'osm', '2023-04-20'), inside: f(['a'], 'Observed', 'osm', '2023-04-20'), tradition: null,
    street: f({name: 'S'}, 'Observed', 'rc-addresses', '2026-12-01'), nearest_stop: f({name: 'N', distance_m: 50, routes: {bus: ['1']}}, 'Derived', 'gtfs'), district: f({name: 'D'}, 'Derived', 'districts')};
  const m = buildDetails(sel('building', {}, {thing: t}));
  assert.equal(m.lines[0].mark, m.lines[1].mark, 'two lines of one source share a numeral');
  assert.ok(m.sources.length <= 4);
  // Five different sources: no line leaves the view; the two OpenStreetMap lines of different dates stay apart, the rest is already distinct,
  // so this view keeps five source lines (the column scrolls) rather than lose a fact.
  const crowdedThing = {inside: f(['a'], 'Observed', 'osm', '2026-07-25'), state: f('abandoned', 'Observed', 'osm', '2026-05-25'), street: f({name: 'S'}, 'Observed', 'rc-addresses', '2026-12-01'),
    nearest_stop: f({name: 'N', distance_m: 50, routes: {bus: ['1']}}, 'Derived', 'gtfs'), district: f({name: 'D'}, 'Derived', 'districts')};
  const five = buildDetails(sel('building', {}, {thing: crowdedThing, street: {length_m: f(1000, 'Derived', 'osm', '2026-12-03')}}));
  assert.ok(five.city, 'the city line stays');
  assert.deepEqual(five.lines.map(l => l.id).concat(five.place.map(l => l.id)), ['state', 'inside', 'street', 'stop'], 'every line stays');
  assert.deepEqual(m.sources.map(s => s.n), m.sources.map((_, i) => i + 1).filter(n => m.sources.some(s => s.n === n)));
  const crowded = footnotes();
  assert.equal(crowded.mark('a'), 1); assert.equal(crowded.mark('b'), 2); assert.equal(crowded.mark('a'), 1);
});

test('source lines say who, when and how; computed facts say "counted from" or "counted on this map"', () => {
  assert.equal(sourceLine(f('x', 'Observed', 'rc-addresses', '2026-12-01'), SOURCES), 'Address Register, Centre of Registers, 1 Dec 2026');
  assert.equal(sourceLine(f(1, 'Derived', 'gtfs', '2026-12-04', {method: 'trips on the service date'}), SOURCES), 'counted from the JUDU timetable for 4 Dec 2026');
  assert.equal(sourceLine(f(145, 'Derived', 'gtfs', '2026-12-04', {method: 'straight line from the footprint centroid'}), SOURCES), 'derived from the JUDU timetable for 4 Dec 2026');
  assert.equal(sourceLine(f(1, 'Derived', 'scene', '2026-12-04', {scope: 'map'}), SOURCES), 'counted on this map');
  assert.equal(sourceLine(f(1, 'Estimated', 'osm', '2026-12-04'), SOURCES), 'estimated from OpenStreetMap, 4 Dec 2026');
  assert.equal(sourceLine(f(1, 'Observed', 'osm', '2026-12-04', {reviewed: '2026-12-05'}), SOURCES), 'OpenStreetMap, reviewed 5 Dec 2026');
  assert.equal(sourceLine(f(5, 'Observed', ['districts', 'osm', 'rc-buildings'], '2023-06-28'), SOURCES), 'OpenStreetMap and rc-buildings, 28 Jun 2023', 'the district polygons only place a thing');
  assert.equal(sourceLine({value: 1, status: 'Observed'}, SOURCES), null, 'no source, no line');
  assert.equal(dateText('2026-12-04'), '4 Dec 2026');
  assert.equal(ordinal(12), '12th'); assert.equal(ordinal(22), '22nd'); assert.equal(ordinal(2869), '2,869th');
});

test('a stop: next departures, routes, departures with rank, night service apart; no timetable match shows no thing lines', () => {
  const thing = {stop: f({match: 'scene', stop: '5697'}, 'Observed', 'gtfs'), routes: f({bus: ['7', '20'], trolleybus: ['2']}, 'Observed', 'gtfs'), departures: f(261, 'Derived', 'gtfs', '2026-12-04', {rank: {position: 287, of: 1522, set: 'platforms'}}),
    service: f({day: {first: '04:56', last: '00:41', last_after_midnight: true, trips: 980}, night: {first: '00:35', last: '05:40', trips: 66, routes: {bus: ['N2']}}}, 'Derived', 'gtfs'),
    nearest_stops: f([{name: 'Lazdynai', distance_m: 256}], 'Derived', 'gtfs')};
  const m = buildDetails(sel('stop', {name: 'X'}, {thing, subtitle: 'Stop', transit: {next: [{route: '7', time: '14:07'}, {route: '2', time: '14:08'}], routes: [{route: '7', shapes: ['s7']}]}}));
  assert.equal(m.kind, 'Bus and trolleybus stop');
  assert.equal(m.lines.find(l => l.id === 'next').text, '7 14:07 · 2 14:08');
  assert.equal(m.lines.find(l => l.id === 'departures').text, '261 a day', 'the 287th of 1,522 is not a sharp rank: not said');
  assert.equal(buildDetails(sel('stop', {}, {thing: {...thing, departures: f(1148, 'Derived', 'gtfs', '2026-12-04', {rank: {position: 1, of: 1522, set: 'platforms'}})}, subtitle: 'Stop'})).lines.find(l => l.id === 'departures').text, '1,148 a day, the most of 1,522 platforms');
  assert.match(m.lines.find(l => l.id === 'service').text, /^Served through the night; by day 04:56 to 00:41 \(after midnight\)$/);
  assert.deepEqual(m.lines.find(l => l.id === 'routes').items.map(i => !!i.action), [true, false, false]);
  assert.match(m.note, /^Follows the timetable for 4 Dec 2026, not a live position\.$/);
  assert.ok(!ids(m).includes('code') && !ids(m).includes('advertising'));
  const unmatched = buildDetails(sel('stop', {name: 'Y', equipment: {shelter: 'yes'}}, {thing: null}));
  assert.deepEqual(unmatched.lines, [], 'a stop without a timetable match has no thing lines');
  assert.ok(unmatched.city, 'but it still answers with a city line');
});

test('a vehicle: next stop with its time, route, "on the road" count and headway, trips with rank; one line that it follows the timetable', () => {
  const route = {ref: f('2'), mode: f('trolleybus'), ends: f(['Senoji plytinė', 'Stotis']), length_m: f(9929, 'Derived', 'gtfs'), stops: f(20, 'Derived', 'gtfs'),
    vehicles_out: f({step_min: 5, counts: Array.from({length: 313}, (_, i) => (i === 169 ? 10 : 3))}, 'Derived', 'gtfs'), headway_by_hour: f({'14': 6}, 'Derived', 'gtfs'),
    trips: f(357, 'Derived', 'gtfs', '2026-12-04', {rank: {position: 1, of: 16}})};
  const m = buildDetails({type: 'vehicle', family: 'vehicle', title: '2 · Saulėtekis', subtitle: 'Trolleybus', id: 'trip-1', record: {id: 'trip-1', properties: {kind: 'trolleybus', inspectionRows: {}}},
    route, live: {nextStop: 'Klinikų st.', nextStopId: '7', nextTime: '14:06'}, nextStopSelectable: true, sources: SOURCES, cityName: 'Vilnius', city: CITY, rotation: newRotation(), seconds: 14 * 3600 + 5 * 60, serviceDate: '2026-12-04'});
  const by = Object.fromEntries(m.lines.map(l => [l.id, l]));
  assert.equal(by.nextStop.text, 'Klinikų st. at 14:06');
  assert.deepEqual(by.nextStop.action, {do: 'stop', id: '7'});
  assert.equal(by.route.text, 'Senoji plytinė to Stotis, 9.9 km, 20 stops');
  assert.equal(by.now.text, 'one of 10 scheduled to be on the road on this route; every 6 minutes at this hour');
  assert.equal(by.today.text, '357 trips, the most of 16 trolleybus routes', 'a sharp rank is said');
  const middling = buildDetails({type: 'vehicle', family: 'vehicle', title: 'x', subtitle: 'Bus', id: 'v', record: {id: 'v', properties: {kind: 'bus', inspectionRows: {}}}, route: {...route, trips: f(126, 'Derived', 'gtfs', '2026-12-04', {rank: {position: 11, of: 16}})}, live: {}, sources: SOURCES, cityName: 'Vilnius', city: CITY, rotation: newRotation(), seconds: 50700, serviceDate: '2026-12-04'});
  assert.equal(middling.lines.find(l => l.id === 'today').text, '126 trips');
  assert.match(m.note, /Follows the timetable for 4 Dec 2026, not a live position/);
  assert.ok(!m.lines.some(l => /model|Solaris|Travelling/.test(l.text)));
});

test('a street: length, addresses and rank, routes and stops, named after; unusual surface only; Wikipedia as a link', () => {
  const street = {name: f('Kalvarijų g.'), length_m: f(5585, 'Derived', 'osm', '2026-12-03', {rank: {position: 18, of: 2799}}), addresses: f(346, 'Derived', 'rc-addresses', '2026-12-01', {rank: {position: 2, of: 2869, set: 'streets with addresses'}}),
    routes: f({trolleybus: ['6', '10', '12'], bus: Array.from({length: 42}, (_, i) => String(i))}, 'Derived', 'gtfs'), stops: f(22, 'Derived', 'gtfs'), districts: f(['Šnipiškės', 'Verkiai']), named_after: f([{label: 'the Calvary'}], 'Observed', 'wikidata'),
    wikipedia: f({lt: 'https://lt.wikipedia.org/wiki/Kalvarij%C5%B3_gatv%C4%97'}, 'Observed', 'wikidata')};
  const m = buildDetails(sel('street', {surface: 'sett'}, {street, title: 'Kalvarijų g.'}));
  assert.equal(m.lines[0].text, '5.6 km, 18th longest of 2,799 named streets');
  assert.equal(m.lines[1].text, '346, 2nd of 2,869 streets with addresses');
  const plain = buildDetails(sel('street', {}, {street: {...street, addresses: f(60, 'Derived', 'rc-addresses', '2026-12-01', {rank: {position: 1500, of: 2869}})}}));
  assert.ok(!plain.lines.some(l => l.id === 'addresses'), 'a bare address count (no sharp rank) is not shown');
  assert.ok(plain.suppressed.some(x => x.id === 'addresses'));
  assert.match(m.lines.find(l => l.id === 'rides').text, /^3 trolleybus and 42 bus routes run along it; 22 stops$/);
  assert.ok(m.lines.length <= 4);
  assert.deepEqual(m.links.map(l => l.label), ['Wikipedija']);
  assert.ok(!ids(buildDetails(sel('street', {surface: 'asphalt'}, {street: {length_m: street.length_m}}))).includes('surface'));
  assert.equal(streetFactsFor({streets: {k: {name: f('A')}}}, null, 'A').name.value, 'A');
});

test('a monument: form, artist, subject, year, inscription cut at 80 characters', () => {
  const m = buildDetails(sel('monument', {public_art: 'statue'}, {thing: {artist: f('Gediminas Jokūbonis'), start_date: f('1974'), inscription: f('x'.repeat(120))}}));
  assert.deepEqual(ids(m), ['form', 'artist', 'unveiled', 'inscription']);
  assert.ok(m.lines[3].text.length <= 80);
});

test('the story slot and its mark: a curated story shows in the view and flags the name', () => {
  const m = buildDetails(sel('building', {}, {thing: {story: f({text: 'A short story.', title: 'Before'}, 'Observed', 'osm', '2026-12-05', {reviewed: '2026-12-05'})}}));
  assert.equal(m.stories.length, 1);
  assert.ok(m.stories[0].mark > 0);
  assert.equal(buildDetails(sel('building', {details: {stories: [{text: 'From the scene feature.'}]}}, {thing: {}})).stories.length, 1);
});

test('the city line belongs to the kind: transit lines for vehicles and stops, street lines for streets, building and district lines for buildings', () => {
  const routes = {a: {ref: f('2'), mode: f('trolleybus'), trips: f(357, 'Derived', 'gtfs', '2026-12-04', {rank: {position: 1, of: 16}})}, b: {ref: f('1G'), mode: f('bus'), trips: f(358, 'Derived', 'gtfs', '2026-12-04', {rank: {position: 1, of: 99}})}};
  const ctx = {seconds: 14 * 3600 + 300, mode: 'trolleybus', routes};
  const vehicle = poolFor('vehicle', CITY, ctx), stop = poolFor('stop', CITY, {...ctx, mode: null});
  for (const pool of [vehicle, stop]) {
    assert.ok(pool.length >= 4);
    assert.ok(!pool.some(e => /addresses|streets have|district/.test(e.text)), `an address count reached a transit view: ${pool.map(e => e.text)}`);
  }
  assert.ok(vehicle.some(e => e.id === 'on_road_trolleybus' && /^89 trolleybuses are scheduled to be on the road now$/.test(e.text)));
  assert.ok(vehicle.some(e => e.id === 'peak_trolleybus' && /timetable's peak for trolleybuses is 151 on the road, at 16:30/.test(e.text)));
  assert.ok(vehicle.some(e => e.id === 'busiest_route_trolleybus' && /busiest trolleybus route is the 2: 357 trips a day/.test(e.text)));
  assert.ok(stop.some(e => e.id === 'busiest_platform'));
  assert.ok(poolFor('street', CITY).every(e => /address/.test(e.text)), 'a street gets street lines');
  const building = poolFor('building', CITY, {district: 'Lazdynai'});
  assert.ok(building.some(e => e.id === 'district_buildings') === false, 'no registered-buildings entry where the district has none');
  assert.ok(building.some(e => e.id === 'tallest') && building.some(e => e.id === 'district_extremes'));
  assert.ok(building.length >= 4);
  assert.ok(building.every(e => e.text && e.fact), 'every entry carries a fact to cite');
  const empty = {city: {addresses: f(10, 'Derived', 'rc-addresses'), streets_with_addresses: f(2, 'Derived', 'rc-addresses')}, districts: {}};
  assert.equal(poolFor('vehicle', empty)[0].id, 'addresses', 'a kind whose pool the bundle leaves empty falls back to the general one');
  const related = chooseCity(vehicle, newRotation(), {seed: 'a', related: ['route_length']});
  assert.ok(related.measures.includes('route_length'));
  const rotation = newRotation(), seen = [];
  for (let i = 0; i < 8; i++) seen.push(chooseCity(poolFor('building', CITY, {district: 'Lazdynai'}), rotation, {seed: `house-${i}`}).id);
  for (let i = 3; i < seen.length; i++) assert.ok(!seen.slice(i - 3, i).includes(seen[i]), `view ${i} repeats one of the last three: ${seen}`);
  assert.equal(chooseCity(poolFor('building', CITY, {district: 'Lazdynai'}), rotation, {seed: 'house-7'}).id, seen[7], 'the same selection keeps its line');
  const live = newRotation(), kinds = [];
  for (let i = 0; i < 9; i++) kinds.push(chooseCity(poolFor('stop', CITY, {seconds: 50000}), live, {seed: `s${i}`}).live ? 1 : 0);
  for (let i = 2; i < kinds.length; i++) assert.ok(kinds[i] + kinds[i - 1] + kinds[i - 2] <= 1, `a right-now entry twice in three views: ${kinds}`);
});

test('ranks are said only when sharp: the top or bottom tenth of a set', () => {
  assert.equal(rankText({position: 1, of: 100}, 'x'), 'the most of 100 x');
  assert.equal(rankText({position: 10, of: 100}, 'x'), '10th of 100 x');
  assert.equal(rankText({position: 11, of: 100}, 'x'), '');
  assert.equal(rankText({position: 50, of: 100}, 'x'), '');
  assert.equal(rankText({position: 95, of: 100}, 'x'), '95th of 100 x');
  assert.equal(rankText(null, 'x'), '');
});

test('the facts adapter loads a tile once, shares concurrent asks, keeps the last few, and reports sizes', async () => {
  const calls = [];
  const files = {'m.json': {version: 2, service_date: '2026-12-04', scene: {origin: [25.255, 54.7], tile_size_m: 500}, tiles: {'1,1': {file: 't1.json', bytes: 10, gzip_bytes: 5}, '2,2': {file: 't2.json'}, '3,3': {file: 't3.json'}}, city: {file: 'c.json'}},
    't1.json': {things: {a: {x: 1}}, streets: {k: {locality: {value: 'Vilnius'}, name: {value: 'S'}}}}, 't2.json': {things: {}}, 't3.json': {things: {}}, 'c.json': {city: {}}};
  const facts = createFacts({keep: 2, fetchJson: async url => { const name = url.split('/').pop(); calls.push(name); return {json: files[name], bytes: 100}; }});
  facts.open('http://x/y/m.json');
  const [a, b] = await Promise.all([facts.tile(1, 1), facts.tile(1, 1)]);
  assert.equal(a, b);
  assert.equal(calls.filter(c => c === 't1.json').length, 1, 'concurrent asks share one request');
  await facts.tile(1, 1);
  assert.equal(calls.filter(c => c === 't1.json').length, 1, 'a loaded tile is not fetched again');
  assert.equal(facts.thing([1, 1], 'a').x, 1);
  assert.equal(facts.cityName(), 'Vilnius');
  assert.equal(await facts.tile(9, 9), null, 'a tile the bundle does not have is null');
  await facts.tile(2, 2); await facts.tile(3, 3);
  assert.equal(facts.loaded(1, 1), null, 'the oldest tile was dropped');
  await facts.city(); await facts.city();
  assert.equal(calls.filter(c => c === 'c.json').length, 1);
  assert.equal(facts.stats().tileLoads, 3);
  assert.deepEqual(facts.cellOf(25.255, 54.7), [0, 0]);
  assert.equal(facts.tileSize('1,1').gzip, 5);
  const none = createFacts({fetchJson: async () => { throw new Error('no'); }});
  assert.equal(none.open(null), false);
  assert.equal(await none.tile(1, 1), null);
});

test('series, floors and ordinal helpers', () => {
  assert.equal(seriesAt({step_min: 5, counts: [1, 2, 3, 4]}, 12 * 60), 3);
  assert.equal(floorsText(f({floors: 18})), '18 floors');
  assert.equal(floorsText(f({floors: 1, like: 5, of: 20, purpose: 'Residential', district: 'X'})), '1 floor, like 5 of the 20 residential buildings in X');
});

test('the timetable of a stop: routes, the next departures after now, and the platform that is that stop', () => {
  const data = {
    stops: {a: ['Rotušė', 25.2878, 54.6783], b: ['Rotušė', 25.2880, 54.6784], c: ['Far', 25.30, 54.70]},
    patterns: [{shape: 'p0', stops: ['a', 'c']}, {shape: 'p1', stops: ['c', 'b']}],
    shapes: {p0: [[25.28, 54.67, 0], [25.30, 54.70, 100]], p1: []},
    trips: [['t1', '3', 'bus', 'Far', 0, [36000, 36060, 36300, 36360]], ['t2', '3', 'bus', 'Far', 0, [37000, 37060, 37300, 37360]], ['t3', '11', 'bus', 'Rotušė', 1, [36100, 36160, 36400, 36460]]],
  };
  const lookup = createTransitLookup(data);
  const at = lookup.atStop('Rotušė', 25.2879, 54.6783, 36500);
  assert.deepEqual(at.routes.map(r => r.route), ['3', '11']);
  assert.deepEqual(at.next.map(d => `${d.route} ${d.time}`), ['3 10:17']);
  assert.equal(clockText(36720), '10:12');
  const platform = {id: 'osm-1', properties: {name: 'Rotušė'}, geometry: {type: 'Point', coordinates: [25.2879, 54.67835]}};
  assert.equal(matchPlatform(lookup.stop('a'), [platform]).id, 'osm-1');
  assert.equal(matchPlatform(lookup.stop('c'), [platform]), null);
  assert.deepEqual(lookup.atStop('Town Hall', 25.28785, 54.67832, 36500).ids.sort(), ['a', 'b']);
});

// Pass 5 (Viktoryia's report on the block of flats, Architektų g. 2): no line is dropped for the sources cap, numerals are consecutive.
const BLOCK = {
  address: f('Architektų g. 2', 'Observed', 'rc-addresses', '2026-12-01'),
  floors: f({floors: 9, like: 125, of: 321, purpose: 'Multi-apartment', district: 'Lazdynai'}, 'Derived', ['rc-addresses', 'districts'], '2026-12-01'),
  street: f({name: 'Architektų g.', distance_m: 12}, 'Derived', 'osm', '2026-12-03'),
  nearest_stop: f({name: 'Architektų st.', distance_m: 140, routes: {bus: ['11', '45']}}, 'Derived', 'gtfs', '2026-12-04', {method: 'straight line from the footprint centroid'}),
  district: f({name: 'Lazdynai'}, 'Derived', 'districts', '2026-12-01'),
};
const blockSel = () => sel('building', {building_type: 'apartments'}, {thing: BLOCK, street: {length_m: f(3600, 'Derived', 'osm', '2026-12-03'), routes: f({bus: ['11']}, 'Derived', 'gtfs', '2026-12-04'), stops: f(15, 'Derived', 'gtfs', '2026-12-04')}, id: 'building-osm-way-104032563'});

test('pass 5: a view with more than four sources keeps every line, its nearest stop included', () => {
  const m = buildDetails(blockSel());
  const all = [...m.lines, ...m.place].map(l => l.id);
  assert.ok(all.includes('stop'), `the nearest stop stays: ${all}`);
  assert.ok(all.includes('street') && all.includes('floors'));
  for (const l of [...m.lines, ...m.place, m.city]) if (l.source) assert.ok(l.mark >= 1, `${l.id} keeps its footnote`);
  // Every footnote numeral a line carries has its source line.
  const ns = new Set(m.sources.map(s => s.n));
  for (const l of [...m.lines, ...m.place, m.city]) if (l.mark) assert.ok(ns.has(l.mark));
});

test('pass 5: footnote numerals are consecutive, in order of first appearance (header, lines, city line)', () => {
  for (const m of [buildDetails(blockSel()), buildDetails(sel('building', {}, {thing: {state: f('abandoned', 'Observed', 'osm', '2023-04-20'), street: f({name: 'S'}, 'Observed', 'rc-addresses', '2026-12-01'), nearest_stop: f({name: 'N', distance_m: 50, routes: {bus: ['1']}}, 'Derived', 'gtfs'), district: f({name: 'D'}, 'Derived', 'districts')}}))]) {
    const seen = [m.addressMark, ...[...m.lines, ...m.place].map(l => l.mark), m.city?.mark].filter(n => n > 0);
    const firsts = seen.filter((n, i) => seen.indexOf(n) === i);
    assert.deepEqual(firsts, firsts.map((_, i) => i + 1), `marks in order: ${seen}`);
    assert.deepEqual(m.sources.map(s => s.n), m.sources.map((_, i) => i + 1));
    assert.equal(m.sources.length, firsts.length, 'no source line without a mark, no mark without a source line');
  }
});

test('pass 5: past four source lines, one publisher and date share one footnote', () => {
  const cite = (text, key) => ({text, key});
  const r = numberSources([cite('Address Register, Centre of Registers, 1 Dec 2026', 'rc@2026-12-01'), cite('OpenStreetMap, 3 Dec 2026', 'osm@2026-12-03'),
    cite('derived from the JUDU timetable for 4 Dec 2026', 'gtfs@2026-12-04'), cite('counted from Address Register, Centre of Registers, 1 Dec 2026', 'rc@2026-12-01'),
    null, cite('counted from the JUDU timetable for 4 Dec 2026', 'gtfs@2026-12-04'), cite('counted on this map', 'map')]);
  assert.deepEqual(r.marks, [1, 2, 3, 1, 0, 3, 4]);
  assert.deepEqual(r.sources.map(s => s.text), ['Address Register, Centre of Registers, 1 Dec 2026 (recorded; counted)', 'OpenStreetMap, 3 Dec 2026', 'JUDU timetable for 4 Dec 2026 (derived; counted)', 'counted on this map']);
  // Four or fewer: nothing merges, identical texts still share.
  const few = numberSources([cite('a', 'k'), cite('b', 'k'), cite('a', 'k')]);
  assert.deepEqual(few.marks, [1, 2, 1]);
  assert.equal(few.sources.length, 2);
  assert.equal(mergedSourceText(['x, 1 Dec', 'y, 2 Dec']), 'x, 1 Dec; y, 2 Dec');
});

test('pass 5: a footnote mark after a digit gets a thin space, so "pr. 7" never reads as an exponent', () => {
  assert.equal(markGap('The tallest building on this map has 33 floors, on Konstitucijos pr. 7'), THIN_SPACE);
  assert.equal(markGap('Architektų g. 2'), THIN_SPACE);
  assert.equal(markGap('Lazdynai'), '');
  assert.equal(markGap('9 floors~'), '');
});

test('pass 5: vehicle and stop city lines say "scheduled to be on the road now", never that vehicles are on the road', () => {
  const routes = {'2': {mode: f('trolleybus', 'Observed', 'gtfs'), trips: f(357, 'Derived', 'gtfs', '2026-12-04', {rank: {position: 1, of: 16}})}};
  const ctx = {seconds: 14 * 3600 + 300, routes};
  for (const pool of [poolFor('vehicle', CITY, {...ctx, mode: 'trolleybus'}), poolFor('vehicle', CITY, {...ctx, mode: 'bus'}), poolFor('stop', CITY, ctx)]) {
    const live = pool.filter(e => e.live);
    assert.ok(live.length >= 1);
    for (const e of live) assert.match(e.text, /scheduled to be on the road now$/);
    for (const e of pool) assert.doesNotMatch(e.text, /(?:is|are) on the road now/);
  }
});

test('pass 5b: a house number never wraps away from its street, nor a footnote mark from its number', () => {
  const NB = '\u00A0';
  assert.equal(keepAddress('The tallest building on this map has 33 floors, on Konstitucijos pr. 7'), `The tallest building on this map has 33 floors, on Konstitucijos pr.${NB}7`);
  assert.equal(keepAddress('Architektų g. 2'), `Architektų g.${NB}2`);
  assert.equal(keepAddress('beside Pylimo g. 18A'), `beside Pylimo g.${NB}18A`);
  assert.equal(keepAddress('Riešutų st., about 150 m: buses 7, 20'), 'Riešutų st., about 150 m: buses 7, 20', 'only an abbreviation directly before a number');
  assert.equal(keepAddress('4 Dec 2026'), '4 Dec 2026');
  assert.equal(keepAddress('Konstitucijos pr. 7').length, 'Konstitucijos pr. 7'.length, 'one character for one: search highlights keep their offsets');
  assert.equal(THIN_SPACE, '\u202F', 'the gap before a mark is a no-break narrow space');
  assert.equal(markGap('pr.\u00A07'), '\u202F');
});

test('a street surface reads in plain words; a value with no word is not shown', () => {
  const street = {length_m: f(400, 'Derived', 'osm', '2026-12-03')};
  const surface = v => buildDetails(sel('street', {surface: v}, {street})).lines.find(l => l.id === 'surface')?.text ?? null;
  assert.equal(surface('sett'), 'Stone setts');
  assert.equal(surface('cobblestone'), 'Cobblestones');
  assert.equal(surface('paving_stones'), 'Paving stones');
  assert.equal(surface('asphalt'), null, 'ordinary surfaces are not said');
  assert.equal(surface('some_new_value'), null, 'a raw value never reaches the view');
  assert.ok(!JSON.stringify(buildDetails(sel('street', {surface: 'sett'}, {street}))).includes('"Sett"'));
});

test('the short form at the thing: two or three of the most telling lines, chosen per kind', () => {
  const L = ids => ids.map(id => ({id}));
  assert.deepEqual(shortLines(L(['floors', 'built', 'by', 'street', 'stop', 'district']), 'building', 'building'), ['by', 'built', 'floors']);
  assert.deepEqual(shortLines(L(['next', 'routes', 'departures', 'service']), 'stop', 'stop'), ['next', 'routes', 'service']);
  assert.deepEqual(shortLines(L(['nextStop', 'route', 'now', 'today']), 'vehicle', 'vehicle'), ['nextStop', 'now', 'route']);
  assert.deepEqual(shortLines(L(['street', 'district']), 'building', 'building'), ['street', 'district'], 'fewer than two telling lines: the first lines fill in');
  assert.deepEqual(shortLines([], 'fountain', 'fountain'), []);
  const m = buildDetails(blockSel());
  assert.ok(m.short.length >= 2 && m.short.length <= 3 && m.short.every(id => [...m.lines, ...m.place].some(l => l.id === id)));
});

test('rotation: a small pool never repeats the line of the view just before', () => {
  const rotation = newRotation();
  const pool = [{id: 'a'}, {id: 'b'}, {id: 'c'}];
  let last = null;
  for (let i = 0; i < 30; i++) {
    const e = chooseCity(i % 7 === 3 ? pool.slice(0, 2) : pool, rotation, {seed: `s${i}`});
    assert.notEqual(e.id, last, `view ${i} repeats ${e.id}`);
    last = e.id;
  }
  const one = newRotation();
  assert.equal(chooseCity([{id: 'x'}], one, {seed: 'p'}).id, 'x');
  assert.equal(chooseCity([{id: 'x'}], one, {seed: 'q'}).id, 'x', 'a pool of one has nothing else to say');
});

test('a known platform keeps nearby departures and route shapes on the correct side', () => {
  const lookup = createTransitLookup({
    stops: {a:['Bridge',25.288,54.688], b:['Bridge',25.289,54.688], end:['Park',25.30,54.69]},
    patterns: [{shape:'west',stops:['a','end']},{shape:'east',stops:['b','end']}],
    trips: [['west-1','6G','bus','West',0,[43320,43320,43500,43500]],['east-1','33','bus','East',1,[43380,43380,43500,43500]]],
  });
  const at = id => lookup.atStop('Bridge',25.289,54.688,43200,4,id);
  assert.deepEqual(at('b').next.map(d => [d.route,d.time]), [['33','12:03']]);
  assert.deepEqual(at('b').routes.map(r => r.shapes), [['east']]);
  assert.deepEqual(at('a').next.map(d => d.route), ['6G']);
  assert.deepEqual(at('stale').ids.sort(), ['a','b']);
  assert.deepEqual(at(undefined).ids.sort(), ['a','b']);
  assert.deepEqual(lookup.atStop(null,25.289,54.688,43200,4,'b').ids, ['b']);
});
