// Identify one failed score test without reissuing or changing a saved plan.
const DriveChanges=((P,W)=>{
  const mean=values=>values.reduce((a,b)=>a+b,0)/values.length;
  const score=v=>Number.isFinite(v)&&v>=0&&v<=100;
  function focus(p,r){
    const facts=r?.shortfall;
    if(!facts||r.state!=='full'||r.review!==false||r.outcome!=='short'||!(r.init>p?.init)||
       p.kind!=='move'||!P.valid(p)||!Array.isArray(r.misses))return null;
    const reason=['worse-day','consistency','already-comfortable','destination','daytime','general']
      .find(k=>r.misses.includes(k));
    if(!reason)return null;
    const camps=[p.home,p.alternatives[0]],start=P.departure(p),dates=p.dates.slice(start);
    const {days,threshold}=facts;
    if(!Array.isArray(days)||days.length!==dates.length||r.daySlots?.length!==2||r.scores?.length!==2||
       new Set(dates).size!==dates.length||!Number.isFinite(threshold)||threshold<=0)return null;
    // Review scores use the original preferences, even after the atlas sliders change.
    const updated=[[],[]];
    for(const [k,camp] of camps.entries()){
      const rows=r.daySlots[k];
      if(!Array.isArray(rows)||rows.length!==dates.length)return null;
      for(const key of ['daytime','general']){
        const saved=camp.daily.slice(start).map(d=>d[key]);
        if(!saved.every(score)||mean(saved)!==camp[key])return null;
      }
      for(const [i,date] of dates.entries()){
        const row=rows[i];
        if(row?.date!==date||days[i]?.date!==date)return null;
        const hourly=[];
        for(let h=9;h<17;h++){
          const wind=row.wind?.[h];
          if(!wind)return null;
          const value=W.scoreHour(wind,p.prefs);
          if(!score(value))return null;
          hourly.push(value);
        }
        updated[k].push(mean(hourly));
      }
      if(mean(updated[k])!==r.scores[k]?.daytime)return null;
    }
    if(days.some((d,i)=>d.saved!==camps[1].daily[start+i].daytime-camps[0].daily[start+i].daytime||
       d.gain!==updated[1][i]-updated[0][i]))return null;
    if(reason==='worse-day'||reason==='consistency'){
      // A new loss takes precedence. For consistency show a former win
      // that slipped furthest below the daily target. Break ties by date.
      let index=-1;
      for(const [i,d] of days.entries()){
        const lost=reason==='worse-day'?d.gain< -threshold:d.saved>=threshold&&d.gain<threshold;
        if(lost&&(index<0||d.gain<days[index].gain))index=i;
      }
      if(index<0)return null;
      return {reason,date:dates[index],before:camps.map(c=>c.daily[start+index].daytime),
        after:updated.map(values=>values[index])};
    }
    const key=reason==='general'?'general':'daytime';
    const before=camps.map(c=>c[key]),after=r.scores.map(c=>c[key]);
    if(![...before,...after].every(score)||
       after[1]-after[0]!==facts[key==='general'?'generalGain':'gain'])return null;
    return {reason,date:null,before,after};
  }
  return {focus};
})(typeof module!=='undefined'?require('./planner.js'):Planner,
   typeof module!=='undefined'?require('./wind.js'):Wind);
if(typeof module!=='undefined')module.exports=DriveChanges;
