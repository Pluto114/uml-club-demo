const state = {
  token: null,
  me: null,
  activeTab: null,
};

function $(sel){ return document.querySelector(sel); }
function el(tag, attrs={}, children=[]){
  const n = document.createElement(tag);
  Object.entries(attrs).forEach(([k,v])=>{
    if(k==="class") n.className=v;
    else if(k.startsWith("on") && typeof v==="function") n.addEventListener(k.slice(2), v);
    else if(k==="html") n.innerHTML=v;
    else n.setAttribute(k, v);
  });
  (Array.isArray(children)?children:[children]).filter(Boolean).forEach(c=>{
    if(typeof c==="string") n.appendChild(document.createTextNode(c));
    else n.appendChild(c);
  });
  return n;
}

function badgeForStatus(s){
  const ok = ["最终审批通过","活动初审通过"];
  const danger = ["初步审批不通过","最终审批不通过","活动初审不通过"];
  const warn = ["待初步审批","待最终审批","待修改","待活动审批","待老师审批"];
  let cls = "badge";
  if(ok.includes(s)) cls += " ok";
  else if(danger.includes(s)) cls += " danger";
  else if(warn.includes(s)) cls += " warn";
  return el("span",{class:cls},[s]);
}

async function api(path, opts={}){
  const headers = opts.headers || {};
  if(state.token) headers["Authorization"] = `Bearer ${state.token}`;
  opts.headers = headers;
  const res = await fetch(path, opts);
  const txt = await res.text();
  let data = null;
  try{ data = txt ? JSON.parse(txt) : null; }catch{ data = txt; }
  if(!res.ok){
    const msg = data?.detail || data || `请求失败 ${res.status}`;
    throw new Error(msg);
  }
  return data;
}

function setMeUI(){
  if(!state.me) return;
  $("#me").textContent = `${state.me.username} · ${state.me.role}${state.me.association_id?(" · assoc#"+state.me.association_id):""}`;
  $("#logoutBtn").style.display = "inline-flex";
}

function clearUI(){
  $("#tabs").innerHTML = "";
  $("#page").innerHTML = "";
}

function buildTabs(){
  const role = state.me.role;
  const tabs = [];

  // Everyone can view notices
  if(role==="MEMBER" || role==="PRESIDENT"){
    tabs.push({id:"assoc_apply", name:"申请新协会", render: renderAssocApply});
    tabs.push({id:"assoc_my", name:"我的新协会申请", render: renderMyAssocApps});
  }
  if(role==="PRESIDENT"){
    tabs.push({id:"event_apply", name:"申请大型活动", render: renderEventApply});
    tabs.push({id:"event_my", name:"我的活动申请", render: renderMyEventApps});
  }
  if(role==="MINISTER"){
    tabs.push({id:"assoc_prelim", name:"部长：初审新协会", render: renderMinisterAssocPrelim});
    tabs.push({id:"event_prelim", name:"部长：初审大型活动", render: renderMinisterEventPrelim});
    tabs.push({id:"approvals", name:"审批日志", render: renderApprovals});
  }
  if(role==="TEACHER"){
    tabs.push({id:"assoc_final", name:"老师：终审新协会", render: renderTeacherAssocFinal});
    tabs.push({id:"approvals", name:"审批日志", render: renderApprovals});
  }

  const nav = $("#tabs");
  tabs.forEach(t=>{
    const b = el("button",{class:"tab", onclick:()=>switchTab(t.id, tabs)},[t.name]);
    b.dataset.id = t.id;
    nav.appendChild(b);
  });
  switchTab(tabs[0]?.id, tabs);
}

function switchTab(id, tabs){
  state.activeTab = id;
  document.querySelectorAll(".tab").forEach(x=>{
    x.classList.toggle("active", x.dataset.id===id);
  });
  const t = tabs.find(x=>x.id===id);
  if(t) t.render();
}

async function renderNotices(){
  const list = $("#noticeList");
  list.innerHTML = "";
  const items = await api("/api/notices");
  if(!items.length){
    list.appendChild(el("div",{class:"muted"},"暂无公示"));
    return;
  }
  items.forEach(n=>{
    list.appendChild(el("div",{class:"item"},[
      el("h4",{},[n.title]),
      el("div",{class:"meta"},[`协会：${n.association_name} · 创建：${new Date(n.created_at).toLocaleString()} · 公示截止：${new Date(n.publish_due_at).toLocaleString()}`]),
      el("div",{},[n.content]),
    ]));
  });
}

