"use strict";
const $ = id => document.getElementById(id);
const labels = {douyin:"Douyin",xhs:"Xiaohongshu",kuaishou:"Kuaishou",bilibili:"Bilibili",tiktok:"TikTok",youtube:"YouTube"};
const statuses = {ok:"Có kết quả",empty:"Trống",auth:"Cần đăng nhập",restricted:"Bị giới hạn",setup:"Chưa cài đặt",network:"Lỗi kết nối",upstream:"Lỗi nguồn",unsupported:"Chưa hỗ trợ"};
const enabled = new Set(["douyin","xhs","youtube"]);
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
fetch("/api/health").then(r=>r.json()).then(data=>{$("health").textContent=data.catbus_installed?"● Catbus đã cài":"○ Chưa cài Catbus";$("health").classList.toggle("ready",data.catbus_installed);}).catch(()=>{$("health").textContent="Không kết nối backend";});
async function expandKeywords() {
  clearTimeout(keywordTimer);const seq=++keywordSequence;const q=$("query").value.trim();
  if(!q){$("zh").value="";$("en").value="";return;}
  try {const r=await fetch("/api/keywords?q="+encodeURIComponent(q));const k=await r.json();if(seq!==keywordSequence||q!==$("query").value.trim())return;
    $("zh").value=k.zh;$("en").value=k.en;$("translation-info").textContent=k.translated?"Đã gợi ý từ khóa Trung/Anh. Bạn có thể chỉnh sửa.":"Chưa có bản dịch trong từ điển. Hãy nhập từ khóa tiếng Trung/Anh để tăng độ chính xác.";
  } catch {}
}
$("query").addEventListener("input",()=>{keywordSequence++;clearTimeout(keywordTimer);$("zh").value="";$("en").value="";keywordTimer=setTimeout(expandKeywords,300);});
for(const id of ["zh","en"]) $(id).addEventListener("input",()=>{keywordSequence++;clearTimeout(keywordTimer);});
document.querySelectorAll("[data-query]").forEach(b=>b.onclick=()=>{$("query").value=b.dataset.query;expandKeywords();$("query").focus();});
function compact(n, approx=false) {return typeof n==="number"?((approx?"~":"")+new Intl.NumberFormat("vi-VN",{notation:"compact",maximumFractionDigits:1}).format(n)):"—";}
function dateLabel(i) {if(i.date_label)return i.date_label;if(!i.created_at)return "";const d=new Date(typeof i.created_at==="number"?(i.created_at<1e12?i.created_at*1000:i.created_at):i.created_at);return Number.isNaN(d.getTime())?"":d.toLocaleDateString("vi-VN");}
function dateValue(i){if(!i.created_at)return null;const date=new Date(typeof i.created_at==="number"?(i.created_at<1e12?i.created_at*1000:i.created_at):i.created_at);return Number.isNaN(date.getTime())?null:date.getTime();}
function renderReports(reports) {
  const box=$("source-reports");box.replaceChildren();if(!reports.length)return;
  const grid=el("div","reports");
  for(const r of reports){const card=el("div","report"),top=el("div","report-top");top.append(el("strong","",labels[r.source]||r.source),el("span","tag "+(r.status==="ok"?"ok":""),r.status==="ok"?r.items.length+" video":statuses[r.status]||r.status));card.append(top,el("p","",r.message||("Từ khóa: "+r.query)+(r.cached?" · bộ nhớ đệm":"")),link(r.search_url,"Mở kết quả trên nguồn ↗"));grid.append(card);}box.append(grid);
}
function makeCard(i) {
  const card=el("article","video"),thumb=el("div","thumb","▶"),cover=el("img");if(safeLink(i.cover)){cover.src=i.cover;cover.alt="";cover.loading="lazy";cover.referrerPolicy="no-referrer";cover.onerror=()=>cover.remove();thumb.append(cover);}
  const p=el("span","platform",labels[i.source]||i.source),s=el("button","save",saved.some(x=>x.id===i.id)?"★":"☆");s.type="button";s.title="Lưu hoặc bỏ lưu video";s.setAttribute("aria-label","Lưu hoặc bỏ lưu video");
  s.onclick=()=>{const exists=saved.some(x=>x.id===i.id);saved=exists?saved.filter(x=>x.id!==i.id):[i,...saved];persist();render();};thumb.append(p,s);
  const content=el("div","video-content");content.append(el("h3","",i.title),el("p","author",i.author||"Không rõ tác giả"));
  const metrics=el("div","metrics");for(const [key,name] of [["views","Lượt xem"],["likes","Lượt thích"],["comments","Bình luận"]]){const m=el("div");m.append(el("b","",compact(i[key],key==="views"&&i.views_estimated)),el("span","",name));metrics.append(m);}
  const bottom=el("div","video-bottom");bottom.append(el("span","",dateLabel(i)||"Không rõ ngày"),link(i.url,"Xem video gốc ↗"));content.append(metrics,bottom);card.append(thumb,content);return card;
}
function render() {
  const data=[...(showSaved?saved:items)];const sort=$("sort").value;
  if(sort!=="default")data.sort((a,b)=>{const av=sort==="new"?dateValue(a):a[sort],bv=sort==="new"?dateValue(b):b[sort];return (bv??-1)-(av??-1);});
  $("result-grid").replaceChildren(...data.map(makeCard));$("empty").hidden=searching&&!showSaved||data.length>0;
  $("empty").querySelector("h3").textContent=showSaved?"Chưa lưu video nào":lastQuery?"Chưa nhận được video":"Chưa có video nào";
  $("empty").querySelector("p").textContent=showSaved?"Bấm ngôi sao trên video để lưu.":lastQuery?"Xem trạng thái từng nguồn hoặc mở kết quả trực tiếp trên nền tảng.":"Nhập tên sản phẩm để tìm video thực tế từ các nền tảng.";
  $("results-title").textContent=showSaved?"Video đã lưu":"Kết quả tìm kiếm";
  $("results-summary").textContent=showSaved?saved.length+" video đã lưu":searching?"Đang tìm kiếm…":lastQuery?items.length+" video · "+lastQuery:"Chọn nguồn và nhập từ khóa để bắt đầu.";
  $("export").disabled=data.length===0;
}
$("sort").onchange=render;
$("toggle-saved").onclick=()=>{showSaved=!showSaved;$("toggle-saved").classList.toggle("active",showSaved);$("source-reports").hidden=showSaved;render();};
$("export").onclick=()=>{const blob=new Blob([JSON.stringify(showSaved?saved:items,null,2)],{type:"application/json"});const url=URL.createObjectURL(blob),a=el("a");a.href=url;a.download="aff-video-links.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
$("search-form").onsubmit=async e=>{
  e.preventDefault();if(searching)return;
  const query=$("query").value.trim();if(!query||!enabled.size){$("results-summary").textContent="Nhập từ khóa và chọn ít nhất một nguồn.";return;}
  searching=true;showSaved=false;$("source-reports").hidden=false;$("toggle-saved").classList.remove("active");lastQuery=query;items=[];$("submit").disabled=true;$("submit").textContent="Đang tìm…";$("source-reports").replaceChildren();render();
  try {const r=await fetch("/api/search",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({query,zh:$("zh").value.trim(),en:$("en").value.trim(),sources:[...enabled],limit:Number($("limit").value)})});if(!r.ok)throw Error("Search failed");const data=await r.json();items=data.results.flatMap(x=>x.items);renderReports(data.results);}
  catch {const msg=el("p","hint","Không thực hiện được tìm kiếm. Kiểm tra backend hoặc từ khóa.");$("source-reports").append(msg);}
  finally {searching=false;$("submit").disabled=false;$("submit").textContent="Tìm video ↗";render();}
};
persist();render();
