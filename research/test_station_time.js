'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {read,summary,interval,alternative}=require('./station_time.js');
const checked='2026-12-31T20:00:00';
const now=Date.parse(checked+'Z');
const hour=3600000;
const station=Object.freeze({report_utc:'2026-12-31T01:00:00Z',receipt_utc:'2026-12-31T07:00:00Z'});
const other=Object.freeze({report_utc:checked+'Z',receipt_utc:checked+'Z'});

const sample=(km,age,flag='pass')=>({...other,km,name:'Example',agency:'SMN',siting:[flag],
  report_utc:new Date(now-age).toISOString().replace('.000Z','Z')});
const find=(stations,clock=now)=>alternative({nearest_recent:'a'},stations,checked,clock,(_,s)=>s.km);

test('extra reference requires added coverage at the six or 24 hour screen',()=>{
  const choices={a:sample(1,6*hour),b:sample(4,4*hour)};
  assert.equal(find(choices),null);
  assert.equal(find(choices,now+1).id,'b');
  assert.equal(find(choices,now+3*hour),null);
  assert.equal(find(choices,now+18*hour).id,'b');
  assert.equal(find(choices,now+20*hour),null);
  assert.equal(find(choices,now-1),null);
});
test('prefer six hours, then full distance, then ID. Recheck the fallback on aging',()=>{
  const choices={a:sample(1,hour,'inland'),b:sample(10,7*hour),z:sample(50,6*hour),
    c:sample(50,6*hour),d:sample(50.0001,hour),f:sample(2,hour,'mismatch')};
  assert.equal(find(choices).id,'c');
  assert.equal(find(choices,now+1).id,'b');
  assert.equal(find(choices,now+18*hour),null);
  choices.y=sample(49.999,hour);
  assert.equal(find(choices).id,'y');
});
test('unknown siting, broken reports and missing references cannot support a suggestion',()=>{
  const a=sample(1,hour,'offshore'),b=sample(2,hour);
  for(const patch of [{siting:[]},{siting:['unknown']},{siting:['pass','inland']},{report_utc:''}]){
    assert.equal(find({a:{...a,...patch},b}),null);
    assert.equal(find({a,b:{...b,...patch}}),null);
  }
  for(const patch of [{name:''},{agency:''},{km:NaN},{km:Infinity},{km:-1},{receipt_utc:''}])
    assert.equal(find({a,b:{...b,...patch}}),null);
  assert.equal(find({b}),null);
});

test('use both observation clocks, even when the displayed ages agree',()=>{
  const base=read(other,checked,now);
  const gap=seconds=>interval([base,{...base,report:base.report-seconds*1000}]);
  assert.equal(interval([base]),'');
  assert.equal(interval([{},base]),'');
  assert.equal(gap(0),'same time');
  assert.equal(gap(1),'1 s apart');
  assert.equal(gap(299),'4 min 59 s apart');
  assert.equal(gap(300),'5 min apart');
  assert.equal(gap(-301),'5 min 1 s apart');
  assert.equal(gap(3599),'1 h apart');
  assert.equal(gap(4205),'1 h 10 min apart');
  assert.equal(gap(-6035),'1 h 41 min apart');
  assert.equal(gap(86400),'24 h apart');
});

test('report time drives the rolling age even across a year boundary',()=>{
  assert.equal(read(station,checked,now).label,'19 h old');
  assert.equal(read(station,checked,now+5*hour-1).state,'recent');
  const r=read(station,checked,now+5*hour);
  assert.equal(r.label,'24 h old');
  assert.equal(r.state,'archived');
  assert.equal(r.receipt-r.report,6*hour);
  assert.equal(r.checked-r.receipt,13*hour);
  assert.equal(read(station,checked,now+50*hour).label,'69 h old');
  assert.equal(read(other,checked,now+hour-1).label,'<1 h old');
  assert.equal(read(other,checked,now+hour).label,'1 h old');
});

test('a report exactly 24 hours old at collection is already archived',()=>{
  const day='2027-01-01T01:00:00';
  assert.equal(read(station,day,now+5*hour).state,'archived');
  assert.equal(read(station,'2027-01-01T01:00:01',now+6*hour).state,'invalid');
});

test('invalid timestamps, calendar rollover and conflicting order cannot imply recency',()=>{
  for(const s of [null,{}, {...station,receipt_utc:undefined},
      {...station,report_utc:'2026-12-31T01:00:00'},{...station,receipt_utc:'2026-12-31T00:00:00Z'},
      {...station,receipt_utc:'2026-12-31T21:00:00Z'}])
    assert.equal(read(s,checked,now).state,'invalid');
  assert.equal(read({report_utc:'2026-02-30T03:00:00Z',receipt_utc:'2026-03-02T03:00:00Z'},
    '2026-03-02T03:00:00',now).state,'invalid');
  assert.equal(read(station,checked+'Z',now).state,'invalid');
  for(const time of [now-1,NaN,Infinity])assert.equal(read(station,checked,time).state,'clock');
});

test('count distinct station keys in the layer, including partial and empty layers',()=>{
  const stations=Object.freeze({one:station,two:other});
  assert.equal(summary({},checked,now),'');
  assert.equal(summary(stations,checked,now-1),'Check device clock');
  assert.equal(summary({...stations,bad:null},checked,now),'Some report times unavailable');
  assert.equal(summary(stations,checked,now),'Reports under 24 h old');
  assert.equal(summary(stations,checked,now+5*hour),'1 of 2 reports archived');
  assert.equal(summary(stations,checked,now+24*hour),'All reports archived');
});
