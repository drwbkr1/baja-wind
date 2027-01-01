// Use the released planner for every historical preview and the actual offline UI.
'use strict';
const assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js'),S=require('./setup_range.js');

function replay({sites,runs}){
  const rows=[];
  for(const [index,f] of runs.entries()){
    if(!f)continue;
    const model=W.build(f,sites,Date.parse(f.fetched));
    for(const {id:origin} of sites.filter(P.eligible)){
      for(let days=2;days<=7;days++){
        const options={origin,days},p=P.evaluate(sites,model,options,{preview:true});
        const best=p.alternatives?.[0];
        const row={index,origin,days,kind:p.kind,dates:p.dates,target:best?.id||null};
        rows.push(row);
        if(!best){
          assert.equal(p.kind,'watch');
          assert.equal(S.travelDay(p,12),null);
          continue;
        }
        const before=JSON.stringify(p);
        row.trials=[];
        for(let hour=9;hour<=17;hour++){
          const t=S.travelDay(p,hour);
          assert(t&&t.date===p.dates[0]&&t.days===days&&t.hour===hour);
          row.trials.push([t.first,t.net,t.since?p.dates.indexOf(t.since)+1:0]);
        }
        if(p.kind==='move'){
          const view=S.compare(p),range=S.arrivalRange(p,view);
          const late=view.cutoff??17;
          assert.deepEqual(range,{date:p.dates[0],low:row.trials[late-9][0],high:row.trials[0][0]});
          const saved=P.issue(sites,model,options,model.fetched);
          assert(P.valid(saved));
          assert.deepEqual(S.arrivalRange(saved,S.compare(saved)),range);
          const drive={origin,destination:best.id,date:p.dates[0]};
          for(const [i,[first,net]] of row.trials.entries()){
            const edit={...options,drive,arrival:{...drive,hour:i+9}};
            const q=P.evaluate(sites,model,edit,{preview:true});
            const result=S.compare(q);
            assert.deepEqual(S.arrivalRange(q,result),{date:p.dates[0],low:first,high:first});
            assert.equal(result.high-result.stay,net);
            assert.equal(q.kind,net>=days?'move':'stay');
          }
        }
        assert.equal(JSON.stringify(p),before);
      }
    }
  }
  return rows;
}

