const state = {
  scenarios: [],
  activeScenario: null,
  corpusDocs: [],
  corpusSelectedDocId: null,
  uploadedDocs: [],
  evidenceMap: {},
  lastCompare: null,
  activeView: "proposed",
  lastSurveyRecord: null,
  mergedSurveyRecords: [],
  mergedSurveyStats: null,
  timers: {
    active: null,
    aSeconds: 0,
    bSeconds: 0,
    intervalId: null,
  },
};

const SURVEY_STORAGE_KEY = "knnn_survey_records_v1";

const SAMPLE_USER_DOC = {
  title: "Báo cáo hiệu năng hệ thống xử lý giao dịch PaymentCore v3.2",
  query:
    "Tổng hợp báo cáo hiệu năng hệ thống PaymentCore v3.2 gồm thông lượng, độ trễ P95, tỷ lệ lỗi và khuyến nghị mở rộng.",
  content: `# Báo cáo hiệu năng hệ thống PaymentCore v3.2

## 1. Bối cảnh kiểm thử tải
Đợt kiểm thử tải được thực hiện trên cụm 4 node Kubernetes (8 vCPU, 16 GB RAM mỗi node) trong 60 phút với tổng cộng 1800000 giao dịch mô phỏng.

## 2. Bảng kết quả đo lường theo mức tải
| Kịch bản tải | Thông lượng | Độ trễ P95 | Tỷ lệ lỗi | CPU trung bình |
| :--- | :--- | :--- | :--- | :--- |
| Tải cơ sở (Normal) | 420 req/s | 68 ms | 0.02% | 34.5% |
| Giờ cao điểm (Peak) | 950 req/s | 145 ms | 0.15% | 72.0% |
| Quá tải giới hạn (Stress) | 1240 req/s | 410 ms | 1.85% | 94.2% |

## 3. Phân tích nút thắt và khuyến nghị
Ở ngưỡng Peak 950 req/s, hệ thống đáp ứng tốt mục tiêu SLA độ trễ dưới 200 ms. Tuy nhiên khi lên 1240 req/s, kết nối Redis Cluster tăng độ trễ P95 lên 410 ms và tỷ lệ lỗi đạt 1.85%; kiến nghị nâng pool kết nối từ 64 lên 128 kết nối để ổn định dưới 150 ms.`,
};

const METRIC_LABELS = {
  faithfulness: "Độ trung thực thông tin (Faithfulness)",
  numeric_accuracy: "Độ chính xác số liệu (Numeric Accuracy)",
  context_recall: "Độ phủ ngữ cảnh truy xuất (Context Recall)",
  context_precision: "Độ chính xác ngữ cảnh (Context Precision)",
  accuracy_score: "Điểm Chính xác tổng hợp (Accuracy)",
  citation_coverage: "Tỷ lệ câu có trích dẫn (Citation Coverage)",
  citation_precision: "Độ chính xác mã nguồn (Citation Precision)",
  citation_recall: "Độ phủ nguồn kỳ vọng (Citation Recall)",
  broken_citation_rate: "Tỷ lệ trích dẫn sai / không tồn tại",
  traceability_score: "Điểm Truy xuất nguồn gốc (Traceability)",
  structure_score: "Cấu trúc báo cáo chuẩn",
  completeness_score: "Độ đầy đủ ý chính",
  clarity_score: "Tính rõ ràng, mạch lạc",
  quality_score: "Điểm Chất lượng văn bản (Quality)",
  overall_score: "Điểm Tổng thể 3 trụ cột (Overall)",
  latency_ms: "Độ trễ trung bình",
};

const HEADLINE_METRICS = new Set(["quality_score", "accuracy_score", "traceability_score", "overall_score"]);

const ERROR_CODE_LABELS = {
  R1: "R1 — Truy xuất thiếu thông tin hoặc điểm tương đồng thấp",
  G1: "G1 — Sai lệch số liệu / nhầm đơn vị đo so với nguồn",
  G2: "G2 — Trích dẫn mã nguồn không khớp hoặc chưa kiểm chứng",
  G3: "G3 — Khẳng định chưa đủ căn cứ / tự suy diễn",
  G4: "G4 — Mâu thuẫn trực tiếp về ngữ nghĩa với tài liệu gốc",
  G5: "G5 — Bịa mã trích dẫn không có thật trong kho dữ liệu",
};

const CHART_CAPTIONS = {
  chart_1_three_pillars: "Biểu đồ 1: So sánh 3 trụ cột (Chất lượng – Độ chính xác – Truy xuất nguồn)",
  chart_2_citation_and_faithfulness: "Biểu đồ 2: Độ trung thực, Chính xác số liệu & Trích dẫn nguồn",
  chart_3_error_taxonomy: "Biểu đồ 3: Phân bố lỗi R1, G1–G5 & Tỷ lệ hệ thống Đề xuất chặn sớm",
  chart_4_demo_schema_survey: "Biểu đồ 4: Kết quả khảo sát thời gian kiểm chứng (MTTV) & Thang Likert",
};

const STATUS_BADGE = {
  VERIFIED: { cls: "status-ok", label: "Khớp nguồn", cardCls: "verified" },
  WARNING: { cls: "status-warn", label: "Cần xem lại", cardCls: "warning" },
  ERROR: { cls: "status-err", label: "Sai lệch", cardCls: "error" },
};

// kind: "busy" | "ok" | "warn" | "err" | undefined
function setStatus(el, text, kind) {
  if (!el) return;
  el.textContent = text || "";
  el.className = `status-line${kind ? ` is-${kind}` : ""}`;
}

function errorCodeLabel(code) {
  const key = String(code || "").split("_")[0];
  return ERROR_CODE_LABELS[key] || null;
}

const NLI_LABEL_VI = {
  entailment: "Ủng hộ / Khớp nghĩa",
  neutral: "Chưa đủ cơ sở rõ ràng",
  contradiction: "Mâu thuẫn với nguồn",
};

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function pct(val) {
  const n = Number(val);
  if (!Number.isFinite(n)) return "0.0%";
  return `${(n * 100).toFixed(1)}%`;
}

function formatSeconds(sec) {
  const s = Math.max(0, Math.floor(sec));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

function linkifyCitations(text) {
  const escaped = esc(text);
  return escaped.replace(
    /\[\s*([A-Za-z]{2,12}\d+_C\d+(?:\s*,\s*[A-Za-z]{2,12}\d+_C\d+)*)\s*\]/g,
    (_, group) => {
      const ids = group
        .split(",")
        .map((id) => id.trim().replace(/[^A-Za-z0-9_]/g, ""))
        .filter(Boolean);
      return ids
        .map(
          (id) =>
            `<button type="button" class="cite-link" data-chunk="${esc(id)}" title="Nhấn để xem đoạn nguồn ${esc(id)}">[${esc(id)}]</button>`
        )
        .join(" ");
    }
  );
}

function extractCitedChunkIds(text) {
  const ids = new Set();
  const re = /([A-Za-z]{2,12}\d+_C\d+)/g;
  let m;
  while ((m = re.exec(text)) !== null) {
    ids.add(m[1].replace(/[^A-Za-z0-9_]/g, ""));
  }
  return Array.from(ids);
}

function triggerTextDownload(filename, content, mimeType = "application/json;charset=utf-8") {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function loadLocalSurveyRecords() {
  try {
    const raw = localStorage.getItem(SURVEY_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function saveLocalSurveyRecord(record) {
  if (!record) return;
  try {
    const existing = loadLocalSurveyRecords();
    const key = `${record.timestamp || ""}|${record.participant_id || ""}|${record.scenario_id || ""}`;
    const already = existing.some(
      (r) => `${r.timestamp || ""}|${r.participant_id || ""}|${r.scenario_id || ""}` === key
    );
    if (!already) {
      existing.push(record);
      localStorage.setItem(SURVEY_STORAGE_KEY, JSON.stringify(existing));
    }
  } catch {
    // Ignore storage quota or private mode issues
  }
}

function refreshSurveyExportBar(justSubmittedRecord = null) {
  const bar = document.getElementById("survey-export-bar");
  const note = document.getElementById("survey-export-note");
  const btnLast = document.getElementById("btn-download-last-survey");
  const btnCopy = document.getElementById("btn-copy-last-survey");
  const btnAll = document.getElementById("btn-download-all-local-surveys");
  if (!bar) return;

  if (justSubmittedRecord) {
    state.lastSurveyRecord = justSubmittedRecord;
  }
  const localRecords = loadLocalSurveyRecords();
  const hasAny = Boolean(state.lastSurveyRecord || localRecords.length);
  bar.classList.toggle("hidden", !hasAny);
  if (!hasAny) return;

  if (btnLast) btnLast.classList.toggle("hidden", !state.lastSurveyRecord);
  if (btnCopy) btnCopy.classList.toggle("hidden", !state.lastSurveyRecord);
  if (btnAll) btnAll.classList.toggle("hidden", !localRecords.length);
  if (note) {
    note.textContent = `Hiện có ${localRecords.length} phiếu đã lưu trên trình duyệt này. Tải .json hoặc sao chép gửi nhóm trưởng để gộp vào tab Kết quả.`;
  }
}

function parseSurveyJsonBlocks(rawText) {
  const txt = String(rawText || "").trim();
  if (!txt) return [];

  const unwrapList = (val) => {
    if (Array.isArray(val)) return val;
    if (val && typeof val === "object") {
      if (Array.isArray(val.merged_records)) return val.merged_records;
      return [val];
    }
    return [];
  };

  try {
    return unwrapList(JSON.parse(txt));
  } catch {
    // Fall through to balanced JSON block scanner for concatenated pastes
  }

  const out = [];
  let inString = false;
  let escapeNext = false;
  let depth = 0;
  let startIdx = -1;

  for (let i = 0; i < txt.length; i += 1) {
    const ch = txt[i];
    if (escapeNext) {
      escapeNext = false;
      continue;
    }
    if (inString) {
      if (ch === "\\") escapeNext = true;
      else if (ch === '"') inString = false;
      continue;
    }
    if (ch === '"') {
      inString = true;
      continue;
    }
    if (ch === "{" || ch === "[") {
      if (depth === 0) startIdx = i;
      depth += 1;
    } else if (ch === "}" || ch === "]") {
      if (depth > 0) depth -= 1;
      if (depth === 0 && startIdx !== -1) {
        try {
          const parsed = JSON.parse(txt.slice(startIdx, i + 1));
          out.push(...unwrapList(parsed));
        } catch {
          // Skip invalid fragment
        }
        startIdx = -1;
      }
    }
  }
  return out;
}

async function fetchJson(url, options = {}, attempt = 0) {
  const res = await fetch(url, options);
  // Retry with exponential backoff when rate limited (HTTP 429).
  if (res.status === 429 && attempt < 3) {
    const retryHeader = Number(res.headers.get("Retry-After"));
    const waitMs = Number.isFinite(retryHeader) && retryHeader > 0
      ? Math.min(retryHeader * 1000, 8000)
      : 1000 * 2 ** attempt;
    await new Promise((r) => setTimeout(r, waitMs));
    return fetchJson(url, options, attempt + 1);
  }
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`HTTP ${res.status}: ${errText}`);
  }
  return res.json();
}

// Metrics that are durations (milliseconds), not ratios — never formatted as %.
const MS_METRICS = new Set(["latency_ms"]);

// =========================================================================
// TABS & HEADER DRAWER
// =========================================================================
function initTabs() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      const panel = document.getElementById(target);
      if (panel) panel.classList.add("active");

      if (target === "tab-dashboard") {
        loadExperimentSummary();
        loadSurveyStats();
      } else if (target === "tab-corpus") {
        ensureCorpusDocSelected();
      }
    });
  });

  const btnTech = document.getElementById("btn-tech-info");
  const drawer = document.getElementById("tech-info-drawer");
  if (btnTech && drawer) {
    btnTech.addEventListener("click", () => {
      const isHidden = drawer.classList.toggle("hidden");
      btnTech.setAttribute("aria-expanded", String(!isHidden));
      btnTech.textContent = isHidden ? "Cấu hình" : "Ẩn cấu hình";
    });
  }
}

