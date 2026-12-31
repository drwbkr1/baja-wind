// Fresh offline profiles only. Use invented pins, simulated forecast receipts and no GPS.
'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('playwright-core');
const {pathToFileURL}=require('node:url');
const {resolve}=require('node:path');
const {execFileSync}=require('node:child_process');
const Log=require('./wind_log.js');
const file=pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href;

async function setup(browser,width,temporary=false){
  const ctx=await browser.newContext({viewport:{width,height:width===320?640:850},hasTouch:width<741,
    offline:true,timezoneId:'Asia/Tokyo',permissions:[]});
  ctx.setDefaultTimeout(9000);
  const errors=[];
  ctx.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  ctx.on('page',page=>{
    page.on('pageerror',e=>errors.push(e.message));
    page.on('dialog',d=>d.accept());
  });
  await ctx.addInitScript(temporary=>{
    if(temporary){
      Object.defineProperty(window,'indexedDB',{value:undefined});
      const put=Storage.prototype.setItem;
      Storage.prototype.setItem=function(k,v){
        if(k.startsWith('baja.wind.checkin.'))throw Error('Full');
        put.call(this,k,v);
      };
    }
    window.start=Date.parse('2026-12-31T00:00Z');
    window.elapsed=15.5;
    window.requests=0;
    Date.now=()=>start+elapsed*3600000;
    window.fetch=async url=>{
      requests++;
      const q=new URL(url).searchParams,init=Date.parse(q.get('run')+'Z');
      const seq=value=>Array(216).fill(value);
      if(+q.get('latitude')!==26.11||+q.get('longitude')!==-112.26)throw Error('Unexpected request');
      return new Response(JSON.stringify({latitude:26.1,longitude:-112.3,utc_offset_seconds:0,
        hourly_units:{wind_speed_10m:'km/h',wind_gusts_10m:'km/h',wind_direction_10m:'°'},
        hourly:{time:seq(0).map((_,i)=>new Date(init+i*3600000).toISOString().slice(0,16)),
          wind_speed_10m:seq(init===start?12:22),wind_direction_10m:seq(340),wind_gusts_10m:seq(37)}}));
    };
  },temporary);
  const page=async()=>{
    const p=await ctx.newPage();
    await p.goto(file);
    await p.evaluate(()=>Pins.ready());
    return p;
  };
  const p=await page();
  const tap=s=>width<741?p.tap(s):p.click(s);
  const visible=s=>p.waitForSelector(s,{state:'visible'});
  const open=async()=>{await tap('#guide > summary');await tap('#openLog')};
  const read=()=>p.evaluate(()=>WindLog.book(()=>localStorage).read().rows);
  const tick=h=>p.evaluate(h=>{elapsed=h;checkClock()},h);
  const finish=async()=>{
    await ctx.close();
    assert.deepEqual(errors,[]);
  };
  return {p,tap,visible,open,read,tick,page,finish};
}

async function create({p,tap,visible}){
  await tap('#myPins');await tap('#pinType');
  for(const [k,v] of Object.entries({name:'Example <b>',lat:'26.113',lon:'-112.259',notes:'No export',
                                      access:'Road note',cost:'Visit terms'}))
    await p.fill('#pinBody [name='+k+']',v);
  await tap('#pinSave');await visible('#pinLog');
  return p.evaluate(()=>Pins.list()[0].id);
}

async function save({tap,visible,p}){
  await tap('#logForm [value=comfortable]');
  await tap('#saveLog');await visible('#logResult');
  assert.match(await p.innerText('#logResult'),/Private pin · Example <b>/);
  assert.ok(await p.evaluate(()=>['logDialog','logResult','logEntries'].every(id=>$(id).scrollWidth<=$(id).clientWidth+1)));
}

async function exported({p,tap}){
  await tap('#logHistory summary');
  const download=p.waitForEvent('download');
  await tap('#logExport');
  const file=await download,bytes=[];
  for await(const chunk of await file.createReadStream())bytes.push(chunk);
  await file.delete();
  const data=JSON.parse(Buffer.concat(bytes));
  assert.equal(data.version,1);
  assert(data.rows.every(Log.valid));
  for(const raw of ['No export','Road note','Visit terms','26.113','26.114','-112.259','verification','photo','camp-'])
    assert(!JSON.stringify(data).includes(raw));
  const program=[
    'import json,sys,checkins',
    'data=json.load(sys.stdin.buffer)',
    'total,rows=checkins.first_reports([data,data])',
    'print(total,len(rows),sum(r["wind"] is not None for r in rows))'
  ].join('\n');
  const counts=execFileSync('python',['-S','-c',program],{cwd:__dirname,input:JSON.stringify(data),encoding:'utf8'});
  return counts.trim();
}

