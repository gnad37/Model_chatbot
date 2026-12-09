const state = {
  tasks: [],
  scenarios: [],
  activeScenario: null,
  corpusDocs: [],
  corpusSelectedDocId: null,
  evidenceMap: {},
  lastCompare: null,
  activeView: "proposed",
  sourceMode: "custom",
  timers: {
    active: null,
    aSeconds: 0,
    bSeconds: 0,
    intervalId: null,
  },
};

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

const QUICK_DEMOS = [
  {
    taskId: "TASK_01",
    query:
      "Tổng hợp báo cáo kỹ thuật về hiệu năng các mô hình LLM cho tiếng Việt (Gemini 2.5 Flash, GPT-4o-mini, Llama 3.3 70B, Qwen2.5 7B, Vistral 7B) về độ chính xác VMLU, độ trung thực RAG, tốc độ sinh và chi phí.",
  },
  {
    taskId: "TASK_02",
    query:
      "Phân tích ảnh hưởng của lượng tử hóa FP16, INT8, Q4_K_M và Q4_0 khi triển khai mô hình 7B trên GPU 6GB VRAM về bộ nhớ, độ trễ TTFT và tốc độ sinh.",
  },
  {
    taskId: "TASK_04",
    query:
      "Đánh giá hiệu quả cải thiện của Hybrid Search (BM25 + Dense Vector với RRF k=60) so với Dense Vector đơn thuần và BM25 đơn thuần.",
  },
];

const SANDBOX_PRESETS = {
  accurate:
    "Gemini 2.5 Flash đạt 86.4% độ chính xác VMLU và 91.2% độ trung thực RAG với độ trễ trung bình 640 ms và chi phí $0.15/1M tokens [DOC01_C02].",
  unit_error:
    "Gemini 2.5 Flash đạt độ trễ trung bình 640 giây và chi phí $9.99/1M tokens trên tập benchmark tiếng Việt [DOC01_C02].",
  bad_cite:
    "Gemini 2.5 Flash đạt 86.4% độ chính xác VMLU và 91.2% độ trung thực RAG [DOC02_C02].",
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
};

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
  VERIFIED: { cls: "badge-ok", label: "✓ Khớp nguồn gốc", cardCls: "verified" },
  WARNING: { cls: "badge-warn", label: "⚠ Cần xem lại", cardCls: "warning" },
  ERROR: { cls: "badge-err", label: "✕ Phát hiện sai lệch", cardCls: "error" },
};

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
    .replace(/"/g, "&quot;");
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
        .map((id) => id.trim())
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
    ids.add(m[1]);
  }
  return Array.from(ids);
}

async function fetchJson(url, options = {}) {
  const res = await fetch(url, options);
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`HTTP ${res.status}: ${errText}`);
  }
  return res.json();
}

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
      btnTech.textContent = isHidden ? "Thông tin kỹ thuật ▾" : "Thu gọn kỹ thuật ▴";
    });
  }
}

