const {chromium}=require("playwright"), assert=require("node:assert/strict"),fs=require("node:fs"),os=require("node:os"),path=require("node:path");
const child=require("node:child_process"),url="http://127.0.0.1:8878";
(async()=>{
 if(await fetch(url).catch(()=>null))throw Error("Test port occupied");
 const db=path.join(os.tmpdir(),"monitor-"+Date.now()+".sqlite3");
 fs.mkdirSync("tmp/pdfs",{recursive:true});
 const s=child.spawn(".venv/Scripts/python.exe",["-m","fieldbook.server"],{env:{...process.env,FIELDBOOK_DB:db,FIELDBOOK_PORT:"8878",FIELDBOOK_OPEN:""},stdio:"inherit"});
 let browser,p;
 try{
 browser=await chromium.launch({channel:"msedge",headless:true});
 p=await browser.newPage({viewport:{width:1440,height:960},acceptDownloads:true});p.setDefaultTimeout(15000);
 const errors=[];p.on("pageerror",e=>{errors.push(e.message);console.log(e.message)});
 p.on("response",r=>{if(r.status()>=400)console.log(r.url(),r.status())});
 for(let i=0;i<80;i++){if(await fetch(url).catch(()=>null))break;await new Promise(r=>setTimeout(r,200))}
 assert.equal((await fetch(url+"/api/monitor")).status,401);
 const code=child.execFileSync(".venv/Scripts/python.exe",["-m","fieldbook.access","8878","--code"],{encoding:"utf8"}).trim();
 await p.goto(url+"/monitor#pair="+code);
 await p.waitForSelector("#analysis .kpis",{timeout:50000});
 const shot=name=>p.screenshot({path:"tmp/pdfs/"+name+".png"});
 await shot("monitor");
 console.log("Feed health",await p.innerText('[data-action="checks"]'),await p.innerText(".kpis"));
 await p.click('[data-action="checks"]');await p.click(".close");
 await p.setViewportSize({width:390,height:844});await shot("mobile");
 assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 await p.setViewportSize({width:1440,height:960});
 async function create(name){
  await p.click("#create");await p.fill("#name",name);
  await p.selectOption("#minutes","60");await p.fill("#owner","Editorial desk");
  await p.click('#plan button[value="run"]');await p.getByRole("heading",{name,exact:true}).waitFor();await p.waitForSelector("#analysis .kpis",{timeout:40000});
 }
 await create("Coverage review");
 await p.click('[data-action="import"]');
 await p.setInputFiles("#file",{name:"test.csv",mimeType:"text/csv",buffer:Buffer.from('title,publisher,platform,published,url\r\n"Flood relief, Pakistan",Test press,Local export,2026-05-07,https://example.org/')});
 await p.click("#upload button");await p.waitForSelector('option[value="Local export"]',{state:"attached"});
 await p.fill("#q","Flood relief, Pakistan");await p.click(".title");
 await p.fill("#note","Editorial review");await p.click("#save button");await p.waitForSelector("#save",{state:"detached"});
 assert.match(await p.innerText("#results"),/Saved #/);
 await p.click('[data-action="reset"]');await p.selectOption("#platform","YouTube");
 await p.waitForSelector("#results .title");
 for(const cmd of ["export","json"]){
 const wait=p.waitForEvent("download");await p.click('[data-action="'+cmd+'"]');const download=await wait;
 await download.saveAs("tmp/pdfs/check."+(cmd==="json"?"json":"pdf"))
 }
 const got=JSON.parse(fs.readFileSync("tmp/pdfs/check.json","utf8"));
 assert.ok(got.length>0&&got.every(r=>r.platform==="YouTube"));
 await p.click('[data-action="reset"]');await p.locator(".hist button.peak").first().click();await p.waitForSelector(".chips");
 await p.click('[data-action="reset"]');await p.locator(".map path[data-field]").first().click({force:true});
 const caseNumber=Number(new URL(p.url()).searchParams.get("case"));
 const linked=await p.request.post(url+"/api/items/"+caseNumber,{headers:{"X-Fieldbook":"1"},data:{source:"Test press",note:"Private note",data:{kind:"Article",title:"A linked research record",URLs:["https://example.org/test"]}}});
 assert.equal(linked.status(),200);
 await p.click("#desk");await p.getByRole("heading",{name:"Coverage review"}).waitFor();
 await p.getByRole("button",{name:"Link title to monitor"}).click();
 await p.waitForSelector("#analysis .kpis");await p.fill("#q","A linked research record");
 await p.click(".title");await p.click('[data-action="detach"]');
 await p.waitForSelector('[data-action="detach"]',{state:"detached"});
 await p.click("#desk");await p.getByRole("heading",{name:"Coverage review"}).waitFor();
 await p.getByRole("button",{name:"Link title to monitor"}).waitFor();await p.click("#monitorLink");await p.waitForSelector('#analysis .kpis');
 await create("Second review");
 await p.click('[data-view="portfolio"]');await p.waitForSelector("#compare table");
 await p.click('[data-view="schedules"]');await p.locator('[data-action="edit"]').first().click();
 await p.selectOption("#minutes","0");await p.click('button[value="save"]');
 await p.waitForSelector("#analysis");assert.match(await p.innerText(".headrow"),/Manual only/);
 await p.click('[data-view="social"]');
 await p.waitForSelector("#socialStream article",{timeout:45000});
 assert.equal(await p.locator(".net-card").count(),5);
 console.log("Social coverage",await p.innerText(".net-grid"));
 await shot("social");
 await p.setViewportSize({width:390,height:844});await shot("social-mobile");
 assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 await p.setViewportSize({width:1440,height:960});
 await p.click('[data-action="connect"]');
 assert.equal(await p.locator(".connection").count(),7);
 await p.click('[data-key="research_tiktok"][data-action="setup"]');
 assert.match(await p.innerText("#configure"),/TIKTOK_RESEARCH_CLIENT_KEY/);
 await p.click('#configure [data-action="connect"]');
 await p.click('[data-key="instagram"][data-action="setup"]');
 assert.equal(await p.locator('#configure input').count(),2);await p.click(".close");
 await p.fill("#socialTopic","climate");await p.click("#socialGo");
 await p.waitForSelector("#socialStream article",{timeout:45000});
 await p.locator('[data-key="index_x"]').click();await p.locator(".social-results article .title").first().click();
 await p.fill("#captureNote","Sample review note");await p.click("#capture button.primary");
 await p.waitForSelector("#capture",{state:"detached"});assert.match(await p.innerText("#alert"),/Saved as/);
 await p.click('[data-action="track"]');await p.fill("#name","Climate social review");
 assert.equal(await p.inputValue("#planTopic"),"climate");
 assert.equal(await p.locator('#plan input[name="feeds"]:checked').count(),0);
 await p.click('#plan button[value="run"]');
 await p.waitForSelector("#analysis .kpis",{timeout:45000});
 await p.click('[data-action="unread"]');await p.waitForSelector("#results .title");
 await p.click('[data-action="mark"]');await p.waitForSelector('[data-action="mark"]',{state:"detached"});
 await p.selectOption("#platform","Instagram");const downloadSocial=p.waitForEvent("download");
 await p.click('[data-action="export"]');await (await downloadSocial).saveAs("tmp/pdfs/social.pdf");
 await p.click('[data-action="lock"]');await p.waitForSelector("form input[autocomplete=off]");
 assert.deepEqual(errors,[]);console.log("Monitor tests passed");
 }catch(e){if(p){await p.screenshot({path:"tmp/pdfs/error.png"});console.log((await p.innerText("body")).slice(0,400))}throw e}
 finally{if(browser)await browser.close();s.kill();await new Promise(r=>setTimeout(r,800));fs.rmSync(db,{force:true})}
})();

