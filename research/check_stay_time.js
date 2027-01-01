// Exercise the same stay explanation in historical forecasts and in the offline atlas.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js'),S=require('./stay_time.js');

function replay({sites,runs,layers}){
  const output=[];
  for(const [index,f] of runs.entries()){
    if(!f)continue;
    const model=W.build(f,sites,Date.parse(f.fetched));
    for(const camp of sites.filter(P.eligible)){
      const origin=camp.id;
      for(let days=2;days<=7;days++){
        const p=P.evaluate(sites,model,{origin,days});
        const facts=P.stayFacts(p);
        const shown=S.compare(sites,model,p,layers);
        assert.equal(!!shown,p.kind==='stay');
        const ranked=p.alternatives.map((a,i)=>{
          const target=a.id;
          const q=P.evaluate(sites.filter(s=>[origin,target].includes(s.id)),model,p.options);
          assert.deepEqual(q.alternatives[0],a);
          if(!a.misses.length)return {target,misses:[]};
          const view=S.compare(sites,model,q,layers);
          assert(view);
          if(i===0){
            assert.deepEqual(view,shown);
            assert.deepEqual(a.misses,facts.misses);
            assert.equal(a.wins,facts.wins);
          }
          return {target,misses:a.misses,wins:a.wins,...view};
        });
        output.push({index,origin,days,dates:p.dates,kind:p.kind,ranked});
      }
    }
  }
  return output;
}
if(process.argv.includes('--replay')){
  process.stdout.write(JSON.stringify(replay(JSON.parse(require('node:fs').readFileSync(0,'utf8')))));
}
else{
  require('./check_pick_fit.js').browserChecks(check).catch(e=>{
    console.error(e.message.slice(0,140),e.stack.split('\n').filter(s=>s.includes('check_stay_time.js:')));
    process.exitCode=1;
  });
}

async function check(browser,html,width){
  const url='https://atlas.invalid/index.html',touch=width<700,errors=[];
  const p=await browser.newPage({offline:true,viewport:{width,height:820},hasTouch:touch,timezoneId:'Asia/Tokyo'});
  p.setDefaultTimeout(6500);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  await p.route(url,r=>r.fulfill({body:html,contentType:'text/html;charset=utf-8'}));
  await p.goto(url);
  await p.evaluate(()=>Pins.ready());
  const tap=sel=>touch?p.tap(sel):p.click(sel);
  const state=()=>p.evaluate(()=>JSON.stringify([home.id,zoom,cx,cy,picks.map(s=>s.id),
    $('pickLength').value,Places.starred(),localStorage.getItem('baja.wind.plans.v1')]));
  const choose=async(id,n)=>{
    await p.selectOption('#home',id);
    await p.selectOption('#pickLength',String(n));
    await tap('#whyStay');
  };
  const fit=async()=>assert.deepEqual(await p.locator(
    'html,#trip,#stayWhy,#tripContent,#tripChoice,.stay-detail,.stay-dates,.stay-hours,.stay-counts,.stay-counts table,.setup-gains th,.setup-gains td')
    .evaluateAll(els=>els.filter(e=>e.clientWidth&&e.scrollWidth>e.clientWidth+1).map(e=>e.tagName)),[]);
  const examples=await p.evaluate(()=>{
    const found={};
    for(const s of sites.filter(Planner.eligible)){
      for(const days of [4,5,7]){
        const plan=Planner.evaluate(sites,outlook,{origin:s.id,days});
        if(plan.kind!=='stay')continue;
        const a=plan.alternatives[0];
        if(days===4&&a.misses.length===3&&a.hoursGained===4)found.several=s.id;
        if(days===5&&a.misses.join()==='daytime'&&a.hoursGained===8)found.one=s.id;
        if(days===7&&a.hoursGained<0)found.loss=s.id;
      }
    }
    return found;
  });
  await tap('#starsOnly');
  const details='#tripChoice .stay-detail';
  const times=scope=>p.locator(scope+' .setup-gains tbody tr:last-child td').allTextContents();
  const expand=async()=>{
    await tap('#tripButton');
    const summary=details+' > summary';
    assert(!await p.isVisible(details+' .stay-hours'));
    if(touch)await tap(summary);
    else{await p.focus(summary);await p.keyboard.press('Enter')}
    assert(await p.isVisible(details+' .stay-hours'));
  };
  await choose(examples.several,4);
  const before=await state();
  assert.deepEqual(await times('#stayWhy'),['+4 h','+1 h','−2 h','−2 h']);
  assert.equal(await p.locator('#stayWhy li').count(),3);
  await fit();
  await expand();
  assert.deepEqual(await times(details),await times('#stayWhy'));
  assert.deepEqual(await p.locator(details+' li').allTextContents(),await p.locator('#stayWhy li').allTextContents());
  assert.equal(await p.locator(details+' .stay-hours .enough').count(),1);
  assert.match(await p.innerText(details),/After 9 AM, the gain falls below \+4 h/);
  assert.equal(await p.locator('#roadKm,#settledBy').count(),0);
  await fit();
  await tap('#closeTrip');
  assert.equal(await state(),before);
  await choose(examples.loss,7);
  assert.equal(await p.locator('#stayWhy .stay-counts').count(),0);
  assert.equal(await p.locator('#stayWhy .stay-dates>div').count(),7);
  assert.match(await p.innerText('#stayWhy'),/moving adds no comfortable hours/);
  await expand();
  await fit();
  await tap('#closeTrip');
  await choose(examples.one,5);
  const initial=await state();
  const counts=scope=>p.locator(scope+' .stay-counts tbody td').allTextContents();
  const want=await p.evaluate(()=>{
    const q=Planner.evaluate(sites,outlook,{origin:home.id,days:5});
    const a=q.alternatives[0];
    return [String(q.home.hours),String(a.hours),q.home.daytime.toFixed(1),a.daytime.toFixed(1)];
  });
  assert.deepEqual(await counts('#stayWhy'),want);
  assert.match(await p.innerText('#stayWhy .stay-counts'),/all 40 scores/);
  await fit();
  assert.match(await p.innerText('#tripTitle'),/small Daytime gain/);
  assert.match(await p.innerText('#stayWhy'),/Even a short drive needs at least 15 points/);
  assert.deepEqual(await times('#stayWhy'),['+8 h','+5 h','+2 h','+2 h']);
  await expand();
  assert.deepEqual(await counts(details),want);
  assert.equal(await state(),initial);
  await fit();
  assert.match(await p.innerText(details),/After noon, the gain falls below \+5 h/);
  await tap('#savePlan');
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const first=await saved(),stored=JSON.parse(first)[0].plan;
  assert.equal(stored.kind,'stay');
  assert.equal(stored.options.arrival,undefined);
  assert.equal(stored.options.road,undefined);
  await p.reload();
  assert(!await p.isVisible('#whyStay'));
  await tap('#tripButton');
  assert.equal(await p.locator('.stay-detail,.stay-hours,.stay-counts').count(),0);
  assert.equal(await saved(),first);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'matching stay reasons, setup hours, signed losses, layout, saved stay and map passed');
}
