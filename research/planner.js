// Rank by wind first. Trip details can veto only the proposed drive.
const Planner = (W => {
  const VERSION = 1;
  const HOUR = 3600000;
  const radii = Object.freeze([25,50,100,150,200,300]);
  const defaults = Object.freeze({days:3, radius:100, direction:'either', scope:'free', sameCoast:false});
  const eligible = s => !!s && W.camping(s) && s.review==='check_local';
  const free = s => ['free_verified','free_reported'].includes(s.fee_status);
  const avg = xs => xs.reduce((a,b)=>a+b,0)/xs.length;
  const pin = s => [s.state,s.lat,s.lon].join(',');
  const accessFields = ['access_notes','overnight_evidence','fee_detail'];
  const evidenceFields = [...accessFields,'source_date','checked_on','source_url','check_url'];
  // Earlier snapshots lack access_alert. Keep it optional without changing the v1 record.
  const evidence = s=>({...Object.fromEntries(evidenceFields.map(k=>[k,String(s[k]??'')])),
    ...(s.access_alert?{access_alert:s.access_alert}:{})});
  const text = value=>String(value??'').trim().replace(/\s+/g,' ');
  const issueError = reason => ({kind:'unavailable',reason});
  const calendar = grid=>grid.extraDate?[...grid.days,grid.extraDate]:grid.days;
  const matching = (grid,dates)=>dates.map(date=>calendar(grid).slice(1).find(d=>d.date===date));
  // Old plans store a one-day delay as true. Longer stays at the origin
  // use an explicit count, leaving at least two full dates for the move.
  const delay = o=>o.wait===true?1:o.wait===false||o.wait===undefined?0:o.wait;
  const departure = p=>delay(p.options);
  const remaining = p=>p.dates.length-departure(p);
  const point = s => s && Number.isFinite(s.lat) && Number.isFinite(s.lon);
  function distance(a,b){
    const rad=Math.PI/180;
    const h=Math.sin((a.lat-b.lat)*rad/2)**2+
      Math.cos(a.lat*rad)*Math.cos(b.lat*rad)*Math.sin((a.lon-b.lon)*rad/2)**2;
    return 12742*Math.asin(Math.min(1,Math.sqrt(h)));
  }
  // Browse around a fixed camp even if a fee or coast filter hides the center.
  // The center qualifies for the results only under the same filters as other pins.
  function nearby(sites,center,radius){
    if(!eligible(center)||!point(center)||!radii.includes(radius))return [];
    return sites.filter(s=>point(s)&&distance(center,s)<=radius);
  }
  // Sites already match every filter except distance. Count returned grid points
  // before the three-card limit. Never offer a radius that breaks the date comparison.
  function searchPoints(sites,center,radius,model,day,metric,length=1){
    if(!eligible(center)||!point(center)||!radii.includes(radius))return null;
    const cell=s=>model.bySite[s.id].cell;
    function at(km){
      const rows=nearby(sites,center,km);
      const {periods}=W.scoredCamps(rows,model,day,metric,length);
      if(!periods)return null;
      const camps=[...periods.keys()];
      return {camps,points:new Set(camps.map(cell))};
    }
    const current=at(radius);
    if(!current)return null;
    const summary={camps:current.camps.length,points:current.points.size};
    if(summary.points>1)return summary;
    for(const km of radii){
      if(km<=radius)continue;
      const wider=at(km);
      if(!wider||wider.points.size<=summary.points)continue;
      const added=wider.camps.filter(s=>!current.points.has(cell(s)));
      const nearest=added.reduce((a,b)=>distance(center,a)<=distance(center,b)?a:b);
      summary.next={radius:km,points:wider.points.size,km:distance(center,nearest),coast:nearest.coast};
      break;
    }
    return summary;
  }
  // Sample the straight-line limit on the same sphere as distance(), then
  // project those positions in the map. Membership never uses screen pixels.
  function boundary(center,radius){
    if(!eligible(center)||!point(center)||!radii.includes(radius))return [];
    const rad=Math.PI/180,lat=center.lat*rad,d=radius/6371;
    return Array.from({length:72},(_,i)=>{
      const bearing=i*5*rad;
      const y=Math.asin(Math.sin(lat)*Math.cos(d)+Math.cos(lat)*Math.sin(d)*Math.cos(bearing));
      const dx=Math.atan2(Math.sin(bearing)*Math.sin(d)*Math.cos(lat),Math.cos(d)-Math.sin(lat)*Math.sin(y));
      return {lat:y/rad,lon:center.lon+dx/rad};
    });
  }
  function validOptions(o){
    return Number.isInteger(o.days)&&o.days>=2&&o.days<=7&&Number.isFinite(o.radius)&&o.radius>0&&o.radius<=300&&
      typeof o.scope==='string'&&Object.hasOwn(W.feeFilters,o.scope)&&['north','south','either'].includes(o.direction)&&
      typeof o.sameCoast==='boolean'&&(o.wait===undefined||typeof o.wait==='boolean'||
        Number.isInteger(o.wait)&&o.wait>=2)&&delay(o)<=o.days-2;
  }
  const complete=W.complete;
  function totals(daily){
    return {
      daytime:avg(daily.map(d=>d.daytime)),general:avg(daily.map(d=>d.general)),
      hours:daily.reduce((n,d)=>n+d.hours,0)};
  }
  const comfortableSlots=d=>d.hours.filter(h=>h.hour>=9&&h.hour<17&&h.score>=W.comfortCutoff).map(h=>h.hour);
  function scoresForDays(days,start){
    const daily=days.map(d=>({date:d.date,daytime:d.comfort.daytime,general:d.comfort.general,
      hours:d.comfort.comfortable,wind:d.mean,gust:d.peak,
      slots:comfortableSlots(d)}));
    return {daily,firstComfort:daily[start].slots,...totals(daily.slice(start))};
  }
  function summarize(s,cell,days,start){
    return {id:s.id,name:s.name,cell,pin:pin(s),fee:s.fee_status,coast:s.coast,precision:s.precision,
      evidence:evidence(s),...scoresForDays(days,start)};
  }
  const validHour=h=>Number.isInteger(h)&&h>=9&&h<=17;
  // A comparison for the open card, even if the planner prefers a different
  // destination. Use the requested local dates at both ends, including day one.
  function outing(home,site,model,dates,setup,start){
    if(!eligible(home)||!eligible(site)||home.id===site.id||!point(home)||!point(site)||
       !model||model.stale||model.warning||!Array.isArray(dates)||!dates.length||dates.length>7||
       new Set(dates).size!==dates.length||dates.some(d=>typeof d!=='string'||!d)||
       (setup!==undefined&&!validHour(setup))||
       (start!==undefined&&(!validHour(start)||start>15)))return null;
    const a=model.bySite?.[home.id],b=model.bySite?.[site.id];
    if(!a?.cell||!b?.cell||a.cell===b.cell)return null;
    return outingHours(home,site,a,b,dates,setup,start);
  }
  // A private camp is a hypothetical starting point only. Its separate
  // weather cache may be ahead of or behind the catalog, even when both work.
  function fromPin(pin,site,local,catalog,setup,now=Date.now()){
    const hold=reason=>({reason});
    if(!point(pin)||!/^camp-[a-f0-9]{32}$/.test(pin.id)||!eligible(site)||!point(site)||
       site.id===pin.id||(setup!==undefined&&!validHour(setup)))
      return hold('Choose a listed camp and a setup time.');
    const usable=m=>m&&!m.warning&&!m.stale&&['current','due'].includes(m.status)&&
      Number.isFinite(m.init)&&m.hour===Math.floor(now/HOUR)&&now<m.pause&&now>=m.fetched-300000;
    if(!usable(local))return hold('Check this pin’s wind before comparing.');
    if(!usable(catalog))return hold('Check the atlas wind in Menu → Forecast & updates.');
    if(local.init!==catalog.init)return hold(local.init<catalog.init?
      'Different runs. Update this pin’s wind to match the atlas.':
      'Different runs. Update the atlas in Menu → Forecast & updates.');
    if(!Object.keys(W.defaults).every(k=>Number.isFinite(local.prefs?.[k])&&local.prefs[k]===catalog.prefs?.[k]))
      return hold('Reopen the pin to match your comfort settings.');
    const a=local.bySite?.[pin.id],b=catalog.bySite?.[site.id];
    if(!a?.cell||!b?.cell)return hold('Missing wind for one of these camps.');
    if(a.cell===b.cell)return hold('Same forecast point. This run cannot distinguish the two camps.');
    const dates=a.days?.slice(1,6).map(d=>d?.date);
    const result=dates?.length===5&&dates.every(Boolean)&&new Set(dates).size===5&&
      outingHours(pin,site,a,b,dates,setup);
    if(!result)return hold('Need five complete dates at both camps starting tomorrow at this pin.');
    return {...result,days:a.days.slice(1,6)};
  }
  function outingHours(home,site,a,b,dates,setup,start){
    function slots(grid){
      if(!Array.isArray(grid.days))return null;
      const first=grid.days.findIndex(d=>d?.date===dates[0]);
      if(first<1||first+dates.length>8)return null;
      const days=grid.days.slice(first,first+dates.length);
      if(days.length!==dates.length||!days.every((d,i)=>complete(d)&&d.date===dates[i]&&
          (!i||d.hours[0].utc===days[i-1].hours.at(-1).utc+HOUR)&&
          d.hours.filter(h=>h.hour>=9&&h.hour<17).every((h,j)=>h.hour===9+j)))return null;
      return days.map(comfortableSlots);
    }
    const here=slots(a),there=slots(b);
    if(!here||!there)return null;
    function count(days,ready){
      let hours=0,opportunities=0;
      for(const [i,list] of days.entries()){
        const available=i?list:list.filter(h=>h>=ready);
        hours+=available.length;
        if(W.twoHourStarts(available).some(r=>start===undefined||r.first<=start&&start<=r.last))
          opportunities++;
      }
      return {hours,opportunities};
    }
    const stay=count(here,9),full=count(there,9);
    // The last setup retaining one extra hour is independent of the selected
    // two-hour outing. It is not the higher hour requirement for a relocation.
    return {stay,early:setup===undefined?full:count(there,setup),late:count(there,setup??17),
      lastGain:latestSetup(there[0],full.hours-stay.hours,1),km:distance(home,site)};
  }
  const validSlots=xs=>Array.isArray(xs)&&xs.length<=8&&
    xs.every((h,i)=>validHour(h)&&h<17&&(!i||h>xs[i-1]));
  // Each missed comfortable slot spends one hour of the margin. The first
  // slot we cannot afford to lose is still usable at its start.
  function latestSetup(slots,gain,required){
    if(gain<required)return null;
    return slots[gain-required]??17;
  }
  function travel(alt,days,hour){
    if(!validHour(hour)||!Number.isInteger(days)||days<2||days>7||!validSlots(alt?.firstComfort)||
       !Number.isInteger(alt.hoursGained)||alt.hoursGained<days||alt.hoursGained>8*days||
       (alt.misses!==undefined&&(!Array.isArray(alt.misses)||alt.misses.some(k=>!tripMisses.includes(k)))))return null;
    const lost=alt.firstComfort.filter(h=>h<hour).length;
    const latest=latestSetup(alt.firstComfort,alt.hoursGained,days);
    return {lost,net:alt.hoursGained-lost,latest};
  }
  // How many usable daytime hours would this drive add by each evening?
  // Both options spend a waiting day at home, so start on the travel date.
  // A later tie or deficit cancels an earlier lead. This never changes a plan.
  function hourBalance(p,hour=p.options.arrival?.hour){
    const alt=p.alternatives[0],start=departure(p);
    if(!alt||p.options.road?.blocked||!validSlots(alt.firstComfort)||
       (hour!==undefined&&!validHour(hour))||remaining(p)<2||remaining(p)>7)return null;
    const rows=[];
    const count=n=>Number.isInteger(n)&&n>=0&&n<=8;
    let stay=0,low=0,high=0,lateLead=null,earlyLead=null;
    for(let i=start;i<p.dates.length;i++){
      const here=p.home.daily?.[i],away=alt.daily?.[i],date=p.dates[i];
      if(!date||here?.date!==date||away?.date!==date||!count(here.hours)||!count(away.hours)||
         (i===start&&alt.firstComfort.length!==away.hours))return null;
      const moving=by=>i===start?alt.firstComfort.filter(h=>h>=by).length:away.hours;
      stay+=here.hours;
      low+=moving(hour??17);
      high+=moving(hour??9);
      lateLead=low>stay?(lateLead??date):null;
      earlyLead=high>stay?(earlyLead??date):null;
      rows.push({date,stay,low,high});
    }
    return {rows,stay,low,high,lateLead,earlyLead};
  }
  // Compare each still possible setup with itself. A later estimate cannot
  // masquerade as a change in wind. Only the stay side can lose earlier
  // samples here, since setup is at or after the first whole destination hour.
  function departureChange(p,check,hour){
    if(p.kind!=='move'||check?.state!=='remaining'||check.review||!(check.init>p.init)||
       !check.setups?.length||!validSlots(p.home.firstComfort))return null;
    const elapsed=p.home.firstComfort.filter(h=>h<check.first[0]).length;
    const values=hour===undefined?check.setups:check.setups.filter(t=>t.hour===hour);
    if(!values.length)return null;
    const rows=[];
    for(const t of values){
      const full=hourBalance(p,t.hour);
      if(!full||t.hour<check.first[1]||full.stay-elapsed!==check.original.stay||full.high!==t.saved)
        return null;
      const initial=full.high-full.stay;
      const remaining=t.saved-check.original.stay;
      const updated=t.latest-check.current.stay;
      rows.push({hour:t.hour,initial,remaining,updated,revision:updated-remaining});
    }
    // Across setup choices the largest change can occur between the endpoints.
    const changes=rows.map(r=>r.revision);
    return {elapsed,min:Math.min(...changes),max:Math.max(...changes),rows};
  }
  // Compare local days independently. A later start can make a different
  // stretch the longest, so always remove travel and elapsed hours first.
  function outdoorTime(p,hour=p.options.arrival?.hour,check){
    const alt=p.alternatives[0],start=departure(p),dates=p.dates.slice(start);
    if(!alt||p.options.road?.blocked||dates.length<2||dates.length>7||
       (hour!==undefined&&!validHour(hour)))return null;
    const first=check?check.first:[9,9];
    if(!Array.isArray(first)||first.length!==2||!first.every(validHour))return null;
    const pair=check?check.daySlots:[p.home,alt].map(s=>s.daily.slice(start));
    if(!Array.isArray(pair)||pair.length!==2||!pair.every(days=>Array.isArray(days)&&
      days.length===dates.length&&days.every((d,i)=>d?.date===dates[i]&&validSlots(d.slots)&&
        d.slots.length===d.hours)))return null;
    if(!check&&p.version){
      // An old or damaged optional comparison must never borrow current data.
      const chosen=pair[p.kind==='move'?1:0];
      if(chosen.some((d,i)=>JSON.stringify(d.slots)!==JSON.stringify(comfortableSlots(p.baseline[start+i]))))
        return null;
    }
    const column=(d,from)=>{
      const slots=d.slots.filter(h=>h>=from);
      return {from,slots,longest:W.longestStretch(slots)};
    };
    const rows=dates.map((date,i)=>({date,stay:column(pair[0][i],i?9:first[0]),
      move:column(pair[1][i],i?9:Math.max(first[1],hour??9))}));
    const two=s=>!!s.longest&&s.longest.end-s.longest.start>=2;
    const stay=rows.filter(r=>two(r.stay)).length,high=rows.filter(r=>two(r.move)).length;
    const unknown=hour===undefined&&first[1]<17;
    return {rows,stay,low:high-Number(unknown&&two(rows[0].move)),high,unknown};
  }
  const difference=(stay,move)=>Array.from({length:8},(_,i)=>
    Number(move.includes(i+9))-Number(stay.includes(i+9)));
  // Compare the same local clock hour on each date. The first day can
  // have two alternative setup scenarios, never two contributions to a sum.
  function hourTradeoffs(p){
    const times=outdoorTime(p),balance=hourBalance(p);
    if(!times||!balance)return null;
    const first=p.alternatives[0].firstComfort;
    if(first.join()!==p.alternatives[0].daily[departure(p)].slots.join())return null;
    const rows=times.rows.map(({date,stay,move},i)=>({
      date,cells:difference(stay.slots,move.slots),
      late:!i&&times.unknown&&move.slots.length?difference(stay.slots,[]):null
    }));
    const count=late=>{
      const cells=rows.flatMap(r=>late&&r.late?r.late:r.cells);
      return {added:cells.filter(v=>v===1).length,lost:cells.filter(v=>v===-1).length};
    };
    const early=count(false),late=count(true);
    if(early.added-early.lost!==balance.high-balance.stay||
       late.added-late.lost!==balance.low-balance.stay)return null;
    return {rows,early,late};
  }
  // Reapply a single setup time and each camp's own elapsed-hour cutoff
  // to both issues. A travel change must not look like a forecast revision.
  function gainHours(p,check,hour){
    if(p?.kind!=='move'||!valid(p)||!validHour(hour)||check?.review!==false||
       !['full','remaining'].includes(check.state)||!timestamp(check.init)||!check.daySlots||
       !(check.init>p.init||check.init===p.init&&check.trial?.same))return null;
    const now=outdoorTime(p,hour,check),before=outdoorTime(p,hour);
    if(!now||!before||hour<check.first[1]||now.rows.length!==check.required)return null;
    for(const camp of [p.home,p.alternatives[0]]){
      if(!validSlots(camp.firstComfort)||camp.firstComfort.join()!==camp.daily[departure(p)].slots.join()||
         camp.daily.slice(departure(p)).reduce((n,d)=>n+d.hours,0)!==camp.hours)return null;
    }
    let added=0,lost=0,original=0,kept=0,longest=null;
    const rows=now.rows.map(({stay,move,date},i)=>{
      const old=before.rows[i];
      const prior=difference(old.stay.slots.filter(h=>h>=stay.from),old.move.slots.filter(h=>h>=move.from));
      const cells=difference(stay.slots,move.slots);
      const extra=[];
      for(const [j,v] of cells.entries()){
        if(v===1)extra.push(j+9);
        if(v===-1)lost++;
        if(prior[j]===1){
          original++;
          if(v===1)kept++;
        }
      }
      added+=extra.length;
      const block=W.longestStretch(extra);
      if(block&&(!longest||block.end-block.start>longest.end-longest.start))longest={date,...block};
      return {date,cells,prior};
    });
    if(check.init===p.init&&rows.some(r=>r.cells.join()!==r.prior.join()))return null;
    return {rows,hour,added,lost,original,kept,longest};
  }
  // Saved slots preserve the pass/fail decision at both camps. Only the
  // active forecast provides the wind and gust for this read-only view.
  function gainDetail(p,check,setup,day,hour){
    if(!validHour(hour)||hour>=17||!Number.isInteger(day)||day<0)return null;
    const row=gainHours(p,check,setup)?.rows[day];
    if(!row)return null;
    const sides=[];
    for(const [i,camp] of [p.home,p.alternatives[0]].entries()){
      if(!day&&hour<check.first[i]){sides.push({status:'elapsed'});continue}
      if(!day&&i===1&&hour<setup){sides.push({status:'setup'});continue}
      const item=check.daySlots[i][day];
      const wind=item.wind?.[hour];
      if(!wind)return null;
      const score=W.scoreHour(wind,p.prefs),good=item.slots.includes(hour);
      const prior=camp.daily[day+departure(p)].slots.includes(hour);
      if(!Number.isFinite(score)||good!==(score>=W.comfortCutoff))return null;
      sides.push({status:'available',score,speed:wind.speed,gust:wind.gust,good,prior});
    }
    for(const [field,key] of [['cells','good'],['prior','prior']]){
      if(row[field][hour-9]!==Number(!!sides[1][key])-Number(!!sides[0][key]))return null;
    }
    return {date:row.date,hour,setup,sides,updated:check.init>p.init};
  }
  // Only a time-sensitive wind pick with no supplied setup hour needs a
  // cutoff beside the decision. Never reconstruct a saved one from new wind.
  function setupCutoff(p){
    if(p.kind!=='move'||p.options.arrival)return null;
    const latest=travel(p.alternatives[0],remaining(p),17)?.latest;
    return latest<17?latest:null;
  }
  function matchesTrip(a,origin,best,date){
    return !!a&&typeof a==='object'&&!Array.isArray(a)&&
      typeof a.origin==='string'&&a.origin===origin&&typeof a.destination==='string'&&
      a.destination===best?.id&&a.destination!==origin&&typeof a.date==='string'&&a.date===date;
  }
  const tripMisses=['blocked','road','travel'];
  const costFor=(km,backtrack)=>.05*km+(backtrack?5:0);
  const directCost=alt=>costFor(alt.km,alt.backtrack);
  const roadCost=(alt,road)=>costFor(Math.max(alt.km,road.km??0),alt.backtrack);
  const minimumRoad=alt=>Math.max(1,Math.round(alt.km));
  function validRoad(road,origin,best,date){
    return matchesTrip(road,origin,best,date)&&typeof road.blocked==='boolean'&&
      (road.km===null?road.blocked:Number.isSafeInteger(road.km)&&road.km>=minimumRoad(best));
  }
  // Largest whole km satisfying the same unrounded Daytime test as the planner.
  function roadLimit(alt,gain=alt.gain){
    const passes=km=>gain>=15+costFor(km,alt.backtrack);
    if(!passes(alt.km))return null;
    const km=Math.floor((gain-15-(alt.backtrack?5:0))*20);
    return passes(km+1)?km+1:passes(km)?km:km-1;
  }
  // A one-sided warning only. No map length enters an issued decision or a saved trial.
  function detourRisk(links,origin,alt,originCoast){
    const pair=links?.[origin+'|'+alt.id];
    if(!Array.isArray(pair)||pair.length!==2)return null;
    const [generous,screened]=pair,limit=roadLimit(alt);
    const valid=n=>Number.isSafeInteger(n)&&n>=0;
    if(limit===null||!valid(generous)||(screened!==null&&(!valid(screened)||screened<generous)))return null;
    if(generous>limit)return 'over';
    if(screened!==null)return screened>limit?'split':null;
    // A shortcut alone cannot support a cross-peninsula comparison.
    return [originCoast,alt.coast].sort().join('/')==='Gulf/Pacific'?'crossing':null;
  }
  // One-way map scenarios only. Never supply them as travel input or save them in a plan.
  function crossingTest(links,home,alt){
    return roadTest({crossings:links},home,alt);
  }
  // Map distances alone never need an assumed score gain or travel direction choice.
  function roadValues(layers,home,alt){
    if(!home||!alt||!home.id||!alt.id||home.id===alt.id||
       ![home,alt].every(s=>['Pacific','Gulf','Inland'].includes(s.coast)))return null;
    const opposite=[home.coast,alt.coast].sort().join('/')==='Gulf/Pacific';
    const links=opposite?layers?.crossings:layers?.otherRoads;
    const values=links?.[home.id+'|'+alt.id];
    if(!Array.isArray(values)||values.length!==4)return null;
    const valid=n=>Number.isSafeInteger(n)&&n>=0&&n<=3000;
    for(const v of values)if(!valid(v)&&v!=='endpoint'&&v!=='disconnected')return null;
    for(const [i,j] of [[0,1],[2,3],[2,0],[3,1]]){
      if(valid(values[j])&&(!valid(values[i])||values[i]>values[j]))return null;
      if(values[i]==='endpoint'&&values[j]!=='endpoint')return null;
    }
    return values;
  }
  function roadTest(layers,home,alt){
    const values=roadTotals(layers,home,alt)?.km||roadValues(layers,home,alt);
    if(!values||!Number.isFinite(alt.gain)||!Number.isFinite(alt.km)||alt.km<0)return null;
    const limit=roadLimit(alt);
    if(limit===null)return null;
    function outcome(i){
      if(!Number.isInteger(values[i]))return 'missing';
      if(values[i]>limit)return 'over';
      if(!Number.isInteger(values[i+1]))return 'partial';
      return values[i+1]>limit?'surface':'within';
    }
    return {limit,values,primary:outcome(0),wider:outcome(2)};
  }
  // Distances in metres rounded up, so testing a whole-km cap preserves the
  // exact boundary. The second distance pays both gaps to the road and can
  // use different endpoint vertices. Never use either as travel input.
  function roadTotals(layers,home,alt){
    const values=roadValues(layers,home,alt);
    if(!values)return null;
    const rows=layers.roadGaps?.[home.id+'|'+alt.id];
    if(!Array.isArray(rows)||rows.length!==4)return null;
    for(const [i,km] of values.entries()){
      const row=rows[i];
      if(typeof km==='string'){
        if(row!==null)return null;
        continue;
      }
      if(!Array.isArray(row)||row.length!==2||!row.every(Number.isSafeInteger))return null;
      const [road,total]=row;
      if(road<km*1000||road>(km+1)*1000||total<road||total>road+(i<2?2000:6000))return null;
    }
    for(const [i,j] of [[0,1],[2,3],[2,0],[3,1]]){
      if(rows[j]&&rows[i].some((v,k)=>v>rows[j][k]))return null;
    }
    const km=rows.map((row,i)=>row&&values[i]>0?Math.ceil(row[1]/1000):values[i]);
    return {km,values,rows};
  }
  function roadGaps(layers,home,alt,limit){
    const totals=roadTotals(layers,home,alt);
    if(!totals||!Number.isSafeInteger(limit)||limit<1||limit>1700)return null;
    const {km,values,rows}=totals;
    const states=values.map((n,i)=>typeof n==='string'?n:n<1?'unmeasured':
      n>limit?'over':rows[i][0]>limit*1000?'rounded':km[i]>limit?'gap':'within');
    const measured=states.every(k=>['within','gap','over','rounded'].includes(k));
    const result=!measured?'missing':states.every(k=>k==='within')?'within':
      states.includes('within')?'mixed':'over';
    return {states,result,km};
  }
  function samePins(sites,home,alt){
    return [home,alt].every(s=>{
      const current=s&&sites.find(site=>site.id===s.id);
      return !!current&&pin(current)===s.pin&&current.coast===s.coast;
    });
  }
  // Each radius has an unrestricted and a restricted surface test, in that order.
  // A wider endpoint search cannot lengthen the minimum. Restricting roads cannot shorten it.
  function roadFactor(check){
    if(check?.result!=='mixed')return null;
    const [broad,local,wide,wideLocal]=check.states.map(s=>s==='within');
    const surface=broad!==local||wide!==wideLocal;
    const radius=broad!==wide||local!==wideLocal;
    return surface&&radius?'both':surface?'surface':radius?'radius':null;
  }
  // A prompt to check the drive, never an input to the ranking or saved plan.
  function roadWarning(layers,sites,p){
    const alt=p?.alternatives?.[0];
    if(p?.kind!=='move'||!alt||p.target!==alt.id||!p.options||p.options.road||
       !Number.isFinite(alt.gain)||!Number.isFinite(alt.km)||alt.km<0||
       typeof alt.backtrack!=='boolean'||!samePins(sites,p.home,alt))return null;
    const limit=roadLimit(alt),check=roadGaps(layers,p.home,alt,limit);
    if(check?.result==='over')return {kind:'over',limit,shortest:Math.min(...check.km)};
    const kind=roadFactor(check);
    return kind?{kind,limit,km:check.km}:null;
  }
  // Hold the road evidence fixed and change only the wind limit. A trial
  // with a distance already has a road verdict. Never replace it with a map.
  function roadUpdate(layers,sites,p,r){
    const alt=p?.alternatives?.[0],limit=r?.roadLimit;
    if(p?.kind!=='move'||!alt||p.target!==alt.id||!p.options||p.options.road||
       r?.state!=='full'||r.review!==false||r.trial?.km!=null||r.misses?.length!==0||
       !['conditional','enough'].includes(r.outcome)||!Number.isFinite(p.init)||!Number.isFinite(r.init)||
       (r.trial?.same?r.init!==p.init:r.init<=p.init)||!samePins(sites,p.home,alt)||
       !Number.isFinite(alt.gain)||!Number.isFinite(alt.km)||alt.km<0||typeof alt.backtrack!=='boolean'||
       !Number.isSafeInteger(limit)||limit<minimumRoad(alt))return null;
    const gain=r.scores?.[1]?.daytime-r.scores?.[0]?.daytime;
    const original=roadLimit(alt);
    if(!Number.isFinite(gain)||roadLimit(alt,gain)!==limit||r.trial?.same&&original!==limit)return null;
    const before=roadGaps(layers,p.home,alt,original),after=roadGaps(layers,p.home,alt,limit);
    if(!before||!after)return null;
    return {original,limit,before,after};
  }
  // A comparison of two forecasts can have less room for a detour than the
  // active run. These distances are deliberately kept out of trip inputs.
  function agreementRoad(layers,p,check){
    const alt=p?.alternatives?.[0],limit=check?.shared?.km;
    if(p?.kind!=='move'||!alt||!p.options||p.target!==alt.id||p.options.road||
       !Number.isSafeInteger(limit)||limit<1||check.distanceMiss||check.setupMiss||
       !Number.isSafeInteger(check.current?.km)||!Number.isSafeInteger(check.previous?.km)||
       limit!==Math.min(check.current.km,check.previous.km))return null;
    const totals=roadTotals(layers,p.home,alt),values=totals?.km||roadValues(layers,p.home,alt);
    if(!values)return null;
    function result(i){
      const broad=values[i],limited=values[i+1];
      const measured=[broad,limited].every(d=>Number.isInteger(d)&&d>0);
      // Without totals the lengths round down. With totals, equality fits.
      const kind=!measured?'incomplete':broad>limit?'over':
        totals&&limited>limit?'surface':
        broad===limit||limited===limit?'edge':limited>limit?'surface':'below';
      return {kind,broad,limited,earlierOnly:measured&&limited>limit&&limited<=check.current.km};
    }
    return {limit,primary:result(0),wider:result(2)};
  }
  // Read-only map evidence. Rows give total, marked unpaved and unspecified
  // lengths in mm on the roads alone. Unmapped gaps have no surface data.
  function surfaceChoices(layers,home,alt){
    const test=roadTest(layers,home,alt),km=roadValues(layers,home,alt)?.[0];
    if(!test||!Number.isInteger(km)||km>test.limit)return null;
    const rows=layers.surfaces?.[home.id+'|'+alt.id];
    if(!Array.isArray(rows)||!rows.length)return null;
    let length=-1,unpaved=Infinity,least;
    for(const row of rows){
      if(!Array.isArray(row)||row.length!==3||!row.every(n=>Number.isSafeInteger(n)&&n>=0))return null;
      const [d,u,z]=row;
      if(d>=1701e6||d<=length||u>=unpaved||u+z>d)return null;
      if(Math.floor(d/1e6)<=test.limit)least=row;
      length=d;unpaved=u;
    }
    if(!least||Math.floor(rows[0][0]/1e6)!==km)return null;
    return {shortest:rows[0],least,rounded:least[0]>test.limit*1e6,shortRounded:rows[0][0]>test.limit*1e6};
  }
  // One radius for every row. A broader endpoint match can hide a missing approach.
  function roadComparison(choices){
    const rows=choices.map(({test,minimum})=>{
      if(!test)return null;
      const cell=km=>{
        if(!Number.isInteger(km))return {status:km};
        if(km<minimum)return {status:'partial'};
        return {km,status:km>test.limit?'over':'fits'};
      };
      return {limited:cell(test.values[1]),broad:cell(test.values[0])};
    });
    // Never sum inactive rows, vetoes or manual distances into a map claim.
    const complete=rows.length>1&&rows.every(r=>r&&['over','fits'].includes(r.limited.status));
    const over=complete&&rows.every(r=>r.limited.status==='over');
    const broadFits=over&&rows.some(r=>r.broad.status==='fits');
    const bothOver=over&&rows.every(r=>r.broad.status==='over');
    return {rows,over,broadFits,bothOver};
  }
  // Compare like-for-like scenarios only. Both endpoint allowances must agree
  // about the reversal before flagging it in a fee comparison.
  function roadReversal(first,second){
    if(!first||!second)return null;
    const signs=first.values.map((n,i)=>{
      const m=second.values[i];
      return Number.isInteger(n)&&Number.isInteger(m)?Math.sign(m-n):0;
    });
    if(!signs[0]||signs[0]!==signs[2]||signs[1]!==signs[3]||signs[0]!==-signs[1])return null;
    return signs[1]<0?'shorter':'longer';
  }
  function roadMisses(alt,road){
    const misses=road.blocked?['blocked']:[];
    if(alt.gain<15+roadCost(alt,road))misses.push('road');
    return misses;
  }
  // Preview one wind-qualified alternative. Never borrow another camp's
  // distance or setup, or count an unknown setup as a full first day.
  function driveEstimate(alt,days,km,hour){
    if(!alt||alt.misses?.length||!Number.isFinite(alt.km)||!Number.isFinite(alt.gain)||
       (km!==undefined&&(!Number.isSafeInteger(km)||km<minimumRoad(alt)))||
       (hour!==undefined&&!validHour(hour)))return null;
    const limit=roadLimit(alt);
    const late=travel(alt,days,hour??17),early=hour===undefined?travel(alt,days,9):late;
    if(limit===null||!late||!early)return null;
    const low=late.net,high=early.net;
    const outcome=km>limit?'distance':high<days?'hours':low<days?'conditional':'enough';
    return {limit,low,high,outcome,latest:late.latest};
  }
  const dayChange=10;
  const requiredWins=days=>Math.floor(days/2)+1;
  const dayDifferences=(home,away,start)=>away.daily.slice(start).map((d,i)=>
    d.daytime-home.daily[start+i].daytime);
  function daytimeTests(home,away,cost,start){
    const days=home.daily.length-start;
    const gain=away.daytime-home.daytime;
    const changes=dayDifferences(home,away,start);
    const wins=changes.filter(x=>x>=dayChange).length;
    const misses=[],pattern=[];
    if(home.daytime>=80)misses.push('already-comfortable');
    if(away.daytime<60)misses.push('destination');
    if(gain<15+cost)misses.push('daytime');
    if(wins<requiredWins(days))pattern.push('consistency');
    const worst=Math.min(...changes);
    if(worst< -dayChange)pattern.push('worse-day');
    return {gain,wins,misses,pattern,worst,index:changes.indexOf(worst)};
  }
  function tests(home,away,cost,start){
    const days=home.daily.length-start;
    const {gain,wins,misses,pattern}=daytimeTests(home,away,cost,start);
    const hours=away.hours-home.hours;
    const general=away.general-home.general;
    if(general<10)misses.push('general');
    if(hours<days)misses.push('hours');
    misses.push(...pattern);
    return {gain,hoursGained:hours,generalGain:general,wins,misses};
  }
  // A partial night says nothing about the full General score. Before the
  // first 9 AM slot begins, all eight Daytime hours can still be compared.
  function morningCheck(p,periods,endpoints,now){
    const alt=p.alternatives[0],n=remaining(p);
    if(typeof alt.backtrack!=='boolean'||alt.km<0||alt.km>p.options.radius)return null;
    const scores=[];
    for(const [i,days] of periods.entries()){
      const daily=[];
      for(const d of days){
        const hs=d.hours.filter(h=>h.hour>=9&&h.hour<17);
        if(hs.length!==8||hs.some((h,j)=>{
          const local=W.local(h.utc,endpoints[i].state);
          return h.utc<now||h.hour!==j+9||local.hour!==h.hour||local.date!==d.date;
        }))return null;
        daily.push({daytime:avg(hs.map(h=>h.score))});
      }
      scores.push({daily,daytime:avg(daily.map(d=>d.daytime))});
    }
    const [home,away]=scores;
    const {gain,wins,misses,pattern,worst,index}=daytimeTests(home,away,alt.cost,0);
    if(p.options.road&&misses.includes('daytime')&&gain>=15+directCost(alt))
      misses[misses.indexOf('daytime')]='road';
    return {here:home.daytime,there:away.daytime,gain,wins,needed:requiredWins(n),
      worst,worstDate:periods[0][index].date,requiredGain:15+alt.cost,
      threshold:dayChange,limit:roadLimit(alt,gain),misses:[...misses,...pattern]};
  }
  // Explain the ranked alternative in a live stay preview. Saved and road-checked
  // plans have their own reasons. Waiting dates do not count towards a move.
  function stayFacts(p){
    if(p?.kind!=='stay'||p.version!==undefined||p.options.road||p.options.arrival)return null;
    const alt=p.alternatives[0],start=departure(p),n=remaining(p);
    if(!alt?.misses.length)return null;
    const changes=dayDifferences(p.home,alt,start);
    return {id:alt.id,threshold:dayChange,needed:requiredWins(n),wins:alt.wins,
      hours:alt.hoursGained,requiredGain:15+alt.cost,misses:[...alt.misses],
      days:changes.map((gain,i)=>({date:p.dates[start+i],gain,
        result:gain>=dayChange?'win':gain< -dayChange?'loss':'other'}))};
  }
  function comparison(origin,home,s,away,options,km){
    const north=s.lat-origin.lat;
    const backtrack=(options.direction==='south'&&north>.1)||(options.direction==='north'&&north<-.1);
    const cost=costFor(km,backtrack);
    return {...away,km,backtrack,cost,...tests(home,away,cost,delay(options))};
  }
  // Recheck this drive only. Adjacent runs may start on different local calendar dates.
  // The forward comparison is for archived research, never a source for an atlas preview.
  function adjacentScores(p,model,other,step){
    const missing={unavailable:'incomparable'};
    if(p?.kind!=='move'||p.version||!other||!model||![-1,1].includes(step)||
       model.warning||model.stale||other.warning||other.stale||
       other.init-model.init!==step*12*HOUR||!((other.fetched-model.fetched)*step>0)||
       !Object.keys(W.defaults).every(k=>other.prefs?.[k]===model.prefs?.[k]))return missing;
    const alt=p.alternatives[0],dates=p.dates.slice(departure(p));
    const periods=[];
    for(const camp of [p.home,alt]){
      const grid=model.bySite[camp.id],adjacent=other.bySite[camp.id];
      if(!grid||!adjacent||!camp.cell||grid.cell!==camp.cell||adjacent.cell!==camp.cell)return missing;
      const current=matching(grid,dates);
      if(!current.every(complete))return missing;
      if(other.fetched>=current[0].hours[0].utc)return {unavailable:'late'};
      const days=matching(adjacent,dates);
      if(!days.every((d,i)=>complete(d)&&d.hours.length===current[i].hours.length&&
         d.hours.every((h,j)=>h.utc===current[i].hours[j].utc&&h.hour===current[i].hours[j].hour)))return missing;
      periods.push(scoresForDays(days,0));
    }
    return {home:periods[0],away:periods[1],days:dates.length};
  }
  function repeatDrive(p,model,other,step=-1){
    const prior=adjacentScores(p,model,other,step);
    if(prior.unavailable)return prior;
    const {home,away,days}=prior,by=p.options.arrival?.hour;
    const r=tests(home,away,p.alternatives[0].cost,0);
    const net=r.hoursGained-away.firstComfort.filter(h=>h<(by??9)).length;
    const miss=r.misses[0]||(net<days?'travel':null);
    return {pass:!miss,miss,net,gain:r.gain};
  }
  // A direct-distance pass can have independent road and setup limits. Recompute
  // both for the earlier weather, without changing the preview or a saved record.
  function driveAgreement(p,model,other){
    const prior=adjacentScores(p,model,other,-1);
    if(prior.unavailable)return null;
    const alt=p.alternatives[0],by=p.options.arrival?.hour,km=p.options.road?.km;
    if(alt.id!==p.target||p.options.road?.blocked||by!==undefined&&!validHour(by))return null;
    function limits(home,away,start){
      const r=tests(home,away,directCost(alt),start);
      const net=h=>r.hoursGained-away.firstComfort.filter(t=>t<h).length;
      const possible=!r.misses.length;
      const limit=possible?roadLimit(alt,r.gain):null;
      return {gain:r.gain,low:net(by??17),high:net(by??9),miss:r.misses[0]??null,
        km:limit!==null&&limit>=minimumRoad(alt)?limit:null,
        setup:possible?latestSetup(away.firstComfort,r.hoursGained,prior.days):null};
    }
    const current=limits(p.home,alt,departure(p)),previous=limits(prior.home,prior.away,0);
    if(current.miss||km!=null&&(current.km===null||km>current.km)||by>current.setup)return null;
    const shared=previous.miss?null:{
      km:current.km===null||previous.km===null?null:Math.min(current.km,previous.km),
      setup:Math.min(current.setup,previous.setup)};
    const distanceMiss=!!shared&&km!=null&&(shared.km===null||km>shared.km);
    const setupMiss=!!shared&&by!==undefined&&by>shared.setup;
    return {previous,current,shared,distanceMiss,setupMiss};
  }
  // Hold the drive fixed. Shift one forecast by 2 mph or each by 1 mph.
  // Never feed these examples into a decision, the hourly baseline or a review.
  const shiftMph=2;
  function windExamples(periods,grids,prefs,cost,by,previewDrive){
    const days=periods[0].length;
    if(!periods.every(period=>period.length===days&&period.every(d=>d.hours.every(h=>
      Number.isFinite(h.speed)&&Number.isFinite(h.gust)&&h.speed>=0&&h.gust>=0))))return;
    function shifted(period,delta){
      const daily=period.map(d=>{
        const hours=d.hours.map(h=>{
          const speed=Math.max(0,h.speed+delta),gust=Math.max(0,h.gust+delta);
          return {...h,score:W.scoreHour({speed,gust},prefs)};
        });
        return {...d,hours,comfort:W.comfort(hours,false,prefs)};
      });
      return scoresForDays(daily,0);
    }
    const windSetup={},windDistance={},windLimits={};
    function row(key,home,away){
      const {misses,hoursGained,gain}=tests(home,away,cost,0);
      const net=h=>hoursGained-away.firstComfort.filter(t=>t<h).length;
      const low=net(by??17),high=net(by??9);
      // A move failing any non-travel test cannot be rescued by an earlier setup.
      // Keep only the original hour counts needed to check a deadline offline.
      if(!misses.length)windSetup[key]={gain:hoursGained,slots:away.firstComfort};
      // In a live comparison, a wind example can pass at direct distance
      // while every map estimate exceeds its own, smaller limit.
      if(previewDrive&&!misses.length&&high>=days){
        const km=roadLimit(previewDrive,gain);
        if(km!==null&&km>=minimumRoad(previewDrive))windLimits[key]=km;
      }
      // Only a Daytime shortfall can turn into a pass by shortening the road.
      // Record the next failure so distance alone never hides another veto.
      if(misses[0]==='daytime')windDistance[key]={gain,other:misses[1]??null,
        hours:hoursGained,slots:away.firstComfort};
      return {low,high,result:misses[0]||(high<days?'travel':low<days?'conditional':'passes')};
    }
    const [here,there]=periods.map(ds=>scoresForDays(ds,0));
    const windTest={mph:shiftMph,km:grids.map(g=>Number.isFinite(g.km)&&g.km>=0?g.km:null),
      forecast:row('forecast',here,there),calmer:row('calmer',shifted(periods[0],-shiftMph),there),
      windier:row('windier',here,shifted(periods[1],shiftMph)),
      split:row('split',shifted(periods[0],-shiftMph/2),shifted(periods[1],shiftMph/2))};
    return {windTest,windSetup,windDistance,...(previewDrive?{windLimits}:{})};
  }
  // The station layer belongs to this atlas file, never to a saved decision.
  // Recheck the pins and the issue before comparing either returned grid point.
  function stationPair(p,sites,stations,checked,now,init,model){
    const pair=[p?.home,p?.alternatives?.[0]];
    const stamp=t=>typeof t==='string'&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(t)?Date.parse(t):NaN;
    const at=stamp(checked+'Z');
    if(p?.kind!=='move'||!pair[0]||!pair[1]||pair[1].id!==p.target||!stations||!(at<=now))return null;
    const refs=[];
    for(const camp of pair){
      const site=sites.find(s=>s.id===camp?.id),key=site?.nearest_recent;
      const s=typeof key==='string'&&Object.hasOwn(stations,key)&&stations[key];
      if(!s||!point(s)||!point(site)||pin(site)!==camp.pin||site.station_check_utc!==checked||
         site.station_report_utc!==s.report_utc||site.station_receipt_utc!==s.receipt_utc)return null;
      const report=stamp(s.report_utc),receipt=stamp(s.receipt_utc);
      if(!(report<=receipt&&receipt<=at&&at-report<=86400000))return null;
      const km=distance(site,s);
      if(!Number.isFinite(site.station_km)||site.station_km<0||Math.abs(site.station_km-km)>.050001||
         Object.values(stations).some(v=>point(v)&&distance(site,v)<km-1e-8))return null;
      const valid=Number.isFinite(init)&&init<=at&&stamp(s.init)===init&&init===model?.init&&
        model.bySite?.[camp.id]?.cell===camp.cell&&Array.isArray(s.point)&&s.point.length===2&&
        s.point.every(Number.isFinite)&&Math.abs(s.point[0])<=90&&Math.abs(s.point[1])<=180;
      refs.push({key,km:site.station_km,grid:valid?s.point.join(','):null});
    }
    const [a,b]=refs;
    const match=a.grid&&b.grid?[a.grid===pair[0].cell,b.grid===pair[1].cell]:null;
    return {km:[a.km,b.km],checked:at,shared:a.key===b.key,
      sharedGrid:match?a.grid===b.grid:null,match};
  }

  // An unreadable optional snapshot must never invalidate a saved decision.
  function readableTest(p,t){
    if(p.kind!=='move'||t?.mph!==shiftMph||!Array.isArray(t.km)||t.km.length!==2||
       !t.km.every(k=>k===null||Number.isFinite(k)&&k>=0))return false;
    const reasons=['already-comfortable','destination','daytime','general','hours','consistency','worse-day'];
    const n=remaining(p),timed=!!p.options.arrival;
    const rows=[t.forecast,t.calmer,t.windier];
    if('split' in t)rows.push(t.split); // Earlier saved examples have only three rows.
    return rows.every((r,i)=>{
      if(!Number.isInteger(r?.low)||!Number.isInteger(r.high)||r.low < -8*n||r.high>8*n||
         r.low>r.high||r.high-r.low>(timed?0:8))return false;
      if(i&&reasons.includes(r.result))return true;
      return r.result===(r.high<n?'travel':r.low<n?'conditional':'passes')&&(i>0||r.high>=n);
    });
  }
  // Use only the matching example snapshot. Never infer a cutoff from the
  // endpoints of an hour range or apply a fresh forecast to an old example.
  function windDeadlines(p,t,setup,by=p.options.arrival?.hour){
    if(!setup||!readableTest(p,t)||!t.split||by!==undefined&&!validHour(by))return null;
    const n=remaining(p),limits={};
    for(const key of ['forecast','calmer','windier','split']){
      const r=t[key],data=setup[key];
      if(!['travel','conditional','passes'].includes(r.result)){
        if(data!==undefined)return null;
        continue;
      }
      const {gain,slots}=data||{};
      if(!validSlots(slots)||!Number.isInteger(gain)||gain<n||gain>8*(n-1)+slots.length)return null;
      if(key==='forecast'){
        if(t===p.windTest){
          const alt=p.alternatives[0];
          if(alt.hoursGained!==gain||JSON.stringify(alt.firstComfort)!==JSON.stringify(slots))return null;
        }
      }else{
        // A windier destination can only lose slots. A calmer home can
        // only shrink the advantage from the later days.
        const base=setup.forecast;
        if(!slots.every(h=>base.slots.includes(h))||key==='calmer'&&slots.length!==base.slots.length||
           gain-slots.length>base.gain-base.slots.length)return null;
      }
      const net=hour=>gain-slots.filter(h=>h<hour).length;
      if(net(by??17)!==r.low||net(by??9)!==r.high)return null;
      limits[key]=latestSetup(slots,gain,n);
    }
    return limits;
  }
  // A road cap describes the same wind example, never a mapped route. A
  // before-drive trial can have a different forecast, distance and setup.
  function windRoads(p,snapshot=p,by=snapshot.trial?.hour??p.options.arrival?.hour){
    const {windTest:t,windDistance:data,windSetup:setup}=snapshot;
    if(!data||!windDeadlines(p,t,setup,by))return null;
    const alt=p.alternatives[0],n=remaining(p),result={};
    const entered=snapshot.trial?.km??p.options.road?.km;
    const base=snapshot===p?alt?.gain:snapshot.scores?.[1]?.daytime-snapshot.scores?.[0]?.daytime;
    if(!Number.isFinite(alt?.km)||alt.km<0||typeof alt.backtrack!=='boolean'||p.options.road?.blocked||
       entered!=null&&(!Number.isSafeInteger(entered)||entered<minimumRoad(alt)))return null;
    const cost=roadCost(alt,{km:entered});
    if(!Number.isFinite(base)||base<15+cost||base>100)return null;
    for(const key of ['calmer','windier','split']){
      const r=t[key];
      if(r.result!=='daytime'){
        if(data[key]!==undefined)return null;
        continue;
      }
      const {gain,other,hours,slots}=data[key]||{};
      const original=setup.forecast;
      if(!Number.isFinite(gain)||gain< -100||gain>base||gain>=15+cost||
         ![null,'general','hours','consistency','worse-day'].includes(other)||
         !Number.isInteger(hours)||!validSlots(slots)||!slots.every(h=>original.slots.includes(h))||
         key==='calmer'&&slots.length!==original.slots.length||
         hours-slots.length>original.gain-original.slots.length||
         other!=='general'&&(hours<n)!==(other==='hours'))return null;
      const net=h=>hours-slots.filter(t=>t<h).length;
      if(net(by??17)!==r.low||net(by??9)!==r.high)return null;
      const limit=roadLimit(alt,gain);
      result[key]=gain<15?{reason:'floor'}:
        alt.backtrack&&gain<20?{reason:'backtrack'}:
        limit===null?{reason:'direct'}:
        limit<minimumRoad(alt)?{reason:'whole'}:
        other?{reason:'also',other}:
        r.high<n?{reason:'setup'}:
        {reason:'road',km:limit,by:latestSetup(slots,hours,n)};
    }
    return result;
  }
  // Compare the same candidate over one fixed window. No change to the issued choice.
  function timing(p){
    const alt=p.alternatives[0],hour=p.options.arrival?.hour;
    if(!alt||p.dates.length<3||!alt.daily[1].slots)return null;
    const stay=totals(p.home.daily).hours;
    const option=start=>{
      const segment=s=>({...s,...totals(s.daily.slice(start))});
      const {hoursGained,misses,gain}=tests(segment(p.home),segment(alt),alt.cost,start);
      const net=h=>hoursGained-alt.daily[start].slots.filter(t=>t<h).length;
      const low=net(hour??17),high=net(hour??9),needed=p.dates.length-start;
      const status=p.options.road?.blocked?'blocked':
        misses[0]==='daytime'&&gain>=15+directCost(alt)?'road':
        misses.length?'wind':high<needed?'travel':low<needed?'conditional':'passes';
      return {low:stay+low,high:stay+high,status};
    };
    const result={stay,leave:option(0),wait:option(1)};
    if(departure(p)>1)result.selected=option(departure(p));
    return result;
  }
  function evaluate(sites,model,options,{preview=false}={}){
    const o={...defaults,...options};
    if(!validOptions(o))return issueError('Check the comparison settings.');
    if(!model||model.stale||model.warning)return issueError('Refresh the forecast before making a new plan.');
    const origin=sites.find(s=>s.id===o.origin);
    if(!eligible(origin)||!point(origin))return issueError('Choose a current camp with overnight camping evidence and no hold.');
    const source=model.bySite[origin.id], period=source?.days.slice(1,o.days+1);
    if(!source?.cell||period.length!==o.days||!period.every(complete)||new Set(period.map(d=>d.date)).size!==o.days)
      return issueError('The current camp needs a complete forecast for every selected day.');
    const dates=period.map(d=>d.date);
    const start=delay(o),count=o.days-start;
    const home=summarize(origin,source.cell,period,start);
    const alternatives=[],excluded=[];
    for(const s of sites){
      if(s.id===origin.id)continue;
      const grid=model.bySite[s.id];
      const km=point(s)?distance(origin,s):Infinity;
      const skip=reason=>excluded.push({id:s.id,reason});
      if(!eligible(s)){skip('access');continue}
      if(!W.feeFilters[o.scope](s)){skip('scope');continue}
      if(o.sameCoast&&s.coast!==origin.coast){skip('coast');continue}
      if(km>o.radius){skip('radius');continue}
      if(!grid?.cell){skip('forecast');continue}
      if(grid.cell===source.cell){skip('shared-grid');continue}
      // Day offsets alone disagree around midnight on the BC/BCS boundary.
      const days=matching(grid,dates);
      if(!days.every(complete)){skip('dates');continue}
      alternatives.push(comparison(origin,home,s,summarize(s,grid.cell,days,start),o,km));
    }
    alternatives.sort((a,b)=>Number(!!a.misses.length)-Number(!!b.misses.length)||
      Math.round(b.daytime-b.cost)-Math.round(a.daytime-a.cost)||
      Number(free({fee_status:b.fee}))-Number(free({fee_status:a.fee}))||a.km-b.km||a.id.localeCompare(b.id));
    // A manual comparison can only select a drive that passed the same
    // wind and distance tests. Never fall back to another drive on failure.
    if(o.drive!==undefined){
      const index=alternatives.findIndex(a=>!a.misses.length&&matchesTrip(o.drive,origin.id,a,dates[start]));
      if(index<0)return issueError('This drive no longer qualifies for these dates and filters.');
      const [selected]=alternatives.splice(index,1);
      alternatives.unshift(selected);
      o.drive={origin:origin.id,destination:selected.id,date:dates[start]};
    }
    const best=alternatives[0];
    if(o.road!==undefined){
      if(!validRoad(o.road,origin.id,best,dates[start])||best.misses.length)
        return issueError('Check the road distance, camps and travel date before comparing again.');
      const {destination,date,km,blocked}=o.road;
      o.road={origin:origin.id,destination,date,km,blocked};
      best.cost=roadCost(best,o.road);
      best.misses=roadMisses(best,o.road);
    }
    if(o.arrival!==undefined){
      if(!matchesTrip(o.arrival,origin.id,best,dates[start])||!validHour(o.arrival.hour)||
         best.misses.some(k=>!tripMisses.includes(k)))
        return issueError('Check the arrival time for this route and first date before comparing again.');
      const {destination,date,hour}=o.arrival;
      o.arrival={origin:origin.id,destination,date,hour};
      const trip=travel(best,count,hour);
      if(!trip)return issueError('Check the first day and arrival time.');
      if(trip.net<count)best.misses.push('travel');
    }
    const move=!!best&&!best.misses.length;
    const plan={kind:!best?'watch':move?'move':'stay',target:move?best.id:origin.id,options:o,home,dates,alternatives,excluded};
    if(move){
      const grids=[source,model.bySite[best.id]];
      Object.assign(plan,windExamples([period.slice(start),matching(grids[1],dates.slice(start))],
        grids,model.prefs,best.cost,o.arrival?.hour,preview&&!o.road?best:null));
    }
    return plan;
  }

  // Offer one change at a time, only in an empty preview. Reuse all date, access and grid checks.
  function widen(sites,model,preview){
    if(preview.kind!=='watch')return [];
    const o=preview.options,choices=[];
    const compare=change=>evaluate(sites,model,{...o,...change}).alternatives||[];
    // Eligibility filters preserve ranking. The leading camp is the one the
    // changed comparison will actually open, even when no drive qualifies.
    const offer=(change,rows)=>{
      if(rows.length)choices.push({...change,count:rows.length,lead:rows[0]});
    };
    if(o.radius<radii.at(-1)){
      const wider=compare({radius:radii.at(-1)});
      const radius=radii.find(k=>k>o.radius&&wider.some(a=>a.km<=k));
      if(radius)offer({radius},wider.filter(a=>a.km<=radius));
    }
    if(o.scope!=='all'){
      const local=compare({scope:'all'});
      const noFee=local.filter(a=>free({fee_status:a.fee}));
      const paid=local.filter(a=>a.fee==='paid').length;
      // Keep free searches free when relaxing just the beach or evidence requirement works.
      if(noFee.length&&['beach','free_verified','free_reported'].includes(o.scope))
        offer({scope:'free'},noFee);
      else offer({scope:'all',paid,...(noFee.length?{unpaid:noFee.length}:{})},local);
    }
    return choices;
  }

  // Show a possible fee change only after a manual veto. The caller must explicitly
  // select a different drive and evaluate its own road and setup information.
  function paidBackup(sites,model,p,declined=new Set()){
    if(!p||p.version!==undefined||p.kind!=='stay'||!p.options.road?.blocked)return null;
    const {road,arrival,drive,...options}=p.options;
    if(!['beach','free'].includes(options.scope)||!matchesTrip(road,options.origin,p.alternatives[0],p.dates[departure(p)]))return null;
    if(p.alternatives.slice(1).some(a=>!a.misses.length&&!declined.has(a.id)))return null;
    const scope=options.scope==='beach'?'beach_all':'all';
    const wide=evaluate(sites,model,{...options,scope});
    if(wide.kind!=='move'||!wide.dates.every((d,i)=>d===p.dates[i]))return null;
    const beach=new Set(sites.filter(W.feeFilters.beach_all).map(s=>s.id));
    const lead=wide.alternatives.find(a=>!a.misses.length&&a.fee==='paid'&&beach.has(a.id)&&
      a.id!==road.destination&&!declined.has(a.id));
    return lead?{scope,lead}:null;
  }

  function plannedDays(result,model){
    const dates=matching(model.bySite[result.target],result.dates);
    if(result.kind==='move'&&departure(result)){
      const here=matching(model.bySite[result.home.id],result.dates.slice(0,departure(result)));
      dates.splice(0,here.length,...here);
    }
    return dates;
  }
  // A saved plan always shows the original scores. Travel affects the display
  // only for an actual move, never for a drive that led to staying.
  function daylight(p,model){
    if(!p||p.kind==='unavailable')return null;
    const saved=p.version!==undefined;
    if(!saved&&(!model||model.warning||model.stale||!model.bySite[p.target]||!model.bySite[p.home.id]))return null;
    const days=saved?p.baseline:plannedDays(p,model);
    if(!Array.isArray(days)||days.length!==p.dates.length)return null;
    const rows=[];
    for(const [i,d] of days.entries()){
      const away=p.kind==='move'&&i>=departure(p);
      const camp=away?destination(p):p.home;
      if(d?.date!==p.dates[i]||!Array.isArray(d.hours)||d.site!==undefined&&d.site!==camp.id)return null;
      const day=d.hours.filter(h=>h.hour>=9&&h.hour<17);
      if(day.length!==8||day.some((h,j)=>h.hour!==j+9||!Number.isFinite(h.score)||h.score<0||h.score>100)||
          W.stretches(day).comfortable!==camp.daily[i].hours)return null;
      const travel=away&&i===departure(p);
      const start=travel?p.options.arrival?.hour??9:9;
      const available=day.slice(start-9);
      rows.push({date:d.date,away,unknown:travel&&!p.options.arrival,
        scores:day.map(h=>h.hour<start?null:h.score),...W.stretches(available)});
    }
    return rows;
  }

  // Only an explicit user action issues a plan. Keep its comparison and hourly baseline intact.
  function issue(sites,model,options,now=Date.now()){
    const result=evaluate(sites,model,options);
    if(result.kind==='unavailable')return result;
    const dates=plannedDays(result,model);
    const reviewAt=dates.at(-1).hours.find(h=>h.hour===17)?.utc;
    if(!reviewAt||reviewAt<=now||!Number.isFinite(model.init)||!Number.isFinite(model.fetched)||
       now<model.fetched-300000||now-model.init>=24*HOUR||dates[0].hours[0].utc<=now)
      return issueError('The forecast window changed. Reload the atlas and compare again.');
    const baseline=dates.map((d,i)=>({date:d.date,site:i<departure(result)?result.home.id:result.target,
      hours:d.hours.map(h=>({utc:h.utc,hour:h.hour,score:h.score}))}));
    return {...result,version:VERSION,issued:now,init:model.init,fetched:model.fetched,
      prefs:{...model.prefs},reviewAt,baseline};
  }
  const destination = plan=>plan.kind==='move'?plan.alternatives[0]:plan.home;
  const timestamp=t=>Number.isFinite(t)&&Number.isFinite(new Date(t).getTime());
  const scores=d=>Number.isFinite(d?.daytime)&&Number.isFinite(d.general)&&Number.isInteger(d.hours);
  function validTrip(plan){
    const {arrival,origin,road,drive}=plan.options;
    const start=departure(plan),days=remaining(plan);
    const records=[plan.home,...plan.alternatives],best=plan.alternatives[0];
    // Earlier v1 plans have neither snapshot. Never invent one from today's catalog.
    const legacy=records.every(s=>s.evidence===undefined&&s.firstComfort===undefined);
    const timed=records.some(s=>s.daily.some(d=>d.slots!==undefined));
    if(start&&!timed)return false;
    if(timed&&!records.every(s=>s.daily.slice(0,Math.max(2,start+1)).every(d=>validSlots(d.slots)&&d.slots.length===d.hours)&&
       JSON.stringify(s.firstComfort)===JSON.stringify(s.daily[start].slots)&&
       s.hours===totals(s.daily.slice(start)).hours))return false;
    if(!legacy&&!records.every(s=>s.evidence&&typeof s.evidence==='object'&&!Array.isArray(s.evidence)&&
        (s.evidence.access_alert===undefined||typeof s.evidence.access_alert==='string'&&s.evidence.access_alert.length<=90)&&
        evidenceFields.every(k=>typeof s.evidence[k]==='string')&&validSlots(s.firstComfort)&&
        s.firstComfort.length===s.daily[start].hours))return false;
    if(drive!==undefined){
      if(!timed||legacy||!matchesTrip(drive,origin,best,plan.dates[start])||
         !best.cell||best.cell===plan.home.cell||best.km<0||best.km>plan.options.radius||
         typeof best.backtrack!=='boolean')return false;
      const initial=tests(plan.home,best,directCost(best),start);
      if(initial.misses.length||initial.gain!==best.gain||initial.generalGain!==best.generalGain||
         initial.hoursGained!==best.hoursGained||initial.wins!==best.wins||
         (!road&&!arrival&&(plan.kind!=='move'||best.misses.length)))return false;
    }
    if(road!==undefined){
      if(legacy||!timed||!validRoad(road,origin,best,plan.dates[start])||
         typeof best.backtrack!=='boolean'||best.km<0||best.cost!==roadCost(best,road)||
         plan.alternatives.slice(1).some(a=>a.misses.some(k=>tripMisses.includes(k))))return false;
      const expected=tests(plan.home,best,directCost(best),start);
      if(expected.misses.length||expected.gain!==best.gain||expected.hoursGained!==best.hoursGained)return false;
      const reasons=roadMisses(best,road);
      if(arrival!==undefined){
        if(!matchesTrip(arrival,origin,best,plan.dates[start]))return false;
        const trip=travel(best,days,arrival.hour);
        if(!trip)return false;
        if(trip.net<days)reasons.push('travel');
      }
      return plan.kind===(reasons.length?'stay':'move')&&JSON.stringify(reasons)===JSON.stringify(best.misses);
    }
    if(plan.alternatives.some(a=>a.misses.includes('road')||a.misses.includes('blocked')||
       a.cost!==directCost(a)))return false;
    if(arrival===undefined)return !plan.alternatives.some(a=>a.misses.includes('travel'))&&
      (legacy||plan.kind!=='move'||(best.hoursGained===best.hours-plan.home.hours&&!!travel(best,days,17)));
    if(legacy||!matchesTrip(arrival,origin,best,plan.dates[start])||
       plan.alternatives.slice(1).some(a=>a.misses.includes('travel'))||
       best.hoursGained!==best.hours-plan.home.hours)return false;
    const trip=travel(best,days,arrival.hour);
    if(!trip)return false;
    return trip.net<days?plan.kind==='stay'&&best.misses.length===1&&best.misses[0]==='travel':
      plan.kind==='move'&&!best.misses.length;
  }
  function valid(plan){
    const prefs=W.settings(plan?.prefs);
    return plan?.version===VERSION&&Object.keys(prefs).every(k=>prefs[k]===plan.prefs?.[k])&&
      ['watch','stay','move'].includes(plan.kind)&&plan.options&&validOptions(plan.options)&&
      typeof plan.options.origin==='string'&&plan.home?.id===plan.options.origin&&Array.isArray(plan.alternatives)&&
      (plan.kind==='watch')===(plan.alternatives.length===0)&&
      destination(plan)?.id===plan.target&&Array.isArray(plan.dates)&&plan.dates.length===plan.options.days&&
      plan.dates.every(d=>typeof d==='string')&&[plan.init,plan.fetched,plan.issued,plan.reviewAt].every(timestamp)&&
      plan.reviewAt>plan.issued&&plan.alternatives.every(a=>Array.isArray(a?.misses)&&
        [a.km,a.cost,a.gain,a.generalGain,a.hoursGained].every(Number.isFinite))&&
      Array.isArray(plan.baseline)&&plan.baseline.length===plan.dates.length&&
      plan.baseline.every((d,i)=>d?.date===plan.dates[i]&&
        (d.site===undefined&&!plan.options.wait||d.site===(i<departure(plan)?plan.home.id:plan.target))&&
        Array.isArray(d.hours)&&d.hours.length>=23&&d.hours.length<=25&&
        d.hours.every((h,j)=>timestamp(h?.utc)&&Number.isInteger(h.hour)&&Number.isFinite(h.score)&&
          (j===0||h.utc===d.hours[j-1].utc+HOUR)))&&
      [plan.home,...plan.alternatives].every(s=>scores(s)&&typeof s.name==='string'&&Array.isArray(s.daily)&&
        s.daily.length===plan.dates.length&&s.daily.every((d,i)=>scores(d)&&d.date===plan.dates[i]))&&validTrip(plan);
  }
  function validEntry(entry){
    const f=entry?.flag,checked=entry?.checkedHours;
    return valid(entry?.plan)&&timestamp(entry.checked)&&entry.checked>=entry.plan.init&&
      (checked===undefined||Array.isArray(checked)&&checked.length<=7*25&&checked.every((pair,i)=>
        Array.isArray(pair)&&pair.length===2&&timestamp(pair[0])&&Number.isFinite(pair[1])&&
        (!i||pair[0]>checked[i-1][0])))&&
      (!f||(['daytime','consecutive'].includes(f.type)&&entry.plan.dates.includes(f.date)&&
        [f.before,f.after].every(Number.isFinite)&&f.init===entry.checked));
  }
  const severeDrop=(before,after)=>before-after>=30&&after<40;
  const daytimeDrop=(before,after)=>before-after>=20&&after<60;
  const firstCheckHour=plan=>plan.options.arrival?.hour??(plan.options.wait?9:0);
  function monitored(plan,day,h){
    return plan.kind!=='move'||day.date!==plan.dates[departure(plan)]||
      h.hour>=firstCheckHour(plan);
  }
  function deterioration(plan,model,now,prior,originalWindow){
    const checkedHours=[];
    const outside=utc=>!originalWindow?.has(utc);
    let streak=0,previous=null,warning=null,site=null,current;
    for(const saved of plan.baseline){
      if(saved.hours.at(-1).utc<Math.floor(now/HOUR)*HOUR)continue;
      const id=saved.site??plan.target;
      if(id!==site){
        const grid=model.bySite[id], record=id===plan.home.id?plan.home:destination(plan);
        if(!grid||grid.cell!==record.cell)return {gridMissing:true};
        current=new Map();
        for(const d of calendar(grid))for(const h of d.hours){
          if(current.has(h.utc))return {conflict:true};
          current.set(h.utc,h);
        }
        site=id;previous=null;streak=0;
      }
      const daytime=[];
      for(const old of saved.hours){
        if(old.utc<Math.floor(now/HOUR)*HOUR||old.utc>=plan.reviewAt)continue;
        if(!monitored(plan,saved,old))continue;
        const fresh=current.get(old.utc);
        if(!fresh||fresh.hour!==old.hour||fresh.date!==saved.date)return {missing:true};
        const value=W.scoreHour(fresh,plan.prefs);
        if(!Number.isFinite(value))return {missing:true};
        if(prior&&(prior==='original'?old.score:prior.get(old.utc))!==value)return {conflict:true};
        checkedHours.push([old.utc,value]);
        if(old.hour>=9&&old.hour<17)daytime.push([old.score,value,old.utc]);
        const severe=severeDrop(old.score,value);
        streak=severe?(previous?.utc===old.utc-HOUR?streak+1:1):0;
        // A continuing drop can extend the first pair by one or more hours.
        if(streak>=2&&!warning&&(outside(previous.utc)||outside(old.utc)))
          warning={type:'consecutive',date:saved.date,utc:old.utc,
            before:(previous.score+old.score)/2,after:(previous.value+value)/2};
        previous={...old,value};
      }
      if(daytime.length>=3){
        const before=avg(daytime.map(pair=>pair[0])),after=avg(daytime.map(pair=>pair[1]));
        if(daytimeDrop(before,after)&&!warning&&daytime.some(pair=>outside(pair[2])))
          warning={type:'daytime',date:saved.date,before,after,hours:daytime.length};
      }
    }
    return {warning,checkedHours};
  }
  // Compare only facts that were part of the original decision. Source checks alone
  // and changes at other camps must never prompt a review.
  function accessChanges(endpoints,sites,plan){
    const changes=[];
    for(const saved of endpoints){
      const id=saved.id,s=sites.find(site=>site.id===id);
      if(!s){changes.push({id,fields:['missing']});continue}
      const fields=[];
      if(!eligible(s))fields.push('eligibility');
      if(pin(s)!==saved.pin)fields.push('pin');
      if(s.precision!==saved.precision)fields.push('precision');
      if(s.coast!==saved.coast)fields.push('coast');
      if(s.fee_status!==saved.fee)fields.push('fee');
      if(id!==plan.home.id&&['beach','beach_all'].includes(plan.options.scope)&&s.shore!=='beach')fields.push('shore');
      if(saved.evidence)for(const k of ['access_alert',...accessFields])
        if(text(saved.evidence[k])!==text(s[k]))fields.push(k);
      if(fields.length)changes.push({id,fields});
    }
    return changes;
  }
  // The normal review only follows the planned camp. Keep the two sets of scores
  // for detecting conflicting copies of that issue if the user checks the drive.
  function routeSamples(p,model){
    const dates=p.dates.slice(departure(p));
    return [p.home,p.alternatives[0]].map(s=>{
      const grid=model.bySite[s.id];
      if(grid?.cell!==s.cell)return [];
      return calendar(grid).filter(d=>dates.includes(d.date))
        .flatMap(d=>d.hours.map(h=>[h.utc,W.scoreHour(h,p.prefs)]));
    });
  }
  // A check never substitutes a competitor, even on deterioration. Only the review state changes.
  function assess(entry,sites,model,now=Date.now()){
    const plan=entry?.plan;
    const status=(state,message)=>({state,message,entry});
    if(!validEntry(entry))return status('paused','This saved plan cannot be read. Make a fresh comparison.');
    const target=destination(plan);
    if(now>=plan.reviewAt)return status('due','Review date reached. Confirm your current camp before comparing again.');
    // Trip assumptions bind both ends even when they led to staying.
    const endpoints=plan.options.road||plan.options.arrival||plan.options.wait&&plan.kind==='move'?
      [plan.home,plan.alternatives[0]]:[target];
    const changes=accessChanges(endpoints,sites,plan);
    if(!changes.length)return monitorWind(entry,model,now);
    // An access review can last for days. Keep monitoring the same location
    // without transferring an old baseline to a new or missing pin.
    const locationChanged=changes.some(c=>c.fields.includes('missing')||c.fields.includes('pin'));
    const wind=locationChanged?status('paused','Wind check paused because a location changed.'):
      monitorWind(entry,model,now);
    const windMessage=wind.entry.flag?'The saved forecast worsened. ':
      wind.state==='paused'?wind.message+' ':'';
    return {state:'access',entry:wind.entry,windState:wind.state,changedId:changes[0].id,changes,
      message:windMessage+'Check the updated campsite details before relying on this plan. Your saved decision is unchanged.'};
  }
  function monitorWind(entry,model,now){
    const plan=entry.plan;
    const status=(state,message)=>({state,message,entry});
    if(entry.flag)return status('worse','The saved forecast worsened. Review the original plan.');
    if(!model||model.warning||model.stale||!Number.isFinite(model.init)||now-model.init>=24*HOUR||
       now<plan.issued-300000||model.init<entry.checked)
      return status('paused','Forecast check paused. Reload a current atlas to verify this plan.');
    const repeated=model.init===entry.checked;
    // Compare like-for-like scores, even if a replacement file claims the same issue.
    const prior=!repeated?null:entry.checkedHours?new Map(entry.checkedHours):
      entry.checked===plan.init?'original':null;
    const result=deterioration(plan,model,now,prior);
    if(result.gridMissing)return status('paused','The original model point is unavailable. Compare again with a new forecast.');
    if(result.missing)return status('paused','Matching forecast hours are missing. The saved decision is unchanged.');
    if(result.conflict)return status('paused','Conflicting scores for the same forecast run. Refresh before relying on this plan.');
    if(repeated&&prior)return status('held','Original decision retained.');
    const next={...entry,checked:model.init,checkedHours:result.checkedHours};
    // Only successful plan checks advance this clock. A cached forecast is not a review.
    if(model.init-entry.checked>12*HOUR){
      next.lastGap={from:entry.checked,to:model.init};
    }
    if(plan.kind==='move')next.checkedRoute=routeSamples(plan,model);
    if(result.warning)next.flag={...result.warning,init:model.init,detected:now};
    return {state:next.flag?'worse':'held',entry:next,message:next.flag?
      'The planned camp has a materially worse forecast. Review before changing course.':'No major deterioration at the planned camp.'};
  }
  function checkGap(entry){
    // Optional metadata, never a condition for reading a plan or issuing a warning.
    const gap=entry?.lastGap,step=12*HOUR;
    if(!gap||![gap.from,gap.to].every(t=>timestamp(t)&&t%step===0)||
       !(entry.plan?.init<=gap.from&&gap.from+step<gap.to&&gap.to<=entry.checked&&gap.to<entry.plan.reviewAt))
      return null;
    return {count:(gap.to-gap.from)/step-1,first:gap.from+step,last:gap.to-step};
  }
  // Recover the exact hours of the first warning from the original plan and
  // the checked scores retained with it. Never infer past wind from a score.
  function warningWindow(entry){
    const f=entry?.flag,p=entry?.plan;
    if(!f||!validEntry(entry)||!entry.checkedHours||!timestamp(f.detected)||f.init<=p.init||
       f.detected<f.init||f.detected>=p.reviewAt)return null;
    const checked=new Map(entry.checkedHours),rows=[];
    const pair=f.type==='consecutive',first=Math.floor(f.detected/HOUR)*HOUR;
    if(pair?!timestamp(f.utc):!Number.isInteger(f.hours)||f.hours<3||f.hours>8)return null;
    for(const d of p.baseline){
      for(const h of d.hours){
        if(h.utc<first||h.utc>=p.reviewAt)continue;
        if(pair?h.utc!==f.utc-HOUR&&h.utc!==f.utc:d.date!==f.date||h.hour<9||h.hour>=17)continue;
        if(!monitored(p,d,h))continue;
        rows.push({id:d.site??p.target,date:d.date,utc:h.utc,hour:h.hour,before:h.score,after:checked.get(h.utc)});
      }
    }
    if(rows.length!==(pair?2:f.hours)||rows.at(-1).date!==f.date)return null;
    const camp=rows[0].id===p.home.id?p.home:destination(p);
    const state=typeof camp.pin==='string'&&camp.pin.split(',')[0];
    if(!['BC','BCS'].includes(state))return null;
    for(const [i,r] of rows.entries()){
      if(r.id!==camp.id||i&&r.utc!==rows[i-1].utc+HOUR||
         ![r.before,r.after].every(n=>Number.isFinite(n)&&n>=0&&n<=100))return null;
      const stamp=W.local(r.utc,state);
      if(stamp.date!==r.date||stamp.hour!==r.hour)return null;
      r.offset=stamp.offset;
    }
    if(avg(rows.map(r=>r.before))!==f.before||avg(rows.map(r=>r.after))!==f.after||
       !(pair?rows.every(r=>severeDrop(r.before,r.after)):daytimeDrop(f.before,f.after)))return null;
    return {camp,rows,end:W.local(rows.at(-1).utc+HOUR,state)};
  }

  // Inspect this file's forecast without acknowledging the alert or recording another decision.
  function windReview(entry,sites,model,now=Date.now()){
    const facts=warningWindow(entry);
    if(!facts)return null;
    const {camp,rows}=facts;
    const pending=rows.filter(r=>r.utc+HOUR>now);
    const past={...facts,state:'past',message:'These hours have passed. The original warning stays on file.'};
    const pause=message=>pending.length?{...facts,state:'paused',message}:
      {...past,restPaused:message};
    if(now>=entry.plan.reviewAt)return past;
    if(!timestamp(model?.fetched)||model.fetched>now+300000||model.init>model.fetched||
       now<entry.flag.detected-300000)return pause('Check the forecast and device time.');
    const status=assess({...entry,flag:undefined},sites,model,now);
    if(status.state==='access'&&status.windState==='paused')
      return pause('The current location or forecast could not be verified.');
    if(!['access','held','worse'].includes(status.state))return pause(status.message);
    // A read-only second pass uses the same tests, allowing a window that
    // extends the first one but never counting a subset as additional.
    const original=new Set(rows.map(r=>r.utc));
    const scan=deterioration(entry.plan,model,now,null,original);
    if(!scan.checkedHours)return pause('Could not verify the remaining forecast.');
    const rest={init:model.init};
    if(scan.warning){
      const flag={...scan.warning,init:model.init,detected:now};
      const window=warningWindow({plan:entry.plan,checked:model.init,checkedHours:scan.checkedHours,flag});
      if(!window)return pause('Could not verify the remaining hours.');
      const current=calendar(model.bySite[window.camp.id]).flatMap(d=>d.hours);
      for(const row of window.rows){
        const fresh=current.find(h=>h.utc===row.utc);
        if(!fresh||W.scoreHour(fresh,entry.plan.prefs)!==row.after)
          return pause('The forecast conflicts with the additional hours.');
        row.speed=fresh.speed;
        row.gust=fresh.gust;
      }
      rest.window={...window,type:flag.type,before:flag.before,after:flag.after,
        overlap:window.rows.some(r=>original.has(r.utc))};
    }
    if(!pending.length)return {...past,rest};
    const current=calendar(model.bySite[camp.id]).flatMap(d=>d.hours);
    const latest=[];
    for(const r of pending){
      const matches=current.filter(h=>h.utc===r.utc);
      if(matches.length!==1)return pause('The forecast hours could not be matched.');
      const h=matches[0],score=W.scoreHour(h,entry.plan.prefs);
      if(h.hour!==r.hour||h.date!==r.date||!Number.isFinite(score)||
          model.init===entry.flag.init&&score!==r.after)
        return pause('The forecast conflicts with the saved warning.');
      latest.push({utc:r.utc,score,speed:h.speed,gust:h.gust});
    }
    const newer=model.init!==entry.flag.init;
    const repeats=!newer||pending.length!==rows.length?null:entry.flag.type==='consecutive'?
      rows.every((r,i)=>severeDrop(r.before,latest[i].score)):
      daytimeDrop(entry.flag.before,avg(latest.map(h=>h.score)));
    return {...facts,state:newer?'newer':'trigger',init:model.init,latest,repeats,rest};
  }

  // The saved destination's local clock determines setup. A travel afternoon
  // can also finish an hour earlier at the starting camp across the state line.
  function driveClosed(p,now){
    if(p.kind!=='move')return false;
    const day=p.baseline[departure(p)];
    const setup=day.hours.find(h=>h.hour===(p.options.arrival?.hour??17));
    if(!setup||now>setup.utc||now>=p.reviewAt)return true;
    return [p.home,destination(p)].some(camp=>{
      const state=typeof camp.pin==='string'&&camp.pin.split(',')[0];
      // Missing location data has its own access review.
      if(!['BC','BCS'].includes(state))return false;
      const local=W.local(now,state);
      return local.date===day.date&&local.hour>=17;
    });
  }

  // The selected camp describes the current location only. Never infer a
  // completed journey from dates, scores, proximity or a shared model cell.
  function tripLocation(p,current){
    if(!current)return 'unset';
    if(current.id===p.home.id)return pin(current)===p.home.pin?'origin':'changed';
    if(p.kind!=='move'||current.id!==p.target)return 'elsewhere';
    return pin(current)===destination(p).pin?'destination':'changed';
  }
  // A current forecast for the selected destination, separate from the
  // original baseline. We know the viewing hour, never the arrival time.
  function earlyWind(assessment,model,current,now=Date.now()){
    const {entry,state,windState}=assessment,p=entry.plan;
    if(tripLocation(p,current)!=='destination'||!eligible(current)||state==='due'||
       now>=p.reviewAt||now<p.issued-300000||!timestamp(now))return null;
    const day=p.baseline[departure(p)];
    const edge=day.hours.find(h=>monitored(p,day,h));
    if(!edge||now>=edge.utc||edge.utc%HOUR||edge.hour!==firstCheckHour(p)||
       (day.site??p.target)!==current.id)return null;
    const local=W.local(edge.utc,current.state);
    if(local.date!==day.date||local.hour!==edge.hour)return null;
    const until={utc:edge.utc,...local};
    const unavailable={until,unavailable:true};
    const first=Math.floor(now/HOUR)*HOUR,grid=model?.bySite?.[current.id];
    if(state==='paused'||windState==='paused'||!Array.isArray(grid?.days)||model.warning||model.stale||
       grid.cell!==destination(p).cell||!timestamp(model.init)||model.init<entry.checked||
       !timestamp(model.fetched)||model.fetched<model.init||model.fetched>now+300000||
       now-model.init>=24*HOUR||model.hour*HOUR!==first)return unavailable;
    // Check every slot against UTC. Local clocks may repeat or skip an hour.
    // The first scheduled hour belongs to the original review and is excluded.
    let next=first,peak,low,previous,count=0;
    for(const [offset,date] of grid.days.entries())for(const h of date.hours??[]){
      if(h.utc<first||h.utc>=edge.utc)continue;
      if(h.utc!==next)return unavailable;
      const stamp=W.local(next,current.state);
      const score=W.scoreHour(h,model.prefs);
      if(stamp.date!==date.date||stamp.date!==h.date||stamp.hour!==h.hour||stamp.offset!==h.offset||
         score===null||score!==h.score)return unavailable;
      const slot={...h,dayIndex:offset};
      if(!peak||slot.gust>peak.gust)peak=slot;
      if(!low&&previous?.score<W.comfortCutoff&&score<W.comfortCutoff)low=previous;
      previous=slot;
      count++;
      next+=HOUR;
    }
    if(next!==edge.utc||!peak)return unavailable;
    for(const slot of [peak,low]){
      if(slot)slot.repeated=[-HOUR,HOUR].some(delta=>{
        const other=W.local(slot.utc+delta,current.state);
        return other.date===slot.date&&other.hour===slot.hour;
      });
    }
    return {until,count,peak,low};
  }
  function savedTrip(assessment,model,now=Date.now(),current=null){
    const {entry:{plan:p},state}=assessment;
    const start=departure(p),move=p.kind==='move';
    const closed=driveClosed(p,now);
    const location=tripLocation(p,current);
    const away=location!=='unset'&&location!=='origin';
    const compare=!!model&&!model.warning&&!model.stale;
    const stops=move?[
      {camp:p.home,first:start?p.dates[0]:null,last:start?p.dates[start-1]:null},
      {camp:destination(p),first:p.dates[start],last:p.dates.at(-1)}
    ]:[{camp:p.home,first:p.dates[0],last:p.dates.at(-1)}];
    const early=location==='destination'?earlyWind(assessment,model,current,now):null;
    return {stops,closed,compare,location,away,early,reference:away||state!=='held'||closed||!compare,
      checkDrive:move&&compare&&!closed&&!away&&['held','worse'].includes(state)};
  }

  // Full-day trip tests end at the first local midnight of the departure date.
  function canTryDrive(p,now=Date.now()){
    if(p.kind!=='move'||driveClosed(p,now))return false;
    const date=p.dates[departure(p)];
    return [p.home,destination(p)].every(s=>{
      const state=typeof s.pin==='string'&&s.pin.split(',')[0];
      return s.evidence&&validSlots(s.firstComfort)&&['BC','BCS'].includes(state)&&W.local(now,state).date!==date;
    });
  }
  // Read-only. A trial changes only the cost and setup in the second column.
  // Save, monitoring and the original comparison always use the issued options.
  function checkMove(entry,sites,model,now=Date.now(),trial,currentCamp=null){
    const stop=message=>({state:'unavailable',message});
    if(!validEntry(entry)||entry.plan.kind!=='move')return stop('Choose a saved move to check a trip.');
    const p=entry.plan,best=p.alternatives[0],pair=[p.home,best];
    const location=tripLocation(p,currentCamp);
    if(location==='destination')return stop('Your current camp is the saved destination.');
    if(location!=='unset'&&location!=='origin')
      return stop('The saved drive starts at a different pin. Compare from your current camp.');
    if(pair.some(s=>!s.evidence||!validSlots(s.firstComfort)))
      return stop('This older plan lacks the original trip details. Start a new comparison.');
    const dates=p.dates.slice(departure(p)),savedHour=p.options.arrival?.hour;
    if(driveClosed(p,now))
      return stop('The saved departure window has passed. Confirm your current camp in a new comparison.');
    const changes=accessChanges(pair,sites,p);
    if(changes.length)return {...stop('Check the updated campsite details before comparing this trip.'),changes};
    // A latched alert must remain visible, even if this newer run looks better.
    if(!timestamp(model?.fetched)||model.fetched>now+300000||model.init>model.fetched)
      return stop('A current forecast is required. Reload the updated atlas.');
    const status=assess({...entry,flag:undefined},sites,model,now);
    if(!['held','worse'].includes(status.state))return stop(status.message);
    const same=model.init===p.init,review=!!entry.flag||status.state==='worse';
    if(trial!==undefined){
      if(review)return stop('Review the wind warning before testing other travel details.');
      if(!canTryDrive(p,now))return stop('The travel date has started. Check remaining hours with the saved details.');
      if(!matchesTrip(trial,p.home.id,best,dates[0])||trial.km===undefined&&trial.hour===undefined||
         trial.km!==undefined&&(!Number.isSafeInteger(trial.km)||trial.km<minimumRoad(best))||
         trial.hour!==undefined&&!validHour(trial.hour))
        return stop('Check the trial distance, setup time and trip.');
    }else if(same)return {state:'same',message:'This atlas still has the saved forecast. Reload after the next refresh to compare changes.'};
    const by=trial?.hour??savedHour;
    const km=trial?.km??p.options.road?.km;
    const cost=trial?.km===undefined?best.cost:roadCost(best,trial);
    const grids=pair.map(s=>model.bySite[s.id]);
    if(grids.some((g,i)=>!g?.cell||g.cell!==pair[i].cell)||grids[0].cell===grids[1].cell)
      return stop('Both original forecast points are required. Reload the updated atlas.');
    if(model.init===entry.checked&&entry.checkedRoute!==undefined){
      const conflict=routeSamples(p,model).some((samples,i)=>{
        const prior=entry.checkedRoute?.[i];
        if(!Array.isArray(prior)||!prior.every(v=>Array.isArray(v)&&v.length===2))return true;
        const old=new Map(prior);
        return samples.some(([t,value])=>t>=Math.floor(now/HOUR)*HOUR&&old.get(t)!==value);
      });
      if(conflict)return stop('Conflicting scores for the same forecast run. Refresh before checking the drive.');
    }
    const endpoints=pair.map(s=>sites.find(site=>site.id===s.id));
    const today=endpoints.map(s=>W.local(now,s.state));
    const started=today.map(t=>t.date===dates[0]);
    const partial=started.some(Boolean);
    const first=started.map((current,i)=>current?Math.max(9,W.local(Math.ceil(now/HOUR)*HOUR,endpoints[i].state).hour):9);
    const periods=grids.map((grid,i)=>dates.map((date,j)=>{
      const d=calendar(grid).find(day=>day.date===date);
      if(!d?.hours.length)return null;
      const hours=d.hours.map(h=>({...h,score:W.scoreHour(h,p.prefs)}));
      const current=started[i]&&j===0;
      if(hours.at(-1).hour!==23||!hours.every((h,k)=>Number.isFinite(h.score)&&
         h.date===date&&h.utc===model.init+h.lead*HOUR&&(!k||h.utc===hours[k-1].utc+HOUR)))return null;
      if(current)return hours[0].utc===Math.floor(now/HOUR)*HOUR?{date,hours}:null;
      const full={...d,hours,comfort:W.comfort(hours,false,p.prefs)};
      return complete(full)?full:null;
    }));
    if(periods.some(days=>days.includes(null)))
      return stop('Matching forecast hours are missing for this trip. Reload the updated atlas.');

    // Use identical unelapsed slots in both columns, even across the BC/BCS clock boundary.
    const count=(s,i,hour)=>s.hours-s.firstComfort.filter(t=>t<Math.max(first[i],hour)).length;
    const totalsFor=(home,away,hour)=>({
      stay:count(home,0,9),low:count(away,1,hour??17),high:count(away,1,hour??9)
    });
    const updated=periods.map((days,i)=>{
      if(!partial)return summarize(endpoints[i],grids[i].cell,days,0);
      const slots=days.map(comfortableSlots);
      return {hours:slots.flat().length,firstComfort:slots[0],
        daily:days.map((d,j)=>({date:d.date,slots:slots[j],hours:slots[j].length}))};
    });
    // The original baseline follows the planned camp. Also verify the starting
    // camp and pre-setup slots before using another copy of the original issue.
    if(same&&pair.some((s,i)=>{
      const fresh=updated[i];
      return !fresh.daily||JSON.stringify(fresh.firstComfort)!==JSON.stringify(s.firstComfort)||
        fresh.daily.some((d,j)=>{
          const prior=s.daily[j+departure(p)];
          return (prior.slots!==undefined&&JSON.stringify(d.slots)!==JSON.stringify(prior.slots))||
            ['daytime','general','hours','wind','gust'].some(k=>d[k]!==prior[k]);
        });
    }))return stop('Conflicting scores for the saved forecast. Refresh before testing the drive.');
    const original=totalsFor(...pair,savedHour),current=totalsFor(...updated,by);
    const required=dates.length;
    const latest=partial?null:tests(updated[0],updated[1],cost,0);
    const misses=latest?.misses??[];
    if(km&&misses.includes('daytime')&&latest.gain>=15+directCost(best))
      misses[misses.indexOf('daytime')]='road';
    if(current.high-current.stay<required&&!misses.includes('hours'))misses.push(by?'travel':'hours');
    const outcome=misses.length?'short':current.low-current.stay<required?'conditional':'enough';
    const result={state:partial?'remaining':'full',original,current,required,outcome,misses,
      review,init:model.init,first,scores:partial?null:updated.map(s=>({daytime:s.daytime,general:s.general}))};
    if(trial){
      result.trial={km,hour:by,same};
      if(!same){
        // Hold the camps and dates fixed. Either input can veto the drive,
        // and sometimes the combination matters even when each alone passes.
        const verdict=(misses,counts)=>misses.length||counts.high-counts.stay<required?'short':
          counts.low-counts.stay<required?'conditional':'enough';
        result.trial.travelOnly=verdict(tests(p.home,best,cost,departure(p)).misses,totalsFor(...pair,by));
        result.trial.weatherOnly=verdict(tests(updated[0],updated[1],best.cost,0).misses,totalsFor(...updated,savedHour));
      }
    }
    if(!review){
      // One reason can hide a different bad day. Keep all failures and compare
      // only the travel dates. A setup or road trial never changes daily wind.
      if(latest&&misses.length&&!same){
        const saved=dayDifferences(p.home,best,departure(p));
        const changes=dayDifferences(...updated,0);
        result.shortfall={gain:latest.gain,generalGain:latest.generalGain,
          threshold:dayChange,needed:requiredWins(required),requiredGain:15+cost,wins:latest.wins,
          days:changes.map((gain,i)=>({date:dates[i],saved:saved[i],gain}))};
      }
      result.daySlots=updated.map((s,i)=>s.daily.map(({date,hours,slots},j)=>({
        date,hours,slots,wind:Object.fromEntries(periods[i][j].hours.filter(h=>h.hour>=9&&h.hour<17)
          .map(({hour,speed,gust})=>[hour,{speed,gust}]))
      })));
      // Use the same remaining local hours for the saved and latest cutoff.
      // A full-day deadline cannot be carried into a partial-day comparison.
      const cutoff=(camp,c)=>latestSetup(camp.firstComfort.filter(h=>h>=first[1]),c.high-c.stay,required);
      if(!savedHour&&original.low-original.stay<required&&original.high-original.stay>=required)
        result.originalSetupBy=cutoff(best,original);
      if(outcome==='conditional')result.setupBy=cutoff(updated[1],current);
      // On the drive date, compare hours at the same setup time under both
      // forecasts. No full-day verdict, road trial or new plan is implied.
      if(partial){
        if(first.every(h=>h===9)){
          const daylight=morningCheck(p,periods,endpoints,now);
          if(daylight)result.morning=daylight;
        }
        result.setups=[];
        for(let hour=first[1];hour<=17;hour++){
          const saved=count(best,1,hour),latest=count(updated[1],1,hour);
          result.setups.push({hour,saved,latest});
        }
      }
    }
    if(latest)result.roadLimit=roadLimit(best,latest.gain);
    if(!partial&&!review&&!misses.length)
      Object.assign(result,windExamples(periods,grids,p.prefs,cost,by));
    return result;
  }
  return {defaults,radii,eligible,evaluate,widen,paidBackup,issue,assess,checkGap,checkMove,destination,valid,validEntry,pin,samePins,roadFactor,roadWarning,roadUpdate,distance,nearby,searchPoints,boundary,travel,timing,repeatDrive,outing,fromPin,
    departure,remaining,stayFacts,hourBalance,hourTradeoffs,gainHours,gainDetail,departureChange,outdoorTime,setupCutoff,readableTest,stationPair,windDeadlines,windRoads,driveAgreement,agreementRoad,roadLimit,minimumRoad,detourRisk,crossingTest,roadValues,roadTest,roadTotals,roadGaps,surfaceChoices,roadComparison,roadReversal,driveEstimate,daylight,windReview,savedTrip,driveClosed,canTryDrive};
})(typeof module!=='undefined'?require('./wind.js'):Wind);
if(typeof module!=='undefined')module.exports=Planner;
