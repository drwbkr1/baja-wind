'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const B=require('./browser_weather.js'),Wind=require('./wind.js');
const H=3600000,init=Date.UTC(2026,11,29,12);
const points=Array.from({length:41},(_,i)=>[25,Number((-113+i/100).toFixed(2)),['s'+i]]);
const sites=points.map(([lat,lon,[id]])=>({id,lat:lat+.001,lon,forecast_point:'rounded'}));
const engine=B.prepare(sites,points);
function cell(t,id,lon){
  const values=Array(216).fill(5);
  return {latitude:25,longitude:lon,location_id:id,utc_offset_seconds:0,
    hourly_units:{wind_speed_10m:'km/h',wind_direction_10m:'°',wind_gusts_10m:'km/h'},
    hourly:{time:values.map((_,i)=>new Date(t+i*H).toISOString().slice(0,16)),
      wind_speed_10m:values,wind_direction_10m:values.slice(),wind_gusts_10m:[null,...values.slice(1)]}};
}
function packet(t=init){
  return {init:t,batches:[points.slice(0,40),points.slice(40)].map((group,i)=>({
    fetched:t+7*H+i,cells:group.map((p,j)=>cell(t,j,p[1]))}))};
}
function store(){
  const data=new Map();
  return {getItem:k=>data.get(k)??null,setItem:(k,v)=>data.set(k,v)};
}
function request(p,start=0){
  let i=start;
  return async(url,opts)=>{
    const u=new URL(url);
    assert.equal(u.origin+u.pathname,'https://single-runs-api.open-meteo.com/v1/forecast');
    assert.equal(u.searchParams.get('latitude').split(',').length,i?1:40);
    assert.equal(opts.credentials,'omit');
    assert.equal(opts.referrerPolicy,'no-referrer');
    assert.equal(opts.redirect,'error');
    assert.equal(opts.cache,'no-store');
    const batch=p.batches[i++];
    return {ok:true,json:async()=>batch.cells.length===1?batch.cells[0]:batch.cells};
  };
}
const old=engine.validate(packet(init-12*H));
const version='a'.repeat(20),now=init+7*H+1;
const openFile=(file,data,roster=version)=>B.open(sites,points,file,null,()=>data,roster);
test('only run and receipt travel between open files using the same weather points',()=>{
  const data=store(),current=engine.validate(packet());
  const a=openFile(old,data),b=openFile(current,data);
  assert.equal(a.newerFile(now),undefined);
  assert.equal(b.newerFile(now),undefined);
  assert.equal(a.newerFile(now),init);
  assert.equal(a.state.forecast,old);
  assert.equal(openFile(old,data).newerFile(now),init);
  assert.equal(openFile(old,data,'b'.repeat(20)).newerFile(now),undefined);
  assert.equal(openFile(old,data,'').newerFile(now),undefined);
  assert.equal(b.newerFile(now),undefined);
  assert.deepEqual(JSON.parse(data.getItem(a.fileKey)),{init,fetched:now});
  assert.equal(data.getItem(B.key),null);
  data.setItem(a.fileKey,'broken');
  assert.equal(a.newerFile(now),init);
  b.newerFile(now);
  assert.deepEqual(JSON.parse(data.getItem(a.fileKey)),{init,fetched:now});
  const paused={...old,newerFile:init};
  assert.equal(Wind.freshness(paused,now).status,'superseded');
  assert.equal(Wind.freshness({...paused,failed:true},now).status,'failed');
  assert.equal(Wind.freshness({...paused,conflict:true},now).status,'conflict');
  assert.equal(Wind.freshness(paused,init+12*H).status,'old');
  assert.equal(a.newerFile(init+24*H),undefined);
  data.setItem(B.key,JSON.stringify({binding:engine.binding,current:packet()}));
  assert(a.sync());
  assert.equal(a.newerFile(now),undefined);
  assert.equal(Wind.freshness(a.state.forecast,now).status,'current');
});
test('an incomplete, conflicting, early or expired file cannot pause another tab',()=>{
  for(const change of [
    f=>{f.failed=true}, f=>{f.conflict=true}, f=>{f.hours--}, f=>{delete f.data.s3},
    f=>{f.data.extra=f.data.s0}, f=>{f.data.s0.gust[60]=null}, f=>{f.data.s0.lon=90},
    f=>{f.data.s0.lon=f.data.s1.lon;f.data.s1.speed[1]++},
    f=>{f.fetched=new Date(init+5*H).toISOString()}, f=>{f.init='invalid'},
    f=>{f.init=f.init.replace('Z','+00:00')}
  ]){
    const data=store(),current=engine.validate(packet());
    change(current);
    const b=openFile(current,data);
    b.newerFile(now);
    assert.equal(data.getItem(b.fileKey),null);
    assert.equal(openFile(old,data).newerFile(now),undefined);
  }
  const data=store(),b=openFile(engine.validate(packet()),data);
  for(const time of [now-1,init+24*H,NaN]){
    b.newerFile(time);
    assert.equal(data.getItem(b.fileKey),null);
  }
  b.newerFile(now);
  assert.equal(openFile(old,data).newerFile(now),init);
});
test('file notice tolerates broken or unavailable local storage',()=>{
  const data=store(),a=openFile(old,data);
  for(const raw of ['bad','{}','null',JSON.stringify({init,fetched:now+1}),
      JSON.stringify({init:init+1,fetched:now}),JSON.stringify({init,fetched:init+H})]){
    data.setItem(a.fileKey,raw);
    assert.equal(a.newerFile(now),undefined);
  }
  const deny=()=>{throw Error('blocked')};
  for(const local of [{getItem:deny},{getItem:()=>null,setItem:deny}]){
    const b=openFile(old,local);
    assert.equal(b.newerFile(now),undefined);
    assert.equal(Wind.freshness(b.state.forecast,now).status,'due');
  }
});
function clock(t){
  const now=Date.now;
  t.after(()=>{Date.now=now});
  Date.now=()=>init+7*H;
}
test('fixed roster, no extra precision, opted-out or missing destinations',()=>{
  assert.equal(B.eligible(init+6*H-1),init-12*H);
  assert.equal(B.eligible(init+6*H),init);
  assert.equal(B.eligible(init+18*H),init+12*H);
  assert.throws(()=>B.prepare(sites,points.slice(1)));
  assert.throws(()=>B.prepare(sites,points.concat([points[0]])));
  assert.throws(()=>B.prepare(sites,[...points.slice(0,-1),[25.001,-112.6,['s40']]]));
  assert.throws(()=>B.prepare(sites.map(s=>({...s,forecast_point:''})),points));
  const duplicate={...sites[0],id:'s41'};
  const same=structuredClone(points);
  same[0][2].push(duplicate.id);
  assert.equal(Object.keys(B.prepare([...sites,duplicate],same).validate(packet()).data).length,42);
});

