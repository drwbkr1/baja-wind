'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js'),S=require('./stay_time.js');

function pair(away=(d,h)=>d===0||d===1?4:16,prefs=W.defaults,here=16){
  const sites=['a','b'].map((id,i)=>({id,name:id,kind:'dispersed',state:i?'BCS':'BC',
    review:'check_local',lat:26+i*.15,lon:-112,fee_status:'free_reported',coast:'Gulf'}));
  const fc={init:'2026-12-31T12:00:00Z',fetched:'2026-12-31T19:00:00Z',hours:216,data:{}};
  for(const [i,s] of sites.entries()){
    const speed=Array.from({length:216},(_,j)=>1.609344*(i?away(Math.floor((j-19)/24),(j+5)%24):here));
    fc.data[s.id]={lat:s.lat,lon:s.lon,km:0,direction:speed.map(()=>170),speed,gust:speed.map(()=>20)};
  }
  const model=W.build(fc,sites,Date.parse(fc.fetched),prefs);
  const plan=(opts={})=>P.evaluate(sites,model,{origin:'a',days:4,...opts});
  const compare=(p,layers)=>S.compare(sites,model,p,layers);
  return {model,sites,plan,compare};
}

test('a two-two split is still a stay even when all setup hours keep enough time',()=>{
  const {plan,compare}=pair();
  const p=plan(),before=JSON.stringify(p);
  assert.deepEqual(p.alternatives[0].misses,['consistency']);
  const r=compare(p);
  assert.deepEqual(r.gains,[16,15,14,13,12,11,10,9,8]);
  assert.equal(r.latest,17);
  assert.equal(r.required,4);
  assert.equal(JSON.stringify(p),before);
  assert.equal(compare(plan({days:3})),null);
  assert.equal(compare({...p,version:1}),null);
});

test('skip waiting dates and use the destination clock, including custom wind preferences',()=>{
  for(let w=0;w<=5;w++){
    const {plan,compare}=pair((d,h)=>d===w&&h>=10&&h<15?5:16,{wind:6,gust:15,daytime:65});
    const days=w+2,p=plan({wait:w<2?!!w:w,days}),r=compare(p);
    assert.equal(r.start,p.dates[w]);
    assert.deepEqual(r.gains,[5,5,4,3,2,1,0,0,0]);
    assert.equal(r.latest,13);
    assert.equal(r.required,2);
  }
});

test('do not turn losses into a gain or invent a setup cutoff',()=>{
  const {plan,compare}=pair(()=>16,W.defaults,4);
  const p=plan({days:7}),r=compare(p);
  assert.equal(p.home.hours,56);
  assert.deepEqual(r.gains,Array(9).fill(-56));
  assert.equal(r.latest,null);
  assert.equal(r.limit,null);
  assert.equal(r.map,'direct');
});

test('road comparisons preserve endpoint gaps, missing estimates and direction',()=>{
  const {plan,compare}=pair();
  const p=plan(),limit=compare(p).limit;
  const map=(a,b)=>({otherRoads:{'a|b':Array(4).fill(limit)},
    roadGaps:{'a|b':[a,b,a,b].map(x=>[limit*1000,limit*1000+x])}});
  assert.equal(compare(p).map,'missing');
  assert.equal(compare(p,map(0,1)).map,'mixed');
  assert.equal(compare(p,map(0,0)).map,'within');
  assert.equal(compare(p,map(1,1)).map,'over');
  assert.equal(compare(plan({direction:'south'})).limit,limit-100);
  const bad=map(0,1);
  bad.roadGaps['a|b'][0]=null;
  assert.equal(compare(p,bad).map,'missing');
  assert.equal(p.kind,'stay');
});

test('reject stale data, inconsistent plans, missing slots and changed pins',()=>{
  const {plan,model,sites,compare}=pair();
  const p=plan();
  for(const field of ['arrival','road','drive']){
    assert.equal(compare({...p,options:{...p.options,[field]:{}}}),null);
  }
  for(const x of [{stale:true},{warning:true},{status:'failed'},{bySite:{}},
     {init:model.init+3600000},{prefs:{wind:7,gust:15,daytime:65}}]){
    assert.equal(S.compare(sites,{...model,...x},p),null);
  }
  for(const edit of [a=>a.hoursGained++,a=>a.misses.push('hours'),a=>a.daily[1].daytime++,
    a=>a.daily[1].slots.shift(),a=>a.cell='bad',a=>a.wins++]){
    const q=structuredClone(p);
    edit(q.alternatives[0]);
    assert.equal(compare(q),null);
  }
  const m=structuredClone(model);
  m.bySite.a.days[2].hours[9].score=0;
  assert.equal(S.compare(sites,m,p),null);
  sites[1].lat+=.1;
  assert.equal(compare(p),null);
});
