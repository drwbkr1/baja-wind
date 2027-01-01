// Read the exact camp's place in the active preview, independently of its card rank.
const MapDrive=((P,Fit)=>{
  function inspect(p,id,dates,outing,hour){
    if(!outing||p?.options?.road||p?.options?.arrival||p?.options?.drive)return null;
    const fit=Fit.status(p,id,dates);
    if(!fit||fit.code==='home')return null;
    const a=p.alternatives.find(s=>s.id===id);
    if(!a)return {code:fit.code,label:fit.label};
    const n=dates.length;
    // The selected span may follow days spent at home. Only travel dates count.
    if(outing.stay.hours!==p.home.hours||Math.abs(outing.km-a.km)>.000001||
       hour!==undefined&&(!Number.isInteger(hour)||hour<9||hour>17))return null;
    if(a.misses.length){
      // Project just this alternative onto the same explanation used by Why stay.
      const facts=P.stayFacts({...p,kind:'stay',target:p.home.id,alternatives:[a]});
      return facts?{code:fit.code,facts,alt:a}:null;
    }
    const trial=P.driveEstimate(a,n,undefined,hour);
    if(!trial||trial.low!==outing.late.hours-outing.stay.hours||
       trial.high!==outing.early.hours-outing.stay.hours)return null;
    const drive={origin:p.home.id,destination:id,date:dates[0]};
    return {code:fit.code,drive,hour,trial,needed:n};
  }
  return {inspect};
})(typeof module!=='undefined'?require('./planner.js'):Planner,
   typeof module!=='undefined'?require('./pick_fit.js'):PickFit);
if(typeof module!=='undefined')module.exports=MapDrive;
