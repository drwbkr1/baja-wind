// Current-camp reference only. Fresh offline profiles, invented outages, no user storage.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js');
const file=require('node:path').resolve(__dirname,'../data/sites/index.html'),H=3600000;

function roster(){
  const source=require('node:fs').readFileSync(file,'utf8');
  const start=source.indexOf('{"sites":'),end=source.indexOf('\n',start);
  assert(start>=0&&end>start);
  const {sites,forecast}=JSON.parse(source.slice(start,end).trim().replace(/;$/,''));
  const fc={...forecast,failed:true},init=Date.parse(fc.init),received=Date.parse(fc.fetched);
  assert.equal(fc.hours,216);
  assert(received>=init+6*H&&received<init+24*H);
  // Calculate day indices from UTC calendar numbers on the two camp clocks.
  const dates={};
  for(const [state,timeZone] of [['BC','America/Tijuana'],['BCS','America/Mazatlan']]){
    const clock=new Intl.DateTimeFormat('en-GB',{timeZone,year:'numeric',month:'numeric',day:'numeric',hour:'numeric',hourCycle:'h23'});
    dates[state]=Array.from({length:216},(_,i)=>{
      const parts=Object.fromEntries(clock.formatToParts(init+i*H).map(x=>[x.type,+x.value]));
      return {day:Date.UTC(parts.year,parts.month-1,parts.day)/(24*H),hour:parts.hour};
    });
  }
  let linked=0,old=0,omitted=0;
  for(let at=Math.max(init+18*H,received);at<init+216*H;at=(Math.floor(at/H)+1)*H){
    const lead=Math.floor((at-init)/H),m=W.build(fc,sites,at);
    for(const site of sites){
      const g=fc.data[site.id],target=W.savedHour(m,site,fc,at);
      const calendar=dates[site.state],day=calendar[lead].day;
      const offset=lead<24?0:day-calendar[Math.floor((received-init)/H)].day;
      if(offset>7||!g){
        assert.equal(target,null);omitted++;continue;
      }
      assert(target);
      assert.equal(target.offset,offset);
      assert.equal(target.utc,init+lead*H);
      assert.equal(target.age,lead);
      const h=m.bySite[site.id].days[offset].hours.find(row=>row.utc===target.utc);
      assert.equal(h.hour,calendar[lead].hour);
      assert.equal(h.direction,g.direction[lead]);
      assert.equal(h.speed,g.speed[lead]/1.609344);
      assert.equal(h.gust,g.gust[lead]/1.609344);
      linked++;if(lead>=24)old++;
    }
  }
  console.log('Simulated outage from saved series',{sites:sites.length,linked,old,omitted});
}

