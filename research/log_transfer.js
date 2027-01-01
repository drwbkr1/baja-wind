// Synthetic backup round trips with one historical pair of wind modules at a time.
'use strict';
const assert=require('node:assert/strict');
const {resolve}=require('node:path');
const Log=require('./wind_log.js');
const legacy=require(resolve(process.argv[2],'wind_log.js'));
const hour=3600000,day=Date.UTC(2026,10,1);
const iso=t=>new Date(day+t*hour).toISOString();
const pack=rows=>JSON.stringify({version:1,rows},null,2);

function issue(site,init,receipt){
  const seq=n=>Array(216).fill(n);
  return {init:iso(init),fetched:iso(receipt),hours:216,data:{[site.id]:{
    lat:25,lon:-111,speed:seq(init?21:14),gust:seq(31),direction:seq(10)}}};
}
function make(){
  const rows=[];
  for(const state of ['BC','BCS'])for(const pin of legacy.spotId?[false,true]:[false]){
    const name='Example “wind”',camp={state,precision:pin?'pin':'site',name,id:'example-'+state.toLowerCase()};
    const tag=pin?'spot-'+(state==='BC'?'a':'b').repeat(64):undefined;
    for(const h of [8,9,17,18,19,20,21])for(const minute of [30,47]){
      const now=day+h*hour+minute*60000;
      const earlier=issue(camp,0,7);
      const active=h<17?earlier:h===17?null:h===18?{...earlier,failed:true}:
        h===21?{...earlier,conflict:true}:issue(camp,12,h+0.25);
      const second=minute===47;
      const meter=second?{version:1,observed:iso(h+0.75),seconds:600,speed:3,unit:'m/s',
        heightM:2,instrument:'Example A',peak:4,fromDeg:5}:undefined;
      const id=(rows.length+1).toString(16).padStart(32,'0');
      const row=legacy.capture(id,camp,second?'tolerable':'comfortable','sheltered',now,
        {wind:6,gust:14,daytime:80},active,h===19?earlier:null,tag,meter,second?'planned':undefined,
        second?'open':undefined);
      assert(legacy.valid(row));
      rows.push(row);
    }
  }
  return rows;
}
function storeWith(rows){
  const map=new Map(rows.map(r=>[Log.prefix+r.id,JSON.stringify(r)]));
  return {get length(){return map.size},key:i=>[...map.keys()][i],
    getItem:k=>map.get(k)??null,setItem:(k,v)=>{assert(!map.has(k));map.set(k,v)}};
}
const source=make(),overlap=source.filter((_,i)=>i%2);
const loaded=source.filter((_,i)=>i%4===0);
const docs=[pack(source),pack(overlap)];
const result={source,copies:[]};
for(const files of [docs,[...docs].reverse()]){
  const store=storeWith(loaded),book=Log.book(()=>store);
  const backups=Log.parseBackups(files);
  const p=book.preview(backups);
  assert.equal(p.total,source.length+overlap.length);
  assert.deepEqual(p.counts,{saved:loaded.length,missing:source.length-loaded.length,pending:0,conflict:0});
  assert.deepEqual(book.restore(p),{added:p.counts.missing,state:'done'});
  assert.equal(book.restore(book.preview(backups)).added,0);
  const rows=Log.book(()=>store).read().rows;
  const sorted=rows.sort((a,b)=>a.id.localeCompare(b.id));
  assert.deepEqual(sorted,source);
  result.copies.push(sorted);
}
const disk=storeWith(loaded);
const local=Log.book(()=>disk);
const a=source[0],b=source[1],bad=x=>({...x,feel:'too_windy'});
const blocked=Log.parseBackups([pack([bad(a),b]),pack([bad(b)])]);
assert.equal(local.preview(blocked).counts.conflict,2);
assert.equal(local.restore(local.preview(blocked)).added,0);
assert.equal(disk.getItem(Log.prefix+a.id),JSON.stringify(a));
assert.equal(disk.getItem(Log.prefix+b.id),null);
process.stdout.write(JSON.stringify(result));
