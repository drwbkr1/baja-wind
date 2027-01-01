// Compare short stays on the exact selected drive with independent two-pin previews.
'use strict';
const assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js'),S=require('./short_stay.js'),R=require('./setup_range.js');

function replay({sites,runs,cases}){
  const models=runs.map(r=>r&&W.build(r,sites,Date.parse(r.fetched)));
  return cases.map(({index,origin,target,dates})=>{
    const model=models[index],pair=[origin,target].map(k=>sites.find(s=>s.id===k));
    const drive={origin,destination:target,date:dates[0]};
    const base=P.evaluate(sites,model,{origin,days:5,drive});
    assert.deepEqual(base.dates,dates);
    const view=S.compare(sites,model,base,R.compare(base));
    assert(view&&view.last>=12);
    const byHour=[];
    for(let hour=9;hour<=17;hour++){
      const p=P.evaluate(sites,model,{origin,days:5,drive,arrival:{...drive,hour}});
      assert.equal(p.kind==='move',hour<=view.last);
      const before=JSON.stringify(p);
      const shorter=S.compare(sites,model,p,R.compare(p));
      assert.equal(!!shorter,p.kind==='move');
      assert.equal(JSON.stringify(p),before);
      byHour.push(shorter);
    }
    const tests=view.rows.map(({days,by,reason,low,high},j)=>{
      const q=P.evaluate(pair,model,{origin,days});
      const ranked=P.evaluate(sites,model,{origin,days});
      assert.deepEqual(q.dates,dates.slice(0,days));
      const b=q.alternatives[0];
      assert.equal(b.id,target);
      assert.equal(b.misses[0]??null,reason);
      const gains=[],passes=[];
      for(let hour=9;hour<=17;hour++){
        const balance=P.hourBalance(q,hour);
        const gain=balance.low-balance.stay;
        const trial=P.evaluate(pair,model,{origin,days,arrival:{...drive,hour}});
        const pass=trial.kind==='move';
        assert.equal(pass,by!==null&&hour<=by);
        assert.equal(trial.kind==='unavailable',q.kind!=='move');
        const row=byHour[hour-9]?.rows[j];
        if(row){
          assert.equal(row.date,dates[days-1]);
          assert.equal(row.low,gain);
          assert.equal(row.high,gain);
          assert.equal(row.reason,b.misses[0]??(pass?null:'travel'));
        }
        gains.push(gain);
        passes.push(pass);
      }
      assert.equal(high,gains[0]);
      assert.equal(low,gains[view.last-9]);
      return {days,gains,passes,first:ranked.target===target,reason:reason??(passes[3]?null:'travel')};
    });
    return {index,origin,target,tests};
  });
}

if(process.argv.includes('--replay')){
  process.stdout.write(JSON.stringify(replay(JSON.parse(require('node:fs').readFileSync(0,'utf8')))));
}else{
  require('./check_pick_fit.js').browserChecks(check).catch(e=>{console.error(e);process.exitCode=1});
}

async function check(browser,html,width){
  const url='https://atlas.invalid/index.html',touch=width<400,errors=[];
  const p=await browser.newPage({offline:true,viewport:{width,height:800},hasTouch:touch,timezoneId:'Asia/Tokyo'});
  p.setDefaultTimeout(7500);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  await p.route(url,r=>r.fulfill({body:html,contentType:'text/html;charset=utf-8'}));
  await p.goto(url);
  const section='#tripChoice .short-stay',summary=section+' > summary';
  const tap=s=>touch?p.tap(s):p.click(s);
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const open=async()=>{
    await tap('#tripButton');
    assert.equal(await p.isVisible(section+' table'),false);
    if(touch)await tap(summary);
    else{await p.focus(summary);await p.keyboard.press('Enter')}
    assert(await p.isVisible(section+' table'));
  };
  const fit=async()=>assert.deepEqual(await p.locator(
    'html,#tripDialog,#tripContent,#tripChoice,.short-stay,.short-stay :is(summary,table,td,th)')
    .evaluateAll(nodes=>nodes.filter(el=>el.scrollWidth>el.clientWidth+1).map(el=>el.id||el.tagName)),[]);
  const examples=await p.evaluate(()=>{
    const found={};
    for(const s of sites.filter(Planner.eligible)){
      const evaluate=days=>Planner.evaluate(sites,outlook,{origin:s.id,days});
      const base=evaluate(5),short=evaluate(3);
      if(short.kind==='move'&&Planner.setupCutoff(short)===14)found.early=s.id;
      if(base.kind!=='move')continue;
      const gains=Planner.hourBalance(base,12).rows.slice(1).map(r=>r.high-r.stay);
      if(gains.join()==='11,10,16,20')found.map=s.id;
      if(gains.join()==='10,12,20,24'&&short.target!==base.target)found.other={id:s.id,to:base.target};
    }
    return found;
  });
  const values=()=>p.locator(section+' tbody td:nth-child(2)').allTextContents();
  const select=async(id,n)=>{
    await p.selectOption('#home',id);
    await p.selectOption('#pickLength',String(n));
  };
  await select(examples.early,3);
  await open();
  assert.match(await p.innerText(section),/9 AM to 2 PM/);
  assert.deepEqual(await values(),['+3 to +8 h','+3 to +8 h']);
  await fit();
  await p.selectOption('#settledBy','15');
  assert.equal(await p.locator(section).count(),0);
  await tap('#closeTrip');
  await select(examples.map,5);
  await open();
  await p.selectOption('#settledBy','12');
  assert(await p.isVisible(section+' table'));
  assert.deepEqual(await values(),['+11 h','+10 h','+16 h','+20 h']);
  assert.match(await p.innerText(section),/All 4 estimates too long\s+Limit 101 km/);
  await fit();
  await p.fill('#roadKm','100');
  assert.doesNotMatch(await p.innerText(section),/estimates/);
  assert.equal(await p.locator(section+' .limit').count(),0);
  await fit();
  await p.fill('#roadKm','1');
  assert.equal(await p.locator(section).count(),0);
  await p.fill('#roadKm','');
  await tap('#skipDrive');
  assert.equal(await p.locator(section).count(),0);
  await tap('#closeTrip');
  await select(examples.other.id,5);
  const row='.stop[data-id="'+examples.other.to+'"]';
  if(await p.getAttribute(row,'aria-expanded')!=='true')await tap(row);
  if(!await p.isVisible('#outingSetup'))await tap('#outing > summary');
  await p.selectOption('#outingSetup','12');
  await tap('#outing .trip-match button');
  const selected=await p.inputValue('#duration');
  await tap(summary);
  assert.deepEqual(await values(),['+10 h','+12 h','+20 h','+24 h']);
  assert.equal(await p.inputValue('#duration'),selected);
  assert.equal(await saved(),null);
  await fit();
  await tap('#savePlan');
  const original=await saved(),plan=JSON.parse(original)[0].plan;
  assert.equal(plan.target,examples.other.to);
  assert.equal(plan.dates.length,5);
  assert.equal(plan.options.arrival.hour,12);
  await p.reload();
  await tap('#tripButton');
  assert.equal(await p.locator('.short-stay').count(),0);
  assert.equal(await saved(),original);
  await tap('#closeTrip');
  await p.evaluate(()=>{forecast={...forecast,conflict:true};refreshScores()});
  await tap('#tripButton');
  assert.equal(await p.locator('.short-stay').count(),0);
  assert.equal(await saved(),original);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'shorter stays, cutoff, roads, alternate rank, map, save, conflict and offline checks passed');
}
