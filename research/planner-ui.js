// Private browser state only. No plan or location choice goes into weather requests.
const tripPlanner=(()=>{
  const key='baja.wind.plans.v1',modal=$('tripDialog'),body=$('tripContent');
  const origins=sites.filter(Planner.eligible).sort((a,b)=>b.lat-a.lat);
  const byId=id=>sites.find(s=>s.id===id);
  const utc=t=>new Date(t).toISOString().slice(0,16).replace('T',' ')+' UTC';
  const short=d=>esc(d.split(',')[0]);
  const leaveDay=p=>p.dates[Planner.departure(p)];
  const span=p=>short(leaveDay(p))+' – '+short(p.dates.at(-1));
  const clock=h=>(h%12||12)+(h<12?' AM':' PM');
  const samePins=(home,a)=>Planner.samePins(sites,home,a);
  const risk=(p,a=p.alternatives[0])=>samePins(p.home,a)&&Planner.detourRisk(layers.detours,p.home.id,a,p.home.coast);
  const riskLabel={over:'Detour risk',split:'Map checks disagree',crossing:'Check the crossing'};
  const roadTest=(p,a=p.alternatives[0])=>samePins(p.home,a)&&Planner.roadTest(layers,p.home,a);
  const gapTest=(p,a,limit)=>samePins(p.home,a)&&Planner.roadGaps(layers,p.home,a,limit);
  const roadFactors={surface:'Road surface matters',radius:'Check both entrances',both:'Check roads and entrances'};
  function mapLabel(p,a=p.alternatives[0]){
    const test=roadTest(p,a);
    if(!test)return '';
    const gaps=gapTest(p,a,test.limit);
    const factor=Planner.roadFactor(gaps);
    if(factor)return roadFactors[factor];
    if(gaps?.result==='missing'){
      const ends=PickFit.ends(p,a,layers,sites);
      if(ends)return ends.prompt+' · '+ends.summary;
      if(gaps.states.every(s=>s==='endpoint'))return 'No road match at one or both pins';
      if(gaps.states[0]==='endpoint'&&gaps.states[1]==='endpoint'&&
         gaps.km.slice(2).every(n=>Number.isInteger(n)&&n>0))return 'Road match only at 3 km · Check entrances';
      return 'Incomplete road data';
    }
    if(gaps?.states.includes('gap'))return 'Check the last stretch';
    if(gaps?.states.includes('rounded'))return 'Check exact road km';
    if(test.primary==='over'&&test.wider==='over')return 'Road tests over wind limit';
    if(test.primary==='over'||test.wider==='over')return 'Detour risk';
    if(test.primary==='surface'||test.wider==='surface')return 'Road surface matters';
    if(test.primary==='missing'||test.primary==='partial')return 'Check the approaches';
    return '';
  }
  // Reports describe this atlas's reviewed pins. Never attach one to a changed saved endpoint.
  const currentReport=(from,to)=>from&&to&&layers.roadNotes?.[from.id+'|'+to.id];
  function reportFor(p,a=p.alternatives[0]){
    const r=currentReport(p.home,a);
    return r&&[p.home,a].every(s=>byId(s.id)&&Planner.pin(byId(s.id))===s.pin)?r:null;
  }
  function reportDetails(r,from){
    if(!r)return '';
    const links=r.sources.map(url=>link(url,new URL(url).hostname.replace(/^www\./,''))).join(' · ');
    const date=day=>new Date(day+'T00:00:00Z').toLocaleDateString('en-US',
      {timeZone:'UTC',month:'short',day:'numeric',year:'numeric'});
    return '<details class="road-report"><summary>'+esc(r.title)+' · '+date(r.reported)+' report</summary>'+
      (from?'<strong>From '+esc(from.name)+'</strong>':'')+
      '<p>'+esc(r.note)+'</p><small>Sources checked '+date(r.checked)+' · '+links+'</small></details>';
  }
  function roadReport(p){
    if(layers.roadNotes===null)return '<small>Road reports unavailable. Check conditions locally.</small>';
    return reportDetails(reportFor(p));
  }
  const fromHome=(from,to)=>reportDetails(currentReport(from,to),from);
  function reportLabel(p,a){
    const r=reportFor(p,a);
    return r?'<span class="road-label">'+esc(r.title)+'</span>':'';
  }
  const across=(home,a)=>[home.coast,a.coast].sort().join('/')==='Gulf/Pacific';
  // The search and the drive comparison can pick different representatives of one forecast.
  const sharedDrive=p=>p.kind==='move'&&p.alternatives[0].cell&&p.alternatives.slice(1).find(a=>
    a.cell===p.alternatives[0].cell&&a.misses?.length===0);
  const leadIn=(p,warning)=>warning?.kind==='over'?'Drive may be too long · ':
    sharedDrive(p)||warning?'Drive to check · ':'Wind favors ';
  const moveTitle=(p,name,warning)=>(p.options.arrival&&p.options.road?.km?'Consider moving to ':leadIn(p,warning))+name+
    (p.options.wait?' on '+leaveDay(p).split(',')[0]:'');
  const driveLimitText=({shortest,limit},saved=false)=>'Shortest map estimate '+shortest+
    ' km · '+(saved?'Saved limit ':'Limit ')+limit+' km one way';
  const affected=(p,flag)=>flag&&p.dates.slice(0,Planner.departure(p)).includes(flag.date)?p.home:Planner.destination(p);
  const beforeTrip=p=>Planner.departure(p)===1?short(p.dates[0]):
    short(p.dates[0])+' – '+short(p.dates[Planner.departure(p)-1]);
  const fee=s=>fees[s.fee]?.[0]||'Confirm fee';
  const directions={either:'Either way',south:'Southbound',north:'Northbound'};
  const scopes={free:'Free camps',beach:'Free beach camps',beach_all:'Beach camps · all fees',
    free_verified:'Host lists free',free_reported:'Reported free',paid:'Paid camps',
    unclear:'Variable or unknown fee',all:'All camps'};
  const feeNotice=s=>['paid','variable','unknown'].includes(s.fee)?fee(s)+' · ':'';
  const noComfort=p=>p.kind!=='move'&&p.home.daily.slice(Planner.departure(p)).every(d=>d.hours===0);
  const reasons={
    'already-comfortable':'Your camp already averages at least 80 for daytime comfort.',
    destination:'The alternative still scores below 60 for daytime comfort.',
    daytime:'The daytime gain is too small for the distance and direction.',
    general:'General comfort improves by less than 10 points.',
    hours:'You would gain less than one comfortable daytime hour per day on average.',
    blocked:'You ruled out this drive. No other destination was selected.',
    road:'The Daytime gain is too small for the road distance you entered.',
    travel:'Travel would leave less than one extra comfortable hour per day on average.',
    consistency:'Most days need to improve by at least 10 daytime points.',
    'worse-day':'At least one day loses more than 10 daytime points.'
  };
  const stayTitle=alt=>({
    'already-comfortable':'calm on average',destination:'low score away',
    daytime:alt.gain<=0?'no Daytime gain':alt.gain<15?'small Daytime gain':
      alt.backtrack&&alt.gain<20?'backtracking costs too much':'too far for the gain',
    general:alt.generalGain>0?'small General gain':'no General gain',
    hours:'too few extra hours',consistency:'uneven gains','worse-day':'a worse day away'
  })[alt.misses[0]];
  function stayLines(p,facts){
    return failedChecks(facts,facts.misses,p.alternatives[0]);
  }
  function failedChecks(facts,misses,best=facts){
    const n=facts.days.length;
    const gap=(label,gain,needed)=>{
      const limit=needed.toFixed(1).replace(/\.0$/,'');
      if(gain.toFixed(1)===needed.toFixed(1))return label+' gain falls just short of '+limit+' points before rounding.';
      const value=Math.abs(gain)<.05?'about 0':(gain>0?'+':'−')+Math.abs(gain).toFixed(1);
      return label+' change is '+value+' points. This drive needs +'+limit+'.';
    };
    const worst=facts.days.reduce((a,b)=>a.gain<=b.gain?a:b);
    const explanations={
      'already-comfortable':'Your Daytime average here already reaches 80.',
      destination:'The alternative’s Daytime average falls below 60.',
      daytime:gap('Daytime',best.gain,facts.requiredGain),
      general:gap('General',best.generalGain,10),
      road:reasons.road,
      travel:reasons.travel,
      hours:'A move needs at least '+n+' extra comfortable hours.',
      consistency:'Daytime gains '+facts.threshold+'+ points on '+facts.wins+' of '+n+' days. The minimum is '+facts.needed+'.',
      'worse-day':'If you move, Daytime drops more than '+facts.threshold+' points on '+worst.date.split(',')[0]+'.'
    };
    return misses.map(k=>explanations[k]);
  }
  function stayHours(p,check){
    if(!check)return '';
    const {required:n,gains,latest,limit,map}=check;
    const hours=h=>h===0?'0 h':(h>0?'+':'−')+Math.abs(h)+' h';
    const timing=gains[0]<=0?'Even at 9 AM, moving adds no comfortable hours.':
      latest===null?'Even at 9 AM, the gain falls short of +'+n+' h.':
      latest===17?'The gain stays at or above +'+n+' h even at 5 PM.':
      'After '+(latest===12?'noon':clock(latest))+', the gain falls below +'+n+' h.';
    const distance=limit>0&&latest!==null?({
      over:'All four map estimates exceed the '+limit+' km the Daytime gain supports.',
      mixed:'Only some map estimates fit the '+limit+' km the Daytime gain supports.',
      within:'All four map estimates fit the '+limit+' km the Daytime gain supports. Check access.',
      missing:'The Daytime gain supports up to '+limit+' km. Road estimates are incomplete.'
    })[map]:'';
    const rows=[9,12,15,17].map(h=>SetupRange.travelDay(p,h));
    if(rows.some(r=>!r||r.date!==check.start||r.days!==n||r.net!==gains[r.hour-9]))return '';
    const example=rows.find(r=>r.hour===12&&r.first<0&&r.net>0)||
      rows.find(r=>r.first<0&&r.net>0);
    const by=h=>h===12?'noon':clock(h);
    const trade=example?'<div class="travel-recovery">With '+by(example.hour)+
      ' setup, moving leaves you behind on '+short(check.start)+'. '+
      (example.since===p.dates.at(-1)?'You finish ahead on the last day.':
        'You pull ahead for good on '+short(example.since)+'.')+'</div>':'';
    const cells=(title,key)=>'<tr><th scope="row">'+title+'</th>'+rows.map(r=>
      '<td class="'+(r[key]<0?'loss':key==='net'&&r.net>=n?'enough':'')+'">'+hours(r[key])+'</td>'
    ).join('')+'</tr>';
    return '<div class="stay-hours"><strong>Comfortable hours vs. staying</strong>'+
      '<div>Set up at the other camp on '+short(check.start)+'</div>'+
      '<table class="setup-gains" aria-label="Comfortable hours gained or lost by setup time">'+
      '<thead><tr><th scope="col">Ready by</th>'+rows.map(r=>
        '<th scope="col">'+(r.hour===12?'Noon':clock(r.hour))+'</th>').join('')+'</tr></thead>'+
      '<tbody>'+cells('First day','first')+cells('All '+n+' days','net')+'</tbody></table>'+
      trade+'<div class="stay-timing">'+timing+
      (latest!==null?' The planner still favors staying.':'')+'</div>'+
      (distance?'<div class="stay-distance">'+distance+'</div>':'')+
      outingDays(Planner.outdoorTime(p))+'</div>';
  }
  function stayCounts(p,check){
    const result=ScoreMargin.stay(p,outlook,check);
    if(!result)return '';
    const {hours,averages,counts,sensitive}=result;
    const rounded=averages.map(v=>v.toFixed(1));
    const rounding=(Number(rounded[1])-Number(rounded[0])).toFixed(1)!==
      (averages[1]-averages[0]).toFixed(1);
    const row=(title,values)=>'<tr><th scope="row">'+title+'</th>'+
      values.map(v=>'<td>'+v+'</td>').join('')+'</tr>';
    let note='';
    if(sensitive){
      const [a,b]=counts[sensitive===75?0:2];
      const difference=b===a?'no extra time':Math.abs(b-a)+(b>a?' more':' fewer')+
        (Math.abs(b-a)===1?' hour':' hours');
      note='<div class="cutoff-note">If both camps used '+sensitive+'+, moving would give you '+
        difference+' before travel. You need '+check.required+' extra hours.</div>';
    }
    return '<div class="stay-counts"><table aria-label="Daytime hours and average before travel">'+
      '<thead><tr><th scope="col">Before travel</th><th scope="col">Here</th>'+
      '<th scope="col">Other camp</th></tr></thead><tbody>'+
      row('Hours at 80+',counts[1])+row('Daytime avg.',rounded)+
      '</tbody></table>Scores of 80 and 100 each count as one hour. '+
      'Daytime averages all '+hours+' scores.'+
      (rounding?' The change uses unrounded averages.':'')+note+'</div>';
  }
  function stayPanel(p,facts,dialog=false){
    const hours=facts.hours;
    const time=hours===0?'Same comfortable hours':Math.abs(hours)+(hours>0?' more':' fewer')+
      ' comfortable hour'+(Math.abs(hours)===1?'':'s');
    const heading='<div>Best alternative · <b>'+esc(p.alternatives[0].name)+'</b></div>';
    // A displayed 10 must never make a near miss appear to pass.
    const change=v=>{
      const n=Math.round(v);
      if(n===facts.threshold&&v<n)return '&lt;+'+n;
      if(n===-facts.threshold&&v<n)return '&lt;−'+(-n);
      return n>0?'+'+n:n<0?'−'+(-n):'0';
    };
    const count=facts.misses.length;
    const title=count===1?'One check fell short':count+' checks fell short';
    const best=p.alternatives[0];
    const check=StayTime.compare(sites,outlook,p,layers);
    const gainNote=best.gain<=0||!facts.misses.includes('daytime')?'':
      best.gain<15?' Even a short drive needs at least 15 points.':
      best.backtrack&&best.gain<20?' Backtracking raises the minimum to 20 before distance.':
      ' The direct distance puts this drive over the limit.';
    return '<div class="stay-reasons">'+heading+'<div>Forecast · '+time+' before travel</div>'+
      stayCounts(p,check)+'<strong>'+title+'</strong><ul>'+stayLines(p,facts).map((t,i)=>
        '<li>'+esc(t+(facts.misses[i]==='daytime'?gainNote:''))+'</li>').join('')+'</ul></div>'+
      '<div class="stay-breakdown">Daytime change by date · rounded points'+
      '<div class="stay-dates'+(dialog?'':' stay-days')+'">'+facts.days.map(d=>{
        const label=d.result==='win'?'Gain of at least '+facts.threshold:
          d.result==='loss'?'Loss over '+facts.threshold:'Below the gain target';
        const date=short(d.date).replace(/ (\d+)$/,'<span> $1</span>');
        return '<div data-result="'+d.result+'"><span>'+date+'</span><b>'+change(d.gain)+
          '</b><span class="stay-label">'+label+'</span></div>';
      }).join('')+'</div>'+stayHours(p,check)+'</div>';
  }
  function explainStay(p){
    const button=$('whyStay'),box=$('stayWhy'),facts=Planner.stayFacts(p);
    const key=facts?JSON.stringify([p.home.id,p.options,p.dates,facts.id,outlook.init]):'';
    const open=!!key&&box.dataset.key===key&&!box.hidden;
    box.dataset.key=key;
    box.hidden=!open;
    button.hidden=!facts;
    button.setAttribute('aria-expanded',String(open));
    box.innerHTML=facts?stayPanel(p,facts):'';
  }
  $('whyStay').onclick=()=>{
    const box=$('stayWhy'),key=box.dataset.key;
    checkClock();
    if(!key||box.dataset.key!==key)return;
    box.hidden=!box.hidden;
    $('whyStay').setAttribute('aria-expanded',String(!box.hidden));
  };
  let history=[],assessment=null,review=null,savedTrip=null,persistent=true,invalid=false,lastRead;
  function read(){
    if(!persistent)return false;
    let raw;
    try{raw=localStorage.getItem(key)}catch{persistent=false;return false}
    if(raw===lastRead)return false;
    lastRead=raw;
    history=[];invalid=false;
    if(!raw)return true;
    try{
      const stored=JSON.parse(raw);
      if(!Array.isArray(stored)||stored.length>30||!stored.every(Planner.validEntry))throw Error();
      history=stored;
    }catch{invalid=true}
    return true;
  }
  function save(){
    try{
      const raw=history.length?JSON.stringify(history):null;
      if(raw)localStorage.setItem(key,raw);
      else localStorage.removeItem(key);
      lastRead=raw;
      persistent=true;
    }catch{persistent=false}
  }
  const tripDates=value=>{
    const {start,length}=stayWindow(value);
    return {days:start-1+length,wait:start>2?start-1:start===2};
  };
  const forecastDays=id=>(outlook.bySite[id]||Object.values(outlook.bySite)[0])?.days.slice(1)||[];
  function pickedWindow(id){
    if(pickLength<2||outsideWindow)return '';
    // On the hour when the two states have different dates, use the actual
    // selected span or ask for dates. Never shift it to fit the origin.
    const wanted=pickCalendar.slice(day-1,day-1+pickLength);
    const here=forecastDays(id);
    const index=here.findIndex(d=>d.date===wanted[0]?.date);
    if(index<0||wanted.length!==pickLength||wanted.some((d,i)=>here[index+i]?.date!==d.date))return '';
    return index?'date'+(index+1)+'-'+pickLength:String(pickLength);
  }
  function homeOptions(){
    return {...Planner.defaults,origin:home?.id,
      scope:$('price').value||Planner.defaults.scope};
  }
  const feeNote={paid:'This camp charges a fee.',variable:'Fees vary here.',unknown:'The fee is unknown.'};
  // The outing counts any extra hour. A move must also pass every wind test.
  function mapDrive(panel,site,dates,outing,hour){
    const badge=panel.querySelector('.trip-fit'),box=panel.querySelector('.trip-match');
    badge.textContent='';
    box.hidden=true;
    box.replaceChildren();
    for(const item of [badge,box])delete item.dataset.pass;
    if(invalid||history.length||!home||outlook.warning||outlook.stale||dates.length<2)return false;
    const windowValue=pickedWindow(home.id);
    if(!windowValue)return false;
    const plan=Planner.evaluate(sites,outlook,{...homeOptions(),...tripDates(windowValue)});
    const fit=MapDrive.inspect(plan,site.id,dates,outing,hour);
    if(!fit)return false;
    const show=(title,reason,pass=false)=>{
      badge.textContent=title;
      const name=document.createElement('b');
      name.textContent=title;
      if(pass)for(const item of [badge,box])item.dataset.pass='';
      box.append(name,reason);
      box.hidden=false;
    };
    if(fit.facts){
      show('Drive falls short',failedChecks(fit.facts,fit.facts.misses,fit.alt)[0]);
    }else if(!fit.drive){
      const reason=fit.code==='scope'?(feeNote[site.fee_status]||'Check the camp filters.')+
        ' The preview only checks '+scopes[plan.options.scope].toLowerCase()+'.'+
        (outing.km>plan.options.radius?' Also beyond '+plan.options.radius+' km from camp.':''):
        fit.code==='radius'?'The move preview measures from your current camp.':'Hours shown for comparison only.';
      show(fit.label,reason);
    }else{
      const {drive,trial,needed}=fit;
      const latest=clock(trial.latest);
      const warning=PickFit.road(plan,site.id,layers,sites);
      const caution=warning?.kind==='over'?'All four road estimates exceed the limit.':
        warning?.ends?warning.ends.prompt+'.':warning?.kind==='missing'?'Road data incomplete.':
        'Check road distance and access.';
      if(trial.outcome==='hours'){
        show('Setup too late','Moving needs '+needed+' extra hours. Set up by '+latest+' to meet that minimum.'+
          (warning?.kind==='over'?' '+caution:''));
      }else if(trial.outcome==='conditional'){
        const gain=trial.high===needed?'That gives you exactly the '+needed+' extra hours needed.':
          'Gain '+needed+'–'+trial.high+' h by then. The move needs at least '+needed+' h extra.';
        show('Set up by '+latest,gain+' '+caution);
      }else{
        const over=warning?.kind==='over';
        show(over?'Drive may be too long':'Passes wind tests',caution,!warning);
      }
      const button=document.createElement('button');
      button.type='button';
      button.textContent='Check this drive';
      button.onclick=()=>{
        checkClock();
        if(read()){check();return}
        if(!button.isConnected||history.length||invalid||outlook.warning||home?.id!==drive.origin||
           selected!==site||pickedWindow(home.id)!==windowValue)return;
        edit(home.id,true,{drive,hour});
        focusChoice();
      };
      box.append(button);
    }
    return true;
  }
  // Explain the actual preview result. Never re-rank the visible shortlist here.
  function firstPickContext(p,dates,scope){
    const first=picks[0];
    if(!first||!p.dates)return '';
    const prefix=first.name+' · ';
    if(first.id===p.home.id)return prefix+'Your current camp is the first wind pick.';
    const skipped=p.excluded.find(x=>x.id===first.id)?.reason;
    const why={
      scope:(feeNote[first.fee_status]||'This camp is outside the selected filter.')+' The preview only checks '+scope+'.',
      radius:'Beyond the '+p.options.radius+' km comparison radius from your camp.',
      'shared-grid':'This camp shares your forecast point. There is no separate wind forecast to compare.',
      dates:'The forecast does not cover the same full local dates as your camp.',
      forecast:'A forecast point is missing.',
      access:'This camp is unavailable for new plans.'
    };
    if(skipped)return why[skipped]?prefix+why[skipped]:'';
    const shared=sharedDrive(p);
    if(shared&&p.alternatives.some(a=>a.id===first.id&&a.cell===shared.cell&&!a.misses.length)){
      const lead=p.alternatives[0];
      const other=first.id===lead.id?shared:p.alternatives.find(a=>a.id===first.id);
      return lead.name+' and '+other.name+' share a forecast. '+
        (lead.km<other.km?lead.name+' is closer in a straight line. ':'')+
        'Compare road distances, access and setup times before choosing.';
    }
    if(first.id===p.target)return prefix+'The first wind pick is also the drive to check for '+dates+'.';
    const alt=p.alternatives.find(a=>a.id===first.id);
    if(!alt)return '';
    const miss=alt.misses[0];
    return prefix+'For '+dates+', '+(miss?'this drive falls short. '+reasons[miss]:
      'this drive qualifies too. The preview ranks qualifying drives by daytime comfort after accounting for distance.');
  }
  function updateDeadline(){
    const plan=history[0]?.plan;
    const due=outlook.status==='due'&&!invalid;
    const savedState=plan&&byId(plan.target)?.state;
    const state=home?.state||savedState;
    const both=plan&&(!savedState||savedState!==state||byId(plan.home.id)?.state!==savedState);
    const link=$('checkUpdate'),note=$('planDeadline');
    link.hidden=!due||(!home&&!plan)||assessment?.state==='paused';
    if(!link.hidden)link.querySelector('span').textContent='Comparisons pause '+Wind.localCutoff(outlook.pause,both?null:state);
    const editing=$('origin');
    note.hidden=!due||(!editing&&assessment?.state==='paused');
    const zone=editing?byId(editing.value)?.state:both?null:state;
    const message=note.hidden?'':'Without an update, comparisons pause '+Wind.localCutoff(outlook.pause,zone)+'.';
    if(note.textContent!==message)note.textContent=message;
  }
  $('checkUpdate').onclick=forecastDetails;
  // Exclusions are recorded after fee, access, coast and distance filters.
  // A shared point alone never establishes that complete hourly values match.
  function sharedWatch(p){
    if(p.kind!=='watch'||!Array.isArray(p.excluded))return '';
    const n=p.excluded.filter(x=>x?.reason==='shared-grid').length;
    return n===1?'One match shares your forecast point':
      n?n+' matches share your forecast point':'';
  }
  function markPicks(plan,caution){
    const items=Array.from($('winners').querySelectorAll('.pick-card'),card=>{
      const id=card.dataset.id;
      const dates=plan&&stayFor(id)?.days?.map(d=>d.date);
      const warning=PickFit.road(plan,id,layers,sites);
      const fit=plan&&PickFit.status(plan,id,dates,{caution,warning,otherCenter:center&&center!==home});
      return {card,fit,km:fit&&Planner.distance(home,byId(id))};
    });
    const allFar=plan&&PickFit.allFar(plan,items);
    const note=allFar?(items.length===2?'Both':'All three')+
      ' picks are over '+plan.options.radius+' km from camp.':'';
    if($('pickLimit').textContent!==note)$('pickLimit').textContent=note;
    for(const {card,fit} of items){
      const line=card.querySelector('.pick-fit');
      if(!line)continue;
      delete card.dataset.road;
      const duplicate=fit?.code==='shared-grid'&&card.querySelector('.home-peer');
      if(fit?.label&&!duplicate&&!allFar){
        card.dataset.fit=fit.code;
        if(fit.road)card.dataset.road=fit.road;
        line.textContent=fit.label;
      }else{
        delete card.dataset.fit;
        line.textContent='';
      }
    }
  }
  function showHome(){
    updateDeadline();
    const last=history[0],extra=$('homeAdvice');
    if(!last)$('trip').classList.remove('road-long');
    extra.hidden=true;
    $('pickContext').textContent='';
    if(invalid||outlook.warning||last||!home){markPicks();explainStay(null)}
    if(invalid||outlook.warning)return;
    // A saved decision takes precedence until explicitly replaced, even on a new run.
    if(last&&(!home||last.plan.home.id===home.id||last.plan.target===home.id))return;
    if(!last){
      $('tripTitle').textContent='';
      $('tripStatus').textContent=home?'':'See whether a move is worth the drive.';
      $('tripButton').textContent=home?'Review & save':'Compare camps';
    }
    if(!home)return;
    const selection=pickedWindow(home.id);
    if(!selection){
      markPicks();
      explainStay(null);
      const note=pickLength===1?'Choose 2–7 days to compare a move.':'Choose matching dates at your current camp.';
      if(last){
        extra.hidden=false;
        extra.querySelector('span').textContent='from '+home.name+' · '+note;
      }else{
        $('tripTitle').textContent=note;
        $('tripButton').textContent='Plan a stay';
      }
      return;
    }
    const options={...homeOptions(),...tripDates(selection)},p=Planner.evaluate(sites,outlook,options);
    const same=sharedWatch(p);
    const empty={beach:'No comparable free beach nearby',free:'No comparable free camp nearby'};
    const warning=PickFit.road(p,p.target,layers,sites);
    const over=warning?.kind==='over';
    const title=p.kind==='move'?leadIn(p,warning)+p.alternatives[0].name:
      p.kind==='watch'?(same||empty[options.scope]||'No comparable camp nearby'):p.kind==='stay'?
        'Stay here · '+stayTitle(p.alternatives[0]):'Comparison unavailable';
    const scope=scopes[options.scope].toLowerCase();
    const caution=p.kind==='move'&&(mapLabel(p)||riskLabel[risk(p)]);
    const target=p.kind==='move'&&byId(p.target);
    const shared=sharedDrive(p);
    const rank=shared?picks.findIndex(s=>s!==target&&outlook.bySite[s.id]?.cell===shared.cell)+1:0;
    const hidden=target&&!visible.includes(target);
    const dates=p.dates?pickDates({days:forecastDays(home.id).slice(Planner.departure(p),options.days)}):'';
    const note=p.reason||((target?feeNotice(p.alternatives[0]):'')+dates+' · '+scope+' within '+options.radius+' km direct'+
      (same?' · No separate forecast to compare':'')+(hidden?' · Hidden by filters':'')+
      (over?' · '+driveLimitText(warning)+(['Check the last stretch','Check exact road km'].includes(caution)?' · '+caution:''):
       caution?' · '+caution+(warning?.ends?'':' · Check road km'):
       shared?(rank?' · Shares forecast with pick '+rank:' · Shared forecast')+' · Compare access':
       p.kind==='move'?' · '+(reportFor(p)?.title||'Check drive and access'):noComfort(p)?' · No calm daytime hours at 80+':''));
    if(last){
      extra.hidden=false;
      extra.querySelector('span').textContent='from '+home.name+' · '+title+' · '+note;
    }else{
      $('pickContext').textContent=firstPickContext(p,dates,scope);
      markPicks(p,caution);
      $('tripTitle').textContent=title;
      if(over){
        $('trip').classList.add('road-long');
        $('tripButton').textContent='Check drive';
      }
      explainStay(p);
      if(p.kind==='watch')$('tripButton').textContent='See options';
      if(target){
        const link=document.createElement('button');
        link.textContent=target.name;
        link.onclick=()=>{
          checkClock();
          if(!link.isConnected)return;
          if(hidden)seeMore('about',1,target);
          else{choose(target,true);reveal(target)}
        };
        $('tripTitle').replaceChildren(leadIn(p,warning),link);
      }
      $('tripStatus').textContent=note;
    }
  }
  $('compareHome').onclick=()=>edit(home.id,true);
  const firstWholeHour=now=>String(Math.ceil(now/3600000));
  const travelHours=$('travelHours');
  let travelWake;
  function departureNote(p,now){
    // The saved decision and its alerts take priority over any hour count.
    if(!savedTrip.checkDrive||savedTrip.reference)return null;
    const date=leaveDay(p);
    if(![p.home.id,p.target].some(id=>{
      const site=byId(id);
      return site&&Wind.local(now,site.state).date===date;
    }))return null;
    const hour=p.options.arrival?.hour;
    const result=Planner.checkMove(assessment.entry,sites,outlook,now,undefined,home);
    const brief=SetupRange.departureHours(result,hour);
    if(!brief)return {unavailable:result.state==='same'?'No newer forecast to compare.':'Hours unavailable. Check the saved drive.'};
    const replay=SetupRange.morningReplay(assessment.entry,sites,forecast,outlook,now,result);
    const {state,need,least,best,cutoff}=brief;
    const time=h=>h===12?'noon':clock(h);
    const hours=n=>n+' comfortable '+(n===1?'hour':'hours');
    let heading,note;
    if(state==='daytime'){
      heading='Daytime gain falls short';
      note='Check the updated wind and drive before leaving';
    }else if(state==='conditional'){
      heading='Set up by '+time(cutoff)+' · Destination time';
      note='For '+need+' extra comfortable hours through '+short(p.dates.at(-1));
    }else if(state==='short'){
      heading=hour?'Saved setup falls short':'Too few extra hours left';
      note=(hour?'With setup by '+time(hour)+' at destination, ':'At best, ')+(best>0?
        'moving adds '+best+' of '+need+' hours needed':best<0?
        'moving costs '+hours(-best):'no extra comfortable hours');
    }else{
      heading=(least===best?'':'At least ')+least+' extra comfortable hours';
      note=hour?'With setup by '+time(hour)+' at destination':'Even with late setup';
    }
    if(replay?.morning?.misses.length){
      if(state==='short')return {state,heading,note:note+' · 9 AM Daytime check also fell short'};
      return {state:'replay',heading:'Daytime fell short · 9 AM replay',
        note:state==='conditional'?'For '+need+' extra hours, set up by '+time(cutoff)+' at destination':
          heading+(hour?' with setup by '+time(hour)+' at destination':' even with late setup')};
    }
    return {state,heading,note,hoursOnly:!result.morning&&!replay?.morning};
  }
  function displayDeparture(info,now){
    travelHours.hidden=!info?.state;
    travelHours.querySelector('b').textContent=info?.heading||'';
    travelHours.querySelector('span').textContent=info?.note||'';
    if(info?.state){
      travelHours.dataset.check=info.state;
      travelHours.dataset.firstHour=firstWholeHour(now);
    }else{
      delete travelHours.dataset.firstHour;
      delete travelHours.dataset.check;
    }
  }
  travelHours.onclick=()=>{
    const plan=history[0]?.plan;
    checkClock();
    if(read()){check();return}
    if(travelHours.hidden||history[0]?.plan!==plan)return;
    view();
    if(travelHours.hidden||!$('beforeDrive'))return;
    $('beforeDrive').click();
    if(!$('driveResult')||$('driveResult').hidden)return;
    const button=$('beforeDrive'),section=button.closest('.drive-check');
    button.focus({preventScroll:true});
    // A due-update notice can make the sticky heading two lines taller.
    const top=modal.querySelector('.trip-bar').getBoundingClientRect().bottom+8;
    const start=section.getBoundingClientRect().top;
    const bottom=modal.getBoundingClientRect().bottom-8;
    const tight=$('hoursLeft')&&$('hoursLeft').getBoundingClientRect().bottom-start>bottom-top;
    const align=tight&&!section.querySelector('.access-check')?button.getBoundingClientRect().top:start;
    modal.scrollTop+=align-top;
  };
  function check(){
    // Do not leave a time-sensitive result on screen after an hourly refresh.
    if(modal.open&&$('driveResult')&&!$('driveResult').hidden){
      $('driveResult').textContent='The atlas refreshed. Check again for the remaining hours.';
      delete $('driveResult').dataset.firstHour;
      $('beforeDrive').textContent='Check again';
    }
    const last=history[0];
    clearTimeout(travelWake);
    $('outing')?.dispatchEvent(new Event('planchange'));
    $('trip').classList.remove('road-long');
    if(last||invalid||outlook.warning){markPicks();explainStay(null)}
    $('homeAdvice').hidden=true;
    $('pickContext').textContent='';
    $('trip').classList.toggle('limited',!!last&&noComfort(last.plan));
    const title=$('tripTitle'),status=$('tripStatus'),open=$('tripButton');
    const link=$('earlyLink');
    link.hidden=true;
    link.textContent='';
    if(!last){
      displayDeparture(null);
      savedTrip=null;
      if(!invalid&&outlook.warning){
        $('trip').dataset.state='paused';
        title.textContent=outlook.status==='superseded'?'Newer atlas opened':'New plans paused';
        status.textContent=outlook.status==='clock'?'Check the device clock before comparing camps.':
          outlook.status==='superseded'?'Use the newer tab or reopen the updated file to compare camps.':
          outlook.status==='failed'&&forecast?.missingWind?'New wind data are incomplete. Saved wind is for reference only.':
          outlook.status==='old'?'The saved forecast is too old for comparisons. Check for an update.':
          outlook.status==='expired'?'All saved forecast hours have passed. Check for an update.':
          outlook.status==='conflict'?'Forecasts disagree. Wait for the next complete run.':
          'The map and access notes still work. Check forecast details for update options.';
        open.textContent='Forecast details';
        assessment=review=null;
        return;
      }
      $('trip').dataset.state=invalid?'paused':'empty';
      if(invalid){
        title.textContent='Saved plans could not be read';
        status.textContent='Review storage to start a new comparison.';
        open.textContent='Review storage';
      }else showHome();
      assessment=review=null;
      return;
    }
    const now=Date.now();
    assessment=Planner.assess(last,sites,outlook,now);
    if(assessment.entry!==last){history[0]=assessment.entry;save()}
    review=Planner.windReview(assessment.entry,sites,outlook,now);
    savedTrip=Planner.savedTrip(assessment,outlook,now,home);
    const p=last.plan,target=Planner.destination(p);
    const travel=departureNote(p,now);
    displayDeparture(travel,now);
    // Drop a just-started hour without waiting for the next minute tick.
    if(savedTrip.checkDrive&&!savedTrip.reference)
      travelWake=setTimeout(checkClock,Math.ceil(now/3600000)*3600000-now+40);
    const labels={worse:'Review now',due:'Review due',access:'Check access',paused:'Check paused'};
    const cutoff=Planner.setupCutoff(p);
    const warning=!savedTrip.reference&&PickFit.road(p,p.target,layers,sites);
    const over=warning?.kind==='over';
    $('trip').classList.toggle('road-long',over);
    const caution=assessment.state==='held'&&!savedTrip.closed&&p.kind==='move'&&!p.options.road&&
      (over?driveLimitText(warning,true):mapLabel(p)||riskLabel[risk(p)]);
    const here=savedTrip.location==='destination';
    const headline=here?'At saved destination · '+home.name:
      savedTrip.away?(p.kind==='move'?'Saved destination · ':'Saved camp · ')+target.name:
      savedTrip.closed?'Saved destination · '+target.name:over?'Check saved drive · '+target.name:
      travel?'Saved drive · '+target.name:
      cutoff?'Saved wind pick · '+target.name:p.kind==='move'?moveTitle(p,target.name,warning):
      p.alternatives.length?'Stay at '+target.name:'Watching '+target.name;
    const changed=[p.home,p.alternatives[0]].find(s=>s&&s.id===assessment.changedId);
    const flagged=assessment.state==='worse'&&assessment.entry.flag;
    const subject=assessment.changes?.length>1?'Both camps':(changed||affected(p,flagged)).name;
    title.textContent=assessment.state==='held'?headline:labels[assessment.state]+' · '+subject;
    $('trip').dataset.state=assessment.state;
    const locationNote=here?(assessment.state==='held'?'':'Current camp matches the saved destination. '):
      savedTrip.location==='changed'?'The saved pin changed. ':
      savedTrip.away?'Saved plan starts at '+p.home.name+'. ':'';
    const reviewDate=p.dates.at(-1).split(',')[0];
    const stayDates=leaveDay(p).split(',')[0]+' – '+reviewDate;
    const early=savedTrip.early;
    if(early?.peak&&assessment.state==='held'){
      link.hidden=false;
      link.dataset.utc=early.peak.utc;
      link.textContent='Before checks · '+peakLabel(early.peak)+' ›';
    }
    status.textContent=locationNote+(assessment.state==='held'?
      early?.peak?'Checks here start '+localLabel(early.until)+' · Review '+reviewDate+' at 5 PM.':
      savedTrip.away?'Saved dates · '+stayDates+' · Review at 5 PM on '+reviewDate+' local time.':
      travel?feeNotice(target)+(travel.unavailable?travel.unavailable+' ':travel.hoursOnly?'Hours only · ':'')+
        (home?'':'From '+p.home.name+' · ')+stayDates+' · '+(caution||reportFor(p)?.title||'Check drive and access')+
        ' · Review at 5 PM on '+reviewDate+'.':
      (savedTrip.closed?'Travel window passed · ':p.kind==='move'?
        feeNotice(target)+(p.options.wait?'At '+p.home.name+' through '+p.dates[Planner.departure(p)-1].split(',')[0]:'From '+p.home.name)+' · '+
        (caution?caution+' · ':reportFor(p)?reportFor(p).title+' · ':'')+
        (cutoff?'Original setup cutoff '+clock(cutoff)+' on '+leaveDay(p).split(',')[0]+' at destination · Check before leaving · ':
        p.options.arrival?'Set up by '+clock(p.options.arrival.hour)+' · ':'Check drive and access · '):
        (noComfort(p)?'No daytime hours at 80+ on the compared dates. ':'')+(p.alternatives.length?'':'No comparable alternative · '))+
      (p.kind==='move'&&p.options.wait&&!savedTrip.closed?'':p.dates[0].split(',')[0]+' – '+p.dates.at(-1).split(',')[0]+' · ')+
      'Review at 5 PM on '+reviewDate+' local time.'
      :assessment.state==='worse'&&review?
        'Wind warning · '+interval(review)+(review.state==='past'?(review.rest?.window?' · First warning passed. Check additional hours.':
          review.restPaused?' · First warning passed. Forecast check paused.':' · Flagged hours have passed.'):
          savedTrip.compare?' · Review the wind change.':' · Forecast check paused.'):
        assessment.state==='paused'&&(outlook.status==='superseded'||forecast?.newerFile&&outlook.stale)?
          'Newer atlas opened. Check your saved plan in that tab or reopen the updated file.':
        assessment.state==='paused'&&planUpdateAvailable()?
          'Open Review plan to update wind when connected.':
          assessment.message)+(persistent?'':' Browser storage is unavailable. This tab only.');
    open.textContent=assessment.state==='held'?'View plan':'Review plan';
    showHome();
  }
  const details='<details><summary>When is moving worth it?</summary>'+
    '<p>Start with staying. Compare the next complete local dates with other camping leads in a different forecast cell. A move must meet every test.</p>'+
    '<ul><li>Current Daytime below 80 and destination Daytime at least 60.</li>'+
    '<li>Gain 15 Daytime points plus 1 per 20 km. Add 5 more for backtracking over 0.1° of latitude.</li>'+
    '<li>Gain 10 General points and average at least one extra daytime hour scoring 80+ per day.</li>'+
    '<li>Gain 10 Daytime points on most days. No day can lose more than 10.</li></ul>'+
    '<p>We rank qualifying camps by daytime comfort after distance and direction costs. Close ties favor free then nearer sites. These are provisional preferences.</p>'+
    '<p>The radius and initial ranking use straight-line distances. Enter whole road km for the proposed trip to test a detour. We use the longer distance. The cutoff reflects the Daytime score only.</p>'+
    '<p>Compare another drive shows the gain over staying after setup. Each drive keeps its own road and setup details while you compare. Changing your current camp or departure clears them. Only the displayed drive is saved.</p>'+
    '<p>A later stay keeps you at your camp until the selected start. Only the selected dates count toward the gain. A saved plan checks earlier days at your current camp too.</p>'+
    '<p>Choose the first full hour you can enjoy after driving and setting up. We remove earlier comfortable hours on the travel date. We assume no time outside before leaving that day. Scores still describe full days. A late arrival can rule out the move without picking a different route.</p>'+
    '</details>';
  const privacy=()=>'<small>'+(persistent?'The last 30 saved comparisons stay in this browser.':'Browser storage unavailable. Plans may be lost on reload.')+
    ' No GPS or travel history is sent.</small>';
  const maintenance=()=>history.length||invalid?'<div class="maintenance">'+
    (history.length?'<button id="exportPlans">Export decisions ('+history.length+')</button>':'')+
    '<button id="forgetPlans">Clear saved plans</button></div>':'';
  function controls(){
    if($('exportPlans'))$('exportPlans').onclick=()=>{
      const file=new Blob([JSON.stringify(history,null,2)],{type:'application/json'});
      const a=document.createElement('a');a.href=URL.createObjectURL(file);a.download='baja-private-decisions.json';
      a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };
    if($('forgetPlans'))$('forgetPlans').onclick=()=>{
      $('forgetPlans').textContent='Confirm clear all plans';
      $('forgetPlans').onclick=()=>{
        history=[];invalid=false;save();check();
        if(!persistent){body.textContent='Could not verify removal from browser storage. Check this browser’s site data.';return}
        modal.close();
      };
    };
  }
  function display(heading,html){
    $('tripHeading').textContent=heading;body.innerHTML=html;
    updateDeadline();
    modal.dataset.timing=outlook.status;
    modal.dataset.issue=String(outlook.init);
    if(!modal.open)modal.showModal();
    modal.scrollTop=0;controls();
  }
  function card(s,label,chosen,p){
    return '<div class="choice'+(chosen?' chosen':'')+(s===p.home&&noComfort(p)?' limited':'')+'"><div class="kicker">'+label+'</div><strong>'+esc(s.name)+'</strong>'+
      '<small>'+esc(fee(s))+' · '+(s.precision==='area'?'Area pin':'Site pin')+(s.km!=null?' · '+Math.round(s.km)+' km direct':'')+'</small>'+
      '<div class="trip-metrics"><span class="daytime"><b>'+Wind.num(s.daytime)+'</b>Daytime</span>'+
      '<span class="general"><b>'+Wind.num(s.general)+'</b>General</span><span><b>'+s.hours+'<small> / '+Planner.remaining(p)*8+'</small></b>Hours at 80+</span></div></div>';
  }
  function accessCheck(s){
    const e=s.evidence;
    if(!e?.access_alert)return '';
    return '<details class="access-check"><summary>'+esc(e.access_alert)+'</summary>'+
      '<strong>'+esc(s.name)+'</strong><p>'+esc(e.access_notes)+'</p></details>';
  }
  function evidence(s,origin,editing=false){
    const e=s.evidence;
    if(!e)return '<small>This older plan has no saved access notes. Check the current site record.</small>';
    const links=LocalMap.sourceLinks(e);
    const now=byId(s.id);
    const photos=now&&Planner.pin(now)===s.pin&&s.precision===now.precision&&s.name===now.name&&
      layers.campViews?.[s.id]?FieldGuide.photos(now):'';
    return '<div class="camp-notes"><strong>'+(editing?'Access':'Saved access')+' · '+esc(s.name)+'</strong>'+
      (s.precision==='area'?'<p class="area-warning">Area pin only. Confirm the van entrance and overnight parking separately.</p>':'')+
      (editing&&e.access_alert?'':(e.access_alert?'<p class="area-warning">'+esc(e.access_alert)+'</p>':'')+
        '<p>'+esc(e.access_notes)+'</p>')+
      (photos?'<details class="parking-view"><summary>View destination imagery · '+esc(s.name)+'</summary>'+
        '<small>From this atlas. Confirm the entrance and overnight spot separately.</small>'+photos+'</details>':'')+
      LocalMap.view(s,origin)+
      '<details><summary>'+(editing?'Destination':'Saved destination')+' · Overnight evidence &amp; fees</summary>'+
      '<small>'+esc(s.name)+' · '+esc(e.source_date)+'</small>'+
      '<p>'+esc(e.overnight_evidence)+'</p><p>'+esc(e.fee_detail)+'</p>'+
      '<p>Sources checked '+esc(e.checked_on)+' · '+links+'</p></details></div>';
  }
  const marginText=(limit,km)=>limit===km?'At the limit. No room for a longer drive.':
    km>limit?(km-limit)+' km over the limit.':(limit-km)+' km to spare.';
  function limitText(alt,limit,km){
    return limit===null?'Daytime falls short even at the direct distance.':
      limit<Planner.minimumRoad(alt)?'No room for a detour.':
      'Daytime score cutoff · '+limit+' km'+(alt.backtrack?' with backtracking':'')+'.'+
      (km?' '+marginText(limit,km):'');
  }
  function roadSummary(p){
    const a=p.alternatives[0],limit=Planner.roadLimit(a);
    return (across(p.home,a)?'Opposite coast · ':'')+Math.round(a.km)+' km direct · '+
      (limit===null||limit<Planner.minimumRoad(a)?'No room for a detour':'Daytime cutoff '+limit+' km by road');
  }
  function surfaceBreakdown(choice){
    if(!choice)return '';
    const {shortest,least,rounded,shortRounded}=choice;
    if(shortest[0]===0)return '<div class="surface-km"><strong>Drive unmeasured · 1 km pin radius</strong>'+
      '<p>Both pins match the same road point. Check the full distance and surface between entrances.</p></div>';
    const km=n=>n===0?'0':n<100000?'&lt;0.1':(n/1e6).toFixed(1);
    const row=(label,i)=>'<tr><th scope="row">'+label+'</th><td>'+km(shortest[i])+
      '</td><td>'+km(least[i])+'</td></tr>';
    const comparison=km(shortest[1])!==km(least[1]);
    const body=comparison?
      '<table aria-label="Road surface distances in kilometres"><thead><tr><th scope="col">km</th>'+
      '<th scope="col">Shortest</th><th scope="col">Less unpaved</th></tr></thead><tbody>'+
      row('Total',0)+row('Unpaved',1)+row('Unknown',2)+'</tbody></table>'+
      (least[2]>shortest[2]&&km(least[2])!==km(shortest[2])?
        '<p><strong>More road with unknown surface.</strong> '+
        (least[1]+least[2]>=shortest[1]+shortest[2]?'That increase offsets the entire drop in marked unpaved km.':
          'Some of it could also be unpaved.')+'</p>':''):
      '<p>The shortest test includes '+km(shortest[1])+' km marked unpaved and '+km(shortest[2])+
        ' km with no surface listed.</p>';
    return '<div class="surface-km"><strong>Road surfaces · 1 km pin radius</strong>'+body+
      ((comparison?rounded:shortRounded)?'<p>The '+(comparison?'second':'shortest')+
        ' test fits only after rounding total km down.</p>':'')+
      '<small>'+(comparison?'The second test minimizes marked unpaved km within the road-only limit. ':'')+
      'Unknown roads have no surface listed and may be unpaved.</small></div>';
  }
  function endMaps(p,ends){
    if(!ends||!p.alternatives[0].evidence||!LocalMap.usable(p.home)||!LocalMap.usable(p.alternatives[0]))return '';
    return '<span class="end-maps">'+ends.missing.map(s=>
      '<button type="button" data-end-map="'+esc(s.id)+'">View '+s.role+' map</button>').join('')+'</span>';
  }
  function endDetails(p,ends,saved){
    if(!ends)return '';
    return ends.missing.map(s=>{
      const site=s.role==='start'?p.home:p.alternatives[0];
      const wide=s.vertex==='wide';
      const text=wide?'No matching road point within 1 km. The 3 km search found one.':
        'No matching road point within 3 km.';
      const extra=s.line!==s.vertex?' A road segment passes closer than its mapped points.':'';
      return '<p><b>'+(s.role==='start'?'Start':'Destination')+' · '+esc(site.name)+'</b><br>'+
        (site.precision==='area'?'Approximate pin. ':'')+text+extra+'</p>';
    }).join('')+(saved?endMaps(p,ends):'')+
      '<small>The national road tests use a radius around each pin. The local map shows separate OpenStreetMap data and labels its width.</small>';
  }
  function surfaceNote(test,flag,saved,radius,direct,choice,gaps,ends,details){
    const {limit,primary,wider,values}=test;
    const factor=Planner.roadFactor(gaps);
    const added=gaps?.states.includes('gap'),rounded=gaps?.states.includes('rounded');
    const beyond=Number.isInteger(values[1])&&values[1]>radius;
    const short=(gaps?.roads||values).some(n=>Number.isInteger(n)&&n<Math.round(direct));
    const shared=choice?.shortest[0]===0;
    const heading=ends?'Road tests · '+ends.summary:shared?'Check both entrances · Drive unmeasured':
      gaps?.result==='over'?'All four over the limit · Shortest estimate '+Math.min(...values)+' km':
      factor==='both'?'The result depends on both the roads and the entrances.':
      factor==='radius'?'Only the wider search around both pins fits. Check the entrances.':
      added?'The last stretch puts a road test over the limit.':
      rounded?'A road test exceeds the limit before rounding.':
      primary!==wider?'The result depends on where the drive starts and ends.':
      primary==='over'?'Broader road test · '+(values[0]-limit)+' km over the cutoff':
      primary==='surface'?'Limiting unpaved roads to the approaches puts the drive over the cutoff.':
      primary==='missing'?'Check the entrances before comparing road km.':
      primary==='partial'?'The stricter surface check has no distance.':
      flag==='crossing'?(beyond?'Check the crossing · '+values[1]+' km in the stricter road test':'Check the crossing before you leave.'):
      flag?'Check the road distance before you leave.':
      beyond?'Road test · '+values[1]+' km with unpaved roads limited':'Compare road surfaces';
    const status=i=>{
      const n=values[i],state=gaps?.states[i];
      if(n===0)return 'Unmeasured';
      if(n==='endpoint')return 'No pin match';
      if(n==='disconnected')return 'No link';
      const tag=state==='gap'?'Over with gaps':state==='rounded'?'Over before rounding':
        n>limit?'Over':n===limit&&!gaps?'At limit':'Fits';
      return '<b>'+n+' km</b><span class="'+(tag!=='Fits'?'exceeds':'')+'">'+tag+'</span>';
    };
    const row=(label,i)=>'<tr><th scope="row">'+label+'</th><td>'+status(i)+'</td><td>'+status(i+1)+'</td></tr>';
    const osm={crossing:'Only the shortcut test found a connection. It allows paths and ignores one-way signs.',
      over:'Even a test allowing paths and ignoring one-way signs exceeds the cutoff.',
      split:'Only a test allowing paths and ignoring one-way signs fits the cutoff.'};
    return '<details class="detour-note surface-test'+(!flag&&!added&&!rounded&&primary==='within'?' neutral':'')+'">'+
      '<summary>'+heading+'</summary>'+details+
      (beyond?'<p>The '+radius+' km search uses straight-line distance. The table tests the wind gain against a longer drive.</p>':'')+
      '<p>'+(saved?'Original':'Current')+' Daytime cutoff · <b>'+limit+' km one way</b></p>'+
      '<table aria-label="National road map compared with Daytime cutoff"><thead><tr><th scope="col">Pin radius</th>'+
      '<th scope="col">Unpaved allowed</th><th scope="col">Near camps only</th></tr></thead><tbody>'+
      row('1 km',0)+row('3 km',2)+'</tbody></table>'+
      (gaps&&!shared?'<p>Totals include straight lines from both pins to the road, rounded up to whole km.'+
        (added?' The road alone fits where marked “Over with gaps”.':'')+'</p>':'')+
      '<p>The last column allows unpaved rural roads only within 15 km of either camp.</p>'+
      surfaceBreakdown(choice)+
      (short?'<p>Roads alone can fall below the direct distance because they omit both approaches.</p>':
        gaps?'':'<p>The tests can skip the final approach at either end.</p>')+
      (values.some(n=>typeof n==='string')?'<p>No pin match means a nearby road point is missing. No link means the map could not connect the two ends.</p>':'')+
      '<p>Check actual entrances, access and one-way km. The tests omit turn restrictions and cannot confirm a route.</p>'+
      '<small>'+(gaps?'Surface details cover roads only. ':'Whole km rounded down. ')+
        'Baja Wind calculations. Fuente: INEGI, Red Nacional de Caminos 2026.</small>'+
      (flag?'<small>Separate OpenStreetMap check · '+osm[flag]+'</small>':'')+'</details>';
  }
  function detourNote(p,saved=false){
    if(p.options.road)return '';
    const flag=risk(p);
    const test=roadTest(p);
    if(test){
      const a=p.alternatives[0],gaps=gapTest(p,a,test.limit);
      const ends=PickFit.ends(p,a,layers,sites);
      return surfaceNote(test,flag,saved,p.options.radius,a.km,Planner.surfaceChoices(layers,p.home,a),
        gaps&&{...gaps,roads:Planner.roadValues(layers,p.home,a)},ends,endDetails(p,ends,saved));
    }
    if(!flag)return '';
    const cutoff=(saved?'the original ':'the ')+Planner.roadLimit(p.alternatives[0])+' km cutoff';
    if(flag==='crossing'){
      return '<details class="detour-note"><summary>'+riskLabel[flag]+' · Only the shortcut test found a link.</summary>'+
        '<p>That check allows paths and ignores one-way signs. The stricter map found no connection. '+
        'A missing road or an approximate pin can cause this gap.</p>'+
        '<p>Check the one-way distance between the two entrances against '+cutoff+' before deciding.</p></details>';
    }
    const note=flag==='over'?'Even an optimistic check exceeds '+cutoff+'.':'The drive may be too long.';
    const split=flag==='split'?'Only the optimistic check fits '+cutoff+'. ':'';
    return '<details class="detour-note"><summary>'+riskLabel[flag]+' · '+note+'</summary>'+
      '<p>'+split+'The optimistic check ignores access rules and one-way signs. It skips segments near both pins. '+
      (flag==='split'?'The stricter check leaves out tracks and some crossings, so it can miss a shorter drive.':'')+'</p>'+
      '<p>Missing roads and approximate pins can change the result. Check the one-way distance between actual entrances. '+
      'The wind pick stays unchanged.</p></details>';
  }
  const setupTimes=()=>Array.from({length:9},(_,i)=>'<option value="'+(9+i)+'">'+clock(9+i)+
    (i===0?' or earlier':i===8?' or later':'')+'</option>').join('');
  function roadEditor(p){
    return '<div class="travel road-box" id="roadBox">'+
      '<div class="trial-fields"><label for="roadKm">One-way road km'+
      '<input id="roadKm" type="text" inputmode="numeric" autocomplete="off" placeholder="Unknown" aria-describedby="roadNote roadError"></label>'+
      '<label for="settledBy">Set up by · '+short(leaveDay(p))+
      '<select id="settledBy" aria-describedby="setupHint"><option value="">Unknown</option>'+setupTimes()+'</select></label></div>'+
      '<small id="setupHint">Use the first full hour free at the destination, local time.</small>'+
      '<div id="roadNote" role="status"></div><p id="roadError" role="alert" hidden></p>'+
      roadReport(p)+accessCheck(p.alternatives[0])+
      '<label class="skip-drive"><input type="checkbox" id="skipDrive">Rule out this drive</label></div>';
  }
  function roadCaution(warning){
    const {kind,limit}=warning;
    if(warning.ends){
      const e=warning.ends;
      const range=e.outcome==='unmatched'&&e.missing.every(s=>s.vertex==='outside')?3:1;
      return 'National road map · No match within '+range+' km of '+(e.side==='both'?'either pin.':'the '+e.side+' pin.');
    }
    if(kind==='over')return 'All four map estimates exceed the '+limit+' km wind limit.';
    if(kind==='missing')return 'Incomplete road data. Check both entrances and the one-way distance.';
    if(kind==='surface')return 'Only the tests allowing unpaved roads farther from camp fit the wind limit.';
    if(kind==='radius')return 'Only the wider search around both pins fits. Check the entrances.';
    return 'Both the entrances and the unpaved roads change which estimates fit.';
  }
  function saveRoadNote(warning){
    if(!warning)return '';
    const {kind,limit,shortest,km}=warning;
    if(kind==='over')return '<div id="roadAdvice"><strong>Check the drive before moving</strong>'+
      '<span>Shortest of four map estimates · '+shortest+' km rounded up</span>'+
      '<span>Wind limit · '+limit+' km one way</span></div>'+
      '<button type="button" id="enterRoad" aria-controls="roadKm">Enter road km</button>';
    const [a,b,c,d]=km;
    const line=(label,low,high)=>'<span>'+label+' · '+low+(low===high?'':'–'+high)+' km</span>';
    const details=kind==='surface'?line('Unpaved allowed',c,a)+line('Unpaved near camps only',d,b):
      kind==='radius'?line('1 km pin radius',a,b)+line('3 km pin radius',c,d):
      '<span>'+(a>limit?'Only the wider test allowing unpaved roads fits.':
        'Only the tighter test restricting unpaved roads exceeds the limit.')+'</span>';
    return '<div id="roadAdvice"><strong>'+roadFactors[kind]+'</strong>'+
      '<span>Wind limit · '+limit+' km one way</span>'+details+'</div>'+
      '<button type="button" id="compareRoads" aria-controls="roadNote">Compare roads</button>';
  }
  function savedRoad(p){
    const alt=p.alternatives[0],road=p.options.road;
    if(!road)return '';
    return '<div class="travel road-box'+(alt.misses.some(k=>k==='road'||k==='blocked')?' veto':'')+'">'+
      '<strong>'+(road.blocked?'Drive ruled out · ':'')+(road.km===null?'Road distance unknown':road.km+' km by road · your estimate')+
      '</strong><p>'+limitText(alt,Planner.roadLimit(alt),road.blocked?null:road.km)+'</p></div>';
  }
  function savedTravel(p){
    const best=p.alternatives[0], by=p.options.arrival?.hour;
    if(!best?.firstComfort||(!by&&!p.options.road&&p.kind!=='move'))return '';
    const days=Planner.remaining(p);
    const {lost,net,latest}=Planner.travel(best,days,by||17);
    const hours=n=>n===1?'1 hour':n+' hours';
    const margin=n=>hours(Math.abs(n))+(n<0?' fewer':' more');
    const cutoff=latest===17?'Later days alone meet the hours minimum.':
      'Be set up by '+clock(latest)+' to keep at least '+hours(days)+' of extra comfort.';
    const change=net===0?'No gain over staying':margin(net)+' than staying';
    const line=by?hours(lost)+' missed · '+change:'Extra comfortable hours after travel';
    const text=by?'Full-day gain of '+hours(best.hoursGained)+'. ':
      'By 9 AM, gain '+hours(best.hoursGained)+'. By 5 PM, '+(net===0?'break even':net>0?'gain '+hours(net):'lose '+hours(-net))+'. ';
    return '<div class="travel'+(net<days&&by?' veto':'')+'"><div class="trip-row">'+
      '<span>Set up by · '+short(leaveDay(p))+' at destination</span>'+
      '<strong>'+(by?clock(by)+(by===17?' or later':''):'Time unknown')+'</strong></div>'+
      '<strong>Forecast · '+esc(line)+'</strong><p>'+esc(text+cutoff)+'</p></div>';
  }
  function timing(p){
    const t=Planner.timing(p);
    if(!t)return '';
    const labels={wind:'Falls short',travel:'Too few hours',road:'Drive too far',blocked:'Ruled out',conditional:'Depends on arrival',passes:'Meets tests'};
    const row=(name,low,high,note,chosen)=>
      '<div class="timing-row'+(chosen?' selected':'')+'"><span>'+name+'</span><b>'+
      (low===high?low:low+'–'+high)+' h</b><span>'+note+'</span></div>';
    const option=(index,choice)=>row('Leave '+short(p.dates[index]),choice.low,choice.high,
      labels[choice.status],p.kind==='move'&&Planner.departure(p)===index);
    return '<div class="timing"><strong>Comfortable hours · '+short(p.dates[0])+' – '+short(p.dates.at(-1))+'</strong>'+
      '<small>Same destination · '+esc(p.alternatives[0].name)+(p.options.road?.km?' · '+p.options.road.km+' km by road':'')+'</small>'+
      row('Stay throughout',t.stay,t.stay,'No drive',p.kind==='stay')+option(0,t.leave)+option(1,t.wait)+
      (t.selected?option(Planner.departure(p),t.selected):'')+
      '<small>'+(p.options.arrival?'Trips assume setup by '+clock(p.options.arrival.hour)+'.':
        'Ranges cover setup from 9 AM to 5 PM.')+' Earlier days count at your current camp. Each trip must also pass the wind tests.</small></div>';
  }
  function agreementMap(p,check){
    const test=samePins(p.home,p.alternatives[0])&&Planner.agreementRoad(layers,p,check);
    if(!test)return {flag:'',text:''};
    const {primary,wider}=test;
    const gaps=gapTest(p,p.alternatives[0],test.limit);
    const warning=gaps?.states.includes('gap')?'A road test exceeds the shared limit with both approaches included.':
      gaps?.states.includes('rounded')?'A road test exceeds the shared limit before rounding.':'';
    const varies=primary.kind!==wider.kind;
    const warnings={over:'Road tests exceed this limit',surface:'Check the unpaved sections',
      edge:'At the limit · Check exact km',incomplete:'Road distance uncertain'};
    const note=varies?'Check the entrances · Road tests differ':
      primary.earlierOnly?'Stricter road test exceeds the earlier limit':warnings[primary.kind];
    const flag=warning||note?'<span class="map-caution">'+(warning||note)+'</span>':'';
    const explain=r=>({
      over:'Even with unpaved roads allowed, the test is '+r.broad+' km.',
      surface:'Allowing unpaved roads gives '+r.broad+' km. Limiting them to the approaches gives '+r.limited+' km, over the limit.',
      edge:gaps?'A test reaches the limit when rounded up. Check the actual distance.':
        'A test rounds down to the wind limit. The measured map distance may exceed it.',
      incomplete:'One or both distances are unavailable.',
      below:'Both road tests are below the wind limit.'
    })[r.kind]+(r.earlierOnly?' The stricter test exceeds only the previous forecast’s limit.':'');
    const text='<div class="repeat-road"><strong>Road checks against both forecasts</strong>'+
      (warning?'<p>'+warning+'</p>':'')+
      '<p>1 km around each pin · '+explain(primary)+'</p>'+
      (varies||wider.earlierOnly!==primary.earlierOnly?'<p>3 km around each pin · '+explain(wider)+'</p>':'')+
      '<small>'+(gaps?'Totals include straight lines to the road and round up.':'The map can skip the final approach.')+
      ' Check entrances and enter actual road km above. Fuente: INEGI, Red Nacional de Caminos 2026.</small></div>';
    return {flag,text};
  }
  function sharedTimes(p,earlier){
    const match=SharedHours.compare(p,outlook,earlier);
    if(!match)return '';
    const rows=match.early.rows;
    const count=key=>rows.reduce((n,r)=>n+r.current[key].length,0);
    const gained=count('added'),lost=count('lost');
    const same=rows.reduce((n,r)=>n+r.same.length,0);
    const overlap=!same?'None of the current gains appeared in the previous forecast.':
      gained===1?'The previous forecast also showed this hour.':
      'The previous forecast also showed '+(same===gained?'all '+same:same+' of '+gained)+' hours.';
    const unknown=match.early.hour!==match.late.hour;
    const spans=rows.map(({date,same})=>{
      if(!same.length)return '';
      const times=SharedHours.group(same).map(({start,end})=>
        '<span>'+clock(start)+'–'+clock(end)+'</span>').join(', ');
      return '<dt>'+short(date)+'</dt><dd>'+times+'</dd>';
    }).join('');
    return '<div class="shared-hours"><strong>Comfortable only if you move</strong>'+
      (unknown?'<small>Assumes 9 AM setup on '+short(rows[0].date)+'. Later setup removes earlier hours that day.</small>':'')+
      '<p>'+overlap+'</p>'+
      (spans?'<dl>'+spans+'</dl>':'')+
      (same?'<small>Local time at each camp · 80+ away and below 80 at home in both runs.</small>':'')+
      '<p>Current · '+gained+' h gained − '+lost+' h lost = '+(gained-lost)+' h net</p></div>';
  }
  function previousCheck(p){
    const earlier=layers.previousIssue;
    if(p.kind!=='move'||!earlier||outlook.warning||Date.parse(earlier.init)!==outlook.init-12*3600000)return '';
    const ends=[byId(p.home.id),byId(p.target)];
    const model=Wind.build(earlier,ends,Date.parse(earlier.fetched),outlook.prefs);
    const check=Planner.driveAgreement(p,outlook,model);
    if(!check)return '';
    const {previous,current,shared,distanceMiss,setupMiss}=check;
    const map=agreementMap(p,check);
    const alt=p.alternatives[0],by=p.options.arrival?.hour;
    const changed=distanceMiss||setupMiss;
    const headline=!shared?'This drive fell short in the previous forecast':
      changed?'Earlier forecast · '+[distanceMiss?(shared.km===null?'Direct distance only':shared.km+' km limit'):'',
        setupMiss?'Set up by '+clock(shared.setup):''].filter(Boolean).join(' · '):
      (shared.km===null?'Both pass at direct distance':'Both forecasts · Wind-based drive limit '+shared.km+' km')+
        (shared.setup<17?' · Set up by '+clock(shared.setup):'');
    const sign=n=>n>0?'+':n<0?'−':'';
    const signed=n=>sign(n)+Math.abs(n);
    const range=r=>signed(r.low)+(r.low===r.high?'':' to '+signed(r.high));
    const limit=r=>r.miss?'—':r.km===null?'Direct only':r.km+' km';
    const setup=r=>r.miss?'—':r.setup===17?'Any time':clock(r.setup);
    const row=(label,value)=>'<tr><th scope="row">'+label+'</th><td>'+
      value(previous)+'</td><td>'+value(current)+'</td></tr>';
    const stamp=t=>new Date(t).toLocaleDateString('en-US',{month:'short',day:'numeric',timeZone:'UTC'})+
      ' '+new Date(t).toISOString().slice(11,16);
    const run=(label,m)=>'<tr><th scope="row">'+label+'</th><td>'+stamp(m.init)+'</td><td>'+stamp(m.fetched)+'</td></tr>';
    return '<details class="repeat-check"><summary><span class="wind-limit">'+headline+'</span>'+map.flag+'</summary>'+
      (shared&&!changed?'<small>Both forecasts use one model. They can agree and still miss local wind.</small>':'')+
      '<p>'+esc(alt.name)+' versus staying · '+span(p)+' · '+
      (p.options.road?.km?p.options.road.km+' km by road':'direct distance')+' · '+
      (by?(by===17?'setup at 5 PM or later':'setup by '+clock(by)):'setup time unknown')+'</p>'+
      '<table class="drive-limits" aria-label="Gains and travel limits for the same drive">'+
      '<thead><tr><th scope="col">Forecast</th><th scope="col">Previous</th><th scope="col">Current</th></tr></thead><tbody>'+
      row('Net hours',range)+row('Daytime gain',r=>Math.abs(r.gain)<.05?'0.0':sign(r.gain)+Math.abs(r.gain).toFixed(1))+
      row('Road limit',limit)+row('Set up by',setup)+'</tbody></table>'+
      (previous.miss?'<p>Earlier result · '+esc(reasons[previous.miss])+'</p>':
        changed?'<p>Your '+(distanceMiss&&setupMiss?'distance and setup time exceed':distanceMiss?'distance exceeds':
          'setup time exceeds')+' the earlier '+(distanceMiss&&setupMiss?'limits':'limit')+'.</p>':'')+
      sharedTimes(p,model)+map.text+
      '<small>Net hours subtract comfortable hours lost by moving. '+
      (previous.low!==previous.high||current.low!==current.high?
        'Ranges show late (5 PM) and early (9 AM) setup. ':'')+
      'Setup uses destination time on '+short(leaveDay(p))+'.</small>'+
      '<small>Road limits use the wind gain. '+(map.text?'':'Check the actual one-way distance. ')+
      (shared&&shared.km===null?'No whole-kilometre entry fits both runs. ':'')+
      (shared&&!changed?'':'Both forecasts use one model. ')+
      'Only the current run decides this preview.</small>'+
      '<table aria-label="Forecast times in UTC"><thead><tr><th>UTC</th><th>Model start</th><th>Retrieved</th></tr></thead>'+
      '<tbody>'+run('Previous',model)+run('Current',outlook)+'</tbody></table></details>';
  }
  function windReferences(p,snapshot){
    const km=snapshot.windTest.km;
    const init=p===snapshot&&!p.version?outlook.init:snapshot.init;
    const now=Date.now(),ref=Planner.stationPair(p,sites,stations,asof,now,init,outlook);
    const keys=ref?[...new Set([p.home.id,p.target].map(id=>byId(id).nearest_recent))]:[];
    const reports=keys.map(key=>StationTime.read(stations[key],asof,now));
    if(!ref||reports.some(r=>r.report===undefined))return km.every(Number.isFinite)?'<small>Model points are '+km[0].toFixed(1)+
      ' km from the starting pin and '+km[1].toFixed(1)+' km from the destination pin.</small>':'';
    const label=ref.shared?'Same station for both camps. It can’t tell which was calmer.':
      ref.sharedGrid?'The two stations share one forecast point.':
      !ref.match?'Station forecast points unavailable for this comparison.':
      ref.match.every(Boolean)?'Each station shares its camp’s forecast point. Exposure can still differ.':
      ref.match[0]?'Only the starting station shares its camp’s forecast point.':
      ref.match[1]?'Only the destination station shares its camp’s forecast point.':
      'Neither station shares its camp’s forecast point.';
    const distances=(title,values)=>'<tr><th scope="row">'+title+'</th>'+
      values.map(k=>'<td>'+(k<.05?'&lt;0.1':k.toFixed(1))+'&nbsp;km</td>').join('')+'</tr>';
    const ages=keys.map(key=>'<td'+(ref.shared?' colspan="2"':'')+'>'+stationTag(key,now)+'</td>').join('');
    const gap=StationTime.interval(reports);
    const time=t=>{
      const iso=new Date(t).toISOString();
      return '<time datetime="'+iso+'">'+iso.slice(0,19).replace('T',' ')+'</time>';
    };
    const times=reports.map((r,i)=>'<small><b>'+(ref.shared?'Both camps':i?'Destination':'Start')+
      '</b> Reported '+time(r.report)+'<br>Received '+time(r.receipt)+'</small>').join('');
    return '<div class="wind-references"><strong>'+label+'</strong>'+
      '<table aria-label="Distances from the camp pins and station report ages"><thead><tr><th scope="col">From pin</th>'+
      '<th scope="col">Start</th><th scope="col">Destination</th></tr></thead><tbody>'+
      (km.every(Number.isFinite)?distances('IFS point',km):'')+distances('Station',ref.km)+
      '<tr class="report-age"><th scope="row">Report age</th>'+ages+'</tr></tbody></table>'+
      '<details class="report-times"><summary>Report times · '+(gap||'UTC')+'</summary>'+
      (gap?'<small>All times UTC.'+(reports[0].report===reports[1].report?'':
        ' Earlier reading at the '+(reports[0].report<reports[1].report?'starting':'destination')+' station.')+'</small>':'')+times+
      '<small>Layer checked '+time(ref.checked)+'. Reports are marked archived at 24 hours.</small></details>'+
      '<small>Nearest stations in this atlas. Reports don’t change scores.</small></div>';
  }
  function windTest(p,snapshot,latest=false,by=p.options.arrival?.hour){
    const t=snapshot.windTest;
    if(!Planner.readableTest(p,t))return '';
    const limits=Planner.windDeadlines(p,t,snapshot.windSetup,by);
    const roads=Planner.windRoads(p,snapshot,by);
    const reasons=Object.values(roads||{});
    const capped=reasons.some(x=>x.reason==='road');
    const timed=limits&&Object.values(limits).some(h=>h<17);
    const shared=timed&&Object.keys(limits).length===4?Math.min(...Object.values(limits)):null;
    const labels={passes:'Meets tests',conditional:'Depends on arrival',travel:'Too few hours after travel',
      'already-comfortable':'Daytime already 80+ here',destination:'Destination below 60',daytime:'Daytime gain too small',
      general:'General gain too small',hours:'Too few extra hours',consistency:'Too few better days',
      'worse-day':'One day gets worse'};
    const fallsShort=r=>!['passes','conditional'].includes(r.result);
    const examples=[t.calmer,t.windier,...(t.split?[t.split]:[])];
    const heading=shared&&(!by||by<=shared)?'Set up by '+clock(shared)+' to pass every example.':
      examples.every(fallsShort)&&capped?'Every example falls short. A shorter drive could help.':
      reasons.length===3&&reasons.every(x=>['floor','backtrack','direct'].includes(x.reason))?
        'All three wind changes rule out this move at any road distance.':
      examples.every(fallsShort)?'The move falls short in every example.':
      t.split&&fallsShort(t.split)?'The move falls short with a 1 mph change at each camp.':
      fallsShort(t.calmer)&&fallsShort(t.windier)?'Only the change at both camps leaves a possible move.':
      fallsShort(t.calmer)?'The move falls short if it’s 2 mph calmer here.':
      fallsShort(t.windier)?'The move falls short if it’s 2 mph windier there.':
      examples.some(r=>r.result==='conditional')?'The outcome depends on arrival time.':
      'The move still qualifies in every example.';
    const signed=n=>n>0?'+'+n:n<0?'−'+(-n):'0';
    let mapped=false;
    const preview=snapshot===p&&!p.version&&!p.options.road&&p.windLimits;
    function previewRoad(key){
      const km=preview?.[key];
      if(!Number.isSafeInteger(km))return '';
      const map=gapTest(p,p.alternatives[0],km);
      if(!map||map.result==='within')return '';
      mapped=true;
      const message=map.result==='over'?'All four over '+km+'&nbsp;km':
        map.result==='missing'?'Map incomplete':roadFactors[Planner.roadFactor(map)]+' · '+km+'&nbsp;km max';
      return '<span class="wind-map caution">'+message+'</span>';
    }
    function roadStatus(d){
      if(d.reason==='road'){
        const map=gapTest(p,p.alternatives[0],d.km);
        if(map)mapped=true;
        const label={over:'Over on map',within:'Within on map',mixed:roadFactors[Planner.roadFactor(map)],missing:'Map incomplete'};
        return 'Drive too long<b class="wind-cap">'+d.km+' km max</b>'+
          (!by&&d.by<17?'<b class="wind-cap">By '+clock(d.by)+'</b>':'')+
          (map?'<span class="wind-map">'+label[map.result]+'</span>':'');
      }
      if(d.reason==='also')return 'Too far. '+labels[d.other];
      return {floor:'Daytime gain under 15',backtrack:'Backtracking needs 20 points',
        direct:'Too far even in a straight line',whole:'No whole km fits',
        setup:'Too far and setup too late'}[d.reason];
    }
    const row=(label,key)=>{
      const r=t[key],last=limits?.[key];
      const deadline=last<17?'<b class="wind-by">'+(r.result==='travel'?'Needed by ':'By ')+clock(last)+'</b>':'';
      const status=roads?.[key]?roadStatus(roads[key]):deadline&&r.result==='conditional'?'':labels[r.result];
      return '<tr><th scope="row">'+label+'</th><td>'+signed(r.low)+
        (r.high!==r.low?' to '+signed(r.high):'')+'&nbsp;h</td><td>'+
        status+deadline+previewRoad(key)+'</td></tr>';
    };
    const rows=row(latest?'Latest forecast':'Forecast','forecast')+row('2 mph calmer here','calmer')+row('2 mph windier there','windier')+
      (t.split?row('1 mph calmer here,<br>1 mph windier there','split'):'');
    return '<details class="wind-test"><summary>What if the wind forecast is off?<span>'+
      (preview&&mapped?'At direct distance · ':'')+heading+'</span></summary>'+
      '<p>Each change applies to wind and gusts every hour from the travel date onward.'+
      (preview&&mapped?' When a move passes at direct distance, compare the road estimates with that row’s limit.':'')+'</p>'+
      '<table class="wind-scenarios" aria-label="Wind scenarios for this move"><thead><tr><th>Scenario</th><th>Move − stay</th><th>'+
      (preview&&mapped?'Direct test':'Move test')+'</th></tr></thead><tbody>'+
      rows+'</tbody></table>'+
      (reasons.length?'<p>A move needs a Daytime gain of '+(p.alternatives[0].backtrack?'20 points when backtracking':'15 points')+
        ' plus 1 per 20 km.'+(capped?' Check the actual one-way drive against the limit.':'')+'</p>':'')+
      (mapped?'<small>Four map tests include straight lines from pins to roads. Check access separately. Your entry still decides. Fuente: INEGI, Red Nacional de Caminos 2026.</small>':'')+
      (timed||reasons.some(x=>!by&&x.by<17)?'<p>Setup deadlines are local to the destination on '+short(leaveDay(p))+
        '. After a cutoff, that row gains fewer than '+Planner.remaining(p)+' hours.</p>':'')+
      '<p>Positive hours favor moving. Negative hours favor staying. '+(by?'Setup by '+clock(by)+'.':
        'Ranges show late (5 PM) to early (9 AM) setup.')+' All move tests still apply.</p>'+
      windReferences(p,snapshot)+
      '<small>Local shelter can differ from the regional forecast. These examples don’t estimate the odds or change your plan.</small></details>';
  }
  function daylight(p){
    const rows=Planner.daylight(p,outlook),cutoff=Wind.comfortCutoff;
    if(!rows)return '';
    const empty=rows.filter(r=>!r.comfortable&&r.scores.some(s=>s!==null)).length;
    const note=empty===rows.length?'No hours reach 80':empty===1?'1 day with no hours at 80+':
      empty?empty+' days with no hours at 80+':'';
    const move=p.kind==='move',unknown=rows.find(r=>r.unknown);
    const location=move?esc(Planner.destination(p).name):esc(p.home.name);
    const where=move&&p.options.wait?beforeTrip(p)+' at '+esc(p.home.name)+', then '+location:location;
    const travel=unknown?'* Setup unknown on '+short(unknown.date)+'. That row shows all possible hours before travel losses.':
      move&&p.options.arrival?.hour>9?'Dashes exclude time before setup.':'';
    function row(r){
      const cells=r.scores.map((s,i)=>{
        const label=s===null?'Before setup':s<cutoff?'Below 80':'Comfortable';
        const style=s===null?'away':s>=cutoff?'good':!r.comfortable?'low':'';
        return '<span class="'+style+'" title="'+clock(9+i)+' · '+label+'">'+
          '<span class="reader">'+clock(9+i)+' · </span>'+(s===null?'—':Wind.hourLabel(s))+'</span>';
      }).join('');
      const run=r.longest;
      const stretch=run?clock(run.start)+' – '+clock(run.end):r.scores.every(s=>s===null)?'No time left':'None at 80+';
      return '<div class="day-row"><b>'+short(r.date)+'</b>'+cells+
        '<span class="stretch">'+stretch+(r.unknown?'*':'')+'</span></div>';
    }
    return '<details class="day-chart"'+(empty?' open':'')+'><summary>Daytime by hour'+
      (note?' <span>'+note+'</span>':'')+'</summary><small>'+where+' · 9 AM to 5 PM local</small>'+
      '<div class="day-row scale" aria-hidden="true"><b>Start</b>'+
      rows[0].scores.map((_,i)=>'<span>'+(clock(9+i).split(' ')[0])+'</span>').join('')+
      '<span class="stretch">Longest at 80+</span></div>'+rows.map(row).join('')+
      '<small>Bold scores reach 80. Times show the longest stretch at 80+ each day. '+travel+'</small></details>';
  }
  function outingStarts(original,current){
    if(!original)return '';
    const views=[2,3,4].map(n=>SetupRange.outingUpdate(original,current,n));
    if(!views.every(Boolean))return '';
    function times(hours){
      const ranges=[];
      for(const h of hours){
        const last=ranges.at(-1);
        if(last&&last[1]===h-1)last[1]=h;
        else ranges.push([h,h]);
      }
      return ranges.map(([a,b])=>{
        const left=a<12&&b>=12?clock(a):String(a%12||12);
        return a===b?clock(a):left+'–<wbr>'+clock(b);
      }).join('<br>')||'None';
    }
    function panel(rows,i){
      const prior=rows.filter(r=>r.saved.length).length;
      const common=rows.filter(r=>r.shared.length).length;
      const summary=!prior?'No starts in the saved forecast for these hours.':
        !common?'None of the saved starts still work.':
        prior===1?'Both forecasts share a start on the original day.':
        'A start still works on '+common+' of '+prior+' days in your saved forecast.';
      const body=rows.map(({date,saved,latest,shared,state})=>{
        const label=shared.length?'Both '+clock(shared[0]):
          ({shift:'Shifted',lost:'Lost',added:'New',none:''})[state];
        const later=state==='later'?'<span class="later-start">Later</span>':'';
        return '<tr><th scope="row">'+short(date)+later+'<span>'+label+'</span></th>'+
          '<td>'+times(saved)+'</td><td class="'+(shared.length||state==='added'?'more':
          state==='none'?'':'less')+'">'+times(latest)+'</td></tr>';
      }).join('');
      return '<div data-duration="'+(i+2)+'"'+(i===1?'':' hidden')+'>'+summary+
        '<table aria-label="'+(i+2)+'-hour outing starts at the destination">'+
        '<thead><tr><th scope="col">Local</th><th scope="col">Saved</th><th scope="col">Latest</th></tr></thead>'+
        '<tbody>'+body+'</tbody></table></div>';
    }
    const first=current.rows[0].move.from;
    return '<section class="outing-update"><label>Starts at destination'+
      '<select aria-label="Outing length"><option value="2">2 hours</option>'+
      '<option value="3" selected>3 hours</option><option value="4">4 hours</option></select></label>'+
      '<small>'+(first===17?'No daytime hours left after setup on day one.':
        'Both assume '+(current.unknown?'the earliest setup at ':'you’re ready at ')+clock(first)+' on day one.')+
      '</small>'+views.map(panel).join('')+
      '<small>Start on any whole hour in a range. “Both” marks the first start shared by two runs of the same model. Local wind can differ.</small></section>';
  }
  function showDuration(select){
    for(const view of select.closest('.outing-update').querySelectorAll('[data-duration]'))
      view.hidden=view.dataset.duration!==select.value;
  }
  body.addEventListener('change',event=>{
    if(event.target.matches('.outing-update select'))showDuration(event.target);
  });
  function outingDays(result,original=null){
    const view=SetupRange.outingDays(result);
    if(!view)return '';
    const {stay,move,date,length}=view;
    const choices=move.filter((m,i)=>!i||[12,15,17].includes(m.hour));
    const time=h=>h===12?'noon':clock(h);
    const row=(label,r)=>'<tr><th scope="row">'+label+'</th>'+r.days.map((days,i)=>{
      const effect=days>stay.days[i]?'more':days<stay.days[i]?'less':'';
      return '<td class="'+effect+'">'+days+'</td>';
    }).join('')+'</tr>';
    const example=choices.find(r=>r.hour===12)??choices[0];
    const extra=example.hours-stay.hours;
    const split=example.split[1];
    const label='If you’re ready at '+time(example.hour)+', ';
    const note=extra>0&&example.days[1]<=stay.days[1]?
      label+'moving adds '+extra+' hour'+(extra===1?'':'s')+' but '+
        (example.days[1]===stay.days[1]?'gives you no extra days':'leaves fewer days')+
        ' with 3 hours in a row.':
      split?label+'the other camp has '+split+(split===1?' day':' days')+
        ' with at least 3 comfortable hours but no 3-hour stretch.':'';
    return '<details class="outing-days"><summary>Days with time outside</summary>'+
      '<div>Count days with at least 2, 3 or 4 hours in a row scoring 80+.</div>'+
      '<table aria-label="Days with consecutive comfortable hours">'+
      '<thead><tr><th scope="col">Out of '+length+' days</th><th scope="col">2 h</th>'+
      '<th scope="col">3 h</th><th scope="col">4 h</th></tr></thead><tbody>'+
      row('Stay',stay)+choices.map(r=>row('Move · '+time(r.hour),r)).join('')+
      '</tbody></table>'+(note?'<div class="outing-note">'+note+'</div>':'')+
      '<small>Move times show the first free hour at the other camp on '+short(date)+
      ', local time. Wind can vary within an hour.</small>'+outingStarts(original,result)+'</details>';
  }
  function outdoorTable(result,updated=false,original=null,gains=''){
    if(!result)return '';
    const {rows,stay,low,high,unknown}=result;
    const count=(n,max=n)=>(n===max?n:n+'–'+max)+(n===max&&n===1?' day':' days');
    const option=(value,label)=>'<label><input type="radio" name="'+(updated?'checkHourView':'hourView')+
      '" value="'+value+'"'+(value==='stretches'?' checked':'')+'>'+label+'</label>';
    const controls='<fieldset class="hour-switch"><legend>Compare comfortable hours</legend>'+
      option('stretches','Stretches')+option('starts','2h starts')+
      (!updated?option('totals','Totals'):gains?option('totals','Gains'):'')+'</fieldset>';
    const starts=slots=>Wind.twoHourStarts(slots).map(({first,last})=>{
      const left=first<12&&last>=12?clock(first):String(first%12||12);
      return (first===last?'':left+(last===first+1?' or ':'–'))+clock(last);
    }).join('<br>');
    let changed=false,earliest=false;
    const cell=({from,slots,longest},early,prior)=>{
      const text=longest?clock(longest.start)+'–'+clock(longest.end)+(early?'*':''):
        from>=17?'No time left':'None at 80+';
      const times=starts(slots);
      // Compare like hours even when setup has changed or departure day is underway.
      const old=prior?starts(prior.slots.filter(h=>h>=from)):times;
      const label=value=>value?value+(early?'*':''):'None';
      const saved=old!==times?'<span class="prior-starts">Saved <span>'+label(old)+'</span></span>':'';
      if(saved)changed=true;
      if(early&&(times||old))earliest=true;
      const bars=Array.from({length:8},(_,i)=>{
        const h=i+9,good=slots.includes(h),away=h<from;
        return '<i class="'+(away?'away':good?'good':'')+'" title="'+clock(h)+' · '+
          (away?'Unavailable':good?'Comfortable':'Below 80')+'"></i>';
      }).join('');
      return '<td><span class="show-stretch">'+text+'<span class="hour-strip" aria-hidden="true">'+bars+'</span></span>'+
        '<span class="show-starts'+(times?'':' no-start')+'"><span class="start-now">'+label(times)+'</span>'+saved+'</span></td>';
    };
    const body=rows.map((r,i)=>{
      const before=original?.rows[i];
      return '<tr><th scope="row">'+short(r.date)+'</th>'+cell(r.stay,false,before?.stay)+
        cell(r.move,i===0&&unknown,before?.move)+'</tr>';
    }).join('');
    return controls+'<div class="outdoor-table"><strong><span class="show-stretch">Days with 2+ hours in a row</span>'+
      '<span class="show-starts">When to start two hours outside</span></strong>'+
      '<table aria-label="Forecast time outside by local date"><thead><tr><th scope="col">Local</th>'+
      '<th scope="col">Stay · '+count(stay)+'</th><th scope="col">Move · '+count(low,high)+'</th></tr></thead><tbody>'+
      body+
      '</tbody></table><small><span class="show-stretch">Each bar is one hour from 9 AM to 5 PM local time. Teal hours score 80+. Times show the longest stretch.'+
      (rows[0].stay.from>9||rows[0].move.from>9?' Dashes mark elapsed or travel time.':'')+
      (unknown&&rows[0].move.longest?' * Earliest setup shown. Later setup can shorten or erase this stretch.':'')+'</span>'+
      '<span class="show-starts">Start on any whole hour through the last shown. Both hours score 80+.'+
      (changed?' Changes use the same hours after setup in both forecasts.':'')+
      (earliest?' * Earliest setup shown. Later setup can limit your options.':'')+'</span>'+
      ' Wind can vary within an hour.</small></div>'+outingDays(result,original)+gains;
  }
  function updatedOutdoors(p,r,hour){
    const result=Planner.outdoorTime(p,hour,r);
    const original=result&&r.init>p.init?Planner.outdoorTime(p,hour):null;
    return result?'<details class="updated-outdoors"><summary>Time outside · '+
      (r.trial?.same?'Trial':'Latest')+'</summary>'+outdoorTable(result,true,original,updatedGains(p,r,hour))+'</details>':'';
  }
  function tradeGrid(rows,first=9,inspect=false){
    const header=rows[0].cells.map((_,i)=>'<th scope="col" aria-label="'+clock(9+i)+'">'+
      ((i+8)%12+1)+'</th>').join('');
    const row=(index,cells,prior,setup)=>'<tr><th scope="row">'+short(rows[index].date)+
      (setup?'<span>'+clock(setup)+' setup</span>':'')+'</th>'+cells.map((v,i)=>{
        const label=x=>x>0?'Move only':x<0?'Stay only':'No change';
        const revised=prior&&prior[i]!==v;
        const tip=clock(9+i)+' · '+label(v)+(revised?' · Saved forecast · '+label(prior[i]):'');
        const sign=v>0?'+':v<0?'−':'·';
        const text=inspect?'<button type="button" data-day="'+index+'" data-hour="'+(9+i)+
          '" data-setup="'+(setup||first)+'" aria-pressed="false" aria-controls="gainDetail" tabindex="'+
          (!index&&!i&&(!setup||setup===first)?0:-1)+'" aria-label="'+short(rows[index].date)+' · '+
          (setup?clock(setup)+' setup · ':'')+tip+'">'+sign+'</button>':sign;
        return '<td title="'+tip+'"'+(inspect?'':' aria-label="'+tip+'"')+' class="'+
          (v>0?'added':v<0?'lost':'')+(revised?' revised':'')+'">'+text+'</td>';
      }).join('')+'</tr>';
    return '<table aria-label="Comfortable hours gained or lost by moving"><thead><tr><th scope="col">Start</th>'+
      header+'</tr></thead><tbody>'+rows.map((r,i)=>r.late?
        row(i,r.cells,r.prior,first)+row(i,r.late,r.priorLate,17):row(i,r.cells,r.prior)).join('')+
      '</tbody></table>';
  }
  function inspectGains(p,r){
    const panel=$('gainDetail');
    if(!panel)return;
    const grid=panel.previousElementSibling;
    const buttons=Array.from(grid.querySelectorAll('button[data-hour]'));
    function show(button){
      checkClock();
      if(!button.isConnected||!panel.isConnected)return;
      const {day,hour,setup}=button.dataset;
      const detail=Planner.gainDetail(p,r,Number(setup),Number(day),Number(hour));
      for(const b of buttons){
        b.setAttribute('aria-pressed',String(b===button));
        b.tabIndex=b===button?0:-1;
      }
      if(!detail){panel.textContent='Hour unavailable. Check the drive again.';return}
      const {date,sides,updated}=detail;
      const verdict=key=>{
        const [a,b]=sides;
        if(a[key]&&b[key])return 'Both comfortable';
        if(a[key]||b[key])return a[key]?'Stay only':'Move only';
        if(sides.every(s=>s.status==='available'))return 'Neither comfortable';
        return sides.some(s=>s.status==='available')?'No comfortable option':'No time available';
      };
      const current=verdict('good'),old=verdict('prior');
      const side=(s,i)=>{
        const name='<span class="gain-side">'+(i?'Move':'Stay')+'</span>';
        if(s.status!=='available')return name+'<span class="gain-skip">'+
          (s.status==='elapsed'?'Past or underway':'Travel or setup')+'</span>';
        return name+'<span class="'+(s.good?'gain-pass':'gain-low')+'">'+Wind.hourLabel(s.score)+'</span>'+
          '<span>'+s.speed.toFixed(1)+'</span><span>'+s.gust.toFixed(1)+'</span>';
      };
      const title=short(date)+' · '+clock(detail.hour)+'–'+clock(detail.hour+1);
      panel.innerHTML='<strong>'+title+'</strong><div>'+current+
        (updated?(old===current?' · Unchanged':'<br>Saved forecast · '+old):'')+'</div>'+
        '<div class="gain-values"><span></span><span>Score</span><span>Wind</span><span>Gust</span>'+
        sides.map(side).join('')+'</div><small>Wind and gust in mph · Comfortable at 80+'+
        (!Number(day)?'<br>Setup by '+clock(detail.setup)+' at the destination':'')+'</small>';
      if(panel.getBoundingClientRect().bottom>modal.getBoundingClientRect().bottom)
        panel.scrollIntoView({block:'nearest'});
    }
    grid.onclick=e=>{
      const button=e.target.closest('button[data-hour]');
      if(button)show(button);
    };
    grid.onkeydown=e=>{
      const index=buttons.indexOf(e.target);
      if(index<0)return;
      const step={ArrowRight:1,ArrowLeft:-1,ArrowUp:-8,ArrowDown:8}[e.key];
      if(!step)return;
      e.preventDefault();
      const next=buttons[index+step];
      if(next){next.focus();show(next)}
    };
  }
  function updatedGains(p,r,hour){
    const early=Planner.gainHours(p,r,hour??r.first[1]);
    if(!early)return '';
    const late=hour===undefined&&early.hour<17?Planner.gainHours(p,r,17):null;
    const rows=early.rows.map(row=>({...row}));
    const changed=(a,b)=>a.cells.join()!==b.cells.join()||a.prior.join()!==b.prior.join();
    const both=late&&changed(rows[0],late.rows[0]);
    if(both)Object.assign(rows[0],{late:late.rows[0].cells,priorLate:late.rows[0].prior});
    const revised=[early,late].some(s=>s?.rows.some(row=>row.cells.join()!==row.prior.join()));
    const summary=g=>{
      const times=both?clock(g.hour)+' setup · ':'';
      const held=g.original?g.kept+' of '+g.original+' extra '+(g.original===1?'hour':'hours')+
        ' still '+(g.kept===1?'favors':'favor')+' moving.':'The saved forecast showed no extra hours.';
      const fresh=g.added-g.kept;
      const update=r.init>p.init?'<div>'+held+(fresh?' '+fresh+' new.':'')+'</div>':'';
      const net=g.added-g.lost,block=g.longest;
      const left=block?net-(block.end-block.start):0;
      const risk=block&&net>=r.required&&left<r.required?
        '<div class="spell-note">Without '+short(block.date)+' · '+clock(block.start)+'–'+clock(block.end)+
        ', the net gain is '+left+' h. Need '+r.required+' h.</div>':'';
      return '<div class="gain-count"><strong>'+times+(net>0?'+':'')+net+' h net</strong>'+update+risk+'</div>';
    };
    return '<div class="hour-totals tradeoffs gain-hours">'+summary(early)+(both?summary(late):'')+
      '<div><b>+ Move only</b> &nbsp; <b>− Stay only</b></div>'+tradeGrid(rows,early.hour,true)+
      '<div id="gainDetail" role="status">Select an hour to see scores, wind and gusts.</div>'+
      '<small>9 AM to 5 PM local at each camp. Dots mean no difference.'+
      (revised?' Outlined hours changed since the saved forecast.':'')+
      (r.init>p.init?' Both forecasts use the same setup and hours still ahead.':'')+
      (both?' The first two rows are alternatives for the same date.':'')+'</small></div>';
  }
  function tradeoffs(p){
    const result=Planner.hourTradeoffs(p);
    if(!result)return '';
    const {rows,early,late}=result;
    if(!early.added&&!late.lost)return '<p>The same hours are comfortable either way.</p>';
    const range=(lo,hi)=>(lo===hi?lo:lo+'–'+hi)+' h';
    return '<div class="tradeoffs"><strong>Which hours change?</strong>'+
      '<div><b>+ Move only</b> '+range(late.added,early.added)+' · <b>− Stay only</b> '+
      range(early.lost,late.lost)+'</div>'+tradeGrid(rows)+
      '<small>Compare 9 AM to 5 PM on each camp’s local clock. Dots mean no change.'+
      (rows[0].late?' The first two rows show different setup times for the same day. Use just one.':'')+
      '</small></div>';
  }
  // The summary covers on-time setup. Keep late outcomes in the expanded comparison.
  function hourComparison(p,warning,result){
    const {all,low,high,stay,cutoff}=result;
    const {rows,earlyLead,lateLead}=all;
    const range=(a,b)=>a===b?String(a):a+'–'+b;
    const delta=n=>n>0?'+'+n:n<0?'−'+(-n):'0';
    const gain=(a,b)=>a===b?delta(a):delta(a)+' to '+delta(b);
    const unit=n=>Math.abs(n)===1?'hour':'hours';
    const a=low-stay,b=high-stay;
    const line=a===b?a===0?'Same comfortable time either way':
      'Moving '+(a>0?'adds ':'costs ')+Math.abs(a)+' comfortable '+unit(a):
      a>=0?'Moving adds '+range(a,b)+' comfortable hours':'Moving · '+gain(a,b)+' comfortable hours';
    const lead=!earlyLead?'Moving never holds a lead through the last day.':
      !lateLead?'Only some setup times leave a gain at the end.':
      earlyLead===lateLead?'From '+short(earlyLead)+', moving is ahead at every day’s end.':
      'Moving stays ahead from '+short(earlyLead)+' with early setup or '+short(lateLead)+' with late setup.';
    const note=p.options.arrival?'Setup by '+clock(p.options.arrival.hour)+' local time.':
      all.low===high?'Setup time makes no difference here.':'The low end assumes setup at 5 PM and the high end at 9 AM.';
    const title=cutoff?'By '+clock(cutoff):p.options.wait?'From the drive on '+short(leaveDay(p)):'After setup';
    const outdoors=outdoorTable(Planner.outdoorTime(p));
    const first=SetupRange.arrivalRange(p,result);
    const firstLine=first?'<span class="travel-first'+(first.high<0?' loss':'')+'">Travel day · '+
      short(first.date)+' · '+gain(first.low,first.high)+' h vs. staying</span>':'';
    return '<details class="hour-balance'+(warning?' long-drive':p.kind==='move'?'':' missed')+'"><summary>'+
      '<strong>'+(p.version?'Original forecast · ':'Forecast · ')+line+'</strong><span>'+title+' · Stay '+stay+' h · Move '+range(low,high)+' h</span>'+firstLine+'</summary>'+
      ScoreMargin.render(ScoreMargin.preview(p,outlook,result))+
      (cutoff?'<strong class="all-setups">All setup times · 9 AM to 5 PM</strong>'+
        '<small>Includes late arrivals. Gain over staying ranges from '+delta(all.low-stay)+' to '+delta(b)+' h.</small>':'')+outdoors+
      '<div class="hour-totals">'+
      '<p>'+lead+'</p><table aria-label="Comfortable hours accumulated by each evening">'+
      '<thead><tr><th scope="col">Through</th><th scope="col">Stay</th><th scope="col">Move</th><th scope="col">Gain</th></tr></thead><tbody>'+
      rows.map(r=>'<tr><th scope="row">'+short(r.date)+'</th><td>'+r.stay+'</td><td>'+range(r.low,r.high)+
        '</td><td>'+gain(r.low-r.stay,r.high-r.stay)+'</td></tr>').join('')+'</tbody></table>'+
      '<small>Running totals from '+short(leaveDay(p))+' · Daytime scores of 80 or more. '+note+
      ' The move needs at least '+rows.length+' extra hours plus the wind and distance tests.</small>'+
      tradeoffs(p)+'</div></details>';
  }
  function shorterStays(p,hours){
    const check=ShortStay.compare(sites,outlook,p,hours,layers);
    if(!check)return '';
    const {start,first,last,rows,km}=check;
    const why={'already-comfortable':'Calm at home',destination:'Too windy there',
      daytime:'Too little gain for drive',general:'Low General gain',hours:'Too few hours',
      consistency:'Too few better days','worse-day':'A worse day away',travel:'Setup too late',
      road:'Drive too long'};
    const roads={over:'All 4 estimates too long',mixed:'Road estimates split',missing:'Check road distance'};
    const delta=h=>h<0?'−'+(-h):h>0?'+'+h:'0';
    const setup=first===last?'Setup at '+clock(first):'Setup from '+clock(first)+' to '+clock(last);
    const body=rows.map(({days,date,low,high,by,reason,map,limit,pattern})=>{
      const early=!reason&&by<last;
      const status=why[reason]||roads[map];
      const when=early?'Set up by '+clock(by):'';
      const detail=(pattern?'<span>'+pattern.wins+(pattern.wins===1?' day':' days')+' up '+
        pattern.threshold+'+ points. Need '+pattern.needed+'.</span>':'')+
        (map==='over'||map==='mixed'||reason==='road'?'<span>Limit '+limit+' km</span>':'')+
        (early&&status?'<span>'+when+'</span>':'');
      const text=status||when||(km?'Wind &amp; distance pass':'Wind passes');
      const gain=low===high?delta(low):delta(low)+' to '+delta(high);
      return '<tr'+(status||early?' class="caution"':'')+'><th scope="row">'+days+' days<span>'+short(date)+'</span></th><td>'+gain+' h</td>'+
        '<td'+(status||early?' class="limit"':'')+'>'+text+detail+'</td></tr>';
    }).join('');
    return '<details class="short-stay"><summary>Leaving early? <span>· Compare 2–'+rows.at(-1).days+' days</span></summary>'+
      '<small>Same drive on '+short(start)+' · '+setup+' local time.'+
      (km?' Using your '+km+' km.':' Using straight-line distance. Check the actual road.')+'</small>'+
      '<table aria-label="Shorter stays at the same camp"><thead><tr><th scope="col">Length</th>'+
      '<th scope="col">Gain</th><th scope="col">Drive check</th></tr></thead><tbody>'+body+'</tbody></table>'+
      '<small>Forecast hours gained over staying. The drive needs at least one extra hour per day on average. '+
      'The distance limit depends on the average Daytime gain. Your dates stay unchanged.</small></details>';
  }
  function choice(p,{invalidDistance=false,archived=false,warning=null}={}){
    const best=p.alternatives[0],move=p.kind==='move',saved=p.version!==undefined;
    const cutoff=Planner.setupCutoff(p);
    const over=warning?.kind==='over';
    const headline=archived?(move?'Original wind pick · '+best.name:best?'Saved stay · '+p.home.name:'No comparable camp found'):
      cutoff&&!over?'Possible move · '+best.name:move?moveTitle(p,best.name,warning):best?'Stay at '+p.home.name:'No comparable camp found';
    const facts=Planner.stayFacts(p),same=sharedWatch(p);
    const why=invalidDistance?'Enter a valid distance or leave the field blank.':
      !best?(same?same+'. A shared forecast cannot tell which camp is calmer. '+
        (archived?'':'You can watch this camp for worsening wind.'):
        archived?'No other camp qualified in this comparison.':
        'No match on a different forecast point. You can watch this camp for worsening wind.'):
      facts?stayLines(p,facts)[0]:!move?reasons[best.misses[0]]:'';
    const checked=move||p.options.road||p.options.arrival;
    const hours=checked&&!invalidDistance?SetupRange.compare(p):null;
    const late=hours?.cutoff?'At '+clock(cutoff+1)+' the gain drops to '+hours.later+' h. You need '+Planner.remaining(p)+' h.':
      'Later setup leaves fewer than '+Planner.remaining(p)+' extra comfortable hours.';
    const notice=archived||invalidDistance||!cutoff?'':'<div class="setup-notice"><strong>'+
      (saved?'Original setup cutoff · ':'Set up by ')+clock(cutoff)+' on '+short(leaveDay(p))+
      '</strong><small>'+late+'</small></div>';
    return '<div class="trip-row'+(over?' road-long':'')+'"><h3 tabindex="-1">'+esc(invalidDistance?'Check the distance':headline)+'</h3><small>'+
      (move?esc(feeNotice(best)):'')+span(p)+'</small></div>'+
      (checked&&!move?'<small>Drive to '+esc(best.name)+'</small>':'')+
      (p.options.wait?'<p class="wait-note">'+beforeTrip(p)+' · '+esc(p.home.name)+'</p>':'')+
      (why?'<p class="trip-reason">'+esc(why)+'</p>':'')+notice+
      (facts&&!archived&&!saved&&!invalidDistance?'<details class="stay-detail">'+
        '<summary>Why stay? · Wind and setup</summary><div>'+stayPanel(p,facts,true)+'</div></details>':'')+
      (hours?hourComparison(p,warning,hours):'')+
      (warning?'<p class="road-caution">'+roadCaution(warning)+(saved?'':endMaps(p,warning.ends))+'</p>':'')+
      (hours&&move&&!saved&&!archived?shorterStays(p,hours):'');
  }
  function comparisonDetails(p,invalidDistance=false,archived=false){
    const best=p.alternatives[0],move=p.kind==='move';
    const label=p.options.drive?'Your selection':move?(sharedDrive(p)?'Selected drive':'Wind pick'):p.options.road||p.options.arrival?'Drive checked':'Best alternative';
    const scores='<div class="compare-cards">'+card(p.home,archived?'Starting camp':'Current camp',best&&!move,p)+(best?card(best,label,move&&!invalidDistance,p):'')+'</div>'+
      (move&&!invalidDistance?'<p class="trip-reason">Before travel, gain '+Wind.num(best.gain)+' Daytime points and '+
        Wind.num(best.generalGain)+' General points over '+Planner.remaining(p)+' days.</p>':'');
    const compact=!p.version&&best;
    return (compact?'<details class="full-scores"><summary>Full-day scores'+
        (!move&&!p.options.road&&!p.options.arrival?' · '+esc(best.name):'')+'</summary>'+scores+'</details>':scores)+
      (invalidDistance?'':windTest(p,p)+daylight(p));
  }
  function offerComparisons(p){
    const offers=Planner.widen(sites,outlook,p);
    if(!offers.length)return;
    const row=(change,i)=>{
      const n=change.count,camps=n===1?'camp':'camps',a=change.lead;
      let label,summary;
      if(change.radius){
        label='Try '+change.radius+' km';
        summary=n+' '+camps;
      }else if(change.scope==='free'){
        label='Include other free camps';
        summary=n+' free '+camps;
      }else{
        label='Include all camps';
        const uncertain=n-change.paid-(change.unpaid||0);
        summary=[change.unpaid?change.unpaid+' free':'',change.paid?change.paid+' paid':'',
          uncertain?uncertain+' with uncertain fees':''].filter(Boolean).join(', ');
      }
      const opposite=across(p.home,a);
      const coast=a.coast==='Inland'?'Inland':a.coast+' coast';
      const km=Math.round(a.km);
      const direct=change.radius&&km<=p.options.radius?'Over '+p.options.radius+' km':km?km+' km':'Under 1 km';
      const check=a.misses.length?null:driveDraftSummary(p,a);
      const outcome=check?.result?.outcome;
      const status=!check?'Too little benefit to move':
        outcome==='enough'||outcome==='conditional'?'Wind gain · '+check.status:check.status;
      const id='widen'+i;
      return '<button type="button" id="'+id+'" aria-labelledby="'+id+'Label" aria-describedby="extra'+i+'">'+
        '<span class="offer-label" id="'+id+'Label">'+label+'</span>'+
        '<span id="extra'+i+'"> <span class="offer-count">'+summary+'</span>'+
        '<b>'+(n>1?'Leading camp · ':'')+esc(a.name)+'</b>'+
        '<span>'+esc(fee(a))+' · '+direct+' direct · '+esc(coast)+
        (opposite?' <strong class="crossing">(opposite coast)</strong>':'')+'</span>'+
        '<span class="offer-status">'+status+'</span>'+
        (check?reportLabel(p,a):'')+
        (a.evidence?.access_alert?'<span class="area-warning">'+esc(a.evidence.access_alert)+'</span>':'')+
        '</span></button>';
    };
    $('tripChoice').insertAdjacentHTML('beforeend','<div class="more-camps"><strong>Compare on the same dates</strong>'+
      offers.map(row).join('')+'</div>');
    offers.forEach((change,i)=>{
      $('widen'+i).onclick=event=>{
        checkClock();
        if(!event.currentTarget.isConnected)return;
        if(change.radius)$('radius').value=change.radius;
        else $('planScope').value=change.scope;
        preview();
        const heading=$('tripChoice')?.querySelector('h3');
        if(heading){
          heading.tabIndex=-1;
          heading.focus({preventScroll:true});
          heading.scrollIntoView({block:'center'});
        }
      };
    });
  }
  function tripDetail(p,editing){
    const best=p.alternatives[0];
    const dates=timing(p);
    return (editing?(dates?'<details><summary>Compare departure dates</summary>'+dates+'</details>':''):savedTravel(p)+dates)+
      (p.kind==='move'||p.options.arrival||p.options.road?'<div class="trip-caution">'+
        (best.coast!==p.home.coast?'Different coasts or regions. ':'')+
        'Drive time unknown. Check the road, fees and overnight permission.</div>':'');
  }
  const verdict=p=>choice(p,{archived:savedTrip.reference,warning:savedTrip.reference?null:PickFit.road(p,p.target,layers,sites)})+comparisonDetails(p,false,savedTrip.reference)+(p.kind==='move'||p.options.arrival||p.options.road?evidence(p.alternatives[0],p.home):'')+
    savedRoad(p)+tripDetail(p,false);
  function breakdown(p){
    const alt=p.alternatives[0];
    const row=s=>'<td>'+Wind.num(s.daytime)+'</td><td>'+Wind.num(s.general)+'</td><td>'+s.hours+'</td>';
    const lines=p.home.daily.map((d,i)=>i<Planner.departure(p)?'':
      '<tr><td>'+short(d.date)+'</td>'+row(d)+(alt?row(alt.daily[i]):'')+'</tr>').join('');
    const columns='<th>Day</th><th>Gen.</th><th>Hrs</th>';
    const results=p.alternatives.map(a=>'<tr><td>'+esc(a.name)+'</td><td>'+Math.round(a.km)+'</td>'+row(a)+'</tr>').join('');
    const diff=alt?'For '+esc(alt.name)+', the required daytime gain is '+(15+alt.cost).toFixed(1)+
      ' points'+(alt.backtrack?' including the 5-point backtracking cost':'')+'. Forecast gain is '+alt.gain.toFixed(1)+'.':'';
    return '<details><summary>Daily comparison · '+p.alternatives.length+' alternative'+(p.alternatives.length===1?'':'s')+'</summary>'+
      '<p>Daytime, General and daytime hours at 80+ for each date. Values are rounded for display.</p>'+
      '<table><thead><tr><th></th><th colspan="3">'+(p.version?'Start':'Current')+'</th>'+(alt?'<th colspan="3">Alternative</th>':'')+
      '</tr><tr><th>Date</th>'+columns+(alt?columns:'')+'</tr></thead><tbody>'+lines+'</tbody></table>'+
      '<p>'+diff+'</p>'+(alt?'<table><thead><tr><th>Alternatives</th><th>Direct km</th>'+columns+'</tr></thead><tbody>'+results+'</tbody></table>':'')+'</details>';
  }
  function showCamp(id,panel='wind'){
    const s=byId(id);
    if(!s)return;
    modal.close();
    if(!visible.includes(s))$('reset').click();
    choose(s,true);seeMore(panel);
  }
  function changedCamps(p,changes){
    const labels={access_notes:'Access',access_alert:'Access alert',fee_detail:'Fee notes',overnight_evidence:'Overnight evidence'};
    return (changes||[]).map(({id,fields})=>{
      const saved=id===p.home.id?p.home:p.alternatives[0],s=byId(id);
      const heading='<strong>'+esc(saved.name)+'</strong>';
      if(!s)return '<section class="access-update">'+heading+'<p>Missing from the current atlas. Access cannot be checked.</p></section>';
      const facts={
        eligibility:s.review==='hold'?'On hold. Excluded from new plans.':s.review==='confirm_host'?
          'Ask the host before visiting. Excluded from new plans.':'No longer a camping lead.',
        pin:'The map pin moved. Recheck the route and distance.',
        precision:s.precision==='area'?'Now an approximate area. Confirm the entrance.':'Now a site pin. Confirm the approach.',
        coast:'Region changed from '+saved.coast+' to '+s.coast+'.',
        fee:'Fee changed from “'+fee(saved)+'” to “'+fees[s.fee_status][0]+'”.',
        shore:'Beachside camping is no longer listed.'
      };
      const items=fields.map(k=>{
        if(!labels[k])return '<p>'+esc(facts[k])+'</p>';
        const old=saved.evidence[k];
        return '<div class="access-field"><b>'+labels[k]+'</b><p>'+esc(s[k]||'Alert removed. Check current access notes.')+'</p>'+
          (old?'<details><summary>When saved</summary>'+esc(old)+'</details>':'')+'</div>';
      }).join('');
      return '<section class="access-update">'+heading+items+
        (fields.includes('eligibility')&&!fields.includes('access_notes')?'<p>'+esc(s.access_notes)+'</p>':'')+
        '<div class="trip-row"><small>Sources checked '+esc(s.checked_on)+'</small>'+
        '<button data-current-camp="'+esc(id)+'">Current campsite details</button></div></section>';
    }).join('');
  }
  function driveCheck(p){
    if(!savedTrip.checkDrive)return '';
    const trial=assessment.state==='held'&&Planner.canTryDrive(p);
    const hour=p.options.arrival?.hour,km=p.options.road?.km;
    const times=setupTimes();
    const title=trial?'Still worth the drive?':'Comfortable hours left';
    return '<section class="drive-check"><div class="trip-row"><strong>'+title+'</strong></div>'+
      '<small>'+esc(p.home.name)+' → '+esc(p.alternatives[0].name)+' · '+span(p)+'</small>'+
      (trial?'<small>Original · '+esc(roadSummary(p))+'</small>'+detourNote(p,true)+
        '<div class="trial-fields"><label>One-way road km<input id="trialKm" inputmode="numeric" autocomplete="off" '+
        'placeholder="'+(km?'Saved '+km:'Unknown')+'" aria-describedby="trialHint trialError"></label>'+
        '<label>Set up by · '+short(leaveDay(p))+'<select id="trialHour"><option value="">'+
        (hour?'Saved '+clock(hour):'Time unknown')+'</option>'+times+'</select></label></div>'+
        '<small id="trialHint">Optional estimates · Destination time. Leave blank to use saved details. Your plan stays unchanged.</small>'+
        '<small id="trialError" role="alert" hidden></small>':'<small>Saved comfort settings · '+
          (km?km+' km by road':'Road distance unknown')+'</small>')+
      accessCheck(p.alternatives[0])+
      '<div class="trip-row drive-actions"><button class="main-action" id="beforeDrive" aria-controls="driveResult">Check before leaving</button>'+
      (trial?'<button id="resetTrial" hidden>Clear estimates</button>':'')+'</div>'+
      '<div id="driveResult" aria-live="polite" hidden></div></section>';
  }
  function morningSummary(p,m,replay){
    if(replay?.state==='late')return '<small class="hours-only">Hours only · This forecast arrived after 9 AM at one or both camps.</small>';
    const past=replay?.state==='available';
    if(past)m=replay.morning;
    if(!m)return '<small class="hours-only">Hours only · No distance or full-day test</small>';
    const alt=p.alternatives[0],km=p.options.road?.km;
    const distance=km?km+' km by road':Math.round(alt.km)+' km direct';
    const caption=past?(m.misses.length?'Daytime fell short':'Daytime checks passed'):
      m.misses.length?'Daytime falls short':'Daytime checks still pass';
    const points=n=>n.toFixed(1).replace('-','−');
    const gap=m.gain<m.requiredGain&&points(m.gain)===points(m.requiredGain)?
      'Gain just below '+points(m.requiredGain)+' points before rounding.':
      'Gain '+points(m.gain)+' points · Need '+points(m.requiredGain);
    const rule=k=>{
      if(k==='consistency')return 'Only '+m.wins+' of '+Planner.remaining(p)+' days gain '+
        m.threshold+'+ points. The minimum is '+m.needed+'.';
      if(k==='worse-day')return short(m.worstDate).replace(' ','&nbsp;')+' loses '+(points(-m.worst)===points(m.threshold)?
        'over '+m.threshold:points(-m.worst))+' Daytime points.';
      if(k==='daytime')return 'Too little gain for this drive.';
      if(k==='road')return 'Too little gain for the saved road distance.';
      return reasons[k];
    };
    const details=
      (m.misses.length?'<div>'+m.misses.map(rule).join(' ')+'</div>':'')+
      '<div>Before travel · Stay '+Wind.num(m.here)+' · Move '+Wind.num(m.there)+'</div>'+
      '<small>'+gap+'</small><small>'+distance+(m.limit===null?
        (alt.backtrack?' · Includes backtracking':''):' · '+limitText(alt,m.limit,km))+'</small>'+
      '<small>General needs a full day. Saved plan unchanged.</small>';
    if(past){
      const zones=replay.clocks.every(s=>s.hour===9)?'9 AM at both camps':
        replay.clocks.map(s=>clock(s.hour)+' '+s.state).join(' · ');
      return '<details id="daytimeReplay"'+(m.misses.length?' class="caution"':'')+
        '><summary>9 AM replay · '+caption+'</summary><small>'+zones+
        '. Same forecast, including hours already started.</small>'+details+'</details>'+
        '<small class="hours-only">Hours left · Whole hours ahead only</small>';
    }
    return '<section id="morningCheck" aria-label="Daytime before travel"'+
      (m.misses.length?' class="caution"':'')+'><b>'+caption+'</b>'+details+'</section>';
  }
  // After either local midnight, only compare whole hours. An estimate uses
  // the same destination clock in both forecasts and never edits the plan.
  function showRemaining(p,r,replay){
    const box=$('driveResult'),times=r.setups;
    const saved=p.options.arrival?.hour;
    const zone=byId(p.home.id).state,received=Wind.local(outlook.fetched,zone);
    const minutes=new Date(outlook.fetched).toISOString().slice(14,16);
    const receipt=received.month+' '+received.day+' at '+clock(received.hour).replace(' ',':'+minutes+' ')+
      ' '+zone;
    const time=h=>h===12?'Noon':h===17?'5 PM or later':clock(h);
    const select=times.length>1?'<label class="ready-time">Set up by · Destination time'+
      '<select id="readyTime" aria-controls="hoursLeft">'+
      (saved?'':'<option value="">Unknown</option>')+
      times.map(({hour})=>'<option value="'+hour+'"'+(saved===hour?' selected':'')+'>'+
        time(hour)+(saved===hour?' · saved':'')+'</option>').join('')+'</select></label>':
      '<small>No full daytime hours left at the destination on '+short(leaveDay(p))+'.</small>';
    box.innerHTML=morningSummary(p,r.morning,replay)+
      select+'<div id="hoursLeft"></div>'+
      '<details><summary>Compare forecasts</summary><div id="gainChange"></div><div id="remainingTable"></div>'+
      '<small>Only whole hours ahead scoring 80+ count. Saved plan unchanged.<br>'+
      'IFS '+utc(r.init)+' · <span class="receipt">Received '+esc(receipt)+'</span></small></details><div id="remainingOutdoors"></div>';
    const input=$('readyTime');
    const range=(lo,hi)=>lo===hi?lo+' h':lo+' to '+hi+' h';
    const unit=n=>n===1?'hour':'hours';
    const gain=(n)=>n>0?'Moving adds '+n+' comfortable '+unit(n):n<0?
      'Staying adds '+(-n)+' comfortable '+unit(-n):'Same comfortable time either way';
    const setupBy=key=>times.filter(t=>t[key]-(key==='saved'?r.original:r.current).stay>=r.required).at(-1)?.hour;
    const label=h=>h?time(h):'Falls short';
    const row=(name,a,b)=>'<tr><th scope="row">'+name+'</th><td>'+a+'</td><td>'+b+'</td></tr>';
    function whyChanged(shift){
      if(!shift)return '';
      const {elapsed,min,max,rows}=shift;
      const delta=n=>n>0?'+'+n:n<0?'−'+(-n):'0';
      const wind=(min===max?delta(min):delta(min)+' to '+delta(max))+' h';
      const when=rows.length===1?'The original gain for this setup was '+delta(rows[0].initial)+' h.':
        min===max?'The effect is the same at every remaining setup time.':'Choose a setup time for the exact change.';
      const lost=elapsed?' '+(elapsed===1?'One comfortable hour for staying is':
        elapsed+' comfortable hours for staying are')+' now past or underway.':'';
      return '<b>How the gain changed</b><div class="gain-factors">'+
        '<span>Time passed <b>'+delta(elapsed)+' h</b></span><span>Wind update <b>'+wind+'</b></span></div>'+
        '<small>'+when+lost+'</small>';
    }
    function update(){
      const choice=input?times.find(t=>t.hour===Number(input.value)):times[0];
      const extra=$('remainingOutdoors'),opened=extra.querySelector('details')?.open;
      const keepDays=extra.querySelector('.outing-days')?.open;
      const length=extra.querySelector('.outing-update select')?.value;
      const view=extra.querySelector('input:checked')?.value;
      extra.innerHTML=updatedOutdoors(p,r,choice?.hour);
      const duration=extra.querySelector('.outing-update select');
      if(length&&duration){
        duration.value=length;
        showDuration(duration);
      }
      inspectGains(p,r);
      if(opened&&extra.firstElementChild)extra.firstElementChild.open=true;
      if(keepDays&&extra.querySelector('.outing-days'))extra.querySelector('.outing-days').open=true;
      const selected=view&&extra.querySelector('[value="'+view+'"]');
      if(selected)selected.checked=true;
      const counts=(key,stay)=>{
        const low=(choice||times.at(-1))[key],high=(choice||times[0])[key];
        return {stay,move:range(low,high),gain:range(low-stay,high-stay),lo:low-stay,hi:high-stay};
      };
      const a=counts('saved',r.original.stay),b=counts('latest',r.current.stay);
      const cutoff=setupBy('latest'),enough=b.lo>=r.required,possible=b.hi>=r.required;
      const title=b.lo===b.hi?gain(b.lo):!possible?'Too few extra hours left':
        enough?'Enough hours even with late setup':'Setup time matters';
      const minimum=r.required+' extra '+unit(r.required);
      const note=cutoff&&cutoff<17?
        r.morning?.misses.length||replay?.morning?.misses.length?'For hours alone, set up by '+(cutoff===12?'noon':time(cutoff))+' for '+minimum+'.':
        'For at least '+minimum+', set up by '+(cutoff===12?'noon':time(cutoff))+'.':
        cutoff?'Later dates alone provide at least '+minimum+'.':
        'No remaining setup time gives you '+minimum+'.';
      $('hoursLeft').innerHTML='<div class="drive-title'+(enough?'':' caution')+'">Forecast · '+title+'</div>'+
        '<p>Stay '+b.stay+' h · Move '+b.move+'</p><p>'+note+'</p>';
      $('gainChange').innerHTML=whyChanged(Planner.departureChange(p,r,choice?.hour));
      $('remainingTable').innerHTML='<table aria-label="Comfortable hours still ahead"><thead><tr>'+
        '<th>Hours left</th><th>Saved</th><th>Latest</th></tr></thead><tbody>'+
        row('Stay',a.stay+' h',b.stay+' h')+row('Move',a.move,b.move)+
        row('Move minus stay',a.gain,b.gain)+row('Setup cutoff',label(setupBy('saved')),label(cutoff))+
        '</tbody></table>';
    }
    if(input)input.onchange=()=>{
      checkClock();
      if(input.isConnected)update();
    };
    update();
  }

  function roadChange(road,same){
    if(!road)return '';
    const {original,limit,before,after}=road;
    const changed=before.result!==after.result;
    const title=after.result==='over'?(changed?'All four estimates now exceed the limit':'All four estimates exceed the limit'):
      after.result==='within'?(changed?'All four estimates now fit':'All four estimates fit'):
      after.result==='missing'?'Road comparison incomplete':roadFactors[Planner.roadFactor(after)];
    const limitText=same||limit===original?'Wind limit · '+limit+' km one way':
      'One-way limit · '+original+' → '+limit+' km';
    const note=after.result==='over'?'Shortest estimate · '+Math.min(...after.km)+' km':
      after.result==='mixed'?roadCaution({kind:Planner.roadFactor(after)}):'';
    const cell=state=>state==='within'?'<td>Fits</td>':
      ['over','rounded','gap'].includes(state)?'<td class="exceeds">Over</td>':'<td>Unknown</td>';
    const rows=after.km.map((km,i)=>'<tr><th scope="row">'+(i<2?1:3)+' km · '+(i%2?'Near camps':'Any')+
      '<span>'+(Number.isInteger(km)&&km>0?km+' km':'Unmeasured')+'</span></th>'+
      (same?'':cell(before.states[i]))+cell(after.states[i])+'</tr>').join('');
    const header=same?'<th scope="col">Saved</th>':'<th scope="col">Saved</th><th scope="col">Latest</th>';
    return '<details id="roadChange"'+(after.result==='within'?'':' class="caution"')+'><summary>'+title+
      '<span>'+limitText+'</span>'+(note?'<span>'+note+'</span>':'')+'</summary>'+
      '<table aria-label="Road estimates against each forecast limit"><thead><tr><th scope="col">Road test</th>'+header+
      '</tr></thead><tbody>'+rows+'</tbody></table>'+
      '<small>'+(same?'':'Same map for both limits. ')+
      'Each test searches 1 or 3 km around the pins. Any allows unpaved rural roads throughout. Near camps allows them only within 15 km of either camp.</small>'+
      '<small>Estimates include straight lines to the road and round up. Check actual entrances and access. Fuente: INEGI, Red Nacional de Caminos 2026.</small>'+
      ($('trialKm')?'<button type="button" id="tryRoad" aria-controls="trialKm">Enter road km</button>':'')+'</details>';
  }
  function campChange(focus,threshold,n){
    if(!focus)return '';
    const {reason,date,before,after}=focus;
    const title=date?short(date)+' · '+(reason==='worse-day'?'Loss over '+threshold:'Gain fell below +'+threshold):
      n+'-day average';
    const metric=reason==='general'?'General':'Daytime';
    return '<div class="camp-change"><strong>'+title+'</strong>'+
      '<small>'+metric+' scores · Saved → Latest</small>'+
      ['Stay','Move'].map((label,i)=>'<div>'+label+'<b>'+before[i].toFixed(1)+' → '+
        after[i].toFixed(1)+'</b></div>').join('')+'</div>';
  }
  function changedDays(p,r,lines){
    const facts=r.shortfall;
    if(!facts)return '';
    const focus=DriveChanges.focus(p,r);
    const {threshold,days,needed}=facts;
    const cell=gain=>{
      const win=gain>=threshold,loss=gain< -threshold;
      const rounded=Math.abs(gain).toFixed(1);
      const edge=Number(rounded)===threshold&&(gain>0&&!win||loss);
      const text=Math.abs(gain)<.05?'≈0':(edge?'&lt;':'')+(gain>0?'+':'−')+rounded;
      return '<td class="'+(win?'win':loss?'loss':'other')+'">'+text+
        (win?'<span>Meets +'+threshold+'</span>':loss?'<span>Loss &gt;'+threshold+'</span>':'')+'</td>';
    };
    const extra=lines.slice(1);
    return '<details id="changedDays"><summary>Daily gains'+(extra.length?' · '+extra.length+
      ' more reason'+(extra.length>1?'s':''):'')+'</summary>'+
      extra.map(line=>'<p>'+esc(line)+'</p>').join('')+
      campChange(focus,threshold,days.length)+
      '<small>Daytime points from moving instead of staying. You need +'+threshold+' on at least '+
      needed+' of '+days.length+' days and no drop over '+threshold+'.</small>'+
      '<table aria-label="Daytime points from moving instead of staying"><thead><tr><th scope="col">Date</th>'+
      '<th scope="col">Saved</th><th scope="col">Latest</th></tr></thead><tbody>'+
      days.map(d=>'<tr'+(d.date===focus?.date?' class="focus-day"':'')+'><th scope="row">'+
        short(d.date)+'</th>'+cell(d.saved)+cell(d.gain)+'</tr>').join('')+
      '</tbody></table><small>Scores and gains round separately. Setup affects hours only.</small></details>';
  }
  function driveResult(p,r){
    if(r.message)return '<p>'+esc(r.message)+(r.state==='same'&&$('trialKm')?
      ' You can still test a road distance or setup time above.':'')+'</p>'+changedCamps(p,r.changes);
    const partial=r.state==='remaining',trial=r.trial,by=trial?.hour??p.options.arrival?.hour;
    const shortfall=r.outcome==='short',uncertain=r.outcome==='conditional';
    const direct=!partial&&!shortfall&&!r.review&&!p.options.road&&!trial?.km;
    const road=direct?Planner.roadUpdate(layers,sites,p,r):null;
    const a=r.original,b=r.current,diff=b.stay-b.high;
    const title=r.review?'Review the wind warning first':
      diff>0&&b.low===b.high?'Staying offers '+diff+' more '+(diff===1?'hour':'hours'):
      shortfall?(partial?'Too few extra hours left':'The move falls short'):
      uncertain?'It depends on arrival':partial?'Enough extra hours remain':
      road?.after.result==='over'?'Check the drive before moving':direct?'Wind favors moving':'The move still qualifies';
    const amount=(lo,hi=lo)=>lo===hi?lo+' h':lo+' to '+hi+' h';
    const gain=c=>amount(c.low-c.stay,c.high-c.stay);
    const row=(label,a,b)=>'<tr><th scope="row">'+label+'</th><td>'+a+'</td><td>'+b+'</td></tr>';
    const day=SetupRange.checkDay(p,r);
    const travelDay=day?row('Travel day only',amount(day.saved.low,day.saved.high),
      amount(day.current.low,day.current.high)):'';
    const lines=r.shortfall?failedChecks(r.shortfall,r.misses):[];
    const why=r.review?'Check the flagged hours before relying on this comparison.':
      trial&&r.misses[0]==='road'?'Your '+trial.km+' km road distance is '+(trial.km-r.roadLimit)+
        ' km over the '+r.roadLimit+' km cutoff for this forecast.':
      shortfall?lines[0]||reasons[r.misses[0]]:uncertain?'Set up by '+clock(r.setupBy)+' on '+leaveDay(p).split(',')[0]+
      ' at the destination to gain at least '+r.required+' extra comfortable hours.':
      'The gain meets the '+r.required+'-hour minimum.';
    const cutoffs=!by&&(r.originalSetupBy||r.setupBy)?row('Set up by',
      r.originalSetupBy?clock(r.originalSetupBy):a.high-a.stay<r.required?'Falls short':'5 PM or later',
      r.setupBy?clock(r.setupBy):shortfall?'Falls short':'5 PM or later'):'';
    const timing=by?'Setup by '+clock(by)+' at the destination.'+
      (a.low!==a.high?' Saved range covers all setup times from '+clock(r.first[1])+' to 5 PM.':''):
      r.first[1]===17?'No full daytime hours left at the destination today.':
      'Setup time unknown. Ranges include all setup times from '+clock(r.first[1])+' to 5 PM at the destination.';
    const score=s=>Wind.num(s.daytime)+' Daytime · '+Wind.num(s.general)+' General';
    const setup=h=>h?clock(h)+(h===17?' or later':''):'Unknown';
    const distance=km=>km?km+' km':'Direct only';
    const scenario=trial?row('Road',distance(p.options.road?.km),distance(trial.km))+
      row('Setup',setup(p.options.arrival?.hour),setup(by)):'';
    const source=trial?.same?'Saved':'Latest';
    const checkLabel={short:'Falls short',conditional:'Needs early setup',enough:'Passes'};
    const effects=trial&&!trial.same?'<table class="effects" aria-label="What changed for this drive?"><tbody>'+
      '<tr><th scope="row">Travel changes alone</th><td>'+checkLabel[trial.travelOnly]+'</td></tr>'+
      '<tr><th scope="row">Forecast update alone</th><td>'+checkLabel[trial.weatherOnly]+'</td></tr>'+
      '<tr><th scope="row">Both changes</th><td>'+checkLabel[r.outcome]+'</td></tr></tbody></table>':'';
    return (trial?'<div class="kicker">Trial · '+(trial.same?'Same forecast':'Updated forecast')+'</div>':'')+
      '<div class="drive-title'+(shortfall||r.review||direct&&road?.after.result!=='within'?' caution':'')+'">'+title+'</div>'+
      '<p>'+esc(why)+(trial?.same?r.misses.slice(1).map(k=>' '+esc(reasons[k])).join(''):'')+'</p>'+
      changedDays(p,r,lines)+roadChange(road,trial?.same)+effects+
      '<strong>'+esc(p.home.name)+' → '+esc(p.alternatives[0].name)+'</strong>'+
      (direct&&!road?'<small>Direct distance only · '+limitText(p.alternatives[0],r.roadLimit)+' Check actual road km.</small>':
       trial&&!road?'<small>'+(trial.same?'Original':'Updated')+' · '+limitText(p.alternatives[0],r.roadLimit,trial.km)+'</small>':
       p.options.road?'<small>Saved drive · '+p.options.road.km+' km by road. '+
        (partial?'Distance test unavailable today.':limitText(p.alternatives[0],r.roadLimit,p.options.road.km))+'</small>':'')+
      '<small>'+span(p)+' · '+esc(timing)+(p.options.wait?' Excludes dates before departure.':'')+'</small>'+
      '<table aria-label="Comfortable daytime hours after travel"><thead><tr><th>'+(partial?'Hours left':'Hours at 80+')+
      '</th><th>Saved</th><th>'+(trial?'Trial':'Latest')+'</th></tr></thead><tbody>'+
      scenario+cutoffs+row('Stay',amount(a.stay),amount(b.stay))+row('Move',amount(a.low,a.high),amount(b.low,b.high))+
      row('Move minus stay',gain(a),gain(b))+travelDay+'</tbody></table>'+
      (partial?'<p>Only full hours still ahead count in both columns. The travel day has begun, so full-day scores and the other move tests are unavailable.</p>':
        '<small>'+source+' if staying · '+score(r.scores[0])+'<br>'+source+' if moving · '+score(r.scores[1])+'</small>')+
      (!partial?updatedOutdoors(p,r,by):'')+windTest(p,r,!trial?.same,by)+
      '<small>IFS '+utc(r.init)+' · Saved plan unchanged. Check drive time and access locally.</small>';
  }
  // Local day boundaries and repeated clock hours both matter for overnight reviews.
  function interval({rows,end}){
    const first=rows[0];
    const offsets=first.offset!==end.offset;
    const label=(r,date)=>(date?r.date.split(',')[0]+' · ':'')+clock(r.hour)+(offsets?' '+r.offset:'');
    return label(first,true)+' – '+label(end,end.date!==first.date)+' local';
  }
  function warningDetail(entry,review){
    const f=entry.flag;
    if(!review)return '<p>'+short(f.date)+' · Average comfort fell from '+Wind.num(f.before)+' to '+
      Wind.num(f.after)+'. The exact hours could not be verified.</p>';
    const {camp,rows,end,state,latest}=review;
    const newer=state==='newer';
    const startLabel=(r,w)=>{
      const offsets=w.rows[0].offset!==w.end.offset;
      const days=w.rows[0].date!==w.rows.at(-1).date;
      return (days?short(r.date)+' · ':'')+clock(r.hour)+(offsets?' '+r.offset:'');
    };
    const windText=h=>h?h.speed.toFixed(1)+' / '+h.gust.toFixed(1):'—';
    const label=(score,limit)=>score<limit&&Wind.num(score)===limit?'&lt;'+limit:Wind.hourLabel(score);
    const cutoff=f.type==='daytime'?60:40;
    const row=r=>{
      const current=latest?.find(h=>h.utc===r.utc);
      return '<tr><th scope="row">'+startLabel(r,review)+'</th><td>'+Wind.hourLabel(r.before)+'</td>'+
        '<td class="trigger">'+label(r.after,cutoff)+'</td>'+
        (newer?'<td>'+label(current?.score,cutoff)+'</td>':'')+
        (latest?'<td>'+windText(current)+'</td>':'')+'</tr>';
    };
    const other=review.rest?.window;
    const beforeSetup=hours=>entry.plan.kind==='move'&&!entry.plan.options.arrival&&
      hours.some(r=>r.date===leaveDay(entry.plan));
    const additional=other?'<section id="additionalWind" aria-label="Additional hours for review">'+
      '<b>'+(other.overlap?'Wind change extends beyond the first warning':'Also worth reviewing')+'</b>'+
      '<strong>'+esc(interval(other))+'</strong>'+esc(other.camp.name)+
      '<p>'+(other.type==='daytime'?'Remaining daytime':'Two consecutive hours')+' · Average comfort fell from '+
      Wind.num(other.before)+' to '+label(other.after,other.type==='daytime'?60:40)+'.</p>'+
      '<details><summary>Hourly wind and scores</summary>'+
      '<table aria-label="Additional hours at the planned camp"><thead><tr><th>Start</th><th>Saved</th>'+
      '<th>Latest</th><th>Wind / gust<br>mph</th></tr></thead><tbody>'+
      other.rows.map(r=>'<tr><th scope="row">'+startLabel(r,other)+'</th><td>'+Wind.hourLabel(r.before)+
        '</td><td class="trigger">'+label(r.after,other.type==='daytime'?60:40)+'</td><td>'+windText(r)+'</td></tr>').join('')+
      '</tbody></table></details>'+
      '<small>First match beyond the original hours · IFS '+utc(review.rest.init)+
      (beforeSetup(other.rows)?' · Setup time unknown. Some hours may be before arrival.':'')+
      '</small></section>':'';
    const update=review.repeats===true?'These hours still meet the warning threshold.':
      review.repeats===false?'These hours no longer meet the same test.':'';
    const remaining=review.restPaused?'Remaining check paused. '+esc(review.restPaused):
      !other&&review.rest&&review.rest.init>f.init?'No additional hours meet the review tests'+
        (state==='past'?' in IFS '+utc(review.rest.init):'')+'.':'';
    const note=latest?(newer?'Latest scores and wind from IFS '+utc(review.init)+'. ':
      'Wind and gusts from the same IFS run. ')+(latest.length<rows.length?'Dashes mark past hours. ':'')+
      'Table shows the first warning.':esc(review.message);
    const travel=beforeSetup(rows)?' Setup time unknown. Some hours may be before arrival.':'';
    return additional+'<b>First warning</b><strong>'+esc(interval(review))+'</strong><div>'+esc(camp.name)+'</div>'+
      '<p>'+(f.type==='daytime'?'Remaining daytime':'Two consecutive hours')+' · Average comfort fell from '+
      Wind.num(f.before)+' to '+label(f.after,cutoff)+'.</p>'+
      '<table aria-label="Wind alert at the planned camp"><thead><tr><th>Start</th><th>Saved</th><th>Alert</th>'+
      (newer?'<th>Latest</th>':'')+(latest?'<th>Wind / gust<br>mph</th>':'')+'</tr></thead><tbody>'+
      rows.map(row).join('')+'</tbody></table>'+
      (update?'<p>'+update+'</p>':'')+
      '<small>Alert forecast · IFS '+utc(f.init)+'</small><small>'+note+travel+'</small>'+
      (remaining?'<p>'+remaining+'</p>':'');
  }
  function forecastDetails(){
    if(modal.open)modal.close();
    showForecastTiming(true);
    $('edition').focus({preventScroll:true});
    $('guide').querySelector('.menu').scrollTop=0;
    $('guide').scrollIntoView({block:'nearest'});
  }
  function record(p,checked){
    const move=p.kind==='move',o=p.options;
    const kind={stay:'Saved stay',watch:'Saved watch',move:'Saved move'}[p.kind];
    const stop=({camp,first,last})=>{
      const dates=!first?'Starting camp':first===last?first:first+' – '+last;
      const notes=byId(camp.id)?'<button data-current-camp="'+esc(camp.id)+'" aria-label="Campsite notes for '+esc(camp.name)+'">Notes</button>':
        '<small>Missing from atlas</small>';
      return '<div class="trip-row"><div><small>'+esc(dates)+'</small><strong>'+esc(camp.name)+'</strong></div>'+notes+'</div>';
    };
    const drive=move?'<p>'+(o.road?.km?o.road.km+' km by road (estimate)':'Road distance unknown')+
      ' · <span>'+(o.arrival?'Setup by '+clock(o.arrival.hour)+(o.arrival.hour===17?' or later':''):'Setup time unknown')+'</span></p>':
      p.kind==='watch'?'<p>No alternative to compare.</p>':'';
    return '<section id="savedTrip" aria-label="Saved comparison dates and camps">'+
      '<div class="kicker">'+kind+' · Local dates</div>'+savedTrip.stops.map(stop).join('')+drive+
      (savedTrip.closed&&outlook.status!=='clock'?'<p>The travel window has passed.</p>':'')+
      '<small>Checked against IFS <span>'+utc(checked)+'</span></small></section>';
  }
  const localLabel=h=>h.weekday+' '+h.month+' '+h.day+' at '+clock(h.hour).replace(' ','\u00a0')+
    (h.repeated?' '+h.offset:'');
  const peakLabel=h=>'Gusts to '+Math.round(h.gust)+' mph · '+localLabel(h);
  function earlyDetails(){
    const early=savedTrip?.early;
    if(!early)return '';
    const {until,peak,low,count}=early;
    const start='<b>Wind checks start '+esc(localLabel(until))+'.</b>';
    if(!peak)return start+'<small>Wind before then is unavailable.</small>';
    const button=(key,label)=>'<button class="early-link" data-early="'+key+'" data-utc="'+
      early[key].utc+'" aria-haspopup="dialog">'+esc(label)+' ›</button>';
    return start+'<small>From this hour until then, in local time</small>'+button('peak',peakLabel(peak))+
      (low?button('low','First two scores below 80 in a row · '+localLabel(low)):
       '<small>'+(count===1?'Only this hour remains.':'No two consecutive hours score below 80.')+'</small>')+
      '<small>Current comfort settings. Gust times mark forecast samples. These hours don’t trigger saved alerts.</small>';
  }
  function openEarly(event){
    const link=event.target.closest('[data-early]');
    if(!link)return;
    const {early,utc}=link.dataset,camp=home;
    checkClock();
    if(read()){if(modal.open)view();else check();return}
    const slot=savedTrip?.early?.[early];
    if(!link.isConnected||link.hidden||camp!==home||!slot||String(slot.utc)!==utc)return;
    if(modal.open)modal.close();
    seeMore('wind',slot.dayIndex,camp,slot.utc);
  }
  $('earlyLink').onclick=openEarly;
  body.addEventListener('click',openEarly);
  function locationCard(p){
    const target=byId(p.target),here=savedTrip.location==='destination';
    const canSet=p.kind==='move'&&!here&&Planner.eligible(target)&&
      Planner.pin(target)===Planner.destination(p).pin;
    if(!canSet&&!savedTrip.away)return '';
    const note=here?(p.options.wait?'Saved schedule · '+esc(p.home.name)+' through '+short(p.dates[Planner.departure(p)-1])+
      '. Destination from '+short(leaveDay(p))+'.':'Destination dates · '+span(p)):
      savedTrip.location==='changed'?'This pin differs from the one you saved. Check the current location before comparing again.':
      savedTrip.away?'This comparison starts at '+esc(p.home.name)+'. Your current camp is '+esc(home.name)+'.':'';
    return '<section id="planLocation"><div class="trip-row"><div><small>'+
      (here?'Current camp · Saved destination':canSet?'Saved destination':'Current camp')+'</small><strong>'+
      esc(canSet?target.name:home.name)+'</strong></div>'+
      (canSet?'<button id="setDestination">Set as current camp</button>':'')+'</div>'+
      (note?'<p>'+note+'</p>':'')+(here?'<div id="earlyHours">'+earlyDetails()+'</div>':'')+'</section>';
  }
  function gapNote(entry){
    const gap=Planner.checkGap(entry);
    if(!gap)return '';
    const dates=gap.count===1?utc(gap.first):utc(gap.first)+' through '+utc(gap.last);
    return '<details class="check-gap"><summary>Last gap · '+gap.count+' forecast '+
      (gap.count===1?'run':'runs')+' unchecked</summary><p>This saved plan skipped the IFS '+
      (gap.count===1?'run from ':'runs from ')+dates+
      '. A wind change in between checks could have gone unnoticed.</p></details>';
  }
  let displayedRecovery='';
  function planUpdateAvailable(){
    return outlook.warning&&!$('weatherAction').hidden&&!forecast?.newerFile;
  }
  function recoveryOptions(){
    const available=planUpdateAvailable();
    const label=$('failedCheck').textContent;
    const request=available?'<small id="planRequest">'+(label?esc(label)+'<br>':'')+
      '<span class="retryHint">'+esc($('retryHint').textContent)+'</span>Open-Meteo receives up to '+layers.windPoints.length+
      ' forecast points rounded to 0.01°. Your plan stays here.</small>'+
      '<div class="trip-actions"><button id="planWeather" class="main-action" aria-haspopup="dialog" aria-describedby="planRequest">'+
      (weather.state.attempt?.older?'Get newer run':forecast?.failed?'Retry wind update':'Update wind')+'</button>':'';
    const reason=forecast?.newerFile&&outlook.stale?'A newer atlas is open in this browser. Switch to that tab or reopen the updated file.':
      available&&forecast?.failed&&weather.state.note?weather.state.note:
      available&&outlook.status==='old'?'Wind forecast is '+outlook.age+' hours old.':$('timingNote').textContent;
    return '<p>'+esc(reason)+'</p>'+request+
      '<button id="recoverForecast"'+(available?'':' class="main-action"')+'>Forecast details</button>'+
      (available?'</div>':'');
  }
  function view(){
    resetDrives();
    check();
    if(invalid){display('Saved plans','<p>Stored plan data is unreadable. No decision has been applied.</p>'+maintenance());return}
    if(!history.length){edit();return}
    const {plan:p,flag,checked}=history[0],o=p.options;
    const target=Planner.destination(p);
    const warning=assessment.state!=='held';
    const {reference,compare}=savedTrip;
    const here=savedTrip.location==='destination';
    const compact=here&&!warning&&compare;
    const alert=flag?'<section id="windReview">'+warningDetail(history[0],review)+'</section>':'';
    const paused=!compare&&assessment.state==='paused';
    const message=paused?'Forecast check paused. Original plan shown below.':assessment.message;
    displayedRecovery=compare?'':recoveryOptions();
    const original=reference||p.kind==='move'?
      '<details '+(reference?'':'open ')+'id="originalTrip"><summary>Original comparison'+
        (reference?' <span>IFS '+utc(p.init)+'</span>':'')+'</summary>'+(compact?record(p,checked):'')+verdict(p)+'</details>':
      '<div class="kicker">ORIGINAL COMPARISON</div>'+verdict(p);
    display(warning?'Review your plan':'Your saved plan',
      '<div class="'+(warning?'trip-msg':'trip-reason')+'">'+esc(message)+alert+displayedRecovery+'</div>'+gapNote(history[0])+
      changedCamps(p,assessment.changes)+locationCard(p)+(reference&&!compact?record(p,checked):'')+
      (p.kind==='move'&&!savedTrip.closed&&!savedTrip.away?roadReport(p):'')+driveCheck(p)+original+
      '<p>'+(assessment.state==='due'?'Review was due':'Review')+' at 5 PM on '+esc(p.dates.at(-1))+
        ' at the planned camp. A change in the daily rankings won’t replace this decision.</p>'+
      '<div class="trip-actions">'+(byId(p.target)?'<button id="showTarget"'+(compact?' class="main-action"':'')+'>'+
        (here?'View camp forecast':'View planned camp')+'</button>':'')+
      (compare?'<button id="replan"'+(here?'':' class="main-action"')+'>'+
        (savedTrip.away?'Compare from here':'New comparison')+'</button>':'')+'</div>'+
      '<p><small>'+esc(scopes[o.scope])+' · '+o.radius+' km radius · '+esc(directions[o.direction])+(o.sameCoast?' · Same coast':'')+
      '<br>Wind '+p.prefs.wind+' mph · Gusts '+p.prefs.gust+' mph · Daytime weight '+p.prefs.daytime+'%'+
      '<br>Issued '+utc(p.issued)+' · IFS '+utc(p.init)+(reference?'':'<br>Last checked against IFS '+utc(checked))+'</small></p>'+
      breakdown(p)+details+'<details><summary>When does a plan need review?</summary>'+
      '<p>On opening a newer atlas, we check remaining hours at each planned camp with the saved settings. For a delayed move we monitor all earlier dates at the saved starting camp, then the destination from setup or 9 AM if unknown. A review is flagged for a 20-point daytime drop below 60 with at least three samples left on a date, or two consecutive hours each dropping at least 30 points to below 40.</p>'+
      '<p>Daily picks can change independently. The atlas does not track your movement. Confirm your current location when you compare again.</p></details>'+
      privacy()+maintenance());
    function trialOptions(){
      if(!$('trialKm'))return;
      const value=$('trialKm').value.trim(),hour=$('trialHour').value;
      if(!value&&!hour)return;
      return {origin:p.home.id,destination:p.target,date:leaveDay(p),
        ...(value?{km:Number(value)}:{}),...(hour?{hour:Number(hour)}:{})};
    }
    if($('trialKm')){
      const changed=()=>{
        const active=!!trialOptions();
        $('trialError').hidden=true;
        $('trialKm').removeAttribute('aria-invalid');
        $('driveResult').hidden=true;
        $('driveResult').replaceChildren();
        $('resetTrial').hidden=!active;
        $('beforeDrive').textContent=active?'Test estimates':'Check before leaving';
      };
      $('trialKm').oninput=$('trialHour').onchange=changed;
      $('resetTrial').onclick=()=>{
        $('trialKm').value=$('trialHour').value='';
        changed();
        $('trialKm').focus();
      };
    }
    if($('beforeDrive'))$('beforeDrive').onclick=event=>{
      checkClock();
      if(!event.currentTarget.isConnected)return;
      if(read()){view();return}
      const now=Date.now(),model=Wind.build(forecast,sites,now,p.prefs);
      const trial=trialOptions();
      if(trial&&invalidKm($('trialKm').value.trim(),p.alternatives[0])){
        $('trialKm').setAttribute('aria-invalid','true');
        $('trialError').hidden=false;
        $('trialError').textContent='Enter whole km, at least '+Planner.minimumRoad(p.alternatives[0])+' for these pins.';
        $('trialKm').focus();
        return;
      }
      const result=Planner.checkMove(history[0],sites,model,now,trial,home);
      $('driveResult').hidden=false;
      if(result.setups)showRemaining(p,result,SetupRange.morningReplay(history[0],sites,forecast,model,now,result));
      else{
        $('driveResult').innerHTML=driveResult(p,result);
        if($('tryRoad'))$('tryRoad').onclick=()=>{
          $('trialKm').focus({preventScroll:true});
          $('trialKm').scrollIntoView({block:'center'});
        };
        inspectGains(p,result);
      }
      if(result.state==='remaining')$('driveResult').dataset.firstHour=firstWholeHour(now);
      else delete $('driveResult').dataset.firstHour;
      $('originalTrip').open=!!result.message&&!result.changes;
      $('beforeDrive').textContent=trial?'Test again':'Check again';
    };
    if($('setDestination'))$('setDestination').onclick=event=>{
      checkClock();
      if(!event.currentTarget.isConnected)return;
      if(read()){view();return}
      setHome(target.id);
      $('planLocation')?.scrollIntoView({block:'nearest'});
    };
    if($('showTarget'))$('showTarget').onclick=()=>{
      if(!here){showCamp(target.id);return}
      modal.close();
      seeMore('wind',0,byId(target.id));
    };
    if($('replan'))$('replan').onclick=()=>edit();
    if($('recoverForecast'))$('recoverForecast').onclick=forecastDetails;
    if($('planWeather'))$('planWeather').onclick=()=>updateWind(true);
  }
  const optionList=options=>Object.entries(options).map(([k,label])=>'<option value="'+esc(k)+'">'+esc(label)+'</option>').join('');
  const options=()=>({origin:$('origin').value,...(drive?{drive}:{}),...tripDates($('duration').value),radius:Number($('radius').value),
    direction:$('direction').value,scope:$('planScope').value,sameCoast:$('sameCoast').checked});
  function dateMenu(value,opening=false){
    const input=$('duration'),next=forecastDays($('origin').value);
    const changed=input.dataset.first!==next[0]?.date;
    if(changed){
      input.innerHTML='<option value="" disabled>Choose dates</option>'+stayChoices(next,true);
      input.dataset.first=next[0]?.date||'';
      if(!opening&&value.startsWith('date'))value='';
    }
    input.value=value;
    if(!input.value)input.value='';
    return changed;
  }
  let previewed=null,arrival=null,route=null,drive=null,freeSearch=null;
  // In-memory only. A road estimate or veto must never follow a different trip.
  const drafts=new Map();
  function resetDrives(){
    drafts.clear();
    drive=arrival=route=freeSearch=null;
  }
  const invalidKm=(value,a)=>value!==''&&(!/^\d+$/.test(value)||!Number.isSafeInteger(Number(value))||
    Number(value)<Planner.minimumRoad(a));
  function driveDraftSummary(initial,a){
    const draft=drafts.get(a.id);
    const d=draft?.date===leaveDay(initial)?draft:null;
    const invalid=d&&invalidKm(d.value,a);
    const km=d?.value?Number(d.value):undefined,hour=d?.arrival?.hour;
    const result=invalid||d?.blocked?null:Planner.driveEstimate(a,Planner.remaining(initial),km,hour);
    const status=invalid?'Check distance':d?.blocked?'Ruled out':!result?'Unavailable':
      result.outcome==='distance'?(km-result.limit)+' km over cutoff':
      result.outcome==='hours'?'Too few hours after setup':
      result.outcome==='conditional'?'Set up by '+clock(result.latest):
      !km?riskLabel[risk(initial,a)]||mapLabel(initial,a)||'Check road distance':hour?'Meets tests':'Meets tests even at 5 PM';
    return {km,hour,result,status,invalid};
  }
  function focusChoice(){
    const heading=$('tripChoice')?.querySelector('h3');
    heading?.focus({preventScroll:true});
    heading?.scrollIntoView({block:'center'});
  }
  function backupChoice(p){
    const el=$('backupChoice');
    if(!el)return;
    el.replaceChildren();
    if(freeSearch){
      el.innerHTML='<button type="button" id="backToFree">Back to '+esc(scopes[freeSearch.scope].toLowerCase())+'</button>'+
        '<small>'+esc(freeSearch.name)+' stays ruled out in this comparison.</small>';
      $('backToFree').onclick=event=>{
        checkClock();
        if(!event.currentTarget.isConnected||!freeSearch)return;
        $('planScope').value=freeSearch.scope;
        drive=freeSearch.drive;
        freeSearch=null;
        preview();focusChoice();
      };
      return;
    }
    if(!p.options.road?.blocked)return;
    const declined=new Set([...drafts].filter(([,d])=>d.blocked&&d.date===leaveDay(p)).map(([id])=>id));
    const backup=Planner.paidBackup(sites,outlook,p,declined);
    if(!backup)return;
    const a=backup.lead,{result,status,km}=driveDraftSummary(p,a);
    if(!result||!['conditional','enough'].includes(result.outcome))return;
    const shared=a.cell===p.alternatives[0].cell;
    const original=roadTest(p),paid=roadTest(p,a);
    const sameBasis=!!Planner.roadTotals(layers,p.home,p.alternatives[0])===!!Planner.roadTotals(layers,p.home,a);
    const change=sameBasis&&!km&&!p.options.road.km&&Planner.roadReversal(original,paid);
    el.innerHTML='<button type="button" id="paidBackup"><strong>Compare a paid beach</strong>'+
      '<span>'+esc(a.name)+' · '+Math.round(a.km)+' km direct</span>'+
      (change?'<small class="road-order">The stricter road test makes this drive look '+change+
        ' ('+paid.values[1]+' vs '+original.values[1]+' km). Allowing more unpaved roads reverses the order.</small>':'')+
      '<small>'+esc(a.evidence.fee_detail)+' '+esc(status)+'.'+
      (shared?' Same forecast as the ruled-out camp.':'')+'</small>'+
      (a.evidence.access_alert?'<span class="area-warning">'+esc(a.evidence.access_alert)+'</span>':'')+'</button>';
    $('paidBackup').onclick=event=>{
      checkClock();
      if(!event.currentTarget.isConnected||!route)return;
      freeSearch={scope:p.options.scope,name:p.alternatives[0].name,drive};
      $('planScope').value=backup.scope;
      drive={...route,destination:a.id};
      preview();focusChoice();
    };
  }
  function otherDrives(initial){
    if(initial.kind!=='move')return '';
    const choices=initial.alternatives.filter(a=>!a.misses.length);
    if(choices.length===1)return '';
    const days=Planner.remaining(initial);
    const signed=n=>n>0?'+'+n:String(n);
    const draftsHere=choices.map(a=>driveDraftSummary(initial,a));
    const maps=Planner.roadComparison(choices.map((a,i)=>({
      test:draftsHere[i].result&&!draftsHere[i].km?roadTest(initial,a):null,
      minimum:Planner.minimumRoad(a)
    })));
    const anyMap=maps.rows.some(Boolean);
    const adjusted=maps.rows.every((r,i)=>!r||Planner.roadTotals(layers,initial.home,choices[i]));
    const headline=maps.bothOver?'Every drive exceeds its cutoff in both road tests.':
      maps.over?'Every drive exceeds its cutoff when unpaved roads are limited to the approaches.':'';
    const scene=({status,km},label)=>{
      const value=status==='endpoint'?'No pin match':status==='disconnected'?'No link':
        status==='partial'?'Partial distance':km+' km · '+(status==='over'?'Over':'Fits');
      return '<span class="road-cell '+status+'"><span>'+label+'</span><b>'+value+'</b></span>';
    };
    let ranged=false;
    const option=(a,index)=>{
      const {km,hour,result,status,invalid}=draftsHere[index];
      const pair=maps.rows[index];
      const comparison=pair?'<span class="road-pair">'+scene(pair.limited,'Near camps only')+
        scene(pair.broad,'Unpaved allowed')+'</span>':'';
      const range=result?((result.low===result.high?'':signed(result.low)+' to ')+signed(result.high)+' h'):'';
      if(result&&result.low!==result.high)ranged=true;
      const caution=!result||!km||result.outcome!=='enough';
      const road=invalid||pair||!result?'':km?' · <span>'+km+' km by road</span>':' · <span>Road unknown</span>';
      const hint=pair&&result.outcome==='enough'?'':status;
      const setup=hour?'Setup by '+clock(hour):'Setup unknown';
      const shared=choices.some(b=>b!==a&&b.cell===a.cell);
      const note=shared&&choices.length>2?'Shares a forecast with another drive':
        a.precision==='area'?'Area pin':'Site pin';
      const label=[esc(fee(a)),across(initial.home,a)?'Opposite coast':'',note,
        reportLabel(initial,a),
        a.evidence?.access_alert?'<span class="area-warning">'+esc(a.evidence.access_alert)+'</span>':''].filter(Boolean).join(' · ');
      const open=index?'<button type="button" class="drive-row" data-drive="'+esc(a.id)+'">':'<div class="drive-row selected">';
      return open+'<span class="drive-name">'+(index?'':'<small>Selected</small>')+esc(a.name)+'</span>'+
        '<span class="drive-gain'+(caution?' caution':'')+'">'+(range?'<span>'+range+'</span> ':'')+
        (hint?'<small>'+hint+'</small>':'')+'</span>'+
        '<small class="drive-data"><span>'+Math.round(a.km)+' km direct</span>'+road+' · <span>Cutoff '+Planner.roadLimit(a)+' km</span></small>'+
        comparison+'<small class="drive-data">'+(pair&&!hour?'':'<span>'+setup+'</span> · ')+label+'</small>'+(index?'</button>':'</div>');
    };
    const rows=choices.map(option).join('');
    const shared=sharedDrive(initial);
    const title=shared&&choices.length===2?'Same forecast · Compare both drives':'Compare another drive ('+(choices.length-1)+')';
    return '<details class="drive-list" id="driveList"><summary>'+title+'</summary>'+
      (shared&&choices.length>2?'<p>'+esc(choices[0].name)+' and '+esc(shared.name)+' share a wind forecast. Check access to each camp separately.</p>':'')+
      (headline?'<p class="road-headline">'+headline+(maps.broadFits?' Check which roads you can use.':'')+'</p>':'')+
      '<p><strong>Forecast gain over staying</strong> · A move needs +'+days+' comfortable hours after setup.</p>'+
      '<small>'+(ranged?'Ranges include late arrivals. Low end at 5 PM setup, high end at 9 AM local. ':'')+
      (anyMap?'Map tests use a 1 km pin radius. Fits and Over compare distance only.':'Choose a camp to check its drive.')+'</small>'+rows+
      (anyMap?'<small>The left column limits unpaved rural roads to within 15 km of either camp. '+
        (adjusted?'Totals include straight lines to the road and round up. ':'Some tests can skip the approaches. ')+
        'Check the full one-way distance and access.</small>':'')+
      '<small>Each drive keeps its own estimates. Only saving changes your plan.</small></details>';
  }
  const fingerprint=(p,model)=>JSON.stringify([p.dates,p.target,model.init,p.options,prefs]);
  function pausePreview(){
    const result=$('verdict');
    const failed=outlook.status==='failed';
    result.textContent=failed&&!weather?.state.note&&!forecast?.missingWind?$('timingNote').textContent:
      'New plans paused. '+(failed&&weather?.state.note||$('timingNote').textContent);
    result.insertAdjacentHTML('beforeend','<button class="main-action" id="recoverForecast">Forecast details</button>');
    $('recoverForecast').onclick=forecastDetails;
    result.dataset.paused='true';
  }
  function refresh(campChanged=false){
    // A peer can save a plan and new weather before either notification arrives.
    // Never check or write the old plan over that replacement.
    if(read()&&modal.open){view();return}
    const state=assessment?.state,closed=savedTrip?.closed;
    check();
    if(!modal.open)return;
    if(!$('verdict')){
      const trial=!!savedTrip?.checkDrive&&assessment.state==='held'&&Planner.canTryDrive(history[0].plan);
      const live=s=>s==='current'||s==='due';
      const changed=modal.dataset.timing!==outlook.status&&!(live(modal.dataset.timing)&&live(outlook.status));
      if(campChanged||state!==assessment?.state||closed!==savedTrip?.closed||changed||modal.dataset.issue!==String(outlook.init)||
         trial!==!!$('trialKm')||($('recoverForecast')&&displayedRecovery!==recoveryOptions()))view();
      else{
        if($('windReview'))$('windReview').innerHTML=warningDetail(history[0],review);
        if($('earlyHours'))$('earlyHours').innerHTML=earlyDetails();
      }
      return;
    }
    if(outlook.warning){previewed=null;resetDrives();pausePreview();return}
    if(dateMenu($('duration').value)){
      previewed=null;resetDrives();compareAgain();return;
    }
    if($('verdict').dataset.paused){compareAgain();return}
    if(!previewed&&!route)return;
    // Do not leave yesterday's scores on screen or silently advance the trip.
    const p=Planner.evaluate(sites,outlook,previewed?addTrip(options()):options());
    if(p.kind!=='unavailable'&&(previewed?previewed===fingerprint(p,outlook):route.date===leaveDay(p)))return;
    previewed=null;
    resetDrives();
    compareAgain();
  }
  function compareAgain(){
    delete $('verdict').dataset.paused;
    const message=modal.dataset.issue!==String(outlook.init)?'Wind updated.':'The comparison changed.';
    $('verdict').innerHTML='<p>'+message+' Recheck the dates and travel details.</p>'+
      '<button type="button" id="updatePreview">Compare again</button>';
    $('updatePreview').onclick=preview;
  }
  function addTrip(o){
    if(arrival)o.arrival=arrival;
    if(route){
      const value=$('roadKm').value.trim(),blocked=$('skipDrive').checked;
      if(value||blocked)o.road={...route,km:value?(/^\d+$/.test(value)?Number(value):NaN):null,blocked};
    }
    return o;
  }
  function preview(){
    updateDeadline();
    modal.dataset.issue=String(outlook.init);
    previewed=null;
    const keepBalanceOpen=$('verdict').querySelector('.hour-balance')?.open;
    const keepDays=$('verdict').querySelector('.hour-balance .outing-days')?.open;
    const keepShortOpen=$('verdict').querySelector('.short-stay')?.open;
    const hourView=$('verdict').querySelector('.hour-switch input:checked')?.value;
    const keepScoresOpen=$('verdict').querySelector('.full-scores')?.open;
    const keepEarlierOpen=$('verdict').querySelector('.repeat-check')?.open;
    const keepHoursOpen=!!route&&$('verdict').querySelector('.day-chart')?.open;
    const keepTestOpen=$('verdict').querySelector('.wind-test')?.open;
    const keepDrivesOpen=!!route&&$('driveList')?.open;
    const keepRoadsOpen=!!route&&$('roadNote')?.querySelector('.detour-note')?.open;
    const coast=byId($('origin').value)?.coast;
    const filter=coast==='Inland'?'Inland camps only':coast?coast+' coast only':'Same coast only';
    $('coastLabel').textContent=filter;
    $('tripOptions').querySelector('summary').textContent='More options · '+scopes[$('planScope').value]+
      ($('sameCoast').checked?' · '+filter:'');
    const o=options(),result=$('verdict');
    delete result.dataset.paused;
    if(outlook.warning){pausePreview();return}
    if(!$('duration').value){
      resetDrives();
      result.textContent='Choose a stay of two to seven days. The planner assumes you stay here until it starts.';
      return;
    }
    const initial=Planner.evaluate(sites,outlook,o,{preview:true});
    if(initial.kind==='unavailable'){
      arrival=null;route=null;
      result.textContent=o.origin?initial.reason:'Select your current camp to see the comparison.';
      if(drive&&!outlook.warning&&!outlook.stale)
        result.insertAdjacentHTML('beforeend','<div class="trip-actions"><button type="button" data-drive="">Return to ranked comparison</button></div>');
      return;
    }
    const same=route&&initial.kind==='move'&&route.origin===o.origin&&route.destination===initial.target&&
      route.date===leaveDay(initial)&&$('roadKm');
    // Keep the distance field mounted during edits, including incomplete input on a phone.
    if(!same){
      arrival=null;
      route=initial.kind==='move'?{origin:o.origin,destination:initial.target,date:leaveDay(initial)}:null;
      result.innerHTML='<div id="tripChoice"></div>'+(route?roadEditor(initial)+'<div id="backupChoice"></div>':'')+
        '<div id="tripExtras"></div>'+(route?evidence(initial.alternatives[0],initial.home,true):'')+
        '<div id="tripDetail"></div>';
      if(route){
        const draft=drafts.get(route.destination);
        if(draft&&draft.date===route.date){
          $('roadKm').value=draft.value;
          $('skipDrive').checked=draft.blocked;
          arrival=draft.arrival;
        }
        $('settledBy').value=arrival?.hour??'';
        $('settledBy').onchange=event=>{
          const hour=Number(event.target.value);
          arrival=hour?{...route,hour}:null;
          preview();
        };
        $('roadKm').oninput=preview;
        $('skipDrive').onchange=preview;
      }
    }
    const alt=initial.alternatives[0];
    if(route){
      const min=Planner.minimumRoad(alt),value=$('roadKm').value.trim();
      drafts.set(alt.id,{date:route.date,value,blocked:$('skipDrive').checked,arrival});
      const error=invalidKm(value,alt);
      const limit=Planner.roadLimit(alt);
      $('roadKm').setAttribute('aria-invalid',String(error));
      $('roadError').hidden=!error;
      $('roadError').textContent=error?'Use whole km, at least '+min+' for these pins.':'';
      $('roadBox').classList.toggle('veto',error||$('skipDrive').checked||Number(value)>limit);
      const blocked=$('skipDrive').checked;
      const note=blocked?'Drive ruled out.':!value||error?roadSummary(initial):
        Number(value)>limit?(Number(value)-limit)+' km over the '+limit+' km cutoff.':
        'Distance passes · Daytime cutoff '+limit+' km. '+marginText(limit,Number(value));
      $('roadNote').innerHTML=esc(note)+(!error&&!blocked&&!value?detourNote(initial):'');
      const roads=$('roadNote').querySelector('.detour-note');
      if(same&&keepRoadsOpen&&roads)roads.open=true;
      if(error){
        backupChoice(initial);
        $('tripChoice').innerHTML=choice(initial,{invalidDistance:true});
        $('tripExtras').innerHTML=otherDrives(initial)+comparisonDetails(initial,true);
        if(keepDrivesOpen&&$('driveList'))$('driveList').open=true;
        $('tripDetail').textContent='';
        return;
      }
    }
    addTrip(o);
    const p=o.arrival||o.road?Planner.evaluate(sites,outlook,o,{preview:true}):initial;
    if(p.kind==='unavailable'){$('tripChoice').textContent='';$('tripExtras').textContent='';$('tripDetail').textContent=p.reason;return}
    previewed=fingerprint(p,outlook);
    const warning=Planner.roadWarning(layers,sites,p);
    $('tripChoice').innerHTML=choice(p,{warning:warning||PickFit.road(p,p.target,layers,sites)});
    backupChoice(p);
    $('tripExtras').innerHTML=previousCheck(p)+otherDrives(initial)+comparisonDetails(p);
    if(keepEarlierOpen&&same&&result.querySelector('.repeat-check'))result.querySelector('.repeat-check').open=true;
    if(keepBalanceOpen&&same&&result.querySelector('.hour-balance'))result.querySelector('.hour-balance').open=true;
    if(keepDays&&same&&result.querySelector('.hour-balance .outing-days'))
      result.querySelector('.hour-balance .outing-days').open=true;
    if(keepShortOpen&&same&&result.querySelector('.short-stay'))result.querySelector('.short-stay').open=true;
    if(same&&hourView){
      const tab=result.querySelector('.hour-switch input[value="'+hourView+'"]');
      if(tab)tab.checked=true;
    }
    if(keepScoresOpen&&same&&result.querySelector('.full-scores'))result.querySelector('.full-scores').open=true;
    if(keepDrivesOpen&&$('driveList'))$('driveList').open=true;
    const chart=result.querySelector('.day-chart');
    if(chart&&same&&keepHoursOpen)chart.open=true;
    if(p.kind==='watch')offerComparisons(p);
    const cutoff=Planner.setupCutoff(p);
    const decision=cutoff?'Set up by '+clock(cutoff)+' on '+leaveDay(p).split(',')[0]+' at '+alt.name:
      p.kind==='move'?moveTitle(p,alt.name,warning):(p.kind==='stay'?'Stay at ':'Watch ')+p.home.name;
    const jump=p.kind==='stay'&&$('driveList')?'<button type="button" id="seeDrives" aria-controls="driveList">See other drives</button>':'';
    $('tripDetail').innerHTML=tripDetail(p,true)+'<div class="trip-actions'+(warning?' long-drive':'')+'">'+jump+'<div class="save-choice"><strong>'+esc(decision)+
      '</strong><small>Review '+short(p.dates.at(-1))+' · 5 PM local</small></div>'+
      saveRoadNote(warning)+'<button id="savePlan" class="main-action"'+(warning?' aria-describedby="roadAdvice"':'')+'>'+
      (history.length?'Replace saved plan':p.alternatives.length?'Save plan':'Watch this camp')+'</button></div>'+breakdown(p);
    if($('enterRoad'))$('enterRoad').onclick=()=>{
      $('roadKm').focus({preventScroll:true});
      $('roadKm').scrollIntoView({block:'center'});
    };
    if($('compareRoads'))$('compareRoads').onclick=()=>{
      const table=$('roadNote').querySelector('.surface-test');
      table.open=true;
      const summary=table.querySelector('summary');
      summary.focus({preventScroll:true});
      summary.scrollIntoView({block:'center'});
    };
    const test=result.querySelector('.wind-test');
    if(test&&keepTestOpen)test.open=true;
    if(jump)$('seeDrives').onclick=()=>{
      const list=$('driveList');
      list.open=true;
      const summary=list.querySelector('summary');
      summary.focus({preventScroll:true});
      summary.scrollIntoView({block:'center'});
    };
    $('savePlan').onclick=commit;
  }
  function commit(event){
    // Recheck shared wind even if this click beats the storage event.
    checkClock();
    if(!event.currentTarget.isConnected||!previewed)return;
    if(read()){view();return}
    const now=Date.now(),fresh=Wind.build(forecast,sites,now,prefs);
    if(fresh.status!==outlook.status||fresh.hour!==outlook.hour){
      refreshScores(now);
      if(fresh.warning||!$('savePlan'))return;
    }
    const o=addTrip(options());
    const p=Planner.issue(sites,fresh,o,now);
    if(p.kind==='unavailable'){$('verdict').textContent=p.reason;return}
    if(previewed!==fingerprint(p,fresh)){
      refreshScores();preview();$('verdict').insertAdjacentHTML('afterbegin','<p class="trip-msg">The comparison changed. Check the new dates before saving.</p>');return;
    }
    history=[{plan:p,checked:p.init},...history].slice(0,30);
    save();view();
  }
  function edit(id,fromHome=false,request=null){
    if(invalid){view();return}
    resetDrives();
    const saved=history[0]?.plan;
    if(request&&!saved){
      drive=request.drive;
      if(request.hour!==undefined)drafts.set(drive.destination,{date:drive.date,value:'',blocked:false,
        arrival:{...drive,hour:request.hour}});
    }
    const o=fromHome?homeOptions():saved?.options||homeOptions();
    const selection=id||!saved?pickedWindow(id):String(Planner.remaining(saved));
    display('Stay or move?',
      '<div id="tripInputs"><div class="trip-inputs">'+
      '<label>Current camp<select id="origin"><option value="">Choose your current camp</option>'+
      origins.map(s=>'<option value="'+esc(s.id)+'">'+esc(s.name)+' · '+esc(s.region)+'</option>').join('')+'</select></label>'+
      '<label>Compare dates<select id="duration"></select></label>'+
      '<label>Straight-line radius<select id="radius">'+Planner.radii.map(n=>'<option value="'+n+'">'+n+' km</option>').join('')+'</select></label></div>'+
      '<details id="tripOptions"><summary>More options</summary><div class="trip-inputs">'+
      '<label>Travel direction<select id="direction">'+optionList(directions)+'</select></label>'+
      '<label>Alternatives<select id="planScope">'+optionList(scopes)+'</select></label>'+
      '<label class="same"><input type="checkbox" id="sameCoast"> <span id="coastLabel"></span></label></div>'+
      '</details></div>'+
      '<div id="verdict" aria-live="polite"></div>'+details+
      '<p><small>Only campgrounds and dispersed camps without a hold are available. This comparison uses its own filters. Distances are straight lines. New wind downloads check the saved plan when opened here.</small></p>'+
      privacy()+(saved?'<div class="trip-actions"><button id="cancelEdit">Back to saved plan</button></div>':''));
    $('origin').value=id||(savedTrip?.away&&home?home.id:'');
    dateMenu(selection,true);$('radius').value=o.radius;$('direction').value=o.direction;
    $('planScope').value=o.scope;$('sameCoast').checked=o.sameCoast;
    let previousStart=stayWindow($('duration').value).start;
    $('tripInputs').onchange=event=>{
      if(freeSearch){
        if(event.target.id==='planScope')drive=null;
        freeSearch=null;
      }
      if(event.target.id==='origin'){
        resetDrives();
        dateMenu($('duration').value);
      }
      const start=stayWindow($('duration').value).start;
      if(start!==previousStart)resetDrives();
      previousStart=start;
      preview();
    };
    if(saved)$('cancelEdit').onclick=view;
    preview();
    if(!$('origin').value)$('origin').focus({preventScroll:true});
    else if(!selection)$('duration').focus({preventScroll:true});
  }
  body.addEventListener('click',event=>{
    const jump=event.target.closest('button[data-end-map]');
    if(jump){
      const panel=body.querySelector('.camp-notes .map-check');
      const tab=panel&&Array.from(panel.querySelectorAll('.pin-controls button[data-place]'))
        .find(b=>b.dataset.place===jump.dataset.endMap);
      if(!tab)return;
      const original=panel.closest('#originalTrip');
      if(original)original.open=true;
      panel.open=true;
      if(tab.getAttribute('aria-pressed')!=='true')tab.click();
      tab.focus({preventScroll:true});
      const back=panel.querySelector('.back-to-drive')||document.createElement('button');
      back.type='button';
      back.className='back-to-drive';
      back.textContent='Back to drive';
      back.onclick=()=>{
        const field=jump.isConnected?jump:$('roadKm')||$('trialKm')||$('closeTrip');
        field.focus({preventScroll:true});
        field.scrollIntoView({block:'center'});
      };
      panel.querySelector('summary').after(back);
      panel.scrollIntoView({block:'start'});
      return;
    }
    const selection=event.target.closest('button[data-drive]');
    if(selection){
      const destination=selection.dataset.drive;
      freeSearch=null;
      drive=destination?{...route,destination}:null;
      preview();
      focusChoice();
      return;
    }
    const button=event.target.closest('button[data-current-camp]');
    if(button)showCamp(button.dataset.currentCamp,'about');
  });
  $('closeTrip').onclick=()=>modal.close();
  $('tripButton').onclick=()=>{
    checkClock();
    if(!invalid&&!history.length&&outlook.warning)forecastDetails();
    else if(!invalid&&!history.length&&home){
      edit(home.id,true);
      if($('tripChoice')?.querySelector('.road-long'))focusChoice();
    }
    else view();
  };
  // A plan replaced in another atlas tab takes precedence over an old preview.
  window.addEventListener('storage',event=>{
    if((event.key!==key&&event.key!==null)||!read())return;
    if(modal.open)view();
    else check();
  });
  read();check();
  function checkTravelClock(now){
    if(savedTrip&&savedTrip.closed!==Planner.driveClosed(history[0].plan,now)){refresh();return}
    if(!travelHours.hidden&&travelHours.dataset.firstHour!==firstWholeHour(now)){
      refresh();
      return;
    }
    // A check made exactly on the hour includes that slot. A moment later
    // the first whole hour can change before the forecast clock ticks again.
    const result=$('driveResult');
    if(modal.open&&result?.dataset.firstHour&&result.dataset.firstHour!==firstWholeHour(now)){
      result.textContent='Time has passed. Check again for the remaining hours.';
      delete result.dataset.firstHour;
    }
  }
  return {edit,refresh,checkTravelClock,showHome,fromHome,mapDrive};
})();
