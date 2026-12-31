// Offline, disposable copies of three original forecast issues. Never touch a user's decisions.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {execFileSync}=require('node:child_process');
const file=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const url='https://atlas.invalid/index.html';
const [roster,...runs]=JSON.parse(execFileSync('python',['-c',
  'import json,gain_hours; s=gain_hours.inputs()[0]; print(json.dumps([s["sites"],*(s["runs"][i] for i in (24,19,6))]))'
],{cwd:__dirname,encoding:'utf8',maxBuffer:6*1024*1024}));
const start=file.indexOf('{"sites":'),end=file.indexOf('\n',start);
assert(start>0&&end>start);
const data=JSON.parse(file.slice(start,end).trim().replace(/;$/,''));
assert(data.sites.length===roster.length&&roster.every((s,i)=>['id','state','lat','lon','coast','review','kind','fee_status']
  .every(k=>s[k]===data.sites[i][k])));
const snapshots=runs.map(forecast=>file.slice(0,start)+JSON.stringify({...data,forecast}).replaceAll('<','\\u003c')+
  ';\ndelete layers.previousIssue;Date.now=()=>'+Date.parse(forecast.fetched)+';'+file.slice(end));

async function check(browser,width,index){
  const delay=index===1;
  const p=await browser.newPage({offline:true,hasTouch:width<=390,viewport:{width,height:810},timezoneId:'Asia/Tokyo'});
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  p.setDefaultTimeout(4000);
  await p.route(url,r=>r.fulfill({contentType:'text/html;charset=utf-8',body:snapshots[index]}));
  await p.goto(url);
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const tap=s=>width<=390?p.tap(s):p.click(s);
  const fit=async()=>assert(await p.locator('html,#tripDialog,.wind-test,.wind-test :is(td,th,.wind-by,.wind-cap)')
    .evaluateAll(els=>els.every(e=>e.scrollWidth<=e.clientWidth+1)));
  const id=await p.evaluate(([wait,i])=>{
    for(const s of sites.filter(Planner.eligible)){
      const plan=Planner.evaluate(sites,outlook,{origin:s.id,days:wait?6:5,scope:'beach_all',wait});
      if(plan.kind!=='move')continue;
      const t=plan.windTest;
      if(i===2?t.split.result==='conditional':t.windier.result==='conditional')return s.id;
    }
  },[delay,index]);
  assert(id);
  await p.selectOption('#home',id);
  await tap('#tripButton');
  if(!await p.isVisible('#planScope'))await tap('#tripOptions summary');
  await p.selectOption('#duration',delay?'date2-5':'5');
  await p.selectOption('#planScope','beach_all');
  const toggle=async(prefix='')=>{
    const b=p.locator(prefix+'.wind-test');
    if(!await b.evaluate(e=>e.open))await tap(prefix+'.wind-test summary');
    await fit();
    return b;
  };
  let box=await toggle();
  if(index===2){
    assert.deepEqual(await box.locator('.wind-by').allTextContents(),['By 2 PM','By 1 PM','By 12 PM']);
    assert.match(await box.innerText(),/Too far even in a straight line/);
    await p.selectOption('#settledBy','13');
    box=await toggle();
    assert.match(await box.innerText(),/Needed by 12 PM/);
    const direct=await p.evaluate(()=>Math.ceil(Planner.evaluate(sites,outlook,
      {origin:document.querySelector('#origin').value,days:5,scope:'beach_all'}).alternatives[0].km));
    const split=b=>b.locator('.wind-scenarios tbody tr').last().locator('td').last();
    await p.fill('#roadKm',String(direct+25));
    assert.match(await split(await toggle()).innerText(),/Too far and setup too late/);
    await p.selectOption('#settledBy','');
    const caps=await split(await toggle()).locator('.wind-cap').allTextContents();
    const limit=parseInt(caps[0],10);
    assert(limit>=direct&&limit<direct+25);
    assert.match(await box.locator('summary').innerText(),/A shorter drive could help/);
    assert.deepEqual(caps,[limit+' km max','By 12 PM']);
    await p.selectOption('#settledBy','12');
    await p.fill('#roadKm',String(limit));
    assert.match(await split(await toggle()).innerText(),/Meets tests/);
    await p.fill('#roadKm',String(limit+1));
    assert.equal(await split(await toggle()).locator('.wind-cap').textContent(),limit+' km max');
    await tap('#savePlan');
    const original=await saved();
    await p.reload();
    await tap('#tripButton');
    assert.equal(await split(await toggle('#originalTrip ')).locator('.wind-cap').textContent(),limit+' km max');
    await p.fill('#trialKm',String(limit));
    await tap('#beforeDrive');
    assert.match(await split(await toggle('#driveResult ')).innerText(),/Meets tests/);
    await p.fill('#trialKm',String(limit+1));
    await tap('#beforeDrive');
    assert.equal(await split(await toggle('#driveResult ')).locator('.wind-cap').textContent(),limit+' km max');
    assert.equal(await saved(),original);
    const old=JSON.parse(original);
    delete old[0].plan.windDistance;
    await p.evaluate(data=>localStorage.setItem('baja.wind.plans.v1',JSON.stringify(data)),old);
    await p.reload();
    await tap('#tripButton');
    const fallback=await toggle('#originalTrip ');
    assert.match(await split(fallback).innerText(),/Daytime gain too small/);
    assert.equal(await fallback.locator('.wind-cap').count(),0);
    assert.equal(await saved(),JSON.stringify(old));
    assert.deepEqual(errors,[]);
    await p.close();
    return;
  }
  const by=delay?'2 PM':'1 PM',date=delay?'Dec 29':'Dec 30';
  assert((await box.locator('summary').innerText()).includes('Set up by '+by));
  assert((await box.innerText()).includes(date));
  for(const hour of [12,delay?14:13,15]){
    await p.selectOption('#settledBy',String(hour));
    box=await toggle();
    const status=box.locator('tr').nth(3);
    assert.equal(await status.locator('.wind-by').textContent(),(hour===15?'Needed by ':'By ')+by);
    assert((await status.innerText()).includes(hour===15?'Too few hours':'Meets tests'));
    assert.equal(await saved(),null);
  }
  await p.selectOption('#settledBy','12');
  await tap('#savePlan');
  const original=await saved();
  await p.reload();
  await tap('#tripButton');
  const kept=await toggle('#originalTrip ');
  assert.deepEqual(await kept.locator('.wind-by').allTextContents(),['By '+by]);
  await p.selectOption('#trialHour','15');
  await tap('#beforeDrive');
  const trial=await toggle('#driveResult ');
  assert.deepEqual(await trial.locator('.wind-by').allTextContents(),['Needed by '+by]);
  assert.match(await trial.innerText(),/\+4\s*h/);
  assert.equal(await saved(),original);
  const old=JSON.parse(original);
  delete old[0].plan.windSetup;
  await p.evaluate(data=>localStorage.setItem('baja.wind.plans.v1',JSON.stringify(data)),old);
  await p.reload();
  await tap('#tripButton');
  const legacy=await toggle('#originalTrip ');
  assert.equal(await legacy.locator('.wind-by').count(),0);
  assert.equal(await legacy.locator('.wind-scenarios tbody tr').count(),4);
  assert.equal(await saved(),JSON.stringify(old));
  assert.deepEqual(errors,[]);
  await p.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    for(const width of [320,390,768,1366]){
      for(let i=0;i<snapshots.length;i++)await check(browser,width,i);
      console.log(width,'setup and road limits, combined failures, trials, offline reload and legacy plans passed');
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
