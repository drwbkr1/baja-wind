// Compare each eligible road with the app's own distance entry on the same dates.
'use strict';
const {readFileSync}=require('node:fs');
const assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js'),Fit=require('./pick_fit.js');

function replay({sites,runs,layers}){
  const results=[];
  for(const [index,f] of runs.entries()){
    if(!f)continue;
    const m=W.build(f,sites,Date.parse(f.fetched));
    assert(!m.warning);
    for(const s of sites.filter(P.eligible)){
      const near=P.nearby(sites,s,100),origin=s.id;
      for(const days of [2,5,7]){
        const options={...P.defaults,days,origin},p=P.evaluate(sites,m,options);
        const {kind,target,dates}=p;
        const drives={},views={};
        for(const a of p.alternatives.filter(a=>!a.misses.length)){
          const drive={origin,destination:a.id,date:dates[0]};
          const run=extra=>P.evaluate(sites,m,{...options,drive,...extra});
          const selected=run({});
          assert(selected.kind==='move'&&selected.target===a.id);
          const warning=Fit.road(p,a.id,layers,sites);
          assert.deepEqual(warning?.kind==='missing'?null:warning,P.roadWarning(layers,sites,selected));
          const limit=P.roadLimit(a),minimum=P.minimumRoad(a);
          const trial=(km,blocked=false)=>{
            const r=run({road:{...drive,km,blocked}});
            assert.equal(r.alternatives[0].id,a.id);
            assert.equal(r.kind,!blocked&&km<=limit?'move':'stay');
            assert.equal(Fit.road(r,a.id,layers,sites),null);
            return r.kind==='move';
          };
          trial(null,true);
          const noEntry=limit<minimum;
          if(!noEntry)trial(limit);
          trial(Math.max(minimum,limit+1));
          const totals=P.roadTotals(layers,p.home,a);
          const fits=totals?totals.km.map(k=>Number.isInteger(k)&&k>0?trial(Math.max(minimum,k)):null):
            Array(4).fill(null);
          const road=noEntry?'no_entry':P.roadGaps(layers,p.home,a,limit)?.result||'missing';
          drives[a.id]={limit:noEntry?0:limit,fits,road,warning:warning?.kind||null};
        }
        for(const [name,pool] of Object.entries({wide:sites,near,near_free:near.filter(W.feeFilters.free)})){
          const cards=W.shortlist(pool,m,1,'daytime',days).picks;
          for(const x of cards){
            const span=W.period(m.bySite[x.id],1,days).days.map(d=>d.date);
            const warning=Fit.road(p,x.id,layers,sites);
            const fit=Fit.status(p,x.id,span,{warning});
            assert.equal(fit.road||null,drives[x.id]?.warning||null);
            assert.equal(['target','alternative'].includes(fit.code),!!drives[x.id]);
          }
          views[name]=cards.map(s=>s.id);
        }
        results.push({index,days,origin,kind,target,dates,views,drives});
      }
    }
  }
  return results;
}

if(require.main!==module){
  module.exports={replay};
}else if(process.argv.includes('--replay')){
  process.stdout.write(JSON.stringify(replay(JSON.parse(readFileSync(0,'utf8')))));
}else{
  browserChecks().catch(e=>{console.error(e);process.exitCode=1});
}

async function browserChecks(){
  return require('./check_pick_fit.js').browserChecks(check);
}

