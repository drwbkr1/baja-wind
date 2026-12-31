// Replay a real opposite-coast drive on a disposable offline copy. Never publish pins.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {readFileSync}=require('node:fs');
const {execFileSync}=require('node:child_process');
const src=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const url='https://atlas.invalid/index.html';
const [roster,issue]=JSON.parse(execFileSync('python',['-c',
  'import json,repeat_study as r; d=r.inputs()[0]; print(json.dumps([d["sites"],d["runs"][-1]]))'
],{cwd:__dirname,encoding:'utf8',maxBuffer:4*1024*1024}));
const start=src.indexOf('{"sites":'),end=src.indexOf('\n',start);
assert(start>0&&end>start);
const catalog=JSON.parse(src.slice(start,end).trim().replace(/;$/,''));
assert(catalog.sites.length===roster.length&&roster.every((s,i)=>['id','state','lat','lon','coast','review','kind','fee_status']
  .every(k=>s[k]===catalog.sites[i][k])),'Use matching private roster');
const html=src.slice(0,start)+JSON.stringify({...catalog,forecast:issue}).replaceAll('<','\\u003c')+
  ';\ndelete layers.previousIssue;'+src.slice(end);

async function check(browser,width){
  const touch=width<700,page=await browser.newPage({offline:true,hasTouch:touch,viewport:{width,height:width===320?640:850}});
  const errors=[];
  page.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  page.on('pageerror',()=>errors.push('Page error'));
  page.setDefaultTimeout(6000);
  const tap=s=>touch?page.tap(s):page.click(s);
  const saved=()=>page.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const fit=async()=>assert(await page.evaluate(()=>[...document.querySelectorAll(
    'html,#tripDialog,#roadBox,#tripContent,.surface-test,.surface-test table,.surface-test th,.surface-test td,#driveResult'
  )].every(n=>n.scrollWidth<=n.clientWidth+1)));
  await page.route(url,r=>r.fulfill({contentType:'text/html; charset=utf-8',body:html}));
  await page.addInitScript(t=>{Date.now=()=>t},Date.parse(issue.fetched));
  await page.goto(url);
  const {id,key,limit,values}=await page.evaluate(()=>{
    for(const s of sites.filter(Planner.eligible)){
      const p=Planner.evaluate(sites,outlook,{origin:s.id,days:5});
      if(p.kind!=='move')continue;
      const a=p.alternatives[0],test=Planner.crossingTest(layers.crossings,p.home,a);
      if(test?.primary==='surface')return {id:s.id,key:s.id+'|'+a.id,...test};
    }
    return {};
  });
  assert(id&&values.length===4);
  await page.selectOption('#home',id);
  assert.match(await page.innerText('#tripStatus'),/Road surface matters/);
  await tap('#tripButton');
  const panel=page.locator('.surface-test');
  assert.equal(await panel.count(),1);
  assert.equal(await page.inputValue('#roadKm'),'');
  await panel.locator('summary').focus();await page.keyboard.press('Enter');
  assert.match(await panel.innerText(),/Limiting unpaved roads to the approaches/);
  assert.match(await panel.innerText(),/INEGI/);
  const surfaces=panel.locator('.surface-km');
  const detail=await surfaces.innerText();
  assert.match(detail,/1 km pin radius/);
  assert.match(detail,/no surface listed/);
  assert.equal(await surfaces.locator('tbody tr').count(),3);
  const distanceRows=await page.evaluate(({key,limit})=>{
    const all=layers.surfaces[key],start=all[0];
    const best=all.filter(([mm])=>mm<(limit+1)*1e6).sort((a,b)=>a[1]-b[1])[0];
    return start.flatMap((n,i)=>[n,best[i]]).map(n=>n===0?'0':n<100000?'<0.1':(n/1e6).toFixed(1));
  },{key,limit});
  assert.deepEqual(await surfaces.locator('td').allTextContents(),distanceRows);
  assert.match(await panel.innerText(),/OpenStreetMap/);
  const adjusted=await page.evaluate(k=>layers.roadGaps[k].map(([,m])=>Math.ceil(m/1000)),key);
  assert.deepEqual(await panel.locator('td b').allTextContents(),adjusted.map(x=>x+' km'));
  assert.deepEqual(await panel.locator('td span').allTextContents(),['Fits','Over','Fits','Over']);
  await fit();
  for(const km of [limit+1,limit]){
    await page.fill('#roadKm',String(km));
    assert.equal(await panel.count(),0);
    assert.equal((await page.innerText('#tripChoice h3')).startsWith('Stay'),km>limit);
  }
  await page.fill('#roadKm','');
  assert.equal(await panel.count(),1);
  await tap('#skipDrive');assert.equal(await panel.count(),0);
  await tap('#skipDrive');assert.equal(await panel.count(),1);
  await tap('#driveList summary');
  await tap('#driveList button[data-drive]');
  assert(await page.evaluate(oldKey=>{
    const next=document.querySelector('.drive-row.selected .drive-name')?.innerText;
    const a=sites.find(s=>next?.includes(s.name));
    if(!a||home.id+'|'+a.id===oldKey)return false;
    const k=home.id+'|'+a.id;
    const pair=layers.crossings[k]?.map((x,i)=>x>0?Math.ceil(layers.roadGaps[k][i][1]/1000):x);
    const cells=[...document.querySelectorAll('.surface-test td')].map(n=>n.textContent);
    return pair?pair.every((n,i)=>cells[i]?.includes(typeof n==='number'?n+' km':
      n==='endpoint'?'No pin match':'No link')):!cells.length;
  },key));
  await tap('#closeTrip');await tap('#tripButton');
  assert.equal(await panel.count(),1);
  await tap('#savePlan');
  const original=await saved();
  assert(original&&!original.includes('crossings')&&!original.includes('INEGI'));
  assert.equal(JSON.parse(original)[0].plan.options.road,undefined);
  await page.reload();await tap('#tripButton');
  assert.equal(await panel.count(),1);
  await tap('.surface-test summary');
  assert.match(await panel.innerText(),/Original Daytime cutoff/);
  assert.equal(await surfaces.innerText(),detail);
  assert(!original.includes('surfaces'));
  await tap('#closeTrip');
  // Simulate an apparent reduction entirely replaced by unknown surface.
  await page.evaluate(({key,limit,values})=>{
    layers.surfaces[key]=[[values[0]*1e6,3e6,1e6],[limit*1e6+1,0,5e6]];
  },{key,limit,values});
  await tap('#tripButton');await tap('.surface-test summary');
  assert.match(await surfaces.innerText(),/offsets the entire drop/);
  assert.match(await surfaces.innerText(),/second test fits only after rounding/);
  await fit();
  await tap('#closeTrip');
  await page.evaluate(k=>{layers.surfaces[k].pop()},key);
  await tap('#tripButton');await tap('.surface-test summary');
  assert.match(await surfaces.innerText(),/shortest test includes 3.0 km marked unpaved/);
  assert.equal(await surfaces.locator('table').count(),0);
  assert.equal(await saved(),original);
  await tap('#closeTrip');
  await page.evaluate(k=>{layers.crossings[k]=[0,0,0,0];layers.surfaces[k]=[[0,0,0]]},key);
  await tap('#tripButton');await tap('.surface-test summary');
  assert.match(await surfaces.innerText(),/same road point/);
  assert.doesNotMatch(await panel.innerText(),/Fits|marked unpaved/);
  await fit();await tap('#closeTrip');
  await page.evaluate(({key,values})=>{
    layers.crossings[key]=values;
    layers.surfaces[key]=[[3000,4000,0]];
  },{key,values});
  await tap('#tripButton');await tap('.surface-test summary');
  assert.equal(await surfaces.count(),0);
  assert.equal(await saved(),original);
  await page.evaluate(()=>{delete layers.surfaces});
  await tap('#closeTrip');await tap('#tripButton');await tap('.surface-test summary');
  assert.equal(await surfaces.count(),0);
  assert.equal(await saved(),original);
  for(const km of [limit+1,limit]){
    await page.fill('#trialKm',String(km));await tap('#beforeDrive');
    assert.match(await page.innerText('#driveResult'),km>limit?/1 km over/:/At the limit/);
    assert.equal(await saved(),original);
    await fit();
  }
  await tap('#closeTrip');
  await page.evaluate(key=>{layers.crossings[key]=['endpoint','endpoint',105,'disconnected']},key);
  await tap('#tripButton');await tap('.surface-test summary');
  assert.match(await panel.innerText(),/No pin match/);assert.match(await panel.innerText(),/No link/);
  await fit();await tap('#closeTrip');
  await page.evaluate(()=>{delete layers.crossings});
  await tap('#tripButton');
  assert.equal(await panel.count(),0);
  assert.match(await page.innerText('.detour-note'),/Check the crossing/);
  assert.equal(await saved(),original);
  await page.reload();
  await page.evaluate(key=>{sites.find(s=>s.id===key.split('|')[1]).lat+=.01},key);
  await tap('#tripButton');
  assert.equal(await page.locator('.detour-note').count(),0);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(width,'surface split, distance, alternatives, trials, missing distances and stale endpoints passed');
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,220),e.stack.split('\n').filter(l=>l.includes('at check (')));process.exitCode=1});
