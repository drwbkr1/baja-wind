// Isolated tabs with the real roster and synthetic forecasts. Never open a user profile.
'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('playwright-core');
const {resolve}=require('node:path');
const {readFileSync}=require('node:fs');
const Planner=require('./planner.js');
const source=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const start=source.indexOf('{"sites":'),end=source.indexOf('\n',start);
assert.ok(start>0&&end>start);
const catalog=JSON.parse(source.slice(start,end).trim().replace(/;$/,''));
const sites=catalog.sites.filter(s=>Planner.eligible(s)&&s.state==='BC');
const origin=sites.find(a=>sites.some(b=>a!==b&&Planner.distance(a,b)<100));
const target=sites.find(s=>s!==origin&&Planner.distance(origin,s)<100);
const third=sites.find(s=>s!==origin&&s!==target);
assert.ok(third);
const url='https://atlas.invalid/index.html',key='baja.wind.plans.v1';
const base=Date.parse('2026-12-29T00:00Z'),H=3600000;
function issue(offset,worse){
  const init=base+offset*H;
  const data={};
  for(const site of catalog.sites){
    const mph=site.id===worse?28:site===target?5:14;
    data[site.id]={lat:site.lat,lon:site.lon,km:0,speed:Array(216).fill(mph*1.609344),
      gust:Array(216).fill(Math.max(15,mph)*1.609344),direction:Array(216).fill(20)};
  }
  // The strongest gust and the first two low scores cross local midnight
  // before any of the saved destination checks begin.
  if(!offset){
    const g=data[target.id];
    g.speed[31]=g.speed[32]=12*1.609344;
    g.gust[31]=35*1.609344;
    g.gust[32]=39*1.609344;
  }
  return {init:new Date(init).toISOString(),fetched:new Date(init+9*H).toISOString(),
    hours:216,data,failed:false};
}
const encode=x=>JSON.stringify(x).replaceAll('<','\\u003c');
const html=source.slice(0,start)+encode({...catalog,forecast:issue(0)})+';\n'+
  'Date.now=()=>'+(base+10*H)+';layers.previousIssue=null;'+source.slice(end);

// Check each candidate's hourly display against the two original score
// series. Include late setups that would remove the reason to move.
function checkTradeoffs(plan,model,counts){
  const initial=Planner.hourTradeoffs(plan),start=Planner.departure(plan);
  const days=id=>model.bySite[id].days;
  const mine=days(plan.home.id),away=days(plan.target);
  for(let hour=9;hour<=17;hour++){
    const options={...plan.options,arrival:{origin:plan.home.id,destination:plan.target,date:plan.dates[start],hour}};
    const chart=Planner.hourTradeoffs({...plan,options});
    assert.equal(chart.rows.length,plan.dates.length-start);
    let added=0,lost=0;
    for(const [i,row] of chart.rows.entries()){
      assert.equal(row.date,plan.dates[i+start]);
      const here=mine.find(d=>d.date===row.date).hours,there=away.find(d=>d.date===row.date).hours;
      const cells=Array.from({length:8},(_,j)=>{
        const h=j+9;
        return Number((i>0||h>=hour)&&there.find(t=>t.hour===h).score>=80)-Number(here.find(t=>t.hour===h).score>=80);
      });
      assert.deepEqual(row.cells,cells);
      assert.equal(row.late,null);
      added+=cells.filter(v=>v===1).length;
      lost+=cells.filter(v=>v===-1).length;
    }
    for(const key of ['early','late'])assert.deepEqual(chart[key],{added,lost});
    if(hour===9)assert.deepEqual(initial.early,chart.early);
    if(hour===17)assert.deepEqual(initial.late,chart.late);
    counts.cases++;
    if(added&&lost)counts.both++;
    if(added===lost&&added>0)counts.equal++;
  }
}

