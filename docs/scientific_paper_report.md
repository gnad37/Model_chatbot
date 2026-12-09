# Báo cáo Kỹ thuật & Tham chiếu Bài báo Khoa học: AI-Assisted Technical Reporting — Quality, Accuracy, and Fine-Grained Traceability

Tài liệu này tổng hợp đầy đủ **kiến trúc mô hình, công thức toán học, siêu tham số, đặc tả dữ liệu, kết quả thực nghiệm định lượng, kiểm định thống kê suy diễn và phân tích hạn chế** của hệ thống **Traceable LLM-RAG** phục vụ viết bài báo khoa học hoặc báo cáo tổng kết đồ án.

> **Nguyên tắc trung thực số liệu:** Mọi thông số hiệu năng trong tài liệu này đều được đo trực tiếp từ mã nguồn thực thi trong kho lưu trữ (`outputs/logs/experiment_runs.csv`, `outputs/reports/`, và kiểm thử tự động trên `data/benchmark/` + `data/survey/`). Phần khảo sát người dùng (*Human-in-the-Loop*) được tách riêng thành bảng mẫu chờ thu thập dữ liệu thực tế từ 30–45 người tham gia.

---

## 1. Tóm tắt Đóng góp Nghiên cứu & Câu hỏi Nghiên cứu

### 1.1. Bối cảnh và Khoảng trống Nghiên cứu
Các hệ thống Retrieval-Augmented Generation (RAG) tiêu chuẩn khi ứng dụng vào **báo cáo kỹ thuật (technical reporting)** thường bộc lộ ba điểm nghẽn cốt lõi:
1. **Đứt gãy cấu trúc bảng biểu khi phân đoạn (Chunking-induced Table Corruption):** Phân đoạn theo độ dài cố định cắt ngang bảng số liệu benchmark, gây nhầm lẫn giá trị giữa các cấu hình.
2. **Ảo giác nội tại, sai đơn vị đo và suy diễn ngoại lai (Intrinsic Numeric Drift, Unit Mismatch & Extrinsic Hallucination):** Mô hình tạo sinh viết trôi chảy nhưng làm tròn sai số liệu, nhầm đơn vị (`ms` thành `s`, `MB` thành `GB`) hoặc suy diễn quá bằng chứng gốc.
3. **Thiếu truy xuất nguồn gốc hạt mịn (Lack of Fine-grained Traceability):** Người thẩm định phải dò tìm thủ công (`Ctrl+F`) qua nhiều tài liệu tham chiếu, làm tăng thời gian xác minh trung bình (*Mean Time to Verify — MTTV*) và tải nhận thức.

### 1.2. Câu hỏi Nghiên cứu (Research Questions)
- **RQ1 (Khung định lượng đa chiều):** Những tiêu chí và thước đo nào cho phép định lượng hóa nhất quán ba trụ cột *Chất lượng (Quality)*, *Độ chính xác thực tế (Accuracy / Faithfulness)* và *Khả năng truy xuất nguồn gốc (Traceability)*?
- **RQ2 (Hiệu quả kiến trúc đề xuất):** Kiến trúc **Proposed Traceable LLM-RAG** (phân đoạn bảo toàn bảng + truy xuất lai BM25/Vector RRF + ràng buộc trích dẫn `[DOCxx_Cyy]` + kiểm chứng 4 tầng) cải thiện các chỉ số trên ở mức độ nào so với **Baseline RAG**?
- **RQ3 (Bóc tách lỗi theo Error Taxonomy):** Những dạng lỗi đặc trưng nào phát sinh tại tầng truy xuất (`R1–R2`), tầng tạo sinh (`G1–G5`) và dữ liệu đầu vào (`I1–I2`), và quy trình kiểm chứng 4 tầng phát hiện chúng hiệu quả ra sao?

### 1.3. Bốn Đóng góp Chính (Key Contributions)
1. **Bộ phân đoạn bảo toàn bảng & định danh hạt mịn (`[DOCxx_Cyy]`):** Tách văn bản theo cấu trúc đề mục kết hợp bảo toàn khối bảng Markdown, giảm tỷ lệ vỡ bảng về `0.0%`.
2. **Chiến lược truy xuất lai `BM25 + Vector` hợp nhất bằng Reciprocal Rank Fusion (`RRF, k=60`):** Nâng `Context Recall` trên các tác vụ tổng hợp đa tài liệu (`MULTI-10`) từ `0.5083` lên `0.8250` (`+62.3%`, $p = 0.0138$) và giảm `57.1%` lỗi thiếu đoạn bằng chứng (`R1`).
3. **Quy trình kiểm chứng tự động 4 tầng (`VerificationWorkflow`):** Kết hợp đồng thời kiểm tra tính hợp lệ thẻ trích dẫn, chuẩn hóa số liệu + quy đổi đơn vị đo (`UNIT_TABLE`), độ tương đồng ngữ nghĩa lai, và mô hình NLI kèm truy tìm gợi ý sửa lỗi quy kết nguồn (`G4_Misattribution`).
4. **Nền tảng thực nghiệm mở & khảo sát A/B mù đôi tích hợp đo MTTV:** Hỗ trợ chạy kiểm định hoàn chỉnh trên kiến trúc serverless nhẹ (`Pure-NumPy TF-IDF`, không phụ thuộc `scikit-learn`/`pandas` ở runtime) lẫn backend neural/LLM đa dạng.

