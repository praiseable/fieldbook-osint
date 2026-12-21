"use strict";
const extraHints={
 capture:"Cite an article or public post. Paste the relevant text yourself. The URL is recorded without fetching it.",
 utility:"Convert or verify a value offline. External references open only when selected.",
 media:"Original broadcast references from tools.zip. Links may have expired. No streams start automatically. HTTP-only links are listed without playback."
};
const presets={
 overview:["News","Wikipedia","Crossref","Documents"],
 News:["News"],Wikipedia:["Wikipedia"],Crossref:["Crossref"],Documents:["Documents"],Companies:["Companies"],
 Discussion:["Discussion"],Places:["Places"],Commons:["Commons"],Video:["Video"],Audio:["Audio"],Radio:["Radio"],
 Vehicle:["Vehicle"],Prices:["Prices"]
};
const labels={overview:"Topic overview · four sources",News:"Google News",Wikipedia:"Wikipedia",Crossref:"Crossref · research papers",Documents:"Internet Archive · documents",Companies:"GLEIF · legal entities",Discussion:"Hacker News · discussions",Places:"Open-Meteo · places",Commons:"Images · Commons / Internet Archive",Video:"Internet Archive · video",Audio:"Internet Archive · audio",Radio:"Radio Browser",Vehicle:"NHTSA · VIN decoder",Prices:"Coinbase · spot prices"};
let archive={pages:[],media:[]},hasCarrier=false,controller;
function clearResearch(){
 controller?.abort();controller=null;$("results").replaceChildren();
}
function resetInputs(){
 $("analysis").reset();iti.setNumber("");phonePreview();applyPreset();stations();toolHint();
}
function domainLabel(url){
 try{return new URL(url).hostname}catch{return "source"}
}
function webLink(root,url,label){
 try{
  const u=new URL(url);
  if(u.protocol!=="https:"||u.username||u.password)return;
  const a=add(root,"a",label);a.href=u.href;a.target="_blank";a.rel="noreferrer noopener";a.title=u.hostname;
 }catch{}
}
function chosen(){
 return [...$("providers").querySelectorAll(":checked")].map(c=>c.value);
}
function applyPreset(){
 const ids=presets[$("preset").value]||[];
 for(const c of $("providers").querySelectorAll("input"))c.checked=ids.includes(c.value);
 recipients();
}
function recipients(){
 const ids=chosen();
 $("recipients").textContent=ids.length?"Sending to "+ids.map(k=>labels[k].split(" ·")[0]).join(", "):"Choose one to five providers.";
 $("search").placeholder=({Vehicle:"17-character VIN",Prices:"BTC-USD",Companies:"Legal entity name",Places:"City or locality",Radio:"Station name"})[ids[0]]||"Topic, title or keywords";
 const root=$("manual");root.replaceChildren();
 if(ids.includes("Commons")){
   webLink(root,"https://lens.google.com/","Google Lens ↗");
   webLink(root,"https://tineye.com/","TinEye ↗");
 }
 const q=$("search").value.trim();
 if(q&&!ids.some(x=>["Vehicle","Prices"].includes(x))){
    webLink(root,"https://www.google.com/search?q="+encodeURIComponent(q),"Google ↗");
    webLink(root,"https://www.bing.com/search?q="+encodeURIComponent(q),"Bing ↗");
    const more=add(root,"details","");add(more,"summary","More external searches");
    const targets={
      "Google Scholar":"https://scholar.google.com/scholar?q=",
      "Google Patents":"https://patents.google.com/?q=",
      "DuckDuckGo":"https://duckduckgo.com/?q=",
      "Brave":"https://search.brave.com/search?q=",
      "Qwant":"https://www.qwant.com/?q=",
      "Yahoo":"https://search.yahoo.com/search?p=",
      "Bing News":"https://www.bing.com/news/search?q=",
      "Google Books":"https://books.google.com/books?q=",
      "CORE":"https://core.ac.uk/search?q=",
      "OpenCorporates":"https://opencorporates.com/companies?q=",
      "CourtListener":"https://www.courtlistener.com/?q=",
      "Flickr":"https://www.flickr.com/search/?text=",
      "Bing Images":"https://www.bing.com/images/search?q=",
      "YouTube":"https://www.youtube.com/results?search_query=",
      "Vimeo":"https://vimeo.com/search?q=",
      "Reddit":"https://www.reddit.com/search/?q=",
      "TV Archive":"https://archive.org/details/tv?q="
    };
    for(const [label,base] of Object.entries(targets))webLink(more,base+encodeURIComponent(q),label+" ↗");
    add(more,"p","Open a site to review its results. Use Web source to record a citation.");
 }
}
function initResearch(){
 for(const [key,label] of Object.entries(labels)){
   $("preset").add(new Option(label,key));
   if(key==="overview")continue;
   const wrap=add($("providers"),"label",""),box=add(wrap,"input","");
   box.type="checkbox";box.value=key;wrap.append(label);
 }
 $("preset").add(new Option("Custom selection","custom"));
 for(const platform of ["Article","Facebook","Instagram","LinkedIn","X / Twitter","Attribution","Other"])$("platform").add(new Option(platform));
 $("providers").onchange=()=>{$("preset").value="custom";recipients()};
 $("preset").onchange=applyPreset;$("search").oninput=recipients;
 $("broadcast").onchange=stations;$("media").oninput=stations;
 $("tool").onchange=toolHint;
 $("catalogButton").onclick=()=>{
    $("directory").hidden=!$("directory").hidden;
    if(!$("directory").hidden)$("catalogFilter").focus();
 };
 $("catalogFilter").oninput=categories;
 $("cancel").addEventListener("click",()=>controller?.abort());
 applyPreset();
 api("collection").then(x=>{archive=x;categories();stations()});
 api("sources").then(x=>hasCarrier=x.twilio);
}
function categories(){
 const box=$("categories");box.replaceChildren();
 const q=$("catalogFilter").value.toLowerCase();
 for(const page of archive.pages.filter(x=>(x.name+" "+x.detail).toLowerCase().includes(q))){
   const btn=add(box,"button","");add(btn,"b",page.name+" · "+page.forms);add(btn,"span",page.detail);
   if(!page.mode){btn.disabled=true;continue}
   btn.onclick=()=>{
     $("directory").hidden=true;choose(page.mode);
     if(page.mode==="search"){$("preset").value=page.option;applyPreset()}
     if(page.mode==="media"){$("broadcast").value=page.option;stations()}
     if(page.mode==="capture")$("platform").value=page.option;
     if(page.mode==="utility"){$("tool").value=page.option;toolHint()}
     if(page.mode==="entities"&&!$("entities").value)$("entities").value=page.option+" ";
     $("workspace").scrollIntoView({block:"start"});
   };
 }
}
function stations(){
 const box=$("stations");box.replaceChildren();
 const q=$("media").value.toLowerCase();
 const found=archive.media.filter(x=>x.group===$("broadcast").value&&x.title.toLowerCase().includes(q));
 add(box,"small",found.length+" references");
 for(const x of found){
   const a=add(box,"article","");add(a,"b",x.title);add(a,"p",new URL(x.url).hostname);
   if(x.url.startsWith("https://"))webLink(a,x.url,"Open stream or directory ↗");
   else add(a,"span","HTTP only");
   const btn=add(a,"button","Review");btn.type="button";btn.onclick=()=>{$("record").reset();show({kind:x.group+" reference",title:x.title,URLs:[x.url],origin:"tools.zip · unverified link"},x.url)};
 }
}
async function discover(q,token){
 const providers=chosen();
 if(!providers.length||providers.length>5||q.trim().length<2)throw Error("Enter a topic and choose 1–5 providers.");
 const box=$("results");
 const abort=new AbortController();controller=abort;$("cancel").hidden=false;
 let done=0,count=0,failed=0;
 const tally=()=>{$("status").textContent=done+" / "+providers.length+" sources checked · "+count+" results"+(failed?" · "+failed+" unavailable":"")};
 tally();
 await Promise.all(providers.map(async provider=>{
  const group=add(box,"details","");group.open=true;
  const heading=add(group,"summary",labels[provider]+" · searching…");
  try{
   const resp=await fetch("/api/discover",{method:"POST",headers:{"X-Fieldbook":"1","Content-Type":"application/json"},body:JSON.stringify({providers:[provider],text:q}),signal:abort.signal});
   if(!resp.ok)throw Error("Check input or try again later.");
   const [part]=await resp.json();
   if(token!==seq)return;
   heading.textContent=labels[provider]+" · "+part.rows.length;
   if(part.error){failed++;add(group,"p",part.error)}
   if(!part.rows.length&&!part.error)add(group,"p","No matches.");
   count+=part.rows.length;
   for(const row of part.rows){
      const a=add(group,"article","");add(a,"b",row.title);add(a,"p",row.summary);
      if(row.provider_note)add(a,"small",row.provider_note);
      if(row.kind==="Prices"&&row.rate){
        const label=add(a,"label","Amount in "+row.base);
        const amount=add(label,"input","");amount.type="number";amount.step="any";amount.min=0;
        const converted=add(a,"p","");
        amount.oninput=()=>{
          const qty=amount.valueAsNumber;
          converted.textContent=Number.isFinite(qty)&&qty>=0?(qty*Number(row.rate)).toLocaleString(undefined,{maximumFractionDigits:8})+" "+row.currency:"";
          if(converted.textContent)row.calculation=amount.value+" "+row.base+" = "+converted.textContent;
          else delete row.calculation;
        };
      }
      webLink(a,row.url,"Open source ↗");
      const review=add(a,"button","Review");
      review.onclick=()=>{ $("record").reset();show(row,row.url);$("preview").scrollIntoView({block:"nearest"}) };
      const save=add(a,"button","Save");
      save.onclick=async()=>{
        if(token!==seq)return;
        save.disabled=true;
        try{await api("items/"+$("cases").value,{source:row.url,note:"",data:row});
         save.textContent="Saved ✓";await refresh()}
        catch(err){save.disabled=false;throw err}
      };
   }
  }catch(e){if(token===seq){failed++;heading.textContent=provider+" · unavailable";add(group,"p",e.message)}}
  finally{if(token===seq){done++;tally()}}
 }));
 if(token===seq)controller=null;
}
async function captureSource(token){
 let u;
 try{u=new URL($("capture").value.trim())}catch{throw Error("Supply a complete HTTPS URL.")}
 if(u.protocol!=="https:"||u.username||u.password||u.href.length>1450)throw Error("Use a public HTTPS URL without credentials.");
 const text=$("quote").value.trim();
 if(!text)throw Error("Add a quote or description.");
 const r=await api("analyze",{mode:"text",text});
 if(token!==seq)return;
 show({...r,kind:$("platform").value,attribution:$("author").value.trim(),published:$("published").value,
    excerpt:text,URLs:[...new Set([u.href,...r.URLs])],origin:"Operator-supplied citation"},u.href);
}
function phoneEvidence(data){
 const box=$("preview"),number=data.analysis.entities[0].canonical;
 const hit=graph.nodes.find(n=>n.kind==="phone"&&n.label===number);
 add(box,"b",hit?"Previously recorded in "+hit.records.length+" case records":"No earlier match in this case");
 if(hit)for(const rid of hit.records){
   const x=items.find(x=>x.id===rid);
   if(x)add(box,"p","#"+rid+" · "+x.source+" "+(x.data.operator_assessment||"")+" "+x.note);
 }
 add(box,"p","Numbering-plan area and time zones are estimates. Carrier labels may predate number portability.");
 const label=add(box,"label","Case assessment");
 const sel=add(label,"select","");
 for(const v of ["Unassessed","Reported spam","Verified by operator","Disputed"])sel.add(new Option(v));
 sel.onchange=()=>{data.operator_assessment=sel.value};
 add(box,"p",hasCarrier?"Optional Twilio line-type request. A charge may apply.":"Live line lookup is off. Twilio credentials are absent. Local metadata and case matches remain available.");
 if(!hasCarrier)return;
 const btn=add(box,"button","Request live carrier data");
 btn.onclick=async()=>{
    if(!confirm("Send "+number+" to Twilio for a potentially billable line-type lookup? Continue only if authorized."))return;
    btn.disabled=true;
    try{
      const result=await api("carrier",{number,authorized:true});
      if(draft!==data)return;
      data.provider_result=result;add(box,"pre",JSON.stringify(result,null,2));btn.textContent="Lookup complete";
    }catch(err){add(box,"p",err.message);btn.disabled=false}
 };
}
function toolHint(){
 $("utility").value="";
 $("utility").placeholder=({coordinates:"31.5204, 74.3587",youtube:"YouTube video URL",currency:"0.005",hash:"Text to hash",decode:"Base64 text"})[$("tool").value];
}
async function digest(alg,buffer){
 const bytes=new Uint8Array(await crypto.subtle.digest(alg,buffer));
 return Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join("");
}
async function utility(raw,token){
 const v=raw.trim(),tool=$("tool").value;let result;
 if(tool==="coordinates"){
   const parts=v.split(/[,\s]+/).map(Number);
   if(!/^[+-]?\d+(?:\.\d+)?(?:\s*,\s*|\s+)[+-]?\d+(?:\.\d+)?$/.test(v)||parts.length!==2||Math.abs(parts[0])>90||Math.abs(parts[1])>180)throw Error("Use decimal latitude and longitude within ±90 and ±180.");
   const [a,b]=parts;
   const dms=(x,side)=>{const t=Math.round(Math.abs(x)*360000);return Math.floor(t/360000)+"° "+Math.floor(t/6000)%60+"′ "+((t%6000)/100).toFixed(2)+"″ "+side};
   result={kind:"Coordinates",coordinates:a+", "+b,DMS:dms(a,a<0?"S":"N")+" "+dms(b,b<0?"W":"E"),URLs:["https://www.openstreetmap.org/?mlat="+a+"&mlon="+b,"https://www.google.com/maps/search/?api=1&query="+a+","+b,"https://www.bing.com/maps?cp="+a+"~"+b+"&lvl=17&style=a","https://maps.apple.com/?ll="+a+","+b,"https://zoom.earth/maps/satellite/#view="+a+","+b+",12z"]};
 }else if(tool==="youtube"){
   const u=new URL(v),host=u.hostname.replace(/^www\./,"");
   const id=host==="youtu.be"?u.pathname.slice(1):["youtube.com","m.youtube.com"].includes(host)?u.searchParams.get("v")||u.pathname.match(/^\/(?:shorts|embed)\/([\w-]+)/)?.[1]:null;
   if(!id||!/^[-\w]{11}$/.test(id))throw Error("Use a valid YouTube URL.");
   result={kind:"Video reference",video_id:id,URLs:["https://www.youtube.com/watch?v="+id,...["hqdefault","1","2","3"].map(x=>"https://i.ytimg.com/vi/"+id+"/"+x+".jpg")]};
 }else if(tool==="currency"){
   if(!/^\d{1,12}(\.\d{1,8})?$/.test(v))throw Error("Use up to 8 decimal places.");
   const [whole,part=""]=v.split(".");
   result={kind:"Unit conversion",BTC:v,satoshis:String(BigInt(whole+part.padEnd(8,"0")))};
 }else if(tool==="hash"){
   const b=new TextEncoder().encode(raw);
   result={kind:"Text digests","SHA-256":await digest("SHA-256",b),"SHA-1":await digest("SHA-1",b),Base64:btoa(String.fromCharCode(...b))};
 }else result={kind:"Decoded text",text:new TextDecoder("utf-8",{fatal:true}).decode(Uint8Array.from(atob(v),c=>c.charCodeAt(0)))};
 if(token===seq)show(result,"Local calculation");
}
