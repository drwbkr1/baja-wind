// Use the private build offline, with isolated storage. Print aggregate counts only.
'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const W=require('./wind.js');
const file=resolve(__dirname,'../data/sites/index.html');
const H=3600000;

// Private archive replay. Only the calling script sees these per-location results.
function replay(){
  const {sites,runs}=JSON.parse(readFileSync(0,'utf8'));
  const rows=runs.map(fc=>{
    if(!fc)return null;
    const model=W.build(fc,sites,Date.parse(fc.fetched));
    return sites.map(s=>{
      const {peak,night,peakCount}=W.campRemainder(model,s);
      return [peak.utc,peak.gust,night.length,peakCount];
    });
  });
  process.stdout.write(JSON.stringify(rows));
}

// Recount from the input series instead of the atlas's local day buckets.
function roster(){
  const source=readFileSync(file,'utf8');
  const start=source.indexOf('{"sites":'),end=source.indexOf('\n',start);
  assert.ok(start>0&&end>start);
  const {sites,forecast}=JSON.parse(source.slice(start,end).trim().replace(/;$/,''));
  const init=Date.parse(forecast.init),receipt=Date.parse(forecast.fetched);
  assert.ok(receipt>=init&&receipt<init+24*H);
  const clocks={};
  for(const [state,timeZone] of [['BC','America/Tijuana'],['BCS','America/Mazatlan']]){
    const clock=new Intl.DateTimeFormat('en-GB',{timeZone,hour:'2-digit',hourCycle:'h23'});
    clocks[state]=Array.from({length:forecast.hours},(_,i)=>Number(clock.format(init+i*H)));
  }
  const points=new Set(),afterMidnight=new Set(),underway=new Set();
  let comparisons=0,checks=0,morningCount=0,shortCount=0;
  for(let at=receipt;at<init+24*H;at=(Math.floor(at/H)+1)*H){
    const first=Math.floor((at-init)/H);
    const model=W.build(forecast,sites,at);
    for(const site of sites){
      const g=forecast.data[site.id],result=W.campRemainder(model,site);
      if(!g){assert.equal(result,null);continue}
      const hours=clocks[site.state],now=hours[first];
      const start=now<9||now>=17?first:hours.indexOf(17,first);
      const morning=hours.indexOf(9,start+1);
      const overnight=g.gust.slice(start+1,morning+1);
      assert.ok(morning>start&&overnight.length<=17&&result);
      const peak=start+1+overnight.indexOf(Math.max(...overnight));
      assert.equal(result.peak.utc,init+peak*H);
      assert.equal(result.night.length,overnight.length);
      assert.equal(result.peakCount,overnight.filter(v=>v===g.gust[peak]).length);
      const cell=g.lat+','+g.lon;
      if(at===receipt&&now>=9&&hours[peak]<=9){morningCount++;afterMidnight.add(cell)}
      const left=Array.from({length:Math.max(0,17-Math.max(9,now+1))},(_,i)=>
        first+Math.max(9-now,1)+i);
      const comfortable=i=>100-Math.min(75,5*Math.max(0,g.speed[i]/1.609344-5))-
        Math.min(25,Math.max(0,g.gust[i]/1.609344-15))>=80;
      const good=left.filter(comfortable);
      assert.deepEqual(result.daytime.map(h=>h.lead),left);
      assert.equal(result.comfortable,good.length);
      let longest=null;
      for(const i of good){
        let next=i+1;
        while(good.includes(next))next++;
        if(!longest||next-i>longest.end-longest.start)
          longest={start:hours[i],end:hours[next]};
      }
      assert.deepEqual(result.longest,longest);
      if(at===receipt){
        points.add(cell);
        if(now>=9&&now<16&&comfortable(first)&&comfortable(first+1)&&longest.end-longest.start===1){
          shortCount++;underway.add(cell);
        }
      }
      comparisons++;
    }
    checks++;
  }
  console.log({checks,comparisons,forecastPoints:points.size,firstCheckPeaksOnNextDate:morningCount,
    nextDatePoints:afterMidnight.size,twoHoursOnlyWithCurrent:shortCount,underwayPoints:underway.size});
}

