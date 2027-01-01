// Optional browser test. Use a fixed pair with agreement and disagreement on real drives.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {execFileSync}=require('node:child_process');
const source=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const sample=JSON.parse(execFileSync('python',['-c',
  'import repeat_study as r,json; s=r.inputs()[0]; print(json.dumps([s["sites"],*s["runs"][3:6]]))'
],{cwd:__dirname,encoding:'utf8',maxBuffer:4*1024*1024}));
const [roster,older,previous,current]=sample;
function replay(prior=previous,active=current){
  const start=source.indexOf('{"sites":'),end=source.indexOf('\n',start);
  assert(start>0&&end>start);
  const catalog=JSON.parse(source.slice(start,end).trim().replace(/;$/,''));
  // Replay the evidence available then. Only later parking notes and source checks may differ.
  const revised=new Set(['check_url','source_date','checked_on','access_alert','access_notes']);
  assert(catalog.sites.length===roster.length&&catalog.sites.every((s,i)=>
    Object.keys(roster[i]).every(k=>revised.has(k)||s[k]===roster[i][k])),'Expected the matching roster');
  catalog.sites=catalog.sites.map((s,i)=>({...s,...roster[i]}));
  catalog.forecast=active;
  const encode=x=>JSON.stringify(x).replaceAll('<','\\u003c');
  return source.slice(0,start)+encode(catalog)+';\nlayers.previousIssue='+encode(prior)+';'+source.slice(end);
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
    assert.match(await panel.locator('summary').innerText(),key==='one'?/fell short/:/Both forecasts · Wind-based drive limit \d+ km/);
    await panel.locator('summary').focus();
    await page.keyboard.press('Enter');
    await fit();
    assert.match(await panel.innerText(),/Both forecasts use one model\./);
    assert.equal(await panel.locator('summary + small').filter({hasText:'still miss local wind'}).count(),Number(key==='both'));
    const rows=panel.locator('.drive-limits tbody tr');
    assert.equal(await rows.count(),4);
    assert.equal(parseInt((await rows.first().locator('td').first().innerText()).split(' to ').at(-1)),trial.net);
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
// The two forecasts place different limits on the same delayed departure.
async function delayed(browser,width){
  const page=await browser.newPage({offline:true,viewport:{width,height:820},hasTouch:width<700});
  const errors=[];
  page.on('pageerror',()=>errors.push('Script error'));
  page.on('request',r=>{if(r.url()!==url)errors.push('Unexpected network')});
  page.setDefaultTimeout(5000);
  try{
    await page.route(url,r=>r.fulfill({contentType:'text/html; charset=utf-8',body:replay(older,previous)}));
    await page.addInitScript(t=>{Date.now=()=>t},Date.parse(previous.fetched));
    await page.goto(url);
    const trial=await page.evaluate(()=>{
      const earlier=Wind.build(layers.previousIssue,sites,Date.parse(layers.previousIssue.fetched));
      for(const s of sites.filter(Planner.eligible)){
        const p=Planner.evaluate(sites,outlook,{origin:s.id,days:6,wait:true,scope:'beach_all'});
        const t=Planner.driveAgreement(p,outlook,earlier);
        if(t?.shared?.km&&t.shared.km<t.current.km&&t.shared.setup<t.current.setup&&t.current.setup<17){
          const arrival={origin:s.id,destination:p.target,date:p.dates[1],hour:t.shared.setup};
          const q=Planner.evaluate(sites,outlook,{...p.options,arrival});
          const prev=Planner.repeatDrive(q,outlook,earlier);
          const link=s.id+'|'+p.target;
          const layer=[s.coast,p.alternatives[0].coast].sort().join('/')==='Gulf/Pacific'?'crossings':'otherRoads';
          return {home:s.id,link,layer,...t,net:[prev.net,Planner.travel(q.alternatives[0],5,arrival.hour).net]};
        }
      }
    });
    assert(trial);
    const {home,shared:{km,setup},previous:a,current:b}=trial;
    const clock=h=>(h%12||12)+(h<12?' AM':' PM');
    const signed=n=>n>0?'+'+n:String(n).replace('-','−');
    await page.selectOption('#home',home);await page.click('#tripButton');
    await page.selectOption('#duration','date2-5');
    await page.click('#tripOptions summary');await page.selectOption('#planScope','beach_all');
    const panel=page.locator('.repeat-check'),summary=panel.locator('summary');
    const original='Both forecasts · Wind-based drive limit '+km+' km · Set up by '+clock(setup);
    assert.equal(await summary.innerText(),original);
    await summary.click();
    const cells=()=>panel.locator('.drive-limits tbody td').allTextContents();
    const raw=await cells();
    assert.deepEqual(raw.slice(0,2),[a,b].map(x=>signed(x.low)+' to '+signed(x.high)));
    assert.deepEqual(raw.slice(4),[km+' km',b.km+' km',clock(setup),clock(b.setup)]);
    const fit=async()=>assert(await page.evaluate(()=>[...document.querySelectorAll(
      'html,#tripDialog,#tripContent,.repeat-check,.repeat-check table,.repeat-check td,.repeat-check th'
    )].every(n=>n.scrollWidth<=n.clientWidth+1)));
    await fit();
    await page.fill('#roadKm',String(km));await page.selectOption('#settledBy',String(setup));
    assert.match(await summary.innerText(),/Both forecasts/);
    assert.deepEqual((await cells()).slice(0,2),trial.net.map(signed));
    await page.selectOption('#settledBy',String(setup+1));
    assert.equal(await summary.innerText(),'Earlier forecast · Set up by '+clock(setup));
    assert.equal(await panel.locator('summary + small').count(),0);
    await page.fill('#roadKm',String(km+1));
    assert.equal(await summary.innerText(),'Earlier forecast · '+km+' km limit · Set up by '+clock(setup));
    assert.match(await panel.innerText(),/distance and setup time exceed/);
    assert.equal(await page.locator('.repeat-check[open]').count(),1);
    await fit();
    await page.selectOption('#settledBy','');
    assert.equal(await summary.innerText(),'Earlier forecast · '+km+' km limit');
    await page.fill('#roadKm','');assert.deepEqual(await cells(),raw);
    await page.selectOption('#settledBy',String(b.setup+1));assert.equal(await panel.count(),0);
    assert.equal(await page.evaluate(()=>localStorage.getItem('baja.wind.plans.v1')),null);
    // Hold the original forecasts fixed. Change only the optional map evidence.
    const title=await page.innerText('#tripChoice h3');
    const simulate=async values=>{
      await page.evaluate(({layer,link,values})=>{
        layers[layer][link]=values;
        $('settledBy').value='';
        $('settledBy').dispatchEvent(new Event('change'));
      },{layer:trial.layer,link:trial.link,values});
      assert.deepEqual(await cells(),raw);
      assert.equal(await page.inputValue('#roadKm'),'');
      assert.equal(await panel.locator('.wind-limit').textContent(),original);
      await fit();
    };
    await simulate([km-1,km+1,km-1,km+1]);
    const movement=await page.innerText('#tripChoice h3');
    assert.notEqual(movement,title);
    assert.match(await summary.innerText(),/exceeds the earlier limit/);
    if(!(await panel.evaluate(n=>n.open)))await summary.click();
    assert.match(await panel.innerText(),/only the previous/);
    await page.fill('#roadKm',String(km));
    assert.equal(await panel.locator('.repeat-road,.map-caution').count(),0);
    await page.fill('#roadKm','');
    await page.selectOption('#settledBy',String(setup+1));
    assert.equal(await panel.locator('.repeat-road,.map-caution').count(),0);
    await simulate([km,km,km,km]);
    assert.match(await summary.innerText(),/At the limit/);
    await simulate([b.km+4,b.km+6,km-2,km-1]);
    assert.match(await summary.innerText(),/Road tests differ/);
    assert.match(await panel.innerText(),/3 km around each pin/);
    await simulate(['endpoint','endpoint',0,0]);
    assert.match(await summary.innerText(),/uncertain/);
    await simulate(null);
    assert.equal(await panel.locator('.repeat-road,.map-caution').count(),0);
    await simulate([b.km+7,b.km+10,b.km+2,b.km+3]);
    assert.match(await summary.innerText(),/Road tests exceed this limit/);
    assert.match(await page.innerText('#roadNote'),/7 km over the cutoff/);
    assert.equal(await page.innerText('#tripChoice h3'),movement);
    await page.click('#savePlan');
    const saved=await page.evaluate(()=>JSON.parse(localStorage.getItem('baja.wind.plans.v1'))[0].plan);
    assert.equal(saved.kind,'move');
    assert.equal(saved.options.road,undefined);
    assert.doesNotMatch(JSON.stringify(saved),/earlierOnly|repeat-road|map-caution/);
    assert.deepEqual(errors,[]);
    console.log(width,'two setup deadlines, travel ranges, combined limits and over-limit edits passed');
  }finally{await page.close()}
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const w of [320,390,768,1366]){await check(browser,w);await delayed(browser,w)}}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
