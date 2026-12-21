"use strict";
let availability={};
const insideSources={
 HNAuthor:"Hacker News · published author",MastodonDirectory:"Mastodon · public directory",
 MastodonTag:"Mastodon · public hashtag",MoviesCollection:"Internet Archive · Movies",
 CommunityMovies:"Internet Archive · Community Video",
 ProtonKey:"Proton Mail · public encryption key",
 TikTokCreator:"TikTok · published creator card",
 TumblrBlog:"Tumblr · blog username",MediumStories:"Medium · published handle",
 YouTubeChannel:"YouTube · channel name",TelegramChannel:"Telegram · broadcast name",
 TelegramPreview:"Telegram · channel preview",EmailRep:"EmailRep · sender reputation",CleanTalk:"CleanTalk · sender spam check",
 TubeFeed:"YouTube · channel URL",MediumFeed:"Medium · publication articles",
 TumblrFeed:"Tumblr · blog posts",MastodonPost:"Mastodon · public post",
 HNStory:"Hacker News · story",FlickrPhoto:"Flickr · photo details",XPost:"X · public post",
 MailPolicy:"Google Public DNS · mail policy",
 WalletExplorer:"WalletExplorer · Bitcoin activity",PublicInvite:"Discord · public invite preview",
 AWSData:"AWS · public datasets",Committee:"OpenFEC · committee totals",
 DropCheck:"Spamhaus DROP · IP advisory",DomainWarnings:"CERT Polska · domain warnings",
 Incidents:"Have I Been Pwned · service incidents",
 Publisher:"Arquivo.pt · articles by publisher",
 Timeline:"Arquivo.pt · page timeline",
 ChannelSummary:"YouTube · channel summary",
 Moz:"Moz · page metrics (API key)",
 SharedCount:"SharedCount · engagement (API key)",
 SpyFu:"SpyFu · marketing estimates (API key)"
};
Object.assign(labels,insideSources);
for(const name of Object.keys(insideSources))presets[name]=[name];
function initInside(){
 $("originalOutcome").onchange=()=>{
    if($("originalOutcome").value){
       $("formQuery").value="";
       const live=$("originalOutcome").value==="Live",state=$("formState").value;
       if(state&&state!==(live?"Provider":"Unavailable"))$("formState").value="";
       $("relatedOnly").checked=$("insideOnly").checked=false;
    }
    formRows();
 };
 const snapshots=["excludedBefore","remainingOnly","reviewOnly","latestOnly","priorOnly"];
 $("capture").addEventListener("input",offerReader);
 $("analysis").addEventListener("reset",()=>{$("readerOffer").hidden=true});
 for(const id of [...snapshots,"insideOnly","relatedOnly"]){
   $(id).onchange=()=>{
     if(!["remainingOnly","excludedBefore"].includes(id)||!$(id).checked)$("originalOutcome").value="";
     if(id==="relatedOnly"&&$(id).checked)$("insideOnly").checked=false;
     if(id==="insideOnly"&&$(id).checked)$("relatedOnly").checked=false;
     if(snapshots.includes(id)&&$(id).checked){
       for(const other of snapshots)if(other!==id)$(other).checked=false;
       $("formQuery").value=$("formPage").value=$("formState").value="";
     }
     formRows();
   };
 }
 $("matchKind").onchange=()=>{activeRoute=null;$("routeInfo").hidden=true;matchHint()};
 matchHint();
}
function offerReader(){
 const box=$("readerOffer");box.replaceChildren();box.hidden=true;
 const q=$("capture").value.trim();
 let u;
 try{u=new URL(q)}catch{return}
 if(q.length>160||u.protocol!=="https:"||u.username||u.password||u.port||u.hash)return;
 const key=({"www.youtube.com":"TubeFeed","youtube.com":"TubeFeed","medium.com":"MediumFeed",
             "mastodon.social":"MastodonPost","www.flickr.com":"FlickrPhoto","x.com":"XPost",
             "news.ycombinator.com":"HNStory"})[u.hostname]||
             (/^[a-z0-9-]+\.tumblr\.com$/.test(u.hostname)?"TumblrFeed":"");
 if(!availability.readers?.includes(key))return;
 if(key==="TubeFeed"&&!/^\/(@|channel\/)/.test(u.pathname))return;
 if(key==="HNStory" ? !/^\?id=[0-9]+$/.test(u.search) : u.search)return;
 const card=availability.live_cards[key];
 box.hidden=false;
 buttonAction(box,"Prepare live read · "+card[0],()=>{selectLive(key);$("search").value=q});
 add(box,"small",card[3]+" Check the link before sending. Your notes stay here.");
}
function updateSourceHints(ids){
 $("publisherLabel").hidden=!ids.includes("Publisher");
 const guide=$("providerHelp");guide.hidden=true;guide.textContent="";
 const hints={
  Incidents:["Service name or domain, e.g. adobe.com","Downloads the public incident catalog and filters it here. Use a service name only. Results do not identify affected individuals."],
  Publisher:["Publication domain, e.g. nasa.gov","Enter a publisher and topic. Results include article excerpts from the archive."],
  Timeline:["https://example.org/article","Review up to 50 saved versions of a single public page."],
  ChannelSummary:["Public YouTube channel URL or UC ID","See recent videos and engagement in the public feed."],
  Moz:["Public article URL",availability.moz?"This uses your Moz quota.":"MOZ_ACCESS_ID and MOZ_SECRET_KEY are missing."],
  SharedCount:["Public article URL",availability.sharedcount?"This uses your account quota.":"SHAREDCOUNT_KEY is missing. No request will be sent."],
  SpyFu:["Public publisher domain",availability.spyfu?"This uses your account quota.":"SPYFU_API_KEY is missing. No request will be sent."]
 };
 const sample=$("sampleBox");sample.hidden=true;sample.replaceChildren();
 for(const name of ids){
   const card=availability.original_cards?.[name]||availability.live_cards?.[name]||availability.zip_cards?.[name];if(!card)continue;
   hints[name]=[card[1],card[3]];
   $("recipients").textContent=ids.length>1?"Select this source on its own.":availability.local_match.includes(name)?
     "Matching stays on this laptop. Fieldbook downloads a public catalog when needed.":"Sending this query only to "+card[0]+".";
   if(availability.original_key_names?.[name]){
     const ready=availability.original_keys[name];
     const info=ready?"Configured · provider quota may apply.":"Missing "+availability.original_key_names[name]+". No query will be sent.";
     hints[name]=[card[1],card[3]+" "+info];
     $("recipients").textContent=info;
   }
   if(ids.length===1&&card[2]){
     sample.hidden=false;
     buttonAction(sample,"Fill public example",()=>{reset();$("search").value=card[2];$("search").focus()});
     add(sample,"small",card[2]);
   }
 }
 if(ids.includes("Incidents"))$("recipients").textContent=ids.length>1?"Select the incident catalog on its own.":"The search term stays in Fieldbook.";
 for(const name of ids)if(hints[name]){
   guide.hidden=false;
   if(ids[0]===name)$("search").placeholder=hints[name][0];
   guide.textContent+=hints[name][1]+" ";
 }
}
function approveSources(ids){
 if(ids.length>1&&ids.some(n=>availability.live_cards?.[n]||availability.original_cards?.[n]||availability.zip_cards?.[n]))throw Error("Select this source on its own.");
 if(ids.includes("Incidents")&&ids.length>1)throw Error("Use the incident catalog on its own to keep your search term local.");
 if(ids.includes("Publisher")&&$("publisherTopic").value.trim().length<2)throw Error("Enter keywords for the publication search.");
 for(const name of ids)if(availability.original_key_names?.[name]){
   if(!availability.original_keys[name])throw Error(availability.original_key_names[name]+" is missing. No query sent.");
   if(!confirm(availability.original_cards[name][3]+" Confirm that you are authorized to check this message sender. Provider quota may apply."))throw Error("No query sent.");
 }
 for(const name of ids)if(availability.zip_cards?.[name]&&!confirm("Send this search to "+availability.zip_cards[name][0]+" using your provider account? Quota or charges may apply."))throw Error("No query sent.");
 const paid=ids.filter(n=>["SharedCount","SpyFu","Moz"].includes(n)&&availability[n.toLowerCase()]!==false);
 if(paid.length&&!confirm("Request estimates from "+paid.join(", ")+" using your provider quota? Charges may apply."))throw Error("No queries sent.");
}
// The ZIP audit stays immutable. A newly verified retry applies only to this open tab.
const pendingOriginals=new Map();
function recordOriginalCheck(part){
 const name=part.provider;
 if(!archive.forms||!availability.original_cards?.[name])return;
 const x=archive.forms.find(row=>row.original_action===name);
 if(!x||(!pendingOriginals.has(name)&&x.mode))return;
 const result=part.rows?.[0];
 if(!result||part.error||result.kind!==name||!result.retrieved){
   if(!pendingOriginals.has(name))return;
   Object.assign(x,pendingOriginals.get(name));
   delete x.verified_this_session;
   pendingOriginals.delete(name);
 }else{
   if(!pendingOriginals.has(name))pendingOriginals.set(name,{...x});
   const detail=availability.original_cards[name][3].split(" The connection previously")[0];
   const note=detail+" Verified in this tab at "+result.retrieved+".";
   Object.assign(x,{live:name,mode:"search",option:name,inside:true,outcome:"Live",status:"Provider",
       original_note:note,description:note,verified_this_session:result.retrieved});
 }
 updateStatusOptions();formRows();renderLive();
}
function creatorPreview(parent,data){
 // Never insert third-party HTML or share a case URL with the embedded page.
 const name=/^https:\/\/www\.tiktok\.com\/@([a-z0-9_][a-z0-9_.]{1,23})$/.exec(data.url)?.[1];
 if(!name||name.includes("..")||name.endsWith("."))return;
 const area=add(parent,"div","");area.className="creator-preview";
 const launch=add(area,"button","Load TikTok preview");launch.type="button";
 add(area,"small","Loads TikTok’s player in this browser. Only the creator card and citation are saved.");
 let frame=null;
 launch.onclick=()=>{
   if(frame){frame.remove();frame=null;launch.textContent="Load TikTok preview";return}
   frame=document.createElement("iframe");
   frame.title="TikTok public creator preview";
   frame.referrerPolicy="no-referrer";
   frame.setAttribute("sandbox","allow-scripts allow-same-origin");
   frame.setAttribute("allow","autoplay 'none'; microphone 'none'; camera 'none'; geolocation 'none'");
   frame.src="https://www.tiktok.com/embed/@"+name;
   area.append(frame);launch.textContent="Close TikTok preview";
 };
}
function insideDetails(parent,data){
 if(data.kind==="ProtonKey")publicKeyDetails(parent,data);
 if(data.kind==="TikTokCreator")creatorPreview(parent,data);
 if(availability.original_cards?.[data.kind]){
   add(parent,"small","Retrieved "+data.retrieved);
   if(data.entries?.length){
     const list=add(parent,"div","");list.className="inside-list";
     for(const item of data.entries){
       const block=add(list,"div","");add(block,"b",item.title);
       if(item.published)add(block,"small",item.published);
       webLink(block,item.url,"Source ↗");
     }
   }
 }
 if(availability.live_cards?.[data.kind]){
    const when=data.catalog?.downloaded||data.retrieved;
    add(parent,"small",(data.catalog?.reused?"Catalog reused · downloaded ":"Retrieved ")+when);
    if(data.activity?.length){
      const section=add(parent,"details","");section.open=true;
      add(section,"summary","Recent activity · net BTC per transaction");
      const list=add(section,"div","");list.className="inside-list";
      for(const entry of data.activity){
        const tr=add(list,"div","");
        add(tr,"b",(Number(entry.net_btc)>0?"+":"")+entry.net_btc+" BTC");
        add(tr,"small",entry.date+" · block "+entry.block);
      }
    }
    if(data.drilldown)buttonAction(parent,"View totals by cycle",()=>{
       const origin=activeRoute;selectLive("Committee",origin);
       $("search").value=data.drilldown;$("analysis").requestSubmit();
    });
 }
 if(data.kind==="Incidents")webLink(parent,"https://haveibeenpwned.com/","Source · Have I Been Pwned ↗");
 const rows=data.snapshots||data.videos;
 if(!rows?.length)return;
 const box=add(parent,"details","");box.open=true;
 add(box,"summary",rows.length+(data.videos?" recent videos":" archived captures"));
 const list=add(box,"div","");list.className="inside-list";
 for(const row of rows){
   const node=add(list,"div","");
   add(node,"b",row.title||row.time);
   add(node,"p",row.time?(row.digest?"Content digest · "+row.digest:"No digest provided"):
      [row.published,Number.isFinite(row.views)?row.views.toLocaleString()+" views":""].filter(Boolean).join(" · "));
   webLink(node,row.url,row.time?"View capture ↗":"Watch ↗");
 }
}
function phoneOptions(box,data,number){
 buttonAction(box,"Search case mentions",()=>openEvidence("phone",number));
 if(!number.startsWith("+1"))return;
 const buttons=[];
 for(const advertiser of [false,true]){
 const area=add(box,"article","");
 add(area,"b",advertiser?"US advertised number":"US unwanted calls");
 add(area,"p",advertiser?"Count complaints where the advertiser gave this number during the call. This sends the US number to the FCC.":"Count complaints where this number appeared on caller ID. This sends the US number to the FCC.");
 const ask=add(area,"button",advertiser?"Check advertised number":"Check FCC reports");buttons.push(ask);ask.type="button";
 const message=add(area,"p","");
 ask.onclick=async()=>{
   if(!confirm("Send "+number+" to the FCC to check "+(advertiser?"numbers given by advertisers":"caller ID reports")+"?"))return;
   buttons.forEach(b=>b.disabled=true);message.textContent="Checking FCC reports…";
   const save=$("record").querySelector("button");save.disabled=true;
   try{
     const result=await api("fcc",{number,authorized:true,advertiser});
     if(data!==draft)return;
     data[advertiser?"fcc_advertiser":"fcc"]=result;
     data.URLs=[...new Set([...(data.URLs||[]),...result.URLs])];
     message.textContent=result.summary;
     add(area,"small","Retrieved "+result.retrieved);
     const dl=add(area,"dl","");
     for(const [k,v] of Object.entries(result.metadata)){add(dl,"dt",k);add(dl,"dd",v)}
     webLink(area,result.URLs[0],"FCC dataset ↗");
     ask.textContent="Included in preview";
     box.querySelector("details pre").textContent=JSON.stringify(data,null,2);
   }catch(e){message.textContent=e.message;ask.disabled=false}
   finally{
     if(draft===data){
       save.disabled=false;
       buttons.forEach((b,i)=>b.disabled=Boolean(data[i?"fcc_advertiser":"fcc"]));
     }
   }
 };
 }
}
function openEvidence(type,value=""){
 $("directory").hidden=true;choose("evidence");$("matchKind").value=type;matchHint();
 $("evidence").value=value;$("evidence").focus();
 $("workspace").scrollIntoView({block:"start"});
}
function matchHint(){
 const type=$("matchKind").value;
 $("matchRegionLabel").hidden=type!=="phone";
 $("evidence").placeholder=type==="citations"?"Publication domain, e.g. example.org":type==="phone"?"+1 202 555 0123":"Enter an exact value";
}
async function findEvidence(page,token){
 const mode=$("matchKind").value,term=$("evidence").value.trim();
 const cid=$("cases").value;
 const result=await api("cases/"+cid+"/review",{mode,term,page,region:mode==="phone"?$("matchRegion").value.trim().toUpperCase():"PK"});
 if(token!==seq||cid!==$("cases").value)return;
 const root=$("results");root.replaceChildren();
 $("status").textContent=result.total+" of "+result.scanned+" records match · page "+result.page+" of "+Math.max(1,Math.ceil(result.total/12));
 const move=async n=>{
   reset();const id=seq;
   try{await findEvidence(n,id)}catch(e){if(seq===id)$("status").textContent=e.message}
 };
 if(page>1)buttonAction(root,"Previous",()=>move(page-1));
 if(result.total>page*12)buttonAction(root,"Next",()=>move(page+1));
 if(!result.rows.length)return;
 const fields={phone:"phones",email:"emails",citations:"domains"};
 const review={
    kind:"Case review",title:result.canonical,
    summary:result.total+" matching records in this case. This page cites "+result.rows.length+". Matching text alone cannot establish identity.",
    metadata:{"Match type":mode,"Records checked":result.scanned,"Matching records":result.total,"Page":page},
    record_ids:result.rows.map(r=>r.record),
    citations:result.rows.map(r=>({id:r.record,field:r.field,source:r.source})),
    retrieved:new Date().toISOString()
 };
 if(fields[mode])review[fields[mode]]=[result.canonical];
 buttonAction(root,"Review citations for this page",()=>show(review,"Case "+cid+" · saved evidence"));
 for(const row of result.rows){
   const a=add(root,"article","");
   add(a,"small","#"+row.record+" · "+row.created+" · "+row.field);
   add(a,"b",row.source);add(a,"p",row.context);
   buttonAction(a,"Show original record",()=>{
     $("filter").value="";render();const record=$("record-"+row.record);
     if(!record){$("status").textContent="This record is no longer available.";return}
     record.querySelector("details").open=true;record.scrollIntoView({block:"center"});
   });
 }
}