async function loadHealth() {
  const pill = document.getElementById("health-pill");
  const drawerContent = document.getElementById("tech-info-content");
  try {
    const h = await fetchJson("/api/health");
    pill.className = "health is-ok";
    pill.textContent = `Sẵn sàng · ${h.doc_count} tài liệu, ${h.chunk_count} đoạn`;
    if (drawerContent) {
      const nliNote = String(h.nli_backend).toLowerCase().includes("heuristic")
        ? " (heuristic, chưa dùng mô hình NLI)"
        : "";
      drawerContent.innerHTML = `
        <span class="tech-kv"><strong>LLM</strong><code>${esc(h.llm_provider)}</code></span>
        <span class="tech-kv"><strong>Embedding</strong><code>${esc(h.embedding_backend)}</code></span>
        <span class="tech-kv"><strong>NLI</strong><code>${esc(h.nli_backend)}</code>${esc(nliNote)}</span>
        <span class="tech-kv"><strong>Benchmark</strong>${h.doc_count} tài liệu / ${h.chunk_count} đoạn</span>
        <span class="tech-kv"><strong>Phiếu khảo sát</strong>${h.survey_count}</span>
      `;
    }
  } catch (err) {
    pill.className = "health is-err";
    pill.textContent = "Không kết nối được máy chủ";
    if (drawerContent) {
      drawerContent.textContent = `Chi tiết lỗi: ${err.message}`;
    }
  }
}

// =========================================================================
// TAB 1: WORKBENCH
// =========================================================================
function initViewSwitcher() {
  document.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeView = btn.dataset.view;
      document.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      applyViewMode();
    });
  });
}

function applyViewMode() {
  const views = document.getElementById("report-views");
  const proposed = document.getElementById("panel-proposed");
  const baseline = document.getElementById("panel-baseline");
  if (!views || !proposed || !baseline) return;

  if (state.activeView === "both") {
    views.className = "report-views two-col";
    proposed.classList.remove("hidden");
    baseline.classList.remove("hidden");
  } else if (state.activeView === "baseline") {
    views.className = "report-views single-view";
    proposed.classList.add("hidden");
    baseline.classList.remove("hidden");
  } else {
    views.className = "report-views single-view";
    proposed.classList.remove("hidden");
    baseline.classList.add("hidden");
  }
}

function collectUserSourceDocuments() {
  const docs = state.uploadedDocs.map((d) => ({
    title: d.title || d.filename,
    content: d.text,
  }));
  const pasted = document.getElementById("custom-source-text").value.trim();
  const pastedTitle = document.getElementById("custom-source-title").value.trim();
  if (pasted.length >= 10) {
    docs.push({
      title: pastedTitle || "Văn bản dán trực tiếp",
      content: pasted,
    });
  }
  return docs;
}

function updateCustomSourceMeta(statusOverride) {
  const metaEl = document.getElementById("custom-source-meta");
  if (!metaEl) return;
  if (statusOverride) {
    metaEl.textContent = statusOverride;
    return;
  }
  const docs = collectUserSourceDocuments();
  if (!docs.length) {
    metaEl.textContent = "Chưa có tài liệu";
    return;
  }
  const totalChars = docs.reduce((acc, d) => acc + d.content.length, 0);
  metaEl.textContent = `${docs.length} tài liệu · ${totalChars.toLocaleString("vi-VN")} ký tự`;
}

function renderAttachedFiles() {
  const box = document.getElementById("attached-files-list");
  if (!box) return;
  if (!state.uploadedDocs.length) {
    box.classList.add("hidden");
    box.innerHTML = "";
    return;
  }
  box.classList.remove("hidden");
  box.innerHTML = state.uploadedDocs
    .map(
      (doc, idx) => `
      <div class="attached-file-chip">
        <span class="attached-file-id">USER${String(idx + 1).padStart(2, "0")}</span>
        <span>${esc(doc.filename)} <span class="muted-small">${Number(doc.charCount || doc.text.length).toLocaleString("vi-VN")} ký tự</span></span>
        <button type="button" class="attached-file-remove" data-remove-idx="${idx}" title="Gỡ tài liệu này" aria-label="Gỡ ${esc(doc.filename)}">×</button>
      </div>
    `
    )
    .join("");

  box.querySelectorAll(".attached-file-remove").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = Number(btn.dataset.removeIdx);
      state.uploadedDocs.splice(idx, 1);
      renderAttachedFiles();
      updateCustomSourceMeta();
    });
  });
}

function initSourceInputs() {
  const textArea = document.getElementById("custom-source-text");
  if (textArea) {
    textArea.addEventListener("input", () => updateCustomSourceMeta());
  }

  const fileInput = document.getElementById("custom-file-input");
  if (fileInput) {
    fileInput.addEventListener("change", async () => {
      const files = Array.from(fileInput.files || []);
      if (!files.length) return;
      for (const file of files) {
        if (state.uploadedDocs.length >= 10) {
          updateCustomSourceMeta("Tối đa 10 tệp mỗi phiên.");
          break;
        }
        updateCustomSourceMeta(`Đang đọc “${file.name}”…`);
        try {
          const fd = new FormData();
          fd.append("file", file);
          const res = await fetchJson("/api/extract-text", { method: "POST", body: fd });
          state.uploadedDocs.push({
            filename: res.filename || file.name,
            title: res.title || file.name,
            text: res.text || "",
            charCount: res.char_count || (res.text || "").length,
          });
          renderAttachedFiles();
          const queryEl = document.getElementById("query-input");
          if (queryEl && !queryEl.value.trim()) {
            queryEl.value = `Tổng hợp báo cáo kỹ thuật chi tiết (các thông số chính, bảng số liệu và khuyến nghị) từ tài liệu "${res.title || file.name}".`;
          }
        } catch (err) {
          updateCustomSourceMeta(`Không đọc được “${file.name}”: ${err.message}`);
          fileInput.value = "";
          return;
        }
      }
      updateCustomSourceMeta();
      fileInput.value = "";
    });
  }

  const btnSample = document.getElementById("btn-fill-sample-doc");
  if (btnSample) {
    btnSample.addEventListener("click", () => {
      document.getElementById("custom-source-title").value = SAMPLE_USER_DOC.title;
      document.getElementById("custom-source-text").value = SAMPLE_USER_DOC.content;
      document.getElementById("query-input").value = SAMPLE_USER_DOC.query;
      updateCustomSourceMeta();
    });
  }

  const btnClear = document.getElementById("btn-clear-source");
  if (btnClear) {
    btnClear.addEventListener("click", () => {
      state.uploadedDocs = [];
      state.evidenceMap = {};
      state.lastCompare = null;
      renderAttachedFiles();
      document.getElementById("custom-source-title").value = "";
      document.getElementById("custom-source-text").value = "";
      document.getElementById("evidence-subtitle").textContent =
        "Các đoạn [USERxx_Cyy] tách từ tài liệu của bạn sẽ hiện ở đây.";
      document.getElementById("evidence-panel").innerHTML =
        '<div class="empty-state"><p>Bấm vào một mã trích dẫn trong báo cáo để nhảy tới đoạn tương ứng.</p></div>';
      document.getElementById("evidence-count-badge").textContent = "0 đoạn";
      updateCustomSourceMeta();
    });
  }
}