function renderAssocApply(){
  const page = $("#page");
  page.innerHTML = "";
  page.appendChild(el("h2",{},["UC001 申请新协会"]));
  page.appendChild(el("p",{class:"muted"},["提交新协会成立申请，系统生成状态“待初步审批”的申请记录。附件限制：PDF/JPG ≤ 10MB。"]));

  const form = el("form",{class:"grid2"});
  form.appendChild(el("label",{},["协会名称", el("input",{name:"name", required:true, placeholder:"如：ACM协会"})]));
  form.appendChild(el("label",{},["协会类型(可选)", el("input",{name:"type", placeholder:"学术类/文体类..."})]));
  form.appendChild(el("label",{style:"grid-column:1/-1"},["协会描述(可选)", el("textarea",{name:"description", placeholder:"协会宗旨、活动计划..."})]));
  form.appendChild(el("label",{style:"grid-column:1/-1"},["初始成员(可选，逗号分隔)", el("input",{name:"initial_members", placeholder:"张三,李四,..."})]));
  form.appendChild(el("label",{style:"grid-column:1/-1"},["指导老师(可选)", el("input",{name:"advisor", placeholder:"XX老师"})]));
  form.appendChild(el("label",{style:"grid-column:1/-1"},["附件(PDF/JPG，可多选)", el("input",{name:"attachments", type:"file", multiple:true, accept:".pdf,.jpg,.jpeg"})]));

  const msg = el("span",{class:"muted"});
  const row = el("div",{class:"row"},[
    el("button",{class:"btn primary", type:"submit"},["提交申请"]),
    msg,
  ]);
  form.appendChild(row);

  form.addEventListener("submit", async (e)=>{
    e.preventDefault();
    msg.textContent = "提交中...";
    try{
      const fd = new FormData(form);
      const res = await api("/api/associations/applications", {method:"POST", body: fd});
      msg.textContent = `提交成功：${res.app_id}（${res.status}）`;
    }catch(err){
      msg.textContent = "失败：" + err.message;
    }
  });

  page.appendChild(form);
}

async function renderMyAssocApps(){
  const page = $("#page");
  page.innerHTML = "";
  page.appendChild(el("h2",{},["我的新协会申请"]));
  const list = el("div",{class:"list"});
  page.appendChild(list);

  const items = await api("/api/associations/applications/my");
  if(!items.length){
    list.appendChild(el("div",{class:"muted"},"暂无申请"));
    return;
  }
  items.forEach(a=>{
    const atts = (a.attachments||[]).map(x=>el("a",{href:x.url, target:"_blank"},[x.original_name]));
    list.appendChild(el("div",{class:"item"},[
      el("h4",{},[`${a.app_id} · ${a.name} `, badgeForStatus(a.status)]),
      el("div",{class:"meta"},[`创建：${new Date(a.created_at).toLocaleString()} · 申请人：${a.applicant_username}`]),
      a.prelim_comment?el("div",{class:"muted"},[`初审意见：${a.prelim_comment}`]):null,
      a.final_comment?el("div",{class:"muted"},[`终审意见：${a.final_comment}`]):null,
      atts.length?el("div",{},["附件：", ...atts.map((x,i)=> i?[" · ",x]:x).flat()]):null
    ]));
  });
}

