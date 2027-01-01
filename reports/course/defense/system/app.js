"use strict";
const $ = id => document.getElementById(id);
const titles = {"2k":"独立事件 2K","4k":"独立事件 4K",mix:"完整综合 4K"};
const fmt = n => Number(n).toLocaleString("en-US");
const escapeHtml = s => String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
let catalog, sid, mode="2k", shown, running=false, historyRows={}, lastQuery="", locationBefore=0;
const matchTerm = () => $("filter").value.trim().toLowerCase();
function highlight(text){
  const word=matchTerm();
  if(!word)return escapeHtml(text);
  let out="",offset=0,index, lower=text.toLowerCase();
  while ((index=lower.indexOf(word,offset))!==-1){
    out+=escapeHtml(text.slice(offset,index))+"<mark>"+escapeHtml(text.slice(index,index+word.length))+"</mark>";
    offset=index+word.length;
  }
  return out+escapeHtml(text.slice(offset));
}
function blank(title,text,extra=""){
  return '<div class="blank"><strong>'+escapeHtml(title)+'</strong>'+escapeHtml(text)+extra+'</div>';
}
function controls(){
  const known=catalog[sid].queries.includes($("query").value.trim());
  document.querySelectorAll("[data-mode]").forEach(b=>{
    b.classList.toggle("active",b.dataset.mode===mode);
    b.disabled=running||(b.dataset.mode==="mix"&&!known);
    b.setAttribute("aria-pressed",b.dataset.mode===mode?"true":"false");
  });
  document.querySelectorAll("nav button,#examples,#run").forEach(b=>b.disabled=running);
  $("query").readOnly=running||!!archive;
  $("condition").textContent=archive?"离线记录 · 推断提示":!known&&$("query").value.trim()?"自定义问题 · 仅检索证据":mode==="mix"?"归档输入 · 推断提示":"实时检索 · 推断提示";
  $("run").innerHTML=(running?"处理中":archive||mode==="mix"?"查看记录":known?"检索记忆":"检索证据")+" <span>↵</span>";
}
function suggestions(){
  $("picker").hidden=true;
  $("picker").replaceChildren();
  for(const text of catalog[sid].queries){
    const b=document.createElement("button"); b.textContent=text;
    b.onclick=()=>pick(text);
    $("picker").append(b);
  }
}
function pick(q){
  $("query").value=q; $("picker").hidden=true; controls();
  if(!archive)$("query").focus();
  lookup();
}
function choose(id){
  sid=id; const c=catalog[sid]; lastQuery=""; shown=null;historyRows={};
  if(mode==="mix")mode="4k";
  $("pair").textContent=c.name;
  $("meta").textContent=sid+"　/　"+fmt(c.turns)+" 条原消息";
  $("query").value="";$("filter").value=""; $("filter").disabled=true;
  $("query").placeholder=archive?"从右上角选择一个实验问题":"输入英文问题，或从右上角选择实验问题";
  for(const b of $("sessions").children)b.classList.toggle("active",b.dataset.id===id);
  $("reply").innerHTML=blank("在这段对话里提问",archive?"选择已有问题，然后切换检索方案。":"输入自己的问题检索事件。选择实验原题还可查看对应的模型回答。",
    '<button id="suggest"></button>');
  $("suggest").textContent=c.queries[0]; $("suggest").onclick=()=>pick(c.queries[0]);
  $("eTitle").textContent="证据列表";
  $("cards").innerHTML=blank(fmt(c.size)+" 条事件","从 "+c.name+" 的对话中抽取。选择证据可查看原始消息。");
  controls();suggestions();
}
async function lookup(){
  if(running)return;
  const question=$("query").value.trim();
  if(!question){
    if(archive)$("picker").hidden=false;
    else $("query").focus();
    return;
  }
  if(lastQuery!==question){historyRows={};$("filter").value="";}
  lastQuery=question;
  running=true;controls();shown=null;
  $("filter").disabled=true;
  $("reply").innerHTML=blank(archive?"正在读取记录…":"正在检索记忆…",archive?"读取已保存的实验结果。":mode==="mix"?"读取已存档的完整综合。":"先合并向量和关键词候选，再按预算装入完整事件。");
  $("eTitle").textContent="证据列表";
  $("cards").innerHTML=blank("正在整理证据","仅在当前会话中查找。");
  try{
    if(archive)shown=archive.items[sid][question][mode];
    else{
      const response=await fetch("/lookup",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({sid,question,mode})});
      const obj=await response.json();
      if(!response.ok)throw Error(obj.error || "请求失败");
      shown=obj;
    }
    const n=shown.events.length-(mode==="mix"?5:0);
    const blocks=n+" 条事件"+(mode==="mix"?" ＋ 5 段综合":"");
    historyRows[mode]=[blocks,shown.input];
    const prev=Object.entries(historyRows).map(([id,[ev,k]])=>'<div class="row '+(id===mode?"current":"")+'"><span>'+titles[id]+'</span><span>'+ev+'</span><span>'+(k?fmt(k):"—")+'</span></div>').join("");
    const size=mode==="2k"?2048:4096;
    $("reply").innerHTML='<div class="line"><h2>'+(shown.answer?"模型回答":"检索结果")+'</h2><span class="tag">'+(shown.answer?"DeepSeek Flash · 回放":"本地检索")+'</span></div>'+
      '<div class="answer">'+escapeHtml(shown.answer||"自定义问题仅展示现场检索结果。可在右侧查看各条事件及其来源。")+'</div>'+
      '<div class="readout"><div class="usage">证据用量<strong>'+fmt(shown.tokens)+' / '+fmt(size)+'</strong></div>'+
      '<div class="track"><div style="width:'+shown.tokens*100/size+'%"></div></div>'+
      '<div class="summary"><div><small>'+(shown.pool?"候选事件":"完整综合")+'</small><strong>'+(shown.pool||5)+'</strong></div><div><small>入选事件</small><strong>'+n+'</strong></div><div><small>实际输入词元</small><strong>'+(shown.input?fmt(shown.input):"—")+'</strong></div></div></div>'+
      '<div class="log"><b>当前问题　/　已查看的方案与实际输入</b>'+prev+'</div>';
    $("reply").scrollTop=0;$("filter").disabled=false;list();
  }catch(e){
    $("reply").innerHTML=blank("未能加载结果",e.message);
    $("cards").innerHTML="";
  }finally{running=false;controls();}
}
function meta(e,i){
  return '<div class="top"><b>E'+(i+1)+'</b><strong>'+escapeHtml(e.by)+'</strong><small>'+escapeHtml(e.when)+'</small></div>';
}
function list(scroll=0){
  if(!shown)return;
  const root=$("cards"); root.replaceChildren();
  const term=matchTerm();
  shown.events.forEach((e,i)=>{
    if(term&&!e.text.toLowerCase().includes(term)&&("e"+(i+1))!==term)return;
    const b=document.createElement("button"); b.className="item"; b.dataset.index=i;
    let text=e.text, at=term?text.toLowerCase().indexOf(term):-1;
    if(at>85)text="…"+text.slice(at-60);
    b.innerHTML=meta(e,i)+"<p>"+highlight(text)+"</p>";
    b.onclick=()=>{locationBefore=root.scrollTop;detail(i)};
    root.append(b);
  });
  const n=root.children.length;
  $("eTitle").textContent=term?"匹配 "+n+" / "+shown.events.length:"证据列表 · "+n;
  if(!n)root.innerHTML=blank("入选证据中没有匹配项","这里只搜索入选证据，可以切换预算或更换关键词。");
  root.scrollTop=scroll;
}
function detail(i){
  const e=shown.events[i],term=matchTerm();
  const relevant=e.refs.filter(t=>term&&t.text.toLowerCase().includes(term));
  const refs=relevant.length?relevant:e.refs;
  const root=$("cards");
  $("eTitle").textContent="证据详情";
  const turns=refs.map(t=>'<div class="source"><div class="top"><strong>'+escapeHtml(t.id+"　"+t.by)+'</strong><small>'+escapeHtml(t.when)+'</small></div><p>'+highlight(t.text)+'</p></div>').join("");
  root.innerHTML='<div class="detail"><button id="back">← 返回证据列表</button>'+meta(e,i)+'<div class="body"><p>'+highlight(e.text)+'</p></div><h3>'+
  (e.refs.length===1?"原始消息":relevant.length?"匹配的来源消息 · "+relevant.length:"关联来源消息 · "+refs.length)+'</h3>'+turns+'</div>';
  $("back").onclick=()=>list(locationBefore);
  root.scrollTop=0;
  const found=root.querySelector(".body mark"); if(found)root.querySelector(".body").scrollTop=found.offsetTop-root.querySelector(".body").offsetTop-25;
}
async function start(){
  catalog=archive?archive.catalog:await (await fetch("/catalog")).json();
  const ids=Object.keys(catalog).sort();
  $("live").textContent=archive?"离线回放 · 已保存的实验记录":"本地检索 · 历史回答回放";
  $("total").textContent=ids.length+" 个会话";
  $("allEvents").textContent=fmt(ids.reduce((n,id)=>n+catalog[id].size,0))+" 条结构化事件";
  $("scope").textContent=archive?"原库规模 · 仅含六题回放":"仅使用本机数据";
  for(const id of ids){
    const c=catalog[id], b=document.createElement("button"); b.dataset.id=id;
    b.innerHTML='<i>'+id.split("-")[1]+'</i><div><strong>'+escapeHtml(c.name)+'</strong><small>'+fmt(c.size)+' 条事件</small></div>';
    b.onclick=()=>choose(id);$("sessions").append(b);
  }
  $("ask").onsubmit=e=>{e.preventDefault();lookup()};
  $("filter").oninput=()=>list();
  $("query").oninput=()=>{
    if(mode==="mix"&&!catalog[sid].queries.includes($("query").value.trim()))mode="4k";
    if(shown&&lastQuery!==$("query").value.trim()){
      shown=null;$("filter").value="";$("filter").disabled=true;
      $("reply").innerHTML=blank("问题已修改","按回车键重新检索。");$("cards").replaceChildren();$("eTitle").textContent="证据列表";
    }
    controls();
  };
  if(archive){$("query").required=false;$("query").onclick=()=>{$("picker").hidden=false};}
  $("examples").onclick=()=>{$("picker").hidden=!$("picker").hidden};
  document.addEventListener("click",e=>{if(!e.target.closest("#picker,#examples")&&!(archive&&e.target.id==="query"))$("picker").hidden=true});
  document.addEventListener("keydown",e=>{if(e.key==="Escape")$("picker").hidden=true});
  for(const b of document.querySelectorAll("[data-mode]"))b.onclick=()=>{
    mode=b.dataset.mode;controls(); if($("query").value.trim())lookup();
  };
  choose(ids[0]);
}
start().catch(e=>{$("reply").innerHTML=blank("启动失败",e.message)});
