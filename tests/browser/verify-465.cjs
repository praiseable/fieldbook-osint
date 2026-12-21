// Runs original form actions with public examples, on a disposable case and loopback port.
const {chromium}=require("playwright"),assert=require("node:assert/strict"),fs=require("node:fs"),os=require("node:os"),path=require("node:path");
const cp=require("node:child_process"),port="8892",base="http://127.0.0.1:"+port,python=".venv/Scripts/python.exe";
const keys=process.argv.slice(2);
const selected=JSON.parse(cp.execFileSync(python,["-c","import json; from fieldbook.providers import zip_providers as z;print(json.dumps([(*p,k) for p,k in {**z.RESTORED,**z.FORM_SOURCES,('Currencies',13):'WalletExplorer'}.items()]))"],{encoding:"utf8"}));
const statsFile="phase1/private/verification-465.json";
const stats=keys.length&&fs.existsSync(statsFile)?JSON.parse(fs.readFileSync(statsFile,"utf8")):{};
(async()=>{
 if(await fetch(base).catch(()=>null))throw Error("Test port occupied");
 const db=path.join(os.tmpdir(),"fieldbook-465-"+Date.now()+".sqlite3");
 const s=cp.spawn(python,["-m","fieldbook.server"],{env:{...process.env,FIELDBOOK_DB:db,FIELDBOOK_PORT:port,FIELDBOOK_OPEN:""},stdio:"ignore"});
 let b,p;
 try{
   b=await chromium.launch({channel:"msedge",headless:true});
   p=await b.newPage({viewport:{width:1280,height:925}});
   p.setDefaultTimeout(9000);
   const errors=[];
   p.on("pageerror",e=>{errors.push(e.message);console.error(e.message.slice(0,90))});
   for(let i=0;i<70;i++){if(await fetch(base).catch(()=>null))break;await new Promise(r=>setTimeout(r,200))}
   const code=cp.execFileSync(python,["-m","fieldbook.access",port,"--code"],{encoding:"utf8"}).trim();
   await p.goto(base+"/?tools=Search#pair="+code);
   await p.waitForSelector("#zipTitle");
   await p.waitForFunction(()=>availability.original_cards&&$("cases").value);
   const samples=selected.filter(x=>!keys.length||keys.includes(x[2]));
   let count=0;
   const seen=new Set();
   for(const [page,n,key] of samples){
     const k=page+"-"+n;
     stats[k]={key,checked:new Date().toISOString(),ok:false};
     try{
       if(await p.isHidden("#directory"))await p.click("#catalogButton");
       await p.selectOption("#formPage",page);
       const action=p.locator("#formRows article").filter({has:p.locator('input[data-form="'+n+'"]')});
       await action.locator(":scope > button").click();
       assert.equal(await p.inputValue("#preset"),key);
       await p.click("#sampleBox button");
       if(seen.has(key))await p.waitForTimeout(5300);
       await p.click("#go");seen.add(key);
       await p.waitForFunction(()=>document.querySelector("#status").textContent.startsWith("1 / 1 sources checked"),null,{timeout:35000});
       const reviews=p.locator("#results article button").filter({hasText:/^Review$/});
       const number=await reviews.count();
       if(!number)throw Error((await p.textContent("#results")).slice(0,120));
       if(key.startsWith("ZipMap")){
          const element=p.locator("#results article iframe");
          await element.scrollIntoViewIfNeeded();
          const map=element.contentFrame();
          const test=n===22?/Yandex/i:n>=10?/Map style: (road|aerial)/i:/Map data|Google Maps|Keyboard shortcuts/i;
          await map.locator("body").filter({hasText:test}).waitFor({timeout:16000});
          await p.waitForTimeout(2600);
          await element.screenshot({path:"tmp/pdfs/test-"+key+".png"});
       }
       if(key==="WaybackImagery")await p.waitForFunction(()=>document.querySelector("#results img")?.naturalWidth===256);
       if(key.startsWith("ZipMap")){
         await reviews.first().scrollIntoViewIfNeeded();
         await p.waitForTimeout(700);
       }
       await reviews.first().click();
       if(await p.isHidden("#record")&&key.startsWith("ZipMap"))await reviews.first().press("Enter");
       await p.fill("#source","Test "+k);await p.click("#record button");
       await p.waitForFunction(n=>document.querySelectorAll("#log article").length===n,count+1);count++;
       Object.assign(stats[k],{ok:true,rows:number});
       console.log(k,key,number);
     }catch(e){
       stats[k].error=e.message.split("\n")[0].slice(0,120);console.log("FAILED",k,key,stats[k].error);
       await p.screenshot({path:"tmp/pdfs/test-"+key+"-failed.png"}).catch(()=>{});
       await p.goto(base+"/?tools=Search");await p.waitForSelector("#zipTitle");
     }
     fs.writeFileSync(statsFile,JSON.stringify(stats,null,2));
   }
   const report=await p.evaluate(async()=>{const r=await fetch("/api/v1/cases/"+$("cases").value+"/reports?format=json",{method:"POST",headers:{"X-Fieldbook":"1"}});return r.json()});
   const passed=samples.filter(([page,n])=>stats[page+"-"+n].ok);
   for(const [page,n,key] of passed){
     const obj=report.items.find(x=>x.data.form_reference?.startsWith(page+" / "+n+" / ")).data;
     assert.equal(obj.kind,key);
     assert(obj.retrieved&&obj.url.startsWith("https://")&&!obj.widget&&!obj.tile);
   }
   const event=p.waitForEvent("download");
   await p.click("#print");
   const pdf=fs.readFileSync(await (await event).path());
   const check=cp.spawnSync(python,["-c","import io,sys,pypdf; text=''.join(''.join(p.extract_text().split()) for p in pypdf.PdfReader(io.BytesIO(sys.stdin.buffer.read())).pages); assert all(key in text for key in sys.argv[1:]),[k for k in sys.argv[1:] if k not in text]",...passed.map(x=>x[2])],{input:pdf});
   assert.equal(check.status,0,check.stderr.toString());
   for(const [page,n] of passed)stats[page+"-"+n].reports=true;
   fs.writeFileSync(statsFile,JSON.stringify(stats,null,2));
   console.log(count,"actions saved with original references and checked in JSON and PDF");
   assert.deepEqual(errors,[]);assert.equal(passed.length,samples.length);
 }finally{
   if(b)await b.close();s.kill();await new Promise(r=>setTimeout(r,650));fs.rmSync(db,{force:true});
 }
})();