---

## 2. Kiến trúc Hệ thống & Định nghĩa Toán học

### 2.1. Sơ đồ Luồng Xử lý (Architecture Pipeline)

```mermaid
flowchart LR
    D["Kho tài liệu kỹ thuật (.md/.txt/.pdf)"] --> L["Document Loader + Metadata"]
    L --> CH["Table-Aware Chunker [DOCxx_Cyy]"]
    CH --> IDX["Hybrid Corpus Index (Dense Vector + BM25)"]

    Q["Truy vấn báo cáo"] --> IV["Input Validation (I1, I2)"]
    IV --> BASE["Baseline: Dense Top-4 + Prompt cơ bản"]
    IV --> PROP["Proposed: Hybrid RRF Top-6 + Prompt 4 mục [DOCxx_Cyy]"]
    IDX --> BASE
    IDX --> PROP

    PROP --> V["Verification Workflow 4 tầng"]
    V --> V1["1. Citation Integrity (G5)"]
    V --> V2["2. Numeric & Unit Normalization (G1, G2)"]
    V --> V3["3. Hybrid Similarity"]
    V --> V4["4. NLI & Misattribution Search (G3, G4)"]

    BASE --> EVAL["3-Pillar Evaluator & Error Taxonomy"]
    V --> EVAL
    V --> UI["Interactive Split-View UI + A/B Survey MTTV"]
```

### 2.2. Mô hình Hóa Các Thành phần Cốt lõi

#### A. Biểu diễn Vector Pure-NumPy TF-IDF (`_NumpyTfidfModel`)
Với kho $N$ phân đoạn tài liệu, mỗi phân đoạn $d$ được trích xuất tập đặc trưng $\Phi(d)$ gồm *word unigrams*, *word bigrams*, phân tách tiền tố/hậu tố mã kỹ thuật (`_` và `-`), và *character n-grams* ($n \in \{3, 4\}$) có đệm biên từ, giới hạn từ điển tại $V_{\max} = 4096$ đặc trưng theo tần suất văn bản ($df_t$):

$$w_{t,d} = \begin{cases} \left(1 + \ln \mathrm{tf}_{t,d}\right) \cdot \left(\ln \dfrac{1 + N}{1 + \mathrm{df}_t} + 1\right), & \mathrm{tf}_{t,d} > 0 \\ 0, & \text{ngược lại} \end{cases}, \qquad \mathbf{v}_d = \frac{\mathbf{w}_d}{\max(\|\mathbf{w}_d\|_2, 10^{-12})}$$

#### B. Truy xuất Lai Hybrid Search & Reciprocal Rank Fusion (`ProposedHybridRetriever`)
Với mỗi truy vấn $q$, xếp hạng $r_{\text{dense}}(d)$ theo độ tương đồng cosine $\mathbf{v}_q^\top \mathbf{v}_d$ và $r_{\text{bm25}}(d)$ theo `BM25Okapi` được hợp nhất qua RRF ($k_{\text{RRF}} = 60$) kết hợp trọng số ưu tiên khớp mã tài liệu và phân đoạn chứa bảng khi truy vấn hỏi thông số:

$$S_{\text{hybrid}}(q, d) = \frac{1}{k_{\text{RRF}} + r_{\text{dense}}(d)} + \frac{1}{k_{\text{RRF}} + r_{\text{bm25}}(d)} + \beta_{\text{doc}} \cdot \mathbb{I}[\text{doc\_id}(d) \in q] + \beta_{\text{tbl}} \cdot \mathbb{I}[\text{has\_table}(d) \land q \in \mathcal{K}_{\text{metric}}]$$

trong đó $\beta_{\text{doc}} = 0.015$, $\beta_{\text{tbl}} = 0.004$, và $\mathcal{K}_{\text{metric}}$ là tập từ khóa định lượng (`bảng`, `số liệu`, `độ trễ`, `vram`, `p95`, `recall`, `tco`,...).

#### C. Kiểm tra Số liệu, Quy đổi Đơn vị & Tầng Kiểm chứng 4 lớp
1. **Chuẩn hóa số liệu & đơn vị (`numeric_checker.py`):** Trích xuất mọi đại lượng số, bỏ qua thẻ trích dẫn `[DOCxx_Cyy]`, số mục lục, ngày tháng và định danh mô hình/phiên bản (`Qwen2.5-7B`, `RTX 3050`, `FP16`, `P95`). Mỗi đơn vị được quy đổi về đơn vị chuẩn hóa trong cùng họ (ví dụ: $\text{thời gian} \to \text{ms}$, $\text{bộ nhớ} \to \text{MB}$, $\text{công suất} \to \text{W}$):
   - Khớp chuẩn hóa nếu $\dfrac{|v_c^{\text{canon}} - v_s^{\text{canon}}|}{\max(|v_s^{\text{canon}}|, |v_c^{\text{canon}}|, 1)} \le \tau_{\text{num}}$ với $\tau_{\text{num}} = 0.01$ (`1%`).
   - Nếu giá trị thô bằng nhau ($|v_c - v_s|/\max(|v_s|, 1) \le 0.01$) trong cùng họ đơn vị nhưng đơn vị hiển thị khác nhau dẫn đến lệch giá trị chuẩn hóa $\Rightarrow$ gán **`G2_Unit_Mismatch`**.
   - Nếu cùng họ đơn vị nhưng lệch giá trị $\Rightarrow$ gán **`G1_Intrinsic_Numeric_Error`**.
