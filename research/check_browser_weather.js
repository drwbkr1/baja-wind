// Real two-batch replay. Route all requests to memory, with the browser itself offline.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {execFileSync}=require('node:child_process');
const weather=require('./browser_weather.js');
const source=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const [before,after,batches]=JSON.parse(execFileSync('python',['-c',[
  'import gzip,json,repeat_study as r',
  'd,m=r.inputs()',
  'record=json.load(gzip.open(r.sites.ROOT/"forecasts"/list(m)[-1]))',
  'print(json.dumps([*d["runs"][-2:],record["batches"]]))'
].join('\n')],{cwd:__dirname,encoding:'utf8',maxBuffer:3*1024*1024}));
const start=source.indexOf('{"sites":'),end=source.indexOf('\n',start);
assert(start>0&&end>start);
const catalog=JSON.parse(source.slice(start,end).trim().replace(/;$/,''));

// Replay the fixed original archive. Drop group two once, reopen, then compare
// every series with Python's independent full decode. Never access the network.
async function retryAudit(){
  const [roster,points,runs]=JSON.parse(execFileSync('python',['-c',[
    'import json,gzip,repeat_study as r',
    'from outlook import request_points',
    'd,m=r.inputs()',
    'targets,points,_=request_points(d["sites"])',
    'rows=[{k:s[k] for k in ("id","lat","lon","forecast_point")} for s in d["sites"]]',
    'groups=[[*p,[k for k,v in targets.items() if v==p]] for p in points]',
    'records=[json.loads(gzip.decompress((r.sites.ROOT/"forecasts"/name).read_bytes())) for name in m]',
    'print(json.dumps([rows,groups,[[f,b["batches"]] for f,b in zip(filter(None,d["runs"]),records,strict=True)]]))'
  ].join('\n')],{cwd:__dirname,encoding:'utf8',maxBuffer:32*1024*1024}));
  const rows=['issue_utc,points,reused_points,retry_points,full_bytes,retry_bytes'];
  const original=Date.now;
  try{
    for(const [expected,pair] of runs){
      assert.equal(pair.length,2);
      const bytes=pair.map(b=>Buffer.byteLength(b.body));
      const size=pair.map(b=>JSON.parse(b.body).length);
      const calls=[],memory=new Map();
      const load=()=>weather.open(roster,points,null,null,()=>({
        getItem:key=>memory.get(key)??null,setItem:(key,v)=>memory.set(key,v)
      }));
      let now=Date.parse(pair[0].fetched);
      Date.now=()=>now;
      const request=async url=>{
        const i=pair.findIndex(b=>b.url===url);
        calls.push(i);
        if(calls.length===2)throw Error('Simulated signal loss');
        now=Date.parse(pair[i].fetched);
        return {ok:true,json:async()=>JSON.parse(pair[i].body)};
      };
      const attempt=()=>load().update(new AbortController().signal,()=>{},request);
      await attempt();
      assert.equal(load().state.forecast,null);
      await attempt();
      assert.deepEqual(calls,[0,1,1]);
      const result=load().state.forecast;
      assert.equal(result.init,expected.init);
      assert.equal(result.fetched,expected.fetched);
      assert.ok(weather.same(result,expected));
      const saved=JSON.parse(memory.get(weather.key));
      assert.deepEqual(saved.current.batches.map(b=>b.fetched),pair.map(b=>Date.parse(b.fetched)));
      rows.push([result.init,points.length,...size,bytes[0]+bytes[1],bytes[1]].join(','));
    }
  }finally{Date.now=original}
  return rows.join('\n')+'\n';
}
function snapshot(forecast){
  return source.slice(0,start)+JSON.stringify({...catalog,forecast}).replaceAll('<','\\u003c')+
    ';\ndelete layers.previousIssue;'+source.slice(end);
}
const url='https://atlas.invalid/index.html';
// The three pages share a fresh file origin. Suppress notifications to one page
// so that its Save action is the first opportunity to learn of another tab's update.
async function tabs(browser,width,scenario='retry'){
  const savedFirst=scenario==='saved';
  const context=await browser.newContext({offline:true,viewport:{width,height:820},hasTouch:width<700});
  context.setDefaultTimeout(5000);
  const errors=[],sent=[];
  let missing=scenario!=='direct';
  const local=require('node:url').pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href;
  const planKey='baja.wind.plans.v1';
  const [a,b,late]=await Promise.all([1,2,3].map(()=>context.newPage()));
  await context.route('https://**/*',async route=>{
    const i=batches.findIndex(x=>x.url===route.request().url());
    if(i<0||route.request().frame().page()!==a){errors.push('Unexpected request');return route.abort()}
    sent.push(i);
    const cells=JSON.parse(batches[i].body);
    if(missing)cells[0].hourly.wind_speed_10m.fill(null,73);
    return route.fulfill({body:JSON.stringify(cells),contentType:'application/json',headers:{'Access-Control-Allow-Origin':'*'}});
  });
  for(const p of [a,b,late]){
    p.on('pageerror',e=>errors.push(e.name));
    await p.addInitScript(({clock,delayed})=>{
      Date.now=()=>clock;
      if(delayed){
        for(const name of ['storage','focus','visibilitychange'])
          addEventListener(name,e=>e.stopImmediatePropagation(),true);
      }
    },{clock:Date.parse(after.fetched),delayed:p===late});
    await p.goto(local);
    await p.evaluate(old=>{
      weather=BrowserWeather.open(sites,layers.windPoints,old,null);
      forecast=weather.state.forecast;
      layers.previousIssue=weather.state.previous;
      refreshScores();
    },before);
    assert.equal(await p.evaluate(()=>outlook.status),'due');
  }
  const origin=await a.evaluate(({f,state})=>{
    const latest=Wind.build(f,sites);
    return sites.filter(Planner.eligible).find(s=>{
      const p=Planner.issue(sites,outlook,{origin:s.id,days:5});
      return p.kind==='stay'&&Planner.assess({plan:p,checked:p.init},sites,latest).state===state;
    }).id;
  },{f:after,state:savedFirst?'worse':'held'});
  const update=async()=>{
    await a.click('#guide summary');
    if(!await a.isVisible('#timing'))await a.click('#edition');
    await a.click('#getWeather');
    await a.waitForFunction(()=>$('weatherStop').textContent==='Done');
    await a.click('#weatherStop');
  };
  await a.selectOption('#home',origin);
  for(const p of [b,late]){
    await p.selectOption('#home',origin);
    await p.click('#tripButton');
    await p.waitForSelector('#savePlan');
  }
  const viewport=()=>b.evaluate(()=>[zoom,cx,cy]);
  const originalView=await viewport();
  if(savedFirst){
    await late.close();
    await b.click('#savePlan');
    await a.waitForFunction(()=>$('trip').dataset.state==='held');
    const history=()=>b.evaluate(k=>JSON.parse(localStorage.getItem(k)),planKey);
    const original=await history();
    assert.equal(original.length,1);
    assert.equal(original[0].checked,Date.parse(before.init));
    await update();
    await b.waitForFunction(()=>outlook.status==='failed'&&$('trip').dataset.state==='paused');
    assert.deepEqual(await history(),original);
    missing=false;
    await update();
    await b.waitForSelector('#windReview');
    const current=await history();
    assert.equal(current.length,1);
    assert.deepEqual(current[0].plan,original[0].plan);
    assert.equal(current[0].flag.init,Date.parse(after.init));
    assert.equal(current[0].checked,current[0].flag.init);
    for(const p of [a,b])assert.equal(await p.getAttribute('#trip','data-state'),'worse');
    assert.match(await b.innerText('#windReview'),/First warning/);
    assert.deepEqual(await viewport(),originalView);
    assert.deepEqual(sent,[0,0,1]);
    assert.deepEqual(errors,[]);
    await context.close();
    console.log(width,'paused check then shared warning with saved plan intact passed');
    return;
  }
  await update();
  if(missing){
    await b.waitForFunction(()=>outlook.status==='failed'&&!$('savePlan'));
    assert.equal(await b.locator('.pick-card').count(),0);
    assert.match(await b.innerText('#verdict'),/paused.*missing wind values/);
  }
  assert(await late.isVisible('#savePlan'));
  await late.click('#savePlan');
  assert.equal(await late.evaluate(()=>outlook.status),missing?'failed':'current');
  assert(await late.isHidden('#savePlan'));
  assert.equal(await late.evaluate(k=>localStorage.getItem(k),planKey),null);
  await late.close();
  if(missing){
    missing=false;
    await update();
  }
  await b.waitForSelector('#updatePreview');
  assert.match(await b.innerText('#verdict'),/Wind updated/);
  assert.equal(await b.evaluate(()=>forecast.init),after.init);
  assert.equal(await b.locator('#savePlan').count(),0);
  assert.equal(await b.locator('.pick-card').count(),3);
  assert.deepEqual(await viewport(),originalView);
  assert(await b.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&
    $('tripContent').scrollWidth<=$('tripContent').clientWidth+1));
  await b.click('#updatePreview');
  await b.click('#savePlan');
  const saved=await b.evaluate(k=>JSON.parse(localStorage.getItem(k)),planKey);
  assert.equal(saved.length,1);
  assert.equal(saved[0].plan.init,Date.parse(after.init));
  await a.waitForFunction(()=>$('trip').dataset.state==='held');
  assert.deepEqual(sent,scenario==='direct'?[0,1]:[0,0,1]);
  assert.deepEqual(errors,[]);
  await context.close();
  console.log(width,scenario,'shared file, delayed save and fresh comparison passed');
}
async function fileFailure(browser,width){
  const page=await browser.newPage({offline:true,timezoneId:'Asia/Tokyo',hasTouch:width<700,
    viewport:{width,height:width===320?640:860}});
  const errors=[];
  page.setDefaultTimeout(6000);
  page.on('pageerror',()=>errors.push('Script error'));
  const at='2026-12-29T18:13:48Z',issue=after.init;
  const html=snapshot({...before,failed:true,missingWind:true,failedUpdate:{init:issue,at}});
  await page.route('**/*',route=>{
    if(route.request().url()===url)return route.fulfill({contentType:'text/html; charset=utf-8',body:html});
    errors.push('Unexpected request');return route.abort();
  });
  await page.addInitScript(t=>{Date.now=()=>t},Date.parse(at));
  await page.goto(url);
  const [north,south]=await page.evaluate(()=>['BC','BCS'].map(k=>sites.find(s=>s.state===k&&Planner.eligible(s)).id));
  const details=async(expected,retry)=>{
    await page.click('#tripButton');
    assert.match(await page.innerText('#failedCheck'),expected);
    assert.equal(await page.innerText('#retryHint'),'Suggested retry · '+retry);
    assert.equal(await page.innerText('#downloadTime'),'2026-12-29 16:40 UTC');
    assert.equal(await page.innerText('#newerTime'),'2026-12-29 12:00 UTC');
    assert.equal(await page.innerText('#nextLabel'),'Run to request');
    assert(await page.evaluate(()=>$('timing').scrollWidth<=$('timing').clientWidth+1));
    if(width===320)assert(await page.evaluate(()=>[...document.querySelectorAll('#runTimes div')].every(row=>
      Math.abs(row.firstElementChild.offsetTop-row.lastElementChild.offsetTop)<3)));
    await page.keyboard.press('Escape');
  };
  await details(/File update failed\s+2026-12-29 18:13 UTC/,'2026-12-29 18:24 UTC');
  await page.selectOption('#home',north);
  await details(/Dec 29, 10:13 AM BC \(GMT-8\)/,'Dec 29, 10:24 AM BC (GMT-8)');
  await page.selectOption('#home',south);
  await details(/Dec 29, 11:13 AM BCS \(GMT-7\)/,'Dec 29, 11:24 AM BCS (GMT-7)');
  await page.reload();
  await page.click('#tripButton');
  assert.match(await page.innerText('#failedCheck'),/11:13 AM BCS/);
  await page.focus('#getWeather');
  await page.evaluate(()=>{Date.now=()=>Date.parse('2026-12-29T18:23:59Z');checkClock()});
  assert.match(await page.innerText('#retryHint'),/11:24 AM BCS/);
  await page.evaluate(()=>{Date.now=()=>Date.parse('2026-12-29T18:24:00Z');checkClock()});
  assert.match(await page.innerText('#retryHint'),/Try again when online/);
  assert(await page.evaluate(()=>document.activeElement===$('getWeather')&&outlook.status==='failed'));
  await page.evaluate(()=>{Date.now=()=>Date.parse('2026-12-30T06:00Z');checkClock()});
  assert.equal(await page.textContent('#retryHint'),'');
  assert.equal(await page.innerText('#getWeather'),'Get newer run');
  assert.equal(await page.innerText('#newerTime'),'2026-12-30 00:00 UTC');
  assert.doesNotMatch(await page.innerText('#timing'),/Try again later|recheck saved/);
  assert.match(await page.innerText('#failedCheck'),/Dec 29, 11:13 AM BCS/);
  assert.equal(await page.locator('.pick-card').count(),0);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(width,'file failure, two camp clocks, device abroad, receipt and run rollover passed');
}
async function check(browser,width){
  const touch=width<700,page=await browser.newPage({offline:true,hasTouch:touch,viewport:{width,height:width===320?640:860}});
  const tap=s=>touch?page.tap(s):page.click(s);
  const errors=[];
  page.on('pageerror',()=>errors.push('Script error'));
  page.setDefaultTimeout(6000);
  let html=snapshot(before),sent=[],mode='none',resume;
  await page.route('**/*',async route=>{
    const req=route.request();
    if(req.url()===url)return route.fulfill({contentType:'text/html; charset=utf-8',body:html});
    const i=batches.findIndex(b=>b.url===req.url());
    if(i<0||mode==='none'||req.method()!=='GET'||req.headers().referer||req.headers().cookie){
      errors.push('Unexpected request');return route.abort();
    }
    sent.push(i);
    if(mode==='cancel'){
      await new Promise(done=>{resume=done});
      return route.abort().catch(()=>{});
    }
    if(mode==='fail'&&i===1)return route.abort();
    if(mode==='missing'&&i===0){
      const cells=JSON.parse(batches[i].body);
      for(const c of cells)for(const field of ['wind_speed_10m','wind_direction_10m','wind_gusts_10m'])
        c.hourly[field].fill(null,73);
      return route.fulfill({body:JSON.stringify(cells),contentType:'application/json',headers:{'Access-Control-Allow-Origin':'*'}});
    }
    return route.fulfill({body:batches[i].body,contentType:'application/json',headers:{'Access-Control-Allow-Origin':'*'}});
  });
  const stored=()=>page.evaluate(()=>JSON.parse(localStorage.getItem('baja.wind.plans.v1'))[0]);
  const fits=async()=>assert(await page.evaluate(()=>['html','.menu','#timing','#weatherDialog'].every(k=>{
    const el=document.querySelector(k);
    return el.scrollWidth<=el.clientWidth+1;
  })));
  const show=async()=>{
    if(!await page.isVisible('#edition'))await tap('#guide summary');
    if(!await page.isVisible('#timing'))await tap('#edition');
    await fits();
    assert(await page.isVisible('#getWeather'));
  };
  const download=async(how,expected)=>{
    mode=how;sent=[];
    await tap('#getWeather');
    await page.waitForFunction(()=>$('weatherStop').textContent==='Done');
    assert.deepEqual(sent,expected);
    if(how==='missing'){
      assert.match(await page.innerText('#weatherProgress'),/missing wind values/);
      assert.match(await page.innerText('#resultRetry'),/Suggested retry · Dec 29, (2|3):49 PM BC/);
      await page.evaluate(()=>{Date.now=()=>Date.parse('2026-12-30T06:00Z');checkClock()});
      assert.equal(await page.textContent('#resultRetry'),'');
      assert.match(await page.innerText('#weatherProgress'),/newer run/);
      assert.doesNotMatch(await page.innerText('#weatherProgress'),/missing wind values/);
      assert.deepEqual(sent,expected);
    }else assert.equal(await page.textContent('#resultRetry'),'');
    if(how==='fail')assert.match(await page.innerText('#weatherProgress'),/recheck saved/);
    mode='none';await fits();await tap('#weatherStop');
  };
  await page.addInitScript(t=>{Date.now=()=>t},Date.parse(after.fetched));
  await page.goto(url);
  const id=await page.evaluate(f=>{
    const model=Wind.build(f,sites,Date.parse(f.fetched));
    return sites.filter(Planner.eligible).find(s=>{
      const plan=Planner.issue(sites,outlook,{origin:s.id,days:5,scope:'free'});
      return plan.kind==='stay'&&Planner.assess({plan,checked:plan.init},sites,model,Date.parse(f.fetched)).state==='held';
    })?.id;
  },after);
  assert(id);
  await page.selectOption('#home',id);
  await tap('#tripButton');await tap('#savePlan');await tap('#closeTrip');
  const original=await stored();
  assert.equal(original.checked,Date.parse(before.init));
  await tap('#checkUpdate');
  mode='cancel';await tap('#getWeather');await tap('#weatherStop');
  assert(resume);resume();mode='none';
  assert(await page.evaluate(()=>!localStorage.getItem(BrowserWeather.key)&&outlook.status==='due'));
  await show();await download('missing',[0]);
  assert.equal(await page.evaluate(()=>outlook.status),'old');
  assert.deepEqual(await stored(),original);
  await page.reload();
  assert.equal(await page.evaluate(()=>outlook.status),'failed');
  await tap('#tripButton');
  assert.match(await page.innerText('#planRequest'),/Suggested retry · Dec 29, (2|3):49 PM BC/);
  assert(await page.isEnabled('#planWeather'));
  await page.focus('#planWeather');
  await page.evaluate(()=>{Date.now=()=>Date.parse('2026-12-29T22:49:00Z');checkClock()});
  assert.match(await page.innerText('#planRequest'),/Try again when online/);
  assert(await page.evaluate(()=>document.activeElement===$('planWeather')));
  assert.deepEqual(await stored(),original);
  await tap('#closeTrip');
  await page.reload();
  await show();
  assert.match(await page.innerText('#weatherSource'),/missing wind values/);
  assert.match(await page.innerText('#failedCheck'),/Browser update failed\s+Dec 29, (2|3):38 PM BC/);
  assert.equal(await page.innerText('#getWeather'),'Retry wind update');
  await download('fail',[0,1]);
  assert.equal(await page.evaluate(()=>outlook.status),'failed');
  await page.reload();
  assert.equal(await page.evaluate(()=>outlook.status),'failed');
  assert.deepEqual(await stored(),original);
  assert.equal(await page.locator('.pick-card').count(),0);
  await show();
  assert.match(await page.innerText('#weatherSource'),/recheck saved/);
  assert.equal(await page.textContent('#retryHint'),'');
  await download('retry',[1]);
  assert.equal(await page.textContent('#failedCheck'),'');
  assert.equal(await page.evaluate(()=>JSON.parse(localStorage.getItem(BrowserWeather.key)).pending),undefined);
  const checked=await stored();
  assert.equal(checked.checked,Date.parse(after.init));
  assert.deepEqual(checked.plan,original.plan);
  assert.equal(await page.evaluate(()=>outlook.status),'current');
  assert(await page.evaluate(f=>BrowserWeather.same(forecast,f)&&forecast.init===f.init&&forecast.fetched===f.fetched&&
    layers.previousIssue.init===fileForecast.init&&sites.every(s=>f.data[s.id].km===forecast.data[s.id].km),after));
  await page.reload();
  assert.deepEqual(await stored(),checked);
  assert.equal(await page.evaluate(()=>forecast.init),after.init);
  assert(await page.isHidden('#getWeather'));
  assert.equal(await page.locator('.pick-card').count(),3);
  const conflict=structuredClone(after);
  Object.values(conflict.data)[0].speed[44]+=1;
  html=snapshot(conflict);await page.reload();
  assert.equal(await page.evaluate(()=>outlook.status),'conflict');
  assert.equal(await page.locator('.pick-card').count(),0);
  assert.deepEqual(await stored(),checked);
  await page.evaluate(()=>localStorage.clear());
  html=snapshot(null);await page.reload();
  assert.equal(await page.evaluate(()=>outlook.status),'missing');
  await tap('#tripButton');await download('retry',[0,1]);
  assert.equal(await page.evaluate(()=>forecast.init),after.init);
  assert.equal(await page.locator('.pick-card').count(),3);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(width,'offline opening, cancel, missing wind, resumed group, saved plan, conflict and missing forecast passed');
}
module.exports={before,after,batches,snapshot};
if(require.main===module)(async()=>{
  const audit=await retryAudit();
  if(process.argv.includes('--table')){process.stdout.write(audit);return}
  assert.equal(audit,readFileSync(resolve(__dirname,'summary/weather_retry.csv'),'utf8').replaceAll('\r\n','\n'));
  console.log('All recorded forecast series and both receipt clocks matched after retry');
  const browser=await chromium.launch({headless:true});
  try{
    for(const w of [320,390,768,1366]){
      await fileFailure(browser,w);
      await check(browser,w);
      await tabs(browser,w);
      await tabs(browser,w,'saved');
      if(w===320||w===1366)await tabs(browser,w,'direct');
    }
  }
  finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,180),e.stack.split('\n').filter(s=>/at (check|tabs|update)\(/.test(s)));process.exitCode=1});