// At the real receipt, replay all 21 complete windows per eligible origin,
// scope and direction. Count distinct ordered routes separately from trials.
function rosterCheck(){
  const {sites,forecast}=catalog;
  const at=Date.parse(forecast.fetched);
  const model=require('./wind.js').build(forecast,sites,at);
  assert.ok(!model.warning,'Expected a complete forecast at receipt');
  const candidates=sites.filter(Planner.eligible),pairs=new Set();
  const totals={stay:0,watch:0,move:0};
  const counts={cases:0,both:0,equal:0};
  for(const origin of candidates)for(const scope of ['free','beach','all']){
    for(const direction of ['north','south','either'])for(let days=2;days<=7;days++){
      for(let delay=0;delay<=days-2;delay++){
        const options={origin:origin.id,radius:100,scope,direction,days,wait:delay<2?!!delay:delay};
        const plan=Planner.issue(sites,model,options,at);
        assert.ok(Object.hasOwn(totals,plan.kind),'No decision on a complete window');
        totals[plan.kind]++;
        if(plan.kind!=='move')continue;
        const entry={plan,checked:plan.init},before=JSON.stringify(entry);
        const review=Planner.assess(entry,sites,model,at);
        const target=sites.find(s=>s.id===plan.target);
        const third=candidates.find(s=>s!==origin&&s!==target);
        assert.ok(target&&third);
        pairs.add(JSON.stringify([origin.id,target.id]));
        checkTradeoffs(plan,model,counts);
        assert.equal(Planner.savedTrip(review,model,at,origin).checkDrive,true);
        for(const camp of [target,third]){
          const trip=Planner.savedTrip(review,model,at,camp);
          assert.equal(trip.location,camp===target?'destination':'elsewhere');
          assert.ok(trip.reference&&!trip.checkDrive);
          if(camp===target){
            const next=plan.baseline[delay].hours.find(h=>h.hour===(delay?9:0)).utc;
            const slots=model.bySite[target.id].days.flatMap(d=>d.hours).filter(h=>h.utc<next);
            assert.equal(trip.early.count,slots.length);
            assert.equal(trip.early.peak.gust,Math.max(...slots.map(h=>h.gust)));
            const pair=slots.find((h,i)=>h.score<80&&slots[i+1]?.score<80);
            assert.equal(trip.early.low?.utc,pair?.utc);
          }else assert.equal(trip.early,null);
        }
        assert.ok(JSON.stringify(review.entry)===before,'Location changed the original record');
      }
    }
  }
  const n=totals.move+totals.stay+totals.watch;
  assert.equal(n,candidates.length*21*9);
  console.log('Roster replay',forecast.init,n,'decisions',totals,'distinct routes',pairs.size);
  assert.equal(counts.cases,9*totals.move);
  console.log('Hours gained and lost',counts);
  if(!pairs.size)console.log('No moves on this run. Use the synthetic browser check for arrival cases.');
}

