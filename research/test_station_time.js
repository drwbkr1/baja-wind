'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {read,summary}=require('./station_time.js');
const checked='2026-12-31T20:00:00';
const now=Date.parse(checked+'Z');
const hour=3600000;
const station=Object.freeze({report_utc:'2026-12-31T01:00:00Z',receipt_utc:'2026-12-31T07:00:00Z'});
const other=Object.freeze({report_utc:checked+'Z',receipt_utc:checked+'Z'});

test('report time drives the rolling age even across a year boundary',()=>{
  assert.equal(read(station,checked,now).label,'19 h old');
  assert.equal(read(station,checked,now+5*hour-1).state,'recent');
  const r=read(station,checked,now+5*hour);
  assert.equal(r.label,'24 h old');
  assert.equal(r.state,'archived');
  assert.equal(r.receipt-r.report,6*hour);
  assert.equal(r.checked-r.receipt,13*hour);
  assert.equal(read(station,checked,now+50*hour).label,'69 h old');
  assert.equal(read(other,checked,now+hour-1).label,'Under 1 h old');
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
