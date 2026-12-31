// Archived forecasts and reviewed local evidence. No requests or changes to user storage.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {execFileSync}=require('node:child_process');
const source=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const [prior,current,screened]=JSON.parse(execFileSync('python',['-c',
  'import parking_study as r,json; s=r.inputs()[0]; print(json.dumps([s["sites"],s["runs"][9],s["screens"]["area"]]))'
],{cwd:__dirname,encoding:'utf8',maxBuffer:4*1024*1024}));
const start=source.indexOf('{"sites":'),end=source.indexOf('\n',start);
assert(start>0&&end>start);
const catalog=JSON.parse(source.slice(start,end).trim().replace(/;$/,''));
assert.equal(prior.length,catalog.sites.length);
const notes=new Set(['check_url','source_date','checked_on','access_alert','access_notes']);
for(const [i,s] of prior.entries()){
  for(const key of Object.keys(s))if(!notes.has(key))assert.equal(catalog.sites[i][key],s[key]);
}
const alerts=catalog.sites.filter((s,i)=>s.access_alert!==prior[i].access_alert);
assert.equal(alerts.length,4);
assert.ok(screened.every(id=>alerts.some(s=>s.id===id&&s.access_alert)));
const snapshot=rows=>source.slice(0,start)+JSON.stringify({...catalog,sites:rows,forecast:current})
  .replaceAll('<','\\u003c')+';\ndelete layers.previousIssue;'+source.slice(end);
