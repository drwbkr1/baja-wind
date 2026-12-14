// Run with node --test research/test_wind.js. Synthetic data only.
const test = require('node:test');
const assert = require('node:assert/strict');
const Wind = require('./wind.js');
const HOUR = 3600000;
const sites = [
  {id:'north',name:'A',state:'BC'},
  {id:'south',name:'B',state:'BCS'},
  {id:'nearby',name:'C',state:'BCS'},
  {id:'opt-out',name:'D',state:'BC'}
];

function example(date='2026-12-14') {
  const init = date+'T12:00:00Z';
  const fetched = date+'T22:24:00Z';
  const values = Array.from({length:216},(_,i)=>i*1.609344);
  const cell = {lat:25,lon:-112,km:3.1,speed:values,gust:values.map(x=>2*x),direction:values.map(()=>315)};
  return {init,fetched,hours:216,data:{north:{...cell,lat:31},south:cell,nearby:cell}};
}
const atCapture = fc => Wind.build(fc,sites,Date.parse(fc.fetched));

test('remainder and seven local days use site time, with separate daytime statistics',()=>{
  const model = atCapture(example());
  assert.equal(model.warning,false);
  for(const [id,first] of [['north',14],['south',15]]) {
    const days = model.bySite[id].days;
    assert.equal(days.length,8);
    assert.equal(days[0].hours.length,24-first);
    assert.equal(days[0].hours[0].hour,first);
    assert.equal(days[0].hours[0].lead,10);
    assert.equal(Wind.num(days[0].peak),2*(10+23-first));
    assert.equal(days[7].date,'Dec 21, 2026');
    for(const [i,day] of days.slice(1).entries()){
      assert.equal(day.hours.length,24);
      const morning = 10+24-first+9+24*i;
      assert.ok(Math.abs(day.mean-(morning+3.5))<1e-9);
      assert.equal(Wind.num(day.peak),2*(morning+7));
      assert.equal(day.hours[9].lead,morning);
    }
  }
});

test('shared grids, missing sites and wind direction',()=>{
  const m = atCapture(example());
  assert.deepEqual(m.bySite.south.shares,['B','C']);
  assert.deepEqual(m.bySite.north.shares,['A']);
  assert.equal(m.bySite['opt-out'],undefined);
  assert.deepEqual([0,22,90,180,270,315,359,360,null].map(Wind.direction),
    ['N','NNE','E','S','W','NW','N','N','—']);
  assert.equal(Wind.build(null,sites).warning,true);
});

test('BC daylight saving transitions preserve elapsed hours and distinct offsets',()=>{
  for(const [date,n] of [['2026-03-07',23],['2026-10-31',25]]) {
    const {north,south} = atCapture(example(date)).bySite;
    const hours = north.days[1].hours;
    assert.equal(hours.length,n);
    assert.equal(south.days[1].hours.length,24);
    assert.equal(new Set(hours.map(h=>h.hour+h.offset)).size,n);
    assert.equal(new Set(hours.map(h=>h.utc)).size,n);
    assert.equal(north.days[7].hours.length,24);
  }
});

test('fresh window rolls at local midnight and old snapshots retain actual dates',()=>{
  const fc = example('2026-12-31');
  const init = Date.parse(fc.init);
  const m = Wind.build(fc,sites,init+19*HOUR);
  assert.equal(m.bySite.north.days[0].hours.length,1);
  assert.equal(m.bySite.south.days[0].date,'Jan 1, 2027');
  assert.equal(m.bySite.north.days[7].date,'Jan 7, 2027');
  assert.equal(m.bySite.south.days[7].date,'Jan 8, 2027');
  assert.match(atCapture({...fc,failed:true}).message,/Refresh failed/);
  for(const [age,status] of [[-1,/Check device time/],[24,/Old forecast/],[220,/Expired forecast/]]) {
    const old = Wind.build(fc,sites,init+age*HOUR);
    assert.ok(old.warning && old.stale);
    assert.match(old.message,status);
    assert.equal(old.bySite.south.days[0].date,'Dec 31, 2026');
  }
});