async function check(browser,width){
  const touch=width<741;
  const p=await browser.newPage({offline:true,hasTouch:touch,timezoneId:'Asia/Tokyo',
    viewport:{width,height:width===320?640:850}});
  p.setDefaultTimeout(4500);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Unexpected request')});
  const tap=s=>touch?p.tap(s):p.click(s);
  await p.goto(require('node:url').pathToFileURL(file).href);
  const [north,south]=await p.evaluate(()=>['BC','BCS'].map(state=>sites.find(s=>s.state===state&&Planner.eligible(s)).id));
  // A gust at the 2 AM timestamp in BC, then a smaller one by morning.
  await p.evaluate(()=>{
    const init=Date.parse('2026-12-31T12:00Z'),h=3600000;
    const data={};
    for(const s of sites){
      const g=data[s.id]={lat:s.lat,lon:s.lon,km:0,speed:Array(216).fill(4*1.609344),
        gust:Array(216).fill(10*1.609344),direction:Array(216).fill(20)};
      g.gust[13]=52*1.609344; // BC 5 PM is too early for the night interval.
      g.gust[22]=34*1.609344;
      g.gust[28]=27*1.609344;
    }
    window.jump=delta=>{Date.now=()=>init+delta*h;checkClock()};
    forecast={init:new Date(init).toISOString(),fetched:new Date(init+7*h).toISOString(),hours:216,data};
    layers.previousIssue=null;
    jump(10.5);refreshScores();
  });
  await p.selectOption('#home',north);
  await tap('#tripButton');await tap('#savePlan');
  await p.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  if(await p.isVisible('#tripDialog'))await p.keyboard.press('Escape');
  await p.fill('#q','no matches here');
  await tap('#starsOnly');
  await tap('#campWind summary');
  const state=()=>p.evaluate(()=>JSON.stringify([zoom,cx,cy,home.id,visible.length,Places.starred(),
    $('q').value,localStorage.getItem('baja.wind.plans.v1')]));
  const before=await state(),day='#campHours [data-camp-hour=day]',gust='#campHours [data-camp-hour=gust]';
  const fits=()=>p.evaluate(()=>['trip','campHours',...($('siteDialog').open?['siteDialog','wind']:[])].every(k=>$(k).scrollWidth<=$(k).clientWidth+1));
  assert.ok(await fits());
  assert.equal(await p.locator('.here-day .underway').count(),1);
  assert.match(await p.innerText(day),/2 of 2 full hours at 80\+/);
  assert.match(await p.innerText(gust),/34 mph\s*2 AM forecast/);
  assert.doesNotMatch(await p.innerText('#campHours'),/11 PM–2 AM|3-hour gust|tied for peak/);
  await tap(day);
  assert.equal(await p.inputValue('#wind .scrub'),'1');
  assert.match(await p.innerText('#wind .readout'),/3 PM/);
  assert.match(await p.innerText('#wind [data-camp-hour=gust]'),/2 AM forecast/);
  assert.match(await p.textContent('#wind .method'),/exact interval is uncertain/);
  assert.ok(await fits());
  await tap('#wind [data-camp-hour=gust]');
  assert.equal(await p.getAttribute('#wind [data-day="1"]','aria-pressed'),'true');
  assert.match(await p.innerText('#wind .readout'),/2 AM.*Gust 34/s);
  await p.keyboard.press('Escape');
  assert.ok(await state()===before);
  await p.evaluate(()=>jump(12.5));
  assert.match(await p.innerText(day),/Last hour underway/);
  await p.evaluate(()=>jump(13.5));
  assert.equal(await p.locator(day).count(),0);
  assert.equal(await p.locator('.here-day .underway').count(),0);
  assert.match(await p.innerText('#campWhen'),/34 mph/);
  await tap(gust);
  assert.match(await p.innerText('#wind .readout'),/2 AM.*Gust 34/s);
  await p.evaluate(()=>jump(20.5));
  assert.equal(await p.getAttribute('#wind [data-day="0"]','aria-pressed'),'true');
  assert.match(await p.innerText('#wind .readout'),/2 AM.*Gust 34/s);
  await p.keyboard.press('Escape');
  assert.match(await p.innerText(day),/8 of 8/);
  await p.evaluate(()=>jump(22.5));
  assert.match(await p.innerText(gust),/27 mph/);
  await p.evaluate(()=>{
    forecast.data[home.id].gust[23]=27*1.609344;
    refreshScores();
  });
  assert.match(await p.innerText(gust),/3 AM forecast/);
  assert.match(await p.innerText('#campHours'),/first of 2 hours tied for peak gust/);
  assert.ok(await fits());
  await p.selectOption('#home',south);
  await tap('#campWind summary');
  await p.evaluate(()=>jump(10.5));
  assert.match(await p.innerText(day),/1 full hour/);
  assert.match(await p.innerText(gust),/52 mph/);
  await p.evaluate(()=>jump(24));
  assert.ok(await p.isHidden('#campWind'));
  assert.equal(await p.locator('#campHours [data-camp-hour]').count(),0);
  // The later 1 AM in northern Baja is a different forecast sample.
  await p.selectOption('#home',north);
  await p.evaluate(()=>{
    const init=Date.parse('2026-10-31T12:00Z'),h=3600000;
    Date.now=()=>init+9*h;
    forecast.init=new Date(init).toISOString();
    forecast.fetched=new Date(init+7*h).toISOString();
    forecast.data[home.id].gust[21]=65*1.609344;
    refreshScores();
  });
  await tap('#campWind summary');
  assert.match(await p.innerText(gust),/1 AM GMT-8 forecast/);
  await tap(gust);
  assert.match(await p.innerText('#wind .readout'),/1 AM GMT-8.*Gust 65/s);
  assert.equal(await p.inputValue('#wind .scrub'),'2');
  assert.ok(await fits());
  await p.keyboard.press('Escape');
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'daytime hours, overnight links, saved plan, time zones and expiry passed');
}

(async()=>{
  if(process.argv.includes('--replay'))return replay();
  if(process.argv.includes('--roster'))return roster();
  const browser=await require('playwright-core').chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
