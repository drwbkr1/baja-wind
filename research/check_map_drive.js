// Archived issues and disposable browser profiles only.
'use strict';
const assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js'),D=require('./map_drive.js');

function replay({sites,runs}){
  const rows=[];
  for(const [index,f] of runs.entries()){
    if(!f)continue;
    const m=W.build(f,sites,Date.parse(f.fetched));
    for(const from of sites.filter(P.eligible)){
      const near=P.nearby(sites,from,100),origin=from.id;
      for(const days of [5,2,7]){
        const options={origin,days},p=P.evaluate(sites,m,options);
        const {kind,dates}=p;
        for(const metric of ['daytime','general']){
          const score=s=>W.num(W.period(m.bySite[s.id],1,days).comfort[metric]);
          const higher=[];
          const cards=W.shortlist(near,m,1,metric,days).picks;
          for(const [i,s] of cards.entries()){
            if(score(s)<=score(from))continue;
            const id=s.id;
            const card={id,rank:i+1};
            higher.push(card);
            const outing=hour=>P.outing(from,s,m,dates,hour);
            const info=hour=>D.inspect(p,id,dates,outing(hour),hour);
            const base=info();
            if(!base){
              assert.equal(m.bySite[id].cell,m.bySite[origin].cell);
              card.code=p.excluded.find(r=>r.id===id).reason;
              continue;
            }
            card.code=base.code;
            if(!base.drive&&!base.facts)continue;
            if(base.facts)assert.equal(base.facts.id,id);
            card.last=outing().lastGain;
            card.cutoff=base.trial?.latest??null;
            card.gains=[];
            card.passes=[];
            for(let hour=9;hour<=17;hour++){
              const r=info(hour),o=outing(hour);
              assert.equal(r.code,card.code);
              const gain=o.early.hours-o.stay.hours;
              card.gains.push(gain);
              if(!r.drive){
                assert(r.facts&&r.facts.misses[0]===r.code);
                card.passes.push(false);
                continue;
              }
              const selected={...options,drive:r.drive,arrival:{...r.drive,hour:r.hour}};
              const trial=P.evaluate(sites,m,selected,{preview:true});
              const saved=P.issue(sites,m,selected,m.fetched);
              assert(P.valid(saved));
              for(const check of [trial,saved]){
                assert.deepEqual(check.dates,dates);
                assert.equal(check.alternatives[0].id,id);
                assert.equal(check.options.arrival.hour,hour);
                assert.equal(check.kind,r.trial.outcome==='hours'?'stay':'move');
                const totals=P.hourBalance(check);
                assert.equal(totals.low-totals.stay,gain);
              }
              card.passes.push(trial.kind==='move');
            }
          }
          rows.push({index,origin,days,metric,kind,count:cards.length,higher});
        }
      }
    }
  }
  return rows;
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
  p.setDefaultTimeout(6000);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  await p.route(url,r=>r.fulfill({body:html,contentType:'text/html;charset=utf-8'}));
  await p.goto(url);
  const tap=s=>mobile?p.tap(s):p.click(s);
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const fit=async()=>assert.deepEqual(await p.locator(
    'html,#tripDialog,#quick,#outing,#outing summary,.trip-match,#outing button,#tripChoice')
    .evaluateAll(nodes=>nodes.filter(el=>el.scrollWidth>el.clientWidth+1).map(el=>el.id||el.className)),[]);
  const scenes=await p.evaluate(()=>{
    const list={};
    for(const days of [5,2,3])for(const from of sites.filter(Planner.eligible)){
      const plan=Planner.evaluate(sites,outlook,{origin:from.id,days});
      const near=Planner.nearby(sites,from,100);
      const first=Wind.shortlist(near,outlook,1,'daytime',days).picks[0];
      for(const to of sites.filter(Planner.eligible)){
        if(to===from)continue;
        const pick={origin:from.id,destination:to.id,days};
        if(outlook.bySite[from.id].cell===outlook.bySite[to.id].cell){list.same??=pick;continue}
        const a=plan.alternatives.find(b=>b.id===to.id);
        if(!a){
          const skipped=plan.excluded.find(b=>b.id===to.id);
          if(skipped)list[skipped.reason]??=pick;
          if(skipped?.reason==='scope'&&near.includes(to)&&to.fee_status==='paid')list.paid??=pick;
          continue;
        }
        const miss=a.misses[0];
        if(miss){
          if(miss==='consistency')list.pattern??={...pick,wins:a.wins};
          if(miss==='daytime'&&plan.alternatives[0]!==a)list.other??={...pick,gain:a.gain,need:15+a.cost};
          if(miss==='daytime'&&days===5&&first===to&&a.gain>0&&plan.alternatives[0]===a)list.top??=pick;
          continue;
        }
        const latest=Planner.travel(a,days,17).latest;
        const last=Planner.outing(from,to,outlook,plan.dates).lastGain;
        if(last<17&&latest<last)list.both??={...pick,latest,last};
        if(a.id!==plan.target&&latest===14)list.second??={...pick,latest,limit:Planner.roadLimit(a)};
      }
    }
    for(const from of sites.filter(Planner.eligible)){
      const plan=Planner.evaluate(sites,outlook,{origin:from.id,days:4,wait:2});
      if(Planner.setupCutoff(plan)===14)
        list.later??={origin:from.id,destination:plan.target,days:'date3-2'};
    }
    return list;
  });
  for(const key of ['top','same','other','scope','paid','radius','pattern','both','second','later'])assert(scenes[key],key);
  const line='#outing .trip-match',button=line+' button';
  const select=async(key)=>{
    const {origin,destination,days}=scenes[key];
    await p.selectOption('#home',origin);
    await p.selectOption('#pickLength',String(days));
    if(key==='top'){
      await tap('#pickRadius');
      assert.equal(await p.locator('.pick-card').first().getAttribute('data-id'),destination);
      await tap('.pick-card');
    }else{
      const row='.stop[data-id="'+destination+'"]';
      if(await p.getAttribute(row,'aria-expanded')!=='true')await tap(row);
    }
    if(key==='same')return;
    if(!await p.isVisible('#outingSetup'))await tap('#outing > summary');
    await fit();
    return p.innerText(line);
  };
  const top=await select('top');
  await tap('#tripButton');
  assert(top.includes(await p.innerText('#tripChoice .trip-reason')));
  await tap('#closeTrip');
  await tap('#pickRadius');
  assert.match(await select('scope'),/Outside free preview/);
  assert.match(await p.innerText(line),/only checks free camps/);
  assert.match(await select('paid'),/charges a fee/);
  await p.selectOption('#price','paid');
  assert.equal(await p.locator('.trip-fit').count(),1);
  assert.doesNotMatch(await p.innerText(line),/Outside free preview/);
  await p.selectOption('#price','');
  assert.match(await p.innerText(line),/Outside free preview/);
  assert.match(await select('radius'),/Beyond 100 km/);
  await select('same');
  assert.match(await p.innerText('#samePoint'),/model can’t tell/);
  assert.equal(await p.locator('#outing').count(),0);
  const other=await select('other');
  assert(other.includes(Math.abs(scenes.other.gain).toFixed(1))&&other.includes(scenes.other.need.toFixed(1)));
  assert((await select('pattern')).includes('on '+scenes.pattern.wins+' of '+scenes.pattern.days+' days'));
  assert.equal(await p.locator(button).count(),0);
  const clock=h=>(h%12||12)+(h<12?' AM':' PM');
  const both=await select('both');
  assert(both.includes('Set up by '+clock(scenes.both.latest)));
  assert(both.includes('needs at least '+scenes.both.days+' h extra'));
  assert((await p.innerText('#outing .setup-limit')).includes('by '+clock(scenes.both.last)));
  await p.selectOption('#outingStart','10');
  assert.equal(await p.innerText(line),both);
  await p.selectOption('#pickLength','date2');
  assert.equal(await p.locator(button).count(),0);
  assert.equal(await p.isVisible(line),false);
  await select('later');
  await p.selectOption('#outingSetup','14');
  await tap(button);
  assert.equal(await p.inputValue('#duration'),'date3-2');
  assert.equal(await p.inputValue('#settledBy'),'14');
  assert.match(await p.innerText('#tripChoice'),/Jan 3 – Jan 4/);
  await p.selectOption('#duration','2');
  assert.equal(await p.locator('#settledBy').evaluateAll(nodes=>nodes.some(el=>!!el.value)),false);
  await tap('#closeTrip');
  await select('second');
  assert.match(await p.innerText(line),/Set up by 2 PM/);
  const state=()=>p.evaluate(()=>JSON.stringify([zoom,cx,cy,home.id,selected.id,picks.map(s=>s.id)]));
  const original=await state();
  await p.selectOption('#outingSetup','15');
  assert.match(await p.innerText(line),/Setup too late/);
  await tap(button);
  assert.match(await p.innerText('#tripChoice h3'),/^Stay/);
  assert.equal(await p.inputValue('#settledBy'),'15');
  assert.equal(await p.inputValue('#roadKm'),'');
  await p.selectOption('#settledBy','14');
  await p.fill('#roadKm',String(scenes.second.limit+1));
  assert.match(await p.innerText('#tripChoice h3'),/^Stay/);
  await tap('#closeTrip');
  assert.equal(await state(),original);
  assert.equal(await saved(),null);
  await p.selectOption('#outingSetup','14');
  assert.match(await p.innerText(line),/Passes wind tests/);
  await tap(button);
  assert.equal(await p.inputValue('#roadKm'),'');
  assert.equal(await p.inputValue('#settledBy'),'14');
  await fit();
  await tap('#savePlan');
  const storage=await saved();
  const plan=JSON.parse(storage)[0].plan;
  assert.equal(plan.kind,'move');
  assert.equal(plan.target,scenes.second.destination);
  assert.equal(plan.options.arrival.hour,14);
  assert.equal(plan.options.drive.destination,plan.target);
  if(await p.isVisible('#tripDialog'))await tap('#closeTrip');
  assert.equal(await p.locator(button).count(),0);
  assert.equal(await p.locator('.trip-fit').textContent(),'');
  await p.selectOption('#outingSetup','17');
  assert.match(await p.innerText('#outingNote'),/plan stays unchanged/);
  assert.equal(await saved(),storage);
  await p.evaluate(()=>{
    const key='baja.wind.plans.v1';
    window.backup=localStorage.getItem(key);
    localStorage.removeItem(key);
    window.dispatchEvent(new StorageEvent('storage',{key}));
  });
  assert(await p.isVisible(button));
  // A simultaneous save wins even if the storage notification has not arrived.
  await p.evaluate(()=>localStorage.setItem('baja.wind.plans.v1',window.backup));
  await tap(button);
  assert.equal(await p.isVisible('#tripDialog'),false);
  assert.equal(await p.locator(button).count(),0);
  assert.equal(await saved(),storage);
  await p.evaluate(()=>{forecast={...forecast,conflict:true};refreshScores()});
  assert.equal(await p.locator('#outing').count(),0);
  assert.equal(await saved(),storage);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'nearby pick, other drives, fees, shared point, two deadlines, setup, saving and conflict passed');
}
