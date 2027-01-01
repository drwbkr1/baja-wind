// Offline checks on the fixed opening forecasts. No plan is stored in the replay.
'use strict';
const assert=require('node:assert/strict');
const P=require('./planner.js'),W=require('./wind.js'),M=require('./score_margin.js'),R=require('./setup_range.js');

function replay({sites,runs,cases}){
  const models=runs.map(f=>f&&W.build(f,sites,Date.parse(f.fetched)));
  const lookup=id=>sites.find(s=>s.id===id);
  return cases.map(({index,origin,target,dates,passed})=>{
    const model=models[index],home=lookup(origin),away=lookup(target);
    const base=P.evaluate(sites,model,{origin,days:5});
    assert.deepEqual(base.dates,dates);
    const selected=base.alternatives.find(s=>s.id===target);
    assert(selected);
    const drive={origin,destination:target,date:dates[0]};
    const map=hour=>M.outing(home,away,model,dates,hour,P.outing(home,away,model,dates,hour));
    const whole=map();
    assert(whole);
    const trials=[];
    for(let hour=9;hour<=17;hour++){
      const show=map(hour);
      const nets=show.rows.map(r=>r.net[0]);
      assert.deepEqual(whole.rows.map(r=>r.net[hour-9]),nets);
      if(!selected.misses.length){
        const opt={...base.options,drive,arrival:{...drive,hour}};
        const p=P.evaluate(sites,model,opt,{preview:true});
        const before=JSON.stringify(p);
        const margin=M.preview(p,model,R.compare(p));
        assert.equal(JSON.stringify(p),before);
        assert.deepEqual(margin.rows,show.rows);
        assert.equal(p.kind==='move',nets[1]>=5);
        if(hour===12){
          assert.equal(p.kind==='move',passed);
          assert.equal(!!margin.miss,nets[1]>=5&&Math.min(...nets)<5);
        }
      }else assert(!passed);
      trials.push(nets);
    }
    return {index,origin,target,trials};
  });
}

if(process.argv.includes('--replay')){
  const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
  process.stdout.write(JSON.stringify(replay(input)));
}else{
  require('./check_pick_fit.js').browserChecks(check).catch(e=>{console.error(e);process.exitCode=1});
}

async function check(browser,html,width){
  const mobile=width<400,url='https://atlas.invalid/index.html',errors=[];
  const p=await browser.newPage({offline:true,viewport:{width,height:800},hasTouch:mobile,timezoneId:'Asia/Tokyo'});
  p.setDefaultTimeout(7000);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.url()!==url)errors.push('Unexpected request')});
  await p.route(url,r=>r.fulfill({body:html,contentType:'text/html;charset=utf-8'}));
  await p.goto(url);
  const tap=s=>mobile?p.tap(s):p.click(s);
  const saved=()=>p.evaluate(()=>localStorage.getItem('baja.wind.plans.v1'));
  const fit=async()=>assert.deepEqual(await p.locator(
    'html,#tripDialog,#tripContent,#quick,#outing,.score-margin,.score-margin dl,.score-margin dd,.hour-balance')
    .evaluateAll(nodes=>nodes.filter(el=>el.scrollWidth>el.clientWidth+1).map(el=>el.id||el.className)),[]);
  const examples=await p.evaluate(()=>{
    const found={};
    for(const s of sites.filter(Planner.eligible))for(const days of [2,3,5]){
      const plan=Planner.evaluate(sites,outlook,{origin:s.id,days});
      if(plan.kind!=='move')continue;
      const b=SetupRange.compare(plan),check=ScoreMargin.preview(plan,outlook,b);
      const scene={origin:s.id,target:plan.target,days};
      if(check.miss)found[check.miss.score]??=scene;
      if(b.cutoff===14)found.cutoff??=scene;
      if(days===5&&check.rows[1].net[3]===20)found.large??=scene;
    }
    return found;
  });
  const plan='#tripChoice .score-margin',map='#outing .score-margin';
  const set=async row=>{
    await p.selectOption('#home',row.origin);
    await p.selectOption('#pickLength',String(row.days));
  };
  for(const [key,h,expected] of [[85,15,['+5 h','+2 h','+1 h']],[75,17,['+2 h','+5 h','+5 h']]]){
    await set(examples[key]);
    await tap('#tripButton');
    assert.match(await p.innerText('#tripChoice .hour-balance > summary'),/^Forecast · Moving adds/);
    await tap('#tripChoice .hour-balance > summary');
    assert.match(await p.innerText(plan+' b'),new RegExp('at '+key+'[+]'));
    await fit();
    await p.selectOption('#settledBy',String(h));
    assert.deepEqual(await p.locator(plan+' dd').allTextContents(),expected);
    assert.match(await p.innerText(plan+' p'),/The gain drops/);
    await p.selectOption('#settledBy','9');
    assert.equal(await p.locator(plan+'.sensitive').count(),0);
    await fit();
    await tap('#closeTrip');
  }
  await set(examples.cutoff);
  await tap('#tripButton');
  await tap('#tripChoice .hour-balance > summary');
  assert.match(await p.innerText(plan+' small'),/9 AM to 2 PM/);
  assert.equal(await p.innerText(plan+' .usual dd'),'+2 to +7 h');
  await p.fill('#roadKm','1');
  assert.equal(await p.locator(plan).count(),0);
  await p.fill('#roadKm','');
  await tap('#closeTrip');
  const big=examples.large;
  await set(big);
  const row='.stop[data-id="'+big.target+'"]';
  if(await p.getAttribute(row,'aria-expanded')!=='true')await tap(row);
  if(!await p.isVisible('#outingSetup'))await tap('#outing > summary');
  await tap(map+' summary');
  await p.selectOption('#outingSetup','12');
  assert.match(await p.innerText('#outingChange'),/^Forecast · 20 more/);
  const values=['+17 h','+20 h','+15 h'];
  assert.deepEqual(await p.locator(map+' dd').allTextContents(),values);
  await p.selectOption('#outingStart','14');
  assert(await p.isVisible(map+' dl'));
  await fit();
  await tap('#outing .trip-match button');
  await tap('#tripChoice .hour-balance > summary');
  assert.deepEqual(await p.locator(plan+' dd').allTextContents(),values);
  assert.match(await p.innerText('#tripChoice'),/too long|over|exceed/i);
  assert.equal(await saved(),null);
  await fit();
  await tap('#savePlan');
  const original=await saved();
  assert(original);
  await p.reload();
  await tap('#tripButton');
  assert.match(await p.innerText('#tripDialog .hour-balance > summary'),/^Original forecast/);
  assert.equal(await p.locator('#tripDialog .score-margin').count(),0);
  await tap('#closeTrip');
  await p.evaluate(()=>{forecast={...forecast,conflict:true};refreshScores()});
  assert.equal(await p.locator(map).count(),0);
  assert.equal(await saved(),original);
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(width,'cutoff, travel time, map, planner, saved wind, storage and offline checks passed');
}
