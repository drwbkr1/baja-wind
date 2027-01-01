// Fixed December forecast receipts only. Match slots even if the next run arrived after midnight.
'use strict';
const assert=require('node:assert/strict');
const W=require('./wind.js'),P=require('./planner.js');

function replay({sites,runs,cases}){
  const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));
  const pool=new Map(sites.map(s=>[s.id,s]));
  return cases.map(({index,origin,target,dates})=>{
    const model=models[index],next=models[index+1],pair=[origin,target];
    const decision=m=>{
      const plan=P.evaluate(sites,m,{origin,days:5});
      assert.deepEqual(plan.dates,dates);
      const a=plan.alternatives.find(s=>s.id===target);
      assert(a);
      if(a.misses.length)return false;
      const drive={origin,destination:target,date:dates[0]};
      const trial=P.evaluate(sites,m,{...plan.options,drive,arrival:{...drive,hour:12}});
      assert.equal(trial.alternatives[0].id,target);
      return trial.kind==='move';
    };
    const original=pair.map(id=>dates.map(date=>model.bySite[id].days.find(d=>d.date===date)));
    assert(original.flat().every(W.complete));
    const slots=m=>pair.map((id,j)=>dates.map((date,i)=>{
      const day=m.bySite[id].days.find(d=>d.date===date);
      const hours=day.hours.filter(h=>h.hour>=9&&h.hour<17);
      assert.equal(hours.length,8);
      return hours.map((h,k)=>{
        assert.equal(h.hour,9+k);
        assert.equal(h.utc,original[j][i].hours.find(x=>x.hour===h.hour).utc);
        assert(h.utc>=m.fetched);
        assert.equal(W.local(h.utc,pool.get(id).state).date,date);
        const score=W.scoreHour(h,m.prefs);
        assert(Number.isFinite(score));
        return Number(score>=W.comfortCutoff);
      }).join('');
    }));
    const r={index,origin,target,pass:decision(model),before:slots(model)};
    if(next===undefined)return {...r,state:'end'};
    if(!next)return {...r,state:'missing'};
    assert(next.init-model.init===43200000&&next.fetched>model.fetched&&!next.warning);
    if(pair.some(id=>model.bySite[id].cell!==next.bySite[id]?.cell))return {...r,state:'grid'};
    const midnight=Math.min(...original.map(d=>d[0].hours[0].utc));
    if(next.fetched>midnight+9*3600000)return {...r,state:'late'};
    const full=next.fetched<midnight;
    return {...r,state:full?'full':'morning',after:slots(next),again:full?decision(next):null};
  });
}

if(process.argv.includes('--replay')){
  const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
  process.stdout.write(JSON.stringify(replay(input)));
}else{
  browserChecks().catch(e=>{console.error(e);process.exitCode=1});
}

