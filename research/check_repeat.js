// Optional browser test. Use a fixed pair with agreement and disagreement on real drives.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {execFileSync}=require('node:child_process');
const source=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const sample=JSON.parse(execFileSync('python',['-c',
  'import repeat_study as r,json; s=r.inputs()[0]; print(json.dumps([s["sites"],*s["runs"][4:6]]))'
],{cwd:__dirname,encoding:'utf8',maxBuffer:4*1024*1024}));
const [roster,previous,current]=sample;
function replay(){
  const start=source.indexOf('{"sites":'),end=source.indexOf('\n',start);
  assert(start>0&&end>start);
  const catalog=JSON.parse(source.slice(start,end).trim().replace(/;$/,''));
  // Replay the evidence available then. Only later parking notes and source checks may differ.
  const revised=new Set(['check_url','source_date','checked_on','access_alert','access_notes']);
  assert(catalog.sites.length===roster.length&&catalog.sites.every((s,i)=>
    Object.keys(roster[i]).every(k=>revised.has(k)||s[k]===roster[i][k])),'Expected the matching roster');
  catalog.sites=catalog.sites.map((s,i)=>({...s,...roster[i]}));
  catalog.forecast=current;
  const encode=x=>JSON.stringify(x).replaceAll('<','\\u003c');
  return source.slice(0,start)+encode(catalog)+';\nlayers.previousIssue='+encode(previous)+';'+source.slice(end);
}
const html=replay();
const url='https://atlas.invalid/index.html';

async function check(browser,width){
  const page=await browser.newPage({offline:true,viewport:{width,height:820},hasTouch:width<700});
  const errors=[];
  page.on('pageerror',()=>errors.push('Script error'));
  page.on('request',r=>{if(r.url()!==url)errors.push('External request')});
  page.setDefaultTimeout(5000);
  await page.route(url,r=>r.fulfill({contentType:'text/html; charset=utf-8',body:html}));
  await page.addInitScript(t=>{Date.now=()=>t},Date.parse(current.fetched));
  await page.goto(url);
  const samples=await page.evaluate(()=>{
    const result={};
    const before=Wind.build(layers.previousIssue,sites,Date.parse(layers.previousIssue.fetched));
    for(const s of sites.filter(Planner.eligible)){
      const p=Planner.evaluate(sites,outlook,{origin:s.id,days:5});
      if(p.kind!=='move')continue;
      const q=Planner.repeatDrive(p,outlook,before);
      const a=p.alternatives[0];
      result[q.pass?'both':'one']??={home:s.id,limit:Planner.roadLimit(a),net:q.net};
    }
    return result;
  });
  assert(samples.one&&samples.both);
  const panel=page.locator('.repeat-check');
  const saved=()=>page.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const fit=async()=>assert.deepEqual(await page.locator('html,#tripDialog,#tripContent,.repeat-check,.repeat-check table')
    .evaluateAll(ns=>ns.filter(n=>n.scrollWidth>n.clientWidth+1).map(n=>n.tagName)),[]);
  for(const key of ['one','both']){
    const trial=samples[key];
    await page.selectOption('#home',trial.home);
    await page.click('#tripButton');
    assert.match(await panel.locator('summary').innerText(),key==='one'?/fell short/:/qualified in both/);
    await panel.locator('summary').focus();
    await page.keyboard.press('Enter');
    await fit();
    const rows=panel.locator('table').first().locator('tbody tr');
    assert.equal(await rows.count(),2);
    assert.equal(parseInt(await rows.first().locator('td').last().innerText()),trial.net);
    assert.match(await panel.innerText(),/Dec 19 12:00/);
    assert.match(await panel.innerText(),/Dec 20 00:00/);
    assert.match(await panel.innerText(),/Dec 20 13:59/);
    await page.selectOption('#settledBy','12');
    assert.equal(await page.locator('.repeat-check[open]').count(),1);
    assert.match(await panel.innerText(),/setup by 12 PM/);
    await page.selectOption('#settledBy','');
    await page.fill('#roadKm',String(trial.limit));
    assert.match(await panel.innerText(),/km by road/);
    await fit();
    await page.fill('#roadKm',String(trial.limit+1));
    assert.equal(await panel.count(),0);
    await page.fill('#roadKm','');
    if(key==='one')await page.click('#closeTrip');
  }
  assert.equal(await saved(),null);
  const title=await page.innerText('#tripChoice h3');
  await page.evaluate(()=>{delete layers.previousIssue});
  await page.click('#closeTrip');
  await page.click('#tripButton');
  assert.equal(await panel.count(),0);
  assert.equal(await page.innerText('#tripChoice h3'),title);
  await page.reload();
  await page.click('#tripButton');
  assert.equal(await panel.count(),1);
  await page.click('#savePlan');
  const original=await saved();
  assert(original&&!original.includes('previousIssue')&&!original.includes(previous.init));
  await page.reload();
  await page.click('#tripButton');
  assert.equal(await saved(),original);
  assert.equal(await panel.count(),0);
  await page.click('#closeTrip');
  // A replacement file claiming the same initialization must not use agreement
  // with an older run to bypass the saved decision's conflict check.
  await page.evaluate(()=>{
    const plan=JSON.parse(localStorage.getItem('baja.wind.plans.v1'))[0].plan;
    forecast.data[plan.target].speed.fill(120);
    refreshScores();
  });
  await page.click('#tripButton');
  assert.match(await page.innerText('#tripContent'),/Conflicting scores/);
  assert.equal(await saved(),original);
  assert.equal(await panel.count(),0);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(width,'both earlier outcomes, receipt times, edits, missing run and saved plan passed');
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const w of [320,390,768,1366])await check(browser,w)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
