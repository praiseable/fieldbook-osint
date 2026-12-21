"use strict";
// Public publisher widgets load on submission only. The application never reads
// their cross-origin contents or interprets a frame load as a successful finding.
const publicKeys=new WeakMap();
const publicationTypes={
  FacebookPage:{label:"Facebook Page",example:"NASA",pattern:/^[A-Za-z][A-Za-z0-9.]{1,49}$/},
  InstagramPage:{label:"Instagram publication",example:"nasa",pattern:/^[a-zA-Z0-9_][a-zA-Z0-9_.]{0,29}$/}
};

function preparePublication(route){
 const type=publicationTypes[route.option];
 $("publicationLabel").textContent=type.label+" · published name";
 const input=$("publication");
 input.value="";input.placeholder=type.example;
 const sample=$("publicationExample");sample.replaceChildren();
 buttonAction(sample,"Fill public example",()=>{reset();input.value=type.example;input.focus()});
 add(sample,"small",type.example);
 $("go").textContent="Load "+type.label;
 input.focus();
}

function publicationLinks(kind,value,availableWidth){
 const type=publicationTypes[kind];
 const name=value.trim().replace(/^@/,"");
 if(!type||!type.pattern.test(name)||name.includes("..")||name.endsWith(".")){
   throw Error("Enter one published page name, without a URL or search expression.");
 }
 if(kind==="InstagramPage"){
   const url="https://www.instagram.com/"+name+"/";
   return {name,url,frame:url+"embed/"};
 }
 const url="https://www.facebook.com/"+name;
 const width=Math.min(500,Math.max(180,Math.floor(availableWidth)));
 const params=new URLSearchParams({href:url,tabs:"timeline",width:String(width),height:"560",
    show_facepile:"false",small_header:"false",adapt_container_width:"true"});
 return {name,url,frame:"https://www.facebook.com/plugins/page.php?"+params};
}

function viewPublication(value,token){
 const kind=activeRoute?.option, type=publicationTypes[kind];
 const box=$("results");
 const target=publicationLinks(kind,value,box.clientWidth-24);
 const area=add(box,"article","");area.className="publication-view";
 const top=add(area,"div","");top.className="bar";
 add(top,"b",type.label+" · "+target.name);
 buttonAction(top,"Close",()=>{reset();$("publication").focus()});
 const frame=document.createElement("iframe");
 frame.title=type.label+" · live public content";
 frame.referrerPolicy="no-referrer";
 frame.setAttribute("sandbox","allow-scripts allow-same-origin");
 frame.setAttribute("allow","autoplay 'none'; microphone 'none'; camera 'none'; geolocation 'none'");
 frame.src=target.frame;area.append(frame);
 $("status").textContent="Check the publisher’s page below. Some pages disable embedding or require sign-in.";
 add(area,"small","Fieldbook cannot read the viewer. Cite only what you can see. The provider’s page and media stay outside the case.");
 const tools=add(area,"div","");tools.className="bar";
 buttonAction(tools,"I can see the page · Review citation",()=>{
   if(token!==seq)return;
   const data={kind,title:type.label+" · "+target.name,url:target.url,URLs:[target.url],
      observed_at:new Date().toISOString(),summary:"Public page viewed in the publisher’s embedded viewer.",
      metadata:{"Review":"Confirmed by operator","Source":type.label}};
   show(data,target.url);
   $("status").textContent="Add your observation in the case note before saving.";
 });
 buttonAction(tools,"Page unavailable",()=>{
   reset();$("status").textContent="Viewer closed. No citation was saved.";
 });
}

function publicKeyDetails(parent,data){
 const key=publicKeys.get(data);
 if(!key)return;
 const panel=add(parent,"div","");panel.className="key-preview";
 const details=add(panel,"details","");
 add(details,"summary","Inspect public key · ASCII armor");
 add(details,"pre",key);
 buttonAction(panel,"Download public key (.asc)",()=>{
   const a=document.createElement("a");
   const file=URL.createObjectURL(new Blob([key],{type:"application/pgp-keys"}));
   a.href=file;a.download="proton-"+data.metadata["Primary fingerprint"]+".asc";
   a.click();setTimeout(()=>URL.revokeObjectURL(file),5000);
 });
 add(panel,"small","Only the citation, key details and file digest go into the case.");
}
