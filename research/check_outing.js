// Fresh storage, simulated clock, no contact with weather services.
'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('playwright-core');
const file=require('node:url').pathToFileURL(require('node:path').resolve(__dirname,'../data/sites/index.html')).href;

async function check(browser,width){
  const touch=width<=740,p=await browser.newPage({offline:true,hasTouch:touch,
    viewport:{width,height:width===320?640:840},timezoneId:'Europe/London'});
  p.setDefaultTimeout(6000);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  const tap=s=>touch?p.tap(s):p.click(s);
  await p.goto(file);
  await p.evaluate(()=>Pins.ready());
  const {a,b,c}=await p.evaluate(()=>{
    const pool=sites.filter(s=>s.state==='BC'&&Planner.eligible(s));
    const a=pool.find(x=>pool.some(s=>s!==x&&Planner.distance(x,s)<100));
    const b=pool.find(s=>s!==a&&Planner.distance(a,s)<100),c=pool.find(s=>s!==a&&s!==b);
    const t=Date.parse('2026-12-31T12:00:00Z'),H=3600000;
    const values=f=>Array.from({length:216},(_,i)=>f((i+4)%24));
    window.sample={hours:216,init:new Date(t).toISOString(),fetched:new Date(t+8*H).toISOString(),data:{}};
    for(const s of sites)sample.data[s.id]={lat:s.lat,lon:s.lon,km:0,direction:values(()=>140),
      speed:values(h=>1.609344*(s===b?(h>=10&&h<15?8:11):(h<13?8:12))),gust:values(()=>20)};
    window.setIssue=(age,flag={})=>{
      Date.now=()=>t+age*H;forecast={...structuredClone(sample),...flag};refreshScores();
    };
    window.selectCamp=id=>{const s=sites.find(x=>x.id===id);choose(s,true);reveal(s)};
    setIssue(9);
    return {a:a.id,b:b.id,c:c.id};
  });
  const show=id=>p.evaluate(id=>selectCamp(id),id);
  const counts=()=>p.locator('#outing [aria-live] td').allTextContents();
  const state=()=>p.evaluate(()=>JSON.stringify([zoom,cx,cy,home.id,Places.starred(),visible.map(s=>s.id),
    picks.map(s=>s.id),localStorage.getItem('baja.wind.plans.v1')]));
  const fits=()=>p.evaluate(()=>['html','#panel','#quick','#outing','#outing select','#outing table']
    .every(s=>[...document.querySelectorAll(s)].every(el=>el.clientWidth+2>=el.scrollWidth)));
  await show(b);
  assert.equal(await p.locator('#outing').count(),0);
  await p.selectOption('#home',a);
  await tap('#tripButton');await tap('#savePlan');
  await p.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  if(await p.isVisible('#tripDialog'))await p.keyboard.press('Escape');
  await tap('#pickRadius');await tap('#starsOnly');
  await show(a);
  assert.equal(await p.locator('#outing').count(),0);
  await tap('.stop[data-id="'+b+'"]');
  assert.equal(await p.locator('#outing[open]').count(),0);
  const before=await state();
  await tap('#outing summary');
  assert.deepEqual(await counts(),['20','20–25','5','4–5']);
  assert.match(await p.innerText('#outing .setup-limit'),/by 2 PM on Jan 1/);
  await tap('#outingRoad summary');
  assert.equal(await p.locator('#outingRoad td').count(),4);
  assert.ok(await fits());
  await p.selectOption('#outingSetup','12');
  await p.selectOption('#outingStart','10');
  assert.deepEqual(await counts(),['20','23','5','4']);
  assert.match(await p.innerText('#outingNote'),/misses the 10 AM/);
  assert.ok(await fits());
  await p.selectOption('#outingStart','12');
  assert.deepEqual(await counts(),['20','23','0','5']);
  assert.equal(await state(),before);
  await p.evaluate(()=>setIssue(10));
  assert.equal(await p.inputValue('#outingSetup'),'12');
  assert.equal(await p.locator('#outing[open]').count(),1);
  assert.equal(await p.locator('#outingRoad[open]').count(),1);
  assert.equal(await state(),before);
  await p.selectOption('#pickLength','date3-2');
  assert.equal(await p.inputValue('#outingSetup'),'');
  assert.equal(await p.locator('#outing[open]').count(),0);
  await tap('#outing summary');
  assert.deepEqual(await counts(),['8','5–10','2','1–2']);
  await p.selectOption('#outingSetup','17');
  await p.selectOption('#outingStart','15');
  assert.deepEqual(await counts(),['8','5','0','0']);
  await p.selectOption('#home',c);
  assert.equal(await p.inputValue('#outingStart'),'');
  await p.selectOption('#home',a);
  await p.selectOption('#pickLength','date2');
  await tap('#outing summary');
  assert.deepEqual(await counts(),['4','0–5','1','0–1']);
  assert.ok(await fits());
  for(const flag of [{failed:true},{conflict:true},{data:{}},{newerFile:Date.parse('2027-01-01T00:00Z')}]){
    await p.evaluate(f=>setIssue(10,f),flag);
    assert.equal(await p.locator('#outing').count(),0);
    assert.equal(await p.locator('#quick > #outingRoad').count(),1);
    if(!await p.locator('#outingRoad').evaluate(el=>el.open))await tap('#outingRoad summary');
    assert.match(await p.innerText('#outingRoad'),/km direct/);
    assert.ok(await fits());
  }
  await p.evaluate(()=>setIssue(25));
  assert.equal(await p.locator('#outing').count(),0);
  assert.equal(await p.locator('#outingRoad[open]').count(),1);
  await p.evaluate(()=>{delete layers.crossings;delete layers.otherRoads;refreshScores()});
  assert.equal(await p.locator('#outingRoad').count(),0);
  await p.evaluate(b=>{
    const data=structuredClone(sample.data);
    data[b].gust.pop();setIssue(10,{data});
  },b);
  assert.equal(await p.locator('#outing').count(),0);
  await p.evaluate(()=>setIssue(10));
  assert.equal(await p.locator('#outing').count(),1);
  assert.match(await p.locator('#outing').textContent(),/Road test unavailable/);
  assert.equal(await p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1')),JSON.parse(before).at(-1));
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'setup, fixed and flexible hours, local dates, saved plan, map and forecast gaps passed');
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
