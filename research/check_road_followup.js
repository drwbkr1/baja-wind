// Read frozen issue pairs and exercise the file UI with disposable offline storage.
'use strict';
const {chromium}=require('playwright-core');
const {readFileSync}=require('node:fs'),{resolve}=require('node:path');
const assert=require('node:assert/strict'),{execFileSync}=require('node:child_process');
const html=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const start=html.indexOf('{"sites":'),end=html.indexOf('\n',start);
assert(start>0&&end>start);
const data=JSON.parse(html.slice(start,end).trim().replace(/;$/,''));
const {sites,runs}=JSON.parse(execFileSync('python',['-S','-c',
  'import gain_hours,json;print(json.dumps(gain_hours.inputs()[0]))'
],{cwd:__dirname,maxBuffer:8*1024*1024}));
assert(data.sites.length===sites.length&&sites.every((s,i)=>['id','lat','lon','state','coast','fee_status','review','kind']
  .every(k=>s[k]===data.sites[i][k])));
const url='https://atlas.invalid/index.html';
function pageFor(index){
  const forecast=runs[index];
  return html.slice(0,start)+JSON.stringify({...data,forecast}).replaceAll('<','\\u003c')+
    ';\ndelete layers.previousIssue;Date.now=()=>'+Date.parse(forecast.fetched)+';'+html.slice(end);
}