function splitPipeCells(line) {
  const trimmed = line.trim().replace(/^\|/, "").replace(/\|$/, "");
  return trimmed.split("|").map((cell) => cell.trim());
}

function isPipeTableSeparator(line) {
  return /^\|\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?$/.test(line.trim());
}

function formatChunkText(text) {
  const lines = String(text ?? "").split(/\r?\n/);
  const parts = [];
  let proseBuf = [];

  const flushProse = () => {
    if (!proseBuf.length) return;
    parts.push(`<div class="chunk-prose">${esc(proseBuf.join("\n"))}</div>`);
    proseBuf = [];
  };

  let i = 0;
  while (i < lines.length) {
    const line = lines[i].trim();
    if (line.startsWith("|") && i + 1 < lines.length && isPipeTableSeparator(lines[i + 1])) {
      flushProse();
      const headers = splitPipeCells(lines[i]);
      i += 2;
      const bodyRows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        bodyRows.push(splitPipeCells(lines[i]));
        i += 1;
      }
      const thead = `<thead><tr>${headers.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead>`;
      const tbody = `<tbody>${bodyRows
        .map((row) => `<tr>${row.map((cell) => `<td>${esc(cell)}</td>`).join("")}</tr>`)
        .join("")}</tbody>`;
      parts.push(`<div class="chunk-table-wrap"><table class="chunk-table">${thead}${tbody}</table></div>`);
      continue;
    }
    proseBuf.push(lines[i]);
    i += 1;
  }
  flushProse();
  return parts.join("");
}

function renderEvidencePanel(containerEl, evidenceMap) {
  if (!containerEl) return;
  const entries = Object.values(evidenceMap || {});
  const badge = document.getElementById("evidence-count-badge");
  if (badge && containerEl.id === "evidence-panel") {
    badge.textContent = `${entries.length} đoạn`;
  }
  if (!entries.length) {
    containerEl.innerHTML = '<div class="empty-state"><p>Không có đoạn tham chiếu nào.</p></div>';
    return;
  }
  containerEl.innerHTML = entries
    .map(
      (chunk) => `
      <div class="evidence-item" data-evidence-id="${esc(chunk.chunk_id)}">
        <div class="evidence-head">
          <span class="evidence-id">${esc(chunk.chunk_id)}</span>
          <span class="evidence-doc">${esc(chunk.doc_title || chunk.doc_id)}</span>
        </div>
        <div class="evidence-text">${formatChunkText(chunk.text)}</div>
      </div>
    `
    )
    .join("");
}

function highlightEvidence(chunkId) {
  const panel = document.getElementById("evidence-panel");
  if (!panel) return;
  const el = panel.querySelector(`[data-evidence-id="${CSS.escape(chunkId)}"]`);

  panel.querySelectorAll(".evidence-item").forEach((item) => item.classList.remove("evidence-highlight"));
  if (el) {
    el.classList.add("evidence-highlight");
    el.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } else {
    setStatus(
      document.getElementById("compare-status"),
      `Không có đoạn [${chunkId}] trong tài liệu đã đưa vào — có thể là trích dẫn ảo (G5).`,
      "warn"
    );
  }
}

function renderMetricsStrip(containerEl, report) {
  if (!containerEl || !report) return;
  const v = report.verification_summary || {};
  const m = report.metrics || {};
  containerEl.innerHTML = `
    <span class="metric-chip"><strong>${v.verified_count ?? 0}/${v.total_claims ?? 0}</strong>câu khớp nguồn</span>
    <span class="metric-chip"><strong>${pct(m.numeric_accuracy)}</strong>chính xác số liệu</span>
    <span class="metric-chip"><strong>${pct(m.citation_coverage)}</strong>độ phủ trích dẫn</span>
    <span class="metric-chip"><strong>${pct(m.overall_score)}</strong>điểm tổng thể</span>
  `;
}

function renderClaims(containerEl, claims) {
  if (!containerEl) return;
  if (!claims || !claims.length) {
    containerEl.innerHTML = '<div class="empty-state"><p>Không tách được câu khẳng định nào trong báo cáo.</p></div>';
    return;
  }

  containerEl.innerHTML = claims
    .map((c) => {
      const meta = STATUS_BADGE[c.status] || STATUS_BADGE.WARNING;
      const errLabels = (c.error_codes || []).map((code) => ERROR_CODE_LABELS[code] || code);
      const nliVi = NLI_LABEL_VI[c.nli_label] || c.nli_label || "N/A";
      const suggestHtml = c.suggested_chunk_id
        ? `<div class="claim-reason">Nguồn phù hợp hơn: <button type="button" class="cite-link" data-chunk="${esc(c.suggested_chunk_id)}">${esc(c.suggested_chunk_id)}</button></div>`
        : "";
      const errHtml = errLabels.length
        ? `<span><strong>Lỗi:</strong> ${esc(errLabels.join("; "))}</span>`
        : "";

      return `
        <div class="claim-card ${meta.cardCls}">
          <div class="claim-top">
            <span class="status ${meta.cls}">${meta.label}</span>
            <span class="claim-section-label">${esc(c.section || "")}</span>
          </div>
          <div class="claim-text">${linkifyCitations(c.text)}</div>
          <div class="claim-reason">${esc(c.reason || "")}</div>
          ${suggestHtml}
          <details class="claim-tech-details">
            <summary>Chi tiết kiểm chứng</summary>
            <div class="claim-tech-grid">
              <span><strong>NLI:</strong> ${esc(nliVi)} — ${Math.round((c.nli_scores?.entailment || 0) * 100)}% entailment</span>
              <span><strong>Tương đồng với nguồn:</strong> ${Number(c.similarity_score || 0).toFixed(2)}</span>
              <span><strong>Số liệu:</strong> <code>${esc(c.numeric_status || "N/A")}</code></span>
              ${errHtml}
            </div>
          </details>
        </div>
      `;
    })
    .join("");

  containerEl.querySelectorAll(".cite-link").forEach((btn) => {
    btn.addEventListener("click", () => highlightEvidence(btn.dataset.chunk));
  });
}

async function runCompare() {
  const query = document.getElementById("query-input").value.trim();
  const statusEl = document.getElementById("compare-status");
  const btn = document.getElementById("btn-compare");
  const sourceDocs = collectUserSourceDocuments();
  const totalChars = sourceDocs.reduce((acc, d) => acc + d.content.length, 0);

  if (!sourceDocs.length || totalChars < 20) {
    setStatus(statusEl, "Cần ít nhất một tài liệu nguồn (tối thiểu 20 ký tự) ở bước 1.", "warn");
    return;
  }

  if (query.length < 5) {
    setStatus(statusEl, "Nhập yêu cầu báo cáo (tối thiểu 5 ký tự).", "warn");
    return;
  }

  btn.disabled = true;
  btn.textContent = "Đang tạo…";
  setStatus(statusEl, `Đang viết và kiểm chứng trên ${sourceDocs.length} tài liệu…`, "busy");

  try {
    const data = await fetchJson("/api/generate/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, source_documents: sourceDocs }),
    });
    state.lastCompare = data;
    state.evidenceMap = data.evidence_map || {};

    // Proposed
    const p = data.proposed;
    document.getElementById("proposed-latency").textContent = `${Math.round(p.latency_ms)} ms`;
    const warnEl = document.getElementById("proposed-input-warning");
    if (p.input_validation && p.input_validation.status === "WARNING") {
      warnEl.className = "alert alert-warning";
      warnEl.innerHTML = `<strong>Lưu ý về đầu vào:</strong> ${esc((p.input_validation.warnings || []).join(" "))}`;
      warnEl.classList.remove("hidden");
    } else {
      warnEl.classList.add("hidden");
    }
    renderMetricsStrip(document.getElementById("proposed-metrics-summary"), p);
    renderClaims(document.getElementById("proposed-claims"), p.claims);
    document.getElementById("proposed-md").textContent = p.report_markdown || "";

    // Baseline
    const b = data.baseline;
    document.getElementById("baseline-latency").textContent = `${Math.round(b.latency_ms)} ms`;
    renderMetricsStrip(document.getElementById("baseline-metrics-summary"), b);
    renderClaims(document.getElementById("baseline-claims"), b.claims);
    document.getElementById("baseline-md").textContent = b.report_markdown || "";

    // Evidence panel
    document.getElementById("evidence-subtitle").textContent =
      `${Object.keys(state.evidenceMap).length} đoạn từ ${sourceDocs.length} tài liệu. Bấm mã trích dẫn để đối chiếu.`;
    renderEvidencePanel(document.getElementById("evidence-panel"), data.evidence_map);

    setStatus(
      statusEl,
      `Xong. Điểm tổng thể: đề xuất ${pct(p.metrics?.overall_score)}, baseline ${pct(b.metrics?.overall_score)}.`,
      "ok"
    );
  } catch (err) {
    setStatus(statusEl, `Lỗi: ${err.message}`, "err");
  } finally {
    btn.disabled = false;
    btn.textContent = "Tạo báo cáo";
  }
}

