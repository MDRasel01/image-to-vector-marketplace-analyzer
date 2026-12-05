"use strict";
// VMIP frontend — talks to the real /api/v1 backend.
const API = "/api/v1";
const state = {
  asset: null,
  uploadedFile: null,
  localPreviewUrl: null,
  artifact: null,
  svgContent: null,
  rights: null,
  report: null,
  platforms: [],
  classification: null,
};

function userEmail(){ return localStorage.getItem("vmip_email") || "demo@vmip.local"; }
async function api(path, opts={}){
  const headers = Object.assign({"X-User-Email": userEmail()}, opts.headers||{});
  if(opts.json){ headers["Content-Type"]="application/json"; opts.body=JSON.stringify(opts.json); delete opts.json; }
  const r = await fetch(API+path, Object.assign({headers}, opts));
  const ct = r.headers.get("content-type")||"";
  const data = ct.includes("application/json") ? await r.json() : await r.text();
  if(!r.ok) throw new Error((data && (data.message || data.detail)) || r.statusText);
  return data;
}
function toast(msg){ const t=document.getElementById("toast"); t.textContent=msg; t.classList.remove("hidden"); setTimeout(()=>t.classList.add("hidden"),2600); }
function badge(s){ return `<span class="badge ${s}">${s}</span>`; }
function triggerBlobDownload(blob, filename){
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(()=>URL.revokeObjectURL(url), 1000);
}

// ---- navigation
document.querySelectorAll("#nav button").forEach(b=>{
  b.onclick=()=>{
    if(b.disabled) return;
    document.querySelectorAll("#nav button").forEach(x=>x.classList.remove("active"));
    b.classList.add("active");
    const v=b.dataset.view;
    document.querySelectorAll(".panel").forEach(p=>p.classList.toggle("active", p.dataset.panel===v));
    if(v==="dashboard") loadDashboard();
    if(v==="vectorize") refreshAnalysisHint();
    if(v==="rules") loadRules();
    if(v==="settings") loadSettings();
  };
});

// ---- dashboard
async function loadDashboard(){
  try{
    const meta = await api("/meta/versions");
    state.platforms = await api("/platforms");
    const projects = await api("/projects");
    const engineOk = meta.engines.some(e=>e.available);
    const connLive = meta.market_connectors.filter(c=>c.available).length;
    document.getElementById("dash-cards").innerHTML = `
      <div class="card"><div class="muted small">Vector engine</div><div class="big">${engineOk?"Ready":"Down"}</div><div class="small muted">${meta.engines.map(e=>e.name+(e.available?"✓":"✗")).join(" · ")}</div></div>
      <div class="card"><div class="muted small">Platforms</div><div class="big">${state.platforms.length}</div><div class="small muted">microstock + POD</div></div>
      <div class="card"><div class="muted small">Market connectors live</div><div class="big">${connLive}/${meta.market_connectors.length}</div><div class="small muted">unavailable shown honestly</div></div>
      <div class="card"><div class="muted small">Approval probability</div><div class="big">${meta.probability_enabled?"On":"Disabled"}</div><div class="small muted">until calibration gates pass</div></div>`;
    document.getElementById("dash-projects").innerHTML = projects.length
      ? projects.map(p=>`<div class="item"><b>${p.name}</b> <span class="small muted">· ${p.status} · ${p.id.slice(0,8)}</span></div>`).join("")
      : `<p class="muted">No projects yet. Go to Vectorize to start.</p>`;
  }catch(e){ toast("Dashboard: "+e.message); }
}

// ---- vectorize: upload
const dz=document.getElementById("dropzone"), fi=document.getElementById("fileInput");
dz.onclick=()=>fi.click();
["dragover","dragenter"].forEach(ev=>dz.addEventListener(ev,e=>{e.preventDefault();dz.classList.add("drag");}));
["dragleave","drop"].forEach(ev=>dz.addEventListener(ev,e=>{e.preventDefault();dz.classList.remove("drag");}));
dz.addEventListener("drop",e=>{ if(e.dataTransfer.files[0]) uploadFile(e.dataTransfer.files[0]); });
fi.onchange=()=>{ if(fi.files[0]) uploadFile(fi.files[0]); };