async function loadHealth() {
  const pill = document.getElementById("health-pill");
  const drawerContent = document.getElementById("tech-info-content");
  try {
    const h = await fetchJson("/api/health");
    pill.className = "badge badge-ok";
    pill.textContent = `● Sẵn sàng • ${h.doc_count} tài liệu (${h.chunk_count} đoạn)`;
    if (drawerContent) {
      drawerContent.innerHTML = `
        <span class="tech-kv"><strong>Trạng thái:</strong> ${esc(h.status)}</span>
        <span class="tech-kv"><strong>Bộ sinh văn bản (LLM):</strong> ${esc(h.llm_provider)}</span>
        <span class="tech-kv"><strong>Bộ nhúng (Embedding):</strong> ${esc(h.embedding_backend)}</span>
        <span class="tech-kv"><strong>Kiểm tra ngữ nghĩa (NLI):</strong> ${esc(h.nli_backend)}</span>
        <span class="tech-kv"><strong>Kho dữ liệu:</strong> ${h.doc_count} tài liệu / ${h.chunk_count} đoạn</span>
        <span class="tech-kv"><strong>Phiếu khảo sát đã lưu:</strong> ${h.survey_count}</span>
      `;
    }
  } catch (err) {
    pill.className = "badge badge-err";
    pill.textContent = "✕ Lỗi kết nối máy chủ";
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

async function loadTasks() {
  try {
    state.tasks = await fetchJson("/api/tasks");
    const select = document.getElementById("task-select");
    if (!select) return;
    state.tasks.forEach((t) => {
      const opt = document.createElement("option");
      opt.value = t.task_id;
      opt.textContent = `${t.task_id} (${t.report_type}) — ${t.query.slice(0, 68)}...`;
      select.appendChild(opt);
    });
    select.addEventListener("change", () => {
      const found = state.tasks.find((t) => t.task_id === select.value);
      if (found) {
        document.getElementById("query-input").value = found.query;
      }
      document.querySelectorAll(".demo-chip").forEach((c) => c.classList.remove("active"));
    });
  } catch (err) {
    console.error("Failed loading tasks:", err);
  }
}

function updateCustomSourceMeta(extraText) {
  const metaEl = document.getElementById("custom-source-meta");
  const textEl = document.getElementById("custom-source-text");
  if (!metaEl || !textEl) return;
  if (extraText) {
    metaEl.textContent = extraText;
    return;
  }
  const len = textEl.value.trim().length;
  metaEl.textContent = len ? `Đã nhập ${len.toLocaleString("vi-VN")} ký tự` : "Chưa nhập nội dung";
}

function setSourceMode(mode) {
  state.sourceMode = mode === "corpus" ? "corpus" : "custom";
  document.querySelectorAll(".source-mode-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.sourceMode === state.sourceMode);
  });
  const customPanel = document.getElementById("source-panel-custom");
  const corpusPanel = document.getElementById("source-panel-corpus");
  if (customPanel) customPanel.classList.toggle("hidden", state.sourceMode !== "custom");
  if (corpusPanel) corpusPanel.classList.toggle("hidden", state.sourceMode !== "corpus");
}

function initSourceInputs() {
  document.querySelectorAll(".source-mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => setSourceMode(btn.dataset.sourceMode));
  });

  const textArea = document.getElementById("custom-source-text");
  if (textArea) {
    textArea.addEventListener("input", () => updateCustomSourceMeta());
  }

  const fileInput = document.getElementById("custom-file-input");
  if (fileInput) {
    fileInput.addEventListener("change", async () => {
      if (!fileInput.files || !fileInput.files.length) return;
      const file = fileInput.files[0];
      updateCustomSourceMeta(`⏳ Đang đọc tệp "${file.name}"...`);
      try {
        const fd = new FormData();
        fd.append("file", file);
        const res = await fetchJson("/api/extract-text", { method: "POST", body: fd });
        document.getElementById("custom-source-title").value = res.title || "";
        document.getElementById("custom-source-text").value = res.text || "";
        updateCustomSourceMeta(
          `✅ Đã nạp từ "${res.filename}" (${Number(res.char_count || 0).toLocaleString("vi-VN")} ký tự)`
        );
        const queryEl = document.getElementById("query-input");
        if (queryEl && !queryEl.value.trim()) {
          queryEl.value = `Tổng hợp báo cáo kỹ thuật chi tiết (các thông số chính, bảng số liệu và khuyến nghị) từ tài liệu "${res.title || res.filename}".`;
        }
      } catch (err) {
        updateCustomSourceMeta(`❌ ${err.message}`);
      } finally {
        fileInput.value = "";
      }
    });
  }

  const btnSample = document.getElementById("btn-fill-sample-doc");
  if (btnSample) {
    btnSample.addEventListener("click", () => {
      setSourceMode("custom");
      document.getElementById("custom-source-title").value = SAMPLE_USER_DOC.title;
      document.getElementById("custom-source-text").value = SAMPLE_USER_DOC.content;
      document.getElementById("query-input").value = SAMPLE_USER_DOC.query;
      updateCustomSourceMeta(
        `✅ Đã nạp tài liệu mẫu thử (${SAMPLE_USER_DOC.content.length.toLocaleString("vi-VN")} ký tự)`
      );
    });
  }

  const btnClear = document.getElementById("btn-clear-source");
  if (btnClear) {
    btnClear.addEventListener("click", () => {
      document.getElementById("custom-source-title").value = "";
      document.getElementById("custom-source-text").value = "";
      updateCustomSourceMeta();
    });
  }
}

