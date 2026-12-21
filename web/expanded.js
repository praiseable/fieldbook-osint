"use strict";
const checks={
 privacy:["Publication domain","Choose a saved HTML page. Checks static third-party includes and 1 × 1 images. No remote requests."],
 posts:["Period","Use type or post_type, including post, submission, thread, article, text or a media type."],
 engagement:["Period","Use numeric likes, comments, shares or views. Totals reflect all matching records."],
 activity:["Period","Use date, created_at or timestamp. Supply ISO dates for a daily activity timeline."],
 media:["Period","Use media_type such as video, photo, image, audio, reel or album."],
 feedback:["Period","Use a feedback or sentiment column with positive, neutral or negative values, or a 1–5 rating column."],
 registration:["Domain","RDAP domain JSON with ldhName and events. Only dates are extracted."],
 network:["IP address","RDAP network JSON with startAddress, endAddress and events or country."],
 verdict:["Domain","VirusTotal JSON report with data.id, data.type and data.attributes.last_analysis_stats."],
 country:["IP address","CSV columns network or ip, and country. The most specific matching range wins."],
 blocklist:["IP address","CSV columns network or ip. Optional columns are label and date."],
 redirect:["Short HTTPS URL","CSV columns short_url and destination. Only destination hostnames are displayed."],
 complaints:["Reported phone number","Company_Phone_Number, phone or number. Optional columns include Subject, Violation_Date and Recorded_Message_Or_Robocall. Results only cover the selected data."],
 calls:["Phone number","Use a phone or number column. Add date, direction and duration in seconds or HH:MM:SS to measure activity."],
 phone:["Phone number","Looks in phone, telephone, mobile and common contacts export columns."],
 email:["Email address","Use email, email address or mail."],
 name:["Full name","Use a name, full name, company or first name and last name columns."],
 username:["Exact username","Use username, handle, alias or screen name. A leading @ is optional."],
 address:["Street address","Use address, street or formatted address."],
 vehicle:["17-character VIN","Use VIN. Returns vehicle attributes from your inventory."],
 plate:["License plate","Use plate or license plate and an optional state column. Only vehicle attributes are returned."]
};
function providerFlags(x){
 availability=x;updateSourceHints(chosen());renderLive();if(archive.forms)formRows();
 $("sampleFTC").disabled=!x.ftc;
 $("sampleHelp").textContent=x.ftc?"Optional API sample of 50 reports across all numbers. Matching stays local.":"FTC_API_KEY is absent. Download a complaint file and select it above for a local check.";
 $("keyHelp").textContent=x.youtube?"Uses your configured YouTube API quota.":"YOUTUBE_API_KEY is absent. Use YouTube public video details or channel feed instead.";
}
function signalHint(){
 const kind=$("signalType").value;
 $("payloadLabel").textContent=kind==="privacy"?"Saved page · HTML":"Authorized file · CSV or JSON";
 $("signalFile").accept=kind==="privacy"?".html,.htm":".csv,.json";
 $("signalColumn").parentElement.hidden=["privacy","registration","network","verdict","country","blocklist","redirect"].includes(kind);
 $("signalLabel").textContent=checks[kind][0];
 $("regionLabel").hidden=!["calls","complaints","phone"].includes(kind);
 $("signals").placeholder=$("regionLabel").hidden?checks[kind][0]:"+1 202 555 0123";
 $("complaintLinks").hidden=kind!=="complaints";
 $("signalGuide").textContent=checks[kind][1];
 $("columnLabel").textContent=kind==="plate"?"Two-letter state filter":"Match column override";
 $("signalColumn").placeholder=kind==="plate"?"Optional, e.g. CA":"Automatic";
 if(checks[kind][0]==="Period"){
   $("signalColumn").parentElement.hidden=true;$("signals").placeholder="all, YYYY or YYYY-MM";
   $("signalGuide").textContent+=" Use all for the full export, or provide a year or month with a date column.";
 }
}
function openSignals(kind,query=""){
 choose("signals");$("signalType").value=kind;
 $("signalColumn").value="";$("signalFile").value="";
 $("signals").value=query||(checks[kind][0]==="Period"?"all":"");
 $("signalRegion").value=kind==="complaints"?"US":query.startsWith("+1")?"US":"PK";
 signalHint();$("signals").focus();
}
async function checkRecords(online,token){
 const query=$("signals").value.trim(),kind=$("signalType").value,file=$("signalFile").files[0];
 if(!query)throw Error("Enter the value to compare.");
 let data;
 if(online){
    data=await api("ftc",{number:query,authorized:true});
 }else{
    if(!file||!file.size||file.size>8388608)throw Error("Select a nonempty file in the indicated format, up to 8 MiB.");
    const resp=await fetch("/api/signals",{method:"POST",body:file,headers:{
       "X-Fieldbook":"1","X-Fieldbook-Mode":kind,"X-Fieldbook-Term":encodeURIComponent(query),
       "X-Fieldbook-Region":$("regionLabel").hidden?"PK":encodeURIComponent($("signalRegion").value.trim().toUpperCase()),
       "X-Fieldbook-Column":encodeURIComponent($("signalColumn").value.trim())
    }});
    if(resp.status===401){location.reload();return}
    data=await resp.json();
    if(!resp.ok)throw Error(data.detail||"File analysis failed.");
    data.filename=file.name;
 }
 if(seq!==token)return;
 show(data,online?data.URLs[0]:file.name);
 const days=Object.entries(data.date_counts);
 if(days.length){
   const history=add($("preview"),"details","");add(history,"summary","Activity by date · last "+days.length+" dated matches by day");
   const peak=Math.max(...days.map(x=>x[1]));
   for(const [d,n] of days.reverse()){
     const line=add(history,"div",d+"  ");
     const bar=add(line,"meter","");bar.min=0;bar.max=peak;bar.value=n;bar.setAttribute("aria-label",d);
     line.append("  "+n);
   }
 }
}
function youtubeKey(v){
 if(/^[\w-]{11}$/.test(v))return v;
 try{
   const u=new URL(v),h=u.hostname.replace(/^www\./,"");
   const id=h==="youtu.be"?u.pathname.slice(1):["youtube.com","m.youtube.com"].includes(h)?
     u.searchParams.get("v")||u.pathname.match(/^\/(?:shorts|embed|live)\/([\w-]+)/)?.[1]:null;
   if(id&&/^[\w-]{11}$/.test(id))return id;
 }catch{}
 return "";
}
function publicURL(v,allowHost=false){
 try{
   const url=new URL(allowHost&&!v.includes("://")?"https://"+v:v);
   if(!["https:","http:"].includes(url.protocol)||url.username||url.password||url.port||url.search||url.hash||
      !/^(?:[a-z0-9-]+\.)+[a-z]{2,63}$/.test(url.hostname)||/\.(?:local|test|invalid|internal|localhost|lan|onion|home)$/.test(url.hostname)||
      /[*\\\s]/.test(v))return null;
   return url.href;
 }catch{return null}
}
function pictureLookup(x,q,box){
 const thumb=x.page==="Videos"&&![28,29].includes(x.number);
 const id=thumb&&youtubeKey(q);
 const url=thumb?(id?"https://i.ytimg.com/vi/"+id+"/"+$("imageFrame").value+".jpg":""):publicURL(q);
 if(!url){add(box,"p",thumb?"Enter a video ID or YouTube link.":"Enter a public image URL without query strings or fragments.");return false}
 const arg=encodeURIComponent(url);
 const providers={
  "Google Images":"https://www.google.com/searchbyimage?image_url="+arg,
  "Google Lens":"https://lens.google.com/uploadbyurl?url="+arg,
  Bing:"https://www.bing.com/images/search?view=detailv2&iss=sbi&form=SBIIDP&sbisrc=UrlPaste&q=imgurl:"+arg,
  TinEye:"https://tineye.com/search?url="+arg,
  Yandex:"https://yandex.com/images/search?rpt=imageview&url="+arg,
  "Repost Sleuth":"https://www.repostsleuth.com/search?url="+arg,
  Reddit:"https://www.google.com/searchbyimage?image_url="+arg+"&q=site%3Areddit.com",
  Vimeo:"https://www.google.com/searchbyimage?image_url="+arg+"&q=site%3Avimeo.com"
 };
 if(thumb)webLink(box,url,"Review thumbnail ↗");
 for(const name of x.option==="all"?Object.keys(providers).slice(0,5):[x.option])webLink(box,providers[name],name+" ↗");
 add(box,"p","Opening a service sends it the image URL. Some providers require a manual upload.");
 return true;
}
function launchHint(x){
 const b=$("linkOptions");b.replaceChildren();
 let label="Topic or keywords",hint="Topic or keywords";
 if(x.mode==="maps"||x.option==="maps"){label="Latitude, longitude";hint="31.5204, 74.3587"}
 if(x.mode==="ledger"||x.option==="btc")label=hint="Public address";
 if(x.mode==="history"||x.mode==="bundle"&&x.page==="Domain"){label="Public page";hint="https://example.org/article"}
 if(x.mode==="bundle"&&checks[x.option])label=hint=checks[x.option][0];
 if(x.mode==="bundle"&&x.page==="IP")label=hint="IP address";
 if(x.mode==="reverse"){
    label=hint="Public image URL";
    if(x.page==="Videos"&&![28,29].includes(x.number)){
      label=hint="YouTube URL or video ID";
      const wrap=add(b,"label","Thumbnail"),select=add(wrap,"select","");select.id="imageFrame";
      ["Maximum resolution","Default","First","Middle","Last","High quality"].forEach((v,i)=>select.add(new Option(v,["maxresdefault","0","1","2","3","hqdefault"][i])));
      select.onchange=destination;
    }
 }
 if(x.page==="Address")label=hint="Street, city, state or postal code";
 if(x.page==="Business")label=hint="Company or case name";
 if(x.page==="Domain"&&x.mode==="topic"||x.page==="Communities"&&[13,14].includes(x.number))label=hint="Publication domain";
 if(x.mode==="format")label="Public document topic · "+x.option.toUpperCase();
 $("launchLabel").textContent=label;$("entry").placeholder=hint;
}
function extraDestination(x,q){
 if(x.mode==="topic"){
   if(x.page==="Domain"||x.page==="Communities"&&[13,14].includes(x.number)){
     const u=publicURL(q,true);if(!u)return null;q=new URL(u).hostname;
   }
   if(x.page==="Address"&&x.number===3)q=q.replace(/\s+/g,"-");
   const term=encodeURIComponent(q);
   return x.url.includes("{q}")?x.url.replace("{q}",term):x.url+term;
 }
 if(x.mode==="format"){
   const terms=x.option.split(" ").map(v=>"filetype:"+v).join(" OR ");
   return "https://www.google.com/search?"+(x.number===9?"tbm=isch&":"")+"q="+encodeURIComponent(q+" ("+terms+")");
 }
 if(x.mode==="history"){
   const u=publicURL(q,true);if(!u)return null;
   return {25:"https://archive.ph/"+u,27:"https://www.loc.gov/web-archives/?q="+encodeURIComponent(u),28:"https://arquivo.pt/textsearch?versionHistory="+encodeURIComponent(u)}[x.number];
 }
 return null;
}
function buttonAction(root,label,fn){
 const btn=add(root,"button",label);btn.type="button";btn.onclick=fn;
}
function bundle(x,q,box){
 const use=(name,fn)=>buttonAction(box,name,fn);
 if(x.option==="phone"){
    use("Phone analysis",()=>{choose("phone");iti.setNumber(q);phonePreview()});
    for(const k of ["phone","complaints","calls"])use($("signalType").querySelector('[value="'+k+'"]').textContent,()=>openSignals(k,q));
    return;
 }
 if(["ip","domain"].includes(x.option)){
    for(const k of x.option==="ip"?["network","country","blocklist"]:["registration","verdict"]){
       use($("signalType").querySelector('[value="'+k+'"]').textContent,()=>openSignals(k,q));
    }
 }
 if(["name","email","address","username"].includes(x.option))use("Search this case",()=>openEvidence(x.option,q));
 if(["email","ip","domain"].includes(x.option)){
    const page=x.option==="domain"&&publicURL(q,true);
    use("Validate locally",()=>{choose("entities");$("entities").value=x.option+" "+(page?new URL(page).hostname:q)});
 }
 if(checks[x.option])use("Match in local records",()=>openSignals(x.option,q));
 if(["name","username","email","ip"].includes(x.option)||["Facebook","Instagram","Twitter"].includes(x.page)){
    use("Search my export",()=>{choose("records");$("recordType").value=x.page==="Twitter"?"X / Twitter":["Facebook","Instagram"].includes(x.page)?x.page:"General";$("recordField").value="";$("records").value=q});
    if(["name","username","email","ip"].includes(x.option))return;
 }
 const seen=new Set();
 for(const f of archive.forms.filter(f=>f.page===x.page&&f.mode&&!["bundle","reverse","records","convert","signals","upload"].includes(f.mode))){
    if(x.page==="Currencies"&&f.number>14||x.page==="Location"&&!["maps","search"].includes(f.mode)||x.page==="Search"&&f.option==="Wayback"&&!publicURL(q,true))continue;
    const key=[f.mode,f.option,f.url].join("|");
    if(seen.has(key))continue;seen.add(key);
    const name=f.label+(f.mode==="topic"?" · "+domainLabel(f.url):"");
    use(name,()=>{
       route(f);
       if(mode==="launch"){$("entry").value=q;destination()}
       if(mode==="search"){$("search").value=f.option==="Prices"?"BTC-USD":q;recipients()}
       if(mode==="utility")$("utility").value=q;
       buttonAction($("routeInfo"),"Back to shared input",()=>{route(x);$("entry").value=q;destination()});
    });
 }
}
function initExpanded(){
 $("signalType").onchange=()=>{activeRoute=null;$("routeInfo").hidden=true;signalHint();$("signals").value=checks[$("signalType").value][0]==="Period"?"all":"";$("signalColumn").value="";$("signalRegion").value=$("signalType").value==="complaints"?"US":"PK"};
 $("sampleFTC").onclick=async()=>{
    if(!confirm("Request the latest 50 reports across all numbers from the FTC? Your phone number stays local."))return;
    reset();const token=seq;
    $("sampleFTC").disabled=true;$("status").textContent="Working…";
    try{await checkRecords(true,token)}catch(e){if(seq===token)$("status").textContent=e.message}
    finally{$("sampleFTC").disabled=false}
 };
 signalHint();
}