async function uploadFile(file){
  if(state.localPreviewUrl) URL.revokeObjectURL(state.localPreviewUrl);
  state.uploadedFile = file;
  state.localPreviewUrl = URL.createObjectURL(file);
  const fd=new FormData(); fd.append("file", file); fd.append("project_name", file.name);
  try{
    toast("Uploading & classifying…");
    const a = await api("/assets", {method:"POST", body:fd});
    state.asset=a; state.artifact=null; state.svgContent=null; state.rights=null; state.report=null; state.classification=a.classification;
    const c=a.classification||{};
    document.getElementById("uploadInfo").classList.remove("hidden");
    document.getElementById("uploadInfo").innerHTML=`
      <div class="row"><img src="${a.preview_url}" onerror="if(state.localPreviewUrl)this.src=state.localPreviewUrl" style="width:90px;height:90px;object-fit:contain" class="checker"/>
      <div><b>${file.name}</b><br><span class="small muted">${a.width}×${a.height}px · ${a.mime} · class: <b>${a.image_class}</b> (${c.confidence})</span>
      ${c.warning?`<div class="demoflag" style="margin-top:6px">${c.warning}</div>`:""}</div></div>`;
    document.getElementById("controls").classList.remove("hidden");
    if(c.recommended_preset) document.getElementById("preset").value=c.recommended_preset;
    document.getElementById("rightsState").textContent="Rights: not declared";
    document.getElementById("comparisonTable").innerHTML="";
    document.getElementById("platformDetail").innerHTML="";
    document.getElementById("reportActions").classList.add("hidden");
    refreshAnalysisHint();
  }catch(e){ toast("Upload failed: "+e.message); }
}

["filter_speckle","color_precision","corner_threshold"].forEach(id=>{
  const s=document.getElementById(id); s.oninput=()=>document.getElementById(id+"_v").textContent=s.value;
});
document.getElementById("rightsBtn").onclick=async()=>{
  const basis=prompt("Rights basis: original | licensed | public_domain | other","original");
  if(!basis) return;
  state.rights=basis;
  document.getElementById("rightsState").textContent="Rights: "+basis;
  try{
    await api(`/assets/${state.asset.id}/rights`,{method:"POST",json:{basis}});
    toast("Rights recorded");
  }catch(_){
    toast("Rights saved locally");
  }
};

