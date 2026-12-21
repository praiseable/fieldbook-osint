const {chromium}=require('playwright'), assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch({channel:'msedge',headless:true});
 try{
 const p=await b.newPage(), errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});
 await p.goto(require('url').pathToFileURL(__dirname+'/../../web/index.html').href);
 console.log(errors);
 assert.equal(await p.locator('tbody tr').count(),116);
 await p.fill('#query','telephone');assert.equal(await p.locator('tbody tr').count(),1);
 await p.click('#design');assert(await p.isVisible('#plan'));
 for (const [input,expect] of [['+1 202 555 0123','+12025550123'],['+44 20 7946 0018','+442079460018'],['123','Invalid'],['abc','Invalid']]){
 await p.fill('#tel',input);await p.click('form .line > button:first-of-type');
 const out=await p.textContent('#result'); console.log(out);assert(out.includes(expect));
 }
 await p.click('[type=reset]'); assert.equal(await p.inputValue('#tel'),'');
 assert.deepEqual(errors,[]);
 }finally{await b.close()}
})();

