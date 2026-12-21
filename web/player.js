"use strict";
(async()=>{
 const v=document.querySelector("video"),msg=document.querySelector("p");
 let h;
 function failed(){
   h?.destroy();
   msg.textContent="Stream unavailable or restricted. Try the broadcaster link.";
 }
 const timer=setTimeout(failed,18000);
 try{
  const data=await (await fetch("/api/collection")).json();
  const item=data.media[Number(location.hash.slice(1))];
  if(!item||!item.url.startsWith("https://")||!item.url.includes(".m3u8"))throw Error();
  v.onloadedmetadata=()=>{clearTimeout(timer);msg.textContent="Ready. Press play to begin."};
  v.onplaying=()=>{msg.textContent=""};
  v.onerror=failed;
  if(v.canPlayType("application/vnd.apple.mpegurl"))v.src=item.url;
  else if(Hls.isSupported()){
   h=new Hls({enableWorker:false,maxBufferLength:12,manifestLoadingMaxRetry:1});
   h.on(Hls.Events.ERROR,(_,data)=>{if(data.fatal)failed()});
   h.loadSource(item.url);h.attachMedia(v);
  }else failed();
 }catch{failed()}
})();
