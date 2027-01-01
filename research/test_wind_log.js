// Synthetic sites, storage and clocks.
'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const Log=require('./wind_log.js');
const H=3600000,t=Date.UTC(2026,11,18),iso=ms=>new Date(ms).toISOString();
const camp={id:'a',name:'Example',precision:'site',state:'BC'};
test('meter timing keeps Auto on the nearest station even when another uses a different minute',()=>{
  const other=require('./station_time.js').alternative;
  const utc=ms=>iso(ms).replace('.000Z','Z');
  const asof=utc(t).slice(0,19),distance=(p,s)=>Math.abs(s.lon-p.lon);
  const a={name:'First',lat:26,lon:-111,report_utc:utc(t-H),receipt_utc:utc(t),agency:'SEMAR',siting:['offshore']};
  const b={...a,name:'Second',lon:-110,agency:'SMN',siting:['pass']};
  const pin=Object.freeze({precision:'pin',lat:26,lon:-111});
  const read=(s,now=t)=>Log.meterGuide(s,{a,b},asof,now,distance,other);
  const saved=read(pin);
  assert.deepEqual(saved.ref,Log.meterReference(pin,{a,b},asof,t,distance));
  assert.equal(saved.ref.minute,45);
  assert.equal(saved.other.minute,40);
  assert.equal(saved.other.age,'1 h old');
  assert.equal(read(pin,t+23*H).other,null);
  assert.equal(read(pin,t+23*H).ref.minute,45);
  assert.equal(read(pin,t-1),null);
  assert.equal(read({...pin,precision:'site'}),null);
  assert.equal(Log.meterGuide(pin,{},asof,t,distance,other),null);
});
function issue(init=t,fetched=init+6*H){
  const values=v=>Array(216).fill(v);
  return {init:iso(init),fetched:iso(fetched),hours:216,data:{a:{lat:25,lon:-111,
    speed:values(9*1.609344),gust:values(12),direction:values(180)}}};
}
const capture=(fc=issue(),previous=null,now=t+19.5*H,site=camp,prefs={})=>
  Log.capture('a'.repeat(32),site,'comfortable','partial',now,prefs,fc,previous);

const meter=(patch={})=>({version:1,observed:iso(t+19.4*H),seconds:600,unit:'m/s',speed:4,
  peak:8,heightM:2,fromDeg:0,instrument:'Meter A',...patch});