// ---- vectorize: run
let pollTimer=null, currentJob=null;
document.getElementById("vectorizeBtn").onclick=async()=>{
  if(!state.asset && !state.uploadedFile) return toast("Upload an image first");
  const preset = document.getElementById("preset").value;
  const params={ filter_speckle:+document.getElementById("filter_speckle").value,
    color_precision:+document.getElementById("color_precision").value,
    corner_threshold:+document.getElementById("corner_threshold").value };
  const preprocess={ background:document.getElementById("background").value };
  try{
    document.getElementById("progress").classList.remove("hidden");
    document.getElementById("progressFill").style.width="20%";
    document.getElementById("progressState").textContent="vectorizing…";
    let job;
    try{
      job=await api("/vector-jobs",{method:"POST",json:{asset_id:state.asset.id, preset, params, preprocess}});
    }catch(err){
      if(!state.uploadedFile) throw err;
      // Serverless fallback: upload + vectorize in one request if asset_id was on another instance
      const fd=new FormData();
      fd.append("file", state.uploadedFile);
      fd.append("preset", preset);
      fd.append("params_json", JSON.stringify(params));
      fd.append("preprocess_json", JSON.stringify(preprocess));
      job=await api("/vectorize-direct",{method:"POST",body:fd});
      state.asset=Object.assign(state.asset||{}, {id: job.asset_id});
    }
    currentJob=job.id;
    document.getElementById("progressFill").style.width=(job.progress||0)+"%";
    document.getElementById("progressState").textContent=`${job.status} (${job.progress||0}%)`;
    if(job.status==="completed" && job.artifact_id){
      state.artifact=job.artifact_id;
      if(job.svg){
        state.svgContent=job.svg;
        renderArtifactSummary(job);
        renderPreview("side");
        document.querySelectorAll("[data-rtab]").forEach(b=>b.onclick=()=>{
          document.querySelectorAll("[data-rtab]").forEach(x=>x.classList.remove("active")); b.classList.add("active"); renderPreview(b.dataset.rtab);
        });
        refreshAnalysisHint();
      } else {
        await showResult(job.artifact_id);
      }
      toast("Vectorization complete");
    } else if(["failed","cancelled"].includes(job.status)){
      toast("Job "+job.status+(job.error?": "+job.error:""));
    } else {
      pollJob();
    }
  }catch(e){ toast(e.message); }
};
document.getElementById("cancelBtn").onclick=async()=>{ if(currentJob) await api(`/vector-jobs/${currentJob}/cancel`,{method:"POST"}); };

async function pollJob(){
  clearInterval(pollTimer);
  pollTimer=setInterval(async()=>{
    try{
      const j=await api(`/vector-jobs/${currentJob}`);
      document.getElementById("progressFill").style.width=(j.progress||0)+"%";
      document.getElementById("progressState").textContent=`${j.status} (${j.progress||0}%)`+(j.warnings&&j.warnings.length?` · ${j.warnings.join("; ")}`:"");
      if(["completed","failed","cancelled"].includes(j.status)){
        clearInterval(pollTimer);
        if(j.status==="completed"){ state.artifact=j.artifact_id; await showResult(j.artifact_id); toast("Vectorization complete"); }
        else toast("Job "+j.status+(j.error?": "+j.error:""));
      }
    }catch(e){ clearInterval(pollTimer); toast(e.message); }
  },500);
}

function renderArtifactSummary(a){
  const m=a.metrics||{};
  document.getElementById("result").classList.remove("hidden");
  document.getElementById("metrics").innerHTML=[
    ["paths",m.path_count],["shapes",m.shape_count],["nodes",m.node_count],
    ["colors",m.color_count],["size",(Math.round((m.estimated_svg_bytes||0)/102.4)/10)+" KB"],
    ["embedded raster",m.embedded_raster]
  ].map(([k,v])=>`<span>${k}: <b>${v}</b></span>`).join("");
  const checks=(a.validation_report&&a.validation_report.checks)||[];
  document.getElementById("validationChecks").innerHTML=checks.map(c=>
    `<div class="check">${badge(c.ok?"pass":(c.level==="blocker"?"fail":"warning"))}<div><b>${c.id}</b> <span class="muted">${c.level}</span><br>${c.message}</div></div>`).join("");
}

async function showResult(aid){
  const a=await api(`/vector-artifacts/${aid}`);
  if(a.svg){
    state.svgContent = a.svg;
  } else {
    try{ state.svgContent = await api(`/vector-artifacts/${aid}/svg`); }catch(_){}
  }
  renderArtifactSummary(a);
  renderPreview("side");
  document.querySelectorAll("[data-rtab]").forEach(b=>b.onclick=()=>{
    document.querySelectorAll("[data-rtab]").forEach(x=>x.classList.remove("active")); b.classList.add("active"); renderPreview(b.dataset.rtab);
  });
  refreshAnalysisHint();
}