async function runSandboxVerify() {
  const text = document.getElementById("sandbox-text").value.trim();
  const out = document.getElementById("sandbox-result");
  const btn = document.getElementById("btn-verify-sandbox");
  const sourceDocs = collectUserSourceDocuments();
  const totalChars = sourceDocs.reduce((acc, d) => acc + d.content.length, 0);

  if (!sourceDocs.length || totalChars < 20) {
    out.innerHTML =
      '<div class="alert alert-warning">Chưa có tài liệu nguồn ở bước 1. Thêm tài liệu, hoặc bấm <b>Ví dụ sai đơn vị</b>.</div>';
    return;
  }
  if (text.length < 5) {
    out.innerHTML = '<div class="alert alert-warning">Nhập ít nhất 5 ký tự.</div>';
    return;
  }

  btn.disabled = true;
  btn.textContent = "Đang kiểm tra…";
  out.innerHTML = "";

  try {
    const res = await fetchJson("/api/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        report_text: text,
        source_documents: sourceDocs,
        candidate_chunk_ids: extractCitedChunkIds(text),
      }),
    });
    if (res.evidence_map) {
      state.evidenceMap = res.evidence_map;
      renderEvidencePanel(document.getElementById("evidence-panel"), state.evidenceMap);
      document.getElementById("evidence-subtitle").textContent =
        "Đoạn nguồn dùng để kiểm chứng câu ở mục bên trái.";
    }
    renderClaims(out, res.claims);
  } catch (err) {
    out.innerHTML = `<div class="alert alert-warning">Lỗi kiểm chứng: ${esc(err.message)}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Kiểm chứng";
  }
}

function initSandbox() {
  const btnFromReport = document.getElementById("btn-sandbox-from-report");
  if (btnFromReport) {
    btnFromReport.addEventListener("click", () => {
      const claims = state.lastCompare?.proposed?.claims || [];
      if (!claims.length) {
        document.getElementById("sandbox-result").innerHTML =
          '<div class="alert alert-warning">Chưa có báo cáo. Bấm <b>Tạo báo cáo</b> trước, hoặc thử <b>Ví dụ sai đơn vị</b>.</div>';
        return;
      }
      document.getElementById("sandbox-text").value = claims[0].text;
      runSandboxVerify();
    });
  }

  const btnDemoError = document.getElementById("btn-sandbox-demo-error");
  if (btnDemoError) {
    btnDemoError.addEventListener("click", () => {
      const sourceDocs = collectUserSourceDocuments();
      if (!sourceDocs.length) {
        document.getElementById("custom-source-title").value = SAMPLE_USER_DOC.title;
        document.getElementById("custom-source-text").value = SAMPLE_USER_DOC.content;
        if (!document.getElementById("query-input").value.trim()) {
          document.getElementById("query-input").value = SAMPLE_USER_DOC.query;
        }
        updateCustomSourceMeta();
      }
      const hasOnlySample =
        document.getElementById("custom-source-text").value.trim() === SAMPLE_USER_DOC.content.trim() &&
        !state.uploadedDocs.length;
      if (hasOnlySample) {
        document.getElementById("sandbox-text").value =
          "Hệ thống PaymentCore có độ trễ P95 là 145 giây và tỷ lệ lỗi 9.9% ở mức Peak [USER01_C02].";
      } else {
        document.getElementById("sandbox-text").value =
          "Hệ thống xử lý đạt độ trễ 999 giây với chi phí 500% [USER01_C01].";
      }
      runSandboxVerify();
    });
  }

  document.getElementById("btn-verify-sandbox").addEventListener("click", runSandboxVerify);
}

// =========================================================================
// TAB 2: BLIND A/B HUMAN SURVEY + LIKERT PILLS + MTTV TIMERS
// =========================================================================
function initLikertControls() {
  document.querySelectorAll(".likert-pills").forEach((group) => {
    const def = Number(group.dataset.default || 4);
    group.innerHTML = "";
    for (let i = 1; i <= 5; i += 1) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `likert-pill${i === def ? " active" : ""}`;
      btn.dataset.val = String(i);
      btn.textContent = String(i);
      btn.addEventListener("click", () => {
        group.querySelectorAll(".likert-pill").forEach((p) => p.classList.remove("active"));
        btn.classList.add("active");
      });
      group.appendChild(btn);
    }
  });

  document.querySelectorAll(".choice-pills").forEach((group) => {
    group.querySelectorAll(".choice-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        group.querySelectorAll(".choice-pill").forEach((p) => p.classList.remove("active"));
        btn.classList.add("active");
      });
    });
  });
}

function getLikertValue(groupName) {
  const active = document.querySelector(`.likert-pills[data-likert-group="${groupName}"] .likert-pill.active`);
  return active ? Number(active.dataset.val) : 3;
}

function getChoiceValue(groupName) {
  const active = document.querySelector(`.choice-pills[data-choice-group="${groupName}"] .choice-pill.active`);
  return active ? active.dataset.val : "B";
}

function startTimer(which) {
  if (state.timers.intervalId) {
    clearInterval(state.timers.intervalId);
    state.timers.intervalId = null;
  }
  state.timers.active = which;

  const btnA = document.getElementById("btn-timer-a");
  const btnB = document.getElementById("btn-timer-b");
  if (btnA) btnA.textContent = which === "A" ? "Đang chấm A" : "Chuyển sang A";
  if (btnB) btnB.textContent = which === "B" ? "Đang chấm B" : "Chuyển sang B";
  document.getElementById("survey-card-a")?.classList.toggle("is-active", which === "A");
  document.getElementById("survey-card-b")?.classList.toggle("is-active", which === "B");

  state.timers.intervalId = setInterval(() => {
    if (state.timers.active === "A") {
      state.timers.aSeconds += 1;
      document.getElementById("timer-a-display").textContent = formatSeconds(state.timers.aSeconds);
    } else if (state.timers.active === "B") {
      state.timers.bSeconds += 1;
      document.getElementById("timer-b-display").textContent = formatSeconds(state.timers.bSeconds);
    }
  }, 1000);
}

function renderSurveyClaims(containerEl, claims, side) {
  if (!containerEl) return;
  containerEl.innerHTML = (claims || [])
    .map((c) => {
      const hintMeta = c.verification ? STATUS_BADGE[c.verification.status] : null;
      const autoHint = c.verification
        ? `<div class="claim-hint">Hệ thống gắn nhãn: <span class="status ${hintMeta ? hintMeta.cls : ""}">${esc(
            hintMeta ? hintMeta.label : c.verification.status
          )}</span></div>`
        : "";
      return `
        <div class="survey-claim-item">
          <div class="claim-top">
            <span class="claim-section-label">${esc(c.claim_id)}</span>
            ${c.cited_chunk_id ? `<span class="tag">${esc(c.cited_chunk_id)}</span>` : '<span class="muted-small">không có nguồn</span>'}
          </div>
          <p>${linkifyCitations(c.text)}</p>
          ${autoHint}
          <select class="survey-claim-judgment" data-side="${side}" data-claim-id="${esc(c.claim_id)}" aria-label="Đánh giá ${esc(c.claim_id)}">
            <option value="accurate">Chính xác, đúng nguồn</option>
            <option value="inaccurate">Sai số liệu / sai sự thật</option>
            <option value="unsupported_or_misattributed">Thiếu nguồn / trích nhầm đoạn</option>
          </select>
        </div>
      `;
    })
    .join("");

  containerEl.querySelectorAll(".cite-link").forEach((btn) => {
    btn.addEventListener("click", () => {
      const surveyEv = document.getElementById("survey-evidence");
      if (!surveyEv) return;
      const chunkId = btn.dataset.chunk;
      surveyEv.querySelectorAll(".evidence-item").forEach((el) => el.classList.remove("evidence-highlight"));
      const target = surveyEv.querySelector(`[data-evidence-id="${CSS.escape(chunkId)}"]`);
      if (target) {
        target.classList.add("evidence-highlight");
        target.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    });
  });
}

function startScenarioSession(scenario) {
  state.activeScenario = scenario;
  state.timers.aSeconds = 0;
  state.timers.bSeconds = 0;
  document.getElementById("timer-a-display").textContent = "00:00";
  document.getElementById("timer-b-display").textContent = "00:00";

  const banner = document.getElementById("survey-scenario-desc");
  banner.innerHTML = `<strong>${esc(scenario.scenario_id)} · ${esc(scenario.title)}</strong><br /><span class="muted-small">Yêu cầu:</span> ${esc(scenario.query)}`;
  banner.classList.remove("hidden");

  renderSurveyClaims(document.getElementById("survey-claims-a"), scenario.version_a_claims, "a");
  renderSurveyClaims(document.getElementById("survey-claims-b"), scenario.version_b_claims, "b");

  const refMap = {};
  (scenario.reference_chunks || []).forEach((c) => {
    refMap[c.chunk_id] = c;
  });
  renderEvidencePanel(document.getElementById("survey-evidence"), refMap);

  document.getElementById("survey-submit-result").classList.add("hidden");
  startTimer("A");
}

async function loadScenarios() {
  try {
    state.scenarios = await fetchJson("/api/survey/scenarios");
    const select = document.getElementById("survey-scenario-select");
    if (!select) return;
    select.innerHTML = state.scenarios
      .map((s) => `<option value="${esc(s.scenario_id)}">${esc(s.scenario_id)}: ${esc(s.title)}</option>`)
      .join("");
    if (state.scenarios.length) {
      startScenarioSession(state.scenarios[0]);
    }
  } catch (err) {
    console.error("Failed loading survey scenarios:", err);
  }
}

async function submitSurvey() {
  if (!state.activeScenario) return;
  const out = document.getElementById("survey-submit-result");
  const pidRaw = document.getElementById("survey-pid").value.trim();
  if (pidRaw && pidRaw.length < 2) {
    out.className = "alert alert-warning";
    out.textContent = "Mã người tham gia cần ít nhất 2 ký tự.";
    return;
  }
  if (state.timers.intervalId) {
    clearInterval(state.timers.intervalId);
    state.timers.intervalId = null;
  }

  const collectJudgments = (side) =>
    Array.from(document.querySelectorAll(`.survey-claim-judgment[data-side="${side}"]`)).map((sel) => ({
      claim_id: sel.dataset.claimId,
      user_label: sel.value,
    }));

  const payload = {
    participant_id: pidRaw || "anon_reviewer",
    role_group: document.getElementById("survey-role").value,
    scenario_id: state.activeScenario.scenario_id,
    // Opaque server-issued token; the A/B mapping is never exposed client-side.
    session_id: state.activeScenario.session_id,
    mttv_a_seconds: Math.max(1, state.timers.aSeconds),
    mttv_b_seconds: Math.max(1, state.timers.bSeconds),
    claims_a: collectJudgments("a"),
    claims_b: collectJudgments("b"),
    rubric_a: {
      quality: getLikertValue("rubric_a_quality"),
      accuracy: getLikertValue("rubric_a_accuracy"),
      traceability: getLikertValue("rubric_a_traceability"),
    },
    rubric_b: {
      quality: getLikertValue("rubric_b_quality"),
      accuracy: getLikertValue("rubric_b_accuracy"),
      traceability: getLikertValue("rubric_b_traceability"),
    },
    verification_workflow_helpfulness: getLikertValue("workflow_helpfulness"),
    cognitive_load_reduction: getLikertValue("cognitive_load"),
    trust_in_system: getLikertValue("trust"),
    preferred_version: getChoiceValue("preferred_version"),
    open_feedback: document.getElementById("survey-feedback").value.trim(),
  };

  try {
    const res = await fetchJson("/api/survey/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.record) {
      saveLocalSurveyRecord(res.record);
      refreshSurveyExportBar(res.record);
    }
    const u = res.unblinded || {};
    const labelName = (raw) => (raw === "proposed" ? "hệ thống đề xuất" : "baseline");
    out.className = "alert alert-success";
    out.innerHTML = `
      <strong>Đã lưu phiếu (tổng ${esc(res.total_submissions)} phiếu trên phiên máy chủ).</strong>
      <div style="margin-top:6px;">
        Bản A là <strong>${labelName(u.version_a_was)}</strong> — bạn đánh giá đúng ${pct(u.accuracy_a)}, mất ${payload.mttv_a_seconds}s.<br />
        Bản B là <strong>${labelName(u.version_b_was)}</strong> — bạn đánh giá đúng ${pct(u.accuracy_b)}, mất ${payload.mttv_b_seconds}s.
      </div>
    `;
    out.classList.remove("hidden");
    loadSurveyStats();
  } catch (err) {
    out.className = "alert alert-warning";
    out.textContent = `Không gửi được phiếu: ${err.message}`;
    out.classList.remove("hidden");
  }
}

function initSurvey() {
  initLikertControls();
  document.getElementById("btn-start-scenario").addEventListener("click", () => {
    const sid = document.getElementById("survey-scenario-select").value;
    const found = state.scenarios.find((s) => s.scenario_id === sid);
    if (found) startScenarioSession(found);
  });
  document.getElementById("btn-timer-a").addEventListener("click", () => startTimer("A"));
  document.getElementById("btn-timer-b").addEventListener("click", () => startTimer("B"));
  document.getElementById("btn-submit-survey").addEventListener("click", submitSurvey);

  const btnLast = document.getElementById("btn-download-last-survey");
  if (btnLast) {
    btnLast.addEventListener("click", () => {
      if (!state.lastSurveyRecord) return;
      const pid = (state.lastSurveyRecord.participant_id || "anon").replace(/[^A-Za-z0-9_\-]/g, "_");
      const scn = (state.lastSurveyRecord.scenario_id || "SCN").replace(/[^A-Za-z0-9_\-]/g, "_");
      triggerTextDownload(`survey_${pid}_${scn}.json`, JSON.stringify([state.lastSurveyRecord], null, 2));
    });
  }

  const btnCopy = document.getElementById("btn-copy-last-survey");
  if (btnCopy) {
    btnCopy.addEventListener("click", async () => {
      if (!state.lastSurveyRecord) return;
      try {
        await navigator.clipboard.writeText(JSON.stringify(state.lastSurveyRecord));
        const orig = btnCopy.textContent;
        btnCopy.textContent = "Đã sao chép JSON";
        setTimeout(() => {
          btnCopy.textContent = orig;
        }, 2000);
      } catch (err) {
        alert(`Không tự sao chép được (${err.message}); vui lòng dùng nút Tải phiếu (.json).`);
      }
    });
  }

  const btnAll = document.getElementById("btn-download-all-local-surveys");
  if (btnAll) {
    btnAll.addEventListener("click", () => {
      const localRecs = loadLocalSurveyRecords();
      if (!localRecs.length) return;
      triggerTextDownload(
        `survey_local_${localRecs.length}_phieu.json`,
        JSON.stringify(localRecs, null, 2)
      );
    });
  }

  refreshSurveyExportBar();
}

// =========================================================================
// TAB 3: CORPUS MANAGER
// =========================================================================
function renderCorpusList(docs) {
  const listEl = document.getElementById("corpus-list");
  if (!listEl) return;
  if (!docs.length) {
    listEl.innerHTML = '<div class="empty-state"><p>Không có tài liệu khớp.</p></div>';
    return;
  }
  listEl.innerHTML = docs
    .map(
      (d) => `
      <div class="doc-item${state.corpusSelectedDocId === d.doc_id ? " active" : ""}" data-doc-id="${esc(d.doc_id)}" role="button" tabindex="0">
        <div class="doc-item-title"><span class="doc-item-id">${esc(d.doc_id)}</span>${esc(d.title)}</div>
        <div class="doc-item-meta">${esc(d.category)} · ${d.chunk_count} đoạn · v${esc(d.version || "1.0")}</div>
      </div>
    `
    )
    .join("");

  listEl.querySelectorAll(".doc-item").forEach((item) => {
    item.addEventListener("click", () => loadCorpusDocDetail(item.dataset.docId));
    item.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        loadCorpusDocDetail(item.dataset.docId);
      }
    });
  });
}

async function loadCorpusList() {
  try {
    const data = await fetchJson("/api/corpus");
    state.corpusDocs = data.documents || [];
    document.getElementById("corpus-doc-count").textContent = state.corpusDocs.length;
    document.getElementById("corpus-chunk-count").textContent = `${data.total_chunks || 0} đoạn`;
    renderCorpusList(state.corpusDocs);
  } catch (err) {
    console.error("Failed loading corpus:", err);
  }
}

async function loadCorpusDocDetail(docId) {
  state.corpusSelectedDocId = docId;
  document.querySelectorAll("#corpus-list .doc-item").forEach((el) => {
    el.classList.toggle("active", el.dataset.docId === docId);
  });
  try {
    const data = await fetchJson(`/api/corpus/${encodeURIComponent(docId)}`);
    const doc = data.document || {};
    document.getElementById("selected-doc-title").textContent = `${doc.doc_id || docId}: ${doc.title || ""}`;
    const map = {};
    (data.chunks || []).forEach((c) => {
      map[c.chunk_id] = c;
    });
    renderEvidencePanel(document.getElementById("corpus-chunks"), map);
  } catch (err) {
    document.getElementById("corpus-chunks").innerHTML = `<div class="alert alert-warning">${esc(err.message)}</div>`;
  }
}

function ensureCorpusDocSelected() {
  if (!state.corpusSelectedDocId && state.corpusDocs.length > 0) {
    loadCorpusDocDetail(state.corpusDocs[0].doc_id);
  }
}

function initCorpusTab() {
  const searchInput = document.getElementById("corpus-search");
  if (searchInput) {
    searchInput.addEventListener("input", () => {
      const q = searchInput.value.trim().toLowerCase();
      if (!q) {
        renderCorpusList(state.corpusDocs);
        return;
      }
      const filtered = state.corpusDocs.filter(
        (d) =>
          (d.doc_id || "").toLowerCase().includes(q) ||
          (d.title || "").toLowerCase().includes(q) ||
          (d.category || "").toLowerCase().includes(q)
      );
      renderCorpusList(filtered);
    });
  }

  document.getElementById("upload-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fileInput = document.getElementById("corpus-file");
    const status = document.getElementById("upload-status");
    if (!fileInput.files.length) {
      setStatus(status, "Chọn một tệp .md, .txt hoặc .pdf trước.", "warn");
      return;
    }
    const fd = new FormData();
    fd.append("file", fileInput.files[0]);
    setStatus(status, "Đang tách đoạn và đánh chỉ mục…", "busy");
    try {
      const res = await fetchJson("/api/corpus/upload", { method: "POST", body: fd });
      setStatus(status, `Đã thêm ${res.filename}. Kho hiện có ${res.doc_count} tài liệu, ${res.chunk_count} đoạn.`, "ok");
      await loadCorpusList();
      await loadHealth();
    } catch (err) {
      setStatus(status, `Lỗi tải lên: ${err.message}`, "err");
    }
  });
}

// =========================================================================
// TAB 4: EVALUATION DASHBOARD
// =========================================================================
function renderKpiCards(summaryRows) {
  const kpiBox = document.getElementById("exp-kpis");
  if (!kpiBox) return;

  const findRow = (key) => summaryRows.find((r) => r.metric === key);
  const cards = [
    { key: "faithfulness", title: "Faithfulness" },
    { key: "numeric_accuracy", title: "Chính xác số liệu" },
    { key: "citation_coverage", title: "Độ phủ trích dẫn" },
    { key: "overall_score", title: "Điểm tổng thể" },
  ];

  const clamp = (v) => Math.min(100, Math.max(0, v));
  kpiBox.innerHTML = cards
    .map((c) => {
      const row = findRow(c.key);
      if (!row) return "";
      const propPct = clamp((row.proposed_mean || 0) * 100);
      const basePct = clamp((row.baseline_mean || 0) * 100);
      const deltaPts = (row.delta || 0) * 100;
      return `
        <div class="kpi-card">
          <div class="kpi-label">${esc(c.title)}</div>
          <div class="kpi-value-row">
            <span class="kpi-val">${pct(row.proposed_mean)}</span>
            <span class="kpi-delta${deltaPts < 0 ? " neg" : ""}">${deltaPts >= 0 ? "+" : ""}${deltaPts.toFixed(1)} điểm</span>
          </div>
          <div class="kpi-sub">Baseline ${pct(row.baseline_mean)}</div>
          <div class="kpi-compare" title="Đề xuất ${propPct.toFixed(1)}% · vạch đen = baseline ${basePct.toFixed(1)}%">
            <div class="kpi-compare-fill" style="width:${propPct}%"></div>
            <div class="kpi-compare-base" style="left:calc(${basePct}% - 1px)"></div>
          </div>
        </div>
      `;
    })
    .join("");
}

function renderSummaryTable(rows) {
  const table = document.getElementById("exp-summary-table");
  if (!table) return;
  table.innerHTML = `
    <thead>
      <tr>
        <th>Chỉ số</th>
        <th class="num">Baseline</th>
        <th class="num">Đề xuất</th>
        <th class="num">Chênh lệch</th>
        <th class="num">Tương đối</th>
      </tr>
    </thead>
    <tbody>
      ${rows
        .map((r) => {
          const isBadMetric = r.metric === "broken_citation_rate" || MS_METRICS.has(r.metric);
          const better = isBadMetric ? r.delta <= 0 : r.delta >= 0;
          const isMs = MS_METRICS.has(r.metric);
          // Duration metrics are shown in milliseconds; ratio metrics as %.
          const cell = (v) => (isMs ? `${Math.round(Number(v) || 0)} ms` : pct(v));
          const deltaCell = isMs
            ? `${r.delta >= 0 ? "+" : ""}${Math.round(r.delta)} ms`
            : `${r.delta >= 0 ? "+" : ""}${(r.delta * 100).toFixed(1)}`;
          const isHeadline = HEADLINE_METRICS.has(r.metric);
          return `
            <tr>
              <td>${isHeadline ? `<strong>${esc(METRIC_LABELS[r.metric] || r.metric)}</strong>` : esc(METRIC_LABELS[r.metric] || r.metric)}</td>
              <td class="num">${cell(r.baseline_mean)}</td>
              <td class="num">${cell(r.proposed_mean)}</td>
              <td class="num ${better ? "up" : "down"}">${deltaCell}</td>
              <td class="num">${r.relative_change_pct >= 0 ? "+" : ""}${Number(r.relative_change_pct || 0).toFixed(1)}%</td>
            </tr>
          `;
        })
        .join("")}
    </tbody>
  `;
}

function renderTaxonomyTable(rows) {
  const table = document.getElementById("exp-taxonomy-table");
  if (!table) return;
  table.innerHTML = `
    <thead>
      <tr>
        <th>Mã</th>
        <th>Lớp</th>
        <th>Mô tả</th>
        <th class="num">Baseline</th>
        <th class="num">Đề xuất</th>
        <th class="num">Chặn / cảnh báo</th>
      </tr>
    </thead>
    <tbody>
      ${rows
        .map(
          (r) => `
          <tr>
            <td><code>${esc(r.error_code)}</code></td>
            <td>${esc(r.layer)}</td>
            <td>${esc(r.description || errorCodeLabel(r.error_code) || "")}</td>
            <td class="num">${Number(r.baseline_rate_pct || 0).toFixed(1)}% <span class="muted-small">(${esc(r.baseline_count)})</span></td>
            <td class="num">${Number(r.proposed_rate_pct || 0).toFixed(1)}% <span class="muted-small">(${esc(r.proposed_count)})</span></td>
            <td class="num">${Number(r.proposed_intercept_rate_pct || 0).toFixed(1)}%</td>
          </tr>
        `
        )
        .join("")}
    </tbody>
  `;
}

function renderCharts(chartPaths) {
  const box = document.getElementById("exp-charts");
  if (!box) return;
  if (!chartPaths || !chartPaths.length) {
    box.innerHTML = '<div class="empty-state"><p>Chưa có biểu đồ. Chạy <code>scripts/run_experiments.py</code> để tạo.</p></div>';
    return;
  }
  box.innerHTML = chartPaths
    .map((p) => {
      const src = p.startsWith("/") || p.startsWith("http") ? p : `/charts/${p}`;
      const stem = p.split("/").pop().replace(/\.png$/i, "");
      const caption = CHART_CAPTIONS[stem] || stem;
      return `
        <figure class="chart-card">
          <img src="${esc(src)}?t=${Date.now()}" alt="${esc(caption)}" loading="lazy" />
          <figcaption class="chart-caption">${esc(caption)}</figcaption>
        </figure>
      `;
    })
    .join("");
}

async function loadExperimentSummary() {
  try {
    const data = await fetchJson("/api/experiments/summary");
    const metaEl = document.getElementById("exp-meta");
    if (!data.available) {
      if (metaEl) metaEl.textContent = "Chưa có kết quả.";
      return;
    }
    if (metaEl) {
      const when = data.created_at ? new Date(data.created_at).toLocaleString("vi-VN") : "";
      const parts = [];
      if (data.task_count) parts.push(`${data.task_count} đề`);
      if (data.llm_mode) parts.push(`LLM ${data.llm_mode}`);
      if (when) parts.push(`cập nhật ${when}`);
      metaEl.textContent = parts.join(" · ");
    }
    renderKpiCards(data.summary_comparison || []);
    renderSummaryTable(data.summary_comparison || []);
    renderTaxonomyTable(data.error_taxonomy_matrix || []);
    renderCharts(data.charts || []);
  } catch (err) {
    console.error("Failed loading experiments:", err);
  }
}

function drawSurveyChart(stats) {
  const wrap = document.getElementById("survey-chart-wrap");
  const canvas = document.getElementById("survey-chart-canvas");
  if (!wrap || !canvas || !stats || !stats.n_respondents) {
    if (wrap) wrap.classList.add("hidden");
    return;
  }
  wrap.classList.remove("hidden");

  const ctx = canvas.getContext("2d");
  const W = canvas.width;
  const H = canvas.height;

  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, W, H);

  const mttv = stats.mttv_seconds || {};
  const bMttv = Number(mttv.baseline_mean || 0);
  const pMttv = Number(mttv.proposed_mean || 0);
  const redPct = Number(mttv.reduction_pct || 0);

  const drawBarPanel = () => {
    const px = 72;
    const py = 74;
    const pw = 420;
    const ph = 315;
    const maxVal = Math.max(bMttv, pMttv, 10) * 1.22;

    ctx.fillStyle = "#1c1b19";
    ctx.font = "bold 16px Segoe UI, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(
      `Thời gian xác minh MTTV — Giảm ${redPct.toFixed(1)}% (N=${stats.n_respondents})`,
      px + pw / 2,
      38
    );

    ctx.strokeStyle = "#e2e0d9";
    ctx.lineWidth = 1;
    ctx.font = "12px Segoe UI, sans-serif";
    ctx.fillStyle = "#77746c";
    ctx.textAlign = "right";
    for (let t = 0; t <= 4; t += 1) {
      const y = py + ph - (t / 4) * ph;
      const val = (maxVal * t) / 4;
      ctx.beginPath();
      ctx.moveTo(px, y);
      ctx.lineTo(px + pw, y);
      ctx.stroke();
      ctx.fillText(`${Math.round(val)}s`, px - 8, y + 4);
    }

    const bars = [
      { label: "Baseline RAG", val: bMttv, color: "#64748b", cx: px + pw * 0.3 },
      { label: "Hệ thống Đề xuất", val: pMttv, color: "#1e4f8a", cx: px + pw * 0.72 },
    ];
    const bw = 96;
    bars.forEach((b) => {
      const bh = (b.val / maxVal) * ph;
      const bx = b.cx - bw / 2;
      const by = py + ph - bh;
      ctx.fillStyle = b.color;
      ctx.fillRect(bx, by, bw, bh);

      ctx.fillStyle = "#1c1b19";
      ctx.font = "bold 14px Segoe UI, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(`${b.val.toFixed(1)}s`, b.cx, by - 8);

      ctx.fillStyle = "#47453f";
      ctx.font = "bold 13px Segoe UI, sans-serif";
      ctx.fillText(b.label, b.cx, py + ph + 24);
    });
  };

  const drawLikertPanel = () => {
    const px = 615;
    const py = 74;
    const pw = 455;
    const ph = 315;
    const likert = stats.likert_rubric || {};
    const groups = [
      { label: "Quality (Chất lượng)", key: "quality" },
      { label: "Accuracy (Chính xác)", key: "accuracy" },
      { label: "Traceability (Truy xuất)", key: "traceability" },
    ];

    ctx.fillStyle = "#1c1b19";
    ctx.font = "bold 16px Segoe UI, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("Điểm Rubric 3 Trụ cột (Thang Likert 1–5)", px + pw / 2, 38);

    ctx.font = "12px Segoe UI, sans-serif";
    ctx.textAlign = "left";
    ctx.fillStyle = "#94a3b8";
    ctx.fillRect(px + pw - 245, 50, 14, 10);
    ctx.fillStyle = "#47453f";
    ctx.fillText("Baseline RAG", px + pw - 226, 59);
    ctx.fillStyle = "#2c7548";
    ctx.fillRect(px + pw - 125, 50, 14, 10);
    ctx.fillStyle = "#47453f";
    ctx.fillText("Hệ thống Đề xuất", px + pw - 106, 59);

    ctx.strokeStyle = "#e2e0d9";
    ctx.lineWidth = 1;
    ctx.fillStyle = "#77746c";
    ctx.textAlign = "right";
    for (let v = 0; v <= 5; v += 1) {
      const y = py + ph - (v / 5) * ph;
      ctx.beginPath();
      ctx.moveTo(px, y);
      ctx.lineTo(px + pw, y);
      ctx.stroke();
      ctx.fillText(String(v), px - 8, y + 4);
    }

    const slot = pw / groups.length;
    const bw = 42;
    groups.forEach((g, idx) => {
      const row = likert[g.key] || {};
      const bVal = Number(row.baseline_mean || 0);
      const pVal = Number(row.proposed_mean || 0);
      const cx = px + slot * (idx + 0.5);

      const bH = (bVal / 5) * ph;
      const pH = (pVal / 5) * ph;

      ctx.fillStyle = "#94a3b8";
      ctx.fillRect(cx - bw - 3, py + ph - bH, bw, bH);
      ctx.fillStyle = "#2c7548";
      ctx.fillRect(cx + 3, py + ph - pH, bw, pH);

      ctx.fillStyle = "#1c1b19";
      ctx.font = "bold 12px Segoe UI, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(bVal.toFixed(2), cx - bw / 2 - 3, py + ph - bH - 6);
      ctx.fillText(pVal.toFixed(2), cx + bw / 2 + 3, py + ph - pH - 6);

      ctx.fillStyle = "#47453f";
      ctx.font = "bold 12px Segoe UI, sans-serif";
      ctx.fillText(g.label, cx, py + ph + 24);
    });
  };

  drawBarPanel();
  drawLikertPanel();
}

function buildSurveyMarkdownSummary(stats) {
  const n = stats.n_respondents || 0;
  const mttv = stats.mttv_seconds || {};
  const errAcc = stats.error_detection_accuracy || {};
  const lik = stats.likert_rubric || {};
  const wf = stats.verification_workflow_ratings || {};
  const pref = stats.preference_counts || {};

  const rowLik = (label, key) => {
    const r = lik[key] || {};
    const b = Number(r.baseline_mean || 0);
    const p = Number(r.proposed_mean || 0);
    const diff = p - b;
    return `| ${label} | ${b.toFixed(2)}/5 | ${p.toFixed(2)}/5 | ${diff >= 0 ? "+" : ""}${diff.toFixed(2)} |`;
  };

  const bErr = Number(errAcc.baseline_mean || 0) * 100;
  const pErr = Number(errAcc.proposed_mean || 0) * 100;
  const errDiff = pErr - bErr;

  return [
    `### Tổng hợp Khảo sát Đánh giá Chéo Thực tế (N = ${n} lượt)`,
    "",
    "| Tiêu chí đánh giá | Baseline RAG | Hệ thống Đề xuất | Chênh lệch / Cải thiện |",
    "| :--- | :--- | :--- | :--- |",
    `| Thời gian kiểm chứng (MTTV) | ${Number(mttv.baseline_mean || 0).toFixed(1)}s | ${Number(mttv.proposed_mean || 0).toFixed(1)}s | Giảm ${Number(mttv.reduction_pct || 0).toFixed(1)}% |`,
    `| Tỷ lệ phát hiện đúng lỗi | ${bErr.toFixed(1)}% | ${pErr.toFixed(1)}% | ${errDiff >= 0 ? "+" : ""}${errDiff.toFixed(1)}% |`,
    rowLik("Chất lượng báo cáo (Quality)", "quality"),
    rowLik("Độ chính xác thông số (Accuracy)", "accuracy"),
    rowLik("Khả năng truy xuất nguồn (Traceability)", "traceability"),
    "",
    `- **Tính hữu ích nhãn kiểm chứng:** ${Number(wf.helpfulness_mean || 0).toFixed(2)}/5`,
    `- **Giảm tải nhận thức:** ${Number(wf.cognitive_load_reduction_mean || 0).toFixed(2)}/5`,
    `- **Độ tin cậy vào hệ thống:** ${Number(wf.trust_mean || 0).toFixed(2)}/5`,
    `- **Mức độ ưu tiên chọn:** Proposed = ${pref.proposed ?? 0} | Baseline = ${pref.baseline ?? 0} | Ngang nhau = ${pref.equal ?? 0}`,
  ].join("\n");
}

