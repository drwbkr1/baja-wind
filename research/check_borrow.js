// Verify the rebuilt local atlas offline against the exported totals.
'use strict';
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const {execFileSync}=require('node:child_process');
const {chromium}=require('playwright-core');
const file=name=>pathToFileURL(resolve(__dirname,name)).href;
const url=file('../data/sites/index.html');
const reference=JSON.parse(execFileSync('python',['-S','-c',
  'import borrow_view,json; print(json.dumps(borrow_view.build()))'],{cwd:__dirname,encoding:'utf8'}));

async function check(browser,width){
 const small=width<700;
 const p=await browser.newPage({offline:true,hasTouch:small,viewport:{width,height:820}});
 const errors=[];
 p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
 p.on('pageerror',e=>errors.push(e.message));
 p.setDefaultTimeout(6500);
 await p.goto(url);
 const press=sel=>small?p.tap(sel):p.click(sel);
 await p.selectOption('#home',await p.evaluate(()=>sites.find(Planner.eligible).id));
 for(const id of ['#tripButton','#savePlan','#closeTrip','#starsOnly'])await press(id);
 assert(await p.evaluate(()=>!!localStorage.getItem('baja.wind.plans.v1')));
 const state=()=>p.evaluate(()=>JSON.stringify([localStorage,home.id,$('tripStatus').textContent,
   $('geo').getAttribute('viewBox'),picks.map(s=>s.id),$('stay').value,Places.starred()]));
 const before=await state();
 for(const id of ['#guide>summary','#openResearch','#gainStudy'])await press(id);
 const f=p.frameLocator('#gainFrame');
 await f.locator('#arrivalTab').click();
 const title=f.locator('#historyTest summary');
 if(small)await title.tap();
 else{await title.focus();await p.keyboard.press('Enter')}
 assert.match(await f.locator('#borrowHeadline').innerText(),/0.98 to .1.14 h/);
 assert.match(await f.locator('#borrowCaution').innerText(),/one endpoint/);
 const snapshot=()=>f.locator('#borrowPanel').innerText();
 const original=await snapshot();
 await f.locator('#extraHour').check();
 await f.locator('#arrivalMethod').selectOption('planner');
 assert.equal(await snapshot(),original);
 await f.locator('#arrivalRegion').selectOption('north');
 assert.match(await f.locator('#borrowDiff').innerText(),/same drives/);
 await f.locator('#arrivalRun').selectOption('tuesday');
 await f.locator('#borrowMethod').selectOption('split');
 assert.match(await f.locator('#borrowExplain').innerText(),/starting camp/);
 const count=await f.locator('#historyTest').evaluate((panel,data)=>{
   const el=id=>document.getElementById(id);
   const set=(name,value)=>{
     el(name).value=value;
     el(name).dispatchEvent(new Event('change'));
   };
   const expect=(ok,key)=>{if(!ok)throw Error('History comparison '+key)};
   const signed=x=>(Number(Math.abs(x).toFixed(2))===0?'':x<0?'−':'+')+Math.abs(x).toFixed(2);
   let n=0;
   for(const [key,entry] of Object.entries(data)){
     const [area,issue]=key.split('_');
     set('arrivalRun',issue);
     set('arrivalRegion',area);
     const raw=entry.methods.raw;
     for(const [method,row] of Object.entries(entry.methods)){
       if(method==='raw')continue;
       set('borrowMethod',method);
       const [a,b,lo,hi]=row.change;
       const lower=signed(lo/(6*entry.starts)),upper=signed(hi/(6*entry.starts));
       const range=lower===upper?lower:lower+' to '+upper;
       expect(el('borrowHeadline').innerText===range+' h per start vs. raw IFS',key+method);
       expect(el('borrowScope').innerText.endsWith(entry.starts+' starts'),key);
       expect(el('borrowDiff').innerText.startsWith(a+b?a+' move':'The same'),key);
       expect(el('borrowExplain').innerText.length>30,method);
       const table=[...el('borrowRows').rows];
       const stats=v=>[...v.counts.slice(0,raw.counts[3]||row.counts[3]?4:3).map(String),
         ...(row.mae===null?[]:[v.mae.toFixed(2)+' mph'])];
       for(const [i,values] of [[1,stats(raw)],[2,stats(row)]]){
         expect(table.length===values.length,key);
         expect(table.every((tr,j)=>tr.cells[i].innerText===values[j]),key+method);
       }
       expect(document.documentElement.scrollWidth<=document.body.clientWidth+1,key);
       expect([...panel.querySelectorAll('td,th,h2,p')].every(c=>c.scrollWidth<=c.clientWidth+1),key);
       n++;
     }
   }
   return n;
 },reference);
 assert.equal(count,60);
 await f.locator('#betterTab').click();
 await f.locator('#arrivalTab').click();
 assert.equal(await f.locator('#borrowMethod').inputValue(),'reverse');
 assert(await f.locator('#extraHour').isChecked());
 await title.focus();
 await p.keyboard.press('Escape');
 await p.locator('#researchDialog').waitFor({state:'hidden'});
 assert.equal(await state(),before);
 assert.deepEqual(errors,[]);
 await p.close();
 console.log(width,'all 60 station history comparisons, saved trip, map, thresholds, layout and offline use passed');
}
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  for(const width of [320,390,768,1366])await check(browser,width);
  const p=await browser.newPage({offline:true});
  await p.goto(file('gain_view.html'));
  await p.click('#arrivalTab');
  await p.click('#historyTest summary');
  assert.match(await p.innerText('#borrowDiff'),/3 moves added.*2 cancelled/);
  await p.goto(file('summary/borrow.svg'));
  assert(await p.locator('svg').evaluate(svg=>[...svg.querySelectorAll('text')].every(el=>{
   const b=el.getBBox();return b.x>=0&&b.y>=0&&b.x+b.width<=940&&b.y+b.height<=460;
  })));
  console.log('Standalone page and accessible chart passed');
 }finally{await browser.close()}
})().catch(e=>{
 console.error(e.message.slice(0,180),e.stack.split('\n').filter(s=>s.includes('check_borrow.js:')));
 process.exitCode=1;
})
