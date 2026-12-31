"use strict";
const $ = id => document.getElementById(id);
const labels = {douyin:"Douyin",xhs:"Xiaohongshu",kuaishou:"Kuaishou",bilibili:"Bilibili",tiktok:"TikTok",youtube:"YouTube"};
const statuses = {ok:"Có kết quả",empty:"Trống",auth:"Cần đăng nhập",restricted:"Bị giới hạn",setup:"Chưa cài đặt",network:"Lỗi kết nối",upstream:"Lỗi nguồn",unsupported:"Chưa hỗ trợ"};
const enabled = new Set(["douyin","xhs","bilibili","youtube"]);
let items = [], saved = [], showSaved = false, searching = false, lastQuery = "", keywordTimer, keywordSequence = 0;
try {const x = JSON.parse(localStorage.getItem("aff-saved") || "[]"); if (Array.isArray(x)) saved = x.filter(i => i && typeof i.id === "string" && labels[i.source] && safeLink(i.url));} catch {}
function safeLink(url) {try {return new URL(url).protocol === "https:";} catch {return false;}}
function el(tag, cls, content) {const n=document.createElement(tag); if(cls)n.className=cls; if(content!=null)n.textContent=String(content); return n;}
function link(url, text) {const a=el("a","",text); if(safeLink(url))a.href=url; a.target="_blank";a.rel="noopener noreferrer";return a;}
function persist() {try {localStorage.setItem("aff-saved",JSON.stringify(saved));} catch {} $("saved-count").textContent=saved.length;}
for (const [id,name] of Object.entries(labels)) {
  const l=el("label","source-chip"), input=el("input");input.type="checkbox";input.checked=enabled.has(id);
  input.addEventListener("change",()=> input.checked?enabled.add(id):enabled.delete(id));l.append(input,el("span","",name));$("sources").append(l);
}
$("select-all").onclick=()=>{const all=enabled.size!==Object.keys(labels).length; enabled.clear();[...$("sources").querySelectorAll("input")].forEach((box,i)=>{box.checked=all;if(all)enabled.add(Object.keys(labels)[i]);});};
let catbusOnServer=false, companionToken="";
const COMPANION="http://127.0.0.1:8766";
function setCompanion(token, message) {
  companionToken=token;
  $("companion-info").textContent=message;
  $("companion-toggle").textContent=token?"Ngắt kết nối":"Kết nối Catbus (tùy chọn)";
  $("health").textContent=token?"● Catbus trên máy bạn":catbusOnServer?"● Catbus đã cài":"● Chế độ không tài khoản";
  $("health").classList.toggle("ready",true);
  if(token){$("companion-setup").hidden=true;$("companion-token").value="";}
}
fetch("/api/health").then(r=>r.json()).then(data=>{
  catbusOnServer=!!data.catbus_installed;
  $("companion-card").hidden=catbusOnServer;
  setCompanion("",catbusOnServer?"Catbus đã cài trên server.":"Bilibili và YouTube tìm trực tiếp không cần tài khoản; các nguồn khác tìm qua chỉ mục web hoặc Catbus.");
}).catch(()=>{$("health").textContent="Không kết nối backend";$("companion-card").hidden=false;});
function companionRequest(path,token,body) {
  return fetch(COMPANION+path,{
    method:body?"POST":"GET", mode:"cors", credentials:"omit", targetAddressSpace:"loopback",
    redirect:"error", headers:{"Authorization":"Bearer "+token,...(body?{"Content-Type":"application/json"}:{})},
    ...(body?{body:JSON.stringify(body)}:{}), signal:AbortSignal.timeout(body?100000:10000)
  }).then(async response=>{
    if(response.status===401)throw Error("Mã kết nối không đúng hoặc đã hết hiệu lực.");
    if(response.status===429)throw Error("Một lượt tìm kiếm khác đang chạy.");
    if(!response.ok)throw Error("Cầu nối trả lỗi "+response.status+".");
    return response.json();
  });
}
$("companion-toggle").onclick=()=>{
  if(companionToken){setCompanion("","Đã ngắt kết nối. Phiên đăng nhập vẫn nằm trên máy bạn.");return;}
  $("companion-setup").hidden=!$("companion-setup").hidden;
  if(!$("companion-setup").hidden)$("companion-token").focus();
};
$("companion-connect").onclick=async()=>{
  const token=$("companion-token").value.trim();
  if(token.length<24){$("companion-info").textContent="Nhập mã kết nối in trong terminal.";return;}
  $("companion-connect").disabled=true;
  $("companion-info").textContent="Đang kết nối với Catbus trên máy bạn…";
  try {
    const data=await companionRequest("/v1/status",token);
    if(!data.connected||!data.catbus_installed)throw Error("Chưa cài Catbus trên máy.");
    setCompanion(token,"Đã kết nối Catbus. Các nguồn đã đăng nhập sẽ được tìm trực tiếp trên máy.");
  }catch(error){setCompanion("",error instanceof TypeError?"Không kết nối được. Kiểm tra terminal và quyền mạng cục bộ của Chrome.":String(error.message||"Không kết nối được."));}
  finally{$("companion-connect").disabled=false;}
};
function sourceLink(source,q) {
  const term=encodeURIComponent(q);
  return {douyin:"https://www.douyin.com/search/"+term,xhs:"https://www.xiaohongshu.com/search_result?keyword="+term,
    kuaishou:"https://www.kuaishou.com/search/video?searchKey="+term,bilibili:"https://search.bilibili.com/all?keyword="+term,
    tiktok:"https://www.tiktok.com/search?q="+term,youtube:"https://www.youtube.com/results?search_query="+term}[source];
}
function missingResults(sources, body, message) {
  return sources.map(source=>{const query=(["youtube","tiktok"].includes(source)?body.en:body.zh)||body.query;return {source,query,search_url:sourceLink(source,query),items:[],status:"setup",message};});
}
async function allSearch(body) {
  const selected=body.sources;
  const token=companionToken;
  const local=token?selected.filter(s=>s!=="youtube"&&s!=="bilibili"):[];
  const cloud=selected.filter(s=>!local.includes(s));
  const jobs=[];
  if(cloud.length)jobs.push((async()=>{
    try {
      const response=await fetch("/api/search",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...body,sources:cloud})});
      if(!response.ok)throw Error("Search failed");
      const data=await response.json();
      return data.results;
    }catch{return missingResults(cloud,body,"Không kết nối được backend Vercel.");}
  })());
  if(local.length)jobs.push((async()=>{
    try{
      const data=await companionRequest("/v1/search",token,{...body,sources:local});
      return data.results.map(r=>({...r,local:true}));
    }catch(error){
      setCompanion("","Mất kết nối Catbus. Kiểm tra terminal và kết nối lại.");
      return missingResults(local,body,error.message||"Không kết nối được Catbus.");
    }
  })());
  const reports=(await Promise.all(jobs)).flat();
  return selected.map(s=>reports.find(r=>r.source===s)).filter(Boolean);
}
const translationCache = new Map(), chromeSessions = new Map();
let activeTranslation = null, activeQuery = "", manualTerms = new Set();
const providerNames = {dictionary:"Từ điển sản phẩm", chrome:"AI trên Chrome", mymemory:"MyMemory", azure:"Azure Translator"};
function remainingTerms() {return ["zh","en"].filter(t=>!manualTerms.has(t)&&!$(t).value.trim());}
async function serverTranslation(q, targets, offline=false) {
  const target=targets.length===1?targets[0]:"both";
  try {
    const r=await fetch("/api/keywords?q="+encodeURIComponent(q)+"&offline="+offline+"&target="+target,
      {signal:AbortSignal.timeout(15000)});
    if(!r.ok)throw Error("Translation failed");
    return await r.json();
  } catch {return {zh:"",en:"",providers:{}};}
}
function limited(promise,ms) {
  let timer;
  return Promise.race([promise,new Promise(resolve=>{timer=setTimeout(()=>resolve(""),ms);})]).finally(()=>clearTimeout(timer));
}
async function chromeTranslate(q,target) {
  if(!("Translator" in self))return "";
  const options={sourceLanguage:"vi",targetLanguage:target==="zh"?"zh":target};
  try {
    let session=chromeSessions.get(target);
    if(!session) {
      const status=await self.Translator.availability(options);
      if(status==="unavailable")return "";
      if(status!=="available"&&!navigator.userActivation?.isActive)return "";
      session=self.Translator.create(options);
      chromeSessions.set(target,session);
      session.catch(()=>chromeSessions.delete(target));
    }
    const engine=await session;
    const translated=(await engine.translate(q)).trim();
    if(!translated||translated.length>120||translated.startsWith("-")||
      (target==="zh"&&!/[\u3400-\u9fff]/.test(translated)))return "";
    return translated;
  } catch {return "";}
}
function beginTranslation() {
  clearTimeout(keywordTimer);
  const q=$("query").value.trim();
  if(!q)return Promise.resolve();
  if(activeTranslation&&activeQuery===q)return activeTranslation;
  const seq=++keywordSequence;activeQuery=q;
  const current=()=>seq===keywordSequence&&q===$("query").value.trim();
  const providers={};
  const apply=data=>{
    if(!current())return;
    for(const t of ["zh","en"]){
      if(!manualTerms.has(t)&&!$(t).value.trim()&&typeof data[t]==="string"&&data[t].trim()){
        $(t).value=data[t].slice(0,120);providers[t]=data.providers?.[t]||"";
      }
    }
  };
  const task=(async()=>{
    $("translation-info").textContent="Đang dịch sang Trung giản thể và Anh…";
    const cached=translationCache.get(q);
    if(cached)apply(cached);
    let missing=remainingTerms();
    if(missing.length)apply(await serverTranslation(q,missing,true));
    if(!current())return;
    missing=remainingTerms();
    if(missing.length&&"Translator" in self){
      $("translation-info").textContent="Đang dịch bằng Chrome; lần đầu có thể tải mô hình miễn phí…";
      const pairs=await Promise.all(missing.map(async t=>[t,await limited(chromeTranslate(q,t),10000)]));
      const data={providers:{}};
      for(const [t,value] of pairs){if(value){data[t]=value;data.providers[t]="chrome";}}
      apply(data);
    }
    if(!current())return;
    missing=remainingTerms();
    if(missing.length)apply(await serverTranslation(q,missing));
    if(!current())return;
    missing=remainingTerms();
    const filled=["zh","en"].filter(t=>$(t).value.trim());
    const names=[...new Set(Object.values(providers).map(v=>providerNames[v]).filter(Boolean))];
    if(filled.length===2){
      $("translation-info").textContent="Đã có bản dịch"+(names.length?" ("+names.join(", ")+")":"")+". Bạn có thể chỉnh sửa.";
      if(!manualTerms.size){translationCache.set(q,{zh:$("zh").value,en:$("en").value,providers});while(translationCache.size>100)translationCache.delete(translationCache.keys().next().value);}
    }else{
      $("translation-info").textContent=(filled.length?"Đã dịch một phần. ":"Chưa dịch được. ")+"API miễn phí có thể hết lượt; nhấn Dịch tự động để thử trên Chrome hoặc nhập thủ công.";
    }
  })();
  activeTranslation=task.catch(()=>{if(current())$("translation-info").textContent="Không dịch được. Bạn có thể nhập thủ công.";}).finally(()=>{if(seq===keywordSequence){activeTranslation=null;activeQuery="";}});
  return activeTranslation;
}
function resetTerms() {
  keywordSequence++;clearTimeout(keywordTimer);activeTranslation=null;activeQuery="";
  manualTerms=new Set();$("zh").value="";$("en").value="";
  $("translation-info").textContent=$("query").value.trim()?"Đang chờ dịch…":"Tự dịch Việt → Trung giản thể và Anh. Bạn có thể sửa bản dịch.";
}
$("query").addEventListener("input",()=>{resetTerms();if($("query").value.trim())keywordTimer=setTimeout(beginTranslation,750);});
for(const id of ["zh","en"]) $(id).addEventListener("input",()=>{manualTerms.add(id);});
$("translate-button").onclick=()=>{if($("query").value.trim()){for(const t of ["zh","en"])if(!$(t).value.trim())manualTerms.delete(t);beginTranslation();}};
document.querySelectorAll("[data-query]").forEach(b=>b.onclick=()=>{$("query").value=b.dataset.query;resetTerms();beginTranslation();$("query").focus();});
function compact(n, approx=false) {return typeof n==="number"?((approx?"~":"")+new Intl.NumberFormat("vi-VN",{notation:"compact",maximumFractionDigits:1}).format(n)):"—";}
function dateLabel(i) {if(i.date_label)return i.date_label;if(!i.created_at)return "";const d=new Date(typeof i.created_at==="number"?(i.created_at<1e12?i.created_at*1000:i.created_at):i.created_at);return Number.isNaN(d.getTime())?"":d.toLocaleDateString("vi-VN");}
function dateValue(i){if(!i.created_at)return null;const date=new Date(typeof i.created_at==="number"?(i.created_at<1e12?i.created_at*1000:i.created_at):i.created_at);return Number.isNaN(date.getTime())?null:date.getTime();}
function renderReports(reports) {
  const box=$("source-reports");box.replaceChildren();if(!reports.length)return;
  const grid=el("div","reports");
  for(const r of reports){const card=el("div","report"),top=el("div","report-top");top.append(el("strong","",labels[r.source]||r.source),el("span","tag "+(r.status==="ok"?"ok":""),r.status==="ok"?r.items.length+(r.retrieval==="web_index"?" link":" video"):statuses[r.status]||r.status));card.append(top,el("p","",r.message||("Từ khóa: "+r.query)+(r.local?" · Catbus cục bộ":"")+(r.cached?" · bộ nhớ đệm":"")),link(r.search_url,"Mở kết quả trên nguồn ↗"));if(r.index_url){card.append(el("div","index-link"));card.lastChild.append(link(r.index_url,"Tìm trên Google ↗"));}grid.append(card);}box.append(grid);
}
let activePlayer=null;
function closeInlinePlayer(restoreFocus=false){
  if(!activePlayer)return;
  const {card,thumb,panel,trigger,save}=activePlayer;
  activePlayer=null;
  // Detaching the iframe stops the media, even if playback is in progress.
  panel.remove();
  thumb.append(save);
  thumb.hidden=false;
  card.classList.remove("is-playing");
  trigger.setAttribute("aria-expanded","false");
  if(restoreFocus&&trigger.isConnected)trigger.focus({preventScroll:true});
}
function openInlinePlayer(item,card,thumb,trigger,save){
  const src=AffPlayer.embedUrl(item);
  if(!src)return;
  closeInlinePlayer();
  const panel=el("div","inline-player"),toolbar=el("div","inline-player-toolbar");
  toolbar.append(el("span","inline-player-source",labels[item.source]||item.source));
  const actions=el("div","inline-player-actions"),close=el("button","inline-player-close","Thu nhỏ");
  close.type="button";close.title="Dừng video và hiện ảnh bìa";close.setAttribute("aria-label","Thu nhỏ video");
  close.onclick=()=>closeInlinePlayer(true);
  actions.append(save,close);toolbar.append(actions);
  const frame=el("div","inline-player-frame"),iframe=el("iframe");
  iframe.title="Trình phát "+(labels[item.source]||item.source);
  iframe.allow="fullscreen; picture-in-picture; encrypted-media";
  iframe.allowFullscreen=true;
  iframe.referrerPolicy="strict-origin-when-cross-origin";
  iframe.src=src;frame.append(iframe);
  panel.append(toolbar,frame);
  thumb.hidden=true;
  card.insertBefore(panel,thumb);
  card.classList.add("is-playing");
  trigger.setAttribute("aria-expanded","true");
  activePlayer={card,thumb,panel,trigger,save};
  // A wider card can move onto the next grid row; keep the player in view.
  if(panel.getBoundingClientRect().bottom>window.innerHeight||panel.getBoundingClientRect().top<0){
    card.scrollIntoView({block:"nearest",behavior:"auto"});
  }
  close.focus({preventScroll:true});
}
function makeCard(i) {
  const card=el("article","video"),thumb=el("div","thumb","▶"),cover=el("img");if(safeLink(i.cover)){cover.src=i.cover;cover.alt="";cover.loading="lazy";cover.referrerPolicy="no-referrer";cover.onerror=()=>cover.remove();thumb.append(cover);}
  if(AffPlayer.embedUrl(i)){
    const play=el("button","thumb-play");
    play.type="button";play.title="Xem trực tiếp";play.setAttribute("aria-label","Xem trực tiếp: "+(i.title||"Video"));play.setAttribute("aria-expanded","false");
    const icon=el("span","play-icon","▶");icon.setAttribute("aria-hidden","true");
    play.append(icon,el("span","play-label","Xem ngay"));play.onclick=()=>openInlinePlayer(i,card,thumb,play,s);
    thumb.append(play);
  }
  const p=el("span","platform",labels[i.source]||i.source),s=el("button","save",saved.some(x=>x.id===i.id)?"★":"☆");s.type="button";s.title="Lưu hoặc bỏ lưu video";s.setAttribute("aria-label","Lưu hoặc bỏ lưu video");
  s.onclick=()=>{const exists=saved.some(x=>x.id===i.id);saved=exists?saved.filter(x=>x.id!==i.id):[i,...saved];persist();if(showSaved)render();else s.textContent=exists?"☆":"★";};thumb.append(p,s);
  const content=el("div","video-content");content.append(el("h3","",i.title),el("p","author",i.author||(i.retrieval==="web_index"?(i.kind==="unverified_post"?"Bài đăng · chưa xác nhận video":"Link video · chỉ mục web"):"Không rõ tác giả")));
  const metrics=el("div","metrics");for(const [key,name] of [["views","Lượt xem"],["likes","Lượt thích"],["comments","Bình luận"]]){const m=el("div");m.append(el("b","",compact(i[key],key==="views"&&i.views_estimated)),el("span","",name));metrics.append(m);}
  const bottom=el("div","video-bottom");bottom.append(el("span","",dateLabel(i)||"Không rõ ngày"),link(i.url,i.kind==="unverified_post"?"Mở bài đăng gốc ↗":"Xem video gốc ↗"));content.append(metrics,bottom);card.append(thumb,content);return card;
}
function render() {
  closeInlinePlayer();
  const data=[...(showSaved?saved:items)];const sort=$("sort").value;
  if(sort!=="default")data.sort((a,b)=>{const av=sort==="new"?dateValue(a):a[sort],bv=sort==="new"?dateValue(b):b[sort];return (bv??-1)-(av??-1);});
  $("result-grid").replaceChildren(...data.map(makeCard));$("empty").hidden=searching&&!showSaved||data.length>0;
  $("empty").querySelector("h3").textContent=showSaved?"Chưa lưu video nào":lastQuery?"Chưa nhận được video":"Chưa có video nào";
  $("empty").querySelector("p").textContent=showSaved?"Bấm ngôi sao trên video để lưu.":lastQuery?"Xem trạng thái từng nguồn hoặc mở kết quả trực tiếp trên nền tảng.":"Nhập tên sản phẩm để tìm video thực tế từ các nền tảng.";
  $("results-title").textContent=showSaved?"Video đã lưu":"Kết quả tìm kiếm";
  $("results-summary").textContent=showSaved?saved.length+" mục đã lưu":searching?"Đang tìm kiếm…":lastQuery?items.length+(items.some(i=>i.retrieval==="web_index")?" mục tham khảo · ":" video · ")+lastQuery:"Chọn nguồn và nhập từ khóa để bắt đầu.";
  $("export").disabled=data.length===0;
}
$("sort").onchange=render;
$("toggle-saved").onclick=()=>{showSaved=!showSaved;$("toggle-saved").classList.toggle("active",showSaved);$("source-reports").hidden=showSaved;render();};
$("export").onclick=()=>{const blob=new Blob([JSON.stringify(showSaved?saved:items,null,2)],{type:"application/json"});const url=URL.createObjectURL(blob),a=el("a");a.href=url;a.download="aff-video-links.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
$("search-form").onsubmit=async e=>{
  e.preventDefault();if(searching)return;
  const query=$("query").value.trim();if(!query||!enabled.size){$("results-summary").textContent="Nhập từ khóa và chọn ít nhất một nguồn.";return;}
  searching=true;showSaved=false;$("source-reports").hidden=false;$("toggle-saved").classList.remove("active");lastQuery=query;items=[];$("submit").disabled=true;$("submit").textContent="Đang tìm…";$("source-reports").replaceChildren();render();
  try {if(remainingTerms().length){$("submit").textContent="Đang dịch…";await beginTranslation();}if(query!==$("query").value.trim())throw Error("Keyword changed");$("submit").textContent="Đang tìm…";const results=await allSearch({query,zh:$("zh").value.trim(),en:$("en").value.trim(),sources:[...enabled],limit:Number($("limit").value)});items=results.flatMap(x=>x.items);renderReports(results);}
  catch {const msg=el("p","hint","Không thực hiện được tìm kiếm. Kiểm tra backend hoặc từ khóa.");$("source-reports").append(msg);}
  finally {searching=false;$("submit").disabled=false;$("submit").textContent="Tìm video ↗";render();}
};
persist();render();
