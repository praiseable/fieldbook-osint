"use strict";
const $=id=>document.getElementById(id);
const h=value=>String(value??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
const paths={
 pulse:"M2 12h5l3-9 4 18 3-9h5",folder:"M3 5h7l2 3h9v12H3z M3 10h18",
 layers:"M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",
 time:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 6v6l4 2",
 desk:"M16 10a6 6 0 1 1-12 0 6 6 0 1 1 12 0m-2 5 7 7",
 lock:"M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3",
 refresh:"M20 10a8 8 0 1 0-1 7M20 4v6h-6",plus:"M12 5v14M5 12h14",
 article:"M4 3h16v18H4zM8 8h8M8 12h8M8 16h5",
 globe:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M3 12h18M12 3q-8 9 0 18 8-9 0-18",
 download:"M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",check:"M4 12l5 5L20 6"
};
function icon(k){return '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="'+paths[k]+'"/></svg>'}
document.querySelectorAll("[data-icon]").forEach(el=>el.insertAdjacentHTML("afterbegin",icon(el.dataset.icon)));
const labels={social:"Social",trends:"Top trends",cases:"Cases",portfolio:"Portfolio",schedules:"Schedules",review:"Case review"};
const intervals={0:"Manual only",30:"Every 30 minutes",60:"Hourly",360:"Every 6 hours",1440:"Daily"};
const toneColors={Positive:"#10b498",Neutral:"#8097c2",Negative:"#db7165"};
let view="trends",cid=0,index={cases:[],feeds:{}},rows=[],checks=[],shape={},selected={},page=0,shown=[],query="",period=0;
let version=0,toastTimer,comparison=[],lastLive=null,loading=false;
const current=()=>index.cases.find(c=>c.id===cid);
const when=value=>value?new Date(value).toLocaleString("en-GB",{day:"numeric",month:"short",year:"numeric",hour:"2-digit",minute:"2-digit"}):"Never";
const day=r=>(r.published||r.collected).slice(0,10);
const order=(a,b)=>(b.published||b.collected).localeCompare(a.published||a.collected);
const choice=(value,text,chosen)=>'<option value="'+h(value)+'"'+(String(value)===String(chosen)?" selected":"")+'>'+h(text)+'</option>';
const act=(key,label,css="",extra="")=>'<button type="button" data-action="'+key+'" class="'+css+'" '+extra+'>'+label+'</button>';
const gotoCase=(c,label="Open case",style="")=>act("case",h(label),style,'data-id="'+c.id+'"');
const feedName=key=>index.feeds[key]?.name||networkLabel(key)||(key==="desk"?"Saved title":"Local import");
const feedState=()=>checks.filter(s=>!s.error).length+" of "+checks.length+" feeds read";
const note=(s)=>'<p class="subtitle">'+s+'</p>';
const heading=(title,sub,actions="")=>'<section class="headrow"><div><h1>'+h(title)+'</h1>'+note(sub)+'</div><div class="actions">'+actions+'</div></section>';
const deskLink=id=>'<a class="btn" href="/?case='+id+'">'+icon("desk")+' Research desk</a>';
const fail=msg=>'<div class="card empty">'+h(msg)+'</div>';
function notify(msg){
 if($("dialog").open && $("formError")){$("formError").textContent=msg;return}
 clearTimeout(toastTimer);$("alert").hidden=false;$("alert").textContent=msg;
 toastTimer=setTimeout(()=>$("alert").hidden=true,5500)
}
$("dialog").addEventListener("close",()=>{if(!$("dialog").open)$("dialogBody").replaceChildren()});
function modal(title,html){
 $("dialogBody").innerHTML='<div class="spread"><h2 id="modalHeading">'+h(title)+'</h2>'+act("close","×","close",'aria-label="Close"')+'</div>'+html+'<div class="error" id="formError" role="alert"></div>';
 if(!$("dialog").open)$("dialog").showModal()
}
async function api(endpoint="",data,pdf=false){
 const opts=data===undefined?{}:{method:"POST",headers:{"X-Fieldbook":"1","Content-Type":"application/json"},body:JSON.stringify(data)};
 const res=await fetch(endpoint.startsWith("/access")?endpoint:"/api/monitor"+endpoint,opts);
 if(res.status===401){location.reload();throw Error("Unlock Fieldbook.")}
 if(!res.ok){
   const reason=await res.json().catch(()=>({}));
   throw Error(res.status===413?"File too large. Use a smaller selection.":typeof reason.detail==="string"?reason.detail:"Request failed ("+res.status+"). Check the entered values.")
 }
 return pdf?res.blob():res.json()
}
function saveFile(blob,name){
 const a=document.createElement("a");a.download=name;a.href=URL.createObjectURL(blob);a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
function side(){
 $("crumb").textContent=labels[view];document.title=labels[view]+" · Fieldbook";
 $("desk").href=cid?"/?case="+cid:"/";
 $("toolsLink").href="/?library=Search"+(cid?"&case="+cid:"");
 document.querySelectorAll("[data-view]").forEach(b=>b.classList.toggle("selected",b.dataset.view===(cid?"cases":view)));
 $("recent").innerHTML=index.cases.slice(0,7).map(c=>act("case",'<span>'+h(c.name)+'</span>',c.id===cid?"selected":"",'data-id="'+c.id+'"')).join("")
}
function resetFilters(){query="";period=0;page=0;selected={}}
async function openView(next="trends",id=0,reset=true,manual=false){
 const v=++version;
 if(reset){resetFilters();window.scrollTo(0,0)}
 view=next;cid=id;loading=true;
 if(reset||manual)$("page").innerHTML='<div class="card loading">'+(view==="trends"?"Checking public headlines and trends…":"Loading workspace…")+'</div>';
 const path=cid?"?case="+cid:next==="trends"?"":"?view="+next;
 if(location.search!==path)history.pushState(null,"","/monitor"+path);
 side();
 try{
   const meta=await api();
   if(v!==version)return;
   index=meta;side();
   if(cid&&!current()){return openView("cases")}
   if(view==="social"){await socialView(v);return}
   if(view==="trends"){
     const live=!manual && lastLive && Date.now()-lastLive.time<300000?lastLive:await api("/trends");
     if(v!==version)return;
     lastLive={...live,time:live.time||Date.now()};rows=live.rows.sort(order);checks=live.checks
   }else if(cid){
     const batch=await api("/"+cid+"/rows");
     if(v!==version)return;
     rows=batch.sort(order);checks=current().checks
   }
   if(view==="cases"||view==="schedules")listing();
   else if(view==="portfolio")await portfolio(v);
   else dashboard()
 }catch(e){if(v===version)$("page").innerHTML=fail(e.message+" Use Refresh to retry.")}
 finally{if(v===version)loading=false}
}
function route(){
 const u=new URLSearchParams(location.search),id=Number(u.get("case"));
 if(Number.isSafeInteger(id)&&id>0)return openView("review",id);
 return openView(["schedules","cases","portfolio","social"].includes(u.get("view"))?u.get("view"):"trends")
}
function count(field,batch=shown){
 const map=new Map();
 for(const row of batch)for(const k of [].concat(row[field]))map.set(k,(map.get(k)||0)+1);
 return [...map].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0]))
}
function attr(field,value){return ' data-field="'+field+'" data-value="'+h(value)+'"'}
function ranks(title,field,batch=shown,limit=5,filter=true){
 const values=count(field,batch),high=values[0]?.[1]||1;
 return '<section class="card"><div class="spread"><h2>'+title+'</h2><span class="small">'+values.length+' total</span></div><div class="ranklist">'+(values.slice(0,limit).map(([name,n])=>{
  const tag=filter?"button":"div";
  return '<'+tag+' class="rank" title="'+h(field==="feed"?feedName(name):name)+'"'+(filter?attr(field,name):"")+'><span class="ellipsis">'+h(field==="feed"?feedName(name):name)+'</span><span class="track"><b style="width:'+n*100/high+'%"></b></span><strong>'+n+'</strong></'+tag+'>'
 }).join("")||'<p class="muted">No keyword matches in these titles.</p>')+'</div></section>'
}
function timeline(batch=shown,interactive=true){
 const values=new Map();
 for(const row of batch)values.set(day(row),(values.get(day(row))||0)+1);
 const end=batch.length?day(batch[0]):new Date().toISOString().slice(0,10);
 const days=Array.from({length:7},(_,i)=>new Date(Date.parse(end)+(i-6)*86400000).toISOString().slice(0,10));
 const peak=Math.max(1,...days.map(d=>values.get(d)||0));
 return '<section class="card"><div class="spread"><h2>Publication activity</h2><span class="pill dim">7 days · UTC</span></div>'+note("Daily entries through "+end)+
 '<div class="timeline"><div class="hist">'+days.map(d=>{
   const n=values.get(d)||0;
   return '<button class="'+(n===peak?"peak":"")+'" '+(n&&interactive?attr("date",d):"disabled")+' title="'+d+' · '+n+' entries">'+n+'<span style="height:'+n*79/peak+'%"></span><time>'+new Date(d).toLocaleDateString("en-GB",{timeZone:"UTC",day:"numeric",month:"short"})+'</time></button>'
 }).join("")+'</div></div><div class="caption">'+(interactive?"Select a day to filter. ":"")+'Undated entries use collection time.</div></section>'
}
function sentiment(){
 const tones=new Map(count("tone"));let start=0;
 const stops=Object.entries(toneColors).map(([key,color])=>{
   const end=start+(tones.get(key)||0)*100/shown.length;const s=color+" "+start+"% "+end+"%";start=end;return s
 });
 return '<section class="card"><h2>Headline sentiment</h2><div class="ringbox"><div class="donut" style="background:conic-gradient('+stops.join(",")+')"><div class="hole">'+shown.length+'</div></div><div class="keys">'+
 Object.entries(toneColors).map(([key,color])=>'<button class="key"'+attr("tone",key)+'><i style="background:'+color+'"></i>'+key+' <b>'+(tones.get(key)||0)+'</b></button>').join("")+'</div></div>'+act("method","How these labels work","text")+'</section>'
}
function geography(){
 const countries=new Map(count("countries")),peak=Math.max(1,...countries.values());
 return '<section class="card"><div class="spread"><h2>Country mentions</h2><span class="small">'+countries.size+' named</span></div><svg viewBox="0 1 360 151" class="map" role="img" aria-label="Country names in headlines">'+Object.entries(shape).map(([name,path])=>{
  const n=countries.get(name)||0;
  return '<path d="'+path+'" fill="'+(n?"#007f72":"#dfe7f1")+'" opacity="'+(n?.32+.68*n/peak:1)+'"'+(n?attr("countries",name):"")+'><title>'+h(name)+' · '+n+'</title></path>'
 }).join("")+'</svg><div class="bar">'+[...countries].slice(0,4).map(([k,n])=>'<button class="tag"'+attr("countries",k)+'>'+h(k)+' · '+n+'</button>').join("")+'</div>'+note("Names in titles only. Map from Natural Earth.")+'</section>'
}
function terms(){
 const words=count("words").sort((a,b)=>Number(b[0].startsWith("#"))-Number(a[0].startsWith("#"))).slice(0,27),high=Math.max(1,...words.map(x=>x[1]));
 return '<section class="card"><h2>Words &amp; hashtags</h2>'+note("Number of headlines containing each term")+'<div class="cloud">'+words.map(([k,n])=>'<button class="term" title="'+n+' entries" style="font-size:'+(13+20*n/high)+'px"'+attr("words",k)+'>'+h(k)+'</button>').join("")+'</div></section>'
}
function trendList(){
 const topics=shown.filter(r=>r.feed==="trends");
 if(!topics.length)return ranks("Top publishers","publisher");
 return '<section class="card"><div class="spread"><h2>Trending searches</h2><span class="pill">PK</span></div>'+note("Google Trends · approximate traffic")+'<div>'+topics.slice(0,5).map((r,i)=>act("detail",'<em>0'+(i+1)+'</em><span class="ellipsis">'+h(r.title)+'</span><span class="pill">'+h(r.volume||"—")+'</span>',"trend",'data-id="'+r.id+'"')).join("")+'</div></section>'
}
function dashboard(){
 const c=current(),running=c?.running,last=c?.checked||checks.map(x=>x.checked).sort().at(-1);
 const health=checks.length?act("checks",feedState(),"text")+" &nbsp;·&nbsp; Last checked "+h(when(last)):"";
 const k=cid?(c.config?[c.config.owner,c.config.shift,intervals[c.config.minutes]].filter(Boolean).map(h).join(" · "):"No feed plan yet"):"";
 const sub=[k,health].filter(Boolean).join(" &nbsp;·&nbsp; ");
 let controls=cid?act("edit",c.config?"Settings":"Set up feeds")+act("import","Import")+
 (c.config?act("run",running?"Collecting…":"Run now","primary",running?"disabled":""):""):"";
 $("page").innerHTML=heading(cid?c.name:"Top trends",sub,controls)+
 (cid?'<div class="bar notice"><span>'+h([c.config?.topic,c.config?.terms].filter(Boolean).join(" · ")||"All selected entries")+'</span><span>·</span><a href="/?case='+cid+'">'+c.evidence+' evidence record'+(c.evidence===1?"":"s")+'</a>'+(c.config?.minutes?' <span>· Next check '+h(when(c.due*1000))+'</span>':'')+'</div>':"")+
 (cid&&c.unread&&rows.some(r=>r.id>c.last_id)?'<div class="spread notice">'+act("unread",c.unread+" new entries","text")+act("mark","Mark inbox reviewed","text")+'</div>':"")+
 (checks.some(x=>x.error)?'<div class="notice warn">Some feeds were unavailable. '+act("checks","Review source status","text")+'</div>':"")+
 (running?'<p class="notice">Collecting in the background. This inbox will update automatically.</p>':"")+
 (rows.length?'<div class="bar filters"><input id="q" type="search" aria-label="Search headlines" placeholder="Search headlines or publishers" value="'+h(query)+'"><select id="platform" aria-label="Platform">'+choice("","All platforms")+count("platform",rows).map(([k])=>choice(k,k,selected.platform)).join("")+'</select><select id="period" aria-label="Date range">'+[0,1,7,30].map(d=>choice(d,d?d===1?"Last 24 hours":"Last "+d+" days":"All dates",period)).join("")+'</select>'+
 (cid?act("export",icon("download")+" PDF briefing")+act("json","JSON"):"")+'</div><div id="analysis"></div>':
 fail(running?"Waiting for the first collection…":!cid?"No live entries returned. Check source status or refresh.":!c.config?"Set up public feeds, import an export or link a saved title from the research desk.":c.checked?"No matching headlines. Check the feed status and topics.":"Run a check now or wait for the next scheduled collection."));
 if(!rows.length)return;
 $("q").oninput=()=>{query=$("q").value;page=0;analysis()};
 $("platform").onchange=()=>{if($("platform").value)selected.platform=$("platform").value;else delete selected.platform;page=0;analysis()};
 $("period").onchange=()=>{period=Number($("period").value);page=0;analysis()};
 analysis()
}
function filterLabel(){
 return [query.trim()?'Search “'+query+'”':"",period?"Last "+period+" days":"",...Object.values(selected)].filter(Boolean).join(" / ")
}
function analysis(){
 shown=rows.filter(r=>(!period||Date.parse(r.published||r.collected)>=Date.now()-period*86400000)&&
  (r.title+" "+r.publisher).toLowerCase().includes(query.trim().toLowerCase())&&
  Object.entries(selected).every(([k,v])=>k==="unread"?r.id>current().last_id:k==="date"?day(r)===v:[].concat(r[k]).includes(v)));
 const chips=filterLabel()?'<div class="chips">'+Object.entries(selected).map(([k,v])=>act("remove",h(v)+" ×","tag",'data-key="'+k+'"')).join("")+act("reset","Clear all","text")+'</div>':"";
 const stats=[["article",shown.length,"Entries"],["globe",count("publisher").length,"Publishers"],["layers",count("platform").length,"Platforms"],["pulse",count("countries").length,"Countries named"]];
 $("analysis").innerHTML=chips+(shown.length?'<div class="kpis">'+stats.map(([ic,n,t])=>'<div>'+icon(ic)+'<div><b>'+n+'</b><span>'+t+'</span></div></div>').join("")+'</div>'+
 '<div class="grid">'+timeline()+trendList()+'</div><div class="thirds">'+sentiment()+ranks("Platforms","platform")+ranks("Themes","themes")+'</div><div class="pair">'+geography()+terms()+'</div><div class="pair">'+
 ranks("Emotional cues","emotions")+(shown.some(r=>r.feed==="trends")?ranks("Top publishers","publisher"):ranks("Source feeds","feed"))+'</div><section id="results" class="card"></section>':
 fail("No entries match this selection. Clear a filter to see more."));
 if(shown.length)results()
}
function results(){
 page=Math.min(page,Math.ceil(shown.length/15)-1);
 const slice=shown.slice(page*15,page*15+15);
 $("results").innerHTML='<div class="spread"><h2>'+(cid?"Review inbox":"Latest headlines")+'</h2><span class="small">'+shown.length+' entries</span></div><table><thead><tr><th>Headline</th><th>Date · UTC</th><th>Sentiment</th><th>Review</th></tr></thead><tbody>'+
 slice.map(r=>'<tr><td>'+act("detail",h(r.title),"title",'data-id="'+r.id+'"')+'<div class="small">'+h(r.publisher)+' · '+h(r.platform)+' · '+h(feedName(r.feed))+'</div></td><td><time>'+day(r)+'<br>'+(r.published?r.published.slice(11,16):"Collected")+'</time></td><td><span class="pill '+(r.tone==="Neutral"?"dim":r.tone)+'">'+r.tone+'</span></td><td>'+act("detail",r.saved?"Saved #"+r.saved:"Review","text",'data-id="'+r.id+'"')+'</td></tr>').join("")+
 '</tbody></table><div class="spread">'+act("prev","Previous","",page?"":"disabled")+'<span>Page '+(page+1)+' of '+Math.ceil(shown.length/15)+'</span>'+act("next","Next","",(page+1)*15>=shown.length?"disabled":"")+'</div>'+
 '<p class="small footnote">Sources refresh at most once every five minutes. A story can appear in multiple feeds. '+(cid?"The inbox holds 2,000 additions plus 500 linked titles. Saved evidence stays in the research desk.":"Create a case to collect, annotate and export matching entries.")+'</p>'
}
function listing(){
 const sched=view==="schedules";
 const cases=index.cases.filter(c=>!sched||c.config);
 $("page").innerHTML=heading(labels[view],sched?"Recurring checks run while Fieldbook is running. Owner and shift are local handoff labels.":"Open a review inbox or connect feeds to an existing research case.")+
 (cases.length?'<div class="tiles">'+cases.map(c=>{
   const plan=c.config;
   return '<section class="card"><div class="spread"><span class="pill '+(plan?.minutes?"":"dim")+'">'+(c.running?"Collecting…":plan?intervals[plan.minutes]:"Research desk")+'</span><span class="small">'+c.total+' entries · '+c.unread+' new · '+c.evidence+' saved</span></div><h2>'+h(c.name)+'</h2><div>'+h(plan?.topic||plan?.terms||(plan?"All selected headlines":"No feeds configured"))+'</div>'+
    (plan?'<div class="muted">'+(plan.feeds.length+(plan.social?.length||0))+' feeds · Last check '+h(when(c.checked))+(c.due?'<br>Next check '+h(when(c.due*1000)):"")+'<br>'+h([plan.owner,plan.shift].filter(Boolean).join(" · ")||"Unassigned")+'</div>':"")+
    '<div class="actions">'+gotoCase(c,"Open case","primary")+act("edit",plan?"Settings":"Set up feeds","",'data-id="'+c.id+'"')+'</div></section>'
 }).join("")+'</div>':fail("Create a case or select feeds in an existing case to manage schedules."))
}
async function portfolio(v){
 const cases=index.cases.filter(c=>c.total);
 $("page").innerHTML=heading("Portfolio","Compare the publisher, topic and timeline patterns in two case inboxes.");
 if(cases.length<2){$("page").innerHTML+=fail("Collect or import entries in at least two cases for a comparison.");return}
 if(comparison.length!==2||comparison.some(id=>!cases.find(c=>c.id===id)))comparison=cases.slice(0,2).map(c=>c.id);
 $("page").innerHTML+='<div class="pair">'+comparison.map((id,i)=>'<label>Case '+(i+1)+'<select id="pick'+i+'">'+cases.map(c=>choice(c.id,c.name,id)).join("")+'</select></label>').join("")+'</div><div id="compare" class="loading">Comparing cases…</div>';
 comparison.forEach((_,i)=>$("pick"+i).onchange=()=>{
  comparison[i]=Number($("pick"+i).value);
  if(comparison[0]===comparison[1])comparison[1-i]=cases.find(c=>c.id!==comparison[i]).id;
  openView("portfolio",0,false)
 });
 const both=await Promise.all(comparison.map(id=>api("/"+id+"/rows")));
 if(v!==version)return;
 const names=comparison.map(id=>cases.find(c=>c.id===id));
 $("compare").className="";
 $("compare").innerHTML='<div class="pair">'+both.map((batch,i)=>'<div class="card spread"><h2>'+batch.length+' entries</h2>'+gotoCase(names[i])+'</div>').join("")+'</div><div class="pair">'+both.map(batch=>timeline(batch.sort(order),false)).join("")+'</div>'+
 '<div class="pair">'+["publisher","themes","words","countries"].map((field,i)=>{
   const second=new Map(count(field,both[1]));
   const common=count(field,both[0]).filter(([k])=>second.has(k)&&(field!=="themes"||k!=="Other")).sort(([k,n],[l,m])=>m+second.get(l)-n-second.get(k));
   return '<section class="card"><h2>Shared '+["publishers","themes","terms","country references"][i]+'</h2><table><thead><tr><th>Name</th><th>Case 1</th><th>Case 2</th></tr></thead><tbody>'+common.slice(0,8).map(([k,n])=>'<tr><td>'+h(k)+'</td><td>'+n+'</td><td>'+second.get(k)+'</td></tr>').join("")+'</tbody></table>'+(common.length?"":note("No overlap found."))+'</section>'
 }).join("")+'</div>'
}
function plan(id=0,seed=""){
 const fromSocial=view==="social"&&!id;
 const c=index.cases.find(x=>x.id===id),cfg=c?.config||{terms:seed,feeds:fromSocial?[]:Object.keys(index.feeds),minutes:0,owner:"",shift:"",social:fromSocial?readNetworks($("socialForm")):[],topic:fromSocial?$("socialTopic").value:""};
 modal(c?"Case settings":"New case",'<form id="plan">'+(c?'<p>'+h(c.name)+'</p>':'<label>Case name<input maxlength="90" id="name" placeholder="e.g. Energy coverage" required></label>')+
 '<label>Local title filter<input id="topics" maxlength="240" placeholder="energy, solar, oil" value="'+h(cfg.terms)+'"></label><div class="help">Match any comma-separated phrase in a title on this laptop. Leave blank for all headlines.</div>'+
 '<fieldset><legend>Public sources</legend><div class="feeds">'+Object.entries(index.feeds).map(([k,f])=>'<label><input type="checkbox" name="feeds" value="'+k+'" '+(cfg.feeds.includes(k)?"checked":"")+'>'+h(f.name)+'</label>').join("")+'</div>'+act("toggle","Select or clear all","text")+'</fieldset>'+
 socialPlan(cfg)+
 '<label>Automatic checks<select id="minutes">'+Object.entries(intervals).map(([n,label])=>choice(n,label,cfg.minutes)).join("")+'</select></label>'+
 '<div class="pair"><label>Owner label<input id="owner" maxlength="60" value="'+h(cfg.owner)+'" placeholder="Optional"></label><label>Shift<input maxlength="80" id="shift" value="'+h(cfg.shift)+'" placeholder="Optional"></label></div>'+
 '<p class="help">Schedules run only while the service is on. Changing a plan keeps the existing inbox.</p><div class="actions">'+(c?'<button value="save">Save settings</button>':"")+'<button class="primary" value="run">'+(c?"Save &amp; run":"Create &amp; run")+'</button></div></form>');
 $("plan").onsubmit=async e=>{
  e.preventDefault();
  const feeds=new FormData(e.target).getAll("feeds");
  const social=readNetworks(e.target);
  if(!feeds.length&&!social.length){notify("Choose at least one source.");return}
  const run=e.submitter?.value==="run";
  await submit(e.target,async()=>{
   const res=await api("/plan",{cid:id,name:$("name")?.value||"",terms:$("topics").value,feeds,social,topic:$("planTopic").value,minutes:Number($("minutes").value),owner:$("owner").value,shift:$("shift").value,revision:c?.revision||0});
   let problem="";
   if(run)await api("/"+res.cid+"/run",{}).catch(err=>{problem=err.message});
   $("dialog").close();
   await openView("review",res.cid);
   if(problem)notify(problem)
  })
 }
}
async function submit(form,fn){
 form.querySelectorAll("button").forEach(b=>b.disabled=true);
 try{await fn()}catch(e){notify(e.message)}finally{form.querySelectorAll("button").forEach(b=>b.disabled=false)}
}
function detail(id){
 const r=rows.find(x=>x.id===id);
 if(!r)return;
 modal("Review entry",'<h3>'+h(r.title)+'</h3><div class="bar"><span class="pill">'+h(r.publisher)+'</span><span>'+h(r.platform)+'</span><span>'+h(feedName(r.feed))+'</span></div>'+
 socialMeta(r)+'<p class="muted">'+socialOrigin(r)+' '+h(r.published?when(r.published):"date unknown")+' · Collected '+when(r.collected)+'</p>'+
 '<p>'+h([r.tone,...r.emotions,...r.themes,...r.countries].join(" · "))+'</p>'+
 (r.url?'<p><a href="'+h(r.url)+'" target="_blank" rel="noopener noreferrer">Open original source ↗</a></p>':"")+
 (cid?(r.saved?'<div class="actions"><span>Saved as evidence #'+r.saved+'</span>'+(r.feed==="desk"?act("detach","Unlink title","","data-id="+r.saved):"")+deskLink(cid)+'</div>':'<form id="save"><label>Review note<textarea id="note" rows="4" maxlength="3000" placeholder="What makes this entry relevant?"></textarea></label><div class="actions"><button class="primary">Save evidence</button></div></form>'):
 view==="social"?captureForm(r):'<div class="actions">'+act("seed","Create case from entry","primary",'data-id="'+id+'"')+'</div>'));
 if($("capture"))captureSetup(r);
 if($("save"))$("save").onsubmit=async e=>{
   e.preventDefault();
   await submit(e.target,async()=>{
    const saved=await api("/"+cid+"/save/"+id,{note:$("note").value});
    r.saved=saved.saved;$("dialog").close();current().evidence++;dashboard();notify("Saved to the research desk as #"+r.saved)
   })
 }
}
function csv(text){
 const records=[];let row=[],cell="",quoted=false;
 for(let i=0;i<text.length;i++){
  const c=text[i];
  if(c==='"'){
   if(quoted&&text[i+1]==='"'){cell+='"';i++}
   else quoted=!quoted
  }else if(!quoted&&(c===","||c==="\n"||c==="\r")){
   row.push(cell);cell="";
   if(c!==","){if(row.some(s=>s.trim()))records.push(row);row=[];if(c==="\r"&&text[i+1]==="\n")i++}
  }else cell+=c
 }
 if(quoted)throw Error("Unclosed quote in CSV.");
 row.push(cell);if(row.some(s=>s.trim()))records.push(row);
 const headers=records.shift()?.map(s=>s.trim().toLowerCase())||[];
 if(!headers.includes("title"))throw Error("Add a title column.");
 return records.map(values=>{
   if(values.length!==headers.length)throw Error("Each row must have the same number of columns as the header.");
   return Object.fromEntries(headers.map((key,i)=>[key,values[i]]))
 })
}
function importForm(){
 modal("Import headlines",'<p>Add up to 500 rows from an authorized CSV or JSON export. Links are stored locally and never fetched automatically.</p><p>Include <b>title</b>. Optional fields are <b>publisher</b>, <b>platform</b>, <b>published</b> (ISO date or timestamp) and <b>url</b>.</p>'+
 act("template","Download CSV header","text")+'<form id="upload"><label>UTF-8 file<input id="file" type="file" accept=".json,.csv" required></label><div class="actions"><button class="primary">Import rows</button></div></form>');
 $("upload").onsubmit=async e=>{
   e.preventDefault();
   await submit(e.target,async()=>{
    const file=$("file").files[0];
    if(file.size>760000)throw Error("Select a file under 760 KB.");
    const text=(await file.text()).replace(/^\uFEFF/,"");
    const raw=file.name.toLowerCase().endsWith(".csv")?csv(text):JSON.parse(text);
    if(!Array.isArray(raw)||!raw.length||raw.length>500)throw Error("Use a CSV table or JSON array with 1 to 500 rows.");
    const input=raw.map(({title,publisher,platform,published,url})=>({title,publisher,platform,published,url}));
    const res=await api("/"+cid+"/import",{rows:input});$("dialog").close();
    await openView("review",cid);notify(res.added+" new entries imported.")
   })
 }
}
function statusDialog(){
 modal("Source status",'<p>Source counts reflect the most recent check. A cached response is reused for up to five minutes.</p><div class="scroll"><table><thead><tr><th>Feed</th><th>Entries</th><th>Matched</th><th>Status</th></tr></thead><tbody>'+
 checks.map(c=>'<tr><td>'+h(feedName(c.key))+'<br><time>'+h(when(c.checked))+'</time></td><td>'+c.count+'</td><td>'+c.matched+'</td><td>'+h(c.error||(c.cached?"Cached":"Fetched"))+'</td></tr>').join("")+'</tbody></table></div>')
}
document.addEventListener("click",async e=>{
 const el=e.target.closest("[data-action],[data-view],[data-field]");
 if(!el||el.disabled)return;
 const d=el.dataset,id=Number(d.id)||0;
 try{
  if(d.view){await openView(d.view);return}
  if(d.field){selected[d.field]=d.value;page=0;dashboard();$("results")?.scrollIntoView();return}
  switch(d.action){
   default:await socialAction(d);break;
   case "lock":await api("/access/lock",{});location.replace("/monitor");break;
   case "refresh":await openView(view,cid,false,true);break;
   case "new":plan();break;
   case "seed":plan(0,rows.find(r=>r.id===id).title.split(",")[0].slice(0,220));break;
   case "case":await openView("review",id);break;
   case "edit":plan(id||cid);break;
   case "close":$("dialog").close();break;
   case "toggle":{
    const all=[...document.querySelectorAll("input[name=feeds]")],on=all.some(x=>!x.checked);
    all.forEach(x=>x.checked=on);break
   }
   case "checks":statusDialog();break;
   case "method":modal("Reading the charts","<p>English title keywords provide rough cues. Joy and hope words add to the sentiment score. Fear, anger and sadness words subtract from it. Ties and titles without matches count as neutral.</p><p>These rules can miss context, irony and negation. A headline can match several themes, emotions and country names. The map does not establish anyone’s location.</p><p>Charts count entries, not readers. Always check the original source before drawing a conclusion.</p>");break;
   case "run":el.disabled=true;await api("/"+cid+"/run",{});await openView(view,cid,false);break;
   case "reset":resetFilters();dashboard();break;
   case "remove":delete selected[d.key];page=0;dashboard();break;
   case "prev":case "next":page+=d.action==="prev"?-1:1;results();$("results").scrollIntoView();break;
   case "detail":detail(id);break;
   case "detach":await api("/"+cid+"/detach/"+id,{});$("dialog").close();await openView("review",cid);notify("Unlinked. The evidence is still in the research desk.");break;
   case "import":importForm();break;
   case "template":saveFile(new Blob(["title,publisher,platform,published,url\r\n"],{type:"text/csv"}),"fieldbook-headlines.csv");break;
   case "export":case "json":{
    if(!shown.length)throw Error("Select entries before exporting.");
    const name="fieldbook-"+cid;
    if(d.action==="json")saveFile(new Blob([JSON.stringify(shown,null,2)],{type:"application/json"}),name+".json");
    else{
     el.disabled=true;el.textContent="Preparing…";
     const data=await api("/"+cid+"/report",{ids:shown.map(r=>r.id),filters:filterLabel().slice(0,500)},true);
     saveFile(data,name+".pdf")
    }
    break
   }
  }
 }catch(error){notify(error.message)}
 finally{if(d.action==="export"){el.disabled=false;el.innerHTML=icon("download")+" PDF briefing"}if(d.action==="run")el.disabled=false}
});
window.addEventListener("popstate",()=>{$("dialog").close();route()});
window.addEventListener("pageshow",e=>{if(e.persisted)location.reload()});
let polling=false;
async function poll(){
 if(!polling&&!loading&&!$("dialog").open&&!document.hidden){
  polling=true;
  try{
   const v=version,meta=await api();
   if(v!==version||$("dialog").open)return;
   if(view==="review"||view==="schedules"||view==="cases"){
    const checkChanges=arr=>JSON.stringify(cid?arr.find(c=>c.id===cid):arr);
    if(checkChanges(index.cases)!==checkChanges(meta.cases))await openView(view,cid,false)
   }
  }catch(e){notify(e.message)}finally{polling=false}
 }
}
setInterval(()=>{if(current()?.running||index.cases.some(c=>c.running))poll()},1600);
setInterval(poll,30000);
if(location.hash.startsWith("#pair="))history.replaceState(null,"",location.pathname+location.search);
fetch("/world.json").then(r=>r.json()).then(world=>{shape=world}).catch(()=>notify("Map shapes unavailable.")).finally(route);
