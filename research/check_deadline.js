// Optional offline check with a complete atlas. Isolated browser storage for every width.
'use strict';
const {chromium} = require('playwright-core');
const assert = require('node:assert/strict');
const {resolve} = require('node:path');
const {pathToFileURL} = require('node:url');

async function check(browser,width){
  const page = await browser.newPage({offline:true,viewport:{width,height:width===320?640:840}});
  page.setDefaultTimeout(5000);
  const errors = [];
  page.on('pageerror',()=>errors.push('Script error'));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Network request');});
  await page.goto(pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href);
  const time = age => page.evaluate(age=>{
    Date.now=()=>Date.parse(forecast.init)+age*3600000;
    checkClock();
    return outlook.status;
  },age);
  const saved = ()=>page.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const fits = async()=>assert(await page.evaluate(()=>[
    'html','#trip','#tripDialog','.trip-bar','#checkUpdate','#guide[open] .menu'
  ].every(selector=>{
    const el=document.querySelector(selector);
    return !el||el.scrollWidth<=el.clientWidth+2;
  })));
  assert.equal(await time(17.99),'current','Requires an intact atlas downloaded before the update window');
  const [south,north] = await page.evaluate(()=>['BCS','BC'].map(
    state=>sites.find(s=>s.state===state&&Planner.eligible(s))?.id));
  assert(south&&north,'Needs an eligible camp in each state');
  await page.selectOption('#home',south);
  assert(await page.isHidden('#checkUpdate'));
  await page.click('#tripButton');
  await page.selectOption('#radius','50');
  assert(await page.isHidden('#planDeadline'));
  assert.equal(await time(18),'due');
  assert.equal(await page.inputValue('#radius'),'50');
  assert.match(await page.innerText('#planDeadline'),/BCS/);
  await fits();
  await page.selectOption('#origin',north);
  assert.match(await page.innerText('#planDeadline'),/ BC\./);
  await page.selectOption('#origin',south);
  await page.click('#savePlan');
  await page.click('#closeTrip');
  const original=await saved();
  assert(original);
  await page.selectOption('#home',north);
  assert(await page.isVisible('#homeAdvice'));
  assert(await page.evaluate(()=>$('homeAdvice').getBoundingClientRect().top >=
                                 $('tripStatus').getBoundingClientRect().bottom));
  assert.match(await page.innerText('#checkUpdate'),/ BC .*BCS/);
  await fits();
  await page.click('#checkUpdate');
  assert(await page.isVisible('#timing'));
  assert(await page.evaluate(()=>document.activeElement===$('edition')));
  assert.match(await page.innerText('#localTimes'),/ BC .*BCS/);
  await fits();
  await page.keyboard.press('Escape');
  await page.click('#tripButton');
  assert.equal(await time(23.99),'due');
  assert(await page.isVisible('#planDeadline'));
  assert.equal(await time(24),'old');
  assert(await page.isHidden('#planDeadline'));
  assert(await page.isHidden('#checkUpdate'));
  assert(await page.isVisible('#recoverForecast'));
  assert.equal(await page.locator('.pick-card').count(),0);
  assert.equal(await saved(),original);
  assert.deepEqual(errors,[]);
  await page.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    for(const w of [320,375,390,740,741,768,1024,1366])await check(browser,w);
    console.log('Offline comparison cutoff and saved priority passed at eight widths');
  }finally{
    await browser.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