async function check(browser,html,width){
  const url='https://atlas.invalid/index.html',mobile=width<400,errors=[];
  const p=await browser.newPage({offline:true,viewport:{width,height:740},hasTouch:mobile,timezoneId:'Asia/Tokyo'});
  p.setDefaultTimeout(4000);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  await p.route(url,r=>r.fulfill({body:html,contentType:'text/html;charset=utf-8'}));
  await p.goto(url);
  const tap=s=>mobile?p.tap(s):p.click(s);
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const fits=()=>p.evaluate(()=>Array.from(document.querySelectorAll(
    'html,#trip,#tripTitle,#tripStatus,.pick-name,.pick-card,#tripChoice,.trip-row,#tripDialog'))
    .every(n=>n.scrollWidth<=n.clientWidth+1));
  const current=await p.evaluate(()=>{
    const rows=sites.filter(Planner.eligible).map(s=>{
      const r=Planner.evaluate(sites,outlook,{origin:s.id,days:5});
      if(r.kind!=='move')return null;
      const w=Planner.roadWarning(layers,sites,r);
      return {id:s.id,kind:w?.kind,limit:w?.limit,shortest:w?.shortest,count:r.alternatives.filter(a=>!a.misses.length).length};
    }).filter(Boolean);
    return {long:rows.find(x=>x.kind==='over'),other:rows.find(x=>!x.kind&&x.count>1)};
  });
  const {long,other}=current;
  assert(long&&other);
  const clear=async()=>{
    assert.equal(await p.locator('#trip.road-long,[data-fit][data-road]').count(),0);
    assert(!/Shortest map estimate|Saved limit/.test(await p.innerText('#tripStatus')));
  };
  await p.selectOption('#home',long.id);
  assert.equal(await p.innerText('#tripButton'),'Check drive');
  assert.match(await p.innerText('#tripTitle'),/Drive may be too long/);
  assert((await p.innerText('#tripStatus')).includes('Shortest map estimate '+long.shortest+' km · Limit '+long.limit+' km'));
  assert.equal(await p.getAttribute('[data-fit=target]','data-road'),'over');
  assert(await fits());
  await p.selectOption('#pickLength','1');await clear();
  await p.selectOption('#pickLength','5');
  await p.selectOption('#home',other.id);
  assert.equal(await p.getAttribute('[data-fit=alternative]','data-road'),'over');
  assert.equal(await p.getAttribute('[data-fit=target]','data-road'),null);
  assert.doesNotMatch(await p.innerText('#tripTitle'),/Drive may be too long/);
  assert.equal(await p.innerText('#tripButton'),'Review & save');
  // Alter only the alternate road in disposable memory. Its caution must never
  // migrate to the actual target, even if both cards pass the wind tests.
  for(const [offsets,expected] of [[[3,4,1,2],'over'],[[0,2,-1,1],'surface'],[null,null]]){
    const changed=await p.evaluate(offsets=>{
      const r=Planner.evaluate(sites,outlook,{origin:home.id,days:5});
      const a=r.alternatives[1],key=home.id+'|'+a.id;
      if(offsets){
        const table=layers.crossings[key]?layers.crossings:layers.otherRoads;
        table[key]=offsets.map(n=>Planner.roadLimit(a)+n);
        layers.roadGaps[key]=table[key].map(n=>[n*1000,n*1000]);
      }else delete layers.roadGaps[key];
      compare();
      return document.querySelector('[data-fit=alternative]')?.dataset.id===a.id;
    },offsets);
    assert(changed);
    assert.equal(await p.getAttribute('[data-fit=alternative]','data-road'),expected);
    assert.equal(await p.getAttribute('[data-fit=target]','data-road'),null);
    assert.equal(await p.locator('#trip.road-long').count(),0);
    assert(await fits());
  }
  await p.reload();
  await p.selectOption('#home',long.id);
  // A wider match cannot speak for a missing entrance in the narrow search.
  await p.evaluate(()=>{
    const r=Planner.evaluate(sites,outlook,{origin:home.id,days:5});
    const key=home.id+'|'+r.target;
    const table=layers.crossings[key]?layers.crossings:layers.otherRoads;
    table[key].splice(0,2,'endpoint','endpoint');
    layers.roadGaps[key].splice(0,2,null,null);
    compare();
  });
  assert.equal(await p.getAttribute('[data-fit=target]','data-road'),'missing');
  assert.match(await p.innerText('#tripStatus'),/Road match only at 3 km/);
  assert.doesNotMatch(await p.innerText('#tripTitle'),/Drive may be too long/);
  await tap('#tripButton');
  assert.match(await p.innerText('#tripChoice'),/Incomplete road data/);
  assert.equal(await p.locator('#roadAdvice').count(),0);
  await tap('#closeTrip');
  await p.reload();
  await p.selectOption('#home',long.id);
  if(mobile)await tap('#tripButton');else await p.press('#tripButton','Enter');
  assert(await p.evaluate(()=>document.activeElement===$('tripChoice').querySelector('h3')));
  assert.match(await p.innerText('#tripChoice'),/Drive may be too long/);
  assert((await p.innerText('#roadAdvice')).includes(long.shortest+' km'));
  assert.equal(await p.inputValue('#roadKm'),'');
  assert(await fits());
  await p.fill('#roadKm',String(long.shortest));
  assert.match(await p.innerText('#tripChoice'),/Stay at/);
  assert.equal(await p.locator('#roadAdvice').count(),0);
  await p.fill('#roadKm',String(long.limit));
  assert.doesNotMatch(await p.innerText('#tripChoice'),/Stay at|Drive may be too long|All four map/);
  await p.fill('#roadKm','');
  assert.match(await p.innerText('#tripChoice'),/Drive may be too long/);
  await tap('#savePlan');
  await p.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  if(await p.isVisible('#tripDialog'))await p.keyboard.press('Escape');
  const data=await saved();
  assert(!JSON.parse(data)[0].plan.options.road);
  assert(!/roadGaps|roadSummary|Shortest map estimate/.test(data));
  await p.reload();
  assert.match(await p.innerText('#tripTitle'),/Check saved drive/);
  assert((await p.innerText('#tripStatus')).includes('Saved limit '+long.limit+' km'));
  assert.equal(await p.getAttribute('#trip','data-state'),'held');
  assert.equal(await p.locator('[data-fit]').count(),0);
  assert(await fits());
  await p.selectOption('#home',other.id);await clear();
  await p.selectOption('#home',long.id);
  await p.evaluate(()=>{Date.now=()=>Date.parse(forecast.fetched)+48*3600000;refreshScores()});
  await clear();
  assert.equal(await saved(),data);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'road limits, alternative pins, manual veto, saved priority and expiry passed');
}
