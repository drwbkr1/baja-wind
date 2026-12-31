// Exercise archived proposals and phone-sized save controls without opening user storage.
'use strict';
const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {chromium}=require('playwright-core');
const P=require('./planner.js'),W=require('./wind.js');

const {sites,runs,cases}=JSON.parse(execFileSync('python',['-S','-c',[
  'import road_gaps as g',
  'old=g.wind.sw.original(g.ROOT,"cfeecc16b3fbc73fddc57b09daa4ee717b41ee5096d5161d58c75ceba736d16e")',
  'source=g.wind.atlas.inputs()[0]',
  'print(g.encode(dict(**source,cases=[r for r in old["rows"] if r["example"]=="forecast"])).decode())'
].join('\n')],{cwd:__dirname,maxBuffer:8*1024*1024}));
const html=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const layers=JSON.parse(html.split('const layers=')[1].split('\n')[0].trim().replace(/;$/,''));
const start=html.indexOf('{"sites":'),end=html.indexOf('\n',start);
assert(start>0&&end>start);
const data=JSON.parse(html.slice(start,end).trim().replace(/;$/,''));
assert(data.sites.length===sites.length&&sites.every((s,i)=>['id','state','lat','lon','coast','review','kind','fee_status']
  .every(k=>s[k]===data.sites[i][k])));

function replay(){
  const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));
  const counts={over:0,mixed:0,within:0,missing:0},routes=new Set(),issues=new Set();
  let deadlines=0;
  for(const r of cases){
    const {index,wait,scope,km}=r,[origin,destination]=r.pair.split('|');
    const o={origin,scope,wait,days:wait?6:5,radius:100,direction:'either'};
    const m=models[index],evaluate=extra=>P.evaluate(sites,m,{...o,...extra});
    const p=evaluate(),a=p.alternatives[0],before=JSON.stringify(p);
    assert(p.kind==='move'&&p.target===destination&&P.roadLimit(a)===km);
    const check=P.roadGaps(layers,p.home,a,km);
    assert.deepEqual(check.states,r.states);
    assert.equal(check.result,r.result);
    counts[r.result]++;
    const warning=P.roadWarning(layers,sites,p);
    assert.equal(!!warning,r.result==='over');
    assert.equal(JSON.stringify(p),before);
    if(!warning)continue;
    routes.add(r.pair);
    issues.add(index);
    assert.deepEqual(warning,{limit:km,shortest:Math.min(...check.km)});
    const trip={origin,destination,date:p.dates[P.departure(p)]};
    const latest=P.setupCutoff(p);
    if(latest){
      deadlines++;
      assert.deepEqual(P.roadWarning(layers,sites,evaluate({arrival:{...trip,hour:latest}})),warning);
      const late=evaluate({arrival:{...trip,hour:latest+1}});
      assert.equal(late.kind,'stay');
      assert.equal(P.roadWarning(layers,sites,late),null);
    }
    for(const [length,kind] of [[km,'move'],[km+1,'stay']]){
      const trial=evaluate({road:{...trip,km:length,blocked:false}});
      assert.equal(trial.kind,kind);
      assert.equal(P.roadWarning(layers,sites,trial),null);
    }
    assert.equal(evaluate({road:{...trip,km:null,blocked:true}}).kind,'stay');
    const issued=P.issue(sites,m,o,m.fetched);
    assert(issued.target===destination&&!issued.options.road);
  }
  assert.deepEqual(counts,{over:14,mixed:19,within:139,missing:9});
  assert.equal(routes.size,7);
  assert.equal(issues.size,6);
  assert.equal(deadlines,4);
  console.log('181 archived proposals, 14 warnings across seven routes and six issues. All manual boundaries passed.');
}

