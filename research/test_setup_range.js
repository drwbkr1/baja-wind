'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const P=require('./planner.js'),S=require('./setup_range.js');

test('home checks use the last attainable setup, the saved time and remaining whole hours',()=>{
  for(let mask=0;mask<256;mask++){
    const open=Array.from({length:8},(_,i)=>i+9).filter(h=>mask&(1<<(h-9)));
    for(const start of [9,12,13,17]){
      const setups=Array.from({length:18-start},(_,i)=>({
        hour:start+i,latest:4+open.filter(h=>h>=start+i).length
      }));
      for(const stay of [0,3,4,6,10])for(const saved of [undefined,start,17]){
        const options=setups.filter(t=>saved===undefined||t.hour===saved);
        const good=options.filter(t=>t.latest>=stay+3);
        const outcome=good.length===0?'short':good.length===options.length?'enough':'conditional';
        const setupBy=outcome==='conditional'?good.at(-1).hour:undefined;
        const low=options.at(-1).latest,high=options[0].latest;
        const r={state:'remaining',first:[9,start],current:{stay,low,high},required:3,
          outcome,setups,setupBy};
        assert.deepEqual(S.departureHours(r,saved),
          {state:outcome,need:3,least:low-stay,best:high-stay,cutoff:setupBy});
      }
    }
  }
});

test('no competing hour summary on warnings, trials or mismatched comparisons',()=>{
  const r={state:'remaining',first:[15,16],current:{stay:2,low:4,high:5},required:3,
    outcome:'conditional',setups:[{hour:16,latest:5},{hour:17,latest:4}],setupBy:16};
  assert.equal(S.departureHours({...r,morning:{misses:['road']}}).state,'daytime');
  for(const changes of [{review:true},{trial:{}},{state:'full'},{state:'same'},{state:'unavailable'},
    {first:[16,15]},{setups:[]},{setupBy:15},{outcome:'enough'},{current:{...r.current,high:6}}])
    assert.equal(S.departureHours({...r,...changes}),null);
  assert.equal(S.departureHours(r,15),null);
});

test('every arrival pattern respects gaps and date boundaries at each duration',()=>{
  const last={date:'second',slots:[9,10],hours:2};
  for(let mask=0;mask<256;mask++){
    const slots=Array.from({length:8},(_,i)=>i+9).filter(h=>mask&(1<<(h-9)));
    const first={date:'first',slots,hours:slots.length};
    const camp={daily:[first,last]};
    const p={dates:['first','second'],home:camp,alternatives:[camp],options:{}};
    const times=P.outdoorTime(p),v=S.outingDays(times);
    assert.deepEqual(v.stay,v.move[0]);
    assert.equal(v.move.length,9);
    for(const [i,trial] of v.move.entries()){
      const pattern=mask.toString(2).padStart(8,'0').split('').reverse().slice(i).join('');
      const days=[2,3,4].map(n=>Number(pattern.includes('1'.repeat(n)))+Number(n===2));
      const total=pattern.replaceAll('0','').length;
      assert.equal(trial.hours,total+2);
      assert.deepEqual(trial.days,days);
      assert.deepEqual(trial.split,[2,3,4].map((n,j)=>Number(total>=n)+Number(n===2)-days[j]));
      assert.deepEqual(S.outingDays(P.outdoorTime(p,i+9)).move,[trial]);
    }
  }
});

test('no waiting dates, elapsed hours, duplicate days or unvalidated lengths in the day counts',()=>{
  const daily=['wait','first','second'].map(date=>({date,hours:4,slots:[9,10,11,12]}));
  const p={dates:daily.map(r=>r.date),home:{daily},alternatives:[{daily}],options:{wait:true}};
  const left=daily.slice(1);
  const times=P.outdoorTime(p,undefined,{first:[10,13],daySlots:[left,left]});
  const v=S.outingDays(times);
  assert.equal(v.date,'first');
  assert.equal(v.length,2);
  assert.equal(v.move[0].hour,13);
  assert.deepEqual(v.stay.days,[2,2,1]);
  assert.deepEqual(v.move[0].days,[1,1,1]);
  assert.equal(S.outingDays(null),null);
  assert.equal(S.outingDays({...times,high:2}),null);
  assert.equal(S.outingDays({...times,rows:[times.rows[1],times.rows[1]]}),null);
  const stale=structuredClone(times);
  stale.rows[0].stay.longest.start=9;
  assert.equal(S.outingDays(stale),null);
  times.rows[0].move.slots.push(12);
  assert.equal(S.outingDays(times),null);
});

function plan(slots,later,home=0,wait=0){
  const dates=Array.from({length:2+wait},(_,i)=>'Day '+(i+1));
  const daily=(first,last)=>dates.map((date,i)=>({date,hours:i<wait?8:i===wait?first:last}));
  return {kind:'move',dates,options:{wait},home:{daily:daily(home,0)},
    alternatives:[{daily:daily(slots.length,later),hoursGained:slots.length+later-home,firstComfort:slots}]};
}