async function browserChecks(){
  const {resolve}=require('node:path'),{pathToFileURL}=require('node:url');
  const {readFileSync}=require('node:fs'),{execFileSync}=require('node:child_process');
  const file=resolve(__dirname,'../data/sites/index.html'),url=pathToFileURL(file).href;
  const stamp=JSON.parse(readFileSync(file,'utf8').match(/(\{"sites":.*\});\r?\n/)[1]).forecast.fetched;
  const data=JSON.parse(execFileSync('python',['-S','-c',
    'import retention_view as v,json; print(json.dumps(v.build()))'],{cwd:__dirname,encoding:'utf8'}));
  const pairs={largest:['passed_all','largest_all'],unique:['passed_only_all','largest_only_all']};
  for(const view of ['all','first','5-7','8-11','12-40'])pairs[view]=['passed_'+view,'other_'+view];
  const browser=await require('playwright-core').chromium.launch({headless:true});
  try{
    for(const width of [320,390,768,1366]){
      const p=await browser.newPage({offline:true,hasTouch:width<700,viewport:{width,height:800}});
      const errors=[];
      p.on('pageerror',e=>errors.push(e.message));
      p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
      p.setDefaultTimeout(6000);
      await p.addInitScript(t=>{Date.now=()=>t},Date.parse(stamp));
      await p.goto(url);
      const click=el=>width<700?el.tap():el.click();
      const press=id=>click(p.locator(id));
      const state=()=>p.evaluate(()=>JSON.stringify([localStorage,home.id,$('tripStatus').textContent,
        $('geo').getAttribute('viewBox'),picks.map(s=>s.id),$('stay').value]));
      await p.selectOption('#home',await p.evaluate(()=>sites.find(Planner.eligible).id));
      await press('#tripButton');
      await press('#savePlan');
      await press('#closeTrip');
      await p.selectOption('#stay','camp');
      assert(await p.evaluate(()=>!!localStorage.getItem('baja.wind.plans.v1')));
      const before=await state();
      const open=async()=>{await press('#guide>summary');await press('#openResearch')};
      assert.equal(await p.getAttribute('#retentionFrame','sandbox'),'allow-scripts');
      await open();
      assert.equal(await p.getAttribute('#retentionFrame','srcdoc'),null);
      const wind=p.frameLocator('#researchFrame');
      await wind.locator('#run').selectOption('monday');
      await press('#moveStudy');
      const f=p.frameLocator('#retentionFrame');
      assert.equal(await f.locator('#compare').inputValue(),'largest');
      assert.equal(await p.getAttribute('#moveStudy','aria-pressed'),'true');
      assert.equal(await p.isVisible('#researchFrame'),false);
      assert(await f.locator('body').evaluate(()=>{
        try{void parent.document;return false}catch{}
        try{void localStorage;return false}catch{}
        return true;
      }));
      for(const el of await f.locator('details > summary').all())await click(el);
      for(const [value,keys] of Object.entries(pairs)){
        await f.locator('#compare').selectOption(value);
        const view=await f.locator('body').evaluate(el=>{
          const pick=s=>[...el.querySelectorAll(s)].map(e=>e.textContent);
          return {labels:pick('.series strong'),totals:pick('.totals span'),full:pick('#full p'),missing:pick('#missing p'),
            keys:[...el.querySelectorAll('.series')].map(row=>row.dataset.key),
            widths:[...el.querySelectorAll('.track span')].map(s=>parseFloat(s.style.width)),
            fit:document.documentElement.scrollWidth<=el.clientWidth+1};
        });
        assert.deepEqual(view.keys,keys);
        for(const [i,key] of keys.entries()){
          const r=data[key],n=[r.retained,r.measured-r.retained,r.n-r.measured];
          assert(view.labels[i].startsWith(r.retained+' of '+r.measured+' update'));
          assert.deepEqual(view.totals.slice(i*3,i*3+3).map(t=>parseInt(t,10)),n);
          assert(n.every((v,j)=>Math.abs(view.widths[i*3+j]-100*v/r.n)<.001));
          assert(view.missing[i].includes(r.lower+' to '+r.upper+' out of '+r.n));
          assert(view.full[i].includes(r.full?r.full_pass+' of '+r.full+' passed every wind test':'No updates before midnight'));
        }
        assert(view.fit);
        assert(await p.locator('#researchDialog').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      }
      await press('#stationStudy');
      assert.equal(await wind.locator('#run').inputValue(),'monday');
      await press('#moveStudy');
      assert.equal(await f.locator('#compare').inputValue(),'12-40');
      await f.locator('#compare').focus();
      await p.keyboard.press('Escape');
      await p.locator('#guide>summary:focus').waitFor();
      await open();
      assert.equal(await f.locator('#compare').inputValue(),'12-40');
      await press('#closeResearch');
      assert.equal(await state(),before);
      assert.deepEqual(errors,[]);
      await p.close();
      console.log(width,'seven retention comparisons, denominators, layout, isolation and saved decision passed');
    }
    const page=await browser.newPage({offline:true});
    await page.goto(pathToFileURL(resolve(__dirname,'retention_view.html')).href);
    assert.match(await page.innerText('#rows'),/24 of 25 updates/);
    await page.selectOption('#compare','unique');
    assert.match(await page.innerText('#rows'),/7 of 8 updates/);
    await page.goto(pathToFileURL(resolve(__dirname,'summary/drive_retention.svg')).href);
    assert(await page.locator('svg').evaluate(svg=>[...svg.querySelectorAll('text')].every(el=>{
      const b=el.getBBox();return b.x>=0&&b.y>=0&&b.x+b.width<=940&&b.y+b.height<=452;
    })));
    console.log('Standalone comparison and figure passed');
  }finally{await browser.close()}
}
