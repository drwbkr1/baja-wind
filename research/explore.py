"""Build an offline view for the owner. The HTML embeds readings, so keep it private."""
import csv
import json
from pathlib import Path
import sys

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Baja wind | Station explorer</title>
<style>
*{box-sizing:border-box}body{background:#f2f3ec;color:#173945;margin:0;font:16px/1.5 system-ui}
main{margin:3% auto;padding:0 4%;max-width:1160px}
h1{margin:8px 0 0;font:normal clamp(30px,5vw,54px) Georgia}p{margin:8px 0 20px}
small, label{font-weight:650;color:#246960;letter-spacing:.05em}
section{background:#fffefa;border:1px solid #d9dfda;padding:3%;border-radius:14px;margin-bottom:20px}
nav,header{display:flex;gap:16px;flex-wrap:wrap;align-items:center}
select{display:block;font:inherit;letter-spacing:0;color:#173945;padding:8px;border-radius:6px;border:1px solid #a8baba;margin:5px 0;background:white}
header{justify-content:space-between;margin-bottom:12px}strong{font-size:22px}svg{display:block;min-width:690px;width:100%}
div{overflow:auto}table{white-space:nowrap;border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:right;padding:6px 10px;border-bottom:1px solid #e1e7e4;font-variant-numeric:tabular-nums}
td:first-child,th:first-child{text-align:left}th{background:#e9efeb}
</style>
<main><small>BAJA WIND &nbsp; / &nbsp; FIELD RESEARCH &nbsp; / &nbsp; 01</small>
<h1>How did the forecast hold up?</h1>
<p>Eight archived weeks · October–November 2026 · Daytime station readings</p>
<section><nav><label>Station<select id="site"></select></label><label>Forecast initialized at 00 UTC<select id="run"></select></label></nav>
<p id="note"></p>
<header><span><b style="color:#175582">━ IFS forecast</b> &nbsp; <b style="color:#b34a25">● Station</b> &nbsp; mph</span><strong id="result"></strong></header>
<div><svg viewBox="0 0 994 266" id="plot" role="img" aria-label="Forecast and reported wind by daytime hour for each of seven days"></svg></div>
<p>Each panel shows 16–23 UTC. Gaps indicate missing comparisons. The blue line joins consecutive matched hours only.</p></section>
<section><header><strong>Forecast features and observations</strong><small>Speed in mph · Direction from north in degrees</small></header>
<div><table><thead><tr><th>Valid UTC</th><th>Lead (h)</th><th>Forecast</th><th>Station</th><th>From (°)</th><th>East</th><th>North</th><th>Gust</th><th>Observed from (°)</th><th>Reported gust</th></tr></thead><tbody id="rows"></tbody></table></div></section>
<p>ECMWF IFS via <a href="https://open-meteo.com/en/docs/single-runs-api">Open-Meteo</a> · <a href="https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php">SMN SIVEA</a>. Gust periods may differ. Unverified station exposure. Private pilot data.</p></main>
<script>
const data=DATA_HERE, byId=k=>document.getElementById(k), site=byId('site'), run=byId('run');
for(const k of new Set(data.map(r=>r.station))) site.add(new Option(k.replaceAll('_',' '),k));
for(const t of new Set(data.map(r=>r.init_utc))) run.add(new Option(t.slice(0,10),t));
function refresh(){
 const a=data.filter(r=>r.station===site.value && r.init_utc===run.value);
 byId('note').textContent=a.length?(a[0].core==='True'?'Main sample':'Diagnostic only')+' · Grid point '+a[0].cell_lat+', '+a[0].cell_lon+' · '+a.length+' of 56 matched hours':'No matched hours in this week.';
 byId('result').textContent=a.length?'Mean absolute error '+(a.reduce((s,r)=>s+Math.abs(r.forecast_mph-r.observed_mph),0)/a.length).toFixed(1)+' mph':'';
 const max=Math.ceil(Math.max(10,...a.flatMap(r=>[+r.forecast_mph,+r.observed_mph]))/10)*10;
 const x=r=>48+Math.floor(r.lead_hours/24)*135+(r.lead_hours%24-16)*16,y=v=>222-192*v/max;
 let g='<g font-family="system-ui" font-size="14" fill="#526665">';
 for(let i=0;i<=max;i+=5)g+='<text x="7" y="'+(y(i)+5)+'">'+i+'</text><path stroke="#dce4df" d="M36 '+y(i)+' H980"/>';
 for(let d=0;d<7;d++)g+='<text text-anchor="middle" x="'+(104+d*135)+'" y="248">Day '+(d+1)+'</text>';
 a.forEach((r,i)=>{const p=a[i-1];if(p&&+r.lead_hours===1+(+p.lead_hours))g+='<path stroke="#175582" stroke-width="2.5" d="M'+x(p)+' '+y(p.forecast_mph)+' L'+x(r)+' '+y(r.forecast_mph)+'"/>';
 for(const [k,c] of [['forecast_mph','#175582'],['observed_mph','#b34a25']])g+='<circle r="3.5" fill="'+c+'" cx="'+x(r)+'" cy="'+y(r[k])+'"><title>'+r.valid_utc+' '+k+' '+(+r[k]).toFixed(1)+'</title></circle>'});
 byId('plot').innerHTML=g+'</g>';
 byId('rows').innerHTML=a.map(r=>'<tr><td>'+r.valid_utc.slice(0,16)+'</td><td>'+r.lead_hours+'</td>'+['forecast_mph','observed_mph','from_deg','eastward_mph','northward_mph','gust_mph','observed_from_deg','reported_gust_mph'].map(k=>'<td>'+(r[k]===''?'—':(+r[k]).toFixed(1))+'</td>').join('')+'</tr>').join('');
}
site.onchange=run.onchange=refresh;refresh();
</script></html>"""

if __name__ == "__main__":
    folder = Path(sys.argv[1])
    with (folder / "matched.csv").open() as f:
        rows = list(csv.DictReader(f))
    (folder / "explore.html").write_text(PAGE.replace("DATA_HERE", json.dumps(rows)), encoding="utf-8")
