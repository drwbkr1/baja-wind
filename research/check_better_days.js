// Isolated two-station trials. No live clock, private plans or saved decisions.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js');

function compare({sites,runs,tests}){
  const models=runs.map(({init,first,series})=>{
    const bySite={};
    for(const s of sites){
      const days=new Map(),g=series[s.id];
      for(let i=1;i<168;i++){
        const utc=Date.parse(init)+3600000*i;
        const stamp=W.local(utc,s.state);
        const iso=new Date(stamp.date+' 00:00 UTC').toISOString().slice(0,10);
        if(iso<first)continue;
        const h={...stamp,utc,speed:g.wind_speed_10m[i]/1.609344,gust:g.wind_gusts_10m[i]/1.609344};
        h.score=W.scoreHour(h);
        if(!days.has(iso))days.set(iso,[]);
        days.get(iso).push(h);
      }
      // Reserve index zero for the omitted date before the trip, on both issues.
      const calendar=[null];
      for(let j=0;j<5;j++){
        const key=new Date(Date.parse(first+'T00:00:00Z')+86400000*j).toISOString().slice(0,10);
        const hours=days.get(key);
        assert.equal(hours.length,24);
        const slots=hours.slice(9,17);
        const d={date:hours[0].date,hours,comfort:W.comfort(hours,false,W.defaults),
          mean:slots.reduce((n,h)=>n+h.speed,0)/8,peak:Math.max(...slots.map(h=>h.gust))};
        assert(W.complete(d));
        calendar.push(d);
      }
      bySite[s.id]={cell:s.id,days:calendar};
    }
    return {bySite,prefs:W.defaults};
  });
  return tests.map(({run,origin,target,days})=>{
    const pair=[origin,target].map(id=>sites.find(s=>s.id===id));
    const options={origin,days,radius:200};
    const model=models[run];
    const p=P.evaluate(pair,model,options);
    const b=p.alternatives[0];
    assert.equal(b.id,target);
    const balance=P.hourBalance(p,12);
    const gain=balance.low-balance.stay;
    const arrival={origin,destination:target,date:p.dates[0],hour:12};
    const full=P.evaluate(pair,model,{...options,arrival});
    const other=b.misses.filter(m=>m!=='consistency');
    return {run,origin,target,days,gain,wins:b.wins,mean:b.gain>=10,
      relaxed:!other.length&&gain>=days,planner:full.kind==='move'};
  });
}
if(process.argv.includes('--replay')){
  const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
  process.stdout.write(JSON.stringify(compare(input)));
}