// Exercise retries by URL so an extra first-group request fails the test.
async function attempt(atlas,p=packet(),abort=-1,signal=new AbortController().signal){
  const seen=[],progress=[];
  await atlas.update(signal,(...args)=>progress.push(args),async(url,opts)=>{
    const i=new URL(url).searchParams.get('latitude').split(',').length===40?0:1;
    seen.push(i);
    if(i===abort)throw Error('Connection lost');
    return request(p,i)(url,opts);
  });
  return {seen,progress};
}
test('the failure clock survives a reload and a shared retry, not a cancellation or a success',async t=>{
  clock(t);
  const data=store(),load=()=>openFile(old,data),a=load(),b=load();
  let at=Date.now();
  Date.now=()=>at;
  await a.update(new AbortController().signal,()=>{},async()=>{
    at+=93000;
    throw Error('Offline');
  });
  const wanted={source:'Browser',init,at,older:false};
  assert.deepEqual(a.state.attempt,wanted);
  assert.equal(b.sync(),true);
  assert.deepEqual(b.state.attempt,wanted);
  at+=11000;
  const stop=new AbortController();
  await b.update(stop.signal,()=>{},async()=>{stop.abort();throw Error()});
  assert.deepEqual(load().state.attempt,wanted);
  await attempt(b,packet(),1);
  assert.equal(a.sync(),true);
  assert.deepEqual(a.state.attempt,{...wanted,at});
  assert.equal(a.state.forecast.fetched,old.fetched);
  assert.match(a.state.note,/recheck saved/);
  await attempt(load());
  a.sync();
  assert.equal(a.state.attempt,undefined);
  assert.equal(JSON.parse(data.getItem(B.key)).failedAt,undefined);
  assert.equal(a.state.forecast.failed,false);
});
test('cycle rollover retires partial group advice even if a tab was left open',async t=>{
  clock(t);
  const data=store(),a=openFile(old,data);
  await attempt(a,packet(),1);
  const at=Date.now();
  Date.now=()=>init+18*H;
  assert.deepEqual(a.state.attempt,{source:'Browser',init,at,older:true});
  assert.match(a.state.note,/newer run/);
  assert.doesNotMatch(openFile(old,data).state.note,/recheck saved/);
  assert.deepEqual((await attempt(a,packet(init+12*H))).seen,[0,1]);
  assert.equal(a.state.attempt,undefined);
});
test('only the latest evidenced failure describes this issue, and success supersedes both clocks',async t=>{
  clock(t);
  const data=store(),at=Date.now();
  await attempt(openFile(old,data),packet(),0);
  Date.now=()=>at+60000;
  const file=delta=>({...old,failed:true,missingWind:true,failedUpdate:{
    init:new Date(init).toISOString().replace('.000Z','Z'),at:new Date(at+delta).toISOString().replace('.000Z','Z')}});
  const newer=openFile(file(20000),data);
  assert.deepEqual(newer.state.attempt,{source:'File',init,at:at+20000,older:false});
  assert.equal(newer.state.forecast.missingWind,true);
  assert.equal(newer.state.retryAt,at+11*60000);
  assert.doesNotMatch(newer.state.note,/interrupted/);
  const older=openFile(file(-20000),data);
  assert.deepEqual(older.state.attempt,{source:'Browser',init,at,older:false});
  assert.equal(older.state.forecast.missingWind,false);
  assert.equal(older.state.retryAt,undefined);
  assert.match(older.state.note,/interrupted/);
  await attempt(older);
  assert.equal(newer.sync(),true);
  assert.equal(newer.state.attempt,undefined);
  assert.equal(newer.state.retryAt,undefined);
  assert.equal(newer.state.forecast.failed,false);
});
test('only a timed incomplete response suggests another check for the same eligible run',async t=>{
  clock(t);
  const gap=packet(),data=store(),load=()=>openFile(old,data);
  gap.batches[0].cells[0].hourly.wind_speed_10m[73]=null;
  const start=Date.now();
  await attempt(load(),gap);
  assert.equal(load().state.retryAt,start+10*60000);
  const copy=JSON.parse(data.getItem(B.key));
  for(const failedAt of [null,undefined,start+1,init+6*H-1]){
    data.setItem(B.key,JSON.stringify({...copy,failedAt}));
    assert.equal(load().state.retryAt,undefined);
  }
  let at=start+1;
  Date.now=()=>at;
  const retry=load();
  await attempt(retry,gap);
  assert.equal(retry.state.retryAt,start+11*60000);
  at=init+18*H-10*60000;
  await attempt(retry,gap);
  assert.equal(retry.state.retryAt,undefined);
  assert.equal(retry.state.attempt.older,false);
  at=init+18*H;
  assert.equal(retry.state.attempt.older,true);
  assert.equal(retry.state.retryAt,undefined);
});
test('unknown, future or mismatched failure times never supply a timestamp or reopen picks',async t=>{
  clock(t);
  const data=store();
  await attempt(openFile(old,data),packet(),0);
  const copy=JSON.parse(data.getItem(B.key));
  for(const v of [undefined,null,Date.now()+1,init+5*H,'unknown',{},false]){
    data.setItem(B.key,JSON.stringify({...copy,failedAt:v}));
    const {forecast,attempt:marker}=openFile(old,data).state;
    assert.equal(marker.at,null);
    assert.equal(Wind.freshness(forecast,Date.now()).status,'failed');
    assert.equal(forecast.fetched,old.fetched);
  }
});
test('a verified first group survives reload and retains its original receipt time',async t=>{
  clock(t);
  const data=store(),load=()=>B.open(sites,points,old,null,()=>data);
  const partial=packet();
  partial.batches[1].cells[0].hourly.wind_speed_10m[32]=null;
  assert.deepEqual((await attempt(load(),partial)).seen,[0,1]);
  const failed=load().state;
  assert.equal(Wind.freshness(failed.forecast,Date.now()).status,'failed');
  assert.match(failed.note,/missing wind values/);
  assert.match(failed.note,/recheck saved/);
  assert(B.same(failed.forecast,old));
  assert.equal(failed.previous,null);
  const copy=JSON.parse(data.getItem(B.key));
  assert.equal(copy.pending.batches.length,1);
  assert.throws(()=>engine.validate(copy.pending));
  assert.equal(copy.current,undefined);
  const start=Date.now();
  Date.now=()=>start+H;
  const retry=await attempt(load());
  assert.deepEqual(retry,{seen:[1],progress:[[2,2,1]]});
  const stored=JSON.parse(data.getItem(B.key));
  assert.equal(stored.pending,undefined);
  assert.equal(stored.failedFor,undefined);
  assert.deepEqual(stored.current.batches.map(b=>b.fetched),[start,start+H]);
  const complete=load().state;
  assert.equal(complete.previous,old);
  assert.equal(Date.parse(complete.forecast.fetched),start+H);
  assert(B.same(complete.forecast,engine.validate(packet())));
});
test('invalid first group saves no weather, skips the second request and explains missing wind',async t=>{
  clock(t);
  for(const kind of ['gap','unit','order','length']){
    const data=store(),a=B.open(sites,points,old,null,()=>data),q=packet();
    const c=q.batches[0].cells.at(-1);
    if(kind==='gap')c.hourly.wind_gusts_10m.fill(null,73);
    if(kind==='unit')c.hourly_units.wind_gusts_10m='mph';
    if(kind==='order')c.location_id=10;
    if(kind==='length')c.hourly.time.pop();
    assert.deepEqual((await attempt(a,q)).seen,[0]);
    assert.match(a.state.note,kind==='gap'?/missing wind values/:/failed validation/);
    assert.equal(JSON.parse(data.getItem(B.key)).pending,undefined);
    assert(B.same(a.state.forecast,old));
    assert.deepEqual((await attempt(a)).seen,[0,1]);
  }
});
test('bad digest, damaged values, changed roster, clock rollback or issue rollover require a fresh set',async t=>{
  clock(t);
  const data=store(),load=()=>B.open(sites,points,old,null,()=>data);
  await attempt(load(),packet(),1);
  const saved=data.getItem(B.key);
  for(const edit of [
    p=>p.pending.digest='invalid',
    p=>p.pending.batches[0].cells[0].hourly.wind_speed_10m[8]=9,
    p=>p.pending.batches[0].cells[0].hourly.wind_speed_10m[2]=null,
    p=>p.pending.batches.push(p.pending.batches[0]),
    p=>p.pending.init+=12*H,
    p=>p.binding='changed',
    p=>delete p.pending
  ]){
    const changed=JSON.parse(saved);
    edit(changed);data.setItem(B.key,JSON.stringify(changed));
    assert.deepEqual((await attempt(load())).seen,[0,1]);
    assert(B.same(load().state.forecast,engine.validate(packet())));
  }
  for(const [clockTime,issue] of [[init+6*H,init],[init+19*H,init+12*H]]){
    Date.now=()=>clockTime;
    data.setItem(B.key,saved);
    assert.deepEqual((await attempt(load(),packet(issue))).seen,[0,1]);
    assert.equal(Date.parse(load().state.forecast.init),issue);
  }
});
test('a repeated grid disagreement clears reuse, cancellation preserves the prior warning',async t=>{
  clock(t);
  const data=store(),load=()=>B.open(sites,points,old,null,()=>data);
  await attempt(load(),packet(),1);
  const saved=data.getItem(B.key),controller=new AbortController();
  controller.abort();
  assert.deepEqual((await attempt(load(),packet(),-1,controller.signal)).seen,[]);
  assert.equal(data.getItem(B.key),saved);
  const q=packet(),c=q.batches[1].cells[0];
  c.longitude=points[39][1];c.hourly.wind_speed_10m[22]=8;
  assert.deepEqual((await attempt(load(),q)).seen,[1]);
  assert.match(load().state.note,/groups disagree/);
  assert.equal(JSON.parse(data.getItem(B.key)).pending,undefined);
  assert.deepEqual((await attempt(load())).seen,[0,1]);
});
test('quota pressure preserves the warning ahead of optional groups, and an interrupted retry can resume',async t=>{
  clock(t);
  const data=store();
  const storage=()=>({...data,setItem(k,v){if(JSON.parse(v).pending)throw Error();data.setItem(k,v)}});
  const a=B.open(sites,points,old,null,storage);
  await attempt(a,packet(),1);
  assert.equal(JSON.parse(data.getItem(B.key)).pending,undefined);
  assert.equal(a.state.forecast.failed,true);
  assert.doesNotMatch(a.state.note,/recheck saved/);
  const load=()=>B.open(sites,points,old,null,()=>data);
  assert.deepEqual((await attempt(load(),packet(),1)).seen,[0,1]);
  assert.deepEqual((await attempt(load(),packet(),1)).seen,[1]);
  assert.deepEqual((await attempt(load())).seen,[1]);
});
test('reject partial, reordered, inconsistent or malformed packets including cross-batch conflicts',()=>{
  for(const damage of [
    p=>p.batches.pop(),p=>p.batches[1].fetched-=2,
    p=>p.batches[1].fetched=init+24*H,p=>p.batches[0].fetched=init+6*H-1,
    p=>p.init++,p=>p.batches[0].cells.reverse()
  ]){
    const p=packet();damage(p);assert.throws(()=>engine.validate(p));
  }
  for(const damage of [
    c=>c.latitude=0,c=>c.longitude=247.4,c=>c.utc_offset_seconds=3600,c=>c.hourly.time.shift(),
    c=>c.hourly.time[1]=c.hourly.time[0],c=>c.hourly_units.wind_gusts_10m='mph',
    c=>c.hourly.wind_gusts_10m[1]=null,c=>c.hourly.wind_speed_10m[0]='0',
    c=>c.hourly.wind_direction_10m[14]=361,c=>c.hourly.wind_speed_10m.pop(),
    c=>{c.longitude=points[39][1];c.hourly.wind_speed_10m[199]=6}
  ]){
    const p=packet();damage(p.batches[1].cells[0]);assert.throws(()=>engine.validate(p));
  }
});
test('a failed update pauses checks through reload, cancellation changes nothing, retry restores both runs',async t=>{
  clock(t);
  const data=store(),load=()=>B.open(sites,points,old,null,()=>data);
  const controller=new AbortController(),atlas=load();
  const update=(c,r)=>atlas.update(c.signal,()=>{},r);
  await update(controller,async()=>{controller.abort();throw Error()});
  assert.equal(data.getItem(B.key),null);
  assert.equal(atlas.state.forecast,old);
  const p=packet();
  p.batches[1].cells[0].hourly.wind_gusts_10m.pop();
  await update(new AbortController(),request(p));
  assert.equal(load().state.forecast.failed,true);
  assert(B.same(load().state.forecast,old));
  await update(new AbortController(),request(packet(),1));
  const active=load().state;
  assert.equal(active.forecast.init,'2026-12-29T12:00:00Z');
  assert.equal(active.forecast.failed,false);
  assert.equal(active.previous,old);
  let count=0;
  await load().update(new AbortController().signal,()=>{},async()=>{count++});
  assert.equal(count,0);
});
test('survives denied writes, validates stored copies and isolates different requests',async t=>{
  clock(t);
  const data=store(),run=async storage=>{
    const a=B.open(sites,points,null,null,storage);
    await a.update(new AbortController().signal,()=>{},request(packet()));
    return a.state;
  };
  const tab=await run(()=>{throw Error()});
  assert.match(tab.note,/tab only/);assert.equal(tab.forecast.hours,216);
  const fresh=await run(()=>data);
  const change=structuredClone(fresh.forecast);
  change.data.s0.gust[3]=35;
  const conflict=B.open(sites,points,change,null,()=>data).state.forecast;
  assert.equal(Wind.freshness(conflict,Date.now()).status,'conflict');
  assert(Wind.freshness(conflict,Date.now()).warning);
  assert.equal(B.open(sites.slice(1),points.slice(1),null,null,()=>data).state.forecast,null);
  const broken=JSON.parse(data.getItem(B.key));
  broken.current.batches[1].cells=[];
  data.setItem(B.key,JSON.stringify(broken));
  assert.equal(B.open(sites,points,old,null,()=>data).state.forecast,old);
});
test('a newer download wins, previous issue survives reload, no gap filled by an older run',async t=>{
  clock(t);
  const data=store(),load=()=>B.open(sites,points,old,null,()=>data);
  const a=load(),b=load();
  const refresh=(atlas,t)=>atlas.update(new AbortController().signal,()=>{},request(packet(t)));
  await refresh(a,init);
  Date.now=()=>init+19*H;
  await refresh(a,init+12*H);
  assert.equal(Date.parse(load().state.previous.init),init);
  await b.update(new AbortController().signal,()=>{},async()=>({ok:false}));
  assert.equal(Date.parse(b.state.forecast.init),init+12*H);
  assert(!load().state.forecast.failed);
  Date.now=()=>init+43*H;
  await refresh(a,init+36*H);
  assert.equal(load().state.previous,null);
});
test('a newer file wins, and a previous issue must agree across devices',async t=>{
  clock(t);
  const data=store(),next=engine.validate(packet(init+12*H)),prior=engine.validate(packet());
  const load=f=>B.open(sites,points,next,f,()=>data).state;
  await B.open(sites,points,null,null,()=>data).update(new AbortController().signal,()=>{},request(packet()));
  assert.equal(load(null).forecast,next);
  assert(B.same(load(null).previous,prior));
  assert.equal(load(prior).previous,prior);
  prior.data.s0.gust[2]+=1;
  assert.equal(load(prior).previous,null);
  const saved=JSON.parse(data.getItem(B.key));
  saved.current.batches[1].fetched=init+20*H;
  data.setItem(B.key,JSON.stringify(saved));
  assert.equal(load(null).previous,null);
});
test('timeout pauses new picks even when the response did not arrive',async t=>{
  clock(t);
  const a=B.open(sites,points,old,null,store),controller=new AbortController();
  await a.update(controller.signal,()=>{},async()=>{controller.abort('timeout');throw Error()});
  assert.equal(Wind.freshness(a.state.forecast,Date.now()).status,'failed');
});
test('open clients share warnings, checked groups and recovery without duplicate requests',async t=>{
  clock(t);
  const data=store(),load=()=>B.open(sites,points,old,null,()=>data);
  const a=load(),b=load(),c=load(),other=B.open(sites.slice(1),points.slice(1),null,null,()=>data);
  assert.equal(b.sync(),false);
  await attempt(a,packet(),1);
  assert.equal(b.sync(),true);
  assert.equal(b.state.forecast.failed,true);
  assert.equal(b.sync(),false);
  assert.equal(other.sync(),false);
  assert.deepEqual((await attempt(b)).seen,[1]);
  assert.equal(a.sync(),true);
  assert.equal(a.state.forecast.failed,false);
  assert.match(a.state.note,/another tab/);
  assert.equal(a.state.previous,old);
  assert.deepEqual((await attempt(c)).seen,[]);
  assert(B.same(c.state.forecast,b.state.forecast));
  assert.equal(other.sync(),false);
  assert.equal(other.state.forecast,null);
});
test('an older, missing or corrupt record cannot roll back a newer run or clear a pause',async t=>{
  clock(t);
  const data=store(),load=()=>B.open(sites,points,old,null,()=>data),a=load(),b=load();
  await attempt(a);
  const complete=data.getItem(B.key);
  const invalid=JSON.parse(complete);
  invalid.current.batches[0].cells[0].hourly.wind_speed_10m[3]=null;
  data.setItem(B.key,JSON.stringify(invalid));
  assert.equal(b.sync(),false);
  assert.equal(b.state.forecast,old);
  data.setItem(B.key,complete);
  assert(b.sync());
  Date.now=()=>init+19*H;
  await attempt(a,packet(init+12*H),0);
  assert(b.sync());
  assert(b.state.forecast.failed);
  for(const raw of [complete,'bad',null]){
    data.setItem(B.key,raw);
    assert(!b.sync());
    assert(b.state.forecast.failed);
  }
  await attempt(a,packet(init+12*H));
  assert(b.sync());
  data.setItem(B.key,complete);
  assert(!b.sync());
  assert.equal(Date.parse(b.state.forecast.init),init+12*H);
});
test('simultaneous downloads that disagree pause both tabs until a later run',async t=>{
  clock(t);
  const data=store(),load=()=>B.open(sites,points,old,null,()=>data);
  const a=load(),b=load(),other=packet();
  other.batches[0].cells[0].hourly.wind_speed_10m[13]+=1;
  let start,release;
  const ready=new Promise(resolve=>{start=resolve}),wait=new Promise(resolve=>{release=resolve});
  const reply=request(other);
  const slow=b.update(new AbortController().signal,()=>{},async(...args)=>{
    start();await wait;return reply(...args);
  });
  await ready;
  await attempt(a);
  release();await slow;
  assert(a.sync());
  for(const tab of [a,b,load()])assert.equal(Wind.freshness(tab.state.forecast,Date.now()).status,'conflict');
  Date.now=()=>init+19*H;
  await attempt(a,packet(init+12*H));
  assert(b.sync());
  assert.equal(b.state.previous,null);
  assert.equal(Wind.freshness(b.state.forecast,Date.now()).status,'current');
});
test('a newer local-only forecast survives a shared failure for the following run',async t=>{
  clock(t);
  const data=store(),a=B.open(sites,points,old,null,()=>data);
  const local=B.open(sites,points,old,null,()=>({getItem:data.getItem,setItem(){throw Error()}}));
  await attempt(local);
  Date.now=()=>init+19*H;
  await attempt(a,packet(init+12*H),0);
  assert(local.sync());
  assert.equal(Date.parse(local.state.forecast.init),init);
  assert(local.state.forecast.failed);
  assert(B.same(local.state.forecast,engine.validate(packet())));
});
