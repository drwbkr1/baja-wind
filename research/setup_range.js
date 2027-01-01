// A move preview includes the cutoff hour. Keep the full span for the detailed tables.
const SetupRange=(P=>{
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
  return {compare,travelDay,arrivalRange,checkDay};
})(typeof module!=='undefined'?require('./planner.js'):Planner);
if(typeof module!=='undefined')module.exports=SetupRange;