// Offline smoke test against the published paired totals, in the actual atlas.
async function browserCheck(){
  const {resolve}=require('node:path'),{pathToFileURL}=require('node:url');
  const {readFileSync}=require('node:fs'),{chromium}=require('playwright-core');
  const url=name=>pathToFileURL(resolve(__dirname,name)).href;
  const reference=JSON.parse(require('node:child_process').execFileSync('python',['-S','-c',
    'import better_view,json;print(json.dumps(better_view.build()))'],{cwd:__dirname,encoding:'utf8'}));
  const atlas=url('../data/sites/index.html');
  const stamp=JSON.parse(readFileSync(new URL(atlas),'utf8').match(/(\{"sites":.*\});\r?\n/)[1]).forecast.fetched;
  const browser=await chromium.launch({headless:true});
  try{
    for(const width of [320,390,768,1366]){
      const p=await browser.newPage({offline:true,hasTouch:width<700,viewport:{width,height:820}});
      p.setDefaultTimeout(5000);
      const errors=[];
      p.on('pageerror',e=>errors.push(e.message));
      p.on('request',r=>{if(r.url()!==atlas)errors.push('Unexpected request')});
      await p.addInitScript(t=>{Date.now=()=>t},Date.parse(stamp));
      await p.goto(atlas);
      const press=async sel=>width<700?p.tap(sel):p.click(sel);
      await p.selectOption('#home',await p.evaluate(()=>sites.find(Planner.eligible).id));
      for(const id of ['#tripButton','#savePlan','#closeTrip'])await press(id);
      const state=()=>p.evaluate(()=>JSON.stringify([localStorage,home.id,$('tripStatus').textContent,
        $('geo').getAttribute('viewBox'),picks.map(s=>s.id)]));
      assert(await p.evaluate(()=>!!localStorage.getItem('baja.wind.plans.v1')));
      const before=await state();
      for(const id of ['#guide>summary','#openResearch','#gainStudy'])await press(id);
      const f=p.frameLocator('#gainFrame');
      await f.locator('#cut').selectOption('5');
      await f.locator('#betterTab').click();
      assert.equal(await f.locator('#gains').isVisible(),false);
      assert.match(await f.locator('#stopped').innerText(),/3 moves out of 6/);
      await f.locator('#sample').selectOption('pair2');
      assert.match(await f.locator('#changeHours').innerText(),/\+0.03 to \+0.12 h/);
      await f.locator('#issue').selectOption('tuesday');
      assert.equal(await f.locator('#sample').inputValue(),'all');
      assert.equal(await f.locator('#omissions').count(),0);
      const count=await f.locator('body').evaluate((body,data)=>{
        const el=id=>body.querySelector('#'+id);
        function expect(x,msg){if(!x)throw Error(msg)}
        function choose(id,v){
          if(typeof v==='boolean')el(id).checked=v;else el(id).value=v;
          el(id).dispatchEvent(new Event('change'));
        }
        function hours(a,b,n,charge){
          const fmt=x=>{
            const m=Math.abs((x-charge)/(6*n)).toFixed(2);
            return (Number(m)===0?'':x<charge?'−':'+')+m;
          };
          return fmt(a)+(fmt(a)===fmt(b)?'':' to '+fmt(b))+' h';
        }
        let checked=0;
        for(const [key,r] of Object.entries(data)){
          const [issue,days,group]=key.split('_');
          choose('issue',issue);choose('length',days);choose('sample',group);
          for(const test of ['planner','majority'])for(const cost of [true,false]){
            choose('base',test);choose('effort',cost);
            const v=r[test],moves=v.off.moves-v.on.moves,rate=cost?30:0;
            expect(el('changeHours').innerText.includes(hours(v.lo,v.hi,r.n,-rate*moves)),'Effect '+key);
            expect(el('span').hidden===(moves===0),'Empty state');
            if(moves){
              expect(el('stopped').innerText.includes(moves+' move'),'Block count');
              if(v.off.hit>v.on.hit)expect(el('consequence').innerText.includes((v.off.hit-v.on.hit)+' would have gained'),'Wins');
              if(v.off.loss>v.on.loss)expect(el('consequence').innerText.includes((v.off.loss-v.on.loss)+' would have lost'),'Losses');
            }
            for(const [i,a] of [v.on,v.off].entries()){
              const cells=el('responses').children[i].children;
              expect(+cells[1].innerText===a.moves&&+cells[2].innerText===a.hit,'Policy');
              expect(cells[3].innerText===hours(a.lo,a.hi,r.n,rate*a.moves),'Per-start hours');
            }
            expect(document.documentElement.scrollWidth<=body.clientWidth+1,'Horizontal scroll '+key);
            checked++;
          }
        }
        return checked;
      },reference);
      assert.equal(count,132);
      await f.locator('#gainTab').click();
      assert.equal(await f.locator('#cut').inputValue(),'5');
      await f.locator('#betterTab').click();
      assert.equal(await f.locator('#base').inputValue(),'majority');
      await f.locator('#base').focus();
      await p.keyboard.press('Escape');
      await p.locator('#researchDialog').waitFor({state:'hidden'});
      assert.equal(await state(),before);
      assert.deepEqual(errors,[]);
      await p.close();
      console.log(width,'132 settings agree, offline, map and saved plans unchanged');
    }
    const p=await browser.newPage({offline:true});
    await p.goto(url('gain_view.html'));
    await p.click('#betterTab');
    assert.match(await p.innerText('#consequence'),/2 would have gained at least 4 h/);
    await p.goto(url('summary/better_days.svg'));
    assert(await p.locator('svg').evaluate(svg=>[...svg.querySelectorAll('text')].every(el=>{
      const b=el.getBBox();return b.x>=0&&b.y>=0&&b.x+b.width<=920&&b.y+b.height<=454;
    })));
    console.log('Standalone explorer and accessible figure passed');
  }finally{await browser.close()}
}
if(require.main===module&&!process.argv.includes('--replay')){
  browserCheck().catch(e=>{
    console.error(e.message.slice(0,140),e.stack.split('\n').filter(s=>s.includes('check_better_days.js:')));
    process.exitCode=1;
  });
}
