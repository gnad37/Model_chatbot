// Frontend controller for AI-Assisted Technical Reporting Workbench, Survey, Corpus, and Dashboard

const state = {
  tasks: [],
  scenarios: [],
  activeScenario: null,
  timerA: { running: false, elapsed: 0, interval: null, startedOnce: false },
  timerB: { running: false, elapsed: 0, interval: null, startedOnce: false },
  activeDocId: null,
};

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderChunkBody(text) {
  // Render Markdown tables cleanly while preserving surrounding prose
  const lines = String(text || "").split(/\r?\n/);
  let html = "";
  let inTable = false;
  let tableRows = [];

  const flushTable = () => {
    if (!tableRows.length) return;
    let tbl = '<table class="md-table">';
    tableRows.forEach((rawLine, idx) => {
      const cells = rawLine.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map(c => c.trim());
      if (cells.every(c => /^:?-{2,}:?$/.test(c.replace(/\s+/g, "")))) return;
      const tag = idx === 0 ? "th" : "td";
      tbl += "<tr>" + cells.map(c => `<${tag}>${escapeHtml(c)}</${tag}>`).join("") + "</tr>";
    });
    tbl += "</table>";
    html += tbl;
    tableRows = [];
    inTable = false;
  };

  for (const line of lines) {
    const t = line.trim();
    if (t.startsWith("|") && t.endsWith("|")) {
      inTable = true;
      tableRows.push(t);
    } else {
      if (inTable) flushTable();
      if (t) {
        html += `<div>${escapeHtml(line)}</div>`;
      }
    }
  }
  if (inTable) flushTable();
  return html;
}

function linkifyCitations(text, prefix = "wb") {
  const escaped = escapeHtml(text);
  return escaped.replace(/\[\s*([A-Za-z]{2,8}\d+_C\d+(?:\s*,\s*[A-Za-z]{2,8}\d+_C\d+)*)\s*\]/g, (_, group) => {
    const chips = group.split(",").map(s => s.trim().toUpperCase()).filter(Boolean).map(upper =>
      `<button type="button" class="cite-chip" data-chunk="${upper}" data-target="${prefix}">[${upper}]</button>`
    );
    return chips.join(" ");
  });
}

function highlightEvidenceChunk(chunkId, prefix = "wb") {
  const containerId = prefix === "sv" ? "sv-ref-list" : "evidence-list";
  const container = document.getElementById(containerId);
  if (!container) return;
  container.querySelectorAll(".evidence-card").forEach(el => el.classList.remove("highlight"));
  const target = container.querySelector(`[data-evidence-id="${chunkId}"]`);
  if (target) {
    target.classList.add("highlight");
    target.scrollIntoView({ behavior: "smooth", block: "center" });
  }
}

document.addEventListener("click", (e) => {
  const chip = e.target.closest(".cite-chip");
  if (chip) {
    highlightEvidenceChunk(chip.dataset.chunk, chip.dataset.target || "wb");
  }
});

// ================= TAB SWITCHING =================
document.querySelectorAll(".tab-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");

    if (btn.dataset.tab === "dashboard") loadDashboard();
    if (btn.dataset.tab === "corpus") loadCorpus();
    if (btn.dataset.tab === "survey" && state.scenarios.length === 0) loadSurveyScenarios();
  });
});

// ================= HEALTH & INIT =================
async function loadHealth() {
  try {
    const res = await fetch("/api/health");
    const h = await res.json();
    document.getElementById("health-pills").innerHTML = `
      <span class="pill">LLM: ${escapeHtml(h.llm_provider)}</span>
      <span class="pill">Emb: ${escapeHtml(h.embedding_backend)}</span>
      <span class="pill">NLI: ${escapeHtml(h.nli_backend)}</span>
      <span class="pill">Kho: ${h.doc_count} docs / ${h.chunk_count} chunks</span>
      <span class="pill">Khảo sát: ${h.survey_count} lượt</span>
    `;
  } catch (err) {
    document.getElementById("health-pills").innerHTML = `<span class="pill">Lỗi kết nối API</span>`;
  }
}

