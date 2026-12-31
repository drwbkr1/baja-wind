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
    if(!await p.locator(wind).evaluate(el=>el.open))await tap(wind+' summary');
    const context=p.locator(wind+' .wind-references');
    if(!expected){
      assert.equal(await context.count(),0);
      assert.match(await p.innerText(wind),/Model points are/);
    }else{
      assert.match(await context.innerText(),expected);
      assert((await context.innerText()).includes(asof.slice(0,16).replace('T',' ')+' UTC'));
      assert.equal(await context.locator('tbody tr').count(),2);
      assert.equal(await context.locator('tbody tr:last-child td').first().innerText(),'<0.1\u00a0km');
    }
    assert.equal(await p.locator(wind+' .wind-scenarios tbody tr').count(),4);
    assert(await p.locator('html,#tripDialog,.wind-test,.wind-references,.wind-references :is(th,td,strong)')
      .evaluateAll(nodes=>nodes.every(node=>node.scrollWidth<=node.clientWidth+1)));
  }
  await change('shared');
  await p.selectOption('#home',origin);
  await tap('#tripButton');
  await open('#verdict',/Same station for both camps/);
  assert.equal(await saved(),null);
  await tap('#savePlan');
  const original=await saved();
  assert(original&&!/nearest_recent|station_km|report_utc|stationPair/.test(original));
  await p.reload();
  await change('separate');
  await tap('#tripButton');
  await open('#originalTrip',/Each station shares/);
  await p.selectOption('#trialHour','9');
  await tap('#beforeDrive');
  await open('#driveResult',/Each station shares/);
  for(const [state,text] of [['one grid',/stations share one forecast/],['old',/points unavailable/],
                            ['mismatch',null],['missing',null],['moved',null]]){
    await tap('#closeTrip');
    await change(state);
    await tap('#tripButton');
    await open('#originalTrip',text);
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