function renderSurveyDetailTable(stats) {
  const table = document.getElementById("survey-detail-table");
  if (!table) return;
  if (!stats || !stats.n_respondents) {
    table.classList.add("hidden");
    return;
  }
  const mttv = stats.mttv_seconds || {};
  const errAcc = stats.error_detection_accuracy || {};
  const lik = stats.likert_rubric || {};
  const pref = stats.preference_counts || {};
  const likRow = (label, key) => {
    const r = lik[key] || {};
    const b = Number(r.baseline_mean || 0);
    const p = Number(r.proposed_mean || 0);
    const d = p - b;
    return `<tr><td><strong>${esc(label)}</strong></td><td class="num">${b.toFixed(2)} / 5</td><td class="num"><strong>${p.toFixed(2)} / 5</strong></td><td class="num up">${d >= 0 ? "+" : ""}${d.toFixed(2)}</td></tr>`;
  };

  table.classList.remove("hidden");
  table.innerHTML = `
    <thead>
      <tr>
        <th>Tiêu chí khảo sát (N = ${esc(stats.n_respondents)})</th>
        <th class="num">Baseline</th>
        <th class="num">Đề xuất</th>
        <th class="num">Chênh lệch</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Thời gian kiểm chứng (MTTV)</strong></td>
        <td class="num">${Number(mttv.baseline_mean || 0).toFixed(1)}s</td>
        <td class="num"><strong>${Number(mttv.proposed_mean || 0).toFixed(1)}s</strong></td>
        <td class="num up">Giảm ${Number(mttv.reduction_pct || 0).toFixed(1)}%</td>
      </tr>
      <tr>
        <td><strong>Tỷ lệ phát hiện lỗi đúng</strong></td>
        <td class="num">${pct(errAcc.baseline_mean ?? 0)}</td>
        <td class="num"><strong>${pct(errAcc.proposed_mean ?? 0)}</strong></td>
        <td class="num up">+${((Number(errAcc.proposed_mean || 0) - Number(errAcc.baseline_mean || 0)) * 100).toFixed(1)}%</td>
      </tr>
      ${likRow("Chất lượng trình bày (Quality)", "quality")}
      ${likRow("Độ chính xác số liệu (Accuracy)", "accuracy")}
      ${likRow("Khả năng truy xuất nguồn (Traceability)", "traceability")}
      <tr>
        <td><strong>Lựa chọn ưu tiên</strong></td>
        <td class="num">Baseline: ${esc(pref.baseline ?? 0)}</td>
        <td class="num"><strong>Proposed: ${esc(pref.proposed ?? 0)}</strong></td>
        <td class="num">Ngang nhau: ${esc(pref.equal ?? 0)}</td>
      </tr>
    </tbody>
  `;
}

