'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js'),S=require('./short_stay.js'),R=require('./setup_range.js');

function sample(values=[3,3,3,3,3,3,3],prefs=W.defaults){
  const sites=['a','b'].map((id,i)=>({id,name:id,kind:'dispersed',state:i?'BCS':'BC',
    review:'check_local',lat:26+i*.15,lon:-112,fee_status:'free_reported',coast:'Gulf'}));
  const fc={init:'2026-12-31T12:00:00Z',fetched:'2026-12-31T19:00:00Z',hours:216,data:{}};
  for(const [i,s] of sites.entries()){
    // The first full local midnight is lead 19 at the second camp.
    const speed=Array.from({length:216},(_,j)=>{
      const day=Math.floor((j-19)/24),hour=(j+5)%24;
      const v=typeof values==='function'?values(day,hour):values[day];
      return 1.609344*(i?(v??3):16);
    });
    fc.data[s.id]={lat:s.lat,lon:s.lon,km:0,direction:speed.map(()=>170),speed,gust:speed.map(()=>20)};
  }
  const model=W.build(fc,sites,Date.parse(fc.fetched),prefs);
  const plan=(opts={})=>P.evaluate(sites,model,{origin:'a',days:5,...opts});
  const route={origin:'a',destination:'b',date:plan().dates[0]};
  const compare=(p,layers)=>S.compare(sites,model,p,R.compare(p),layers);
  return {sites,model,plan,compare,route,fc};
}

test('each end date uses the same setup, delay, custom scores and two local clocks',()=>{
  const {plan,compare}=sample(undefined,{wind:6,gust:15,daytime:65});
  for(let days=3;days<=7;days++)for(let w=0;w<=days-3;w++){
    const wait=w<2?!!w:w;
    const base=plan({days,wait});
    for(let hour=9;hour<=17;hour++){
      const arrival={origin:'a',destination:'b',date:base.dates[w],hour};
      const p=plan({days,wait,arrival});
      const before=JSON.stringify(p);
      const view=compare(p);
      assert.equal(view.start,arrival.date);
      assert.equal(view.rows.length,days-w-1);
      for(const r of view.rows){
        assert.equal(r.date,p.dates[w+r.days-1]);
        assert.equal(r.low,r.high);
        assert.equal(r.low,r.days*8+9-hour);
        assert.equal(r.reason,null);
        assert.equal(r.map,'missing');
      }
      assert.equal(JSON.stringify(p),before);
    }
  }
});

test('two wins can carry three dates but fail at four, even with enough hours',()=>{
  const {compare,plan,route}=sample([4,4,16,16,4]);
  const v=compare(plan({arrival:{...route,hour:12}}));
  assert.deepEqual(v.rows.map(r=>r.high),[13,13,13,21]);
  assert.deepEqual(v.rows.map(r=>r.reason),[null,null,'consistency',null]);
  const {wins,needed}=v.rows[2].pattern;
  assert.deepEqual([wins,needed],[2,3]);
});

test('setup at the last usable hour passes and the following hour can fail on just one length',()=>{
  // Day one has four good slots. Day two improves by 25 points but adds none.
  const {compare,plan,route}=sample((d,h)=>d===1?11:d===0&&h>=13?11:4);
  const v=compare(plan());
  assert.deepEqual([v.first,v.last],[9,17]);
  assert.equal(v.rows[0].by,11);
  assert.deepEqual([v.rows[0].low,v.rows[0].high],[0,4]);
  for(const hour of [11,12]){
    const r=compare(plan({arrival:{...route,hour}}));
    assert.equal(r.rows[0].reason,hour===11?null:'travel');
    assert.equal(r.rows.at(-1).reason,null);
  }
});

test('the full stay cutoff also bounds the shorter ranges, without changing full-day scores',()=>{
  const {compare,plan}=sample((d,h)=>d>=1||h>=15?11:4);
  const p=plan(),v=compare(p);
  assert.equal(v.last,10);
  assert.deepEqual(v.rows.map(r=>[r.low,r.high]),Array(4).fill([5,6]));
});

test('entered road replaces the four map estimates and keeps the backtracking cost',()=>{
  const {compare,plan,route}=sample([10,7,4,4,4]);
  const opts={direction:'south'};
  const p=plan(opts),a=compare(p);
  assert(p.alternatives[0].backtrack);
  const km=a.rows[0].limit;
  assert(km&&km<a.rows.at(-1).limit);
  const estimates=n=>({otherRoads:{'a|b':Array(4).fill(n)},roadGaps:{'a|b':Array(4).fill([1000*n,1000*n])}});
  assert.equal(compare(p,estimates(km)).rows[0].map,'within');
  const far=compare(p,estimates(km+1));
  assert.equal(far.rows[0].map,'over');
  assert.equal(far.rows.at(-1).map,'within');
  const known=compare(plan({...opts,road:{...route,km:km+1,blocked:false}}),estimates(km));
  assert.equal(known.rows[0].reason,'road');
  assert(known.rows.every(r=>r.map===null));
  assert.equal(known.rows.at(-1).reason,null);
});

test('unusable weather, mismatched source, old decisions and invalid trips never show new advice',()=>{
  const {sites,model,plan,compare,route}=sample();
  const p=plan(),b=R.compare(p);
  const check=m=>S.compare(sites,m,p,b);
  for(const override of [{stale:true},{status:'invalid'},{warning:true},{init:model.init-3600000},
     {bySite:{}},{prefs:{wind:7,gust:15,daytime:70}}])assert.equal(check({...model,...override}),null);
  for(const edit of [g=>g.cell='wrong',g=>g.days[1].hours[3].score=0,
    g=>g.days[2].comfort.general++,g=>g.days[3].hours.pop(),g=>g.days[4].hours[1].lead++]){
    const m=structuredClone(model);
    edit(m.bySite.b);
    assert.equal(check(m),null);
  }
  for(const q of [plan({days:2}),plan({wait:3}),{...p,version:1},
    plan({road:{...route,km:null,blocked:true}}),plan({road:{...route,km:2000,blocked:false}})]){
    assert.equal(compare(q),null);
  }
  assert.equal(S.compare(sites,model,p,{...b,high:b.high-1}),null);
  p.alternatives[0].daily[0].slots.shift();
  assert.equal(check(model),null);
});