async function loadTasks() {
  const res = await fetch("/api/tasks");
  state.tasks = await res.json();
  const sel = document.getElementById("task-select");
  state.tasks.forEach(t => {
    const opt = document.createElement("option");
    opt.value = t.task_id;
    opt.textContent = `[${t.task_id}] (${t.report_type}) ${t.query.slice(0, 95)}...`;
    sel.appendChild(opt);
  });
  sel.addEventListener("change", () => {
    const found = state.tasks.find(x => x.task_id === sel.value);
    if (found) document.getElementById("query-input").value = found.query;
  });
}

// ================= TAB 1: WORKBENCH =================
document.querySelectorAll(".seg-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".seg-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    const v = btn.dataset.view;
    const split = document.getElementById("reports-container");
    const bCard = document.getElementById("baseline-card");
    const pCard = document.getElementById("proposed-card");
    if (v === "split") {
      split.classList.remove("single-col");
      bCard.classList.remove("hidden");
      pCard.classList.remove("hidden");
    } else if (v === "proposed") {
      split.classList.add("single-col");
      bCard.classList.add("hidden");
      pCard.classList.remove("hidden");
    } else {
      split.classList.add("single-col");
      bCard.classList.remove("hidden");
      pCard.classList.add("hidden");
    }
  });
});

document.getElementById("btn-toggle-shadow").addEventListener("click", () => {
  document.getElementById("baseline-shadow").classList.toggle("hidden");
});

function renderEvidenceList(containerId, evidenceMap) {
  const el = document.getElementById(containerId);
  const items = Object.values(evidenceMap || {});
  if (!items.length) {
    el.innerHTML = `<p class="empty-state">Chưa có đoạn tham chiếu.</p>`;
    return;
  }
  el.innerHTML = items.map(ev => `
    <div class="evidence-card" data-evidence-id="${escapeHtml(ev.chunk_id)}">
      <div class="evidence-head">
        <span class="badge badge-blue">[${escapeHtml(ev.chunk_id)}]</span>
        <span class="meta-text">${escapeHtml(ev.section_title || ev.doc_title)}</span>
      </div>
      <div class="meta-text" style="margin-bottom:4px;"><strong>${escapeHtml(ev.doc_title)}</strong></div>
      <div class="evidence-text">${renderChunkBody(ev.text)}</div>
    </div>
  `).join("");
}

function renderReportClaims(report, showVerification) {
  if (!report.claims || !report.claims.length) {
    return `<div class="evidence-text">${escapeHtml(report.report_markdown)}</div>`;
  }
  const bySection = {};
  report.claims.forEach(cl => {
    const sec = cl.section || "Nội dung báo cáo";
    if (!bySection[sec]) bySection[sec] = [];
    bySection[sec].push(cl);
  });

  let html = "";
  for (const [sec, claims] of Object.entries(bySection)) {
    html += `<h4 class="report-section-title">${escapeHtml(sec)}</h4>`;
    for (const cl of claims) {
      if (!showVerification) {
        html += `<div class="claim-item">${escapeHtml(cl.text)}</div>`;
      } else {
        const badgeCls = cl.status === "VERIFIED" ? "badge-green" : (cl.status === "WARNING" ? "badge-amber" : "badge-red");
        const sugBtn = cl.suggested_chunk_id
          ? `<button type="button" class="cite-chip" data-chunk="${escapeHtml(cl.suggested_chunk_id)}" data-target="wb">Gợi ý: [${escapeHtml(cl.suggested_chunk_id)}]</button>`
          : "";
        const errTags = (cl.error_codes || []).map(e => `<span class="badge badge-red">${escapeHtml(e)}</span>`).join(" ");
        html += `
          <div class="claim-item status-${escapeHtml(cl.status)}">
            <div>${linkifyCitations(cl.text, "wb")}</div>
            <div class="claim-diag">
              <span class="badge ${badgeCls}">${escapeHtml(cl.status)}</span>
              <span>NLI: <strong>${escapeHtml(cl.nli_label)}</strong> (${((cl.nli_scores?.entailment || 0) * 100).toFixed(0)}%)</span>
              <span>Sim: <strong>${(cl.similarity_score || 0).toFixed(2)}</strong></span>
              <span>Số liệu: <strong>${escapeHtml(cl.numeric_status)}</strong></span>
              ${errTags}
              ${sugBtn}
            </div>
            <div class="meta-text" style="margin-top:3px;">${escapeHtml(cl.reason)}</div>
          </div>
        `;
      }
    }
  }
  return html;
}

