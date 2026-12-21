const {chromium}=require("playwright"), assert=require("node:assert/strict"),fs=require("node:fs"),os=require("node:os"),path=require("node:path");
const url="http://127.0.0.1:8877";
(async()=>{
 if(await fetch(url).catch(()=>null))throw Error("Test port occupied");
 const db=path.join(os.tmpdir(),"studio-"+Date.now()+".sqlite3");
 const s=require("node:child_process").spawn(".venv/Scripts/python.exe",["-m","fieldbook.server"],{env:{...process.env,FIELDBOOK_DB:db,FIELDBOOK_PORT:"8877",FIELDBOOK_OPEN:""},stdio:"inherit"});
 let b,p;
 try{
 b=await chromium.launch({channel:"msedge",headless:true});
 p=await b.newPage();p.setDefaultTimeout(8000);const errors=[];p.on("pageerror",e=>{errors.push(e.message);console.log(e.message)});
 p.on("response",r=>{if(r.status()>=400)console.log(r.url(),r.status())});
 for(let i=0;i<50;i++){if(await fetch(url).catch(()=>null))break;await new Promise(r=>setTimeout(r,200))}
 assert.equal((await fetch(url+"/api/cases")).status,401);
 const code=require("node:child_process").execFileSync(".venv/Scripts/python.exe",["-m","fieldbook.access","8877","--code"],{encoding:"utf8"}).trim();
 await p.goto(url+"/#pair="+code);await p.waitForFunction(()=>document.querySelector("#health").textContent.includes("Local workers"));await p.waitForSelector("h1:not(:empty)");
 p.once("dialog",d=>d.accept("Demo"));await p.click("#create");await p.getByRole("heading",{name:"Demo"}).waitFor();
 async function save(source,count){
   await p.waitForSelector("#record:not([hidden])");
   await p.fill("#source",source);await p.click("#record button");
   await p.waitForFunction(n=>document.querySelectorAll("#log article").length===n,count);
 }
 if(process.argv.includes("--excluded")){
   await p.waitForSelector("#restoredCards button",{state:"attached"});
   await p.click("#catalogButton");await p.click("#formsTab");
   await p.click("#zipHistory summary");await p.check("#excludedBefore");assert.equal(await p.locator("#formRows article").count(),266);
   await p.selectOption("#originalOutcome","Live");assert.equal(await p.locator("#formRows article").count(),10);
   await p.click("#catalogButton");
   const frames=[];
   p.on("request",r=>{if(r.resourceType()==="document"&&r.url().startsWith("https://www."))frames.push(r.url().split("?")[0])});
   const samples=[["FacebookPage","NASA","National Aeronautics"],["InstagramPage","nasa","Instagram"]];
   for(const [idx,[kind,example,marker]] of samples.entries()){
     await p.click("#catalogButton");await p.click("#formsTab");
     await p.selectOption("#originalOutcome","Live");
     await p.fill("#formQuery",kind);
     await p.locator("#formRows button").filter({hasText:"Provider"}).click();
     await p.fill("#publication","https://example.org/");await p.click("#go");
     assert.equal(await p.locator("#results iframe").count(),0);
     await p.click("#publicationExample button");assert.equal(await p.inputValue("#publication"),example);
     await p.click("#go");
     const viewer=p.frameLocator("#results iframe");
     const body=viewer.locator("body");
     await body.filter({hasText:marker}).waitFor({state:"visible",timeout:27000});
     const visible=await body.innerText();
     assert(/nasa/i.test(visible)&&visible.includes(marker));
     assert(await viewer.locator("img").count()>0);
     console.log(kind,"verified rendered NASA publication in app");
     assert(await p.locator("#record").isHidden());
     await p.getByRole("button",{name:"I can see the page · Review citation"}).click();
     assert((await p.textContent("#preview")).includes("Confirmed by operator"));
     assert((await p.inputValue("#source")).includes("www."));
     await save("Public page "+kind,idx+1);
     assert.equal(await p.locator("#results iframe").count(),0);
   }
   await p.click("#liveDesk > summary");
   await p.locator("#restoredCards [data-provider=ProtonKey]").click();
   await p.click("#sampleBox button");assert.equal(await p.inputValue("#search"),"security@proton.me");
   await p.click("#go");
   await p.waitForFunction(()=>document.querySelector("#status").textContent.startsWith("1 / 1 sources checked"),null,{timeout:32000});
   assert((await p.textContent("#results")).includes("C4BC9337CC23A0BA855A3EF32EE753BBBA66EE76"),(await p.textContent("#results")).slice(0,160));
   const keyDL=p.waitForEvent("download");
   await p.click("#results .key-preview button");
   const keyfile=fs.readFileSync(await (await keyDL).path());
   assert(keyfile.toString("ascii").startsWith("-----BEGIN PGP PUBLIC KEY BLOCK-----"));
   const digest=require("node:crypto").createHash("sha256").update(keyfile).digest("hex");
   await p.locator("#results article button").filter({hasText:/^Review$/}).click();
   assert((await p.textContent("#preview")).includes(digest));
   await save("Public key",3);
   const dl=p.waitForEvent("download");await p.click("#download");
   const json=JSON.parse(fs.readFileSync(await (await dl).path()));
   assert.equal(json.items.length,3);
   const refs=["Username / 19 / ","Username / 20 / ","Email / 19 / "];
   for(const ref of refs)assert(json.items.some(x=>x.data.form_reference?.startsWith(ref)));
   assert(!JSON.stringify(json).includes("BEGIN PGP"));
   assert(json.items.some(x=>x.data.metadata?.["File SHA-256"]===digest));
   const pdf=p.waitForEvent("download");await p.click("#print");
   const file=fs.readFileSync(await (await pdf).path());
   const check=require("node:child_process").spawnSync(".venv/Scripts/python.exe",["-c","import io,sys,pypdf; t=' '.join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(sys.stdin.buffer.read())).pages);assert all(k in t for k in ('InstagramPage','FacebookPage','ProtonKey','Primary fingerprint'))"],{input:file});
   assert.equal(check.status,0);
   assert.deepEqual(errors,[]);
   console.log("OpenPGP, download, original form attribution, JSON and PDF passed");return;
 }
 if(process.argv.includes("--creator")){
   await p.waitForSelector("#restoredCards button",{state:"attached"});
   const previews=[];
   p.on("response",r=>{if(r.url().startsWith("https://www.tiktok.com/embed/"))console.log("Embed response",r.status())});
   p.on("requestfailed",r=>{if(r.resourceType()==="document")console.log("Frame load error",r.failure()?.errorText)});
   p.on("request",r=>{if(r.url().startsWith("https://www.tiktok.com/embed/"))previews.push(r.url())});
   for(const [idx,pg] of ["Communities","Username"].entries()){
     await p.click("#catalogButton");await p.click("#formsTab");
     await p.selectOption("#originalOutcome","Live");await p.selectOption("#formPage",pg);
     await p.fill("#formQuery","TikTokCreator");
     await p.locator("#formRows button").filter({hasText:"Provider"}).click();
     assert.equal(await p.inputValue("#preset"),"TikTokCreator");
     await p.click("#sampleBox button");assert.equal(await p.inputValue("#search"),"tiktoknewsroom");
     await p.click("#go");
     await p.waitForFunction(()=>document.querySelector("#status").textContent.startsWith("1 / 1 sources checked"),null,{timeout:26000});
     assert((await p.textContent("#results")).includes("TikTok Newsroom"),(await p.textContent("#results")).slice(0,160));
     if(idx===0){
       assert.equal(previews.length,0);
       const launch=p.locator("#results .creator-preview button");
       await launch.click();
       const frame=p.frameLocator("#results .creator-preview iframe");
       await frame.locator("body").waitFor({state:"attached",timeout:24000});
       const body=frame.locator("body");
       await body.filter({hasText:/tiktoknewsroom/i}).waitFor({state:"visible",timeout:12000});
       const contents=await body.innerText();
       assert.match(contents,/^\s*@?tiktoknewsroom\b/i);
       assert.match(contents,/Followers/i);
       assert.equal(previews[0],"https://www.tiktok.com/embed/@tiktoknewsroom");
       console.log("Verified embedded public creator card");
       await launch.click();assert.equal(await p.locator("#results iframe").count(),0);
     }
     await p.locator("#results article button").filter({hasText:/^Review$/}).first().click();
     assert.equal(await p.locator("#preview iframe").count(),0);
     await save("Published creator "+pg,idx+1);
     if(idx===0)await p.waitForTimeout(5200);
   }
   const down=p.waitForEvent("download");await p.click("#download");
   const out=JSON.parse(fs.readFileSync(await (await down).path()));
   assert.equal(out.items.length,2);
   for(const ref of ["Communities / 28 / ","Username / 21 / "]){
     const entry=out.items.find(r=>r.data.form_reference.startsWith(ref));
     assert(entry.data.retrieved&&entry.data.metadata.Creator==="TikTok Newsroom"&&!entry.data.html);
   }
   const pdf=p.waitForEvent("download");await p.click("#print");
   const file=fs.readFileSync(await (await pdf).path());
   const check=require("node:child_process").spawnSync(".venv/Scripts/python.exe",["-c","import io,sys,pypdf; t=' '.join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(sys.stdin.buffer.read())).pages);assert 'TikTok Newsroom' in t and 'Username / 21' in t and 'Communities / 28' in t"],{input:file});
   assert.equal(check.status,0);
   assert.deepEqual(errors,[]);console.log("Both original creator forms, JSON and PDF passed");return;
 }
 if(process.argv.includes("--originals")){
   const samples=["TumblrBlog","MediumStories","YouTubeChannel"];
   await p.waitForSelector("#restoredCards button",{state:"attached"});
   assert.equal(await p.locator("#restoredCards button").count(),15);
   for(const [idx,key] of samples.entries()){
     await p.click("#catalogButton");await p.click("#formsTab");
     await p.selectOption("#originalOutcome","Live");
     assert.equal(await p.locator("#formRows article").count(),15);
     await p.fill("#formQuery",key);
     await p.locator("#formRows button").filter({hasText:"Provider"}).click();
     assert.equal(await p.inputValue("#preset"),key);
     await p.click("#sampleBox button");assert.equal(await p.inputValue("#search"),["staff","Medium","YouTube"][idx]);
     await p.click("#go");
     await p.waitForFunction(()=>document.querySelector("#status").textContent.startsWith("1 / 1 sources checked"),null,{timeout:35000});
     const count=await p.locator("#results .inside-list a").count();
     assert(count>0,(await p.textContent("#results")).slice(0,160));
     await p.locator("#results article button").filter({hasText:/^Review$/}).first().click();
     assert.equal(await p.locator("#preview .inside-list a").count(),count);
     await save("Source "+key,idx+1);
     console.log("Original form",key,count,"published items");
   }
   const resp=await p.evaluate(async()=>{const r=await fetch("/api/v1/cases/"+$("cases").value+"/reports?format=json",{method:"POST",headers:{"X-Fieldbook":"1"}});return await r.json()});
   for(const [idx,key] of samples.entries()){
     const saved=resp.items.find(x=>x.data.kind===key).data;
     assert(saved.form_reference.startsWith("Username / "+[23,25,26][idx]+" / "));
     assert(saved.entries.length>0&&saved.entries.every(v=>v.published&&v.url.startsWith("https://")));
   }
   const down=p.waitForEvent("download");await p.click("#print");
   const file=fs.readFileSync(await (await down).path());
   const check=require("node:child_process").spawnSync(".venv/Scripts/python.exe",["-c","import io,sys,pypdf; t=' '.join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(sys.stdin.buffer.read())).pages);assert all(k in t for k in ['TumblrBlog','MediumStories','YouTubeChannel'])"],{input:file});
   assert.equal(check.status,0);
   await p.click("#catalogButton");await p.click("#formsTab");
   await p.selectOption("#originalOutcome","Key required");
   assert.equal(await p.locator("#formRows article").count(),2);
   await p.selectOption("#originalOutcome","Connection failed");
   assert.equal(await p.locator("#formRows article").count(),2);
   await p.selectOption("#originalOutcome","Excluded");
   assert.equal(await p.locator("#formRows article").count(),255);
   // UI-only fixture exercises the transition without a real sender address or external request.
   const state=await p.evaluate(()=>{
     const provider="CleanTalk", row=archive.forms.find(x=>x.original_action===provider);
     const before=row.status;
     recordOriginalCheck({provider,rows:[{kind:provider,retrieved:"2026-01-01T00:00:00Z"}]});
     const after=[row.status,row.mode,row.outcome,$("restoredCards").children.length];
     recordOriginalCheck({provider,rows:[],error:"test"});
     return [before,after,row.status,$("restoredCards").children.length];
   });
   assert.deepEqual(state,["Unavailable",["Provider","search","Live",16],"Unavailable",15]);
   assert.deepEqual(errors,[]);console.log("Original controls, results, notes, JSON and PDF passed");return;
 }
 await p.click("[data-mode=phone]");await p.fill("#phone","+1 202 555 0123");await p.click("#go");await p.waitForSelector("#preview article");assert((await p.textContent("#preview")).includes("+12025550123"));await save("Source phone",1);
 await p.click("[data-mode=entities]");await p.fill("#entities","email editor@example.org\ndomain example.org\nip 192.0.2.1");await p.click("#go");await save("Source B",2);
 await p.reload();await p.waitForSelector("#nodes button");await p.getByRole("button",{name:"editor@example.org",exact:true}).last().click();
 assert((await p.textContent("#detail")).includes("email domain"));
 await p.click("[data-mode=file]");await p.setInputFiles("#file",{name:"demo.txt",mimeType:"text/plain",buffer:Buffer.from("https://example.org/")});await p.click("#go");await save("Source C",3);
 await p.click("[data-mode=text]");await p.fill("#text","2026-01-01 https://example.org/ 10.1234/example");await p.click("#go");await save("Source D",4);await p.waitForSelector("#links p");
 for(const id of ["download","print"]){
  const down=p.waitForEvent("download");await p.click("#"+id);const buf=fs.readFileSync(await (await down).path());
  if(id==="download"){const j=JSON.parse(buf);assert.equal(j.items.length,4);assert(j.graph.edges.some(e=>e.predicate==="email_domain"))}
  else {assert(buf.toString("ascii",0,4)==="%PDF");const check=require("node:child_process").spawnSync(".venv/Scripts/python.exe",["-c","import io,sys,pypdf; t=' '.join(x.extract_text() for x in pypdf.PdfReader(io.BytesIO(sys.stdin.buffer.read())).pages);assert 'Source phone' in t and 'editor@example.org' in t"],{input:buf});assert.equal(check.status,0)}
 }
 await p.selectOption("#cases","1");await p.waitForFunction(()=>document.querySelectorAll("#nodes tr").length===0);
 await p.setViewportSize({width:390,height:810});assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 const cookie=(await p.context().cookies(url)).map(x=>x.name+"="+x.value).join("; ");
 assert.equal((await fetch(url+"/access/open",{method:"POST",headers:{"X-Fieldbook":"1","Content-Type":"application/json"},body:JSON.stringify({code})})).status,403);
 const submit=async(path,body)=>fetch(url+"/api/v1/"+path,{method:"POST",headers:{cookie,"X-Fieldbook":"1","Content-type":"application/json"},body:JSON.stringify(body)});
 let req=JSON.parse(fs.readFileSync("workers/contracts/request.json"));req.case_id="1";
 let job=await (await submit("cases/1/jobs",req)).json();
 assert.equal((await (await submit("cases/1/jobs",req)).json()).job_id,job.job_id);
 assert.equal((await submit("cases/1/jobs",{...req,source_id:"changed"})).status,409);
 assert.equal((await (await submit("jobs/"+job.job_id+"/cancel",{})).json()).status,"cancelled");

 await p.setViewportSize({width:1360,height:850});
 await p.click("#catalogButton");await p.waitForSelector("#categories button");
 assert.equal(await p.locator("#categories button").count(),28);
 await p.fill("#catalogFilter","vehicle");await p.locator("#categories button").first().click();
 assert.equal(await p.inputValue("#preset"),"Vehicle");
 await p.click("[data-mode=media]");await p.locator("#stations button").first().click();await save("TV reference",1);
 await p.click("[data-mode=capture]");await p.fill("#capture","https://example.org/post");await p.fill("#quote","Public contact +1 202-555-0123 and editor@example.org");await p.click("#go");await save("Source note",2);
 await p.click("[data-mode=phone]");await p.fill("#phone","+1 202 555 0123");await p.click("#go");await p.waitForSelector("#preview article");
 assert((await p.textContent("#preview")).includes("Previously recorded"));
 await p.click("[data-mode=utility]");await p.fill("#utility","31.5204, 74.3587");await p.click("#go");await save("Map",3);
 await p.click("[data-mode=search]");await p.selectOption("#preset","Crossref");await p.fill("#search","climate change");await p.click("#go");
 await p.waitForSelector("#results article button",{timeout:24000});
 await p.locator("#results article button").nth(1).click();
 await p.waitForFunction(()=>document.querySelectorAll("#log article").length===4);
 await p.waitForSelector("#nodes button");
 assert((await p.textContent("#nodes")).includes("climate change"));
 await p.setViewportSize({width:390,height:810});assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await p.setViewportSize({width:1200,height:880});
 await p.click("#catalogButton");await p.click("#formsTab");
 assert.equal(await p.locator("#formRows article").count(),746);
 if(!await p.locator("#zipHistory").evaluate(d=>d.open))await p.click("#zipHistory summary");await p.check("#remainingOnly");assert.equal(await p.locator("#formRows article").count(),281);
 await p.check("#relatedOnly");assert.equal(await p.locator("#formRows article").count(),15);
 await p.selectOption("#originalOutcome","Key required");assert.equal(await p.locator("#formRows article").count(),2);
 assert((await p.textContent("#formRows")).includes("CLEANTALK_API_KEY"));
 await p.selectOption("#originalOutcome","Connection failed");assert.equal(await p.locator("#formRows article").count(),2);
 await p.selectOption("#originalOutcome","Live");assert.equal(await p.locator("#formRows article").count(),15);
 await p.fill("#formQuery","YouTube");
 await p.locator("#formRows button").filter({hasText:"Provider"}).click();
 assert.equal(await p.inputValue("#preset"),"YouTubeChannel");
 assert.equal(await p.inputValue("#search"),"");
 await p.click("[data-mode=capture]");
 await p.fill("#capture","https://staff.tumblr.com.evil.example/");
 assert(await p.locator("#readerOffer").isHidden());
 await p.fill("#capture","https://staff.tumblr.com/");
 await p.click("#readerOffer button");
 assert.equal(await p.inputValue("#preset"),"TumblrFeed");
 assert.equal(await p.inputValue("#search"),"https://staff.tumblr.com/");
 await p.click("#catalogButton");await p.click("#formsTab");
 await p.uncheck("#relatedOnly");await p.uncheck("#remainingOnly");await p.fill("#formQuery","");
 await p.check("#priorOnly");assert.equal(await p.locator("#formRows article").count(),438);
 await p.uncheck("#priorOnly");
 await p.check("#reviewOnly");assert.equal(await p.locator("#formRows article").count(),283);
 await p.uncheck("#reviewOnly");
 await p.check("#latestOnly");assert.equal(await p.locator("#formRows article").count(),312);
 await p.check("#insideOnly");assert.equal(await p.locator("#formRows article").count(),await p.evaluate(()=>archive.forms.filter(x=>x.baseline==="Unavailable"&&x.inside).length));
 await p.uncheck("#latestOnly");await p.uncheck("#insideOnly");
 await p.selectOption("#formPage","Location");await p.fill("#formQuery","Google Map");
 await p.locator("#formRows article > button").first().click();
 assert.equal(await p.inputValue("#preset"),"ZipMap3");
 await p.fill("#search","31.52,74.35");
 assert.equal(await p.locator("#results iframe").count(),0);
 await p.click("[data-mode=records]");
 await p.setInputFiles("#recordFile",{name:"sample.csv",mimeType:"text/csv",buffer:Buffer.from("label,phone\nhelp,+1 202-555-0123")});
 await p.selectOption("#recordType","Phone");await p.fill("#records","+12025550123");await p.click("#go");
 await p.getByText("Review excerpt",{exact:true}).click();await p.waitForSelector("#preview article");
 assert((await p.textContent("#preview")).includes("row 2"));
 await p.click("[data-mode=utility]");await p.selectOption("#tool","btcAddress");
 await p.fill("#utility","1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa");await p.click("#go");
 await p.waitForSelector("#preview article");assert((await p.textContent("#preview")).includes("Base58Check"));
 await p.click("#manage");await p.click("#backup");
 await p.waitForFunction(()=>document.querySelector("#backupStatus").textContent.includes(".dpapi"));
 const backup=(await p.textContent("#backupStatus")).split(" / ").at(-1);
 const recovery=require("node:child_process").spawnSync(".venv/Scripts/python.exe",["-c","from pathlib import Path; from fieldbook.cases import snapshots; import sys,tempfile,sqlite3; d=tempfile.TemporaryDirectory(); dest=Path(d.name)/'restored.sqlite3'; snapshots.recover(Path(sys.argv[1]),dest); x=sqlite3.connect(dest); assert x.execute('select count(*) from items').fetchone()[0]==8; x.close();d.cleanup()",path.join(os.tmpdir(),".fieldbook-backups",backup)]);
 assert.equal(recovery.status,0,String(recovery.stderr));
 p.once("dialog",d=>d.accept());await p.getByText("Move to trash",{exact:true}).first().click();
 await p.waitForSelector("#trash button");await p.click("#trash button");
 await p.waitForFunction(()=>document.querySelectorAll("#log article").length===4);
 await p.getByText("Edit notes",{exact:true}).first().click();await p.fill("#log textarea","Checked");
 await p.getByText("Update note",{exact:true}).click();await p.waitForSelector("#log article p:text-is('Checked')");
   await require("./check-form-routes.cjs")(p);
 const openForm=(page,n)=>p.evaluate(([page,n])=>route(archive.forms.find(x=>x.page===page&&x.number===n)),[page,n]);
 await openForm("Location",2);await p.fill("#entry","31,74");await p.locator("#destination button").filter({hasText:"Bing Street (W)"}).click();
 assert.equal(new URL(await p.locator("#destination a").first().getAttribute("href")).searchParams.get("dir"),"270");
 await p.click("#routeInfo button");assert.equal(await p.inputValue("#entry"),"31,74");
 await openForm("Documents",4);await p.fill("#entry","annual report & budget");
 const fileURL=new URL(await p.locator("#destination a").first().getAttribute("href"));
 assert.equal(fileURL.searchParams.get("q"),"annual report & budget (filetype:xls OR filetype:xlsx OR filetype:csv)");
 await openForm("Videos",27);await p.fill("#entry","jNQXAC9IVRw");await p.selectOption("#imageFrame","3");
 assert.equal(await p.locator("#destination a").count(),6);
 assert((await p.locator("#destination a").first().getAttribute("href")).endsWith("/3.jpg"));
 await openForm("Images",8);await p.fill("#entry","https://example.org/thing.jpg?token=private");assert.equal(await p.locator("#destination a").count(),0);
 await openForm("Telephone",3);await p.fill("#phone","+1 202 555 0123");await p.click("#go");
 await p.waitForSelector("#preview article");
 p.once("dialog",d=>d.accept());
 await p.getByRole("button",{name:"Check FCC reports"}).click();
 await p.waitForSelector("#preview button:text-is('Included in preview')",{timeout:21000});
 assert((await p.textContent("#preview")).includes("Matching reports"));
 p.once("dialog",d=>d.accept());await p.getByRole("button",{name:"Check advertised number"}).click();
 await p.waitForFunction(()=>document.querySelectorAll("#preview button").length>1&&[...document.querySelectorAll("#preview button")].filter(b=>b.textContent==="Included in preview").length===2,null,{timeout:21000});
 await save("FCC authorized example",5);
 await p.click("[data-mode=signals]");await p.selectOption("#signalType","complaints");await p.fill("#signals","+12025550123");
 await p.setInputFiles("#signalFile",{name:"complaints.csv",mimeType:"text/csv",buffer:Buffer.from("Company_Phone_Number,Violation_Date,Subject,Recorded_Message_Or_Robocall\n2025550123,2025-02-01,Test,Y\n2025550123,2025-01-01,Test,N\n2025550199,2025-02-01,Other,N\n")});
 await p.click("#go");await p.waitForSelector("#preview article");assert((await p.textContent("#preview")).includes("2 matching records out of 3"));
 await save("Synthetic complaints",6);
 await openForm("Telephone",33);await p.fill("#signals","+12025550123");
 await p.setInputFiles("#signalFile",{name:"calls.csv",mimeType:"text/csv",buffer:Buffer.from("phone,date,direction,duration\n+12025550123,2025-02-01,incoming,12\n+12025550123,2025-01-01,outgoing,00:00:03\n")});
 await p.click("#go");await p.waitForSelector("#preview article");assert((await p.textContent("#preview")).includes("Duration in seconds15"));
 await save("Synthetic calls",7);
 await openForm("Communities",35);
 await p.setInputFiles("#signalFile",{name:"activity.csv",mimeType:"text/csv",buffer:Buffer.from("type,likes,comments,date\nphoto,17,1,2026-01-01\nvideo,23,3,2026-01-02\n")});
 await p.click("#go");await p.waitForSelector("#preview article");assert((await p.textContent("#preview")).includes("Likes40"));
 await openForm("Telephone",31);await p.fill("#evidence","+12025550123");await p.click("#go");
 await p.waitForSelector("#results article");assert.equal(await p.locator("#results article").count(),4);
 await p.getByText("Review citations for this page").click();
 assert((await p.textContent("#preview")).includes("4 matching records"));
 await save("Matching case citations",8);
 await openForm("Vehicle",2);await p.fill("#signals","DEMO");await p.fill("#signalColumn","CA");
 await p.setInputFiles("#signalFile",{name:"inventory.csv",mimeType:"text/csv",buffer:Buffer.from("plate,state,model\nDEMO,CA,C1\nDEMO,AZ,Z1\n")});
 await p.click("#go");await p.waitForSelector("#preview article");assert((await p.textContent("#preview")).includes("C1"));assert(!(await p.textContent("#preview")).includes("Z1"));
 await openForm("Domain",70);await p.fill("#signals","example.org");
 await p.setInputFiles("#signalFile",{name:"saved.html",mimeType:"text/html",buffer:Buffer.from("<img src='https://ads.example/p' width='1' height='1'>")});
 await p.click("#go");await p.waitForSelector("#preview article");assert((await p.textContent("#preview")).includes("Possible 1 × 1 pixels1"));
 await openForm("Domain",63);await p.fill("#utility","One two THREE four five six");await p.fill("#otherText","one two three four five seven");
 await p.click("#go");await p.waitForSelector("#preview article");assert((await p.textContent("#preview")).includes("33.3% phrase overlap"));
 await openForm("Domain",2);await p.fill("#signals","example.org");
 await p.setInputFiles("#signalFile",{name:"registration.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify({objectClassName:"domain",ldhName:"example.org",events:[{eventAction:"registration",eventDate:"2020-03-03T10:45:00Z"}]}))});
 await p.click("#go");await p.waitForSelector("#preview article");assert((await p.textContent("#preview")).includes("2020-03-03"));
 await openForm("Search",19);await p.fill("#search","https://example.org/");await p.click("#go");
 await p.locator("#results article button").filter({hasText:/^Review$/}).first().click({timeout:18000});await save("Archive sample",9);
 await openForm("Domain",23);await p.fill("#search","https://example.org/");await p.click("#go");
 await p.waitForSelector("#results .inside-list",{timeout:19000});
 await openForm("Breaches",1);await p.fill("#search","adobe.com");await p.click("#go");
 await p.waitForSelector("#results article",{timeout:21000});assert((await p.textContent("#results")).includes("Have I Been Pwned"));
 await p.locator("#results article button").filter({hasText:/^Review$/}).first().click();await save("Public incident source",10);
 const samples=["WalletExplorer","PublicInvite","Committee","AWSData","DomainWarnings","DropCheck",
                "TubeFeed","MediumFeed","TumblrFeed","MastodonPost","HNStory","FlickrPhoto","XPost","MailPolicy","TumblrBlog","MediumStories","YouTubeChannel"];
 for(const [idx,key] of samples.entries()){
   if(idx>=14){
     await p.click("#catalogButton");await p.click("#formsTab");
     await p.selectOption("#originalOutcome","Live");
     await p.fill("#formQuery",key);
     await p.locator("#formRows button").filter({hasText:"Provider"}).click();
   }else if(idx<9){
     await p.click("#liveDesk > summary");
     await p.locator('#liveCards button[data-provider="'+key+'"]').click();
   }else{
     await p.click("#catalogButton");await p.click("#formsTab");
     if(!await p.locator("#zipHistory").evaluate(d=>d.open))await p.click("#zipHistory summary");await p.check("#remainingOnly");await p.check("#relatedOnly");
     await p.fill("#formQuery",key);
     await p.locator("#formRows button").filter({hasText:"Related live check"}).first().click();
   }
   assert.equal(await p.inputValue("#preset"),key);
   await p.click("#sampleBox button");await p.click("#go");
   await p.waitForFunction(()=>document.querySelector("#results article")||document.querySelector("#status").textContent.startsWith("1 / 1 sources checked"),null,{timeout:34000});
   if(idx<14&&!(await p.locator("#results article").count())&&(await p.textContent("#results")).includes("Connection failed or timed out")){
     await p.waitForTimeout(1500);await p.click("#go");
     await p.waitForFunction(()=>document.querySelector("#results article")||document.querySelector("#status").textContent.startsWith("1 / 1 sources checked"),null,{timeout:34000});
   }
   if(!await p.locator("#results article").count())throw Error(key+" returned "+(await p.textContent("#results")).slice(0,150));
   if(idx>=14)assert((await p.locator("#results .inside-list a").count())>0);
   console.log("Verified",key,await p.locator("#results article").count());
   await p.locator("#results article button").filter({hasText:/^Review$/}).first().click();
   await save("Public test "+key,11+idx);
 }
 const result=await p.evaluate(async()=>{const records=await api("items/"+$("cases").value);return records.map(x=>x.data)});
 for(const sample of samples)assert(result.some(x=>x.kind===sample&&x.retrieved));
 assert(result.some(x=>x.fcc_advertiser?.metadata["Compared against"]==="Number given by advertiser"));
 assert(result.some(x=>x.fcc&&x.fcc.metadata["Matching reports"]===0));
 assert(result.some(x=>x.kind==="Case review"&&x.record_ids.length===4));
 assert(result.some(x=>x.kind==="Call history"&&x.phones[0]==="+12025550123"&&x.metadata["Duration in seconds"]===15));
 assert(result.some(x=>x.kind==="Wayback"&&x.URLs.length===2));
 const out=await p.evaluate(async()=>{const r=await fetch("/api/v1/cases/"+$("cases").value+"/reports?format=json",{method:"POST",headers:{"X-Fieldbook":"1"}});return await r.json()});
 for(const [idx,key] of samples.slice(14).entries()){
   const item=out.items.find(x=>x.data.kind===key).data;
   assert(item.form_reference.startsWith("Username / "+[23,25,26][idx]+" / "));
   assert.equal(item.query,["staff","Medium","YouTube"][idx]);
   assert(item.entries.length>0&&item.entries.every(v=>v.published&&v.url.startsWith("https://")));
   assert(!item.form_reference.includes("related check"));
 }
 for(const key of samples.slice(9,14)){
   const found=out.items.find(x=>x.data.kind===key);
   assert(found?.data.form_reference.includes("related check"));
   assert(found.data.metadata&&found.data.URLs[0].startsWith("https://"));
 }
 assert(out.items.some(x=>x.data.kind==="WalletExplorer"&&x.data.activity.length>0));
 assert(out.items.some(x=>x.data.kind==="DomainWarnings"&&x.data.catalog.sha256.length===64));
 assert(out.items.some(x=>x.data.kind==="Incidents"&&x.data.attribution==="Have I Been Pwned"));
 assert(out.items.some(x=>x.data.fcc?.metadata["Matching reports"]===0));
 assert(out.items.some(x=>x.data.kind==="Reported calls"&&x.data.metadata["Exact matches"]===2));
 assert(out.graph.nodes.some(x=>x.label==="+12025550123"&&x.records.length>=3));
 await p.setViewportSize({width:390,height:810});
 await p.click("[data-mode=signals]");assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await p.setViewportSize({width:1200,height:880});
 await p.click("[data-mode=media]");
 await p.route("https://**/*",route=>route.abort());
 await p.locator("#stations button").filter({hasText:"Play"}).first().click();
 const frame=p.frameLocator("#player iframe");await frame.locator("video").waitFor();
 const player=p.frames().find(x=>x.url().includes("player.html"));
 await player.waitForFunction(()=>typeof Hls==="function");
 await frame.locator("p").filter({hasText:"unavailable"}).waitFor({timeout:22000});
 await p.click("#player button");assert.equal(await p.locator("#player iframe").count(),0);
 await p.click("#lockDesk");await p.waitForSelector("form input[autocomplete=off]");
 assert.equal((await fetch(url+"/api/cases",{headers:{cookie}})).status,401);
 assert.deepEqual(errors,[]);console.log("Studio tests passed");
 }catch(e){if(p)console.log(await p.textContent("#status").catch(()=>""),await p.textContent("#preview").catch(()=>""));throw e}
 finally{if(b)await b.close();s.kill();await new Promise(r=>setTimeout(r,500));fs.rmSync(db,{force:true})}
})();
