// Isolated fixture: no production URL, credentials or operations.
const {chromium} = require("playwright");
const {spawn} = require("node:child_process");
const {mkdtemp,rm} = require("node:fs/promises");
const {tmpdir} = require("node:os");
const {join} = require("node:path");
const net = require("node:net");
const assert = require("node:assert/strict");
const READ="r".repeat(40), WRITE="w".repeat(40), DECIDE="d".repeat(40);
const delay = ms => new Promise(resolve=>setTimeout(resolve,ms));
async function port(){
 const listener=net.createServer();
 await new Promise((resolve,reject)=>listener.once("error",reject).listen(0,"127.0.0.1",resolve));
 const p=listener.address().port;
 await new Promise(resolve=>listener.close(resolve));return p;
}
async function run(){
 const dir=await mkdtemp(join(tmpdir(),"mersad-browser-"));let server,browser;
 try{
  const p=await port(),base="http://127.0.0.1:"+p;
  server=spawn(process.env.PYTHON||"python",["server/relay.py","--port",String(p),"--db",join(dir,"test.sqlite3")],{env:{...process.env,MERSAD_READ_TOKEN:READ,MERSAD_WRITE_TOKEN:WRITE,MERSAD_DECISION_TOKEN:DECIDE},stdio:"inherit"});
  let ready=false;
  for(let i=0;i<50;i++){try{if((await fetch(base+"/decisions")).ok){ready=true;break;}}catch{} await delay(100);}
  assert(ready,"local server did not start");
  async function publish(id,approval=false){
   const response=await fetch(base+"/v1/events",{method:"POST",headers:{Authorization:"Bearer "+WRITE,"Content-Type":"application/json"},body:JSON.stringify({id,title:"Test "+id,body:"**Bold** <img src=x onerror=alert(1)>",...(approval?{approval_ttl:600}:{})})});
   assert.equal(response.status,201);
  }
  for(let i=0;i<25;i++)await publish("old"+i);
  await publish("late",true);
  browser=await chromium.launch({headless:true});
  const context=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true,serviceWorkers:"allow"});
  const page=await context.newPage();const errors=[];page.on("pageerror",e=>errors.push(e.message));page.on("dialog",d=>{errors.push("Unexpected dialog");d.dismiss();});
  await page.goto(base+"/decisions");
  await page.locator("#reader").fill(READ);await page.locator("#decider").fill(DECIDE);
  await page.locator("#go").click();
  await page.getByRole("heading",{name:"Test late"}).waitFor();
  assert.equal(await page.locator(".event img").count(),0);
  assert.equal(await page.locator(".event strong").textContent(),"Bold");
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  await page.locator("#language").click();
  assert.equal(await page.locator("html").getAttribute("dir"),"ltr");
  await page.getByRole("button",{name:"Approve",exact:true}).click();
  await page.locator("#history").getByText("Test late: Approve").waitFor();
  assert.equal(await page.locator(".event").count(),0);
  await page.evaluate(async()=>{await navigator.serviceWorker.ready;});
  await page.waitForFunction(()=>navigator.serviceWorker.controller!==null);
  assert.deepEqual(await page.evaluate(async()=>[localStorage.length,sessionStorage.length,(await caches.keys()).length]),[0,0,0]);
  await page.locator("#disconnect").click();
  assert.equal(await page.locator("#reader").inputValue(),"");
  assert.equal(await page.locator("#decider").inputValue(),"");
  await page.setViewportSize({width:1440,height:900});
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  // CDP offline emulation may not affect a service worker's own network stack.
  // Stop the isolated relay itself to prove actual transport failure.
  const exited=new Promise(resolve=>server.once("exit",resolve));server.kill();await exited;server=null;
  await context.setOffline(true);
  const offline=await page.goto(base+"/decisions",{waitUntil:"domcontentloaded"});
  assert.equal(offline.status(),503);
  await page.getByText("Offline — decisions are unavailable.",{exact:false}).waitFor({timeout:10000});
  assert.equal(await page.locator("#go").count(),0);
  assert.deepEqual(errors,[]);
  console.log("PASS: mobile pending/approval, safe markup, language, no credential cache, offline fail-closed, desktop width");
 }finally{
  if(browser)await browser.close();
  if(server){server.kill();await Promise.race([new Promise(resolve=>server.once("exit",resolve)),delay(2000)]);}
  await rm(dir,{recursive:true,force:true});
 }
}
run().catch(e=>{console.error(e);process.exitCode=1;});
