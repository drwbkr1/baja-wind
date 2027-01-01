// Check the standalone and embedded three-hour comparison against the public tables.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const link=path=>pathToFileURL(resolve(__dirname,path)).href;
const file=link('../data/sites/index.html'),standalone=link('margin_view.html');
const page=readFileSync(resolve(__dirname,'../data/sites/index.html'),'utf8');
const received=Date.parse(JSON.parse(page.match(/(\{"sites":.*\});\r?\n/)[1]).forecast.fetched);
const values=JSON.parse(execFileSync('python',['-S','-c',
  'import json,margin_view as m;print(json.dumps(m.build()))'],{cwd:__dirname,encoding:'utf8'}));

async function check(browser,width){
  const touch=width<=390,errors=[];
  const p=await browser.newPage({offline:true,viewport:{width,height:width===320?640:848},hasTouch:touch});
  p.on('request',r=>{if(![file,standalone].includes(r.url()))errors.push('Unexpected request')});
  p.on('pageerror',e=>errors.push(e.message));
  p.setDefaultTimeout(7000);
  await p.addInitScript(t=>{Date.now=()=>t},received);
  await p.goto(file);
  const press=sel=>touch?p.tap(sel):p.click(sel);
  await p.selectOption('#home',await p.evaluate(()=>sites.find(Planner.eligible).id));
  await p.selectOption('#pickLength','5');
  for(const id of ['#tripButton','#savePlan','#closeTrip'])await press(id);
  await p.selectOption('#stay','camp');
  const state=()=>p.evaluate(()=>JSON.stringify([localStorage,home.id,$('tripStatus').textContent,
    $('geo').getAttribute('viewBox'),picks.map(s=>s.id),$('stay').value]));
  assert(await p.evaluate(()=>!!localStorage.getItem('baja.wind.plans.v1')));
  const before=await state();
  await press('#guide>summary');
  await press('#openResearch');
  assert.equal(await p.getAttribute('#marginFrame','srcdoc'),null);
  await press('#marginStudy');
  const f=p.frameLocator('#marginFrame');
  assert.equal(await p.getAttribute('#marginFrame','sandbox'),'allow-scripts');
  assert(await f.locator('body').evaluate(()=>{
    try{void parent.document;return false}catch{return true}
  }));
  assert.equal(await f.locator('#effect').innerText(),'2–3 fewer successful outings');
  assert(await f.locator('#effect').evaluate(el=>el.getBoundingClientRect().bottom<=innerHeight));
  assert(await p.locator('#researchDialog').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
  if(touch)await f.locator('input[value="12"]').tap();
  else{
    await f.locator('input[value="9"]').focus();
    await p.keyboard.press('ArrowRight');
  }
  assert.equal(await f.locator('#effect').innerText(),'2 more successful outings');
  await f.locator('#method').selectOption('last');
  assert.equal(await f.locator('#effect').innerText(),'5 more successful outings');
  await f.locator('#pattern > summary').click();
  assert.match(await f.locator('#pattern').innerText(),/In 7, another station/);
  await f.locator('#history>summary').click();
  assert.deepEqual(await f.locator('#errorList b').allTextContents(),['0.2682','0.4018','0.4108','0.1737']);
  if(touch)await f.locator('#clock').tap();
  else{
    await f.locator('#clock').focus();
    await p.keyboard.press('Space');
  }
  assert.deepEqual(await f.locator('#errorList b').allTextContents(),['0.2712','0.4529','0.1768']);
  assert.match(await f.locator('#scope').innerText(),/Ready by noon/);
  await f.locator('#sample').selectOption('2026-11-30');
  assert(!await f.locator('#pattern').isVisible());
  await f.locator('#period').selectOption('development');
  assert(!await f.locator('#history').isVisible());
  assert.equal(await f.locator('#sample').inputValue(),'all');
  await f.locator('#sample').selectOption('LA_PAZ');
  await f.locator('#period').selectOption('extension');
  await press('#stationStudy');
  await press('#marginStudy');
  assert.equal(await f.locator('#sample').inputValue(),'LA_PAZ');
  assert.match(await f.locator('#proximity').innerText(),/Todos Santos, 76.6 km/);
  assert(await f.locator('#clock').isChecked());
  const count=await f.locator('body').evaluate((_,values)=>{
    const by=id=>document.getElementById(id);
    const choose=(id,value)=>{
      const el=by(id);el.value=value;
      el.dispatchEvent(new Event('change',{bubbles:true}));
    };
    let n=0,transfers=0;
    for(const [key,groups] of Object.entries(values)){
      choose('period',key.replace(/\d/g,''));
      document.querySelector('input[value="'+key.replace(/\D/g,'')+'"]').click();
      if(by('sample').options.length!==Object.keys(groups).length)throw Error('Missing sample');
      for(const [sample,g] of Object.entries(groups)){
        choose('sample',sample);
        if(by('pattern').hidden===Boolean(g.events))throw Error('Wrong scope for pooled counts');
        const h=g.history;
        if(by('history').hidden!==key.startsWith('development')||by('history').hidden===!!h)
          throw Error('History outside evaluation dates');
        if(h){
          for(const match of [false,true]){
            if(by('clock').checked!==match)by('clock').click();
            const names=match?['region_clock','nearest_clock','local_clock']:['region','nearest','upwind','local'];
            const shown=[...by('errorList').querySelectorAll('b')].map(b=>b.innerText);
            if(shown.join()!==names.map(k=>h[k].toFixed(4)).join())throw Error('Wrong errors');
            const bars=[...by('errorList').querySelectorAll('span')].map(el=>parseFloat(el.style.width));
            if(bars.length!==names.length||bars.some((b,i)=>Math.abs(b-100*h[names[i]])>.0001))
              throw Error('Bad bar widths');
            const lo=match?h.clockLow:h.low,hi=match?h.clockHigh:h.high;
            if(!by('finding').innerText.startsWith(lo>0?'Pooling':hi<0?'The nearest':'Missing'))
              throw Error('Wrong comparison');
            if(!by('checked').innerText.includes((g.first.success+g.first.failure)+' of '+g.first.offers))
              throw Error('Wrong number resolved');
            if(!by('proximity').innerText.includes(h.near?h.km+' km':'76.6–231.8 km'))
              throw Error('Bad station distance');
            if(!by('scope').innerText.includes(key.endsWith('9')?'9 AM':'noon'))throw Error('Bad setup');
            const nodes=document.querySelectorAll('#history,.study,#errorList li');
            if([...nodes].some(x=>x.scrollWidth>x.clientWidth+1))throw Error('History overflow');
            transfers++;
          }
        }
        for(const method of ['widest','latest','last']){
          choose('method',method);
          const d=g[method];
          for(const [id,r] of [['early',g.first],['other',d]]){
            for(const [cls,name] of [['ok','success'],['fail','failure'],['gap','unknown']])
              if(by(id).querySelectorAll('.track .'+cls).length!==r[name])throw Error('Chart count');
            const nums=by(id).innerText.match(/\d+/g).map(Number);
            if(nums.join()!==[r.success,r.offers,r.success,r.failure,r.unknown].join())throw Error('Labels');
          }
          const headline=by('effect').innerText;
          if(d.low===0&&d.high===0){
            if(!headline.startsWith('Same'))throw Error('Expected no net change');
          }else{
            const range=headline.match(/\d+/g).map(Number);
            if(Math.max(...range)!==Math.max(Math.abs(d.low),Math.abs(d.high))||
               Math.min(...range)!==Math.min(Math.abs(d.low),Math.abs(d.high)))throw Error('Bad bounds');
            if((d.low<0)!==headline.includes('fewer')||(d.high>0)!==headline.includes('more'))
              throw Error('Wrong direction');
          }
          if(d.delayed){
            const totals=[d.delayed,d.offers,d.hours_later,d.helped,d.hurt,d.tie,d.unresolved];
            const show=by('delay').innerText+' '+by('shift').innerText;
            if(show.match(/\d+/g).join()!==totals.join())throw Error('Changed choices');
          }else if(by('shift').innerText)throw Error('Spurious changes');
          const nodes=document.querySelectorAll('html,main,.filters,select,.panel,.result,.track,.metrics');
          if([...nodes].some(x=>x.scrollWidth>x.clientWidth+1))throw Error('Horizontal overflow');
          n++;
        }
      }
    }
    return [n,transfers];
  },values);
  assert.deepEqual(count,[114,36]);
  await f.locator('#method').focus();
  await p.keyboard.press('Escape');
  await p.locator('#researchDialog').waitFor({state:'hidden'});
  assert.equal(await state(),before);
  await p.goto(standalone);
  assert.match(await p.innerText('#effect'),/2–3 fewer/);
  await p.click('#history>summary');
  assert.deepEqual(await p.locator('#errorList b').allTextContents(),['0.2351','0.2982','0.2719','0.2204']);
  await p.selectOption('#sample','LA_PAZ');
  assert.match(await p.innerText('#checked'),/Only 2 of 7/);
  await p.selectOption('#sample','PLAYASROSARITO');
  assert.match(await p.innerText('#finding'),/^The nearest/);
  assert.deepEqual(errors,[]);
  console.log(width,'114 outing and 36 station comparisons, counts, missing results, layout and isolation passed');
  await p.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