async function renderMinisterAssocPrelim(){
  const page = $("#page");
  page.innerHTML = "";
  page.appendChild(el("h2",{},["UC002 部长初审新协会"]));
  page.appendChild(el("p",{class:"muted"},["默认展示状态为“待初步审批”的申请。可选择：通过 / 初步审批不通过 / 待修改。"]));

  const items = await api("/api/associations/applications");
  if(!items.length){
    page.appendChild(el("div",{class:"muted"},"暂无待初审申请"));
    return;
  }

  items.forEach(a=>{
    const box = el("div",{class:"item"});
    box.appendChild(el("h4",{},[`${a.app_id} · ${a.name} `, badgeForStatus(a.status)]));
    box.appendChild(el("div",{class:"meta"},[`创建：${new Date(a.created_at).toLocaleString()} · 申请人：${a.applicant_username}`]));
    box.appendChild(el("div",{class:"muted"},[a.description || "（无描述）"]));

    const atts = (a.attachments||[]).map(x=>el("a",{href:x.url, target:"_blank"},[x.original_name]));
    if(atts.length) box.appendChild(el("div",{},["附件：", ...atts.map((x,i)=> i?[" · ",x]:x).flat()]));

    const comment = el("input",{placeholder:"审批意见(可选)"});
    const msg = el("span",{class:"muted"});
    const row = el("div",{class:"row"},[
      el("button",{class:"btn ok", onclick: async()=>doReview(a.app_id,"通过",comment.value,msg)},["通过"]),
      el("button",{class:"btn danger", onclick: async()=>doReview(a.app_id,"初步审批不通过",comment.value,msg)},["不通过"]),
      el("button",{class:"btn", onclick: async()=>doReview(a.app_id,"待修改",comment.value,msg)},["退回修改"]),
      comment,
      msg,
    ]);
    box.appendChild(row);
    page.appendChild(box);
  });

  async function doReview(app_id, decision, comment, msgEl){
    msgEl.textContent = "提交中...";
    try{
      const fd = new FormData();
      fd.append("decision", decision);
      fd.append("comment", comment || "");
      const res = await api(`/api/associations/applications/${app_id}/prelim_review`, {method:"POST", body: fd});
      msgEl.textContent = `完成：${res.status}`;
      renderMinisterAssocPrelim();
    }catch(err){
      msgEl.textContent = "失败：" + err.message;
    }
  }
}

async function renderTeacherAssocFinal(){
  const page = $("#page");
  page.innerHTML = "";
  page.appendChild(el("h2",{},["UC003 老师终审新协会"]));
  page.appendChild(el("p",{class:"muted"},["默认展示状态为“待最终审批”的申请。可选择：批准成立 / 不予批准。批准后系统创建协会档案并生成公示。"]));

  const items = await api("/api/associations/applications");
  if(!items.length){
    page.appendChild(el("div",{class:"muted"},"暂无待终审申请"));
    return;
  }

  items.forEach(a=>{
    const box = el("div",{class:"item"});
    box.appendChild(el("h4",{},[`${a.app_id} · ${a.name} `, badgeForStatus(a.status)]));
    box.appendChild(el("div",{class:"meta"},[`创建：${new Date(a.created_at).toLocaleString()} · 申请人：${a.applicant_username}`]));
    box.appendChild(el("div",{class:"muted"},[a.description || "（无描述）"]));

    const comment = el("input",{placeholder:"终审意见(可选)"});
    const msg = el("span",{class:"muted"});
    const row = el("div",{class:"row"},[
      el("button",{class:"btn ok", onclick: async()=>doReview(a.app_id,"批准成立",comment.value,msg)},["批准成立"]),
      el("button",{class:"btn danger", onclick: async()=>doReview(a.app_id,"不予批准",comment.value,msg)},["不予批准"]),
      comment,
      msg,
    ]);
    box.appendChild(row);
    page.appendChild(box);
  });

  async function doReview(app_id, decision, comment, msgEl){
    msgEl.textContent = "提交中...";
    try{
      const fd = new FormData();
      fd.append("decision", decision);
      fd.append("comment", comment || "");
      const res = await api(`/api/associations/applications/${app_id}/final_review`, {method:"POST", body: fd});
      msgEl.textContent = `完成：${res.status}${res.created_association?(" · 已创建协会："+res.created_association):""}`;
      renderTeacherAssocFinal();
      renderNotices();
    }catch(err){
      msgEl.textContent = "失败：" + err.message;
    }
  }
}

