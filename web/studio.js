"use strict";
if(location.hash.startsWith("#pair="))history.replaceState(null,"",location.pathname+location.search);
window.addEventListener("pageshow",event=>{if(event.persisted)location.reload()});
setInterval(async()=>{
 try{if((await fetch("/api/sources")).status===401)location.reload()}catch{}
},60000);
const $=id=>document.getElementById(id);
function add(root,tag,text){
 const n=document.createElement(tag);n.textContent=text;root.append(n);return n;
}
async function api(path,body,method=body===undefined?"GET":"POST"){
 const file=body instanceof File;
 const r=await fetch("/api/"+path,{method,headers:{"X-Fieldbook":"1","Content-Type":file?"application/octet-stream":"application/json"},body:file?body:JSON.stringify(body)});
 if(r.status===401){location.reload();throw Error("Session expired")};
 if(!r.ok)throw Error((await r.json().catch(()=>({}))).detail||"Request failed. Check file size and local server.");
 return r.json();
}
let mode="text",draft,items=[],seq=0,loadID=0;
const iti=intlTelInput($("phone"),{initialCountry:"pk",validationNumberTypes:null,formatAsYouType:false});
let running=null;
function phonePreview(){
 $("e164").textContent=iti.isValidNumberPrecise()?"E.164  "+iti.getNumber():"Choose a country or use an international prefix.";
}
$("phone").addEventListener("input",phonePreview);
$("phone").addEventListener("countrychange",()=>{if(mode==="phone"){reset();phonePreview()}});
async function health(){
 try{
 const m=await api("v1/modules");
 $("health").textContent=m.available?"●  Local workers · "+m.active+" active":"Workers unavailable";
 $("modules").textContent="Registered workers · "+m.modules.join("  /  ")+"  •  "+m.capacity+" simultaneous jobs";
 }catch{$("health").textContent="Server unavailable"}
}
$("health").onclick=()=>{$("modules").hidden=!$("modules").hidden;health()};
health();
const hints={...extraHints,publication:"Load one published page in its own frame. The provider may use browser cookies. Review the visible content before citing it.",evidence:"Search saved evidence and notes in this case only. Matching records are cited by number. Search reviews and trash are excluded.",signals:"Check one exact value in a local file up to 8 MiB. Original rows stay outside the case. Review the summary before saving.",records:"Search an export you are authorized to use. UTF-8, up to 4 MiB. Search runs on this laptop. Only reviewed selections are saved.",entities:"Enter one typed value per line, up to 25 from the same source. Use an international prefix for phone numbers.",text:"Extract dates, URLs, phone numbers, email addresses and DOIs locally. National phone numbers default to Pakistan. Saves a 3,500-character excerpt.",file:"Up to 10 MiB. Hash any file, inspect photos, saved HTML, DOCX, PPTX, XLSX text cells or the first 8 PDF pages. Originals stay outside the database.",phone:"Check format locally. Select a country for national numbers. This cannot identify a subscriber.",search:"Select public sources, then enter a query. Only the listed providers receive the query when you search."};
function reset(){
 if(running){api("v1/jobs/"+running+"/cancel",{}).catch(()=>{});running=null}
 $("cancel").hidden=true;$("status").className="";
 clearResearch();seq++;draft=null;$("record").querySelector("button").disabled=false;$("record").hidden=true;$("record").reset();$("preview").replaceChildren();$("status").textContent="";$("go").disabled=false;
}
function choose(m){
 stopPlayer();activeRoute=null;$("routeInfo").hidden=true;$("launch").hidden=true;
 reset();mode=m;
 for(const key of Object.keys(hints))$(({evidence:"evidenceBox",signals:"signalsBox",records:"recordSearch",phone:"phoneBox",publication:"publicationBox",capture:"captureBox",media:"mediaBox",utility:"utilityBox",search:"research"})[key]||key).hidden=key!==m;
 $("go").hidden=m==="media"||m==="launch";
 if(m==="media")stations();
 if(m==="signals")signalHint();
 if(m==="search")recipients(); if(m==="phone")phonePreview();
 for(const b of document.querySelectorAll("nav button"))b.classList.toggle("active",b.dataset.mode===m);
 $("hint").textContent=hints[m];$("go").textContent=m==="publication"?"Load public page":m==="search"?"Search selected sources":m==="capture"?"Review citation":"Analyze";
}
function show(data,src){
 if($("status").textContent==="Working…")$("status").textContent="";
 if(activeRoute)data.form_reference=activeRoute.page+" / "+activeRoute.number+" / "+activeRoute.label;
 draft=data;
 const preview=$("preview");preview.replaceChildren();
 const section=add(preview,"article","");
 add(section,"small",data.kind+" · PREVIEW");
 if(data.title)add(section,"h3",data.title);
 if(data.summary)add(section,"p",data.summary);
 if(data.excerpt)add(section,"p",data.excerpt.slice(0,550)+(data.excerpt.length>550?"…":""));
 const details=add(section,"dl","");
 const field=(name,value)=>{
   if(value==null||value===""||!String(value).length)return;
   add(details,"dt",name.replaceAll("_"," "));add(details,"dd",String(value));
 };
 if(data.analysis){
  for(const node of data.analysis.entities){
   field(node.kind,node.canonical);
   for(const obs of data.analysis.observations.filter(o=>o.entity_id===node.id&&o.attribute!=="canonical"))
      field(obs.attribute,obs.value);
  }
 }else{
  for(const name of ["phones","emails","domains","addresses","dates","DOIs","DMS","coordinates","satoshis","video_id","encoding","network","published","attribution","retrieved","SHA-256"]){
    if(data[name])field(name,data[name]);
  }
  for(const [k,v] of Object.entries(data.metadata||{}))field(k,v);
 }
 const raw=add(section,"details","");raw.open=!details.childElementCount&&!data.excerpt&&!data.summary;add(raw,"summary","Full record · JSON");add(raw,"pre",JSON.stringify(data,null,2));
 $("record").hidden=false;$("source").value=src;
 if(mode==="phone"&&data.analysis)phoneEvidence(data);
 insideDetails(section,data);
 if(data.URLs?.length&&mode!=="media")for(const url of data.URLs.slice(0,6))webLink($("preview"),url,"Open "+domainLabel(url)+" ↗");
 $("record").scrollIntoView({block:"nearest"});
}