function initQuickDemos() {
  document.querySelectorAll(".demo-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      setSourceMode("corpus");
      const idx = Number(btn.dataset.demoIndex);
      const preset = QUICK_DEMOS[idx];
      if (!preset) return;

      document.querySelectorAll(".demo-chip").forEach((c) => c.classList.remove("active"));
      btn.classList.add("active");

      const taskObj = state.tasks.find((t) => t.task_id === preset.taskId);
      const select = document.getElementById("task-select");
      if (select) {
        select.value = taskObj ? taskObj.task_id : "";
      }
      document.getElementById("query-input").value = taskObj ? taskObj.query : preset.query;
      runCompare();
    });
  });
}

async function preloadInitialEvidence() {
  const panel = document.getElementById("evidence-panel");
  const subtitle = document.getElementById("evidence-subtitle");
  try {
    const data = await fetchJson("/api/corpus/DOC01");
    const map = {};
    (data.chunks || []).forEach((c) => {
      map[c.chunk_id] = c;
    });
    state.evidenceMap = map;
    if (subtitle) {
      subtitle.textContent =
        "Đang hiển thị trích đoạn xem trước từ DOC01. Bấm mã [DOCxx_Cyy] bất kỳ để cuộn tới đoạn nguồn.";
    }
    renderEvidencePanel(panel, map);
  } catch {
    if (panel) {
      panel.innerHTML =
        '<div class="empty-state"><p>Bấm "Thử nhanh 1 chạm" hoặc nhập yêu cầu để xem tài liệu đối chiếu.</p></div>';
    }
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
    containerEl.innerHTML = '<div class="empty-state"><p>Không có đoạn tài liệu tham chiếu nào.</p></div>';
    return;
  }
  containerEl.innerHTML = entries
    .map(
      (chunk) => `
      <div class="evidence-item" data-evidence-id="${esc(chunk.chunk_id)}">
        <div class="evidence-head">
          <span>[${esc(chunk.chunk_id)}] • ${esc(chunk.doc_title || chunk.doc_id)}</span>
          <span class="muted-small">${esc(chunk.section_title || "")}</span>
        </div>
        <div class="evidence-text">${formatChunkText(chunk.text)}</div>
      </div>
    `
    )
    .join("");
}

async function highlightEvidence(chunkId) {
  const panel = document.getElementById("evidence-panel");
  if (!panel) return;
  let el = panel.querySelector(`[data-evidence-id="${CSS.escape(chunkId)}"]`);

  // If clicked chunk isn't currently loaded in evidencePanel, fetch its document dynamically!
  if (!el) {
    const docMatch = /^([A-Za-z]{2,12}\d+)_C\d+$/i.exec(chunkId);
    if (docMatch) {
      const docId = docMatch[1].toUpperCase();
      try {
        const data = await fetchJson(`/api/corpus/${encodeURIComponent(docId)}`);
        const merged = { ...state.evidenceMap };
        (data.chunks || []).forEach((c) => {
          merged[c.chunk_id] = c;
        });
        state.evidenceMap = merged;
        renderEvidencePanel(panel, merged);
        el = panel.querySelector(`[data-evidence-id="${CSS.escape(chunkId)}"]`);
      } catch {
        // Ignore if unknown docId (e.g., fabricated G5 citation)
      }
    }
  }

  panel.querySelectorAll(".evidence-item").forEach((item) => item.classList.remove("evidence-highlight"));
  if (el) {
    el.classList.add("evidence-highlight");
    el.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } else {
    const statusLine = document.getElementById("compare-status");
    if (statusLine) {
      statusLine.textContent = `⚠ Không tìm thấy đoạn nguồn [${chunkId}] trong tài liệu đối chiếu hiện tại (dấu hiệu lỗi trích dẫn ảo G5).`;
    }
  }
}

