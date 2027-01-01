// Retrospective check on archived inputs only. No saved plans are opened.
'use strict';
const P=require('./planner.js'),W=require('./wind.js'),Shared=require('./shared_hours.js');
const assert=require('node:assert/strict');

function follow(p,sites,next){
  if(next===undefined)return {state:'end'};
  if(!next)return {state:'missing'};
  for(const s of [p.home,p.alternatives[0]]){
    const state=sites.find(k=>k.id===s.id).state;
    const day=p.baseline[0].hours.find(h=>h.hour===9);
    const cutoff=day.utc+(9-W.local(day.utc,state).hour)*3600000;
    assert.equal(W.local(cutoff,state).date,p.dates[0]);
    if(next.fetched>cutoff)return {state:'late'};
    if(next.bySite[s.id]?.cell!==s.cell)return {state:'grid'};
  }
  const original=JSON.stringify(p);
  const a=P.assess({plan:p,checked:p.init},sites,next,next.fetched);
  assert(['held','worse'].includes(a.state));
  const result=P.checkMove(a.entry,sites,next,next.fetched);
  const {state,review}=result;
  assert(['full','remaining'].includes(state));
  assert.equal(review,a.state==='worse');
  assert.deepEqual(result.first,[9,9]);
  if(review){
    assert.equal(P.gainHours(p,result,12),null);
    return {state:'warning'};
  }
  const trials=[];
  for(let hour=9;hour<=17;hour++){
    const g=P.gainHours(p,result,hour);
    const net=g.added-g.lost;
    let pass=null;
    if(state==='full'){
      const arrival={origin:p.home.id,destination:p.target,date:p.dates[0],hour};
      const check=P.checkMove(a.entry,sites,next,next.fetched,arrival);
      assert.equal(check.state,'full');
      assert.equal(check.current.high-check.current.stay,net);
      pass=check.outcome==='enough';
    }else{
      const slot=result.setups.find(s=>s.hour===hour);
      assert.equal(slot.latest-result.current.stay,net);
    }
    trials.push({hour,net,pass,kept:g.kept,rows:g.rows});
  }
  assert.equal(JSON.stringify(p),original);
  return {state,trials};
}

function replay({sites,runs,cases}){
  const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));
  return cases.map(({index,origin,days,target})=>{
    const model=models[index],prior=models[index-1],options={origin,days};
    const plan=P.issue(sites,model,options,model.fetched);
    assert(P.valid(plan)&&plan.kind==='move'&&plan.target===target);
    const result={index,origin,days,target,dates:plan.dates,next:follow(plan,sites,models[index+1])};
    const preview=P.evaluate(sites,model,options);
    assert.equal(preview.target,target);
    const unselected=Shared.compare(preview,model,prior);
    assert.equal(!!unselected,!!P.driveAgreement(preview,model,prior));
    if(unselected){
      result.range=unselected;
      result.trials=[];
      for(let hour=9;hour<=17;hour++){
        const arrival={origin,destination:target,date:plan.dates[0],hour};
        const q=P.evaluate(sites,model,{...options,arrival});
        assert.equal(q.alternatives[0].id,target);
        const view=Shared.compare(q,model,prior);
        if(q.kind==='stay'){
          assert.equal(view,null);
          result.trials.push(null);
        }else{
          assert(view&&q.kind==='move'&&q.target===target);
          assert.deepEqual(view.early,view.late);
          const other=P.repeatDrive(q,model,prior);
          result.trials.push({pass:other.pass,view:view.early});
        }
      }
    }
    return result;
  });
}
if(process.argv.includes('--replay')){
  const source=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
  process.stdout.write(JSON.stringify(replay(source)));
}else{
  require('./check_pick_fit.js').browserChecks(check).catch(e=>{console.error(e);process.exitCode=1});
}

async function check(browser,html,width){
  const mobile=width<700,url='https://atlas.invalid/index.html',errors=[];
  const p=await browser.newPage({offline:true,viewport:{width,height:820},hasTouch:mobile,timezoneId:'Asia/Tokyo'});
  p.setDefaultTimeout(4500);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  const previous=require('node:child_process').execFileSync('python',['-S','-c',
    'import gain_hours as g,json;print(json.dumps(g.inputs()[0]["runs"][27]))'
  ],{cwd:__dirname,maxBuffer:4*1024*1024,encoding:'utf8'}).trim();
  const body=html.replace('delete layers.previousIssue;',()=> 'layers.previousIssue='+previous+';');
  assert.notEqual(body,html);
  await p.route(url,r=>r.fulfill({body,contentType:'text/html;charset=utf-8'}));
  await p.goto(url);
  const tap=s=>mobile?p.tap(s):p.click(s);
  const start=await p.evaluate(()=>{
    for(const site of sites.filter(Planner.eligible)){
      const q=Planner.evaluate(sites,outlook,{origin:site.id,days:2});
      if(PickFit.road(q,q.target,layers,sites)?.ends?.side==='both')return site.id;
    }
  });
  assert(start);
  await p.selectOption('#home',start);
  await p.selectOption('#pickLength','2');
  await tap('#tripButton');
  const panel=p.locator('.repeat-check'),windows=panel.locator('.shared-hours');
  if(mobile)await tap('.repeat-check>summary');else await panel.locator('summary').press('Enter');
  const fits=()=>p.evaluate(()=>[...document.querySelectorAll(
    'html,#tripDialog,#tripContent,.repeat-check,.shared-hours,.shared-hours dd'
  )].every(el=>el.scrollWidth<=el.clientWidth+1));
  assert.match(await windows.innerText(),/Assumes 9 AM setup/);
  assert.deepEqual(await windows.locator('dd').allTextContents(),['10 AM–3 PM','9 AM–11 AM']);
  assert(await fits());
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  for(const [hour,window,n] of [[12,'12 PM–3 PM',5],[14,'2 PM–3 PM',3]]){
    await p.selectOption('#settledBy',String(hour));
    assert(await windows.isVisible());
    assert.deepEqual(await windows.locator('dt').allTextContents(),['Jan 1','Jan 2']);
    assert.deepEqual(await windows.locator('dd').allTextContents(),[window,'9 AM–11 AM']);
    const text=await windows.innerText();
    assert(!text.includes('Assumes'));
    assert(text.includes(n+' h gained − 1 h lost = '+(n-1)+' h net'));
    assert(await fits());
  }
  await p.selectOption('#settledBy','15');
  assert.equal(await panel.count(),0);
  assert.match(await p.innerText('#tripChoice h3'),/Stay/);
  await p.selectOption('#settledBy','12');
  const title=await p.innerText('#tripChoice h3');
  await p.fill('#roadKm','40');
  assert.equal(await windows.count(),1);
  assert.equal(await saved(),null);
  await tap('#closeTrip');
  await p.evaluate(()=>{layers.previousIssue.conflict=true});
  await tap('#tripButton');
  await p.selectOption('#settledBy','12');
  assert.equal(await windows.count(),0);
  assert.equal(await p.innerText('#tripChoice h3'),title);
  await p.reload();
  await p.selectOption('#home',start);
  await p.selectOption('#pickLength','2');
  await tap('#tripButton');
  await tap('#savePlan');
  await p.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  const record=await saved();
  await p.reload();
  await tap('#tripButton');
  assert.equal(await windows.count(),0);
  assert.equal(await saved(),record);
  assert(!/shared-hours|previousIssue/.test(record));
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'shared hours, setup change, net, conflicts and saved plan passed');
}
