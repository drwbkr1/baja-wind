// Late grids are only ever read as arrays of wind values. The browser test
// below uses original receipts in a separate disposable offline profile.
'use strict';
const assert=require('node:assert/strict');
const H=3600000;
const W=require('./wind.js'),P=require('./planner.js'),B=require('./browser_weather.js');

function scores({rows,grids,sites,originals}){
  const avg=v=>v.reduce((x,y)=>x+y)/v.length;
  function days(data,init,camp,date){
    const g=data[camp.id];
    const start=g.speed.findIndex((_,j)=>{
      const t=W.local(init+j*H,camp.state);
      return t.date===date&&t.hour===0;
    });
    assert.ok(start>=0&&start+120<=g.speed.length);
    return Array.from({length:5},(_,k)=>{
      const full=Array.from({length:24},(_,hour)=>{
        const j=start+24*k+hour,utc=init+j*H;
        assert.equal(W.local(utc,camp.state).hour,hour);
        const score=W.scoreHour({speed:g.speed[j]/1.609344,gust:g.gust[j]/1.609344});
        assert.ok(Number.isFinite(score));
        return {utc,score};
      });
      const day=full.slice(9,17);
      return {full,mean:avg(day.map(h=>h.score)),free:day.filter(h=>h.score>=80)};
    });
  }
  const net=(a,b)=>b.reduce((total,d,i)=>total+d.free.filter(h=>i||h.utc>=d.full[12].utc).length-a[i].free.length,0);
  for(const r of rows){
    const issue=Date.parse(r.issue);
    assert.equal(B.eligible(r.now),issue);
    if(!['scored','warning'].includes(r.status))continue;
    const camps=[r.origin,r.target].map(id=>sites.find(c=>c.id===id));
    const original=originals[r.index];
    assert.equal(W.local(r.now,camps[0].state).hour,8);
    assert.ok(Date.parse(r.received)>r.now);
    const [a,b]=camps.map(c=>days(grids[r.issue],issue,c,r.date));
    const [x,y]=camps.map(c=>days(original.data,Date.parse(original.init),c,r.date));
    const first=Math.min(a[0].full[9].utc,b[0].full[9].utc);
    assert.ok(first>=r.now);
    assert.equal(r.edge,first<r.now+60000);
    assert.equal(r.before_cutoff,Date.parse(r.received)<=first);
    let wind=b.some((d,i)=>d.mean<60&&y[i].mean-d.mean>=20);
    const severe=new Set();
    b.forEach((day,i)=>day.full.forEach(({utc,score},j)=>{
      if(utc<r.now||utc>=b[4].full[17].utc)return;
      if(score<40&&y[i].full[j].score-score>=30){
        if(severe.has(utc-H))wind=true;
        severe.add(utc);
      }
    }));
    assert.equal(wind,r.status==='warning');
    if(wind)continue;
    assert.equal(net(x,y),r.original);
    assert.equal(net(a,b),r.net);
    const here=avg(a.map(d=>d.mean)),there=avg(b.map(d=>d.mean));
    const missed=[];
    if(here>=80)missed.push('already-comfortable');
    if(there<60)missed.push('destination');
    if(P.roadLimit({km:P.distance(...camps),backtrack:false},there-here)===null)missed.push('daytime');
    if(b.filter((d,i)=>d.mean-a[i].mean>=10).length<3)missed.push('consistency');
    if(a.some((d,i)=>d.mean-b[i].mean>10))missed.push('worse-day');
    assert.deepEqual(missed,r.misses);
  }
}
if(process.argv.includes('--scores')){
  scores(JSON.parse(require('node:fs').readFileSync(0,'utf8')));
}

else browserChecks().catch(e=>{
  console.error(e.name,e.message.slice(0,120),e.stack.split('\n').filter(s=>s.includes('at ')&&s.includes('check_reconnect.js:')));
  process.exitCode=1;
});