async function check(browser,width){
  const touch=width<741;
  const context=await browser.newContext({offline:true,viewport:{width,height:width===320?640:850},hasTouch:touch});
  const errors=[];
  await context.route('**/*',route=>{
    if(route.request().url()===url)return route.fulfill({contentType:'text/html',body:html});
    errors.push('Network request');return route.abort();
  });
  const page=async()=>{
    const p=await context.newPage();
    p.on('pageerror',e=>errors.push(e.message));
    p.setDefaultTimeout(5000);
    await p.goto(url);return p;
  };
  const p=await page();
  const tap=s=>touch?p.tap(s):p.click(s);
  const saved=()=>p.evaluate(key=>localStorage.getItem(key),key);
  const state=()=>p.getAttribute('#trip','data-state');
  const fit=()=>p.evaluate(()=>['html','#trip','#tripDialog','#tripContent','#planLocation','#savedTrip'].every(s=>{
    const el=document.querySelector(s);return !el||el.scrollWidth<=el.clientWidth+1;
  }));
  const noDrive=async()=>{
    assert.equal(await p.locator('#beforeDrive,#trialKm,#readyTime,#driveResult,.drive-check').count(),0);
    assert.equal(await p.locator('#originalTrip[open]').count(),0);
    assert.doesNotMatch(await p.innerText('#trip .trip-copy'),/Check drive|Set up by|Check before leaving|Consider moving|Wind favors/);
    assert.ok(await fit());
  };
  await p.selectOption('#home',origin.id);
  await tap('#tripButton');
  await tap('#tripOptions summary');
  await p.selectOption('#planScope','all');
  await p.selectOption('#duration','date2-3');
  await tap('#savePlan');
  const original=await saved();
  const [{plan}]=JSON.parse(original);
  assert.equal(plan.kind,'move');
  assert.equal(plan.target,target.id);
  assert.equal(Planner.departure(plan),1);
  assert.ok(await p.isVisible('#beforeDrive'));
  assert.ok(await p.isHidden('#earlyLink'));
  assert.ok(await fit());
  await tap('#setDestination');
  assert.equal(await p.inputValue('#home'),target.id);
  assert.match(await p.innerText('#tripTitle'),/At saved destination/);
  assert.ok(await p.isVisible('#showTarget.main-action'));
  assert.equal(await p.locator('#replan.main-action').count(),0);
  assert.ok((await p.innerText('#planLocation')).includes(origin.name));
  assert.ok(await p.isHidden('#homeAdvice'));
  assert.equal(await state(),'held');
  assert.match(await p.innerText('#earlyHours'),/Dec 31 at 9\sAM/);
  assert.match(await p.innerText('#earlyHours [data-early=low]'),/Dec 29 at 11\sPM/);
  await noDrive();
  await tap('#originalTrip summary');
  assert.ok((await p.innerText('#savedTrip')).includes(origin.name));
  assert.ok((await p.innerText('#savedTrip')).includes(target.name));
  assert.ok(await fit());
  await tap('#replan');
  assert.equal(await p.inputValue('#origin'),target.id);
  assert.equal(await p.inputValue('#planScope'),'all');
  assert.equal(await p.inputValue('#duration'),'3');
  await tap('#cancelEdit');await noDrive();
  await tap('#closeTrip');
  await p.reload();
  assert.equal(await p.inputValue('#home'),target.id);
  assert.ok(await p.isVisible('#campWind'));
  assert.match(await p.innerText('#tripTitle'),/At saved destination/);
  await p.fill('#q','no matching camp here');
  assert.match(await p.innerText('#earlyLink'),/39 mph.*Dec 30 at 12\sAM/);
  await tap('#earlyLink');
  assert.equal(await p.innerText('#siteName'),target.name);
  assert.equal(await p.getAttribute('#wind [data-day="1"]','aria-pressed'),'true');
  assert.equal(await p.inputValue('#wind .scrub'),'0');
  assert.match(await p.innerText('#wind .readout'),/Gust 39/);
  await tap('#closeSite');await tap('#tripButton');
  await tap('#earlyHours [data-early=low]');
  assert.equal(await p.innerText('#siteName'),target.name);
  assert.equal(await p.getAttribute('#wind [data-day="0"]','aria-pressed'),'true');
  assert.equal(await p.inputValue('#wind .scrub'),'21');
  assert.match(await p.innerText('#wind .readout'),/Gust 35/);
  await tap('#closeSite');
  await tap('#tripButton');await noDrive();await tap('#showTarget');
  assert.equal(await p.innerText('#siteName'),target.name);
  assert.equal(await p.inputValue('#q'),'no matching camp here');
  assert.equal(await p.getAttribute('#wind [data-day="0"]','aria-pressed'),'true');
  await tap('#closeSite');await p.fill('#q','');
  assert.ok(await saved()===original);

  // A different tab changes the current camp while this tab has an open result.
  const peer=await page();
  await tap('#tripButton');
  await peer.selectOption('#home',origin.id);
  await p.waitForSelector('#beforeDrive');
  assert.ok(await p.isHidden('#earlyLink'));
  assert.equal(await p.locator('#earlyHours').count(),0);
  await tap('#beforeDrive');
  assert.ok(await p.isVisible('#driveResult'));
  await peer.selectOption('#home',third.id);
  await p.waitForFunction(id=>$('home').value===id,third.id);
  await noDrive();
  assert.ok(await p.isVisible('#homeAdvice'));
  assert.doesNotMatch(await p.innerText('#tripTitle'),/At saved destination/);
  await tap('#replan');assert.equal(await p.inputValue('#origin'),third.id);
  await tap('#cancelEdit');
  await peer.selectOption('#home','');
  await p.waitForSelector('#beforeDrive');
  // Simulate a click beating delivery of a storage event.
  await p.evaluate(id=>{
    localStorage.setItem(homeKey,id);
    $('beforeDrive').click();
  },target.id);
  await noDrive();
  assert.equal(await p.inputValue('#home'),target.id);
  await peer.close();
  assert.ok(await saved()===original);

  const refresh=async(f,now=base+22*H)=>p.evaluate(({f,now})=>{
    Date.now=()=>now;
    forecast=f;refreshScores();
  },{f,now});
  for(const f of [null,{...issue(0),hours:12},{...issue(0),conflict:true},{...issue(0),failed:true}]){
    await refresh(f);
    await noDrive();
    assert.equal(await state(),'paused');
    assert.ok(await p.isHidden('#earlyLink'));
    assert.match(await p.innerText('#earlyHours'),/unavailable/);
    assert.equal(await p.locator('#earlyHours button').count(),0);
    assert.ok(await p.isVisible('#recoverForecast'));
    assert.equal(await p.locator('#replan').count(),0);
    assert.ok(await saved()===original);
  }
  await refresh(issue(0),base+25*H);
  await noDrive();
  assert.equal(await state(),'paused');
  await refresh(issue(12,origin.id));
  await noDrive();
  assert.equal(await state(),'worse');
  assert.ok(await p.isHidden('#earlyLink'));
  assert.ok(await p.isVisible('#earlyHours [data-early=peak]'));
  assert.ok((await p.innerText('#tripTitle')).includes(origin.name));
  assert.ok((await p.innerText('#windReview')).includes(origin.name));
  const warned=await saved(),[entry]=JSON.parse(warned);
  assert.deepEqual(entry.plan,plan);
  assert.ok(entry.flag);
  await refresh(issue(24,target.id),base+34*H);
  await noDrive();
  assert.ok((await p.innerText('#additionalWind')).includes(target.name));
  assert.ok(await saved()===warned);
  await refresh(issue(48),base+64*H);
  assert.match(await p.innerText('#earlyHours'),/Only this hour/);
  await p.evaluate(now=>{Date.now=()=>now;checkClock()},base+65*H);
  assert.ok(await p.isHidden('#earlyHours'));
  assert.ok(await p.isVisible('#windReview'));
  assert.ok(await saved()===warned);
  await p.evaluate(()=>{home.lat+=.001;refreshScores()});
  await noDrive();
  assert.equal(await state(),'access');
  assert.equal(await p.locator('#setDestination').count(),0);
  assert.ok(await p.isVisible('#windReview'));
  assert.doesNotMatch(await p.innerText('#planLocation'),/Current camp · Saved destination/);
  await refresh(issue(24),plan.reviewAt);
  assert.equal(await state(),'due');
  await noDrive();
  assert.ok(await saved()===warned);
  assert.deepEqual(errors,[]);
  await context.close();
  console.log(width,'arrival, return, third camp, two tabs, original checks, outages and warnings passed');
}
(async()=>{
  if(process.argv.includes('--roster'))return rosterCheck();
  const browser=await chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