test('every first-day pattern keeps exactly the passing times in the headline',()=>{
  for(let mask=0;mask<256;mask++){
    const slots=Array.from({length:8},(_,i)=>i+9).filter(h=>mask&(1<<(h-9)));
    for(let later=0;later<=8;later++){
      const p=plan(slots,later,2);
      const a=p.alternatives[0];
      if(a.hoursGained<2)continue;
      const original=JSON.stringify(p);
      const trials=Array.from({length:9},(_,i)=>P.travel(a,2,i+9).net);
      const qualifying=trials.filter(n=>n>=2);
      const v=S.compare(p);
      assert.deepEqual([v.low-v.stay,v.high-v.stay],[qualifying.at(-1),qualifying[0]]);
      assert.deepEqual([v.all.low-v.stay,v.all.high-v.stay],[trials[8],trials[0]]);
      assert.equal(v.cutoff,qualifying.length===9?null:8+qualifying.length);
      if(v.cutoff)assert.equal(v.later,trials[qualifying.length]);
      assert.equal(JSON.stringify(p),original);
    }
  }
});

test('the first travel date can be several days into a saved trip',()=>{
  const p=plan([11,14,16],1,1,3);
  p.version=1;
  const v=S.compare(p);
  assert.deepEqual([v.cutoff,v.low,v.high,v.stay,v.later],[14,3,4,1,1]);
  assert.equal(v.all.rows[0].date,'Day 4');
  assert.equal(v.all.low,1);
});

test('earliest deadline, final slot and late losses',()=>{
  const early=S.compare(plan([9,10,11,13,15,16],0,4));
  assert.deepEqual([early.cutoff,early.low,early.high,early.all.low],[9,6,6,0]);
  const late=S.compare(plan([16],1));
  assert.deepEqual([late.cutoff,late.low,late.high,late.all.low],[16,2,2,1]);
});

test('known times, rejected drives and damaged totals never produce an on-time range',()=>{
  const p=plan([10,12,14,16],1,1);
  p.options.arrival={hour:14};
  const v=S.compare(p);
  assert.deepEqual([v.low,v.high,v.cutoff],[3,3,null]);
  p.kind='stay';
  p.options.arrival.hour=15;
  assert.equal(S.compare(p).low,2);
  delete p.options.arrival;
  p.options.road={km:650};
  assert.equal(S.compare(p).cutoff,null);
  assert.equal(S.compare(p).low,1);
  p.options.road.blocked=true;
  assert.equal(S.compare(p),null);
  delete p.options.road;
  p.kind='move';
  p.alternatives[0].daily[1].hours++;
  assert.equal(S.compare(p),null);
  p.alternatives=[];
  assert.equal(S.compare(p),null);
});

test('same number of outing days can hide different dates and disjoint start times',()=>{
  const free=[9,10,11,12,13],late=[13,14,15],none=[];
  const away=[free,free,free,late,none,[9,10,12,13]];
  const recent=[[9,10,11],free.slice(1),late,none,late,[9,10,12,13]];
  const saved=travelPlan(away,away),updated=travelPlan(away,recent);
  const a=P.outdoorTime(saved),b=P.outdoorTime(updated);
  const before=JSON.stringify([a,b]);
  const days=S.outingUpdate(a,b,3);
  assert.deepEqual(days.map(r=>r.state),['kept','later','shift','lost','added','none']);
  assert.deepEqual(days[1].shared,[10,11]);
  assert.deepEqual(days[2].shared,[]);
  assert.deepEqual(S.outingUpdate(a,b,2).at(-1).shared,[9,12]);
  assert.deepEqual(S.outingUpdate(a,b,4)[1].shared,[10]);
  assert.equal(JSON.stringify([a,b]),before);
});

test('elapsed hours and setup trim both forecasts before comparing starts',()=>{
  const all=[9,10,11,12,13,14,15,16],daily=[all,all];
  const p=travelPlan(daily,daily),days=p.home.daily;
  const left=hour=>P.outdoorTime(p,hour,{first:[10,11],daySlots:[days,days]});
  for(const hour of [undefined,9,12,15,17]){
    const [a,b]=S.outingUpdate(P.outdoorTime(p,hour),left(hour),3);
    assert.deepEqual(a.shared,[11,12,13,14].filter(h=>h>=(hour??9)));
    assert.deepEqual(a.latest,a.saved);
    assert.deepEqual(b.shared,[9,10,11,12,13,14]);
  }
  for(const n of [1,2.5,5,'3'])assert.equal(S.outingUpdate(left(),left(),n),null);
  assert.equal(S.outingUpdate(left(13),left(12),3),null);
  assert.equal(S.outingUpdate(null,left(),3),null);
  const bad=left();
  bad.rows[1].date='Other';
  assert.equal(S.outingUpdate(left(),bad,3),null);
  bad.rows[0].move.slots.push(12);
  assert.equal(S.outingUpdate(bad,bad,3),null);
});

