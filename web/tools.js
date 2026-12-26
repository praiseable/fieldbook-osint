"use strict";
let activeRoute=null;
const broadcastGroups=["News","Remote","Directory · states","Directory · countries","Aviation · states","Aviation · countries","Rail · states","Rail · countries","Amateur · states","Amateur · countries","Marine · states","Marine · countries","Other · states","Other · countries"];
function initDesk(){
 initExpanded();initInside();
 for(const v of ["General","Phone","Facebook","Instagram","LinkedIn","X / Twitter","Community"])$("recordType").add(new Option(v));
 $("recordType").onchange=()=>{$("records").placeholder=$("recordType").value==="Phone"?"International number, e.g. +12025550123":"Term in the same record"};
 $("lockDesk").onclick=async()=>{
  const r=await fetch("/access/lock",{method:"POST",headers:{"X-Fieldbook":"1"},body:"{}"});
  if(r.ok)location.replace("/");
 };
 $("manage").onclick=()=>{
  $("casePanel").hidden=!$("casePanel").hidden;
  if(!$("casePanel").hidden)historyPanel();
 };
 $("backup").onclick=async()=>{
  $("backup").disabled=true;
  try{
   const r=await api("backup",{});
   $("backupStatus").textContent="Verified snapshot created in .fieldbook-backups / "+r.name;
  }catch(e){$("backupStatus").textContent=e.message}
  finally{$("backup").disabled=false}
 };
 $("broadcastSection").onchange=()=>{
   stopPlayer();
   if(activeRoute?.mode==="media"){activeRoute=null;$("routeInfo").hidden=true}
   stations();
 };
 for(const [i,v] of broadcastGroups.entries())$("broadcastSection").add(new Option(v,i+5));
 $("catTab").onclick=()=>directoryView(false);
 $("formsTab").onclick=()=>{
   if(["Unavailable","Provider"].includes($("formState").value))resetForms();
   directoryView(true);
 };
 $("providerTab").onclick=()=>{resetForms("Provider");directoryView(true)};
 $("pendingTab").onclick=()=>{resetForms("Unavailable");directoryView(true)};
 $("resetForms").onclick=()=>{resetForms();formRows()};
 $("entry").oninput=$("fromDate").onchange=$("toDate").onchange=destination;
 $("formQuery").oninput=$("formPage").onchange=formRows;
 $("formState").onchange=()=>{$("originalOutcome").value="";formRows()};
 $("exportCoverage").onclick=coverage;
}
function editNote(article,x){
 if(article.querySelector("textarea"))return;
 const editor=add(article,"div",""),note=add(editor,"textarea","");
 note.value=x.note;note.maxLength=8000;note.rows=4;note.focus();
 const save=add(editor,"button","Update note");
 save.onclick=async()=>{
  save.disabled=true;
  try{await api("item/"+x.id,{note:note.value,previous:x.note},"PATCH");await refresh()}
  catch(err){add(editor,"p",err.message);save.disabled=false}
 };
 add(editor,"button","Cancel").onclick=()=>editor.remove();
}
async function historyPanel(){
 const id=$("cases").value;
 $("trash").replaceChildren();$("events").replaceChildren();
 const h=await api("cases/"+id+"/history");
 if(id!==$("cases").value)return;
 for(const row of h.trash){
   const a=add($("trash"),"div","#"+row.id+" · "+row.source+" ");
   add(a,"button","Restore").onclick=async()=>{await api("item/"+row.id+"/restore",{});await refresh()};
 }
 if(!h.trash.length)add($("trash"),"p","Trash is empty.");
 for(const e of h.events)add($("events"),"div",e.at+"  ·  "+e.action.replaceAll("_"," ")+(e.record?"  #"+e.record:""));
}
function directoryView(forms){
 $("formIndex").hidden=!forms;
 $("categories").hidden=$("catalogFilter").hidden=forms;
 $("catalogHelp").hidden=forms;
 $("formsTab").classList.toggle("active",forms);
 $("pendingTab").classList.remove("active");
 $("providerTab").classList.remove("active");
 $("catTab").classList.toggle("active",!forms);
 if(forms)formRows();
}
const zipNames={
 Search:"Search Engines",Facebook:"Facebook",Twitter:"X (Twitter)",Instagram:"Instagram",LinkedIn:"LinkedIn",
 Communities:"Communities",Email:"Email Addresses",Username:"Usernames",Name:"Names",Address:"Addresses",
 Telephone:"Telephone Numbers",Location:"Maps",Documents:"Documents",Pastes:"Pastes",Images:"Images",
 Videos:"Videos",Domain:"Domains",IP:"IP Addresses",Business:"Business & Government",Vehicle:"Vehicles",
 Currencies:"Virtual Currencies",Breaches:"Data Breaches & Leaks",Radio:"Live Audio Streams",
 Video:"Live Video Streams",API:"APIs"
};
function resetForms(state=""){
 for(const box of $("scopeFilters").querySelectorAll('input[type="checkbox"]'))box.checked=false;
 $("formQuery").value=$("formPage").value=$("originalOutcome").value="";
 $("formState").value=state;
 $("zipHistory").open=false;
}
function initForms(){
 const pages=new Set(archive.forms.map(x=>x.page));
 for(const name of pages)if(!Object.hasOwn(zipNames,name))zipNames[name]=name;
 for(const [name,title] of [["","All pages"],...Object.entries(zipNames)]){
   if(archive.portable&&name&&!pages.has(name))continue;
   if(name&&pages.has(name))$("formPage").add(new Option(title,name));
   const button=add($("zipPages"),"button","");
   button.dataset.page=name;
   add(button,"span",title);add(button,"small","");
   button.onclick=()=>{
     if(name==="Pastes"&&!pages.has(name)){
       $("directory").hidden=true;choose("text");$("workspace").scrollIntoView({block:"start"});return;
     }
     $("formPage").value=name;formRows();
   };
 }
 updateStatusOptions();
 const params=new URLSearchParams(location.search);
 const requested=params.get("library")??params.get("tools");
 if(requested!==null){
   if(requested==="pending")resetForms("Unavailable");
   else if(requested==="providers")resetForms("Provider");
   else if(pages.has(requested))$("formPage").value=requested;
   $("directory").hidden=false;
   directoryView(true);
 }else formRows();
}
function zipSummary(filtered,rows,pg,pending){
 const counts=new Map();
 for(const x of filtered)counts.set(x.page,(counts.get(x.page)||0)+1);
 for(const button of $("zipPages").children){
   const name=button.dataset.page;
   button.setAttribute("aria-pressed",String(name===pg));
   button.querySelector("small").textContent=name==="Pastes"?"Local":name?counts.get(name)||0:filtered.length;
 }
 $("zipTitle").textContent=zipNames[pg]||"All pages";
 const provider=$("formState").value==="Provider";
 $("formsTab").classList.toggle("active",!pending&&!provider&&!$("formIndex").hidden);
 $("providerTab").classList.toggle("active",provider&&!$("formIndex").hidden);
 const explanation=$("zipExplanation");
 explanation.hidden=!pending&&!provider;
 if(pending){
   const unavailable=archive.forms.filter(x=>!x.mode);
   const links=unavailable.filter(x=>x.original==="Browser links").length;
   explanation.textContent="Of the "+unavailable.length+" unavailable forms, "+links+" opened external sites and "+(unavailable.length-links)+" used scripts. Select a reason to inspect individual forms. Excluded operations include credential searches, personal records and network probing.";
 }else if(provider){
   explanation.textContent="These forms use a provider inside Fieldbook. Select a form to see its input, source and any restrictions. Availability depends on the provider.";
 }
 $("pendingTab").classList.toggle("active",pending&&!$("formIndex").hidden);
 const reasons=$("pendingReasons");
 reasons.hidden=!pending;reasons.replaceChildren();
 if(pending){
   const groups=new Map();
   for(const x of archive.forms)if(!x.mode&&(!pg||x.page===pg))groups.set(x.outcome,(groups.get(x.outcome)||0)+1);
   for(const [reason,count] of [...groups].sort((a,b)=>b[1]-a[1])){
     const btn=add(reasons,"button",reason+" · "+count);
     btn.setAttribute("aria-pressed",String($("originalOutcome").value===reason));
     btn.onclick=()=>{
       const next=$("originalOutcome").value===reason?"":reason;
       resetForms("Unavailable");$("formPage").value=pg;$("originalOutcome").value=next;formRows();
     };
   }
 }
 const totals=new Map();
 for(const row of rows)totals.set(row.status,(totals.get(row.status)||0)+1);
 const message=[rows.length+" of "+archive.forms.length+" forms",...[...totals].map(([s,n])=>s+" "+n)];
 $("formCount").textContent=message.join(" · ");
}
function updateStatusOptions(){
 $("providerTab").textContent="In-app providers · "+archive.forms.filter(x=>x.status==="Provider").length;
 $("pendingTab").textContent="Unavailable now · "+archive.forms.filter(x=>!x.mode).length;
 const filter=$("formState"),current=filter.value;
 filter.length=1;
 for(const status of [...new Set(archive.forms.map(x=>x.status))].sort()){
   const count=archive.forms.filter(x=>x.status===status).length;
   filter.add(new Option(status+" · "+count,status));
 }
 filter.value=current;
}
// Keep ZIP inputs in this open page only. No bulk requests or persisted targets.
function zipInput(parent,x,button){
 const fields={topic:"entry",format:"entry",dates:"entry",maps:"entry",history:"entry",reverse:"entry",
   ledger:"entry",bundle:"entry",search:"search",radio:"search",publication:"publication",utility:"utility",
   evidence:"evidence",records:"records",signals:"signals",phone:"phone"};
 const field=fields[x.mode];
 if(!field||!$("formPage").value)return;
 const input=add(parent,"input","");
 input.type="text";input.autocomplete="off";input.spellcheck=false;
 input.maxLength=field==="phone"?26:Math.min($(field).maxLength>0?$(field).maxLength:160,500);
 const hint=availability.original_cards?.[x.option]?.[1]||{
   maps:"Latitude, longitude",phone:"International phone number"
 }[x.mode]||{phone:"International phone number",maps:"Latitude, longitude",name:"Full name",address:"Street, city and postal code"}[x.option]||
 x.controls.split(" / ")[0];
 input.placeholder=x.option==="Wayback"?"Public page URL":hint;
 input.setAttribute("aria-label",x.page+" "+x.number+" · "+x.label+" · "+input.placeholder);
 input.dataset.form=String(x.number);
 input.dataset.group=field==="phone"?"phone":x.mode==="maps"||x.page==="Location"&&x.mode==="search"?"maps":x.option==="Wayback"?"url":x.controls.split(" / ")[0].trim().toLowerCase();
 const use=()=>{
   const value=input.value.trim();
   route(x);
   if(value){
     if(field==="phone"){iti.setNumber(value);phonePreview()}
     else{
       $(field).value=value;
       if(field==="entry")destination();
       if(field==="search")recipients();
     }
   }
   buttonAction($("routeInfo"),"Back to "+zipNames[x.page],()=>{
     $("directory").hidden=false;
     $("directory").scrollIntoView({block:"start"});
     if(button.isConnected)button.focus({preventScroll:true});
   });
 };
 button.onclick=use;
 if(x.mode==="bundle"){
   input.dataset.group="shared";
   const group=["maps","phone"].includes(x.option)?x.option:x.controls.split(" / ")[0].trim().toLowerCase();
   const fill=add(parent,"button","Populate All");fill.type="button";fill.className="zipFill";
   const message=add(parent,"span","");message.setAttribute("role","status");
   fill.onclick=()=>{
     let count=0;
     for(const peer of $("formRows").querySelectorAll("input[data-group]")){
       if(peer.dataset.group!==group||input.value.length>peer.maxLength)continue;
       peer.value=input.value;count++;
     }
     message.textContent=count?(input.value?"Filled ":"Cleared ")+count+" matching fields on this page. Nothing sent.":"Use Shared input to choose an action for this value.";
   };
   input.onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();fill.click()}};
 }else input.onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();button.click()}};
}
function clearZipInputs(){
 for(const input of $("formRows").querySelectorAll("input[data-form]"))input.value="";
 for(const note of $("formRows").querySelectorAll('[role="status"]'))note.textContent="";
}
function formRows(){
 if(!archive.forms)return;
 const q=$("formQuery").value.toLowerCase().trim(),pg=$("formPage").value,s=$("formState").value;
 const scope=archive.forms.filter(x=>(!$("excludedBefore").checked||x.excluded_before)&&(!$("originalOutcome").value||x.outcome===$("originalOutcome").value)&&(!$("remainingOnly").checked||x.last_review==="Unavailable")&&
   (!$("relatedOnly").checked||x.related||x.alternative)&&(!$("reviewOnly").checked||x.review==="Unavailable")&&(!$("latestOnly").checked||x.baseline==="Unavailable")&&
   (!$("priorOnly").checked||x.previous==="Unavailable")&&(!$("insideOnly").checked||x.inside));
 const filtered=scope.filter(x=>(!s||s===x.status)&&
   [x.page,x.label,x.description,x.option,x.handler,x.controls,x.outcome,x.original_action,x.needed_key,x.original_task,x.related,x.alternative,availability.live_cards?.[x.related||x.alternative]?.[0]].join(" ").toLowerCase().includes(q));
 const rows=filtered.filter(x=>!pg||x.page===pg);
 zipSummary(filtered,rows,pg,s==="Unavailable");
 const root=$("formRows");root.replaceChildren();root.scrollTop=0;
 if(!rows.length)add(root,"p","No forms match these filters. Select another page or clear the filters.");
 for(const x of rows){
   const a=add(root,"article",""),copy=add(a,"div","");
   add(copy,"small",x.page+" · "+x.number+(archive.portable?"  /  Fieldbook":"  /  line "+x.line)+(x.live?"  /  live provider":x.baseline==="Unavailable"&&x.inside?"  /  new in-app result":""));
   add(copy,"b",x.label);
   if(x.original_task)add(copy,"small",x.original_task+" · "+x.outcome+(x.needed_key?" · "+x.needed_key:""));
   add(copy,"span",x.description);
   const details=add(copy,"details","");add(details,"summary","Original control");
   add(details,"small",[x.handler||"HTML",x.original,x.inputs+" input(s)",x.controls].filter(Boolean).join(" · "));
   const btn=add(a,x.mode?"button":"span",x.status+(x.mode?" →":""));
   if(x.mode){btn.onclick=()=>route(x);zipInput(copy,x,btn)}
   else if(x.fallback)buttonAction(copy,"Search this case",()=>openEvidence(x.fallback));
   if(x.original_action&&!x.mode){
      const key=x.original_action;
      const ready=availability.original_keys?.[key];
      const label=x.needed_key?(ready?"Check sender":"View key requirement"):"Retry original service";
      buttonAction(copy,label,()=>route({...x,mode:"search",option:key}));
   }
   if(x.related&&availability.live_cards?.[x.related]){
      const card=availability.live_cards[x.related];
      add(copy,"small",card[3]);
      buttonAction(copy,"Related live check · "+card[0],()=>selectLive(x.related,x));
   }
   if(x.alternative==="FCCAdvertiser"){
      buttonAction(copy,"Live alternative · FCC complaints",()=>{
        $("directory").hidden=true;choose("phone");iti.setCountry("us");iti.setNumber("");phonePreview();
        $("hint").textContent="Enter a US business number and analyze. Select Check advertised number to request FCC complaint counts. No ownership lookup.";
        $("phone").focus();
      });
   }
   if(x.alternative&&availability.live_cards?.[x.alternative]){
      const card=availability.live_cards[x.alternative];
      buttonAction(copy,"Live alternative · "+card[0],()=>selectLive(x.alternative,x));
   }
   if(!x.mode&&x.fallback)buttonAction(copy,"Local file alternative",()=>{$("directory").hidden=true;openSignals(x.fallback);$("workspace").scrollIntoView({block:"start"})});
 }
}
function coverage(){
 if(!archive.forms)return;
 const columns=["page","number","line","label","handler","original","inputs","controls","opens","previous","baseline","review","last_review","excluded_before","original_task","outcome","needed_key","original_action","original_note","verified_at","live","alternative","related","inside","status","description","mode","option","fallback"];
 const csv=[columns,...archive.forms.map(x=>columns.map(k=>x[k]))].map(r=>r.map(v=>'"'+String(v??"").replace(/^[=+@-]/,"\u2019$&").replace(/"/g,'""')+'"').join(",")).join("\r\n");
 const a=document.createElement("a");a.download="Fieldbook-coverage.csv";
 a.href=URL.createObjectURL(new Blob(["\ufeff",csv],{type:"text/csv"}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
}
// Form-specific sources reuse the existing selection and results controls.
function registerZipSource(x){
 const key=x.option;
 if(!key||Object.hasOwn(presets,key))return;
 const title=x.label+" · "+x.page+" "+x.number;
 labels[key]=insideSources[key]=title;
 presets[key]=[key];
 const option=new Option(title,key);
 option.hidden=true;
 $("preset").add(option);
 const box=add($("providers"),"input","");
 box.type="checkbox";box.hidden=true;box.value=key;
}
function route(x){
 const m=x.mode;
 const dest={reverse:"launch",format:"launch",history:"launch",bundle:"launch",radio:"search",convert:"search",topic:"launch",maps:"launch",dates:"launch",ledger:"launch",upload:"launch"}[m]||m;
 $("directory").hidden=true;if(dest==="signals")openSignals(x.option);else if(dest==="evidence")openEvidence(x.option);else choose(dest);
 activeRoute=x;
 $("routeInfo").hidden=false;
 $("routeInfo").textContent=x.page+" / "+x.label+" · "+x.description;
 if(dest==="publication")preparePublication(x);
 if(dest==="search"){
   if(m==="search")registerZipSource(x);
   $("archiveStamp").value=$("commentTerm").value=$("publisherTopic").value="";
   $("preset").value=m==="radio"?["Radio","Station","Region","Country"][Number(x.option)-1]:m==="convert"?"Prices":x.option;
   $("search").value=$("preset").value==="Prices"?"BTC-USD":"";
   applyPreset();
 }
 if(dest==="phone"&&x.option==="FCC")$("hint").textContent="Enter a US number. Analyze locally first, then select Check FCC reports to confirm the request.";
 if(dest==="media"){
   $("broadcast").value=x.option==="Video"?"Video":"Radio";
   $("media").value="";$("broadcastSection").value=x.option==="Video"?"":x.option==="KiwiSDR"?"6":x.option;stations();
 }
 if(dest==="records"){
  $("recordFile").value="";
  $("recordType").value=x.option;
  $("recordField").value="";
  $("recordField").placeholder="Select the field in your export for "+x.label;
  $("records").value="";
 }
 if(dest==="utility"){$("utility").value="";$("tool").value=x.option;toolHint()}
 if(dest==="launch"){
   $("launch").hidden=false;$("hint").textContent="Values stay local until you open the destination. Save the returned page using Web source.";
   $("entry").value="";$("entry").placeholder=m==="maps"?"31.5204, 74.3587":m==="ledger"?"Public address":"Topic or keywords";
   $("entry").hidden=$("launchLabel").hidden=m==="upload";
   $("range").hidden=m!=="dates";$("fromDate").value=$("toDate").value="";
   $("launchLabel").textContent=m==="maps"?"Latitude, longitude":m==="ledger"?"Public address":"Search term";
   launchHint(x);destination();
 }
 $("workspace").scrollIntoView({block:"start"});
}
function mapLink(option,v){
 const a=v.trim().split(/[ ,]+/);
 if(a.length!==2||a.some(s=>!/^[-+]?\d+(?:\.\d+)?$/.test(s))||Math.abs(+a[0])>90||Math.abs(+a[1])>180)return null;
 const [lat,lon]=a.map(Number),pair=lat+","+lon,i=Number(option);
 if(i>=5&&i<=9)return "https://www.google.com/maps/@?api=1&map_action=pano&viewpoint="+pair+(i>5?"&heading="+(i-6)*90:"");
 if(i>=12&&i<=19)return "https://www.bing.com/maps?cp="+lat+"~"+lon+"&lvl=20&dir="+((i-12)%4)*90+(i<16?"&sty=o&style=o":"&pi=0&style=x");
 const west=Math.max(-180,lon-.01),east=Math.min(180,lon+.01),north=Math.min(90,lat+.01),south=Math.max(-90,lat-.01);
 const links={
   3:"www.google.com/maps/search/?api=1&query="+pair,
   4:"www.google.com/maps/@?api=1&map_action=map&center="+pair+"&zoom=17&basemap=satellite",
   10:"www.bing.com/maps?cp="+lat+"~"+lon+"&lvl=16",
   11:"www.bing.com/maps?cp="+lat+"~"+lon+"&lvl=17&style=a",
   20:"zoom.earth/maps/satellite/#view="+pair+",12z",
   21:"wego.here.com/?map="+pair+",17,satellite",
   22:"yandex.com/maps/?ll="+lon+","+lat+"&z=17&l=sat",
   23:"maps.apple.com/?ll="+pair,
   24:"www.arcgis.com/home/webmap/viewer.html?center="+lon+","+lat+"&level=17&basemap=satellite",
   25:"www.mapillary.com/app/?lat="+lat+"&lng="+lon+"&z=17",
   26:"kartaview.org/map/@"+pair+",18z",
   27:"eos.com/landviewer/?lat="+lat+"&lng="+lon+"&z=11",
   28:"maps.apple.com/?q="+pair,
   29:"www.acrevalue.com/map/?lat="+lat+"&lng="+lon+"&zoom=17",
   30:"www.zillow.com/homes/for_sale/?searchQueryState="+encodeURIComponent(JSON.stringify({isMapVisible:true,mapBounds:{west,east,north,south}})),
   31:"www.trulia.com/for_sale/"+[south,north,west,east].join(",")+"_xy/",
   32:"www.realtor.com/realestateandhomes-search/?view=map&pos="+[north,west,south,east].join(",")
 };
 return links[i]?"https://"+links[i]:null;
}
function destination(){
 const x=activeRoute;if(!x)return;
 const box=$("destination");box.replaceChildren();
 const q=$("entry").value.trim();
 if(!q&&x.mode!=="upload")return;
 if(x.mode==="bundle"){bundle(x,q,box);return}
 const picture=x.mode==="reverse";
 if(picture&&!pictureLookup(x,q,box))return;
 let url=extraDestination(x,q);
 if(x.mode==="maps")url=mapLink(x.option,q);
 if(x.mode==="upload")url=x.url;
 if(x.mode==="dates"){
   const from=$("fromDate").value,to=$("toDate").value;
   if(!from||!to||from>to){add(box,"p","Select a valid date range.");return}
   url="https://www.google.com/search?q="+encodeURIComponent(q+" after:"+from+" before:"+to);
 }
 if(x.mode==="ledger"&&/^[a-zA-Z0-9:]{10,150}$/.test(q))url=x.url+encodeURIComponent(q);
 if(!picture&&!url){add(box,"p","Check the input format.");return}
 if(url)webLink(box,url,"Open "+new URL(url).hostname+" ↗");
 if(url&&x.mode!=="maps")buttonAction(box,"Review search reference",()=>show({kind:"Search reference",title:x.label,query:q,URLs:[url],summary:"Prepared search link. No external result has been verified."},url));
 const record=add(box,"button","Record a result");record.type="button";
 record.onclick=()=>{
   const origin={...x};choose("capture");activeRoute=origin;
   $("routeInfo").hidden=false;$("routeInfo").textContent="Source result · "+x.page+" / "+x.label;
   $("capture").value=$("quote").value=$("author").value=$("published").value="";$("platform").value="Article";$("capture").focus();
   $("hint").textContent="Paste the actual result URL and a supporting excerpt from "+x.label+".";
 };
 if(x.mode==="maps"){
   const pin=add(box,"button","Review map link");pin.type="button";
   pin.onclick=()=>show({kind:"Map reference",coordinates:q,URLs:[url],provider:x.label},url);
 }
}
function conversionWidget(a,row){
 if(row.base!=="BTC"||row.currency!=="USD")return;
 const units=add(a,"select","");
 const choices=["BTC → USD","USD → BTC","Satoshis → USD","USD → satoshis"];
 choices.forEach(v=>units.add(new Option(v)));
 if(activeRoute?.mode==="convert")units.selectedIndex=Number(activeRoute.option)-22;
 const val=add(a,"input","");val.type="number";val.min=0;val.placeholder="Amount";
 const out=add(a,"p","");
 units.onchange=val.oninput=()=>{
   const x=val.valueAsNumber,k=units.selectedIndex,p=Number(row.rate);
   const y=[x*p,x/p,x*p/1e8,x*1e8/p][k];
   delete row.conversion;
   if(!Number.isFinite(y)||x<0||(k===2&&!Number.isSafeInteger(x))){out.textContent="Enter a valid nonnegative amount.";return}
   row.conversion=choices[k]+" · "+val.value+" → "+y.toFixed(k===3?0:8);
   out.textContent=row.conversion;
 };
}
function stopPlayer(){
 $("player").replaceChildren();$("player").hidden=true;
}
function radioTuner(box){
 const card=add(box,"article","");
 add(card,"b","AM receiver · South Australia");
 const select=add(card,"select","");select.id="receiver";
 select.setAttribute("aria-label","Public receiver");
 const receivers=archive.receivers||[];
 receivers.forEach((r,i)=>select.add(new Option(r.label,String(i))));
 const frequency=add(card,"input","");frequency.id="frequencyKHz";
 frequency.type="number";frequency.min="1";frequency.max="30000";frequency.step="0.01";
 frequency.placeholder="Frequency in kHz, e.g. 10000";
 frequency.setAttribute("aria-label","AM frequency in kHz");
 add(card,"small","Tune connects to AREG over unencrypted HTTP. The receiver sees your IP and frequency. Use public broadcasts only. Do not enter personal details.");
 const tune=add(card,"button","Tune AM");tune.type="button";tune.disabled=!receivers.length;
 const status=add(card,"small","");status.setAttribute("role","status");
 const cancel=()=>{stopPlayer();status.textContent=""};
 select.onchange=cancel;frequency.oninput=cancel;
 frequency.onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();tune.click()}};
 tune.onclick=()=>{
   const receiver=receivers[select.selectedIndex], khz=frequency.valueAsNumber;
   if(!receiver||!Number.isFinite(khz)||!frequency.validity.valid){
     status.textContent="Enter 1 to 30,000 kHz with up to two decimal places.";return;
   }
   stopPlayer();
   const url=new URL("/",receiver.origin);
   url.searchParams.set("f",String(khz)+"am");
   const title=receiver.label+" · "+khz+" kHz AM";
   const requested=new Date().toISOString();
   const box=$("player");box.hidden=false;
   add(box,"b",title);
   const close=add(box,"button","Stop");close.type="button";close.onclick=cancel;
   const frame=add(box,"iframe","");frame.title=title;frame.className="receiver";
   frame.referrerPolicy="no-referrer";
   frame.setAttribute("sandbox","allow-scripts allow-same-origin");
   frame.setAttribute("allow","microphone 'none'; camera 'none'; geolocation 'none'; autoplay 'none'");
   frame.src=url.href;
   add(box,"small","Check the frequency in the receiver. If busy, press Stop and choose another receiver. Use the receiver’s start control for audio.");
   const review=add(box,"button","Review tuning request");review.type="button";
   review.onclick=()=>{
     $("record").reset();
     show({kind:"AM tuning request",title,summary:"Requested frequency only. Reception has not been confirmed.",
       metadata:{Receiver:receiver.label,"Frequency (kHz)":khz,Mode:"AM","Requested UTC":requested},URLs:["https://www.areg.org.au/remote-hf-rx"],
       form_reference:"Radio / 6 / AM receiver"},title);
   };
   box.scrollIntoView({block:"nearest"});
 };
}
function playStation(x){
 stopPlayer();
 const box=$("player");box.hidden=false;add(box,"b",x.title);
 const close=add(box,"button","Stop");close.type="button";close.onclick=stopPlayer;
 const iframe=add(box,"iframe","");iframe.title=x.title;iframe.allowFullscreen=true;
 const link=new URL(x.url),key=link.searchParams.get("v");
 iframe.src=link.hostname==="www.youtube.com"&&/^[\w-]{11}$/.test(key)?
    "https://www.youtube-nocookie.com/embed/"+key:"/player.html#"+archive.media.indexOf(x);
 box.scrollIntoView({block:"nearest"});
}
async function reviewPage(page,token){
 const file=$("recordFile").files[0],term=$("records").value.trim(),field=$("recordField").value.trim(),source=$("recordType").value;
 if(!file||file.size>4194304||(!term&&!field)){
   $("status").textContent="Choose a file up to 4 MiB and supply a search value.";return;
 }
 $("go").disabled=true;
 $("status").textContent="Searching this export…";
 const root=$("results");root.replaceChildren();
 try{
  const r=await fetch("/api/review-export",{method:"POST",body:file,headers:{
    "X-Fieldbook":"1","X-Fieldbook-Term":encodeURIComponent(term),"X-Fieldbook-Field":encodeURIComponent(field),
    "X-Fieldbook-Page":String(page),"X-Fieldbook-Source":encodeURIComponent(source)
  }});
  const data=await r.json();
  if(token!==seq)return;
  if(!r.ok)throw Error(data.detail||"Could not read the export.");
  $("status").textContent=data.total+" matches from "+data.scanned+" records · page "+page+" of "+Math.max(1,Math.ceil(data.total/10));
  if(page>1)add(root,"button","Previous").onclick=()=>reviewPage(page-1,token);
  if(data.total>page*10)add(root,"button","Next").onclick=()=>reviewPage(page+1,token);
  for(const x of data.rows){
   const a=add(root,"article","");add(a,"b",x.position);add(a,"p",x.excerpt.slice(0,230));
   add(a,"button","Review excerpt").onclick=async()=>{
      const d=await api("analyze",{mode:"text",text:x.excerpt});
      if(token!==seq)return;
      $("record").reset();
      show({...d,kind:source+" export",position:x.position,truncated:x.truncated,filename:file.name,"SHA-256":data.sha256,excerpt_sha256:d["SHA-256"]},file.name+" · "+x.position);
   };
  }
 }catch(e){if(token===seq)$("status").textContent=e.message}
 finally{if(token===seq)$("go").disabled=false}
}