async function screen(browser,width){
  const sample=cases.filter(r=>r.index===25&&!r.wait&&r.scope==='free');
  const {km,pair,index}=sample.find(r=>r.result==='over'),[origin,target]=pair.split('|');
  const forecast=runs[index],url='https://atlas.invalid/index.html';
  const body=html.slice(0,start)+JSON.stringify({...data,forecast}).replaceAll('<','\\u003c')+
    ';\ndelete layers.previousIssue;Date.now=()=>'+Date.parse(forecast.fetched)+';'+html.slice(end);
  const p=await browser.newPage({offline:true,hasTouch:width<=390,viewport:{width,height:790},timezoneId:'Asia/Tokyo'});
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  p.setDefaultTimeout(4000);
  await p.route(url,r=>r.fulfill({contentType:'text/html;charset=utf-8',body}));
  await p.goto(url);
  const tap=s=>width<=390?p.tap(s):p.click(s);
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const verify=async shown=>{
    assert.equal(await p.isVisible('#roadAdvice'),shown);
    assert.equal(await p.isVisible('#enterRoad'),shown);
    assert.equal(await p.isVisible('#tripChoice .road-caution'),shown);
    assert.equal(await p.getAttribute('#savePlan','aria-describedby'),shown?'roadAdvice':null);
    assert(await p.locator('html,#tripDialog,.trip-actions,#roadAdvice,.road-caution').evaluateAll(
      els=>els.every(e=>e.scrollWidth<=e.clientWidth+1)));
  };
  await p.selectOption('#home',origin);
  await tap('#tripButton');
  await p.selectOption('#duration','5');
  for(const category of ['mixed','within','over']){
    await p.selectOption('#origin',sample.find(r=>r.result===category).pair.split('|')[0]);
    await verify(category==='over');
  }
  const min=Math.ceil(Math.min(...layers.roadGaps[pair].map(row=>row[1]))/1000);
  assert((await p.innerText('#roadAdvice')).includes(min+' km rounded up'));
  assert((await p.innerText('#roadAdvice')).includes(km+' km one way'));
  const summary='All four over the limit · Shortest estimate '+min+' km';
  assert.equal(await p.innerText('#roadNote .surface-test summary'),summary);
  if(width<=390)await tap('#enterRoad');
  else await p.press('#enterRoad','Enter');
  assert(await p.locator('#roadKm').evaluate(e=>e===document.activeElement&&
    e.getBoundingClientRect().top>0&&e.getBoundingClientRect().bottom<innerHeight));
  assert.equal(await p.inputValue('#roadKm'),'');
  await p.fill('#roadKm','0');
  assert(!await p.isVisible('#savePlan')&&!await p.isVisible('#roadAdvice'));
  await p.fill('#roadKm',String(km+1));
  await verify(false);
  assert.match(await p.innerText('#tripChoice h3'),/Stay at/);
  await p.fill('#roadKm','');
  await verify(true);
  await tap('#skipDrive');
  await verify(false);
  await tap('#skipDrive');
  await verify(true);
  await p.selectOption('#settledBy','9');
  await verify(true);
  await tap('#savePlan');
  const before=await saved(),original=JSON.parse(before)[0].plan;
  assert(original.target===target&&!original.options.road&&original.options.arrival.hour===9);
  assert(!/roadGaps|roadAdvice|roadWarning|INEGI/.test(before));
  await p.reload();
  await tap('#tripButton');
  assert.equal(await p.innerText('.drive-check .surface-test summary'),summary);
  await p.fill('#trialKm',String(km+1));
  await tap('#beforeDrive');
  assert(await p.isVisible('#driveResult'));
  assert.equal(await saved(),before);
  await tap('#replan');
  await p.selectOption('#origin',origin);
  await verify(true);
  await p.evaluate(pair=>{delete layers.roadGaps[pair]},pair);
  await p.selectOption('#settledBy','9');
  await verify(false);
  await tap('#cancelEdit');
  assert.equal(await saved(),before);
  await p.reload();
  await tap('#tripButton');
  await tap('#replan');
  await p.selectOption('#origin',origin);
  await verify(true);
  await p.fill('#roadKm',String(km));
  await verify(false);
  await tap('#savePlan');
  const history=JSON.parse(await saved());
  assert(history[0].plan.kind==='move'&&history[0].plan.options.road.km===km);
  assert.deepEqual(history[1].plan,original);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'warning, distance focus, edits, trials, offline reload and saved plans passed');
}

(async()=>{
  replay();
  const browser=await chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await screen(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
