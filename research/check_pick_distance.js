// The replay uses the shipped shortlist and planner. Browser profiles are disposable.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js');

function replay({sites,runs}){
  const result=[];
  const cards=rows=>rows.map(s=>s.id);
  for(const [index,run] of runs.entries()){
    if(!run)continue;
    const model=W.build(run,sites,Date.parse(run.fetched));
    assert.ok(!model.warning);
    const picks=rows=>W.shortlist(rows,model,1,'daytime',5).picks;
    const hours=s=>W.period(model.bySite[s.id],1,5).comfort.comfortable;
    for(const scope of ['all','free','beach']){
      const filtered=sites.filter(W.feeFilters[scope]);
      const broad=picks(filtered);
      for(const origin of sites.filter(P.eligible)){
        const nearby=picks(P.nearby(filtered,origin,100)),lead=nearby[0];
        const plan=P.evaluate(sites,model,{...P.defaults,days:5,origin:origin.id,
          scope:scope==='all'?P.defaults.scope:scope});
        const valid=plan.alternatives.filter(a=>!a.misses.length);
        const alt=lead&&valid.find(a=>a.id===lead.id);
        const row={index,origin:origin.id,scope,wide:cards(broad),local:cards(nearby),
          kind:plan.kind,target:plan.target,dates:plan.dates,passing:cards(valid).sort(),
          noon:!!alt&&P.travel(alt,5,12).net>=5};
        if(lead){
          const first=model.bySite[lead.id].days[1];
          const lost=first.hours.filter(h=>h.hour>=9&&h.hour<12&&h.score>=W.comfortCutoff).length;
          row.gain=hours(lead)-hours(origin);
          row.afterSetup=lead===origin?0:row.gain-lost;
        }
        result.push(row);
      }
    }
  }
  return result;
}
if(process.argv.includes('--replay')){
  process.stdout.write(JSON.stringify(replay(JSON.parse(require('node:fs').readFileSync(0,'utf8')))));
}else{
  (async()=>{
    const browser=await require('playwright-core').chromium.launch({headless:true});
    try{for(const width of [320,390,768,1366])await check(browser,width)}
    finally{await browser.close()}
  })().catch(e=>{console.error(e);process.exitCode=1});
}

async function check(browser,width){
  const touch=width<741;
  const p=await browser.newPage({offline:true,hasTouch:touch,timezoneId:'Asia/Tokyo',
    viewport:{width,height:width===320?640:850}});
  const errors=[];
  p.setDefaultTimeout(5000);
  p.on('pageerror',()=>errors.push('Page error'));
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  const tap=s=>touch?p.tap(s):p.click(s);
  const file=require('node:path').resolve(__dirname,'../data/sites/index.html');
  await p.goto(require('node:url').pathToFileURL(file).href);
  const [id,other]=await p.evaluate(()=>{
    Date.now=()=>Date.parse(forecast.fetched);
    refreshScores();
    const pool=sites.filter(Planner.eligible);
    const origin=pool.find(s=>!pool.some(t=>Wind.freeBeach(t)&&Planner.distance(s,t)<=100));
    const far=pool.find(t=>Planner.distance(t,origin)>150&&Wind.freeBeach(t));
    return [origin.id,far.id];
  });
  const control='#pickRadius';
  const fits=()=>p.evaluate(()=>['html','.pick-tools','#pickRadius','.pick-card','.pick-name']
    .every(q=>[...document.querySelectorAll(q)].every(e=>e.scrollWidth<=e.clientWidth+1)));
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const labels=()=>p.evaluate(()=>{
    const from=center||home;
    return [...document.querySelectorAll('.pick-card')].every((el,i)=>{
      const s=picks[i],km=Planner.distance(from,s);
      const label=s===from?(s===home?'Current camp':'Search center'):(km<1?'<1':Math.round(km))+' km direct';
      return el.dataset.id===s.id&&el.querySelector('.pick-away').textContent===label&&
        el.querySelector('.pick-score').textContent===String(Math.round(stayFor(s.id).comfort[metric]));
    });
  });
  const view=()=>p.evaluate(()=>[cx,cy,mapScale()]);
  assert(await p.isHidden(control));
  assert.equal(await p.locator('.pick-away').count(),0);
  await p.selectOption('#home',id);
  assert.equal(await p.innerText(control),'Near my camp');
  assert.ok(await labels()&&await fits());
  await tap('#tripButton');await tap('#savePlan');
  await p.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  if(await p.isVisible('#tripDialog'))await p.keyboard.press('Escape');
  const plan=await saved();
  await tap('#starsOnly');
  await p.selectOption('#pickLength','date2-3');
  const range=await p.innerText('#stayCaption');
  // An open card must not steal the center from the "my camp" shortcut.
  await p.evaluate(other=>choose(sites.find(s=>s.id===other),true),other);
  await tap(control);
  assert.equal(await p.inputValue('#nearCenter'),id);
  assert.equal(await p.innerText('#stayCaption'),range);
  assert.equal(await p.inputValue('#nearKm'),'100');
  assert.match(await p.innerText(control),/100 km from camp/);
  assert.ok(await p.evaluate(()=>Places.starred()&&selected===null&&picks.length>0&&
    picks.every(s=>Planner.distance(s,home)<=100)&&visible.includes(home)&&
    $('recommend').getBoundingClientRect().top<innerHeight));
  assert.ok(await labels()&&await fits());
  await p.selectOption('#nearKm','25');
  assert.match(await p.innerText(control),/25 km/);
  await p.selectOption('#price','beach');
  assert.equal(await p.locator('.pick-card').count(),0);
  assert(await p.isVisible(control));
  await tap('#plus');
  const before=await view();
  await p.focus(control);await p.keyboard.press('Enter');
  const after=await view();
  assert(before.every((x,i)=>Math.abs(x-after[i])<.001));
  assert.equal(await p.inputValue('#price'),'beach');
  assert(await p.isHidden('#nearBar'));
  assert.ok(await p.evaluate(()=>picks.length&&picks.every(Wind.freeBeach)));
  await tap(control);
  await p.selectOption('#nearCenter',other);
  assert.ok(await p.evaluate(()=>$('pickRadius').textContent.includes(center.name)&&center!==home));
  assert.ok(await labels()&&await fits());
  await p.selectOption('#home',other);
  assert.match(await p.innerText(control),/from camp/);
  await p.selectOption('#home','');
  assert.ok(await labels()&&await fits());
  await tap(control);
  assert(await p.isHidden(control));
  assert.ok(await p.evaluate(()=>document.activeElement===$('pickLength')));
  await p.selectOption('#home',id);
  await tap('#reset');
  await p.evaluate(()=>{Date.now=()=>Date.parse(forecast.fetched)+48*3600000;refreshScores()});
  assert.equal(await p.locator('.pick-card').count(),0);
  await tap(control);
  assert.equal(await p.inputValue('#nearCenter'),id);
  assert.equal(await p.locator('.pick-card').count(),0);
  await tap(control);
  assert.equal(await saved(),plan);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'local and broad picks, filters, distance labels, map scale, saved plan and stale forecast passed');
}