async function renderPreview(tab){
  const area=document.getElementById("previewArea"); const aid=state.artifact; area.classList.remove("single");
  if(tab==="side"){
    const srcUrl = state.localPreviewUrl || (state.asset && state.asset.preview_url) || "";
    area.innerHTML=`<img src="${srcUrl}"><img src="${API}/vector-artifacts/${aid}/preview.png?width=512&_=${Date.now()}" onerror="this.style.display='none'">`;
  } else if(tab==="vector"){
    area.classList.add("single");
    if(state.svgContent){ area.innerHTML=state.svgContent; return; }
    try{
      const svg=await api(`/vector-artifacts/${aid}/svg`);
      state.svgContent=svg;
      area.innerHTML=svg;
    }catch(e){ toast("Preview failed: "+e.message); }
  } else {
    area.classList.add("single");
    try{
      const svg=await api(`/vector-artifacts/${aid}/outline.svg`);
      area.innerHTML=svg;
    }catch(e){
      if(state.svgContent) area.innerHTML=state.svgContent;
      else toast("Outline preview unavailable");
    }
  }
}

document.getElementById("refineBtn").onclick=async()=>{
  if(!state.artifact && !state.svgContent) return;
  try{
    let r;
    try{
      r=await api(`/vector-artifacts/${state.artifact}/refine`,{method:"POST",json:{}});
      state.artifact=r.id;
      if(r.svg) state.svgContent=r.svg;
      await showResult(r.id);
    }catch(err){
      if(!state.svgContent) throw err;
      r=await api("/vector-refine",{method:"POST",json:{svg:state.svgContent}});
      state.svgContent=r.svg;
      renderArtifactSummary(r);
      const activeTab=document.querySelector("[data-rtab].active")?.dataset.rtab || "vector";
      renderPreview(activeTab);
      refreshAnalysisHint();
    }
    toast(`Refined: -${r.refine_stats.removed_speckles} speckles, -${r.refine_stats.removed_duplicates} dup paths`);
  }catch(e){ toast(e.message); }
};

document.getElementById("downloadBtn").onclick=async()=>{
  if(!state.artifact && !state.svgContent) return toast("Vectorize an image first");
  const fmt=document.getElementById("exportFmt").value;
  const baseName=`vector_${(state.artifact||"export").slice(0,8)}`;

  // 100% reliable client-side SVG download when SVG content is cached
  if(fmt==="svg" && state.svgContent){
    triggerBlobDownload(new Blob([state.svgContent], {type:"image/svg+xml;charset=utf-8"}), `${baseName}.svg`);
    toast("Downloaded SVG");
    return;
  }

  // Try stateful artifact download first; fall back to stateless /vector-export if instance rotated
  try{
    const resp = await fetch(`${API}/vector-artifacts/${state.artifact}/download?format=${fmt}`, {
      headers: {"X-User-Email": userEmail()}
    });
    if(resp.ok){
      const blob = await resp.blob();
      triggerBlobDownload(blob, `${baseName}.${fmt}`);
      toast(`Downloaded ${fmt.toUpperCase()}`);
      return;
    }
  }catch(_){}

  if(!state.svgContent){
    return toast("Download failed: vector data not available");
  }
  try{
    toast(`Exporting ${fmt.toUpperCase()}…`);
    const resp = await fetch(`${API}/vector-export`, {
      method:"POST",
      headers:{"Content-Type":"application/json", "X-User-Email": userEmail()},
      body:JSON.stringify({svg: state.svgContent, format: fmt, filename: baseName})
    });
    if(!resp.ok){
      const err = await resp.json().catch(()=>({}));
      throw new Error(err.message || err.detail || resp.statusText);
    }
    const blob = await resp.blob();
    triggerBlobDownload(blob, `${baseName}.${fmt}`);
    toast(`Downloaded ${fmt.toUpperCase()}`);
  }catch(e){ toast("Download failed: "+e.message); }
};

document.getElementById("toAnalysis").onclick=()=>{
  const btn = document.getElementById("runAnalysisBtn");
  if(!btn.disabled) btn.click();
  document.getElementById("inlineAnalysis").scrollIntoView({behavior:"smooth", block:"nearest"});
};

