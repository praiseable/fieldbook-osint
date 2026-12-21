"use strict";
const destination=(["/monitor","/inventory.html"].includes(location.pathname)?location.pathname:"/")+location.search;
const form=document.querySelector("form"),input=form.querySelector("input"),statusText=document.querySelector("[role=status]");
form.onsubmit=async event=>{
 event.preventDefault();
 statusText.textContent="Verifying…";
 try{
 const res=await fetch("/access/open",{method:"POST",headers:{"Content-Type":"application/json","X-Fieldbook":"1"},body:JSON.stringify({code:input.value.trim()})});
 if(res.ok)location.replace(destination);
 else statusText.textContent=res.status===429?"Try again in one minute.":"Invalid or expired code. Run tools/windows/Unlock-Code.cmd for a new one.";
 }catch{statusText.textContent="Start Fieldbook and try again."}
};
if(location.hash.startsWith("#pair=")){
 input.value=location.hash.slice(6);history.replaceState(null,"",destination);form.requestSubmit();
}