const originalLive=new Set(["WalletExplorer","PublicInvite"]);
function renderLive(){
 const original=$("restoredCards");original.replaceChildren();
 for(const x of archive.forms||[]){
    if(x.outcome!=="Live")continue;
    const btn=add(original,"button","");btn.type="button";btn.dataset.provider=x.option;
    add(btn,"small",x.page+" · "+x.number);add(btn,"b",x.option==="TikTokCreator"?"TikTok · creator card":x.option==="ProtonKey"?"Proton · public key":x.label);add(btn,"span",x.description);
    btn.onclick=()=>{$("liveDesk").open=false;route(x)};
 }
 const root=$("liveCards");root.replaceChildren();
 for(const [key,card] of Object.entries(availability.live_cards||{})){
   const btn=add(root,"button","");btn.type="button";
   btn.dataset.provider=key;
   add(btn,"small",availability.readers?.includes(key)?"PUBLICATION":key==="MailPolicy"?"MAIL POLICY":originalLive.has(key)?"ORIGINAL PROVIDER":"ALTERNATIVE SOURCE");
   add(btn,"b",card[0]);add(btn,"span",card[3]);
   btn.onclick=()=>selectLive(key);
 }
}
function selectLive(key,from=null){
 const card=availability.live_cards?.[key];if(!card)return;
 $("liveDesk").open=false;$("directory").hidden=true;
 choose("search");$("search").value="";$("preset").value=key;applyPreset();
 if(from){
    activeRoute={...from,label:from.label+" · "+(from.related?"related check":"alternative")+" via "+card[0]};
    $("routeInfo").hidden=false;
    $("routeInfo").textContent=from.page+" / "+from.label+" · "+(from.related?
        "Related live check only. The original lookup remains unavailable.":"Original lookup unavailable. This search uses "+card[0]+".");
 }
 $("search").focus();$("workspace").scrollIntoView({block:"start"});
}
