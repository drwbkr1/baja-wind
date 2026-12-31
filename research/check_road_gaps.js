// Exercise genuine archived cases on disposable, offline copies. No user storage.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {execFileSync}=require('node:child_process');
const file=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const url='https://atlas.invalid/index.html';
const [roster,...runs]=JSON.parse(execFileSync('python',['-c',
  'import json,gain_hours; s=gain_hours.inputs()[0]; print(json.dumps([s["sites"],*(s["runs"][i] for i in (27,6,25))]))'
],{cwd:__dirname,encoding:'utf8',maxBuffer:6*1024*1024}));
const start=file.indexOf('{"sites":'),end=file.indexOf('\n',start);
assert(start>0&&end>start);
const data=JSON.parse(file.slice(start,end).trim().replace(/;$/,''));
assert(data.sites.length===roster.length&&roster.every((s,i)=>['id','state','lat','lon','coast','review','kind','fee_status']
  .every(k=>s[k]===data.sites[i][k])));
const snapshots=runs.map(forecast=>file.slice(0,start)+JSON.stringify({...data,forecast}).replaceAll('<','\\u003c')+
  ';\ndelete layers.previousIssue;Date.now=()=>'+Date.parse(forecast.fetched)+';'+file.slice(end));

async function check(browser,width,index){
  const p=await browser.newPage({offline:true,hasTouch:width<=390,viewport:{width,height:820},timezoneId:'Asia/Tokyo'});
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  p.setDefaultTimeout(4500);
  await p.route(url,r=>r.fulfill({contentType:'text/html;charset=utf-8',body:snapshots[index===3?0:index]}));
  await p.goto(url);
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const tap=s=>width<=390?p.tap(s):p.click(s);
  const fit=async()=>assert(await p.locator('html,#tripDialog,.surface-test,.surface-test :is(td,th),.wind-test,.wind-test :is(td,th,.wind-map)')
    .evaluateAll(els=>els.every(e=>e.scrollWidth<=e.clientWidth+1)));
  const scope=index===2?'free':'beach_all';
  const trial=await p.evaluate(([scope,i])=>{
    for(const s of sites.filter(Planner.eligible)){
      const o={origin:s.id,scope,days:5},plan=Planner.evaluate(sites,outlook,o);
      if(plan.kind!=='move')continue;
      const a=plan.alternatives[0],km=Math.ceil(a.km)+25;
      const trip={origin:s.id,destination:a.id,date:plan.dates[0]};
      const match=Planner.evaluate(sites,outlook,{...o,road:{...trip,km,blocked:false},arrival:{...trip,hour:12}});
      const cap=match.kind==='move'&&Planner.windRoads(match)?.split?.km;
      const states=Planner.roadGaps(layers,plan.home,a,Planner.roadLimit(a)).states;
      if(i===2?states[0]==='gap':i===3?states.includes('rounded'):cap)
        return {id:s.id,key:s.id+'|'+a.id,km,cap};
    }
  },[scope,index]);
  assert(trial);
  await p.selectOption('#home',trial.id);
  if(index===2)assert.match(await p.innerText('#tripStatus'),/Check the last stretch/);
  await tap('#tripButton');
  if(!await p.isVisible('#planScope'))await tap('#tripOptions summary');
  await p.selectOption('#duration','5');
  await p.selectOption('#planScope',scope);
  const panel=p.locator('.surface-test');
  const open=async selector=>{
    const box=p.locator(selector);
    if(!await box.evaluate(e=>e.open))await tap(selector+' summary');
    await fit();
    return box;
  };
  await open('.surface-test');
  if(index>=2){
    assert.match(await panel.innerText(),/Over with gaps/);
    if(index===3)assert.match(await panel.innerText(),/Over before rounding/);
    assert.match(await panel.innerText(),/straight lines/);
    assert.equal(await p.inputValue('#roadKm'),'');
    await p.selectOption('#settledBy','12');
    assert(await panel.evaluate(e=>e.open));
  }
  if(index>=2){
    await tap('#savePlan');
    const before=await saved();
    assert(before&&!before.includes('roadGaps')&&!before.includes('INEGI'));
    await p.reload();
    await tap('#tripButton');
    assert.match(await (await open('.surface-test')).innerText(),/Over with gaps/);
    await tap('#closeTrip');
    await p.evaluate(key=>{layers.roadGaps[key][0]=[1,1]},trial.key);
    await tap('#tripButton');
    assert.doesNotMatch(await (await open('.surface-test')).innerText(),/Over with gaps/);
    await tap('#closeTrip');
    await p.evaluate(()=>{delete layers.roadGaps});
    await tap('#tripButton');
    assert.doesNotMatch(await (await open('.surface-test')).innerText(),/Over with gaps|Over before rounding/);
    assert.equal(await saved(),before);
  }else{
    await p.selectOption('#settledBy','12');
    await p.fill('#roadKm',String(trial.km));
    assert.equal(await panel.count(),0);
    const split=box=>box.locator('.wind-scenarios tbody tr').last();
    const wind=await open('.wind-test');
    const wanted=index===0?'Over on map':'Within on map';
    assert.equal(await split(wind).locator('.wind-map').textContent(),wanted);
    assert.match(await wind.innerText(),/INEGI/);
    await tap('#savePlan');
    const before=await saved();
    assert.equal(JSON.parse(before)[0].plan.options.road.km,trial.km);
    assert(!before.includes('roadGaps')&&!before.includes('INEGI'));
    await p.reload();
    await tap('#tripButton');
    const original=await open('#originalTrip .wind-test');
    assert.equal(await split(original).locator('.wind-map').textContent(),wanted);
    await p.fill('#trialKm',String(trial.cap));
    await tap('#beforeDrive');
    const now=await open('#driveResult .wind-test');
    assert.equal(await split(now).locator('.wind-map').count(),0);
    assert.match(await split(now).innerText(),/Meets tests/);
    assert.equal(await saved(),before);
    await tap('#closeTrip');
    await p.evaluate(()=>{delete layers.roadGaps});
    await tap('#tripButton');
    const legacy=await open('#originalTrip .wind-test');
    assert.equal(await legacy.locator('.wind-map').count(),0);
    assert.match(await split(legacy).innerText(),/km max/);
    assert.equal(await saved(),before);
  }
  assert.deepEqual(errors,[]);
  await p.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    for(const width of [320,390,768,1366]){
      for(let i=0;i<=runs.length;i++)await check(browser,width,i);
      console.log(width,'road approaches, rounding, wind limits, offline plans and missing map checks passed');
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
