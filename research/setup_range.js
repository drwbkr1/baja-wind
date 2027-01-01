// A move preview includes the cutoff hour. Keep the full span for the detailed tables.
const SetupRange=((P,W)=>{
  function compare(p){
    const all=P.hourBalance(p);
    if(!all)return null;
    const {stay,low,high}=all;
    const cutoff=P.setupCutoff(p);
    if(!cutoff)return {all,stay,low,high,cutoff:null};
    const needed=P.remaining(p);
    const last=P.hourBalance(p,cutoff),later=P.hourBalance(p,cutoff+1);
    // Use only the original drive's slots, including when the forecast has changed.
    if(!last||!later||last.low-stay!==needed||later.low-stay!==needed-1||
       low>later.low||last.low>high||high-stay!==p.alternatives[0].hoursGained)return null;
    return {all,stay,low:last.low,high,cutoff,later:later.low-stay};
  }
  // Read the plan's original hourly slots. Waiting days cancel on both sides.
  function travelDay(p,hour){
    const alt=p?.alternatives?.[0],home=p?.home,opt=p?.options;
    const valid=h=>Number.isInteger(h)&&h>=9&&h<=17;
    if(!alt||!home||!opt||!Array.isArray(p.dates)||!valid(hour)||opt.days!==p.dates.length||
       !['stay','move'].includes(p.kind)||opt.road?.blocked||p.dates.length>7||
       p.version&&(!P.valid(p)||!P.outdoorTime(p,hour))||
       home.id!==opt.origin||home.id===alt.id||p.target!==(p.kind==='move'?alt.id:home.id))return null;
    const skip=P.departure(p),days=P.remaining(p),date=p.dates[skip];
    if(!Number.isInteger(skip)||skip<0||days<2||!date||
       new Set(p.dates).size!==p.dates.length||opt.arrival&&opt.arrival.hour!==hour)return null;
    for(const t of [opt.arrival,opt.road,opt.drive]){
      if(t&&(t.origin!==home.id||t.destination!==alt.id||t.date!==date))return null;
    }
    for(const site of [home,alt]){
      if(!Array.isArray(site.daily)||site.daily.length!==p.dates.length||!Array.isArray(site.firstComfort))return null;
      let total=0;
      for(let i=skip;i<p.dates.length;i++){
        const d=site.daily[i];
        if(!d||d.date!==p.dates[i]||!Array.isArray(d.slots)||d.slots.length!==d.hours||
           !d.slots.every((h,j)=>valid(h)&&h<17&&(!j||h>d.slots[j-1])))return null;
        total+=d.hours;
      }
      const first=site.daily[skip].slots;
      if(total!==site.hours||site.firstComfort.length!==first.length||
         !first.every((h,j)=>h===site.firstComfort[j]))return null;
    }
    const balance=P.hourBalance(p,hour);
    if(!balance||balance.low!==balance.high||balance.stay!==home.hours||
       balance.earlyLead!==balance.lateLead||alt.hoursGained!==alt.hours-home.hours)return null;
    const first=balance.rows[0].high-balance.rows[0].stay,net=balance.high-balance.stay;
    const lost=alt.firstComfort.filter(t=>t<hour).length;
    if(net!==alt.hoursGained-lost||first!==alt.firstComfort.length-lost-home.firstComfort.length)return null;
    return {date,days,hour,first,net,since:balance.earlyLead};
  }
  function arrivalRange(p,view){
    if(!view||!p?.options)return null;
    const by=p.options.arrival?.hour;
    const early=travelDay(p,by??9),late=travelDay(p,by??view.cutoff??17);
    if(!early||!late||view.cutoff!==P.setupCutoff(p)||view.stay!==p.home.hours||
       early.net!==view.high-view.stay||late.net!==view.low-view.stay)return null;
    return {date:early.date,low:late.first,high:early.first};
  }
  // A pre-departure check compares the full saved range to the chosen trial
  // or newer weather. This table deliberately includes late setup times.
  function checkDay(p,r){
    if(r?.state!=='full'||r.review||!p?.version||!P.valid(p)||!Array.isArray(r.first)||
       r.first.length!==2||!r.first.every(h=>h===9)||!r.daySlots||r.init<p.init||
       !Number.isFinite(r.init)||!r.trial?.same&&r.init===p.init)return null;
    const by=p.options.arrival?.hour;
    function column(hours,totals){
      if(!hours||!totals)return null;
      const {rows,unknown}=hours;
      const stay=rows.reduce((n,d)=>n+d.stay.slots.length,0);
      const high=rows.reduce((n,d)=>n+d.move.slots.length,0);
      const first=rows[0],late=unknown?first.move.slots.length:0;
      if(stay!==totals.stay||high!==totals.high||high-late!==totals.low)return null;
      const gain=first.move.slots.length-first.stay.slots.length;
      return {low:gain-late,high:gain};
    }
    const saved=column(P.outdoorTime(p,by),r.original);
    const current=column(P.outdoorTime(p,r.trial?.hour??by,r),r.current);
    return saved&&current?{saved,current}:null;
  }
  // Summarize an existing departure-day check, never a preview or a trial.
  // With a saved setup time the comparison is for that hour alone.
  function departureHours(r,saved){
    if(r?.state!=='remaining'||r.review||r.trial||!r.current||!r.setups?.length)return null;
    const {stay,low,high}=r.current,need=r.required;
    const times=r.setups;
    if(![stay,low,high,need].every(Number.isInteger)||low>high||need<2||need>7||
       times[0].hour!==r.first?.[1]||times.at(-1).hour!==17||
       !times.every(({hour,latest},i)=>Number.isInteger(hour)&&hour>=9&&
         Number.isInteger(latest)&&latest>=0&&(!i||hour===times[i-1].hour+1&&latest<=times[i-1].latest)))return null;
    const fixed=saved!=null?times.find(t=>t.hour===saved):null;
    if(saved!=null&&!fixed||low!==(fixed||times.at(-1)).latest||high!==(fixed||times[0]).latest)return null;
    const least=low-stay,best=high-stay;
    const state=best<need?'short':least<need?'conditional':'enough';
    const cutoff=state==='conditional'?times.filter(t=>t.latest-stay>=need).at(-1)?.hour:undefined;
    if(state!==r.outcome||cutoff!==r.setupBy)return null;
    return {state:r.morning?.misses.length?'daytime':state,need,least,best,cutoff};
  }
  // A separate look back at the *same* issue. Do not move a receipt earlier,
  // count elapsed hours, or write a retroactive review into the saved entry.
  function morningReplay(entry,sites,forecast,model,now,r){
    if(r?.state!=='remaining'||r.review||r.trial||r.morning||!r.setups?.length||
       !P.validEntry(entry)||entry.flag||entry.plan.kind!=='move'||!Number.isFinite(now))return null;
    const p=entry.plan,t=W.freshness(forecast,now);
    if(t.warning||!model||model.warning||t.init!==r.init||t.init!==model.init||t.init<=p.init||
       t.fetched!==model.fetched||t.hour!==model.hour||entry.checked>t.init||P.driveClosed(p,now))return null;
    const pair=[p.home,P.destination(p)].map(c=>sites.find(s=>s.id===c.id));
    if(pair.some(s=>!s||!['BC','BCS'].includes(s.state)))return null;
    const day=p.baseline[P.departure(p)];
    const nine=day.hours.find(h=>h.hour===9)?.utc;
    if(!Number.isFinite(nine)||nine%3600000)return null;
    // The two Baja clocks differ by at most an hour. Either end can start first.
    const at=[nine-3600000,nine].find(utc=>pair.some(s=>{
      const local=W.local(utc,s.state);
      return local.date===day.date&&local.hour===9;
    }));
    if(!Number.isFinite(at)||at>=now||p.issued>at)return null;
    const starts=pair.map(s=>W.local(at,s.state));
    if(starts.some(d=>d.date!==day.date||![8,9].includes(d.hour)))return null;
    if(t.fetched>at)return {state:'late'};
    const earlier=W.build(forecast,pair,at,p.prefs);
    if(earlier.warning)return null;
    for(const [i,site] of pair.entries()){
      const grid=earlier.bySite[site.id],live=model.bySite?.[site.id];
      if(!grid||!live||grid.cell!==live.cell)return null;
      const recorded=entry.checked===t.init?entry.checkedRoute?.[i]:null;
      if(recorded!=null&&(!Array.isArray(recorded)||recorded.some(v=>!Array.isArray(v)||v.length!==2)))return null;
      const prior=new Map(recorded||[]);
      const current=new Map(live.days.flatMap(d=>d.hours.map(h=>[h.utc,h])));
      for(const d of grid.days)for(const h of d.hours){
        if(h.hour<9||h.hour>=17||!p.dates.includes(h.date))continue;
        if(prior.has(h.utc)&&prior.get(h.utc)!==h.score)return null;
        const slot=current.get(h.utc);
        if(h.utc>=t.hour*3600000&&(!slot||slot.speed!==h.speed||slot.gust!==h.gust))return null;
      }
    }
    // Project the original plan at the cutoff. A real later check may only
    // contain the unelapsed slots, so it cannot serve as an earlier baseline.
    const replay=P.checkMove({plan:p,checked:p.init},pair,earlier,at);
    if(replay.state!=='remaining'||replay.review||!replay.morning)return null;
    return {state:'available',at,morning:replay.morning,
      clocks:starts.map((s,i)=>({hour:s.hour,state:pair[i].state}))};
  }
  // Use the already selected forecast, local dates and elapsed-hour limits.
  // Trim before looking for a stretch. A later block may now be the best one.
  function outingDays(times){
    const rows=times?.rows;
    if(!Array.isArray(rows)||rows.length<2||rows.length>7||typeof times.unknown!=='boolean'||
       new Set(rows.map(r=>r?.date)).size!==rows.length)return null;
    for(const [i,r] of rows.entries()){
      if(!r?.date)return null;
      for(const c of [r.stay,r.move]){
        if(!Number.isInteger(c?.from)||c.from<9||c.from>17||i&&c.from!==9||
           !Array.isArray(c.slots)||!c.slots.every((v,j)=>Number.isInteger(v)&&v>=c.from&&
             v<17&&(!j||v>c.slots[j-1])))return null;
        const best=W.longestStretch(c.slots);
        if(c.longest?.start!==best?.start||c.longest?.end!==best?.end)return null;
      }
    }
    const count=(side,hour)=>{
      const spans=rows.map((r,i)=>{
        const slots=r[side].slots.filter(h=>i||h>=hour);
        const best=W.longestStretch(slots);
        return {length:slots.length,run:best?best.end-best.start:0};
      });
      const days=[2,3,4].map(n=>spans.filter(s=>s.run>=n).length);
      const split=[2,3,4].map(n=>spans.filter(s=>s.length>=n&&s.run<n).length);
      return {hour,days,split,hours:spans.reduce((s,t)=>s+t.length,0)};
    };
    const stay=count('stay',rows[0].stay.from),start=rows[0].move.from;
    const move=Array.from({length:times.unknown?18-start:1},(_,j)=>count('move',start+j));
    if(stay.days[0]!==times.stay||move[0].days[0]!==times.high||
       move.at(-1).days[0]!==times.low)return null;
    return {date:rows[0].date,length:rows.length,stay,move};
  }
  // Compare actual start sets, not just whether the date still has a stretch.
  // Both columns use the same setup and the newer local availability limit.
  function outingUpdate(original,current,duration){
    if(![2,3,4].includes(duration)||!outingDays(original)||!outingDays(current)||
       original.rows.length!==current.rows.length)return null;
    const starts=(slots,from)=>slots.filter((h,i)=>h>=from&&slots[i+duration-1]===h+duration-1);
    const rows=[];
    for(const [i,row] of current.rows.entries()){
      const prior=original.rows[i],from=row.move.from;
      if(prior.date!==row.date||prior.move.from>from||prior.stay.from>row.stay.from)return null;
      const saved=starts(prior.move.slots,from),latest=starts(row.move.slots,from);
      const shared=saved.filter(h=>latest.includes(h));
      const state=!saved.length?(latest.length?'added':'none'):!latest.length?'lost':
        !shared.length?'shift':shared[0]===saved[0]?'kept':'later';
      rows.push({date:row.date,from,saved,latest,shared,state});
    }
    return rows;
  }
  return {compare,travelDay,arrivalRange,checkDay,departureHours,morningReplay,outingDays,outingUpdate};
})(typeof module!=='undefined'?require('./planner.js'):Planner,
   typeof module!=='undefined'?require('./wind.js'):Wind);
if(typeof module!=='undefined')module.exports=SetupRange;
