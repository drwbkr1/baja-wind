// Exercise the shipped planner and card explanations on the archived roster.
'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const W=require('./wind.js'),P=require('./planner.js'),Fit=require('./pick_fit.js');

function replay({sites,runs}){
  const rows=[];
  for(const [index,f] of runs.entries()){
    if(!f)continue;
    const model=W.build(f,sites,Date.parse(f.fetched));
    assert(!model.warning);
    for(const origin of sites.filter(P.eligible)){
      const near=P.nearby(sites,origin,100);
      const pools={wide:sites,near,near_free:near.filter(W.feeFilters.free)};
      for(const days of [2,5,7]){
        const plan=P.evaluate(sites,model,{...P.defaults,days,origin:origin.id});
        const {kind,target,dates}=plan;
        for(const metric of ['daytime','general']){
          const views={};
          for(const [view,pool] of Object.entries(pools)){
            const cards=W.shortlist(pool,model,1,metric,days).picks;
            const items=cards.map(s=>{
              const span=W.period(model.bySite[s.id],1,days).days.map(d=>d.date);
              const fit=Fit.status(plan,s.id,span);
              assert(fit);
              return {id:s.id,fit,km:P.distance(origin,s)};
            });
            views[view]={cards:items.map(({id,fit})=>[id,fit.code]),all_far:Fit.allFar(plan,items)};
          }
          rows.push({index,days,origin:origin.id,metric,kind,target,dates,views});
        }
      }
    }
  }
  return rows;
}
if(require.main!==module){
  module.exports={browserChecks};
}else if(process.argv.includes('--replay')){
  process.stdout.write(JSON.stringify(replay(JSON.parse(readFileSync(0,'utf8')))));
}else{
  browserChecks().catch(e=>{console.error(e);process.exitCode=1});
}

async function browserChecks(checkPage=check){
  const {resolve}=require('node:path'),{execFileSync}=require('node:child_process');
  const file=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
  const begin=file.indexOf('{"sites":'),end=file.indexOf('\n',begin);
  assert(begin>0&&end>begin);
  const data=JSON.parse(file.slice(begin,end).trim().replace(/;$/,''));
  // Fix both the roster and the clock even after new forecasts arrive.
  const fixture=JSON.parse(execFileSync('python',['-c',
    'import json,gain_hours; a=gain_hours.inputs()[0]; print(json.dumps(dict(sites=a["sites"],forecast=a["runs"][28])))'
  ],{cwd:__dirname,encoding:'utf8',maxBuffer:4*1024*1024}));
  const asof=fixture.forecast.fetched.slice(0,19);
  const html=file.slice(0,begin)+JSON.stringify({...data,...fixture,asof,stations:{}}).replaceAll('<','\\u003c')+
    ';\ndelete layers.previousIssue;Date.now=()=>'+Date.parse(fixture.forecast.fetched)+';'+file.slice(end);
  const browser=await require('playwright-core').chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await checkPage(browser,html,width)}
  finally{await browser.close()}
}