// ---- inline platform analysis (beside Result)
function refreshAnalysisHint(){
  const btn=document.getElementById("runAnalysisBtn");
  if(state.artifact || state.svgContent){
    const label = state.artifact ? state.artifact.slice(0,8) : "ready";
    document.getElementById("analysisHint").textContent=`Artifact ready (${label}). Run analysis across all platforms.`;
    btn.disabled=false;
  } else {
    document.getElementById("analysisHint").textContent="Vectorize an image first, then run analysis. Scores show evidence, confidence and data coverage.";
    btn.disabled=true;
  }
}

document.getElementById("runAnalysisBtn").onclick=async()=>{
  if(!state.artifact && !state.svgContent) return;
  const kws=document.getElementById("metaKeywords").value.split(",").map(s=>s.trim()).filter(Boolean);
  const title=document.getElementById("metaTitle").value;
  try{
    toast("Running platform analysis…");
    const res=await api("/analysis-jobs",{
      method:"POST",
      json:{
        artifact_id: state.artifact || "stateless",
        metadata: {title, keywords: kws},
        svg_content: state.svgContent || null,
        image_class: state.asset ? state.asset.image_class : null,
        rights_declaration: state.rights || null,
      }
    });
    state.report=res.report;
    renderComparison(res.report);
    document.getElementById("reportActions").classList.remove("hidden");
  }catch(e){ toast("Analysis failed: "+e.message); }
};

document.getElementById("reportJsonBtn").onclick=()=>{
  if(!state.report) return toast("Run analysis first");
  const blob = new Blob([JSON.stringify(state.report, null, 2)], {type:"application/json"});
  triggerBlobDownload(blob, `report_${(state.artifact||"vmip").slice(0,8)}.json`);
};

document.getElementById("reportHtmlBtn").onclick=async()=>{
  if(!state.report) return toast("Run analysis first");
  try{
    const resp = await fetch(`${API}/reports/render-html`, {
      method:"POST",
      headers:{"Content-Type":"application/json", "X-User-Email": userEmail()},
      body:JSON.stringify(state.report)
    });
    if(!resp.ok) throw new Error(resp.statusText);
    const html = await resp.text();
    const url = URL.createObjectURL(new Blob([html], {type:"text/html;charset=utf-8"}));
    window.open(url, "_blank");
  }catch(e){ toast("Report HTML failed: "+e.message); }
};

function renderComparison(report){
  const rows=report.platforms.map(p=>{
    const r=p.readiness,o=p.market_opportunity;
    const opp=o.score==null?`<span class="muted">Insufficient data</span>`:`${o.score}/100 (${o.confidence})`;
    return `<tr class="clickable" data-slug="${p.platform.slug}">
      <td><b>${p.platform.name}</b><br><span class="small muted">${p.platform.marketplace_type}</span></td>
      <td>${r.score==null?"n/a":r.score+"/100"} ${badge(r.label)}</td>
      <td>${r.has_blocker?badge("blocked"):"—"}</td>
      <td>${o.score_type.replace("_"," ")}<br>${opp}</td>
      <td class="small muted">${r.probability_available?"available":"disabled"}</td></tr>`;
  }).join("");
  document.getElementById("comparisonTable").innerHTML=`
    <table><thead><tr><th>Platform</th><th>Readiness (index)</th><th>Blocker</th><th>Market opportunity</th><th>Approval prob.</th></tr></thead><tbody>${rows}</tbody></table>`;
  document.querySelectorAll("#comparisonTable tr.clickable").forEach(tr=>tr.onclick=()=>renderPlatformDetail(tr.dataset.slug));
  document.getElementById("platformDetail").innerHTML="";
}
function renderPlatformDetail(slug){
  const p=state.report.platforms.find(x=>x.platform.slug===slug); if(!p) return;
  const findings=p.findings.map(f=>{
    const st=f.status; const src=f.source_url?` · <a href="${f.source_url}" target="_blank">source</a>`:"";
    return `<div class="finding">${badge(st==="pass"?"pass":st==="fail"?"fail":st==="warning"?"warning":"unknown")}
      <b>${f.rule_title}</b> <small>(${f.category}/${f.severity}) · verify:${f.verification_status}${src}</small>
      <div class="small">${f.explanation}</div></div>`;
  }).join("");
  const rec=p.recommended_export||{};
  document.getElementById("platformDetail").innerHTML=`<div class="box">
    <h3>${p.platform.name} — findings</h3>
    <p class="small muted">${p.readiness.probability_note}</p>
    ${rec.format?`<p class="small">Recommended export: <b>${rec.format.toUpperCase()}</b> ${rec.note?("— "+rec.note):""}</p>`:""}
    <div>${findings}</div>
    <h3 style="margin-top:14px">Sources</h3>
    ${(p.sources||[]).map(s=>`<div class="small"><a href="${s.url}" target="_blank">${s.title}</a> — ${s.status}, checked ${s.checked_at||"n/a"}</div>`).join("")}
  </div>`;
}