function renderSurveyAnalysis(stats, records = []) {
  const box = document.getElementById("survey-stats-box");
  if (!box) return;
  const exportButtons = [
    "btn-export-survey-csv",
    "btn-export-survey-json",
    "btn-copy-survey-md",
    "btn-download-survey-chart",
  ];

  if (!stats || !stats.n_respondents) {
    box.style.display = "block";
    box.innerHTML =
      '<div class="empty-state"><p>Chưa có phiếu khảo sát. Gửi phiếu ở tab <b>Khảo sát A/B</b> hoặc bấm <b>Gộp nhiều tệp phiếu (.json)</b> ở trên.</p></div>';
    exportButtons.forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.classList.add("hidden");
    });
    drawSurveyChart(null);
    renderSurveyDetailTable(null);
    return;
  }

  state.mergedSurveyStats = stats;
  if (records && records.length) {
    state.mergedSurveyRecords = records;
  }

  box.style.display = "";
  const mttv = stats.mttv_seconds || {};
  const errAcc = stats.error_detection_accuracy || {};
  const wf = stats.verification_workflow_ratings || {};
  const reduction = mttv.reduction_pct ?? mttv.speedup_pct;
  box.innerHTML = `
    <div class="kpi-card">
      <div class="kpi-label">Số phiếu</div>
      <div class="kpi-val">${esc(stats.n_respondents)}</div>
      <div class="kpi-sub">${stats.n_excluded_low_quality ? `đã loại ${esc(stats.n_excluded_low_quality)} phiếu quá nhanh` : "phiếu A/B mù hợp lệ"}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">MTTV (đề xuất)</div>
      <div class="kpi-val">${esc(mttv.proposed_mean ?? 0)}s</div>
      <div class="kpi-sub">Baseline ${esc(mttv.baseline_mean ?? 0)}s${reduction != null ? ` · giảm ${esc(reduction)}%` : ""}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Đánh giá đúng</div>
      <div class="kpi-val">${pct(errAcc.proposed_mean ?? 0)}</div>
      <div class="kpi-sub">Baseline ${pct(errAcc.baseline_mean ?? 0)}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Hữu ích</div>
      <div class="kpi-val">${esc(wf.helpfulness_mean ?? 0)}<span class="muted-small"> / 5</span></div>
      <div class="kpi-sub">Giảm tải ${esc(wf.cognitive_load_reduction_mean ?? 0)} · Tin cậy ${esc(wf.trust_mean ?? 0)}</div>
    </div>
  `;

  exportButtons.forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    if ((id === "btn-export-survey-csv" || id === "btn-export-survey-json") && !state.mergedSurveyRecords.length) {
      el.classList.add("hidden");
    } else {
      el.classList.remove("hidden");
    }
  });

  drawSurveyChart(stats);
  renderSurveyDetailTable(stats);
}

