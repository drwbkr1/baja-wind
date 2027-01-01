// Isolated offline atlas. Test real markers and simulated changes to the optional layer.
'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('playwright-core');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const file=resolve(__dirname,'../data/sites/index.html');
const url=pathToFileURL(file).href;
const payload=JSON.parse(readFileSync(file,'utf8').match(/(\{"sites":.*\});\r?\n/)[1]);
assert(!Object.hasOwn(payload.stations,'STA_ROSALIA_SEM'));
assert(!payload.sites.some(s=>s.nearest_recent==='STA_ROSALIA_SEM'));

async function check(browser,width){
 const errors=[],touch=width<400;
 const p=await browser.newPage({viewport:{width,height:780},hasTouch:touch,offline:true});
 p.setDefaultTimeout(7000);
 p.on('pageerror',e=>errors.push(e.message));
 p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
 // A collection can update the station layer after the forecast was received.
 await p.addInitScript(t=>{Date.now=()=>t},
   Math.max(Date.parse(payload.forecast.fetched),Date.parse(payload.asof+'Z')));
 await p.goto(url);
 const tap=s=>touch?p.tap(s):p.click(s);
 const plan=()=>p.evaluate(()=>JSON.stringify([localStorage,picks.map(s=>s.id),home?.id,$('tripStatus').innerText]));
 await p.selectOption('#home',await p.evaluate(()=>sites.find(Planner.eligible).id));
 await p.selectOption('#pickLength','5');
 if(payload.forecast.failed){
  // The installed atlas still shows stations when a partial update pauses new plans.
  assert(await p.evaluate(()=>outlook.warning&&!picks.length&&!$('savePlan')&&
    !localStorage.getItem('baja.wind.plans.v1')&&!!$('tripStatus').innerText));
 }else{
  for(const id of ['#tripButton','#savePlan','#closeTrip'])await tap(id);
  assert(await p.evaluate(()=>!!localStorage.getItem('baja.wind.plans.v1')));
 }
 const saved=await plan();
 await tap('#starsOnly');
 const index=await p.evaluate(()=>[...document.querySelectorAll('#list .stop')]
  .findIndex(node=>visible.some(s=>s.id===node.dataset.id&&s.nearest_recent&&FieldGuide.find('camp',s.id))));
 assert(index>=0);
 const row=p.locator('#list .stop').nth(index);
 if(touch)await row.tap();else await row.click();
 await tap('#seeMore');
 const card=p.locator('.station-info');
 assert(!await card.evaluate(x=>x.open));
 await tap('.station-info summary');
 assert.equal(await p.getAttribute('#starsOnly','aria-pressed'),'true');
 const first=card.locator('button').first();
 assert.match(await first.innerText(),/Turn off Starred only/);
 assert(!await p.isVisible('#stationTimes'));
 const clock=card.locator('[aria-controls=stationTimes]');
 if(touch)await clock.tap();
 else{await clock.focus();await p.keyboard.press('Enter')}
 assert.equal(await clock.getAttribute('aria-expanded'),'true');
 const times=await p.evaluate(()=>{
  const station=stations[detailSite.nearest_recent];
  return [station.report_utc,station.receipt_utc,asof].map(t=>t.slice(0,16).replace('T',' ')+' UTC');
 });
 assert.deepEqual(await p.locator('#stationTimes span').allTextContents(),times);
 await p.evaluate(()=>displayWind());
 assert(await p.isVisible('#stationTimes'));
 assert(await card.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
 if(touch)await first.tap();else await first.click();
 assert.equal(await p.getAttribute('#starsOnly','aria-pressed'),'false');
 assert.equal(await p.locator('#geo .nearest-mark').count(),1);
 assert.equal(await p.locator('#geo title[data-station]').count(),Object.keys(payload.stations).length);
 assert(await p.evaluate(()=>stationFocus===selected&&$('wx').checked));
 assert.equal(await plan(),saved);
 const count=await p.evaluate(()=>{
  seeMore('wind',0,selected);
  let checked=0;
  const el=$('wind');
  const read=()=>el.querySelector('.station-info');
  for(const [key,s] of Object.entries(stations)){
   const warning=stationCaution(key);
   const marker=[...document.querySelectorAll('#geo title[data-station]')].find(t=>t.dataset.station===key);
   if(!marker||!marker.textContent.includes(warning))throw Error('Map tooltip');
   if(Boolean(warning)!==Boolean(s.siting&&!s.siting.includes('pass')))throw Error('Siting caution');
   if(key==='SN_FELIPE_SEMAR'&&!warning.includes('location uncertain'))throw Error('Location evidence');
  }
  for(const site of sites){
   const key=site.nearest_recent,s=stations[key];
   if(!s)continue;
   detailSite=site;
   el.replaceChildren();
   stationInfo(el,true,true);
   const node=read(),caution=node.querySelector('.siting');
   if((caution?.innerText||'')!==stationCaution(key))throw Error('Wrong site');
   const review=site.station_review==='rosalia';
   if(review!==!!node.querySelector('.station-review')||
      review!==node.innerText.includes('Nearest mapped station'))throw Error('Wrong station explanation');
   if(review&&!node.innerText.includes('32 km apart'))throw Error('Missing position conflict');
   if(!node.clientWidth||node.scrollWidth>node.clientWidth+1)throw Error('Hidden or overflowing card');
   if(!node.innerText.includes('Show on map'))throw Error('Unexpected exit action');
   checked++;
  }
  const key=detailSite.nearest_recent,s=stations[key];
  function refresh(){el.replaceChildren();stationInfo(el,true,true);return read()}
  const before=JSON.stringify(Planner.evaluate(sites,outlook,{origin:home.id,days:5}));
  s.siting=['inland','elevation'];
  if(!refresh().innerText.includes('10 km inland'))throw Error('Inland');
  s.siting=['elevation','mismatch'];
  if(!refresh().innerText.includes('0–100 m'))throw Error('Elevation');
  s.siting=['mismatch'];
  if(!refresh().innerText.includes('25 m'))throw Error('Elevation mismatch');
  s.siting=['island'];
  if(!refresh().innerText.includes('an island'))throw Error('Island');
  s.siting=['water_edge'];
  if(!refresh().innerText.includes('waterline'))throw Error('Coast');
  s.siting=['<img>'];
  if(refresh().querySelector('img,.siting'))throw Error('Unknown flag');
  delete s.siting;
  s.init='2026-01-01T00:00:00Z';
  if(!refresh().innerText.includes('Model point comparison unavailable'))throw Error('Old grid');
  Date.now=()=>Date.parse(asof+'Z')+86400000;
  if(!refresh().innerText.includes('Archived'))throw Error('Old reading');
  s.report_utc='unknown';
  if(refresh().querySelector('.timestamps')||!read().innerText.includes('Time unavailable'))throw Error('Invalid clock');
  delete stations[key];
  if(refresh())throw Error('Missing station');
  detailSite={...detailSite,station_review:'rosalia'};
  if(refresh()||!el.innerText.includes('No other station')||el.querySelector('button'))
    throw Error('Station unavailable fallback');
  if(before!==JSON.stringify(Planner.evaluate(sites,outlook,{origin:home.id,days:5})))throw Error('Decision changed');
  $('siteDialog').close();
  return checked;
 });
 assert.equal(count,payload.sites.length);
 assert.equal(await plan(),saved);
 assert.deepEqual(errors,[]);
 console.log(width,count,'cards, map, stars, timestamps, siting, damaged layer and',
   payload.forecast.failed?'paused recommendations passed':'saved plan passed');
 await p.close();
}

(async()=>{
 const browser=await chromium.launch({headless:true});
 try{for(const width of [320,390,768,1366])await check(browser,width)}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
