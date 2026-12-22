const {test} = require('node:test');
const assert = require('node:assert/strict');
const cal = require('../docs/calendar-core.js');

test('temporary filters combine league and team choices without changing the selection', () => {
 const catalog=new Map([['football:a',{league:'Football'}],['basketball:a',{league:'Basketball'}],['basketball:b',{league:'Basketball'}]]);
 const selected=[...catalog.keys()];
 assert.deepEqual(cal.filterCalendarIds(selected,catalog,'Basketball',new Set(['basketball:a'])),['basketball:b']);
 assert.deepEqual(cal.filterCalendarIds(selected,catalog,'',new Set()),selected);
 assert.deepEqual(cal.filterCalendarIds(selected,catalog,'Football',new Set(['football:a'])),[]);
 assert.equal(selected.length,3);
});

test('filtering merged games keeps visible participants and never mutates loaded events', () => {
 const events=[{summary:'A vs B',calendars:['a','b']},{summary:'C vs D',calendars:['c']}];
 const filtered=cal.filterEvents(events,['b']);
 assert.deepEqual(filtered,[{summary:'A vs B',calendars:['b']}]);
 assert.deepEqual(events[0].calendars,['a','b']);
 assert.deepEqual(cal.filterEvents(events,[]),[]);
 assert.equal(cal.filterEvents(events,['a','b']).length,1);
});

test('next up skips started games and searches beyond the displayed month', () => {
 const past={start:new Date('2026-11-07T17:00Z')};
 const next={start:new Date('2026-12-01T18:00Z')};
 const later={start:new Date('2026-12-02T18:00Z')};
 assert.equal(cal.nextEvent([later,past,next],new Date('2026-11-07T18:00Z'),'America/Chicago'),next);
 assert.equal(cal.nextEvent([past],new Date('2026-11-07T18:00Z'),'America/Chicago'),null);
});

test('next up retains TBD events for the whole local day and multi-day events until their end', () => {
 const tbd={start:new Date('2026-11-07'),day:'2026-11-07',allDay:true};
 const now=new Date('2026-11-08T04:00Z');
 assert.equal(cal.nextEvent([tbd],now,'America/Chicago'),tbd);
 assert.equal(cal.nextEvent([tbd],now,'Asia/Tokyo'),null);
 const tournament={...tbd,endDay:'2026-11-10'};
 assert.equal(cal.nextEvent([tournament],new Date('2026-11-09T18:00Z'),'America/Chicago'),tournament);
 assert.equal(cal.nextEvent([],now,'America/Chicago'),null);
});