function comparisonSources(){
 for(const [which,field] of [["leftSource","utility"],["rightSource","otherText"]]){
   const sel=$(which);
   sel.replaceChildren(new Option("Paste text",""));
   for(const item of items){
     if(typeof item.data.excerpt==="string"&&item.data.excerpt.trim())
       sel.add(new Option("#"+item.id+" · "+item.source.slice(0,75),item.id));
   }
   sel.onchange=()=>{$(field).value=(items.find(x=>String(x.id)===sel.value)?.data.excerpt||"").slice(0,8000)};
   $(field).oninput=()=>{sel.value=""};
 }
}
async function comparePassages(left,right){
 const phrases=text=>{
   const words=text.normalize("NFKC").toLowerCase().match(/[\p{L}\p{N}\p{M}]+/gu)||[];
   if(words.length<5)throw Error("Enter at least five words in each passage.");
   const terms=new Set();
   for(let i=0;i<=words.length-5;i++)terms.add(words.slice(i,i+5).join(" "));
   return terms;
 };
 const a=phrases(left),b=phrases(right),shared=[...a].filter(x=>b.has(x));
 const ratio=(100*shared.length/(a.size+b.size-shared.length)).toFixed(1)+"%";
 const ids=[$("leftSource").value,$("rightSource").value];
 const hashes=await Promise.all([left,right].map(s=>digest("SHA-256",new TextEncoder().encode(s))));
 return {kind:"Text comparison",title:ratio+" phrase overlap",metadata:{"First passage":ids[0]?"Record #"+ids[0]:"Pasted text",
   "Second passage":ids[1]?"Record #"+ids[1]:"Pasted text","Shared phrases":shared.length,"Unique phrases across both":a.size+b.size-shared.length,
   "Example matches":shared.slice(0,3).join(" · ").slice(0,350)},
   summary:"Jaccard similarity of distinct five-word phrases. Shared wording does not establish authorship or copying.",
   input_sha256:hashes,record_ids:ids.filter(Boolean).map(Number)};
}