if(process.argv.includes('--replay')){
  process.stdout.write(JSON.stringify(replay(JSON.parse(require('node:fs').readFileSync(0,'utf8')))));
}else{
  require('./check_pick_fit.js').browserChecks(check).catch(e=>{
    console.error(e.message.slice(0,170),e.stack.split('\n').filter(s=>s.includes('check_travel_day.js:')));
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
  const choose=async(id,days)=>{
    await p.selectOption('#home',id);
    await p.selectOption('#pickLength',String(days));
  };
  const fit=async()=>assert.deepEqual(await p.locator(
    'html,#trip,#stayWhy,#tripContent,#tripChoice,.setup-gains,.setup-gains th,.setup-gains td,.travel-first,.outing-days,.outing-days table,.outing-days th,.outing-days td')
    .evaluateAll(els=>els.filter(e=>e.clientWidth&&e.scrollWidth>e.clientWidth+1).map(e=>e.tagName)),[]);
  const samples=await p.evaluate(()=>{
    const found={};
    for(const s of sites.filter(Planner.eligible)){
      for(const days of [5,2,7]){
        const plan=Planner.evaluate(sites,outlook,{origin:s.id,days});
        const a=plan.alternatives?.[0];
        if(!a)continue;
        const trial=hour=>{
          const slots=(camp,i,h)=>outlook.bySite[camp.id].days[i+1].hours
            .filter(w=>w.hour>=h&&w.hour<17&&w.score>=80).length;
          const daily=plan.dates.map((d,i)=>slots(a,i,i?9:hour)-slots(plan.home,i,9));
          const daysWith=(camp,from)=>[2,3,4].map(n=>plan.dates.filter((d,i)=>{
            const slots=outlook.bySite[camp.id].days[i+1].hours
              .filter(w=>w.hour>=(i?9:from)&&w.hour<17&&w.score>=80).map(w=>w.hour);
            return slots.some((h,j)=>slots[j+n-1]===h+n-1);
          }).length);
          return [daily[0],daily.reduce((x,y)=>x+y,0),daysWith(plan.home,9),daysWith(a,hour)];
        };
        const [first,net]=trial(12);
        if(days===5&&plan.kind==='stay'&&first<0&&net>=5)
          found.stay={id:s.id,trials:[9,12,15,17].map(trial)};
        if(days===2&&plan.kind==='move'&&Planner.setupCutoff(plan)===14)
          found.cut={id:s.id,trials:Array.from({length:9},(_,i)=>trial(i+9))};
      }
    }
    return found;
  });
  assert(samples.stay&&samples.cut);
  const signed=n=>n===0?'0':(n>0?'+':'−')+Math.abs(n);
  const verifyDays=async(selector,trials,open=false)=>{
    const detail=p.locator(selector+' .outing-days');
    if(!open){
      assert(!await detail.locator('table').isVisible());
      await detail.locator('summary').click();
    }
    assert(await detail.locator('table').isVisible());
    const want=[...trials[0][2],...trials.flatMap(t=>t[3])];
    assert.deepEqual(await detail.locator('td').allTextContents(),want.map(String));
    await fit();
  };
  const rows=async selector=>{
    const table=p.locator(selector+' .setup-gains');
    assert.deepEqual(await table.locator('tbody th').allTextContents(),['First day','All 5 days']);
    assert.deepEqual(await table.locator('thead th').allTextContents(),['Ready by','9 AM','Noon','3 PM','5 PM']);
    const expected=[0,1].flatMap(i=>samples.stay.trials.map(t=>signed(t[i])+' h'));
    assert.deepEqual(await table.locator('td').allTextContents(),expected);
    assert.match(await p.innerText(selector+' .travel-recovery'),/noon setup.*behind/);
    await verifyDays(selector,samples.stay.trials);
    await fit();
  };
  await tap('#starsOnly');
  await choose(samples.stay.id,5);
  const before=await state();
  await tap('#whyStay');
  await rows('#stayWhy');
  await tap('#tripButton');
  const panel='#tripChoice .stay-detail';
  if(touch)await tap(panel+' > summary');
  else{await p.focus(panel+' > summary');await p.keyboard.press('Enter')}
  await rows(panel);
  assert.equal(await p.locator('#settledBy').count(),0);
  await tap('#closeTrip');
  assert.equal(await state(),before);
  await choose(samples.cut.id,2);
  await tap('#tripButton');
  const title='.hour-balance summary .travel-first';
  const expected=(a,b)=>'Travel day · Jan 1 · '+signed(a)+(a===b?'':' to '+signed(b))+' h vs. staying';
  const t=samples.cut.trials;
  const initial=expected(t[5][0],t[0][0]);
  assert.equal(await p.innerText(title),initial);
  await tap('.hour-balance > summary');
  const all=[t[0],t[3],t[6],t[8]];
  await verifyDays('.hour-balance',all);
  await fit();
  for(const [j,[first,net]] of t.entries()){
    await p.selectOption('#settledBy',String(j+9));
    assert.equal(await p.innerText(title),expected(first,first));
    assert.equal((await p.innerText('#tripChoice h3')).startsWith('Stay'),net<2);
    await verifyDays('.hour-balance',[t[j]],true);
    await fit();
  }
  await p.fill('#roadKm','1');
  assert.equal(await p.locator(title).count(),0);
  assert.equal(await p.locator('#tripChoice .outing-days').count(),0);
  await p.fill('#roadKm','');
  await p.selectOption('#settledBy','');
  assert.equal(await p.innerText(title),initial);
  await tap('#savePlan');
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const original=await saved();
  const plan=JSON.parse(original)[0].plan;
  assert.equal(plan.options.arrival,undefined);
  assert.equal(plan.kind,'move');
  await p.reload();
  await tap('#tripButton');
  assert.match(await p.innerText('.hour-balance summary'),/^Original/);
  assert.equal(await p.innerText(title),initial);
  await tap('.hour-balance > summary');
  await verifyDays('.hour-balance',all);
  await p.selectOption('#trialHour','15');
  await tap('#beforeDrive');
  const day=p.locator('#driveResult tr').filter({hasText:'Travel day only'});
  const savedLow=t[8][0],savedHigh=t[0][0];
  assert.deepEqual(await day.locator('td').allTextContents(),
    [(savedLow===savedHigh?savedLow:savedLow+' to '+savedHigh)+' h',t[6][0]+' h']);
  assert(!await p.isVisible(title));
  await tap('#driveResult .updated-outdoors > summary');
  await verifyDays('#driveResult',[t[6]]);
  assert.equal(await p.locator('#driveResult .outing-update').count(),0);
  await tap('#originalTrip > summary');
  assert.equal(await p.innerText(title),initial);
  assert.equal(await saved(),original);
  await fit();
  await tap('#closeTrip');
  await p.evaluate(now=>{Date.now=()=>now;checkClock()},plan.baseline[0].hours.find(t=>t.hour===17).utc+1);
  await tap('#tripButton');
  assert(!await p.isVisible(title));
  await tap('#originalTrip > summary');
  assert.equal(await p.innerText(title),initial);
  assert.equal(await saved(),original);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'home, preview, hourly checks, cutoff, stale original, saved plan and map passed');
}
