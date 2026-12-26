"use strict";
const extraHints={
 capture:"Cite an article or public post. Paste the relevant text yourself. The URL is recorded without fetching it.",
 utility:"Convert or verify a value locally. External references open only when selected.",
 media:"Select Play to contact the broadcaster. Some legacy streams may have expired or require a regional player."
};
const presets={
 overview:["News","Wikipedia","Crossref","Documents"],
 News:["News"],Wikipedia:["Wikipedia"],Crossref:["Crossref"],Documents:["Documents"],Companies:["Companies"],
 Discussion:["Discussion"],Places:["Places"],Commons:["Commons"],Video:["Video"],Audio:["Audio"],Radio:["Radio"],
 Vehicle:["Vehicle"],Prices:["Prices"]
};
for(const name of ["Books","Bitcoin","YouTube","Station","Region","Country"])presets[name]=[name];
const labels={overview:"Topic overview · four sources",News:"Google News",Wikipedia:"Wikipedia",Crossref:"Crossref · research papers",Documents:"Internet Archive · documents",Companies:"GLEIF · legal entities",Discussion:"Hacker News · discussions",Places:"Open-Meteo · places",Commons:"Images · Commons / Internet Archive",Video:"Internet Archive · video",Audio:"Internet Archive · audio",Radio:"Radio Browser",Vehicle:"NHTSA · VIN decoder",Prices:"Coinbase · spot prices",Books:"Open Library · books",Bitcoin:"Mempool · Bitcoin address",YouTube:"YouTube · public video details",Station:"Radio Browser · exact station",Region:"Radio Browser · state",Country:"Radio Browser · country"};
Object.assign(labels,{Arquivo:"Arquivo.pt · versions and screenshots",VideoArchive:"Wayback · YouTube page",FirstSeen:"Blockchain.info · first BTC activity",OldComments:"PullPush · oldest comments",NewComments:"PullPush · newest comments",OldPosts:"PullPush · oldest posts",NewPosts:"PullPush · newest posts",Learn:"Microsoft Learn · documentation",Wayback:"Wayback · public page history",Channel:"YouTube · channel feed",Comments:"YouTube · comments (API key)",Regions:"YouTube · regions (API key)"});
for(const k of ["Learn","Wayback","Channel","Comments","Regions","Arquivo","FirstSeen","VideoArchive","OldComments","NewComments","OldPosts","NewPosts"])presets[k]=[k];
let archive={pages:[],media:[]},hasCarrier=false,hasReputation=false,controller;
function clearResearch(){
 controller?.abort();controller=null;$("results").replaceChildren();
}
function resetInputs(){
 stopPlayer();$("analysis").reset();iti.setNumber("");phonePreview();applyPreset();stations();toolHint();signalHint();matchHint();$("destination").replaceChildren();$("linkOptions").replaceChildren();activeRoute=null;$("routeInfo").hidden=true;if(mode==="launch"||mode==="publication")choose("search");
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
// Map widgets are constructed only for the expected provider and never come from stored evidence.
function zipPreview(parent,record){
 const {widget,tile}=record;
 delete record.widget;
 delete record.tile;
 if(tile&&record.kind==="WaybackImagery"&&tile.length<334000&&/^[A-Za-z0-9+/]+=*$/.test(tile)){
   const img=add(parent,"img","");
   img.alt="Esri World Imagery archive tile";img.width=256;img.height=256;
   img.style.maxWidth="100%";img.src="data:image/jpeg;base64,"+tile;
 }
 if(!widget||!/^ZipMap\d+$/.test(record.kind))return;
 const url=new URL(widget),n=Number(record.kind.slice(6));
 const expected=n===22?"https://yandex.com/map-widget/v1/":n===10||n===11?
     "https://www.bing.com/maps/embed":"https://www.google.com/maps";
 if(url.origin+url.pathname!==expected||url.username||url.password)return;
 const frame=add(parent,"iframe","");
 frame.title=record.title;frame.width="100%";frame.height="380";
 frame.referrerPolicy="no-referrer";
 frame.setAttribute("sandbox","allow-scripts allow-same-origin allow-popups");
 frame.src=url.href;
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
 $("search").placeholder=({Arquivo:"https://example.org/article",FirstSeen:"Bitcoin mainnet address",VideoArchive:"YouTube video ID or URL",Wayback:"https://example.org/article",Channel:"UC… public channel ID",Comments:"YouTube video ID or URL",Regions:"YouTube video ID or URL",Vehicle:"17-character VIN",Prices:"BTC-USD",Companies:"Legal entity name",Places:"City or locality",Radio:"Station name",Station:"Exact name",Country:"Country",Region:"State",Bitcoin:"Bitcoin mainnet address",YouTube:"Public YouTube URL"})[ids[0]]||"Topic, title or keywords";
 $("stampLabel").hidden=!ids.includes("Wayback")&&!ids.includes("VideoArchive");
 $("commentLabel").hidden=!ids.includes("Comments");
 $("keyHelp").hidden=!ids.some(x=>["Comments","Regions"].includes(x));
 updateSourceHints(ids);
 const root=$("manual");root.replaceChildren();
 if(ids.some(x=>x in insideSources))return;
 if(ids.includes("Commons")){
   webLink(root,"https://lens.google.com/","Google Lens ↗");
   webLink(root,"https://tineye.com/","TinEye ↗");
 }
 const q=$("search").value.trim();
 if(q&&!ids.some(x=>["Vehicle","Prices","YouTube","Bitcoin","Arquivo","FirstSeen","VideoArchive","Wayback","Channel","Comments","Regions"].includes(x))){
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
 $("providers").onchange=()=>{
    for(const previous of $("providers").querySelectorAll("input[hidden]"))previous.checked=false;
    activeRoute=null;$("routeInfo").hidden=true;$("preset").value="custom";recipients()};
 $("preset").onchange=()=>{activeRoute=null;$("routeInfo").hidden=true;applyPreset()};$("search").oninput=recipients;
 $("broadcast").onchange=()=>{stopPlayer();$("broadcastSection").value="";stations()};$("media").oninput=stations;
 $("tool").onchange=()=>{activeRoute=null;$("routeInfo").hidden=true;toolHint()};
 $("catalogButton").onclick=()=>{
    $("directory").hidden=!$("directory").hidden;
    if(!$("directory").hidden){
      directoryView(!$("formIndex").hidden);
      if(archive.forms?.some(x=>x.verified_at))refreshOriginalChecks();
    }
 };
 $("catalogFilter").oninput=categories;
 $("cancel").addEventListener("click",()=>controller?.abort());
 applyPreset();
 api("collection").then(x=>{archive=x;initForms();categories();stations();renderLive()});
 api("sources").then(x=>{hasCarrier=x.twilio;hasReputation=x.telnyx;providerFlags(x)});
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
     if(page.mode==="media"){$("broadcast").value=page.option;$("broadcastSection").value=archive.portable?"6":"";stations()}
     if(page.mode==="capture")$("platform").value=page.option;
     if(page.mode==="utility"){$("tool").value=page.option;toolHint()}
     if(page.mode==="entities")$("entities").value=page.option+" ";
     $("workspace").scrollIntoView({block:"start"});
   };
 }
}
function stations(){
 const box=$("stations");box.replaceChildren();
 $("broadcastSection").hidden=$("broadcast").value!=="Radio";
 const receiver=$("broadcast").value==="Radio"&&$("broadcastSection").value==="6";
 $("media").hidden=receiver;
 if(receiver){radioTuner(box);return}
 const q=$("media").value.toLowerCase();
 const found=archive.media.filter(x=>x.group===$("broadcast").value&&(x.group==="Video"||!$("broadcastSection").value||x.section===Number($("broadcastSection").value))&&x.title.toLowerCase().includes(q));
 add(box,"small",found.length+" references");
 for(const x of found){
   const a=add(box,"article","");add(a,"b",x.title);add(a,"p",new URL(x.url).hostname);
   if(x.url.startsWith("https://"))webLink(a,x.url,"Open stream or directory ↗");
   else add(a,"span","HTTP only");
   const btn=add(a,"button","Review");btn.type="button";btn.onclick=()=>{$("record").reset();show({kind:x.group+" reference",title:x.title,URLs:[x.url],origin:"Research Library · unverified link"},x.url)};
   if(x.url.startsWith("https://")&&(x.url.includes(".m3u8")||x.url.startsWith("https://www.youtube.com/watch"))){
    const play=add(a,"button","Play");play.type="button";play.onclick=()=>playStation(x)
   }
 }
}
async function discover(q,token){
 const providers=chosen();
 if(!providers.length||providers.length>5||q.trim().length<2)throw Error("Enter a topic and choose 1–5 providers.");
 approveSources(providers);
 const box=$("results");
 const abort=new AbortController();controller=abort;$("cancel").hidden=false;
 let done=0,count=0,failed=0;
 const tally=()=>{$("status").textContent=done+" / "+providers.length+" sources checked · "+count+" results"+(failed?" · "+failed+" unavailable":"")};
 tally();
 await Promise.all(providers.map(async provider=>{
  const group=add(box,"details","");group.open=true;
  const heading=add(group,"summary",labels[provider]+" · searching…");
  try{
   const resp=await fetch("/api/discover",{method:"POST",headers:{"X-Fieldbook":"1","Content-Type":"application/json"},body:JSON.stringify({providers:[provider],text:q,stamp:["Wayback","VideoArchive"].includes(provider)?$("archiveStamp").value:"",confirmed:Boolean(availability.original_keys?.[provider]||availability.zip_cards?.[provider])||["SpyFu","SharedCount","Moz"].includes(provider)&&availability[provider.toLowerCase()]!==false,term:provider==="Comments"?$("commentTerm").value:provider==="Publisher"?$("publisherTopic").value:""}),signal:abort.signal});
   if(!resp.ok)throw Error("Check input or try again later.");
   const [part]=await resp.json();
   if(token!==seq)return;
   if(part.check_updated)refreshOriginalChecks();
   if(part.check_updated===false)add(group,"small","The local availability check could not be saved.");
   heading.textContent=labels[provider]+" · "+part.rows.length;
   if(["OldComments","NewComments","OldPosts","NewPosts"].includes(provider)&&!part.rows.length){
     const target="https://www.reddit.com/search/?type="+(provider.endsWith("Comments")?"comments":"posts")+"&q="+encodeURIComponent(q);
     webLink(group,target,"Try Reddit topic search ↗");
   }
   if(part.error){failed++;add(group,"p",part.error)}
   if(!part.rows.length&&!part.error)add(group,"p","No matches.");
   count+=part.rows.length;
   for(const row of part.rows){
      if(row.kind==="ProtonKey"&&row.public_key){
         // Only metadata and digest enter the case. Drop the transient bytes on reset.
         publicKeys.set(row,row.public_key);delete row.public_key;
      }
      if(activeRoute)row.form_reference=activeRoute.page+" / "+activeRoute.number+" / "+activeRoute.label;
      const a=add(group,"article","");add(a,"b",row.title);add(a,"p",row.summary);
      if(row.provider_note)add(a,"small",row.provider_note);
      if(row.kind==="Prices"&&row.rate){
        if(row.base==="BTC"&&row.currency==="USD")conversionWidget(a,row);
        else{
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
      }
      zipPreview(a,row);insideDetails(a,row);
      webLink(a,row.url,"Open source ↗");
      if(row.screenshot)webLink(a,row.screenshot,"Archived screenshot ↗");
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
 for(const [label,kind] of [["Check complaints","complaints"],["Analyze call history","calls"],["Search contacts","phone"]]){
   add(box,"button",label).onclick=()=>openSignals(kind,number);
 }
 phoneOptions(box,data,number);
 const local=add(box,"button","Match in my CSV or JSON");
 local.onclick=()=>{choose("records");$("recordType").value="Phone";$("records").value=number;$("recordField").value="";$("recordFile").focus()};
 const label=add(box,"label","Case assessment");
 const sel=add(label,"select","");
 for(const v of ["Unassessed","Reported spam","Verified by operator","Disputed"])sel.add(new Option(v));
 sel.onchange=()=>{data.operator_assessment=sel.value;box.querySelector("details pre").textContent=JSON.stringify(data,null,2)};
 add(box,"p",hasCarrier?"Optional Twilio line-type request. A charge may apply.":"Live line lookup is off. Twilio credentials are absent. Local metadata and case matches remain available.");
 if(hasReputation&&number.startsWith("+1")){
   const check=add(box,"button","Check enrolled US line reputation");
   check.onclick=async()=>{
    if(!confirm("Confirm this is a US local number already enrolled in your approved Telnyx enterprise. Request its reputation? Charges may apply."))return;
    check.disabled=true;
    try{
     const result=await api("reputation",{number,authorized:true});
     if(draft!==data)return;
     data.reputation=result;box.querySelector("details pre").textContent=JSON.stringify(data,null,2);add(box,"pre",JSON.stringify(result,null,2));check.textContent="Reputation received";
    }catch(e){add(box,"p",e.message);check.disabled=false}
   };
 }else add(box,"p","Enterprise reputation requires a configured Telnyx account and an enrolled US local number.");
 if(!hasCarrier)return;
 const btn=add(box,"button","Request live carrier data");
 btn.onclick=async()=>{
    if(!confirm("Send "+number+" to Twilio for a potentially billable line-type lookup? Continue only if authorized."))return;
    btn.disabled=true;
    try{
      const result=await api("carrier",{number,authorized:true});
      if(draft!==data)return;
      data.provider_result=result;box.querySelector("details pre").textContent=JSON.stringify(data,null,2);add(box,"pre",JSON.stringify(result,null,2));btn.textContent="Lookup complete";
    }catch(err){add(box,"p",err.message);btn.disabled=false}
 };
}
function toolHint(){
 $("utility").value="";
 $("otherText").value="";
 $("firstLabel").hidden=$("compareBox").hidden=$("tool").value!=="compare";
 if($("tool").value==="compare")comparisonSources();
 $("utility").placeholder=({compare:"Paste at least five words",btcAddress:"Mainnet Bitcoin address",coordinates:"31.5204, 74.3587",youtube:"YouTube video URL",currency:"0.005",hash:"Text to hash",decode:"Base64 text"})[$("tool").value];
}
async function digest(alg,buffer){
 const bytes=new Uint8Array(await crypto.subtle.digest(alg,buffer));
 return Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join("");
}
async function utility(raw,token){
 const v=raw.trim(),tool=$("tool").value;let result;
 if(tool==="compare")result=await comparePassages(raw,$("otherText").value);
 else if(tool==="btcAddress"){result=await api("check-address",{address:v})}
 else if(tool==="coordinates"){
   const parts=v.split(/[,\s]+/).map(Number);
   if(!/^[+-]?\d+(?:\.\d+)?(?:\s*,\s*|\s+)[+-]?\d+(?:\.\d+)?$/.test(v)||parts.length!==2||Math.abs(parts[0])>90||Math.abs(parts[1])>180)throw Error("Use decimal latitude and longitude within ±90 and ±180.");
   const [a,b]=parts;
   const dms=(x,side)=>{const t=Math.round(Math.abs(x)*360000);return Math.floor(t/360000)+"° "+Math.floor(t/6000)%60+"′ "+((t%6000)/100).toFixed(2)+"″ "+side};
   result={kind:"Coordinates",coordinates:a+", "+b,DMS:dms(a,a<0?"S":"N")+" "+dms(b,b<0?"W":"E"),URLs:["https://www.openstreetmap.org/?mlat="+a+"&mlon="+b,"https://www.google.com/maps/search/?api=1&query="+a+","+b,"https://www.bing.com/maps?cp="+a+"~"+b+"&lvl=17&style=a","https://maps.apple.com/?ll="+a+","+b,"https://zoom.earth/maps/satellite/#view="+a+","+b+",12z"]};
 }else if(tool==="youtube"){
   const id=youtubeKey(v);
   if(!id||!/^[-\w]{11}$/.test(id))throw Error("Use a valid YouTube URL.");
   const watch="https://www.youtube.com/watch?v="+id,embed="https://www.youtube.com/embed/"+id;
   const frames=["maxresdefault","1","2","3","hqdefault"].map(x=>"https://i.ytimg.com/vi/"+id+"/"+x+".jpg");
   const first=activeRoute?.page==="Videos"?[embed,...frames][activeRoute.number-2]:watch;
   result={kind:"Video reference",video_id:id,URLs:[...new Set([first,watch,embed,...frames])],title:activeRoute?.label||"Video and thumbnails"};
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
