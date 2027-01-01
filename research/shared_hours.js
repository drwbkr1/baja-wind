// Compare local hours on an unsaved preview. Keep the planner and scores unchanged.
const SharedHours=((P,W)=>{
  function group(hours){
    const spans=[];
    for(const hour of hours){
      const tail=spans.at(-1);
      if(tail&&tail.end===hour)tail.end++;
      else spans.push({start:hour,end:hour+1});
    }
    return spans;
  }
  function compare(p,model,earlier){
    if(!p?.alternatives?.length||!p.home||!model||!earlier||p.version||p.kind!=='move'||
       !p.target||p.home.cell===p.alternatives[0].cell)return null;
    const check=P.driveAgreement(p,model,earlier);
    if(!check)return null;
    const days=p.dates.slice(P.departure(p)),by=p.options.arrival?.hour;
    const dates=[p.home,p.alternatives[0]].map(camp=>[model,earlier].map(m=>{
      const g=m.bySite[camp.id];
      return days.map(date=>{
        const d=[...g.days.slice(1),g.extraDate].find(day=>day?.date===date);
        if(!W.complete(d))return null;
        const daylight=d.hours.filter(h=>h.hour>=9&&h.hour<17);
        if(daylight.some((h,i)=>h.date!==date||h.hour!==i+9||
          h.utc!==m.init+h.lead*3600000||h.score!==W.scoreHour(h,m.prefs)))return null;
        return daylight.filter(h=>h.score>=W.comfortCutoff).map(h=>h.hour);
      });
    }));
    if(dates.some(pair=>pair.some(run=>run.includes(null))))return null;
    // Validate the unrounded score classifications against the actual preview.
    if([p.home,p.alternatives[0]].some((s,k)=>dates[k][0].some((slots,i)=>
      slots.join()!==s.daily[P.departure(p)+i]?.slots?.join())))return null;
    function at(hour){
      const rows=days.map((date,i)=>{
        const favor=[0,1].map(j=>{
          const stay=dates[0][j][i],move=dates[1][j][i].filter(h=>i||h>=hour);
          return {added:move.filter(h=>!stay.includes(h)),lost:stay.filter(h=>!move.includes(h))};
        });
        const [current,previous]=favor;
        const same=current.added.filter(h=>previous.added.includes(h));
        return {date,current,previous,same};
      });
      for(const key of ['current','previous']){
        const net=rows.reduce((n,r)=>n+r[key].added.length-r[key].lost.length,0);
        if(net!==check[key][hour===17?'low':'high'])return null;
      }
      return {hour,rows};
    }
    const early=at(by??9),late=by===undefined?at(17):early;
    if(!early||!late)return null;
    return {early,late};
  }
  return {group,compare};
})(typeof module!=='undefined'?require('./planner.js'):Planner,
   typeof module!=='undefined'?require('./wind.js'):Wind);
if(typeof module!=='undefined')module.exports=SharedHours;
