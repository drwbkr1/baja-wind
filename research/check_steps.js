// Offline only. The saved issue supplies the real roster and clock.
'use strict';
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
const {chromium}=require('playwright-core');
const file=pathToFileURL(resolve(__dirname,'../data/sites/index.html')).href;

async function check(browser,width){
  const touch=width<700;
  const p=await browser.newPage({offline:true,hasTouch:touch,timezoneId:'Asia/Tokyo',
    viewport:{width,height:width===320?640:850}});
  p.setDefaultTimeout(4500);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Unexpected network request')});
  const tap=s=>touch?p.tap(s):p.click(s);
  await p.goto(file);
  const state=()=>p.evaluate(()=>JSON.stringify([zoom,cx,cy,visible.length,picks.map(s=>s.id),
    Places.starred(),localStorage.getItem('baja.wind.plans.v1')]));
  await p.evaluate(()=>{Date.now=()=>Date.parse(forecast.fetched);refreshScores()});
  await tap('#starsOnly');
  const before=await state();
  for(const region of ['BC','BCS']){
    await p.evaluate(region=>seeMore('wind',1,sites.find(s=>s.state===region&&Planner.eligible(s))),region);
    const n=await p.evaluate(()=>{
      const dates=outlook.bySite[detailSite.id].days;
      const init=Date.parse(forecast.init);
      let n=0;
      for(let i=1;i<=7;i++){
        document.querySelector('#wind [data-day="'+i+'"]').click();
        const box=$('wind'),hours=dates[i].hours;
        const leads=hours.map(h=>(h.utc-init)/3600000);
        const estimate=leads.map(t=>t>144?t%6!==0:t>90&&t%3!==0);
        const coarse=leads.some(t=>t>90);
        const count=box.querySelectorAll('.step-dot').length;
        if(count!==(coarse?2*estimate.filter(x=>!x).length:0))throw Error('Model markers');
        if(!!box.querySelector('.step-key')!==coarse)throw Error('Key');
        const buttons=[...box.querySelectorAll('button[data-hour]')];
        if(buttons.length!==hours.length)throw Error('Missing hour');
        buttons.forEach((button,j)=>{
          const t=leads[j];
          const text=t<=90?'Hourly model step':(estimate[j]?'Interpolated between ':'')+
            (t<=144?'3':'6')+'-hour model step'+(estimate[j]?'s':'');
          button.click();
          const note=box.querySelector('.step-note');
          const aria=box.querySelector('.scrub').getAttribute('aria-valuetext');
          if(inspectedHour().utc!==hours[j].utc||button.textContent.includes('≈')!==estimate[j]||
             (note?.textContent||'')!==(coarse?text:'')||aria.includes(text)!==coarse||
             box.scrollWidth>box.clientWidth+1)throw Error('Selected hour '+t);
          n++;
        });
      }
      return n;
    });
    assert.ok(n>=167&&n<=169);
    await tap('#wind [data-view=wind]');
    await tap('#wind [data-hour="12"]');
    const lead=await p.evaluate(()=>inspectedHour().lead);
    await p.locator('#wind .scrub').press('ArrowRight');
    assert.equal(await p.evaluate(()=>inspectedHour().lead),lead+1);
    await tap('#wind [data-view=comfort]');
    assert.equal(await p.evaluate(()=>inspectedHour().lead),lead+1);
    await tap('#wind [data-day="1"]');
    assert.equal(await p.locator('#wind .step-dot,#wind .step-note,#wind .step-key').count(),0);
    await p.keyboard.press('Escape');
    assert.equal(await state(),before);
  }
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'both clocks, seven dates, table, slider, views and map state passed');
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{for(const width of [320,390,768,1366])await check(browser,width)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
