'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js'),Shared=require('./shared_hours.js');

function fixture(options={},prefs=W.defaults){
  const sites=['a','b'].map((id,i)=>({id,name:id,kind:'dispersed',review:'check_local',
    fee_status:'free_reported',state:i?'BC':'BCS',lat:28+i*.1,lon:-114,coast:'Pacific'}));
  const init=Date.parse('2026-12-31T12:00:00Z'),H=3600000;
  function model(old){
    const start=init-(old?12:0)*H,now=start+10*H;
    const data={};
    for(const s of sites){
      const speed=Array.from({length:216},(_,i)=>{
        const {hour}=W.local(start+i*H,s.state);
        // The home camp has one good hour. At the destination the two
        // forecasts place a borderline hour on different sides of 80.
        const mph=s.id==='a'?(hour===10?4:18):hour===(old?14:15)?9.01:hour===11?9:4;
        return mph*1.609344;
      });
      data[s.id]={lat:s.lat,lon:s.lon,km:0,speed,gust:Array(216).fill(14*1.609344),direction:Array(216).fill(0)};
    }
    return W.build({init:new Date(start).toISOString(),fetched:new Date(now).toISOString(),hours:216,data},
      sites,now,prefs);
  }
  const current=model(false),earlier=model(true);
  const arg={origin:'a',days:2,...options};
  let p=P.evaluate(sites,current,arg);
  assert.equal(p.kind,'move');
  if(options.by!==undefined){
    p=P.evaluate(sites,current,{...arg,arrival:{origin:'a',destination:'b',
      date:p.dates[P.departure(p)],hour:options.by}});
  }
  return [p,current,earlier];
}

test('overlap uses local dates, the unrounded cutoff and no assumed gain during setup',()=>{
  const args=fixture(),before=structuredClone(args);
  const {early,late}=Shared.compare(...args);
  assert.deepEqual(early.rows[0].same,[9,11,12,13,16]);
  assert.deepEqual(early.rows[0].current.added,[9,11,12,13,14,16]);
  assert.deepEqual(early.rows[0].previous.added,[9,11,12,13,15,16]);
  assert.deepEqual(Shared.group(early.rows[0].same),[{start:9,end:10},{start:11,end:14},{start:16,end:17}]);
  assert.deepEqual(late.rows[0].same,[]);
  assert.deepEqual(late.rows[0].current.lost,[10]);
  assert.deepEqual(late.rows[1],early.rows[1]);
  assert.deepEqual(args,before);
});

test('waiting keeps only dates away and each run uses the current preferences',()=>{
  for(const wait of [false,true,3]){
    const args=fixture({days:7,wait,by:12},{...W.defaults,wind:6});
    const {early,late}=Shared.compare(...args);
    assert.deepEqual(early,late);
    assert.deepEqual(early.rows.map(r=>r.date),args[0].dates.slice(Number(wait)));
    assert.deepEqual(early.rows[0].same,[12,13,14,15,16]);
    assert.deepEqual(early.rows[0].previous.lost,[10]);
  }
});

test('a conflict, stale issue, missing date, different model point or saved plan hides the aid',()=>{
  for(const damage of [
    ([p])=>p.version=1,([p])=>p.home.daily[0].slots=[],([p])=>p.kind='stay',
    ([,m])=>m.warning=true,([,,b])=>b.stale=true,([,,b])=>b.init--,
    ([,,b])=>b.prefs.wind++,([,,b])=>b.bySite.a.cell='new',([,,b])=>b.bySite.a.days.splice(1,1),
    ([,,b])=>b.bySite.a.days[1].hours[9].score=100,
    ([,,b])=>b.bySite.b.days[1].hours[9].utc++
  ]){
    const args=fixture();
    damage(args);
    assert.equal(Shared.compare(...args),null);
  }
  assert.equal(Shared.compare(...fixture().slice(0,2)),null);
});