async function check(browser,width){
  const touch=width<=740,p=await browser.newPage({offline:true,hasTouch:touch,permissions:[],
    viewport:{width,height:width===320?640:860},timezoneId:'Asia/Tokyo'});
  const errors=[];
  p.setDefaultTimeout(11000);
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  p.on('pageerror',e=>errors.push(e.message));
  const tap=q=>touch?p.tap(q):p.click(q);
  await p.goto(require('node:url').pathToFileURL(file).href);
  const [north,south]=await p.evaluate(()=>{
    const H=3600000;
    window.base=Date.parse('2026-12-31T12:00Z');
    const data={};
    for(const s of sites)data[s.id]={lat:s.lat,lon:s.lon,km:0,
      speed:Array(216).fill(10),gust:Array.from({length:216},(_,i)=>(12+i%30)*1.609344),
      direction:Array(216).fill(315)};
    window.sample=(age,flags={},run=base)=>{
      window.clock=base+age*H;
      Date.now=()=>clock;
      forecast={init:new Date(run).toISOString(),fetched:new Date(run+7*H).toISOString(),
        hours:216,data,...flags};
      layers.previousIssue=null;refreshScores();
    };
    sample(10.25);
    return ['BC','BCS'].map(state=>sites.find(s=>s.state===state&&Planner.eligible(s)).id);
  });
  const fit=()=>p.evaluate(()=>['trip','campOffline',...($('siteDialog').open?['siteDialog','wind']:[])].every(id=>
    $(id).scrollWidth<=$(id).clientWidth+1));
  const hidden=async()=>assert(await p.isHidden('#savedCampHour'));
  const state=()=>p.evaluate(()=>JSON.stringify([zoom,cx,cy,home.id,visible.length,Places.starred(),$('q').value,
    localStorage.getItem('baja.wind.plans.v1')]));
  await p.selectOption('#home',north);
  await hidden();
  await tap('#tripButton');await tap('#savePlan');
  await p.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  if(await p.isVisible('#tripDialog'))await p.keyboard.press('Escape');
  await p.fill('#q','no matches here');await tap('#starsOnly');
  await p.evaluate(()=>sample(18.75,{failed:true,missingWind:true}));
  assert(await p.isHidden('#campWind'));
  const before=await state();
  assert.match(await p.innerText('#savedCampHour'),/Dec 31 · 10 PM · Run 18 h old/);
  assert.ok(await fit());
  // A sleeping tab has missed the local midnight. Recheck on tap, before opening.
  await p.evaluate(()=>{clock=base+20.25*3600000});
  await tap('#savedCampHour');
  assert.match(await p.innerText('#wind .readout'),/Reference only · Jan 1, 2027 · Run 20 h old.*12 AM.*Gust 32/s);
  assert.ok(await p.isHidden('#fromHere'));
  assert.ok(await fit());
  await p.keyboard.press('Escape');
  assert.ok(await state()===before,'A shortcut changed the search, home or saved plan');
  await p.selectOption('#home',south);
  assert.match(await p.innerText('#savedCampHour'),/Jan 1 · 1 AM/);
  await tap('#offlineLog');
  assert.equal(await p.inputValue('#logCamp'),south);
  await tap('#logForm [value=comfortable]');await tap('#saveLog');
  await p.waitForSelector('#logResult');
  assert.ok(await p.evaluate(()=>WindLog.book(()=>localStorage).read().rows[0].wind===null));
  await tap('#closeLog');
  await p.evaluate(()=>sample(67.35));
  const old=await state();
  await tap('#savedCampHour');
  assert.equal(await p.evaluate(()=>inspectedHour().lead),67);
  assert.match(await p.innerText('#wind .readout'),/Jan 3, 2027 · Run 67 h old/);
  assert.match(await p.getAttribute('#wind .scrub','aria-valuetext'),/Reference only/);
  assert.ok(await fit());
  await p.keyboard.press('Escape');
  assert.ok(await state()===old,'Viewing old wind changed the saved plan');
  for(const flags of [{conflict:true},{data:{}},{hours:215}]){
    await p.evaluate(f=>sample(67,f),flags);await hidden();
  }
  await p.evaluate(()=>sample(216));await hidden();
  await p.evaluate(()=>sample(5));await hidden();
  await p.selectOption('#home',north);
  await p.evaluate(()=>{base=Date.parse('2026-10-31T12:00Z');sample(20.25,{failed:true})});
  for(const [age,zone] of [[20,'GMT-7'],[21,'GMT-8']]){
    await p.evaluate(h=>{clock=base+(h+.25)*3600000;checkClock()},age);
    assert.ok((await p.innerText('#savedCampHour')).includes('1 AM '+zone));
    await tap('#savedCampHour');
    assert.ok((await p.innerText('#wind .readout')).includes('1 AM '+zone));
    assert.equal(await p.evaluate(()=>inspectedHour().lead),age);
    if(age===20)await p.keyboard.press('Escape');
  }
  // Only the model run changes. The selected UTC hour must stay on screen.
  await p.evaluate(()=>sample(21.25,{},base+12*3600000));
  assert.equal(await p.evaluate(()=>inspectedHour().lead),9);
  assert.equal(await p.locator('#wind .saved-label').count(),0);
  await p.keyboard.press('Escape');
  await hidden();assert.ok(await p.isVisible('#campWind'));
  await p.evaluate(()=>sample(21.25,{failed:true}));
  await p.selectOption('#home','');
  assert(await p.isHidden('#campOffline'));
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'midnight, old and failed forecasts, clock errors, repeated hours, check-in and recovery passed');
}

(async()=>{
  if(process.argv.includes('--roster'))return roster();
  const browser=await require('playwright-core').chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e.stack.slice(0,640));process.exitCode=1});
