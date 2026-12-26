const el=id=>document.getElementById(id), paths={
 play:'M6 4l13 8-13 8z',pause:'M8 5v14M16 5v14',Laptop:'M4 17V5h16v12M2 19h20',Desktop:'M3 4h18v13H3zM12 17v4M8 21h8',
 check:'M21 12a9 9 0 1 1-5-8M8 11l4 4L22 4',alert:'M12 3L2 21h20zM12 9v5M12 17v1',docs:'M5 3h14v18H5zM9 8h6M9 12h6M9 16h4',download:'M12 3v12M7 10l5 5 5-5M3 15v6h18v-6'
};
const icon=k=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[k]}"/></svg>`;
const names=['Fleet overview','Devices','Business impact','Inspections'],elTime=i=>String(8+Math.floor(i/4)).padStart(2,'0')+':'+String(i%4*15).padStart(2,'0');
let page=0,pick=0,t=32,timer=null,query='',filter='All',tickets=[],cost=[4,75,60,65];
const fmt=x=>x.toLocaleString('en-GB',{style:'currency',currency:'GBP',maximumFractionDigits:2}),frame=i=>fleet[i].frames[t],category=i=>frame(i)[4],alerts=()=>fleet.map((_,i)=>i).filter(i=>category(i)!=='Normal');
const issue=i=>({Memory:'Sustained memory pressure',Storage:'Low disk space',CPU:'Sustained CPU load',Unusual:'Unusual resource pattern',Normal:'No active flag'})[category(i)];
const unit=i=>category(i)==='Storage'?frame(i)[2]+'% free':category(i)==='Memory'?frame(i)[1]+'% RAM':category(i)==='CPU'?frame(i)[0]+'% CPU':frame(i)[3].toFixed(3);
const advice=i=>({Memory:'Review memory-intensive workloads and available RAM before considering an upgrade.',CPU:'Compare scheduled tasks with the load pattern and check for heavy workloads.',Storage:'Check the system drive and agree a safe cleanup plan with the device owner.',Unusual:'Compare recent activity with the normal workload before taking action.',Normal:'Continue routine monitoring.'})[category(i)];
function why(i){
 let [cpu,ram,free,s]=frame(i);
 return ({Memory:'Memory reached '+ram+'% after three consecutive readings at or above 90%.',CPU:'CPU reached '+cpu+'% after three consecutive readings at or above 90%.',Storage:'Only '+free+'% free space remains on the system drive, below the 10% review threshold.',Unusual:'Three consecutive anomaly scores crossed this device’s baseline threshold.',Normal:'No persistent anomaly or resource rule has triggered.'})[category(i)]
}
function show(content){el('body').innerHTML=content;el('modal').showModal()}
function about(){stop();render();show(`<h2>How the demo works</h2><p>24 simulated Windows devices report every 15 minutes. No company data is collected. The eight-hour replay uses precomputed scores from a real Isolation Forest fitted separately for each device on 1,344 synthetic samples over 14 days.</p><p>The three inputs are CPU usage, memory usage and system drive free space. Each model uses 100 trees with a 2% contamination setting. A higher score means a more unusual pattern. It is not a probability of failure.</p><p>Review starts when space falls below 10%, CPU or RAM reaches 90% for three samples, or three consecutive model scores exceed the device threshold. The resource rules take display priority. These illustrative rules need validation against real IT incidents.</p><p>Drafts live in this tab until refresh. Downloads are local. No repairs or tickets are issued.</p>`)}
function stop(){clearInterval(timer);timer=null}
function go(n){stop();page=n;render();window.scrollTo(0,0)}
function inspect(i){pick=i;go(0)}
function replay(){stop();pick=0;t=24;page=0;play()}
function play(){if(timer){stop();render();return}if(t===32)t=24;timer=setInterval(()=>{t++;if(t>=32)stop();render()},1500);render()}
function seek(n){stop();t=+n;render()}
function tile(name,val,hint,ic){return `<div class=tile><div class=row><strong>${name}</strong><i>${icon(ic)}</i></div><b>${val}</b><small>${hint}</small></div>`}
function headline(h,sub,actions=''){return `<div class=row><div><h1>${h}</h1><div class=muted>${sub}</div></div><div class=tools>${actions}</div></div>`}
function render(){
 el('nav').innerHTML=names.map((name,i)=>`<button class="${i===page?'active':''}" onclick="go(${i})">${name}${i===3&&tickets.length?' ('+tickets.length+')':''}</button>`).join('');
 el('screen').innerHTML=[overview,devices,impact,orders][page]();
 if(page===1){el('search').value=query;el('filter').value=filter;table()}
 if(page===2)calculate();
}
function overview(){
 const list=alerts(),dev=fleet[pick],r=frame(pick);
 return headline('Fleet overview','Windows endpoints &nbsp; / &nbsp; Demo day, '+elTime(t)+' UTC',`<button onclick="about()">How it works</button><button class=primary onclick="replay()">${icon('play')} Replay incident</button>`)+
 `<div class=tiles>${tile('Total devices',24,'16 laptops · 8 desktops','Desktop')}${tile('Within policy',24-list.length,'No active review flags','check')}${tile('Needs review',list.length,'At '+elTime(t)+' UTC','alert')}${tile('Inspection drafts',tickets.length,'Awaiting human review','docs')}</div>
 <div class=split><article><div class=row><div><h2>${dev.id} · Resource usage</h2><small>${dev.team} &nbsp; / &nbsp; Windows ${dev.kind.toLowerCase()}</small></div><span class="pill ${r[4]==='Normal'?'good':''}">${issue(pick)}</span></div>
 <div class=legend><strong><span class=dot style="background:#4262dd"></span>Memory ${r[1]}%</strong><strong><span class=dot style="background:#009c90"></span>CPU ${r[0]}%</strong><span>Disk free ${r[2]}%</span></div>
 ${chart(dev)}<div class=timeline><button onclick="play()">${icon(timer?'pause':'play')}${timer?'Pause':t===32?'Replay':'Play'}</button><input aria-label="Time of day" type=range min=0 max=32 value="${t}" onchange="seek(this.value)"><b>${elTime(t)}</b></div>
 <div class=callout><b>${r[3]>dev.cut?'Above baseline':'Within baseline'} · Score ${r[3].toFixed(3)} / threshold ${dev.cut.toFixed(3)}</b><br>${why(pick)}</div>
 <div class="row actions"><button class=link onclick="detail()">View diagnostic evidence</button>${r[4]==='Normal'?'':`<button class=primary onclick="draft()">${icon('docs')}${tickets.some(o=>o.device===dev.id)?'View draft':'Draft inspection'}</button>`}</div></article>
 <article><div class=row><h2>Review queue</h2><span class=pill>${list.length} flagged</span></div><small>Select a device to inspect its history.</small>
 <div class=queue>${list.map(i=>`<button class="${pick===i?'current':''}" onclick="inspect(${i})"><span class=device>${icon(fleet[i].kind)}</span><span><strong>${fleet[i].id}</strong><small>${issue(i)}</small></span><b>${unit(i)}</b></button>`).join('')||'<div class=empty>No active flags at this time.</div>'}</div>
 <div class="row actions"><button class=link onclick="go(1)">View all devices</button><button onclick="go(2)">Estimate impact</button></div></article></div>`
}
function chart(d){
 const X=j=>40+19*j,Y=v=>202-v*1.86;
 let svg='<defs>'+['#4262dd','#009c90'].map((c,i)=>`<linearGradient id="g${i}" x2="0" y2="1"><stop stop-color="${c}" stop-opacity=".18"/><stop offset="1" stop-color="${c}" stop-opacity=".01"/></linearGradient>`).join('')+'</defs>';
 for(let n of [0,25,50,75,100])svg+=`<path d="M40 ${Y(n)}H648" stroke="#e1e8f0"/><text x="34" y="${Y(n)+4}" text-anchor="end">${n}%</text>`;
 for(let j=0;j<=32;j+=4)svg+=`<text x="${X(j)}" y="223" text-anchor="middle">${elTime(j)}</text>`;
 svg+=`<path d="M40 ${Y(90)}H648" stroke="#d99547" stroke-dasharray="5 5"/>`;
 for(let k of [1,0]){
 const c=k?'#4262dd':'#009c90',p=d.frames.slice(0,t+1).map((f,j)=>X(j)+','+Y(f[k])).join(' ');
 svg+=`<polygon fill="url(#g${k})" points="40,202 ${p} ${X(t)},202"/><polyline fill="none" points="${p}" stroke="${c}" stroke-width="2.8" stroke-linejoin="round"/><circle cx="${X(t)}" cy="${Y(d.frames[t][k])}" r="5" stroke="white" stroke-width="2" fill="${c}"/>`
 }
 return `<div class=chart><svg viewBox="0 0 677 232" fill="#566b83" font-size="12" role=img aria-label="CPU and memory usage by time, dashed line at 90 percent" onpointermove="hover(event)" onpointerleave="el('tip').hidden=true">${svg}</svg><div id=tip class=tip hidden></div></div>`
}
function hover(e){let rect=e.currentTarget.getBoundingClientRect(),j=Math.round(((e.clientX-rect.left)*677/rect.width-40)/19),tip=el('tip');tip.hidden=j<0||j>t;if(tip.hidden)return;let f=fleet[pick].frames[j];tip.style.left=Math.max(0,Math.min(rect.width-140,rect.width*j/32))+'px';tip.innerHTML=elTime(j)+'<br>Memory '+f[1]+'%<br>CPU '+f[0]+'%<br>Free '+f[2]+'%'}
function detail(){
 stop();render();let d=fleet[pick];show(`<h2>${d.id} · Evidence</h2><p>${why(pick)} ${advice(pick)}</p><p>Isolation Forest threshold ${d.cut.toFixed(3)}. Only the resource inputs and rule evidence are shown. The model cannot diagnose the cause.</p><div class=scroll><table><tr><th>UTC</th><th>CPU</th><th>RAM</th><th>Free</th><th>Score</th></tr>${d.frames.slice(0,t+1).map((r,i)=>`<tr><td>${elTime(i)}</td>${r.slice(0,3).map(v=>'<td>'+v+'%</td>').join('')}<td>${r[3].toFixed(3)}</td></tr>`).reverse().slice(0,6).join('')}</table></div>`)
}
function devices(){
 return headline('Devices','Fleet snapshot at '+elTime(t)+' UTC',`<button onclick="exportCSV()">${icon('download')} Export filtered CSV</button>`)+
 `<article style="margin-top:20px"><div class=row><div class=tools><input id=search type=search placeholder="Device ID or department" aria-label="Search devices" oninput="query=this.value;table()"><select id=filter aria-label="Device filter" onchange="filter=this.value;table()">${['All','Needs review','Within policy','Laptop','Desktop'].map(a=>'<option>'+a+'</option>').join('')}</select></div><small id=count></small></div><div class=scroll><table><thead><tr><th>Device</th><th>Department</th><th>Status</th><th>CPU</th><th>Memory</th><th>Disk free</th><th>Anomaly score</th><th>Threshold</th></tr></thead><tbody id=rows></tbody></table></div></article>`
}
function filtered(){return fleet.map((d,i)=>i).filter(i=>{
 const d=fleet[i],flag=category(i)!=='Normal';
 return (d.id+' '+d.team).toLowerCase().includes(query.trim().toLowerCase())&&(filter==='All'||filter===d.kind||(filter==='Needs review'&&flag)||(filter==='Within policy'&&!flag))
})}
function table(){
 const ids=filtered();el('count').textContent=ids.length+' of 24 devices';
 el('rows').innerHTML=ids.map(i=>`<tr><td><button onclick="inspect(${i})">${icon(fleet[i].kind)}${fleet[i].id}</button></td><td>${fleet[i].team}</td><td><span class="pill ${category(i)==='Normal'?'good':''}">${issue(i)}</span></td>${frame(i).slice(0,3).map(v=>'<td>'+v+'%</td>').join('')}<td>${frame(i)[3].toFixed(3)}</td><td>${fleet[i].cut.toFixed(3)}</td></tr>`).join('')||'<tr><td colspan=8>No matching devices</td></tr>'
}
function save(name,value,type){let link=document.createElement('a');link.href=URL.createObjectURL(new Blob([value],{type}));link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),2000)}
function exportCSV(){
 const data=filtered().map(i=>['synthetic',elTime(t),fleet[i].id,fleet[i].team,...frame(i),fleet[i].cut].join(','));
 save('synthetic-device-snapshot.csv',['source,time_utc,device,department,cpu_pct,memory_pct,system_free_pct,score,rule,threshold',...data].join('\r\n'),'text/csv')
}
function draft(){
 if(category(pick)==='Normal')return;
 const d=fleet[pick];if(!tickets.some(o=>o.device===d.id))tickets.unshift({reference:'DH-'+d.id,device:d.id,department:d.team,source:'Synthetic Windows demo',stage:'Draft only · Human approval required',utc:elTime(t),reason:why(pick),review:advice(pick),cpu_pct:frame(pick)[0],memory_pct:frame(pick)[1],disk_free_pct:frame(pick)[2],score:frame(pick)[3],threshold:d.cut});
 go(3)
}
function removeDraft(i){tickets.splice(i,1);render()}
function orders(){
 return headline('Inspections','Local drafts only · No tickets have been sent',`<button onclick="go(0)">Fleet overview</button>`)+
 (tickets.map((o,i)=>`<article class=details style="margin-top:18px"><div class=row><h2>${o.reference} · ${o.department}</h2><span class=pill>Human approval required</span></div><p>${o.source} · ${o.utc} UTC · Anomaly score ${o.score.toFixed(3)}</p><p>${o.reason} ${o.review}</p><div class=tools><button class=primary onclick="save('${o.reference}.json',JSON.stringify(tickets[${i}],null,2),'application/json')">${icon('download')} Download draft</button><button onclick="removeDraft(${i})">Discard draft</button></div></article>`).join('')||'<article style="margin-top:20px"><h2>No inspection drafts yet</h2><p class=empty>Choose a flagged device from the fleet overview and select Draft inspection.</p><button class=primary onclick="go(0)">Review devices</button></article>')
}
function impact(){
 return headline('Business impact','Illustrative scenario for '+fleet[pick].id+' · One potential disruption over 30 days',`<button onclick="cost=[4,75,60,65];render()">Reset assumptions</button>`)+
 `<div class=split style="grid-template-columns:repeat(auto-fit,minmax(min(100%,350px),1fr))"><article class=form><h2>Scenario assumptions</h2>${['Hours lost per incident','Downtime cost per hour (£)','Planned intervention (£)','Assumed incident probability (%)'].map((name,i)=>`<label>${name}<input type=number min=0 step=any max="${[720,100000,1000000,100][i]}" id="a${i}" value="${cost[i]}" oninput="calculate()"></label>`).join('')}<label>Relative risk reduction · <b id=effect></b><input type=range id=a4 min=0 max=100 value="${cost[4]??70}" oninput="calculate()"></label><button onclick="el('a4').value=20;calculate()">Test low effectiveness</button></article><article><h2>Expected cost per device</h2><div id=results></div><div class=callout>Incident probability and effectiveness are assumptions you control. The anomaly model estimates neither. A positive result does not authorise work.</div></article></div>`
}
function calculate(){
 let elements=Array.from({length:5},(_,i)=>el('a'+i));el('effect').textContent=elements[4].value+'%';
 if(elements.some(e=>!e.value||!e.validity.valid)){el('results').textContent='Check that each field contains a valid non-negative value within its range.';return}
 cost=elements.map(e=>Number(e.value));let [h,w,c,p,e]=cost,a=h*w*p/100,b=c+a*(1-e/100),s=a-b;
 el('results').innerHTML=`<div style="margin:26px 0"><small>${s>=0?'Potential savings':'Additional expected cost'}</small><h1 style="color:${s>=0?'#007e75':'#ae5000'}">${fmt(Math.abs(s))}</h1></div>`+
 [a,b].map((v,i)=>`<div class=row><strong>${i?'With intervention':'Without intervention'}</strong>${fmt(v)}</div><div class=bar><i style="width:${100*v/Math.max(a,b,1)}%;background:${i?'#008a80':'#4262dd'}"></i></div>`).join('')+`<p>Break-even effectiveness · ${a>0&&c<=a?(100*c/a).toFixed(1)+'%':a===0&&c===0?'No exposure or spend':'Unreachable'}</p><p class=muted style="margin-top:12px">Potential savings = expected downtime cost × relative risk reduction − planned spend.</p>`
}
render()