async function exercise(browser,width){
  const env=await setup(browser,width);
  const {p,tap,tick,open,read,visible}=env;
  const home=await p.evaluate(()=>sites.find(Planner.eligible).id);
  await p.selectOption('#home',home);
  const before=()=>p.evaluate(()=>JSON.stringify([home?.id,localStorage.getItem('baja.wind.plans.v1'),
    localStorage.getItem(profileKey),sites.length,prefs]));
  const baseline=await before();
  const id=await create(env);
  await tap('#pinLog');
  assert.equal(await p.inputValue('#logCamp'),id);
  assert(await p.isVisible('#logPinInfo'));
  await p.selectOption('#logReason','calm');
  await save(env);
  const first=(await read())[0];
  assert.equal(first.reason,'calm');
  assert.equal(first.match,'missing');
  assert.equal(first.localHour,8);
  assert.equal(first.camp.precision,'pin');
  assert.equal(await p.evaluate(()=>requests),0);
  await tap('#closeLog');
  await tap('#pinUpdate');await visible('#pinWind .week');
  await tick(15.75);
  await tap('#pinLog');await save(env);
  assert.equal((await read())[0].match,'late');
  await tap('#closeLog');
  await tick(17.5);
  await tap('#pinLog');await save(env);
  const current=(await read())[0];
  assert.equal(current.match,'active');
  assert.equal(current.wind.speedKmh,12);
  assert.equal(current.wind.fromDeg,340);
  await tap('#closeLog');
  await tick(18.25);
  await tap('#pinUpdate');
  await p.waitForFunction(()=>$('pinRun').innerText.includes('2026-12-31 12:00 UTC'));
  await tap('#pinLog');await save(env);
  assert.equal((await read())[0].match,'previous');
  assert.equal((await read())[0].wind.speedKmh,12);
  await tap('#newLog');assert.equal(await p.inputValue('#logCamp'),id);
  await tick(19.25);
  await save(env);
  assert.equal((await read())[0].wind.speedKmh,22);
  assert((await read()).every(r=>r.camp.id===first.camp.id));
  await tap('#closeLog');
  assert.equal(await p.evaluate(()=>Pins.list()[0].verification),null);
  assert.equal(await before(),baseline);
  await tap('#pinEdit');await p.fill('#pinBody [name=lat]','26.114');await tap('#pinSave');
  await visible('#pinLog');
  assert.equal(await p.evaluate(()=>Pins.list()[0].id),id);
  await tap('#pinClose');await open();
  assert.equal(await p.inputValue('#logCamp'),home);
  assert(!await p.isVisible('#logPinInfo'));
  await p.selectOption('#logCamp',id);
  assert(await p.isVisible('#logPinInfo'));
  await tick(19.5);
  await save(env);
  const moved=(await read())[0];
  assert.notEqual(moved.camp.id,first.camp.id);
  assert.equal(moved.match,'missing');
  assert.equal(await p.evaluate(()=>requests),2);
  assert.equal(await exported(env),'6 5 3');
  await tap('#closeLog');
  await tap('#myPins');await tap('[data-saved]');await tap('#pinDelete');
  await visible('#pinExport:disabled');
  await p.reload();await p.evaluate(()=>Pins.ready());await open();
  assert.equal(await p.locator('#logCamp optgroup option[value="'+id+'"]').count(),0);
  assert.equal(await exported(env),'6 5 3');
  assert.equal(await p.locator('#logEntries .log-row').count(),6);
  await env.finish();
  console.log(width,'separate pin forecasts, strict clocks, moves, export and deletion passed');
}

async function concurrent(browser){
  const env=await setup(browser,390);
  const {p,tap,read,visible}=env;
  const id=await create(env);
  await tap('#pinLog');await tap('#logForm [value=tolerable]');
  const peer=await env.page();
  await peer.click('#myPins');await peer.click('[data-saved]');
  await peer.click('#pinEdit');await peer.fill('#pinBody [name=lat]','26.114');
  await peer.click('#pinSave');await peer.waitForSelector('#pinLog');
  await tap('#saveLog');await visible('#logError');
  assert.match(await p.innerText('#logError'),/pin changed/);
  assert.equal((await read()).length,0);
  assert.equal(await p.inputValue('#logCamp'),id);
  await env.finish();
  const temp=await setup(browser,320,true);
  await create(temp);await temp.tap('#pinLog');await save(temp);
  assert.match(await temp.p.innerText('#logStorage'),/tab only/);
  assert.equal(await exported(temp),'1 1 0');
  await temp.finish();
  console.log('Concurrent move and temporary storage passed');
}