document.getElementById("btn-run-compare").addEventListener("click", async () => {
  const query = document.getElementById("query-input").value.trim();
  if (query.length < 5) {
    alert("Vui lòng nhập yêu cầu báo cáo tối thiểu 5 ký tự.");
    return;
  }
  const btn = document.getElementById("btn-run-compare");
  btn.disabled = true;
  btn.textContent = "Đang chạy truy xuất & kiểm chứng...";

  try {
    const taskId = document.getElementById("task-select").value || null;
    const res = await fetch("/api/generate/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, task_id: taskId }),
    });
    const data = await res.json();
    const b = data.baseline;
    const p = data.proposed;

    // Input validation banner
    const ivBanner = document.getElementById("input-val-banner");
    if (p.input_validation.status === "WARNING" && p.input_validation.warnings.length) {
      ivBanner.textContent = "Cảnh báo đầu vào: " + p.input_validation.warnings.join(" | ");
      ivBanner.classList.remove("hidden");
    } else {
      ivBanner.classList.add("hidden");
    }

    // KPIs
    const kpiBox = document.getElementById("compare-kpis");
    kpiBox.classList.remove("hidden");
    const bm = b.metrics, pm = p.metrics;
    const items = [
      ["Quality (Chất lượng)", pm.quality_score, bm.quality_score],
      ["Accuracy (Độ chính xác)", pm.accuracy_score, bm.accuracy_score],
      ["Traceability (Truy vết)", pm.traceability_score, bm.traceability_score],
      ["Overall Score", pm.overall_score, bm.overall_score],
      ["Faithfulness (Trung thực)", pm.faithfulness, bm.faithfulness],
      ["Citation Coverage", pm.citation_coverage, bm.citation_coverage],
    ];
    kpiBox.innerHTML = items.map(([lbl, pv, bv]) => `
      <div class="kpi-card">
        <div class="kpi-label">${lbl}</div>
        <div class="kpi-vals">
          <span class="kpi-main">${(pv * 100).toFixed(1)}%</span>
          <span class="kpi-sub">Baseline: ${(bv * 100).toFixed(1)}%</span>
        </div>
      </div>
    `).join("");

    document.getElementById("baseline-meta").textContent = `${b.llm_mode} • ${b.retrieved_chunks.length} chunks • ${b.latency_ms} ms`;
    document.getElementById("proposed-meta").textContent = `${p.llm_mode} • ${p.retrieved_chunks.length} chunks • ${p.latency_ms} ms`;

    document.getElementById("baseline-body").innerHTML = renderReportClaims(b, false);
    document.getElementById("baseline-shadow").innerHTML = `<h4>Kết quả Audit ngầm (so sánh định lượng)</h4>` + renderReportClaims(b, true);

    const vs = p.verification_summary;
    document.getElementById("proposed-verif-pills").innerHTML = `
      <span class="badge badge-green">VERIFIED: ${vs.verified_count}</span>
      <span class="badge badge-amber">WARNING: ${vs.warning_count}</span>
      <span class="badge badge-red">ERROR: ${vs.error_count}</span>
    `;
    document.getElementById("proposed-body").innerHTML = renderReportClaims(p, true);

    renderEvidenceList("evidence-list", data.evidence_map);
    document.getElementById("evidence-count").textContent = `${Object.keys(data.evidence_map).length} đoạn`;
  } catch (err) {
    alert("Lỗi khi chạy đối chứng: " + err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Chạy đối chứng Baseline vs Proposed";
  }
});

// Live Sandbox Verification
document.getElementById("btn-run-verify").addEventListener("click", async () => {
  const txt = document.getElementById("verify-input").value.trim();
  if (txt.length < 5) return;
  const res = await fetch("/api/verify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ report_text: txt }),
  });
  const data = await res.json();
  document.getElementById("verify-output").innerHTML = renderReportClaims(
    { claims: data.claims, report_markdown: txt },
    true
  );
  if (Object.keys(data.evidence_map).length) {
    renderEvidenceList("evidence-list", data.evidence_map);
    document.getElementById("evidence-count").textContent = `${Object.keys(data.evidence_map).length} đoạn`;
  }
});

