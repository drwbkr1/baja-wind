// Small, north-up road views in metres around the original pin. No path inference.
const LocalMap=(()=>{
  const find=id=>sites.find(s=>s.id===id);
  function usable(s){
    const now=find(s.id);
    return now&&layers.approaches?.[s.id]&&(!s.pin||
      (s.pin===[now.state,now.lat,now.lon].join(',')&&s.precision===now.precision&&s.name===now.name));
  }
  // Use the same 250 m scale as the close-up ruler, independent of zoom.
  // The closest point can lie between two vertices outside that radius.
  function coverage(lines){
    let track=false;
    for(const [kind,,pts] of lines){
      if(kind==='shore')continue;
      for(let i=1;i<pts.length;i++){
        const [x,y]=pts[i-1],dx=pts[i][0]-x,dy=pts[i][1]-y;
        const length2=dx*dx+dy*dy;
        if(!length2)continue;
        const t=Math.min(1,Math.max(0,-(x*dx+y*dy)/length2));
        if(Math.hypot(x+t*dx,y+t*dy)>250)continue;
        if(kind!=='track')return 'road';
        track=true;
      }
    }
    return track?'track':'none';
  }
  function sourceLinks(record){
    const urls=[record.source_url,...(record.check_url||'').split('|')].filter(Boolean);
    return urls.map(url=>{
      try{
        const u=new URL(url);
        if(['https:','http:'].includes(u.protocol)&&!u.username&&!u.password)
          return link(u.href,sourceName(url,urls));
      }catch{}
      return '';
    }).filter(Boolean).join(' · ');
  }
  // Use the same current roster entry as the map. The original comparison
  // keeps its own evidence and can predate a correction to an access note.
  function access(s,role){
    const held=s.review==='hold';
    return '<details class="pin-access"><summary>'+role+' access · '+esc(s.name)+
      (held?' · On hold':'')+'</summary><div>'+
      '<small>Current atlas · '+(s.precision==='area'?'Area pin':'Site pin')+
      ' · Checked '+esc(s.checked_on)+'</small>'+
      (s.access_alert?'<p class="area-warning">'+esc(s.access_alert)+'</p>':'')+
      '<p>'+esc(s.access_notes)+'</p><p><b>Overnight</b> · '+esc(s.overnight_evidence)+'</p>'+
      '<p><b>Fees</b> · '+esc(s.fee_detail)+'</p><p class="pin-sources">'+sourceLinks(s)+'</p></div></details>';
  }
  function artwork(s,km,selectedId,showShore,paired=false){
    const tile=layers.approaches[s.id],scale=400/(km*1000);
    const places=Places.local(s,scale,selectedId);
    const groups={paved:[],unpaved:[],unknown:[],track:[],shore:[]},labels=[],occupied=[];
    const line=pts=>'M'+pts.map(p=>p.join(',')).join('L');
    const entry=layers.shorePair?.[s.id];
    const shore=entry?.pin[0]===s.lat&&entry?.pin[1]===s.lon?entry:null;
    const lines=shore?[...tile.lines,...shore.lines.map(pts=>['comparison','',pts])]:tile.lines;
    groups.comparison=[];
    // Pick an interior label anchor even when a long segment crosses the entire view.
    const candidates=[];
    const priority={paved:0,unpaved:1,unknown:2};
    for(const [kind,name,pts] of lines){
      const path=line(pts);
      let shown=false;
      for(let i=1;i<pts.length;i++){
        const [x,y]=pts[i-1].map(n=>n*scale),[u,v]=pts[i].map(n=>n*scale);
        if(Math.min(x,u)>200||Math.max(x,u)<-200||Math.min(y,v)>136||Math.max(y,v)<-136)continue;
        const dx=u-x,dy=v-y;
        let lo=0,hi=1;
        for(const [p,d,r] of [[x,dx,200],[y,dy,136]]){
          if(d===0)continue;
          const a=(-r-p)/d,b=(r-p)/d;
          lo=Math.max(lo,Math.min(a,b));hi=Math.min(hi,Math.max(a,b));
        }
        if(lo>=hi)continue;
        shown=true;
        if(!name||name.length>34)break;
        const t=(hi+lo)/2;
        candidates.push([priority[kind],name,x+t*dx,y+t*dy,(hi-lo)*Math.hypot(dx,dy)]);
      }
      if(shown)groups[kind].push(path);
    }
    const count=groups.paved.length+groups.unknown.length+groups.unpaved.length+groups.track.length;
    const both=groups.comparison.length&&groups.shore.length;
    const mismatch=shore&&shore.globalLand!==shore.localLand;
    const caution=shore&&(mismatch||!shore.localLand);
    const caption=mismatch?'Shorelines disagree at this pin':caution?'Both maps put the pin in water':'Compare shorelines';
    const info=shore?'<details class="shore-check"'+((showShore??caution)?' open':'')+'>'+
      '<summary>'+caption+'</summary><div><span>OpenStreetMap</span><span>Upwind (GSHHG)</span></div>'+
      (mismatch?(shore.localLand?'OpenStreetMap shows land here. Upwind shows water. ':
        'OpenStreetMap shows water here. Upwind shows land. '):'')+
      (shore.near?'The pin is within 50 m of the local shoreline. ':'')+
      (both?'Verify the parking spot before driving.':km===1?'Try 4 km to see more of the coast.':'One or both shorelines lie outside this view.')+
      '<small>GSHHG 2.3.7 · Wessel and Smith · LGPL v3</small></details>':'';
    const used=new Set();
    for(const [,name,x,y] of candidates.sort((a,b)=>a[0]-b[0]||b[4]-a[4])){
      if(used.has(name)||used.size>=(km===1?4:5))continue;
      const half=name.length*3.55+6;
      const cy=y+(y>0?-10:10);
      if(Math.abs(x)+half>194||Math.abs(y)>111||Math.abs(x)<half+18&&Math.abs(y)<34||
         places.boxes.some(([a,b,w,h])=>Math.abs(a-x)<half+w+3&&Math.abs(b-cy)<h+9)||
         occupied.some(([a,b,w])=>Math.abs(a-x)<w+half+9&&Math.abs(b-y)<26))continue;
      occupied.push([x,y,half]);used.add(name);
      labels.push('<text x="'+x+'" y="'+(cy+4)+'">'+esc(name)+'</text>');
    }
    const stroke=(kind,color,width,extra='')=>groups[kind].length?
      '<path d="'+groups[kind].join('')+'" stroke="'+color+'" stroke-width="'+width/scale+'" '+extra+'/>':'';
    const track=groups.track.length>0,area=s.precision==='area';
    const name=area?'Area pin':'Site pin';
    const map='<svg class="pin-view" viewBox="-200 -136 400 272" role="img" aria-label="'+
      esc(name+' for '+s.name+' · '+km+' km across · north up')+'">'+
      (tile.water.length?'<path transform="scale('+scale+')" fill-rule="evenodd" fill="#cce6e6" d="'+tile.water.map(p=>line(p)+'Z').join('')+'"/>':'')+
      places.shapes+'<g transform="scale('+scale+')" pointer-events="none" fill="none" stroke-linecap="round" stroke-linejoin="round">'+
      stroke('shore','#669e9c',1.4)+stroke('unknown','#fffdf6',4)+stroke('unknown','#939893',1.45)+
      stroke('track','#805c49',1.7,'stroke-dasharray="'+1/scale+' '+4/scale+'"')+
      stroke('unpaved','#fffdf6',4)+stroke('unpaved','#995827',2.1,'stroke-dasharray="'+7/scale+' '+4/scale+'"')+
      stroke('paved','#fffdf6',5)+stroke('paved','#bc632a',2.7)+
      stroke('comparison','#7a398e',2.2,'class="second-shore" stroke-dasharray="'+6/scale+' '+4/scale+'"')+'</g>'+
      '<g pointer-events="none" font-size="12" font-weight="600" text-anchor="middle" fill="#534932" stroke="#fffaf0" stroke-width="3" stroke-linejoin="round" paint-order="stroke">'+labels.join('')+'</g>'+
      places.pins+
      (area?'<circle r="11" fill="none" stroke="#fffdf7" stroke-width="5"/>'+
        '<circle r="11" fill="none" stroke="#07594f" stroke-width="3" stroke-dasharray="8.5 3"/>'+
        '<circle r="2" fill="#07594f" stroke="#fffdf7"/>':
        '<path d="M0 0Q-11 -10 -11 -17A11 11 0 1 1 11 -17Q11 -10 0 0" fill="#07594f" stroke="#fffdf7" stroke-width="2"/>'+
        '<circle cy="-17" r="4" fill="#fffdf7"/>')+
      '<g fill="#174842" font-size="13" font-weight="650" text-anchor="middle">'+
      '<path d="M177 -129l-7 17 7-3 7 3z"/><text x="177" y="-98">N</text>'+
      '<rect x="-193" y="102" width="116" height="28" rx="4" fill="#fffef8" fill-opacity=".92"/>'+
      '<path d="M-185 119v5h100v-5M-135 119v5" fill="none" stroke="#174842" stroke-width="2"/>'+
      '<text x="-135" y="116">'+(km===1?'250 m':'1 km')+'</text></g></svg>';
    const near=coverage(tile.lines);
    const note=near==='road'?'':near==='track'?'Only tracks shown':'No roads or tracks shown';
    return (paired?'':'<div class="pin-caption"><b>'+esc(s.name)+'</b> · '+name+'</div>')+info+'<div class="place-frame">'+map+
      '<div class="place-tip" hidden></div><div class="place-info" hidden role="region" aria-label="Local map details"></div></div>'+
      (note?'<div class="pin-gap">'+note+' within 250 m of this pin.</div>':'')+
      '<div class="pin-key">'+(count?
        ((groups.paved.length?'<span>Paved</span>':'')+
         (groups.unpaved.length?'<span class="unpaved">Unpaved</span>':'')+
         (groups.unknown.length?'<span class="surface-missing">Surface unknown</span>':'')+
         (track?'<span class="map-track">Track</span>':'')):
         (km===1?'No road lines here. Try 4 km.':'No road lines shown in this area.'))+'</div>'+
      '<small>'+(area?'Approximate location. ':'')+'Check the vehicle entrance and overnight access. '+
      '<br>'+link('https://www.openstreetmap.org/copyright','© OpenStreetMap contributors')+' · <time>'+esc(layers.roads.dates[s.state])+'</time></small>';
  }
  function view(camp,origin){
    if(!usable(camp)||origin&&!usable(origin))return '';
    const current=find(camp.id);
    const toggle=(key,val,text,on)=>'<button type="button" data-'+key+'="'+esc(val)+'" aria-pressed="'+on+'">'+text+'</button>';
    const content='<div class="pin-map" data-place="'+esc(camp.id)+'" data-width="4">'+
      '<div class="pin-controls">'+(origin?'<div role="group" aria-label="Inspect both ends">'+
      toggle('place',origin.id,'Start',false)+toggle('place',camp.id,'Destination',true)+'</div>':'<strong>Local roads</strong>')+
      '<div role="group" aria-label="Map width">'+toggle('width',1,'1 km',false)+toggle('width',4,'4 km',true)+'</div></div>'+
      '<div class="place-options">'+Places.options()+'</div>'+
      (origin?'<div class="pin-notes" aria-live="polite">'+access(current,'Destination')+'</div>':'')+
      '<div class="pin-art" aria-live="polite">'+artwork(current,4,undefined,undefined,!!origin)+'</div></div>';
    return origin?'<details class="map-check"><summary>Local roads<span> at both camps</span></summary>'+content+'</details>':content;
  }
  function redraw(root,selectedId,newPlace=false){
    const art=root.querySelector('.pin-art');
    const expanded=newPlace?undefined:art.querySelector('.shore-check')?.open;
    const s=find(root.dataset.place),notes=root.querySelector('.pin-notes');
    if(notes&&newPlace){
      const open=notes.querySelector('details').open;
      const start=root.querySelector('.pin-controls button[data-place]').dataset.place;
      notes.innerHTML=access(s,start===s.id?'Start':'Destination');
      notes.querySelector('details').open=open;
    }
    art.innerHTML=artwork(s,Number(root.dataset.width),selectedId,expanded,!!notes);
  }
  if(typeof document!=='undefined')document.addEventListener('click',event=>{
    const btn=event.target.closest('.pin-controls button');
    if(!btn)return;
    const root=btn.closest('.pin-map');
    const key=btn.dataset.place?'place':'width';
    const newPlace=key==='place'&&root.dataset.place!==btn.dataset.place;
    root.dataset[key]=btn.dataset[key];
    for(const sibling of btn.parentNode.children)sibling.setAttribute('aria-pressed',String(sibling===btn));
    redraw(root,undefined,newPlace);
  });
  return {view,coverage,redraw,usable,sourceLinks};
})();
if(typeof module!=='undefined'&&module.exports)module.exports=LocalMap;