// ---- rules
async function loadRules(){
  state.platforms = state.platforms.length?state.platforms:await api("/platforms");
  const tabs=document.getElementById("rulesPlatforms");
  tabs.innerHTML=state.platforms.map((p,i)=>`<button data-slug="${p.slug}" class="${i===0?"active":""}">${p.name}</button>`).join("");
  tabs.querySelectorAll("button").forEach(b=>b.onclick=()=>{
    tabs.querySelectorAll("button").forEach(x=>x.classList.remove("active")); b.classList.add("active"); showRules(b.dataset.slug);
  });
  if(state.platforms[0]) showRules(state.platforms[0].slug);
}
async function showRules(slug){
  try{
    const bundle=await api(`/platforms/${slug}/rules`);
    document.getElementById("rulesList").innerHTML=bundle.rules.map(r=>`
      <div class="rule">${badge(r.severity==="blocker"?"fail":r.severity==="warning"?"warning":"unknown")}
      <b>${r.rule_title}</b> <span class="badge ${r.verification_status==="verified"?"pass":"unknown"}">${r.verification_status}</span>
      <div class="small">${r.rule_text_summary}</div>
      <div class="meta">${r.category} · last verified ${r.last_verified_at||"n/a"} · <a href="${r.source_url}" target="_blank">official source</a></div>
      ${r.limitations?`<div class="meta">Limitation: ${r.limitations}</div>`:""}</div>`).join("");
  }catch(e){ toast(e.message); }
}

// ---- settings
async function loadSettings(){
  document.getElementById("userEmail").value=userEmail();
  document.getElementById("userEmail").onchange=e=>{ localStorage.setItem("vmip_email",e.target.value||"demo@vmip.local"); toast("Identity updated"); };
  try{
    const meta=await api("/meta/versions");
    document.getElementById("engineStatus").innerHTML=meta.engines.map(e=>`<div class="small">${badge(e.available?"pass":"unknown")} ${e.name} — ${e.version}</div>`).join("");
    document.getElementById("connectorStatus").innerHTML=meta.market_connectors.map(c=>`<div class="small">${badge(c.available?"pass":"unknown")} ${c.name} — ${c.state}</div>`).join("");
    document.getElementById("predictionStatus").innerHTML=`<div class="small">${badge(meta.probability_enabled?"pass":"unknown")} Approval probability ${meta.probability_enabled?"enabled":"disabled until calibrated outcome data exists"}</div>`;
  }catch(e){ toast(e.message); }
}

// init
const _params = new URLSearchParams(window.location.search);
if(_params.get("embed")==="1"){
  document.body.classList.add("embed-mode");
  document.querySelector('#nav button[data-view="vectorize"]')?.click();
} else {
  loadDashboard();
}
