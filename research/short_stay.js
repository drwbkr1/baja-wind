// Vary the last date of a preview without giving a different camp a chance to win.
const ShortStay=((P,W)=>{
  const valid=h=>Number.isInteger(h)&&h>=9&&h<=17;
  const HOUR=3600000;

  function matches(camp,model,dates){
    const grid=model.bySite?.[camp.id];
    if(!camp.cell||grid?.cell!==camp.cell||!Array.isArray(grid.days)||
       camp.daily?.length!==dates.length)return false;
    const all=[...grid.days,grid.extraDate];
    const start=all.findIndex(d=>d?.date===dates[0]);
    return start>0&&dates.every((date,i)=>{
      const d=all[start+i],saved=camp.daily[i];
      if(!date||d?.date!==date||saved?.date!==date||!W.complete(d)||
         i&&d.hours[0].utc!==all[start+i-1].hours.at(-1).utc+HOUR)return false;
      if(d.hours.some(h=>h.date!==date||!Number.isInteger(h.lead)||h.lead<0||h.lead>=216||
         h.utc!==model.init+HOUR*h.lead||h.utc<model.fetched||h.score!==W.scoreHour(h,model.prefs)))return false;
      const c=W.comfort(d.hours,false,model.prefs);
      return ['general','daytime','comfortable'].every(k=>c[k]===d.comfort[k])&&
        c.general===saved.general&&c.daytime===saved.daytime&&c.comfortable===saved.hours&&
        d.hours.filter(h=>h.hour>=9&&h.hour<17&&h.score>=80).map(h=>h.hour).join()===saved.slots?.join();
    });
  }

  function compare(sites,model,p,balance,layers){
    if(!balance||p?.kind!=='move'||p.version!==undefined||!p.options||!p.home||
       !Array.isArray(p.dates)||p.dates.length!==p.options.days||p.options.road?.blocked||
       !model||model.stale||model.warning||!['current','due'].includes(model.status)||
       !Number.isFinite(model.init)||!Number.isFinite(model.fetched)||model.fetched<model.init||
       !model.prefs||W.comfortCutoff!==80)return null;
    const a=p.alternatives?.[0],wait=P.departure(p),n=P.remaining(p);
    if(!a||a.id!==p.target||a.misses?.length!==0||n<3||n>7||!P.samePins(sites,p.home,a)||
       ![p.home,a].every(c=>matches(c,model,p.dates)))return null;
    const pair=[p.home,a].map(c=>sites.find(s=>s.id===c.id));
    const {arrival,road,drive,...options}=p.options;
    const first=arrival?.hour??9,last=arrival?.hour??balance.cutoff??17;
    if(!valid(first)||!valid(last)||last<first||options.origin!==p.home.id||
       arrival&&!valid(arrival.hour)||road&&(!Number.isSafeInteger(road.km)||road.km<P.minimumRoad(a)))return null;
    for(const trip of [drive,road,arrival]){
      if(trip&&(trip.origin!==p.home.id||trip.destination!==a.id||trip.date!==p.dates[wait]))return null;
    }
    const early=P.hourBalance(p,first),late=P.hourBalance(p,last);
    if(!early||!late||balance.stay!==early.stay||balance.high!==early.high||
       balance.low!==late.low||balance.cutoff!==P.setupCutoff(p))return null;
    const rows=[];
    for(let days=2;days<=n;days++){
      // Test the two original pins in isolation. A failed shorter trip must still
      // have an hour count, so apply the distance and setup after the wind tests.
      const q=P.evaluate(pair,model,{...options,days:wait+days});
      const b=q.alternatives?.[0],j=days-1;
      if(!b||b.id!==a.id||b.km!==a.km||b.backtrack!==a.backtrack||
         q.dates.some((d,i)=>p.dates[i]!==d))return null;
      const net=h=>b.hoursGained-b.firstComfort.filter(t=>t<h).length;
      const low=net(last),high=net(first);
      if(low!==late.rows[j].low-late.rows[j].stay||high!==early.rows[j].high-early.rows[j].stay)return null;
      let reason=b.misses[0]||null,by=null,map=null,limit=null;
      if(!reason){
        const test=P.driveEstimate(b,days,road?.km,arrival?.hour);
        if(!test||test.high!==high||net(test.latest)<days)return null;
        by=test.latest;
        limit=test.limit;
        if(test.outcome==='distance')reason='road';
        else if(high<days)reason='travel';
        if(!road&&!reason)map=P.roadGaps(layers,p.home,b,test.limit)?.result??'missing';
      }
      const pattern=reason==='consistency'?P.stayFacts(q):null;
      rows.push({days,date:q.dates.at(-1),low,high,by,reason,map,limit,pattern});
    }
    const full=rows.at(-1);
    if(full.reason||full.low<n||full.by<last||full.high!==balance.high-balance.stay)return null;
    return {start:p.dates[wait],first,last,km:road?.km,rows};
  }
  return {compare,matches};
})(typeof module!=='undefined'?require('./planner.js'):Planner,
   typeof module!=='undefined'?require('./wind.js'):Wind);
if(typeof module!=='undefined')module.exports=ShortStay;