// Exercise the private cache binding with the actual embedded forecast series.
// Rebuild the same response locally. No personal pin, observation or request.
async function roster(browser){
  const p=await browser.newPage({offline:true,timezoneId:'Asia/Tokyo'});
  await p.goto(file);
  const {n,data}=await p.evaluate(async()=>{
    const fc=fileForecast,ms=Date.parse(fc.init),when=Date.parse(fc.fetched);
    const first=Math.floor(when/3600000)+1,lead=first-ms/3600000;
    if(!sites.length||fc.failed||when<ms+6*3600000||lead>=24)
      throw Error('Need a usable file with a subsequent hour');
    const rows=[],seen=new Set();
    let j=0;
    for(const s of sites){
      const id='camp-'+(++j).toString(16).padStart(32,'0');
      const pin={id,name:'Mock field camp',precision:'pin',lat:s.lat,lon:s.lon,state:s.state};
      const g=fc.data[s.id],point=FieldPins.rounded(pin),store=new Map();
      const get=()=>BrowserWeather.open([{...pin,forecast_point:'rounded'}],[point],null,null,()=>({
        getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v)}));
      const original=Date.now;
      let requests=0;
      // Start while this run is eligible, finish at the original receipt.
      Date.now=()=>ms+6*3600000;
      try{
        await get().update(new AbortController().signal,()=>{},async url=>{
          const q=new URL(url).searchParams;
          if(Date.parse(q.get('run')+'Z')!==ms||+q.get('latitude')!==point[0]||
              +q.get('longitude')!==point[1]||url.includes(id))
            throw Error('Wrong position');
          Date.now=()=>when;
          requests++;
          return new Response(JSON.stringify({utc_offset_seconds:0,latitude:g.lat,longitude:g.lon,
            hourly_units:{wind_speed_10m:'km/h',wind_direction_10m:'°',wind_gusts_10m:'km/h'},
            hourly:{time:Array.from({length:216},(_,i)=>new Date(ms+i*3600000).toISOString().slice(0,16)),
              wind_speed_10m:g.speed,wind_direction_10m:g.direction,wind_gusts_10m:g.gust}}));
        });
        if(requests!==1)throw Error('Check the simulated receipt');
        const tag=await WindLog.spotId(pin),rec=get().state;
        seen.add(tag);
        for(const [at,match] of [[when,'late'],[first*3600000+900000,'active'],[ms+24*3600000,'old']]){
          const row=WindLog.capture((rows.length+1).toString(16).padStart(32,'0'),pin,'tolerable','unknown',
            at,prefs,rec.forecast,rec.previous,tag);
          if(row.match!==match)throw Error('Wrong match');
          const wind=row.wind;
          if(wind&&(wind.speedKmh!==g.speed[lead]||wind.gustKmh!==g.gust[lead]||
              wind.fromDeg!==g.direction[lead]||wind.cellLat!==g.lat||wind.cellLon!==g.lon||
              Date.parse(wind.fetched)!==when))throw Error('Point or hour changed');
          rows.push(row);
        }
      }finally{Date.now=original}
    }
    if(seen.size!==sites.length)throw Error('Wrong number of pin IDs');
    return {n:sites.length,data:{version:1,rows}};
  });
  assert.equal(data.rows.length,3*n);
  const program=[
    'import sys,json,checkins',
    'd=json.load(sys.stdin.buffer)',
    'n,c,m=checkins.summarize([d,d])',
    'assert m==dict.fromkeys(("late","active","old"),n//3)',
    'print(n,dict(m))'
  ].join('\n');
  const check=execFileSync('python',['-S','-c',program],{cwd:__dirname,input:JSON.stringify(data),encoding:'utf8'});
  console.log('Simulated pin receipts verified by Python',check.trim());
  await p.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    if(process.argv.includes('--roster'))return await roster(browser);
    for(const width of [320,390,768,1366])await exercise(browser,width);
    await concurrent(browser);
  }finally{await browser.close()}
})().catch(e=>{console.error(e.stack.slice(0,750));process.exitCode=1});
