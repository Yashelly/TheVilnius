import test from 'node:test';
import assert from 'node:assert/strict';
import {buildDetails} from '../src/hud/details-kinds.js';
import {newRotation} from '../src/hud/city-pool.js';
import {createTransitLookup} from '../src/hud/transit-lookup.js';

const day = '2026-12-04';
const city = {cards:{version:1, sources:{book:{name:'Museum',checked:day,url:'https://museum.example/'}},
  transit:{date:day, themes:{b:'parks',c:'art',d:'parks'}, districts:{a:'West',b:'Old Town',c:'Old Town',d:'East'}}}};
const f = value => ({value, status:'Observed', source:'osm', date:day});
const build = (type, options) => buildDetails({id:'selected', type, city, serviceDate:day, ...options});
const trip = ['a','b','c','d'].map((id,i)=>({id,name:'Stop '+id,at:86220+120*i,departure:86220+120*i}));
const departures = {routes:[{route:'7',mode:'bus',shapes:['p']}],
  next:[{route:'7',mode:'bus',index:0,platform:'a',destination:'East',shape:'p',seconds:86220,time:'23:57'}]};

test('a same-theme pair comes from one trip, including after midnight',()=>{
  const model=build('stop',{transit:departures,journey:trip,thing:{stop:f({stop:'a'}),routes:f({bus:['7']})}});
  assert.deepEqual(model.lines.slice(0,3).map(r=>r.text),['23:57 · Bus 7 to East','Stop b · 2 min ride','Stop d at 00:03']);
  assert.deepEqual(model.lines[0].action.shapes,['p']);
  assert.equal(model.short.length,3);
  assert.match(model.note,/4 Dec 2026/);
  assert.equal(model.city,null);
  assert.ok(model.lines.every(l=>l.mark));
});

test('wrong platform or service day cannot create an onward trip',()=>{
  for (const change of [{serviceDate:'2026-12-05'},{journey:trip.slice(1)}]) {
    const m=build('stop',{transit:departures,journey:trip,thing:{stop:f({stop:'a'})},...change});
    assert.ok(!m.short.includes('discover-due'));
  }
});

test('vehicle uses this trip and keeps its next-stop action. Partial coverage omits the total',()=>{
  const live={nextStopId:'b',nextTime:'23:59',nextStop:'Stop b'};
  const m=build('vehicle',{live,journey:trip,nextStopSelectable:true});
  assert.equal(m.lines[0].action.id,'b');
  assert.match(m.lines[1].text,/First of 2 stops in Old Town/);
  assert.match(m.lines[2].text,/3 districts in 6 minutes/);
  const partial=build('vehicle',{live,journey:[...trip,{id:'unknown',at:90000}]});
  assert.ok(!partial.short.includes('discover-trip'));
});

test('platform lookup distinguishes shared numbers, destinations and final arrivals',()=>{
  const lookup=createTransitLookup({stops:{a:['Here',0,0],b:['There',0,1]},patterns:[{stops:['a','b'],shape:'p'}],
    trips:[['bus','7','bus','East',0,[3600,3600,3800,3800]],['wire','7','trolleybus','East',0,[3600,3600,3800,3800]],
      ['other','7','bus','West',0,[3600,3600,3800,3800]]]});
  assert.equal(lookup.atStop('Here',0,0,3500,4,'a').next.length,3);
  assert.equal(lookup.atStop('There',0,1,3500,4,'b').next.length,0);
});

test('a local story retains citations and an explicit destination',()=>{
  const card={story:[['Here','Former gallery.','book'],['Nearby','Across the river.','book',[25,54]]]};
  const m=build('building',{card,thing:{address:f('Station 1')}});
  assert.equal(m.lines[0].mark,m.lines[1].mark);
  assert.equal(m.links.length,1);
  assert.equal(m.lines[1].action.lon,25);
  assert.equal(m.city,null);
});

test('nearby reading is stable during async rebuilds and skipped for another host',()=>{
  const rotation=newRotation(),card={place:['Gallery',25,54,300,2,'scene',-20]};
  const select=id=>build('building',{id,card,rotation,thing:{district:f({name:'North'})}});
  const m=select('a');
  assert.deepEqual(select('a').short,m.short);
  assert.match(m.lines[1].text,/300 m east/);
  assert.match(m.lines[2].text,/20 m lower/);
  assert.ok(!select('b').short.includes('discover-place'));
  for(let i=0;i<30;i++)select(String(i));
  assert.equal(rotation.discoveries.size,10);
});

test('a house links to a scheduled destination without claiming a departure now',()=>{
  const m=build('building',{thing:{nearest_stop:f({name:'Green',distance_m:260})},
    cardStop:['Gallery',25,54],card:{ride:['3','bus','c']}});
  assert.deepEqual(m.short,['discover-from','discover-ride']);
  assert.match(m.lines[1].text,/Bus 3 to Gallery/);
  assert.equal(m.lines[1].action.do,'visit');
});

test('a broad registry category does not become an anecdote about the building',()=>{
  const m=build('building',{thing:{floors:f({floors:1,like:128,of:141,district:'Centre',purpose:'Garages'})}});
  assert.equal(m.lines.some(l=>l.id==='floors'),false);
});

test('a level comparison uses a mapped reference once per recent group and keeps the visit target',()=>{
  const rotation=newRotation(),card={level:'hill',place:['Library',25,54,300,2,'scene']};
  const config={cards:{...city.cards,levels:{hill:['Castle',25.3,54.7]}}};
  const select=(id,place)=>build('building',{id,card:{...card,place},city:config,rotation,thing:{district:f({name:'North'})}});
  const m=select('a',card.place);
  assert.equal(m.lines[2].action.lon,25.3);
  assert.ok(!select('b',['River',25,54,200,0,'scene']).short.includes('discover-level'));
});