async function check(browser,html,width){
  const url='https://atlas.invalid/index.html',mobile=width<400,errors=[];
  const p=await browser.newPage({offline:true,viewport:{width,height:820},hasTouch:mobile,timezoneId:'Asia/Tokyo'});
  p.setDefaultTimeout(4000);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  await p.route(url,r=>r.fulfill({body:html,contentType:'text/html;charset=utf-8'}));
  await p.goto(url);
  const tap=s=>mobile?p.tap(s):p.click(s);
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const codes=()=>p.locator('.pick-card').evaluateAll(nodes=>nodes.map(n=>n.dataset.fit||''));
  const clear=async()=>{
    assert.equal(await p.innerText('#pickLimit'),'');
    assert.equal(await p.locator('.pick-card[data-fit],.pick-fit:not(:empty)').count(),0);
  };
  const fits=()=>p.evaluate(()=>Array.from(document.querySelectorAll(
    'html,#winners,.pick-name,.pick-card,.pick-fee,#pickLimit')).every(n=>n.scrollWidth<=n.clientWidth+1));
  const [mixed,far]=await p.evaluate(()=>{
    const pool=sites.filter(Planner.eligible);
    const mixed=pool.find(s=>{
      const r=Planner.evaluate(sites,outlook,{origin:s.id,days:5});
      return r.kind==='move'&&r.target===picks[1].id;
    });
    const far=pool.find(s=>picks.every(t=>Planner.distance(s,t)>300));
    return [mixed?.id,far?.id];
  });
  assert(mixed&&far);
  await clear();
  const before=await p.evaluate(()=>picks.map(s=>s.id));
  await p.selectOption('#home',mixed);
  assert.deepEqual(await codes(),['radius','target','scope']);
  assert.deepEqual(await p.evaluate(()=>picks.map(s=>s.id)),before);
  assert.match(await p.innerText('[data-fit=target]'),/All 4 estimates over limit/);
  assert.match(await p.innerText('[data-fit=scope]'),/Paid.*Outside free preview/s);
  assert.equal(await p.innerText('[data-fit=target] strong'),await p.innerText('#tripTitle button'));
  assert(await p.evaluate(()=>{
    const north=km=>({lat:home.lat+km*180/(6371*Math.PI),lon:home.lon});
    return pickDistance(north(100.2)).includes('&gt;100 km direct')&&
      pickDistance(north(99.8)).includes('>100 km direct');
  }));
  assert(await fits());
  await tap('[data-fit=target]');
  assert.equal(await p.getAttribute('[data-fit=target]','aria-pressed'),'true');
  await p.selectOption('#home',far);
  assert.match(await p.innerText('#pickLimit'),/All three picks are over 100 km from camp/);
  assert.deepEqual(await codes(),['','','']);
  assert(await fits());
  await p.selectOption('#pickLength','date3');await clear();
  await p.selectOption('#pickLength','date2-3');
  assert((await codes()).some(Boolean)||await p.innerText('#pickLimit'));
  await p.selectOption('#pickLength','5');
  await p.fill('#q','no-such-match');await clear();
  await p.fill('#q','');
  await p.selectOption('#home',mixed);
  const lead=await p.innerText('[data-fit=radius] strong');
  await p.fill('#q',lead);
  assert.deepEqual(await codes(),['radius']);
  assert.match(await p.innerText('#tripStatus'),/Hidden by filters/);
  assert.equal(await p.innerText('#pickLimit'),'');
  await p.fill('#q','');
  await tap('#pickRadius');
  assert.equal(await p.inputValue('#nearCenter'),mixed);
  assert(!(await codes()).includes('radius'));
  await p.selectOption('#price','free');
  assert((await codes()).includes('target')&&!(await codes()).includes('scope'));
  await tap('#more');await tap('[data-rank=general]');
  assert(await fits());
  await tap('[data-rank=daytime]');
  await p.selectOption('#price','');
  await p.selectOption('#nearCenter',before[0]);
  assert.match(await p.innerText('[data-fit=radius] .pick-fit >> nth=0'),/Over 100 km from camp/);
  assert(await fits());
  await tap('#pickRadius');
  await p.selectOption('#home','');await clear();
  await p.selectOption('#home',mixed);
  assert.deepEqual(await codes(),['radius','target','scope']);
  await p.evaluate(()=>{Date.now=()=>Date.parse(forecast.fetched)+48*3600000;refreshScores()});
  await clear();
  await p.reload();
  await p.selectOption('#home',mixed);
  await tap('#tripButton');await tap('#savePlan');
  await p.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  if(await p.isVisible('#tripDialog'))await p.keyboard.press('Escape');
  const plan=await saved();
  await clear();
  await p.selectOption('#home',far);await clear();
  await tap('#pickRadius');await clear();
  await p.reload();await clear();
  assert.equal(await saved(),plan);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'card reasons, shared distance note, dates, filters, center, stale and saved priority passed');
}
