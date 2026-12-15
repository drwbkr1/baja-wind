// Private browser state only. The generated atlas has no location or network API.
const tripPlanner=(()=>{
  const key='baja.wind.plans.v1',modal=$('tripDialog'),body=$('tripContent');
  const origins=sites.filter(Planner.eligible).sort((a,b)=>b.lat-a.lat);
  const byId=id=>sites.find(s=>s.id===id);
  const utc=t=>new Date(t).toISOString().slice(0,16).replace('T',' ')+' UTC';
  const short=d=>esc(d.split(',')[0]);
  const span=p=>short(p.dates[0])+' – '+short(p.dates.at(-1));
  const fee=s=>fees[s.fee]?.[0]||'Confirm fee';
  const directions={either:'Either way',south:'Southbound',north:'Northbound'};
  const scopes={free:'Free camps',beach:'Free beach camps',all:'All camps'};
  const reasons={
    'already-comfortable':'Your camp already averages at least 80 for daytime comfort.',
    destination:'The alternative still scores below 60 for daytime comfort.',
    daytime:'The daytime gain is too small for the distance and direction.',
    general:'General comfort improves by less than 10 points.',
    hours:'You would gain less than one comfortable daytime hour per day on average.',
    consistency:'Most days need to improve by at least 10 daytime points.',
    'worse-day':'At least one day loses more than 10 daytime points.'
  };
  let history=[],assessment=null,persistent=true,invalid=false;
  function read(){
    let raw;
    try{raw=localStorage.getItem(key)}catch{persistent=false;return}
    if(!raw)return;
    try{
      const stored=JSON.parse(raw);
      if(!Array.isArray(stored)||stored.length>30||!stored.every(Planner.validEntry))throw Error();
      history=stored;
    }catch{invalid=true}
  }
  function save(){
    try{
      if(history.length)localStorage.setItem(key,JSON.stringify(history));
      else localStorage.removeItem(key);
      persistent=true;
    }catch{persistent=false}
  }
  function check(){
    const last=history[0];
    const title=$('tripTitle'),status=$('tripStatus'),open=$('tripButton');
    if(!last){
      $('trip').dataset.state=invalid?'paused':'empty';
      title.textContent='Stay or move?';
      status.textContent=invalid?'Saved plans could not be read. Clear them to start a new comparison.':
        'Choose your current camp to compare the next three days. Daily rankings won’t change a saved plan.';
      open.textContent=invalid?'Review storage':'Compare camps';
      assessment=null;
      return;
    }
    assessment=Planner.assess(last,sites,outlook);
    if(assessment.entry!==last){history[0]=assessment.entry;save()}
    const p=last.plan,target=Planner.destination(p);
    const labels={worse:'Review now',due:'Review due',access:'Check access',paused:'Check paused'};
    const headline=p.kind==='move'?'Consider moving to '+target.name:
      p.alternatives.length?'Stay at '+target.name:'Watching '+target.name;
    title.textContent=assessment.state==='held'?headline:labels[assessment.state]+' · '+target.name;
    $('trip').dataset.state=assessment.state;
    status.textContent=(assessment.state==='held'?
      (p.kind==='move'?'From '+p.home.name+' · ':p.alternatives.length?'':'No comparable alternative · ')+
      p.dates[0].split(',')[0]+' – '+p.dates.at(-1).split(',')[0]+' · Review at 5 PM on '+p.dates.at(-1).split(',')[0]+' local time.'
      :assessment.message)+(persistent?'':' Browser storage is unavailable. This tab only.');
    open.textContent=assessment.state==='held'?'View plan':'Review plan';
  }
  const details='<details><summary>When is moving worth it?</summary>'+
    '<p>Start with staying. Compare the next complete local dates with other camping leads in a different forecast cell. A move must meet every test.</p>'+
    '<ul><li>Current Daytime below 80 and destination Daytime at least 60.</li>'+
    '<li>Gain 15 Daytime points plus 1 per 20 km. Add 5 more for backtracking over 0.1° of latitude.</li>'+
    '<li>Gain 10 General points and average at least one extra daytime hour scoring 80+ per day.</li>'+
    '<li>Gain 10 Daytime points on most days. No day can lose more than 10.</li></ul>'+
    '<p>We rank qualifying camps by daytime comfort after distance and direction costs. Close ties favor free then nearer sites. These are provisional preferences. Travel time and road conditions are unknown.</p>'+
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
    if(!modal.open)modal.showModal();
    modal.scrollTop=0;controls();
  }
  function card(s,label,chosen,p){
    return '<div class="choice'+(chosen?' chosen':'')+'"><div class="kicker">'+label+'</div><strong>'+esc(s.name)+'</strong>'+
      '<small>'+esc(fee(s))+' · '+(s.precision==='area'?'Area pin':'Site pin')+(s.km!=null?' · '+Math.round(s.km)+' km direct':'')+'</small>'+
      '<div class="trip-metrics"><span class="daytime"><b>'+Wind.num(s.daytime)+'</b>Daytime</span>'+
      '<span class="general"><b>'+Wind.num(s.general)+'</b>General</span><span><b>'+s.hours+'<small> / '+p.dates.length*8+'</small></b>Hours at 80+</span></div></div>';
  }
  function verdict(p){
    const best=p.alternatives[0],move=p.kind==='move';
    const headline=move?'Consider moving to '+best.name:best?'Stay at '+p.home.name:'No comparable camp found';
    let why='Try a larger radius or include more camps. You can still save the current forecast to watch for worsening wind.';
    if(best){
      why=move?'Gain '+Wind.num(best.gain)+' Daytime points and '+Wind.num(best.generalGain)+' General points, with '+
        best.hoursGained+' additional daytime hours at 80+ over '+p.dates.length+' days. Gains use unrounded scores.':reasons[best.misses[0]];
    }
    return '<div class="trip-row"><h3>'+esc(headline)+'</h3><small>'+span(p)+'</small></div>'+
      '<div class="compare-cards">'+card(p.home,'Current camp',best&&!move,p)+(best?card(best,move?'Suggested camp':'Best alternative',move,p):'')+'</div>'+
      '<p class="trip-reason">'+esc(why)+'</p>'+
      (move&&best.coast!==p.home.coast?'<p class="trip-msg">Different coasts or regions. The road trip may be much longer than the map distance.</p>':'')+
      '<small>Check actual driving time, access, overnight permission and fees before committing.</small>';
  }
  function breakdown(p){
    const alt=p.alternatives[0];
    const row=s=>'<td>'+Wind.num(s.daytime)+'</td><td>'+Wind.num(s.general)+'</td><td>'+s.hours+'</td>';
    const lines=p.home.daily.map((d,i)=>'<tr><td>'+short(d.date)+'</td>'+row(d)+(alt?row(alt.daily[i]):'')+'</tr>').join('');
    const columns='<th>Day</th><th>Gen.</th><th>Hrs</th>';
    const results=p.alternatives.map(a=>'<tr><td>'+esc(a.name)+'</td><td>'+Math.round(a.km)+'</td>'+row(a)+'</tr>').join('');
    const diff=alt?'For '+esc(alt.name)+', the required daytime gain is '+(15+alt.cost).toFixed(1)+
      ' points'+(alt.backtrack?' including the 5-point backtracking cost':'')+'. Forecast gain is '+alt.gain.toFixed(1)+'.':'';
    return '<details><summary>Daily comparison · '+p.alternatives.length+' alternative'+(p.alternatives.length===1?'':'s')+'</summary>'+
      '<p>Daytime, General and daytime hours at 80+ for each date. Values are rounded for display.</p>'+
      '<table><thead><tr><th></th><th colspan="3">Current</th>'+(alt?'<th colspan="3">Alternative</th>':'')+
      '</tr><tr><th>Date</th>'+columns+(alt?columns:'')+'</tr></thead><tbody>'+lines+'</tbody></table>'+
      '<p>'+diff+'</p>'+(alt?'<table><thead><tr><th>Alternatives</th><th>km</th>'+columns+'</tr></thead><tbody>'+results+'</tbody></table>':'')+'</details>';
  }
  function showCamp(id){
    const s=byId(id);
    if(!s)return;
    modal.close();
    if(!visible.includes(s))$('reset').click();
    tab='wind';choose(s,true);
    const b=$('list').querySelector('[aria-pressed=true]');
    if(b)$('panel').scrollTop=b.offsetTop-$('list').offsetTop;
    $('detail').scrollIntoView({block:'nearest'});
  }
  function view(){
    check();
    if(invalid){display('Saved plans','<p>Stored plan data is unreadable. No decision has been applied.</p>'+maintenance());return}
    if(!history.length){edit();return}
    const {plan:p,flag,checked}=history[0],o=p.options;
    const target=Planner.destination(p);
    const warning=assessment.state!=='held';
    const alert=flag?'<p>'+short(flag.date)+' · '+(flag.type==='daytime'?'Remaining daytime':'Two consecutive hours')+
      ' fell from '+Wind.num(flag.before)+' to '+Wind.num(flag.after)+' at the planned camp. No substitute was selected.</p>':'';
    display(warning?'Review your plan':'Your saved plan',
      '<div class="'+(warning?'trip-msg':'trip-reason')+'">'+esc(assessment.message)+alert+'</div>'+
      '<div class="kicker">ORIGINAL COMPARISON</div>'+verdict(p)+
      '<p>Review at 5 PM on '+esc(p.dates.at(-1))+' at the planned camp. A change in the daily rankings won’t replace this decision.</p>'+
      '<div class="trip-actions">'+(byId(p.target)?'<button id="showTarget">View planned camp</button>':'')+
      '<button id="replan" class="main-action">New comparison</button></div>'+
      '<p><small>'+esc(scopes[o.scope])+' · '+o.radius+' km radius · '+esc(directions[o.direction])+(o.sameCoast?' · Same coast':'')+
      '<br>Wind '+p.prefs.wind+' mph · Gusts '+p.prefs.gust+' mph · Daytime weight '+p.prefs.daytime+'%'+
      '<br>Issued '+utc(p.issued)+' · IFS '+utc(p.init)+'<br>Last checked against IFS '+utc(checked)+'</small></p>'+
      breakdown(p)+details+'<details><summary>When does a plan need review?</summary>'+
      '<p>On opening a newer atlas, only the original target and remaining hours are checked with the saved settings. A review is flagged for a 20-point daytime drop below 60 with at least three samples left on a date, or two consecutive hours each dropping at least 30 points to below 40.</p>'+
      '<p>Daily picks can change independently. The atlas does not track your movement. Confirm your current location when you compare again.</p></details>'+
      privacy()+maintenance());
    if($('showTarget'))$('showTarget').onclick=()=>showCamp(target.id);
    $('replan').onclick=()=>edit();
  }
  const optionList=options=>Object.entries(options).map(([k,label])=>'<option value="'+esc(k)+'">'+esc(label)+'</option>').join('');
  const options=()=>({origin:$('origin').value,days:Number($('duration').value),radius:Number($('radius').value),
    direction:$('direction').value,scope:$('planScope').value,sameCoast:$('sameCoast').checked});
  let previewed=null;
  function preview(){
    previewed=null;
    const o=options(),result=$('verdict');
    if(!o.origin){result.textContent='Select your current camp to see the comparison.';return}
    const p=Planner.evaluate(sites,outlook,o);
    if(p.kind==='unavailable'){result.textContent=p.reason;return}
    previewed=JSON.stringify([p.dates,p.target,outlook.init,p.options,prefs]);
    result.innerHTML=verdict(p)+'<div class="trip-actions"><small>Review '+short(p.dates.at(-1))+' · 5 PM local</small>'+
      '<button id="savePlan" class="main-action">'+(history.length?'Replace saved plan':p.alternatives.length?'Save plan':'Watch this camp')+'</button></div>'+breakdown(p);
    $('savePlan').onclick=commit;
  }
  function commit(){
    const now=Date.now(),fresh=Wind.build(forecast,sites,now,prefs);
    const p=Planner.issue(sites,fresh,options(),now);
    if(p.kind==='unavailable'){$('verdict').textContent=p.reason;return}
    if(previewed!==JSON.stringify([p.dates,p.target,fresh.init,p.options,prefs])){
      refreshScores();preview();$('verdict').insertAdjacentHTML('afterbegin','<p class="trip-msg">The comparison changed. Check the new dates before saving.</p>');return;
    }
    history=[{plan:p,checked:p.init},...history].slice(0,30);
    save();view();
  }
  function edit(id){
    if(invalid){view();return}
    const saved=history[0]?.plan;
    const o=saved?.options||{...Planner.defaults,scope:$('price').value==='beach'?'beach':'free'};
    display('Stay or move?',
      '<p>Compare the next full local days. Staying is the default. Browsing the map and changing filters won’t alter your plan.</p>'+
      '<div class="trip-inputs" id="tripInputs">'+
      '<label>Current camp<select id="origin"><option value="">Choose your current camp</option>'+
      origins.map(s=>'<option value="'+esc(s.id)+'">'+esc(s.name)+' · '+esc(s.region)+'</option>').join('')+'</select></label>'+
      '<label>Planning window<select id="duration">'+[2,3,4,5,6,7].map(n=>'<option value="'+n+'">'+n+' full days</option>').join('')+'</select></label>'+
      '<label>Straight-line radius<select id="radius">'+[25,50,100,150,200,300].map(n=>'<option value="'+n+'">'+n+' km</option>').join('')+'</select></label>'+
      '<label>Travel direction<select id="direction">'+optionList(directions)+'</select></label>'+
      '<label>Alternatives<select id="planScope">'+optionList(scopes)+'</select></label>'+
      '<label class="same"><input type="checkbox" id="sameCoast"> Same coast or inland region only</label></div>'+
      '<div id="verdict" aria-live="polite"></div>'+details+
      '<p><small>Only campgrounds and dispersed camps without a hold are available. This comparison uses its own filters. Distances are straight lines. Reload the atlas after a forecast refresh to check a saved plan.</small></p>'+
      privacy()+(saved?'<div class="trip-actions"><button id="cancelEdit">Back to saved plan</button></div>':''));
    $('origin').value=id||'';
    $('duration').value=o.days;$('radius').value=o.radius;$('direction').value=o.direction;
    $('planScope').value=o.scope;$('sameCoast').checked=o.sameCoast;
    $('tripInputs').onchange=preview;
    if(saved)$('cancelEdit').onclick=view;
    preview();
    if(!id)$('origin').focus({preventScroll:true});
  }
  $('closeTrip').onclick=()=>modal.close();
  $('tripButton').onclick=view;
  // A plan replaced in another atlas tab takes precedence over an old preview.
  window.addEventListener('storage',event=>{
    if(!persistent||(event.key!==key&&event.key!==null))return;
    history=[];invalid=false;read();
    if(modal.open)view();
    else check();
  });
  read();check();
  return {edit,check};
})();
