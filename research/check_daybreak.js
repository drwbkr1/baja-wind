// Local forecast replay and disposable offline browser checks.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js');
const H=3600000;

function replay({sites,runs,trips}){
  const site=id=>sites.find(s=>s.id===id);
  const results=[],models=new Map();
  function model(i,t){
    const k=i+'-'+t;
    if(!models.has(k))models.set(k,W.build(runs[i],sites,t));
    return models.get(k);
  }
  for(const {index,origin,radius,target,dates} of trips){
    const issued=Date.parse(runs[index].fetched);
    const saved=P.issue(sites,model(index,issued),{origin,radius,days:5},issued);
    assert.ok(P.valid(saved)&&saved.kind==='move'&&saved.target===target);
    assert.deepEqual(saved.dates,dates);
    const first=Date.parse(dates[0]+' 00:00 UTC');
    const originCamp=site(origin);
    const now=first+(originCamp.state==='BC'?16:15)*H;
    const clock=W.local(now,originCamp.state);
    assert.equal(clock.date,dates[0]);assert.equal(clock.hour,8);
    const row={index,origin,radius,target,now};
    results.push(row);
    if(now>=Date.parse(runs.at(-1).init)+18*H){row.status='outside';continue}
    const i=runs.findLastIndex(f=>f&&Date.parse(f.fetched)<=now);
    assert.ok(i>=index);
    const latest=model(i,now);
    row.update=i;
    if(latest.warning){row.status='expired';continue}
    if(index===i){row.status='same';continue}
    const entry={plan:saved,checked:saved.init},unchanged=JSON.stringify(entry);
    const audit=P.assess(entry,sites,latest,now);
    assert.ok(['held','worse'].includes(audit.state));
    const check=P.checkMove(audit.entry,sites,latest,now,undefined,originCamp);
    assert.equal(JSON.stringify(entry),unchanged);
    assert.equal(check.state,'remaining');
    assert.equal(check.required,5);
    if(check.review){
      assert.ok(!check.morning&&!check.setups);
      row.status='warning';
      continue;
    }
    assert.ok(check.morning);
    assert.deepEqual(check.first,[9,9]);
    const noon=check.setups.find(t=>t.hour===12);
    const dayOf=[originCamp,site(target)].some(s=>W.local(latest.fetched,s.state).date===dates[0]);
    Object.assign(row,{status:'eligible',dayOf,morning:check.morning,
      original:noon.saved-check.original.stay,net:noon.latest-check.current.stay});
  }
  process.stdout.write(JSON.stringify(results));
}

if(process.argv.includes('--replay')){
  replay(JSON.parse(require('node:fs').readFileSync(0,'utf8')));
} else{
  (async()=>{
    const browser=await require('playwright-core').chromium.launch({headless:true});
    try{for(const width of [320,390,768,1366])await check(browser,width)}
    finally{await browser.close()}
  })().catch(e=>{console.error(e);process.exitCode=1});
}

async function check(browser,width){
  const touch=width<760;
  const page=await browser.newPage({offline:true,hasTouch:touch,timezoneId:'Europe/London',
    viewport:{width,height:width===320?640:840}});
  page.setDefaultTimeout(6000);
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('network')});
  const tap=s=>touch?page.tap(s):page.click(s);
  const saved=()=>page.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const fits=()=>page.evaluate(()=>['html','#tripDialog','#tripContent','#driveResult','#morningCheck']
    .every(s=>[...document.querySelectorAll(s)].every(el=>el.scrollWidth<=el.clientWidth+1)));
  const open=async()=>{
    await tap('#tripButton');
    await tap('#beforeDrive');
  };
  await page.goto(require('node:url').pathToFileURL(require('node:path').resolve(__dirname,'../data/sites/index.html')).href);
  await page.evaluate(()=>Pins.ready());
  await page.evaluate(()=>{
    const key='baja.wind.plans.v1',H=3600000,t=Date.parse('2026-12-31T12:00:00Z');
    const origin=sites.find(s=>s.state==='BC'&&Planner.eligible(s)&&sites.some(b=>b.state==='BCS'&&
      Planner.eligible(b)&&Planner.distance(s,b)<=300));
    const target=sites.find(s=>s.state==='BCS'&&Planner.eligible(s)&&Planner.distance(origin,s)<=300);
    const camps=[origin,target];
    const f=(next,mode)=>{
      const init=t+(next?12*H:0),data={};
      for(const [i,s] of camps.entries()){
        const speed=Array.from({length:216},(_,j)=>{
          const day=Wind.local(init+j*H,s.state).day;
          const mph=!next||mode==='pass'?(i?5:18):mode==='warning'?(i?25:18):
            i?8:Number(day)===2?5:12;
          return mph*1.609344;
        });
        data[s.id]={lat:s.lat,lon:s.lon,km:0,speed,direction:speed.map(()=>270),gust:speed.map(()=>15*1.609344)};
      }
      return {init:new Date(init).toISOString(),fetched:new Date(init+9*H).toISOString(),hours:216,data};
    };
    const issued=t+10*H;
    const plan=Planner.issue(camps,Wind.build(f(false),camps,issued),
      {origin:origin.id,radius:300,scope:'all',days:5},issued);
    if(!Planner.valid(plan)||plan.kind!=='move')throw Error('Need an eligible cross-state move');
    window.ready=(mode)=>{
      localStorage.setItem(key,JSON.stringify([{plan,checked:plan.init}]));
      Date.now=()=>Date.parse('2027-01-01T15:00:00Z');
      forecast=f(true,mode);
      refreshScores();
      window.dispatchEvent(new StorageEvent('storage',{key}));
    };
    window.tick=ms=>{Date.now=()=>Date.parse('2027-01-01T16:00:00Z')+ms;checkClock()};
    ready('short');
  });
  await open();
  const before=await saved();
  const note=await page.innerText('#morningCheck');
  assert.match(note,/Daytime falls short/);
  assert.match(note.replace(/\s/g,' '),/Jan 2 loses 15.0 Daytime points/);
  assert.match(note,/General needs a full day/);
  assert.equal(await page.locator('#trialKm').count(),0);
  await page.selectOption('#readyTime','12');
  assert.match(await page.innerText('#hoursLeft'),/Moving adds 29 comfortable hours/);
  assert.equal(await page.innerText('#morningCheck'),note);
  assert.ok(await fits());
  await page.evaluate(()=>tick(0));
  await tap('#beforeDrive');
  assert.equal(await page.innerText('#morningCheck'),note);
  await page.evaluate(()=>tick(1));
  assert.equal(await page.locator('#morningCheck').count(),0);
  await tap('#beforeDrive');
  assert.match(await page.innerText('#driveResult'),/Hours only/);
  assert.equal(await page.locator('#morningCheck').count(),0);
  assert.equal(await saved(),before);
  await tap('#closeTrip');
  await page.evaluate(()=>ready('pass'));
  await open();
  assert.match(await page.innerText('#morningCheck'),/Daytime checks still pass/);
  assert.ok(await fits());
  await tap('#closeTrip');
  await page.evaluate(()=>ready('warning'));
  await open();
  assert.match(await page.innerText('#driveResult'),/Review the wind warning/);
  assert.equal(await page.locator('#morningCheck,#readyTime').count(),0);
  await page.evaluate(()=>{forecast={...forecast,conflict:true};refreshScores()});
  assert.equal(await page.locator('#morningCheck,#beforeDrive').count(),0);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(width,'cross-state morning, setup, clock expiry, warning and conflict passed');
}