const old=snapshot(prior),now=snapshot(catalog.sites);
const url='https://atlas.invalid/index.html';
async function check(browser,width){
  const touch=width<600;
  const p=await browser.newPage({offline:true,hasTouch:touch,viewport:{width,height:780}});
  const errors=[];
  let html=old;
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  p.setDefaultTimeout(6000);
  await p.route(url,r=>r.fulfill({contentType:'text/html; charset=utf-8',body:html}));
  await p.addInitScript(t=>{Date.now=()=>t},Date.parse(current.fetched));
  await p.goto(url);
  const trial=await p.evaluate(ids=>{
    for(const s of sites.filter(Planner.eligible)){
      const o={origin:s.id,days:5,scope:'beach'};
      const plan=Planner.evaluate(sites,outlook,o);
      if(plan.kind!=='move'||!ids.includes(plan.target))continue;
      const a=plan.alternatives[0];
      const beyond=Planner.evaluate(sites,outlook,{...o,scope:'beach_all'});
      const paid=beyond.alternatives.find(t=>!t.misses.length&&t.fee==='paid');
      return {origin:s.id,first:a.id,paid:paid.id,limit:Planner.roadLimit(a),paidLimit:Planner.roadLimit(paid)};
    }
  },screened);
  assert(trial);
  const partial=await p.evaluate(()=>{
    for(const s of sites.filter(Planner.eligible)){
      const plan=Planner.evaluate(sites,outlook,{origin:s.id,days:5,scope:'beach'});
      if(plan.kind!=='move')continue;
      const a=plan.alternatives[0],min=Planner.minimumRoad(a);
      // A road-only measurement used to skip the gaps to the pins.
      const km=Planner.roadValues(layers,plan.home,a)?.find(v=>Number.isInteger(v)&&v<min);
      if(km!==undefined)return {origin:s.id,min,km};
    }
  });
  assert(partial);
  const tap=sel=>touch?p.tap(sel):p.click(sel);
  const saved=()=>p.evaluate(()=>JSON.parse(localStorage.getItem('baja.wind.plans.v1')));
  const fit=async()=>assert.deepEqual(await p.locator('html,#tripDialog,#tripContent,#roadBox,#paidBackup,.camp-media')
    .evaluateAll(els=>els.filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.id||e.className)),[]);
  const inspectRoads=async destination=>{
    const values=await p.evaluate(k=>layers.roadGaps[k].map(([,m])=>Math.ceil(m/1000)),trial.origin+'|'+destination);
    assert(values.every(Number.isInteger)&&values[1]>100);
    assert.equal(await p.inputValue('#roadKm'),'');
    const panel=p.locator('.surface-test');
    assert.ok((await panel.locator('summary').innerText()).includes(values[1]+' km'));
    await tap('.surface-test>summary');
    assert.match(await panel.innerText(),/straight-line distance/);
    assert.deepEqual(await panel.locator('td b').allTextContents(),values.map(v=>v+' km'));
    assert.deepEqual(await panel.locator('td span').allTextContents(),Array(4).fill('Fits'));
    await fit();
    return values;
  };
  await p.selectOption('#home',trial.origin);
  await tap('#tripButton');
  await tap('#tripOptions summary');
  await p.selectOption('#planScope','beach');
  await p.selectOption('#origin',partial.origin);
  await tap('.surface-test summary');
  assert.match(await p.innerText('.surface-test'),/below the direct distance/);
  await p.fill('#roadKm',String(partial.km));
  assert.equal(await p.getAttribute('#roadKm','aria-invalid'),'true');
  assert.ok((await p.innerText('#roadError')).includes('at least '+partial.min));
  assert.equal(await p.locator('#savePlan').count(),0);
  await p.selectOption('#origin',trial.origin);
  assert.equal(await p.inputValue('#roadKm'),'');
  await tap('#savePlan');
  const issued=(await saved())[0].plan;
  assert.equal(issued.target,trial.first);
  html=now;
  await p.reload();
  assert.equal(await p.getAttribute('#trip','data-state'),'access');
  await tap('#tripButton');
  assert.ok(await p.isVisible('#tripContent .access-update'));
  assert.equal(await p.locator('#tripContent .access-update .access-field details').count(),1);
  assert.deepEqual((await saved())[0].plan,issued);
  await tap('#replan');
  await p.selectOption('#origin',trial.origin);
  assert.equal(await p.inputValue('#planScope'),'beach');
  const freeMap=await inspectRoads(trial.first);
  await p.selectOption('#settledBy','11');
  assert.equal(await p.locator('.surface-test[open]').count(),1);
  assert.ok(await p.isVisible('#roadBox .access-check'));
  await tap('#roadBox .access-check summary');
  await tap('.parking-view>summary');
  await p.locator('.parking-view img').first().evaluate(img=>img.decode());
  await fit();
  await p.fill('#roadKm',String(trial.limit));
  assert.equal(await p.locator('.surface-test').count(),0);
  await p.selectOption('#settledBy','12');
  assert.equal(await p.locator('#paidBackup').count(),0);
  await tap('#skipDrive');
  assert.match(await p.innerText('#tripChoice h3'),/Stay/);
  assert.match(await p.innerText('#paidBackup'),/paid beach/);
  assert.equal(await p.locator('.road-order').count(),0);
  await fit();
  await tap('#paidBackup');
  assert.equal(await p.inputValue('#planScope'),'beach_all');
  assert.equal(await p.locator('.surface-test[open]').count(),0);
  const paidMap=await inspectRoads(trial.paid);
  assert(paidMap[0]>freeMap[0]&&paidMap[1]<freeMap[1]);
  assert.equal(await p.inputValue('#settledBy'),'');
  assert.equal(await p.inputValue('#roadKm'),'');
  assert.equal(await p.isChecked('#skipDrive'),false);
  assert.ok((await p.innerText('#tripChoice h3')).includes(catalog.sites.find(s=>s.id===trial.paid).name));
  await p.fill('#roadKm',String(trial.paidLimit+1));
  assert.match(await p.innerText('#tripChoice h3'),/Stay/);
  await p.fill('#roadKm',String(trial.paidLimit));
  await p.selectOption('#settledBy','10');
  await tap('#backToFree');
  assert.equal(await p.inputValue('#planScope'),'beach');
  assert.equal(await p.inputValue('#settledBy'),'12');
  assert.equal(await p.inputValue('#roadKm'),String(trial.limit));
  assert.equal(await p.isChecked('#skipDrive'),true);
  await tap('#paidBackup');
  assert.equal(await p.inputValue('#roadKm'),String(trial.paidLimit));
  assert.equal(await p.inputValue('#settledBy'),'10');
  await fit();
  assert.deepEqual((await saved())[0].plan,issued);
  await tap('#savePlan');
  const plans=await saved(),paid=plans[0].plan;
  assert.deepEqual(plans[1].plan,issued);
  assert.equal(paid.target,trial.paid);
  assert.equal(paid.options.arrival.hour,10);
  assert.equal(paid.options.road.km,trial.paidLimit);
  assert.deepEqual(paid.dates,issued.dates);
  assert(!/base64|otherRoads|INEGI|road-order/.test(JSON.stringify(plans)));
  await p.reload();
  assert.equal(await p.getAttribute('#trip','data-state'),'held');
  assert.deepEqual((await saved())[0].plan,paid);
  await tap('#tripButton');
  await tap('#replan');
  await p.selectOption('#origin',trial.origin);
  await tap('#tripOptions summary');
  await p.selectOption('#planScope','free');
  await tap('#skipDrive');
  const flip=await p.innerText('#paidBackup .road-order');
  assert(flip.includes('shorter')&&flip.includes(paidMap[1]+' vs '+freeMap[1]+' km'));
  await fit();
  await p.evaluate(()=>{delete layers.otherRoads});
  await tap('#skipDrive');
  assert.equal(await p.locator('.surface-test').count(),0);
  await tap('#skipDrive');
  assert.equal(await p.locator('.road-order').count(),0);
  await tap('#paidBackup');
  assert.equal(await p.inputValue('#planScope'),'all');
  await p.evaluate(()=>{forecast=null;refreshScores()});
  assert.equal(await p.locator('#savePlan,#backToFree,#paidBackup').count(),0);
  assert.deepEqual((await saved())[0].plan,paid);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'parking review, manual veto, switch, return, stale inputs and saved plans passed');
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const width of [390,320,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
