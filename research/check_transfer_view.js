// Optional Chromium test. Exercise the saved atlas in isolated, offline contexts.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const {execFileSync}=require('node:child_process');
const file=resolve(__dirname,'../data/sites/index.html');
const stamp=JSON.parse(readFileSync(file,'utf8').match(/(\{"sites":.*\});\r?\n/)[1]).forecast.fetched;
const expected=JSON.parse(execFileSync('python',['-S','-c',
  'import transfer_view as v,json; print(json.dumps(v.build()))'],{cwd:__dirname,encoding:'utf8'}));

async function exercise(browser,width){
 const touch=width<700;
 const page=await browser.newPage({offline:true,viewport:{width,height:820},hasTouch:touch});
 const url=pathToFileURL(file).href;
 const failures=[];
 page.setDefaultTimeout(6000);
 page.on('request',r=>{if(r.url()!==url)failures.push('Unexpected request')});
 page.on('pageerror',()=>failures.push('Unexpected error'));
 await page.addInitScript(t=>{Date.now=()=>t},Date.parse(stamp));
 await page.goto(url);
 const action=locator=>touch?locator.tap():locator.click();
 const press=id=>action(page.locator(id));
 const current=await page.evaluate(()=>sites.find(Planner.eligible).id);
 await page.selectOption('#home',current);
 await page.selectOption('#pickLength','5');
 await press('#tripButton');
 await press('#savePlan');
 await press('#closeTrip');
 await page.selectOption('#stay','camp');
 const state=()=>page.evaluate(()=>JSON.stringify([localStorage,$('home').value,$('pickLength').value,
     $('stay').value,$('tripStatus').textContent,$('geo').getAttribute('viewBox')]));
 const before=await state();
 assert(await page.evaluate(()=>!!localStorage.getItem('baja.wind.plans.v1')));
 const open=async()=>{
  await press('#guide>summary');
  await press('#openResearch');
  await page.locator('#researchDialog[open]').waitFor();
 };
 assert.equal(await page.getAttribute('#researchFrame','srcdoc'),null);
 assert.equal(await page.getAttribute('#researchFrame','sandbox'),'allow-scripts');
 await open();
 const f=page.frameLocator('#researchFrame'),bar=id=>f.locator('#bar-'+id);
 assert.equal(await f.locator('#headline').innerText(),'56 of 96 correct');
 assert(await f.locator('body').evaluate(()=>{
  try{void parent.document;return false}catch{return true}
 }));
 await action(bar('clock'));
 if(touch){
  await action(f.locator('#shortcut a'));
  assert(await f.locator('#readout').evaluate(el=>el.getBoundingClientRect().top<80));
 }
 assert.match(await f.locator('#effect').innerText(),/fixed 0 choices and lost 0/);
 await action(f.locator('#sensitivity summary'));
 await f.locator('#region').selectOption('north');
 await action(bar('both'));
 assert.deepEqual(await f.locator('#omit tbody tr').nth(1).locator('td').allTextContents(),['14 / 25','11']);
 await f.locator('#run').selectOption('monday');
 await f.locator('#measure').selectOption('excess');
 await action(bar('raw'));
 assert(await f.locator('#sensitivity').isHidden());
 await page.keyboard.press('Escape');
 await page.locator('#guide>summary:focus').waitFor();
 assert((await state())===before);
 await open();
 assert.equal(await f.locator('#run').inputValue(),'monday');
 const checks=await f.locator('body').evaluate((el,expected)=>{
  const get=id=>document.getElementById(id);
  const set=(id,x)=>{get(id).value=x;get(id).dispatchEvent(new Event('change'))};
  let n=0;
  for(const issue of Object.keys(expected)){
   set('run',issue);
   for(const [region,group] of Object.entries(expected[issue])){
    set('region',region);
    for(const metric of ['hit','excess','mae']){
     set('measure',metric);
     for(const [name,data] of Object.entries(group.methods)){
      const b=get('bar-'+name);
      b.click();
      const label=metric==='hit'?data.hit+' / '+group.n:data[metric].toFixed(2);
      if(b.getAttribute('aria-pressed')!=='true'||b.lastChild.textContent!==label||
        !get('contrast').textContent.startsWith(data.adverse+' of '+group.n+' times')||
        !get('coverage').textContent.includes(group.hours+' complete')||
        get('omit').childElementCount!==(region==='all'?2:1))throw Error('Result mismatch');
      n++;
     }
     if(document.documentElement.scrollWidth>el.clientWidth+1)throw Error('Result overflow');
    }
   }
  }
  return n;
 },expected);
 assert.equal(checks,162);
 await press('#closeResearch');
 await page.locator('#guide>summary:focus').waitFor();
 assert((await state())===before);
 assert.deepEqual(failures,[]);
 await page.close();
 console.log(width,checks,'comparisons, omitted stations, sandbox, saved plan, filter and offline controls passed');
}

(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  for(const width of [320,390,768,1366])await exercise(browser,width);
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,300));process.exitCode=1});
