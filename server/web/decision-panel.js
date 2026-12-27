"use strict";
const $ = id => document.getElementById(id);
const words = {
 ar:{install:"تثبيت التطبيق",title:"مرصاد",intro:"قرارات الوكلاء تحت إشرافك",readLabel:"رمز القراءة",decideLabel:"رمز القرار",go:"اتصال",refresh:"تحديث",disconnect:"قطع الاتصال",pendingTitle:"الموافقات المعلّقة",historyTitle:"آخر القرارات المؤكدة",more:"المزيد",first:"الصفحة الأولى",approve:"نعم",reject:"رفض",command:"اكتب أمرك",note:"أمر للمراجعة",empty:"لا توجد موافقات معلّقة في هذه الصفحة",ok:"تم التحديث",bad:"تعذّر التحديث — القرارات معطلة حتى التحقق",uncertain:"تعذّر التحقق من القرار. حدّث الحالة قبل المحاولة.",saved:"تم تسجيل القرار",stale:"انتهى الطلب أو تغيّر. حدّث الحالة.",badToken:"الرمز غير صحيح — راجع رمز القراءة ورمز القرار",agent:"الوكيل",unknownAgent:"غير مذكور",requested:"وقت الطلب",remaining:"المتبقي",expired:"انتهى",severity:"الخطورة",confirmDanger:"طلب خطر: اضغط تأكيد الموافقة مرة ثانية للتنفيذ",confirmApprove:"تأكيد الموافقة",sev_low:"منخفضة",sev_normal:"عادية",sev_high:"عالية",sev_critical:"حرجة"},
 en:{install:"Install app",title:"Mersad",intro:"Your agents, under your control",readLabel:"Read token",decideLabel:"Decision token",go:"Connect",refresh:"Refresh",disconnect:"Disconnect",pendingTitle:"Pending approvals",historyTitle:"Recent confirmed decisions",more:"More",first:"First page",approve:"Approve",reject:"Reject",command:"Write command",note:"Command for review",empty:"No pending approvals on this page",ok:"Updated",bad:"Refresh failed — decisions disabled until verified",uncertain:"Decision not confirmed. Refresh before retrying.",saved:"Decision recorded",stale:"Request expired or changed. Refresh status.",badToken:"Incorrect token — check the read and decision tokens",agent:"Agent",unknownAgent:"Not specified",requested:"Requested",remaining:"Remaining",expired:"Expired",severity:"Severity",confirmDanger:"Dangerous request: press Confirm approval again to proceed",confirmApprove:"Confirm approval",sev_low:"Low",sev_normal:"Normal",sev_high:"High",sev_critical:"Critical"}
};
let lang="ar", reader="", decider="", generation=0, timer, busy=false, actionBusy=false;
let after=0,next=null,stream="",events=[],history=[],signature="",historyCursor=0,status="",fresh=false;
const drafts=new Map();
const dangerArmed=new Set();
function labels(){return words[lang];}
function setStatus(key){status=key;$("status").textContent=labels()[key]||"";}
function disableActions(){for(const b of $("pending").querySelectorAll("button")) b.disabled=!fresh||actionBusy;}
function translate(){
 document.documentElement.lang=lang;document.documentElement.dir=lang==="ar"?"rtl":"ltr";
 $("language").textContent=lang==="ar"?"English":"العربية";
 for(const id of ["install","title","intro","readLabel","decideLabel","go","refresh","disconnect","pendingTitle","historyTitle","more","first"]) $(id).textContent=labels()[id];
 setStatus(status);render(true);
}
function appendMarkdown(node, value){
 const chunks=value.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
 for(const chunk of chunks){
  if(chunk.startsWith("**")&&chunk.endsWith("**")&&chunk.length>4){const b=document.createElement("strong");b.textContent=chunk.slice(2,-2);node.append(b);}
  else if(chunk.startsWith("`")&&chunk.endsWith("`")&&chunk.length>2){const c=document.createElement("code");c.textContent=chunk.slice(1,-1);node.append(c);}
  else node.append(document.createTextNode(chunk));
 }
}
function render(force=false){
 const sig=JSON.stringify([stream,events,lang]);
 if(force||sig!==signature){
  signature=sig;const box=$("pending");box.replaceChildren();
  if(!events.length){const p=document.createElement("p");p.textContent=labels().empty;box.append(p);}
  for(const ev of events){
   const card=document.createElement("article");card.className="event";
   const h=document.createElement("h3"),p=document.createElement("p");
   h.textContent=ev.title;appendMarkdown(p,ev.body);card.append(h,p);
   const key=stream+":"+ev.id+":"+ev.approval.revision;
   const meta=document.createElement("p");meta.className="meta severity-"+(ev.severity||"normal");
   const created=ev.created_at?new Date(ev.created_at*1000).toLocaleString(lang==="ar"?"ar-EG":"en-GB"):"—";
   const left=Math.max(0,ev.approval.expires-Math.floor(Date.now()/1000));
   const remaining=left?Math.floor(left/60)+":"+String(left%60).padStart(2,"0"):labels().expired;
   meta.textContent=labels().agent+": "+(ev.agent||labels().unknownAgent)+" · "+labels().requested+": "+created+" · "+labels().remaining+": "+remaining+" · "+labels().severity+": "+(labels()["sev_"+(ev.severity||"normal")]||ev.severity);
   card.append(meta);
   const note=document.createElement("textarea");note.maxLength=500;note.rows=2;note.placeholder=labels().note;note.setAttribute("aria-label",labels().note);note.value=drafts.get(key)||"";
   note.oninput=()=>drafts.set(key,note.value);card.append(note);
   const actions=document.createElement("div");actions.className="actions";
   for(const choice of ["approve","reject","command"]){
    const b=document.createElement("button");b.type="button";b.className=choice;b.textContent=choice==="approve"&&dangerArmed.has(key)?labels().confirmApprove:labels()[choice];
    b.onclick=()=>decide(ev,choice,note.value.trim(),key);actions.append(b);
   }card.append(actions);box.append(card);
  }
 }
 $("more").hidden=next===null;$("first").hidden=after===0;
 $("history").replaceChildren(...history.map(row=>{const li=document.createElement("li");li.textContent=row.title+": "+labels()[row.choice]+(row.note?" · "+row.note:"");return li;}));
 disableActions();
}
async function request(path,token,options={}){
 const response=await fetch(path,{...options,headers:{Authorization:"Bearer "+token,...options.headers},cache:"no-store",redirect:"error",signal:AbortSignal.timeout(8000)});
 if(!response.ok){const err=new Error("HTTP "+response.status);err.status=response.status;throw err;}
 return response.json();
}
async function refresh(){
 if(!reader||busy||actionBusy||document.hidden||!navigator.onLine)return;
 clearTimeout(timer);const g=generation;busy=true;fresh=false;disableActions();
 try{
  const page=await request("/v1/pending?after="+after,reader);
  if(g!==generation)return;
  if(stream&&stream!==page.stream){after=0;history=[];historyCursor=0;drafts.clear();stream=page.stream;events=[];next=null;render();return;}
  const feed=await request("/v1/decisions?recent=50",reader);
  if(g!==generation)return;
  if(feed.stream!==page.stream){stream="";after=0;history=[];historyCursor=0;events=[];next=null;drafts.clear();render();return;}
  stream=page.stream;events=page.events;next=page.next_after;
  history=feed.decisions.slice(0,100);historyCursor=history.length?history[0].seq:0;fresh=!document.hidden&&navigator.onLine;setStatus(fresh?"ok":"bad");render();
 }catch(err){if(g===generation){fresh=false;setStatus(err.status===401?"badToken":"bad");disableActions();}}
 finally{if(g===generation){busy=false;if(!document.hidden&&navigator.onLine)timer=setTimeout(refresh,5000);}}
}
async function decide(ev,choice,note,key){
 if(!fresh||actionBusy||busy||!decider)return;
 if(choice==="command"&&!note){setStatus("uncertain");return;}
 if(choice==="approve"&&["high","critical"].includes(ev.severity)&&!dangerArmed.has(key)){
  dangerArmed.add(key);setStatus("confirmDanger");render(true);return;
 }
 dangerArmed.delete(key);
 const g=generation;let outcome="uncertain";actionBusy=true;fresh=false;clearTimeout(timer);disableActions();
 try{
  await request("/v1/decisions",decider,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id:ev.id,stream,revision:ev.approval.revision,choice,note:choice==="command"?note:""})});
  if(g!==generation)return;drafts.delete(key);outcome="saved";setStatus(outcome);
 }catch(err){if(g===generation){outcome=err.status===401?"badToken":[409,410].includes(err.status)?"stale":"uncertain";setStatus(outcome);}}
 finally{if(g===generation){actionBusy=false;await refresh();if(g===generation&&fresh)setStatus(outcome);}}
}
function disconnect(){
 generation++;clearTimeout(timer);reader="";decider="";busy=false;actionBusy=false;fresh=false;after=0;next=null;stream="";events=[];history=[];historyCursor=0;drafts.clear();dangerArmed.clear();signature="";
 $("reader").value="";$("decider").value="";$("session").hidden=true;$("connect").hidden=false;setStatus("");render(true);
}
$("connect").onsubmit=e=>{e.preventDefault();const r=$("reader").value.trim(),d=$("decider").value.trim();disconnect();reader=r;decider=d;$("connect").hidden=true;$("session").hidden=false;refresh();};
$("disconnect").onclick=disconnect;$("refresh").onclick=refresh;
$("more").onclick=()=>{if(!busy&&!actionBusy&&fresh&&next!==null){after=next;refresh();}};
$("first").onclick=()=>{if(!busy&&!actionBusy){after=0;refresh();}};
$("language").onclick=()=>{lang=lang==="ar"?"en":"ar";translate();};
document.addEventListener("visibilitychange",()=>{if(!document.hidden)refresh();else{fresh=false;disableActions();clearTimeout(timer);}});
window.addEventListener("offline",()=>{fresh=false;clearTimeout(timer);setStatus("bad");disableActions();});
window.addEventListener("online",()=>refresh());
window.addEventListener("pagehide",disconnect);
window.addEventListener("pageshow",e=>{if(e.persisted)disconnect();});
let installPrompt;
window.addEventListener("beforeinstallprompt",e=>{e.preventDefault();installPrompt=e;$("install").hidden=false;});
$("install").onclick=async()=>{if(!installPrompt)return;const prompt=installPrompt;installPrompt=null;$("install").hidden=true;try{await prompt.prompt();}catch(_){}};
window.addEventListener("appinstalled",()=>{installPrompt=null;$("install").hidden=true;});
if("serviceWorker" in navigator && window.isSecureContext){
 navigator.serviceWorker.register("/sw.js").catch(()=>{});
}
translate();