async function browserChecks(){
  const {chromium}=require('playwright-core');
  const {snapshot}=require('./check_browser_weather.js');
  const {execFileSync}=require('node:child_process');
  // Only original downloads, at or after their recorded receipt times.
  const pairs=JSON.parse(execFileSync('python',['-S','-c',[
    'import gzip,json,stay',
    'd,manifest=stay.inputs()',
    'runs=d["runs"]',
    'names=dict(zip([i for i,r in enumerate(runs) if r],manifest,strict=True))',
    'def pair(i,j):',
    '    root=stay.sites.ROOT/"forecasts"',
    '    rec=json.loads(gzip.decompress((root/names[j]).read_bytes()))',
    '    assert rec["init"]==runs[j]["init"] and rec["batches"][-1]["fetched"]==runs[j]["fetched"]',
    '    return runs[i],runs[j],rec["batches"]',
    'print(json.dumps([pair(24,25),pair(21,23)]))'
  ].join('\n')],{cwd:__dirname,encoding:'utf8',maxBuffer:10*1024*1024}));
  const browser=await chromium.launch({headless:true});
  try{
    for(const width of [320,390,768,1366]){
      for(const [i,pair] of pairs.entries())await morning(browser,width,snapshot,...pair,i===1);
      console.log(width,'paused plan, interrupted update, retry, morning hours and later wind warning passed');
    }
  }finally{await browser.close()}
}

