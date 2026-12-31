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

const meter=(patch={})=>({version:1,observed:iso(t+19.4*H),seconds:600,unit:'m/s',speed:4,
  peak:8,heightM:2,fromDeg:0,instrument:'Meter A',...patch});
test('the suggested meter minute changes only after the target minute ends',()=>{
  const mark=Date.UTC(2026,11,31,23,45);
  for(const seconds of [60,120,300,600,900,1800]){
    for(const delta of [-1,0,1,59999,60000]){
      const end=delta===60000?mark+H:mark;
      assert.deepEqual(Log.meterTarget(mark+delta,seconds),{
        from:end-seconds*1000,end,now:delta>=0&&delta<60000
      });
    }
  }
  for(const x of [null,0,45,NaN,'600'])assert.equal(Log.meterTarget(t,x),null);
  assert.equal(Log.meterTarget(Infinity,600),null);
});
test('the live meter hint uses the actual tap, including the repeated local hour',()=>{
  for(const first of [t,Date.UTC(2026,10,1,8),Date.UTC(2026,10,1,9)]){
    for(const seconds of [60,120,300,600,900,1800]){
      const tap=first+1000*seconds;
      assert.equal(Log.meterWindow(tap,seconds,tap-1).state,'rollback');
      assert.equal(Log.meterWindow(tap-1,seconds,tap).state,'split');
      assert.deepEqual(Log.meterWindow(tap,seconds,first+H-1),{state:'fits',from:first,until:first+H});
      assert.equal(Log.meterWindow(tap,seconds,first+H).state,'late');
    }
  }
  for(const x of [null,0,45,NaN,'600'])assert.equal(Log.meterWindow(t,x,t),null);
});
test('meter units are kept as entered with an independent mph reference',()=>{
  for(const [unit,speed] of [['mph',10],['km/h',16.09344],['m/s',4.4704],['kn',16.09344/1.852]]){
    const m=meter({unit,speed,peak:null});
    const row=Log.capture('b'.repeat(32),camp,'tolerable','open',t+19.5*H,{},issue(),null,null,m);
    assert.equal(Log.meterTiming(row),'within_hour');
    assert.deepEqual(row.wind,capture().wind);
    m.speed=40;
    assert.equal(row.meter.speed,speed);
    assert(Math.abs(Log.meterMph(row.meter)-10)<1e-10);
    assert.equal(Log.meterTiming({...row,wind:null,match:'missing'}),'unmatched');
  }
  assert.equal(Log.meterTiming(capture()),null);
});
test('only complete averages inside the correct UTC hour are marked within hour',()=>{
  const row=capture();
  const first=t+19*H;
  for(const [end,seconds,expected] of [[first+600000,600,'within_hour'],[first+599999,600,'cross_hour'],
    [first-1,60,'cross_hour'],[first,null,'unknown'],[first,0,'instant']]){
    const r={...row,meter:meter({observed:iso(end),seconds,peak:null,speed:0,heightM:null,fromDeg:null})};
    assert(Log.valid(r));
    assert.equal(Log.meterTiming(r),expected);
  }
  const clock=Date.UTC(2026,10,1);
  const repeated=capture(issue(clock),null,clock+9.5*H);
  const r={...repeated,meter:meter({observed:iso(clock+8.5*H)})};
  assert(Log.valid(r));
  assert.equal(Log.meterTiming(r),'cross_hour');
});
test('meter validation rejects bad times, impossible peaks and unknown data fields',()=>{
  const row=capture();
  assert(Log.valid({...row,meter:meter({speed:0,peak:0,fromDeg:360,instrument:''})}));
  for(const patch of [{version:2},{observed:iso(t+19.5*H+1)},{observed:'invalid'},{seconds:45},
    {speed:-1},{peak:3},{peak:NaN},{peak:'9'},{seconds:0},{seconds:null},{heightM:0},{heightM:101},
    {fromDeg:361},{unit:'mph '},{speed:600},{unit:'toString'},{instrument:'x'.repeat(41)},{lat:35}]){
    assert(!Log.valid({...row,meter:meter(patch)}));
  }
  assert(!Log.valid({...row,meter:null}));
});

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
test('a private check-in follows the exact spot and leaves pin data out of the log',async()=>{
  const p={id:'camp-'+'b'.repeat(32),name:'Test',lat:26.113,lon:-112.259,state:'BCS',
    precision:'pin',notes:'Private notes',verification:{photo:'private photo'}};
  const tag=await Log.spotId(p);
  assert.match(tag,/^spot-[0-9a-f]{64}$/);
  assert.equal(await Log.spotId({...p,name:'Other name',state:'BC'}),tag);
  assert.notEqual(await Log.spotId({...p,lat:26.114}),tag);
  assert.notEqual(await Log.spotId({...p,id:'camp-'+'c'.repeat(32)}),tag);
  await assert.rejects(Log.spotId({...p,id:'water:1,2'}));
  const fc=issue();
  fc.data[p.id]={...fc.data.a,speed:Array(216).fill(15)};
  const log=(active,spot=tag)=>Log.capture('d'.repeat(32),p,'comfortable','partial',t+19*H,{},active,null,spot);
  const r=log(fc);
  assert.deepEqual(r.camp,{id:tag,name:'Test',state:'BCS',precision:'pin'});
  assert.equal(r.wind.speedKmh,15);
  for(const value of [p.id,p.notes,p.verification.photo,String(p.lat),String(p.lon)])
    assert(!JSON.stringify(r).includes(value));
  assert.equal(log(issue()).match,'invalid');
  assert.equal(log(null).match,'missing');
  assert(!Log.valid({...r,camp:{...r.camp,lat:26}}));
  assert(!Log.valid({...r,camp:{...r.camp,precision:'area'}}));
  assert.throws(()=>log(fc,p.id));
});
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
