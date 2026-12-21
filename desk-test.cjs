const {chromium}=require("playwright"), assert=require("node:assert/strict"),fs=require("node:fs"),os=require("node:os"),path=require("node:path");
const url="http://127.0.0.1:8765";
(async()=>{
 if(await fetch(url).catch(()=>null))throw Error("Stop existing server before running test");
 const db=path.join(os.tmpdir(),"fieldbook-test-"+Date.now()+".sqlite3");
 const s=require("node:child_process").spawn(".venv/Scripts/python.exe",["server.py"],{env:{...process.env,FIELDBOOK_DB:db},stdio:"inherit"});
 let b;
 try{
 b=await chromium.launch({channel:"msedge",headless:true});
 const p=await b.newPage();p.setDefaultTimeout(6000);const errors=[];p.on("pageerror",e=>errors.push(e.message));
 for(let i=0;i<30;i++){if(await fetch(url).catch(()=>null))break;await new Promise(r=>setTimeout(r,200))}
 await p.goto(url);await p.waitForSelector("h1:not(:empty)");
 p.once("dialog",d=>d.accept("Demo"));await p.click("#create");await p.getByRole("heading",{name:"Demo"}).waitFor();
 await p.fill("#text","2026-01-01 https://example.org/ 10.1234/example");await p.click("#go");await p.fill("#source","Source A");await p.click("#record button");await p.waitForSelector("#log article");
 await p.reload();await p.waitForSelector("#log article");
 await p.click("[data-mode=file]");await p.setInputFiles("#file",{name:"demo.txt",mimeType:"text/plain",buffer:Buffer.from("https://example.org/")});await p.click("#go");await p.click("#record button");await p.waitForSelector("#links p");
 await p.click("[data-mode=phone]");await p.fill("#phone","+1 202 555 0123");await p.click("#go");await p.waitForSelector("#preview pre");assert((await p.textContent("#preview")).includes("+12025550123"));
 const download=p.waitForEvent("download");await p.click("#download");assert.equal(JSON.parse(fs.readFileSync(await (await download).path())).items.length,2);
 p.once("dialog",d=>d.accept());await p.click("#log button");await p.waitForSelector("#links p",{state:"detached"});
 assert.equal((await fetch(url+"/cases.sqlite3")).status,404);
 assert.equal((await fetch(url+"/api/cases",{headers:{origin:"https://example.org"}})).status,403);
 assert.deepEqual(errors,[]);console.log("Local workflow passed");
 await p.click("[data-mode=search]");await p.fill("#search","open source intelligence");await p.click("#go");await p.waitForFunction(()=>document.querySelector("#status").textContent!=="Working…",null,{timeout:18000});console.log("Crossref",await p.locator("#preview article").count(),await p.textContent("#status"));
 }finally{if(b)await b.close();s.kill(); await new Promise(r=>setTimeout(r,500));fs.rmSync(db,{force:true}); }
})();

