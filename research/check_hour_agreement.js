// Replay private forecast snapshots offline. Never load a user's browser profile.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js');
const P=require('./planner.js');

function replay({sites,runs}){
  let previous=null;
  const decisions=[];
  for(const [index,run] of runs.entries()){
    const current=run&&W.build(run,sites,Date.parse(run.fetched));
    if(previous&&current){
      for(const site of sites.filter(P.eligible)){
        for(let day=1;day<=5;day++){
          const sample=W.dayAgreement(current,previous,site,day);
          assert.ok(sample&&sample.rows.length===8);
          const {rows,current:single,shared}=sample;
          decisions.push({index,id:site.id,day,rows,single,shared});
        }
      }
    }
    previous=current;
  }
  return decisions;
}
if(process.argv.includes('--replay')){
  process.stdout.write(JSON.stringify(replay(JSON.parse(require('node:fs').readFileSync(0,'utf8')))));
}else{
  (async()=>{
    const browser=await require('playwright-core').chromium.launch({headless:true});
    try{for(const width of [320,390,768,1366])await check(browser,width)}
    finally{await browser.close()}
  })().catch(e=>{console.error(e);process.exitCode=1});
}

async function check(browser,width){
  const touch=width<720;
  const p=await browser.newPage({offline:true,hasTouch:touch,timezoneId:'Asia/Tokyo',
    viewport:{width,height:width===320?640:850}});
  const errors=[];
  p.setDefaultTimeout(5000);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  const tap=s=>touch?p.tap(s):p.click(s);
  const file=require('node:path').resolve(__dirname,'../data/sites/index.html');
  await p.goto(require('node:url').pathToFileURL(file).href);
  const id=await p.evaluate(()=>{
    const H=3600000,init=Date.parse('2026-12-31T12:00Z');
    const t=n=>new Date(init+n*H).toISOString();
    const s=sites.find(s=>s.state==='BC'&&Planner.eligible(s));
    const data={};
    for(const site of sites)data[site.id]={lat:site.lat,lon:site.lon,km:0,direction:Array(216).fill(0),
      speed:Array(216).fill(4*1.609344),gust:Array(216).fill(12*1.609344)};
    forecast={init:t(0),fetched:t(8),hours:216,data};
    window.prior={...structuredClone(forecast),init:t(-12),fetched:t(-5.5)};
    prior.data[s.id].speed.fill(9.01*1.609344,41,44);
    prior.data[s.id].speed.fill(12*1.609344,65,73);
    layers.previousIssue=prior;
    window.jump=h=>{Date.now=()=>init+h*H;refreshScores()};
    jump(8.5);
    return s.id;
  });
  await p.selectOption('#home',id);
  await tap('#tripButton');await tap('#savePlan');
  await p.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  if(await p.isVisible('#tripDialog'))await p.keyboard.press('Escape');
  await tap('#starsOnly');
  const state=()=>p.evaluate(()=>JSON.stringify([zoom,cx,cy,home.id,Places.starred(),
    localStorage.getItem('baja.wind.plans.v1')]));
  const before=await state();
  await p.evaluate(()=>seeMore('wind',1,home));
  const box='#wind .hour-match';
  const fits=()=>p.evaluate(()=>['#siteDialog','#wind','.hour-match','.match-grid','.match-grid button']
    .every(q=>[...document.querySelectorAll(q)].every(e=>e.scrollWidth<=e.clientWidth+1)));
  assert.equal(await p.locator(box+'[open]').count(),0);
  assert.match(await p.innerText(box+' summary'),/12 PM–5 PM in both/);
  await tap(box+' summary');
  assert.match(await p.innerText(box),/Dec 30 at 4 PM and Dec 31 at 4 AM/);
  assert.match(await p.innerText(box),/<80/);
  assert.ok(await fits());
  await tap(box+' [aria-label^="10 AM"]');
  assert.equal(await p.inputValue('#wind .scrub'),'10');
  assert.match(await p.innerText('#wind .readout'),/10 AM.*Score 100/s);
  await p.locator('#wind .scrub').press('ArrowRight');
  assert.match(await p.getAttribute(box+' [aria-pressed=true]','aria-label'),/^11 AM/);
  await tap('#wind [data-view=wind]');
  assert.ok(await p.locator(box+'[open]').count());
  assert.equal(await p.inputValue('#wind .scrub'),'11');
  await tap('#wind [data-day="2"]');
  assert.match(await p.innerText(box),/No shared 2h stretch.*Latest alone offers 9 AM–5 PM/s);
  await tap('#wind [data-day="7"]');
  assert.match(await p.innerText(box),/9 AM–5 PM in both/);
  await tap('#wind [data-day="0"]');
  assert.equal(await p.locator(box+' button').count(),4);
  assert.ok(await fits());
  await p.evaluate(()=>jump(11));
  assert.equal(await p.locator(box).count(),0);
  await p.keyboard.press('Escape');
  assert.equal(await state(),before);
  await p.evaluate(()=>{layers.previousIssue=null;seeMore('wind',1,home)});
  assert.equal(await p.locator(box).count(),0);
  assert.ok(await p.isVisible('#wind .plot'));
  await p.evaluate(()=>{layers.previousIssue=prior;displayWind()});
  assert.equal(await p.locator(box).count(),1);
  await p.evaluate(()=>jump(24));
  assert.equal(await p.locator(box).count(),0);
  assert.ok(await p.isVisible('#wind .wind-warning'));
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'shared hours, ties, chart, saved decision, missing and old runs passed');
}
