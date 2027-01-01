// Offline replay of the original drive at every whole setup hour. No plan storage.
'use strict';
const assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js'),RangeView=require('./setup_range.js');

function replay({sites,runs,cases}){
  const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));
  return cases.map(({index,origin,target,days,dates})=>{
    const model=models[index],opts={origin,days};
    const drive={origin,destination:target,date:dates[0]};
    const evaluate=options=>{
      const p=P.evaluate(sites,model,options,{preview:true});
      const plan=P.issue(sites,model,options,model.fetched);
      assert(P.valid(plan));
      assert.deepEqual(p.dates,dates);
      assert.equal(p.alternatives[0].id,target);
      assert.equal(plan.kind,p.kind);
      assert.equal(plan.target,p.target);
      const saved=JSON.stringify(plan);
      const view=RangeView.compare(p);
      assert(view);
      assert.deepEqual(RangeView.compare(JSON.parse(saved)),view);
      assert.equal(JSON.stringify(plan),saved);
      return {view,pass:p.kind==='move'};
    };
    const {view,pass}=evaluate(opts);
    assert(pass);
    const trials=[];
    for(let hour=9;hour<=17;hour++){
      const r=evaluate({...opts,drive,arrival:{...drive,hour}});
      const {cutoff,stay,low,high}=r.view;
      assert.equal(cutoff,null);
      assert.equal(stay,view.stay);
      assert.equal(low,high);
      trials.push({hour,pass:r.pass,move:low});
    }
    const {stay,low,high,cutoff,all,later}=view;
    return {index,origin,target,days,dates,stay,low,high,cutoff,later,full:[all.low,all.high],trials};
  });
}

if(process.argv.includes('--replay')){
  const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
  process.stdout.write(JSON.stringify(replay(input)));
}else{
  require('./check_pick_fit.js').browserChecks(check).catch(e=>{console.error(e);process.exitCode=1});
}

async function check(browser,html,width){
  const mobile=width<400,url='https://atlas.invalid/index.html',errors=[];
  const p=await browser.newPage({offline:true,viewport:{width,height:800},hasTouch:mobile,timezoneId:'Asia/Tokyo'});
  p.setDefaultTimeout(5000);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  await p.route(url,r=>r.fulfill({body:html,contentType:'text/html;charset=utf-8'}));
  await p.goto(url);
  const tap=s=>mobile?p.tap(s):p.click(s);
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const fit=async()=>assert.deepEqual(await p.locator(
    'html,#tripDialog,#tripContent,.setup-notice,.hour-balance,.hour-balance summary,.all-setups,#driveResult')
    .evaluateAll(nodes=>nodes.filter(el=>el.scrollWidth>el.clientWidth+1).map(el=>el.id||el.className)),[]);
  const example=await p.evaluate(()=>{
    for(const s of sites.filter(Planner.eligible)){
      const r=Planner.evaluate(sites,outlook,{origin:s.id,days:2});
      const a=r.alternatives?.[0];
      if(Planner.setupCutoff(r)===14&&r.home.hours===1&&a.hoursGained===7&&Planner.travel(a,2,17).net===1)
        return {origin:s.id,limit:Planner.roadLimit(a)};
    }
  });
  assert(example);
  await p.selectOption('#home',example.origin);
  await p.selectOption('#pickLength','2');
  await tap('#tripButton');
  const notice='.setup-notice',summary='.hour-balance summary';
  const verify=async()=>{
    assert.match(await p.innerText(notice),/2 PM on Jan 1\s+At 3 PM the gain drops to 1 h. You need 2 h\./);
    assert.match(await p.innerText(summary),/Moving adds 2–7 comfortable hours\s+By 2 PM · Stay 1 h · Move 3–8 h/);
    await fit();
  };
  await verify();
  await tap(summary);
  assert.match(await p.innerText('.hour-balance'),/All setup times · 9 AM to 5 PM\s+Includes late arrivals.*\+1 to \+7 h/);
  await tap('.hour-switch label:last-of-type');
  assert.match(await p.innerText('.hour-totals'),/2–8\s+\+1 to \+7/);
  await fit();
  await tap(summary);
  for(const [hour,net] of [[9,7],[12,4],[14,2],[15,1],[17,1]]){
    await p.selectOption('#settledBy',String(hour));
    assert.equal(await p.locator(notice+',.all-setups').count(),0);
    assert.equal((await p.innerText('#tripChoice h3')).startsWith('Stay'),net<2);
    assert((await p.innerText(summary)).includes('Moving adds '+net+' comfortable hour'));
  }
  await p.selectOption('#settledBy','');
  await p.fill('#roadKm',String(example.limit+1));
  assert.match(await p.innerText('#tripChoice h3'),/^Stay/);
  assert.equal(await p.locator(notice).count(),0);
  await p.fill('#roadKm','1');
  assert.equal(await p.locator(notice+','+summary).count(),0);
  await p.fill('#roadKm','');
  await verify();
  await tap('#savePlan');
  const original=await saved();
  assert(original);
  const plan=JSON.parse(original)[0].plan;
  assert.equal(plan.options.arrival,undefined);
  await p.reload();
  await tap('#tripButton');
  await verify();
  assert.match(await p.innerText(summary),/^Original/);
  for(const hour of [14,15]){
    await p.selectOption('#trialHour',String(hour));
    await tap('#beforeDrive');
    const result=await p.innerText('#driveResult');
    assert.match(result,hour===14?/Wind favors moving/:/The move falls short/);
    assert.match(result,/Saved range covers all setup times from 9 AM to 5 PM/);
    assert.match(result,new RegExp('Move minus stay\\s+1 to 7 h\\s+'+(16-hour)+' h'));
    assert.equal(await saved(),original);
    await fit();
  }
  await tap('#closeTrip');
  for(const h of [0,17]){
    const at=plan.baseline[0].hours.find(t=>t.hour===h).utc;
    await p.evaluate(now=>{Date.now=()=>now;checkClock()},at+1);
    await tap('#tripButton');
    assert.equal(await p.locator('#trialHour').count(),0);
    assert.equal(await p.isVisible('#beforeDrive'),h===0);
    if(h===0)await verify();
    else{
      assert.equal(await p.locator(notice).count(),0);
      assert.equal(await p.isVisible(summary),false);
      await tap('#originalTrip > summary');
      assert.match(await p.innerText(summary),/^Original forecast · Moving adds 2–7/);
      assert.equal(await p.locator('#originalTrip .score-margin').count(),0);
    }
    assert.equal(await saved(),original);
    await tap('#closeTrip');
  }
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'offline setup ranges, cutoff, road, trial, saved original and local date boundaries passed');
}
