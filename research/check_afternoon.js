// Check the shipped controls offline against the standard-library summary reader.
'use strict';
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const {readFileSync}=require('node:fs');
const {execFileSync}=require('node:child_process');
const {chromium}=require('playwright-core');
const file=name=>pathToFileURL(resolve(__dirname,name)).href;
const url=file('../data/sites/index.html');
const stamp=JSON.parse(readFileSync(new URL(url),'utf8').match(/(\{"sites":.*\});\r?\n/)[1]).forecast.fetched;
const data=JSON.parse(execFileSync('python',['-S','-c',
  'import afternoon_view,json; print(json.dumps(afternoon_view.build()))'],{cwd:__dirname,encoding:'utf8'}));

async function check(browser,width){
 const p=await browser.newPage({offline:true,hasTouch:width<700,viewport:{width,height:820}});
 const errors=[];
 p.setDefaultTimeout(6500);
 p.on('pageerror',e=>errors.push(e.message));
 p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
 await p.addInitScript(t=>{Date.now=()=>t},Date.parse(stamp));
 await p.goto(url);
 const press=sel=>width<700?p.tap(sel):p.click(sel);
 await p.selectOption('#home',await p.evaluate(()=>sites.find(Planner.eligible).id));
 for(const id of ['#tripButton','#savePlan','#closeTrip','#starsOnly'])await press(id);
 assert(await p.evaluate(()=>!!localStorage.getItem('baja.wind.plans.v1')));
 const state=()=>p.evaluate(()=>JSON.stringify([localStorage,home.id,$('tripStatus').textContent,
   $('geo').getAttribute('viewBox'),picks.map(s=>s.id),$('stay').value,Places.starred()]));
 const before=await state();
 for(const id of ['#guide>summary','#openResearch','#gainStudy'])await press(id);
 assert.equal(await p.getAttribute('#gainFrame','sandbox'),'allow-scripts');
 const f=p.frameLocator('#gainFrame');
 await f.locator('#method').selectOption('clock');
 await f.locator('#betterTab').click();
 await f.locator('#sample').selectOption('pair2');
 if(width<700)await f.locator('#arrivalTab').tap();
 else{await f.locator('#arrivalTab').focus();await p.keyboard.press('Enter')}
 assert.equal(await f.locator('#arrivalSummary').innerText(),'14 moves from 40 starts');
 assert.match(await f.locator('#arrivalOutcome').innerText(),/6 gained.*6 lost.*2 tied/);
 for(const s of ['#arrivalTest','#revision'])await f.locator(s+' > summary').click();
 await f.locator('#extraHour').check();
 assert.match(await f.locator('#arrivalChange').innerText(),/4 moves.*2 lost.*1 clearly gained.*reversed/);
 const count=await f.locator('body').evaluate((body,reference)=>{
   const el=id=>body.querySelector('#'+id);
   function expect(v,msg){if(!v)throw Error(msg)}
   function set(id,v){
    if(typeof v==='boolean')el(id).checked=v;else el(id).value=v;
    el(id).dispatchEvent(new Event('change'));
   }
   const signed=x=>(Number(Math.abs(x).toFixed(2))===0?'':x<0?'−':'+')+Math.abs(x).toFixed(2);
   function expected(a,b,n){
     const low=signed(a/(6*n)),high=signed(b/(6*n));
     return low+(low===high?'':' to '+high)+' h';
   }
   let checks=0;
   for(const [key,entry] of Object.entries(reference)){
    const [sector,issue,...rest]=key.split('_'),method=rest.join('_');
    set('arrivalRegion',sector);set('arrivalRun',issue);set('arrivalMethod',method);
    for(const extra of [false,true]){
      set('extraHour',extra);
      const r=extra?entry.plus_one:entry.original;
      expect(el('arrivalSummary').innerText.startsWith(r.moves+' move'),'Wrong count');
      expect(el('arrivalTable').hidden===!r.moves&&el('arrivalTest').hidden===!r.moves,'Empty group');
      expect(el('arrivalChange').hidden===!extra,'Screen state');
      expect(el('arrivalRows').children.length===(r.moves?5:0),'Unexpected rows');
      if(r.moves){
        for(const name of ['morning','afternoon','first','later','trip']){
          const [forecast,a,b]=r.views[name];
          const row=body.querySelector('#arrivalRows tr[data-part="'+name+'"]');
          expect(row.children[1].innerText===signed(forecast)+' h','Wrong prediction '+key);
          expect(row.children[2].innerText===expected(a,b,r.moves),'Wrong report bounds '+key);
        }
        expect(el('noDrive').innerText.includes(expected(r.views.full[1],r.views.full[2],r.moves)),'No travel estimate');
      }
      if(extra&&r.moves<entry.original.moves){
        const [lo,hi]=entry.changes.trip;
        expect(el('arrivalChange').innerText.includes(expected(lo,hi,entry.starts)),'Paired gain');
      }
      expect(el('revision').hidden===(method==='planner'),'Mixed scores');
      if(method!=='planner'){
        const [a,b]=entry.revision,revision=el('revisionAnswer').innerText;
        if(a>0||b<0)expect(revision.includes(b<0?'lower':'higher'),'Error ranking');
        if(method==='geography')expect(el('terrainAnswer').innerText.includes(entry.terrain[1]<0?'reduced':'increased'),'Terrain contrast');
        expect(el('terrainAnswer').hidden===(method!=='geography'),'Invalid comparison');
      }
      expect(document.documentElement.scrollWidth<=body.clientWidth+1,'Horizontal overflow '+key);
      expect([...el('arrivalRows').querySelectorAll('th,td')].every(cell=>cell.scrollWidth<=cell.clientWidth+1),'Clipped hours');
      checks++;
    }
   }
   return checks;
 },data);
 assert.equal(count,120);
 await f.locator('#gainTab').click();
 assert.equal(await f.locator('#method').inputValue(),'clock');
 await f.locator('#betterTab').click();
 assert.equal(await f.locator('#sample').inputValue(),'pair2');
 await f.locator('#arrivalTab').click();
 assert(await f.locator('#extraHour').isChecked());
 await f.locator('#arrivalMethod').focus();
 await p.keyboard.press('Escape');
 await p.locator('#researchDialog').waitFor({state:'hidden'});
 assert.equal(await state(),before);
 assert.deepEqual(errors,[]);
 await p.close();
 console.log(width,'120 arrival comparisons, report signs, skill, empty results, layout and saved state passed');
}

(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  for(const width of [320,390,768,1366])await check(browser,width);
  const p=await browser.newPage({offline:true});
  await p.goto(file('gain_view.html'));
  await p.click('#arrivalTab');
  assert.match(await p.innerText('#arrivalRows'),/−0.20 to −0.04 h/);
  await p.goto(file('summary/afternoon.svg'));
  assert(await p.locator('svg').evaluate(svg=>[...svg.querySelectorAll('text')].every(el=>{
   const b=el.getBBox();return b.x>=0&&b.y>=0&&b.x+b.width<=920&&b.y+b.height<=514;
  })));
  console.log('Standalone page and figure passed');
 }finally{await browser.close()}
})().catch(e=>{
 console.error(e.message.slice(0,180),e.stack.split('\n').filter(s=>s.includes('check_afternoon.js:')));
 process.exitCode=1;
});
