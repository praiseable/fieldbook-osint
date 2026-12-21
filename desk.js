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
const hints={text:"Extract dates, URLs, email addresses and DOIs locally. Saves a 3,500-character excerpt.",file:"Up to 10 MiB. Hash any file, read saved HTML, inspect photo metadata or extract text from the first 8 PDF pages. Originals stay outside the database.",phone:"Check format locally. Enter a two-letter country code for national numbers. This cannot identify a subscriber.",search:"Search research publications. Only your search term goes to Crossref. Opening a DOI visits the publisher."};
function reset(){
 seq++;draft=null;$("record").hidden=true;$("record").reset();$("preview").replaceChildren();$("status").textContent="";$("go").disabled=false;
}
function choose(m){
 reset();mode=m;
 for(const key of [...Object.keys(hints),"region"])$(key).hidden=key!==m&&!(m==="phone"&&key==="region");
 for(const b of document.querySelectorAll("nav button"))b.classList.toggle("active",b.dataset.mode===m);
 $("hint").textContent=hints[m];$("go").textContent=m==="search"?"Search Crossref":"Analyze";
}
function show(data,src){
 draft=data;$("preview").replaceChildren();add($("preview"),"pre",JSON.stringify(data,null,2));$("record").hidden=false;$("source").value=src;
}
$("analysis").oninput=reset;
$("analysis").onsubmit=async e=>{
 e.preventDefault();reset();const token=seq;
 const value=mode==="file"?$("file").files[0]:$(mode).value;
 if(!value||value.size>10485760){$("status").textContent="Enter a value or choose a file up to 10 MiB.";return}
 $("go").disabled=true;$("status").textContent="Working…";
 try{
 const result=await api(mode==="file"?"file":mode==="search"?"search":"analyze",mode==="file"?value:{mode,text:value,region:$("region").value});
 if(token!==seq)return;
 $("status").textContent="";
 if(mode!=="search")show(result,result.metadata?.canonical||result.metadata?.["og:url"]||value.name||"");
 else{
 if(!result.length)$("status").textContent="No matching publications.";
 for(const row of result){
 const a=add($("preview"),"article","");add(a,"b",row.title);add(a,"p",row.publisher+" · "+row.published.flat().join("-"));
 const link=add(a,"a","Open DOI ↗");link.href=row.DOI;link.target="_blank";link.rel="noopener noreferrer";
 add(a,"div","");add(a,"button","Review source").onclick=()=>show(row,row.DOI);
 }
 }
 }catch(err){if(token===seq)$("status").textContent=err.message}
 finally{if(token===seq)$("go").disabled=false}
};
function render(){
 $("stats").textContent=items.length+" saved records  ·  Local SQLite database";
 const log=$("log"),links=$("links");log.replaceChildren();links.replaceChildren();
 const refs=new Map();
 for(const x of items){
 const d=x.data;
 for(const ref of new Set([d["SHA-256"],...(d.URLs||[]),...(d.DOIs||[]),d.DOI?.replace("https://doi.org/","")].filter(Boolean))){
 if(!refs.has(ref))refs.set(ref,[]);refs.get(ref).push("#"+x.id);
 }
 }
 for(const [key,ids] of refs)if(ids.length>1)add(links,"p","Shared reference "+ids.join(", ")+" · "+key);
 for(const x of items.filter(x=>JSON.stringify(x).toLowerCase().includes($("filter").value.toLowerCase()))){
 const a=add(log,"article","");add(a,"small","#"+x.id+" · "+x.data.kind);add(a,"div",x.created);add(a,"b",x.source);add(a,"p",x.note);
 const det=add(a,"details","");add(det,"summary","View findings");add(det,"pre",JSON.stringify(x.data,null,2));
 add(a,"button","Delete record").onclick=async()=>{if(confirm("Permanently delete record #"+x.id+"?")){await api("item/"+x.id,undefined,"DELETE");await refresh()}};
 }
 if(!log.children.length)add(log,"p",items.length?"No matching records.":"No records yet. Analyze a source and save your findings here.");
}
async function refresh(){
 const id=++loadID;items=[];$("title").textContent=$("cases").selectedOptions[0].textContent;render();
 const data=await api("items/"+$("cases").value);if(id===loadID){items=data;render()}
}
async function list(id){
 const all=await api("cases");$("cases").replaceChildren(...all.map(x=>new Option(x.name,x.id)));if(id)$("cases").value=id;await refresh();
}
$("record").onsubmit=async e=>{
 e.preventDefault();const button=e.submitter;button.disabled=true;const token=seq;
 try{await api("items/"+$("cases").value,{source:$("source").value,note:$("note").value,data:draft});
 if(token===seq){reset();$("analysis").reset();$("status").textContent="Record saved."}await refresh()}
 finally{button.disabled=false}
};
$("create").onclick=async()=>{const name=prompt("New case name");if(name?.trim()){await list(await api("cases",{name}));reset();$("analysis").reset()}};
$("cases").onchange=()=>{reset();$("analysis").reset();$("filter").value="";refresh()};
$("filter").oninput=render;
$("download").onclick=()=>{
 const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([JSON.stringify({case:$("title").textContent,exported:new Date(),items},null,2)],{type:"application/json"}));a.download="case-"+$("cases").value+".json";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
};
$("print").onclick=()=>{$("filter").value="";render();document.querySelectorAll("details").forEach(x=>x.open=true);window.print()};
window.onunhandledrejection=e=>{$("status").textContent=e.reason.message};
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>choose(b.dataset.mode));
choose(mode);list();