function renderMetricsStrip(containerEl, report) {
  if (!containerEl || !report) return;
  const v = report.verification_summary || {};
  const m = report.metrics || {};
  containerEl.innerHTML = `
    <span class="metric-chip">Khớp nguồn: <strong>${v.verified_count ?? 0}/${v.total_claims ?? 0} câu</strong></span>
    <span class="metric-chip">Chính xác số liệu: <strong>${pct(m.numeric_accuracy)}</strong></span>
    <span class="metric-chip">Độ phủ trích dẫn: <strong>${pct(m.citation_coverage)}</strong></span>
    <span class="metric-chip">Điểm tổng thể: <strong>${pct(m.overall_score)}</strong></span>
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
        ? `<div class="claim-reason">💡 Gợi ý nguồn phù hợp hơn: <button type="button" class="cite-link" data-chunk="${esc(c.suggested_chunk_id)}">[${esc(c.suggested_chunk_id)}]</button></div>`
        : "";
      const errHtml = errLabels.length
        ? `<div><strong>Cảnh báo phát hiện:</strong> ${esc(errLabels.join(" | "))}</div>`
        : "";

      return `
        <div class="claim-card ${meta.cardCls}">
          <div class="claim-top">
            <span class="badge ${meta.cls}">${meta.label}</span>
            <span class="claim-section-label">${esc(c.section || "Nội dung báo cáo")}</span>
          </div>
          <div class="claim-text">${linkifyCitations(c.text)}</div>
          <div class="claim-reason">${esc(c.reason || "")}</div>
          ${suggestHtml}
          <details class="claim-tech-details">
            <summary>Xem chỉ số kiểm chứng (NLI · Độ tương đồng · Số liệu)</summary>
            <div class="claim-tech-grid">
              <span><strong>Ngữ nghĩa (NLI):</strong> ${esc(nliVi)} (${Math.round((c.nli_scores?.entailment || 0) * 100)}% ủng hộ)</span>
              <span><strong>Tương đồng nguồn:</strong> ${Number(c.similarity_score || 0).toFixed(2)}</span>
              <span><strong>Số liệu:</strong> ${esc(c.numeric_status || "N/A")}</span>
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
  const taskId = document.getElementById("task-select").value || null;
  const sourceText = document.getElementById("custom-source-text").value.trim();
  const sourceTitle = document.getElementById("custom-source-title").value.trim();
  const statusEl = document.getElementById("compare-status");
  const btn = document.getElementById("btn-compare");

  if (state.sourceMode === "custom" && sourceText.length < 20) {
    statusEl.textContent =
      "⚠ Ở chế độ 'Tài liệu của bạn', hãy dán tài liệu nguồn (ít nhất 20 ký tự), tải tệp lên, hoặc bấm 'Nạp nhanh 1 tài liệu mẫu'.";
    return;
  }

  if (query.length < 5) {
    statusEl.textContent = "⚠ Vui lòng nhập yêu cầu viết báo cáo ở Bước 2 (tối thiểu 5 ký tự).";
    return;
  }

  btn.disabled = true;
  btn.textContent = "⏳ Đang sinh & kiểm chứng...";
  statusEl.textContent =
    state.sourceMode === "custom"
      ? "Đang tách đoạn tài liệu của bạn, tạo báo cáo và chạy 4 lớp đối chiếu tự động..."
      : "Đang truy xuất từ kho 20 tài liệu, tạo báo cáo và chạy 4 lớp đối chiếu tự động...";

  try {
    const payload =
      state.sourceMode === "custom"
        ? { query, source_text: sourceText, source_title: sourceTitle || null }
        : { query, task_id: taskId };

    const data = await fetchJson("/api/generate/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    state.lastCompare = data;
    state.evidenceMap =
      state.sourceMode === "custom"
        ? data.evidence_map || {}
        : { ...state.evidenceMap, ...(data.evidence_map || {}) };

    // Proposed
    const p = data.proposed;
    document.getElementById("proposed-latency").textContent = `${Math.round(p.latency_ms)} ms`;
    document.getElementById("proposed-latency").className = "badge badge-ok";
    const warnEl = document.getElementById("proposed-input-warning");
    if (p.input_validation && p.input_validation.status === "WARNING") {
      warnEl.className = "alert alert-warning";
      warnEl.innerHTML = `<strong>⚠ Lưu ý độ tin cậy đầu vào:</strong> ${esc((p.input_validation.warnings || []).join(" "))}`;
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
    document.getElementById("baseline-latency").className = "badge badge-neutral";
    renderMetricsStrip(document.getElementById("baseline-metrics-summary"), b);
    renderClaims(document.getElementById("baseline-claims"), b.claims);
    document.getElementById("baseline-md").textContent = b.report_markdown || "";

    // Evidence panel
    document.getElementById("evidence-subtitle").textContent =
      state.sourceMode === "custom"
        ? "Tài liệu bạn vừa nhập đã được tách thành các đoạn [USER01_Cyy]. Bấm mã trích dẫn để đối chiếu."
        : "Hiển thị các đoạn tài liệu đã truy xuất để đối chiếu báo cáo vừa tạo.";
    renderEvidencePanel(document.getElementById("evidence-panel"), data.evidence_map);

    statusEl.textContent = `✅ Hoàn tất! Đề xuất đạt ${pct(p.metrics?.overall_score)} (so với AI thường ${pct(b.metrics?.overall_score)}). Bấm vào mã trích dẫn để xem đúng đoạn nguồn.`;
  } catch (err) {
    statusEl.textContent = `❌ Lỗi khi chạy: ${err.message}`;
  } finally {
    btn.disabled = false;
    btn.textContent = "✨ Tạo & Kiểm chứng";
  }
}

async function runSandboxVerify(forceCorpus = false) {
  const text = document.getElementById("sandbox-text").value.trim();
  const out = document.getElementById("sandbox-result");
  const btn = document.getElementById("btn-verify-sandbox");
  if (text.length < 5) {
    out.innerHTML = '<div class="empty-state"><p>Vui lòng nhập ít nhất 5 ký tự hoặc chọn 1 mẫu lỗi ở trên.</p></div>';
    return;
  }

  btn.disabled = true;
  btn.textContent = "⏳ Đang kiểm tra...";
  out.innerHTML = "";

  try {
    const citesBuiltInDoc = /\bDOC\d+_C\d+\b/i.test(text);
    const customSource = document.getElementById("custom-source-text").value.trim();
    const customTitle = document.getElementById("custom-source-title").value.trim();
    const useCustom = !forceCorpus && state.sourceMode === "custom" && customSource.length >= 20 && !citesBuiltInDoc;

    const candidateIds = Array.from(
      new Set([...(useCustom ? [] : Object.keys(state.evidenceMap)), ...extractCitedChunkIds(text)])
    );
    const payload = {
      report_text: text,
      candidate_chunk_ids: candidateIds,
    };
    if (useCustom) {
      payload.source_text = customSource;
      payload.source_title = customTitle || null;
    }

    const res = await fetchJson("/api/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.evidence_map) {
      state.evidenceMap = useCustom ? res.evidence_map : { ...state.evidenceMap, ...res.evidence_map };
      renderEvidencePanel(document.getElementById("evidence-panel"), state.evidenceMap);
      document.getElementById("evidence-subtitle").textContent = useCustom
        ? "Đang đối chiếu câu kiểm chứng với tài liệu bạn vừa nhập."
        : "Đã cập nhật các đoạn nguồn liên quan đến câu kiểm chứng Sandbox.";
    }
    renderClaims(out, res.claims);
  } catch (err) {
    out.innerHTML = `<div class="alert alert-warning">Lỗi kiểm chứng: ${esc(err.message)}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "🔍 Kiểm chứng câu này";
  }
}

function initSandbox() {
  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const key = btn.dataset.preset;
      if (SANDBOX_PRESETS[key]) {
        document.getElementById("sandbox-text").value = SANDBOX_PRESETS[key];
        runSandboxVerify(true);
      }
    });
  });
  document.getElementById("btn-verify-sandbox").addEventListener("click", () => runSandboxVerify(false));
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
  if (btnA) btnA.textContent = which === "A" ? "⏱ Đang chạy A" : "▶ Bấm chấm A";
  if (btnB) btnB.textContent = which === "B" ? "⏱ Đang chạy B" : "▶ Chuyển chấm B";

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
      const autoHint = c.verification
        ? `<div class="muted-small" style="margin-bottom:0.35rem;">Gợi ý từ hệ thống: <strong>${esc(
            (STATUS_BADGE[c.verification.status] || {}).label || c.verification.status
          )}</strong></div>`
        : "";
      return `
        <div class="survey-claim-item">
          <div class="claim-top">
            <span class="claim-section-label">Nhận định ${esc(c.claim_id)}</span>
            <span class="badge badge-neutral">${esc(c.cited_chunk_id || "Không có nguồn")}</span>
          </div>
          <p>${linkifyCitations(c.text)}</p>
          ${autoHint}
          <select class="survey-claim-judgment" data-side="${side}" data-claim-id="${esc(c.claim_id)}">
            <option value="accurate">✓ Chính xác &amp; đủ nguồn gốc</option>
            <option value="inaccurate">✕ Sai số liệu / sai sự thật</option>
            <option value="unsupported_or_misattributed">⚠ Thiếu nguồn / trích nhầm đoạn</option>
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
  banner.innerHTML = `<strong>Đề bài kịch bản (${esc(scenario.scenario_id)}):</strong> ${esc(scenario.title)} — <em>${esc(scenario.query)}</em>`;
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
    participant_id: document.getElementById("survey-pid").value.trim() || "anon_reviewer",
    role_group: document.getElementById("survey-role").value,
    scenario_id: state.activeScenario.scenario_id,
    shown_as_a: state.activeScenario.shown_as_a,
    shown_as_b: state.activeScenario.shown_as_b,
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

  const out = document.getElementById("survey-submit-result");
  try {
    const res = await fetchJson("/api/survey/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const u = res.unblinded || {};
    const labelName = (raw) => (raw === "proposed" ? "🛡️ Hệ thống Đề xuất (Proposed)" : "🤖 AI Thường (Baseline)");
    out.className = "alert alert-success";
    out.innerHTML = `
      <strong>✅ Đã lưu phiếu khảo sát! (Tổng cộng ${res.total_submissions} lượt đánh giá)</strong>
      <div style="margin-top:0.4rem;">
        • Phiên bản A thực chất là: <strong>${labelName(u.version_a_was)}</strong> (Độ chính xác bạn phát hiện lỗi: ${pct(u.accuracy_a)}, thời gian: ${payload.mttv_a_seconds}s)<br />
        • Phiên bản B thực chất là: <strong>${labelName(u.version_b_was)}</strong> (Độ chính xác bạn phát hiện lỗi: ${pct(u.accuracy_b)}, thời gian: ${payload.mttv_b_seconds}s)
      </div>
    `;
    out.classList.remove("hidden");
  } catch (err) {
    out.className = "alert alert-warning";
    out.textContent = `❌ Lỗi gửi khảo sát: ${err.message}`;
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
}

// =========================================================================
// TAB 3: CORPUS MANAGER
// =========================================================================
function renderCorpusList(docs) {
  const listEl = document.getElementById("corpus-list");
  if (!listEl) return;
  if (!docs.length) {
    listEl.innerHTML = '<div class="empty-state"><p>Không tìm thấy tài liệu phù hợp từ khóa.</p></div>';
    return;
  }
  listEl.innerHTML = docs
    .map(
      (d) => `
      <div class="doc-item${state.corpusSelectedDocId === d.doc_id ? " active" : ""}" data-doc-id="${esc(d.doc_id)}">
        <div class="doc-item-title">${esc(d.doc_id)} — ${esc(d.title)}</div>
        <div class="doc-item-meta">${esc(d.category)} • ${d.chunk_count} đoạn • Phiên bản ${esc(d.version || "1.0")}</div>
      </div>
    `
    )
    .join("");

  listEl.querySelectorAll(".doc-item").forEach((item) => {
    item.addEventListener("click", () => loadCorpusDocDetail(item.dataset.docId));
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
      status.textContent = "⚠ Vui lòng chọn một tệp .md, .txt hoặc .pdf trước khi tải lên.";
      return;
    }
    const fd = new FormData();
    fd.append("file", fileInput.files[0]);
    status.textContent = "⏳ Đang xử lý tách đoạn & đánh chỉ mục...";
    try {
      const res = await fetchJson("/api/corpus/upload", { method: "POST", body: fd });
      status.textContent = `✅ Đã thêm "${res.filename}" thành công! Kho hiện có ${res.doc_count} tài liệu (${res.chunk_count} đoạn).`;
      await loadCorpusList();
      await loadHealth();
    } catch (err) {
      status.textContent = `❌ Lỗi tải lên: ${err.message}`;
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
    { key: "faithfulness", title: "Độ trung thực thông tin", sub: "Thông tin khớp với tài liệu gốc" },
    { key: "numeric_accuracy", title: "Độ chính xác số liệu", sub: "Đúng con số & đơn vị đo lường" },
    { key: "citation_coverage", title: "Độ phủ trích dẫn nguồn", sub: "Câu khẳng định có mã [DOCxx_Cyy]" },
    { key: "overall_score", title: "Điểm Tổng thể Hệ thống", sub: "Tổng hợp Chất lượng – Chính xác – Truy xuất" },
  ];

  kpiBox.innerHTML = cards
    .map((c) => {
      const row = findRow(c.key);
      if (!row) return "";
      const propPct = Math.round((row.proposed_mean || 0) * 100);
      const basePct = Math.round((row.baseline_mean || 0) * 100);
      const deltaSign = row.delta >= 0 ? "+" : "";
      return `
        <div class="kpi-card">
          <div class="kpi-label">${esc(c.title)}</div>
          <div class="kpi-value-row">
            <span class="kpi-val">${pct(row.proposed_mean)}</span>
            <span class="kpi-delta">${deltaSign}${(row.delta * 100).toFixed(1)}% so với AI thường</span>
          </div>
          <div class="kpi-sub">${esc(c.sub)} (AI thường: ${basePct}%)</div>
          <div class="kpi-bar-track" title="AI Đề xuất: ${propPct}%">
            <div class="kpi-bar-fill" style="width:${Math.min(100, Math.max(0, propPct))}%"></div>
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
        <th>Chỉ số đánh giá</th>
        <th>AI Thường (Baseline)</th>
        <th>Hệ thống Đề xuất</th>
        <th>Chênh lệch</th>
        <th>Cải thiện tương đối</th>
      </tr>
    </thead>
    <tbody>
      ${rows
        .map((r) => {
          const isBadMetric = r.metric === "broken_citation_rate";
          const better = isBadMetric ? r.delta <= 0 : r.delta >= 0;
          return `
            <tr>
              <td><strong>${esc(METRIC_LABELS[r.metric] || r.metric)}</strong></td>
              <td>${pct(r.baseline_mean)}</td>
              <td><strong>${pct(r.proposed_mean)}</strong></td>
              <td style="color:${better ? "var(--ok-text)" : "var(--err-text)"};font-weight:700;">
                ${r.delta >= 0 ? "+" : ""}${(r.delta * 100).toFixed(1)}%
              </td>
              <td>${r.relative_change_pct >= 0 ? "+" : ""}${Number(r.relative_change_pct || 0).toFixed(1)}%</td>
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
        <th>Loại lỗi</th>
        <th>Lớp kiểm tra</th>
        <th>Mô tả hiện tượng lỗi</th>
        <th>Tỷ lệ lỗi ở AI Thường</th>
        <th>Lỗi ở Hệ thống Đề xuất</th>
        <th>Tỷ lệ Chặn / Cảnh báo sớm</th>
      </tr>
    </thead>
    <tbody>
      ${rows
        .map(
          (r) => `
          <tr>
            <td><strong>${esc(r.error_code)}</strong></td>
            <td>${esc(r.layer)}</td>
            <td>${esc(ERROR_CODE_LABELS[r.error_code] || r.description)}</td>
            <td>${Number(r.baseline_rate_pct || 0).toFixed(1)}% (${r.baseline_count})</td>
            <td>${Number(r.proposed_rate_pct || 0).toFixed(1)}% (${r.proposed_count})</td>
            <td><span class="badge badge-ok">${Number(r.proposed_intercept_rate_pct || 0).toFixed(1)}%</span></td>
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
    box.innerHTML = '<div class="empty-state"><p>Chưa có biểu đồ thực nghiệm nào.</p></div>';
    return;
  }
  box.innerHTML = chartPaths
    .map((p) => {
      const src = p.startsWith("/") || p.startsWith("http") ? p : `/charts/${p}`;
      const stem = p.split("/").pop().replace(/\.png$/i, "");
      const caption = CHART_CAPTIONS[stem] || stem;
      return `
        <div class="chart-card">
          <img src="${esc(src)}?t=${Date.now()}" alt="${esc(caption)}" loading="lazy" />
          <div class="chart-caption">${esc(caption)}</div>
        </div>
      `;
    })
    .join("");
}

async function loadExperimentSummary() {
  try {
    const data = await fetchJson("/api/experiments/summary");
    if (!data.available) return;
    renderKpiCards(data.summary_comparison || []);
    renderSummaryTable(data.summary_comparison || []);
    renderTaxonomyTable(data.error_taxonomy_matrix || []);
    renderCharts(data.charts || []);
  } catch (err) {
    console.error("Failed loading experiments:", err);
  }
}

async function loadSurveyStats() {
  const box = document.getElementById("survey-stats-box");
  if (!box) return;
  try {
    const s = await fetchJson("/api/survey/stats");
    if (!s.n_respondents) {
      box.innerHTML = '<div class="kpi-card"><strong>Chưa có dữ liệu khảo sát</strong><p class="muted-small">Hãy thử Tab 2 để gửi phiếu đánh giá đầu tiên.</p></div>';
      return;
    }
    const mttv = s.mttv_seconds || {};
    const errAcc = s.error_detection_accuracy || {};
    const wf = s.verification_workflow_ratings || {};
    box.innerHTML = `
      <div class="kpi-card">
        <div class="kpi-label">Số lượt đánh giá đã ghi nhận</div>
        <div class="kpi-val">${s.n_respondents}</div>
        <div class="kpi-sub">Phiếu A/B mù hợp lệ</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Thời gian kiểm chứng (MTTV)</div>
        <div class="kpi-val">${mttv.proposed_mean ?? 0}s</div>
        <div class="kpi-sub">AI Thường: ${mttv.baseline_mean ?? 0}s (giảm ${mttv.speedup_pct ?? 0}%)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Tỷ lệ phát hiện lỗi đúng</div>
        <div class="kpi-val">${pct(errAcc.proposed_mean ?? 0)}</div>
        <div class="kpi-sub">AI Thường: ${pct(errAcc.baseline_mean ?? 0)}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Đánh giá tính hữu ích &amp; tin cậy</div>
        <div class="kpi-val">${wf.helpfulness_mean ?? 0}/5</div>
        <div class="kpi-sub">Giảm tải nhận thức: ${wf.cognitive_load_reduction_mean ?? 0}/5 • Tin cậy: ${wf.trust_mean ?? 0}/5</div>
      </div>
    `;
  } catch (err) {
    box.innerHTML = `<div class="muted-small">Không tải được thống kê khảo sát: ${esc(err.message)}</div>`;
  }
}

function initDashboardActions() {
  document.getElementById("btn-run-benchmark").addEventListener("click", async () => {
    const status = document.getElementById("benchmark-status");
    const btn = document.getElementById("btn-run-benchmark");
    btn.disabled = true;
    status.textContent = "⏳ Đang chạy benchmark 5 kịch bản...";
    try {
      await fetchJson("/api/experiments/run?limit=5", { method: "POST" });
      await loadExperimentSummary();
      status.textContent = "✅ Đã cập nhật số liệu thực nghiệm mới nhất!";
    } catch (err) {
      status.textContent = `❌ Lỗi chạy benchmark: ${err.message}`;
    } finally {
      btn.disabled = false;
    }
  });
}

// =========================================================================
// BOOTSTRAP
// =========================================================================
document.addEventListener("DOMContentLoaded", () => {
  initTabs();
  initViewSwitcher();
  applyViewMode();
  initSourceInputs();
  initQuickDemos();
  initSandbox();
  initSurvey();
  initCorpusTab();
  initDashboardActions();

  document.getElementById("btn-compare").addEventListener("click", runCompare);

  loadHealth();
  loadTasks();
  preloadInitialEvidence();
  loadScenarios();
  loadCorpusList();
  loadExperimentSummary();
  loadSurveyStats();
});