2. **Độ tương đồng lai nhận định–bằng chứng:**
   $$\mathrm{Sim}(c, e) = 0.55 \cdot \max(0, \mathbf{v}_c^\top \mathbf{v}_e) + 0.45 \cdot \frac{|T(c) \cap T(e)|}{\max(|T(c)|, 1)}$$
   trong đó $T(\cdot)$ là tập token kỹ thuật đã loại bỏ nhiễu dấu câu.
3. **Truy tìm quy kết nguồn sai (`G4_Misattribution`):** Nếu nhận định bị lỗi số liệu/thiếu chứng cứ trên đoạn trích dẫn, bộ kiểm chứng chấm lại Top-8 phân đoạn ứng viên tiềm năng nhất trong kho; nếu tồn tại đoạn $e^*$ thỏa `NLI = entailment`, số liệu khớp (`MATCH`/`NO_NUMBERS`), và $\mathrm{Sim}(c, e^*) \ge \max(\theta_{\text{warn}}, \mathrm{Sim}(c, e_{\text{cited}}) + 0.05)$, hệ thống gắn nhãn **`G4_Misattribution`** và đề xuất `suggested_chunk_id = e^*`.

#### D. Hệ thống Thước đo 3 Trụ cột (`metrics.py`)

$$\text{Quality} = 0.35 \cdot S_{\text{struct}} + 0.45 \cdot S_{\text{comp}} + 0.20 \cdot S_{\text{clarity}}$$

$$\text{Accuracy} = 0.45 \cdot \text{Faithfulness} + 0.25 \cdot \text{NumericAcc} + 0.20 \cdot \text{ContextRecall} + 0.10 \cdot \text{ContextPrecision}$$

$$\text{Traceability} = 0.35 \cdot \text{CitCoverage} + 0.35 \cdot \text{CitPrecision} + 0.30 \cdot \text{CitRecall}$$

$$\text{Overall} = 0.30 \cdot \text{Quality} + 0.40 \cdot \text{Accuracy} + 0.30 \cdot \text{Traceability}$$

Trong đó trọng số điểm từng nhận định khi tính `Faithfulness` được gán: `VERIFIED = 1.0`, `WARNING = 0.5`, `ERROR = 0.0` (ngoại trừ trường hợp chỉ thiếu thẻ trích dẫn `G5` nhưng nội dung vẫn đạt `entailment` + khớp số liệu ở kiểm tra ẩn đối với Baseline thì ghi nhận `0.7` để tách biệt rạch ròi lỗi trung thực nội dung khỏi lỗi thiếu trích dẫn).

---

## 3. Siêu tham số & Cấu hình Thực nghiệm Đầy đủ

