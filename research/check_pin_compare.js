// Fresh profiles, no GPS, no live requests. The optional roster pass reads only the built atlas.
'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('playwright-core');
const file=require('node:url').pathToFileURL(require('node:path').resolve(__dirname,'../data/sites/index.html')).href;

async function check(browser,width){
  const touch=width<741,p=await browser.newPage({offline:true,hasTouch:touch,timezoneId:'Asia/Tokyo',
    permissions:[],viewport:{width,height:width===320?640:850}});
  p.setDefaultTimeout(10000);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  const tap=q=>touch?p.tap(q):p.click(q);
  const cells=()=>p.locator('#pinCompare td').allTextContents();
  const state=()=>p.evaluate(()=>JSON.stringify([zoom,cx,cy,home.id,Places.starred(),visible.map(s=>s.id),
    picks.map(s=>s.id),localStorage.getItem('baja.wind.plans.v1')]));
  const fit=()=>p.evaluate(()=>['#pinDialog','#pinCompare','#pinCompare select','#pinCompare table'].every(q=>
    [...document.querySelectorAll(q)].every(el=>el.clientWidth+1>=el.scrollWidth)));
  await p.goto(file);
  await p.evaluate(()=>Pins.ready());
  const {a,b,c,n}=await p.evaluate(()=>{
    const pool=sites.filter(Planner.eligible),[a,b,c]=pool.filter(s=>s.state==='BCS');
    const init=Date.parse('2026-12-31T00:00:00Z'),H=3600000;
    window.clock=init+15*H;Date.now=()=>clock;
    const seq=f=>Array.from({length:216},(_,i)=>f((i+17)%24));
    // BCS in winter. The pin has four good hours and the alternative has five.
    const vals=s=>seq(h=>1.609344*((s===b?h>=10&&h<15:h>=9&&h<13)?8:11));
    const sample={hours:216,init:new Date(init).toISOString(),fetched:new Date(clock-H).toISOString(),data:{}};
    for(const s of sites)sample.data[s.id]={lat:s.lat,lon:s.lon,km:0,direction:seq(()=>250),
      speed:vals(s),gust:seq(()=>20)};
    window.issue=(flag={})=>{
      forecast={...structuredClone(sample),...flag};
      if(flag.partial)forecast.data[b.id].speed.pop();
      if(flag.shared)Object.assign(forecast.data[b.id],{lat:26.1,lon:-112.3});
      refreshScores();
    };
    window.requests=0;
    window.fetch=async url=>{
      requests++;
      const q=new URL(url).searchParams;
      if(+q.get('latitude')!==26.11||+q.get('longitude')!==-112.26)throw Error('Wrong point');
      return new Response(JSON.stringify({latitude:26.1,longitude:-112.3,utc_offset_seconds:0,
        hourly_units:{wind_speed_10m:'km/h',wind_gusts_10m:'km/h',wind_direction_10m:'°'},
        hourly:{time:seq(()=>0).map((_,i)=>new Date(init+i*H).toISOString().slice(0,16)),
          wind_speed_10m:vals(a),wind_direction_10m:seq(()=>240),wind_gusts_10m:seq(()=>20)}}));
    };
    issue();
    return {a:a.id,b:b.id,c:c.id,n:pool.length};
  });
  await p.selectOption('#home',a);
  await tap('#tripButton');await tap('#savePlan');
  await p.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  if(await p.isVisible('#tripDialog'))await p.keyboard.press('Escape');
  await tap('#pickRadius');await tap('#starsOnly');
  await tap('#myPins');await tap('#pinType');
  for(const [k,v] of Object.entries({name:'Here <b>',lat:'26.113',lon:'-112.259'}))
    await p.fill('#pinBody [name='+k+']',v);
  await tap('#pinSave');await tap('#pinCompare summary');
  assert.equal(await p.locator('#pinCompareCamp option').count(),n+1);
  assert.equal(await p.inputValue('#pinCompareCamp'),'');
  await p.selectOption('#pinCompareCamp',b);
  assert.match(await p.innerText('#pinCompareResult'),/pin’s wind/);
  assert.equal(await p.evaluate(()=>requests),0);
  await tap('#pinUpdate');await p.waitForSelector('#pinWind .week');
  const before=await state();
  assert.deepEqual(await cells(),['20','20–25','5','4–5']);
  assert.match(await p.innerText('#pinCompareResult strong'),/^Forecast ·/);
  await tap('#pinCompare .score-margin summary');
  const slots=()=>p.locator('#pinCompare .score-margin dd').allTextContents();
  assert.deepEqual(await slots(),['0 to +5 h','0 to +5 h','0 to +5 h']);
  assert.ok(await fit());
  assert.match(await p.innerText('#pinCompareResult'),/Jan 1–5 · Same or 5 more hours/);
  assert.match(await p.innerText('#pinCompareResult .setup-limit'),/by 2 PM on Jan 1/);
  assert.equal(await p.locator('#pinCompare #outingRoad').count(),0);
  await p.selectOption('#pinSetup','12');
  assert.deepEqual(await cells(),['20','23','5','5']);
  assert(await p.isVisible('#pinCompare .score-margin dl'));
  assert.deepEqual(await slots(),['+3 h','+3 h','+3 h']);
  assert.ok(await fit());
  await p.selectOption('#pinSetup','14');
  assert.deepEqual(await cells(),['20','21','5','4']);
  await p.selectOption('#pinCompareCamp',c);
  assert.equal(await p.inputValue('#pinSetup'),'');
  assert.deepEqual(await cells(),['20','16–20','5','4–5']);
  await p.selectOption('#pinCompareCamp',b);
  await p.selectOption('#pinSetup','17');
  assert.match(await p.innerText('#pinCompareResult'),/Same total hours/);
  assert.deepEqual(await cells(),['20','20','5','4']);
  for(const flag of [{conflict:true},{failed:true},{data:{}},{partial:true},{shared:true},
      {init:'2026-12-30T12:00:00Z',fetched:'2026-12-31T01:00:00Z'}]){
    await p.evaluate(f=>issue(f),flag);
    assert.deepEqual(await cells(),[]);
    assert.equal(await p.locator('#pinCompare .score-margin').count(),0);
    assert.ok(await p.isDisabled('#pinSetup'));
    if(flag.shared)assert.match(await p.innerText('#pinCompareResult'),/Same forecast point/);
    await p.evaluate(()=>issue());
    assert.deepEqual(await cells(),['20','20','5','4']);
  }
  assert.ok(await state()===before,'Map, filters, picks or saved plan changed before clock tick');
  await p.evaluate(()=>{clock+=4*3600000;checkClock()});
  assert.deepEqual(await cells(),['20','20','5','4']);
  const saved=JSON.parse(JSON.parse(before).at(-1))[0];
  const expected=await p.evaluate(entry=>{
    issue({init:'2026-12-31T12:00:00Z',fetched:new Date(clock).toISOString()});
    return Planner.assess(entry,sites,outlook,clock).entry;
  },saved);
  assert.deepEqual(await cells(),[]);
  assert.match(await p.innerText('#pinCompareResult'),/Different runs/);
  await p.evaluate(()=>{issue();clock+=6*3600000;checkClock()});
  assert.deepEqual(await cells(),[]);
  assert.equal(await p.evaluate(()=>requests),1);
  const latest=await p.evaluate(()=>JSON.parse(localStorage.getItem('baja.wind.plans.v1'))[0]);
  assert.ok(JSON.stringify(latest.plan)===JSON.stringify(saved.plan),'Issued plan changed on forecast update');
  assert.ok(latest.checked>saved.checked&&JSON.stringify(latest)===JSON.stringify(expected),
    'Monitoring should match an ordinary forecast update');
  await tap('#pinClose');await tap('#myPins');await tap('#pinBody .saved-pin');
  assert.equal(await p.inputValue('#pinCompareCamp'),'');
  assert.equal(await p.evaluate(()=>requests),1);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'offline pin, date range, setup, saved decision, map and forecast holds passed');
}

