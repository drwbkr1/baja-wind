// Offline check of five-day picks. The study passes local forecasts over stdin.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js');
function replay({sites,runs}){
  const out=[];
  for(const [i,fc] of runs.entries()){
    if(!fc)continue;
    const model=W.build(fc,sites,Date.parse(fc.fetched));
    assert.ok(!model.warning);
    for(const origin of sites.filter(P.eligible)){
      const nearby=P.nearby(sites,origin,100);
      for(const scope of ['beach','all']){
        const pool=scope==='all'?nearby:nearby.filter(W.freeBeach);
        const s=W.shortlist(pool,model,1,'daytime',5).picks[0];
        const score=s?Math.round(W.period(model.bySite[s.id],1,5).comfort.daytime):null;
        const low=s?W.lowDays(model,s,1,5).map(x=>[x.offset,x.peak.lead]):[];
        out.push({i,origin:origin.id,scope,first:s?.id??null,score,low});
      }
    }
  }
  process.stdout.write(JSON.stringify(out));
}

async function screen(browser,width){
  const touch=width<740,page=await browser.newPage({offline:true,hasTouch:touch,timezoneId:'Asia/Tokyo',
    viewport:{width,height:width===320?640:850}});
  const errors=[];
  page.setDefaultTimeout(6500);
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  const tap=q=>touch?page.tap(q):page.click(q);
  const file=require('node:path').resolve(__dirname,'../data/sites/index.html');
  await page.goto(require('node:url').pathToFileURL(file).href);
  const n=await page.evaluate(()=>{
    Date.now=()=>Date.parse(fileForecast.fetched);
    refreshScores();
    if(outlook.warning)throw Error('Need complete, timely issue');
    const checks=sites.filter(Planner.eligible);
    let views=0;
    for(const s of checks){
      const days=outlook.bySite[s.id].days;
      for(let i=1;i<8;i++)for(let count=1;i+count<=8;count++){
        const expected=[];
        if(count>1)for(let d=i;d<i+count;d++){
          const subset=days[d].hours.filter(h=>h.hour>=9&&h.hour<17);
          if(subset.every(h=>h.score<80))
            expected.push(subset.find(h=>h.gust===Math.max(...subset.map(x=>x.gust))).utc);
        }
        const actual=Wind.lowDays(outlook,s,i,count).map(x=>x.peak.utc);
        if(JSON.stringify(actual)!==JSON.stringify(expected))throw Error('Hourly scan differs');
        views++;
      }
    }
    setHome(checks[0].id);
    return views;
  });
  await tap('#tripButton');await tap('#savePlan');
  const saved=()=>page.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  await page.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  if(await page.isVisible('#tripDialog'))await page.keyboard.press('Escape');
  const plan=await saved();
  // Make two low days in one camp only. The night peak is deliberately larger.
  await page.evaluate(()=>{
    const s=home;
    $('q').value=s.name;$('q').dispatchEvent(new Event('input'));
    const fc=structuredClone(fileForecast),g=fc.data[s.id];
    g.speed.fill(0);g.gust.fill(0);
    for(const d of [2,4])for(const h of outlook.bySite[s.id].days[d].hours){
      if(h.hour>=9&&h.hour<17)g.speed[h.lead]=10*1.609344;
      if(h.hour===13||h.hour===15)g.gust[h.lead]=27*1.609344;
      if(h.hour===20)g.gust[h.lead]=50*1.609344;
    }
    forecast=fc;refreshScores();
  });
  const labels=()=>page.locator('.pick-low').count();
  assert.match(await page.innerText('.pick-low'),/2 days/);
  await tap('.pick-card');
  assert.equal(await page.locator('.low-days button').count(),2);
  assert.equal(await page.locator('.mini-week .low-day').count(),2);
  const fits=()=>page.evaluate(()=>['html','#quick','.pick-name','.low-days'].every(q=>
    [...document.querySelectorAll(q)].every(e=>e.scrollWidth<=e.clientWidth+1)));
  assert.ok(await fits());
  await tap('.low-days button:last-child');
  assert.ok(await page.evaluate(()=>inspectDay===4&&inspectedHour().hour===13&&
    Math.round(inspectedHour().gust)===27&&detailSite===home));
  await tap('#closeSite');
  assert.equal(await page.inputValue('#pickLength'),'5');
  await page.selectOption('#pickLength','date3-2');
  await tap('#more');await tap('[data-rank=general]');
  assert.match(await page.innerText('.pick-low'),/No daytime hours at 80/);
  assert.ok(await page.evaluate(()=>metric==='general'&&$('quick').querySelector('.low-day').dataset.date==='4'));
  await page.selectOption('#pickLength','date4');
  assert.equal(await labels(),0);
  await page.selectOption('#pickLength','5');
  await page.evaluate(()=>{prefs=Wind.settings({wind:12});refreshScores()});
  assert.equal(await labels(),0);
  await page.evaluate(()=>{prefs=Wind.defaults;refreshScores()});
  assert.equal(await labels(),1);
  await page.evaluate(()=>{
    const fc=structuredClone(forecast);
    fc.data[home.id].speed[outlook.bySite[home.id].days[5].hours[10].lead]=null;
    forecast=fc;refreshScores();
  });
  assert.equal(await labels(),0);
  assert.equal(await page.locator('.low-days').count(),0);
  for(const status of ['failed','conflict','missing','old']){
    await page.evaluate(status=>{
      forecast=status==='missing'?null:{...fileForecast,[status]:true};
      Date.now=()=>Date.parse(fileForecast.fetched)+(status==='old'?48*3600000:0);
      refreshScores();
    },status);
    assert.ok(await page.evaluate(()=>outlook.warning&&!document.querySelector('.pick-low,.low-days,.low-day')));
  }
  assert.equal(await saved(),plan);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(width,n,'camp windows, periods, General, gust jump, thresholds, saved plans and paused forecasts passed');
}
if(process.argv.includes('--replay')){
  replay(JSON.parse(require('node:fs').readFileSync(0,'utf8')));
}else{
  (async()=>{
    const browser=await require('playwright-core').chromium.launch({headless:true});
    try{for(const w of [320,390,768,1366])await screen(browser,w)}
    finally{await browser.close()}
  })().catch(e=>{console.error(e.stack.slice(0,600));process.exitCode=1});
}
