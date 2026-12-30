// Real two-batch replay. Route all requests to memory, with the browser itself offline.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {execFileSync}=require('node:child_process');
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
function snapshot(forecast){
  return source.slice(0,start)+JSON.stringify({...catalog,forecast}).replaceAll('<','\\u003c')+
    ';\ndelete layers.previousIssue;'+source.slice(end);
}
const url='https://atlas.invalid/index.html';
async function check(browser,width){
  const touch=width<700,page=await browser.newPage({offline:true,hasTouch:touch,viewport:{width,height:width===320?640:860}});
  const tap=s=>touch?page.tap(s):page.click(s);
  const errors=[];
  page.on('pageerror',()=>errors.push('Script error'));
  page.setDefaultTimeout(6000);
  let html=snapshot(before),count=0,mode='none',resume;
  await page.route('**/*',async route=>{
    const req=route.request();
    if(req.url()===url)return route.fulfill({contentType:'text/html; charset=utf-8',body:html});
    const i=batches.findIndex(b=>b.url===req.url());
    if(i<0||mode==='none'||req.method()!=='GET'||req.headers().referer||req.headers().cookie){
      errors.push('Unexpected request');return route.abort();
    }
    count++;
    if(mode==='cancel'){
      await new Promise(done=>{resume=done});
      return route.abort().catch(()=>{});
    }
    if(mode==='fail'&&i===1)return route.abort();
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
  const download=async how=>{
    mode=how;count=0;
    await tap('#getWeather');
    await page.waitForFunction(()=>$('weatherStop').textContent==='Done');
    assert.equal(count,2);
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
  await show();await download('fail');
  assert.equal(await page.evaluate(()=>outlook.status),'failed');
  await page.reload();
  assert.equal(await page.evaluate(()=>outlook.status),'failed');
  assert.deepEqual(await stored(),original);
  assert.equal(await page.locator('.pick-card').count(),0);
  await show();await download('retry');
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
  await tap('#tripButton');await download('retry');
  assert.equal(await page.evaluate(()=>forecast.init),after.init);
  assert.equal(await page.locator('.pick-card').count(),3);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(width,'offline opening, cancel, interruption, retry, saved plan, conflict and missing forecast passed');
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const w of [320,390,768,1366])await check(browser,w)}
  finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,180),e.stack.split('\n').filter(s=>s.includes('at check(')));process.exitCode=1});
