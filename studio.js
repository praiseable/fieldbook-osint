"use strict";
const $=id=>document.getElementById(id);
function add(root,tag,text){
 const n=document.createElement(tag);n.textContent=text;root.append(n);return n;
}
async function api(path,body,method=body===undefined?"GET":"POST"){
 const file=body instanceof File;
 const r=await fetch("/api/"+path,{method,headers:{"X-Fieldbook":"1","Content-Type":file?"application/octet-stream":"application/json"},body:file?body:JSON.stringify(body)});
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
const hints={...extraHints,entities:"Enter one typed value per line, up to 25 from the same source. Use an international prefix for phone numbers.",text:"Extract dates, URLs, phone numbers, email addresses and DOIs locally. National phone numbers default to Pakistan. Saves a 3,500-character excerpt.",file:"Up to 10 MiB. Hash any file, inspect photos, saved HTML, DOCX, PPTX, XLSX text cells or the first 8 PDF pages. Originals stay outside the database.",phone:"Check format locally. Select a country for national numbers. This cannot identify a subscriber.",search:"Select public sources, then enter a query. Only the listed providers receive the query when you search."};
function reset(){
 if(running){api("v1/jobs/"+running+"/cancel",{}).catch(()=>{});running=null}
 $("cancel").hidden=true;$("status").className="";
 clearResearch();seq++;draft=null;$("record").hidden=true;$("record").reset();$("preview").replaceChildren();$("status").textContent="";$("go").disabled=false;
}
function choose(m){
 reset();mode=m;
 for(const key of Object.keys(hints))$(({phone:"phoneBox",capture:"captureBox",media:"mediaBox",utility:"utilityBox",search:"research"})[key]||key).hidden=key!==m;
 $("go").hidden=m==="media";
 if(m==="media")stations();
 if(m==="search")recipients(); if(m==="phone")phonePreview();
 for(const b of document.querySelectorAll("nav button"))b.classList.toggle("active",b.dataset.mode===m);
 $("hint").textContent=hints[m];$("go").textContent=m==="search"?"Search selected sources":m==="capture"?"Review citation":"Analyze";
}
function show(data,src){
 if($("status").textContent==="Working…")$("status").textContent="";draft=data;$("preview").replaceChildren();add($("preview"),"pre",data.analysis?data.analysis.observations.map(o=>o.attribute.replaceAll("_"," ")+"   "+o.value).join("\n"):JSON.stringify(data,null,2));$("record").hidden=false;$("source").value=src;
 if(mode==="phone")phoneEvidence(data);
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
 if(mode==="file")return {kind:r.kind,"SHA-256":r.sha256,URLs:r.references,bytes:r.size,metadata:r.metadata,excerpt:r.excerpt,status:r.status,reason:r.reason,observed_at:r.observed_at,source_id:r.source_id};
 return {kind:mode==="phone"?"Phone metadata":"Entities",analysis:r,status:r.status};
}
$("analysis").oninput=e=>{if(!e.target.closest(".iti__search-input"))reset()};
$("analysis").onsubmit=async e=>{
 e.preventDefault();reset();const token=seq;
 if(mode==="media")return;
 const value=mode==="file"?$("file").files[0]:$(mode).value;
 if(!value||value.size>10485760){$("status").textContent="Enter a value or choose a file up to 10 MiB.";return}
 $("go").disabled=true;$("status").textContent="Working…";$("status").className="busy";
 try{
 if(mode==="search"){await discover(value,token);return}
 if(mode==="capture"){await captureSource(token);return}
 if(mode==="utility"){await utility(value,token);return}
 const result=["phone","entities","file"].includes(mode)?await execute(value,token):await api("analyze",{mode,text:value});
 if(token!==seq)return;
 $("status").textContent=result.status==="partial"?"Partial results · "+(result.reason||result.analysis.runs.filter(x=>x.reason).map(x=>x.module+" "+x.reason).join(", ")):"";
 if(mode==="file"){
   const buf=await value.arrayBuffer();
   result["SHA-1"]=await digest("SHA-1",buf);
   const extra=result.excerpt?await api("analyze",{mode:"text",text:result.excerpt}):null;
   if(extra)for(const k of ["phones","emails","dates","DOIs"])result[k]=extra[k];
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
 if(d.URLs?.length)webLink(a,d.URLs[0],"Source ↗");
 const det=add(a,"details","");add(det,"summary","View findings");add(det,"pre",JSON.stringify(x.data,null,2));
 add(a,"button","Delete record").onclick=async()=>{if(confirm("Permanently delete record #"+x.id+"?")){await api("item/"+x.id,undefined,"DELETE");await refresh()}};
 }
 if(!log.children.length)add(log,"p",items.length?"No matching records.":"No records yet. Analyze a source and save your findings here.");
}
async function refresh(){
 const id=++loadID;items=[];$("title").textContent=$("cases").selectedOptions[0].textContent;render();
 const cid=$("cases").value;
 loadGraph({nodes:[],edges:[]});
 const [data,network]=await Promise.all([api("items/"+cid),api("v1/cases/"+cid+"/graph")]);
 if(id===loadID){items=data;render();loadGraph(network)}
}
async function list(id){
 const all=await api("cases");$("cases").replaceChildren(...all.map(x=>new Option(x.name,x.id)));if(id)$("cases").value=id;await refresh();
}
$("record").onsubmit=async e=>{
 e.preventDefault();const button=e.submitter;button.disabled=true;const token=seq;
 try{await api("items/"+$("cases").value,{source:$("source").value,note:$("note").value,data:draft});
 if(token===seq){
 if(mode==="search"||mode==="media"){$("record").reset();$("record").hidden=true;$("preview").replaceChildren();draft=null}
 else{reset();resetInputs()}
 $("status").textContent="Record saved."
 }await refresh()}
 finally{button.disabled=false}
};
$("create").onclick=async()=>{const name=prompt("New case name");if(name?.trim()){await list(await api("cases",{name}));reset();resetInputs();$("filter").value="";render()}};
$("cases").onchange=()=>{reset();resetInputs();$("filter").value="";refresh()};
$("filter").oninput=render;
$("findNode").oninput=filterGraph;
$("focus").onchange=draw;
$("sort").onchange=render;
async function report(format){
 const cid=$("cases").value;
 const r=await fetch("/api/v1/cases/"+cid+"/reports?format="+format,{method:"POST",headers:{"X-Fieldbook":"1"},body:"{}"});
 if(!r.ok)throw Error("Report generation failed.");
 const a=document.createElement("a");a.href=URL.createObjectURL(await r.blob());a.download="case-"+cid+"."+format;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}
$("download").onclick=()=>report("json");
$("print").onclick=()=>report("pdf");
window.onunhandledrejection=e=>{$("status").textContent=e.reason.message};
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>choose(b.dataset.mode));
initResearch();choose("search");list();