async function roster(browser){
  const p=await browser.newPage({offline:true,timezoneId:'Asia/Tokyo'});
  await p.goto(file);
  const totals=await p.evaluate(()=>{
    const fc=fileForecast,now=Date.parse(fc.fetched),catalog=Wind.build(fc,sites,now);
    if(catalog.warning)throw Error('Need a usable forecast at receipt');
    const stamps={},expected=new Map(),dest=sites.filter(Planner.eligible);
    for(const s of sites){
      // Independent from Wind.build and Planner. Count raw km/h values against
      // the default thresholds and group by each endpoint's local calendar.
      if(!stamps[s.state]){
        const fmt=new Intl.DateTimeFormat('en-CA',{year:'numeric',month:'2-digit',day:'2-digit',
          hour:'2-digit',hourCycle:'h23',timeZone:s.state==='BC'?'America/Tijuana':'America/Mazatlan'});
        const read=t=>Object.fromEntries(fmt.formatToParts(t).map(o=>[o.type,o.value]));
        const key=o=>[o.year,o.month,o.day].join('-');
        stamps[s.state]={today:key(read(now)),steps:Array.from({length:216},(_,i)=>{
          const row=read(Date.parse(fc.init)+i*3600000);
          return [key(row),Number(row.hour)];
        })};
      }
      const {today,steps}=stamps[s.state],g=fc.data[s.id],days=new Map();
      steps.forEach(([date,h],i)=>{
        if(date<=today||h<9||h>=17)return;
        if(!days.has(date))days.set(date,[]);
        const loss=5*Math.max(0,g.speed[i]/1.609344-5)+Math.max(0,g.gust[i]/1.609344-15);
        if(loss<=20)days.get(date).push(h);
      });
      expected.set(s,days);
    }
    const count=(s,dates,h)=>{
      let hours=0,opportunities=0;
      dates.forEach((date,i)=>{
        const trim=expected.get(s).get(date).filter(x=>i>0||x>=h);
        hours+=trim.length;
        if(trim.some(t=>trim.includes(t+1)))opportunities++;
      });
      return {hours,opportunities};
    };
    let compared=0,shared=0,offset=0,checks=0;
    for(const [i,s] of sites.entries()){
      const id='camp-'+(i+1).toString(16).padStart(32,'0'),pin={id,lat:s.lat,lon:s.lon,state:s.state};
      const local=Wind.build({...fc,data:{[id]:fc.data[s.id]}},[pin],now);
      const dates=[...expected.get(s).keys()].slice(0,5);
      if(dates.length!==5)throw Error('Incomplete origin');
      const stay=count(s,dates,9);
      for(const target of dest){
        const same=['lat','lon'].every(k=>fc.data[s.id][k]===fc.data[target.id][k]);
        const aligned=dates.every(d=>expected.get(target).has(d));
        if(same)shared++;else if(!aligned)offset++;else compared++;
        for(const hour of [undefined,9,10,11,12,13,14,15,16,17]){
          const r=Planner.fromPin(pin,target,local,catalog,hour,now);
          if(same||!aligned){
            if(!r.reason||!!r.stay||same!==r.reason.startsWith('Same forecast'))throw Error('Hold expected');
          }else{
            if(r.reason)throw Error('Unexpected hold');
            const rows={stay,early:count(target,dates,hour??9),late:count(target,dates,hour??17)};
            for(const k of Object.keys(rows))for(const field of ['hours','opportunities'])
              if(rows[k][field]!==r[k][field])throw Error('Independent count disagrees');
          }
          checks++;
        }
      }
    }
    return {origins:sites.length,destinations:dest.length,compared,shared,offset,checks};
  });
  assert(totals.compared>0&&totals.shared>0);
  assert.equal(totals.checks,totals.origins*totals.destinations*10);
  console.log('Simulated pin checks at forecast receipt',totals);
  await p.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    if(process.argv.includes('--roster'))return await roster(browser);
    for(const width of [320,390,768,1366])await check(browser,width);
  }finally{await browser.close()}
})().catch(e=>{console.error(e.stack.slice(0,750));process.exitCode=1});
