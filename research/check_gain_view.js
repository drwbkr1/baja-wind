// Exercise the shipped comparison offline and verify results against public summaries.
'use strict';
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const {readFileSync}=require('node:fs');
const {execFileSync}=require('node:child_process');
const {chromium}=require('playwright-core');
const file=resolve(__dirname,'../data/sites/index.html');
const url=pathToFileURL(file).href;
const local=name=>pathToFileURL(resolve(__dirname,name)).href;
const catalog=readFileSync(file,'utf8');
const stamp=JSON.parse(catalog.match(/(\{"sites":.*\});\r?\n/)[1]).forecast.fetched;
const data=JSON.parse(execFileSync('python',['-S','-c',
  'import gain_size_view as v,json; print(json.dumps(v.build()))'],{cwd:__dirname,encoding:'utf8'}));

async function check(browser,width){
 const p=await browser.newPage({offline:true,hasTouch:width<700,viewport:{width,height:820}});
 p.setDefaultTimeout(7000);
 const errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
 await p.addInitScript(t=>{Date.now=()=>t},Date.parse(stamp));
 await p.goto(url);
 const press=async sel=>width<700?p.tap(sel):p.click(sel);
 await p.selectOption('#home',await p.evaluate(()=>sites.find(Planner.eligible).id));
 for(const id of ['#tripButton','#savePlan','#closeTrip'])await press(id);
 await p.selectOption('#stay','camp');
 const state=()=>p.evaluate(()=>JSON.stringify([localStorage,home.id,$('tripStatus').textContent,
   $('geo').getAttribute('viewBox'),picks.map(s=>s.id),$('stay').value]));
 assert(await p.evaluate(()=>!!localStorage.getItem('baja.wind.plans.v1')));
 const before=await state();
 await press('#guide>summary');
 await press('#openResearch');
 assert.equal(await p.getAttribute('#gainFrame','srcdoc'),null);
 await press('#gainStudy');
 assert.equal(await p.getAttribute('#gainFrame','sandbox'),'allow-scripts');
 const f=p.frameLocator('#gainFrame');
 assert.equal(await f.locator('#cut').inputValue(),'12');
 assert.match(await f.locator('#finding').innerText(),/3 of 7 drives/);
 await f.locator('#method').selectOption('local_offset');
 await f.locator('#day').selectOption('tuesday');
 await f.locator('#cut').selectOption('8');
 for(const summary of await f.locator('#gains details > summary').all())await summary.click();
 await f.locator('#cost').check();
 assert(await p.locator('#researchDialog').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
 const count=await f.locator('body').evaluate((body,reference)=>{
  const q=s=>body.querySelector(s);
  function expect(x,msg){if(!x)throw Error(msg)}
  const set=(id,v)=>{
   const el=q(id);
   if(typeof v==='boolean')el.checked=v;else el.value=v;
   el.dispatchEvent(new Event('change'));
  };
  function hrs(a,b,n,d){
   const unit=x=>(Math.abs(x/n).toFixed(d)*1===0?'':x<0?'−':'+')+Math.abs(x/n).toFixed(d);
   return unit(a)+(unit(a)===unit(b)?'':' to '+unit(b))+' h';
  }
  let n=0;
  for(const method of q('#method').options)for(const day of ['monday','tuesday']){
   set('#method',method.value);set('#day',day);
   const rows=reference[day+'_'+method.value];
   for(const cut of [5,8,12]){
    set('#cut',cut);
    for(const [i,key] of ['north','south','all'].entries()){
     const row=q('[data-region="'+key+'"]'),v=rows[key].choices[cut];
     expect(row.querySelector('.head span').innerText.includes('· '+v.moves+' drive'),'move count');
     const numbers=row.querySelector('.numbers');
     if(v.moves){
      expect(numbers.querySelector('strong').innerText==='Reports '+hrs(v.lo,v.hi,6*v.moves,1),'observed hours');
      expect(numbers.querySelector('span').innerText==='Forecast '+hrs(v.forecast,v.forecast,1,1),'forecast hours');
      const track=row.querySelector('.line').getBoundingClientRect();
      for(const [sel,center] of [['.estimate',v.forecast],['.actual',(v.lo+v.hi)/(12*v.moves)]]){
       const mark=row.querySelector(sel).getBoundingClientRect();
       expect(Math.abs((mark.left+mark.right)/2-(track.left+track.width*(.5+center/50)))<1,'chart position');
      }
     }else expect(!numbers&&!row.querySelector('.line'),'empty group');
     const ranks=q('#ranks').children[i].textContent.match(/\d+/g).map(Number);
     expect(String(ranks)===String(rows[key].all),'within-route orders');
    }
    for(const cost of [false,true]){
     set('#cost',cost);
     expect(q('#policy tr.chosen th').innerText===cut+' h','active minimum');
     for(const tr of q('#policy').children){
      const a=rows.all.choices[parseInt(tr.children[0].innerText,10)],charge=cost?a.moves*30:0;
      expect(+tr.children[1].innerText===a.moves&&+tr.children[2].innerText===a.missed,'policy totals');
      expect(tr.children[3].innerText===hrs(a.lo-charge,a.hi-charge,6*rows.all.n,2),'policy bounds');
     }
     if(cut!==5){
      const v=rows.all.choices[cut],credit=cost?30*(rows.all.choices[5].moves-v.moves):0;
      expect(q('#change').innerText.includes(hrs(v.delta[0]+credit,v.delta[1]+credit,6*rows.all.n,2)),'paired change');
     }
     expect(document.documentElement.scrollWidth<=body.clientWidth+1,'horizontal overflow');
     n++;
    }
   }
  }
  return n;
 },data);
 assert.equal(count,108);
 await press('#moveStudy');
 assert.equal(await p.isVisible('#gainFrame'),false);
 await press('#gainStudy');
 assert.equal(await f.locator('#method').inputValue(),'local_offset');
 assert(await f.locator('#cost').isChecked());
 await f.locator('#cut').focus();
 await p.keyboard.press('Escape');
 await p.locator('#researchDialog').waitFor({state:'hidden'});
 assert.equal(await state(),before);
 assert.deepEqual(errors,[]);
 await p.close();
 console.log(width,'108 station comparisons, signs, counts, layout, saved decision and isolation passed');
}

async function fallback(browser){
 const p=await browser.newPage({offline:true,hasTouch:true,viewport:{width:320,height:720}});
 const paths=['researchFrame','retentionFrame','gainFrame','marginFrame'];
 const errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 const mock='https://atlas.invalid/index.html';
 let html;
 await p.route(mock,r=>r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:html}));
 for(let mask=1;mask<(1<<paths.length);mask++){
  html=catalog;
  for(const [i,id] of paths.entries())if(mask&(1<<i)){
   html=html.replace(new RegExp('(<iframe id="'+id+'"[^>]*?data-page=")[^"]*"'),'$1"');
  }
  await p.goto(mock);
  const available=paths.filter((_,i)=>!(mask&(1<<i)));
  await p.tap('#guide>summary');
  assert.equal(await p.isVisible('#openResearch'),available.length>0);
  if(available.length){
   await p.tap('#openResearch');
   assert.equal(await p.isVisible('#researchChoices'),available.length>1);
   assert(await p.isVisible('#'+available[0]));
   if(available.length>1)assert.deepEqual(await p.locator('#researchChoices button:visible')
     .evaluateAll(nodes=>nodes.map(n=>n.getAttribute('aria-controls'))),available);
  }
  assert.equal(await p.locator('.pick-card').count(),3);
 }
 await p.goto(local('gain_view.html'));
 assert.match(await p.locator('#finding').innerText(),/3 of 7 drives/);
 await p.goto(local('summary/gain_size.svg'));
 assert(await p.locator('svg').evaluate(svg=>[...svg.querySelectorAll('text')].every(el=>{
  const b=el.getBBox();return b.x>=0&&b.y>=0&&b.x+b.width<=920&&b.y+b.height<=464;
 })));
 assert.deepEqual(errors,[]);
 console.log('Standalone page, chart and all fifteen missing page combinations passed');
}
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  for(const width of [320,390,768,1366])await check(browser,width);
  await fallback(browser);
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,140),e.stack.split('\n').filter(s=>s.includes('check_gain_view.js:')));process.exitCode=1});
