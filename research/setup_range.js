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
  return {compare};
})(typeof module!=='undefined'?require('./planner.js'):Planner);
if(typeof module!=='undefined')module.exports=SetupRange;
