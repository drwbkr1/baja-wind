// Regional choices are guide evidence. They never enter the wind score or the planner.
const FieldGuide=(()=>{
  const catalog=layers.outings,stars=catalog?.stars||[];
  const kinds={camp:'Camps',diving:'Dive areas',birding:'Birding'};
  const find=(kind,key)=>stars.find(e=>e.activity===kind&&e.key===key);
  const sources=e=>e.sources.map(s=>link(s.url,s.name)).join(' · ');
  const caption=e=>(e.tied?'Joint lead · ':'')+e.sources.length+' guides';
  function evidence(kind,key){
    const e=find(kind,key);
    return e?'<details class="guide-note"><summary>★ '+(kind==='diving'?'Dive area · ':kind==='birding'?'Birding · ':'')+
      esc(e.region)+' · '+caption(e)+'</summary><div>'+esc(e.name)+' · '+sources(e)+'</div></details>':'';
  }
  const badge=(x,y)=>'<g class="guide-star" transform="translate('+x+' '+y+')">'+
    '<path d="M0 -9 2.6 -3 9 -2 4.2 2.3 5.6 9 0 5.6 -5.6 9 -4.2 2.3 -9 -2 -2.6 -3Z" stroke="white" stroke-width="4" stroke-linejoin="round" fill="#ffc742"/>'+
    '<path d="M0 -9 2.6 -3 9 -2 4.2 2.3 5.6 9 0 5.6 -5.6 9 -4.2 2.3 -9 -2 -2.6 -3Z" stroke="#724000" stroke-width="1.5" stroke-linejoin="round" fill="#ffc742"/></g>';
  function photos(s){
    const v=layers.campViews?.[s.id];
    if(!v)return '';
    const {photo,satellite,gallery}=v;
    const figure=(type,src,description,caption)=>'<figure class="'+type+'"><div><img alt="'+esc(description)+
      '" src="data:image/jpeg;base64,'+src+'">'+(type==='satellite'?'<span>↑ N</span><b aria-hidden="true"></b><i>500 m</i>':'')+
      '</div><figcaption>'+caption+'</figcaption></figure>';
    let body='';
    if(photo){
      const [license,version]=photo.license.split('/');
      body+=figure('ground-photo',photo.jpeg,photo.title,'<b>'+esc(photo.subject)+' view · '+photo.year+'</b> '+esc(photo.note)+
        ' Confirm the parking spot separately.<br>'+link(photo.source,photo.credit+' · Commons')+' · '+
        link('https://creativecommons.org/licenses/'+photo.license+'/','CC '+license.toUpperCase()+' '+version));
    }
    if(satellite){
      const label=s.precision==='area'?'Area pin':'Site pin';
      const frame=figure('satellite',satellite.jpeg,'North-up satellite view centered on '+s.name,
        '<b>Satellite · 2021</b> '+label+' at center · 2.8 km across'+(satellite.gaps?' · Gray marks missing data':'')+
        '<details><summary>Imagery &amp; date</summary>Annual median, about 10 m per pixel. Roads and shorelines can change. '+
        link('https://registry.opendata.aws/esa-worldcover-vito-composites/','ESA WorldCover project 2021')+
        ' · Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. RGB crop with adjusted contrast · '+
        link('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0')+'</details>');
      body+=photo?'<details class="also-satellite"><summary>Satellite view of the pin · 2021</summary>'+frame+'</details>':frame;
    }
    if(gallery)body+='<div class="gallery-link">'+link(gallery.url,gallery.label+' ↗')+'</div>';
    return '<div class="camp-media">'+body+'</div>';
  }
  function setup(go){
    if(!stars.length)return;
    const dialog=$('guidePicks'),region=$('guideRegion'),list=$('guideList');
    const open=()=>{
      $('mapLayers').open=false;
      const near=center||selected||home;
      if(near)region.selectedIndex=catalog.bands.findIndex(lower=>near.lat>=lower);
      region.onchange();dialog.showModal();dialog.scrollTop=0;
    };
    $('showPicks').hidden=false;
    $('legend').insertAdjacentHTML('beforeend','<button class="guide-button">★ Regional guide picks</button>');
    $('showPicks').onclick=$('legend').querySelector('.guide-button').onclick=open;
    $('closeGuide').onclick=()=>dialog.close();
    $('guideDate').textContent=catalog.checked;
    $('guideCounts').textContent=catalog.counts.camp+' camping, '+catalog.counts.diving+' diving and '+
      catalog.counts.birding+' birding publishers';
    region.innerHTML=catalog.regions.map(r=>'<option>'+esc(r)+'</option>').join('');
    region.onchange=()=>{
      list.innerHTML=Object.entries(kinds).map(([kind,title])=>{
        const entries=stars.filter(e=>e.activity===kind&&e.region===region.value);
        return '<h3>'+title+'</h3>'+(entries.map(e=>{
          const camp=kind==='camp'?sites.find(s=>s.id===e.key):null;
          const note=camp?.review==='hold'?' · On hold':camp&&!visible.includes(camp)?' · Outside filters':'';
          return '<div class="guide-item"><button data-star="'+stars.indexOf(e)+'">★ '+esc(e.name)+'<small>'+
            caption(e)+note+'</small></button><div>'+sources(e)+'</div></div>';
        }).join('')||'<small>No qualifying recommendations yet.</small>');
      }).join('');
    };
    list.onclick=event=>{
      const button=event.target.closest('[data-star]');
      if(!button)return;
      const {activity,key}=stars[Number(button.dataset.star)];
      dialog.close();
      if(activity==='camp'){
        const camp=sites.find(s=>s.id===key);
        if(!camp)return;
        if(visible.includes(camp)){choose(camp,true);reveal(camp)}
        seeMore('about',day,camp);
      }else go(activity,key);
    };
  }
  return {find,evidence,photos,badge,setup};
})();

