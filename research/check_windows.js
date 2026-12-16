// Public test against a complete local atlas. No network or existing user storage.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');

async function check(browser,width){
  const page=await browser.newPage({offline:true,viewport:{width,height:width===320?640:840}});
  page.setDefaultTimeout(5000);
  const errors=[];
  page.on('pageerror',()=>errors.push('Page error'));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request')});
  await page.goto(pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href);
  const open=()=>page.click('#tripButton');
  const close=()=>page.click('#closeTrip');
  const select=value=>page.selectOption('#pickLength',value);
  const stored=()=>page.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const fit=async()=>assert(await page.locator(
    'html,#trip,#tripDialog,#tripContent,#tripInputs,#tripChoice,#tripDetail,.timing-row'
  ).evaluateAll(nodes=>nodes.every(n=>n.scrollWidth<=n.clientWidth+2)));
  const home=await page.evaluate(()=>{
    Date.now=()=>Date.parse(forecast.init)+17*3600000;
    checkClock();
    if(outlook.warning)return null;
    return sites.find(s=>Planner.eligible(s)&&outlook.bySite[s.id]?.days.length===8)?.id;
  });
  assert(home,'Needs a complete atlas received within 17 hours of issue');
  await page.selectOption('#home',home);
  const values=await page.locator('#pickLength option').evaluateAll(nodes=>nodes.map(n=>n.value));
  assert.equal(values.length,28);
  let multi=0;
  for(const value of values){
    await select(value);
    const [first,n]=value.startsWith('date')?value.slice(4).split('-').map(Number):[1,Number(value)];
    const dates=(await page.innerText('#stayCaption')).split(' · ')[0];
    await open();
    if(n>1){
      multi++;
      assert.equal(await page.inputValue('#duration'),value);
      assert((await page.textContent('#tripStatus')).startsWith(dates+' · '));
      assert.equal(await page.locator('#tripChoice .trip-row small').first().textContent(),
        await page.evaluate(([first,n])=>{
          const days=outlook.bySite[home.id].days;
          return [first,first+n-1].map(i=>days[i].date.split(',')[0]).join(' – ');
        },[first,n]));
      assert.equal(await page.locator('#tripChoice .wait-note').count(),Number(first>1));
      assert(await page.isVisible('#savePlan'));
    }else{
      assert.equal(await page.inputValue('#duration'),'');
      assert.equal(await page.locator('#savePlan').count(),0);
      assert.match(await page.textContent('#tripTitle'),/2–7 days/);
    }
    await fit();
    await close();
  }
  assert.equal(multi,21);
  assert.equal(await stored(),null);
  await select('date3-3');
  await open();
  await page.click('#savePlan');
  await close();
  const original=await stored();
  const [{plan}]=JSON.parse(original);
  assert.equal(plan.baseline.length,5);
  assert(plan.baseline.every((d,i)=>d.site===(i<2?home:plan.target)));
  assert.equal(plan.options.wait,2);
  await select('date6-2');
  await select('date2');
  await open();
  await page.click('#replan');
  assert.equal(await page.inputValue('#duration'),'3');
  await page.selectOption('#duration','date6-2');
  await close();
  assert(await stored()===original);
  assert.deepEqual(errors,[]);
  await page.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    for(const width of [320,390,768,1366])await check(browser,width);
    console.log('All 21 stays, 7 single dates and saved priority passed at four widths');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
