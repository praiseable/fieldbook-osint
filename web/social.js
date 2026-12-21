"use strict";
let socialSearch=null,socialFocus="",socialLimit=20,liveTick=0;
function connectionList(){
 const result={...index.networks};
 for(const n of Object.values(index.networks))if(n.extra)result[n.extra.key]=n.extra;
 return result
}
function updateNetwork(key,settings){
 if(key.includes("_"))index.networks[key.split("_")[1]].extra={...settings,key};
 else index.networks[key]={...settings,extra:index.networks[key].extra}
}
function networkLabel(key){
 const [mode,id]=key.split("_");
 const name=index.networks?.[id]?.label;
 if(!name)return "";
 if(mode==="research"||mode==="hashtag")return index.networks[id].extra.label;
 return mode==="api"?name+" API":id==="reddit"?"Reddit via Hacker News":name+" via Google News"
}
function networkIcon(id){
 const glyphs={x:"𝕏",facebook:"f",instagram:"◎",reddit:"r/",tiktok:"♪"};
 return '<span class="network '+id+'">'+glyphs[id]+'</span>'
}
function socialSelectors(values){
 return '<div class="network-select">'+Object.entries(index.networks).map(([id,n])=>{
  const picked=values.find(k=>k.endsWith("_"+id))||"";
  return '<label>'+h(n.label)+'<select name="platformSource" data-network="'+id+'">'+choice("","Off",picked)+
  choice("index_"+id,id==="reddit"?"HN shares":"Indexed",picked)+
  '<option value="api_'+id+'" '+(picked==="api_"+id?"selected ":"")+(!n.configured&&picked!=="api_"+id?"disabled":"")+'>'+(!n.configured?"API · set up":"Direct API")+'</option>'+
  (n.extra?'<option value="'+n.extra.key+'" '+(picked===n.extra.key?"selected ":"")+(!n.extra.configured&&picked!==n.extra.key?"disabled":"")+'>'+(id==="instagram"?"Hashtag":"Research")+(n.extra.configured?"":" · set up")+'</option>':"")+'</select></label>'
 }).join("")+'</div>'
}
const readNetworks=form=>new FormData(form).getAll("platformSource").filter(Boolean);
const socialDisclosure='<div class="help">Search sends the public topic to selected indexes and topic APIs. Authorized account feeds match locally. Direct API use can consume credits.</div>';
function socialPlan(cfg){
 return '<details class="social-plan" '+(cfg.social?.length?"open":"")+'><summary>Social monitoring · '+(cfg.social?.length||0)+' selected</summary>'+
 '<label>Public social topic<input id="planTopic" maxlength="90" placeholder="Optional topic or hashtag" value="'+h(cfg.topic||"")+'"></label>'+socialSelectors(cfg.social||[])+socialDisclosure+
 '<p class="small">Connect accounts in Social → Connections. The local title filter above also applies to social entries.</p></details>'
}
function socialOrigin(r){
 return r.feed==="index_reddit"?"HN share":r.feed.startsWith("index_")?"Indexed date":"Published"
}
function socialMeta(r){
 const metrics=Object.entries(r.metrics||{});
 return (r.origin?'<p class="muted">'+h(r.origin)+'</p>':"")+(metrics.length?'<div class="chips">'+metrics.map(([name,n])=>'<span class="pill dim">'+h(name)+' '+n.toLocaleString()+'</span>').join("")+'</div>':"")+
 (r.reference?'<p><a target="_blank" rel="noopener noreferrer" href="'+h(r.reference)+'">View submitting discussion ↗</a></p>':"")
}
function socialHeader(){
 const s=socialSearch;
 return heading("Social monitoring","Public coverage and connected accounts",act("connect",icon("layers")+" Connections")+act("track",icon("plus")+" Monitor this topic","primary"))+
 '<form class="card social-form" id="socialForm"><div class="bar"><input type="search" id="socialTopic" aria-label="Public social topic" placeholder="Topic or hashtag" value="'+h(s.topic)+'" maxlength="90"><button class="primary" id="socialGo">'+icon("desk")+' Search</button></div>'+
 socialSelectors(s.social)+socialDisclosure+'</form><section id="socialStream"></section>'
}
function socialForm(){
 $("socialForm").onsubmit=e=>{
   e.preventDefault();const keys=readNetworks(e.target);
   if(!keys.length){notify("Select a platform.");return}
   socialSearch={social:keys,topic:$("socialTopic").value.trim()};socialFocus="";
   openView("social",0,false,true)
 }
}
async function socialView(v){
 if(!socialSearch)socialSearch={topic:"",social:Object.keys(index.networks).map(id=>"index_"+id)};
 socialLimit=20;rows=[];checks=[];
 $("page").innerHTML=socialHeader();
 $("socialStream").innerHTML='<div class="card loading">Checking selected sources…</div>';
 $("socialGo").disabled=true;socialForm();
 try{
  const data=await api("/social",socialSearch);
  if(v!==version)return;
  rows=data.rows.sort(order);checks=data.checks;liveTick=Date.now();
  socialStream()
 }catch(e){
  if(v===version)$("socialStream").innerHTML=fail(e.message)
 }finally{if(v===version&&$("socialGo"))$("socialGo").disabled=false}
}
function socialStream(){
 const entries=rows.filter(r=>!socialFocus||r.feed===socialFocus);
 const cards=checks.map(c=>{
   const id=c.key.split("_")[1],n=index.networks[id];
   return act("focus",'<span class="bar">'+networkIcon(id)+'<b>'+h(n.label)+'</b></span><strong>'+c.matched+'</strong><span class="small">'+(c.error?"Check status":c.key==="research_tiktok"?"Archived research":c.key==="hashtag_instagram"?"Hashtag API":c.key.startsWith("api_")?"Direct API":id==="reddit"?"HN shares":"Indexed titles")+'</span>',"net-card "+(socialFocus===c.key?"chosen":""),'data-key="'+c.key+'"')
 }).join("");
 $("socialStream").innerHTML='<div class="net-grid">'+cards+'</div><div class="spread social-state"><span>'+
 act("checks",feedState(),"text")+' · '+h(when(checks.map(c=>c.checked).sort().at(-1)))+'</span><span>'+(socialSearch.social.every(k=>k.startsWith("index_"))?"Refreshes every 5 min while visible":"Manual refresh · connected APIs")+'</span></div>'+
 checks.filter(c=>c.error).map(c=>'<div class="notice warn">'+h(feedName(c.key))+' · '+h(c.error)+'</div>').join("")+
 '<section class="card social-results"><div class="spread"><h2>'+(socialFocus?h(feedName(socialFocus)):"Latest coverage")+'</h2>'+
 (socialFocus?act("focus","All platforms","text"):'<span class="pill">'+rows.length+' entries</span>')+'</div>'+
 note("Indexed titles can lag behind posts. Reddit shares show the title and time submitted to Hacker News.")+
 (entries.slice(0,socialLimit).map(r=>{
   const id=r.feed.split("_")[1];
   return '<article>'+networkIcon(id)+'<div><div class="small">'+h(feedName(r.feed))+' · '+h(socialOrigin(r))+' '+h(when(r.published))+'</div>'+
   act("detail",h(r.title),"title",'data-id="'+r.id+'"')+
   '<div class="bar small"><span>'+h(r.publisher)+'</span>'+r.themes.slice(0,2).map(t=>'<span class="pill dim">'+h(t)+'</span>').join("")+'</div></div>'+
   act("detail","Review","text",'data-id="'+r.id+'"')+'</article>'
 }).join("")||'<div class="empty">No results for this selection. Review the source status or change the topic.</div>')+
 (entries.length>socialLimit?act("more","Show more"):"")+'</section>'
}
function connections(){
 modal("Connections",'<p>Indexed coverage works without tokens. Connect a platform to read its authorized API. Select <b>Direct API</b> in the source list to use it.</p>'+
 Object.entries(connectionList()).map(([id,n])=>'<div class="connection">'+networkIcon(id.split("_").at(-1))+'<div><b>'+h(n.label)+'</b> <span class="small">'+(n.configured?"Credentials present":"Setup needed")+'</span><div class="small">'+h(n.scope)+'</div></div>'+act("setup","Configure","text",'data-key="'+id+'"')+'</div>').join("")+
 '<p class="small">A saved credential is checked on the next direct request. Tokens stay on this computer and are sent only to the selected platform.</p>')
}
function configureNetwork(key){
 const n=connectionList()[key];
 const help={x:"Use an X developer bearer token with recent search access. Expect credit usage per request.",
  facebook:"Use the numeric Page ID and a Page access token authorized to read its published posts.",
  instagram:"Use the Instagram professional user ID and an Instagram Login token with instagram_business_basic.",
  reddit:"Use an approved application with app-only access. Supply your developer username without u/ for the required user agent.",
  hashtag_instagram:"Use a Facebook Login user token with approved public hashtag access and its associated Instagram professional account ID. Search one hashtag at a time. Meta limits unique hashtag queries.",
  research_tiktok:"For approved Research API projects only. Use the client key and secret with research.data.basic access. Video results come from archived data and can be delayed.",
  tiktok:"Use an authorized Display API user token with video.list. Replace expired tokens here."};
 const fields=n.fields.filter(f=>!n.environment.includes(f));
 modal(n.label+" connection",'<p>'+help[key]+'</p><form id="configure" autocomplete="off">'+
 n.fields.map(field=>'<label>'+h(field)+(n.environment.includes(field)?' · provided by environment':'<input name="'+field+'" type="'+(field.endsWith("_ID")||field==="REDDIT_USERNAME"?"text":"password")+'" autocomplete="off" maxlength="5000" required>')+'</label>').join("")+
 '<p class="small">Windows protects saved settings for this user account. Use only authorized developer credentials. Passwords and browser cookies are never needed.</p><div class="actions">'+
 act("connect","Back")+(n.stored?act("forget","Remove saved settings","",'data-key="'+key+'"'):"")+(fields.length?'<button class="primary">Save locally</button>':"")+'</div></form>');
 $("configure").onsubmit=e=>{
  e.preventDefault();
  submit(e.target,async()=>{
   const values=Object.fromEntries(new FormData(e.target));
   updateNetwork(key,await api("/connections/"+key,{values}));
   syncNetworkControls();connections()
  })
 }
}
function syncNetworkControls(){
 const form=$("socialForm");
 if(form)form.querySelector(".network-select").outerHTML=socialSelectors(readNetworks(form))
}
function captureForm(r){
 return '<form id="capture"><label>Save to an existing case<select id="captureCase">'+index.cases.map(c=>choice(c.id,c.name)).join("")+'</select></label><label>Review note<textarea maxlength="3000" rows="2" id="captureNote"></textarea></label>'+
 '<div class="actions">'+act("track","Monitor this topic")+'<button class="primary">Save evidence</button></div></form>'
}
function captureSetup(r){
 $("capture").onsubmit=e=>{
  e.preventDefault();
  submit(e.target,async()=>{
   const id=Number($("captureCase").value);
   const data=await api("/"+id+"/capture",{fingerprint:r.fingerprint,note:$("captureNote").value});
   $("dialog").close();notify(data.existing?"Already in this case as #"+data.saved:"Saved as evidence #"+data.saved)
  })
 }
}
async function socialAction(d){
 switch(d.action){
 case "connect":connections();break;
 case "setup":configureNetwork(d.key);break;
 case "forget":
  if(!confirm("Remove the locally stored credentials for "+connectionList()[d.key].label+"?"))return;
  updateNetwork(d.key,await api("/connections/"+d.key,{remove:true}));syncNetworkControls();connections();break;
 case "track":plan();break;
 case "more":socialLimit+=20;socialStream();break;
 case "focus":socialFocus=socialFocus===d.key?"":d.key||"";socialLimit=20;socialStream();break;
 case "unread":selected.unread="New entries";page=0;dashboard();$("results")?.scrollIntoView();break;
 case "mark":
   await api("/"+cid+"/reviewed/"+Math.max(...rows.map(r=>r.id)),{});
   delete selected.unread;await openView(view,cid,false);break
 }
}
setInterval(()=>{
 if(view==="social"&&!loading&&!document.hidden&&!$("dialog").open&&socialSearch&&socialSearch.social.every(k=>k.startsWith("index_"))&&
    liveTick&&Date.now()-liveTick>=300000&&$("socialTopic")?.value===socialSearch.topic&&
    readNetworks($("socialForm")).join()===socialSearch.social.join())openView("social",0,false,true)
},15000);
