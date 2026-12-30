// Replace an isolated local file while its earlier contents are still open.
// The archived batches answer only an explicit wind update. Never touch the live atlas.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const {mkdtempSync,writeFileSync,unlinkSync,rmdirSync,existsSync}=require('node:fs');
const {join,resolve}=require('node:path');
const {before,after,batches,snapshot}=require('./check_browser_weather.js');

async function check(browser,width,saved){
  const ctx=await browser.newContext({offline:true,viewport:{width,height:820},hasTouch:width<700});
  ctx.setDefaultTimeout(6000);
  const dir=mkdtempSync(resolve(__dirname,'../data/transfer-'));
  const path=join(dir,'index.html'),url=pathToFileURL(path).href,errors=[],sent=[];
  const open=async(delayed=false)=>{
    const p=await ctx.newPage();
    p.on('pageerror',e=>errors.push(e.name));
    await p.addInitScript(({time,delayed})=>{
      Date.now=()=>time;
      if(delayed)for(const name of ['storage','focus','visibilitychange'])
        addEventListener(name,e=>e.stopImmediatePropagation(),true);
    },{time:Date.parse(after.fetched),delayed});
    await p.goto(url);
    return p;
  };
  const history=p=>p.evaluate(()=>JSON.parse(localStorage.getItem('baja.wind.plans.v1')||'[]'));
  const view=p=>p.evaluate(()=>[zoom,cx,cy,$('starsOnly').getAttribute('aria-pressed'),$('q').value,home?.id]);
  const fits=p=>p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&
    (!$('tripContent')||$('tripContent').scrollWidth<=$('tripContent').clientWidth+1));
  try{
    let updating=false;
    await ctx.route('https://**/*',async route=>{
      const i=batches.findIndex(b=>b.url===route.request().url());
      if(!updating||i<0){errors.push('Unexpected request');return route.abort()}
      sent.push(i);
      return route.fulfill({body:batches[i].body,contentType:'application/json',
        headers:{'Access-Control-Allow-Origin':'*'}});
    });
    writeFileSync(path,snapshot(before));
    const old=await open(),late=saved?null:await open(true);
    const origin=await old.evaluate(fc=>{
      const next=Wind.build(fc,sites);
      return sites.filter(Planner.eligible).find(s=>{
        const p=Planner.issue(sites,outlook,{origin:s.id,days:5});
        return p.kind==='stay'&&Planner.assess({plan:p,checked:p.init},sites,next).state==='worse';
      }).id;
    },after);
    for(const p of [old,late].filter(Boolean)){
      await p.selectOption('#home',origin);
      await p.click('#starsOnly');
      await p.click('#plus');
      await p.click('#tripButton');
      await p.waitForSelector('#savePlan');
    }
    if(saved)await old.click('#savePlan');
    const original=await history(old),viewport=await view(old);
    assert.equal(viewport[3],'true');
    assert.equal(original.length,saved?1:0);
    writeFileSync(path,snapshot(after));
    assert.equal(await old.evaluate(()=>outlook.status),'due');
    const fresh=await open();
    assert.equal(await fresh.evaluate(()=>outlook.status),'current');
    await old.waitForFunction(()=>outlook.status==='superseded'&&!$('savePlan'));
    assert.equal(await old.locator('.pick-card').count(),0);
    assert.equal(await old.evaluate(()=>forecast.init),before.init);
    assert.deepEqual(await view(old),viewport);
    assert(await fits(old));
    assert.equal(await fresh.evaluate(()=>localStorage.getItem(BrowserWeather.key)),null);
    if(saved){
      await old.waitForFunction(()=>$('trip').dataset.state==='worse');
      const records=await history(fresh);
      assert.equal(records.length,1);
      assert.deepEqual(records[0].plan,original[0].plan);
      assert.equal(records[0].checked,Date.parse(after.init));
      assert.equal(records[0].flag.init,records[0].checked);
    }else{
      assert.match(await old.innerText('#verdict'),/newer wind.*updated file/);
      assert(await late.isVisible('#savePlan'));
      await fresh.close();
      await late.click('#savePlan');
      assert.equal(await late.evaluate(()=>outlook.status),'superseded');
      assert(await late.isHidden('#savePlan'));
      assert.deepEqual(await history(late),[]);
      await late.close();
      writeFileSync(path,snapshot(before));
      const reopened=await open();
      assert.equal(await reopened.evaluate(()=>outlook.status),'superseded');
      assert.match(await reopened.innerText('#trip'),/Newer atlas opened/);
      assert(await fits(reopened));
      assert.deepEqual(sent,[]);
      await reopened.click('#tripButton');
      await reopened.waitForSelector('#getWeather');
      updating=true;
      await reopened.click('#getWeather');
      await reopened.waitForFunction(()=>$('weatherStop').textContent==='Done');
      await old.waitForSelector('#updatePreview');
      assert.equal(await old.evaluate(()=>outlook.status),'current');
      assert.deepEqual(await view(old),viewport);
      assert.deepEqual(sent,[0,1]);
      await old.click('#updatePreview');
      await old.click('#savePlan');
      assert.equal((await history(old))[0].plan.init,Date.parse(after.init));
    }
    assert.deepEqual(errors,[]);
    console.log(width,saved?'saved plan and warning':'delayed Save, reopening, map state and recovery','passed');
  }finally{
    await ctx.close();
    if(existsSync(path))unlinkSync(path);
    rmdirSync(dir);
  }
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    for(const w of [320,390,768,1366])for(const saved of [false,true])await check(browser,w,saved);
  }finally{await browser.close()}
})().catch(e=>{
  console.error(e.name,e.stack.split('\n').filter(s=>s.includes('at ')&&s.includes('check_file_update.js:')));
  process.exitCode=1;
});
