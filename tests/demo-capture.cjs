// Capture only the disposable local demo; no production URL or tokens are read.
const {chromium}=require("playwright");
const {spawn}=require("node:child_process");
const {createInterface}=require("node:readline");
const {mkdir,rename}=require("node:fs/promises");
const {join}=require("node:path");
const assert=require("node:assert/strict");
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));

async function run(){
 const output="demo-artifacts";await mkdir(output,{recursive:true});
 const child=spawn(process.env.PYTHON||"python",["demo_local.py","--json"],{stdio:["ignore","pipe","inherit"]});
 let browser,context;
 try{
  const fixture=await new Promise((resolve,reject)=>{
   const lines=createInterface({input:child.stdout});
   const timeout=setTimeout(()=>reject(Error("Demo failed to start")),10000);
   lines.once("line",line=>{clearTimeout(timeout);try{resolve(JSON.parse(line));}catch(e){reject(e);}});
   child.once("error",e=>{clearTimeout(timeout);reject(e);});
   child.once("exit",code=>{clearTimeout(timeout);reject(Error("Demo exited "+code));});
  });
  assert.equal(new URL(fixture.url).hostname,"127.0.0.1");
  browser=await chromium.launch({headless:true});
  context=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true,
    recordVideo:{dir:output,size:{width:390,height:844}}});
  const page=await context.newPage();
  page.setDefaultTimeout(10000);
  await page.goto(fixture.url);
  // Only random demo credentials, masked by password fields; never log them.
  await page.locator("#reader").fill(fixture.read_token);
  await page.locator("#decider").fill(fixture.decision_token);
  await page.locator("#go").click();
  await page.locator("#language").click();
  await page.getByRole("heading",{name:"DEMO · Review a daily report"}).waitFor();
  await page.screenshot({path:join(output,"mobile-inbox.png")});
  await delay(1500);
  const report=page.locator(".event").filter({hasText:"Review a daily report"});
  await report.getByRole("button",{name:"Approve",exact:true}).click();
  await page.locator("#history").getByText("DEMO · Review a daily report: Approve").waitFor();
  await delay(1000);
  const release=page.locator(".event").filter({hasText:"Review a release"});
  await release.getByRole("button",{name:"Reject",exact:true}).click();
  await page.locator("#history").getByText("DEMO · Review a release: Reject").waitFor();
  await delay(1200);
  const draft=page.locator(".event").filter({hasText:"Review a draft"});
  await draft.locator("textarea").fill("Please revise the sample draft.");
  await draft.getByRole("button",{name:"Write command",exact:true}).click();
  await page.locator("#history").getByText("DEMO · Review a draft: Write command", {exact:false}).waitFor();
  await delay(1500);
  await page.screenshot({path:join(output,"mobile-decisions.png")});
  const video=page.video();
  await context.close();context=null;
  await rename(await video.path(),join(output,"mersad-demo.webm"));
  const desktop=await browser.newContext({viewport:{width:1440,height:900}});
  const desktopPage=await desktop.newPage();
  await desktopPage.goto(fixture.url);
  await desktopPage.locator("#reader").fill(fixture.read_token);
  await desktopPage.locator("#decider").fill(fixture.decision_token);
  await desktopPage.locator("#go").click();
  await desktopPage.locator("#language").click();
  await desktopPage.locator("#history").getByText("DEMO · Review a release: Reject").waitFor();
  await desktopPage.screenshot({path:join(output,"desktop-decisions.png")});
  await desktop.close();
  console.log("PASS: captured local demo with all three confirmed decisions");
 }finally{
  if(context)await context.close();
  if(browser)await browser.close();
  if(child.exitCode===null){const exit=new Promise(resolve=>child.once("exit",resolve));child.kill();await Promise.race([exit,delay(3000)]);}
 }
}
run().catch(err=>{console.error(err.message);process.exitCode=1;});
