# AI-Assisted Technical Reporting: Quality, Accuracy and Traceability

Hệ thống nguyên mẫu phục vụ nghiên cứu và đánh giá thực nghiệm cho đồ án **Nhóm 16 (UIT — Lớp SS004.R14)**.

## 1. Tổng quan Kiến trúc

Hệ thống được thiết kế để đối chứng trực tiếp hai mô hình tạo sinh báo cáo kỹ thuật dựa trên kho tài liệu tham chiếu:
- **Baseline RAG:** Truy xuất Vector đơn thuần (`Top-4`), tổng hợp văn bản thuần không gắn thẻ trích dẫn cấp đoạn và không có quy trình kiểm chứng tự động.
- **Proposed System (Traceable LLM-RAG):**
  1. **Phân đoạn bảo toàn bảng (Table-Aware Chunking):** Tách tài liệu theo cấu trúc đề mục, giữ nguyên vẹn khối bảng số liệu và gán mã định danh chuẩn hóa `[DOCxx_Cyy]`.
  2. **Truy xuất hỗn hợp (Hybrid Retrieval):** Kết hợp khớp từ khóa/số liệu `BM25` và tìm kiếm ngữ nghĩa Vector qua `Reciprocal Rank Fusion (RRF, k=60)` ở mức `Top-6`.
  3. **Sinh báo cáo chuẩn 4 phân đoạn & Ràng buộc chứng cứ:** Áp dụng khung cấu trúc chuẩn (*Mục tiêu & Phạm vi*, *Thông số & Kết quả Thực nghiệm*, *Phân tích & Đối chiếu*, *Kết luận & Khuyến nghị*) kèm ràng buộc gắn thẻ nguồn `[DOCxx_Cyy]` cho từng nhận định.
  4. **Quy trình Kiểm chứng 4 tầng (Verification Workflow):**
     - Kiểm tra tính hợp lệ của mã trích dẫn `[DOCxx_Cyy]` trong kho tài liệu;
     - Chuẩn hóa và đối chiếu số liệu + quy đổi đơn vị đo (`ms/s`, `KB/MB/GB`, `W/kW`, `%`);
     - Đánh giá độ tương đồng ngữ nghĩa giữa nhận định và đoạn nguồn;
     - Suy diễn ngôn ngữ tự nhiên (NLI) và truy tìm gợi ý đoạn nguồn đúng khi phát hiện quy kết sai (`G4_Misattribution`).

Thông tin chi tiết về công thức đánh giá và đặc tả API xem tại:
- [docs/evaluation_rubric.md](docs/evaluation_rubric.md)
- [docs/api_and_architecture.md](docs/api_and_architecture.md)

---

## 2. Cấu trúc Thư mục

- `src/ingestion/`: Đọc tài liệu (`.md`, `.txt`, `.pdf`) và phân đoạn bảo toàn bảng (`[DOCxx_Cyy]`).
- `src/retrieval/`: Bộ nhúng văn bản (`EmbeddingEngine`), lưu trữ chỉ mục Vector + BM25 (`CorpusIndex`), và hai bộ truy xuất `BaselineRetriever` vs `ProposedHybridRetriever`.
- `src/generation/`: Điều phối Prompt chuẩn hóa, Inference Adapter (cấu hình linh hoạt qua `.env`) và hai pipeline đối chứng (`BaselineRAGPipeline`, `ProposedTraceableRAGPipeline`).
- `src/verification/`: Kiểm tra số liệu/đơn vị đo (`numeric_checker.py`), mô hình NLI (`nli_checker.py`) và quy trình kiểm chứng đa tầng (`verifier.py`).
- `src/evaluation/`: Đánh giá định lượng 3 trụ cột (*Quality, Accuracy, Traceability*) và ma trận phân loại lỗi **Error Taxonomy** (`R1–R2`, `G1–G5`, `I1–I2`).
- `src/api/` & `frontend/`: REST API bằng `FastAPI` và giao diện Web 4 tab (*Workbench & Truy vết*, *Khảo sát A/B & Đo MTTV*, *Kho Tài liệu*, *Dashboard Thực nghiệm*).
- `data/corpus/`: Tập 20 tài liệu kỹ thuật tiếng Việt tham chiếu (`DOC01`–`DOC20`).
- `data/benchmark/eval_tasks.json`: Bộ 30 tác vụ benchmark kèm bằng chứng nguồn chuẩn (`expected_chunk_ids`, `key_facts`).
- `data/survey/`: 5 kịch bản đánh giá chéo mù đôi A/B (`ab_scenarios.json`) và mẫu biểu mẫu khảo sát (`google_forms_template.md`).
- `scripts/`: Tập lệnh sinh dữ liệu, dựng chỉ mục, chạy thực nghiệm xuất log JSON/CSV + biểu đồ Matplotlib và phân tích thống kê khảo sát.

---

## 3. Hướng dẫn Cài đặt & Vận hành (Windows)

> **Lưu ý trên Windows:** Nên gọi pip thông qua `.venv\Scripts\python.exe -m pip` để đảm bảo đúng môi trường ảo của dự án.

### 3.1. Cài đặt môi trường
```cmd
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
```
*(Tùy chọn: nếu muốn tải cấu hình mô hình cục bộ với `Ollama` hoặc backend `HuggingFace`, tham khảo các biến cấu hình trong `.env.example` và sao chép thành `.env`.)*

### 3.2. Dựng chỉ mục & Chạy thực nghiệm tự động
```cmd
:: 1. Dựng chỉ mục Vector & BM25 cho kho tài liệu
.venv\Scripts\python.exe scripts\build_index.py

:: 2. Chạy thực nghiệm đối chứng (xuất log JSON/CSV, Error Taxonomy & biểu đồ vào outputs/)
.venv\Scripts\python.exe scripts\run_experiments.py
```

### 3.3. Khởi động Giao diện Web & API Server
```cmd
.venv\Scripts\python.exe -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000 --reload
```
Hoặc chạy trực tiếp bằng PowerShell script: `.\start_server.ps1`  
Sau khi khởi động, mở trình duyệt tại: **http://127.0.0.1:8000**

---

## 4. Kiểm thử & Phân tích Khảo sát Người dùng

```cmd
:: Chạy bộ kiểm thử đơn vị và tích hợp API
.venv\Scripts\python.exe -m pytest -v

:: Kiểm thử quy trình thống kê khảo sát (dữ liệu schema mẫu riêng)
.venv\Scripts\python.exe scripts\analyze_survey.py --demo-schema

:: Tổng hợp thống kê (MTTV, Likert 5, Paired t-test, Wilcoxon) từ dữ liệu thu thập tại Tab 2
.venv\Scripts\python.exe scripts\analyze_survey.py
```

---

## 5. Bổ sung Tài liệu Nghiên cứu Mới
- **Qua giao diện Web:** Mở tab **3. Kho Tài liệu (Corpus)** để tải lên tệp `.md`, `.txt` hoặc `.pdf`; hệ thống tự động phân đoạn giữ bảng và cập nhật lại chỉ mục.
- **Qua thư mục dự án:** Chép tệp mới vào `data/corpus/` và chạy lại `.venv\Scripts\python.exe scripts\build_index.py`.
