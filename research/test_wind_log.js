// Synthetic sites, storage and clocks.
'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const Log=require('./wind_log.js');
const H=3600000,t=Date.UTC(2026,11,18),iso=ms=>new Date(ms).toISOString();
const camp={id:'a',name:'Example',precision:'site',state:'BC'};
function issue(init=t,fetched=init+6*H){
  const values=v=>Array(216).fill(v);
  return {init:iso(init),fetched:iso(fetched),hours:216,data:{a:{lat:25,lon:-111,
    speed:values(9*1.609344),gust:values(12),direction:values(180)}}};
}
const capture=(fc=issue(),previous=null,now=t+19.5*H,site=camp,prefs={})=>
  Log.capture('a'.repeat(32),site,'comfortable','partial',now,prefs,fc,previous);

test('freeze current UTC hour and site preferences, including the exact 80 boundary',()=>{
  const active=issue(),prefs={wind:5};
  active.data.a.speed[20]=80;
  const row=capture(active,null,t+20*H-1,camp,prefs);
  prefs.wind=6;
  active.data.a.speed[19]=0;
  assert.equal(row.match,'active');
  assert.equal(row.localHour,11);
  assert.equal(row.wind.score,80);
  assert.equal(row.wind.target,iso(t+19*H));
  assert.equal(row.prefs.wind,5);
  assert(Log.valid(row));
  assert(!Log.valid({...row,prefs:{...row.prefs,wind:6}}));
  assert(!Log.valid({...row,feel:'unknown'}));
  assert(!Log.valid({...row,shelter:'other'}));
  assert(!Log.valid({...row,localHour:12}));
  assert(!Log.valid({...row,wind:{...row.wind,target:iso(t+20*H)}}));
});
test('strict cutoff, same-hour update, adjacent predecessor and no backfill',()=>{
  const a=issue(),b=issue(t+12*H,t+19*H);
  a.data.a.direction[19]=225;
  assert.equal(capture(b).match,'late');
  assert.equal(capture(b,a).match,'previous');
  assert.equal(capture(b,a).wind.fromDeg,225);
  assert.equal(capture({...b,fetched:iso(t+19*H-1)},a).match,'active');
  assert.equal(capture(b,a,t+20*H).match,'active');
  for(const bad of [null,{...a,failed:true},{...a,conflict:true},issue(t-12*H),issue(t,t+19*H)])
    assert.equal(capture(b,bad).wind,null);
  assert.equal(capture(issue(t+12*H,t+24*H+1),a,t+24*H+2).wind,null);
});
test('warning states and bad series leave a usable report with no model value',()=>{
  const a=issue(),before=issue(t-12*H);
  for(const [status,fc] of Object.entries({missing:null,expired:issue(t-240*H),old:before,
      superseded:{...a,newerFile:t+12*H},
      failed:{...a,failed:true},conflict:{...a,conflict:true},clock:issue(t,t+19.5*H+1),
      invalid:{...a,hours:72}})){
    const r=capture(fc,before);
    assert.equal(r.match,status);
    assert.equal(r.wind,null);
    assert(Log.valid(r));
  }
  for(const [field,value] of [['direction',361],['speed',null],['gust',-1],['gust',Infinity]]){
    const fc=issue();
    fc.data.a[field][19]=value;
    assert.equal(capture(fc).wind,null);
  }
  assert.equal(capture(a,null,t+19*H,{...camp,id:'b'}).match,'invalid');
});
test('camp clock and repeated local hour retain distinct offsets and UTC targets',()=>{
  const start=Date.UTC(2026,10,1);
  const first=capture(issue(start),null,start+8.5*H);
  const second=capture(issue(start),null,start+9.5*H);
  assert.equal(first.localHour,1);
  assert.equal(second.localHour,1);
  assert.notEqual(first.offset,second.offset);
  assert.notEqual(first.wind.target,second.wind.target);
  assert.equal(capture(issue(),null,t+19*H,{...camp,state:'BCS'}).localHour,12);
});
function fake(){
  const map=new Map();
  return {get length(){return map.size},key:i=>[...map.keys()][i],getItem:k=>map.get(k)??null,
    setItem:(k,v)=>map.set(k,v),removeItem:k=>map.delete(k)};
}
test('two tabs preserve one another, unrelated records and damaged entries',()=>{
  const store=fake(),a=Log.book(()=>store),b=Log.book(()=>store);
  const row=capture(),other={...row,id:'b'.repeat(32)};
  store.setItem('unrelated','a');
  store.setItem(Log.prefix+'broken','{');
  assert(a.add(row)&&b.add(other));
  assert.throws(()=>a.add(row));
  assert.equal(b.read().rows.length,2);
  assert.equal(a.read().skipped,1);
  assert(!a.remove({...other,feel:'too_windy'}));
  assert(b.remove(row));
  assert.deepEqual(a.read().rows,[other]);
  assert.equal(store.getItem('unrelated'),'a');
  assert.equal(store.getItem(Log.prefix+'broken'),'{');
});
test('quota or blocked persistence leaves an exportable tab copy',()=>{
  const row=capture();
  const no=()=>{throw Error('blocked')};
  for(const getter of [no,()=>({...fake(),setItem:no}),()=>({...fake(),setItem:()=>{}})]){
    const book=Log.book(getter);
    assert(!book.add(row));
    assert.equal(book.read().temporary,1);
    assert.deepEqual(book.read().rows,[row]);
    assert(book.remove(row));
    assert.deepEqual(book.read().rows,[]);
  }
});
