// Optional offline browser check on a private atlas with at least one reviewed drive.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const {execFileSync}=require('node:child_process');
const {readFileSync}=require('node:fs');
const file=resolve(__dirname,'../data/sites/index.html');

// Optional fixed issue with real drives on either side of the report boundary.
// Only replace weather in the disposable page. Never write to the atlas or cache.
const replay=process.argv.includes('--replay')?JSON.parse(execFileSync('python',[
  '-c','import json,gulf_study; print(json.dumps(gulf_study.inputs()["after"]))'
],{cwd:__dirname,encoding:'utf8',maxBuffer:4*1024*1024})):null;

// Install the archived issue before the page first reads saved decisions, including on reload.
const replayURL='https://atlas.invalid/index.html';
function archivedPage(){
  const html=readFileSync(file,'utf8');
  const start=html.indexOf('{"sites":'),end=html.indexOf('\n',start);
  assert(start>0&&end>start,'Missing embedded catalog');
  const catalog=JSON.parse(html.slice(start,end).trim().replace(/;$/,''));
  const pin=s=>[s.id,s.state,s.lat,s.lon];
  assert(JSON.stringify(catalog.sites.map(pin))===JSON.stringify(replay.sites.map(pin)),
    'Use the matching roster for the road replay');
  catalog.forecast=replay.run;
  return html.slice(0,start)+JSON.stringify(catalog).replaceAll('<','\\u003c')+';'+html.slice(end);
}
const archived=replay?archivedPage():null;

async function check(browser,width){
  const page=await browser.newPage({offline:true,viewport:{width,height:844}});
  const errors=[];
  page.on('pageerror',()=>errors.push('Page error'));
  page.on('request',r=>{if(/^https?:/.test(r.url())&&(!replay||r.url()!==replayURL))errors.push('Network request')});
  page.setDefaultTimeout(5000);
  if(replay){
    await page.route(replayURL,r=>r.fulfill({contentType:'text/html; charset=utf-8',body:archived}));
    await page.addInitScript(t=>{Date.now=()=>t},Date.parse(replay.run.fetched));
  }
  await page.goto(replay?replayURL:pathToFileURL(file).href);
  const reset=()=>page.evaluate(()=>{
    Date.now=()=>Date.parse(forecast.fetched);
    refreshScores();
    render();
    if(outlook.warning)throw Error('Needs a complete issue');
  });
  await reset();
  const fit=async()=>assert.deepEqual(await page.locator('html,#quick,#trip,#tripDialog,#roadBox,#tripContent,.road-report,#driveResult')
    .evaluateAll(ns=>ns.filter(n=>n.clientWidth&&n.scrollWidth>n.clientWidth+1).map(n=>n.id||n.className)),[]);
  const pairs=await page.evaluate(()=>Object.keys(layers.roadNotes||{}).map(k=>k.split('|')));
  assert(pairs.length,'Needs a reviewed road layer');
  for(const [origin,target] of pairs){
    await page.selectOption('#home',origin);
    await page.locator('.stop[data-id="'+target+'"]').click();
    assert(await page.evaluate(([a,b])=>{
      const r=layers.roadNotes[a+'|'+b],panel=$('quick').querySelector('.road-report');
      return panel?.textContent.includes(r.title)&&panel.textContent.includes(r.note)&&
        panel.textContent.includes(home.name);
    },[origin,target]));
    await page.click('#quick .road-report summary');
    await fit();
    await page.selectOption('#home','');
    assert.equal(await page.locator('#quick .road-report').count(),0);
    await page.locator('.stop[data-id="'+target+'"]').click();
  }
  console.log(width,pairs.length,'reviewed directions and origin changes passed');
  const samples=await page.evaluate(()=>{
    const found={};
    for(const s of sites.filter(Planner.eligible)){
      for(const days of [4,5,2,3,6,7]){
        const p=Planner.evaluate(sites,outlook,{origin:s.id,days,scope:'beach_all'});
        if(p.kind!=='move')continue;
        const a=p.alternatives[0],limit=Planner.roadLimit(a);
        if(limit<=Planner.minimumRoad(a))continue;
        const report=layers.roadNotes?.[s.id+'|'+a.id];
        found[report?'yes':'no']??={home:s.id,days:String(days),limit,report};
        if(found.yes&&found.no)return found;
      }
    }
    return found;
  });
  if(!replay&&(!samples.yes||!samples.no)){
    console.log('No paired moves on this issue. Use --replay for saved drive tests.');
    assert.deepEqual(errors,[]);
    await page.close();
    return;
  }
  assert(samples.yes&&samples.no,'Replay needs moves with and without a report');
  const count=()=>page.locator('.road-report').count();
  const saved=()=>page.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  await page.selectOption('#price','beach_all');
  for(const s of [samples.no,samples.yes]){
    await page.selectOption('#home',s.home);
    await page.selectOption('#pickLength',s.days);
    await page.click('#tripButton');
    assert.equal(await count(),Number(!!s.report));
    if(!s.report)await page.click('#closeTrip');
  }
  const {limit,report}=samples.yes;
  assert((await page.innerText('.road-report summary')).includes(report.title));
  await page.focus('.road-report summary');
  await page.keyboard.press('Enter');
  assert((await page.innerText('.road-report')).includes(report.note));
  assert.deepEqual(await page.locator('.road-report a').evaluateAll(ns=>ns.map(n=>n.getAttribute('href'))),report.sources);
  for(const [km,pattern] of [[limit-1,/1 km to spare/],[limit+1,/1 km over/],[limit,/At the limit/]]){
    await page.fill('#roadKm',String(km));
    assert.match(await page.innerText('#roadNote'),pattern);
    assert.equal((await page.innerText('#tripChoice h3')).startsWith('Stay'),km>limit);
    assert.equal(await page.locator('.road-report[open]').count(),1);
    await fit();
  }
  await page.click('#savePlan');
  const original=await saved();
  assert(original&&!original.includes(report.title));
  await page.reload();
  await reset();
  await page.click('#tripButton');
  assert.equal(await count(),1);
  await page.click('.road-report summary');
  for(const [km,pattern] of [[limit-1,/1 km to spare/],[limit,/At the limit/],[limit+1,/1 km over/]]){
    await page.fill('#trialKm',String(km));
    await page.click('#beforeDrive');
    assert.match(await page.innerText('#driveResult'),pattern);
    await fit();
    assert.equal(await saved(),original);
  }
  await page.click('#closeTrip');
  await page.evaluate(()=>{
    const plan=JSON.parse(localStorage.getItem('baja.wind.plans.v1'))[0].plan;
    sites.find(s=>s.id===plan.target).lat+=.01;
  });
  await page.click('#tripButton');
  assert.equal(await count(),0,'A moved destination must lose its old report');
  await page.reload();
  await reset();
  await page.evaluate(()=>{delete layers.roadNotes});
  await page.click('#tripButton');
  assert.equal(await count(),0);
  assert.equal(await saved(),original);
  assert.deepEqual(errors,[]);
  console.log(width,'road reports, keyboard, cutoff, saved trip, trial and unavailable layer passed');
  await page.close();
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const w of [320,390,768,1366])await check(browser,w)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
