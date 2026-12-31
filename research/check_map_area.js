// Run offline in a disposable browser. The study reads the actual rendered pins.
'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url');
const digest=data=>require('node:crypto').createHash('sha256').update(data).digest('hex');
const folder=path.resolve(__dirname,'../data/experiments/map-area-v1');
const saved=process.argv.find(x=>x.startsWith('--page='))?.slice(7);
if(saved)assert.match(saved,/^[a-f0-9]{64}$/);
const file=saved?path.join(folder,saved+'.html'):path.resolve(__dirname,'../data/sites/index.html');
const source=fs.readFileSync(file);
if(saved)assert.equal(digest(source),saved);

async function offline(browser,width,check){
  const errors=[];
  const page=await browser.newPage({offline:true,hasTouch:width<741,viewport:{width,height:width===320?640:850}});
  page.setDefaultTimeout(4500);
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('Unexpected network request')});
  try{
    await page.goto(pathToFileURL(file).href);
    await page.evaluate(()=>{
      const now=Date.parse(forecast.fetched);
      Date.now=()=>now;
      refreshScores();
      if(outlook.warning||!Number.isFinite(now))throw Error('Requires a complete recently received issue');
    });
    const result=await check(page,width);
    assert.deepEqual(errors,[]);
    return result;
  }finally{await page.close()}
}

async function interact(p,width){
  const tap=q=>width<741?p.tap(q):p.click(q);
  const view=()=>p.evaluate(()=>{
    const b=svg.getBoundingClientRect(),m=$('surface').getScreenCTM();
    const middle=new DOMPoint(b.x+b.width/2,b.y+b.height/2).matrixTransform(m.inverse());
    return [middle.x,middle.y,m.a];
  });
  const stay=async before=>{
    const after=await view();
    assert.ok(before.every((n,i)=>Math.abs(n-after[i])<.0001),'Search moved the map');
  };
  const rows=()=>p.evaluate(()=>[...document.querySelectorAll('.stop')].map(n=>n.dataset.id).sort());
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const layout=()=>p.evaluate(()=>{
    const b=svg.getBoundingClientRect(),t=$('areaTools').getBoundingClientRect();
    return document.documentElement.scrollWidth<=innerWidth&&t.left>=b.left&&t.right<=b.right&&
      t.top>=b.top&&t.bottom<=b.bottom&&$('areaTools').scrollWidth<=$('areaTools').clientWidth+1;
  });
  assert.ok(await p.isHidden('#areaSearch'));
  const all=await rows();
  const homeId=await p.evaluate(()=>sites.filter(Planner.eligible).sort((a,b)=>a.lat-b.lat)[0].id);
  await p.selectOption('#home',homeId);
  await tap('#tripButton');await tap('#savePlan');
  await p.waitForFunction(()=>!!localStorage.getItem('baja.wind.plans.v1'));
  if(await p.isVisible('#tripDialog'))await p.keyboard.press('Escape');
  const plan=await saved();
  for(let i=0;i<3;i++)await tap('#plus');
  assert.ok(await layout());
  const initial=await view();
  await tap('#areaSearch');
  await stay(initial);
  const original=await rows();
  assert.ok(original.length<all.length);
  assert.ok(await p.isHidden('#areaSearch')&&await p.isVisible('#areaClear'));
  assert.ok(await layout());
  assert.match(await p.innerText('#pickRadius'),/Map area/);
  // A real pan restores the search action, without ranking a different group mid-drag.
  await p.locator('#geo').scrollIntoViewIfNeeded();
  const b=await p.locator('#geo').boundingBox();
  await p.mouse.move(b.x+b.width/2,b.y+b.height/2);
  await p.mouse.down();
  await p.mouse.move(b.x+b.width*.8,b.y+b.height*.6,{steps:4});
  await p.mouse.up();
  await p.waitForSelector('#areaSearch',{state:'visible'});
  assert.ok(await layout());
  assert.deepEqual(await rows(),original);
  await tap('#fit');await stay(initial);
  await p.setViewportSize({width:width<741?1366:390,height:750});
  assert.deepEqual(await rows(),original);
  await p.setViewportSize({width,height:width===320?640:850});
  await tap('#fit');await stay(initial);
  await p.selectOption('#price','beach');
  await p.selectOption('#pickLength','date2-3');
  await tap('#more');await tap('[data-rank=general]');
  await stay(initial);
  assert.ok(await p.evaluate(()=>visible.every(s=>Wind.freeBeach(s)&&inArea(s,mapArea))&&
    day===2&&pickLength===3&&metric==='general'));
  await p.selectOption('#price','');
  assert.deepEqual(await rows(),original);
  await tap('#starsOnly');
  assert.ok(await p.isHidden('#areaSearch'));
  assert.deepEqual(await rows(),original);
  await tap('#starsOnly');
  // A search without results must still be reversible and must not replace the trip.
  await p.evaluate(()=>{cx=-100;cy=-100;draw()});
  await tap('#areaSearch');
  assert.equal((await rows()).length,0);
  assert.match(await p.innerText('#list'),/No locations match this area/);
  const empty=await view();
  await tap('#areaClear');await stay(empty);
  assert.deepEqual(await rows(),all);
  assert.equal(await p.inputValue('#home'),homeId);
  assert.equal(await p.inputValue('#pickLength'),'date2-3');
  await tap('#areaSearch');
  await tap('#nearby');
  assert.ok(await p.evaluate(()=>mapArea===null&&center===home&&$('areaTools').hidden));
  await tap('#clearNear');
  await tap('#areaSearch');
  await p.focus('#pickRadius');await p.keyboard.press('Enter');
  assert.deepEqual(await rows(),all);
  await tap('#areaSearch');await tap('#reset');
  assert.ok(await p.evaluate(()=>!mapArea&&!center&&zoom===1&&$('areaTools').hidden));
  assert.equal(await saved(),plan);
  await p.selectOption('#home','');
  await p.evaluate(()=>{
    const t=Date.parse(forecast.fetched);
    Date.now=()=>t+48*3600000;
    refreshScores();
    [cx,cy]=xy(sites.find(Planner.eligible));zoom=8;draw();
  });
  await tap('#areaSearch');
  assert.ok(await p.evaluate(()=>outlook.warning&&visible.length>0&&!picks.length&&mapArea));
  await tap('#pickRadius');
  assert.ok(await p.evaluate(()=>document.activeElement===$('pickLength')));
  for(const status of ['missing','failed','conflict','partial']){
    await p.evaluate(status=>{
      const t=Date.parse(fileForecast.fetched);
      Date.now=()=>t;
      forecast=status==='missing'?null:{...fileForecast,[status]:true};
      if(status==='partial'){
        // Simulate a grid absent from the scoring model. Never persist the fixture.
        const s=sites.find(Planner.eligible);
        forecast.data={...fileForecast.data,[s.id]:undefined};
        [cx,cy]=xy(s);zoom=480;
      }
      refreshScores();
      draw();
    },status);
    await tap('#areaSearch');
    assert.ok(await p.evaluate(status=>{
      if(!mapArea||!visible.length)return false;
      if(status==='partial'){
        const absent=sites.find(Planner.eligible);
        return visible.includes(absent)&&!picks.includes(absent)&&!outlook.bySite[absent.id]&&
          rowFor(absent).querySelector('.grade').textContent==='—';
      }
      return outlook.status===status&&outlook.warning&&!picks.length;
    },status),'Unexpected '+status+' result');
    await tap('#areaClear');
  }
  assert.equal(await saved(),plan);
  console.log(width,'search, pan, resize, filters, stars, empty area, nearby, saved decision and degraded forecasts passed');
}