test('published feeds use the explicit branch ref and manifest version',()=>{
 assert.equal(cal.feedUrl('https://raw.githubusercontent.com/dsmitty166/open-sports-cal/main/','basketball/nba/2026-27/a.ics','2026-11-07T01:00:00Z'), 'https://raw.githubusercontent.com/dsmitty166/open-sports-cal/refs/heads/main/basketball/nba/2026-27/a.ics?v=2026-11-07T01%3A00%3A00Z');
 assert.equal(cal.feedUrl('http://localhost:8767/','a.ics','today'),'http://localhost:8767/a.ics?v=today');
});
test('broadcast metadata unfolds and unescapes for display',()=>{
 const [e]=cal.parseICS('BEGIN:VEVENT\nUID:tv\nDTSTART:20261107T180000Z\nSUMMARY:A @ B\nX-BROADCAST:ESPN / ABC\\,\n  local\nEND:VEVENT');
 assert.equal(e.broadcast,'ESPN / ABC, local');
});
test('UTC dates convert across local midnight; TBD dates stay on their announced day', () => {
  const events = cal.parseICS('BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:a\nDTSTART:20261108T003000Z\nSUMMARY:Iowa @ Northwestern\nLOCATION:Ryan\\, Field\nEND:VEVENT\nBEGIN:VEVENT\nUID:b\nDTSTART;VALUE=DATE:20261114\nSUMMARY:Purdue @ Iowa\nEND:VEVENT\nEND:VCALENDAR');
  assert.equal(cal.dateKey(events[0], 'America/Chicago'), '2026-11-07');
  assert.equal(cal.dateKey(events[1], 'America/Los_Angeles'), '2026-11-14');
  assert.equal(events[0].location, 'Ryan, Field');
});
test('folded summaries and escaped text are decoded', () => {
  const [e] = cal.parseICS('BEGIN:VEVENT\r\nUID:x\r\nDTSTART:20261108T003000Z\r\nSUMMARY:A long\r\n  team\\; name\r\nEND:VEVENT');
  assert.equal(e.summary, 'A long team; name');
});
test('IPL local times convert to UTC correctly', () => {
  const [e] = cal.parseICS('BEGIN:VEVENT\nUID:ipl\nDTSTART;TZID=Asia/Kolkata:20260328T193000\nSUMMARY:Match\nEND:VEVENT');
  assert.equal(e.start.toISOString(), '2026-03-28T14:00:00.000Z');
});
test('duplicate games merge their calendar labels, including cross-division duplicates', () => {
  const a={uid:'ncaa-fbs-123@open-sports-cal',start:new Date('2026-11-07T18:00Z'),summary:'A @ B',location:'Arena',allDay:false};
  const result=cal.mergeEvents([{id:'a',events:[a]},{id:'b',events:[{...a,uid:'ncaa-fcs-123@open-sports-cal'}]}]);
  assert.equal(result.length,1);assert.deepEqual(result[0].calendars,['a','b']);
});
test('separate men and women games with identical TBD fixtures remain distinct', () => {
 const a={uid:'ncaa-men-123',start:new Date('2026-11-07'),summary:'A @ B',location:'Arena',allDay:true};
 assert.equal(cal.mergeEvents([{id:'men',events:[a]},{id:'women',events:[{...a,uid:'ncaa-women-456'}]}]).length,2);
});
test('latest-season catalog keys persist without binding links to a season folder', () => {
 const leagues=[{path:'basketball/ncaa-men/2026-27',name:'Men',season:'2026-27',teams:[{name:'Iowa',file:'iowa-hawkeyes.ics'}]}, {path:'basketball/ncaa-men/2025-26',name:'Men',season:'2025-26',teams:[{name:'Iowa',file:'iowa-hawkeyes.ics'}]}];
 const catalog=cal.buildCatalog(leagues);assert.equal(catalog.length,1);assert.equal(catalog[0].id,'ncaa-men:iowa-hawkeyes');assert.match(catalog[0].path,/2026-27/);
});
test('all-day multi-day tournaments remain visible through their exclusive end', () => {
 const [e]=cal.parseICS('BEGIN:VEVENT\nUID:t\nDTSTART;VALUE=DATE:20260629\nDTEND;VALUE=DATE:20260713\nSUMMARY:Wimbledon\nEND:VEVENT');
 assert.equal(cal.occursOn(e,'2026-07-12','UTC'),true);assert.equal(cal.occursOn(e,'2026-07-13','UTC'),false);
});
test('teams absent from the latest season are not silently restored from archived seasons', () => {
 const catalog=cal.buildCatalog([{path:'basketball/nba/2026-27',name:'NBA',season:'2026-27',teams:[{name:'Current',file:'current.ics'}]}, {path:'basketball/nba/2025-26',name:'NBA',season:'2025-26',teams:[{name:'Former',file:'former.ics'}]}]);
 assert.equal(catalog.some(c=>c.name==='Former'),false);
});

test('renamed teams resolve from old saved IDs without duplicates or losing unknown teams', () => {
 assert.deepEqual(cal.resolveIds(['pwhl:pwhl-detroit','pwhl:detroit-clutch','nfl:x']),['pwhl:detroit-clutch','nfl:x']);
 assert.deepEqual(cal.resolveIds(['iowa-men'],{'iowa-men':'ncaa-men:iowa-hawkeyes'}),['ncaa-men:iowa-hawkeyes']);
 assert.deepEqual(cal.resolveIds([]),[]);
});

test('every renamed PWHL team is selectable in the published catalog under its new ID only', () => {
 global.window={};
 require('../docs/data.js');
 const ids=new Set(cal.buildCatalog(global.window.SPORTS_DATA.leagues).map(c=>c.id));
 delete global.window;
 for(const old of ['pwhl-detroit','pwhl-hamilton','pwhl-las-vegas','pwhl-san-jose']) {
  const [id]=cal.resolveIds([`pwhl:${old}`]);
  assert.notEqual(id,`pwhl:${old}`);
  assert.ok(ids.has(id),id);
  assert.ok(!ids.has(`pwhl:${old}`),old);
 }
});
