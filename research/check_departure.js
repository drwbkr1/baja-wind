// Offline departure-day interaction with synthetic wind in a fresh browser context.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');

async function check(browser,width){
  const p=await browser.newPage({offline:true,hasTouch:width<=390,timezoneId:'Asia/Tokyo',
    viewport:{width,height:width===320?640:840}});
  p.setDefaultTimeout(4000);
  const errors=[];
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  p.on('pageerror',e=>errors.push(e.message));
  // Start on the scenario clock before the atlas records a file receipt.
  // Otherwise crossing the real file time can supersede the simulated run.
  await p.addInitScript(()=>{Date.now=()=>Date.parse('2026-12-29T10:00Z')});
  await p.goto(pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href);
  await p.evaluate(()=>Pins.ready());
  const key='baja.wind.plans.v1';
  const saved=()=>p.evaluate(key=>localStorage.getItem(key),key);
  const fit=async()=>assert(await p.locator('html,#tripDialog,#tripContent,.drive-check,#driveResult,#remainingTable,#gainChange,.gain-hours,.gain-hours table,.outing-update,.outing-update :is(label,select,table,td,th)')
    .evaluateAll(nodes=>nodes.every(n=>n.scrollWidth<=n.clientWidth+1)));
  const setup=async mode=>p.evaluate(({key,mode})=>{
    const H=3600000,init=Date.parse('2026-12-29T00:00Z');
    const bc=sites.filter(s=>Planner.eligible(s)&&s.state==='BC');
    const a=bc.find(s=>bc.some(t=>s!==t&&Planner.distance(s,t)<300));
    const b=bc.find(s=>s!==a&&Planner.distance(a,s)<300);
    const issue=(offset,worse=false)=>{
      const time=init+offset*H;
      const data={};
      for(const [i,site] of [a,b].entries()){
        const speed=Array.from({length:216},(_,j)=>{
          const t=time+j*H;
          if(mode==='cancel'){
            const from=init+(offset?91:89)*H;
            return (i===1||t>=from&&t<from+2*H?7:14)*1.609344;
          }
          const good=t>=init+92*H&&t<init+95*H; // Friday noon to 3 PM in BC
          // The original site improves enough to fail the Daytime gain test
          // without adding an 80+ hour or triggering a destination warning.
          if(mode==='early'&&offset&&i===0)return 11.5*1.609344;
          return (i===0?14:worse?25:offset===0||good?7:10)*1.609344;
        });
        data[site.id]={lat:30+i,lon:-115,speed,gust:speed.map(x=>Math.max(x,15*1.609344)),
          direction:speed.map(()=>0)};
      }
      return {init:new Date(time).toISOString(),fetched:new Date(time+10*H).toISOString(),
        hours:216,data,failed:false};
    };
    const start=init+10*H,now=init+(mode==='cancel'?90.5:mode==='early'?88:89.5)*H;
    const opening=Wind.build(issue(0),[a,b],start);
    const options={origin:a.id,radius:300,scope:'all',days:5,wait:2};
    if(mode==='timed')options.arrival={origin:a.id,destination:b.id,date:'Jan 1, 2027',hour:12};
    const plan=Planner.issue([a,b],opening,options,start);
    if(plan.kind!=='move'||!Planner.valid(plan))throw Error('Need an eligible pair in BC');
    Date.now=()=>now;
    forecast=issue(72,mode==='warning');
    localStorage.setItem(key,JSON.stringify([{plan,checked:plan.init}]));
    refreshScores();
    window.dispatchEvent(new StorageEvent('storage',{key}));
  },{key,mode});
  const advance=hour=>p.evaluate(hour=>{
    Date.now=()=>Date.parse('2027-01-01T00:00Z')+hour*3600000;
    checkClock();
  },hour);
  const brief=p.locator('#travelHours');
  const compareForecasts=()=>p.locator('#driveResult').getByText('Compare forecasts',{exact:true}).click();
  const quiet=async()=>{
    assert(!await brief.isVisible());
    assert.equal(await brief.textContent(),'');
    assert.equal(await brief.getAttribute('data-check'),null);
  };
  await quiet();
  await setup('early');
  assert.equal(await brief.getAttribute('data-check'),'daytime');
  await brief.click();
  assert.match(await p.innerText('#morningCheck'),/Daytime falls short/);
  await p.click('#closeTrip');
  const early=await saved();
  await advance(17);
  assert.equal(await brief.getAttribute('data-check'),'daytime');
  await advance(17.00001);
  assert.equal(await brief.getAttribute('data-check'),'replay');
  assert.match(await brief.innerText(),/Daytime fell short.*9 AM replay/);
  await brief.click();
  assert(await p.evaluate(()=>$('readyTime').getBoundingClientRect().bottom<=$('tripDialog').getBoundingClientRect().bottom&&
    $('beforeDrive').getBoundingClientRect().top>=document.querySelector('.trip-bar').getBoundingClientRect().bottom));
  await p.click('#daytimeReplay summary');
  assert.match(await p.innerText('#daytimeReplay'),/9 AM at both camps/);
  assert.match(await p.innerText('#hoursLeft'),/For hours alone/);
  await p.click('#closeTrip');
  await advance(20.01);
  assert.equal(await brief.getAttribute('data-check'),'short');
  assert.match(await brief.innerText(),/2 of 3.*also fell short/);
  assert.doesNotMatch(await p.innerText('#tripStatus'),/Hours only/);
  assert(await saved()===early);
  await setup('unknown');
  const original=await saved();
  const {home,target}=JSON.parse(original)[0].plan;
  await p.selectOption('#home',home.id);
  assert.match(await p.innerText('#tripTitle'),/Saved drive|Check saved drive/);
  assert.doesNotMatch(await p.innerText('#tripStatus'),/through Dec 31|Original setup/);
  assert.equal(await brief.getAttribute('data-check'),'conditional');
  assert.match(await brief.innerText(),/Set up by noon .*Destination time\s+For 3 extra comfortable hours through Jan 3/);
  if(width<=390)await brief.tap();
  else {await brief.focus();await p.keyboard.press('Enter')}
  assert.match(await p.innerText('#hoursLeft'),/set up by noon/);
  assert(await p.evaluate(()=>document.activeElement===$('beforeDrive')&&
    $('beforeDrive').getBoundingClientRect().top>=document.querySelector('.trip-bar').getBoundingClientRect().bottom));
  await p.click('#closeTrip');
  await p.selectOption('#home',target);
  await quiet();
  assert.match(await p.innerText('#tripTitle'),/At saved destination/);
  await p.selectOption('#home',home.id);
  assert(await brief.isVisible());
  await advance(20);
  assert.match(await brief.innerText(),/Set up by noon/);
  await advance(20.00001);
  assert.equal(await brief.getAttribute('data-check'),'short');
  assert.match(await brief.innerText(),/Too few extra hours left\s+At best, moving adds 2 of 3 hours needed/);
  assert.doesNotMatch(await p.innerText('#tripTitle'),/Wind favors|Consider moving/);
  await brief.click();
  assert.match(await p.innerText('#hoursLeft'),/No remaining setup time/);
  await p.click('#closeTrip');
  await advance(17.5);
  assert.match(await brief.innerText(),/Set up by noon/);
  assert(await saved()===original);
  await p.click('#tripButton');
  await p.click('#beforeDrive');
  assert.equal(await p.locator('#trialKm').count(),0);
  assert.equal(await p.locator('#readyTime option').count(),9);
  await compareForecasts();
  const factors=()=>p.locator('#gainChange .gain-factors b').allTextContents();
  assert.deepEqual(await factors(),['0 h','−20 to −16 h']);
  assert.match(await p.innerText('#gainChange'),/Choose a setup time/);
  assert.match(await p.innerText('#driveResult'),/Received Jan 1 at 2:00 AM BC/);
  await p.click('#remainingOutdoors summary');
  assert.equal(await p.locator('#remainingOutdoors .hour-strip').count(),6);
  const dayCounts=p.locator('#remainingOutdoors .outing-days');
  await dayCounts.locator('summary').click();
  assert.deepEqual(await dayCounts.locator(':scope > table tbody th').allTextContents(),
    ['Stay','Move · 10 AM','Move · noon','Move · 3 PM','Move · 5 PM']);
  assert.deepEqual(await dayCounts.locator(':scope > table td').allTextContents(),
    [0,0,0,1,1,0,1,1,0,0,0,0,0,0,0].map(String));
  assert.match(await p.innerText('#remainingOutdoors'),/12 PM–3 PM\*/);
  const starts=dayCounts.locator('.outing-update');
  const duration=starts.getByLabel('Outing length',{exact:true});
  const first=()=>starts.locator('table:visible tbody tr:first-child td').allTextContents();
  assert.equal(await duration.inputValue(),'3');
  assert.match(await starts.innerText(),/earliest setup at 10 AM/);
  assert.match(await starts.innerText(),/1 of 3 days in your saved forecast/);
  assert.match(await starts.innerText(),/Both 12 PM/);
  assert.match(await starts.innerText(),/two runs of the same model\. Local wind can differ/);
  assert.deepEqual(await first(),['10 AM–2 PM','12 PM']);
  assert.deepEqual(await starts.locator('table:visible th span').allTextContents(),['Later','Both 12 PM','Lost','Lost']);
  await starts.evaluate(el=>el.scrollIntoView({block:'start'}));
  assert(await starts.evaluate(el=>el.getBoundingClientRect().top>=document.querySelector('.trip-bar').getBoundingClientRect().bottom));
  await duration.focus();
  await p.keyboard.press('ArrowDown');
  assert.equal(await duration.inputValue(),'4');
  assert.deepEqual(await first(),['10 AM–1 PM','None']);
  await fit();
  await duration.selectOption('2');
  assert.deepEqual(await first(),['10 AM–3 PM','12–1 PM']);
  await fit();
  const gains='#remainingOutdoors .gain-hours';
  await p.click('#remainingOutdoors .hour-switch label:last-of-type');
  assert(!await dayCounts.isVisible());
  assert.match(await p.innerText(gains),/3 of 23 extra hours still favor moving/);
  assert.match(await p.innerText(gains),/5 PM setup · 0 h net/);
  assert.equal(await p.locator(gains+' td.revised').count(),20);
  const slots=p.locator(gains+' button[data-hour]');
  assert.equal(await slots.count(),32);
  assert(await slots.evaluateAll(nodes=>nodes.every(b=>b.offsetWidth>=24&&b.offsetHeight>=24)));
  assert.equal(await p.locator(gains+' [tabindex="0"]').count(),1);
  await slots.nth(3).click();
  assert.match(await p.innerText('#gainDetail'),/Move only · Unchanged/);
  assert.match(await p.innerText('#gainDetail'),/Setup by 10 AM/);
  assert.deepEqual(await p.locator('#gainDetail .gain-values span').allTextContents(),
    ['','Score','Wind','Gust','Stay','55','14.0','15.0','Move','90','7.0','15.0']);
  await p.keyboard.press('ArrowDown');
  assert.match(await p.innerText('#gainDetail'),/Travel or setup/);
  assert.match(await p.innerText('#gainDetail'),/Setup by 5 PM/);
  assert(await slots.nth(11).evaluate(b=>document.activeElement===b));
  await slots.first().click();
  assert.equal(await p.locator('#gainDetail .gain-skip').count(),2);
  await p.keyboard.press('ArrowRight');
  assert.match(await p.innerText('#gainDetail'),/Neither comfortable/);
  assert.match(await p.innerText('#gainDetail'),/Saved forecast · Move only/);
  assert.equal(await p.locator(gains+' [aria-pressed=true]').count(),1);
  await fit();
  await p.selectOption('#readyTime','12');
  assert.match(await p.innerText('#gainDetail'),/Select an hour/);
  assert.equal(await p.locator(gains+' [aria-pressed=true]').count(),0);
  assert.match(await p.innerText(gains),/3 of 21 extra hours/);
  assert.equal(await p.locator(gains+' td.added').count(),3);
  assert.equal(await p.locator(gains+' td.revised').count(),18);
  assert.match(await p.innerText(gains+' .spell-note'),/12 PM–3 PM.*0 h/);
  await p.selectOption('#readyTime','13');
  assert.match(await p.innerText(gains),/2 of 20 extra hours/);
  assert.equal(await p.locator(gains+' .spell-note').count(),0);
  await p.selectOption('#readyTime','');
  await p.click('#remainingOutdoors .hour-switch label:nth-of-type(2)');
  const firstChoice='#remainingOutdoors .outdoor-table tbody tr:first-child td:last-child';
  assert.equal(await p.innerText(firstChoice+' .start-now'),'12 or 1 PM*');
  // At 9:30 AM the earliest whole hour left in either forecast is 10 AM.
  assert.equal(await p.innerText(firstChoice+' .prior-starts'),'Saved 10 AM–3 PM*');
  assert.equal(await p.locator('#remainingOutdoors td:nth-child(2) .prior-starts').count(),0);
  assert.match(await p.innerText('#remainingOutdoors'),/same hours after setup/);
  for(const hour of [10,12,13,14,15,17]){
    await p.selectOption('#readyTime',String(hour));
    assert.equal(await p.innerText(firstChoice+' .start-now'),hour<=12?'12 or 1 PM':hour===13?'1 PM':'None');
    const old=p.locator(firstChoice+' .prior-starts');
    if(hour===17)assert.equal(await old.count(),0);
    else assert.equal(await old.innerText(),({10:'Saved 10 AM–3 PM',12:'Saved 12–3 PM',13:'Saved 1–3 PM',
      14:'Saved 2 or 3 PM',15:'Saved 3 PM'})[hour]);
    await fit();
  }
  await p.click('#remainingOutdoors .hour-switch label:first-of-type');
  assert.equal(await p.locator('#remainingOutdoors .prior-starts:visible').count(),0);
  for(const hour of [10,11,12,13,14,15,16,17]){
    await p.selectOption('#readyTime',String(hour));
    const row=await p.locator('#remainingTable tbody tr').nth(1).locator('td').allTextContents();
    assert.deepEqual(row,[(33-hour)+' h',Math.min(3,Math.max(0,15-hour))+' h']);
    const loss=33-hour-Math.min(3,Math.max(0,15-hour));
    assert.deepEqual(await factors(),['0 h','−'+loss+' h']);
    assert.match(await p.innerText('#hoursLeft'),/set up by noon/);
    const atCamp=p.locator(firstChoice);
    assert(await dayCounts.locator(':scope > table').isVisible());
    assert.equal(await duration.inputValue(),'2');
    assert.deepEqual(await first(),[hour<=11?hour+' AM–3 PM':hour===12?'12–3 PM':
      hour<=14?(hour-12)+'–3 PM':hour===15?'3 PM':'None',hour<=12?'12–1 PM':hour===13?'1 PM':'None']);
    assert.deepEqual(await dayCounts.locator(':scope > table td').allTextContents(),
      [0,0,0,Number(hour<=13),Number(hour<=12),0].map(String));
    assert.equal(await atCamp.locator('i.good').count(),Math.min(3,Math.max(0,15-hour)));
    assert.equal(await atCamp.locator('i.away').count(),hour-9);
    assert.equal(await atCamp.innerText(),hour>=17?'No time left':hour>=15?'None at 80+':
      (hour<=12?'12':String(hour-12))+' PM–3 PM');
    assert(await p.isVisible('#remainingOutdoors .outdoor-table table'));
    await fit();
  }
  await p.focus('#readyTime');
  await p.selectOption('#readyTime','');
  assert.equal(await p.locator('#readyTime').evaluate(el=>el===document.activeElement),true);
  assert(await saved()===original);
  await advance(18);
  await p.click('#beforeDrive');
  assert.equal(await p.locator('#readyTime option').count(),9);
  await advance(18.01);
  assert.equal(await starts.count(),0);
  assert.equal(await p.locator('#readyTime').count(),0);
  assert.equal(await p.locator('#gainDetail').count(),0);
  assert.equal(await p.locator('#gainChange').count(),0);
  await p.click('#beforeDrive');
  assert.equal(await p.locator('#readyTime option').count(),8);
  await compareForecasts();
  await p.click('#remainingOutdoors summary');
  await p.click('#remainingOutdoors .hour-switch label:nth-of-type(2)');
  assert.equal(await p.innerText(firstChoice+' .prior-starts'),'Saved 11 AM–3 PM*');
  await advance(24);
  assert.equal(await p.locator('#readyTime').count(),0);
  await p.click('#closeTrip');
  await setup('timed');
  assert.equal(await brief.getAttribute('data-check'),'enough');
  assert.match(await brief.innerText(),/3 extra comfortable hours\s+With setup by noon/);
  await p.click('#tripButton');
  await p.click('#beforeDrive');
  assert.equal(await p.inputValue('#readyTime'),'12');
  await compareForecasts();
  await p.click('#remainingOutdoors summary');
  await p.click('#remainingOutdoors .hour-switch label:nth-of-type(2)');
  assert.equal(await p.innerText(firstChoice+' .prior-starts'),'Saved 12–3 PM');
  await p.selectOption('#readyTime','11');
  assert.equal(await p.innerText(firstChoice+' .prior-starts'),'Saved 11 AM–3 PM');
  await p.selectOption('#readyTime','15');
  await advance(20.01);
  await quiet();
  assert.equal(await p.locator('#beforeDrive').count(),0);
  await p.click('#closeTrip');
  await setup('warning');
  await quiet();
  assert.match(await p.innerText('#tripStatus'),/Wind warning/);
  await p.click('#tripButton');
  assert(await p.evaluate(()=>forecast!==fileForecast&&
    Object.values(forecast.data)[1].speed.every(x=>x===25*1.609344)));
  await p.click('#beforeDrive');
  assert.match(await p.innerText('#driveResult'),/Review the wind warning/);
  assert.equal(await p.locator('.outing-update').count(),0);
  assert.equal(await p.locator(gains).count(),0);
  assert.equal(await p.locator('#gainDetail').count(),0);
  assert.equal(await p.locator('#driveResult .outdoor-table').count(),0);
  assert.equal(await p.locator('#readyTime').count(),0);
  assert.equal(await p.locator('#gainChange').count(),0);
  await p.click('#closeTrip');
  await p.evaluate(()=>{forecast={...forecast,failed:true};refreshScores()});
  await quiet();
  assert.match(await p.innerText('#tripStatus'),/Wind warning.*paused/);
  await setup('cancel');
  assert.match(await brief.innerText(),/Even with late setup/);
  const morning=await saved();
  await p.click('#tripButton');
  await p.click('#beforeDrive');
  await p.selectOption('#readyTime','12');
  await compareForecasts();
  assert.deepEqual(await factors(),['+2 h','−2 h']);
  assert.match(await p.innerText('#gainChange'),/\+19 h/);
  assert.match(await p.innerText('#hoursLeft'),/Moving adds 19 comfortable hours/);
  assert.deepEqual(await p.locator('#remainingTable tbody tr:nth-child(3) td').allTextContents(),['21 h','19 h']);
  await fit();
  await p.selectOption('#readyTime','17');
  assert.match(await p.innerText('#gainChange'),/\+14 h/);
  assert.ok(await saved()===morning);
  await p.evaluate(()=>{forecast={...forecast,conflict:true};refreshScores()});
  await quiet();
  assert.equal(await p.locator('.outing-update').count(),0);
  assert.equal(await p.locator('#gainChange,#beforeDrive').count(),0);
  assert.ok(await saved()===morning);
  assert.deepEqual(errors,[]);
  await p.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    for(const width of [320,390,768,1366])await check(browser,width);
    console.log('Departure timing, persistence, warnings and expiration passed at four widths');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