async function sample(page,width){
  return page.evaluate(width=>{
    const require=(ok,msg)=>{if(!ok)throw Error(msg)};
    require(forecast.init==='2026-12-31T00:00:00Z'&&pickLength===5&&day===1&&metric==='daytime','Wrong study issue or dates');
    const records=[];
    const centers=sites.filter(Planner.eligible);
    const nodes=selector=>[...document.querySelectorAll(selector)];
    const ids=selector=>nodes(selector).map(el=>el.dataset.id);
    const same=(a,b)=>a.length===b.length&&a.every((id,i)=>b[i]===id);
    for(const fee of ['all','beach']){
      $('price').value=fee==='all'?'':fee;
      $('price').dispatchEvent(new Event('input'));
      const broad=ids('#winners button');
      require(broad.length===3,'Expected three broad cards');
      for(const factor of [4,8])for(const camp of centers){
        [cx,cy]=xy(camp);zoom=factor;draw();
        const b=svg.getBoundingClientRect();
        // Use each drawn pin's own transform, independent of the area filter.
        const inView=nodes('#marker [data-id]').filter(pin=>{
          const p=pin.getScreenCTM();
          return p.e>=b.left&&p.e<=b.right&&p.f>=b.top&&p.f<=b.bottom;
        }).map(el=>el.dataset.id).sort();
        const rows=sites.filter(s=>inView.includes(s.id));
        const expected=Wind.shortlist(rows,outlook,1,'daytime',5).picks.map(s=>s.id);
        const points=new Set(rows.filter(Planner.eligible).map(s=>outlook.bySite[s.id].cell)).size;
        require(expected.length===Math.min(3,points),'Wrong point count');
        const searching=!$('areaSearch').hidden;
        if(searching)$('areaSearch').click();
        else require(inView.length===visible.length,'Search unavailable with hidden matches');
        const cards=ids('#winners button');
        require(same(ids('#marker [data-id]').sort(),inView)&&same(ids('.stop').sort(),inView),'Map or list disagreement');
        require(same(cards,expected),'Card disagreement');
        require(cards.every((id,i)=>{
          const marker=nodes('#marker [data-id]').find(el=>el.dataset.id===id);
          return marker.querySelector('text')?.textContent===String(i+1);
        }),'Numbered pin disagreement');
        records.push({width,fee,factor,center:camp.id,points,first:cards[0]||null,
          broadVisible:broad.filter(id=>inView.includes(id)).length});
        if(searching)$('areaClear').click();
        require(same(ids('#winners button'),broad),'Clear did not restore the broad search');
      }
    }
    return {records,init:forecast.init,fetched:forecast.fetched};
  },width);
}