test('version two reads story citations from the selected tile without a city catalogue',()=>{
  const card={sources:city.cards.sources,story:[['Here','Former gallery.','book',[25,54]]]};
  const m=build('building',{city:{cards:{version:2}},card,thing:{address:f('Station 1')}});
  assert.equal(m.lines[0].text,'Former gallery.');
  assert.equal(m.lines[0].action.lon,25);
  assert.equal(m.links.length,1);
  assert.match(JSON.stringify(m.links),/museum\.example/);
});

test('local clues show a visit and a gloss together, with no second visit on another house',()=>{
  const rotation=newRotation();
  const card={place:['Bevardis',25,54,1510,2,'osm'],clue:'Its name means nameless.'};
  const select=id=>build('building',{id,card,city:{cards:{version:2}},rotation,thing:{district:f({name:'North'})}});
  const m=select('a');
  assert.deepEqual(m.short,['district','discover-place','discover-clue']);
  assert.equal(m.lines[1].action.lat,54);
  assert.equal(m.lines[2].text,card.clue);
  assert.deepEqual(select('a').short,m.short);
  assert.ok(select('b').short.every(k=>!['discover-place','discover-clue'].includes(k)));
});

test('a paired clue keeps both camera destinations distinct and suppresses them together',()=>{
  const rotation=newRotation();
  const card={place:['Bee Street',25,54,300,1,'osm'],clue:'Find the hives.',compare:[25.01,54.01]};
  const select=id=>build('building',{id,card,city:{cards:{version:2}},rotation,thing:{district:f({name:'North'})}});
  const m=select('a');
  const jumps=m.lines.filter(r=>m.short.includes(r.id)&&r.action?.do==='visit');
  assert.deepEqual(jumps.map(r=>[r.action.lon,r.action.lat]),[[25,54],card.compare]);
  assert.equal(jumps[1].label,'Compare');
  assert.deepEqual(select('a').short,m.short);
  assert.ok(!select('b').short.includes('discover-clue'));
});

test('a local clue leaves the direct ride available in More without crowding the preview',()=>{
  const card={ride:['121','bus','c'],place:['Lake',25,54,300,1,'osm'],clue:'Look at the shoreline.'};
  const item={card,city:{cards:{version:2}},thing:{nearest_stop:f({name:'Green',distance_m:260}),district:f({name:'West'})}};
  const m=build('building',{...item,cardStop:['Park',25.01,54.01]});
  assert.deepEqual(m.short,['district','discover-place','discover-clue']);
  assert.ok(m.lines.find(r=>r.id==='discover-from').text.includes('Green'));
  const direct=m.lines.find(r=>r.id==='discover-ride');
  assert.equal(direct.text,'Bus 121 to Park');
  assert.equal(direct.action.lon,25.01);
  assert.ok(direct.mark);
  assert.ok(!build('building',item).lines.some(r=>r.id==='discover-ride'));
});

test('a change in ground level is credited separately from the mapped name',()=>{
  const card={place:['School',25,54,300,1,'osm'],compare:[25.01,54.01],groundChange:-45,
    clue:'The stream is about 45 m lower.'};
  const m=build('building',{card,city:{cards:{version:2}},thing:{district:f({name:'South'})}});
  const reading=m.lines.find(l=>l.id==='discover-clue');
  assert.equal(reading.source,'City terrain model');
  assert.equal(reading.status,'derived');
  assert.match(reading.method,/second point/);
  assert.notEqual(reading.source,m.lines.find(l=>l.id==='discover-place').source);
  assert.deepEqual([reading.action.lon,reading.action.lat],card.compare);
});

test('a clue at the boarding platform shows the timetable distance once and preserves other platforms',()=>{
  const card={feature:'osm-node-1-platform-0',place:['Green',25,54,210,1,'osm'],clue:'A stop name.',ride:['12','bus','b']};
  const select=(lon,feature=card.feature)=>build('building',{card:{...card,feature},cardStop:['Park',25.3,54.1],
    thing:{nearest_stop:f({name:'Green',distance_m:217})},fromAction:{do:'visit',lon,lat:54,distance:85}});
  const m=select(25.00005);
  const pin=m.lines.find(l=>l.id==='discover-place');
  assert.match(pin.text,/220 m/);
  assert.equal(pin.action.lon,25.00005);
  assert.ok(m.lines.some(l=>l.id==='discover-ride'));
  assert.ok(!m.lines.some(l=>l.id==='discover-from'));
  for(const other of [select(25.001),select(25.00005,'osm-way-2-road-0')]){
    assert.ok(other.lines.some(l=>l.id==='discover-from'));
    assert.equal(other.lines.find(l=>l.id==='discover-place').action.lon,25);
  }
});

test('the 100 m comparison credits mapped building centres and keeps the second jump',()=>{
  const card={place:['School',25,54,300,1,'osm'],compare:[25.01,54.01],buildingCounts:[11,49],
    clue:'Compare 11 buildings here with 49 by the gardens.'};
  const m=build('building',{card,city:{cards:{version:2}},thing:{district:f({name:'East'})}});
  const reading=m.lines.find(l=>l.id==='discover-clue');
  assert.equal(reading.source,'Mapped buildings in the city scene');
  assert.equal(reading.status,'derived');
  assert.match(reading.method,/100 m/);
  assert.match(reading.method,/Outbuildings/);
  assert.deepEqual([reading.action.lon,reading.action.lat],card.compare);
  assert.ok(m.short.includes(reading.id));
});