function renderEventApply(){
  const page = $("#page");
  page.innerHTML = "";
  page.appendChild(el("h2",{},["UC004 会长申请大型活动"]));
  page.appendChild(el("p",{class:"muted"},["预算>2000需填写经费说明；活动日期必须在未来且不得与学校重大活动冲突。"]));

  const form = el("form",{class:"grid2"});
  form.appendChild(el("label",{},["活动名称", el("input",{name:"name", required:true, placeholder:"如：新生迎新晚会"})]));
  form.appendChild(el("label",{},["主题(可选)", el("input",{name:"theme", placeholder:"青春/科技..."})]));
  form.appendChild(el("label",{},["形式(可选)", el("input",{name:"form", placeholder:"比赛/晚会/讲座..."})]));
  form.appendChild(el("label",{},["预计人数(可选)", el("input",{name:"expected_people", type:"number", min:"0", placeholder:"100"})]));
  form.appendChild(el("label",{},["活动开始时间(ISO)", el("input",{name:"start_at", required:true, placeholder:"2026-01-10T09:00"})]));
  form.appendChild(el("label",{},["时长(小时)", el("input",{name:"duration_hours", type:"number", step:"0.5", value:"2"})]));
  form.appendChild(el("label",{style:"grid-column:1/-1"},["活动详情(可选)", el("textarea",{name:"detail", placeholder:"策划案摘要..."})]));
  form.appendChild(el("label",{style:"grid-column:1/-1"},["备用方案(可选)", el("textarea",{name:"backup_plan"})]));
  form.appendChild(el("label",{},["场地第一志愿(可选)", el("input",{name:"venue_1", placeholder:"体育馆"})]));
  form.appendChild(el("label",{},["场地第二志愿(可选)", el("input",{name:"venue_2", placeholder:"礼堂"})]));
  form.appendChild(el("label",{},["预算(元)", el("input",{name:"budget", type:"number", step:"0.01", value:"0"})]));
  form.appendChild(el("label",{style:"grid-column:1/-1"},["预算明细(可选)", el("textarea",{name:"budget_detail"})]));
  form.appendChild(el("label",{style:"grid-column:1/-1"},["预算>2000 详细说明(budget_reason)", el("textarea",{name:"budget_reason", placeholder:"经费使用说明..."})]));
  form.appendChild(el("label",{},["需要宣传支持？", el("select",{name:"need_publicity"},[
    el("option",{value:"false"},["否"]),
    el("option",{value:"true"},["是"]),
  ])]));
  form.appendChild(el("label",{},["安全责任人(可选)", el("input",{name:"safety_responsible"})]));
  form.appendChild(el("label",{style:"grid-column:1/-1"},["安全预案(可选)", el("textarea",{name:"safety_plan"})]));
  form.appendChild(el("label",{style:"grid-column:1/-1"},["附件(可多选)", el("input",{name:"attachments", type:"file", multiple:true})]));

  const msg = el("span",{class:"muted"});
  const row = el("div",{class:"row"},[
    el("button",{class:"btn primary", type:"submit"},["提交活动申请"]),
    msg,
  ]);
  form.appendChild(row);

  form.addEventListener("submit", async (e)=>{
    e.preventDefault();
    msg.textContent = "提交中...";
    try{
      const fd = new FormData(form);
      // normalize bool
      const need = fd.get("need_publicity");
      fd.set("need_publicity", need === "true" ? "true" : "false");
      const res = await api("/api/events/applications", {method:"POST", body: fd});
      msg.textContent = `提交成功：${res.app_id}（${res.status}）`;
    }catch(err){
      msg.textContent = "失败：" + err.message;
    }
  });

  page.appendChild(form);
}

async function renderMyEventApps(){
  const page = $("#page");
  page.innerHTML = "";
  page.appendChild(el("h2",{},["我的活动申请"]));
  const list = el("div",{class:"list"});
  page.appendChild(list);

  const items = await api("/api/events/applications/my");
  if(!items.length){
    list.appendChild(el("div",{class:"muted"},"暂无申请"));
    return;
  }
  items.forEach(a=>{
    const atts = (a.attachments||[]).map(x=>el("a",{href:x.url, target:"_blank"},[x.original_name]));
    list.appendChild(el("div",{class:"item"},[
      el("h4",{},[`${a.app_id} · ${a.name} `, badgeForStatus(a.status)]),
      el("div",{class:"meta"},[`协会：${a.association_name} · 创建：${new Date(a.created_at).toLocaleString()} · 开始：${new Date(a.start_at).toLocaleString()}`]),
      el("div",{class:"muted"},[`预算：${a.budget} 元 · 场地：${a.venue_1||"-"} / ${a.venue_2||"-"}${a.venue_hold_until?(" · 预占至："+new Date(a.venue_hold_until).toLocaleString()):""}`]),
      a.minister_comment?el("div",{class:"muted"},[`审批意见：${a.minister_comment}`]):null,
      atts.length?el("div",{},["附件：", ...atts.map((x,i)=> i?[" · ",x]:x).flat()]):null
    ]));
  });
}