async function morning(browser,width,snapshot,before,after,batches,warning){
  const url='https://atlas.invalid/index.html',touch=width<760;
  const page=await browser.newPage({offline:true,hasTouch:touch,timezoneId:'Europe/London',
    viewport:{width,height:width===320?640:840}});
  page.setDefaultTimeout(5000);
  const errors=[],calls=[];
  let mode='',release,ready;
  const started=new Promise(resolve=>{ready=resolve});
  const tap=s=>touch?page.tap(s):page.click(s);
  const history=()=>page.evaluate(()=>JSON.parse(localStorage.getItem('baja.wind.plans.v1')));
  const viewport=()=>page.evaluate(()=>[cx,cy,zoom,$('starsOnly').getAttribute('aria-pressed'),home.id]);
  const fits=async()=>assert(await page.evaluate(()=>['html','#tripDialog','#tripContent','#weatherDialog']
    .every(s=>document.querySelector(s).scrollWidth<=document.querySelector(s).clientWidth+1)));
  page.on('pageerror',e=>errors.push(e.name));
  await page.route('**/*',async route=>{
    const req=route.request();
    if(req.url()===url)return route.fulfill({contentType:'text/html',body:snapshot(before)});
    const i=batches.findIndex(b=>req.url()===b.url);
    if(i<0||!mode||req.method()!=='GET'||req.headers().referer||req.headers().cookie){
      errors.push('Unexpected request');return route.abort();
    }
    calls.push(i);
    if(mode==='wait'){
      await new Promise(done=>{release=done;ready()});
      return route.abort().catch(()=>{});
    }
    if(mode==='drop'&&i===1)return route.abort();
    return route.fulfill({contentType:'application/json',body:batches[i].body,
      headers:{'Access-Control-Allow-Origin':'*'}});
  });
  const start=Date.parse(before.fetched),received=Date.parse(after.fetched);
  await page.addInitScript(([a,b])=>{
    // Only the atlas owns this clock. Sandboxed research frames cannot read storage.
    if(window!==window.top)return;
    const clock=sessionStorage.getItem('reopened')?b:a;
    Date.now=()=>clock;
  },[start,received]);
  await page.goto(url);
  const radius=warning?200:100;
  const id=await page.evaluate(radius=>{
    const matches=sites.filter(s=>Planner.eligible(s)&&
      Planner.issue(sites,outlook,{origin:s.id,radius,days:5}).kind==='move');
    if(matches.length!==1||matches[0].state!=='BCS')throw Error('Different December choices');
    return matches[0].id;
  },radius);
  await page.selectOption('#home',id);
  await tap('#starsOnly');await tap('#plus');await tap('#tripButton');
  await page.selectOption('#radius',String(radius));
  await tap('#savePlan');
  const original=await history(),view=await viewport();
  assert.equal(original.length,1);
  assert.equal(original[0].plan.kind,'move');
  assert.equal(original[0].plan.options.radius,radius);
  assert.equal(view[3],'true');
  assert.equal(await page.locator('#planWeather').count(),0);
  const tick=t=>page.evaluate(t=>{Date.now=()=>t;checkClock()},t);
  const morning=Date.parse(after.init)+15*H;
  assert(morning<received&&B.eligible(received)===Date.parse(after.init));
  if(!warning){
    await tick(start-H);
    assert.equal(await page.evaluate(()=>outlook.status),'clock');
    assert.equal(await page.locator('#planWeather').count(),0);
    await tick(start);
    // Paused for a conflict before another issue is eligible, or for
    // invalid timing, the plan must retain its offline recovery instructions.
    for(const status of ['conflict','invalid']){
      await page.evaluate(status=>{
        forecast=status==='invalid'?{...fileForecast,hours:215}:{...fileForecast,conflict:true};
        refreshScores();
      },status);
      assert.equal(await page.evaluate(()=>outlook.status),status);
      assert.equal(await page.locator('#planWeather').count(),0);
      assert(await page.isVisible('#recoverForecast'));
    }
    await page.evaluate(()=>{forecast=fileForecast;refreshScores()});
  }
  await tick(morning);
  assert.equal(await page.evaluate(()=>outlook.status),'old');
  assert.match(await page.innerText('#planRequest'),/Open-Meteo.*0.01°/);
  assert.equal(await page.locator('#beforeDrive').count(),0);
  assert.deepEqual(await history(),original);
  assert.deepEqual(calls,[]);
  await fits();
  await tick(received);
  if(!warning){
    mode='wait';
    await tap('#planWeather');
    await page.waitForFunction(()=>$('weatherProgress').textContent.includes('Downloading'));
    await Promise.race([started,new Promise((_,reject)=>setTimeout(()=>reject(Error('No request')),5000))]);
    if(touch)await tap('#weatherStop');
    else await page.keyboard.press('Escape');
    release();
    await page.waitForSelector('#weatherDialog',{state:'hidden'});
    assert(await page.isVisible('#planWeather'));
    assert.equal(await page.evaluate(()=>localStorage.getItem(BrowserWeather.key)),null);
    assert.deepEqual(await history(),original);
    mode='drop';
    await tap('#planWeather');
    await page.waitForFunction(()=>$('weatherStop').textContent==='Back to plan');
    assert.match(await page.innerText('#weatherProgress'),/interrupted/);
    assert.match(await page.innerText('#weatherProgress'),/Browser update failed/);
    await fits();
    await tap('#weatherStop');
    assert.match(await page.innerText('#planWeather'),/Retry/);
    assert.match(await page.innerText('#planRequest'),/Browser update failed/);
    assert.equal(await page.locator('#beforeDrive').count(),0);
    assert.deepEqual(await history(),original);
    assert.deepEqual(calls,[0,0,1]);
  }
  mode='full';
  await tap('#planWeather');
  await page.waitForFunction(()=>$('weatherStop').textContent==='Back to plan');
  mode='';
  assert.deepEqual(calls,warning?[0,1]:[0,0,1,1]);
  assert.equal(await page.innerText('#weatherHeading'),warning?'Saved plan has a wind warning':'Wind updated');
  await tap('#weatherStop');
  assert(await page.evaluate(f=>$('tripDialog').open&&!$('guide').open&&outlook.status==='current'&&
    forecast.init===f.init&&BrowserWeather.same(forecast,f),after));
  assert.deepEqual(await viewport(),view);
  const saved=await history();
  assert.deepEqual(saved[0].plan,original[0].plan);
  assert.equal(saved[0].checked,Date.parse(after.init));
  assert.equal(saved.length,1);
  assert.equal(await page.locator('#planWeather').count(),0);
  assert.equal(await page.isVisible('#windReview'),warning);
  await tap('#beforeDrive');
  if(warning){
    assert.equal(saved[0].flag.type,'daytime');
    assert.match(await page.innerText('#driveResult'),/Review the wind warning/);
    assert.equal(await page.locator('#readyTime,#morningCheck').count(),0);
  }else{
    await page.selectOption('#readyTime','12');
    assert.match(await page.innerText('#morningCheck'),/Daytime checks still pass/);
    assert.match(await page.innerText('#hoursLeft'),/Forecast · Moving adds 13 comfortable hours/);
  }
  await fits();
  await page.evaluate(()=>sessionStorage.setItem('reopened','1'));
  await page.reload();
  await tap('#tripButton');
  assert.equal(await page.isVisible('#windReview'),warning);
  assert.deepEqual(await history(),saved);
  assert.equal(await page.evaluate(()=>forecast.init),after.init);
  assert.deepEqual(errors,[]);
  await page.close();
}
