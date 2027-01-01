// Fixed weather, synthetic station changes, isolated browser storage. No network.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {execFileSync}=require('node:child_process');
const url='https://atlas.invalid/index.html';
const file=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const begin=file.indexOf('{"sites":'),end=file.indexOf('\n',begin);
assert(begin>0&&end>begin);
const data=JSON.parse(file.slice(begin,end).trim().replace(/;$/,''));
const forecast=JSON.parse(execFileSync('python',['-c',
  'import json,gain_hours;print(json.dumps(gain_hours.inputs()[0]["runs"][28]))'
],{cwd:__dirname,encoding:'utf8',maxBuffer:4*1024*1024}));
const asof=forecast.fetched.slice(0,19);
const html=file.slice(0,begin)+JSON.stringify({...data,forecast,asof,stations:{}}).replaceAll('<','\\u003c')+
  ';\ndelete layers.previousIssue;Date.now=()=>'+Date.parse(forecast.fetched)+';'+file.slice(end);

async function check(browser,width){
  const mobile=width<400,errors=[];
  const p=await browser.newPage({offline:true,viewport:{width,height:820},hasTouch:mobile,timezoneId:'Asia/Tokyo'});
  p.setDefaultTimeout(4000);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  await p.route(url,r=>r.fulfill({body:html,contentType:'text/html;charset=utf-8'}));
  await p.goto(url);
  const tap=s=>mobile?p.tap(s):p.click(s);
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const origin=await p.evaluate(()=>sites.find(s=>Planner.eligible(s)&&
    Planner.evaluate(sites,outlook,{origin:s.id,days:5,scope:'free'}).kind==='move')?.id);
  assert(origin);
  async function change(action){
    await p.evaluate(([origin,action])=>{
      const options={origin,days:5,scope:'free'};
      const before=Planner.evaluate(sites,outlook,options);
      const [a,b]=[origin,before.target].map(id=>sites.find(s=>s.id===id));
      const bind=(s,key)=>{
        if(!stations[key])stations[key]={name:key,agency:'SMN',lat:s.lat,lon:s.lon,
          init:forecast.init,point:outlook.bySite[s.id].cell.split(',').map(Number),
          report_utc:asof+'Z',receipt_utc:asof+'Z'};
        Object.assign(s,{nearest_recent:key,station_km:Math.round(10*Planner.distance(s,stations[key]))/10,
          station_report_utc:asof+'Z',station_receipt_utc:asof+'Z',station_check_utc:asof});
      };
      for(const k of Object.keys(stations))delete stations[k];
      if(action!=='missing'){
        bind(a,'first');bind(b,action==='shared'?'first':'second');
        if(action==='one grid')stations.second.point=stations.first.point;
        if(action==='old')stations.second.init='2026-12-30T00:00:00Z';
        if(action==='mismatch')stations.first.receipt_utc='2026-12-30T10:00:00Z';
        if(action==='age'){
          const at=Date.parse(asof+'Z');
          for(const [camp,delay] of [[a,10],[b,30]]){
            const utc=seconds=>new Date(at+seconds*1000).toISOString().replace('.000Z','Z');
            const station=stations[camp.nearest_recent];
            camp.station_report_utc=station.report_utc=utc(delay-86400);
            camp.station_receipt_utc=station.receipt_utc=utc(-14400);
          }
          $('wx').checked=true;
          draw();
          stationAge();
        }
        if(action==='moved')b.lat+=.001;
      }
      if(action!=='moved'&&JSON.stringify(before)!==JSON.stringify(Planner.evaluate(sites,outlook,options)))
        throw Error('Station display changed the recommendation');
    },[origin,action]);
  }
  async function open(prefix,expected){
    const wind=prefix+' .wind-test';
    if(prefix==='#originalTrip'&&!await p.locator(prefix).evaluate(el=>el.open))
      await tap(prefix+' > summary');
    if(!await p.locator(wind).evaluate(el=>el.open))await tap(wind+' > summary');
    const context=p.locator(wind+' .wind-references');
    if(!expected){
      assert.equal(await context.count(),0);
      assert.match(await p.innerText(wind),/Model points are/);
    }else{
      assert.match(await context.innerText(),expected);
      assert.equal(await context.locator('tbody tr').count(),3);
      assert.equal(await context.locator('tbody tr:nth-child(2) td').first().innerText(),'<0.1\u00a0km');
      const times=context.locator('.report-times');
      assert(!await times.evaluate(el=>el.open));
      await tap(wind+' .report-times > summary');
      assert((await times.innerText()).includes('Layer checked '+asof.slice(0,16).replace('T',' ')));
      assert.match(await times.innerText(),/Reported [\d-]+ \d\d:\d\d:\d\d\s+Received /);
      assert.match(await times.innerText(),/UTC/);
    }
    assert.equal(await p.locator(wind+' .wind-scenarios tbody tr').count(),4);
    assert(await p.locator('html,#tripDialog,.wind-test,.wind-references,.wind-references :is(th,td,strong),.report-times,.report-times small')
      .evaluateAll(nodes=>nodes.every(node=>node.scrollWidth<=node.clientWidth+1)));
  }
  await change('shared');
  await p.evaluate(id=>seeMore('wind',0,sites.find(s=>s.id===id)),origin);
  await tap('.station-info summary');
  await p.evaluate(()=>{
    Date.now=()=>Date.parse(asof+'Z')+3600000;
    document.dispatchEvent(new Event('visibilitychange'));
  });
  assert(await p.isVisible('.station-info button'));
  assert.equal(await p.innerText('.station-info .station-age'),'1 h old');
  await tap('.station-info button');
  assert.equal(await p.locator('#geo .nearest-mark').count(),1);
  await p.reload();
  await change('shared');
  await p.selectOption('#home',origin);
  await tap('#tripButton');
  await open('#verdict',/Same station for both camps/);
  assert.equal(await p.innerText('#verdict .report-times summary'),'Report times · UTC');
  assert.equal(await p.locator('#verdict .report-age td[colspan="2"]').innerText(),'<1 h old');
  assert.equal(await p.locator('#verdict .report-times time').count(),3);
  assert.equal(await saved(),null);
  await tap('#savePlan');
  const original=await saved();
  assert(original&&!/nearest_recent|station_km|report_utc|stationPair/.test(original));
  await p.reload();
  await change('age');
  await tap('#tripButton');
  await open('#originalTrip',/Each station shares/);
  assert.equal(await p.innerText('#originalTrip .report-times summary'),'Report times · 20 s apart');
  await p.selectOption('#trialHour','9');
  await tap('#beforeDrive');
  await open('#driveResult',/Each station shares/);
  assert.equal(await p.innerText('#driveResult .report-times summary'),'Report times · 20 s apart');
  const at=Date.parse(asof+'Z');
  const advance=async ms=>p.evaluate(t=>{
    Date.now=()=>t;
    window.dispatchEvent(new Event('focus'));
  },at+ms);
  const rows=async archived=>{
    const values=['23 h old','23 h old'];
    for(let i=0;i<archived;i++)values[i]='24 h old Archived';
    for(const prefix of ['#originalTrip','#driveResult']){
      const view=p.locator(prefix+' .wind-references');
      // The original comparison can collapse behind the active drive trial.
      assert.equal(await view.locator('.report-times summary').textContent(),'Report times · 20 s apart');
      assert.match(await view.locator('.report-times').textContent(),/Earlier reading at the starting station/);
      assert.deepEqual(await view.locator('.station-age').allTextContents(),values);
      assert.equal(await view.locator('.station-age.old').count(),archived);
      const stamps=await view.locator('time').evaluateAll(nodes=>nodes.map(n=>Date.parse(n.dateTime)));
      assert.deepEqual(stamps.map(t=>(t-at)/1000),[-86390,-14400,-86370,-14400,0]);
    }
    assert.equal(await p.locator('#stationDate').textContent(),
      '· '+['Reports under 24 h old','1 of 2 reports archived','All reports archived'][archived]);
    const titles=await p.locator('#geo title[data-station]').allTextContents();
    assert.equal(titles.length,2);
    assert.equal(titles.filter(v=>v.includes('Archived')).length,archived);
    assert.equal(await saved(),original);
  };
  await advance(9999);await rows(0);
  await advance(10000);await rows(1);
  await advance(30000);await rows(2);
  await advance(0);await rows(0);
  for(const [state,text] of [['one grid',/stations share one forecast/],['old',/points unavailable/],
                            ['mismatch',null],['missing',null],['moved',null]]){
    await tap('#closeTrip');
    await change(state);
    await tap('#tripButton');
    await open('#originalTrip',text);
    if(text)assert.equal(await p.innerText('#originalTrip .report-times summary'),'Report times · same time');
    assert.equal(await saved(),original);
  }
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'station comparisons, trials, older grids, missing layer, changed pin and offline reload passed');
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
