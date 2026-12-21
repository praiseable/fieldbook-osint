// Standalone browser test. All evidence goes to a temporary database.
// Network access in the test browser is restricted to the test instance.
const { chromium } = require("playwright");
const { spawn, execFileSync } = require("node:child_process");
const fs = require("node:fs"), path = require("node:path"), os = require("node:os");
const assert = require("node:assert/strict");
const port = "8893", url = "http://127.0.0.1:" + port, python=".venv/Scripts/python.exe";
async function main() {
  assert(!(await fetch(url).catch(()=>null)), "Test port is in use");
  const tmp=fs.mkdtempSync(path.join(os.tmpdir(),"fieldbook-smoke-"));
  const env={...process.env,FIELDBOOK_PORT:port,FIELDBOOK_DB:path.join(tmp,"test.sqlite3"),FIELDBOOK_OPEN:""};
  const app=spawn(python,["-m","fieldbook.server"],{env,stdio:"ignore"});
  let browser;
  try {
    for(let n=0;n<60;n++){
      if(await fetch(url).catch(()=>null))break;
      await new Promise(resolve=>setTimeout(resolve,250));
    }
    assert.equal((await fetch(url+"/api/collection")).status,401);
    browser=await chromium.launch({channel:"msedge",headless:true});
    const page=await browser.newPage({viewport:{width:1366,height:900}});
    await page.route("**/*",route=>new URL(route.request().url()).origin===url ? route.continue():route.abort());
    page.setDefaultTimeout(12000);
    const errors=[];
    page.on("pageerror",e=>errors.push(e.name));
    const code=execFileSync(python,["-m","fieldbook.access",port,"--code"],{encoding:"utf8"}).trim();
    await page.goto(url+"/?library=Search#pair="+code);
    await page.waitForSelector("#zipTitle");
    assert.equal(await page.textContent("#catalogButton"),"Research Library");
    assert.equal(await page.inputValue("#formPage"),"Search");
    const catalog=await (await page.request.get(url+"/api/collection")).json();
    if (process.argv.includes("--local")) {
      assert(!catalog.portable, "The local check needs the original collection.");
      assert.equal(catalog.forms.length,746);
    } else {
      assert(catalog.portable, "Use --local for the original collection.");
      assert(catalog.forms.length>=49);
    }
    const health=await (await page.request.get(url+"/api/v1/modules")).json();
    assert(health.available, "Install the worker environment first.");
    await page.click("#resetForms");
    assert.equal(await page.locator("#formRows article").count(),catalog.forms.length);
    await page.fill("#formQuery","PatentSearch");
    await page.locator("#formRows article > button").first().click();
    assert.equal(await page.inputValue("#preset"),"PatentSearch");
    await page.waitForSelector("#cases option",{state:"attached"});
    const id=await page.inputValue("#cases");
    await page.click("#monitorLink");
    await page.waitForSelector('#toolsLink[href$="case='+id+'"]');
    await page.click("#toolsLink");
    await page.waitForSelector("#cases option",{state:"attached"});
    assert.equal(await page.inputValue("#cases"),id);
    await page.setViewportSize({width:390,height:820});
    await page.waitForSelector("#zipTitle");
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    assert.deepEqual(errors,[]);
    console.log("Paired access, workers, library, route selection, monitor case round trip and mobile width passed.",catalog.forms.length,"rows.");
  } finally {
    if(browser)await browser.close();
    app.kill();
    await new Promise(resolve=>setTimeout(resolve,800));
    for(const suffix of ["","-shm","-wal","-journal"])
      fs.rmSync(path.join(tmp,"test.sqlite3"+suffix),{force:true});
    fs.rmdirSync(tmp);
  }
}
main().catch(e=>{ console.error(e.name, e.message.split("\n")[0].replace(/#pair=\S+/g,"#pair=[hidden]")); process.exitCode=1; });