test('personal shelter never fills in exposure at the meter',()=>{
  const take=exposure=>Log.capture('a'.repeat(32),camp,'comfortable','partial',t+19.5*H,
    {},issue(),null,undefined,meter(),'planned',exposure);
  assert(!Object.hasOwn(take(),'meterExposure'));
  for(const value of ['open','partial','sheltered']){
    assert.deepEqual(take(value),{...take(),meterExposure:value});
    assert(!Log.valid({...capture(),meterExposure:value}));
  }
  for(const invalid of ['','unknown',null,['open'],1,'toString',{}])assert.throws(()=>take(invalid));
});
test('reasons are explicit and do not affect the original meter or forecast',()=>{
  const take=reason=>Log.capture('a'.repeat(32),camp,'comfortable','partial',t+19.5*H,
    {},issue(),null,undefined,meter(),reason);
  assert(!Object.hasOwn(take(),'reason'));
  for(const reason of ['planned','free','calm','windy','forecast'])
    assert.deepEqual(take(reason),{...capture(),meter:meter(),reason});
  for(const reason of [null,'',false,0,{},['planned'],'unknown','__proto__','toString']){
    assert.throws(()=>take(reason));
    assert.equal(Log.valid({...capture(),reason}),false);
  }
});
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
  for(const m of [null,41,'40',60,NaN])assert.equal(Log.meterTarget(t,600,m),null);
  for(const minute of [40,45]){
    const end=t+minute*60000;
    for(const dt of [-1,0,59999,60000]){
      const expected=dt===60000?end+H:end;
      assert.deepEqual(Log.meterTarget(end+dt,1800,minute),
        {from:expected-1800000,end:expected,now:dt>=0&&dt<60000});
    }
  }
});
test('the last feasible start keeps the full duration and the running target',()=>{
  for(const minute of [40,45])for(const seconds of [60,120,300,600,900,1800]){
    const end=Date.UTC(2026,11,31,23,minute),from=end-seconds*1000;
    for(const delta of [-1,0,1,59999,60000,60001,seconds*1000+59999,seconds*1000+60000]){
      const ms=from+delta,{slot,phase,next}=Log.meterSchedule(ms,seconds,minute);
      assert.deepEqual(slot,Log.meterTarget(ms,seconds,minute));
      const fresh=next||slot;
      assert.equal(fresh.end,ms+seconds*1000<end+60000?end:end+H);
      assert.equal(fresh.from,fresh.end-seconds*1000);
      assert.equal(phase,ms<slot.from?'early':ms+seconds*1000<slot.end+60000?'start':'late');
      assert.equal(!!next,phase==='late');
      assert(!fresh.now);
    }
  }
  assert.equal(Log.meterSchedule(Infinity,600),null);
  assert.equal(Log.meterSchedule(t,0),null);
  assert.equal(Log.meterSchedule(t,600,41),null);
  assert.deepEqual(Log.meterSchedule(t,600),Log.meterSchedule(t,600,45));
});
test('private pins use the closest saved station, including ties and aging offline',()=>{
  const distance=require('./planner.js').distance;
  const pin={lat:26,lon:-111,precision:'pin'};
  const a={...pin,name:'Example A',agency:'SMN',receipt_utc:iso(t-H),report_utc:iso(t-2*H)};
  const b={...a,name:'Example B',agency:'SEMAR'};
  const ref=(stations,ms)=>Log.meterReference(pin,stations,iso(t).slice(0,19),ms,distance);
  const chosen={name:a.name,agency:'SMN',km:0,minute:40,archived:false};
  assert.deepEqual(ref({b,a},t),chosen);
  assert.deepEqual(ref({b,a},t+22*H),{...chosen,archived:true});
  assert.equal(ref({b},t).minute,45);
  assert.equal(ref({a:{...a,agency:'IEM'}},t).minute,45);
  assert.equal(ref({a:{...a,lon:-110},b},t).name,b.name);
  assert.equal(ref({a},t-1),null);
  assert.equal(ref({},t),null);
  for(const patch of [{lat:NaN},{name:''},{agency:'unknown'},{receipt_utc:iso(t+1)},
    {report_utc:iso(t)},{report_utc:iso(t-25*H)},{report_utc:'invalid'}]){
    assert.equal(ref({a:{...a,...patch},b},t),null);
  }
});
test('a roster reference must agree with the original station snapshot',()=>{
  const distance=require('./planner.js').distance;
  const asof=iso(t).slice(0,19);
  const a={name:'Example',agency:'SMN',lat:26,lon:-111,report_utc:iso(t-H),receipt_utc:iso(t)};
  const site={precision:'area',lat:a.lat,lon:a.lon,nearest_recent:'a',station_km:0,
    station_check_utc:asof,station_report_utc:a.report_utc,station_receipt_utc:a.receipt_utc};
  const ref=s=>Log.meterReference(s,{a},asof,t,distance);
  assert.equal(ref(site).minute,40);
  for(const patch of [{nearest_recent:'b'},{station_km:.1},{station_check_utc:''},
    {station_report_utc:iso(t)},{station_receipt_utc:null},{lat:30}]){
    assert.equal(ref({...site,...patch}),null);
  }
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
test('retry after partial failure freezes the original report even across a changed forecast',()=>{
  const store=fake(),log=Log.book(()=>store);
  let capacity=0;
  const put=store.setItem;
  store.setItem=(k,v)=>{if(capacity<1)throw Error('Full');capacity--;put(k,v)};
  const a={...capture(),meter:meter(),meterExposure:'open'};
  const b={...capture(null),id:'b'.repeat(32)};
  const raw=JSON.stringify(a);
  assert(!log.add(a)&&!log.add(b));
  a.wind.speedKmh=42;
  log.unsaved()[0].meter.heightM=99;
  log.read().rows[0].camp.name='Changed';
  assert.equal(log.retry(),0);
  capacity=1;
  assert.equal(log.retry(),1);
  assert.deepEqual(log.unsaved(),[b]);
  assert.equal(store.getItem(Log.prefix+a.id),raw);
  capacity=1;
  assert.equal(log.retry(),1);
  assert.equal(log.retry(),0);
  assert.equal(log.read().temporary,0);
  assert.deepEqual(Log.book(()=>store).read().rows,[JSON.parse(raw),b]);
});
test('retry never replaces a conflicting saved copy or malformed record',()=>{
  const a=capture(),key=Log.prefix+a.id;
  for(const raw of ['{',JSON.stringify({...a,feel:'too_windy'})]){
    const store=fake();
    let blocked=true;
    const log=Log.book(()=>{if(blocked)throw Error('Offline');return store});
    assert(!log.add(a));
    store.setItem(key,raw);
    blocked=false;
    assert.equal(log.retry(),0);
    assert(log.isPending(a.id));
    assert.equal(log.read().conflicts,1);
    assert.deepEqual(log.read().rows,[a]);
    assert(!log.remove({...a,feel:'too_windy'}));
    assert(log.remove(a));
    assert.equal(store.getItem(key),raw);
    assert.equal(log.read().temporary,0);
  }
});
test('an interrupted confirmation is safe to retry without a second write',()=>{
  const store=fake(),saved=store.setItem,log=Log.book(()=>store);
  let writes=0;
  store.setItem=(k,v)=>{writes++;saved(k,v);throw Error('Interrupted')};
  assert(!log.add(capture()));
  assert.equal(log.retry(),1);
  assert.equal(writes,1);
  assert.deepEqual(log.read().rows,[capture()]);
});

const backupText=(...rows)=>JSON.stringify({version:1,rows});
const decode=(...rows)=>Log.parseBackups([backupText(...rows)]);
test('an overlapping restore preserves old and new check-ins and different IDs at the same hour',()=>{
  const a=capture(),b={...a,id:'b'.repeat(32),meter:meter(),meterExposure:'open',reason:'planned'};
  const c={...capture(null),id:'c'.repeat(32),camp:{id:'spot-'+'5'.repeat(64),state:'BC',precision:'pin',
    name:'Café “wind” : <example> "quoted": 😊'}};
  const other={...b,prefs:{daytime:b.prefs.daytime,wind:b.prefs.wind,gust:b.prefs.gust}};
  const data=Log.parseBackups([backupText(a,b,c),backupText(other,c)]);
  const store=fake(),log=Log.book(()=>store);
  store.setItem('outside','keep');
  const plan=log.preview(data);
  assert.deepEqual(plan.counts,{missing:3,saved:0,pending:0,conflict:0});
  assert.equal(plan.total,5);
  assert.equal(plan.pins,1);
  assert.equal(plan.meters,1);
  assert.equal(store.length,1);
  assert.deepEqual(log.restore(plan),{added:3,state:'done'});
  assert.deepEqual(Log.book(()=>store).read().rows,[a,b,c]);
  assert.equal(store.getItem('outside'),'keep');
  assert.equal(log.preview(data).counts.saved,3);
  assert.deepEqual(log.restore(plan),{added:0,state:'changed'});
  assert.equal(log.restore(log.preview(decode(c))).added,0);
  assert.equal(store.length,4);
});
test('invalid or ambiguous check-in files stop before preview',()=>{
  const a=capture(),w=a.wind;
  for(const text of ['{', 'null', JSON.stringify({version:1,points:[a]}),
    JSON.stringify({rows:[a],version:2}), JSON.stringify({version:1,rows:[a],token:'extra'}),
    backupText(a).replace('"version":1','"version":2,"version":1'),
    backupText(a).replace('"feel":"comfortable"','"fe\\u0065l":"tolerable","feel":"comfortable"'),
    backupText(a).replace('"wind":5','"wind":6,"wind":5')]){
    assert.throws(()=>Log.parseBackups([backupText(a),text]));
  }
  for(const r of [null,{...a,extra:true},{...a,camp:{...a.camp,notes:'notes'}},
    {...a,camp:{...a.camp,precision:'pin'}},{...a,camp:{...a.camp,name:'\ud800'}},
    {...a,wind:{...w,lat:0}},{...a,prefs:{...a.prefs,gust:8}},{...a,prefs:{...a.prefs,extra:false}},
    {...a,wind:{...w,score:w.score+1}},{...a,wind:{...w,fetched:w.target}},
    {...a,wind:{...w,cellLat:200}},{...a,localHour:99},{...a,meter:meter({observed:iso(t+20*H)})},
    {...a,meter:meter({unit:'kph'})},{...a,meter:meter({seconds:20})},{...a,reason:'guess'},
    {...a,wind:null},{...a,match:'missing'},{...a,meterExposure:'partial'}]){
    assert.throws(()=>decode(a,r));
  }
});
test('restore skips conflicting sources, unreadable destinations and unsaved copies',()=>{
  const a=capture(),b={...a,id:'b'.repeat(32)},c={...a,id:'c'.repeat(32)},
    d={...a,id:'d'.repeat(32)},e={...a,id:'e'.repeat(32)};
  const store=fake();
  let blocked=true;
  const log=Log.book(()=>{if(blocked)throw Error('Unavailable');return store});
  const input=decode(a,b,c,d,e,{...e,reason:'free'},e);
  assert.throws(()=>log.preview(input));
  assert(!log.add(a));
  blocked=false;
  store.setItem(Log.prefix+b.id,'{');
  const earlier=JSON.stringify({...c,feel:'tolerable'});
  store.setItem(Log.prefix+c.id,earlier);
  const p=log.preview(input);
  assert.deepEqual(p.counts,{missing:1,saved:0,pending:1,conflict:3});
  assert.deepEqual(log.restore(p),{state:'done',added:1});
  assert.deepEqual(log.unsaved(),[a]);
  assert.equal(store.getItem(Log.prefix+b.id),'{');
  assert.equal(store.getItem(Log.prefix+c.id),earlier);
  assert.equal(store.getItem(Log.prefix+e.id),null);
  assert.equal(store.getItem(Log.prefix+a.id),null);
  assert.equal(store.getItem(Log.prefix+d.id),JSON.stringify(d));
  assert.equal(log.preview(decode({...a,reason:'free'})).counts.conflict,1);
});
test('a second tab cannot silently change the reviewed set',()=>{
  const store=fake(),first=Log.book(()=>store),second=Log.book(()=>store);
  const a=capture(),b={...a,id:'b'.repeat(32)};
  const docs=decode(a,b);
  const p=first.preview(docs);
  second.add(b);
  assert.deepEqual(first.restore(p),{added:0,state:'changed'});
  const q=first.preview(docs);
  second.remove(b);
  assert.deepEqual(first.restore(q),{added:0,state:'changed'});
  assert.equal(store.length,0);
  const next=first.preview(docs);
  next.items[1].item.row.shelter='open';
  assert.deepEqual(first.restore(next),{added:0,state:'changed'});
  assert.equal(store.length,0);
});
test('an interrupted restore can use the same backup again without creating a pending save',()=>{
  for(const mode of ['throw','silent','after']){
    const store=fake(),put=store.setItem,book=Log.book(()=>store);
    const a=capture(),b={...a,id:'b'.repeat(32)},c={...a,id:'c'.repeat(32)};
    const docs=decode(a,b,c);
    store.setItem=(k,v)=>{
      if(k!==Log.prefix+b.id)return put(k,v);
      if(mode==='silent')return;
      if(mode==='after')put(k,v);
      throw Error('Interrupted');
    };
    assert.deepEqual(book.restore(book.preview(docs)),{added:1,state:'interrupted'});
    assert.equal(book.read().temporary,0);
    assert.equal(book.preview(docs).counts.missing,mode==='after'?1:2);
    store.setItem=put;
    const reopened=Log.book(()=>store);
    assert.equal(reopened.restore(reopened.preview(docs)).state,'done');
    assert.deepEqual(reopened.read().rows,[a,b,c]);
  }
});
