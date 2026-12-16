// Optional offline browser check. Storage and clock changes last for this test page only.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');

async function check(browser,width){
  const page=await browser.newPage({offline:true,viewport:{width,height:844}});
  const errors=[];
  page.on('pageerror',()=>errors.push('Page error'));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  page.setDefaultTimeout(5000);
  await page.goto(pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href);
  const clock=()=>page.evaluate(()=>{
    Date.now=()=>Date.parse(forecast.fetched);
    checkClock();
    if(outlook.warning)throw Error('Needs a complete forecast');
  });
  const saved=()=>page.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const fit=async()=>assert.deepEqual(await page.locator('html,nav,#trip,#tripDialog,#tripContent,#tripChoice,.more-camps')
    .evaluateAll(nodes=>nodes.filter(n=>n.clientWidth&&n.scrollWidth>n.clientWidth+1).map(n=>n.id||n.tagName)),[]);
  await clock();
  // Find a real empty free search where a traveler can opt into an all-fees beach comparison.
  const sample=await page.evaluate(()=>{
    let fallback;
    const pool=sites.filter(Planner.eligible);
    for(const s of pool){
      const opts={origin:s.id,days:5,scope:'beach'};
      if(Planner.evaluate(sites,outlook,opts).kind!=='watch')continue;
      if(pool.some(a=>Wind.freeBeach(a)&&Planner.distance(s,a)<=100))continue;
      for(const days of [5,4,3,2,6,7]){
        const plan=Planner.evaluate(sites,outlook,{...opts,days,scope:'beach_all'});
        if(!plan.alternatives?.length)continue;
        const best=plan.alternatives[0];
        const row={id:s.id,days:String(days),move:plan.kind==='move',fee:fees[best.fee][0],name:best.name};
        if(row.move&&best.fee==='paid')return row;
        fallback??=row;
      }
    }
    return fallback;
  });
  assert(sample,'Needs a starting camp with an all-fees beach alternative and no nearby free beach');
  const select=(id,value)=>page.selectOption('#'+id,value);
  const value=id=>page.inputValue('#'+id);
  await select('home',sample.id);
  await select('pickLength',sample.days);
  for(const price of ['','free','free_reported','free_verified','paid','unclear','beach_all','beach']){
    await select('price',price);
    const consistent=await page.evaluate(scope=>{
      const plan=Planner.evaluate(sites,outlook,{origin:home.id,days:pickLength,scope});
      const title=$('tripTitle').textContent;
      const match=plan.kind==='watch'?title.startsWith('No comparable'):plan.kind==='stay'?
        title.startsWith('Stay here'):title.includes(plan.alternatives[0].name);
      return match&&visible.every(s=>!$('price').value||Wind.feeFilters[scope](s));
    },price||'free');
    assert(consistent,price);
    await page.click('#tripButton');
    assert.equal(await value('planScope'),price||'free');
    assert.equal(await value('duration'),sample.days);
    await fit();
    await page.click('#closeTrip');
    assert.equal(await saved(),null);
  }
  await page.click('#nearby');
  await select('nearCenter',sample.id);
  await select('nearKm','100');
  await page.click('#beachInfo button');
  assert.equal(await value('price'),'beach_all');
  assert.equal(await value('nearCenter'),sample.id);
  assert.equal(await value('nearKm'),'100');
  if(sample.move){
    assert((await page.innerText('#tripTitle')).includes(sample.name));
    assert((await page.innerText('#tripStatus')).startsWith(sample.fee));
  }
  await page.click('#tripButton');
  assert.equal(await value('planScope'),'beach_all');
  if(sample.move)assert((await page.innerText('#tripChoice')).includes(sample.fee));
  await page.click('#savePlan');
  const original=await saved();
  assert.equal(JSON.parse(original)[0].plan.options.scope,'beach_all');
  await page.click('#closeTrip');
  await select('price','beach');
  assert.equal(await saved(),original);
  assert.equal(await page.getAttribute('#trip','data-state'),'held');
  if(sample.move)assert((await page.innerText('#tripStatus')).startsWith(sample.fee));
  await page.reload();
  await clock();
  assert.equal(await saved(),original);
  await page.click('#tripButton');
  await page.click('#replan');
  assert.equal(await value('planScope'),'beach_all');
  await fit();
  assert.equal(await saved(),original);
  assert.deepEqual(errors,[]);
  console.log(width,'eight fee selections, beach offer, saved plan, reload and new comparison passed. Move checked',sample.move);
  await page.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
