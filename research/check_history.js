// Replay actual campsite receipts across an omitted 12 UTC issue. No late downloads in the test.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {execFileSync}=require('node:child_process');
const source=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const [roster,before,gap,after,following]=JSON.parse(execFileSync('python',['-c',
  'import repeat_study as r,json; s=r.inputs()[0]; print(json.dumps([s["sites"],*s["runs"][-4:]]))'
],{cwd:__dirname,encoding:'utf8',maxBuffer:4*1024*1024}));
assert.equal(gap,null);
assert.equal(Date.parse(after.init)-Date.parse(before.init),24*3600000);
const start=source.indexOf('{"sites":'),end=source.indexOf('\n',start);
assert(start>0&&end>start);
const catalog=JSON.parse(source.slice(start,end).trim().replace(/;$/,''));
// Replay the evidence available then. Only later parking notes and source checks may differ.
const revised=new Set(['check_url','source_date','checked_on','access_alert','access_notes']);
assert(catalog.sites.length===roster.length&&catalog.sites.every((s,i)=>
  Object.keys(roster[i]).every(k=>revised.has(k)||s[k]===roster[i][k])),'Expected the matching roster');
catalog.sites=catalog.sites.map((s,i)=>({...s,...roster[i]}));
const url='https://atlas.invalid/index.html';
function snapshot(f,now,previous){
  const encode=x=>JSON.stringify(x).replaceAll('<','\\u003c');
  return source.slice(0,start)+encode({...catalog,forecast:f})+';\n'+
    'Date.now=()=>'+now+'; layers.previousIssue='+encode(previous??null)+';'+source.slice(end);
}

async function check(browser,width){
  const page=await browser.newPage({offline:true,viewport:{width,height:830},hasTouch:width<700});
  const errors=[];
  let html=snapshot(before,Date.parse(before.fetched));
  page.on('pageerror',()=>errors.push('Script error'));
  page.on('request',r=>{if(r.url()!==url)errors.push('External request')});
  page.setDefaultTimeout(5000);
  await page.route(url,r=>r.fulfill({contentType:'text/html; charset=utf-8',body:html}));
  await page.goto(url);
  const origin=await page.evaluate(f=>{
    const now=Date.parse(f.fetched),model=Wind.build(f,sites,now);
    for(const s of sites.filter(Planner.eligible)){
      const plan=Planner.issue(sites,outlook,{origin:s.id,days:5,scope:'free'});
      if(plan.kind==='stay'&&Planner.assess({plan,checked:plan.init},sites,model,now).state==='held')
        return s.id;
    }
  },after);
  assert(origin);
  const read=()=>page.evaluate(()=>JSON.parse(localStorage.getItem('baja.wind.plans.v1'))[0]);
  await page.selectOption('#home',origin);
  await page.click('#tripButton');
  await page.click('#savePlan');
  const original=await read();
  assert.equal(original.checked,Date.parse(before.init));
  assert.equal(original.lastGap,undefined);
  html=snapshot(before,Date.parse(before.init)+24*3600000);
  await page.reload();
  assert.equal(await page.evaluate(()=>outlook.status),'old');
  assert.deepEqual(await read(),original);
  await page.click('#tripButton');
  assert.equal(await page.locator('.check-gap').count(),0);
  html=snapshot(after,Date.parse(after.fetched));
  await page.reload();
  const checked=await read();
  assert.deepEqual(checked.plan,original.plan);
  assert.deepEqual(checked.lastGap,{from:Date.parse(before.init),to:Date.parse(after.init)});
  assert.equal(checked.flag,undefined);
  assert.equal(await page.locator('#trip').getAttribute('data-state'),'held');
  await page.click('#tripButton');
  const panel=page.locator('.check-gap');
  assert.match(await panel.innerText(),/1 forecast run unchecked/);
  await panel.locator('summary').focus();
  await page.keyboard.press('Enter');
  assert.match(await panel.innerText(),/2026-12-28 12:00 UTC/);
  assert(await page.evaluate(()=>['html','#tripDialog','#tripContent','.check-gap'].every(k=>{
    const n=document.querySelector(k);
    return n.scrollWidth<=n.clientWidth+1;
  })));
  await page.reload();
  assert.deepEqual(await read(),checked);
  html=snapshot(following,Date.parse(following.fetched),after);
  await page.reload();
  const later=await read();
  assert.deepEqual(later.plan,original.plan);
  assert.equal(later.checked,Date.parse(following.init));
  assert.deepEqual(later.lastGap,checked.lastGap);
  await page.click('#tripButton');
  assert.equal(await panel.count(),1);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(width,'cutoff, gap, keyboard, unchanged plan and later issue passed');
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const w of [320,390,768,1366])await check(browser,w)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