$("cancel").onclick=()=>{reset();$("status").textContent="Analysis cancelled."};
async function execute(value,token){
 const cid=$("cases").value;
 let body=value;
 if(mode!=="file"){
   let seeds;
   if(mode==="phone"){
     if(!iti.isValidNumberPrecise()||!/^\+?[0-9 ().-]+$/.test(value.trim()))throw Error("Invalid phone number. Check the country and digits.");
     seeds=[{kind:"phone",value:iti.getNumber(),region:null}];
   }else{
     seeds=value.trim().split(/\r?\n/).filter(l=>l.trim()).map(line=>{
       const m=line.trim().match(/^(ip|phone|email|domain)\s+(.+)$/i);
       if(!m||m[2].length>320||m[1].toLowerCase()==="phone"&&!m[2].startsWith("+"))throw Error("Use a type and value on each line, e.g. domain example.org. Include + for phones.");
       return {kind:m[1].toLowerCase(),value:m[2],region:null};
     });
   }
   if(!seeds.length||seeds.length>25)throw Error("Enter 1–25 values.");
   const modules=["normalize"];
   if(seeds.some(s=>s.kind==="phone"))modules.push("phone_metadata");
   if(seeds.some(s=>s.kind==="email"))modules.push("email_domain");
   if(seeds.length>1)modules.push("evidence_match");
   body={version:"1.0",case_id:cid,request_id:crypto.randomUUID(),source_id:crypto.randomUUID(),seeds,modules};
 }
 let job=await api("v1/cases/"+cid+"/jobs",body);
 const path="v1/jobs/"+job.job_id;
 if(token!==seq){await api(path+"/cancel",{});return}
 running=job.job_id;$("cancel").hidden=false;health();
 while(["queued","running"].includes(job.status)){
   if(token!==seq)return;
   $("status").textContent=job.status==="queued"?"Queued for local analysis…":"Analyzing locally…";
   await new Promise(r=>setTimeout(r,220));
   if(token!==seq)return;
   job=await api(path);
 }
 if(token!==seq)return;
 running=null;
 if(job.status==="cancelled")throw Error("Cancelled");
 if(job.reason)throw Error("Analysis failed · "+job.reason);
 const r=await api(path+"/result");
 if(r.status==="failed")throw Error("No valid results. Check your input. "+r.runs.map(x=>x.reason).join(", "));
 if(mode==="file")return {kind:r.kind,"SHA-256":r.sha256,"MD5 (legacy)":r.md5,URLs:r.references,bytes:r.size,extracted:r.extracted,metadata:r.metadata,excerpt:r.excerpt,status:r.status,reason:r.reason,observed_at:r.observed_at,source_id:r.source_id};
 return {kind:mode==="phone"?"Phone metadata":"Entities",analysis:r,status:r.status};
}
$("analysis").oninput=e=>{if(!e.target.closest(".iti__search-input"))reset()};
$("analysis").onsubmit=async e=>{
 e.preventDefault();reset();const token=seq;
 if(mode==="media"||mode==="launch")return;
 if(mode==="records"){await reviewPage(1,token);return}
 const value=mode==="file"?$("file").files[0]:$(mode).value;
 if(!value||value.size>10485760){$("status").textContent=mode==="file"?"Choose a file up to 10 MiB.":"Enter a value first.";return}
 $("go").disabled=true;$("status").textContent="Working…";$("status").className="busy";
 try{
 if(mode==="evidence"){await findEvidence(1,token);return}
 if(mode==="signals"){await checkRecords(false,token);return}
 if(mode==="search"){await discover(value,token);return}
 if(mode==="publication"){viewPublication(value,token);return}
 if(mode==="capture"){await captureSource(token);return}
 if(mode==="utility"){await utility(value,token);return}
 const result=["phone","entities","file"].includes(mode)?await execute(value,token):await api("analyze",{mode,text:value});
 if(token!==seq)return;
 $("status").textContent=result.status==="partial"?"Partial results · "+(result.reason||result.analysis.runs.filter(x=>x.reason).map(x=>x.module+" "+x.reason).join(", ")):"";
 if(mode==="file"){
   const buf=await value.arrayBuffer();
   result["SHA-1"]=await digest("SHA-1",buf);
   Object.assign(result,result.extracted);delete result.extracted;
   if(token!==seq)return;
 }
 show(result,result.metadata?.canonical||result.metadata?.["og:url"]||value.name||(mode==="phone"?"Local numbering plan":""));
 }catch(err){if(token===seq)$("status").textContent=err.message}
 finally{if(token===seq){running=null;$("go").disabled=false;$("cancel").hidden=true;$("status").className="";health()}}
};
function render(){
 $("stats").textContent=items.length+" saved records  ·  Local SQLite database";
 const log=$("log"),links=$("links");log.replaceChildren();links.replaceChildren();
 const refs=new Map();
 for(const x of items){
 const d=x.data;
 for(const ref of new Set([d["SHA-256"],...(d.URLs||[]),...(d.DOIs||[]),(typeof d.DOI==="string"?d.DOI:"").replace("https://doi.org/","")].filter(Boolean))){
 if(!refs.has(ref))refs.set(ref,[]);refs.get(ref).push("#"+x.id);
 }
 }
 for(const [key,ids] of refs)if(ids.length>1)add(links,"p","Shared reference "+ids.join(", ")+" · "+key);
 for(const x of [...items].sort((a,b)=>$("sort").value==="source"?a.source.localeCompare(b.source):$("sort").value==="asc"?a.id-b.id:b.id-a.id).filter(x=>JSON.stringify(x).toLowerCase().includes($("filter").value.toLowerCase()))){
 const d=x.data;const a=add(log,"article","");a.id="record-"+x.id;add(a,"small","#"+x.id+" · "+x.data.kind);add(a,"div",x.created);add(a,"b",x.source);add(a,"p",x.note);
 if(d.title)add(a,"p",d.title);
 if(d.summary)add(a,"p",d.summary.slice(0,300));
 if(d.URLs?.length)webLink(a,d.URLs[0],"Source ↗");
 if(d.kind!=="Public headline"&&typeof d.title==="string"&&d.title.trim()&&d.URLs?.some(u=>/^https?:\/\//i.test(u))){
  const attach=add(a,"button","Link title to monitor");
  attach.onclick=async()=>{
   attach.disabled=true;
   try{await api("monitor/"+x.cid+"/attach/"+x.id,{});location.assign("/monitor?case="+x.cid)}
   catch(e){attach.disabled=false;add(a,"p",e.message)}
  }
 }
 const det=add(a,"details","");add(det,"summary","View findings");add(det,"pre",JSON.stringify(x.data,null,2));
 add(a,"button","Move to trash").onclick=async()=>{if(confirm("Move record #"+x.id+" to trash?")){await api("item/"+x.id,undefined,"DELETE");await refresh()}};
 add(a,"button","Edit notes").onclick=()=>editNote(a,x);
 }
 if(!log.children.length)add(log,"p",items.length?"No matching records.":"No records yet. Analyze a source and save your findings here.");
}
async function refresh(){
 const id=++loadID;items=[];$("title").textContent=$("cases").selectedOptions[0].textContent;render();
 const cid=$("cases").value;
 loadGraph({nodes:[],edges:[]});
 const [data,network]=await Promise.all([api("items/"+cid),api("v1/cases/"+cid+"/graph")]);
 if(id===loadID){items=data;render();loadGraph(network);if(!$("casePanel").hidden)await historyPanel()}
}
async function list(id){
 const all=await api("cases");$("cases").replaceChildren(...all.map(x=>new Option(x.name,x.id)));if(id && all.some(c=>String(c.id)===String(id)))$("cases").value=id;await refresh();
}
$("record").onsubmit=async e=>{
 e.preventDefault();const button=e.submitter;button.disabled=true;const token=seq;
 try{await api("items/"+$("cases").value,{source:$("source").value,note:$("note").value,data:draft});
 if(token===seq){
 if(mode==="search"||mode==="media"||mode==="launch"||mode==="records"){$("record").reset();$("record").hidden=true;$("preview").replaceChildren();draft=null}
 else{reset();resetInputs()}
 $("status").textContent="Record saved."
 }await refresh()}
 finally{button.disabled=false}
};
$("create").onclick=async()=>{const name=prompt("New case name");if(name?.trim()){const newId=await api("cases",{name});clearZipInputs();reset();resetInputs();await list(newId);$("filter").value="";render()}};
$("cases").onchange=()=>{clearZipInputs();reset();resetInputs();$("filter").value="";refresh()};
$("filter").oninput=render;
$("findNode").oninput=filterGraph;
$("focus").onchange=draw;
$("sort").onchange=render;
async function report(format){
 const cid=$("cases").value;
 const r=await fetch("/api/v1/cases/"+cid+"/reports?format="+format,{method:"POST",headers:{"X-Fieldbook":"1"},body:"{}"});
 if(r.status===401){location.reload();throw Error("Session expired")};
 if(!r.ok)throw Error("Report generation failed.");
 const a=document.createElement("a");a.href=URL.createObjectURL(await r.blob());a.download="case-"+cid+"."+format;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}
$("download").onclick=()=>report("json");
$("print").onclick=()=>report("pdf");
window.onunhandledrejection=e=>{$("status").textContent=e.reason.message};
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>choose(b.dataset.mode));
$("monitorLink").onclick=()=>location.assign("/monitor?case="+$("cases").value);
initDesk();initResearch();choose("search");list(new URLSearchParams(location.search).get("case"));