async function analyzeSurveyBatch(newRecords, statusLabel = "") {
  const statusEl = document.getElementById("survey-merge-status");
  const combined = [...state.mergedSurveyRecords, ...newRecords];
  if (!combined.length) {
    setStatus(statusEl, "Không tìm thấy phiếu khảo sát hợp lệ nào.", "warn");
    return;
  }
  setStatus(statusEl, "Đang gộp, khử trùng lặp và tính thống kê…", "busy");
  try {
    const res = await fetchJson("/api/survey/analyze-batch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ records: combined }),
    });
    renderSurveyAnalysis(res.stats, res.merged_records || []);
    const dupText = res.deduplicated_count ? ` (đã lọc ${res.deduplicated_count} bản trùng)` : "";
    setStatus(
      statusEl,
      `${statusLabel || "Đã gộp xong"}: tổng ${res.stats?.n_respondents || 0} phiếu hợp lệ${dupText}.`,
      "ok"
    );
  } catch (err) {
    setStatus(statusEl, `Lỗi gộp khảo sát: ${err.message}`, "err");
  }
}

async function loadSurveyStats() {
  const box = document.getElementById("survey-stats-box");
  if (!box) return;
  try {
    const s = await fetchJson("/api/survey/stats");
    const localRecs = loadLocalSurveyRecords();
    if (s.n_respondents > 0) {
      renderSurveyAnalysis(s, localRecs);
      return;
    }
    if (localRecs.length > 0 && !state.mergedSurveyRecords.length) {
      await analyzeSurveyBatch(localRecs, "Tự động nạp từ trình duyệt này");
      return;
    }
    if (state.mergedSurveyStats) {
      renderSurveyAnalysis(state.mergedSurveyStats, state.mergedSurveyRecords);
      return;
    }
    renderSurveyAnalysis(s, []);
  } catch (err) {
    box.innerHTML = `<div class="muted-small">Không tải được thống kê khảo sát: ${esc(err.message)}</div>`;
  }
}

