// Exercise only a complete private build in isolated offline browser profiles.
'use strict';
const assert=require('node:assert/strict');
const Wind=require('./wind.js'),Planner=require('./planner.js');

function evaluate({roster,forecast,layers}){
  const model=Wind.build(forecast,roster,Date.parse(forecast.fetched));
  assert.ok(!model.warning);
  const pool=roster.filter(Planner.eligible);
  return pool.map(s=>{
    const plan=Planner.evaluate(roster,model,{origin:s.id,scope:'beach',radius:100,days:5});
    const skipped=plan.excluded.filter(x=>x.reason==='shared-grid').map(x=>x.id).sort();
    const peers=Wind.sharedCamps(s,pool,model,1,'daytime',5).map(b=>({
      id:b.id,water:Wind.peerShore(s,b,model,1,5,layers)
    }));
    return {id:s.id,kind:plan.kind,skipped,peers};
  });
}

async function run(browser,width){
  const touch=width<741;
  const page=await browser.newPage({offline:true,hasTouch:touch,viewport:{width,height:width===320?640:850}});
  const errors=[];
  page.setDefaultTimeout(5000);
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  const file=require('node:path').resolve(__dirname,'../data/sites/index.html');
  await page.goto(require('node:url').pathToFileURL(file).href);
  const tap=q=>touch?page.tap(q):page.click(q);
  const cases=await page.evaluate(()=>{
    Date.now=()=>Date.parse(fileForecast.fetched);
    refreshScores();
    if(outlook.warning)throw Error('Need a complete atlas');
    const pool=sites.filter(s=>Planner.eligible(s)&&Wind.freeBeach(s));
    return pool.flatMap(s=>Wind.sharedCamps(s,pool,outlook,1,'daytime',5).map(b=>{
      const p=Planner.evaluate(sites,outlook,{origin:s.id,scope:'beach',radius:100,days:5});
      return {id:s.id,other:b.id,watch:p.kind==='watch'};
    }));
  });
  const sample=cases.find(x=>x.watch);
  assert.ok(sample&&cases.length>=2,'Need an origin with a shared point and no separate nearby match');
  await page.selectOption('#price','beach');
  for(const {id,other,watch} of cases){
    await page.selectOption('#home',id);
    await page.evaluate(other=>{
      const s=sites.find(x=>x.id===other);
      $('q').value=s.name;
      $('q').dispatchEvent(new Event('input'));
    },other);
    assert.equal(await page.locator('.home-peer').count(),1);
    assert.equal(await page.getAttribute('.pick-card:first-child','data-id'),other);
    assert.equal((await page.innerText('#tripTitle')).includes('shares your forecast point'),watch);
    await page.locator('#q').fill('');
    await page.evaluate(id=>choose(sites.find(s=>s.id===id)),id);
    await tap('#peerCamps > summary');
    await tap('.peer-shore summary');
    assert.ok(await page.evaluate(()=>['html','#peerCamps','.peer-shore','.pick-card']
      .every(q=>[...document.querySelectorAll(q)].every(n=>n.scrollWidth<=n.clientWidth+1))));
    assert.match(await page.innerText('.peer-shore'),/Full 10 km .* of 40/);
    await tap('#peerCamps button');
    assert.ok(await page.evaluate(other=>selected.id===other&&home!==selected,other));
  }
  await page.selectOption('#home',sample.id);
  await tap('#tripButton');
  assert.match(await page.innerText('#tripContent'),/shared forecast cannot tell which camp is calmer/i);
  await tap('#savePlan');
  const saved=()=>page.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  await page.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  if(await page.isVisible('#tripDialog'))await page.keyboard.press('Escape');
  const plan=await saved();
  assert.equal(JSON.parse(plan)[0].plan.kind,'watch');
  await page.selectOption('#pickLength','date2-3');
  await page.evaluate(()=>choose(home));
  await tap('#peerCamps > summary');
  await tap('.peer-shore summary');
  assert.match(await page.innerText('.peer-shore'),/Full 10 km .* of 24/);
  await page.evaluate(()=>{
    const layer=layers.upwindPair;
    layers.upwindPair=null;compare();
    if($('peerCamps')?.querySelector('.peer-shore')||!$('peerCamps'))throw Error('No-layer fallback');
    layers.upwindPair=layer;
  });
  await page.evaluate(other=>{
    const s=sites.find(x=>x.id===other);
    $('q').value=s.name;$('q').dispatchEvent(new Event('input'));
    if(!document.querySelector('.home-peer'))throw Error('Matching camp outside filter');
    const h=outlook.bySite[s.id].days[2].hours[3];
    h.direction+=1;compare();
    if(document.querySelector('.home-peer'))throw Error('Mismatched overnight direction');
    refreshScores();
    if(!document.querySelector('.home-peer'))throw Error('Fresh series');
  },sample.other);
  for(const status of ['failed','conflict','missing','old']){
    await page.evaluate(status=>{
      forecast=status==='missing'?null:{...fileForecast,[status]:true};
      Date.now=()=>Date.parse(fileForecast.fetched)+(status==='old'?48*3600000:0);
      refreshScores();
    },status);
    assert.ok(await page.evaluate(()=>outlook.warning&&!$('peerCamps')&&!document.querySelector('.home-peer')));
  }
  assert.equal(await saved(),plan);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(width,cases.length,'ordered peers, hidden home, watch, later dates, interrupted forecasts and persistence passed');
}

if(process.argv.includes('--compare')){
  process.stdout.write(JSON.stringify(evaluate(JSON.parse(require('node:fs').readFileSync(0,'utf8')))));
}else{
  (async()=>{
    const browser=await require('playwright-core').chromium.launch({headless:true});
    try{for(const width of [320,390,768,1366])await run(browser,width)}
    finally{await browser.close()}
  })().catch(e=>{console.error(e.stack.slice(0,640));process.exitCode=1});
}
