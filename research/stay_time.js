// Explain an existing stay. Never edit a trip, select a new camp or supply a travel input.
const StayTime=((P,S)=>{
  function compare(sites,model,p,layers){
    if(p?.kind!=='stay'||p.version!==undefined||!p.home||!p.options||!p.alternatives?.length||
       p.options.road||p.options.arrival||p.options.drive||p.options.origin!==p.home.id||
       p.target!==p.home.id||!Array.isArray(p.dates)||p.options.days!==p.dates.length||
       !model||model.stale||model.warning||!['current','due'].includes(model.status)||
       !model.prefs||!Number.isFinite(model.init)||!Number.isFinite(model.fetched)||model.fetched<model.init)return null;
    const a=p.alternatives[0],n=P.remaining(p),start=P.departure(p);
    if(!a?.misses?.length||!Array.isArray(a.firstComfort)||!Number.isInteger(n)||n<2||n>7||
       !P.samePins(sites,p.home,a)||![p.home,a].every(c=>S.matches(c,model,p.dates)))return null;
    // A clock change or a new forecast can make an old preview inapplicable.
    const pair=sites.filter(s=>s.id===p.home.id||s.id===a.id);
    const now=P.evaluate(pair,model,p.options);
    if(now.kind!=='stay'||now.dates.some((d,i)=>d!==p.dates[i])||
       JSON.stringify(now.home)!==JSON.stringify(p.home)||
       JSON.stringify(now.alternatives[0])!==JSON.stringify(a))return null;
    const gains=[];
    let latest=null;
    for(let hour=9;hour<=17;hour++){
      const balance=P.hourBalance(p,hour);
      if(!balance||balance.low!==balance.high||balance.stay!==p.home.hours)return null;
      const net=balance.low-balance.stay;
      if(net!==a.hoursGained-a.firstComfort.filter(t=>t<hour).length)return null;
      gains.push(net);
      if(net>=n)latest=hour;
    }
    const limit=P.roadLimit(a);
    const map=limit===null?'direct':P.roadGaps(layers,p.home,a,limit)?.result??'missing';
    return {gains,latest,limit,map,required:n,start:p.dates[start]};
  }
  return {compare};
})(typeof module!=='undefined'?require('./planner.js'):Planner,
   typeof module!=='undefined'?require('./short_stay.js'):ShortStay);
if(typeof module!=='undefined')module.exports=StayTime;