async function check(browser,width,expected){
  const [index,scope,wait,old,updated,failures]=expected;
  const p=await browser.newPage({offline:true,hasTouch:width<=390,viewport:{width,height:820},timezoneId:'Asia/Tokyo'});
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  p.setDefaultTimeout(4500);
  let page=pageFor(index);
  await p.route(url,r=>r.fulfill({contentType:'text/html;charset=utf-8',body:page}));
  await p.goto(url);
  const tap=s=>width<=390?p.tap(s):p.click(s);
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const candidate=await p.evaluate(({scope,wait,old,updated,failures,f})=>{
    const m=Wind.build(f,sites,Date.parse(f.fetched));
    for(const s of sites.filter(Planner.eligible)){
      const options={origin:s.id,scope,wait,radius:100,days:wait?6:5};
      const plan=Planner.issue(sites,outlook,options,Date.now());
      if(plan.kind!=='move')continue;
      const a=plan.alternatives[0],km=Planner.roadLimit(a);
      const prior=Planner.roadGaps(layers,plan.home,a,km);
      if(prior?.result!==old)continue;
      const entry={plan,checked:plan.init},assessment=Planner.assess(entry,sites,m,m.fetched);
      const r=Planner.checkMove(assessment.entry,sites,m,m.fetched);
      const state=r.review?'warning':r.state!=='full'?r.state:r.outcome==='short'?'direct':
        Planner.roadGaps(layers,plan.home,a,r.roadLimit)?.result;
      if(failures&&r.misses?.join()!==failures)continue;
      if(state===updated)return {id:s.id,km,latest:r.roadLimit,distances:prior.km,target:plan.target,
        misses:r.misses,days:r.shortfall?.days,
        values:[plan.home,a].map(s=>plan.dates.slice(-5).map(date=>
          [...m.bySite[s.id].days,m.bySite[s.id].extraDate].find(d=>d?.date===date)?.comfort.daytime))};
    }
  },{scope,wait,old,updated,failures,f:runs[index+1]});
  assert(candidate,JSON.stringify(expected));
  await p.selectOption('#home',candidate.id);
  await tap('#tripButton');
  if(!await p.isVisible('#planScope'))await tap('#tripOptions summary');
  await p.selectOption('#planScope',scope);
  await p.selectOption('#duration',wait?'date2-5':'5');
  await tap('#savePlan');
  const original=JSON.parse(await saved())[0].plan;
  assert(original.target===candidate.target&&!original.options.road);
  if(updated==='over'){
    await p.selectOption('#trialHour','9');
    await tap('#beforeDrive');
    const same=p.locator('#roadChange');
    assert(await same.isVisible());
    assert.equal(await same.locator('thead th').count(),2);
    assert(!((await same.innerText()).includes('→')));
    assert.deepEqual(JSON.parse(await saved())[0].plan,original);
  }
  page=pageFor(index+1);
  await p.reload();
  await tap('#tripButton');
  const before=await saved();
  await tap('#beforeDrive');
  const panel=p.locator('#roadChange');
  const fit=async()=>assert(await p.locator('html,#tripDialog,#driveResult,#roadChange,#roadChange :is(th,td,button),#changedDays,#changedDays :is(summary,th,td)')
    .evaluateAll(els=>els.every(e=>e.scrollWidth<=e.clientWidth+1)));
  assert.deepEqual(JSON.parse(before)[0].plan,original);
  assert(!/roadChange|roadUpdate|roadGaps|shortfall|changedDays|camp-change|focus-day|INEGI/.test(before));
  const daily=p.locator('#changedDays');
  assert.equal(await daily.count(),Number(updated==='direct'));
  if(updated==='direct'){
    const {misses,days}=candidate;
    assert.equal(await daily.locator('summary').innerText(),
      'Daily gains'+(misses.length===1?'':' · 1 more reason'));
    if(width<=390)await tap('#changedDays summary');
    else await daily.locator('summary').press('Enter');
    assert(await daily.evaluate(e=>e.open));
    assert.deepEqual(await daily.locator('tbody th').allTextContents(),
      original.dates.slice(-5).map(d=>d.split(',')[0]));
    const message=await p.innerText('#driveResult');
    for(const reason of misses)assert.match(message,({
      'worse-day':/If you move, Daytime drops more than 10 points on/,
      destination:/average falls below 60/,hours:/at least 5 extra comfortable hours/,
      consistency:/The minimum is 3/,daytime:/Daytime change is/
    })[reason]);
    assert.equal(days.length,5);
    const panel=daily.locator('.camp-change');
    const show=misses.some(k=>['consistency','worse-day','daytime','destination'].includes(k));
    assert.equal(await panel.count(),Number(show));
    if(show){
      const [key]=days.filter(d=>misses.includes('worse-day')?d.gain< -10:
        misses.includes('consistency')&&d.saved>=10&&d.gain<10).sort((a,b)=>a.gain-b.gain);
      const date=key?.date.split(',')[0];
      assert.deepEqual(await daily.locator('tr.focus-day th').allTextContents(),date?[date]:[]);
      assert((await panel.locator('strong').textContent()).startsWith(date||'5-day average'));
      const expected=[original.home,original.alternatives[0]].map((s,i)=>{
        const values=candidate.values[i];
        const saved=key?s.daily.find(d=>d.date===key.date).daytime:s.daytime;
        const latest=key?values[days.indexOf(key)]:values.reduce((x,y)=>x+y)/5;
        return saved.toFixed(1)+' → '+latest.toFixed(1);
      });
      assert.deepEqual(await panel.locator('b').allTextContents(),expected);
      assert(await panel.locator('div,b,strong,small').evaluateAll(els=>els.every(e=>e.scrollWidth<=e.clientWidth+1)));
    }
    for(const [i,d] of days.entries()){
      const cells=daily.locator('tbody tr').nth(i).locator('td');
      assert.deepEqual(await cells.evaluateAll(els=>els.map(e=>e.className)),
        [d.saved,d.gain].map(v=>v>=10?'win':v< -10?'loss':'other'));
    }
    await fit();
    await p.selectOption('#trialHour','12');
    assert(!await daily.count());
    await tap('#beforeDrive');
    assert.deepEqual(await daily.locator('tbody td').allTextContents(),
      days.flatMap(d=>[d.saved,d.gain]).map(v=>{
        const n=Math.abs(v).toFixed(1);
        const edge=Number(n)===10&&(v>0&&v<10||v< -10);
        return (Math.abs(v)<.05?'≈0':(edge?'<':'')+(v>0?'+':'−')+n)+
          (v>=10?'Meets +10':v< -10?'Loss >10':'');
      }));
    await tap('#resetTrial');
    await tap('#beforeDrive');
    assert(!await daily.evaluate(e=>e.open));
  }
  if(['warning','remaining','direct'].includes(updated)){
    assert.equal(await panel.count(),0);
    const message=await p.innerText('#driveResult');
    assert.match(message,updated==='warning'?/Review the wind warning/:
      updated==='remaining'?/General needs a full day\. Saved plan unchanged\./:/falls short|Staying offers/);
    if(updated==='remaining')assert(await p.isVisible('#morningCheck'));
  }else{
    const note=await panel.locator('summary').innerText();
    if(old!==updated&&updated==='over'){
      assert.match(note,/now exceed/);
      assert.match(await p.innerText('#driveResult .drive-title'),/Check the drive/);
    }
    if(old==='over'&&updated==='within')assert.match(note,/now fit/);
    if(updated==='mixed')assert.match(note,/Road surface matters/);
    assert(note.includes(candidate.latest+' km'));
    if(candidate.latest!==candidate.km)assert(note.includes(candidate.km+' →'));
    if(width<=390)await tap('#roadChange summary');
    else await panel.locator('summary').press('Enter');
    assert(await panel.evaluate(e=>e.open));
    await fit();
    assert.deepEqual(await panel.locator('thead th').allTextContents(),['Road test','Saved','Latest']);
    for(const [i,d] of candidate.distances.entries()){
      const row=panel.locator('tbody tr').nth(i);
      assert.equal(await row.locator('th span').textContent(),d+' km');
      assert.deepEqual(await row.locator('td').allTextContents(),
        [candidate.km,candidate.latest].map(k=>d<=k?'Fits':'Over'));
    }
    await tap('#tryRoad');
    assert(await p.locator('#trialKm').evaluate(e=>e===document.activeElement&&e.value===''&&
      e.getBoundingClientRect().top>0&&e.getBoundingClientRect().bottom<innerHeight));
    for(const km of [candidate.latest,candidate.latest+1]){
      await p.fill('#trialKm',String(km));
      assert(!await p.isVisible('#driveResult'));
      await tap('#beforeDrive');
      assert.equal(await panel.count(),0);
      assert.equal(await daily.count(),Number(km>candidate.latest));
      const result=await p.innerText('#driveResult');
      assert.match(result,km===candidate.latest?/At the limit/:/1 km over/);
      assert.equal(await saved(),before);
    }
    await tap('#resetTrial');
    await tap('#beforeDrive');
    assert.equal(await panel.locator('summary').innerText(),note);
    await p.evaluate(()=>{delete layers.roadGaps});
    await tap('#beforeDrive');
    assert.equal(await panel.count(),0);
    assert.match(await p.innerText('#driveResult'),/Direct distance only/);
  }
  await fit();
  assert.equal(await saved(),before);
  assert.deepEqual(errors,[]);
  await p.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    const pairs=[
      [27,'free',true,'mixed','over'],[27,'beach_all',false,'over','within'],
      [23,'free',false,'mixed','mixed'],[26,'free',true,'within','over'],
      [25,'free',false,'mixed','direct','consistency'],[24,'free',false,'mixed','remaining'],
      [25,'free',false,'within','direct','daytime'],
      [1,'free',true,'mixed','direct','daytime,worse-day'],
      [5,'beach_all',true,'within','direct','destination,worse-day'],
      [25,'beach_all',true,'within','direct','daytime,consistency'],
      [3,'beach_all',true,'within','direct','hours'],
      [23,'free',true,'mixed','warning']
    ];
    for(const width of [320,390,768,1366]){
      for(const test of pairs)await check(browser,width,test);
      console.log(width,pairs.length,'archived updates including daily gains, combined failures, road trials, wind review and travel day passed');
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