// ================= TAB 2: SURVEY A/B & MTTV =================
function formatSec(sec) {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

function resetTimers() {
  ["A", "B"].forEach(k => {
    const t = state[`timer${k}`];
    if (t.interval) clearInterval(t.interval);
    state[`timer${k}`] = { running: false, elapsed: 0, interval: null, startedOnce: false };
    document.getElementById(`timer-${k.toLowerCase()}-display`).textContent = "00:00";
    document.getElementById(`btn-start-${k.toLowerCase()}`).disabled = false;
    document.getElementById(`btn-stop-${k.toLowerCase()}`).disabled = true;
  });
}

function startTimer(which) {
  const other = which === "A" ? "B" : "A";
  if (state[`timer${other}`].running) stopTimer(other);

  const t = state[`timer${which}`];
  if (t.running) return;
  t.running = true;
  t.startedOnce = true;
  document.getElementById(`btn-start-${which.toLowerCase()}`).disabled = true;
  document.getElementById(`btn-stop-${which.toLowerCase()}`).disabled = false;

  t.interval = setInterval(() => {
    t.elapsed += 1;
    document.getElementById(`timer-${which.toLowerCase()}-display`).textContent = formatSec(t.elapsed);
  }, 1000);

  renderSurveyClaims(which);
}

function stopTimer(which) {
  const t = state[`timer${which}`];
  if (t.interval) clearInterval(t.interval);
  t.running = false;
  document.getElementById(`btn-stop-${which.toLowerCase()}`).disabled = true;
  document.getElementById(`btn-start-${which.toLowerCase()}`).disabled = false;
}

document.getElementById("btn-start-a").addEventListener("click", () => startTimer("A"));
document.getElementById("btn-stop-a").addEventListener("click", () => stopTimer("A"));
document.getElementById("btn-start-b").addEventListener("click", () => startTimer("B"));
document.getElementById("btn-stop-b").addEventListener("click", () => stopTimer("B"));

async function loadSurveyScenarios() {
  const res = await fetch("/api/survey/scenarios");
  state.scenarios = await res.json();
  const sel = document.getElementById("sv-scenario");
  sel.innerHTML = "";
  state.scenarios.forEach(s => {
    const opt = document.createElement("option");
    opt.value = s.scenario_id;
    opt.textContent = `${s.scenario_id}: ${s.title}`;
    sel.appendChild(opt);
  });
  if (state.scenarios.length) {
    selectScenario(state.scenarios[0].scenario_id);
  }
}

function selectScenario(scnId) {
  const scn = state.scenarios.find(s => s.scenario_id === scnId);
  if (!scn) return;
  state.activeScenario = scn;
  resetTimers();
  document.getElementById("sv-result-box").classList.add("hidden");
  document.getElementById("sv-claims-a").innerHTML = `Nhấn <strong>Bắt đầu kiểm Bản A</strong> để hiển thị 5 nhận định và kích hoạt đồng hồ MTTV.`;
  document.getElementById("sv-claims-b").innerHTML = `Nhấn <strong>Bắt đầu kiểm Bản B</strong> để hiển thị 5 nhận định và kích hoạt đồng hồ MTTV.`;

  const evMap = {};
  scn.reference_chunks.forEach(c => { evMap[c.chunk_id] = c; });
  renderEvidenceList("sv-ref-list", evMap);
  document.getElementById("sv-ref-badge").textContent = `${scn.reference_chunks.length} đoạn`;
}

function renderSurveyClaims(which) {
  const scn = state.activeScenario;
  if (!scn) return;
  const claims = which === "A" ? scn.version_a_claims : scn.version_b_claims;
  const container = document.getElementById(`sv-claims-${which.toLowerCase()}`);

  container.innerHTML = claims.map((c, idx) => {
    let verifBadge = "";
    if (c.verification) {
      const v = c.verification;
      const bCls = v.status === "VERIFIED" ? "badge-green" : (v.status === "WARNING" ? "badge-amber" : "badge-red");
      verifBadge = `
        <div class="claim-diag" style="margin-bottom:4px;">
          <span class="badge ${bCls}">Verification: ${escapeHtml(v.status)}</span>
          <span class="meta-text">${escapeHtml(v.reason)}</span>
        </div>`;
    }
    return `
      <div class="sv-claim-row">
        <div><strong>Nhận định ${idx + 1}:</strong> ${linkifyCitations(c.text, "sv")}</div>
        ${verifBadge}
        <div class="sv-radios">
          <label><input type="radio" name="sv-${which}-${c.claim_id}" value="accurate" /> (i) Chính xác hoàn toàn</label>
          <label><input type="radio" name="sv-${which}-${c.claim_id}" value="inaccurate" /> (ii) Sai lệch số liệu / đơn vị</label>
          <label><input type="radio" name="sv-${which}-${c.claim_id}" value="unsupported_or_misattributed" /> (iii) Thiếu căn cứ / Sai nguồn</label>
        </div>
      </div>
    `;
  }).join("");
}

document.getElementById("sv-scenario").addEventListener("change", (e) => selectScenario(e.target.value));
document.getElementById("btn-reload-survey").addEventListener("click", loadSurveyScenarios);

document.getElementById("btn-submit-survey").addEventListener("click", async () => {
  const scn = state.activeScenario;
  if (!scn) return;
  const pid = document.getElementById("sv-participant").value.trim();
  if (pid.length < 2) {
    alert("Vui lòng nhập Mã người tham gia / MSSV.");
    return;
  }
  stopTimer("A");
  stopTimer("B");

  const collectRatings = (which, claims) => {
    const out = [];
    for (const c of claims) {
      const checked = document.querySelector(`input[name="sv-${which}-${c.claim_id}"]:checked`);
      if (!checked) return null;
      out.push({ claim_id: c.claim_id, user_label: checked.value });
    }
    return out;
  };

  const claimsA = collectRatings("A", scn.version_a_claims);
  const claimsB = collectRatings("B", scn.version_b_claims);
  if (!claimsA || !claimsB) {
    alert("Vui lòng hoàn thành đánh dấu tất cả 5 nhận định ở cả Bản A và Bản B.");
    return;
  }

  const payload = {
    participant_id: pid,
    role_group: document.getElementById("sv-role").value,
    scenario_id: scn.scenario_id,
    shown_as_a: scn.shown_as_a,
    shown_as_b: scn.shown_as_b,
    mttv_a_seconds: Math.max(1, state.timerA.elapsed || 15),
    mttv_b_seconds: Math.max(1, state.timerB.elapsed || 15),
    claims_a: claimsA,
    claims_b: claimsB,
    rubric_a: {
      quality: Number(document.getElementById("rub-a-qual").value),
      accuracy: Number(document.getElementById("rub-a-acc").value),
      traceability: Number(document.getElementById("rub-a-trace").value),
    },
    rubric_b: {
      quality: Number(document.getElementById("rub-b-qual").value),
      accuracy: Number(document.getElementById("rub-b-acc").value),
      traceability: Number(document.getElementById("rub-b-trace").value),
    },
    verification_workflow_helpfulness: Number(document.getElementById("sv-wf-help").value),
    cognitive_load_reduction: Number(document.getElementById("sv-cog-load").value),
    trust_in_system: Number(document.getElementById("sv-trust").value),
    preferred_version: document.getElementById("sv-pref").value,
    open_feedback: document.getElementById("sv-feedback").value.trim(),
  };

  const res = await fetch("/api/survey/submit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const result = await res.json();
  const ub = result.unblinded;
  const box = document.getElementById("sv-result-box");
  box.className = "alert success";
  box.classList.remove("hidden");
  box.innerHTML = `
    <strong>Đã lưu phản hồi khảo sát (#${result.total_submissions}) thành công!</strong><br/>
    • Giải mật ẩn danh: <strong>Bản A = ${ub.version_a_was.toUpperCase()}</strong> (Độ chính xác phát hiện lỗi: ${(ub.accuracy_a * 100).toFixed(0)}%, MTTV: ${payload.mttv_a_seconds}s) |
      <strong>Bản B = ${ub.version_b_was.toUpperCase()}</strong> (Độ chính xác phát hiện lỗi: ${(ub.accuracy_b * 100).toFixed(0)}%, MTTV: ${payload.mttv_b_seconds}s)
  `;
  loadHealth();
});

// ================= TAB 3: CORPUS MANAGER =================
async function loadCorpus() {
  const res = await fetch("/api/corpus");
  const data = await res.json();
  document.getElementById("doc-list-count").textContent = data.documents.length;
  const listEl = document.getElementById("doc-list");
  listEl.innerHTML = data.documents.map(d => `
    <div class="doc-item ${state.activeDocId === d.doc_id ? "active" : ""}" data-doc-id="${escapeHtml(d.doc_id)}">
      <div><span class="badge badge-blue">${escapeHtml(d.doc_id)}</span> <strong>${escapeHtml(d.title)}</strong></div>
      <div class="meta-text">${escapeHtml(d.category)} • v${escapeHtml(d.version)} • ${d.chunk_count} chunks</div>
    </div>
  `).join("");

  listEl.querySelectorAll(".doc-item").forEach(el => {
    el.addEventListener("click", () => loadDocumentDetail(el.dataset.docId));
  });
}

async function loadDocumentDetail(docId) {
  state.activeDocId = docId;
  const res = await fetch(`/api/corpus/${docId}`);
  const data = await res.json();
  document.getElementById("doc-detail-title").textContent = `[${data.document.doc_id}] ${data.document.title}`;
  const evMap = {};
  data.chunks.forEach(c => { evMap[c.chunk_id] = c; });
  renderEvidenceList("doc-chunks-view", evMap);
  loadCorpus();
}

document.getElementById("upload-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const inp = document.getElementById("corpus-file-input");
  if (!inp.files.length) {
    alert("Chọn một tệp .md, .txt hoặc .pdf trước.");
    return;
  }
  const fd = new FormData();
  fd.append("file", inp.files[0]);
  const res = await fetch("/api/corpus/upload", { method: "POST", body: fd });
  const data = await res.json();
  const statusBox = document.getElementById("upload-status");
  if (res.ok) {
    statusBox.className = "alert success";
    statusBox.classList.remove("hidden");
    statusBox.textContent = `Đã tải lên '${data.filename}' và cập nhật chỉ mục (${data.doc_count} docs, ${data.chunk_count} chunks).`;
    inp.value = "";
    loadCorpus();
    loadHealth();
  } else {
    statusBox.className = "alert";
    statusBox.classList.remove("hidden");
    statusBox.textContent = data.detail || "Lỗi tải tệp.";
  }
});

// ================= TAB 4: DASHBOARD =================
async function loadDashboard() {
  const [expRes, svRes] = await Promise.all([
    fetch("/api/experiments/summary"),
    fetch("/api/survey/stats"),
  ]);
  const exp = await expRes.json();
  const sv = await svRes.json();

  if (exp.available) {
    document.getElementById("exp-meta").textContent =
      `N = ${exp.task_count} tác vụ | LLM: ${exp.llm_mode} | Embedding: ${exp.embedding_backend} | NLI: ${exp.nli_backend}`;

    const byName = {};
    (exp.summary_comparison || []).forEach(r => { byName[r.metric] = r; });

    const kpiKeys = [
      ["quality_score", "Quality (Chất lượng)"],
      ["accuracy_score", "Accuracy (Độ chính xác)"],
      ["traceability_score", "Traceability (Truy vết)"],
      ["overall_score", "Overall Score"],
      ["faithfulness", "Faithfulness"],
      ["citation_coverage", "Citation Coverage"],
    ];
    document.getElementById("dash-kpis").innerHTML = kpiKeys.map(([k, lbl]) => {
      const r = byName[k];
      if (!r) return "";
      return `
        <div class="kpi-card">
          <div class="kpi-label">${lbl}</div>
          <div class="kpi-vals">
            <span class="kpi-main">${(r.proposed_mean * 100).toFixed(1)}%</span>
            <span class="kpi-sub">Baseline: ${(r.baseline_mean * 100).toFixed(1)}% (${r.delta >= 0 ? "+" : ""}${(r.delta * 100).toFixed(1)}%)</span>
          </div>
        </div>
      `;
    }).join("");

    document.getElementById("summary-table-wrap").innerHTML = `
      <table class="md-table">
        <tr><th>Chỉ số</th><th>Baseline (Mean ± Std)</th><th>Proposed (Mean ± Std)</th><th>Delta</th></tr>
        ${exp.summary_comparison.map(r => `
          <tr>
            <td><code>${escapeHtml(r.metric)}</code></td>
            <td>${r.baseline_mean.toFixed(4)} ± ${r.baseline_std.toFixed(4)}</td>
            <td><strong>${r.proposed_mean.toFixed(4)} ± ${r.proposed_std.toFixed(4)}</strong></td>
            <td>${r.delta >= 0 ? "+" : ""}${r.delta.toFixed(4)}</td>
          </tr>
        `).join("")}
      </table>
    `;

    document.getElementById("taxonomy-table-wrap").innerHTML = `
      <table class="md-table">
        <tr><th>Mã lỗi</th><th>Tầng</th><th>Baseline</th><th>Proposed</th><th>Giảm / Chặn</th></tr>
        ${exp.error_taxonomy_matrix.map(r => `
          <tr>
            <td><code>${escapeHtml(r.error_code)}</code></td>
            <td>${escapeHtml(r.layer)}</td>
            <td>${r.baseline_count} (${r.baseline_rate_pct}%)</td>
            <td>${r.proposed_count} (${r.proposed_rate_pct}%)</td>
            <td>${r.delta_pct <= 0 ? "" : "+"}${r.delta_pct}%</td>
          </tr>
        `).join("")}
      </table>
    `;

    const charts = (exp.charts || []).map(name => `
      <div class="chart-card">
        <img src="/charts/${encodeURIComponent(name)}?t=${Date.now()}" alt="${escapeHtml(name)}" />
      </div>
    `).join("");
    document.getElementById("charts-grid").innerHTML = charts || "<p class='empty-state'>Chưa có biểu đồ.</p>";
  } else {
    document.getElementById("exp-meta").textContent = "Chưa có dữ liệu benchmark. Nhấn nút bên phải để chạy thực nghiệm.";
  }

  if (sv.n_respondents > 0) {
    document.getElementById("live-survey-stats").innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Số lượt khảo sát</div><div class="kpi-main">${sv.n_respondents}</div></div>
        <div class="kpi-card"><div class="kpi-label">MTTV Baseline vs Proposed</div><div class="kpi-main">${sv.mttv_seconds.baseline_mean}s → ${sv.mttv_seconds.proposed_mean}s (-${sv.mttv_seconds.reduction_pct}%)</div></div>
        <div class="kpi-card"><div class="kpi-label">Phát hiện đúng lỗi</div><div class="kpi-main">${(sv.error_detection_accuracy.proposed_mean * 100).toFixed(1)}% vs ${(sv.error_detection_accuracy.baseline_mean * 100).toFixed(1)}%</div></div>
        <div class="kpi-card"><div class="kpi-label">Likert Traceability</div><div class="kpi-main">${sv.likert_rubric.traceability.proposed_mean} / 5</div></div>
      </div>
    `;
  } else {
    document.getElementById("live-survey-stats").textContent = "Chưa có lượt nộp khảo sát thực tế nào. Hãy thực hiện ở Tab 2 (Khảo sát A/B).";
  }
}

async function triggerExpRun(limit) {
  const url = limit ? `/api/experiments/run?limit=${limit}` : "/api/experiments/run";
  document.getElementById("exp-meta").textContent = "Đang chạy benchmark và vẽ biểu đồ...";
  await fetch(url, { method: "POST" });
  loadDashboard();
}

document.getElementById("btn-run-quick-exp").addEventListener("click", () => triggerExpRun(5));
document.getElementById("btn-run-full-exp").addEventListener("click", () => triggerExpRun(null));

// Init app
loadHealth();
loadTasks();