function summary(cases){
  const rows=[];
  for(const fee of ['all','beach'])for(const factor of [4,8]){
    const group=cases.filter(r=>r.fee===fee&&r.factor===factor);
    const phone=group.filter(r=>r.width===390),desktop=group.filter(r=>r.width===1366);
    assert.ok(phone.length&&phone.length===desktop.length);
    assert.equal(new Set(phone.map(r=>r.center)).size,phone.length);
    const both=phone.filter((r,i)=>{
      assert.equal(r.center,desktop[i].center);
      return r.first&&desktop[i].first;
    });
    const different=both.filter(r=>desktop.find(x=>x.center===r.center).first!==r.first).length;
    for(const view of [phone,desktop]){
      const count=fn=>view.filter(fn).length;
      rows.push({fee,zoom:factor,width:view[0].width,views:view.length,
        no_point:count(r=>!r.points),one_point:count(r=>r.points===1),multiple_points:count(r=>r.points>=2),
        broad_none:count(r=>r.broadVisible===0),broad_one:count(r=>r.broadVisible===1),
        broad_two:count(r=>r.broadVisible===2),broad_three:count(r=>r.broadVisible===3),
        outside_with_option:count(r=>r.broadVisible===0&&r.points>0),
        both_screens:both.length,different_first:different});
    }
  }
  return [Object.keys(rows[0]),...rows.map(Object.values)].map(row=>row.join(',')+'\n').join('');
}

async function study(browser){
  const plan=fs.readFileSync(path.join(__dirname,'map_area_design.md'),'utf8').replaceAll('\r\n','\n');
  assert.equal(digest(plan),'70b0d6285f267934cfaff4fb99bce54300dfbe7d60929a117e16be5336bd4986');
  const a=await offline(browser,390,sample),b=await offline(browser,1366,sample);
  assert.equal(a.fetched,b.fetched);
  assert.equal(digest(fs.readFileSync(file)),digest(source),'Atlas changed during replay');
  const cases=[...a.records,...b.records],csv=summary(cases);
  process.stdout.write(csv);
  if(process.argv.includes('--verify')){
    assert.equal(csv,fs.readFileSync(path.join(__dirname,'summary/map_area.csv'),'utf8').replaceAll('\r\n','\n'));
  }
  if(process.argv.includes('--save')){
    fs.mkdirSync(folder,{recursive:true});
    const keep=(name,data)=>{
      const target=path.join(folder,name);
      if(fs.existsSync(target))assert.ok(fs.readFileSync(target).equals(data),'Saved file differs');
      else fs.writeFileSync(target,data,{flag:'wx'});
    };
    const report=Buffer.from(JSON.stringify({page:digest(source),init:a.init,fetched:a.fetched,
      browser:browser.version(),script:digest(fs.readFileSync(__filename)),design:digest(plan),cases,summary:csv}));
    keep(digest(source)+'.html',source);
    keep(digest(report)+'.json',report);
    console.log('Saved private page and case record',cases.length);
  }
}

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    if(process.argv.includes('--study')||process.argv.includes('--verify'))await study(browser);
    else for(const width of [320,390,768,1366])await offline(browser,width,interact);
  }finally{await browser.close()}
})().catch(e=>{console.error(e.stack.slice(0,600));process.exitCode=1});