function initDashboardActions() {
  document.getElementById("btn-run-benchmark").addEventListener("click", async () => {
    const status = document.getElementById("benchmark-status");
    const btn = document.getElementById("btn-run-benchmark");
    const ok = window.confirm(
      "Chạy nhanh 5 đề sẽ thay thế bảng kết quả và biểu đồ đang hiển thị (kể cả kết quả đầy đủ 30 đề). " +
        "Muốn lấy lại kết quả đầy đủ, chạy scripts/run_experiments.py.\n\nTiếp tục?"
    );
    if (!ok) return;
    btn.disabled = true;
    setStatus(status, "Đang chạy 5 đề (tối đa khoảng 1 phút)…", "busy");
    try {
      const res = await fetchJson("/api/experiments/run?limit=5", { method: "POST" });
      await loadExperimentSummary();
      const done = res.task_count ?? 0;
      const asked = res.requested_task_count ?? done;
      setStatus(
        status,
        done < asked ? `Đã cập nhật ${done}/${asked} đề (hết thời gian chờ, các đề còn lại bị bỏ qua).` : `Đã cập nhật ${done} đề.`,
        done < asked ? "warn" : "ok"
      );
    } catch (err) {
      setStatus(status, `Lỗi: ${err.message}`, "err");
    } finally {
      btn.disabled = false;
    }
  });

  const fileInput = document.getElementById("survey-import-files");
  if (fileInput) {
    fileInput.addEventListener("change", async () => {
      const files = Array.from(fileInput.files || []);
      if (!files.length) return;
      const batch = [];
      for (const f of files) {
        try {
          const text = await f.text();
          batch.push(...parseSurveyJsonBlocks(text));
        } catch {
          // Ignore unreadable file
        }
      }
      await analyzeSurveyBatch(batch, `Đã đọc ${files.length} tệp JSON`);
      fileInput.value = "";
    });
  }

  const btnTogglePaste = document.getElementById("btn-toggle-survey-paste");
  const pastePanel = document.getElementById("survey-paste-panel");
  if (btnTogglePaste && pastePanel) {
    btnTogglePaste.addEventListener("click", () => {
      pastePanel.classList.toggle("hidden");
    });
  }

  const btnAnalyzePaste = document.getElementById("btn-analyze-pasted-surveys");
  if (btnAnalyzePaste) {
    btnAnalyzePaste.addEventListener("click", async () => {
      const raw = document.getElementById("survey-paste-input").value;
      const parsed = parseSurveyJsonBlocks(raw);
      await analyzeSurveyBatch(parsed, "Đã gộp từ đoạn JSON dán vào");
    });
  }

  const btnExportCsv = document.getElementById("btn-export-survey-csv");
  if (btnExportCsv) {
    btnExportCsv.addEventListener("click", () => {
      const recs = state.mergedSurveyRecords;
      if (!recs.length) return;
      const headers = [
        "timestamp",
        "participant_id",
        "role_group",
        "scenario_id",
        "baseline_mttv_seconds",
        "proposed_mttv_seconds",
        "baseline_claim_accuracy",
        "proposed_claim_accuracy",
        "baseline_quality",
        "baseline_accuracy",
        "baseline_traceability",
        "proposed_quality",
        "proposed_accuracy",
        "proposed_traceability",
        "verification_workflow_helpfulness",
        "cognitive_load_reduction",
        "trust_in_system",
        "preferred_system",
        "low_quality",
        "open_feedback",
      ];
      const csvEsc = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
      const lines = [headers.join(",")];
      recs.forEach((r) => {
        const vals = [
          r.timestamp,
          r.participant_id,
          r.role_group,
          r.scenario_id,
          r.baseline_mttv_seconds,
          r.proposed_mttv_seconds,
          r.baseline_claim_accuracy,
          r.proposed_claim_accuracy,
          r.baseline_rubric?.quality,
          r.baseline_rubric?.accuracy,
          r.baseline_rubric?.traceability,
          r.proposed_rubric?.quality,
          r.proposed_rubric?.accuracy,
          r.proposed_rubric?.traceability,
          r.verification_workflow_helpfulness,
          r.cognitive_load_reduction,
          r.trust_in_system,
          r.preferred_system,
          Boolean(r.low_quality),
          r.open_feedback,
        ];
        lines.push(vals.map(csvEsc).join(","));
      });
      triggerTextDownload(
        `survey_responses_merged_${recs.length}.csv`,
        `\uFEFF${lines.join("\n")}`,
        "text/csv;charset=utf-8"
      );
    });
  }

  const btnExportJson = document.getElementById("btn-export-survey-json");
  if (btnExportJson) {
    btnExportJson.addEventListener("click", () => {
      if (!state.mergedSurveyRecords.length) return;
      triggerTextDownload(
        `survey_responses_merged_${state.mergedSurveyRecords.length}.json`,
        JSON.stringify(state.mergedSurveyRecords, null, 2)
      );
    });
  }

  const btnCopyMd = document.getElementById("btn-copy-survey-md");
  if (btnCopyMd) {
    btnCopyMd.addEventListener("click", async () => {
      if (!state.mergedSurveyStats) return;
      try {
        await navigator.clipboard.writeText(buildSurveyMarkdownSummary(state.mergedSurveyStats));
        const orig = btnCopyMd.textContent;
        btnCopyMd.textContent = "Đã sao chép Markdown";
        setTimeout(() => {
          btnCopyMd.textContent = orig;
        }, 2000);
      } catch (err) {
        alert(`Không sao chép được: ${err.message}`);
      }
    });
  }

  const btnDownloadChart = document.getElementById("btn-download-survey-chart");
  if (btnDownloadChart) {
    btnDownloadChart.addEventListener("click", () => {
      const canvas = document.getElementById("survey-chart-canvas");
      if (!canvas) return;
      const a = document.createElement("a");
      a.href = canvas.toDataURL("image/png");
      a.download = "chart_4_survey_mttv_likert.png";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    });
  }
}

// =========================================================================
// BOOTSTRAP
// =========================================================================
document.addEventListener("DOMContentLoaded", () => {
  initTabs();
  initViewSwitcher();
  applyViewMode();
  initSourceInputs();
  initSandbox();
  initSurvey();
  initCorpusTab();
  initDashboardActions();

  document.getElementById("btn-compare").addEventListener("click", runCompare);

  loadHealth();
  loadScenarios();
  loadCorpusList();
  loadExperimentSummary();
  loadSurveyStats();
});