function travelPlan(home,away,wait=0){
  const dates=home.map((_,i)=>'Day '+(i+1));
  const site=(id,records)=>({id,firstComfort:records[wait].slice(),daily:records.map((slots,i)=>({
    date:dates[i],hours:slots.length,slots})),hours:records.slice(wait).flat().length});
  const a=site('a',home),b=site('b',away);
  b.hoursGained=b.hours-a.hours;
  return {kind:'stay',options:{origin:'a',days:dates.length,wait},target:'a',dates,home:a,alternatives:[b]};
}

test('first-day balance uses the entire home day and the first eligible destination slot',()=>{
  const all=[9,10,11,12,13,14,15,16];
  for(let mask=0;mask<256;mask++){
    const away=all.filter((_,i)=>mask&(1<<i));
    const p=travelPlan([[10,12,16],[]],[away,all]);
    for(let hour=9;hour<=17;hour++){
      const first=away.filter(x=>x>=hour).length-3;
      assert.deepEqual(S.travelDay(p,hour),{date:'Day 1',days:2,hour,first,net:first+8,
        since:first>0?'Day 1':'Day 2'});
    }
  }
});

test('waiting days do not count and a tie resets an earlier lead',()=>{
  const p=travelPlan([[],[9,10],[],[11],[]],[[9,11,14],[9,12],[9,10],[],[14]],1);
  const before=JSON.stringify(p);
  assert.deepEqual(S.travelDay(p,12),{date:'Day 2',days:4,hour:12,first:-1,net:1,since:'Day 5'});
  assert.equal(S.travelDay(p,17).since,null);
  assert.equal(JSON.stringify(p),before);
});

test('only on-time hours appear in the summary and a specified setup replaces the range',()=>{
  const p=travelPlan([[9,10,11],[]],[[9,10,11,12,13,14,15,16],[]]);
  p.kind='move';p.target='b';
  assert.equal(P.setupCutoff(p),12);
  assert.deepEqual(S.arrivalRange(p,S.compare(p)),{date:'Day 1',low:2,high:5});
  p.options.arrival={hour:11,origin:'a',destination:'b',date:'Day 1'};
  assert.equal(S.travelDay(p,12),null);
  assert.deepEqual(S.arrivalRange(p,S.compare(p)),{date:'Day 1',low:3,high:3});
  const view=S.compare(p);
  assert.equal(S.arrivalRange(p,{...view,high:view.high+1}),null);
  p.options.arrival.date='Day 2';
  assert.equal(S.travelDay(p,11),null);
});

test('partial and conflicting data cannot produce a full day or borrow a newer preview',()=>{
  const plan=()=>travelPlan([[9,10],[]],[[11,13],[14,15]]);
  for(const change of [
    p=>p.home.daily[0].date='Other',p=>p.home.daily[0].slots=[10,9],
    p=>p.home.firstComfort.pop(),p=>p.alternatives[0].hoursGained++,
    p=>p.alternatives[0].daily[1].slots=[17],p=>delete p.home.daily[1].slots,
    p=>p.options.road={blocked:true},p=>p.version=1,p=>p.options.days=3
  ]){
    const p=plan();change(p);assert.equal(S.travelDay(p,12),null);
  }
  for(const h of [8,18,9.5,null])assert.equal(S.travelDay(plan(),h),null);
  assert.equal(S.checkDay(plan(),{state:'remaining'}),null);
  assert.equal(S.checkDay(plan(),{state:'full',review:true}),null);
});

test('a later forecast and a setup trial keep the original full range separate',()=>{
  const W=require('./wind.js');
  const sites=['a','b'].map((id,i)=>({id,name:id,state:i?'BCS':'BC',kind:'dispersed',
    review:'check_local',lat:26+i*.15,lon:-112,fee_status:'free_reported',coast:'Gulf'}));
  const model=(hr,speed)=>{
    const start=Date.parse('2026-12-31T12:00:00Z')+hr*3600000;
    const fc={init:new Date(start).toISOString().replace('.000',''),
      fetched:new Date(start+7*3600000).toISOString().replace('.000',''),hours:216,data:{}};
    for(const [i,s] of sites.entries())fc.data[s.id]={lat:s.lat,lon:s.lon,km:0,
      direction:Array(216).fill(170),speed:Array(216).fill((i?speed:17)*1.609344),gust:Array(216).fill(23)};
    return W.build(fc,sites,Date.parse(fc.fetched),{wind:6,gust:15,daytime:65});
  };
  const old=model(0,4),next=model(6,5);
  const p=P.issue(sites,old,{origin:'a',days:5,wait:2},old.fetched);
  assert.equal(p.kind,'move');
  const trial={origin:'a',destination:'b',date:p.dates[2],hour:12};
  const original=JSON.stringify(p);
  for(const current of [old,next]){
    const r=P.checkMove({plan:p,checked:p.init},sites,current,current.fetched,trial);
    assert.equal(r.state,'full',r.message);
    assert.deepEqual(S.checkDay(p,r),{saved:{low:0,high:8},current:{low:5,high:5}});
    assert.equal(S.checkDay(p,{...r,review:true}),null);
    assert.equal(S.checkDay(p,{...r,current:{...r.current,high:5}}),null);
    assert.equal(S.checkDay(p,{...r,daySlots:undefined}),null);
  }
  assert.equal(JSON.stringify(p),original);
});
