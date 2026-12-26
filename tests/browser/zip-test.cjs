const {chromium}=require("playwright"),assert=require("node:assert/strict"),fs=require("node:fs"),os=require("node:os"),path=require("node:path");
const cp=require("node:child_process"),port="8879",base="http://127.0.0.1:"+port,python=".venv/Scripts/python.exe";
(async()=>{
 if(await fetch(base).catch(()=>null))throw Error("Test port occupied");
 const db=path.join(os.tmpdir(),"fieldbook-zip-"+Date.now()+".sqlite3");
 const simulate=process.argv.includes("--access");
 const args=simulate?["-c",[
   "import os,runpy; from fieldbook.providers import sources; from fieldbook.accounts import provider_keys as vault; from fieldbook.monitoring import social",
   "from pathlib import Path",
   "from tempfile import TemporaryDirectory",
   "def fake(url,params=None,**kwargs):",
   "    assert url=='https://serpapi.com/search.json' and params['api_key']=='fictional-local-fixture'",
   "    return {'organic_results':[{'title':'Test publication','link':'https://example.org/'}]}",
   "with TemporaryDirectory() as d:",
   "    vault.ROOT=social.ROOT=Path(d)",
   "    for field in list(vault.OWNER)+[k for n in social.CONNECTIONS.values() for k in n[3]]: os.environ.pop(field,None)",
   "    vault.store('serpapi',{'SERPAPI_KEY':'fictional-local-fixture'})",
   "    sources.fetch=fake",
   "    def channel(url):",
   "        assert url=='https://t.me/newsroom'",
   "        return '<div class=tgme_page_title>Sample bulletin</div><div class=tgme_page_extra>120 subscribers</div>'",
   "    sources.originals.read_page=channel",
   "    runpy.run_module('fieldbook.server',run_name='__main__')"
 ].join("\n")]:["-m","fieldbook.server"];
 const s=cp.spawn(python,args,{env:{...process.env,FIELDBOOK_DB:db,FIELDBOOK_PORT:port,FIELDBOOK_OPEN:""},stdio:"ignore"});
 let b,p;
 try{
   b=await chromium.launch({channel:"msedge",headless:true});
   p=await b.newPage({viewport:{width:1280,height:925}});
   p.setDefaultTimeout(10000);
   const errors=[];
   p.on("pageerror",e=>{errors.push(e.message);console.error(e.message)});
   for(let i=0;i<60;i++){if(await fetch(base).catch(()=>null))break;await new Promise(r=>setTimeout(r,200))}
   assert.equal((await fetch(base+"/api/cases")).status,401);
   const code=cp.execFileSync(python,["-m","fieldbook.access",port,"--code"],{encoding:"utf8"}).trim();
   await p.goto(base+"/?tools=Search#pair="+code);
   await p.waitForSelector("#zipTitle");
   assert.equal(p.url(),base+"/?tools=Search");
   assert.equal(await p.textContent("#zipTitle"),"Search Engines");
   assert.equal(await p.textContent("#catalogButton"),"Research Library");
   assert.equal(await p.evaluate(()=>scrollY),0);
   assert(await p.isVisible("#cases"));
   const rows=p.locator("#formRows article");
   assert.equal(await rows.count(),35);
   assert.equal(await p.locator("#zipPages button").count(),26);
   if(simulate){
     assert.equal(await p.textContent("#providerTab"),"In-app providers · 105");
     assert(!(await p.content()).includes("fictional-local-fixture"));
     await p.fill("#formQuery","ViaGoogle");
     await rows.filter({hasText:"Search · 2 "}).locator(":scope > button").click();
     assert.equal(await p.inputValue("#preset"),"ViaGoogle");
     await p.click("#sampleBox button");
     let calls=0;
     p.on("request",r=>{if(r.url()===base+"/api/discover")calls++});
     p.once("dialog",d=>d.dismiss());
     await p.click("#go");
     assert.equal(calls,0);
     p.once("dialog",d=>d.accept());
     await p.click("#go");
     await p.locator("#results article").filter({hasText:"Test publication"}).waitFor();
     assert.equal(calls,1);
     assert(!(await p.content()).includes("fictional-local-fixture"));
     assert.deepEqual(errors,[]);
     await p.goto(base+"/?library=Communities");
     await p.fill("#formQuery","TelegramChannel");
     await p.getByRole("button",{name:"Retry original service",exact:true}).click();
     await p.fill("#search","newsroom");
     await p.click("#go");
     await p.locator("#results article").filter({hasText:"Sample bulletin"}).waitFor();
     await p.waitForFunction(()=>archive.forms.some(x=>x.original_action==="TelegramChannel"&&x.verified_at));
     await p.reload();
     await p.waitForSelector("#zipTitle");
     const statuses=await p.evaluate(()=>archive.forms.filter(x=>x.page==="Communities"&&[73,74].includes(x.number)).map(x=>x.status));
     assert.deepEqual(statuses,["Provider","Unavailable"]);
     assert.equal(await p.textContent("#pendingTab"),"Unavailable now · 264");
     assert.deepEqual(errors,[]);
     console.log("Simulated account and channel only. Consent, result display and separate statuses after reload passed.");
     return;
   }
   const catalog=await (await p.request.get(base+"/api/collection")).json();
   const providers=catalog.forms.filter(row=>row.status==="Provider").length;
   assert(providers>=80);
   fs.mkdirSync("tmp/pdfs",{recursive:true});
   const picture=name=>p.screenshot({path:"tmp/pdfs/zip-"+name+".png"});
   await picture("start");
   await p.fill('#formRows [data-form="1"]',"news brief");
   await p.click("#formRows .zipFill");
   assert.equal(await p.inputValue('#formRows [data-form="4"]'),"news brief");
   await p.press('#formRows [data-form="4"]',"Enter");
   assert.equal(await p.inputValue("#search"),"news brief");
   assert.equal(await p.inputValue("#preset"),"News");
   assert.equal(await p.locator("#results article").count(),0);
   await p.click("#routeInfo button");
   assert.equal(await p.inputValue('#formRows [data-form="2"]'),"news brief");
   await p.press('#formRows [data-form="2"]',"Enter");
   const google=catalog.forms.find(row=>row.page==="Search" && row.number===2);
   if(google.status==="Provider"){
     assert.equal(await p.inputValue("#preset"),"ViaGoogle");
     assert.equal(await p.inputValue("#search"),"news brief");
     assert.equal(await p.locator("#results article").count(),0);
   }else{
     assert.equal(await p.inputValue("#entry"),"news brief");
     assert((await p.getAttribute("#destination a","href")).includes("news%20brief"));
   }
   await p.click("#routeInfo button");
   await p.click('#zipPages [data-page="Communities"]');
   assert.equal(await rows.count(),78);
   await p.click("#providerTab");
   assert.equal(await rows.count(),providers);
   await p.click("#pendingTab");
   assert.equal(await rows.count(),265);
   assert.equal(await p.locator("#pendingReasons button").count(),5);
   await picture("pending");
   await p.locator("#pendingReasons button").filter({hasText:"Key required"}).click();
   assert.equal(await rows.count(),2);
   assert((await p.textContent("#formRows")).includes("CLEANTALK_API_KEY"));
   await p.click("#resetForms");
   assert.equal(await rows.count(),746);
   await p.click("#zipHistory summary");await p.check("#excludedBefore");
   assert.equal(await rows.count(),266);
   await p.selectOption("#originalOutcome","Live");
   assert.equal(await rows.count(),10);
   await p.click("#resetForms");
   await p.click('#zipPages [data-page="Pastes"]');
   assert(await p.isVisible("#text"));
   await p.goto(base+"/?tools=pending");
   await p.waitForSelector("#pendingReasons button");
   assert.equal(await rows.count(),265);
   await p.setViewportSize({width:390,height:820});
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await picture("mobile");
   await p.setViewportSize({width:1280,height:925});
   await p.goto(base+"/");
   await p.waitForSelector("#cases option",{state:"attached"});
   assert(await p.locator("#directory").isHidden());
   p.once("dialog",d=>d.accept("ZIP browser test"));
   await p.click("#create");
   await p.getByRole("heading",{name:"ZIP browser test"}).waitFor();
   const id=await p.inputValue("#cases");
   await p.click("#monitorLink");
   await p.waitForSelector('#toolsLink[href$="case='+id+'"]');
   assert.equal(await p.textContent("#toolsLink"),"Research Library");
   await p.click("#toolsLink");
   await p.waitForSelector("#zipTitle");await p.waitForSelector("#cases option",{state:"attached"});
   assert.equal(await p.inputValue("#cases"),id);
   assert.equal(await p.inputValue("#formPage"),"Search");
   assert.equal(new URL(p.url()).searchParams.get("library"),"Search");
   assert.equal(await p.evaluate(()=>scrollY),0);
   console.log("Paired ZIP startup, categories, mobile width, current filters, history and case round trip passed");
   const pages=await p.locator("#formPage option").evaluateAll(a=>a.map(o=>o.value).filter(Boolean));
   let total=0;
   for(const page of pages){
     await p.selectOption("#formPage",page);
     total+=await rows.count();
   }
   assert.equal(total,746);
   await require("./check-form-routes.cjs")(p);
   console.log("All 746 forms rendered. Checked each mapped workspace locally.");
   await p.goto(base+"/?tools=providers&case="+id);
   await p.waitForSelector("#zipTitle");
   assert.equal(await rows.count(),providers);
   await p.click("#formsTab");
   if(process.argv.includes("--live")){
     const inputs=[["Communities",19,"HNAuthor"],["Communities",71,"MastodonDirectory"],["Communities",72,"MastodonTag"],["Videos",24,"MoviesCollection"],["Videos",25,"CommunityMovies"]];
     for(const [i,[page,n,key]] of inputs.entries()){
       if(i)await p.click("#catalogButton");
       await p.selectOption("#formPage",page);
       await p.fill("#formQuery",key);
       await rows.locator(":scope > button").filter({hasText:"Provider"}).click();
       assert.equal(await p.inputValue("#preset"),key);
       await p.click("#sampleBox button");await p.click("#go");
       await p.waitForFunction(()=>document.querySelector("#status").textContent.startsWith("1 / 1 sources checked"),null,{timeout:35000});
       const reviews=p.locator("#results article button").filter({hasText:/^Review$/});
       assert((await reviews.count())>0,key+" "+(await p.textContent("#results")).slice(0,120));
       console.log(key,await reviews.count(),"results");
       await reviews.first().click();
       await p.fill("#source","Test "+key);await p.click("#record button");
       await p.waitForFunction(n=>document.querySelectorAll("#log article").length===n,i+1);
     }
     const report=await p.evaluate(async()=>{const r=await fetch("/api/v1/cases/"+$("cases").value+"/reports?format=json",{method:"POST",headers:{"X-Fieldbook":"1"}});return r.json()});
     for(const [page,n,key] of inputs){
       const obj=report.items.find(x=>x.data.kind===key).data;
       assert(obj.form_reference.startsWith(page+" / "+n+" / "));
       assert(obj.retrieved&&obj.url.startsWith("https://"));
     }
     const event=p.waitForEvent("download");
     await p.click("#print");
     const pdf=fs.readFileSync(await (await event).path());
     const check=cp.spawnSync(python,["-c","import io,sys,pypdf; text=' '.join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(sys.stdin.buffer.read())).pages); assert all(key in text for key in sys.argv[1:])",...inputs.map(x=>x[2])],{input:pdf});
     assert.equal(check.status,0,check.stderr.toString());
     console.log("All five searches saved with ZIP references and verified in JSON and PDF");
   }
   assert.deepEqual(errors,[]);
 }finally{
   if(b)await b.close();s.kill();await new Promise(r=>setTimeout(r,550));fs.rmSync(db,{force:true});
 }
})();