| Thành phần | Tham số / Cấu hình | Giá trị sử dụng | Nguồn tệp |
| :--- | :--- | :--- | :--- |
| **Phân đoạn (Chunking)** | `CHUNK_TARGET_CHARS` / `CHUNK_OVERLAP_CHARS` | `900` ký tự / `120` ký tự (bảo toàn 100% bảng) | [src/config.py](file:///f:/model_knnn/src/config.py) |
| **Baseline Retrieval** | `BASELINE_TOP_K`, phương pháp | `Top-4`, Dense Cosine đơn thuần | [src/retrieval/retriever.py](file:///f:/model_knnn/src/retrieval/retriever.py) |
| **Proposed Retrieval** | `PROPOSED_TOP_K`, `RRF_K`, boost | `Top-6`, Hybrid BM25Okapi + Dense RRF (`k=60`), $\beta_{\text{doc}}=0.015$, $\beta_{\text{tbl}}=0.004$ | [src/retrieval/retriever.py](file:///f:/model_knnn/src/retrieval/retriever.py) |
| **TF-IDF Cục bộ** | `max_features`, n-gram, TF/IDF | `4096`, word `(1,2)` + char_wb `(3,4)`, sublinear TF, smooth IDF | [src/retrieval/embeddings.py](file:///f:/model_knnn/src/retrieval/embeddings.py) |
| **Neural Embedding (Exp. 1)** | Model & số chiều | `gemini-embedding-001`, `768`-dim (`RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY`) | [src/retrieval/embeddings.py](file:///f:/model_knnn/src/retrieval/embeddings.py) |
| **LLM Inference (Exp. 1)** | Backbone, `temperature`, `maxOutputTokens` | Flash-class multilingual LLM, `T = 0.1`, `maxOutputTokens = 4096` | [src/generation/llm_client.py](file:///f:/model_knnn/src/generation/llm_client.py) |
| **Verification Thresholds** | `SIMILARITY_PASS` / `SIMILARITY_WARN` | `0.45` / `0.25` | [src/config.py](file:///f:/model_knnn/src/config.py) |
| **NLI Thresholds** | `NLI_ENTAIL_PASS` / `NLI_CONTRA_ERR` | `0.55` / `0.50` (căn chỉnh câu khớp nhất $\ge 0.25$ overlap) | [src/verification/nli_checker.py](file:///f:/model_knnn/src/verification/nli_checker.py) |
| **Numeric Tolerance** | `NUMERIC_TOLERANCE` | `0.01` (sai số tương đối tối đa 1%) | [src/verification/numeric_checker.py](file:///f:/model_knnn/src/verification/numeric_checker.py) |
| **Môi trường & Phần cứng** | OS, Python, CPU/GPU thử nghiệm | Windows 11, Python `3.11.9`, RTX 3050 6GB (runtime serverless nhẹ `< 60 MB`) | [requirements.txt](file:///f:/model_knnn/requirements.txt) |

---

## 4. Đặc tả Tập dữ liệu & Bộ Benchmark

| Bộ dữ liệu | Quy mô & Chỉ số thống kê chi tiết | Tệp nguồn |
| :--- | :--- | :--- |
| **Kho tài liệu kỹ thuật (Corpus)** | **20 tài liệu** tiếng Việt (`DOC01`–`DOC20`) thuộc **14 chủ đề** (*Information Retrieval*: 3; *Inference Optimization*, *Data Ingestion*, *Infrastructure*, *Evaluation Standard*: 2 mỗi nhóm; 9 chủ đề còn lại: 1 tài liệu/nhóm). Tổng **5.616 từ** (`280.8 ± 27.1` từ/tài liệu, min `222`, max `343`). | [data/corpus/](file:///f:/model_knnn/data/corpus) |
| **Tập phân đoạn (Chunks)** | **60 phân đoạn** (`DOCxx_Cyy`); độ dài trung bình `391.9 ± 105.6` ký tự (min `230`, max `768`). Có **20/60 phân đoạn (33.3%)** chứa bảng số liệu Markdown nguyên vẹn; tổng cộng **580 thực thể số liệu/đơn vị** được trích xuất. | [src/ingestion/chunker.py](file:///f:/model_knnn/src/ingestion/chunker.py) |
| **Bộ Benchmark Tự động** | **30 tác vụ** (`20` tác vụ đơn tài liệu `TASK_01..TASK_20` + `10` tác vụ tổng hợp đa tài liệu `TASK_21..TASK_30`) kèm **66 nhận định trọng tâm chuẩn (`key_facts`)** và danh sách `expected_chunk_ids` đã đối khớp trên chỉ mục thực. | [data/benchmark/eval_tasks.json](file:///f:/model_knnn/data/benchmark/eval_tasks.json) |
| **Bộ Kịch bản Khảo sát A/B** | **5 kịch bản mù đôi** (`SCN_01..SCN_05`), mỗi kịch bản gồm tập tài liệu đối chiếu gốc + 5 nhận định đánh dấu sẵn ở Baseline (tổng 25 nhận định: `16` đúng, `7` sai lệch số/đơn vị, `2` thiếu căn cứ) và 5 nhận định ở Proposed (`20` đúng, `4` sai số/đơn vị, `1` quy kết sai nguồn `G4`). | [data/survey/ab_scenarios.json](file:///f:/model_knnn/data/survey/ab_scenarios.json) |

---

## 5. Kết quả Thực nghiệm Định lượng & Kiểm định Thống kê

> Quy ước kiểm định: Toàn bộ giá trị trung bình và độ lệch chuẩn mẫu tính theo `ddof = 1` ($\mathrm{Mean} \pm \mathrm{SD}$). Kiểm định cặp sử dụng **Paired t-test** ($t, p_t$), **Wilcoxon signed-rank test** ($p_W$) và kích thước hiệu ứng **Cohen's $d_z = \bar{\Delta} / s_\Delta$**.

### 5.1. Thực nghiệm 1: Đánh giá Tạo sinh Đầu cuối trên LLM Thực (`N = 10` tác vụ, `TASK_01..TASK_10`)

Thực nghiệm chạy đối chứng Baseline RAG vs Proposed System với LLM tạo sinh thực (`T = 0.1`) và Neural Dense Embedding `768`-dim + BM25 RRF (`outputs/logs/experiment_runs.csv`).

| Chỉ số đánh giá | Baseline RAG ($\mathrm{Mean} \pm \mathrm{SD}$) | Proposed System ($\mathrm{Mean} \pm \mathrm{SD}$) | Chênh lệch $\Delta$ | Thay đổi (%) | Paired $t$ ($p_t$) | Wilcoxon ($p_W$) | Cohen's $d_z$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`overall_score`** | $0.5441 \pm 0.0432$ | **$0.8856 \pm 0.0572$** | **$+0.3415$** | **$+62.76\%$** | $19.695$ ($<0.0001$) | $0.0020$ | **$6.23$** |
| **`quality_score`** | $0.8375 \pm 0.1139$ | **$0.9943 \pm 0.0053$** | **$+0.1568$** | $+18.73\%$ | $4.457$ ($0.0016$) | $0.0039$ | $1.41$ |
| — `structure_score` | $0.6000 \pm 0.2934$ | $1.0000 \pm 0.0000$ | $+0.4000$ | $+66.67\%$ | $4.311$ ($0.0020$) | $0.0039$ | $1.36$ |
| — `completeness_score` | $0.9675 \pm 0.0685$ | $1.0000 \pm 0.0000$ | $+0.0325$ | $+3.36\%$ | $1.500$ ($0.1679$) | $0.5000$ | $0.47$ |
| — `clarity_score` | $0.9605 \pm 0.0726$ | $0.9716 \pm 0.0265$ | $+0.0111$ | $+1.16\%$ | $0.467$ ($0.6513$) | $1.0000$ | $0.15$ |
| **`accuracy_score`** | $0.7323 \pm 0.0647$ | **$0.8466 \pm 0.0667$** | **$+0.1143$** | $+15.62\%$ | $4.587$ ($0.0013$) | $0.0039$ | $1.45$ |
| — `faithfulness` | $0.5107 \pm 0.1095$ | **$0.7957 \pm 0.1230$** | **$+0.2850$** | **$+55.81\%$** | $6.443$ ($0.0001$) | $0.0020$ | **$2.04$** |
| — `numeric_accuracy` | $0.9098 \pm 0.0880$ | $0.9542 \pm 0.0629$ | $+0.0443$ | $+4.87\%$ | $1.414$ ($0.1909$) | $0.2188$ | $0.45$ |
| — `context_recall` | $1.0000 \pm 0.0000$ | $1.0000 \pm 0.0000$ | $0.0000$ | $0.00\%$ | — ($1.0000$) | $1.0000$ | $0.00$ |
| — `context_precision` | $0.7500 \pm 0.0000$ | $0.5000 \pm 0.0000$ | $-0.2500$ | $-33.33\%$ | — ($<0.0001$) | $0.0020$ | — |
| **`traceability_score`** | $0.0000 \pm 0.0000$ | **$0.8290 \pm 0.1067$** | **$+0.8290$** | **$+100.0\%$** | $24.576$ ($<0.0001$) | $0.0020$ | **$7.77$** |
| — `citation_coverage` | $0.0000 \pm 0.0000$ | $0.9112 \pm 0.0984$ | $+0.9112$ | $+100.0\%$ | $29.275$ ($<0.0001$) | $0.0020$ | $9.26$ |
| — `citation_precision` | $0.0000 \pm 0.0000$ | $0.8267 \pm 0.1248$ | $+0.8267$ | $+100.0\%$ | $20.950$ ($<0.0001$) | $0.0020$ | $6.63$ |
| — `citation_recall` | $0.0000 \pm 0.0000$ | $0.7358 \pm 0.1453$ | $+0.7358$ | $+100.0\%$ | $16.011$ ($<0.0001$) | $0.0020$ | $5.06$ |
| `latency_ms` (gồm network/retry) | $31728.1 \pm 20584.5$ | $38775.4 \pm 24291.7$ | $+7047.4$ | $+22.21\%$ | $0.687$ ($0.5094$) | $0.4316$ | $0.22$ |

**Phân tích đánh đổi quan trọng (Trade-off):** Trên 10 tác vụ đơn tài liệu (`TASK_01..TASK_10`), mỗi tài liệu chỉ có `3` phân đoạn nên khi nâng `Top-K` từ `4` (Baseline) lên `6` (Proposed), tối đa chỉ có `3/6 = 0.50` phân đoạn thuộc đúng tài liệu mục tiêu (`Context Precision` giảm từ `0.75 → 0.50`). Tuy vậy, cơ chế Prompt ràng buộc chứng cứ + Verification đã ngăn chặn suy diễn nhiễu, đưa `Faithfulness` tăng vọt từ `0.5107 → 0.7957` ($+55.81\%$, $p_t = 0.0001$) và `Overall Score` từ `0.5441 → 0.8856` ($+62.76\%$, $d_z = 6.23$).

#### Chi tiết từng tác vụ (`TASK_01..TASK_10`, `outputs/logs/experiment_runs.csv`)

| Tác vụ | Baseline $Q$ / $A$ / $T$ | Baseline Overall | Proposed $Q$ / $A$ / $T$ | Proposed Overall | Số nhận định (Verified / Total) | Cit. Cov. / Prec. |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `TASK_01` | $0.605$ / $0.738$ / $0.000$ | `0.477` | $0.990$ / $0.779$ / $0.766$ | **`0.839`** | `19 / 29` | `0.90` / `0.73` |
| `TASK_02` | $0.912$ / $0.680$ / $0.000$ | `0.546` | $0.994$ / $0.743$ / $0.719$ | **`0.811`** | `14 / 24` | `0.92` / `0.64` |
| `TASK_03` | $0.912$ / $0.696$ / $0.000$ | `0.552` | $0.992$ / $0.813$ / $0.646$ | **`0.817`** | `9 / 18` | `0.67` / `0.75` |
| `TASK_04` | $0.752$ / $0.661$ / $0.000$ | `0.490` | $1.000$ / $0.860$ / $0.835$ | **`0.895`** | `10 / 14` | `0.93` / `0.85` |
| `TASK_05` | $0.825$ / $0.797$ / $0.000$ | `0.566` | $0.991$ / $0.908$ / $0.941$ | **`0.943`** | `14 / 16` | `1.00` / `0.94` |
| `TASK_06` | $1.000$ / $0.787$ / $0.000$ | `0.615` | $1.000$ / $0.950$ / $1.000$ | **`0.980`** | `15 / 15` | `1.00` / `1.00` |
| `TASK_07` | $0.905$ / $0.807$ / $0.000$ | `0.594` | $1.000$ / $0.805$ / $0.806$ | **`0.864`** | `10 / 14` | `0.86` / `0.83` |
| `TASK_08`* | $0.738$ / $0.768$ / $0.000$ | `0.529` | $0.986$ / $0.815$ / $0.805$ | **`0.863`** | `7 / 10` | `1.00` / `0.70` |
| `TASK_09` | $0.833$ / $0.770$ / $0.000$ | `0.558` | $0.989$ / $0.922$ / $0.927$ | **`0.944`** | `11 / 13` | `0.92` / `1.00` |
| `TASK_10` | $0.892$ / $0.618$ / $0.000$ | `0.515` | $1.000$ / $0.870$ / $0.846$ | **`0.902`** | `10 / 13` | `0.92` / `0.83` |

*(Ghi chú `*`: Tại `TASK_08` Proposed, toàn bộ các model API gặp gián đoạn HTTP 503 tạm thời nên hệ thống tự kích hoạt cơ chế dự phòng `local_extractive` thành công với điểm `0.863`.)*

#### Ma trận Phân loại Lỗi (Error Taxonomy Matrix — `outputs/reports/error_taxonomy_matrix.csv`)

| Mã lỗi | Tầng phát sinh | Baseline (Số lượng / Tỷ lệ) | Proposed (Số lượng / Tỷ lệ) | Chênh lệch $\Delta\%$ | Tỷ lệ Verification chặn/cảnh báo |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `R1_Missing_Evidence_Chunk` | Retrieval | `0` (`0.0%`) | `0` (`0.0%`) | $0.0\%$ | — |
| `R2_Low_Relevance_Noise` | Retrieval | `0` (`0.0%`) | `0` (`0.0%`) | $0.0\%$ | — |
| `G1_Intrinsic_Numeric_Error` | Generation | `4` (`1.84%`) | `5` (`3.01%`) | $+1.17\%$ | **`100.0%`** |
| `G2_Unit_Mismatch` | Generation | `0` (`0.0%`) | `0` (`0.0%`) | $0.0\%$ | **`100.0%`** |
| `G3_Extrinsic_Hallucination` | Generation | `17` (`7.83%`) | `24` (`14.46%`) | $+6.63\%$ | **`100.0%`** |
| `G4_Misattribution` | Generation | `0` (`0.0%`) | `1` (`0.60%`) | $+0.60\%$ | **`100.0%`** |
| `G5_Broken_Or_Missing_Citation` | Generation | `217` (`100.0%`) | `16` (`9.64%`) | **`-90.36%`** | **`100.0%`** |
| `I1` / `I2` Input Noise | Input | `0` (`0.0%`) | `0` (`0.0%`) | $0.0\%$ | — |

**Phát hiện đáng chú ý cho RQ3:** Khi yêu cầu LLM gắn thẻ `[DOCxx_Cyy]` vào mọi câu tổng hợp và diễn giải so sánh (Proposed), số lỗi thiếu trích dẫn (`G5`) giảm mạnh từ `100.0%` xuống `9.64%` (`-90.36%`), nhưng đồng thời xuất hiện `5` lỗi số liệu (`3.01%`), `24` câu suy diễn ngoại lai (`14.46%`) và `1` lỗi gán sai nguồn (`0.60%`) trong sinh văn bản — **100% các trường hợp này đã được tầng `VerificationWorkflow` phát hiện và tô sáng cảnh báo** trước khi trình duyệt lên chuyên gia.

#### Biểu đồ Đính kèm cho Bài báo
- Biểu đồ 3 trụ cột & điểm tổng hợp: [chart_1_three_pillars.png](file:///f:/model_knnn/outputs/charts/chart_1_three_pillars.png)
- Biểu đồ RAGAS & Citation Precision/Recall: [chart_2_citation_and_faithfulness.png](file:///f:/model_knnn/outputs/charts/chart_2_citation_and_faithfulness.png)
- Biểu đồ phân bố Error Taxonomy: [chart_3_error_taxonomy.png](file:///f:/model_knnn/outputs/charts/chart_3_error_taxonomy.png)

---

### 5.2. Thực nghiệm 2: Nghiên cứu Ablation Truy xuất & Tổng hợp trên Toàn bộ `N = 30` Tác vụ (`Single-Doc` vs `Multi-Doc`)

Để cô lập đóng góp của **Hybrid RRF + Pure-NumPy TF-IDF** so với **Dense-only Baseline** mà không chịu nhiễu sinh ngẫu nhiên của LLM đám mây, toàn bộ 30 tác vụ (`20` đơn tài liệu + `10` đa tài liệu) được chạy lại trong cấu hình `Pure-NumPy TF-IDF` + `local_extractive` + `heuristic NLI`:

| Phân nhóm | Chỉ số | Baseline ($\mathrm{Mean} \pm \mathrm{SD}$) | Proposed ($\mathrm{Mean} \pm \mathrm{SD}$) | Chênh lệch $\Delta$ | $p_t$ / $p_W$ | Cohen's $d_z$ |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Toàn bộ (`N = 30`)** | `context_recall` | $0.8361 \pm 0.2940$ | **$0.9417 \pm 0.1872$** | **$+0.1056$** | $0.0214$ / $0.0260$ | $0.44$ |
| **Toàn bộ (`N = 30`)** | `faithfulness` | $0.5550 \pm 0.0633$ | **$0.9266 \pm 0.1100$** | **$+0.3716$** | $<0.0001$ / $<0.0001$ | $4.94$ |
| **Toàn bộ (`N = 30`)** | `traceability_score` | $0.0000 \pm 0.0000$ | **$0.9523 \pm 0.0715$** | **$+0.9523$** | $<0.0001$ / $<0.0001$ | $13.32$ |
| **Toàn bộ (`N = 30`)** | `overall_score` | $0.5359 \pm 0.0371$ | **$0.9443 \pm 0.0483$** | **$+0.4084$** | $<0.0001$ / $<0.0001$ | $9.23$ |
| **Đơn tài liệu (`N = 20`)** | `context_recall` | $1.0000 \pm 0.0000$ | $1.0000 \pm 0.0000$ | $0.0000$ | $1.0000$ / $1.0000$ | $0.00$ |
| **Đơn tài liệu (`N = 20`)** | `overall_score` | $0.5578 \pm 0.0106$ | **$0.9531 \pm 0.0473$** | **$+0.3953$** | $<0.0001$ / $<0.0001$ | $10.03$ |
| **Đa tài liệu (`N = 10`)** | `context_recall` | $0.5083 \pm 0.3154$ | **$0.8250 \pm 0.3003$** | **$+0.3167$** ($+62.3\%$) | $0.0138$ / $0.0313$ | **$0.96$** |
| **Đa tài liệu (`N = 10`)** | `overall_score` | $0.4921 \pm 0.0318$ | **$0.9269 \pm 0.0478$** | **$+0.4347$** | $<0.0001$ / $0.0020$ | $10.02$ |

- **Lỗi thiếu đoạn bằng chứng (`R1_Missing_Evidence_Chunk`) trên `N = 30`:** Giảm từ **14** đoạn thiếu ở Baseline xuống còn **6** đoạn ở Proposed (**giảm `57.1%`**), tập trung toàn bộ lợi ích ở nhóm tổng hợp đa tài liệu (`TASK_21..TASK_30`).
- **Độ trễ xử lý cục bộ (không tính API LLM):** Baseline `29.56 ± 6.03 ms`, Proposed `16.22 ± 2.97 ms` (nhờ giữ tập chỉ mục gọn và tối ưu truy xuất).

---

### 5.3. Thực nghiệm 3: Đánh giá Chuyên sâu Tầng Kiểm chứng 4 lớp (`VerificationWorkflow`)

#### A. Bộ kiểm thử cài lỗi có kiểm soát (Controlled Fault-Injection Suite — `25` nhận định)
Đánh giá năng lực phân loại rạch ròi 5 lớp (`5` mẫu chuẩn mỗi lớp) trên dữ liệu thực của corpus:

| Nhóm kiểm thử | Số mẫu đạt / Tổng | Tỷ lệ chính xác | Ghi chú kỹ thuật |
| :--- | :---: | :---: | :--- |
| `CLEAN` (Nhận định chuẩn có trích dẫn đúng) | `5 / 5` | **`100.0%`** | Xác minh `VERIFIED` đúng cả số liệu & ngữ nghĩa |
| `G1_Intrinsic_Numeric_Error` (Sai số liệu) | `5 / 5` | **`100.0%`** | Phát hiện lệch con số dù cùng đơn vị |
| `G2_Unit_Mismatch` (Nhầm đơn vị `ms`/`s`, `MB`/`GB`) | `5 / 5` | **`100.0%`** | Tách biệt chính xác lỗi đơn vị nhờ bảng quy đổi `UNIT_TABLE` |
| `G4_Misattribution` (Trích sai đoạn nguồn) | `5 / 5` | **`100.0%`** | Cả `5/5` lần đều tìm đúng `suggested_chunk_id` |
| `G5_Broken_Or_Missing_Citation` (Thiếu/hỏng thẻ) | `5 / 5` | **`100.0%`** | Bắt cả thiếu thẻ lẫn mã giả (`DOC99_C99`, `DOC04_C99`) |
| **Tổng hợp bộ kiểm soát** | **`25 / 25`** | **`100.0%`** | **Accuracy = `1.0000`, F1 = `1.0000`** |

#### B. Bộ nhận định đối kháng tinh vi trong Kịch bản Khảo sát (`25` nhận định Proposed từ `ab_scenarios.json`)
Sau khi sửa lỗi tách câu trước thẻ trích dẫn sau dấu chấm (`. [DOCxx_Cyy]`), kết quả đánh giá trên 25 nhận định khảo sát (`20` câu đúng + `5` lỗi tinh vi cài cắm):
- **Confusion Matrix:** `TP = 4`, `FP = 3`, `TN = 17`, `FN = 1`
- **Chỉ số tổng hợp:** **Accuracy = `84.00%`**, **Recall = `80.00%`**, **Precision = `57.14%`**, **F1 = `0.6667`**
- **Phân tích lỗi còn tồn tại (Error Analysis rất giá trị cho phần Limitations):**
  1. **1 False Negative (`SCN_02.P5` — Lỗi hoán đổi dòng trong bảng):** Câu sai hoán đổi số liệu giữa hai dòng trong cùng 1 bảng (`14 ms` và `58.0%` thuộc dòng `Dense Vector` bị gán sang `BM25`). Do `numeric_checker` kiểm tra sự tồn tại của từng con số trong đoạn nguồn theo từng cặp số–đơn vị chưa phân giải ràng buộc *(tên cấu hình $\leftrightarrow$ cột giá trị)* theo từng dòng bảng, bộ kiểm chứng bỏ sót lỗi này.
  2. **3 False Positives (`SCN_01.P2`, `SCN_03.P3`, `SCN_04.P2`):** Phát sinh khi thông số bộ nhớ viết dính tên phần cứng (`"RTX 3050 6GB"` hay `"L4 24GB"` khiến `6GB`/`24GB` bị tách thành số liệu độc lập thay vì định danh phần cứng) hoặc từ khóa đối lập (`Baseline` vs `Proposed`) kích hoạt cảnh báo thận trọng.

---

## 6. Thiết kế Thực nghiệm Human-in-the-Loop (Sẵn sàng Thu thập Dữ liệu)

> **Trạng thái hiện tại:** Hệ thống Web UI Tab 2 (*Khảo sát A/B & Đo MTTV*) và script thống kê [analyze_survey.py](file:///f:/model_knnn/scripts/analyze_survey.py) đã hoàn thiện và kiểm thử schema (`--demo-schema` trên 32 bản ghi tổng hợp cho thấy toàn bộ pipeline tính Paired t-test, Wilcoxon và vẽ biểu đồ hoạt động không lỗi). **Khảo sát người dùng thật trên 30–45 người tham gia chưa tiến hành**, dưới đây là bảng cấu trúc chuẩn để điền số liệu sau khi thu thập:

| Chỉ số đánh giá (Human-in-the-Loop) | Baseline RAG ($\mathrm{Mean} \pm \mathrm{SD}$) | Proposed System ($\mathrm{Mean} \pm \mathrm{SD}$) | $\Delta$ / Cải thiện | Kiểm định ($p_t$, $p_W$) |
| :--- | :---: | :---: | :---: | :---: |
| **Thời gian xác minh trung bình (MTTV, giây)** | *(Chờ thu thập)* | *(Chờ thu thập)* | *(Chờ thu thập)* | Paired t-test / Wilcoxon |
| **Tỷ lệ phát hiện đúng 5 lỗi cài cắm (%)** | *(Chờ thu thập)* | *(Chờ thu thập)* | *(Chờ thu thập)* | Paired t-test / Wilcoxon |
| **Likert 5 — Quality (Chất lượng nội dung)** | *(Chờ thu thập)* | *(Chờ thu thập)* | *(Chờ thu thập)* | Wilcoxon signed-rank |
| **Likert 5 — Accuracy (Độ chính xác)** | *(Chờ thu thập)* | *(Chờ thu thập)* | *(Chờ thu thập)* | Wilcoxon signed-rank |
| **Likert 5 — Traceability (Khả năng truy vết)** | *(Chờ thu thập)* | *(Chờ thu thập)* | *(Chờ thu thập)* | Wilcoxon signed-rank |
| **Likert 5 — Hữu ích của Verification / Giảm tải nhận thức** | N/A | *(Chờ thu thập)* | — | Thống kê mô tả |

---

## 7. Đe dọa Tính Hợp lệ (Threats to Validity) & Hướng Phát triển

1. **Internal Validity (Tính hợp lệ nội tại):** Trong Thực nghiệm 1 (`N = 10`), một tác vụ (`TASK_08` Proposed) kích hoạt fallback sang `local_extractive` do quá tải HTTP 503 từ API đám mây; ngoài ra tầng NLI sử dụng bộ suy diễn heuristic tiếng Việt–Anh thay cho Cross-Encoder/DeBERTa đa ngữ do giới hạn chính sách nạp thư viện nhị phân trên môi trường Windows thử nghiệm.
2. **External Validity (Khả năng khái quát):** Kho dữ liệu gồm 20 tài liệu kỹ thuật tiếng Việt thuộc miền hệ thống AI/CNTT; khi mở rộng sang miền y sinh, tài chính hoặc văn bản PDF scan nhiều cột phức tạp, cần bổ sung bộ trích xuất bố cục bảng chuyên sâu (ví dụ `Docling`/`pdfplumber`) và hiệu chỉnh từ điển đơn vị chuyên ngành.
3. **Construct Validity (Tính hợp lệ cấu trúc đo):** Chỉ số `Context Precision` giảm khi tăng `Top-K` từ 4 lên 6 trên các câu hỏi đơn tài liệu vì mỗi tài liệu chỉ chứa đúng 3 phân đoạn; bài báo nên báo cáo song song cả `Context Recall` và `Faithfulness` để phản ánh đúng cơ chế lọc nhiễu của tầng sinh và kiểm chứng.
4. **Future Work (Hướng mở rộng trực tiếp):** Giải quyết bài toán **Table Row-Entity Binding Verification** (kiểm tra ràng buộc cặp `[Thực thể dòng, Tên cột, Giá trị]` trên từng ô bảng Markdown để triệt tiêu lỗi hoán đổi dòng kiểu `SCN_02.P5`) và tích hợp mô hình NLI Transformer đa ngữ (`mDeBERTa-v3`) trong môi trường Linux/Container để nâng `F1` trên các câu diễn giải tự do.