// Optional offline map overlays, independent of campsite selection, ranking and routing.
const Places=(()=>{
  const towns=layers.resupply?.items||[],dives=layers.diving?.items||[],birds=layers.outings?.birding||[];
  const leads=layers.leads||[];
  const kindOf=i=>centers[i].lead?(centers[i].kind==='camp_group'?'explore':'water'):(i<dives.length?'diving':'birding');
  const featured=i=>!centers[i].lead&&FieldGuide.find(kindOf(i),centers[i].area);
  const attributes={diving:'data-dives',birding:'data-birds',explore:'data-explore',water:'data-water',resupply:'data-town'};
  const idsOf=node=>(node.dataset.dives??node.dataset.birds??node.dataset.explore??node.dataset.water)?.split(',');
  const coordsOf=(item,layer)=>item.point.map(v=>v/layer.scale);
  const townPoints=towns.map(t=>coordsOf(t,layers.resupply));
  // Keep private references separate from the camp roster, guide evidence and weather requests.
  const refs=townPoints.map(([lon,lat],i)=>({lon,lat,name:towns[i].name}));
  function references(kind,label){
    return leads.filter(s=>s.kind===kind).map((s,i)=>{
      const [lon,lat]=s.point;
      let near,km=Infinity;
      for(const town of refs){
        const d=Planner.distance({lat,lon},town);
        if(d<km){km=d;near=town}
      }
      const area=near?near.name+' · '+(km<1?'<1':Math.round(km))+' km direct':lat+'°, '+lon+'°';
      const extra={};
      if(kind==='camp_group'){
        extra.shore=layers.leadShore?.[i];
        extra.report=layers.leadEvidence?.[i];
        // Check all pins, even if a fee filter or a hold hides one from the planner.
        extra.inside=sites.map(site=>({site,km:Planner.distance({lat,lon},site)}))
          .filter(p=>p.km<=s.radius_km).sort((a,b)=>a.km-b.km);
      }
      return {...s,...extra,lead:true,name:label+' '+String(i+1).padStart(2,'0'),area};
    });
  }
  const camps=references('camp_group','Camp lead'),water=references('water','Water point');
  const centers=[...dives,...birds,...camps,...water];
  const points=centers.map((c,i)=>i<dives.length?coordsOf(c,layers.diving):c.point);
  const outlines=towns.map(t=>{
    const bounds=[Infinity,Infinity,-Infinity,-Infinity];
    const rings=t.polygons.flat().map(ring=>ring.map(([a,b])=>{
      const x=a/layers.resupply.scale,y=b/layers.resupply.scale;
      bounds[0]=Math.min(bounds[0],x);bounds[1]=Math.min(bounds[1],y);
      bounds[2]=Math.max(bounds[2],x);bounds[3]=Math.max(bounds[3],y);
      return [x,y];
    }));
    return {bounds,rings};
  });
  const enabled={resupply:!!towns.length,diving:false,birding:false,explore:false,water:false};
  const anyPins=()=>enabled.diving||enabled.birding||enabled.explore||enabled.water;
  const bird='<path d="M-9 -5 Q-4 -5 0 0 Q5 -6 9 -5 Q4 -3 0 5 Q-2 0 -9 -5Z" stroke="white" stroke-linejoin="round" stroke-width="1.6" fill="white"/>';
  const birdSymbol='<span class="dive-key bird-key"><svg viewBox="-10 -9 20 18" aria-hidden="true">'+bird+'</svg></span>';
  const mask='<path d="M-8 -3Q-8 -5 -6 -5H6Q8 -5 8 -3L7 2Q6 5 3 4L1 2Q0 1 -1 2L-3 4Q-6 5 -7 2Z" stroke="white" stroke-width="1.8" fill="none" stroke-linejoin="round"/>';
  const symbol='<span class="dive-key"><svg viewBox="-10 -9 20 18" aria-hidden="true">'+mask+'</svg></span>';
  const tent='<path d="M-9 6 1 -7 M9 6 -1 -7 M-8 5 H8 M-3 5 0 0 3 5" stroke="white" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/>';
  const drop='<path d="M0 -8 C-2 -5 -6 0 -6 2 A6 6 0 0 0 6 2 C6 0 2 -5 0 -8Z" fill="white"/><path d="M-3 2 Q-3 5 0 5" fill="none" stroke="#006b88" stroke-linecap="round" stroke-width="1.5"/>';
  const icon=(cls,shape)=>'<span class="dive-key '+cls+'"><svg viewBox="-10 -9 20 18" aria-hidden="true">'+shape+'</svg></span>';
  const styles={
    diving:{shape:mask,color:'#134d90',plural:'dive centers'},
    birding:{shape:bird,color:'#2c6948',plural:'birding trips'},
    explore:{shape:tent,color:'#9e431e',plural:'camp leads'},
    water:{shape:drop,color:'#006b88',plural:'water points'}
  };
  let focus=null;
  const overview=()=>svg.closest('.place-frame');
  const target=e=>e.target.closest('[data-town],[data-dives],[data-birds],[data-explore],[data-water]');
  function options(main=false){
    const option=(id,label,icon,count)=>count?'<label><input type="checkbox" data-overlay="'+id+'" '+
      (enabled[id]?'checked':'')+'>'+icon+label+(main?'<small>'+count+'</small>':'')+'</label>':'';
    return option('resupply','Resupply towns','<span class="supply-key"></span>',towns.length)+
      option('diving','Dive centers',symbol,dives.length)+
      option('birding','Birding trips',birdSymbol,birds.length)+
      (leads.length?'<div class="lead-options"><span>Unverified</span>'+
        option('explore','Camp leads',icon('tent-key',tent),camps.length)+
        option('water','Water points',icon('water-key',drop),water.length)+'</div>':'');
  }
  function updateFinder(){
    const finder=$('placeFinder');
    for(const group of finder.querySelectorAll('[data-leads]'))group.remove();
    for(const [kind,title,items] of [['explore','Camp leads',camps],['water','Water points',water]]){
      if(!enabled[kind]||!items.length)continue;
      const group=document.createElement('optgroup');
      group.label=title+' · Unverified';
      group.dataset.leads=kind;
      for(const s of [...items].sort(byArea)){
        group.append(new Option(s.area+(s.report?' · Access note':'')+' · '+s.name,kind+'-'+centers.indexOf(s)));
      }
      finder.append(group);
    }
    finder.hidden=finder.options.length<=1;
  }
  const collator=new Intl.Collator('es',{numeric:true});
  const byArea=(a,b)=>collator.compare(a.area,b.area)||collator.compare(a.name,b.name);
  function sync(){
    updateFinder();
    document.querySelectorAll('[data-overlay]').forEach(input=>input.checked=enabled[input.dataset.overlay]);
    document.querySelectorAll('.pin-map').forEach(el=>LocalMap.redraw(el));
  }
  function reset(){
    enabled.resupply=!!towns.length;enabled.diving=enabled.birding=enabled.explore=enabled.water=false;
    sync();
  }
  function setup(){
    $('mapLayers').hidden=!layers.roads&&!towns.length&&!centers.length;
    document.addEventListener('click',e=>{
      if(!e.target.closest('#mapLayers'))$('mapLayers').open=false;
    });
    $('mapLayers').addEventListener('keydown',e=>{
      if(e.key==='Escape'){$('mapLayers').open=false;$('mapLayers').querySelector('summary').focus()}
    });
    FieldGuide.setup((kind,area)=>{
      const ids=centers.map((s,i)=>s.area===area&&kindOf(i)===kind?i:-1).filter(i=>i>=0);
      if(!ids.length)return;
      enabled[kind]=true;sync();
      if(kind==='birding')locate(kind,ids[0]);
      else{
        stationFocus=null;
        const projected=ids.map(i=>pt(points[i]));
        const mid=k=>(Math.min(...projected.map(p=>p[k]))+Math.max(...projected.map(p=>p[k])))/2;
        cx=mid(0);cy=mid(1);
        const extent=Math.max(...projected.map(([x,y])=>Math.max(Math.abs(x-cx),Math.abs(y-cy))));
        zoom=Math.min(60,190/Math.max(1,extent));
        show(overview(),kind,ids);draw();
      }
      $('map').scrollIntoView({block:'center'});
    });
    if(!towns.length&&!centers.length)return;
    $('closeLead').onclick=()=>$('leadCheck').close();
    const finder=$('placeFinder');
    $('placeOptions').innerHTML=options(true);
    const group=(title,kind,items)=>items.length?'<optgroup label="'+title+'">'+items
      .map((s,i)=>[i,s.area?s.area+' · '+s.name:s.name]).sort((a,b)=>a[1].localeCompare(b[1],'es'))
      .map(([i,name])=>'<option value="'+kind+'-'+i+'">'+esc(name)+'</option>').join('')+'</optgroup>':'';
    finder.innerHTML='<option value="">Find a place…</option>'+group('Resupply towns','resupply',towns)+
      group('Dive centers','diving',dives)+group('Birding trips','birding',birds);
    updateFinder();
    $('placeHint').hidden=$('placeSource').hidden=!(towns.length||dives.length||birds.length);
    $('placeHint').textContent=[towns.length?'Hover or tap a town for its name.':'',
      dives.length?'Blue masks show dive centers.':'',birds.length?'Green birds mark trip areas.':'',
      leads.length?'Camp leads mark areas. Water availability and quality are unknown.':'Stars highlight regional guide picks.'].filter(Boolean).join(' ');
    $('placeSource').innerHTML=(towns.length?'Selected resupply stops use simplified locality outlines. '+
      'Check supplies locally. Fuente: '+link('https://www.inegi.org.mx/servicios/descargas/Consulta_info_vectorial.pdf',layers.resupply.edition)+
      ' · Marco Geoestadístico. ':'')+
      (birds.length?'Birding uses town references. Confirm dates and meeting points with the linked provider. ':'')+
      (dives.length?'Dive centers and operators · '+esc(layers.diving.edition)+'. Coverage is partial. Verify the meeting point and opening hours. '+
      link('https://docs.overturemaps.org/attribution/','Overture Maps Foundation · Places')+' and operator websites. ':'')+
      'Fuente: '+link('https://www.inegi.org.mx/app/descarga/','INEGI, DENUE, November 2026')+'.';
    finder.onchange=()=>{
      if(!finder.value)return;
      const [kind,id]=finder.value.split('-');
      finder.value='';$('mapLayers').open=false;
      if(!enabled[kind]){enabled[kind]=true;sync()}
      locate(kind,Number(id)+(kind==='birding'?dives.length:0));
    };
    $('resupplyAreas').innerHTML=areas(pt);
    // Give very small towns a usable hover target at peninsula scale.
    Array.from($('resupplyAreas').children).forEach((g,i)=>{
      const [x,y]=pt(townPoints[i]);
      g.insertAdjacentHTML('beforeend','<circle cx="'+x+'" cy="'+y+'" fill="transparent"/>');
    });
    document.addEventListener('change',e=>{
      if(!e.target.matches('[data-overlay]'))return;
      enabled[e.target.dataset.overlay]=e.target.checked;
      clear();sync();draw();
    });
    document.addEventListener('pointermove',hover);
    document.addEventListener('pointerout',e=>{
      if(target(e))e.target.closest('.place-frame').querySelector('.place-tip').hidden=true;
    });
    document.addEventListener('click',e=>{
      const frame=e.target.closest('.place-frame');
      if(!frame)return;
      if(e.target.closest('[data-dismiss]')){clear(frame);return}
      const check=e.target.closest('button[data-check-lead]');
      if(check){inspectLead(centers[Number(check.dataset.checkLead)]);return}
      if(e.target.closest('[data-group]')&&frame===overview()&&focus){
        const pts=focus.ids.map(i=>pt(points[i]));
        const fitAxis=k=>{
          const lo=Math.min(...pts.map(p=>p[k])),hi=Math.max(...pts.map(p=>p[k]));
          return [(lo+hi)/2,hi-lo];
        };
        const [x,w]=fitAxis(0),[y,h]=fitAxis(1);
        stationFocus=null;cx=x;cy=y;
        zoom=Math.min(480,Math.max(zoom,Math.min(385/w,520/h)));
        clear(frame);draw();
        return;
      }
      const btn=e.target.closest('button[data-center]');
      if(btn){
        const i=Number(btn.dataset.center);
        if(frame===overview())locate(kindOf(i),i);
        else show(frame,kindOf(i),[i]);
      }else if(e.target.closest('.pin-view'))select(frame,target(e));
    });
    document.addEventListener('keydown',e=>{
      if(e.key==='Escape'&&!e.target.closest('dialog')&&!$('mapLayers').open)clear(overview());
    });
  }
  function areas(project,inView=()=>true){
    return outlines.map(({bounds,rings},i)=>{
      if(!inView(bounds))return '';
      const d=rings.map(ring=>'M'+ring.map(p=>project(p).map(n=>n.toFixed(4)).join(',')).join('L')+'Z').join('');
      return '<g data-town="'+i+'" aria-label="'+esc(towns[i].name)+'"><path class="supply-shape" d="'+d+'"/></g>';
    }).join('');
  }
  // Group in screen space. Keep the exact anchor and use a leader if a camp occupies it.
  function markers(points,boxes,halfW,halfH,unit,selectedId){
    if(!anyPins())return '';
    const groups=[],pins=[],lines=[];
    for(const [i,[x,y]] of points.entries()){
      if(!enabled[kindOf(i)]||Math.abs(x)>halfW||Math.abs(y)>halfH)continue;
      if(i===selectedId){groups.unshift({x,y,ids:[i]});continue}
      const limit=centers[i].lead?46:36;
      const group=groups.find(g=>kindOf(i)===kindOf(g.ids[0])&&g.ids[0]!==selectedId&&Math.hypot(x-g.x,y-g.y)<limit*unit);
      if(group)group.ids.push(i);
      else groups.push({x,y,ids:[i]});
    }
    for(const {x,y,ids} of groups){
      const kind=kindOf(ids[0]),{color,shape,plural}=styles[kind];
      const count=ids.length,w=count>9?24:count>1?21:13,h=12,starred=ids.some(featured),gap=starred?6:0;
      const fits=([a,b])=>Math.abs(a)+(w+gap)*unit<halfW&&Math.abs(b)+(h+gap)*unit<halfH&&
        boxes.every(([u,v,p,q])=>Math.abs(a-u)>p+(w+gap+3)*unit||Math.abs(b-v)>q+(h+gap+3)*unit);
      const offsets=[[x,y]];
      for(const r of [33,54,78,103,129])for(let j=0;j<8;j++){
        const angle=(j*3-1)*Math.PI/4;
        offsets.push([x+unit*r*Math.cos(angle),y+unit*r*Math.sin(angle)]);
      }
      const [a,b]=offsets.find(fits)||[x,y];
      boxes.push([a,b,(w+gap)*unit,(h+gap)*unit]);
      if(a!==x||b!==y)lines.push('<path d="M'+x+' '+y+'L'+a+' '+b+'" stroke="'+color+'" stroke-width="'+1.4*unit+
        '" pointer-events="none"/><circle cx="'+x+'" cy="'+y+'" r="'+2.6*unit+'" fill="'+color+'" pointer-events="none"/>');
      const title=(count===1?centers[ids[0]].name:count+' '+plural)+(centers[ids[0]].lead?' · Unverified':'');
      pins.push('<g '+attributes[kind]+'="'+ids.join(',')+'" aria-label="'+esc(title)+'" transform="translate('+a+' '+b+') scale('+unit+')">'+
        '<rect class="dive-pin" x="'+(-w)+'" y="-12" width="'+2*w+'" height="24" rx="8" stroke="#fffefa" stroke-width="1.8" fill="'+color+'"/>'+
        '<g pointer-events="none" transform="translate('+(count===1?0:-9)+' 0)">'+shape+'</g>'+
        (starred?FieldGuide.badge(w-1,-11):'')+
        (count===1?'':'<text x="9" y="4" text-anchor="middle" font-weight="700" font-size="12" fill="white" pointer-events="none">'+count+'</text>')+'</g>');
    }
    return lines.join('')+pins.join('');
  }
  // Show the reported radius only for the selected group. Its center is not a parking spot.
  function footprint(projected,id,perKm){
    const r=centers[id]?.radius_km;
    if(!r)return '';
    const [x,y]=projected[id],[sx,sy]=perKm;
    return '<g pointer-events="none" class="lead-area" transform="translate('+x+' '+y+')">'+
      '<ellipse rx="'+r*sx+'" ry="'+r*sy+'" fill="#de722e" fill-opacity=".14" stroke="#9e431e" stroke-width="2" '+
      'stroke-dasharray="5 4" vector-effect="non-scaling-stroke"/></g>';
  }
  function drawOverview(boxes,halfW,halfH,scale){
    $('resupplyAreas').style.display=enabled.resupply?'':'none';
    if(enabled.resupply&&scale>0){
      const radius=zoom<10?5/(scale*zoom):0;
      for(const hit of $('resupplyAreas').querySelectorAll('circle'))hit.setAttribute('r',radius);
    }
    if(!anyPins()||!(scale>0)){$('diveCenters').replaceChildren();return}
    const projected=points.map(p=>{const [a,b]=pt(p);return [(a-cx)*zoom,(b-cy)*zoom]});
    const unit=Math.min(2.15,1/scale);
    $('diveCenters').setAttribute('transform','translate('+cx+' '+cy+') scale('+1/zoom+')');
    const single=focus&&focus.kind!=='resupply'&&focus.ids.length===1?focus.ids[0]:undefined;
    const km=zoom/(6371*Math.PI/180);
    const outline=focus?.kind==='explore'&&single!==undefined?
      footprint(projected,single,[54*km/Math.cos(points[single][1]*Math.PI/180),61*km]):'';
    $('diveCenters').innerHTML=outline+markers(projected,boxes,halfW,halfH,unit,single);
    if(focus&&focus.kind!=='resupply')highlight(overview(),focus.kind,focus.ids);
  }
  function local(s,scale,selectedId){
    // Match the metre projection used for the local roads in approach.py.
    const vertical=6371000*Math.PI/180*scale,horizontal=vertical*Math.cos(s.lat*Math.PI/180);
    const project=([x,y])=>[(x-s.lon)*horizontal,(s.lat-y)*vertical];
    const inView=([w,b,e,t])=>w<=s.lon+200/horizontal&&e>=s.lon-200/horizontal&&
      b<=s.lat+136/vertical&&t>=s.lat-136/vertical;
    const shapes=enabled.resupply?areas(project,inView):'';
    const boxes=[[0,-10,13,22],[-135,116,59,15],[177,-112,13,20]];
    if(!anyPins())return {shapes,pins:'',boxes:[]};
    const projected=points.map(project);
    const pins=footprint(projected,selectedId,[1000*scale,1000*scale])+markers(projected,boxes,200,136,1.1,selectedId);
    return {shapes,pins,boxes:boxes.slice(3)};
  }
  function hover(e){
    const node=target(e);
    if(!node||e.buttons||e.pointerType==='touch')return;
    const frame=node.closest('.place-frame'),tip=frame.querySelector('.place-tip');
    const ids=idsOf(node);
    tip.textContent=node.getAttribute('aria-label')+(ids?.length>1?' · Select to view':'');
    tip.hidden=false;
    const rect=frame.getBoundingClientRect(),x=e.clientX-rect.left,y=e.clientY-rect.top;
    tip.style.left=Math.max(3,Math.min(x+10,rect.width-tip.offsetWidth-4))+'px';
    tip.style.top=(y>tip.offsetHeight+14?y-tip.offsetHeight-10:y+12)+'px';
  }
  function unmark(frame){
    frame.querySelectorAll('svg .highlight').forEach(el=>el.classList.remove('highlight'));
  }
  function highlight(frame,kind,ids){
    unmark(frame);
    const attr=attributes[kind];
    frame.querySelectorAll('['+attr+']').forEach(el=>{
      if(el.getAttribute(attr).split(',').some(id=>ids.includes(Number(id))))el.classList.add('highlight');
    });
  }
  function clear(frame){
    for(const el of frame?[frame]:document.querySelectorAll('.place-frame')){
      el.querySelector('.place-tip').hidden=true;
      const info=el.querySelector('.place-info');
      info.hidden=true;info.replaceChildren();
      unmark(el);
      el.querySelector('.lead-area')?.remove();
      if(el===overview())focus=null;
    }
  }
  function shoreWarning(shore){
    if(!shore||shore.localLand==null)return '';
    if(shore.globalLand!==shore.localLand)return 'Shorelines disagree at the center.';
    return shore.localLand?'':'Both maps put the center in water.';
  }
  const rangeText=km=>km<1?Math.round(km*1000)+' m':km.toFixed(1)+' km';
  function accessNote(r){
    if(!r)return '';
    const [status,point]={
      paid_park:['Paid camping reported','Park listing'],
      locality:['Overnight access unclear','Locality marker'],
      boundary:['Check the boundary','Mapped boundary point']
    }[r.kind];
    return '<section class="access-note"><strong>'+status+'</strong><b>'+esc(r.place)+'</b>'+
      '<small>'+point+' · '+rangeText(r.km)+' from center</small>'+
      '<p>'+esc(r.note)+'</p>'+
      '<details><summary>Sources · Checked '+esc(r.checked)+'</summary>'+
      r.sources.map(s=>link(s.url,s.title)).join('')+'</details></section>';
  }
  function listedPin({site,km}){
    const label=site.precision==='area'?'Area pin':'Site pin';
    const held=site.review==='hold'?' class="lead-hold"':'';
    return '<details class="listed-pin"><summary><b>'+esc(site.name)+'</b><small>'+
      label+' · '+rangeText(km)+' from center</small><small><strong'+held+'>'+esc(review[site.review])+
      '</strong> · '+esc(fees[site.fee_status][0])+'</small></summary>'+
      (site.access_alert?'<p class="lead-hold">'+esc(site.access_alert)+'</p>':'')+
      '<p>'+esc(site.access_notes)+'</p><p><b>Overnight</b> '+esc(site.overnight_evidence)+'</p>'+
      '<p><b>Fees</b> '+esc(site.fee_detail)+'</p><small>Listing checked '+esc(site.checked_on)+'</small></details>';
  }
  function compass(dirs,range){
    // The text lists the highlighted source bearings for screen readers.
    const label=i=>Wind.direction(i*22.5);
    const wedge=i=>'<path transform="rotate('+i*22.5+')" fill="'+(dirs.includes(i)?'#ae491d':'#dfe9e5')+
      '" d="M-5.8 -29 A30 30 0 0 1 5.8 -29 L10 -51 A52 52 0 0 0 -10 -51Z"/>';
    const tick=i=>{
      const theta=i*Math.PI/4;
      return '<text x="'+63*Math.sin(theta)+'" y="'+(4-63*Math.cos(theta))+'">'+label(2*i)+'</text>';
    };
    return '<svg aria-hidden="true" viewBox="-75 -75 150 150" text-anchor="middle">'+
      '<g stroke="#fffefa" stroke-width="1.6">'+Array.from({length:16},(_,i)=>wedge(i)).join('')+'</g>'+
      Array.from({length:8},(_,i)=>tick(i)).join('')+'<text y="4">'+range+' km</text></svg>'+
      (dirs.length?'<div><b>'+dirs.map(label).join(', ')+'</b>'+
        '<p>For winds from these directions, some sample spots have mostly water upwind and others have mostly land.</p></div>':
        '<div><b>No strong contrast at '+range+' km</b><p>Local shelter can still vary.</p></div>');
  }
  function inspectLead(s){
    const dialog=$('leadCheck'),body=$('leadBody'),shore=s.shore;
    $('leadHeading').textContent=s.name;
    const side=land=>land==null?'unknown':land?'land':'water';
    const warning=shoreWarning(shore);
    const pins=s.inside.length?'<h3>Listed inside the circle</h3><p>Fees and access apply only to the named listing.</p>'+
      s.inside.map(listedPin).join(''):'<p>No camps from the main list in this circle.</p>';
    const usable=shore?.landCount>=2;
    body.innerHTML='<div class="lead-intro">Unverified · ~'+s.radius_km+' km radius</div>'+
      '<p>'+esc(s.area)+' · Check where you can park overnight.</p>'+
      (warning?'<p class="lead-hold">'+warning+'</p>':'')+accessNote(s.report)+pins+
      (shore?'<section class="lead-exposure"><h3>What’s upwind?</h3>'+
        (usable?'<div role="group" aria-label="Distance upwind"><button data-range="1">First 1 km</button>'+
          '<button data-range="10">Full 10 km</button></div><div class="lead-compass" aria-live="polite"></div>':
          '<p>Too few sample spots on land in both maps to compare.</p>')+
        '<small>Shorelines only. Wind speed and gusts are unknown.</small></section>'+
        '<details class="guide-note"><summary>How the maps compare</summary>'+
        '<p>At the center · GSHHG shows '+side(shore.globalLand)+' · OpenStreetMap shows '+side(shore.localLand)+'.</p>'+
        (shore.localLand==null?'<p>The local shoreline could not be checked here.</p>':
          '<p>Of 33 test positions at the center, halfway out and along the edge, '+shore.landCount+
          ' fall on land in both maps. The positions are simulated. They do not identify campsites.</p>'+
          '<p>The compass highlights directions where both maps show at least 75% water upwind at one spot and at most 25% at another. We sample three lines every 250 m.</p>')+
        '<small>GSHHG 2.3.7 · Wessel &amp; Smith · LGPL v3 · '+
        link('https://www.openstreetmap.org/copyright','© OpenStreetMap contributors')+'</small></details>':'');
    if(usable){
      const controls=body.querySelectorAll('[data-range]');
      const choose=km=>{
        for(const b of controls)b.setAttribute('aria-pressed',Number(b.dataset.range)===km);
        body.querySelector('.lead-compass').innerHTML=compass(km===1?shore.near:shore.far,km);
      };
      for(const b of controls)b.onclick=()=>choose(Number(b.dataset.range));
      choose(1);
    }
    dialog.showModal();
    dialog.scrollTop=0;
  }
  function leadCard(id,main,close){
    const s=centers[id],camp=s.kind==='camp_group',[lon,lat]=s.point;
    const label=camp?'Area center':'Point';
    const details=camp?'<strong>Still needs exploring!</strong> Overnight access and fees unknown.':
      '<strong>Water stop?</strong> Access, availability and drinkability unknown.';
    const spread=camp?'<small>'+s.camp_positions+' reported positions · ~'+s.radius_km+' km radius</small>':'';
    const warning=shoreWarning(s.shore);
    const count=s.inside?.length;
    const check=camp&&(count||s.shore||s.report)?'<button type="button" data-check-lead="'+id+'">Area check'+
      (s.report?' · Access note':count?' · '+count+' listed pin'+(count===1?'':'s'):'')+' ›</button>':'';
    const zoomIn=main&&zoom<(camp?100:400)?'<button type="button" data-center="'+id+'">'+
      (check?'Zoom':camp?'Zoom to area':'Zoom to point')+'</button>':'';
    const actions=check?'<div class="lead-actions">'+check+zoomIn+'</div>':'';
    return '<div><span><b>'+esc(s.name)+'</b> <em>Unverified</em><small>'+esc(s.area)+'</small></span>'+close+'</div>'+
      '<section class="lead-note">'+details+(warning?'<small class="lead-hold">'+warning+'</small>':'')+
      actions+spread+'<small>'+label+' · '+lat+', '+lon+'</small></section>'+(check?'':zoomIn);
  }
  function show(frame,kind,ids){
    clear(frame);
    const main=frame===overview(),town=kind==='resupply',id=ids[0];
    if(main)focus={kind,ids};
    if(!town&&ids.length===1){
      if(main)draw();
      else{
        const root=frame.closest('.pin-map');
        LocalMap.redraw(root,id);
        frame=root.querySelector('.place-frame');
      }
    }
    highlight(frame,kind,ids);
    const info=frame.querySelector('.place-info');
    const close='<button type="button" data-dismiss aria-label="Close map details">×</button>';
    const avian=kind==='birding';
    const area=town?'':centers[id].area;
    let content='';
    if(!town&&centers[id].lead){
      content=ids.length===1?leadCard(id,main,close):
        '<div><b>'+ids.length+' '+styles[kind].plural+' <em>Unverified</em></b>'+close+'</div>'+
        (main&&zoom<480?'<button type="button" data-group>Zoom to group</button>':'')+
        [...ids].sort((a,b)=>byArea(centers[a],centers[b])).map(i=>'<button type="button" data-center="'+i+'">'+esc(centers[i].name)+
          '<small>'+esc(centers[i].area)+'</small></button>').join('');
    }else if(ids.length===1){
      const item=(town?towns:centers)[id];
      const [lon,lat]=(town?townPoints:points)[id];
      content='<div><span><b>'+esc(item.name)+'</b><small>'+(town?'Resupply town · INEGI outline':
        esc(item.area)+(avian?' · Town reference':' · Approximate location'))+'</small></span>'+close+'</div>'+
        (town?'':'<section class="outing">'+(avian?esc(item.notes)+'<br>'+link(item.url,item.provider+' · Trip details ↗'):
          link('https://www.google.com/maps/search/?api=1&query='+lat+','+lon,'View pin'))+
          FieldGuide.evidence(kind,area)+'</section>');
    }else{
      const singleArea=ids.every(i=>centers[i].area===area);
      content='<div><b>'+(singleArea?esc(area)+' · ':'')+ids.length+(avian?' birding trips':' dive centers')+'</b>'+close+'</div>'+
        (singleArea?FieldGuide.evidence(kind,area):'')+ids.slice().sort((a,b)=>
        centers[a].area.localeCompare(centers[b].area)||centers[a].name.localeCompare(centers[b].name))
        .map(i=>'<button type="button" data-center="'+i+'">'+esc(centers[i].name)+'<small>'+(!singleArea&&featured(i)?'★ ':'')+esc(centers[i].area)+'</small></button>').join('');
    }
    info.innerHTML=content;info.hidden=false;info.scrollTop=0;
  }
  function locate(kind,id){
    stationFocus=null;
    const town=kind==='resupply';
    [cx,cy]=pt((town?townPoints:points)[id]);
    if(town){
      const [w,b,e,t]=outlines[id].bounds;
      zoom=Math.min(420,335/((e-w)*54),420/((t-b)*61));
    }else if(kind==='explore')zoom=Math.min(320,210/centers[id].radius_km);
    else zoom=kind==='birding'?32:480;
    if(town)draw();
    show(overview(),kind,[id]);
  }
  function select(node,feature){
    const frame=node.closest('.place-frame');
    if(!feature){clear(frame);return}
    if(feature.dataset.town!==undefined)show(frame,'resupply',[Number(feature.dataset.town)]);
    else{
      const ids=idsOf(feature).map(Number);
      show(frame,kindOf(ids[0]),ids);
    }
  }
  return {setup,options,reset,draw:drawOverview,local,clear,target,select};
})();
