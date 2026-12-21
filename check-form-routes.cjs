const assert=require("node:assert/strict");
module.exports=async function checkFormRoutes(p){
 const coverage=await p.evaluate(()=>{
   const failed=[];
   for(const x of archive.forms.filter(a=>a.mode)){
      route(x);
      if(x.mode==="maps"&&!mapLink(x.option,"31,74"))failed.push(x.label);
      if(mode==="search"&&!chosen().length)failed.push(x.label);
      if(mode==="utility"&&!$("tool").value)failed.push(x.label);
      if(mode==="media"&&!$("stations").querySelector("article"))failed.push(x.label);
      if(mode==="records"&&!$("recordType").value)failed.push(x.label);
      if(mode==="launch"){
         const example={maps:"31,74",history:"https://example.org/story",reverse:x.page==="Videos"&&![28,29].includes(x.number)?"jNQXAC9IVRw":"https://example.org/photo.jpg",ledger:"1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",topic:"example.org",dates:"Climate"};
         $("entry").value=example[x.mode]||"climate";
         $("fromDate").value="2025-01-01";$("toDate").value="2025-02-01";
         destination();
         if($("launch").hidden||!$("destination").querySelector(x.mode==="bundle"?"button":"a[href^='https://']"))failed.push(x.page+" "+x.number+" "+x.label);
      }
      if(mode==="signals"&&$("signalType").value!==x.option)failed.push(x.label);
   }
   return failed;
 });
 assert.deepEqual(coverage,[]);
};
