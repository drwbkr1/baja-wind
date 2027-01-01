'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const P=require('./planner.js'),S=require('./setup_range.js');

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