async function renderMinisterEventPrelim(){
  const page = $("#page");
  page.innerHTML = "";
  page.appendChild(el("h2",{},["UC005 部长初审大型活动"]));
  page.appendChild(el("p",{class:"muted"},["默认展示状态为“待活动审批”的申请。决策：批准(≤2000) / 提交老师审批 / 不批准。审批会记录操作者/时间/IP。"]));

  const items = await api("/api/events/applications");
  if(!items.length){
    page.appendChild(el("div",{class:"muted"},"暂无待审批活动"));
    return;
  }

  items.forEach(a=>{
    const box = el("div",{class:"item"});
    box.appendChild(el("h4",{},[`${a.app_id} · ${a.name} `, badgeForStatus(a.status)]));
    box.appendChild(el("div",{class:"meta"},[`协会：${a.association_name} · 申请人：${a.applicant_username} · 开始：${new Date(a.start_at).toLocaleString()} · 预算：${a.budget}元`]));
    box.appendChild(el("div",{class:"muted"},[`场地：${a.venue_1||"-"} / ${a.venue_2||"-"} · 详情：${a.detail? a.detail.slice(0,120):"（无）"}`]));

    const atts = (a.attachments||[]).map(x=>el("a",{href:x.url, target:"_blank"},[x.original_name]));
    if(atts.length) box.appendChild(el("div",{},["附件：", ...atts.map((x,i)=> i?[" · ",x]:x).flat()]));

    const comment = el("input",{placeholder:"审批意见(可选)"});
    const msg = el("span",{class:"muted"});
    const row = el("div",{class:"row"},[
      el("button",{class:"btn ok", onclick: async()=>doReview(a.app_id,"批准",comment.value,msg)},["批准(≤2000)"]),
      el("button",{class:"btn", onclick: async()=>doReview(a.app_id,"提交老师审批",comment.value,msg)},["提交老师审批"]),
      el("button",{class:"btn danger", onclick: async()=>doReview(a.app_id,"不批准",comment.value,msg)},["不批准"]),
      comment,
      msg,
    ]);
    box.appendChild(row);
    page.appendChild(box);
  });

  async function doReview(app_id, decision, comment, msgEl){
    msgEl.textContent = "提交中...";
    try{
      const fd = new FormData();
      fd.append("decision", decision);
      fd.append("comment", comment || "");
      const res = await api(`/api/events/applications/${app_id}/prelim_review`, {method:"POST", body: fd});
      msgEl.textContent = `完成：${res.status}${res.venue_hold_until?(" · 预占至："+new Date(res.venue_hold_until).toLocaleString()):""}`;
      renderMinisterEventPrelim();
    }catch(err){
      msgEl.textContent = "失败：" + err.message;
    }
  }
}

async function renderApprovals(){
  const page = $("#page");
  page.innerHTML = "";
  page.appendChild(el("h2",{},["审批日志（操作者/时间/IP）"]));
  const items = await api("/api/approvals");
  if(!items.length){
    page.appendChild(el("div",{class:"muted"},"暂无日志"));
    return;
  }
  const table = el("table",{class:"table"});
  table.appendChild(el("thead",{},[
    el("tr",{},[
      el("th",{},["时间"]),
      el("th",{},["对象"]),
      el("th",{},["动作"]),
      el("th",{},["决策"]),
      el("th",{},["操作者"]),
      el("th",{},["IP"]),
    ])
  ]));
  const tb = el("tbody");
  items.forEach(r=>{
    tb.appendChild(el("tr",{},[
      el("td",{},[new Date(r.created_at).toLocaleString()]),
      el("td",{},[`${r.target_type}:${r.target_id}`]),
      el("td",{},[r.action]),
      el("td",{},[r.decision]),
      el("td",{},[`${r.operator_username} (${r.operator_role})`]),
      el("td",{},[r.ip || "-"]),
    ]));
  });
  table.appendChild(tb);
  page.appendChild(table);
}

async function bootstrap(){
  // login
  $("#loginForm").addEventListener("submit", async (e)=>{
    e.preventDefault();
    const fd = new FormData(e.target);
    $("#loginMsg").textContent = "登录中...";
    try{
      const res = await api("/api/auth/login", {method:"POST", body: fd});
      state.token = res.access_token;
      state.me = await api("/api/me");
      $("#loginPanel").style.display = "none";
      $("#appPanel").style.display = "block";
      setMeUI();
      clearUI();
      buildTabs();
      renderNotices();
    }catch(err){
      $("#loginMsg").textContent = "登录失败：" + err.message;
    }
  });

  $("#logoutBtn").addEventListener("click", ()=>{
    state.token = null;
    state.me = null;
    $("#loginPanel").style.display = "block";
    $("#appPanel").style.display = "none";
    $("#me").textContent = "";
    $("#logoutBtn").style.display = "none";
    $("#loginMsg").textContent = "";
    clearUI();
  });

  // preload notices (anonymous ok)
  try{ await renderNotices(); }catch{}
}

bootstrap();
